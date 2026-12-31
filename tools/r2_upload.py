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
                  region_name="auto", config=Config(retries={"max_attempts": 5, "mode": "standard"}, max_pool_connections=64))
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


def why_changed(items, k=6):
    """바뀐 파일이 아주 많을 때 몇 개만 R2 의 예전 내용과 비교해 어디가 바뀌었는지 찍음 (매일 단지 페이지가 거의 다 바뀌는 이유 찾기, 1.1).
    공개 페이지 내용이라 로그에 남아도 됨 — 앞뒤 40자만."""
    import difflib
    pick = [x for x in items if x[0].startswith("pages/") and x[0].endswith(".html")]
    for key, data, _ in pick[::max(1, len(pick) // k)][:k]:
        try:
            old = s3.get_object(Bucket=bucket, Key=key)["Body"].read().decode("utf-8", "replace")
        except Exception as e:
            print(f"  🔍 {key}: 예전 내용 없음 ({type(e).__name__})")
            continue
        new = data.decode("utf-8", "replace")
        ops = [o for o in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes() if o[0] != "equal"]
        print(f"  🔍 {key}: 바뀐 곳 {len(ops)}군데")
        for tag, i1, i2, j1, j2 in ops[:4]:
            print(f"     {tag}: …{old[max(0, i1 - 40):i2 + 20]!r} → …{new[max(0, j1 - 40):j2 + 20]!r}"[:400])


if len(todo) > 3000 and os.environ.get("R2_WHY", "1") == "1":
    why_changed(todo)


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
    with ThreadPoolExecutor(48 if rnd == 0 else 4) as ex:   # 24 → 48 (1.1: 바뀐 파일 4.7만 개에 24분)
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
