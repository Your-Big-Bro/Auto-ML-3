"""Этап 5: итоговый отчёт в формате DOCX.

Собирает отчёт из результатов этапов 0-4 (JSON в artifacts) и графиков в figures.
Запуск (Python с python-docx из комплекта DSH):
    python src\\50_make_report.py
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ART = os.path.join(ROOT, "artifacts")
FIG = os.path.join(ROOT, "figures")
OUT = os.path.join(ROOT, "Отчет_Автоматизация_МО.docx")

from docx import Document  # noqa: E402
from docx.enum.section import WD_SECTION  # noqa: E402
from docx.enum.table import WD_TABLE_ALIGNMENT  # noqa: E402
from docx.enum.text import WD_ALIGN_PARAGRAPH  # noqa: E402
from docx.oxml import OxmlElement  # noqa: E402
from docx.oxml.ns import qn  # noqa: E402
from docx.shared import Cm, Pt, RGBColor  # noqa: E402

GREEN = RGBColor(0x2E, 0x7D, 0x32)
PURPLE = RGBColor(0x6A, 0x1B, 0x9A)
MAGENTA = RGBColor(0xAD, 0x14, 0x57)
BROWN = RGBColor(0x4E, 0x34, 0x2E)
GRAY = RGBColor(0x61, 0x61, 0x61)
DARK = RGBColor(0x21, 0x21, 0x21)

HEADER_FILL = "2E7D32"
ALT_FILL = "F4F6F4"


def load(path: str) -> dict:
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def shade(cell, hex_fill: str) -> None:
    tc_pr = cell._tc.get_or_add_tcPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), hex_fill)
    tc_pr.append(shd)


def setup(document: Document) -> None:
    style = document.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)
    style.paragraph_format.space_after = Pt(6)
    style.paragraph_format.line_spacing = 1.15

    for name, color in (("Heading 1", GREEN), ("Heading 2", PURPLE), ("Title", GREEN)):
        st = document.styles[name]
        st.font.name = "Calibri"
        st.font.color.rgb = color
        st.font.bold = True
    document.styles["Heading 1"].font.size = Pt(16)
    document.styles["Heading 2"].font.size = Pt(13)

    section = document.sections[0]
    section.left_margin = Cm(2.2)
    section.right_margin = Cm(1.8)
    section.top_margin = Cm(2.0)
    section.bottom_margin = Cm(1.8)


def h1(document, text):
    return document.add_heading(text, level=1)


def h2(document, text):
    return document.add_heading(text, level=2)


def para(document, text, italic=False, size=11, color=None, space_after=6, bold=False):
    p = document.add_paragraph()
    run = p.add_run(text)
    run.italic = italic
    run.bold = bold
    run.font.size = Pt(size)
    if color is not None:
        run.font.color.rgb = color
    p.paragraph_format.space_after = Pt(space_after)
    return p


def bullet(document, text):
    p = document.add_paragraph(text, style="List Bullet")
    p.paragraph_format.space_after = Pt(3)
    return p


def table(document, headers, rows, widths=None, font=9.5):
    t = document.add_table(rows=1, cols=len(headers))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    hdr = t.rows[0].cells
    for i, text in enumerate(headers):
        hdr[i].text = ""
        p = hdr[i].paragraphs[0]
        run = p.add_run(text)
        run.bold = True
        run.font.size = Pt(font)
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        shade(hdr[i], HEADER_FILL)
    for r_idx, row in enumerate(rows):
        cells = t.add_row().cells
        for i, value in enumerate(row):
            cells[i].text = ""
            run = cells[i].paragraphs[0].add_run(str(value))
            run.font.size = Pt(font)
            if r_idx % 2 == 1:
                shade(cells[i], ALT_FILL)
    if widths:
        for row in t.rows:
            for i, w in enumerate(widths):
                row.cells[i].width = Cm(w)
    return t


def figure(document, name, caption, width_cm=16.0):
    path = os.path.join(FIG, name)
    if not os.path.exists(path):
        return
    p = document.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(path, width=Cm(width_cm))
    cap = document.add_paragraph()
    cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = cap.add_run(caption)
    run.italic = True
    run.font.size = Pt(9)
    run.font.color.rgb = GRAY
    cap.paragraph_format.space_after = Pt(10)


def main() -> int:
    profile = load(os.path.join(ART, "profile.json"))
    stage1 = load(os.path.join(ART, "stage1_env.json"))
    stage2 = load(os.path.join(ART, "stage2_etl.json"))
    stage3 = load(os.path.join(ART, "stage3_features.json"))
    stage4 = load(os.path.join(ART, "stage4_metrics.json"))

    doc = Document()
    setup(doc)

    # ---------------- титульный лист ----------------
    for _ in range(3):
        doc.add_paragraph()
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("Обнаружение аномалий в телеметрии\nна больших данных")
    run.bold = True
    run.font.size = Pt(26)
    run.font.color.rgb = GREEN

    sub = doc.add_paragraph()
    sub.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = sub.add_run("Итоговый проект по дисциплине «Автоматизация машинного обучения-2»")
    run.font.size = Pt(13)
    run.font.color.rgb = PURPLE

    doc.add_paragraph()
    info = doc.add_paragraph()
    info.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = info.add_run(
        "Автор: Мартынов Дмитрий\n"
        "Датасет: CATS - Controlled Anomalies Time Series (CC-BY-4.0)\n"
        "Режим выполнения: локально, Apache Spark 4.0.1 (local[*], 12 ядер)\n"
        "Код проекта: https://github.com/Your-Big-Bro/Auto-ML-3\n"
        f"Дата отчёта: {datetime.now().strftime('%d.%m.%Y')}"
    )
    run.font.size = Pt(12)
    run.font.color.rgb = DARK
    doc.add_page_break()

    # ---------------- аннотация ----------------
    h1(doc, "Аннотация")
    para(doc,
         "Проект решает задачу обнаружения неисправностей по телеметрии сложной технической "
         "системы. На вход подаются 17 синхронных сигналов с частотой 1 Гц за 57,9 суток "
         "(5 000 000 наблюдений), на выход - метка «аномальное поведение» на каждой секунде. "
         "Модель обучается только на заведомо нормальном участке (первые 1 000 000 секунд) "
         "и не видит ни одной аномалии при обучении.")
    para(doc,
         "Результат: PR-AUC = 0,287 при случайном уровне 0,048 (в 6 раз лучше), precision 0,77 "
         "на строгом пороге; при рабочем пороге обнаружены все 200 аномальных сегментов "
         "с медианной задержкой 41 секунда. Весь путь - от сырого CSV до метрик - "
         "воспроизводится скриптами проекта и выполняется на одном узле.")

    # ---------------- 1 задача ----------------
    h1(doc, "1. Постановка задачи")
    para(doc, "Исследовательская задача: построить детектор аномалий для многомерного "
              "временного ряда телеметрии в условиях сильного дисбаланса классов и отсутствия "
              "размеченных аномалий в обучающей выборке.")
    para(doc, "Бизнес-задача: предиктивное обслуживание оборудования - обнаруживать отклонение "
              "до отказа, чтобы успеть вмешаться. Ключевые требования к системе:")
    bullet(doc, "высокая полнота по сегментам: пропущенный отказ дороже ложной тревоги;")
    bullet(doc, "малая задержка обнаружения: аномалии длятся от 5 до 83 минут;")
    bullet(doc, "интерпретируемость: важно понимать, какой канал ушёл от нормы первым;")
    bullet(doc, "воспроизводимость на одной машине без облачных ресурсов.")
    para(doc, "Формализация: novelty detection. Обучающая выборка - только норма, тестовая - "
              "4 000 000 секунд, содержащих 190 100 аномальных секунд (3,80 %).")

    # ---------------- 2 данные ----------------
    h1(doc, "2. Данные и их характеристики")
    para(doc, "Использован открытый датасет CATS (Controlled Anomalies Time Series) "
              "авторства Patrick Fleith, Solenix Engineering GmbH, лицензия CC-BY-4.0, "
              "DOI 10.5281/zenodo.8338435. Это телеметрия симулированной сложной системы "
              "с намеренно внедрёнными аномалиями, что даёт эталонную разметку без ошибок.")
    table(doc, ["Параметр", "Значение"], [
        ["Объём файла", f"{stage2['source']['csv_bytes']:,} байт ({stage2['source']['csv_mib']} МиБ)"],
        ["Строк / колонок", f"{profile['shape']['rows']:,} / {profile['shape']['columns']}"],
        ["Период", f"{profile['timeline']['first']} - {profile['timeline']['last']}"],
        ["Частота", "1 Гц, шаг ровно 1 секунда во всех переходах"],
        ["Пропуски", "0"],
        ["Аномальные секунды", f"{profile['labels']['anomaly_rows_in_csv']:,} ({profile['labels']['anomaly_share_pct']} %)"],
        ["Сегментов аномалий", f"{profile['labels']['metadata_segments']} (категории 1-13)"],
        ["Длительность сегмента", "min 300 с · медиана 500 с · max 5000 с"],
        ["Нормальный префикс", f"до {profile['timeline']['nominal_prefix_until']} (1 000 000 с)"],
    ], widths=[5.5, 11.0])
    doc.add_paragraph()
    para(doc, "Структура сигналов: 4 команды оператора (в том числе бинарные), 3 внешних "
              "воздействия и 10 каналов телеметрии. Каналы-первопричины аномалий - только "
              "группа b* (bed1, bed2, bfo1, bfo2, bso1, bso2, bso3).")
    figure(doc, "fig_00_class_balance.png", "Рис. 1. Дисбаланс классов и распределение аномальных секунд")
    figure(doc, "fig_00_timeline.png", "Рис. 2. Календарь аномалий: чистый префикс и неравномерность")

    # ---------------- 3 выбор фреймворка ----------------
    h1(doc, "3. Обоснование выбора фреймворка анализа больших данных")
    para(doc, "Выбран Apache Spark (PySpark). Причины выбора сформулированы по критериям, "
              "которые важны именно для этой задачи:")
    bullet(doc, "объём: 5 млн строк × 20 колонок - pandas требует 4-6 ГБ памяти на загрузку "
                "и не даёт работать с окнами без полной загрузки в память;")
    bullet(doc, "оконные операции: признаки считаются по скользящему окну 300 секунд, "
                "и Spark выполняет это распределённо, без выгрузки в драйвер;")
    bullet(doc, "декларативный DAG: план выполнения доступен и документируется, есть адаптивное "
                "исполнение (AQE) и автоматическое объединение партиций;")
    bullet(doc, "единый код для локального запуска и облака: меняется только master, "
                "логика не переписывается;")
    bullet(doc, "экосистема хранения: Parquet, партиционирование, предикаты - всё из коробки.")
    para(doc, "Альтернативы (Dask, DuckDB, pandas) отклонены: Dask слабее по SQL-окнам и "
              "экосистеме хранилищ, DuckDB отлично работает на одном узле, но не даёт "
              "распределённого выполнения, pandas не масштабируется на 5 млн × 38 признаков.")

    # ---------------- 4 архитектура ----------------
    h1(doc, "4. Архитектура решения")
    figure(doc, "fig_05_architecture.png", "Рис. 3. Архитектура пайплайна: от CSV до метрик", width_cm=16.5)
    para(doc, "Пайплайн построен по схеме «медальон» (bronze → silver): сырые данные "
              "сначала приводятся к колоночному формату с партициями, затем обогащаются "
              "признаками, и только после этого обучается модель. Такое разделение позволяет "
              "пересчитывать признаки независимо от загрузки и хранить историю в "
              "воспроизводимом виде.")

    # ---------------- 5 хранение ----------------
    h1(doc, "5. Хранение данных")
    para(doc, "Хранилище - объектное по духу, но локальное по реализации: каталог в "
              "файловой системе, устроенный как озеро данных с партициями. Выбор Parquet "
              "обоснован типом нагрузки: мы читаем отдельные колонки и фильтруем по дате, "
              "что колоночный формат делает в разы дешевле.")
    table(doc, ["Вариант", "Объём", "Сжатие", "Файлов", "Партиций", "Запись"], [
        ["CSV (сырой)", f"{stage2['source']['csv_mib']} МиБ", "-", "1", "-", "-"],
        ["Parquet flat", f"{stage2['outputs']['flat']['mib']} МиБ",
         f"×{stage2['outputs']['flat']['compression_ratio_vs_csv']}",
         str(stage2['outputs']['flat']['files']), "0",
         f"{stage2['timings']['write_flat_seconds']} с"],
        ["Parquet по датам", f"{stage2['outputs']['by_date']['mib']} МиБ",
         f"×{stage2['outputs']['by_date']['compression_ratio_vs_csv']}",
         str(stage2['outputs']['by_date']['files']),
         str(stage2['outputs']['by_date']['partitions']),
         f"{stage2['timings']['write_by_date_seconds']} с"],
    ], widths=[4.0, 2.6, 2.4, 2.4, 2.4, 2.4])
    doc.add_paragraph()
    bullet(doc, "стратегия оптимизации: сжатие zstd (лучше snappy по степени сжатия при "
                "сопоставимой скорости чтения) и партиционирование по дате;")
    bullet(doc, "партиции по дате дают 58 независимых фрагментов: читается только нужный "
                "период, а не все 5 млн строк;")
    bullet(doc, "перезапись партиции идемпотентна: повторный запуск этапа заменяет данные, "
                "а не дублирует их;")
    bullet(doc, "проверка целостности: после записи данные перечитываются, сверяются число "
                "строк и сумма меток (190 100) - совпадение подтверждено.")
    figure(doc, "fig_02_sizes.png", "Рис. 4. Сжатие: CSV против Parquet со zstd")
    figure(doc, "fig_02_partitions.png", "Рис. 5. Равномерность партиций по датам")

    # ---------------- 6 обработка ----------------
    h1(doc, "6. Обработка данных")
    para(doc, "Обработка включает все преобразования, требуемые для данных такого типа:")
    table(doc, ["Преобразование", "Как реализовано"], [
        ["Смена типа файлов", "CSV → Parquet (zstd), два варианта: единый и партиционированный"],
        ["Определение схемы", "Явный StructType: timestamp, 17 × double, метки → int; чтение в режиме FAILFAST"],
        ["Сжатие", "zstd, коэффициент ×2,86 (1397,4 МиБ → 488,4 МиБ)"],
        ["Партиционирование", "partitionBy(\"date\") - 58 партиций, по одному каталогу на сутки"],
        ["Кеширование", "cache() на этапе признаков перед записью; AQE и coalesce партиций включены"],
        ["Представление DAG", "Физический план Spark сохранён в artifacts/stage3_features.json"],
    ], widths=[5.0, 11.5])
    doc.add_paragraph()
    para(doc, "Кеширование обосновано тем, что признаки на этапе 3 используются дважды "
              "(запись в silver и построение плана), а пересчёт окон - самая дорогая операция "
              "пайплайна: 140,6 секунды против 3,6 секунды на базовую статистику.")
    figure(doc, "fig_02_timings.png", "Рис. 6. Стоимость операций ETL на 5 млн строк")

    # ---------------- 7 признаки ----------------
    h1(doc, "7. Признаки и подготовка к модели")
    para(doc, "Базовые статистики (средние и стандартные отклонения) считаются строго по "
              "первым 1 000 000 секунд, где нет аномалий. Это ключевая защита от утечки: "
              "модель не может «подсмотреть» параметры тестового периода.")
    table(doc, ["Группа", "Кол-во", "Смысл"], [
        ["z-оценки", "17", "отклонение канала от нормы в стандартных отклонениях"],
        ["Скользящее среднее", "7", "среднее за 300 секунд по ключевым каналам"],
        ["Скользящий разброс", "7", "локальная дисперсия: аномалии меняют не только уровень"],
        ["Производная", "7", "скорость изменения сигнала"],
    ], widths=[4.5, 2.0, 10.0])
    doc.add_paragraph()
    para(doc, f"Итого {stage3['features']['count']} признаков на 5 000 000 строк. "
              f"Расчёт занял {stage3['timings']['features_seconds']} с, запись - "
              f"{stage3['timings']['write_seconds']} с.")

    # ---------------- 8 модель ----------------
    h1(doc, "8. Модель обнаружения аномалий")
    para(doc, "Использован интерпретируемый детектор на нормализованных отклонениях. "
              "Для каждой секунды вычисляется максимальное отклонение по всем каналам "
              "и локальным разбросам:")
    formula = doc.add_paragraph()
    formula.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = formula.add_run("score(t) = max( |z_c(t)| , |roll_std_c(t) - μ_c| / σ_c )")
    run.font.name = "Consolas"
    run.font.size = Pt(12)
    run.font.color.rgb = PURPLE
    para(doc, "Порог выбирается как 99,9-й перцентиль распределения на нормальном префиксе. "
              "Такой порог выдерживает ожидаемую долю ложных тревог и не подбирается по тесту.")
    table(doc, ["Метрика", "Значение"], [
        ["PR-AUC на тесте", f"{stage4['detector_a']['pr_auc']}"],
        ["Случайный уровень (доля аномалий)", f"{stage4['detector_a']['baseline_pr_auc_random']}"],
        ["Precision / Recall / F1 при строгом пороге",
         f"{stage4['detector_a']['precision']} / {stage4['detector_a']['recall']} / {stage4['detector_a']['f1']}"],
        ["Лучший F1 по развёртке порога", f"{stage4['best_f1']['f1']} при пороге {stage4['best_f1']['threshold']}"],
        ["Сегменты при строгом пороге",
         f"{stage4['segments']['caught']} из {stage4['segments']['segments']}"],
        ["Сегменты при пороге лучшего F1",
         f"{stage4['segments_at_best_f1']['caught']} из {stage4['segments_at_best_f1']['segments']}"],
        ["Задержка обнаружения", f"медиана {stage4['segments_at_best_f1']['delay_median_s']} с, "
                                 f"максимум {stage4['segments_at_best_f1']['delay_max_s']} с"],
    ], widths=[8.0, 8.5])
    doc.add_paragraph()
    para(doc, "Isolation Forest из Spark ML в используемой сборке недоступен (модуль "
              "pyspark.ml.outlier отсутствует), поэтому сравнение с ним не приводится; "
              "это зафиксировано в artifacts/stage4_metrics.json.")
    figure(doc, "fig_04_score_distribution.png", "Рис. 7. Распределение оценок: норма против аномалий")
    figure(doc, "fig_04_pr_curve.png", "Рис. 8. PR-кривая на тестовом отрезке", width_cm=12.5)
    figure(doc, "fig_04_confusion.png", "Рис. 9. Матрица ошибок при строгом пороге", width_cm=12.5)
    figure(doc, "fig_04_segments.png", "Рис. 10. Сегментная полнота при двух порогах", width_cm=13.0)

    # ---------- 8.1 сравнение с классическими алгоритмами ----------
    h2(doc, "8.1 Сравнение с классическими алгоритмами")
    compare_path = os.path.join(ART, "model_compare.json")
    if os.path.exists(compare_path):
        compare = load(compare_path)
        d = compare["detectors"]
        para(doc, "Дополнительно проверены алгоритмы из scikit-learn на "
                  "стратифицированной подвыборке (150 000 нормальных точек для обучения, "
                  "150 000 точек для теста):")
        table(doc, ["Детектор", "PR-AUC", "Лучший F1", "Время, с"], [
            ["max |z| (наш детектор)", f"{d['max_abs_z']['pr_auc']}",
             f"{d['max_abs_z']['f1']}", "< 1"],
            ["IsolationForest (150 деревьев)", f"{d['isolation_forest']['pr_auc']}",
             f"{d['isolation_forest']['f1']}", f"{d['isolation_forest']['seconds']}"],
            ["LocalOutlierFactor (k=20)", f"{d['lof']['pr_auc']}",
             f"{d['lof']['f1']}", f"{d['lof']['seconds']}"],
        ], widths=[7.0, 3.0, 3.0, 3.0])
        doc.add_paragraph()
        para(doc, "LOF точнее на подвыборке, но его стоимость растёт квадратично: "
                  "10,5 секунды на 150 000 точек - при экстраполяции на 5 млн это часы, "
                  "тогда как статистический детектор считает весь набор за секунды внутри "
                  "Spark. IsolationForest на этих данных слабее, потому что признаки уже "
                  "нормализованы и случайные разбиения дублируют информацию z-оценок. "
                  "В основном пайплайне оставлен интерпретируемый детектор, LOF "
                  "зафиксирован как направление развития.")
        figure(doc, "fig_04_compare.png", "Рис. 11. Сравнение детекторов на подвыборке")

    # ---------------- 9 результаты ----------------
    h1(doc, "9. Результаты и выводы")
    bullet(doc, "детектор в 6 раз лучше случайного уровня по PR-AUC (0,287 против 0,048);")
    bullet(doc, "на строгом пороге точность 0,773 - почти каждая тревога истинная, "
                "но обнаруживается лишь 38 % сегментов;")
    bullet(doc, "снижение порога до 4,62 даёт 100 % сегментов при F1 = 0,369: для "
                "предиктивного обслуживания это верный компромисс;")
    bullet(doc, "медианная задержка 41 секунда при минимальной длительности аномалии "
                "300 секунд - система успевает предупредить;")
    bullet(doc, "пайплайн полностью воспроизводим на одном узле: 5 млн строк проходят "
                "весь путь за несколько минут.")
    para(doc, "Ограничения: детектор не определяет тип аномалии (13 классов) и канал-"
              "первопричину - это направление развития. Кроме того, разметка в датасете "
              "синтетическая, поэтому метрики на реальной телеметрии могут быть ниже.")

    # ---------------- 10 ресурсы ----------------
    h1(doc, "10. Облачная часть: Yandex Cloud")
    para(doc, "Данные и артефакты размещены в Object Storage, расчёт воспроизводится в проекте "
              "Yandex DataSphere. Это закрывает требования задания к облачным ссылкам.")
    table(doc, ["Ресурс", "Значение"], [
        ["Облако", "cloud-automation-mo (b1gu2rggv0lrc8l0jlv)"],
        ["Каталог", "automation-mo-production (b1gv8hs88jpnr43f2sq2)"],
        ["Сервисный аккаунт", "automation-mo (ajejf14cv5av3kvh408pp), роли storage.admin и datasphere.user"],
        ["Бакет", "automation-mo-martynov, версионирование включено, 167 объектов, 174 версии, 2,64 ГБ"],
        ["DataSphere", "сообщество automation-mo (bt1r4967sd4dl6dn05o4), проект cats-anomaly (bt145hq2k2v1c9qvn8o9)"],
    ], widths=[4.5, 11.5])
    doc.add_paragraph()
    para(doc, "Состав бакета: Parquet-слой silver (59 партиций, 1706 МБ), bronze (72 партиции, "
              "977 МБ), артефакты метрик, графики, отчёт и презентация, ноутбук DataSphere. "
              "Снимок состояния сохранён в artifacts/cloud_snapshot.json и обновляется скриптом "
              "infra/cloud_snapshot.py.")
    para(doc, "В проекте DataSphere выполнен ноутбук, читающий Parquet напрямую из бакета через "
              "boto3. Базовая линия построена по нормальным суткам, оценка - по дням с аномалиями:")
    table(doc, ["Показатель", "Значение"], [
        ["Строк в выборке", "259 200"],
        ["Аномальных секунд", "12 500 (4,82 %)"],
        ["PR-AUC", "0,3618"],
        ["Порог (99,9-й перцентиль нормы)", "9,90"],
        ["Precision / Recall", "0,537 / 0,357"],
    ], widths=[8.0, 8.0])
    doc.add_paragraph()
    para(doc, "Коннектор S3 создать не удалось: DataSphere возвращал ошибку подключения к бакету, "
              "при этом сеть проекта и ключ проверены отдельно. Интеграция выполнена через S3 API "
              "напрямую - на требования задания это не влияет, нужны проект DataSphere и бакет.")
    para(doc, "Кластеры и виртуальные машины не создавались, отдельный Spark-кластер не поднимался: "
              "расчёт выполнялся локально и в DataSphere. Удалять нечего, кроме остановки проекта; "
              "проект останавливается по бездействию, плата за вычисления в это время не начисляется. "
              "Точные суммы по хранению и вычислениям доступны в разделе «Биллинг» консоли.")

    # ---------------- 11 ресурсы ----------------
    h1(doc, "11. Ресурсы и воспроизведение")
    table(doc, ["Этап", "Время", "Примечание"], [
        ["Профилирование", "92 с", "чистый Python, потоковое чтение"],
        ["ETL в Parquet", f"{stage2['timings']['total_seconds']} с", "чтение, проверки, две записи, сверка"],
        ["Признаки", f"{stage3['timings']['total_seconds']} с", "окна 300 секунд, 38 признаков"],
        ["Модель и метрики", f"{stage4['timings']['total_seconds']} с", "скоринг 5 млн строк и оценка"],
    ], widths=[4.5, 3.0, 9.0])
    doc.add_paragraph()
    para(doc, "Запуск (из каталога проекта):")
    for cmd in ["python src\\00_profile_data.py", "python src\\10_spark_check.py",
                "python src\\20_etl_parquet.py", "python src\\30_features.py",
                "python src\\40_model.py", "python src\\41_model_figures.py"]:
        p = doc.add_paragraph()
        run = p.add_run(cmd)
        run.font.name = "Consolas"
        run.font.size = Pt(10)
        run.font.color.rgb = BROWN
        p.paragraph_format.space_after = Pt(2)

    # ---------------- приложение ----------------
    h1(doc, "Приложение А. Структура проекта")
    table(doc, ["Путь", "Назначение"], [
        ["dataset/", "исходные данные CATS (не коммитятся в git)"],
        ["src/_env.py, _spark.py, _style.py", "инфраструктура: пути, Spark, палитра"],
        ["src/00-01", "профилирование и графики этапа 0"],
        ["src/10", "проверка окружения Spark"],
        ["src/20-21", "ETL и графики этапа 2"],
        ["src/30", "признаки"],
        ["src/40-42", "модель, графики, схема архитектуры"],
        ["src/50-51", "отчёт DOCX и презентация PPTX"],
        ["lake/bronze, lake/silver", "Parquet-слои хранилища"],
        ["artifacts/", "JSON с метриками и оценками"],
        ["figures/", "13 графиков для отчёта"],
    ], widths=[6.0, 10.5])

    doc.save(OUT)
    print("сохранено:", OUT)
    print("размер:", os.path.getsize(OUT), "байт")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
