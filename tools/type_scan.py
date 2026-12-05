"""전국 단지 중 2015년 이후 분양(대략 2016년 이후 입주)인데 매매 카드에 타입 글자(84A …)가 안 붙는 곳 찾기.

    python tools/type_scan.py          # store/ (data 브랜치) · hist/ (history 브랜치) 가 있어야 함
분류
  ✅ 붙음           : 공고와 연결되고 거래 면적에 글자가 붙음
  ➖ 정할 수 없음    : 공고와 연결됐지만 같은 면적에 타입이 여럿(59A·59B 면적 같음)이거나 공고에 글자가 없음
  🔎 이름 후보 있음  : 공고와 연결 안 됨 — 같은 구에 거래 면적이 2개 이상 정확히 같은 공고가 있음 (브랜드 바뀜 등) → name_alias 후보
  ❌ 공고 없음       : 연결도 후보도 없음 (2015년 이전 분양·임대 전환·공고 없는 단지 등)
"""
import gzip
import json
import os
import sys
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import applyhome  # noqa: E402
import regions  # noqa: E402
from national import ckey  # noqa: E402

regions.PATH = os.path.join("store", "regions.json")
sidos = regions.build(regions.load())
with open(os.path.join("store", "applyhome.json"), encoding="utf-8") as f:
    new = json.load(f)["houses"]
old = applyhome.old_houses()
allh = [(h, "new") for h in new] + [(h, "old") for h in old]
tot = Counter()
cand_rows, none_rows = [], []
for sd in sidos:
    p = os.path.join("hist", f"{sd['key']}.json.gz")
    if not os.path.exists(p):
        continue
    with gzip.open(p, "rt", encoding="utf-8") as f:
        apts = json.load(f).get("apts", {})
    for k, a in apts.items():
        if "|" in k:
            continue
        by = int(a["by"]) if str(a.get("by", "")).isdigit() else 0
        if by < 2016:
            continue
        gu = sd["codes"].get(a.get("c", ""), "")
        if not gu:
            continue
        g = gu.split()[-1]
        areas = {round(float(x[4]), 2) for x in a["t"] if x[4]}
        if not areas:
            continue
        name = applyhome.name_alias(a["n"])
        kk, sk = ckey(name), sorted(ckey(name))
        hs = [h for h, src in allh if g in h["addr"] and (ckey(h["name"]) == kk if src == "new" else sorted(ckey(h["name"])) == sk)]
        if not hs and applyhome.type_link(g, a["n"]):
            hs = [h for h, src in allh if h["id"] == applyhome.type_link(g, a["n"])]
        if hs:
            lab = [t for h in hs for t in h["types"] if len(t) >= 5]
            got = [ar for ar in areas if len({t[2] for t in lab if abs(t[4] - ar) < 0.006}) == 1
                   and next(t[2] for t in lab if abs(t[4] - ar) < 0.006)[-1].isalpha()]
            tot["✅ 붙음" if got else "➖ 정할 수 없음"] += 1
            continue
        best = None
        for h, src in allh:
            if g not in h["addr"] or not any(x in h["addr"] for x in (sd["short"][:2], sd["sido"])):
                continue
            ta = {round(t[4], 2) for t in h["types"] if len(t) >= 5}
            hit = len(areas & ta)
            if hit >= 2 and any(t[2][-1:].isalpha() for t in h["types"]) and (best is None or hit > best[0]):
                best = (hit, h)
        if best:
            tot["🔎 이름 후보 있음"] += 1
            cand_rows.append((sd["short"], g, a["n"], by, best[1]["name"], best[1]["id"], best[0], len(areas), best[1].get("pbl", "")))
        else:
            tot["❌ 공고 없음"] += 1
            none_rows.append((sd["short"], g, a["n"], by))
print("### 2016년 이후 입주 단지 분류:", dict(tot))
def lcs(x, y):
    best = 0
    for i in range(len(x)):
        for j in range(i + best + 1, len(x) + 1):
            if x[i:j] in y:
                best = j - i
            else:
                break
    return best


auto, rej = {}, []
for r in cand_rows:
    a, b = ckey(r[2]), ckey(r[4])
    py = int(str(r[8])[:4]) if str(r[8])[:4].isdigit() else int(r[5][:4])
    ok = lcs(a, b) >= 4 and r[6] >= 2 and r[6] / r[7] >= 0.6 and py <= r[3]
    if ok:
        auto[f"{r[1]}|{r[2]}"] = r[4]
    else:
        rej.append(r)
print("\n### 자동 연결", len(auto), "· 제외", len(rej))
print("AUTO_JSON " + json.dumps(auto, ensure_ascii=False, separators=(",", ":")))
print("\n### 제외 예시")
for r in rej[:60]:
    print(f"{r[0]} {r[1]} | {r[2]} ({r[3]}) ✗ {r[4]} {r[6]}/{r[7]}")
print("\n### 🔎 이름 후보 (실거래 이름 → 공고 이름 · 겹치는 면적 수/거래 면적 수)")
for r in sorted(cand_rows):
    print(f"{r[0]} {r[1]} | {r[2]} ({r[3]}) → {r[4]} [{r[5]}] {r[6]}/{r[7]}")
print("\n### ❌ 공고 없음 — 시도별 수:", dict(Counter(r[0] for r in none_rows)))
for r in sorted(none_rows)[:150]:
    print(f"{r[0]} {r[1]} | {r[2]} ({r[3]})")
