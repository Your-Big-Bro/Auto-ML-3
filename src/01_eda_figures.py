"""Этап 0-1: графики по профилю данных и по разметке аномалий.

Использует только artifacts/profile.json и dataset/metadata.csv -
тяжёлые данные не читаются, поэтому запуск занимает секунды.

Результат: figures/fig_00_*.png + artifacts/stage0_figures.json
"""
from __future__ import annotations

import csv
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: E402
import _style  # noqa: E402
from _style import BROWN, GRAY, GREEN, MAGENTA, PURPLE, RED, apply_style, save  # noqa: E402

import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402

TS = "%Y-%m-%d %H:%M:%S"


def load_profile() -> dict:
    with open(os.path.join(_env.ARTIFACTS_DIR, "profile.json"), encoding="utf-8") as fh:
        return json.load(fh)


def load_metadata() -> list[dict]:
    rows = []
    with open(os.path.join(_env.DATASET_DIR, "metadata.csv"), newline="", encoding="utf-8") as fh:
        for r in csv.DictReader(fh):
            rows.append({
                "start": datetime.strptime(r["start_time"], TS),
                "end": datetime.strptime(r["end_time"], TS),
                "root_cause": r["root_cause"],
                "category": int(r["category"]),
                "duration_s": int((datetime.strptime(r["end_time"], TS)
                                   - datetime.strptime(r["start_time"], TS)).total_seconds()),
            })
    return rows


def fig_categories(profile: dict, meta: list[dict]) -> str:
    cats = sorted(int(k) for k in profile["labels"]["segments_by_category"])
    segments = [profile["labels"]["segments_by_category"][str(c)] for c in cats]
    seconds = []
    for c in cats:
        seconds.append(sum(m["duration_s"] for m in meta if m["category"] == c))

    apply_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(13, 4.6))
    colors = [_style.CATEGORY_COLORS[i % len(_style.CATEGORY_COLORS)] for i in range(len(cats))]

    bars = ax1.bar([str(c) for c in cats], segments, color=colors, width=0.72)
    ax1.set_title("Сколько сегментов в каждой категории аномалии")
    ax1.set_xlabel("категория аномалии")
    ax1.set_ylabel("число сегментов")
    ax1.bar_label(bars, fontsize=9, color=GRAY)
    ax1.set_ylim(0, max(segments) * 1.18)

    bars2 = ax2.bar([str(c) for c in cats], [s / 60 for s in seconds], color=colors, width=0.72)
    ax2.set_title("Суммарная длительность по категориям")
    ax2.set_xlabel("категория аномалии")
    ax2.set_ylabel("минут в аномалии")
    ax2.bar_label(bars2, fmt="%.0f", fontsize=8, color=GRAY)
    ax2.set_ylim(0, max(seconds) / 60 * 1.18)

    fig.suptitle("CATS: распределение 200 аномалий по категориям", fontsize=14, fontweight="bold")
    fig.subplots_adjust(top=0.80)
    return save(fig, "fig_00_categories")


def fig_timeline(profile: dict, meta: list[dict]) -> str:
    apply_style()
    fig, ax = plt.subplots(figsize=(13, 4.2))
    ax.set_facecolor("#FAFAFA")

    nominal_end = datetime.strptime(profile["timeline"]["nominal_prefix_until"], TS)
    start = datetime.strptime(profile["timeline"]["first"], TS)
    end = datetime.strptime(profile["timeline"]["last"], TS)

    ax.axvspan(start, nominal_end, color=GREEN, alpha=0.10)
    ax.axvspan(nominal_end, end, color=RED, alpha=0.05)
    ax.text(start + (nominal_end - start) * 0.05, 1.04,
            "норма - обучение",
            color=GREEN, fontsize=10, va="bottom", ha="left")
    ax.text(end - (end - nominal_end) * 0.01, 1.04,
            "норма + аномалии - проверка",
            color=RED, fontsize=10, va="bottom", ha="right")

    for m in meta:
        height = m["duration_s"] / 5000
        ax.axvspan(m["start"], m["end"], ymin=0.12, ymax=0.12 + 0.8 * height,
                   color=RED, alpha=0.75, linewidth=0)

    ax.set_ylim(0, 1.1)
    ax.set_yticks([])
    ax.set_title("Календарь аномалий: 200 сегментов за 57,9 суток")
    ax.set_xlabel("время (2023 год)")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m"))
    ax.xaxis.set_major_locator(mdates.DayLocator(interval=5))
    ax.grid(axis="y", visible=False)
    fig.suptitle("CATS: когда происходят аномалии", fontsize=14, fontweight="bold")
    return save(fig, "fig_00_timeline")


def fig_signal_ranges(profile: dict) -> str:
    signals = profile["signals"]
    names = list(signals)
    spans = [signals[n]["max"] - signals[n]["min"] for n in names]
    order = sorted(range(len(names)), key=lambda i: spans[i], reverse=True)
    names = [names[i] for i in order]
    spans = [spans[i] for i in order]
    stds = [signals[n]["std"] for n in names]
    means_abs = [abs(signals[n]["mean"]) for n in names]

    apply_style()
    fig, ax = plt.subplots(figsize=(11, 5.2))
    y = range(len(names))
    ax.barh(list(y), spans, color=PURPLE, alpha=0.85, height=0.6, label="размах (max - min)")
    ax.barh(list(y), stds, color=GREEN, alpha=0.9, height=0.28, label="ст. отклонение")
    ax.set_yticks(list(y))
    ax.set_yticklabels(names, fontsize=9)
    ax.invert_yaxis()
    ax.set_xscale("symlog", linthresh=1)
    ax.set_xlabel("значение сигнала (симлогарифмическая шкала)")
    ax.set_title("Разброс сигналов: где живут выбросы")
    ax.legend(loc="lower right")
    for i, (s, m) in enumerate(zip(spans, means_abs)):
        ax.text(s * 1.1, i, f"{s:,.0f}", va="center", fontsize=8, color=GRAY)
    return save(fig, "fig_00_signal_ranges")


def fig_class_balance(profile: dict) -> str:
    labels = profile["labels"]
    nominal = profile["shape"]["rows"] - labels["anomaly_rows_in_csv"]
    anomaly = labels["anomaly_rows_in_csv"]

    apply_style()
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(11, 3.8),
                                   gridspec_kw={"width_ratios": [1, 1.6]})
    ax1.pie([nominal, anomaly], labels=["норма", "аномалия"],
            colors=[GREEN, RED], autopct=lambda p: f"{p:.2f}%",
            startangle=90, wedgeprops={"edgecolor": "white", "linewidth": 1.5},
            textprops={"fontsize": 10})
    ax1.set_title("Дисбаланс классов")

    cats = sorted(int(k) for k in labels["category_rows_in_csv"] if k != "0")
    vals = [labels["category_rows_in_csv"][str(c)] for c in cats]
    ax2.bar([str(c) for c in cats], vals,
            color=[_style.CATEGORY_COLORS[i % len(_style.CATEGORY_COLORS)] for i in range(len(cats))],
            width=0.7)
    ax2.set_title("Аномальные секунды по категориям")
    ax2.set_xlabel("категория")
    ax2.set_ylabel("секунд")
    fig.suptitle("CATS: 3,80 % данных - аномалии", fontsize=14, fontweight="bold")
    fig.subplots_adjust(top=0.80)
    return save(fig, "fig_00_class_balance")


def main() -> int:
    profile = load_profile()
    meta = load_metadata()
    figs = [fig_categories(profile, meta), fig_timeline(profile, meta),
            fig_signal_ranges(profile), fig_class_balance(profile)]

    summary = {
        "generated_at": datetime.now().strftime(TS),
        "figures": [os.path.relpath(f, _env.PROJECT_ROOT) for f in figs],
        "segments": len(meta),
        "colors_used": [GREEN, PURPLE, RED, MAGENTA, BROWN, GRAY],
        "palette_violations": _style.validate_palette(),
    }
    with open(os.path.join(_env.ARTIFACTS_DIR, "stage0_figures.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)

    for f in figs:
        print("сохранено:", os.path.relpath(f, _env.PROJECT_ROOT))
    print("нарушения палитры:", summary["palette_violations"] or "нет")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

