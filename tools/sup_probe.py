"""bldg.fill_sup 시험 — 단지 몇 곳의 건축물대장 공급면적·평형.
    python tools/sup_probe.py "서울특별시 송파구 잠실동|11710|19|84.97,59.96" ...
"""
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import bldg

os.environ["BLDG_DEBUG"] = "1"

c = bldg.load("/tmp/none.json")
want = []
for a in sys.argv[1:]:
    bname, sig, jibun, areas = a.split("|")
    want.append((sig, bname, jibun, {float(x) for x in areas.split(",")}))
bldg.fill_sup(c, want, os.environ.get("MOLIT_API_KEY", ""), datetime.now(), budget=int(os.environ.get("SUP_BUDGET", "400")))
for sig, bname, jibun, areas in want:
    k = bldg.lot_key(sig, c["bjd"].get(bname, ""), jibun)
    e = c["sup"].get(k, {})
    print(bname, jibun, "쪽", e.get("pg"), "/", e.get("n"), "면적", e.get("a"))
    for x in sorted(areas):
        print("   ", x, "→", bldg.py_of(c, sig, bname, jibun, x), "평")
