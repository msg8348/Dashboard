"""건축HUB 건축물대장 전유공용면적(getBrExposPubuseAreaInfo) 응답 확인 — 호별 전유·공용 면적으로 공급면적(평형) 구할 수 있나.
    python tools/expos_probe.py "부산광역시 부산진구 양정동" 540 [호 몇 개 출력]
"""
import json
import os
import sys
from collections import defaultdict

import requests

KEY = requests.utils.unquote(os.environ.get("MOLIT_API_KEY", ""))
STAN = "https://apis.data.go.kr/1741000/StanReginCd/getStanReginCdList"
URL = "https://apis.data.go.kr/1613000/BldRgstHubService/getBrExposPubuseAreaInfo"
args = sys.argv[1:]
pairs = [(args[i], args[i + 1]) for i in range(0, len(args) - 1, 2)]
for bname, jibun in pairs:
    r = requests.get(STAN, params={"serviceKey": KEY, "pageNo": 1, "numOfRows": 10, "type": "json", "locatadd_nm": bname}, timeout=30)
    rows = next((p["row"] for p in r.json()["StanReginCd"] if "row" in p), [])
    code = next((str(x["region_cd"]) for x in rows if " ".join(str(x.get("locatadd_nm", "")).split()) == bname), "")
    bun, _, ji = jibun.partition("-")
    print(f"\n######## {bname} {jibun} → {code}")
    for n in (1000, 100):
        r = requests.get(URL, params={"serviceKey": KEY, "sigunguCd": code[:5], "bjdongCd": code[5:10], "platGbCd": "0", "bun": bun.zfill(4),
                                      "ji": (ji or "0").zfill(4), "numOfRows": n, "pageNo": 1, "_type": "json"}, timeout=(10, 90))
        try:
            body = r.json()["response"]["body"]
        except Exception:
            print(n, r.status_code, " ".join(r.text.split())[:300]); continue
        it = (body.get("items") or {}).get("item") or []
        it = it if isinstance(it, list) else [it]
        print(f"numOfRows={n} → total {body.get('totalCount')} · 받은 {len(it)}")
        if it:
            print("keys", list(it[0].keys()))
            ho = defaultdict(list)
            for x in it:
                ho[(x.get("dongNm"), x.get("hoNm"))].append(x)
            for (d, h), xs in list(ho.items())[:4]:
                print(f"  -- {d} {h}")
                for x in xs:
                    print("    ", {k: x.get(k) for k in ("flrNo", "exposPubuseGbCdNm", "mainAtchGbCdNm", "mainPurpsCdNm", "etcPurps", "area", "regstrKindCdNm")})
            # 전유 면적별 공용 합
            agg = defaultdict(list)
            for (d, h), xs in ho.items():
                ex = sum(float(x.get("area") or 0) for x in xs if "전유" in str(x.get("exposPubuseGbCdNm")))
                pu = sum(float(x.get("area") or 0) for x in xs if "공용" in str(x.get("exposPubuseGbCdNm")))
                agg[round(ex, 2)].append(round(pu, 2))
            for ex, pus in sorted(agg.items()):
                print(f"  전유 {ex} · {len(pus)}호 · 공용 {sorted(set(pus))[:6]}")
            break
