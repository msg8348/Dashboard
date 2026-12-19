"""입주자모집공고문(PDF)에서 교통 관련 문장 찾기 (확인용 · PROBE 워크플로).

    python tools/notice_grep.py 2025000415      # 베뉴브 해운대

공고 페이지 → PDF 받기 → 쪽마다 글자 추출 → 지하철·도시철도·역·연결통로가 들어간 줄을 쪽 번호와 함께 출력.
"""
import io
import os
import re
import sys

import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import notice  # noqa: E402

KEY = requests.utils.unquote(os.environ.get("MOLIT_API_KEY", ""))
HID = sys.argv[1] if len(sys.argv) > 1 else "2025000415"
PAT = re.compile(r"지하철|도시철도|경전철|연결\s*통로|지하\s*연결|철도|[가-힣A-Za-z]{1,8}역(?![가-힣])")

r = requests.get("https://api.odcloud.kr/api/ApplyhomeInfoDetailSvc/v1/getAPTLttotPblancDetail",
                 params={"page": 1, "perPage": 5, "serviceKey": KEY, "returnType": "JSON", "cond[HOUSE_MANAGE_NO::EQ]": HID}, timeout=60)
rows = r.json().get("data") or []
if not rows:
    sys.exit(f"상세 없음 (HTTP {r.status_code})")
url = rows[0].get("PBLANC_URL")
print("단지:", rows[0].get("HOUSE_NM"), "· 공고:", url)
s = requests.Session()
s.headers.update(notice.UA)
links = notice.pdf_links(url, s)
print("PDF", len(links), "개")
import pdfplumber  # noqa: E402
for li, link in enumerate(links[:3]):
    data = s.get(link, timeout=120).content
    if data[:4] != b"%PDF":
        print(f"[{li}] PDF 아님")
        continue
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        print(f"\n### PDF {li + 1}: {len(pdf.pages)}쪽")
        hit = 0
        for pi, pg in enumerate(pdf.pages):
            for line in (pg.extract_text() or "").splitlines():
                if PAT.search(line):
                    hit += 1
                    if hit <= 80:
                        print(f"p{pi + 1}: {line.strip()[:160]}")
        print(f"→ 찾은 줄 {hit}개")
