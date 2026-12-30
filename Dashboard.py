"""부산 아파트 실거래 대시보드 생성기.

동작 개요
---------
1. 국토부 실거래 3종(아파트 매매 · 분양권 전매 · 전월세)을 최근 13개월치 data/*.json 에 저장합니다.
2. 매일 최근 3개월을 다시 받아 DB 를 갱신합니다. 어제까지 DB 에 없던 거래 = "오늘 새로 공개된 실거래".
3. 매매(분양권 포함)는 같은 단지·같은 전용면적의 기존 최고가, 전세는 기존 최고 보증금을 넘으면 신고가.
4. 지표단지 세대수 대비 거래량(회전율)을 최근 1년 / 3개월로 계산합니다.
5. templates/report_template.html 로 index.html 을 만듭니다.

사용법
------
    python Dashboard.py              # 일일 갱신 (DB 가 비어 있으면 13개월 전체 수집)
    python Dashboard.py --rebuild    # 국토부 DB 를 처음부터 다시 수집
    python Dashboard.py --demo       # API 없이 예시 데이터로 demo.html 생성
"""

import argparse
import json
import os
import random
import re
import time
import xml.etree.ElementTree as ET
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone

import requests
from jinja2 import Environment, FileSystemLoader

# ==========================================
# 1. 설정
# ==========================================
MOLIT_API_KEY = os.environ.get("MOLIT_API_KEY", "")
API = "https://apis.data.go.kr/1613000"
SOURCES = {
    # 키: (API 주소, 저장 파일, 이름)
    "sale": (f"{API}/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev", "data/real_estate_db.json", "아파트 매매"),
    "pre": (f"{API}/RTMSDataSvcSilvTrade/getRTMSDataSvcSilvTrade", "data/presale_db.json", "분양권 전매"),
    "rent": (f"{API}/RTMSDataSvcAptRent/getRTMSDataSvcAptRent", "data/rent_db.json", "아파트 전월세"),
}
PAGE_EXTRA = None   # (거래) → {rk, sc, st} 단지 페이지 순위·초등학교·역 (national.py 가 설정 · 카페 글) (12.24)
MAX_FLOOR = None   # (거래) → 단지 최고층수 (national.py 가 시도마다 설정 · 카페 글 저층·중층·고층) (12.24)
HIGH_DT = {}   # 신고가 비교 단위 → (역대 최고가, 그 계약일 YYYYMMDD) — national.hist_highs 가 채움 (카페 글 '○년 ○월에 거래된 전고점')
TYPE_LABEL = None   # (거래) → '84A' 같은 청약홈 약식표기 (national.py 가 시도마다 설정)
TYPE_PY = None      # (거래) → 청약홈 공고 공급면적으로 구한 평형 (national.py 가 시도마다 설정, 모르면 None)
APT_PAGES = set()   # 단지 페이지가 만들어진 단지번호 (national.py 가 채움)
PAGE_NAME = {}   # {단지번호: 단지 페이지 이름} — national.py 가 complex.CODE_DN 을 넣음 (실거래 카드·리스트 이름 = 단지 페이지 이름)
APT_ALIAS = {}   # 1·2·3단지를 합친 단지: {단지번호: (대표 단지번호, 합친 이름)}
PRE_PAGES = set()   # 분양권 페이지가 만들어진 청약홈 주택관리번호
PRE_BY = {}   # 시도 키 → 분양권 거래 {주택관리번호: [[계약일, 금액, 층, 면적]]} (분양기록: 입주 전 단지의 지금 분양권 시세)
PRE_MOVED = {}   # 입주 후 매매 단지로 옮겨 간 분양권 {주택관리번호: 단지번호}
WINDOW_MONTHS = 13   # DB 에 보관할 개월 수 (1년 회전율 계산용)
REFRESH_MONTHS = 3   # 매일 다시 받아올 최근 개월 수
LIST_LEN = 15        # 타입별 리스트 최대 건수
RENT_PER_EOK = 40    # 월세 40만원 = 보증금 1억원으로 환산
KST = timezone(timedelta(hours=9))

BUSAN_LAWD_CD = {
    "중구": "26110", "서구": "26140", "동구": "26170", "영도구": "26200",
    "부산진구": "26230", "동래구": "26260", "남구": "26290", "북구": "26320",
    "해운대구": "26350", "사하구": "26380", "금정구": "26410", "강서구": "26440",
    "연제구": "26470", "수영구": "26500", "사상구": "26530", "기장군": "26710",
}

# 지표단지 설정
#  - name: 화면에 표시할 이름
#  - households: 세대수
#  - keywords(선택): 국토부 단지명과 다를 때 매칭할 이름들 (공백·괄호·특수문자는 무시하고 '포함' 여부로 비교)
INDICATOR_COMPLEXES = {
    "수영구": [
        {"name": "삼익비치", "households": 3060},
        {"name": "남천자이", "households": 913},
        {"name": "남천더샵프레스티지", "households": 975, "keywords": ["더샵남천프레스티지"]},
    ],
    "해운대구": [
        {"name": "해운대자이2차1단지", "households": 813},
        {"name": "더샵센텀파크1차", "households": 2752},
    ],
    "남구": [
        {"name": "대연힐스테이트푸르지오", "households": 2304},
        {"name": "더비치푸르지오써밋", "households": 1384},
    ],
    "동래구": [
        {"name": "동래래미안아이파크", "households": 3853},
        {"name": "사직롯데캐슬더클래식", "households": 1064},
    ],
    "연제구": [
        {"name": "레이카운티", "households": 4470},
        {"name": "연산롯데캐슬골드포레", "households": 1230},
    ],
    "부산진구": [
        {"name": "삼한골든뷰센트럴파크", "households": 1272},
    ],
    "금정구": [
        {"name": "래미안장전", "households": 1938},
    ],
    "강서구": [
        {"name": "명지더샵퍼스트월드3단지", "households": 1530, "keywords": ["더샵명지퍼스트월드3단지"]},
    ],
    "북구": [
        {"name": "화명롯데캐슬카이저", "households": 5239},
    ],
    "사상구": [
        {"name": "사상중흥S-클래스그랜드센트럴", "households": 1572, "keywords": ["사상중흥에스클래스그랜드센트럴"]},
    ],
    "사하구": [
        {"name": "힐스테이트사하역", "households": 1314},
    ],
    "동구": [
        {"name": "두산위브더제니스하버시티", "households": 2040},
    ],
    "서구": [
        {"name": "대신푸르지오2차", "households": 815},
    ],
    "영도구": [
        {"name": "봉래에일린의뜰", "households": 1216, "keywords": ["영도센트럴에일린의뜰"]},
    ],
    "기장군": [
        {"name": "일광자이푸르지오", "households": 1547},
    ],
}




# ==========================================
# 2. 공통 유틸
# ==========================================
def asset_ver():
    """static/ 의 js·css 내용 해시 6자."""
    import glob as _g
    import hashlib as _h
    m = _h.md5()
    for f in sorted(_g.glob("static/*.js") + _g.glob("static/*.css")):
        with open(f, "rb") as fp:
            m.update(fp.read())
    return m.hexdigest()[:6]


def normalize(s):
    return re.sub(r"[^0-9A-Za-z가-힣]", "", s or "").lower()


def area_type(a):
    """전용면적 → 타입 (59: 55~65㎡ 미만, 84: 78~88㎡, 나머지 기타)"""
    if 55 <= a < 65:
        return "59타입"
    if 78 <= a <= 88:
        return "84타입"
    return "기타"


TYPES = ["84타입", "59타입", "기타"]


def fmt_price(p):
    """만원 → '18억6,000만' / '22억' / '9,500만'"""
    p = int(p)
    eok, man = divmod(abs(p), 10000)
    sign = "-" if p < 0 else ""
    if eok and man:
        return f"{sign}{eok}억{man:,}만"
    if eok:
        return f"{sign}{eok}억"
    return f"{sign}{man:,}만"


def fmt_short(p):
    """만원 → '18억6,000' / '22억' / '9,500만' (리스트용 짧은 표기)"""
    s = fmt_price(p)
    return s[:-1] if "억" in s and s.endswith("만") else s


def ymd_label(s):
    return f"{s[2:4]}.{s[4:6]}.{s[6:8]}" if s else ""


def month_list(today, n):
    """오늘이 속한 달부터 과거로 n개월 (YYYYMM, 최신순)"""
    y, m = today.year, today.month
    out = []
    for _ in range(n):
        out.append(f"{y}{m:02d}")
        m -= 1
        if m == 0:
            y, m = y - 1, 12
    return out


def months_ago(today, n):
    y, m = today.year, today.month - n
    while m <= 0:
        y, m = y - 1, m + 12
    for d in range(today.day, 0, -1):   # 말일 보정
        try:
            return today.replace(year=y, month=m, day=d)
        except ValueError:
            continue


_SIB = re.compile(r"^(.+?)\d+단지$")


def sib_name(n):
    """국토부가 한 단지를 'OO1단지·2단지·3단지'로 나눠 신고한 경우 같은 단지로 (올림픽선수기자촌3단지 → 올림픽선수기자촌).
    주공·시영은 단지마다 따로 재건축된 다른 단지라 그대로."""
    m = _SIB.match(n)
    return m.group(1) if m and len(m.group(1)) >= 4 and not re.search(r"주공|시영", m.group(1)) else n


def high_key(t):
    """신고가 비교 단위: 같은 구 + 같은 단지명(1·2·3단지는 하나로) + 같은 전용면적(정수 반올림). 매매·분양권 공통."""
    return f"{t['d']}|{sib_name(normalize(t['n']))}|{round(t['a'])}"


def high_fold(prior):
    """예전 기준값(단지별로 따로 저장된 키) → 지금 키로 합침 (같은 키면 큰 값)."""
    out = {}
    for k, v in (prior or {}).items():
        p = k.split("|")
        if len(p) == 3:
            k = f"{p[0]}|{sib_name(p[1])}|{p[2]}"
        if v > out.get(k, 0):
            out[k] = v
    return out


def pyeong(a, t=None):
    """평형 — 청약홈 공고에 공급면적이 있는 단지는 그것으로 (양정자이더샵 59㎡ = 공급 89㎡ = 27평),
    없으면 실거래 전용면적을 전용률 75%로 환산 (84㎡≈34평, 59㎡≈24평)."""
    if t is not None and TYPE_PY:
        try:
            py = TYPE_PY(t)
        except Exception:
            py = None
        if py:
            return py
    return round(a / 0.75 / 3.3058) if a else None


def floor_label(f):
    f = str(f or "").strip()
    return f"{f}층" if f.lstrip("-").isdigit() else (f or "-")


# ==========================================
# 3. 국토교통부 실거래가 API 수집
# ==========================================
class FetchError(Exception):
    pass


class QuotaError(FetchError):
    """공공데이터포털 일일 호출 한도 초과 — 이 출처는 오늘 더 호출하지 않는다."""


def _text(item, *tags):
    for tag in tags:
        v = item.findtext(tag)
        if v is not None and v.strip():
            return v.strip()
    return ""


def _num(s):
    s = (s or "").replace(",", "").strip()
    return int(s) if s.isdigit() else None


def parse_item(src, item, district, deal_ym):
    cx = _text(item, "cdealType", "해제여부") == "O" or _text(item, "cdealDay", "해제사유발생일")
    if cx and src == "rent":
        return None   # 계약 해제 건 제외
    name = _text(item, "aptNm", "아파트", "단지")
    if not name:
        return None
    try:
        area = float(_text(item, "excluUseAr", "전용면적") or 0)
    except ValueError:
        area = 0.0
    y = _text(item, "dealYear", "년") or deal_ym[:4]
    m = _text(item, "dealMonth", "월") or deal_ym[4:]
    dd = _text(item, "dealDay", "일") or "1"
    t = {"d": district, "u": _text(item, "umdNm", "법정동"), "n": name, "s": _text(item, "aptSeq"),
         "a": area, "f": _text(item, "floor", "층"), "dt": f"{int(y):04d}{int(m):02d}{int(dd):02d}",
         "dong": _text(item, "aptDong")}
    if src == "rent":
        dep = _num(_text(item, "deposit", "보증금액"))
        mon = _num(_text(item, "monthlyRent", "월세금액")) or 0
        if dep is None:
            return None
        t.update(p=dep, m=mon, ct=_text(item, "contractType", "계약구분"))
        for k, tags in (("j", ("jibun", "지번")), ("by", ("buildYear", "건축년도"))):   # 과거 전월세 단지 묶기용
            v = _text(item, *tags)
            if v:
                t[k] = v
    else:
        p = _num(_text(item, "dealAmount", "거래금액"))
        if not p:
            return None
        t["p"] = p
        # 단지 페이지용: 등기일·지번·건축년도 (값이 있을 때만)
        for k, tags in (("rg", ("rgstDate", "등기일자")), ("j", ("jibun", "지번")), ("by", ("buildYear", "건축년도"))):
            v = _text(item, *tags)
            if v:
                t[k] = v
        if src == "pre" and _text(item, "ownershipGbn", "구분").startswith("입"):   # 분양권·입주권 전매 API 는 둘을 한 목록으로 줌 — 입주권만 표시 (손바뀜은 분양권만 셈, 12.25)
            t["ip"] = 1
        if cx:   # 계약 해제 건 — 통계에는 넣지 않고 단지 페이지 목록에만 '해제'로 표시 (fetch_month 가 따로 모음)
            t["x"] = _text(item, "cdealDay", "해제사유발생일") or "1"
    return t


def fetch_month(src, district, lawd_cd, deal_ym, cancels=None):
    """한 구/군의 한 달치 실거래. 실패 시 FetchError (기존 DB 데이터는 유지됨).
    cancels 리스트를 주면 계약 해제 건을 거기에 담는다 (반환값에는 해제 건이 없음)."""
    url = SOURCES[src][0]
    trades, page = [], 1
    while True:
        params = {"serviceKey": requests.utils.unquote(MOLIT_API_KEY), "LAWD_CD": lawd_cd,
                  "DEAL_YMD": deal_ym, "pageNo": str(page), "numOfRows": "1000"}
        res = None
        for attempt in range(3):
            try:
                res = requests.get(url, params=params, timeout=30)
                if res.status_code == 200:
                    break
            except requests.RequestException:
                pass
            time.sleep(2 ** attempt)
        if res is not None and res.status_code != 200 and "LIMITED_NUMBER" in res.text:
            raise QuotaError(f"{SOURCES[src][2]} 호출 한도 초과")
        if res is None or res.status_code != 200:
            body = res.text[:150] if res is not None else ""
            raise FetchError(f"{SOURCES[src][2]} HTTP {getattr(res, 'status_code', '-')} ({district} {deal_ym}) {body}")
        try:
            root = ET.fromstring(res.content)
        except ET.ParseError:
            raise FetchError(f"{SOURCES[src][2]} 응답 오류 ({district} {deal_ym}): {res.text[:150]}")
        code = root.findtext(".//resultCode", "") or root.findtext(".//returnReasonCode", "")
        if code not in ("00", "000"):
            msg = root.findtext(".//resultMsg", "") or root.findtext(".//returnAuthMsg", "")
            if code in ("22", "LIMITED_NUMBER_OF_SERVICE_REQUESTS_EXCEEDS_ERROR") or "LIMITED" in msg:
                raise QuotaError(f"{SOURCES[src][2]} 호출 한도 초과: {msg}")
            raise FetchError(f"{SOURCES[src][2]} API 오류 ({district} {deal_ym}): {code} {msg}")

        items = root.findall(".//item")
        for item in items:
            t = parse_item(src, item, district, deal_ym)
            if t:
                trades.append(t)
        total = int(root.findtext(".//totalCount", "0") or 0)
        if not items or page * 1000 >= total:
            break
        page += 1

    xs = [t for t in trades if t.get("x")]
    trades = [t for t in trades if not t.get("x")]
    seen = Counter()   # 거래 고유 ID (동일 조건 거래가 여러 건이면 #순번) — 해제 건은 빼고 매겨 기존 ID 가 바뀌지 않게
    for t in trades:
        rent_part = f"|{t['m']}" if src == "rent" else ""   # 매매 ID 형식은 예전과 동일하게 유지
        base = f"{t['d']}|{t['s'] or t['n']}|{t['a']}|{t['f']}|{t['dt']}|{t['p']}{rent_part}|{t['dong']}"
        seen[base] += 1
        t["id"] = f"{base}#{seen[base]}"
    if cancels is not None:
        cancels.extend(xs)
    return trades


# ==========================================
# 4. DB 로드 / 갱신 / 저장
# ==========================================
def load_db(src):
    path = SOURCES[src][1]
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as f:
                db = json.load(f)
            if db.get("version") == 2:
                return db
        except Exception:
            pass
    return {"version": 2, "trades": [], "fetched": []}


def save_db(src, db):
    path = SOURCES[src][1]
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, separators=(",", ":"))


def update_db(src, db, today, rebuild=False):
    """API 로 DB 갱신. 반환: 실패 메시지 목록"""
    today_s = today.strftime("%Y%m%d")
    months = month_list(today, WINDOW_MONTHS)
    bootstrap = rebuild or not db["trades"]
    fetched = set() if rebuild else set(db.get("fetched", []))
    groups = defaultdict(list)
    if not rebuild:
        for t in db["trades"]:
            groups[(t["d"], t["dt"][:6])].append(t)
    old_ids = {t["id"]: t for g in groups.values() for t in g}

    errors, ok = [], 0
    for district, cd in BUSAN_LAWD_CD.items():
        for i, ym in enumerate(months):
            if not (bootstrap or i < REFRESH_MONTHS or f"{district}|{ym}" not in fetched):
                continue
            try:
                fresh = fetch_month(src, district, cd, ym)
            except FetchError as e:
                errors.append(str(e))
                print("⚠️", e)
                if len(errors) >= 5 and not ok:
                    return errors   # 키 미승인 등으로 처음부터 계속 실패하면 중단 (기존 DB 유지)
                continue
            old_alt = {}   # 국토부가 나중에 '동'을 채워 ID 가 바뀐 같은 거래
            for t in groups.get((district, ym), []):
                b, _, n = t["id"].rpartition("#")
                old_alt.setdefault(b.rsplit("|", 1)[0] + "#" + n, t)
            for t in fresh:
                b, _, n = t["id"].rpartition("#")
                prev = old_ids.get(t["id"]) or old_alt.get(b.rsplit("|", 1)[0] + "#" + n)
                t["seen"] = prev["seen"] if prev else ("" if bootstrap else today_s)
            ok += 1
            groups[(district, ym)] = fresh
            fetched.add(f"{district}|{ym}")

    oldest = months[-1]
    db["trades"] = [t for (d, ym), g in groups.items() if ym >= oldest for t in g]
    db["fetched"] = sorted(x for x in fetched if x.split("|")[1] >= oldest)
    db["updated_at"] = today.strftime("%Y-%m-%d %H:%M")
    return errors


# ==========================================
# 5. 리포트 데이터 계산
# ==========================================
def todays(trades, today):
    """오늘 새로 공개된 거래 = 어제까지 수집한 목록에 없다가 오늘 처음 들어온 거래."""
    today_s = today.strftime("%Y%m%d")
    return [t for t in trades if t.get("seen") == today_s]


def mark_highs(new, history, prior, value=lambda t: t["p"], eligible=lambda t: True, seed=None):
    """new 각 거래에 'up'(신고가 여부)을 붙이고, 갱신된 최고가 맵을 돌려줌."""
    new_ids = {id(t) for t in new}
    base = high_fold(prior)
    hv = dict(seed or {})   # 최고가가 나온 계약일: {키: (금액, 계약일)} — 금액이 전고점과 같을 때만 날짜를 씀
    for t in history:
        if id(t) in new_ids or not eligible(t):
            continue
        k = high_key(t)
        base[k] = max(base.get(k, 0), value(t))
        if value(t) > hv.get(k, (0,))[0]:
            hv[k] = (value(t), t["dt"])
    baseline = dict(base)   # 오늘 거래를 반영하기 전 기준 (같은 날 다시 실행해도 결과가 같도록 이 값을 저장)
    for t in sorted(new, key=lambda x: (x["dt"], value(x))):
        t["up"] = False
        if not eligible(t):
            continue
        k, v = high_key(t), value(t)
        t["prev"] = base.get(k)   # 이 거래 직전까지의 최고가 (카드: 신고가 +금액 / 신고가까지 금액)
        if t["prev"] and hv.get(k, (0,))[0] == t["prev"]:
            t["prev_dt"] = str(hv[k][1])
        if v > hv.get(k, (0,))[0]:
            hv[k] = (v, t["dt"])
        if base.get(k) and v > base[k]:
            t["up"] = True
        base[k] = max(base.get(k, 0), v)
    return baseline


def comp_type(a):
    """전세·매매 평균 비교 단위: 59·84타입은 타입, 기타는 전용면적(반올림)끼리 — 74㎡가 101㎡ 전세와 섞이지 않게."""
    ty = area_type(a)
    return ty if ty != "기타" else f"{round(a)}㎡"


def apt_key(t):
    """단지 묶음 키 — 1·2·3단지를 합친 단지는 대표 단지번호 (거래 건수·전세 평균을 합쳐서 셈)."""
    s = t.get("s")
    return APT_ALIAS[s][0] if s and s in APT_ALIAS else (s or t["n"])


KEEP_DANJI = {"레이카운티"}   # 합친 단지지만 실거래 카드·리스트엔 몇 단지인지 붙임 (단지 페이지는 합친 그대로)


_DONG_PAREN = re.compile(r"\(([^)]*)\)")


def disp_name(n):
    """화면용 단지 이름 — 국토부 이름의 동 번호 괄호·블록 번호를 뺌.
    현대8차(성수현대:91~95동) → 현대8차, 한양8(81동한개동) → 한양8, 상림마을6단지푸르지오(606~614동)BL1-7 → 상림마을6단지푸르지오.
    레이카운티(2단지)·장미마을(동부)처럼 이름인 괄호는 그대로."""
    def drop(m):
        x = m.group(1)
        return "" if (re.search(r"\d", x) and "동" in x) or ":" in x or "~" in x else m.group(0)
    out = re.sub(r"\s*BL\d+(-\d+)?$", "", _DONG_PAREN.sub(drop, n)).strip()
    return out or n


try:   # 직접 정한 단지 이름 (tools/name_fix.json — 단지 페이지와 같은 이름 · 12.30)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools", "name_fix.json"), encoding="utf-8") as _f:
        CARD_FIX = {k: v for k, v in json.load(_f).items() if not k.startswith("_")}
except Exception:
    CARD_FIX = {}


_APT_TAIL = re.compile(r"\s*아파트(?=\s*(?:\([^)]*\))?$|\s*\d+\s*(?:단지|차)$)")


def drop_apt(n):
    """화면 이름 끝 '아파트' 떼기 (네이버 표기) — 북한산현대힐스테이트3차아파트 → 북한산현대힐스테이트3차, 주공아파트 5단지 → 주공 5단지. 남는 글자가 2자 미만이면 그대로 (12.30)"""
    out = re.sub(r"\s*\d+동?(?:\s*[~∼,·]\s*\d+동?)+(?<=동)$", "", n or "")   # 끝 동 번호 범위 (푸른마을아파트101동~111동 → 푸른마을)
    out = re.sub(r"\s{2,}", " ", _APT_TAIL.sub("", out)).strip()
    return out if len(re.sub(r"\([^)]*\)", "", out).strip()) >= 2 else n


def card_name(t):
    """실거래 카드·리스트에 쓸 단지 이름 — 합친 단지는 합친 이름 (KEEP_DANJI 는 'N단지' 를 붙여서)."""
    if t.get("s") in CARD_FIX:
        return CARD_FIX[t["s"]]
    if t.get("s") not in APT_ALIAS:
        return PAGE_NAME.get(t.get("s")) or drop_apt(disp_name(t["n"]))   # 단지 페이지 이름 그대로 (12.30)
    nm = APT_ALIAS[t["s"]][1]
    m = re.search(r"(\d+)단지", t["n"]) if nm in KEEP_DANJI else None
    return f"{nm} {m.group(1)}단지" if m else (PAGE_NAME.get(APT_ALIAS[t["s"]][0]) or drop_apt(nm))


def trade_card(t, cnt3, jeon1, cinfo, sale1=None):
    """실거래 카드·리스트용 압축 데이터."""
    key = apt_key(t)
    ty = area_type(t["a"])
    nm = card_name(t)   # 합친 단지는 합친 이름 (마포래미안푸르지오3단지 → 마포래미안푸르지오, 세대수도 합친 단지 기준)
    r = {"k": t["src"], "n": nm, "gu": t["d"].split()[-1] if t["src"] else t["d"], "u": t.get("u", ""), "ty": ty,
         "a": int(t["a"] * 100 + 1e-6) / 100, "py": pyeong(t["a"], t), "f": t["f"], "dt": t["dt"], "p": t["p"], "c3": cnt3.get(key, 0)}
    if len(t["d"].split()) > 1:
        r["si"] = t["d"].split()[0]   # 구가 있는 시 (창원시 성산구 → 창원시) — 카페 공유 '세부 지역' 거르기
    if t.get("m"):
        r["m"] = t["m"]
    if TYPE_LABEL:
        tl = TYPE_LABEL(t)
        if tl:
            r["tl"] = tl
    if t.get("s") and t["s"] in APT_ALIAS:   # 합친 단지: 링크는 대표 페이지
        r["h"] = f"apt/{APT_ALIAS[t['s']][0]}"
    elif t.get("s") and t["s"] in APT_PAGES:
        r["h"] = f"apt/{t['s']}"   # 단지 페이지 있음
    if t.get("up"):
        r["up"] = 1
    if t.get("prev"):
        r["b"] = t["prev"]
        if t.get("prev_dt") and len(t["prev_dt"]) >= 6:
            r["bd"] = t["prev_dt"][:6]   # 전고점 계약 연월 YYYYMM (카페 글 · 12.24)
    if MAX_FLOOR and t["src"] != "rent":
        mf = MAX_FLOOR(t)
        if mf:
            r["mf"] = mf   # 단지 최고층수 (카페 글 저층·중층·고층 · 12.24)
    if PAGE_EXTRA and t["src"] != "rent":
        x = PAGE_EXTRA(t)
        if x:
            if x.get("rk"):
                g = {"84타입": "84", "59타입": "59"}.get(ty) or ("74" if 70 <= int(t["a"]) <= 77 else "")
                if x["rk"].get(g):
                    r["rk"] = [g, x["rk"][g]]   # [타입, 이 타입 시도 매매가 순위]
            if x.get("sc"):
                r["sc"] = x["sc"]
            if x.get("st"):
                r["st"] = x["st"]
            if x.get("pp") and ty in ("84타입", "59타입"):
                r["pp"] = x["pp"]   # 59·84 평당가 비교 [더 비싼 타입, %]
    ck = comp_type(t["a"])
    if t["src"] != "rent" and jeon1.get((key, ck)):
        r["j"] = jeon1[(key, ck)]
    if t["src"] == "rent" and sale1 and sale1.get((key, ck)):
        r["sv"] = sale1[(key, ck)]   # 같은 단지·타입(기타는 같은 면적) 최근 1개월 매매 평균
    if cinfo:
        info = cinfo(t)
        hh, ad = info[0], info[1]
        if hh:
            r["hh"] = hh
        if ad:
            r["ad"] = ad[:6]
        if len(info) > 2 and info[2]:
            r.update(info[2])   # 분양권: 타입 공급세대(sup)·분양 이후 누적 거래(pc)
    return r


def build_trades(dbs, today, cinfo=None):
    sale = [dict(t, src="sale") for t in dbs["sale"]["trades"]]
    pre = [dict(t, src="pre") for t in dbs["pre"]["trades"]]
    rent = [dict(t, src="rent") for t in dbs["rent"]["trades"]]

    new_sale = todays(sale, today)
    new_pre = todays(pre, today)
    new_rent = todays(rent, today)

    # 매매 + 분양권 (신고가도 함께 비교)
    new_s = new_sale + new_pre
    highs_s = mark_highs(new_s, sale + pre, dbs["sale"].get("highs3", {}), seed=HIGH_DT)
    is_jeonse = lambda t: not t.get("m")
    highs_r = mark_highs(new_rent, rent, dbs["rent"].get("highs3", {}), eligible=is_jeonse)

    def srow(t):
        return {"name": card_name(t), "py": pyeong(t["a"], t), "floor": floor_label(t["f"]), "price": fmt_short(t["p"]), "p": t["p"],
                "type": area_type(t["a"]), "pre": t["src"] == "pre", "up": t["up"]}

    def rrow(t):
        mon = t.get("m") or 0
        return {"name": card_name(t), "py": pyeong(t["a"], t), "floor": floor_label(t["f"]), "type": area_type(t["a"]), "up": t["up"],
                "monthly": bool(mon), "conv": t["p"] + mon * 10000 // RENT_PER_EOK,
                "price": f"{fmt_short(t['p']) if t['p'] else '0'}/{mon:,}" if mon else fmt_short(t["p"])}

    srows = sorted((srow(t) for t in new_s), key=lambda r: -r["p"])
    rrows = sorted((rrow(t) for t in new_rent), key=lambda r: -r["conv"])

    # 실거래 카드용: 단지별 최근 3개월 매매 건수, 같은 단지·타입 최근 1개월 전세 평균
    d3 = (today - timedelta(days=92)).strftime("%Y%m%d")
    d1 = (today - timedelta(days=31)).strftime("%Y%m%d")
    cnt3 = Counter(apt_key(t) for t in sale + pre if t["dt"] > d3)
    jsum = defaultdict(list)
    for t in rent:
        if not t.get("m") and t["dt"] > d1:
            jsum[(apt_key(t), comp_type(t["a"]))].append(t["p"])
    jeon1 = {k: round(sum(v) / len(v)) for k, v in jsum.items()}
    ssum = defaultdict(list)
    for t in sale:
        if t["dt"] > d1:
            ssum[(apt_key(t), comp_type(t["a"]))].append(t["p"])
    sale1 = {k: round(sum(v) / len(v)) for k, v in ssum.items()}
    cards = [trade_card(t, cnt3, jeon1, cinfo, sale1) for t in sorted(new_s, key=lambda x: -x["p"])]
    cards += [trade_card(t, cnt3, jeon1, cinfo, sale1) for t in sorted(new_rent, key=lambda x: -(x["p"] + (x.get("m") or 0) * 10000 // RENT_PER_EOK))]

    def by_type(rows):
        return {k: [r for r in rows if r["type"] == k][:LIST_LEN] for k in TYPES}

    title = f"{today.strftime('%y.%m.%d')} 신규 실거래"

    type_cnt = Counter(r["type"] for r in srows)
    rent_type_cnt = Counter(r["type"] for r in rrows)
    sale_ctx = {
        "title": title, "cnt": len(srows),
        "pre_cnt": sum(1 for r in srows if r["pre"]), "high_cnt": sum(1 for r in srows if r["up"]),
        "type_cnt": type_cnt, "type_high": Counter(r["type"] for r in srows if r["up"]),
        "highs": [r for r in srows if r["up"]],   # 신고가 전체 (금액순)
        "all": srows,   # 신규 매매 전체 (금액순)
        "lists": by_type(srows), "top15": srows[:15],
    }
    rent_ctx = {
        "title": title, "cnt": len(rrows),
        "jeonse": sum(1 for r in rrows if not r["monthly"]), "wolse": sum(1 for r in rrows if r["monthly"]),
        "high_cnt": sum(1 for r in rrows if r["up"]), "type_cnt": rent_type_cnt,
        "type_high": Counter(r["type"] for r in rrows if r["up"]),
        "lists": by_type(rrows), "top5": rrows[:5],
        "jeonse_top5": [r for r in rrows if not r["monthly"]][:5],
        "jeonse_top10": [r for r in rrows if not r["monthly"]][:10],
        "jeonse_top15": [r for r in rrows if not r["monthly"]][:15],
        "highs": [r for r in rrows if r["up"]],   # 전세 신고가 전체 (보증금순)
        "all": rrows,   # 신규 전월세 전체 (환산 보증금순)
    }
    sale_ctx["cards"] = cards   # 매매·분양권·전월세 통합 (실거래 탭)
    return sale_ctx, rent_ctx, highs_s, highs_r


def match_complex(name_keys, district, names):
    return [n for n in names if any(k in normalize(n) for k in name_keys)]


TREND_LAG = 30   # 실거래 신고 기한 (계약 후 30일)


def trend_year(today, lag):
    """추세용 1년: lag 까지 365일 — 보관 창(WINDOW_MONTHS) 첫날보다 앞이면 거기서 자르고 1년치로 늘리는 배율. (시작일 YYYYMMDD, 배율)"""
    ld = lag.date() if isinstance(lag, datetime) else lag   # 시간대 있는/없는 datetime 모두
    st = max(ld - timedelta(days=365), datetime.strptime(month_list(today, WINDOW_MONTHS)[-1] + "01", "%Y%m%d").date() - timedelta(days=1))
    return st.strftime("%Y%m%d"), 365 / max(1, (ld - st).days)


def add_trend(it):
    """추세: 3개월 거래×4 를 1년 거래와 비교 (+30% 이상 강세, +10~30% 증가, ±10% 이내 보합, -10~-30% 감소, -30% 이하 약세 · 12.29 20→30).
    신고 기한(계약 후 30일) 때문에 최근 한 달은 덜 들어와 있어 3개월이 늘 적게 나옴 → 비교는 한 달 앞당긴 기간(t3·t1, 신고가 끝난 지난달까지)으로.
    t3·t1 이 없으면 화면 숫자(c3·c1) 그대로."""
    c3, c1 = it.pop("t3", it["c3"]), it.pop("t1", it["c1"])
    change = (c3 * 4 / c1 - 1) * 100 if c1 else 0
    it["change"] = round(change)
    it["trend"] = ("strong" if change >= 30 else "up" if change >= 10 else
                   "weak" if change <= -30 else "down" if change <= -10 else "")
    return it


def build_indicator(sale_trades, today, gu_hh=None, complexes=None, key="d", gu_names=None):
    complexes = INDICATOR_COMPLEXES if complexes is None else complexes
    gu_names = list(BUSAN_LAWD_CD) if gu_names is None else gu_names
    today_s = today.strftime("%Y%m%d")
    d_1y = (today - timedelta(days=365)).strftime("%Y%m%d")
    d_3m = months_ago(today, 3).strftime("%Y%m%d")
    lag = today - timedelta(days=TREND_LAG)   # 추세 스티커용: 신고가 끝난 기간 (add_trend)
    l_e, l_3m = lag.strftime("%Y%m%d"), months_ago(lag, 3).strftime("%Y%m%d")
    l_1y, l_f = trend_year(today, lag)
    by_district = defaultdict(list)
    for t in sale_trades:
        by_district[t.get(key) or t["d"]].append(t)

    groups, items = [], []
    for district, apts in complexes.items():
        gi = []
        for apt in apts:
            kws = [normalize(k) for k in apt.get("keywords", [apt["name"]])]
            pool = by_district.get(district, [])
            if apt.get("seq"):
                matched = [t for t in pool if t.get("s") == apt["seq"]]
            elif apt.get("exact"):
                matched = [t for t in pool if normalize(t["n"]) in kws]
            else:
                matched = [t for t in pool if any(k in normalize(t["n"]) for k in kws)]
            c1 = sum(1 for t in matched if d_1y < t["dt"] <= today_s)
            c3 = sum(1 for t in matched if d_3m < t["dt"] <= today_s)
            hh = apt.get("households") or 0
            it = {"name": apt["name"], "households": hh, "district": district, "avg84": apt.get("avg84"),
                  "rule": apt.get("rule", ""), "c1": c1, "r1": c1 / hh * 100 if hh else 0,
                  "c3": c3, "r3": c3 / hh * 100 if hh else 0, "nohh": not hh,
                  "t1": sum(1 for t in matched if l_1y < t["dt"] <= l_e) * l_f, "t3": sum(1 for t in matched if l_3m < t["dt"] <= l_e)}
            add_trend(it)
            gi.append(it)
            items.append(it)
        groups.append({"district": district, "items": gi})

    max_r1 = max([i["r1"] for i in items] + [0.01])
    max_r3 = max([i["r3"] for i in items] + [0.01])
    for i in items:
        i["w1"] = round(i["r1"] / max_r1 * 100, 1)
        i["w3"] = round(i["r3"] / max_r3 * 100, 1)
    rated = [i for i in items if (i["households"] or 0) >= 300]   # 300세대 이상만 회전율 순위에 넣음
    hh = sum(i["households"] for i in rated)
    c1 = sum(i["c1"] for i in rated)
    c3 = sum(i["c3"] for i in rated)
    by_r3 = sorted(rated, key=lambda i: -i["r3"])
    # 구별 거래량 (해당 구 전체 아파트 매매, 1년 / 3개월)
    gus = []
    for district in gu_names:
        ts = by_district.get(district, [])
        g1 = sum(1 for t in ts if d_1y < t["dt"] <= today_s)
        g3 = sum(1 for t in ts if d_3m < t["dt"] <= today_s)
        ghh = (gu_hh or {}).get(district)
        gus.append({"name": district, "c1": g1, "c3": g3, "hh": ghh,
                    "t1": sum(1 for t in ts if l_1y < t["dt"] <= l_e) * l_f, "t3": sum(1 for t in ts if l_3m < t["dt"] <= l_e),
                    "r1": g1 / ghh * 100 if ghh else 0, "r3": g3 / ghh * 100 if ghh else 0, "nohh": not ghh})
    # 세대수를 아는 구·군이 대부분(80% 이상)일 때 회전율로 표시, 모르는 곳은 '-' 로 맨 아래
    gu_rate = bool(gus) and sum(1 for g in gus if g["hh"]) >= 0.8 * len(gus)
    k1, k3 = ("r1", "r3") if gu_rate else ("c1", "c3")
    gus.sort(key=lambda g: (g["nohh"] and gu_rate, -g[k3]))
    m1 = max([g[k1] for g in gus] + [0.0001])
    m3 = max([g[k3] for g in gus] + [0.0001])
    for g in gus:
        g["w1"], g["w3"] = round(g[k1] / m1 * 100, 1), round(g[k3] / m3 * 100, 1)
    # 부산 전체 (구별 합계)
    t1, t3 = sum(g["c1"] for g in gus), sum(g["c3"] for g in gus)
    thh = sum(g["hh"] or 0 for g in gus) if gu_rate else None
    if gu_rate:   # 합계 회전율은 세대수를 아는 구·군끼리
        t1, t3 = sum(g["c1"] for g in gus if g["hh"]), sum(g["c3"] for g in gus if g["hh"])
    gq = [g for g in gus if g["hh"]] if gu_rate else gus
    gu_total = {"c1": t1, "c3": t3, "hh": thh, "t1": sum(g["t1"] for g in gq), "t3": sum(g["t3"] for g in gq),
                "r1": t1 / thh * 100 if thh else None, "r3": t3 / thh * 100 if thh else None}
    add_trend(gu_total)
    for g in gus:
        add_trend(g)
    gu_total["w1"] = min(100, round(gu_total[k1] / m1 * 100, 1))
    gu_total["w3"] = min(100, round(gu_total[k3] / m3 * 100, 1))
    # 요약 지표단지 Top5 눈금(지표단지 최고 회전율 기준)에 맞춘 막대 길이
    gu_total["iw1"] = min(100, round((gu_total["r1"] or 0) / max_r1 * 100, 1))
    gu_total["iw3"] = min(100, round((gu_total["r3"] or 0) / max_r3 * 100, 1))
    return {
        "groups": groups, "count": len(items), "households": hh,
        "c1": c1, "r1": c1 / hh * 100 if hh else 0, "c3": c3, "r3": c3 / hh * 100 if hh else 0,
        "top5_1y": sorted(rated, key=lambda i: -i["r1"])[:5], "top5_3m": by_r3[:5], "by_r3": by_r3 + sorted((i for i in items if (i["households"] or 0) < 300), key=lambda i: -i["c3"]), "gus": gus, "gu_rate": gu_rate, "gu_total": gu_total,
        "period_1y": f"{ymd_label(d_1y)}~", "period_3m": f"{ymd_label(d_3m)}~",
    }


# ==========================================
# 6. HTML 생성
# ==========================================
def render(context, out_path):
    import theme
    theme.build()
    env = Environment(loader=FileSystemLoader("templates"), autoescape=True)
    env.globals["AV"] = asset_ver()   # js·css 내용이 바뀌면 주소도 바뀜 (같은 날 다시 배포해도 브라우저가 새 파일을 받음)
    theme.install(env, env.globals["AV"])
    html = env.get_template("report_template.html").render(context)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html)
    print(f"✅ {out_path} 생성 완료")


def build_context(dbs, today, gu_hh=None):
    sale_ctx, rent_ctx, highs_s, highs_r = build_trades(dbs, today)
    indicator = build_indicator(dbs["sale"]["trades"], today, gu_hh)
    return {
        "date_label": today.strftime("%y.%m.%d"), "date_full": today.strftime("%Y%m%d"),
        "sale": sale_ctx, "rent": rent_ctx, "indicator": indicator, "notices": [],
    }, highs_s, highs_r


# ==========================================
# 7. 예시 데이터 (--demo)
# ==========================================
def demo_dbs(today):
    rnd = random.Random(7)
    today_s = today.strftime("%Y%m%d")
    names = [(d, a["name"], a["households"]) for d, apts in INDICATOR_COMPLEXES.items() for a in apts]
    extra = [("해운대구", "엘시티더샵"), ("해운대구", "마린시티자이"), ("해운대구", "해운대아이파크"),
             ("남구", "더블유"), ("부산진구", "래미안어반파크"), ("동래구", "명륜자이")]
    dbs = {k: {"version": 2, "trades": [], "fetched": []} for k in SOURCES}

    def add(src, d, n, a, f, p, dt, seen="", m=0):
        t = {"id": f"{src}{len(dbs[src]['trades'])}", "d": d, "u": "", "n": n, "s": "", "a": a, "f": str(f),
             "p": p, "dt": dt, "seen": seen, "dong": ""}
        if src == "rent":
            t["m"] = m
        dbs[src]["trades"].append(t)

    areas = [84.95, 84.97, 59.98, 59.9, 101.9, 124.4, 144.6]
    for d, n, hh in names:
        for _ in range(int(hh * rnd.uniform(0.03, 0.07))):
            days = int(rnd.random() ** rnd.uniform(0.7, 1.3) * 360) + 2
            add("sale", d, n, rnd.choice(areas[:4]), rnd.randint(2, 35), rnd.randint(30000, 110000),
                (today - timedelta(days=days)).strftime("%Y%m%d"))
    pool = [(d, n) for d, n, _ in names] + extra
    for i in range(104):
        d, n = rnd.choice(pool)
        a = rnd.choice(areas)
        base = int((a * 1100) * rnd.uniform(0.6, 2.6))
        add("sale", d, n, a, rnd.randint(2, 60), base, (today - timedelta(days=200)).strftime("%Y%m%d"))
        add("sale", d, n, a, rnd.randint(2, 60), int(base * rnd.uniform(0.85, 1.08)),
            (today - timedelta(days=rnd.randint(3, 30))).strftime("%Y%m%d"), seen=today_s)
    for i in range(6):
        add("pre", "강서구", "에코델타시티푸르지오", rnd.choice(areas[:4]), rnd.randint(3, 30),
            rnd.randint(52000, 152000), (today - timedelta(days=rnd.randint(3, 20))).strftime("%Y%m%d"), seen=today_s)
    for i in range(239):
        d, n = rnd.choice(pool)
        a = rnd.choice(areas)
        if i % 3 == 0:
            dep, mon = rnd.choice([1000, 3000, 5000, 10000, 20000, 30000]), rnd.randint(40, 650)
        else:
            dep, mon = int(a * 650 * rnd.uniform(0.6, 1.8)), 0
        if not mon:
            add("rent", d, n, a, rnd.randint(2, 40), int(dep * 0.95), (today - timedelta(days=200)).strftime("%Y%m%d"))
        add("rent", d, n, a, rnd.randint(2, 40), dep, (today - timedelta(days=rnd.randint(3, 30))).strftime("%Y%m%d"),
            seen=today_s, m=mon)
    return dbs


# ==========================================
# 8. 메인
# ==========================================
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rebuild", action="store_true", help="국토부 DB 전체 재수집")
    ap.add_argument("--demo", action="store_true", help="예시 데이터로 렌더링")
    ap.add_argument("--out", default=None, help="출력 HTML 경로")
    args = ap.parse_args()
    now = datetime.now(KST)

    if args.demo:
        ctx, _, _ = build_context(demo_dbs(now), now)
        ctx["notices"].append("예시 데이터로 생성된 미리보기입니다.")
        render(ctx, args.out or "demo.html")
        return

    dbs = {k: load_db(k) for k in SOURCES}
    errors = {}
    if MOLIT_API_KEY:
        for src in SOURCES:
            if args.rebuild:
                dbs[src] = {"version": 2, "trades": [], "fetched": []}
            print(f"🔍 {SOURCES[src][2]} 수집...")
            errors[src] = update_db(src, dbs[src], now, rebuild=args.rebuild)
            print(f"✅ {SOURCES[src][2]} DB {len(dbs[src]['trades']):,}건 (실패 {len(errors[src])}건)")
    else:
        print("⚠️ MOLIT_API_KEY 가 없어 기존 DB 로만 리포트를 만듭니다.")

    import households
    gu_hh = households.ensure(BUSAN_LAWD_CD, now)
    ctx, highs_s, highs_r = build_context(dbs, now, gu_hh)
    for src, errs in errors.items():
        if errs and not dbs[src]["trades"]:
            ctx["notices"].append(f"{SOURCES[src][2]} 실거래를 받지 못했습니다: {errs[0][:80]}")
        elif errs:
            ctx["notices"].append(f"{SOURCES[src][2]} 일부 수집 실패 {len(errs)}건 — 이전 데이터로 대체")
    if MOLIT_API_KEY:
        dbs["sale"]["highs3"] = highs_s
        dbs["rent"]["highs3"] = highs_r
        for src in SOURCES:
            save_db(src, dbs[src])
    render(ctx, args.out or "index.html")


if __name__ == "__main__":
    main()
