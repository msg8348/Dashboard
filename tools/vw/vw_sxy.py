"""배정 초등학교 좌표 찾기 (브이월드 검색 API, 한국 IP에서 실행) — 카카오가 해외 서버에서 막힐 때 (12.29).

입력: poi.json (data 브랜치) — 배정 초등학교가 걸어서 6분 이내인 단지
출력: sxy_<지역>.tsv  (단지번호, 단지x, 단지y, 학교, 도보분, 학교x, 학교y) — vw_judge.py 입력과 같은 형식, 이어하기
       sxy_<지역>_miss.tsv  (못 찾은 단지)
키: ~/.vworld_key (화면·파일에 출력하지 않음)
사용: python3 vw_sxy.py KR [시도 앞자리…]   (KR = 부산(26) 뺀 전국)
"""
import json
import os
import sys
import time
import urllib.parse
import urllib.request

KEY = open(os.path.expanduser("~/.vworld_key")).read().strip()
URL = "https://api.vworld.kr/req/search?"
REG = sys.argv[1] if len(sys.argv) > 1 else "KR"
PRE = tuple(sys.argv[2:])
CALLS = [0]


def search(q, x, y, r=0.03):
    p = {"service": "search", "request": "search", "version": "2.0", "crs": "EPSG:4326", "size": 10, "page": 1,
         "query": q, "type": "place", "format": "json", "errorformat": "json", "key": KEY,
         "bbox": f"{x - r},{y - r},{x + r},{y + r}"}
    for t in range(3):
        CALLS[0] += 1
        try:
            with urllib.request.urlopen(URL + urllib.parse.urlencode(p), timeout=20) as res:
                j = json.loads(res.read().decode("utf-8"))["response"]
            if j.get("status") == "OK":
                return j["result"]["items"]
            if j.get("status") == "NOT_FOUND":
                return []
            print("  응답", j.get("status"), str(j.get("error", ""))[:150].replace(KEY, "***"))
        except Exception as e:
            print("  오류", type(e).__name__, str(e)[:120].replace(KEY, "***"))
        time.sleep(2 * (t + 1))
    return None


def school_xy(name, x, y):
    base = name[:-1] if name.endswith("초") else name
    q = base + "초등학교"
    for r in (0.03, 0.1):
        items = search(q, x, y, r)
        if items is None:
            return None
        cand = []
        for it in items:
            title = str(it.get("title", "")).replace(" ", "")
            if title.startswith(base) and "초등학교" in title and "병설" not in title and "유치원" not in title:
                pt = it.get("point") or {}
                try:
                    sx, sy = float(pt["x"]), float(pt["y"])
                except (KeyError, TypeError, ValueError):
                    continue
                cand.append(((sx - x) ** 2 + (sy - y) ** 2, sx, sy))
        if cand:
            cand.sort()
            return cand[0][1], cand[0][2]
    return ()


def main():
    cache = json.load(open("poi.json", encoding="utf-8"))
    keys = [k for k, c in cache.items() if isinstance(c, dict) and not k.startswith("26") and (not PRE or k.startswith(PRE))
            and c.get("x") and c.get("as") and c["as"][0][1] and c["as"][0][1] <= 6]
    out, miss = f"sxy_{REG}.tsv", f"sxy_{REG}_miss.tsv"
    done = set()
    for f in (out, miss):
        if os.path.exists(f):
            done |= {l.split("\t")[0] for l in open(f, encoding="utf-8")}
    keys = [k for k in keys if k not in done]
    print(f"찾을 단지 {len(keys)}곳 (이미 {len(done)}곳)")
    sch = {}   # (학교 이름, 시군구) → 좌표
    t0, got = time.time(), 0
    with open(out, "a", encoding="utf-8") as fo, open(miss, "a", encoding="utf-8") as fm:
        for i, k in enumerate(keys, 1):
            c = cache[k]
            name, mins = c["as"][0][0], c["as"][0][1]
            x, y = float(c["x"]), float(c["y"])
            ck = (name, k.split("-")[0])
            if ck not in sch:
                sch[ck] = school_xy(name, x, y)
            s = sch[ck]
            if s is None:   # 응답 없음 — 다음에 다시
                sch.pop(ck, None)
                continue
            if s:
                got += 1
                fo.write("\t".join([k, str(c["x"]), str(c["y"]), name, str(mins), str(s[0]), str(s[1])]) + "\n"); fo.flush()
            else:
                fm.write("\t".join([k, name, str(mins)]) + "\n"); fm.flush()
            if i % 200 == 0:
                print(f"  {i}/{len(keys)} · 찾음 {got} · 호출 {CALLS[0]} · {int(time.time() - t0)}초")
    print(f"끝 · 찾음 {got}/{len(keys)} · 호출 {CALLS[0]}건 · {int(time.time() - t0)}초")


if __name__ == "__main__":
    main()
