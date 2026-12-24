"""건축HUB(건축물대장) 접속 확인 — 연결이 끊기는 게 동시 연결 때문인지, 아예 막힌 것인지.
    python tools/conn_probe.py [천천히 몇 번=10] [쉬는 초=3] [동시 몇 개=12]
  ① 비교용: 국토부 실거래(같은 apis.data.go.kr) 1번  ② 건축물대장 전유공용·표제부를 한 번에 1개씩 천천히  ③ 동시에 여러 개
  찍는 것: 몇 번째 · 걸린 초 · HTTP 상태 · resultCode · 실패 종류 (인증키·주소는 찍지 않음)
"""
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import requests

KEY = requests.utils.unquote(os.environ.get("MOLIT_API_KEY", ""))
N, GAP, PAR = (int(sys.argv[1]) if len(sys.argv) > 1 else 10), (float(sys.argv[2]) if len(sys.argv) > 2 else 3), (int(sys.argv[3]) if len(sys.argv) > 3 else 12)
RT = "https://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev"
EX = "https://apis.data.go.kr/1613000/BldRgstHubService/getBrExposPubuseAreaInfo"
TI = "https://apis.data.go.kr/1613000/BldRgstHubService/getBrTitleInfo"
LOT = {"sigunguCd": "26290", "bjdongCd": "10900", "platGbCd": "0", "bun": "0395", "ji": "0000"}   # 부산 남구 문현동 395 (문현삼성)


def one(tag, url, prm):
    t = time.time()
    try:
        r = requests.get(url, params=dict(prm, serviceKey=KEY), timeout=(5, 30))
        s = " ".join(r.text.split())
        code = s.split("<resultCode>")[1].split("<")[0] if "<resultCode>" in s else (s.split('"resultCode":"')[1].split('"')[0] if '"resultCode":"' in s else "")
        msg = s.split("<resultMsg>")[1].split("<")[0] if "<resultMsg>" in s else (s.split('"resultMsg":"')[1].split('"')[0] if '"resultMsg":"' in s else "")
        out = f"HTTP {r.status_code} · resultCode {code or '-'} {msg[:60]}" + ("" if code or r.ok else f" · {s[:120]}")
    except Exception as e:
        out = f"실패 {type(e).__name__}"
    print(f"  {tag} {time.time() - t:5.1f}초 · {out}", flush=True)
    return out.startswith("HTTP 200")


print(f"### ① 비교용 국토부 실거래 1번 (같은 서버)", flush=True)
one("실거래", RT, {"LAWD_CD": "26290", "DEAL_YMD": "202611", "pageNo": 1, "numOfRows": 10})
print(f"\n### ② 건축물대장 한 번에 1개씩 {N}번 ({GAP:g}초 쉼)", flush=True)
ok = 0
for i in range(N):
    ok += one(f"전유공용 {i + 1:2d}", EX, dict(LOT, numOfRows=100, pageNo=1, _type="json"))
    time.sleep(GAP)
ok2 = one("표제부    ", TI, dict(LOT, numOfRows=10, pageNo=1, _type="json"))
print(f"  → 천천히: {ok}/{N} 성공 · 표제부 {'성공' if ok2 else '실패'}", flush=True)
print(f"\n### ③ 동시에 {PAR}개", flush=True)
with ThreadPoolExecutor(PAR) as ex:
    res = list(ex.map(lambda i: one(f"동시 {i + 1:2d}", EX, dict(LOT, numOfRows=100, pageNo=(i % 8) + 1, _type="json")), range(PAR)))
print(f"  → 동시: {sum(res)}/{PAR} 성공", flush=True)
