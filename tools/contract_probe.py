"""청약 공고문 계약 조건·총 세대수·확장비 포함 문구 확인 (Probe 수동 실행, 로그만).

    python tools/contract_probe.py 2026000620 2026000505     # 주택관리번호 (없으면 최근 공고 6곳)
"""
import io
import os
import re
import sys

import requests

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import notice  # noqa: E402

R = "https://raw.githubusercontent.com/msg8348/Dashboard/data/"
hs = {h["id"]: h for h in requests.get(R + "applyhome.json", timeout=60).json()["houses"]}
links = requests.get(R + "pdflink.json", timeout=60).json()
ids = [a for a in sys.argv[1:] if not a.startswith("-")] or [h["id"] for h in sorted((h for h in hs.values() if (links.get(h["id"]) or [""])[0]), key=lambda h: h.get("pbl") or "", reverse=True)[:6]]
KEY = re.compile(r"계약금|중도금|잔금|정액|총\s*[\d,]+\s*세대|공급\s*규모|에어컨|발코니")
for hid in ids:
    h, link = hs.get(hid) or {}, (links.get(hid) or [""])[0]
    print(f"\n===== {hid} {h.get('name', '?')} · {h.get('total')}세대 · {'PDF 있음' if link else 'PDF 없음'}")
    if not link:
        continue
    r = requests.get(link, timeout=120, headers=notice.UA)
    if r.content[:4] != b"%PDF":
        print("PDF 아님", r.status_code)
        continue
    texts = notice.pdf_texts(r.content, 70)
    whole = "\n".join(texts)
    m = notice.INCL.search("\n".join(t for t in texts if "발코니" in t and "확장" in t))
    print("INCL:", repr(m.group(0)[-220:]) if m else "없음")
    print("bal:", notice._balcony(texts, h.get("types") or []), "· mid:", notice.mid_terms(whole))
    for i, t in enumerate(texts):   # 공급금액표 (계약금·중도금 칸 머리글) 쪽: 머리글 앞뒤 줄 그대로
        ls = t.splitlines()
        hs_ = [k for k, ln in enumerate(ls) if re.search(r"계약금\s*\(", ln) and re.search(r"중도금|잔금", ln)]
        if hs_ and "--raw" in sys.argv[1:] + [""]:
            pass
        for k in hs_[:1]:
            print(f"  [표 p{i + 1}]")
            for ln in ls[max(0, k - 8): k + 14]:
                print("   |", ln[:200])
    for i, t in enumerate(texts):   # 시스템 에어컨 금액표
        if re.search(r"시스템\s*에어컨", t) and re.search(r"\d{1,3},\d{3},\d{3}|\d{1,3},\d{3}\s*천?원", t):
            ls = t.splitlines()
            k = next(k for k, ln in enumerate(ls) if re.search(r"시스템\s*에어컨", ln))
            print(f"  [에어컨 p{i + 1}]")
            for ln in ls[k: k + 16]:
                print("   |", ln[:200])
            break
    seen = 0 if "-v" in sys.argv else 999
    for i, t in enumerate(texts):
        for ln in t.splitlines():
            if KEY.search(ln) and seen < 70 and len(ln.strip()) > 3:
                print(f"  p{i + 1}: {ln.strip()[:170]}")
                seen += 1
