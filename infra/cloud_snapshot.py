"""Снимок состояния Object Storage: объекты, объёмы, версии, классы хранения.

Данные складываются в artifacts/cloud_snapshot.json и используются в отчёте.

Запуск: python infra\\cloud_snapshot.py
"""
from __future__ import annotations

import json
import os
from collections import Counter, defaultdict
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CACHE = os.path.join(os.path.dirname(ROOT), "cache")
KEY_PATH = os.path.join(CACHE, "yc-key.json")
OUT = os.path.join(ROOT, "artifacts", "cloud_snapshot.json")

ENDPOINT = "https://storage.yandexcloud.net"
REGION = "ru-central1"
BUCKET = "automation-mo-martynov"


def main() -> int:
    import boto3
    from botocore.config import Config

    key = json.loads(open(KEY_PATH, "rb").read().decode("utf-8-sig"))
    s3 = boto3.client(
        "s3",
        endpoint_url=ENDPOINT,
        aws_access_key_id=key["key_id"],
        aws_secret_access_key=key["secret"],
        region_name=REGION,
        config=Config(signature_version="s3v4"),
    )

    # объекты
    objects = []
    token = None
    while True:
        kw = {"Bucket": BUCKET}
        if token:
            kw["ContinuationToken"] = token
        resp = s3.list_objects_v2(**kw)
        for obj in resp.get("Contents", []):
            objects.append({
                "key": obj["Key"],
                "size": obj["Size"],
                "modified": obj["LastModified"].isoformat(),
                "storage_class": obj.get("StorageClass", "STANDARD"),
            })
        if not resp.get("IsTruncated"):
            break
        token = resp.get("NextContinuationToken")

    total_bytes = sum(o["size"] for o in objects)
    by_prefix_count = Counter(o["key"].split("/")[0] for o in objects)
    by_prefix_bytes = defaultdict(int)
    for o in objects:
        by_prefix_bytes[o["key"].split("/")[0]] += o["size"]

    # версии и служебные настройки
    try:
        versioning = s3.get_bucket_versioning(Bucket=BUCKET).get("Status")
    except Exception:  # noqa: BLE001
        versioning = None

    versions = 0
    try:
        vtoken = None
        while True:
            kw = {"Bucket": BUCKET}
            if vtoken:
                kw["KeyMarker"] = vtoken
            r = s3.list_object_versions(**kw)
            versions += len(r.get("Versions", []))
            if not r.get("IsTruncated"):
                break
            vtoken = r.get("NextKeyMarker")
    except Exception:  # noqa: BLE001
        versions = None

    newest = max((o["modified"] for o in objects), default=None)
    oldest = min((o["modified"] for o in objects), default=None)

    snapshot = {
        "сформировано": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "источник": "прямой запрос к Object Storage через S3 API",
        "бакет": {
            "имя": BUCKET,
            "эндпоинт": ENDPOINT,
            "регион": REGION,
            "версионирование": versioning,
            "объектов": len(objects),
            "версий_объектов": versions,
            "объём_байт": total_bytes,
            "объём_гб": round(total_bytes / 1024 ** 3, 3),
            "объём_мб": round(total_bytes / 1024 ** 2, 1),
            "самый_старый_объект": oldest,
            "самый_новый_объект": newest,
        },
        "по_префиксам": [
            {"префикс": p, "объектов": by_prefix_count[p],
             "мб": round(by_prefix_bytes[p] / 1024 ** 2, 1)}
            for p in sorted(by_prefix_count, key=lambda x: -by_prefix_bytes[x])
        ],
        "крупнейшие_объекты": sorted(objects, key=lambda o: -o["size"])[:5],
        "классы_хранения": dict(Counter(o["storage_class"] for o in objects)),
    }

    json.dump(snapshot, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    b = snapshot["бакет"]
    print(f"объектов: {b['объектов']}, версий: {b['версий_объектов']}, "
          f"объём: {b['объём_мб']} МБ ({b['объём_гб']} ГБ)")
    print(f"версионирование: {b['версионирование']}")
    for row in snapshot["по_префиксам"]:
        print(f"  {row['префикс']:12s} {row['объектов']:4d} объектов  {row['мб']:8.1f} МБ")
    print("сохранено:", os.path.relpath(OUT, ROOT))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
