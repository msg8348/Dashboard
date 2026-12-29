"""시스템 에어컨 금액 다시 읽기 시험 (확인용 · PROBE 워크플로).

    python tools/air_check.py 2026000087 2025000415      # 주택관리번호 여러 개

청약홈 단지 정보(공고 주소·타입)는 data 브랜치 applyhome.json 에서 읽음 (공개 저장소 raw).
공고문 PDF 전체 쪽에서 notice._aircon 결과를 찍고, 못 읽으면 '시스템 에어컨' 둘레 줄을 보여 줌 (읽기 규칙 넓힐 때).
"""
import io
import os
import re
import sys

import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import notice  # noqa: E402
import pdfplumber  # noqa: E402

RAW = "https://raw.githubusercontent.com/msg8348/Dashboard/data/applyhome.json"
houses = {h["id"]: h for h in requests.get(RAW, timeout=60).json()["houses"]}
for hid in sys.argv[1:]:
    h = houses.get(hid)
    if not h or not h.get("url"):
        print(f"\n===== {hid}: 단지 정보 없음")
        continue
    print(f"\n===== {hid} {h['name']} · 타입 {', '.join(t[2] for t in h.get('types', []) if len(t) >= 5)}")
    s = requests.Session()
    s.headers.update(notice.UA)
    try:
        links = notice.pdf_links(h["url"], s)[:3]
    except Exception as e:
        print("  공고 페이지 오류", type(e).__name__)
        continue
    for link in links:
        data = s.get(link, timeout=120).content
        if data[:4] != b"%PDF":
            continue
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            texts = [(pg.extract_text() or "") for pg in pdf.pages]
        air60 = notice._aircon(texts[:notice.BAL_PAGES], h["types"])
        air = notice._aircon(texts, h["types"])
        pages = [i + 1 for i, t in enumerate(texts) if notice.AIR_HEAD.search(t)]
        print(f"  PDF {len(texts)}쪽 · 에어컨 글자 쪽 {pages[:8]} · 60쪽까지 {air60 or '없음'} · 전체 {air or '없음'}")
        if not air:   # 금액표가 있는 쪽만 (주의 문구 줄은 빼고)
            shown = 0
            for pi in pages:
                lines = texts[pi - 1].splitlines() + (texts[pi].splitlines() if pi < len(texts) else [])
                for i, ln in enumerate(lines):
                    seg = [x for x in lines[i:i + 45] if not x.strip().startswith(("※", "•", "- ", "ㆍ", "·"))]
                    if notice.AIR_HEAD.search(ln) and shown < 2 and sum(bool(re.search(r"\d{1,3},\d{3},\d{3}", x)) for x in seg[:25]) >= 2:
                        shown += 1
                        print(f"  --- p{pi} 줄 {i}")
                        for x in seg[:32]:
                            print("    " + x.strip()[:170])
                        break
                if shown >= 2:
                    break
            if not shown:
                print("  (에어컨 금액표 없음 — 무상이거나 그림 표)")
        if air or pages:
            break
