"""Сборка дашборда проекта: HTML-страница и композитное изображение для отчёта.

Источники: артефакты этапов (JSON) и готовые графики.
Результат:
  dashboard/index.html      - дашборд для просмотра в браузере
  figures/fig_06_dashboard.png - снимок дашборда для отчёта
  figures/fig_07_tree.png      - структура каталога проекта

Запуск: python src\\60_dashboard.py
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

ROOT = _env.PROJECT_ROOT
DASH_DIR = os.path.join(ROOT, "dashboard")


def load(name: str) -> dict:
    with open(os.path.join(_env.ARTIFACTS_DIR, name), encoding="utf-8") as fh:
        return json.load(fh)


def metrics() -> dict:
    p0 = load("profile.json")
    p2 = load("stage2_etl.json")
    p4 = load("stage4_metrics.json")
    cmp_path = os.path.join(_env.ARTIFACTS_DIR, "model_compare.json")
    compare = load("model_compare.json") if os.path.exists(cmp_path) else None
    return {"profile": p0, "etl": p2, "model": p4, "compare": compare}


def fmt(value) -> str:
    return str(value).replace(".", ",")


def kpi_cards(m: dict) -> list[tuple[str, str, str]]:
    p0, p2, p4 = m["profile"], m["etl"], m["model"]
    seg = p4["segments_at_best_f1"]
    return [
        ("5 000 000", "строк в датасете", GREEN),
        (fmt(p0['labels']['anomaly_share_pct']) + " %", "доля аномальных секунд", RED),
        (fmt(p2['outputs']['by_date']['compression_ratio_vs_csv']) + "×", "сжатие CSV → Parquet", PURPLE),
        (fmt(p4['detector_a']['pr_auc']), "PR-AUC на тесте", MAGENTA),
        (f"{seg['caught']}/{seg['segments']}", "сегментов обнаружено", GREEN),
        (f"{seg['delay_median_s']} с", "медианная задержка", BROWN),
    ]


def fig_dashboard(m: dict) -> str:
    apply_style()
    fig = plt.figure(figsize=(16, 9))
    gs = fig.add_gridspec(3, 6, height_ratios=[0.9, 2.2, 2.2], hspace=0.45, wspace=0.35)

    fig.suptitle("Дашборд проекта: обнаружение аномалий в телеметрии CATS",
                 fontsize=17, fontweight="bold")

    for i, (value, label, color) in enumerate(kpi_cards(m)):
        ax = fig.add_subplot(gs[0, i])
        ax.axis("off")
        ax.add_patch(plt.Rectangle((0.02, 0.06), 0.96, 0.88, transform=ax.transAxes,
                                   facecolor="#FAFAFA", edgecolor=color, linewidth=1.5))
        ax.text(0.5, 0.62, value, ha="center", va="center", fontsize=19,
                fontweight="bold", color=color, transform=ax.transAxes)
        ax.text(0.5, 0.25, label, ha="center", va="center", fontsize=8,
                color=GRAY, transform=ax.transAxes)

    ax1 = fig.add_subplot(gs[1, :3])
    ax1.imshow(plt.imread(os.path.join(_env.FIGURES_DIR, "fig_02_sizes.png")))
    ax1.axis("off")
    ax1.set_title("Хранение: сжатие zstd", fontsize=11, fontweight="bold")

    ax2 = fig.add_subplot(gs[1, 3:])
    ax2.imshow(plt.imread(os.path.join(_env.FIGURES_DIR, "fig_04_pr_curve.png")))
    ax2.axis("off")
    ax2.set_title("Модель: PR-кривая", fontsize=11, fontweight="bold")

    ax3 = fig.add_subplot(gs[2, :3])
    ax3.imshow(plt.imread(os.path.join(_env.FIGURES_DIR, "fig_00_class_balance.png")))
    ax3.axis("off")
    ax3.set_title("Данные: дисбаланс классов", fontsize=11, fontweight="bold")

    ax4 = fig.add_subplot(gs[2, 3:])
    ax4.imshow(plt.imread(os.path.join(_env.FIGURES_DIR, "fig_04_segments.png")))
    ax4.axis("off")
    ax4.set_title("Результат: сегментная полнота", fontsize=11, fontweight="bold")

    fig.text(0.5, 0.005, f"сформировано {datetime.now():%d.%m.%Y %H:%M} · "
                         "данные: artifacts/*.json · проект «Автоматизация МО»",
             ha="center", fontsize=9, color=GRAY)
    return save(fig, "fig_06_dashboard")


def fig_tree() -> str:
    """Схема структуры каталога проекта."""
    def size_of(path: str) -> str:
        total = 0
        for r, _d, files in os.walk(path):
            for f in files:
                total += os.path.getsize(os.path.join(r, f))
        if total > 1024 ** 3:
            return f"{total / 1024 ** 3:.1f} ГБ"
        if total > 1024 ** 2:
            return f"{total / 1024 ** 2:.0f} МБ"
        return f"{total / 1024:.0f} КБ"

    rows = [
        ("README.md", "отчёт по проекту"),
        ("Эксплуатация_и_воспроизведение.md", "инструкции по запуску"),
        ("Отчет_Автоматизация_МО.docx", "итоговый отчёт"),
        ("Презентация_Автоматизация_МО.pptx", "презентация"),
        ("dataset/", f"данные CATS, {size_of(os.path.join(ROOT, 'dataset'))}"),
        ("src/", f"скрипты этапов, {len(os.listdir(os.path.join(ROOT, 'src')))} файлов"),
        ("scripts/", "панель демонстрации"),
        ("infra/", "настройка Yandex Cloud"),
        ("lake/bronze + silver/", f"Parquet-слои, {size_of(os.path.join(ROOT, 'lake'))}"),
        ("artifacts/", "метрики этапов (JSON)"),
        ("figures/", "14 графиков"),
        ("dashboard/", "дашборд проекта"),
        ("datasphere/", "ноутбук для DataSphere"),
    ]

    apply_style()
    fig, ax = plt.subplots(figsize=(11, 6.2))
    ax.axis("off")
    ax.set_title("Структура каталога проекта", fontsize=15, fontweight="bold", pad=14)

    y = 0.94
    ax.text(0.02, y, "Итоговое задание/", fontsize=12, fontweight="bold", color=GREEN,
            transform=ax.transAxes, family="monospace")
    y -= 0.065
    for i, (name, note) in enumerate(rows):
        prefix = "├── " if i < len(rows) - 1 else "└── "
        ax.text(0.04, y, prefix + name, fontsize=10.5, transform=ax.transAxes,
                family="monospace", color="#212121")
        ax.text(0.52, y, "- " + note, fontsize=9.5, transform=ax.transAxes, color=GRAY)
        y -= 0.062

    return save(fig, "fig_07_tree")


def write_html(m: dict) -> str:
    os.makedirs(DASH_DIR, exist_ok=True)
    p0, p2, p4 = m["profile"], m["etl"], m["model"]
    seg = p4["segments_at_best_f1"]

    cards = "".join(
        f'<div class="card" style="border-color:{color}">'
        f'<div class="value" style="color:{color}">{value}</div>'
        f'<div class="label">{label}</div></div>'
        for value, label, color in kpi_cards(m)
    )

    def row(k, v):
        return f"<tr><td>{k}</td><td>{v}</td></tr>"

    stages = "".join([
        row("Строк в датасете", f"{p0['shape']['rows']:,}"),
        row("Колонок", p0["shape"]["columns"]),
        row("Пропусков", p0["quality"]["nulls_total"] if "quality" in p0 else 0),
        row("Аномальных секунд", f"{p0['labels']['anomaly_rows_in_csv']:,} ({p0['labels']['anomaly_share_pct']} %)"),
        row("CSV", f"{p2['source']['csv_mib']} МиБ"),
        row("Parquet по датам", f"{p2['outputs']['by_date']['mib']} МиБ, {p2['outputs']['by_date']['partitions']} партиций"),
        row("PR-AUC", f"{p4['detector_a']['pr_auc']} (случайный {p4['detector_a']['baseline_pr_auc_random']})"),
        row("Precision / Recall", f"{p4['detector_a']['precision']} / {p4['detector_a']['recall']}"),
        row("Лучший F1", f"{p4['best_f1']['f1']}"),
        row("Сегментов обнаружено", f"{seg['caught']} из {seg['segments']}"),
        row("Медианная задержка", f"{seg['delay_median_s']} с"),
    ])

    compare_rows = ""
    if m["compare"]:
        d = m["compare"]["detectors"]
        for name, label in (("max_abs_z", "max |z| (наш)"), ("isolation_forest", "IsolationForest"), ("lof", "LOF")):
            compare_rows += f"<tr><td>{label}</td><td>{d[name]['pr_auc']}</td><td>{d[name]['f1']}</td></tr>"

    html = f"""<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>Дашборд проекта: автоматизация МО</title>
<style>
  :root {{ --green:#2E7D32; --purple:#6A1B9A; --red:#C62828; --magenta:#AD1457; --brown:#4E342E; --gray:#616161; }}
  body {{ margin:0; padding:28px 36px; font-family:"Segoe UI", Arial, sans-serif; color:#212121; background:#FFFFFF; }}
  h1 {{ font-size:26px; color:var(--green); margin:0 0 4px; }}
  .sub {{ color:var(--gray); margin-bottom:22px; font-size:13px; }}
  .cards {{ display:grid; grid-template-columns:repeat(6, 1fr); gap:14px; margin-bottom:26px; }}
  .card {{ border:1.5px solid var(--green); border-radius:10px; padding:14px 10px; text-align:center; background:#FAFAFA; }}
  .value {{ font-size:26px; font-weight:700; }}
  .label {{ font-size:11px; color:var(--gray); margin-top:6px; }}
  .grid {{ display:grid; grid-template-columns:1fr 1fr; gap:22px; }}
  table {{ border-collapse:collapse; width:100%; font-size:13px; }}
  td {{ padding:7px 10px; border-bottom:1px solid #E0E0E0; }}
  td:last-child {{ text-align:right; font-weight:600; }}
  img {{ width:100%; border:1px solid #E0E0E0; border-radius:8px; }}
  h2 {{ font-size:16px; color:var(--purple); margin:0 0 10px; }}
  .foot {{ margin-top:26px; color:var(--gray); font-size:12px; }}
</style>
</head>
<body>
  <h1>Дашборд проекта: обнаружение аномалий в телеметрии CATS</h1>
  <div class="sub">Автоматизация МО · Spark 4.0.1 · сформировано {datetime.now():%d.%m.%Y %H:%M}</div>

  <div class="cards">{cards}</div>

  <div class="grid">
    <div>
      <h2>Ключевые показатели</h2>
      <table>{stages}</table>
      <h2 style="margin-top:22px">Сравнение детекторов</h2>
      <table>
        <tr><td>Детектор</td><td>PR-AUC / F1</td></tr>
        {compare_rows}
      </table>
    </div>
    <div>
      <h2>Сжатие и хранение</h2>
      <img src="../figures/fig_02_sizes.png" alt="сжатие">
      <h2 style="margin-top:18px">PR-кривая</h2>
      <img src="../figures/fig_04_pr_curve.png" alt="PR-кривая">
    </div>
  </div>

  <div class="grid" style="margin-top:22px">
    <div>
      <h2>Дисбаланс классов</h2>
      <img src="../figures/fig_00_class_balance.png" alt="дисбаланс">
    </div>
    <div>
      <h2>Сегментная полнота</h2>
      <img src="../figures/fig_04_segments.png" alt="сегменты">
    </div>
  </div>

  <div class="foot">Данные: artifacts/*.json · графики: figures/*.png · проект «Автоматизация МО»</div>
</body>
</html>
"""
    path = os.path.join(DASH_DIR, "index.html")
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(html)
    return path


def main() -> int:
    m = metrics()
    dash_png = fig_dashboard(m)
    tree_png = fig_tree()
    html = write_html(m)
    print("дашборд HTML:", os.path.relpath(html, ROOT))
    print("снимок дашборда:", os.path.relpath(dash_png, ROOT))
    print("структура каталога:", os.path.relpath(tree_png, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

