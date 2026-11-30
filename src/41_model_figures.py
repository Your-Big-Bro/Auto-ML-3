"""Этап 4: графики по метрикам детектора.

Читает artifacts/stage4_metrics.json и artifacts/scores.npz:
  * распределение оценок «норма vs аномалия»;
  * PR-кривая с отметкой PR-AUC;
  * матрица ошибок при строгом пороге;
  * карта срабатываний по времени.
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

import matplotlib.dates as mdates  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402


def load():
    with open(os.path.join(_env.ARTIFACTS_DIR, "stage4_metrics.json"), encoding="utf-8") as fh:
        metrics = json.load(fh)
    with np.load(os.path.join(_env.ARTIFACTS_DIR, "scores.npz")) as z:
        data = {k: z[k] for k in z.files}
    return metrics, data


def fig_distribution(metrics: dict, data: dict) -> str:
    score = data["score"]
    y = data["y"]
    split = data["split"]
    thr = metrics["detector_a"]["threshold"]

    apply_style()
    fig, ax = plt.subplots(figsize=(10, 4.6))
    bins = np.linspace(0, np.quantile(score[~split], 0.99995), 120)
    ax.hist(score[(~split) & (y == 0)], bins=bins, color=GREEN, alpha=0.75,
            label="норма (тест)", log=True)
    ax.hist(score[(~split) & (y == 1)], bins=bins, color=RED, alpha=0.75,
            label="аномалии (тест)", log=True)
    ax.axvline(thr, color=BROWN, linestyle="--", linewidth=1.6,
               label=f"порог {thr:.2f} (99,9 % нормы)")
    ax.set_xlabel("оценка аномальности (максимум отклонения по каналам)")
    ax.set_ylabel("секунд (лог. шкала)")
    ax.set_title("Распределение оценок: норма против аномалий")
    ax.legend(loc="upper right")
    return save(fig, "fig_04_score_distribution")


def fig_pr_curve(metrics: dict, data: dict) -> str:
    score = data["score"][~data["split"]]
    y = data["y"][~data["split"]]
    order = np.argsort(-score)
    yy = y[order]
    tp = np.cumsum(yy)
    fp = np.cumsum(1 - yy)
    precision = tp / np.maximum(tp + fp, 1)
    recall = tp / max(yy.sum(), 1)
    auc = metrics["detector_a"]["pr_auc"]
    base = metrics["detector_a"]["baseline_pr_auc_random"]

    apply_style()
    fig, ax = plt.subplots(figsize=(7.5, 5))
    ax.plot(recall, precision, color=PURPLE, linewidth=2.2, label=f"детектор (PR-AUC {auc:.3f})")
    ax.axhline(base, color=BROWN, linestyle="--", linewidth=1.4,
               label=f"случайный уровень ({base:.3f})")
    ax.set_xlabel("полнота (recall)")
    ax.set_ylabel("точность (precision)")
    ax.set_title("PR-кривая на тестовом отрезке")
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1.02)
    ax.legend(loc="upper right")
    return save(fig, "fig_04_pr_curve")


def fig_confusion(metrics: dict) -> str:
    m = metrics["detector_a"]
    matrix = np.array([[m["tn"], m["fp"]], [m["fn"], m["tp"]]], dtype=float)
    share = matrix / matrix.sum()

    apply_style()
    fig, ax = plt.subplots(figsize=(6, 4.8))
    ax.imshow(share, cmap="Greens", vmin=0, vmax=1)
    for i in range(2):
        for j in range(2):
            ax.text(j, i, f"{int(matrix[i, j]):,}\n({share[i, j] * 100:.2f} %)",
                    ha="center", va="center", fontsize=12,
                    color="white" if share[i, j] > 0.5 else "#212121")
    ax.set_xticks([0, 1], ["предсказано: норма", "предсказано: аномалия"])
    ax.set_yticks([0, 1], ["факт: норма", "факт: аномалия"])
    ax.set_title(f"Матрица ошибок при пороге {m['threshold']:.2f}\n"
                 f"F1 {m['f1']:.3f} · precision {m['precision']:.3f} · recall {m['recall']:.3f}")
    ax.grid(False)
    return save(fig, "fig_04_confusion")


def fig_timeline(metrics: dict, data: dict) -> str:
    ts = data["timestamp"].astype("datetime64[s]")
    score = data["score"]
    split = data["split"]
    thr = metrics["detector_a"]["threshold"]

    apply_style()
    fig, ax = plt.subplots(figsize=(13, 4.4))
    ax.plot(ts[~split], np.clip(score[~split], 0, 60), color=GRAY, linewidth=0.35,
            label="оценка аномальности")
    hit = (~split) & (score >= thr)
    ax.scatter(ts[hit], np.clip(score[hit], 0, 60), s=2, color=RED,
               label="срабатывание", zorder=3)
    ax.axhline(thr, color=BROWN, linestyle="--", linewidth=1.2)
    ax.set_ylabel("оценка (обрезана на 60)")
    ax.set_title("Срабатывания детектора во времени")
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%d.%m"))
    ax.legend(loc="upper right", markerscale=3)
    return save(fig, "fig_04_timeline")


def fig_segments(metrics: dict) -> str:
    strict = metrics["segments"]
    best = metrics["segments_at_best_f1"]

    apply_style()
    fig, ax = plt.subplots(figsize=(8, 4.4))
    labels = ["строгий порог\n(99,9 % нормы)", "порог лучшего F1"]
    caught = [strict["caught"], best["caught"]]
    total = strict["segments"]
    ax.bar(labels, [total, total], color="#EDE7E4", width=0.55, label="всего сегментов")
    bars = ax.bar(labels, caught, color=[MAGENTA, PURPLE], width=0.55, label="поймано")
    for b, c in zip(bars, caught):
        ax.text(b.get_x() + b.get_width() / 2, c + 4, f"{c} из {total}\n({100 * c / total:.0f} %)",
                ha="center", fontsize=10, color=GRAY)
    ax.set_ylim(0, total * 1.2)
    ax.set_ylabel("аномальных сегментов")
    ax.set_title("Сегментная полнота: сколько аномалий обнаружено")
    ax.legend(loc="upper left")
    return save(fig, "fig_04_segments")


def main() -> int:
    metrics, data = load()
    figs = [fig_distribution(metrics, data), fig_pr_curve(metrics, data),
            fig_confusion(metrics), fig_timeline(metrics, data), fig_segments(metrics)]
    summary = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "figures": [os.path.relpath(f, _env.PROJECT_ROOT) for f in figs],
        "palette_violations": _style.validate_palette(),
    }
    with open(os.path.join(_env.ARTIFACTS_DIR, "stage4_figures.json"), "w", encoding="utf-8") as fh:
        json.dump(summary, fh, ensure_ascii=False, indent=2)
    for f in figs:
        print("сохранено:", os.path.relpath(f, _env.PROJECT_ROOT))
    print("нарушения палитры:", summary["palette_violations"] or "нет")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
