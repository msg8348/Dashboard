"""공고문 분양가 표 쪽 글자 출력 (PROBE 전용).  python tools/notice_price.py 2024000694 [시작쪽]"""
import io, json, re, sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import requests, pdfplumber
import notice

HID = sys.argv[1]
s = requests.Session(); s.headers.update(notice.UA)
url = f"https://www.applyhome.co.kr/ai/aia/selectAPTLttotPblancDetail.do?houseManageNo={HID}&pblancNo={HID}"
for link in notice.pdf_links(url, s)[:2]:
    r = s.get(link, timeout=120)
    if r.content[:4] != b"%PDF":
        continue
    with pdfplumber.open(io.BytesIO(r.content)) as pdf:
        texts = [(pg.extract_text() or "") for pg in pdf.pages[:24]]
        idx = [i for i, t in enumerate(texts) if re.search(r"공급\s*금액|분양\s*금액|분양\s*가격|공급\s*가격", t)]
        print("IDX", idx)
        for i in idx[:4]:
            for j in range(i, min(i + 3, len(texts))):
                print(f"\n======== PAGE {j+1} ========\n{texts[j][:6000]}")
        rows = []
        for t in texts[idx[0]: idx[0] + 6]:
            rows += notice._rows(t)
        print("\nROWS", rows)
    break
