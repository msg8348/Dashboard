"""입주자모집공고문(PDF)에서 발코니 확장비 읽기 확인 (PROBE 워크플로).

    python tools/notice_bal.py 2023000451      # 더 비치 푸르지오 써밋

공고 페이지 → PDF → 빠른 글자 추출(pdf_texts)·pdfplumber 로 '발코니'·'확장'이 있는 쪽의 줄을 출력하고 _balcony 결과를 보여 줌.
"""
import io
import os
import sys

import requests

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import notice  # noqa: E402

KEY = requests.utils.unquote(os.environ.get("MOLIT_API_KEY", ""))
HID = sys.argv[1] if len(sys.argv) > 1 else "2023000451"
B = "https://api.odcloud.kr/api/ApplyhomeInfoDetailSvc/v1"
q = {"page": 1, "perPage": 100, "serviceKey": KEY, "returnType": "JSON", "cond[HOUSE_MANAGE_NO::EQ]": HID}
rows = requests.get(f"{B}/getAPTLttotPblancDetail", params=q, timeout=60).json().get("data") or []
if not rows:
    sys.exit("상세 없음")
url = rows[0].get("PBLANC_URL")
print("단지:", rows[0].get("HOUSE_NM"), "· 공고:", url)
tys = requests.get(f"{B}/getAPTLttotPblancMdl", params=q, timeout=60).json().get("data") or []
import re  # noqa: E402
types = []
for t in tys:   # HOUSE_TY '059.8917A' → [.., .., '59A', .., 59.8917] (분양 페이지 types 와 같은 자리)
    m = re.match(r"0*(\d+)\.(\d+)\s*([A-Za-z]*)", (t.get("HOUSE_TY") or "").strip())
    if m:
        types.append([0, 0, m.group(1) + m.group(3), 0, float(m.group(1) + "." + m.group(2))])
print("타입:", [(t[2], t[4]) for t in types])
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
    texts = notice.pdf_texts(data)
    idx = [i for i, t in enumerate(texts) if "발코니" in t and "확장" in t]
    print(f"\n### PDF {li + 1}: {len(texts)}쪽 · 발코니+확장 쪽 {[i + 1 for i in idx]}")
    print("빠른 추출 _balcony:", notice._balcony(texts, types))
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        pt = [(pdf.pages[i].extract_text() or "") for i in idx[:8]]
    print("pdfplumber _balcony:", notice._balcony(pt, types))
    for i, t in zip(idx[:4], pt[:4]):
        k = t.find("발코니")
        print(f"\n--- p{i + 1} (pdfplumber, '발코니' 앞뒤) ---")
        print(t[max(0, k - 300): k + 2200])
