"""국토부 실거래 새벽 공개 시각 확인 (OpenTime.yml, 임시 — 1주 정도 기록 후 삭제).
data 브랜치에 저장된 건수와 지금 API 건수를 몇 개 구만 비교해 시각과 함께 찍는다. 수집·저장·배포는 하지 않음."""
import gzip
import json
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import Dashboard as D

STORE = os.environ.get("STORE_DIR", "store")
CODES = {"11680": "강남구", "41135": "성남시 분당구", "26350": "해운대구", "11650": "서초구"}

now = datetime.now(D.KST)
dbs = {}
new, lines = False, []
for code, name in CODES.items():
    key = code[:2]
    if key not in dbs:
        try:
            with gzip.open(os.path.join(STORE, "sale", f"{key}.json.gz"), "rt", encoding="utf-8") as f:
                dbs[key] = json.load(f).get("trades", [])
        except OSError:
            dbs[key] = []
    for ym in D.month_list(now, 2):
        have = sum(1 for t in dbs[key] if t.get("c") == code and t["dt"][:6] == ym)
        try:
            got = len(D.fetch_month("sale", name, code, ym))
        except D.FetchError as e:
            lines.append(f"{name} {ym}: ⚠️ 조회 실패 ({str(e)[:60]})")
            continue
        mark = "🔔" if got != have else "·"
        new |= got != have
        lines.append(f"{name} {ym}: 저장 {have} → API {got} {mark}")

head = f"{now:%m-%d %a %H:%M} KST — " + ("🔔 새 공개 있음" if new else "💤 아직 없음")
print(head)
for l in lines:
    print("   ", l)
s = os.environ.get("GITHUB_STEP_SUMMARY")
if s:
    with open(s, "a", encoding="utf-8") as f:
        f.write(f"### {head}\n\n" + "\n".join(f"- {l}" for l in lines) + "\n")
sys.exit(10 if new else 0)   # 10 = 새 공개 확인 (OpenTime.yml 이 여기서 멈춤)
