"""Этап 3: признаки для детекции аномалий.

Идея: модель должна знать три вещи о каждом сигнале -
  1) текущее значение (raw),
  2) насколько оно отклоняется от «нормального» профиля (z-score по префиксу),
  3) как ведёт себя локальное окно (среднее и разброс за последние 5 минут).

Базовые статистики считаются ТОЛЬКО по первым 1 000 000 секунд (там нет
аномалий) - это честный сценарий novelty detection.

Что пишется:
  * artifacts/features_baseline.json - средние/стандартные отклонения по норме;
  * lake/silver/cats_features        - Parquet с признаками (партиции по дате);
  * artifacts/stage3_features.json   - метрики этапа, список признаков, DAG.

Запуск: python src\\30_features.py
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: E402
from _spark import get_spark  # noqa: E402

from pyspark.sql import Window  # noqa: E402
from pyspark.sql import functions as F  # noqa: E402

SIGNALS = ["aimp", "amud", "arnd", "asin1", "asin2", "adbr", "adfl",
           "bed1", "bed2", "bfo1", "bfo2", "bso1", "bso2", "bso3",
           "ced1", "cfo1", "cso1"]

# каналы, по которым смотрим локальное окно и производную
KEY = ["bfo1", "bfo2", "ced1", "cfo1", "cso1", "bed1", "bed2"]

NOMINAL_END = "2023-01-12 13:46:41"   # сразу после 1 000 000-й секунды
WINDOW = 300                          # 5 минут при 1 Гц

BRONZE = os.path.join(_env.PATHS["spark_lake_dir"], "bronze", "cats_parquet_by_date")
SILVER = os.path.join(_env.PATHS["spark_lake_dir"], "silver", "cats_features")


def main() -> int:
    t0 = time.time()
    spark = get_spark("stage3-features", master="local[*]", driver_memory="6g",
                      shuffle_partitions=24)

    df = spark.read.parquet(BRONZE)

    # ---------- 1. базовые статистики по «нормальному» префиксу ----------
    t = time.time()
    nominal = df.filter(F.col("timestamp") < F.lit(NOMINAL_END))
    baseline_row = nominal.agg(
        *[F.mean(c).alias(f"mean_{c}") for c in SIGNALS],
        *[F.stddev_pop(c).alias(f"std_{c}") for c in SIGNALS],
    ).collect()[0].asDict()

    baseline = {c: {"mean": float(baseline_row[f"mean_{c}"]),
                    "std": float(baseline_row[f"std_{c}"] or 1e-9)} for c in SIGNALS}
    t_baseline = time.time() - t

    with open(os.path.join(_env.ARTIFACTS_DIR, "features_baseline.json"), "w", encoding="utf-8") as fh:
        json.dump({"nominal_until": NOMINAL_END, "signals": baseline}, fh,
                  ensure_ascii=False, indent=2)

    # ---------- 2. признаки ----------
    t = time.time()
    feat = df
    for c in SIGNALS:
        m, s = baseline[c]["mean"], baseline[c]["std"]
        feat = feat.withColumn(f"z_{c}", (F.col(c) - F.lit(m)) / F.lit(s))

    w = Window.partitionBy("date").orderBy("timestamp").rowsBetween(-WINDOW + 1, 0)
    w_ord = Window.partitionBy("date").orderBy("timestamp")
    for c in KEY:
        feat = (feat
                .withColumn(f"roll_mean_{c}", F.avg(c).over(w))
                .withColumn(f"roll_std_{c}", F.stddev_pop(c).over(w))
                .withColumn(f"diff_{c}", F.col(c) - F.lag(c, 1).over(w_ord)))

    feature_cols = ([f"z_{c}" for c in SIGNALS]
                    + [f"roll_mean_{c}" for c in KEY]
                    + [f"roll_std_{c}" for c in KEY]
                    + [f"diff_{c}" for c in KEY])
    # NaN/Inf в признаках (первые строки окна, нулевой std) → 0
    for c in feature_cols:
        feat = feat.withColumn(c, F.when(F.col(c).isNull() | F.isnan(F.col(c)), 0.0)
                               .otherwise(F.col(c)))

    out_cols = (["timestamp", "date", "y", "category"]
                + SIGNALS + feature_cols)
    silver = feat.select(*out_cols).cache()
    rows = silver.count()
    t_features = time.time() - t

    # ---------- 3. запись ----------
    if os.path.isdir(SILVER):
        shutil.rmtree(SILVER)
    t = time.time()
    (silver.repartition("date")
     .write.mode("overwrite")
     .option("compression", "zstd")
     .partitionBy("date")
     .parquet(SILVER))
    t_write = time.time() - t

    # ---------- 4. DAG ----------
    dag_lines = silver._jdf.queryExecution().toString().splitlines()[:400]
    plan_simple = silver._jdf.queryExecution().executedPlan().toString().splitlines()[:200]
    silver.unpersist()

    spark.stop()

    stage = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "rows": rows,
        "baseline": {"computed_on": NOMINAL_END, "seconds": round(t_baseline, 2)},
        "features": {
            "count": len(feature_cols),
            "names": feature_cols,
            "window_rows": WINDOW,
            "key_channels": KEY,
        },
        "timings": {"baseline_seconds": round(t_baseline, 2),
                    "features_seconds": round(t_features, 2),
                    "write_seconds": round(t_write, 2),
                    "total_seconds": round(time.time() - t0, 2)},
        "output": {"path": os.path.relpath(SILVER, _env.PROJECT_ROOT).replace("\\", "/"),
                   "files": sum(1 for r, _d, fs in os.walk(SILVER) for f in fs if f.endswith(".parquet"))},
        "dag": {"logical_plan_tail": dag_lines[-40:], "physical_plan_head": plan_simple[:30]},
    }

    out = os.path.join(_env.ARTIFACTS_DIR, "stage3_features.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(stage, fh, ensure_ascii=False, indent=2)

    print(f"строк: {rows:,} | признаков: {len(feature_cols)}")
    print(f"базовые статистики: {t_baseline:.1f} c | признаки: {t_features:.1f} c | "
          f"запись: {t_write:.1f} c")
    print(f"серебряный слой: {os.path.relpath(SILVER, _env.PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    _env.finish(main())
