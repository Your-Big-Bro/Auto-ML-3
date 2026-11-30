"""Этап 2: графики по результатам ETL (CSV → Parquet).

Читает artifacts/stage2_etl.json и рисует:
  * сравнение объёмов CSV / Parquet-flat / Parquet-by-date + коэффициент сжатия;
  * строк на партицию по дням (равномерность);
  * время операций.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: E402
import _style  # noqa: E402
from _style import BROWN, GRAY, GREEN, MAGENTA, PURPLE, RED, apply_style, save  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402


def load() -> dict:
    with open(os.path.join(_env.ARTIFACTS_DIR, "stage2_etl.json"), encoding="utf-8") as fh:
        return json.load(fh)


def fig_sizes(d: dict) -> str:
    labels = ["CSV\n(сырой)", "Parquet flat\n(zstd)", "Parquet по датам\n(zstd)"]
    values = [d["source"]["csv_mib"], d["outputs"]["flat"]["mib"], d["outputs"]["by_date"]["mib"]]
    colors = [BROWN, GREEN, PURPLE]

    apply_style()
    fig, ax = plt.subplots(figsize=(9, 4.6))
    bars = ax.bar(labels, values, color=colors, width=0.55)
    ax.bar_label(bars, fmt="%.0f МиБ", fontsize=10, color=GRAY)
    ax.set_ylabel("объём, МиБ")
    ax.set_title("CSV против Parquet: сжатие zstd")
    ax.set_ylim(0, max(values) * 1.15)

    ratio_flat = d["outputs"]["flat"]["compression_ratio_vs_csv"]
    ratio_parted = d["outputs"]["by_date"]["compression_ratio_vs_csv"]
    ax.text(1, values[1] * 0.5, f"×{ratio_flat}", ha="center", fontsize=14,
            fontweight="bold", color="white")
    ax.text(2, values[2] * 0.5, f"×{ratio_parted}", ha="center", fontsize=14,
            fontweight="bold", color="white")
    return save(fig, "fig_02_sizes")


def fig_partitions(d: dict) -> str:
    days = [x[0] for x in d["rows_per_day"]]
    counts = [x[1] for x in d["rows_per_day"]]
    xs = list(range(len(days)))

    apply_style()
    fig, ax = plt.subplots(figsize=(12, 4.4))
    ax.bar(xs, counts, color=GREEN, width=0.85)
    ax.set_title(f"Строк на партицию: {len(days)} партиций, "
                 f"от {min(counts):,} до {max(counts):,} строк")
    ax.set_xlabel("партиция по дате (последовательность дней)")
    ax.set_ylabel("строк")
    step = max(len(days) // 8, 1)
    ax.set_xticks(xs[::step])
    ax.set_xticklabels([days[i][5:] for i in xs[::step]], rotation=0)
    ax.set_ylim(min(counts) * 0.9, max(counts) * 1.04)
    return save(fig, "fig_02_partitions")


def fig_timings(d: dict) -> str:
    tt = d["timings"]
    labels = ["чтение CSV", "запись flat", "запись по датам", "обратное чтение"]
    values = [tt["read_csv_seconds"], tt["write_flat_seconds"],
              tt["write_by_date_seconds"], tt["readback_seconds"]]
    colors = [BROWN, MAGENTA, PURPLE, RED]

    apply_style()
    fig, ax = plt.subplots(figsize=(9, 4.4))
    bars = ax.bar(labels, values, color=colors, width=0.55)
    ax.bar_label(bars, fmt="%.1f c", fontsize=10, color=GRAY)
    ax.set_ylabel("секунды")
    ax.set_title("Время операций ETL на 5 млн строк (local[*], 12 ядер)")
    ax.tick_params(axis="x", labelsize=9)
    ax.set_ylim(0, max(values) * 1.2)
    return save(fig, "fig_02_timings")


def main() -> int:
    d = load()
    figs = [fig_sizes(d), fig_partitions(d), fig_timings(d)]
    summary = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "figures": [os.path.relpath(f, _env.PROJECT_ROOT) for f in figs],
        "palette_violations": _style.validate_palette(),
    }
    with open(os.path.join(_env.ARTIFACTS_DIR, "stage2_figures.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
    for f in figs:
        print("сохранено:", os.path.relpath(f, _env.PROJECT_ROOT))
    print("нарушения палитры:", summary["palette_violations"] or "нет")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
