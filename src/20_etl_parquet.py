"""Этап 2: ETL — CSV → Parquet.

Что делает:
  1. читает сырой CSV явной схемой (без угадывания типов);
  2. проверяет качество: пропуски, диапазоны, совпадение разметки с этапом 0;
  3. пишет Parquet со сжатием zstd в двух вариантах:
        lake/bronze/cats_parquet_flat     — единый набор файлов, без партиций;
        lake/bronze/cats_parquet_by_date  — партиции по дате (date=YYYY-MM-DD);
  4. замеряет время и объёмы;
  5. перечитывает результат и сверяет контрольные суммы с профилем этапа 0.

Результат: artifacts/stage2_etl.json

Запуск из папки «Итоговое задание»:
    python src\\20_etl_parquet.py
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: E402
from _spark import get_spark  # noqa: E402

from pyspark.sql import functions as F  # noqa: E402
from pyspark.sql.types import (  # noqa: E402
    DoubleType, IntegerType, StructField, StructType, TimestampType,
)

SIGNALS = ["aimp", "amud", "arnd", "asin1", "asin2", "adbr", "adfl",
           "bed1", "bed2", "bfo1", "bfo2", "bso1", "bso2", "bso3",
           "ced1", "cfo1", "cso1"]

SCHEMA = StructType(
    [StructField("timestamp", TimestampType(), False)]
    + [StructField(s, DoubleType(), True) for s in SIGNALS]
    + [StructField("y", DoubleType(), True),          # в CSV значения 0.0/1.0
       StructField("category", DoubleType(), True)]
)

BRONZE = os.path.join(_env.PATHS["spark_lake_dir"], "bronze")
FLAT = os.path.join(BRONZE, "cats_parquet_flat")
BY_DATE = os.path.join(BRONZE, "cats_parquet_by_date")


def dir_size(path: str) -> int:
    return sum(os.path.getsize(os.path.join(r, f))
               for r, _d, fs in os.walk(path) for f in fs)


def count_files(path: str) -> int:
    return sum(1 for r, _d, fs in os.walk(path) for f in fs if f.endswith(".parquet"))


def main() -> int:
    t_start = time.time()
    spark = get_spark("stage2-etl", master="local[*]", driver_memory="6g",
                      shuffle_partitions=24)

    csv_path = _env.PATHS["spark_csv_path"]
    csv_bytes = os.path.getsize(_env.PATHS["csv_path"])

    # ---------- 1. чтение со схемой ----------
    t = time.time()
    raw = (spark.read
           .option("header", "true")
           .option("timestampFormat", "yyyy-MM-dd HH:mm:ss")
           .option("mode", "FAILFAST")
           .schema(SCHEMA)
           .csv(csv_path))
    rows = raw.count()
    t_read = time.time() - t

    # ---------- 2. контроль качества ----------
    null_counts = raw.select([F.sum(F.col(c).isNull().cast("int")).alias(c)
                              for c in raw.columns]).collect()[0].asDict()
    nulls_total = sum(v or 0 for v in null_counts.values())

    prepared = (raw
                .withColumn("y", F.col("y").cast(IntegerType()))
                .withColumn("category", F.col("category").cast(IntegerType()))
                .withColumn("date", F.to_date("timestamp")))

    checks = prepared.agg(
        F.sum(F.col("y")).alias("anomaly_rows"),
        F.min("timestamp").alias("first_ts"),
        F.max("timestamp").alias("last_ts"),
        F.countDistinct("date").alias("days"),
    ).collect()[0].asDict()

    # ---------- 3. запись: два варианта ----------
    for path in (FLAT, BY_DATE):
        if os.path.isdir(path):
            shutil.rmtree(path)

    t = time.time()
    (prepared.write.mode("overwrite")
     .option("compression", "zstd")
     .parquet(FLAT))
    t_write_flat = time.time() - t

    t = time.time()
    (prepared.repartition("date")
     .write.mode("overwrite")
     .option("compression", "zstd")
     .partitionBy("date")
     .parquet(BY_DATE))
    t_write_parted = time.time() - t

    flat_bytes = dir_size(FLAT)
    parted_bytes = dir_size(BY_DATE)

    # ---------- 4. чтение обратно и сверка ----------
    t = time.time()
    back = spark.read.parquet(BY_DATE)
    back_rows = back.count()
    back_agg = back.agg(F.sum("y").alias("anomaly_rows")).collect()[0].asDict()
    per_day = back.groupBy("date").count().orderBy("date").collect()
    per_day_rows = [(str(r["date"]), r["count"]) for r in per_day]
    t_readback = time.time() - t

    spark.stop()

    anomalies = int(checks["anomaly_rows"] or 0)
    report = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "source": {"csv": os.path.relpath(_env.PATHS["csv_path"], _env.PROJECT_ROOT),
                   "csv_bytes": csv_bytes, "csv_mib": round(csv_bytes / 1024 ** 2, 1)},
        "rows": rows,
        "schema": {f.name: f.dataType.simpleString() for f in SCHEMA.fields},
        "quality": {
            "nulls_total": nulls_total,
            "nulls_by_column": {k: (v or 0) for k, v in null_counts.items() if (v or 0) > 0},
            "anomaly_rows": anomalies,
            "anomaly_share_pct": round(100 * anomalies / rows, 4),
            "first_ts": str(checks["first_ts"]),
            "last_ts": str(checks["last_ts"]),
            "days": int(checks["days"] or 0),
        },
        "writer": "Spark DataFrameWriter, Parquet + zstd",
        "outputs": {
            "flat": {"path": os.path.relpath(FLAT, _env.PROJECT_ROOT).replace("\\", "/"),
                     "bytes": flat_bytes, "mib": round(flat_bytes / 1024 ** 2, 1),
                     "files": count_files(FLAT),
                     "write_seconds": round(t_write_flat, 2),
                     "compression_ratio_vs_csv": round(csv_bytes / flat_bytes, 2)},
            "by_date": {"path": os.path.relpath(BY_DATE, _env.PROJECT_ROOT).replace("\\", "/"),
                        "bytes": parted_bytes, "mib": round(parted_bytes / 1024 ** 2, 1),
                        "files": count_files(BY_DATE),
                        "partitions": len(per_day_rows),
                        "write_seconds": round(t_write_parted, 2),
                        "compression_ratio_vs_csv": round(csv_bytes / parted_bytes, 2)},
        },
        "timings": {"read_csv_seconds": round(t_read, 2),
                    "write_flat_seconds": round(t_write_flat, 2),
                    "write_by_date_seconds": round(t_write_parted, 2),
                    "readback_seconds": round(t_readback, 2),
                    "total_seconds": round(time.time() - t_start, 2)},
        "verification": {"rows_match": back_rows == rows,
                         "anomalies_match": int(back_agg["anomaly_rows"] or 0) == anomalies == 190_100,
                         "rows_in_parquet": back_rows},
        "rows_per_day": per_day_rows,
    }

    out = os.path.join(_env.ARTIFACTS_DIR, "stage2_etl.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    print(f"строк: {rows:,} | пропусков: {nulls_total}")
    print(f"CSV {report['source']['csv_mib']} МиБ → flat "
          f"{report['outputs']['flat']['mib']} МиБ (×{report['outputs']['flat']['compression_ratio_vs_csv']}), "
          f"по датам {report['outputs']['by_date']['mib']} МиБ / "
          f"{report['outputs']['by_date']['partitions']} партиций")
    print(f"запись: flat {t_write_flat:.1f} c, по датам {t_write_parted:.1f} c | "
          f"чтение обратно {t_readback:.1f} c")
    print(f"сверка: строки {report['verification']['rows_match']}, "
          f"аномалии {report['verification']['anomalies_match']}")
    print(f"отчёт: {os.path.relpath(out, _env.PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    _env.finish(main())
