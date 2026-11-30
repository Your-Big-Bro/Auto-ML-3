"""Создание SparkSession с настройками проекта (локальный режим)."""
from __future__ import annotations

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _env  # noqa: E402,F401  - настраивает JAVA_HOME, SPARK_HOME, TMP


def get_spark(app_name: str = "automation-mo", master: str = "local[*]",
              driver_memory: str = "6g", shuffle_partitions: int = 16,
              ui: bool = False):
    from pyspark.sql import SparkSession

    builder = (
        SparkSession.builder
        .master(master)
        .appName(app_name)
        .config("spark.ui.enabled", "true" if ui else "false")
        .config("spark.driver.memory", driver_memory)
        .config("spark.sql.shuffle.partitions", str(shuffle_partitions))
        .config("spark.sql.adaptive.enabled", "true")
        .config("spark.sql.adaptive.coalescePartitions.enabled", "true")
        .config("spark.local.dir", os.path.join(os.environ["TMP"], "spark-local"))
        .config("spark.sql.warehouse.dir", os.path.join(_env.PATHS["spark_lake_dir"], "_warehouse"))
        .config("spark.pyspark.python", sys.executable)
        .config("spark.pyspark.driver.python", sys.executable)
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.driver.host", "127.0.0.1")
    )
    spark = builder.getOrCreate()
    spark.sparkContext.setLogLevel("ERROR")
    return spark
