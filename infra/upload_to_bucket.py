"""Загрузка артефактов проекта в Object Storage.

Что загружается:
  artifacts/          — JSON с метриками этапов
  figures/            — графики (для отчёта и ноутбука)
  report/             — DOCX и PPTX
  datasphere/         — ноутбук
  lake/silver/        — Parquet с признаками (партиции по дате)
  lake/bronze/        — Parquet с исходными данными (по дате)

Повторный запуск не перезаливает объекты с тем же размером.

Запуск: python infra\\upload_to_bucket.py [--skip-bronze] [--skip-silver]
"""
from __future__ import annotations

import json
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CACHE = os.path.join(os.path.dirname(ROOT), "cache")
KEY_PATH = os.path.join(CACHE, "yc-key.json")
STATE_PATH = os.path.join(CACHE, "yandex-cloud.json")

ENDPOINT = "https://storage.yandexcloud.net"
REGION = "ru-central1"


def load_key() -> dict:
    with open(KEY_PATH, "rb") as fh:
        return json.loads(fh.read().decode("utf-8-sig"))


def make_client(key: dict):
    import boto3
    from botocore.config import Config

    return boto3.client(
        "s3",
        endpoint_url=ENDPOINT,
        aws_access_key_id=key["key_id"],
        aws_secret_access_key=key["secret"],
        region_name=REGION,
        config=Config(signature_version="s3v4",
                      max_pool_connections=8,
                      retries={"max_attempts": 3}),
    )


def iter_files(base: str, prefix: str):
    for dirpath, _dirs, files in os.walk(base):
        for name in files:
            if name.endswith(".crc") or name.startswith("."):
                continue
            full = os.path.join(dirpath, name)
            rel = os.path.relpath(full, base).replace("\\", "/")
            yield full, f"{prefix}/{rel}"


def main() -> int:
    args = set(sys.argv[1:])
    key = load_key()
    state = json.load(open(STATE_PATH, encoding="utf-8"))
    bucket = state["шаг_6_бакет"]["имя"]
    s3 = make_client(key)

    # существующие объекты: ключ -> размер
    existing = {}
    token = None
    while True:
        kwargs = {"Bucket": bucket}
        if token:
            kwargs["ContinuationToken"] = token
        resp = s3.list_objects_v2(**kwargs)
        for obj in resp.get("Contents", []):
            existing[obj["Key"]] = obj["Size"]
        if not resp.get("IsTruncated"):
            break
        token = resp.get("NextContinuationToken")

    groups = [
        ("artifacts", os.path.join(ROOT, "artifacts"), "artifacts"),
        ("figures", os.path.join(ROOT, "figures"), "figures"),
        ("datasphere", os.path.join(ROOT, "datasphere"), "datasphere"),
        ("infra", os.path.join(ROOT, "infra"), "infra"),
    ]
    if "--skip-silver" not in args:
        groups.append(("silver", os.path.join(ROOT, "lake", "silver"), "silver"))
    if "--skip-bronze" not in args:
        groups.append(("bronze", os.path.join(ROOT, "lake", "bronze"), "bronze"))

    # документы отчёта
    report_files = []
    for name in os.listdir(ROOT):
        if name.lower().endswith((".docx", ".pptx", ".pdf")):
            report_files.append((os.path.join(ROOT, name), f"report/{name}"))

    queue = list(report_files)
    for _label, base, prefix in groups:
        if os.path.isdir(base):
            queue.extend(iter_files(base, prefix))

    total = len(queue)
    print(f"файлов к загрузке: {total}", flush=True)
    uploaded = skipped = 0
    bytes_up = 0
    t0 = time.time()
    last_report = 0

    for i, (path, key_name) in enumerate(queue, 1):
        size = os.path.getsize(path)
        if existing.get(key_name) == size:
            skipped += 1
            continue
        s3.upload_file(path, bucket, key_name)
        uploaded += 1
        bytes_up += size
        if time.time() - last_report > 15:
            last_report = time.time()
            mb = bytes_up / 1024 ** 2
            print(f"  {i}/{total} файлов, загружено {uploaded}, {mb:.0f} МБ, "
                  f"{mb / max(time.time() - t0, 1):.1f} МБ/с", flush=True)

    mb = bytes_up / 1024 ** 2
    print(f"готово: загружено {uploaded}, пропущено {skipped}, {mb:.0f} МБ за "
          f"{time.time() - t0:.0f} с")

    state["шаг_6_бакет"]["загружено_файлов"] = uploaded + skipped
    state["шаг_6_бакет"]["объём_мб"] = round(mb, 1)
    state["готовность"]["чего_ждём"] = [x for x in state["готовность"]["чего_ждём"]
                                        if "загрузка" not in x]
    json.dump(state, open(STATE_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
