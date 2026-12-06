"""tools/old_houses.json 공고마다 청약홈 상세 화면에서 주택형별 공급면적을 다시 읽어 로그로 출력 (한 번만 — 옛 수집 때 버렸던 값).
    python tools/old_supply.py [시작 순번] [끝 순번]
출력 줄: SUP <주택관리번호> <전용면적(넷째 자리)>=<공급면적>,...   (로그를 받아 old_houses.json 에 합침)
"""
import json
import os
import re
import sys
import time
import unicodedata

import requests

URL = "https://www.applyhome.co.kr/ai/aia/selectAPTLttotPblancDetail.do"
s = requests.Session()
s.headers.update({"User-Agent": "Mozilla/5.0 (compatible; nextdoorprice-bot)"})
with open(os.path.join(os.path.dirname(__file__), "old_houses.json"), encoding="utf-8") as f:
    ids = [h["id"] for h in json.load(f)]
a = int(sys.argv[1]) if len(sys.argv) > 1 else 0
b = int(sys.argv[2]) if len(sys.argv) > 2 else len(ids)
ok = 0
for hid in ids[a:b]:
    t = ""
    for i in range(3):
        try:
            t = s.get(URL, params={"houseManageNo": hid, "pblancNo": hid}, timeout=60).text
            break
        except Exception:
            time.sleep(5 * (i + 1))
    t = unicodedata.normalize("NFKC", " ".join(re.sub(r"<[^>]+>", " ", re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>", " ", t)).split()))
    rows = re.findall(r"(\d{2,3}\.\d{2,4})[A-Za-z]*\s+([\d.]+)\s+\d+\s+\d+\s+\d+\s+" + hid + r"\(\d+\)", t)
    if rows:
        ok += 1
        print("SUP", hid, ",".join(f"{float(x):.4f}={float(y):.4f}" for x, y in rows), flush=True)
    time.sleep(0.25)
print(f"📐 공급면적 {ok}/{len(ids[a:b])}곳", flush=True)
