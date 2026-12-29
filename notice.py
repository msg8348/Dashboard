"""청약홈 입주자모집공고문(PDF)에서 타입·층별 분양가와 총 세대수 읽기.

    get(house, cache, budget) → {"prices": {"84A": [[최저층, 최고층, 분양가(만원)], ...]}, "ok": bool,
                                  "total": 총세대, "gen": 일반분양, "mem": 조합원(토지등소유자), "res": 보류지}
결과는 store/notice.json 에 단지별로 저장해 한 번만 받는다 (못 읽은 단지는 30일 뒤 한 번만 다시 시도).
"""
import io
import json
import os
import re
from datetime import datetime

import requests

UA = {"User-Agent": "Mozilla/5.0 (compatible; nextdoorprice-bot)"}
RETRY_DAYS = 30
MAX_TRY = 2   # 같은 읽는 방식으로 최대 몇 번 시도 (다시 읽어도 거의 못 읽어서 — 실행 시간 절약)
VER = 4   # 읽는 방식이 바뀌면 올려서 다시 읽게 함
FV = 1   # 못 읽은 단지만 한 번 더 읽게 할 때 올림 (1: 층 칸에 '층' 글자 없는 표)


def _int(s):
    try:
        return int(str(s).replace(",", ""))
    except ValueError:
        return 0


def pdf_links(url, s):
    r = s.get(url, timeout=60)
    r.raise_for_status()
    links = re.findall(r"""https?://static\.applyhome\.co\.kr/[^"'\s<>]*getAtchmnfl\.do[^"'\s<>]*""", r.text)
    return list(dict.fromkeys(l.replace("&amp;", "&") for l in links))


FLOOR = re.compile(r"(?<![\d,.])(\d{1,2})\s*층?\s*(?:[-~∼]\s*(\d{1,2}|최상)\s*층|층\s*(이상)|층)")
FLOOR2 = re.compile(r"(?<![\d,.])(\d{1,2})(?:\s*[-~∼]\s*(\d{1,2}))?()\s+(?=\d{1,3}\s+\d{1,3}(?:,\d{3}){2,})")   # 층 칸에 '층' 글자 없는 표 (써밋 리미티드 남천: '4~5 4 699,240,000 …' = 층 · 세대수 · 금액)
NUM = re.compile(r"(?<![\d.])(\d{1,3}(?:,\d{3})+|\d+|-)(?![\d.])")


PDF_BUDGET = [400]   # 한 번 실행에 공고 페이지 최대 몇 곳 읽을지 (청약단지 '모집공고문' 버튼 링크)


def pdf_url(house, cache, today):
    """청약홈 공고 페이지의 '모집공고문 보기' PDF 주소 (static.applyhome.co.kr) — PDF 는 받지 않고 주소만 store/pdflink.json 에 한 번 저장.
    못 찾으면 '' (7일 뒤 다시). cache: {주택관리번호: [주소, 날짜]}"""
    hid, url = house.get("id"), house.get("url")
    c = cache.get(hid)
    if c and (c[0] or (today - datetime.strptime(c[1], "%Y%m%d")).days < 7):
        return c[0]
    if not url or PDF_BUDGET[0] <= 0:
        return c[0] if c else ""
    PDF_BUDGET[0] -= 1
    link = ""
    try:
        s = requests.Session()
        s.headers.update(UA)
        link = (pdf_links(url, s) or [""])[0]
    except Exception:
        pass
    cache[hid] = [link, today.strftime("%Y%m%d")]
    return link


def _rows(text, pos=False):
    """글자에서 [최저층, 최고층, 합계(원 단위 그대로)] 를 차례로 뽑는다.
    합계 = 앞의 2~3개 금액(대지비 + 건축비 (+ 부가세)) 의 합과 같은 숫자 — 열 순서가 달라도 찾을 수 있게."""
    out = _rows_by(text, pos, FLOOR)
    return out or _rows_by(text, pos, FLOOR2)


def _rows_by(text, pos, pat):
    out = []
    marks = list(pat.finditer(text))
    for i, m in enumerate(marks):
        seg = text[m.end(): marks[i + 1].start() if i + 1 < len(marks) else m.end() + 400]
        nums = [0 if x == "-" else int(x.replace(",", "")) for x in NUM.findall(seg)[:14]]
        lo = int(m.group(1))
        hi = 99 if (m.group(2) == "최상" or m.group(3)) else int(m.group(2) or m.group(1))
        tot = 0
        for k in range(len(nums) - 2):
            a, b, c = nums[k], nums[k + 1], nums[k + 2]
            if a > 0 and b > 0 and abs(a + b - c) <= 2 and c >= 1000:
                tot = c
                break
            if k + 3 < len(nums):
                d = nums[k + 3]
                if a > 0 and b > 0 and abs(a + b + c - d) <= 2 and d >= 1000 and d > a:
                    tot = d
                    break
        if not tot:   # 합계만 있는 표: 바로 뒤에 계약금(10%·5%·20%)이 오는 금액
            for k in range(len(nums) - 1):
                a, b = nums[k], nums[k + 1]
                if a >= 1000 and b and any(abs(a * f - b) <= 1 for f in (0.1, 0.05, 0.2)):
                    tot = a
                    break
        if tot:
            hh = nums[0] if nums and 0 < nums[0] < 500 and nums[0] != tot else 0   # 층 바로 뒤 작은 수 = 해당 세대수
            out.append([lo, hi, tot, m.start(), hh] if pos else [lo, hi, tot])
    return out


def _segments(rows):
    """층이 다시 낮아지거나 금액이 20% 넘게 바뀌면 새 묶음 (타입이 바뀌는 곳)."""
    segs, cur = [], []
    for r in rows:
        if cur and (r[0] < cur[-1][0] or abs(r[2] - cur[-1][2]) > cur[-1][2] * 0.2):   # 층이 낮아지거나 금액이 크게 바뀜
            segs.append(cur)
            cur = []
        cur.append(r)
    if cur:
        segs.append(cur)
    return segs


def _cost(sgs, lab, top, n, labs, hh_ok):
    """묶음들(sgs)을 한 타입(lab)으로 볼 때 어색한 정도. 작을수록 그럴듯함.
    · 타입 최고가보다 비싼 묶음이 있으면 불가능에 가깝게
    · 세대수가 표에 있으면 묶음 세대수 합 = 청약홈 타입 세대수 (가장 믿을 만함)
    · 표 안에 타입 이름 칸이 읽히면 이름 자리 ≈ 묶음 가운데 (병합 칸은 가운데에 찍힘)
    · 둘 다 없으면 묶음 최고가가 타입 최고가에 가까운 쪽"""
    c = sum(max(0, max(r[2] for r in sg) - top - 10) for sg in sgs) * 1e6
    rows = [r for sg in sgs for r in sg]
    used = False
    if hh_ok and n:
        c += abs(sum(r[4] for r in rows) - n) / n * 1000
        used = True
    if labs.get(lab):
        mid = (rows[0][3] + rows[-1][3]) / 2
        c += min(abs(p - mid) for p in labs[lab]) / 2000
        used = True
    if not used:
        c += sum(abs(max(r[2] for r in sg) - top) for sg in sgs) / top
    return c


def assign(rows, types, labs=None):
    """묶음별 최고가 = 청약홈 타입별 최고 분양가 로 타입을 맞추고 단위(원·천원·만원)를 정한다.
    한 타입에 동·호(라인)별 금액표가 여러 개면 최고가가 안 맞는 묶음이 생김 → 앞뒤 타입 중 어디 것인지
    _cost 가 가장 작게 나누기 (타입 묶음은 표에서 이어져 있음)."""
    tops = [(t[2], t[3]) for t in types if len(t) > 3 and t[3]]
    if not tops or not rows:
        return {}
    top = dict(tops)
    cnt = {t[2]: t[1] for t in types if len(t) > 3 and t[3]}
    pos = all(len(r) > 4 for r in rows)
    labs = (labs or {}) if pos else {}
    hh_ok = pos and all(r[4] for r in rows) and 0.9 <= sum(r[4] for r in rows) / max(1, sum(cnt.values())) <= 1.15
    best = {}
    for scale in (10000, 10, 1):
        segs = _segments([[a, b, round(c / scale)] + list(r) for a, b, c, *r in rows])
        used, own = set(), []
        for sg in segs:
            mx = max(r[2] for r in sg)
            cand = [l for l, tp in tops if abs(tp - mx) <= 10 and l not in used]
            if cand:
                used.add(cand[0])
            own.append(cand[0] if cand else None)
        A = [i for i, l in enumerate(own) if l]
        if not A:
            continue
        n, K = len(segs), len(A)
        L = [A[k + 1] - A[k] - 1 for k in range(K - 1)]

        def blk(k, jp, jk):
            s0 = A[k] - (L[k - 1] - jp) if k else 0
            e0 = A[k] + jk if k < K - 1 else n - 1
            return segs[s0:e0 + 1]

        def cost(k, jp, jk):
            if not pos:
                return sum(abs(max(r[2] for r in sg) - top[own[A[k]]]) for sg in blk(k, jp, jk)) / top[own[A[k]]] \
                    + sum(max(0, max(r[2] for r in sg) - top[own[A[k]]] - 10) for sg in blk(k, jp, jk)) * 1e6
            return _cost(blk(k, jp, jk), own[A[k]], top[own[A[k]]], cnt.get(own[A[k]]), labs, hh_ok)

        # 앞에서부터: dp[j] = 앞 타입들 비용 합 (j = 직전 사이 구간에서 앞 타입이 가져간 묶음 수)
        dp, back = {0: 0.0}, []
        for k in range(K):
            nj = range(L[k] + 1) if k < K - 1 else [0]
            nd, bk = {}, {}
            for jk in nj:
                for jp, v in dp.items():
                    c = v + cost(k, jp, jk)
                    if jk not in nd or c < nd[jk]:
                        nd[jk], bk[jk] = c, jp
            dp = nd
            back.append(bk)
        js, j = [], 0
        for k in range(K - 1, -1, -1):
            js.append(j)
            j = back[k][j]
        js.reverse()   # js[k] = k번째 타입이 뒤 구간에서 가져간 묶음 수
        for k in range(K - 1):
            for m in range(L[k]):
                own[A[k] + 1 + m] = own[A[k]] if m < js[k] else own[A[k + 1]]
        for m in range(A[0]):
            own[m] = own[A[0]]
        for m in range(A[-1] + 1, n):
            own[m] = own[A[-1]]
        res = {}
        for sg, l in zip(segs, own):
            res.setdefault(l, []).extend([r[:3] for r in sg])
        if len(res) > len(best):
            best = res
    return best


BV = 5   # 확장비 읽는 방식 버전 — 올리면 확장비를 못 읽었거나 일부 타입만 읽은 단지만 다시 읽음 (3: 무상 제공·기시공 = 분양가 포함 · 4: 59A1, 59A2 처럼 세부 번호 붙은 타입 · 5: 40쪽 넘는 뒤쪽(옵션 안내)까지)


BAL_PAGES = 60   # 확장비 표를 찾을 쪽 수 (대연 디아이엘 41~45쪽 · 베뉴브 해운대 42~44쪽)


def bal_part(bal, house):
    """확장비를 일부 타입만 읽었는지 (분양가 포함 _in 은 완전)."""
    if not bal or bal.get("_in"):
        return False
    return any(len(t) > 2 and t[2] not in bal for t in house.get("types") or [])
INCL = re.compile(r"발코니.{0,160}?(?:분양\s*가|공급\s*금액|공급\s*가격|분양\s*금액)\s*에\s*포함(?!\s*(?:되어\s*있지|되지|하지|돼\s*있지)\s*않)", re.S)
# 확장이 무상(기시공)이라 따로 낼 확장비가 없는 단지 — 금액을 못 읽었을 때만 봄. '확장 시 무상 제공 품목'(확장 선택 세대 혜택)은 제외
FREE = re.compile(r"발코니\s*비\s*확장[^\n]{0,15}?선택\s*(?:하실\s*|할\s*)?수\s*없|(?:확장형\s*발코니|발코니\s*확장형?)(?!\s*(?:공사\s*)?(?:선택\s*|계약\s*)?(?:시|세대|품목))[^\n\d]{0,40}?(?:기\s*시공\s*되어|무상\s*(?:으로\s*)?(?:일괄\s*)?(?:제공|시공))")
# 확장비 표 다음에 오는 다른 옵션 표(붙박이장·바닥·중문 등) — 그 금액을 확장비로 잘못 읽지 않게 여기서 끊음
NEXT = re.compile(r"플러스\s*옵션|가구\s*옵션|인테리어\s*(?:특화|옵션)|붙박이|바닥\s*마감|중문|시스템\s*에어컨|빌트인|가전\s*(?:옵션|제품)|주방\s*(?:마감|특화|옵션)|드레스\s*룸|팬트리")


def _balcony(texts, types):
    """'발코니 확장' 표에서 타입별 확장 금액(만원). 분양권 거래가에는 확장비가 포함돼 프리미엄 계산 때 뺀다.
    · 확장이 분양가에 이미 포함된 단지(일괄 확장)는 {"_in": 1} — 뺄 금액 없음
    · '발코니 확장' 글자 뒤 ~ 다음 옵션 표 전까지에서만, 타입(84.9631A · 084.9631A · 84A) 바로 뒤 첫 금액 중
      300만~6,000만원(원·천원 단위 모두)만 믿는다."""
    pages = [t for t in texts if "발코니" in t and "확장" in t]
    if not pages:
        return {}
    text = "\n".join(pages)
    if INCL.search(text):
        return {"_in": 1}
    full = text
    wins = []
    for m in re.finditer(r"발코니\s*확장", text):
        w = text[m.start(): m.start() + 3000]
        n = NEXT.search(w, 20)
        wins.append(w[: n.start()] if n else w)
    text = "\n".join(wins)
    out = {}
    for t in types:
        if len(t) < 5:
            continue
        lab, area = t[2], t[4]
        let = lab[len(str(int(area))):] if lab[:len(str(int(area)))].isdigit() else ""
        whole, frac = f"{area:.4f}".split(".")
        pats = [rf"0?{whole}\.{frac}\s*{let}(?![A-Za-z])", rf"0?{whole}\.{frac[:2]}\d*\s*{let}(?![A-Za-z])"]
        if let:
            pats.append(rf"(?<![\d.]){whole}\s*{let}\d?(?![A-Za-z\d])")   # 59A1, 59A2 (세부 타입 번호)
            pats.append(rf"(?<![\d.]){whole}\s*{let}[A-Z]{{1,3}}\d?(?![A-Za-z\d])")   # 84AL·84AH (저층·고층 등 세부 표기)
        else:
            pats.append(rf"(?m)^[ \t]*0?{whole}(?:[ \t]*㎡|형|타입)?(?=[ \t])")   # 줄 맨 앞 '84 12,300,000' (알파벳 없는 타입)
        for pat in pats:
            amt = 0
            for m in re.finditer(pat, text):
                for x in NUM.findall(text[m.end(): m.end() + 160])[:6]:
                    if x == "-":
                        continue
                    v = int(x.replace(",", ""))
                    for unit, step in ((10000, 1000), (10, 10)):   # 원(천원 단위까지: 9,685,000원) · 천원
                        if 300 <= v / unit <= 6000 and v % step == 0 and 4 <= v / unit / area <= 60:   # 전용 1㎡당 4만~60만원만 (계약금 10% 등 오인 방지)
                            amt = round(v / unit)
                            break
                    if amt:
                        break
                if amt:
                    break
            if amt:
                out[lab] = amt
                break
    out.update(_bal_cols(text, types))   # 타입이 머리글 한 줄에 나란히 있는 표 (59A 59B / 공급금액 16,500,000 14,500,000) — 칸 순서대로
    if not out and FREE.search(full):
        return {"_in": 1}
    return out


def _bal_cols(text, types):
    """'구분 59A 59B' 머리글 아래 '공급금액 16,500,000 14,500,000' — 타입 바로 뒤 첫 금액을 읽으면 모든 타입이 첫 칸 금액이 됨 (괴정역 푸르지오 더 센트럴)"""
    labs = {t[2]: t for t in types if len(t) >= 5}
    ls = text.splitlines()
    for i, ln in enumerate(ls):
        toks = ln.split()
        hd = [t for t in toks if t in labs]
        if len(hd) < 2 or len(hd) < len(toks) - 2 or len(set(hd)) != len(hd):
            continue
        for nx in ls[i + 1: i + 4]:
            nums = [x for x in re.findall(r"(?<![\d.])\d{1,3}(?:,\d{3})+(?![\d.])", nx)]
            if len(nums) < len(hd):
                continue
            out = {}
            for lab, x in zip(hd, nums):
                v, area = int(x.replace(",", "")), labs[lab][4]
                for unit, step in ((10000, 1000), (10, 10)):
                    if 300 <= v / unit <= 6000 and v % step == 0 and 4 <= v / unit / area <= 60:
                        out[lab] = round(v / unit)
                        break
            if len(out) == len(hd):
                return out
            break
    return {}


AV = 3   # 시스템 에어컨 읽는 방식 버전 — 올리면 분양가를 읽은 단지도 에어컨 금액만 다시 읽음 (2: 금액만 있는 표 · 84A/B 이름 · 3: 대수+금액 표 · 칸 머리 타입 · 120쪽 — 에어컨 못 읽은 단지만 다시)
AIR_HEAD = re.compile(r"시스템\s*에어\s*컨")
AIR_END = re.compile(r"(?m)^\s*(?:※|•|□|\d\)\s*(?!.*에어\s*컨)|\d\)\s*시스템\s*에어\s*컨\s*\(?\s*고급)")   # 표가 끝나는 줄: 주의 문구·다음 표(□ 고급형 등)·다음 번호 옵션


def _air_rows(line):
    """한 줄에서 옵션 금액(원 또는 천원): '6,200,000 620,000 5,580,000' 처럼 금액·계약금·잔금이 나란히 있는 것만 → 만원."""
    nums = [int(x.replace(",", "")) for x in re.findall(r"(?<![\d.])\d{1,3}(?:,\d{3})+(?![\d.])", line)]
    for i in range(len(nums) - 1):
        v, d = nums[i], nums[i + 1]
        tol = max(10, v * 0.002)
        split = any(abs(sum(nums[i + 1:i + 1 + j]) - v) <= tol for j in range(3, 6) if i + j < len(nums))   # 계약금·중도금…·잔금 합이 금액 (10/10/80 · 10/40/40/10)
        if v and any(abs(d - v * r) <= tol for r in (0.05, 0.1, 0.2, 0.3)) and (i + 2 >= len(nums) or abs(nums[i + 2] - (v - d)) <= tol or split):
            man = v / 10000 if v >= 100000 else v / 10   # 원 · 천원
            if 100 <= man <= 3000:
                return round(man)
    return 0


def _air_one(line):
    """계약금·잔금 칸 없이 금액만 있는 표: '2-2안 - 일반형 4개소(거실 + …) 5,600,000 무풍형' → 일반형 안만 (고급형 줄은 뺌) · 만원."""
    if not re.search(r"\d\s*-\s*\d\s*안", line) or "일반형" not in line or "고급형" in line:
        return 0
    nums = [int(x.replace(",", "")) for x in re.findall(r"(?<![\d.])\d{1,3}(?:,\d{3})+(?![\d.])", line)]
    man = round(nums[-1] / 10000) if nums and nums[-1] >= 100000 else 0
    return man if 100 <= man <= 3000 else 0


AIR_FREE = re.compile(r"(?:무상|기본)\s*(?:제공|설치)(?!\s*되는)")   # 제목 줄의 '(발코니 확장시 무상제공)' — 주의 문구 '기본 제공되는 냉매배관'은 아님 (힐스테이트 가장더퍼스트)
AIR_PAGES = 120   # 에어컨 표를 찾을 쪽 수 (청주 푸르지오 씨엘리체 62쪽 · 힐스테이트 가장더퍼스트 64쪽)


AIR_ROOM = re.compile(r"거실|주방|식당|안방|침실\s*\d?|알파\s*룸|다목적실|드레스\s*룸|멀티\s*룸|서재|팬트리")
AIR_PREM = re.compile(r"공기\s*청정|고급형|프리미엄|무풍|평면\s*변화|부분")   # 기본 제품·전실(전체) 안이 아닌 줄
AIR_NUM = re.compile(r"(?<![\d.])\d{1,3}(?:,\d{3}){2,}(?![\d.])")


def _air_n(line):
    """설치 대수: '4대' · '5개소' · '실내기-5대' · '1-1안 2 거실+침실1' — 없으면 적힌 방 개수 (거실+주방+안방 = 3) · 0."""
    m = re.search(r"(?<![\d.])(\d{1,2})\s*(?:대|개소)(?![가-힣])", line) or re.search(r"\d\s*안\s+(\d{1,2})\s+(?=\D)", line)
    if m:
        return int(m.group(1)), m.end()
    return len(AIR_ROOM.findall(line)), 0


def _air_cnt(line, near=()):
    """금액만 있는 표의 한 줄: '4대 거실, 침실1, 침실2, 침실3 7,290,000' · '59 거실… 4개소 7,480,000 748,000 …' → (대수, 만원) — 대수 뒤 첫 금액.
    대수가 없으면 적힌 방 개수, 그것도 없으면 위아래 줄(금액 없는 줄)의 대수 (더 플래티넘 스카이헤론 '실내기-5대')."""
    n, at = _air_n(line)
    nums = [int(x.replace(",", "")) for x in AIR_NUM.findall(line[at:])]
    man = round(nums[0] / 10000) if nums else 0
    if not 100 <= man <= 3000:
        return None
    for x in near:
        if not n and not AIR_NUM.search(x):
            n = _air_n(x)[0]
    return (n, man) if n else None


def _air_labs(blk, types):
    """표 안에서 타입 이름이 나온 줄 [(줄, 타입)] — '84A' · '84A/B' · '59㎡A,B' · '84 A,B,C형' · '84' (글자 없는 타입) · 숫자만 있는 줄 '49' (49A·49B 모두)."""
    labs = []
    for t in types:
        if len(t) < 5:
            continue
        lab, area = t[2], t[4]
        whole = str(int(area))
        let = lab[len(whole):] if lab[:len(whole)].isdigit() else ""
        pat = re.compile(rf"(?<![\d.,]){whole}(?:\.\d+)?\s*(?:㎡|m2)?\s*(?:[A-Z]\s*[/,·]\s*)*{let}(?![A-Za-z])" if let else rf"(?<![\d.,])0?{whole}(?:\.\d+)?(?![\d,.A-Za-z㎡])")
        for i, ln in enumerate(blk):
            if pat.search(re.sub(r"\(\s*\d+\s*개소\s*\)|\[\s*\d+\s*개소\s*\]|\d+\s*(?:개소|대)", " ", ln)) or (let and re.fullmatch(rf"\s*{whole}\s*(?:㎡|형|타입)?\s*", ln)):
                labs.append((i, lab))
    return labs


def _air_hdr(blk, types):
    """타입이 칸 머리에 나란한 표: '항목 내용 70A 70B 84A …' / '선택2. 5개소 … 8,400,000 8,400,000 …' (더샵 탕정인피니티시티 2차 · 시티오씨엘 6단지 '134PA')
    칸 수가 맞는 줄 중 기본 제품·전실 안(공기청정·고급형·부분 줄 빼고)의 가장 큰 금액."""
    names = [t[2] for t in types if len(t) >= 5]
    def lab_of(w):
        return None if not re.fullmatch(r"\d{2,3}[A-Z]{0,2}", w) else w if w in names else next((n for n in names if w.startswith(n) and len(w) == len(n) + 1), None)
    for k, ln in enumerate(blk):
        ws = ln.split()
        if sum(bool(lab_of(w)) for w in ws) < 2 or AIR_NUM.search(ln):
            continue
        hdr = [lab_of(w) for w in ws if re.fullmatch(r"\d{2,3}[A-Z]{0,2}", w)]
        if None in hdr or len(hdr) < 2:
            continue
        best = {}
        for ln2 in blk[k + 1:]:
            cells = re.findall(r"(?<![\d.])\d{1,3}(?:,\d{3}){2,}(?![\d.])|(?<=\s)-(?=\s|$)", ln2)
            if len(cells) != len(hdr) or AIR_PREM.search(ln2):
                continue
            for lab, c in zip(hdr, cells):
                if c == "-":
                    continue
                man, area = round(int(c.replace(",", "")) / 10000), next((t[4] for t in types if t[2] == lab), 0)
                if area and 1.5 <= man / area <= 40:
                    best[lab] = max(best.get(lab, 0), man)
        if best:
            return best
    return {}


def _air_loose(text, types):
    """계약금·잔금 칸 없이 '설치 대수 + 금액'만 있는 표 (아산탕정자이 · 천안 아이파크 · 운암자이포레나 · 힐스테이트 가장더퍼스트 · e편한세상 신곡 'ALT-2 거실 + 침실1 + 침실2').
    금액 줄마다 가장 가까운 타입 줄에 배정 → 타입별로 대수가 가장 많은 안의 첫 줄(앞쪽 = 기본 제품·일반형) 금액."""
    for m in AIR_HEAD.finditer(text):
        lines = text[m.start():m.start() + 8000].splitlines()
        if AIR_FREE.search(lines[0][:40]):
            return {}
        blk = []
        for i, ln in enumerate(lines[1:90]):
            if re.match(r"\s*(?:※|•|■|▣|\(\d\)|\d\)\s*(?!.*에어\s*컨))", ln) and i > 2:
                break
            blk.append(ln)
        hd = _air_hdr(blk, types)
        if hd:
            return hd
        rows = [(i, v) for i, ln in enumerate(blk) if (v := _air_cnt(ln, blk[max(0, i - 1):i] + blk[i + 1:i + 2]))]
        labs = _air_labs(blk, types)
        for i in sorted({l[0] for l in labs}):   # '84A, 84B, 84C,' 다음 줄 '84D, 84E, 84F' — 이어진 이름은 첫 줄로 (원주역 우미 린)
            nx = next((l[0] for l in sorted(labs) if l[0] > i), None)
            if blk[i].rstrip().endswith(",") and nx is not None and nx - i <= 3:
                labs = [(i, lab) if j == nx else (j, lab) for j, lab in labs]
        if len(rows) < 2 or not labs:
            continue
        best = {}
        for i, (n, v) in rows:
            same = [l for l in labs if l[0] == i]
            if not same:
                dmin = min(abs(l[0] - i) for l in labs)
                near = sorted(l[0] for l in labs if abs(l[0] - i) == dmin)
                same = [l for l in labs if l[0] == near[0]]   # 같은 거리면 위쪽 이름
            for _, lab in same:
                area = next((t[4] for t in types if t[2] == lab), 0)
                if area and 1.5 <= v / area <= 40 and n > best.get(lab, (0, 0))[0]:
                    best[lab] = (n, v)
        if best:
            return {k: v for k, (n, v) in best.items()}
    return {}


def _aircon(texts, types):
    """'시스템 에어컨' 유상옵션 첫 표(일반형)에서 타입별 가장 많이 다는 안(가장 비싼 금액, 만원).
    분양권 거래가에 포함되는 경우가 많아 프리미엄 계산 때 확장비처럼 뺀다. 무상 제공이면 {} (뺄 것 없음).
    표 모양: 타입 이름이 금액 줄과 같은 줄이거나, 여러 금액 줄(기본·전실)의 가운데 줄에 따로 있음 → 금액 줄마다 가장 가까운 타입 줄에 배정."""
    text = "\n".join(t for t in texts if AIR_HEAD.search(t))
    out = {}
    for m in AIR_HEAD.finditer(text):
        lines = text[m.start():m.start() + 4000].splitlines()
        if AIR_FREE.search(lines[0][:40]):
            return {}
        blk = []
        for i, ln in enumerate(lines[1:60]):
            if AIR_END.search(ln) and i > 2:
                break
            blk.append(ln)
        rows = [(i, _air_rows(ln) or _air_one(ln)) for i, ln in enumerate(blk)]
        rows = [(i, v) for i, v in rows if v]
        if len(rows) < 2:
            continue
        labs = []   # (줄, 타입 이름, 그 줄에 금액도 있는지)
        for t in types:
            if len(t) < 5:
                continue
            lab, area = t[2], t[4]
            whole = str(int(area))
            let = lab[len(whole):] if lab[:len(whole)].isdigit() else ""
            pat = re.compile(rf"(?<![\d.,]){whole}(?:\.\d+)?\s*(?:㎡|m2)?\s*(?:[A-Z]\s*[/,·]\s*)*{let}(?![A-Za-z])" if let else rf"(?<![\d.,])0?{whole}(?:\.\d+)?(?![\d,.A-Za-z㎡])")
            for i, ln in enumerate(blk):
                if pat.search(re.sub(r"\(\s*\d+\s*개소\s*\)|\[\s*\d+\s*개소\s*\]|\d+\s*(?:개소|대)", " ", ln)):
                    labs.append((i, lab, any(r[0] == i for r in rows)))
        if not labs:
            continue
        prev, closed = set(), set()   # 한 타입의 줄들이 끝난 뒤 다시 나오면 다음 제품 표(공기청정형·고급형) → 건너뜀 (힐스테이트 어울림 청주사직)
        for i, v in rows:
            same = [l for l in labs if l[0] == i]
            if same:
                cand = same
            else:
                dmin = min(abs(l[0] - i) for l in labs)
                cand = [l for l in labs if abs(l[0] - i) == dmin]
                cand.sort(key=lambda l: (l[2], l[0]))   # 같은 거리면 금액 없는 타입 줄(가운데 이름 칸) 먼저 · 그다음 위쪽
            got = {l[1] for l in ([l for l in cand if l[0] == cand[0][0]] if not same else cand)}   # 한 줄에 여러 타입('84A/B')이면 모두
            closed |= prev - got
            prev = got
            for lab in got - closed:
                area = next((t[4] for t in types if t[2] == lab), 0)
                if area and 1.5 <= v / area <= 40:   # 전용 1㎡당 1.5만~40만원
                    out[lab] = max(out.get(lab, 0), v)
        if out:
            break   # 첫 표(일반형)만
    return out or _air_loose(text, types)


def parse(data, types):
    """PDF → (가격표 {약식표기: [[최저층, 최고층, 만원]]}, 세대 정보)."""
    import pdfplumber
    info = {}
    with pdfplumber.open(io.BytesIO(data)) as pdf:
        pages = pdf.pages[:30]
        texts = [(pg.extract_text() or "") for pg in pages]
        whole = "\n".join(texts)
        m = re.search(r"공급\s*규모[^\n]*?총\s*([\d,]+)\s*세대", whole) or re.search(r"총\s*([\d,]+)\s*세대", whole)
        if m:
            info["total"] = _int(m.group(1))
        i = whole.find("공급규모") if "공급규모" in whole else whole.find("공급 규모")
        if i >= 0:   # '아파트 지하 4층, 지상 48층 3개동 총 660세대 …' — 줄바꿈이 섞여도 되게 400자 범위에서 가장 큰 값
            w = whole[i:i + 400]
            fl = [int(x) for x in re.findall(r"지상\s*(?:최고\s*)?(?:\d+\s*[~∼-]\s*)?(\d+)\s*층", w)]
            bd = [int(x) for x in re.findall(r"(\d+)\s*개\s*동", w)]
            if fl:
                info["fl"] = max(fl)
            if bd:
                info["bd"] = max(bd)
        m = re.search(r"주차\s*(?:대수|계획)?\s*[:：]?\s*(?:총\s*)?([\d,]{2,})\s*대", whole)
        if m:
            info["pk"] = _int(m.group(1))
        for k, pat in (("gen", r"일반\s*분양\s*([\d,]+)\s*세대"), ("mem", r"(?:토지등소유자|조합원)(?:\s*분양)?\s*([\d,]+)\s*세대"),
                       ("res", r"보류지\s*([\d,]+)\s*세대")):
            m = re.search(pat, whole)
            if m:
                info[k] = _int(m.group(1))
        idx = [i for i, t in enumerate(texts) if re.search(r"공급\s*금액|분양\s*금액|분양\s*가격|공급\s*가격", t)]
        best = {}
        for start in idx[:4]:
            blk = "\n".join(texts[start:start + 12])   # 동·호별 표가 길면 10쪽 넘게 이어짐
            rows = _rows(blk, pos=True)
            labs = {}
            if rows:
                lo, hi = rows[0][3], rows[-1][3]
                for t in types:
                    labs[t[2]] = [m.start() for m in re.finditer(rf"(?m)^{re.escape(t[2])}(?=[ \t]|$)", blk) if lo <= m.start() <= hi]
            got = assign(rows, types, labs)
            if len(got) > len(best):
                best = got
        more = [(pg.extract_text() or "") for pg in pdf.pages[30:BAL_PAGES]]   # 확장비 표는 뒤쪽(옵션 안내, 40쪽 넘는 경우도 많음)에 있음
        info["bal"] = _balcony(texts + more, types)   # 발코니 확장비 (타입별, 만원) — 못 읽으면 {}
        info["bv"] = BV
        info["air"] = _aircon(texts + more, types) or _aircon([(pg.extract_text() or "") for pg in pdf.pages[BAL_PAGES:AIR_PAGES]], types)   # 시스템 에어컨 (타입별 가장 많이 다는 안, 만원) — 무상·못 읽으면 {}
        info["av"] = AV
    return best, info


PV = 2   # 분양가 묶음 배정 방식 버전 — 올리면 타입 하나에 금액이 섞여 보이는(mixed) 단지만 다시 읽음 (2: 동·호별 금액표를 세대수·타입 이름 칸으로 배정)


def mixed(prices):
    """한 타입 안 금액이 20% 넘게 벌어짐 = 다른 타입 금액표가 섞였을 수 있음."""
    return any(rows and min(r[2] for r in rows) < max(r[2] for r in rows) * 0.8 for rows in (prices or {}).values())


def check(prices, types):
    """타입별 최고가가 청약홈 최고 분양가와 맞는 비율로 읽기가 맞았는지 판단."""
    tops = {t[2]: t[3] for t in types if len(t) > 3 and t[3]}
    hit = sum(1 for l, rows in prices.items() if l in tops and abs(max(r[2] for r in rows) - tops[l]) <= 10)
    return bool(tops) and hit >= max(1, len(tops) * 0.6)


def get(house, cache, today, budget):
    """캐시에 있으면 그대로, 없으면 (budget 남을 때) 받아서 읽는다. budget: [남은 횟수]."""
    hid = house["id"]
    c = cache.get(hid)
    if c and c.get("v") == VER and c.get("ok") and budget[0] > 0 and house.get("url") and (
            (c.get("bv") != BV and (not c.get("bal") or bal_part(c["bal"], house))) or not c.get("av") or (c["av"] < AV and not c.get("air"))):
        return _add_balcony(house, c, budget)   # 분양가는 이미 읽은 단지: 확장비·시스템 에어컨만 더 읽음 (분양가는 그대로)
    redo = bool(c and c.get("v") == VER and c.get("ok") and c.get("pv") != PV and mixed(c.get("prices")) and budget[0] > 0 and house.get("url"))
    retry = bool(c and not c.get("ok") and c.get("fv") != FV and budget[0] > 0 and house.get("url"))   # 읽는 방식이 나아진 뒤 못 읽었던 단지 한 번 더
    if not redo and not retry and c and c.get("v") == VER and (c.get("ok") or c.get("n", 1) >= MAX_TRY or (today - datetime.strptime(c["date"], "%Y%m%d")).days < RETRY_DAYS):
        return c   # 못 읽은 단지는 30일 뒤 한 번만 다시 (두 번 다 못 읽으면 읽는 방식(VER)이 바뀔 때까지 그대로)
    if budget[0] <= 0 or not house.get("url") or not house.get("types") or len(house["types"][0]) < 4:
        return c
    budget[0] -= 1
    out = {"v": VER, "pv": PV, "date": today.strftime("%Y%m%d"), "ok": False, "prices": {}, "n": (c.get("n", 1) + 1) if c and c.get("v") == VER else 1, "fv": FV}
    s = requests.Session()
    s.headers.update(UA)
    try:
        for link in pdf_links(house["url"], s)[:3]:
            r = s.get(link, timeout=120)
            if r.content[:4] != b"%PDF":
                continue
            prices, info = parse(r.content, house["types"])
            out.update(info)
            if prices:
                out["prices"] = prices
                out["ok"] = check(prices, house["types"])
                if out["ok"]:
                    break
    except Exception as e:
        out["err"] = str(e)[:120]
    if redo and not out["ok"]:   # 다시 읽기 실패 → 예전 값 그대로 두고 다시 시도 안 함
        c["pv"] = PV
        return c
    cache[hid] = out
    print(f"📄 공고문 {house['name']}: {'분양가 읽음' if out['ok'] else '분양가 못 읽음'} · 타입 {len(out['prices'])} · 총 {out.get('total', '-')}세대")
    return out


def _add_balcony(house, c, budget):
    budget[0] -= 1
    s = requests.Session()
    s.headers.update(UA)
    bal, air = {}, {}
    try:
        for link in pdf_links(house["url"], s)[:3]:
            r = s.get(link, timeout=120)
            if r.content[:4] != b"%PDF":
                continue
            import pdfplumber
            with pdfplumber.open(io.BytesIO(r.content)) as pdf:
                texts = [(pg.extract_text() or "") for pg in pdf.pages[:AIR_PAGES]]
            bal = _balcony(texts[:BAL_PAGES], house["types"])
            air = _aircon(texts, house["types"])
            if bal or air:
                break
    except Exception as e:
        print(f"📄 확장비 {house['name']}: 오류 {str(e)[:60]}")
        return c   # 다음에 다시
    old = c.get("bal") or {}
    if old and not old.get("_in") and not bal.get("_in") and len(bal) < len(old):
        bal = old   # 새로 읽은 게 더 적으면 예전 값 그대로
    c["bal"] = bal
    c["bv"] = BV
    c["air"] = air
    c["av"] = AV
    print(f"📄 에어컨 {house['name']}: " + (" · ".join(f"{k} {v:,}만" for k, v in air.items()) if air else "없음(무상·못 읽음)"))
    print(f"📄 확장비 {house['name']}: " + ("분양가에 포함(일괄 확장)" if bal.get("_in") else " · ".join(f"{k} {v:,}만" for k, v in bal.items()) if bal else "못 읽음"))
    return c


def load(path):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return {}


def save(path, cache):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, separators=(",", ":"))


def price_at(prices, label, floor, top=0):
    """그 타입·층의 분양가 (동 구분 없이 같은 층 구간들의 평균).
    공고문 표가 잘려 그 층이 없으면: 표의 가장 높은 층보다 위 = 청약홈 최고 분양가(top, 기준층 금액) · 아래·사이 = 가장 가까운 층 구간."""
    al = prices.get(label) or []
    rows = [r[2] for r in al if r[0] <= floor <= r[1]]
    if rows:
        return round(sum(rows) / len(rows))
    if not al or floor <= 0:
        return 0
    hi = max(r[1] for r in al)
    if floor > hi and top and top >= max(r[2] for r in al) * 0.98:
        return top
    dist = lambda r: r[0] - floor if floor < r[0] else floor - r[1]
    dmin = min(dist(r) for r in al)
    rows = [r[2] for r in al if dist(r) == dmin]
    return round(sum(rows) / len(rows))


# ---- 청약단지 상세: 발코니 확장비 · 중도금 조건 · 계약 조건 · 총 세대수 (모집공고문 PDF 에서 — store/subinfo.json 에 한 번만)
XV = 2   # 읽는 방식 버전 — 올리면 다시 읽음 (2: 계약금·중도금·잔금 · 총 세대수 · 시스템 에어컨 · 칸 순서 확장비표)
DATE = re.compile(r"(?<!\d)(?:20|[\'‘’])(\d{2})\s*[.\-/]\s*(\d{1,2})\s*[.\-/]\s*(\d{1,2})")
AMT = re.compile(r"(?<![\d.,])\d{1,3}(?:,\d{3})+(?![\d,])")


def contract(texts):
    """공급금액표 머리글 '계약금(5%) 중도금(60%) 잔금' + 금액 줄 → 계약 조건
    {c: 계약금 %, m: 중도금 %, b: 잔금 %, n: 중도금 횟수, mp: [회차별 %], d: ['27.06', …] 중도금 날짜, k: 계약금 나눠 내는 횟수, f: 1차 정액(만원), d30: 2차가 30일 안}
    — 옵션(확장비·에어컨) 표가 아닌 앞쪽 25쪽 안의 첫 표만, 못 읽으면 {}"""
    for t in texts[:25]:
        ls = t.splitlines()
        for i, ln in enumerate(ls):
            mc, mm = re.search(r"계약금\s*\(\s*(\d{1,2})\s*%\s*\)", ln), re.search(r"중도금\s*\(\s*(\d{1,2})\s*%\s*\)", ln)
            mb = re.search(r"잔금\s*\(\s*(\d{1,2})\s*%\s*\)", ln)
            if not (mc and (mm or mb)) or not re.search(r"공급\s*금액|분양\s*가격|분양\s*금액|공급\s*가격", "\n".join(ls[max(0, i - 8): i + 2])):
                continue
            c, m = int(mc.group(1)), int(mm.group(1)) if mm else 0   # 중도금 없음 = 후분양·준공 후 분양 (계약금 10% · 잔금 90%, 12.27)
            b = int(mb.group(1)) if mb else 100 - c - m
            if c + m + b != 100 or not (0 < c <= 30 and (20 <= m <= 80 or (m == 0 and b >= 50))):   # 옵션 표(계약금 10% · 중도금 10% · 잔금 80%)는 건너뜀
                continue
            hd = "\n".join(ls[i: i + 6])
            mp = [int(x) for x in re.findall(r"\d\s*[회차]\s*\(\s*(\d{1,2})\s*%\s*\)", hd)]
            out = {"c": c, "m": m, "b": b}
            # 금액 줄: 공급금액 T 뒤 금액들의 합 = T 인 곳 → 계약금 몇 번 · 1차 정액 · 중도금 횟수
            rows = []
            for r in ls[i + 1:]:
                v = [int(x.replace(",", "")) for x in AMT.findall(r)]
                hit = None
                for a in range(len(v)):
                    if v[a] < 30_000_000 or hit:
                        continue
                    acc = 0
                    for e in range(a + 1, len(v)):
                        acc += v[e]
                        if abs(acc - v[a]) <= 10 * (e - a) and e - a >= 2:
                            hit = (v[a], v[a + 1: e + 1])
                            break
                        if acc > v[a]:
                            break
                if hit:
                    rows.append(hit)
                if len(rows) >= 6:
                    break
            if rows:
                tot, parts = rows[0]
                k, acc = 0, 0
                while k < len(parts) and acc < tot * c / 100 - tot * 0.002:
                    acc += parts[k]
                    k += 1
                if abs(acc - tot * c / 100) <= tot * 0.003:
                    n, acc2 = 0, 0
                    while k + n < len(parts) and acc2 < tot * m / 100 - tot * 0.002:
                        acc2 += parts[k + n]
                        n += 1
                    out["k"] = k
                    if m and abs(acc2 - tot * m / 100) <= tot * 0.003:
                        out["n"] = n
                        if not mp:
                            mp = [round(x / tot * 100) for x in parts[k: k + n]]
                    if k == 2 and len({r[0] for r in rows}) >= 2 and len({r[1][0] for r in rows}) == 1 and rows[0][1][0] % 1_000_000 == 0:
                        out["f"] = rows[0][1][0] // 10000   # 1차 계약금 정액 (만원) — 공급금액이 달라도 같은 금액
            if mp and sum(mp) == m:
                out["mp"] = mp
                out.setdefault("n", len(mp))
            ds = [f"{y}.{int(mo):02d}" for y, mo, _ in DATE.findall(hd) if 1 <= int(mo) <= 12]
            if out.get("n") and len(ds) == out["n"]:
                out["d"] = ds
            if re.search(r"30\s*일\s*이?\s*내", hd) and out.get("k") == 2:
                out["d30"] = 1
            return out
    return {}


def air_opts(texts):
    """시스템 에어컨 유상옵션 표 → [[대수, 최저 만원, 최고 만원], …] (대수 순, 타입마다 금액이 다르면 범위) — 못 읽으면 []"""
    for pi, t in enumerate(texts):
        if not re.search(r"시스템\s*에어컨", t):
            continue
        ls = t.splitlines()
        k = next((j for j, ln in enumerate(ls) if re.search(r"시스템\s*에어컨", ln)), 0)
        got = {}
        for ln in ls[k: k + 45]:
            mq = re.search(r"(?<![\d.])(\d{1,2})\s*(?:대|개소|개실)(?![가-힣])", ln)
            if not mq:
                continue
            v = [int(x.replace(",", "")) for x in AMT.findall(ln[mq.end():])]
            v = [x for x in v if 1_000_000 <= x <= 30_000_000]
            if v:
                got.setdefault(int(mq.group(1)), []).append(round(v[0] / 10000))
        if got:
            return [[q, min(a), max(a)] for q, a in sorted(got.items())]
    return []
CV = 1   # 계약 조건 읽는 방식 — 올리면 계약 조건을 못 읽은 단지만 다시 (1: 중도금 없는 표 · pdfplumber 로 못 읽으면 pypdfium2 글자로 한 번 더, 12.27)
X_BUDGET = [40]   # 한 번 실행에 새로 읽을 공고문 수 — subscr.build 가 시도마다 SUBINFO_MAX(12)로 다시 채움
_NEG = re.compile(r"^[^.\n]{0,15}(?:아님|아니|않|불가|미적용|제외)")


def mid_terms(text):
    """중도금 조건: 'free' 무이자 · 'defer' 이자후불제 · '' 못 찾음 (부정 표현은 건너뜀)"""
    t = re.sub(r"[ \t]+", " ", text)
    for m in re.finditer(r"무\s*이자", t):
        if re.search(r"중\s*도\s*금", t[max(0, m.start() - 40): m.end() + 20]) and not _NEG.match(t[m.end():]):
            return "free"
    if re.search(r"중도금\s*(?:대출\s*)?이자[^\n]{0,25}(?:사업\s*주체|시행\s*사|시행\s*자|회사)[^\n]{0,10}(?:부담|대납)", t):
        return "free"
    for m in re.finditer(r"이자\s*후\s*불", t):
        if not _NEG.match(t[m.end():]):
            return "defer"
    return ""


def extra(house, link, cache, today):
    """청약 상세용 {bal: 타입별 확장비(만원) 또는 {_in:1}, mid: 중도금 조건} — cache: {주택관리번호: {...}}"""
    hid = house["id"]
    c = cache.get(hid)
    if c and c.get("v") == XV and (c.get("ct") or c.get("cv") == CV or not c.get("ok")) and (c.get("ok") or (today - datetime.strptime(c["date"], "%Y%m%d")).days < 14):
        return c
    if not link or X_BUDGET[0] <= 0 or not house.get("types") or len(house["types"][0]) < 5:
        return c or {}
    X_BUDGET[0] -= 1
    out = {"v": XV, "cv": CV, "date": today.strftime("%Y%m%d"), "ok": False}
    try:
        s = requests.Session()
        s.headers.update(UA)
        r = s.get(link, timeout=120)
        if r.content[:4] == b"%PDF":
            import pdfplumber
            with pdfplumber.open(io.BytesIO(r.content)) as pdf:
                texts = [(pg.extract_text() or "") for pg in pdf.pages[:BAL_PAGES]]
            whole = "\n".join(texts)
            out["bal"] = _balcony(texts, house["types"])
            out["mid"] = mid_terms(whole)
            m = re.search(r"공급\s*규모[^\n]*?총\s*([\d,]+)\s*세대", whole)
            if m and 0 < _int(m.group(1)) <= 20000:
                out["total"] = _int(m.group(1))   # 단지 전체 (조합원·보류지·임대 포함)
            ct = contract(texts) or contract(pdf_texts(r.content, BAL_PAGES))   # pdfplumber 가 머리글 칸을 여러 줄로 나누는 공고문 (e편한세상 센텀 리버루체)
            if ct:
                out["ct"] = ct
            air = air_opts(texts)
            if air:
                out["air"] = air
            out["ok"] = True
    except Exception as e:
        out["err"] = str(e)[:80]
    cache[hid] = out
    return out


# ── 지하철 연결 (모집공고문 문장) ─────────────────────────────
SV = 4   # 읽는 방식 버전 — 올리면 다시 읽음 (2: 발코니 확장비도 같이 · 3: 확장비 못 읽은 단지만 다시 — 무상 제공 = 분양가 포함 · 4: 못 읽었거나 일부 타입만 읽은 단지 다시 — 59A1 세부 번호)


def sl_fresh(c, house=None):   # 이 캐시 항목을 그대로 써도 되는지 (예전 판에서 확장비를 모든 타입 읽은 단지는 다시 안 읽음)
    return bool(c) and c[2] is not None and (c[0] == SV or (c[0] in (2, 3) and len(c) > 3 and bool(c[3]) and not bal_part(c[3], house or {})))
SL_BUDGET = [150]   # 한 번 실행에 새로 읽을 공고문 수 (전 시도 합쳐, 한 곳 약 2초) — 청약 중인 단지 먼저, 그다음 분양기록 최신순
SL_PER = 15   # 시도마다 최대 (한 시도가 다 쓰지 않게)
STN = re.compile(r"(?:\d\s*호선|도시철도|지하철|경전철|전철)[^.]{0,25}?([가-힣A-Za-z0-9]{2,12}역)(?=$|[^가-힣]|[과와은는이을를으에의까부및])")
NOT_ST = ("지역", "구역", "권역", "영역", "광역", "전역", "해역", "수역", "무역", "역역", "인근역", "해당역", "철도역")


def pdf_texts(data, pages=90):
    """PDF 쪽별 글자 — 빠른 pypdfium2 먼저, 안 되면 pdfplumber."""
    try:
        import pypdfium2 as pdfium
        doc = pdfium.PdfDocument(data)
        return [doc[i].get_textpage().get_text_range() for i in range(min(len(doc), pages))]
    except Exception:
        import pdfplumber
        with pdfplumber.open(io.BytesIO(data)) as pdf:
            return [(pg.extract_text() or "") for pg in pdf.pages[:pages]]


def sublink(texts):
    """모집공고문에서 지하철역 연결 내용 → {st: 역, m: 거리(m), ug: 지하로 역까지 이동, plan: 연결통로·출입구 협의 중, x: 이동 못 하는 동}.
    역 이름이 있고 '지하로 이동' 또는 '연결통로·출입구 협의' 문장이 있을 때만 — 없으면 {}"""
    whole = " ".join(re.sub(r"\s+", " ", t) for t in texts)
    out, dist = {}, {}
    for s in re.split(r"[•※■▶◆○●□◦]|(?<=다\.)\s|(?<=요\.)\s|(?<=음\.)\s", whole):
        if len(s) > 400:
            continue
        m = STN.search(s)
        st = m.group(1) if m else ""
        if not st or st.endswith(NOT_ST) or len(st) < 3:
            continue
        d = re.search(r"(\d{1,4})\s*(?:m|M|미터)(?![a-zA-Z²])", s)
        if d and int(d.group(1)) <= 1000:
            dist.setdefault(st, int(d.group(1)))
        x = re.search(r"(\d{2,4}동)[^.,)]{0,25}?(?:이동\s*불가|불가|제외|이용할\s*수\s*없)", s)
        s2 = s.replace(x.group(0), "") if x else s
        ug = bool(re.search(r"지하", s2) and re.search(r"이동할\s*수\s*있|이동\s*가능|연결되어|연결됩니다|직접\s*연결|직결|통하여|통해", s2)
                  and re.search(r"출입|이동|연결|직결", s2)
                  and not re.search(r"협의|예정|계획|될\s*수\s*있|확정되지|미정|불가|않|없습니다|없음", s2))
        plan = bool(re.search(r"연결\s*통로|출입구", s) and re.search(r"협의|예정|계획|진행될\s*수|변경될\s*수|확정되지", s)
                    and not re.search(r"계획(?:이|은)\s*없|설치되지\s*않|설치하지\s*않|해당\s*없", s))
        if not (ug or plan):
            continue
        out.setdefault("st", st)
        if ug:
            out["ug"] = 1
            if x:
                out["x"] = x.group(1)
        if plan:
            out["plan"] = 1
    if out and dist.get(out["st"]):
        out["m"] = dist[out["st"]]
    return out


def sublink_get(house, link, cache, today):
    """캐시: {주택관리번호: [SV, 날짜, {역 연결}, {타입별 발코니 확장비(만원) 또는 _in}]} — 읽은 단지는 그대로, 못 받은 단지(오류·PDF 없음)는 7일 뒤 다시."""
    hid = house["id"]
    c = cache.get(hid)
    if sl_fresh(c, house) or (c and c[0] == SV and (today - datetime.strptime(c[1], "%Y%m%d")).days < 7):
        return c[2] or {}
    if not link or SL_BUDGET[0] <= 0:
        return (c[2] or {}) if c else {}
    SL_BUDGET[0] -= 1
    got, bal = None, {}
    try:
        s = requests.Session()
        s.headers.update(UA)
        r = s.get(link, timeout=120)
        if r.content[:4] == b"%PDF":
            texts = pdf_texts(r.content)
            got = sublink(texts)
            if got:
                print(f"🚇 역 연결 {house.get('name')}: {got}")
            types = house.get("types") or []
            bal = _balcony(texts, types)   # 발코니 확장비 — 빠른 글자 추출로 먼저
            idx = [i for i, t in enumerate(texts) if "발코니" in t and "확장" in t]
            if not bal and idx:   # 표 모양 때문에 못 읽으면 그 쪽만 pdfplumber 로 다시 (분양권 페이지와 같은 방식)
                import pdfplumber
                with pdfplumber.open(io.BytesIO(r.content)) as pdf:
                    bal = _balcony([(pdf.pages[i].extract_text() or "") for i in idx[:8]], types)
    except Exception as e:
        print(f"🚇 역 연결 {house.get('name')}: 오류 {str(e)[:60]}")
    cache[hid] = [SV, today.strftime("%Y%m%d"), got, bal or {}]
    return got or {}
