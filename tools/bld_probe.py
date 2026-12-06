"""건축HUB 건축물대장(표제부) 응답 확인용 — K-apt 에 없는 작은 단지 세대수·동수·층수 (예: 서울 서초구 방배동 807-5 노블하임)."""
import json
import os
import sys

import requests

KEY = requests.utils.unquote(os.environ.get("MOLIT_API_KEY", ""))
SIG, BJD, BUN, JI = (sys.argv[1:5] + ["11650", "10100", "807", "5"])[:4] if len(sys.argv) > 4 else ("11650", "10100", "807", "5")
p = {"serviceKey": KEY, "sigunguCd": SIG, "bjdongCd": BJD, "platGbCd": "0", "bun": BUN.zfill(4), "ji": JI.zfill(4), "numOfRows": 50, "pageNo": 1, "_type": "json"}
for base in ("https://apis.data.go.kr/1613000/BldRgstHubService", "https://apis.data.go.kr/1613000/BldRgstService_v2"):
    for op in ("getBrRecapTitleInfo", "getBrTitleInfo"):
        try:
            r = requests.get(f"{base}/{op}", params=p, timeout=(10, 60))
        except requests.RequestException as e:
            print(op, e); continue
        print(f"\n### {base.split('/')[-1]}/{op} HTTP {r.status_code}")
        try:
            body = r.json()["response"]["body"]
            it = (body.get("items") or {}).get("item") or []
            it = it if isinstance(it, list) else [it]
            print("total", body.get("totalCount"))
            for x in it[:6]:
                print({k: x.get(k) for k in ("bldNm", "dongNm", "mainPurpsCdNm", "mainAtchGbCdNm", "hhldCnt", "hoCnt", "grndFlrCnt", "ugrndFlrCnt", "useAprDay", "mainBldCnt", "totPkngCnt", "indrAutoUtcnt", "oudrAutoUtcnt", "indrMechUtcnt", "oudrMechUtcnt", "platPlc")})
        except Exception:
            print(" ".join(r.text.split())[:300])
