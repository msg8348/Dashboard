"""공고문 분양가 읽기 비교 (PROBE 전용): 지금 저장된 값(data 브랜치 notice.json) vs 새 방식.
    python tools/notice_price.py 2024000694,2023000287,..."""
import io, json, os, re, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import requests, pdfplumber
import notice

subprocess.run("git fetch -q --depth 1 origin data", shell=True)
hs = {h["id"]: h for h in json.loads(subprocess.check_output("git show FETCH_HEAD:applyhome.json", shell=True))["houses"]}
old = json.loads(subprocess.check_output("git show FETCH_HEAD:notice.json", shell=True))
s = requests.Session(); s.headers.update(notice.UA)


def summ(pr):
    return " | ".join(f"{l}:{len(r)}행 {min(x[2] for x in r)}~{max(x[2] for x in r)}" for l, r in sorted(pr.items()))


def bal_dump(h, content):   # 확장비: 발코니 쪽 글자 + 지금 방식 결과
    with pdfplumber.open(io.BytesIO(content)) as pdf:
        texts = [(pg.extract_text() or "") for pg in pdf.pages[:notice.BAL_PAGES]]
    b = notice._balcony(texts, h["types"])
    print("  예전 확장비:", (old.get(h["id"]) or {}).get("bal"))
    print("  확장비(지금 방식):", b, "· 쪽", len(texts), "· 타입", [(t[2], t[4]) for t in h["types"] if len(t) > 4])
    if MODE == "b3":
        if b:
            return
        for i, t in enumerate(texts):
            for m in re.finditer(r"발코니\s*확장", t):
                print(f"  --- p{i + 1} @{m.start()}"); print(t[max(0, m.start() - 60): m.start() + 700])
                break
        return
    pr, info = notice.parse(content, h["types"])
    print("  parse() 확장비:", info.get("bal"), "· 분양가 타입", len(pr), "ok" if notice.check(pr, h["types"]) else "NOT OK")
    if MODE == "b2":
        return
    for i, t in enumerate(texts):
        if "발코니" in t and "확장" in t:
            for m in re.finditer(r"발코니\s*확장", t):
                print(f"  --- p{i + 1} @{m.start()}"); print(t[max(0, m.start() - 100): m.start() + 900])
                break


MODE = sys.argv[2] if len(sys.argv) > 2 else ""
for hid in sys.argv[1].split(","):
    h = hs.get(hid)
    if not h:
        print(hid, "없음"); continue
    tops = {t[2]: t[3] for t in h["types"] if len(t) > 3}
    print(f"\n### {hid} {h['name']}  청약홈 최고가 {tops}")
    print("  예전:", summ((old.get(hid) or {}).get("prices") or {}))
    try:
        links = notice.pdf_links(h["url"], s)
        print("  PDF", len(links))
        for link in links[:3]:
            r = s.get(link, timeout=120)
            if r.content[:4] != b"%PDF":
                continue
            if MODE in ("b", "b2", "b3"):
                bal_dump(h, r.content)
                break
            pr, info = notice.parse(r.content, h["types"])
            if os.environ.get("V") or MODE == "v":
                with pdfplumber.open(io.BytesIO(r.content)) as pdf:
                    texts = [(pg.extract_text() or "") for pg in pdf.pages[:30]]
                idx = [i for i, t in enumerate(texts) if re.search(r"공급\s*금액|분양\s*금액|분양\s*가격|공급\s*가격", t)]
                for st in idx[:4]:
                    blk = "\n".join(texts[st:st + 12])
                    rows = notice._rows(blk, pos=True)
                    if not rows:
                        continue
                    lo, hi = rows[0][3], rows[-1][3]
                    labs = {t[2]: [m.start() for m in re.finditer(rf"(?m)^{re.escape(t[2])}(?=[ \t]|$)", blk) if lo <= m.start() <= hi] for t in h["types"]}
                    print("  start", st, "세대합", sum(r[4] for r in rows), "0세대행", sum(1 for r in rows if not r[4]), "labs", {k: v for k, v in labs.items() if v})
                    for sg in notice._segments([[a, b, round(c / 10000), p, hh] for a, b, c, p, hh in rows]):
                        print(f"    seg pos {sg[0][3]}-{sg[-1][3]} 세대{sum(x[4] for x in sg)} 행{len(sg)} {sg[0][2]}~{max(x[2] for x in sg)} 층{sg[0][0]}-{sg[-1][1]}")
            print("  새것:", summ(pr), "ok" if notice.check(pr, h["types"]) else "NOT OK")
            break
    except Exception as e:
        print("  오류", e)
