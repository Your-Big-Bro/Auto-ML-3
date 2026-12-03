"""Этап 5: презентация для защиты (PPTX), 7 слайдов.

Запуск (Python с python-pptx из комплекта DSH):
    python src\\51_make_slides.py
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(ROOT, "artifacts")
FIG = os.path.join(ROOT, "figures")
OUT = os.path.join(ROOT, "Презентация_Автоматизация_МО.pptx")

from pptx import Presentation  # noqa: E402
from pptx.dml.color import RGBColor  # noqa: E402
from pptx.enum.shapes import MSO_SHAPE  # noqa: E402
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR  # noqa: E402
from pptx.util import Emu, Inches, Pt  # noqa: E402

GREEN = RGBColor(0x2E, 0x7D, 0x32)
PURPLE = RGBColor(0x6A, 0x1B, 0x9A)
MAGENTA = RGBColor(0xAD, 0x14, 0x57)
BROWN = RGBColor(0x4E, 0x34, 0x2E)
GRAY = RGBColor(0x61, 0x61, 0x61)
DARK = RGBColor(0x21, 0x21, 0x21)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT = RGBColor(0xF4, 0xF6, 0xF4)

W, H = Inches(13.333), Inches(7.5)


def load(name: str) -> dict:
    with open(os.path.join(ART, name), encoding="utf-8") as fh:
        return json.load(fh)


def blank(prs):
    return prs.slides.add_slide(prs.slide_layouts[6])


def bar(slide, color=GREEN):
    shape = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, Inches(0.16))
    shape.fill.solid()
    shape.fill.fore_color.rgb = color
    shape.line.fill.background()


def title(slide, text, subtitle=None):
    box = slide.shapes.add_textbox(Inches(0.7), Inches(0.45), Inches(11.9), Inches(0.9))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = text
    run.font.size = Pt(30)
    run.font.bold = True
    run.font.color.rgb = GREEN
    run.font.name = "Calibri"
    if subtitle:
        p2 = tf.add_paragraph()
        r2 = p2.add_run()
        r2.text = subtitle
        r2.font.size = Pt(15)
        r2.font.color.rgb = PURPLE
        r2.font.name = "Calibri"
    return box


def bullets(slide, items, left, top, width, height, size=17, color=DARK):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        run = p.add_run()
        run.text = f"•  {item}"
        run.font.size = Pt(size)
        run.font.color.rgb = color
        run.font.name = "Calibri"
        p.space_after = Pt(10)
    return box


def note(slide, text, color=GRAY, size=12, top=Inches(6.75)):
    box = slide.shapes.add_textbox(Inches(0.7), top, Inches(11.9), Inches(0.45))
    tf = box.text_frame
    run = tf.paragraphs[0].add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.color.rgb = color
    run.font.name = "Calibri"


def picture(slide, name, left, top, width=None, height=None):
    path = os.path.join(FIG, name)
    if not os.path.exists(path):
        return None
    if width:
        return slide.shapes.add_picture(path, left, top, width=width)
    return slide.shapes.add_picture(path, left, top, height=height)


def big_number(slide, value, caption, left, top, color=GREEN, width=Inches(3.0)):
    box = slide.shapes.add_textbox(left, top, width, Inches(1.35))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    run = p.add_run()
    run.text = value
    run.font.size = Pt(40)
    run.font.bold = True
    run.font.color.rgb = color
    run.font.name = "Calibri"
    p2 = tf.add_paragraph()
    p2.alignment = PP_ALIGN.CENTER
    r2 = p2.add_run()
    r2.text = caption
    r2.font.size = Pt(12)
    r2.font.color.rgb = GRAY
    r2.font.name = "Calibri"


def card(slide, left, top, width, height, fill=LIGHT):
    shp = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, left, top, width, height)
    shp.fill.solid()
    shp.fill.fore_color.rgb = fill
    shp.line.color.rgb = GREEN
    shp.line.width = Pt(1)
    return shp


def main() -> int:
    p4 = load("stage4_metrics.json")
    p2 = load("stage2_etl.json")
    p3 = load("stage3_features.json")
    p0 = load("profile.json")

    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H

    # ---------- 1. титул ----------
    s = blank(prs)
    bar(s)
    t = s.shapes.add_textbox(Inches(0.9), Inches(1.9), Inches(11.5), Inches(2.2))
    tf = t.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = "Обнаружение аномалий\nв телеметрии на больших данных"
    r.font.size = Pt(42)
    r.font.bold = True
    r.font.color.rgb = GREEN
    r.font.name = "Calibri"

    st = s.shapes.add_textbox(Inches(0.95), Inches(4.2), Inches(11.0), Inches(1.6))
    tf = st.text_frame
    tf.word_wrap = True
    for i, line in enumerate([
        "Итоговый проект · «Автоматизация машинного обучения-2»",
        "Датасет CATS · Apache Spark 4.0.1 · локальный запуск",
        "Автор: Мартынов Дмитрий",
    ]):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        run = p.add_run()
        run.text = line
        run.font.size = Pt(18) if i == 0 else Pt(15)
        run.font.color.rgb = PURPLE if i == 0 else GRAY
        run.font.name = "Calibri"

    # ---------- 2. задача и данные ----------
    s = blank(prs)
    bar(s)
    title(s, "Задача и данные", "Найти неисправность раньше, чем она станет отказом")

    card(s, Inches(0.7), Inches(1.75), Inches(6.0), Inches(4.5))
    b = s.shapes.add_textbox(Inches(1.0), Inches(1.9), Inches(5.5), Inches(0.5))
    run = b.text_frame.paragraphs[0].add_run()
    run.text = "Постановка"
    run.font.size = Pt(18)
    run.font.bold = True
    run.font.color.rgb = PURPLE
    bullets(s, [
        "17 сигналов телеметрии, частота 1 Гц, 57,9 суток",
        "обучение - только на норме (первые 1 000 000 с)",
        "проверка - 4 000 000 с, где 3,80 % аномалий",
        "метрики: PR-AUC, F1, сегментная полнота",
    ], Inches(1.0), Inches(2.45), Inches(5.4), Inches(3.6), size=16)

    card(s, Inches(7.0), Inches(1.75), Inches(5.6), Inches(4.5))
    b = s.shapes.add_textbox(Inches(7.3), Inches(1.9), Inches(5.0), Inches(0.5))
    run = b.text_frame.paragraphs[0].add_run()
    run.text = "Данные CATS"
    run.font.size = Pt(18)
    run.font.bold = True
    run.font.color.rgb = MAGENTA
    bullets(s, [
        f"{p0['shape']['rows']:,} строк × 20 колонок",
        f"{p2['source']['csv_mib']} МиБ, 0 пропусков, шаг ровно 1 с",
        "200 аномальных сегментов, 13 категорий",
        "разметка эталонная: аномалии внедрены намеренно",
    ], Inches(7.3), Inches(2.45), Inches(5.0), Inches(3.6), size=16)
    note(s, "Источник: Hugging Face · CC-BY-4.0 · DOI 10.5281/zenodo.8338435")

    # ---------- 3. архитектура ----------
    s = blank(prs)
    bar(s)
    title(s, "Архитектура решения")
    picture(s, "fig_05_architecture.png", Inches(1.7), Inches(1.5), width=Inches(9.9))

    # ---------- 4. хранение и обработка ----------
    s = blank(prs)
    bar(s)
    title(s, "Хранение и обработка данных")
    bullets(s, [
        f"CSV {p2['source']['csv_mib']} МиБ → Parquet zstd "
        f"{p2['outputs']['by_date']['mib']} МиБ (×{p2['outputs']['by_date']['compression_ratio_vs_csv']})",
        f"{p2['outputs']['by_date']['partitions']} партиций по дате: читаем нужный день",
        f"{p3['features']['count']} признаков: z-оценки, окно 5 минут, производные",
        "кеширование признаков и AQE, DAG сохранён в артефактах",
    ], Inches(0.7), Inches(1.75), Inches(6.3), Inches(4.6), size=16)
    picture(s, "fig_02_sizes.png", Inches(7.2), Inches(1.8), width=Inches(5.6))
    note(s, "Запись: 7,4 с · обратное чтение: 1,3 с · сверка строк и меток пройдена")

    # ---------- 5. модель ----------
    s = blank(prs)
    bar(s)
    title(s, "Модель: нормализованное отклонение")
    formula = s.shapes.add_textbox(Inches(0.7), Inches(1.8), Inches(6.4), Inches(1.0))
    tf = formula.text_frame
    tf.word_wrap = True
    run = tf.paragraphs[0].add_run()
    run.text = "score(t) = max( |zᶜ(t)| ,\n            |roll_stdᶜ(t) - μᶜ| / σᶜ )"
    run.font.size = Pt(18)
    run.font.color.rgb = PURPLE
    run.font.name = "Consolas"
    bullets(s, [
        "μ и σ считаются только по нормальному префиксу",
        "порог - 99,9-й перцентиль распределения нормы",
        "обучение без единого примера аномалии (novelty detection)",
        "сравнение: LOF 0,342 · IsolationForest 0,120 · наш 0,271",
    ], Inches(0.7), Inches(2.85), Inches(6.4), Inches(3.2), size=16)
    picture(s, "fig_04_pr_curve.png", Inches(7.5), Inches(1.7), height=Inches(4.6))
    note(s, "PR-AUC 0,287 против случайного уровня 0,048 - в 6 раз лучше")

    # ---------- 6. результаты ----------
    s = blank(prs)
    bar(s)
    title(s, "Результаты на тестовом отрезке")
    big_number(s, f"{p4['detector_a']['pr_auc']:.3f}", "PR-AUC (случайный 0,048)", Inches(0.7), Inches(1.75), GREEN)
    big_number(s, f"{p4['best_f1']['f1']:.3f}", "лучший F1", Inches(3.9), Inches(1.75), PURPLE)
    big_number(s, f"{p4['segments_at_best_f1']['caught']}/200", "сегментов обнаружено", Inches(7.1), Inches(1.75), MAGENTA)
    big_number(s, f"{p4['segments_at_best_f1']['delay_median_s']} с", "медианная задержка", Inches(10.3), Inches(1.75), BROWN)
    picture(s, "fig_04_score_distribution.png", Inches(0.95), Inches(3.5), height=Inches(3.45))

    # ---------- 7. выводы ----------
    s = blank(prs)
    bar(s)
    title(s, "Выводы")
    bullets(s, [
        "детектор поймал все 200 аномалий с медианной задержкой 41 с",
        "на строгом пороге точность 0,77 - тревоги почти не ложные",
        "Spark оправдан: 5 млн строк, окна и партиции без выгрузки в память",
        "сжатие ×2,9 и 58 партиций ускоряют чтение нужного периода",
        "в облаке: бакет 2,64 ГБ и проект DataSphere, PR-AUC 0,362 на выбранных днях",
    ], Inches(0.8), Inches(1.8), Inches(11.8), Inches(3.4), size=19)
    card(s, Inches(0.8), Inches(5.15), Inches(11.7), Inches(1.35))
    box = s.shapes.add_textbox(Inches(1.05), Inches(5.3), Inches(11.2), Inches(1.1))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = "Развитие: определение типа аномалии (13 классов) и канала-первопричины, "
    run.font.size = Pt(15)
    run.font.color.rgb = DARK
    p2 = tf.add_paragraph()
    r2 = p2.add_run()
    r2.text = "проверка на реальной телеметрии, перенос пайплайна в Yandex Cloud (Spark + Object Storage)."
    r2.font.size = Pt(15)
    r2.font.color.rgb = DARK

    prs.save(OUT)
    print("сохранено:", OUT)
    print("слайдов:", len(prs.slides.__iter__.__self__._sldIdLst))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())



