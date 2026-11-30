"""Этап 1: проверка окружения - Spark, Java, Python, библиотеки.

Запускает маленькое задание на local[*], замеряет время и сохраняет отчёт в
artifacts/stage1_env.json. Это точка входа для воспроизведения: если скрипт
проходит, окружение живёт.
"""
from __future__ import annotations

import json
import os
import platform
import sys
import time
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: E402
from _spark import get_spark  # noqa: E402

import matplotlib  # noqa: E402
import pyarrow  # noqa: E402


def main() -> int:
    t0 = time.time()
    spark = get_spark("stage1-env-check", master="local[*]", driver_memory="4g",
                      shuffle_partitions=8)
    spark_version = spark.version
    java_version = spark.sparkContext._jvm.System.getProperty("java.version")

    # небольшое, но настоящее задание: агрегация по 1 млн строк
    t1 = time.time()
    total = spark.range(0, 1_000_000, numPartitions=8).selectExpr("id % 7 AS grp").groupBy("grp").count()
    rows = total.collect()
    agg_seconds = time.time() - t1

    partitions = spark.sparkContext.defaultParallelism
    app_id = spark.sparkContext.applicationId
    spark.stop()

    report = {
        "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "python": {"version": sys.version.split()[0], "executable": sys.executable},
        "platform": platform.platform(),
        "java": {"version": java_version, "home": os.environ.get("JAVA_HOME", "")},
        "spark": {
            "version": spark_version,
            "home": os.environ.get("SPARK_HOME", ""),
            "master": "local[*]",
            "default_parallelism": partitions,
            "app_id": app_id,
        },
        "libs": {"matplotlib": matplotlib.__version__, "pyarrow": pyarrow.__version__},
        "check": {
            "task": "range(1e6) -> groupBy(id % 7) -> count",
            "groups": {str(r["grp"]): r["count"] for r in rows},
            "seconds": round(agg_seconds, 2),
            "total_seconds_including_startup": round(time.time() - t0, 2),
        },
        "status": "ok",
    }

    out = os.path.join(_env.ARTIFACTS_DIR, "stage1_env.json")
    with open(out, "w", encoding="utf-8") as fh:
        json.dump(report, fh, ensure_ascii=False, indent=2)

    print(f"python {report['python']['version']} | java {java_version} | spark {spark_version}")
    print(f"ядер в local[*]: {partitions}")
    print(f"агрегация 1 млн строк: {agg_seconds:.2f} c")
    print(f"отчёт: {os.path.relpath(out, _env.PROJECT_ROOT)}")
    return 0


if __name__ == "__main__":
    _env.finish(main())

