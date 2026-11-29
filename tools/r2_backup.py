"""수집 데이터 백업: 폴더를 하나의 tar 로 묶어 R2 에 날짜별로 올리고 최근 KEEP 개만 남김.

    python tools/r2_backup.py hist history      # → backups/history/20261130.tar
    python tools/r2_backup.py store data

- 비공개 버킷 nextdoorprice-backup 에 올림 (없으면 만들어 봄).
- 버킷을 만들 권한이 없으면, 공개 데이터 버킷 안의 추측할 수 없는 경로(비밀키 해시)에 올림 — 목록 보기가 막혀 있어 주소를 모르면 못 받음.
환경변수: R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY
"""
import hashlib
import os
import sys
import tarfile
import tempfile
from datetime import datetime, timedelta, timezone

import boto3
from botocore.config import Config

KEEP = 5
src, name = sys.argv[1], sys.argv[2]
if not os.path.isdir(src) or not os.listdir(src):
    sys.exit(f"백업할 것 없음: {src}")
s3 = boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                  aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                  region_name="auto", config=Config(retries={"max_attempts": 5, "mode": "standard"}))

bucket, prefix = "nextdoorprice-backup", f"backups/{name}/"
try:
    s3.head_bucket(Bucket=bucket)
except Exception:
    try:
        s3.create_bucket(Bucket=bucket)
    except Exception as e:
        print(f"비공개 백업 버킷을 쓸 수 없어 데이터 버킷의 비밀 경로에 올림 ({type(e).__name__})")
        bucket = os.environ.get("R2_BUCKET", "nextdoorprice-data")
        sec = os.environ["R2_SECRET_ACCESS_KEY"]
        prefix = "bk-" + hashlib.sha256(("backup-v2|" + sec).encode()).hexdigest()[:32] + f"/{name}/"
        old = "bk-" + hashlib.sha256(("backup|" + sec).encode()).hexdigest()[:32] + "/"   # 예전 경로 (실행 기록에 노출됨) → 지움
        for o in s3.list_objects_v2(Bucket=bucket, Prefix=old).get("Contents", []):
            s3.delete_object(Bucket=bucket, Key=o["Key"])

day = datetime.now(timezone(timedelta(hours=9))).strftime("%Y%m%d")
with tempfile.TemporaryDirectory() as td:
    tp = os.path.join(td, f"{day}.tar")
    with tarfile.open(tp, "w") as t:   # 안의 파일이 이미 gz 라 다시 압축하지 않음
        t.add(src, arcname=name, filter=lambda ti: None if "/.git" in ti.name or ti.name.endswith("/.git") else ti)
    size = os.path.getsize(tp)
    s3.upload_file(tp, bucket, prefix + f"{day}.tar")
print(f"💾 백업 {name}: {size / 1e6:.0f}MB · {day}")   # 경로는 기록에 남기지 않음 (실행 기록은 공개될 수 있음)

keys = sorted(o["Key"] for o in s3.list_objects_v2(Bucket=bucket, Prefix=prefix).get("Contents", []))
for k in keys[:-KEEP]:
    s3.delete_object(Bucket=bucket, Key=k)
    print(f"🧹 오래된 백업 지움: {k.rsplit('/', 1)[-1]}")
