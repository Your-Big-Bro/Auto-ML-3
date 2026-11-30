"""Оформление графиков: палитра проекта и настройки matplotlib.

ЖЁСТКОЕ ОГРАНИЧЕНИЕ ЗАКАЗЧИКА: синий и жёлтый цвета не используются нигде.
Палитра проверяется программно в validate_palette().
"""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: E402,F401  — настраивает MPLCONFIGDIR и sys.path

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

# Разрешённая палитра (без синего и жёлтого)
GREEN = "#2E7D32"
PURPLE = "#6A1B9A"
RED = "#C62828"
MAGENTA = "#AD1457"
BROWN = "#4E342E"
GRAY = "#616161"

PALETTE = [GREEN, PURPLE, RED, MAGENTA, BROWN]
CATEGORY_COLORS = [MAGENTA, GREEN, PURPLE, RED, BROWN]

# Запрещённые оттенки: синие и жёлтые
FORBIDDEN = ["#0000FF", "#1976D2", "#2196F3", "#00BCD4", "#009688", "#0D47A1",
             "#FFFF00", "#FFD700", "#FFEB3B", "#FFC107", "#FBC02D"]


def apply_style() -> None:
    plt.rcParams.update({
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "axes.edgecolor": GRAY,
        "axes.labelcolor": "#212121",
        "axes.titleweight": "bold",
        "axes.titlesize": 13,
        "axes.labelsize": 11,
        "axes.grid": True,
        "axes.axisbelow": True,
        "grid.color": "#E0E0E0",
        "grid.linewidth": 0.6,
        "xtick.color": GRAY,
        "ytick.color": GRAY,
        "text.color": "#212121",
        "legend.frameon": False,
        "font.size": 10,
        "figure.dpi": 110,
        "savefig.dpi": 150,
        "savefig.bbox": "tight",
        "axes.prop_cycle": matplotlib.cycler(color=PALETTE),
    })


def save(fig, name: str) -> str:
    """Сохраняет график в figures/<name>.png и возвращает путь."""
    apply_style()
    out = os.path.join(_env.FIGURES_DIR, f"{name}.png")
    fig.savefig(out)
    plt.close(fig)
    return out


def validate_palette() -> list[str]:
    """Возвращает список запрещённых цветов, если они где-то заданы."""
    used = set(PALETTE) | set(CATEGORY_COLORS) | {
        GREEN, PURPLE, RED, MAGENTA, BROWN, GRAY,
    }
    return sorted(used & set(FORBIDDEN))


if __name__ == "__main__":
    apply_style()
    print("палитра:", PALETTE)
    print("нарушения:", validate_palette() or "нет")
