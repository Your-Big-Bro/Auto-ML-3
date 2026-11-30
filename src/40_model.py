"""Этап 4: детекция аномалий и метрики.

Два детектора, обучение - только на «нормальном» префиксе (первые 1 000 000 с):
  A) статистический: RMS z-оценок по 17 каналам (насколько система ушла от нормы);
  B) Isolation Forest (Spark ML) - если доступен в сборке, как ML-конкурент.

Оценка - на остальных 4 000 000 секунд (3,80 % аномалий):
  * PR-AUC, precision, recall, F1 при пороге «99,9-й перцентиль нормы»;
  * лучший F1 по развертке порога;
  * сегментные метрики: сколько из 200 аномалий поймано и с какой задержкой.

Результаты: artifacts/stage4_metrics.json
Запуск: python src\\40_model.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: E402
from _spark import get_spark  # noqa: E402

import numpy as np  # noqa: E402
from pyspark.sql import functions as F  # noqa: E402

SIGNALS = ["aimp", "amud", "arnd", "asin1", "asin2", "adbr", "adfl",
           "bed1", "bed2", "bfo1", "bfo2", "bso1", "bso2", "bso3",
           "ced1", "cfo1", "cso1"]

NOMINAL_END = "2023-01-12 13:46:41"
SILVER = os.path.join(_env.PATHS["spark_lake_dir"], "silver", "cats_features")


# ------------------------------------------------------------------ метрики
def pr_auc(y_true: np.ndarray, score: np.ndarray) -> float:
    """Площадь под precision-recall кривой (без sklearn)."""
    order = np.argsort(-score)
    y = y_true[order]
    tp = np.cumsum(y)
    fp = np.cumsum(1 - y)
    total_pos = y.sum()
    if total_pos == 0:
        return 0.0
    precision = tp / np.maximum(tp + fp, 1)
    recall = tp / total_pos
    # интегрируем по recall (ступенчатая функция)
    return float(np.sum(np.diff(np.concatenate(([0.0], recall))) * precision))


def metrics_at(y_true: np.ndarray, pred: np.ndarray) -> dict:
    tp = int(np.sum((pred == 1) & (y_true == 1)))
    fp = int(np.sum((pred == 1) & (y_true == 0)))
    fn = int(np.sum((pred == 0) & (y_true == 1)))
    tn = int(np.sum((pred == 0) & (y_true == 0)))
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    return {"tp": tp, "fp": fp, "fn": fn, "tn": tn,
            "precision": round(precision, 4), "recall": round(recall, 4),
            "f1": round(f1, 4)}


def best_f1(y_true: np.ndarray, score: np.ndarray, steps: int = 200) -> dict:
    qs = np.quantile(score, np.linspace(0.5, 0.99999, steps))
    best = {"f1": -1.0}
    for q in np.unique(qs):
        pred = (score >= q).astype(np.int8)
        m = metrics_at(y_true, pred)
        if m["f1"] > best["f1"]:
            best = {**m, "threshold": float(q)}
    return best


def segment_metrics(ts: np.ndarray, pred: np.ndarray, segments: list[tuple[int, int]]) -> dict:
    """Сколько аномальных сегментов поймано и с какой задержкой.

    Границы сегментов берутся из metadata.csv (эталонная разметка автора),
    а не восстанавливаются из колонки y - так надёжнее.
    """
    caught, delays = 0, []
    for start_s, end_s in segments:
        idx = np.flatnonzero((ts >= start_s) & (ts < end_s))
        if idx.size == 0:
            continue
        hits = idx[pred[idx] == 1]
        if hits.size:
            caught += 1
            delays.append(int(ts[hits[0]] - start_s))
    return {
        "segments": len(segments),
        "caught": caught,
        "recall_segment": round(caught / len(segments), 4) if segments else 0.0,
        "delay_median_s": int(np.median(delays)) if delays else None,
        "delay_max_s": int(max(delays)) if delays else None,
    }


def load_segments() -> list[tuple[int, int]]:
    import csv
    from datetime import datetime as dt, timezone as tz
    segs = []
    with open(os.path.join(_env.DATASET_DIR, "metadata.csv"), newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            # Spark отдаёт метки в UTC - разметку трактуем так же
            start = int(dt.strptime(r["start_time"], "%Y-%m-%d %H:%M:%S")
                        .replace(tzinfo=tz.utc).timestamp())
            end = int(dt.strptime(r["end_time"], "%Y-%m-%d %H:%M:%S")
                      .replace(tzinfo=tz.utc).timestamp())
            segs.append((start, end))
    return segs


def main() -> int:
    t0 = time.time()
    spark = get_spark("stage4-model", master="local[*]", driver_memory="6g",
                      shuffle_partitions=24)

    feats = spark.read.parquet(SILVER)
    z_cols = [f"z_{c}" for c in SIGNALS]
    key = ["bfo1", "bfo2", "ced1", "cfo1", "cso1", "bed1", "bed2"]
    roll_cols = [f"roll_std_{c}" for c in key]

    # ---------- нормировка локального разброса по «нормальному» префиксу ----------
    nominal = feats.filter(F.col("timestamp") < F.lit(NOMINAL_END))
    base_row = nominal.agg(
        *[F.mean(c).alias(f"m_{c}") for c in roll_cols],
        *[F.stddev_pop(c).alias(f"s_{c}") for c in roll_cols],
    ).collect()[0].asDict()
    roll_z = {}
    for c in roll_cols:
        m = float(base_row[f"m_{c}"] or 0.0)
        s = float(base_row[f"s_{c}"] or 1.0) or 1.0
        roll_z[c] = (F.abs(F.col(c) - F.lit(m)) / F.lit(s))

    # Детектор A: максимальное отклонение по каналам (спайки видны в одном канале,
    # поэтому max точнее, чем среднее квадратичное).
    score_expr = F.greatest(
        *[F.abs(F.col(c)) for c in z_cols],
        *[roll_z[c] for c in roll_cols],
    )
    scored = feats.select("timestamp", "y", "category", score_expr.alias("score"))

    train = scored.filter(F.col("timestamp") < F.lit(NOMINAL_END))
    test = scored.filter(F.col("timestamp") >= F.lit(NOMINAL_END))

    t = time.time()
    threshold = train.approxQuantile("score", [0.999], 0.001)[0]
    t_threshold = time.time() - t

    t = time.time()
    pdf = scored.select("timestamp", "y", "category", "score").toPandas()
    t_collect = time.time() - t

    # ---------- Isolation Forest (если доступен) ----------
    if_result = None
    try:
        from pyspark.ml.feature import VectorAssembler
        from pyspark.ml.outlier import IsolationForest

        t = time.time()
        assembler = VectorAssembler(inputCols=z_cols, outputCol="features")
        train_ml = assembler.transform(feats.filter(F.col("timestamp") < F.lit(NOMINAL_END)))
        iforest = IsolationForest(featuresCol="features", contamination=0.038,
                                  numTrees=50, maxSamples=100_000, seed=42)
        model = iforest.fit(train_ml)
        preds = model.transform(assembler.transform(feats)) \
                     .select("timestamp", "y", "prediction").toPandas()
        t_iforest = time.time() - t
        if_result = {
            "model": "IsolationForest(numTrees=50, maxSamples=100000, contamination=0.038)",
            "seconds": round(t_iforest, 2),
            "test": metrics_at(preds["y"].to_numpy().astype(np.int8),
                               preds["prediction"].to_numpy().astype(np.int8)),
        }
    except Exception as exc:  # noqa: BLE001
        if_result = {"model": "IsolationForest", "skipped": str(exc)[:300]}

    spark.stop()

    # ---------------- оценка статистического детектора ----------------
    y = pdf["y"].to_numpy().astype(np.int8)
    score = pdf["score"].to_numpy()
    ts = pdf["timestamp"].to_numpy()
    split = ts < np.datetime64(NOMINAL_END.replace(" ", "T"))
    y_test, score_test = y[~split], score[~split]
    pred_test = (score_test >= threshold).astype(np.int8)

    m = metrics_at(y_test, pred_test)
    auc = pr_auc(y_test, score_test)
    bf1 = best_f1(y_test, score_test)
    segs = load_segments()
    ts_sec = ts.astype("datetime64[s]").astype("int64")
    seg = segment_metrics(ts_sec[~split], pred_test, segs)
    pred_best = (score_test >= bf1.get("threshold", threshold)).astype(np.int8)
    seg_best = segment_metrics(ts_sec[~split], pred_best, segs)

    report = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "train": {"rows": int(split.sum()), "until": NOMINAL_END,
                  "anomalies": int(y[split].sum())},
        "test": {"rows": int((~split).sum()), "anomalies": int(y_test.sum()),
                 "anomaly_share_pct": round(100 * y_test.mean(), 4)},
        "detector_a": {
            "name": "RMS z-score по 17 каналам",
            "threshold": round(float(threshold), 4),
            "threshold_rule": "99,9-й перцентиль распределения на норме",
            **m,
            "pr_auc": round(auc, 4),
            "baseline_pr_auc_random": round(float(y_test.mean()), 4),
        },
        "best_f1": {k: (round(v, 4) if isinstance(v, float) else v) for k, v in bf1.items()},
        "segments": seg,
        "segments_at_best_f1": seg_best,
        "isolation_forest": if_result,
        "timings": {"threshold_seconds": round(t_threshold, 2),
                    "collect_seconds": round(t_collect, 2),
                    "total_seconds": round(time.time() - t0, 2)},
        "artifacts": {"scores": "artifacts/scores.npz"},
    }

    # сохраняем оценки для графиков (сжато)
    np.savez_compressed(os.path.join(_env.ARTIFACTS_DIR, "scores.npz"),
                        timestamp=ts.astype("datetime64[s]").astype("int64"),
                        y=y, score=score.astype(np.float32),
                        split=split)

    out = os.path.join(_env.ARTIFACTS_DIR, "stage4_metrics.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    print(f"порог (99,9% нормы): {threshold:.3f}")
    print(f"тест: {report['test']['rows']:,} строк, аномалий {report['test']['anomalies']:,}")
    print(f"PR-AUC: {auc:.4f} (случайный уровень {y_test.mean():.4f})")
    print(f"F1: {m['f1']:.3f} | precision {m['precision']:.3f} | recall {m['recall']:.3f}")
    print(f"лучший F1 по порогу: {bf1['f1']:.3f} при {bf1.get('threshold', 0):.3f}")
    print(f"сегменты: поймано {seg['caught']} из {seg['segments']}, "
          f"медианная задержка {seg['delay_median_s']} c")
    if if_result and "test" in if_result:
        print(f"isolation forest: F1 {if_result['test']['f1']:.3f}, "
              f"PR-AUC не считается (нет непрерывной оценки)")
    return 0


if __name__ == "__main__":
    _env.finish(main())
