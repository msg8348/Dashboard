"""분양 홈페이지 장소 이름 뽑기 시험 (Probe 수동 실행, 로그만): python tools/hpkw_test.py [단지 수]"""
import os
import sys
from datetime import datetime

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import hpkw  # noqa: E402
import subscr  # noqa: E402

N = int(sys.argv[1]) if len(sys.argv) > 1 else 30
R = "https://raw.githubusercontent.com/msg8348/Dashboard/data/"
hs = [h for h in requests.get(R + "applyhome.json", timeout=60).json()["houses"] if subscr.hp_url(h.get("hp"))]
hs.sort(key=lambda h: h.get("pbl") or "", reverse=True)
import poi  # noqa: E402
with open("/tmp/poi.json", "wb") as f:
    f.write(requests.get(R + "poi.json", timeout=120).content)
pc = poi.load("/tmp/poi.json")
coords = {}
for h in hs:
    p = pc.get(f"sub:{h['id']}") or {}
    if p.get("x"):
        coords[h["id"]] = (p["x"], p["y"])
hs = [h for h in hs if h["id"] in coords][:N]
for h in hs[:12]:   # 후보 확인용
    print("후보", h["name"][:20], "|", hpkw.candidates(subscr.hp_url(h["hp"])).most_common(25))
cache = {}
res = hpkw.collect([{"id": h["id"], "hp": subscr.hp_url(h["hp"])} for h in hs], cache, coords, datetime.now())
ok = 0
for h in hs:
    r = res.get(h["id"]) or []
    ok += bool(r)
    print(("✓ " if r else "· ") + h["name"][:30], "|", " · ".join(r))
print(f"\n요약: {ok}/{len(hs)} 단지에 이름 있음 (좌표 있는 단지 {len(coords)})")
