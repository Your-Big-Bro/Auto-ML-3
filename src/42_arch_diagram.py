"""Схема архитектуры пайплайна (для отчёта и презентации).

Рисуется через matplotlib. Палитра проекта: синий и жёлтый не используются.
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: E402
import _style  # noqa: E402
from _style import BROWN, GRAY, GREEN, MAGENTA, PURPLE, apply_style, save  # noqa: E402

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402


def box(ax, x, y, w, h, title, subtitle, color):
    ax.add_patch(FancyBboxPatch((x, y), w, h,
                                boxstyle="round,pad=0.02,rounding_size=0.05",
                                linewidth=1.6, edgecolor=color,
                                facecolor=color + "16"))
    ax.text(x + w / 2, y + h * 0.66, title, ha="center", va="center",
            fontsize=11.5, fontweight="bold", color=color)
    ax.text(x + w / 2, y + h * 0.28, subtitle, ha="center", va="center",
            fontsize=8.5, color="#424242")


def arrow(ax, x1, y1, x2, y2):
    ax.add_patch(FancyArrowPatch((x1, y1), (x2, y2), arrowstyle="-|>",
                                 mutation_scale=15, linewidth=1.5, color=GRAY))


def main() -> int:
    apply_style()
    fig, ax = plt.subplots(figsize=(13.5, 6.6))
    ax.set_xlim(0, 13.5)
    ax.set_ylim(0, 6.6)
    ax.axis("off")

    # верхний ряд: данные и хранилище
    box(ax, 0.25, 4.55, 2.30, 1.30, "CSV", "1,4 ГБ · 5 млн строк", BROWN)
    box(ax, 3.05, 4.55, 2.75, 1.30, "Spark: чтение", "явная схема · FAILFAST\n0 пропусков", PURPLE)
    box(ax, 6.30, 4.55, 2.75, 1.30, "Bronze: Parquet", "zstd ×2,9\n58 партиций по дате", PURPLE)
    box(ax, 9.55, 4.55, 3.20, 1.30, "Silver: признаки", "38 признаков\nокно 5 минут", MAGENTA)

    # нижний ряд: модель и результат
    box(ax, 6.30, 2.35, 2.75, 1.30, "Детектор", "max отклонения\nпорог по норме", GREEN)
    box(ax, 9.55, 2.35, 3.20, 1.30, "Результат", "PR-AUC 0,287\n200/200 сегментов", MAGENTA)

    arrow(ax, 2.55, 5.20, 3.05, 5.20)
    arrow(ax, 5.80, 5.20, 6.30, 5.20)
    arrow(ax, 9.05, 5.20, 9.55, 5.20)
    arrow(ax, 11.15, 4.55, 11.15, 3.65)
    arrow(ax, 9.05, 3.00, 9.55, 3.00)

    ax.text(0.25, 1.75, "Обучение", fontsize=11, fontweight="bold", color=GREEN)
    ax.text(0.25, 1.35, "μ, σ и порог считаются только по первым 1 000 000 с - "
                        "там нет ни одной аномалии", fontsize=9.5, color="#424242")
    ax.text(0.25, 0.75, "Оценка", fontsize=11, fontweight="bold", color=MAGENTA)
    ax.text(0.25, 0.35, "на остальных 4 000 000 с (3,80 % аномалий): PR-AUC, F1, "
                        "сегментная полнота и задержка", fontsize=9.5, color="#424242")

    ax.set_title("Архитектура пайплайна: от сырого CSV до метрик", fontsize=15,
                 fontweight="bold", pad=14)
    path = save(fig, "fig_05_architecture")
    print("сохранено:", os.path.relpath(path, _env.PROJECT_ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

