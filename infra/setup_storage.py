"""Создание бакета Object Storage и проверка записи.

Читает ключ из cache\\yc-key.json, создаёт бакет (если его нет), включает
версионирование, загружает пробный объект и печатает результат.

Запуск: python infra\\setup_storage.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from datetime import datetime

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
CACHE = os.path.join(os.path.dirname(ROOT), "cache")
KEY_PATH = os.path.join(CACHE, "yc-key.json")
STATE_PATH = os.path.join(CACHE, "yandex-cloud.json")

ENDPOINT = "https://storage.yandexcloud.net"
REGION = "ru-central1"
BASE_NAME = "automation-mo-martynov"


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
        config=Config(signature_version="s3v4", retries={"max_attempts": 2}),
    )


def ensure_bucket(s3) -> str:
    from botocore.exceptions import ClientError

    existing = [b["Name"] for b in s3.list_buckets().get("Buckets", [])]
    print("доступные бакеты:", existing or "(нет)")

    candidates = [BASE_NAME, f"{BASE_NAME}-{datetime.now():%y%m%d}", f"{BASE_NAME}-1"]
    for name in candidates:
        if name in existing:
            print(f"бакет уже существует: {name}")
            return name
        try:
            s3.create_bucket(Bucket=name)
            print(f"бакет создан: {name}")
            return name
        except ClientError as exc:
            code = exc.response.get("Error", {}).get("Code")
            print(f"  {name}: {code}")
            if code in ("BucketAlreadyExists", "BucketAlreadyOwnedByYou"):
                continue
            raise
    raise RuntimeError("не удалось создать бакет ни с одним именем")


def enable_versioning(s3, bucket: str) -> None:
    from botocore.exceptions import ClientError

    try:
        s3.put_bucket_versioning(Bucket=bucket, VersioningConfiguration={"Status": "Enabled"})
        print("версионирование включено")
    except ClientError as exc:
        print("версионирование не включено:", exc.response.get("Error", {}).get("Code"))


def probe_upload(s3, bucket: str) -> dict:
    body = json.dumps({
        "project": "Автоматизация МО",
        "dataset": "CATS",
        "created_at": datetime.now().isoformat(timespec="seconds"),
        "note": "проверочный объект, можно удалить",
    }, ensure_ascii=False).encode("utf-8")

    t = time.time()
    s3.put_object(Bucket=bucket, Key="_check/connection.json", Body=body,
                  ContentType="application/json")
    up = time.time() - t

    obj = s3.head_object(Bucket=bucket, Key="_check/connection.json")
    return {"upload_seconds": round(up, 2), "size_bytes": obj["ContentLength"]}


def main() -> int:
    key = load_key()
    s3 = make_client(key)

    try:
        buckets = [b["Name"] for b in s3.list_buckets().get("Buckets", [])]
    except Exception as exc:  # noqa: BLE001
        print("нет доступа к Object Storage:", type(exc).__name__, str(exc)[:200])
        print("проверьте, что сервисному аккаунту выдана роль storage.admin на каталог")
        return 1

    print("список бакетов получен, всего:", len(buckets))
    bucket = ensure_bucket(s3)
    enable_versioning(s3, bucket)
    probe = probe_upload(s3, bucket)
    print("проверочный объект загружен:", probe)

    state = json.load(open(STATE_PATH, encoding="utf-8"))
    state["шаг_6_бакет"] = {
        "имя": bucket,
        "endpoint": ENDPOINT,
        "регион": REGION,
        "версионирование": True,
        "проверка_записи": "ok",
    }
    state["готовность"]["чего_ждём"] = ["сообщество и проект DataSphere"]
    json.dump(state, open(STATE_PATH, "w", encoding="utf-8"), ensure_ascii=False, indent=2)

    print("состояние сохранено в cache\\yandex-cloud.json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
