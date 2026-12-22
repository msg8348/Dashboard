"""입주자모집공고문(PDF)에서 시스템 에어컨 옵션 표 보기 (확인용 · PROBE 워크플로).

    python tools/notice_air.py 2023000287 2025000415      # 여러 단지

'시스템 에어컨' 글자가 나온 쪽에서 그 뒤 40줄을 쪽 번호와 함께 출력 (표 모양 확인 · 읽기 규칙 만들 때).
"""
import io
import os
import re
import sys

import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import notice  # noqa: E402
import pdfplumber  # noqa: E402

KEY = requests.utils.unquote(os.environ.get("MOLIT_API_KEY", ""))
for hid in sys.argv[1:] or ["2023000287"]:
    r = requests.get("https://api.odcloud.kr/api/ApplyhomeInfoDetailSvc/v1/getAPTLttotPblancDetail",
                     params={"page": 1, "perPage": 5, "serviceKey": KEY, "returnType": "JSON", "cond[HOUSE_MANAGE_NO::EQ]": hid}, timeout=60)
    rows = r.json().get("data") or []
    if not rows:
        print(f"\n===== {hid}: 상세 없음")
        continue
    print(f"\n===== {hid} {rows[0].get('HOUSE_NM')}")
    s = requests.Session()
    s.headers.update(notice.UA)
    for link in notice.pdf_links(rows[0].get("PBLANC_URL"), s)[:2]:
        data = s.get(link, timeout=120).content
        if data[:4] != b"%PDF":
            continue
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            shown = 0
            for pi, pg in enumerate(pdf.pages[:notice.BAL_PAGES]):
                lines = (pg.extract_text() or "").splitlines()
                for i, line in enumerate(lines):
                    if re.search(r"시스템\s*에어\s*컨|시스템\s*냉방", line) and shown < 4:
                        shown += 1
                        print(f"--- p{pi + 1} 줄 {i}")
                        for x in lines[i:i + 40]:
                            print("  " + x.strip()[:170])
            print(f"(PDF {len(pdf.pages)}쪽 · 에어컨 구간 {shown}개)")
        break
