"""카페 공유 도우미 빠른 배포: templates/kshare.html 만 다시 그려 R2 pages/ks/{해시}.html 로 올림 (전체 배포 30분 → 1~2분).

    python tools/ks_fast.py
환경변수: SHARE_PATH (숨은 주소 — 값은 찍지 않음), R2_ACCOUNT_ID, R2_ACCESS_KEY_ID, R2_SECRET_ACCESS_KEY, R2_BUCKET(기본 nextdoorprice-data)
지역 목록(sidos)은 마지막 전체 배포가 함께 올린 pages/ks/{해시}.json 을 그대로 씀. 껍데기(숨은 주소 index.html)는 전체 배포(national.py)가 만듦.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timedelta, timezone

import boto3
from botocore.config import Config
from jinja2 import Environment, FileSystemLoader

share = re.sub(r"[^A-Za-z0-9_-]", "", os.environ.get("SHARE_PATH", ""))
if len(share) < 12:
    sys.exit("SHARE_PATH 없음")
key = hashlib.sha256(share.encode()).hexdigest()[:24]
bucket = os.environ.get("R2_BUCKET", "nextdoorprice-data")
s3 = boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                  aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                  region_name="auto", config=Config(retries={"max_attempts": 5, "mode": "standard"}))
try:
    ctx = json.loads(s3.get_object(Bucket=bucket, Key=f"pages/ks/{key}.json")["Body"].read())
except Exception as e:   # 아직 새 구조로 전체 배포를 한 번도 안 했음
    sys.exit(f"지역 목록 없음 ({type(e).__name__}) — 전체 배포(Dashboard.yml)를 한 번 먼저 돌려 주세요")
today = (datetime.now(timezone.utc) + timedelta(hours=9)).strftime("%Y%m%d")
html = Environment(loader=FileSystemLoader("templates")).get_template("kshare.html").render(today=today, sidos=ctx["sidos"])
with tempfile.TemporaryDirectory() as d:   # 스크립트 문법 검사 (오류면 안 올림 — 지금 화면 그대로)
    with open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f:
        f.write(html)
    if subprocess.run([sys.executable, "tools/js_check.py", d]).returncode:
        sys.exit("스크립트 문법 오류 — 올리지 않음")
s3.put_object(Bucket=bucket, Key=f"pages/ks/{key}.html", Body=html.encode("utf-8"), ContentType="text/html; charset=utf-8")
print(f"✅ 카페 공유 도우미 올림 ({len(html):,}자 · {today}) — 5분 안에 반영 (새로고침)")
