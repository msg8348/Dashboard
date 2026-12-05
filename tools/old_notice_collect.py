"""청약홈 옛 공고(2020년 이전) 상세 화면에서 단지명·주소·주택형(84A …)을 모아 out/old_houses_<연도>.json 으로 저장.
청약홈 API 는 2020년 이후만 있어, 2019년 이전 분양 단지의 매매 거래에 타입 글자를 붙이려고 한 번 모은다.

    python tools/old_notice_collect.py 2015 2019     # 시작·끝 연도
주택관리번호는 연도+6자리 일련번호 — 1번부터 차례로, '데이터가 없습니다'가 연속 MISS 번 나오면 그 해는 끝.
"""
import json
import os
import re
import sys
import time
import unicodedata

import requests

URL = "https://www.applyhome.co.kr/ai/aia/selectAPTLttotPblancDetail.do"
MISS = 120
s = requests.Session()
s.headers.update({"User-Agent": "Mozilla/5.0 (compatible; nextdoorprice-bot)"})


def parse(hid, html):
    if "해당 데이터가 없습니다" in html:
        return None
    t = " ".join(re.sub(r"<[^>]+>", " ", re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", html)).split())
    t = unicodedata.normalize("NFKC", t)
    m = re.search(r"입주자모집공고 주요정보 입주자모집공고 주요정보 (.+?) 공급위치 (.+?) 공급규모 ([\d,]+)\s*세대", t)
    if not m:
        return {"id": hid, "bad": t[:120]}
    types = []
    for a, sup, g, sp, n in re.findall(r"(\d{2,3}\.\d{2,4}[A-Za-z]*)\s+([\d.]+)\s+(\d+)\s+(\d+)\s+(\d+)\s+" + hid + r"\(\d+\)", t):
        mt = re.match(r"0*(\d+(?:\.\d+)?)([A-Za-z]*)", a)
        area = float(mt.group(1))
        types.append([round(area, 2), int(n), f"{int(area)}{mt.group(2).upper()}", 0, area])
    mv = re.search(r"입주예정월\s*:\s*(\d{4})\.(\d{2})", t)
    pb = re.search(r"모집공고일 (\d{4}-\d{2}-\d{2})", t)
    return {"id": hid, "name": m.group(1).strip(), "addr": m.group(2).strip(), "total": int(m.group(3).replace(",", "")),
            "mvn": (mv.group(1) + mv.group(2)) if mv else "", "pbl": pb.group(1) if pb else "", "types": types}


def year(y):
    out, miss, n, bad = [], 0, 0, 0
    while miss < MISS:
        n += 1
        hid = f"{y}{n:06d}"
        for attempt in range(3):
            try:
                r = s.get(URL, params={"houseManageNo": hid, "pblancNo": hid}, timeout=60)
                break
            except Exception:
                time.sleep(5 * (attempt + 1))
        else:
            miss += 1
            continue
        h = parse(hid, r.text)
        if h is None:
            miss += 1
        else:
            miss = 0
            if "bad" in h:
                bad += 1
            else:
                out.append(h)
        time.sleep(0.25)
    lt = sum(1 for h in out if any(x[2][-1].isalpha() for x in h["types"]))
    print(f"📄 {y}: 마지막 번호 {n - MISS} · 공고 {len(out)}곳 · 타입 글자 있는 곳 {lt} · 못 읽음 {bad}", flush=True)
    for h in out[:3]:
        print("   ", h["name"], "|", h["addr"][:30], "|", [x[2] for x in h["types"]][:6], flush=True)
    return out


os.makedirs("out", exist_ok=True)
a, b = int(sys.argv[1]), int(sys.argv[2] if len(sys.argv) > 2 else sys.argv[1])
for y in range(a, b + 1):
    rows = year(y)
    with open(f"out/old_houses_{y}.json", "w", encoding="utf-8") as f:
        json.dump(rows, f, ensure_ascii=False, separators=(",", ":"))
