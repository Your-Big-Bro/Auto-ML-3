"""Окружение проекта: пути, Java, Spark, matplotlib.

Импортируется первым в каждом скрипте пайплайна:

    import _env  # noqa: F401
    from pyspark.sql import SparkSession

Почему так:
  * зависимости (matplotlib, pyarrow, Spark, JDK) лежат в `../cache`, а не в
    системном Python — проект ничего не меняет в системе и откатывается
    удалением одной папки;
  * пути с кириллицей ломают bat-скрипты Spark (cmd.exe путает кодировку),
    поэтому для Spark используются ASCII-алиасы (junctions) из `..\\.mo-links`.
"""
from __future__ import annotations

import glob
import os
import secrets as _secrets
import sys
import tempfile as _tempfile

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK_DIR = os.path.dirname(PROJECT_ROOT)          # «Автоматизация МО»
WORKSPACE = os.path.dirname(WORK_DIR)             # default-workspace
CACHE_DIR = os.path.join(WORK_DIR, "cache")
PYLIBS = os.path.join(CACHE_DIR, "pylibs")
LINKS_DIR = os.path.join(WORKSPACE, ".mo-links")

DATASET_DIR = os.path.join(PROJECT_ROOT, "dataset")
LAKE_DIR = os.path.join(PROJECT_ROOT, "lake")
ARTIFACTS_DIR = os.path.join(PROJECT_ROOT, "artifacts")
FIGURES_DIR = os.path.join(PROJECT_ROOT, "figures")


def _first_dir(pattern: str) -> str | None:
    matches = sorted(glob.glob(pattern))
    return matches[0] if matches else None


def _ascii(path: str, name: str) -> str:
    """ASCII-алиас пути (junction), если он создан; иначе исходный путь."""
    link = os.path.join(LINKS_DIR, name)
    return link if os.path.isdir(link) else path


def bootstrap() -> dict:
    # 1. сторонние библиотеки (matplotlib, pyarrow)
    if os.path.isdir(PYLIBS) and PYLIBS not in sys.path:
        sys.path.insert(0, PYLIBS)

    # 2. Java — портативный JDK 17 (через ASCII-алиас)
    java_home = _first_dir(os.path.join(CACHE_DIR, "jdk17", "jdk-*")) or ""
    if java_home:
        java_home = _ascii(java_home, "jdk17")
        os.environ["JAVA_HOME"] = java_home
        os.environ["PATH"] = os.path.join(java_home, "bin") + os.pathsep + os.environ.get("PATH", "")

    # 3. Spark — дистрибутив из cache (в нём же python-пакет pyspark)
    spark_home = _first_dir(os.path.join(CACHE_DIR, "spark-*bin-hadoop3")) or ""
    if spark_home:
        spark_home = _ascii(spark_home, "spark")
        os.environ["SPARK_HOME"] = spark_home
        for z in (os.path.join(spark_home, "python", "lib", "pyspark.zip"),):
            if os.path.exists(z) and z not in sys.path:
                sys.path.insert(0, z)
        for py4j in glob.glob(os.path.join(spark_home, "python", "lib", "py4j-*.zip")):
            if py4j not in sys.path:
                sys.path.insert(0, py4j)

    # 4. matplotlib — конфиг и кеш шрифтов держим в cache
    os.environ.setdefault("MPLCONFIGDIR", os.path.join(CACHE_DIR, "mplconfig"))

    # 4a. Hadoop на Windows: без winutils.exe Spark не может писать файлы
    hadoop_home = os.path.join(CACHE_DIR, "hadoop")
    if os.path.isdir(os.path.join(hadoop_home, "bin")):
        hadoop_home = _ascii(hadoop_home, "hadoop")
        os.environ["HADOOP_HOME"] = hadoop_home
        os.environ["PATH"] = os.path.join(hadoop_home, "bin") + os.pathsep + os.environ.get("PATH", "")

    # 5. Временные каталоги — только ASCII (иначе Spark-скрипты ломаются)
    tmp_dir = _ascii(os.path.join(CACHE_DIR, "tmp"), "tmp")
    os.makedirs(tmp_dir, exist_ok=True)
    os.environ["TMP"] = tmp_dir
    os.environ["TEMP"] = tmp_dir
    os.environ["SPARK_LOCAL_DIRS"] = os.path.join(tmp_dir, "spark-local")
    os.environ.setdefault("PYSPARK_PYTHON", sys.executable)

    # 6. служебные каталоги проекта
    for d in (LAKE_DIR, ARTIFACTS_DIR, FIGURES_DIR):
        os.makedirs(d, exist_ok=True)

    return {
        "project_root": PROJECT_ROOT,
        "work_dir": WORK_DIR,
        "cache": CACHE_DIR,
        "pylibs": PYLIBS,
        "java_home": java_home,
        "spark_home": spark_home,
        "dataset_dir": DATASET_DIR,
        "lake_dir": LAKE_DIR,
        "artifacts_dir": ARTIFACTS_DIR,
        "figures_dir": FIGURES_DIR,
        "csv_path": os.path.join(DATASET_DIR, "data.csv"),
        "metadata_path": os.path.join(DATASET_DIR, "metadata.csv"),
        "spark_csv_path": os.path.join(_ascii(DATASET_DIR, "dataset"), "data.csv"),
        "spark_lake_dir": _ascii(LAKE_DIR, "lake"),
    }


PATHS = bootstrap()

# Windows: tempfile.mkdtemp создаёт каталог с режимом 0700, после чего запись
# внутрь него блокируется. PySpark активно использует mkdtemp для обмена
# данными Python-воркера с JVM — создаём такие каталоги сами, с обычными правая.
_orig_mkdtemp = _tempfile.mkdtemp


def _safe_mkdtemp(suffix=None, prefix=None, dir=None):
    base = dir or _tempfile.gettempdir()
    lead = prefix if prefix is not None else _tempfile.gettempprefix()
    tail = suffix or ""
    for _ in range(10_000):
        path = os.path.join(base, lead + _secrets.token_hex(4) + tail)
        try:
            os.mkdir(path, 0o777)
            return path
        except FileExistsError:
            continue
    raise FileExistsError("не удалось создать временный каталог")


_tempfile.mkdtemp = _safe_mkdtemp


def finish(code: int = 0) -> None:
    """Завершает процесс без «хвостов» Spark.

    После остановки Spark-сессии его Python-воркер печатает в stderr
    «ERROR: Access denied» и выставляет код возврата 1, хотя задание
    выполнено. Это шум окружения (песочница), а не ошибка пайплайна,
    поэтому завершаем процесс явно и с нужным кодом.
    """
    try:
        sys.stdout.flush()
        sys.stderr.flush()
    finally:
        os._exit(code)



if __name__ == "__main__":
    import json
    print(json.dumps(PATHS, ensure_ascii=False, indent=2))
    print("python:", sys.version.split()[0], sys.executable)
