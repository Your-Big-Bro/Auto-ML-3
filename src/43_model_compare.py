"""Этап 4 (дополнение): сравнение детекторов на scikit-learn.

Скрипт нужен, чтобы не ограничиваться одним статистическим детектором и
сравнить его с классическими алгоритмами поиска выбросов. Обучение - по-прежнему
только на нормальном префиксе (первые 1 000 000 секунд).

Сравниваются:
  * max |z| (наш детектор из src/40_model.py);
  * IsolationForest (scikit-learn);
  * LocalOutlierFactor (novelty=True, scikit-learn).

Объём: берём стратифицированную подвыборку, чтобы уложиться в память:
  обучение - 150 000 нормальных точек, тест - 150 000 точек с аномалиями.

Результат: artifacts/model_compare.json, figures/fig_04_compare.png
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: E402
import _style  # noqa: E402
from _style import BROWN, GRAY, GREEN, MAGENTA, PURPLE, apply_style, save  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pyarrow.dataset as ds  # noqa: E402
from sklearn.ensemble import IsolationForest  # noqa: E402
from sklearn.metrics import average_precision_score  # noqa: E402
from sklearn.neighbors import LocalOutlierFactor  # noqa: E402

SIGNALS = ["aimp", "amud", "arnd", "asin1", "asin2", "adbr", "adfl",
           "bed1", "bed2", "bfo1", "bfo2", "bso1", "bso2", "bso3",
           "ced1", "cfo1", "cso1"]
KEY = ["bfo1", "bfo2", "ced1", "cfo1", "cso1", "bed1", "bed2"]
Z_COLS = [f"z_{c}" for c in SIGNALS]
ROLL_COLS = [f"roll_std_{c}" for c in KEY]

SILVER = os.path.join(_env.PATHS["spark_lake_dir"], "silver", "cats_features")
NOMINAL_END = np.datetime64("2023-01-12T13:46:41")

N_TRAIN = 150_000
N_TEST = 150_000
SEED = 42


def load_arrays():
    dataset = ds.dataset(SILVER, format="parquet", partitioning="hive")
    cols = ["timestamp", "y"] + Z_COLS + ROLL_COLS
    table = dataset.to_table(columns=cols)
    data = {name: table.column(name).to_numpy(zero_copy_only=False) for name in cols}
    ts = data["timestamp"].astype("datetime64[s]")
    return ts, data


def best_f1(y: np.ndarray, score: np.ndarray, steps: int = 120) -> dict:
    qs = np.quantile(score, np.linspace(0.5, 0.9999, steps))
    best = {"f1": -1.0}
    for q in np.unique(qs):
        pred = score >= q
        tp = int(np.sum(pred & (y == 1)))
        fp = int(np.sum(pred & (y == 0)))
        fn = int(np.sum(~pred & (y == 1)))
        precision = tp / (tp + fp) if tp + fp else 0.0
        recall = tp / (tp + fn) if tp + fn else 0.0
        f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
        if f1 > best["f1"]:
            best = {"f1": round(f1, 4), "precision": round(precision, 4),
                    "recall": round(recall, 4), "threshold": float(q)}
    return best


def main() -> int:
    t0 = time.time()
    rng = np.random.default_rng(SEED)
    ts, data = load_arrays()
    y = data["y"].astype(np.int8)
    nominal_mask = ts < NOMINAL_END

    features = np.column_stack([data[c] for c in Z_COLS + ROLL_COLS]).astype(np.float32)
    features = np.nan_to_num(features, nan=0.0, posinf=0.0, neginf=0.0)

    # наш детектор: максимум |z| по 17 каналам и нормированный локальный разброс
    z = features[:, :len(Z_COLS)]
    roll = features[:, len(Z_COLS):]
    roll_std = np.std(roll[nominal_mask], axis=0) + 1e-9
    score_ours = np.maximum(np.max(np.abs(z), axis=1),
                            np.max(np.abs(roll) / roll_std, axis=1))

    nominal_idx = np.flatnonzero(nominal_mask)
    test_idx = np.flatnonzero(~nominal_mask)
    train_sel = rng.choice(nominal_idx, size=min(N_TRAIN, nominal_idx.size), replace=False)
    test_sel = rng.choice(test_idx, size=min(N_TEST, test_idx.size), replace=False)

    X_train, X_test = features[train_sel], features[test_sel]
    y_test = y[test_sel]

    results = {}

    ap = average_precision_score(y_test, score_ours[test_sel])
    results["max_abs_z"] = {"pr_auc": round(float(ap), 4), "seconds": 0.0,
                            **best_f1(y_test, score_ours[test_sel])}

    t = time.time()
    iso = IsolationForest(n_estimators=150, contamination=0.038, random_state=SEED, n_jobs=-1)
    iso.fit(X_train)
    s_iso = -iso.score_samples(X_test)
    iso_secs = time.time() - t
    results["isolation_forest"] = {
        "pr_auc": round(float(average_precision_score(y_test, s_iso)), 4),
        "seconds": round(iso_secs, 1), **best_f1(y_test, s_iso),
    }

    t = time.time()
    lof = LocalOutlierFactor(n_neighbors=20, novelty=True, contamination=0.038, n_jobs=-1)
    lof.fit(X_train[:60_000])
    s_lof = -lof.score_samples(X_test)
    lof_secs = time.time() - t
    results["lof"] = {
        "pr_auc": round(float(average_precision_score(y_test, s_lof)), 4),
        "seconds": round(lof_secs, 1), **best_f1(y_test, s_lof),
    }

    # график сравнения
    apply_style()
    fig, ax = plt.subplots(figsize=(9, 4.6))
    names = ["max |z|\n(наш детектор)", "IsolationForest", "LOF"]
    keys = ["max_abs_z", "isolation_forest", "lof"]
    aucs = [results[k]["pr_auc"] for k in keys]
    f1s = [results[k]["f1"] for k in keys]
    x = np.arange(len(keys))
    ax.bar(x - 0.2, aucs, width=0.38, color=GREEN, label="PR-AUC")
    ax.bar(x + 0.2, f1s, width=0.38, color=PURPLE, label="лучший F1")
    for i, (a, f) in enumerate(zip(aucs, f1s)):
        ax.text(i - 0.2, a + 0.008, f"{a:.3f}", ha="center", fontsize=9, color=GRAY)
        ax.text(i + 0.2, f + 0.008, f"{f:.3f}", ha="center", fontsize=9, color=GRAY)
    ax.axhline(float(y_test.mean()), color=BROWN, linestyle="--", linewidth=1.2,
               label=f"случайный уровень ({y_test.mean():.3f})")
    ax.set_xticks(x, names)
    ax.set_ylim(0, 1)
    ax.set_ylabel("значение метрики")
    ax.set_title("Сравнение детекторов на подвыборке 150 000 точек")
    ax.legend(loc="upper right")
    fig_path = save(fig, "fig_04_compare")

    report = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "sample": {"train_nominal": int(train_sel.size), "test": int(test_sel.size),
                   "test_anomaly_share_pct": round(100 * float(y_test.mean()), 3)},
        "detectors": results,
        "figure": os.path.relpath(fig_path, _env.PROJECT_ROOT).replace("\\", "/"),
        "total_seconds": round(time.time() - t0, 1),
    }
    out = os.path.join(_env.ARTIFACTS_DIR, "model_compare.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    for k in keys:
        r = results[k]
        print(f"{k:18s} PR-AUC {r['pr_auc']:.3f} | лучший F1 {r['f1']:.3f} | {r['seconds']} c")
    print("итого:", report["total_seconds"], "c")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
