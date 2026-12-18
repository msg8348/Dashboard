"""청약 공고문 확장비·중도금 조건 읽기 시험 (Probe 수동 실행, 로그만): python tools/extra_test.py [단지 수]"""
import io
import os
import re
import sys
from datetime import datetime

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import notice  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 25
R = "https://raw.githubusercontent.com/msg8348/Dashboard/data/"
hs = requests.get(R + "applyhome.json", timeout=60).json()["houses"]
links = requests.get(R + "pdflink.json", timeout=60).json()
hs = sorted([h for h in hs if (links.get(h["id"]) or [""])[0]], key=lambda h: h.get("pbl") or "", reverse=True)[:N]
cache, cnt = {}, {"free": 0, "defer": 0, "": 0, "bal": 0}
for h in hs:
    o = notice.extra(h, links[h["id"]][0], cache, datetime.now())
    cnt[o.get("mid", "")] += 1
    cnt["bal"] += bool(o.get("bal"))
    print(f"{h['name'][:24]} | 중도금 {o.get('mid') or '-'} | 확장비 {o.get('bal') or '-'} {o.get('err', '')}")
    if o.get("ok"):   # 중도금 문맥 확인용 (짧게)
        r = requests.get(links[h["id"]][0], timeout=120, headers=notice.UA)
        import pdfplumber
        with pdfplumber.open(io.BytesIO(r.content)) as pdf:
            t = " ".join((pg.extract_text() or "") for pg in pdf.pages[:45])
        t = re.sub(r"\s+", " ", t)
        for m in list(re.finditer(r"무\s*이자|이자\s*후\s*불", t))[:2]:
            print("    …", t[max(0, m.start() - 50): m.end() + 40])
print("\n요약:", cnt, "/", len(hs))
