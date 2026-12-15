"""R2 업로드: 폴더 안 파일 중 바뀐 것만 올림 (내용 해시를 store/r2_manifest.json 에 기록).

    python tools/r2_upload.py r2out store/r2_manifest.json
환경변수: R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET(기본 nextdoorprice-data)
"""
import hashlib
import json
import mimetypes
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import boto3
from botocore.config import Config

src, man_path = sys.argv[1], sys.argv[2]
bucket = os.environ.get("R2_BUCKET", "nextdoorprice-data")
s3 = boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                  aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                  region_name="auto", config=Config(retries={"max_attempts": 5, "mode": "standard"}, max_pool_connections=32))
man = {}
if os.path.exists(man_path):
    with open(man_path) as f:
        man = json.load(f)
todo = []
for root, _, files in os.walk(src):
    for fn in files:
        p = os.path.join(root, fn)
        key = os.path.relpath(p, src).replace(os.sep, "/")
        with open(p, "rb") as f:
            data = f.read()
        h = hashlib.md5(data).hexdigest()
        if man.get(key) != h:
            todo.append((key, data, h))


def put(item):
    """파일 하나 — 실패하면 그 파일만 3번까지 다시 (한 파일 오류로 전체 업로드가 멈추지 않게)."""
    key, data, h = item
    ct = mimetypes.guess_type(key)[0] or "application/octet-stream"
    if ct == "application/json":
        ct += "; charset=utf-8"
    for i in range(3):
        try:
            s3.put_object(Bucket=bucket, Key=key, Body=data, ContentType=ct, CacheControl="public, max-age=300")
            return key, h
        except Exception as e:
            err = e
            time.sleep(2 * (i + 1))
    return key, err


done, bad = 0, []
for rnd in range(2):   # 1차에서 실패한 파일만 모아 한 번 더 (동시 요청 줄여서)
    with ThreadPoolExecutor(24 if rnd == 0 else 4) as ex:
        for key, r in ex.map(put, todo):
            if isinstance(r, Exception):
                bad.append((key, r))
            else:
                man[key] = r
                done += 1
    if not bad:
        break
    left = {k for k, _ in bad}
    todo, bad = [x for x in todo if x[0] in left], ([] if rnd == 0 else bad)
with open(man_path, "w") as f:   # 올라간 파일은 기록 → 다음 실행은 실패한 파일만 다시
    json.dump(man, f, separators=(",", ":"))
print(f"☁️ R2 업로드: 바뀐 파일 {done}개 (전체 {len(man)}개)" + (f" · 실패 {len(bad)}개 (다음 실행에서 다시)" if bad else ""))
if bad:
    print("  예:", ", ".join(f"{k} ({type(e).__name__})" for k, e in bad[:5]))
    if len(bad) > max(50, 0.02 * (done + len(bad))):   # 많이 실패하면 (R2 장애·키 문제) 배포 멈춤. 몇 개뿐이면 배포는 계속, 그 파일만 다음 실행에서
        sys.exit(1)
