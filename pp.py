"""59·84 평당가 — 같은 단지 안에서 59타입과 84타입의 평당가 비교 → site/pp/{시도}.json

평형은 공급면적으로 확인된 것만 씀 (청약홈 공고 공급면적, 없으면 건축물대장 전유+주거공용 — Dashboard.TYPE_PY).
전용면적으로 어림한 평형은 단지마다 실제와 1~3평씩 달라 평당가 비교가 틀어지므로 뺀다.
같은 단지 안에서만 비교해 신축·구축이 섞이는 왜곡이 없다 (구·군·시도 값은 단지별 차이의 중간값).
"""
import json
import os
import statistics
from collections import Counter, defaultdict
from datetime import timedelta

MIN_N = 3   # 타입마다 최근 1년 거래 최소 건수


def build(site, sd, sdir, sale, l2_of, l2_name, apt_pages, alias, now, pyf):
    """반환: 시도 요약 [중간값(%), 단지 수, 59가 평당 더 비싼 단지 비율(%)] — 단지가 없으면 None."""
    d1 = (now - timedelta(days=365)).strftime("%Y%m%d")
    by, meta = defaultdict(lambda: {59: [], 84: []}), {}
    for t in sale:
        ty = int(t["a"])
        if ty not in (59, 84) or str(t["dt"]) < d1 or not t.get("p"):
            continue
        s = t.get("s")
        if not s:
            continue
        rep, nm = alias.get(s, (s, t["n"]))   # 1·2·3단지를 합친 단지는 대표 단지로
        try:
            py = pyf(t) if pyf else None
        except Exception:
            py = None
        if not py:
            continue
        by[rep][ty].append((t["p"] / py, py, t["p"]))
        if rep not in meta:
            meta[rep] = {"n": nm if s in alias else t["n"], "g": l2_name.get(l2_of.get(t.get("c")), (t.get("d") or "").split()[-1]),
                         "u": t.get("u", ""), "h": f"{sdir}/apt/{rep}.html" if rep in apt_pages else ""}
    rows = []
    for k, v in by.items():
        if len(v[59]) < MIN_N or len(v[84]) < MIN_N:
            continue
        p59, p84 = statistics.median(x[0] for x in v[59]), statistics.median(x[0] for x in v[84])
        py59, py84 = Counter(x[1] for x in v[59]).most_common(1)[0][0], Counter(x[1] for x in v[84]).most_common(1)[0][0]
        m = meta[k]
        rows.append([m["n"], m["g"], m["u"], m["h"], py59, round(p59), len(v[59]), py84, round(p84), len(v[84]),
                     round((p84 / p59 - 1) * 100, 1), round(statistics.median(x[2] for x in v[59])), round(statistics.median(x[2] for x in v[84]))])
    os.makedirs(os.path.join(site, "pp"), exist_ok=True)
    rows.sort(key=lambda r: -abs(r[10]))
    gu = defaultdict(list)
    for r in rows:
        gu[r[1]].append(r[10])
    out = {"d": now.strftime("%y.%m.%d"), "g": sorted([[g, round(statistics.median(v), 1), len(v)] for g, v in gu.items()], key=lambda x: x[1]),
           # 단지: [이름, 구·군, 동, 페이지, 59평형, 59평당가(만원), 59건수, 84평형, 84평당가, 84건수, 84가 59보다 평당 몇 %, 59 중간값, 84 중간값]
           "c": rows}
    with open(os.path.join(site, "pp", f"{sdir}.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    if not rows:
        return None
    rs = [r[10] for r in rows]
    return [round(statistics.median(rs), 1), len(rs), round(100 * sum(1 for x in rs if x < 0) / len(rs))]
