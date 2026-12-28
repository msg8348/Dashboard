"""단지 땅과 배정 초등학교 땅이 맞닿아 있는지 판정 (브이월드 연속지적도, 한국 IP에서 실행).

입력: sxy_<지역>.tsv  (단지번호, 단지x, 단지y, 학교, 도보분, 학교x, 학교y)
출력: adj_<지역>.tsv  (단지번호, 학교, 도보분, 판정, 설명) — 이미 판정한 단지는 건너뜀(이어하기)
키: ~/.vworld_key (화면·파일에 출력하지 않음)
"""
import json
import math
import os
import sys
import time
import urllib.parse
import urllib.request

KEY = open(os.path.expanduser("~/.vworld_key")).read().strip()
DOMAIN = "nextdoorprice.com"
URL = "https://api.vworld.kr/req/data?"
REG = sys.argv[1] if len(sys.argv) > 1 else "26"
LIMIT = int(sys.argv[2]) if len(sys.argv) > 2 else 10 ** 9
CALLS = [0]


def vw(geom, size=10):
    p = {"service": "data", "version": "2.0", "request": "GetFeature", "format": "json", "errorformat": "json",
         "data": "LP_PA_CBND_BUBUN", "geomFilter": geom, "size": size, "page": 1, "geometry": "true",
         "attribute": "true", "crs": "EPSG:4326", "key": KEY, "domain": DOMAIN}
    for t in range(4):
        CALLS[0] += 1
        try:
            with urllib.request.urlopen(URL + urllib.parse.urlencode(p), timeout=30) as r:
                j = json.loads(r.read().decode("utf-8"))["response"]
            if j.get("status") == "OK":
                return j["result"]["featureCollection"]["features"]
            if j.get("status") == "NOT_FOUND":
                return []
            print("  응답", j.get("status"), str(j.get("error", ""))[:150].replace(KEY, "***"))
        except Exception as e:
            print("  오류", type(e).__name__, str(e)[:120].replace(KEY, "***"))
        time.sleep(2 * (t + 1))
    return None


def rings(f):
    g = f["geometry"]
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    return [ring for poly in polys for ring in poly]


def seg_d(p, a, b):
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def dist(f1, f2, lat0):
    """두 필지 경계 사이 최소 거리(m, 근사)."""
    k = (111320 * math.cos(math.radians(lat0)), 110540)
    m = lambda r: [(p[0] * k[0], p[1] * k[1]) for p in r]
    r1 = [m(r) for r in rings(f1)]; r2 = [m(r) for r in rings(f2)]
    best = 1e9
    for A, B in ((r1, r2), (r2, r1)):
        for ra in A:
            for p in ra:
                for rb in B:
                    for i in range(len(rb) - 1):
                        d = seg_d(p, rb[i], rb[i + 1])
                        if d < best:
                            best = d
                            if best < 0.05:
                                return best
    return best


def bbox(f, pad):
    xs = [p[0] for r in rings(f) for p in r]; ys = [p[1] for r in rings(f) for p in r]
    return min(xs) - pad, min(ys) - pad, max(xs) + pad, max(ys) + pad


pnu = lambda f: str(f["properties"].get("pnu", ""))
jb = lambda f: str(f["properties"].get("jibun", "")).replace("\t", " ")
jm = lambda f: jb(f).strip()[-1:]   # 지목 (대·학·도·공·구 …)


def school_area(S, lat0):
    """학교 필지 + 붙어 있는 다른 학교용지(학) 필지 → (학교 필지들, 주변 필지)."""
    x1, y1, x2, y2 = bbox(S, 0.00006)
    nb = vw(f"BOX({x1},{y1},{x2},{y2})", 1000)
    if nb is None:
        return None, None
    area = {pnu(S): S}
    for _ in range(3):
        add = [f for f in nb if pnu(f) not in area and jm(f) == "학" and any(dist(f, g, lat0) < 1.0 for g in area.values())]
        if not add:
            break
        for f in add:
            area[pnu(f)] = f
        bs = [bbox(g, 0.00006) for g in area.values()]
        nb2 = vw(f"BOX({min(b[0] for b in bs)},{min(b[1] for b in bs)},{max(b[2] for b in bs)},{max(b[3] for b in bs)})", 1000)
        if nb2 is None:
            break
        nb = nb2
    return list(area.values()), nb


def main():
    rows = [l.rstrip("\n").split("\t") for l in open(f"sxy_{REG}.tsv", encoding="utf-8") if l.strip()]
    out = f"adj_{REG}.tsv"
    done = {l.split("\t")[0] for l in open(out, encoding="utf-8")} if os.path.exists(out) else set()
    rows = [r for r in rows if r[0] not in done][:LIMIT]
    print(f"판정할 단지 {len(rows)}곳 (이미 {len(done)}곳)")
    sch_cache = {}   # 학교 좌표 → (학교 필지, 주변 필지)
    t0 = time.time()
    with open(out, "a", encoding="utf-8") as fo:
        for i, (k, cx, cy, sch, mins, sx, sy) in enumerate(rows, 1):
            a = vw(f"POINT({cx} {cy})", 1)
            key = (sx, sy)
            if key not in sch_cache:
                s = vw(f"POINT({sx} {sy})", 1)
                sch_cache[key] = school_area(s[0], float(sy)) if s else (None, [])
            S, nb = sch_cache[key]
            if a is None or S is None or nb is None:
                res, note = "확인불가", "응답없음" if (a is None or nb is None) else "학교필지없음"
            elif not a:
                res, note = "확인불가", "단지필지없음"
            else:
                A = a[0]; lat0 = float(sy)
                sp = {pnu(g) for g in S}
                if pnu(A) in sp:
                    res, note = "같은필지", jb(A)
                else:
                    # 단지 땅 = 단지 좌표 필지 + 같은 법정동·본번의 '대' 필지 (도로·공원 등은 제외)
                    same = lambda f: pnu(f) == pnu(A) or (pnu(f)[:15] == pnu(A)[:15] and jm(f) == "대")
                    touch = [f for f in nb if pnu(f) not in sp and any(dist(f, g, lat0) < 1.0 for g in S)]
                    hit = [f for f in touch if same(f)]
                    gap = round(min(dist(A, g, lat0) for g in S), 1)
                    res = "맞닿음" if hit else "안닿음"
                    note = (f"학교 {'+'.join(jb(g) for g in S)} · 단지 {jb(A)} · 직접 {gap}m · 닿은단지필지 {','.join(jb(f) for f in hit)}"
                            f" · 붙은 " + ",".join(jb(f) for f in touch[:15]))
            fo.write("\t".join([k, sch, mins, res, note]) + "\n"); fo.flush()
            if i % 50 == 0:
                print(f"  {i}/{len(rows)} · 호출 {CALLS[0]} · {int(time.time() - t0)}초")
    print(f"끝 · 호출 {CALLS[0]}건 · {int(time.time() - t0)}초")


if __name__ == "__main__":
    main()
