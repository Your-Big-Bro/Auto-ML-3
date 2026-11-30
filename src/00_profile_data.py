#!/usr/bin/env python3
"""Профилирование датасета CATS без внешних зависимостей.

Читает dataset/data.csv потоково и собирает:
  * схему (число и типы колонок),
  * статистики по каждому сигналу (min/max/mean/std, пропуски),
  * разметку (доля аномальных секунд, распределение категорий),
  * временную ось (первый/последний timestamp, шаг, пропуски, дубликаты).

Результат: artifacts/profile.json + краткая сводка в stdout.

Запуск из папки «Итоговое задание»:
    python src/00_profile_data.py
"""
from __future__ import annotations

import csv
import json
import math
import os
import sys
from datetime import datetime, timedelta

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CSV_PATH = os.path.join(ROOT, "dataset", "data.csv")
META_PATH = os.path.join(ROOT, "dataset", "metadata.csv")
OUT_PATH = os.path.join(ROOT, "artifacts", "profile.json")

TS_FORMAT = "%Y-%m-%d %H:%M:%S"


def main() -> int:
    if not os.path.exists(CSV_PATH):
        print(f"Не найден файл данных: {CSV_PATH}", file=sys.stderr)
        return 1

    stats: dict[str, dict] = {}
    columns: list[str] = []
    signal_cols: list[str] = []
    n_rows = 0
    anomaly_rows = 0
    categories: dict[str, int] = {}
    empty_cells = 0

    first_ts: datetime | None = None
    last_ts: datetime | None = None
    prev_ts: datetime | None = None
    step_hist: dict[int, int] = {}
    duplicates = 0
    backward_steps = 0

    with open(CSV_PATH, newline="", encoding="utf-8") as fh:
        reader = csv.reader(fh)
        header = next(reader)
        columns = header
        ts_idx = header.index("timestamp")
        y_idx = header.index("y")
        cat_idx = header.index("category")
        signal_cols = [c for i, c in enumerate(header)
                       if i not in (ts_idx, y_idx, cat_idx)]
        signal_idx = [(header.index(c), c) for c in signal_cols]
        stats = {c: {"n": 0, "min": math.inf, "max": -math.inf,
                     "sum": 0.0, "sum_sq": 0.0} for c in signal_cols}

        for row in reader:
            n_rows += 1
            if not row:
                continue

            ts_raw = row[ts_idx]
            ts = datetime.strptime(ts_raw, TS_FORMAT)
            if first_ts is None:
                first_ts = ts
            if prev_ts is not None:
                delta = int((ts - prev_ts).total_seconds())
                step_hist[delta] = step_hist.get(delta, 0) + 1
                if delta == 0:
                    duplicates += 1
                elif delta < 0:
                    backward_steps += 1
            prev_ts = ts
            last_ts = ts

            if float(row[y_idx]) != 0.0:
                anomaly_rows += 1

            cat_val = str(int(float(row[cat_idx])))
            categories[cat_val] = categories.get(cat_val, 0) + 1

            for idx, c in signal_idx:
                raw = row[idx]
                if raw == "":
                    empty_cells += 1
                    continue
                try:
                    v = float(raw)
                except ValueError:
                    empty_cells += 1
                    continue
                if math.isnan(v) or math.isinf(v):
                    empty_cells += 1
                    continue
                s = stats[c]
                s["n"] += 1
                s["sum"] += v
                s["sum_sq"] += v * v
                if v < s["min"]:
                    s["min"] = v
                if v > s["max"]:
                    s["max"] = v

    signal_summary = {}
    for c in signal_cols:
        s = stats[c]
        n = s["n"] or 1
        mean = s["sum"] / n
        var = max(s["sum_sq"] / n - mean * mean, 0.0)
        signal_summary[c] = {
            "min": round(s["min"], 6) if s["n"] else None,
            "max": round(s["max"], 6) if s["n"] else None,
            "mean": round(mean, 6),
            "std": round(math.sqrt(var), 6),
            "non_null": s["n"],
        }

    # разметка аномалий из metadata.csv
    meta_rows = []
    if os.path.exists(META_PATH):
        with open(META_PATH, newline="", encoding="utf-8") as fh:
            mreader = csv.DictReader(fh)
            for r in mreader:
                start = datetime.strptime(r["start_time"], TS_FORMAT)
                end = datetime.strptime(r["end_time"], TS_FORMAT)
                meta_rows.append({
                    "start": r["start_time"],
                    "end": r["end_time"],
                    "duration_s": int((end - start).total_seconds()),
                    "root_cause": r["root_cause"],
                    "affected": r["affected"],
                    "category": int(r["category"]),
                })

    durations = [m["duration_s"] for m in meta_rows]
    by_category: dict[int, int] = {}
    by_root: dict[str, int] = {}
    for m in meta_rows:
        by_category[m["category"]] = by_category.get(m["category"], 0) + 1
        by_root[m["root_cause"]] = by_root.get(m["root_cause"], 0) + 1

    nominal_until = first_ts + timedelta(seconds=1_000_000) if first_ts else None

    result = {
        "generated_at": datetime.now().strftime(TS_FORMAT),
        "file": {"path": os.path.relpath(CSV_PATH, ROOT),
                 "size_bytes": os.path.getsize(CSV_PATH)},
        "shape": {"rows": n_rows, "columns": len(columns), "column_names": columns},
        "signals": signal_summary,
        "missing_cells": empty_cells,
        "timeline": {
            "first": first_ts.strftime(TS_FORMAT) if first_ts else None,
            "last": last_ts.strftime(TS_FORMAT) if last_ts else None,
            "span_hours": round((last_ts - first_ts).total_seconds() / 3600, 2) if first_ts else None,
            "step_seconds_hist": {str(k): v for k, v in sorted(step_hist.items())},
            "duplicate_timestamps": duplicates,
            "backward_steps": backward_steps,
            "nominal_prefix_until": nominal_until.strftime(TS_FORMAT) if nominal_until else None,
        },
        "labels": {
            "anomaly_rows_in_csv": anomaly_rows,
            "anomaly_share_pct": round(100 * anomaly_rows / n_rows, 4) if n_rows else 0,
            "category_rows_in_csv": dict(sorted(categories.items(), key=lambda kv: int(kv[0]))),
            "metadata_segments": len(meta_rows),
            "segments_by_category": {str(k): v for k, v in sorted(by_category.items())},
            "segments_by_root_cause": dict(sorted(by_root.items(), key=lambda kv: -kv[1])),
            "duration_s": {
                "min": min(durations) if durations else None,
                "median": sorted(durations)[len(durations) // 2] if durations else None,
                "max": max(durations) if durations else None,
                "total": sum(durations) if durations else None,
            },
        },
    }

    os.makedirs(os.path.dirname(OUT_PATH), exist_ok=True)
    with open(OUT_PATH, "w", encoding="utf-8") as fh:
        json.dump(result, fh, ensure_ascii=False, indent=2)

    print(f"строк: {n_rows:,} | колонок: {len(columns)}")
    print(f"период: {result['timeline']['first']} → {result['timeline']['last']} "
          f"({result['timeline']['span_hours']} ч)")
    print(f"аномальных секунд: {anomaly_rows:,} ({result['labels']['anomaly_share_pct']}%)")
    print(f"сегментов в metadata: {len(meta_rows)} | категорий: {len(by_category)}")
    print(f"пропусков: {empty_cells} | дубликатов меток: {duplicates} | откатов времени: {backward_steps}")
    print(f"сохранено: {os.path.relpath(OUT_PATH, ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
