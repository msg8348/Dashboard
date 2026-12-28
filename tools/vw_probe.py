"""브이월드 연속지적도로 '단지 땅과 배정 초등학교 땅이 맞닿아 있는지' 시험 판정 (수동 실행).

인자: 시도코드 앞자리(예: 26) · 최대 단지 수 · 꼭 볼 단지번호(쉼표)
- 단지 좌표(poi.json)와 학교 좌표(카카오)가 들어 있는 필지를 찾고,
  학교 필지 주변 필지 중 1m 안에 붙어 있는 것에 단지 필지(같은 법정동·본번)가 있으면 '맞닿음'.
- 키는 출력하지 않음 (요청 주소도 출력 안 함).
"""
import json
import math
import os
import subprocess
import sys
import time

import requests

VW = os.environ.get("VWORLD_KEY", "")
KAKAO = os.environ.get("KAKAO_API_KEY", "")
DOMAIN = "nextdoorprice.com"
URL = "https://api.vworld.kr/req/data"
SIDO = sys.argv[1] if len(sys.argv) > 1 else "26"
MAXN = int(sys.argv[2]) if len(sys.argv) > 2 else 60
MUST = [k for k in (sys.argv[3] if len(sys.argv) > 3 else "").split(",") if k]
CALLS = [0]


def vw(geom, size=100):
    CALLS[0] += 1
    p = {"service": "data", "version": "2.0", "request": "GetFeature", "format": "json", "errorformat": "json",
         "data": "LP_PA_CBND_BUBUN", "geomFilter": geom, "size": size, "page": 1, "geometry": "true",
         "attribute": "true", "crs": "EPSG:4326", "key": VW, "domain": DOMAIN}
    for _ in range(3):
        try:
            r = requests.get(URL, params=p, timeout=(10, 40))
            j = r.json()["response"]
            if j.get("status") == "OK":
                return j["result"]["featureCollection"]["features"]
            if j.get("status") == "NOT_FOUND":
                return []
            print("  브이월드 응답", j.get("status"), str(j.get("error", ""))[:200])
            return None
        except Exception as e:
            print("  브이월드 오류", type(e).__name__)
            time.sleep(2)
    return None


def school_xy(x, y, name):
    q = name + "등학교" if name.endswith("초") else name
    try:
        r = requests.get("https://dapi.kakao.com/v2/local/search/keyword.json", headers={"Authorization": f"KakaoAK {KAKAO}"},
                         params={"query": q, "x": x, "y": y, "radius": 20000, "sort": "distance"}, timeout=15)
        for z in r.json().get("documents", []):
            if z["category_name"].endswith("초등학교") and z["place_name"].replace(" ", "").startswith(name[:-1] if name.endswith("초") else name):
                return float(z["x"]), float(z["y"])
    except Exception as e:
        print("  카카오 오류", type(e).__name__)
    return None


def rings(f):
    g = f["geometry"]
    polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
    return [ring for poly in polys for ring in poly]


def to_m(pt, lat0):
    return (pt[0] * 111320 * math.cos(math.radians(lat0)), pt[1] * 110540)


def seg_d(p, a, b):
    ax, ay = a; bx, by = b; px, py = p
    dx, dy = bx - ax, by - ay
    L = dx * dx + dy * dy
    t = 0 if L == 0 else max(0, min(1, ((px - ax) * dx + (py - ay) * dy) / L))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def dist(f1, f2, lat0):
    """두 필지 경계 사이 최소 거리(m) — 꼭짓점↔변 기준(근사)."""
    r1 = [[to_m(p, lat0) for p in r] for r in rings(f1)]
    r2 = [[to_m(p, lat0) for p in r] for r in rings(f2)]
    best = 1e9
    for A, B in ((r1, r2), (r2, r1)):
        for ra in A:
            for p in ra[::max(1, len(ra) // 200)]:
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


def pnu(f):
    return str(f["properties"].get("pnu", ""))


def jb(f):
    return str(f["properties"].get("jibun", ""))


def diag():
    """응답 형식 확인: 주소·헤더를 바꿔 가며 한 번씩 (키는 가림)."""
    p = {"service": "data", "version": "2.0", "request": "GetFeature", "format": "json", "errorformat": "json",
         "data": "LP_PA_CBND_BUBUN", "geomFilter": "POINT(129.1 35.14)", "size": 1, "page": 1, "geometry": "false",
         "attribute": "true", "crs": "EPSG:4326", "key": VW, "domain": DOMAIN}
    for url in ("https://api.vworld.kr/req/data", "http://api.vworld.kr/req/data"):
        for h in ({}, {"Referer": "https://" + DOMAIN + "/", "User-Agent": "Mozilla/5.0"}):
            try:
                r = requests.get(url, params=p, headers=h, timeout=(10, 30))
                t = r.text.replace(VW, "***")[:300].replace("\n", " ")
                print(url.split(":")[0], "헤더" if h else "기본", r.status_code, r.headers.get("content-type"), "|", t)
            except Exception as e:
                print(url.split(":")[0], "헤더" if h else "기본", "오류", type(e).__name__, str(e).replace(VW, "***")[:160])


def export_sxy(pre):
    """판정할 단지의 단지 좌표·배정 초등학교 좌표(카카오)를 로그로 — 브이월드 판정은 한국 IP(맥)에서."""
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", "data"], check=True)
    cache = json.loads(subprocess.run(["git", "show", "FETCH_HEAD:poi.json"], capture_output=True, check=True).stdout)
    keys = [k for k, c in cache.items() if k.startswith(pre) and c.get("x") and c.get("as") and c["as"][0][1] and c["as"][0][1] <= 6]
    from concurrent.futures import ThreadPoolExecutor

    def job(k):
        c = cache[k]
        return k, c, school_xy(c["x"], c["y"], c["as"][0][0])
    n = 0
    with ThreadPoolExecutor(6) as ex:
        for k, c, s in ex.map(job, keys):
            if s:
                n += 1
                print(f"SXY\t{k}\t{c['x']}\t{c['y']}\t{c['as'][0][0]}\t{c['as'][0][1]}\t{s[0]}\t{s[1]}")
    print(f"학교 좌표 {n}/{len(keys)}곳")


def main():
    if not VW and not SIDO.startswith("sxy"):
        print("VWORLD_KEY 없음"); return
    if SIDO == "diag":
        return diag()
    if SIDO.startswith("sxy"):
        return export_sxy(SIDO[3:])
    subprocess.run(["git", "fetch", "-q", "--depth", "1", "origin", "data"], check=True)
    cache = json.loads(subprocess.run(["git", "show", "FETCH_HEAD:poi.json"], capture_output=True, check=True).stdout)
    cand = [(c["as"][0][1], k) for k, c in cache.items()
            if k.startswith(SIDO) and c.get("x") and c.get("as") and c["as"][0][1] and c["as"][0][1] <= 6]
    cand.sort()
    keys = MUST + [k for _, k in cand if k not in MUST][:MAXN]
    print(f"후보 {len(cand)}곳 중 {len(keys)}곳 판정")

    # 응답 형식 확인 (첫 단지)
    c0 = cache[keys[0]]
    f0 = vw(f"POINT({c0['x']} {c0['y']})", 1)
    if f0:
        print("속성 예시:", {k: v for k, v in f0[0]["properties"].items()})
    out = []
    for k in keys:
        c = cache[k]
        x, y = float(c["x"]), float(c["y"])
        sch, mins = c["as"][0][0], c["as"][0][1]
        a = vw(f"POINT({x} {y})", 1)
        sxy = school_xy(x, y, sch)
        if not a or not sxy:
            out.append((k, sch, mins, "확인불가", "단지필지없음" if not a else "학교위치없음")); continue
        s = vw(f"POINT({sxy[0]} {sxy[1]})", 1)
        if not s:
            out.append((k, sch, mins, "확인불가", "학교필지없음")); continue
        A, S = a[0], s[0]
        if pnu(A) == pnu(S):
            out.append((k, sch, mins, "같은필지", jb(S))); continue
        x1, y1, x2, y2 = bbox(S, 0.00006)
        nb = vw(f"BOX({x1},{y1},{x2},{y2})", 1000) or []
        lat0 = sxy[1]
        same = lambda f: pnu(f)[:11] == pnu(A)[:11] and pnu(f)[11:15] == pnu(A)[11:15]
        touch = [f for f in nb if pnu(f) != pnu(S) and dist(f, S, lat0) < 1.0]
        hit = [f for f in touch if pnu(f) == pnu(A) or same(f)]
        gap = round(dist(A, S, lat0), 1)
        res = "맞닿음" if hit else "안닿음"
        out.append((k, sch, mins, res, f"학교필지 {jb(S)} · 단지필지 {jb(A)} · 직접거리 {gap}m · 붙은필지 " +
                    ",".join(jb(f) for f in touch[:12])))
        time.sleep(0.2)

    print(f"\n브이월드 호출 {CALLS[0]}건\n")
    for r in out:
        print("\t".join(str(v) for v in r))
    from collections import Counter
    print("\n합계", dict(Counter(r[3] for r in out)))


if __name__ == "__main__":
    main()
