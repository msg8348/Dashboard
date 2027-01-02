"""단지 페이지 (/{시도}/apt/{단지번호}.html) 생성.

- 매매: 과거 실거래(history 브랜치, 2006년~) + 최근 13개월(store/sale)
- 전월세: 과거 전월세(history 브랜치, 2011년~) + 최근 13개월(store/rent)
- 단지 기본정보: K-apt (지번 → 같은 법정동 단지명 순으로 찾음)
단지번호 = 국토부 단지 일련번호(aptSeq, 예: 26350-123). 데이터는 페이지에 넣고, 그리기는 static/apt.js 가 한다.
"""
import gzip
import json
import os
import re
from collections import Counter, defaultdict

import bldg
import kapt
import poi
import schoolzone

APT_DIR = "apt"


def _jn(s):
    """지번 표기 맞춤: '1068-' → '1068', '12-0' → '12'."""
    s = (s or "").strip().rstrip("-")
    return re.sub(r"-0+$", "", s)


def kapt_index(sido):
    """K-apt 단지: (법정동, 지번) 색인과 법정동별 목록."""
    by_lot, by_dong, extra = defaultdict(list), defaultdict(list), []
    for r in kapt.load():
        if r["sido"] != sido:
            continue
        lots = [_jn(m.group(1)) for part in (r["jibun_addr"] or "").split(",")
                for m in [re.search(r" (산?\d[\d-]*)", part)] if m]
        if lots:
            by_lot[(r["dongri"], lots[0])].append(r)
        for lt in lots[1:]:   # 여러 지번에 걸친 단지 (1550-1, 1551-16, 1550 …): 다른 단지의 첫 지번이 아니면 나머지 지번으로도
            extra.append(((r["dongri"], lt), r))
        for mn in {lt.split("-")[0] for lt in lots}:
            by_lot[(r["dongri"], "main:" + mn)].append(r)
        by_dong[r["dongri"]].append(r)
    for (dg, lt), r in extra:
        if (dg, lt) not in by_lot and not any(x is r for x in by_lot[(dg, "x:" + lt)]):
            by_lot[(dg, "x:" + lt)].append(r)
    return by_lot, by_dong


def _year_ok(r, by, tol):
    """K-apt 사용승인연도와 국토부 건축년도 차이가 tol 년 이내 (어느 한쪽을 모르면 통과)."""
    ay = (r.get("approval_date") or "")[:4]
    return not (str(by or "").isdigit() and ay.isdigit()) or abs(int(ay) - int(by)) <= tol


def find_kapt(idx, u, j, name, ckey, by=None):
    by_lot, by_dong = idx
    dong = (u or "").split()[-1] if u else ""
    k = ckey(name)
    mk = _nk(name)
    sim = lambda r: not k or any(mk[i:i + 3] in _nk(r["name"]) for i in range(max(1, len(mk) - 2)))   # 이름이 세 글자 이상 겹침
    # 지번이 같아도 준공연도가 1년 넘게 다르고 이름이 안 겹치면 다른 단지 (재건축: 시영1 ↔ 헬리오시티, 진주 ↔ 잠실래미안아이파크).
    # 10년 안쪽이고 이름이 두 글자 이상 겹치면 같은 단지 (한양6 1980 ↔ 압구정한양 1978, 새서울 1983 ↔ 관산새서울 1988)
    sim2 = lambda r: any(mk[i:i + 2] in _nk(r["name"]) for i in range(max(1, len(mk) - 1)))
    same_nm = lambda r: ckey(r["name"]) == k or (min(len(_core(name)), len(_core(r["name"]))) >= 3 and (_core(name) in _core(r["name"]) or _core(r["name"]) in _core(name)))
    # 이름이 같으면 연도와 상관없이 (더샵둔촌포레: 국토부 건축년도가 옛 단지 1984 로 남은 경우)
    rows = [r for r in by_lot.get((dong, _jn(j)), []) if _year_ok(r, by, 1) or (_year_ok(r, by, 9) and sim2(r)) or same_nm(r)]
    if rows:
        return rows
    xrows = [r for r in by_lot.get((dong, "x:" + _jn(j)), []) if sim(r)] if j else []   # 여러 지번 단지의 나머지 지번
    if xrows:
        return xrows
    def near(r):   # 지번이 정확히 같지 않을 때는 준공연도가 2년 안쪽인 단지만 (건축년도를 아는 경우)
        ay = (r.get("approval_date") or "")[:4]
        return not (str(by or "").isdigit() and ay.isdigit()) or abs(int(ay) - int(by)) <= 2
    mrows = [r for r in by_lot.get((dong, "main:" + _jn(j).split("-")[0]), []) if near(r)] if j else []   # 본번이 같은 단지 (1550 ↔ 1550-1)
    mrows = [r for r in mrows if sim(r)]   # 본번만 같은 단지는 이름도 조금은 같아야
    if mrows and (len(mrows) == 1 or not k):
        return mrows
    if not k:
        return []
    cand = mrows or by_dong.get(dong, [])
    num = re.search(r"(\d+)\s*단지", name or "")
    nnum = lambda r: (re.search(r"(\d+)\s*단지", r["name"] or "") or [None, None])[1]
    same = [r for r in cand if ckey(r["name"]) == k]
    if num:   # ckey 는 'N단지'를 떼므로 번호가 다른 단지는 빼기 (하안주공13단지 ↔ 하안주공1~11단지)
        same = [r for r in same if nnum(r) in (None, num.group(1))]
    # 이름이 포함 관계 — K-apt 이름 쪽이 두 글자뿐이면 앞머리가 같을 때만 (LH서울잠실행복주택 ↔ 잠실5단지 의 '잠실' 은 빼고, 절영아파트(215동-217동) ↔ 절영 은 그대로)
    part = [r for r in cand if (k in ckey(r["name"]) or ((len(ckey(r["name"])) >= 3 or (k.startswith(ckey(r["name"])) and not nnum(r))) and ckey(r["name"]) in k)) and near(r)]
    # 이름 일부만 같으면: 단지 번호가 같은 곳 → 분양 단지 → 짧은 이름 순 (영구임대·다른 단지 오연결 방지)
    part.sort(key=lambda r: (bool(num) and nnum(r) != num.group(1), r.get("sale_type") == "임대", len(r["name"])))
    if num and part and nnum(part[0]) not in (None, num.group(1)):
        part = []   # 'N단지' 인데 다른 번호 단지만 있으면 연결 안 함
    return same or part[:1]


def kname(rows, n):
    """국토부 이름이 숫자로 끝나고 K-apt 이름이 거기에 '차'·'단지'만 붙은 것이면 K-apt 이름 (타워팰리스1 → 타워팰리스1차).
    K-apt 가 여러 차수를 한 줄로 적은 경우도 (대우마리나2 · K-apt 대우마리나1,2차 → 대우마리나2차, 네이버 표기)."""
    if len(rows) != 1 or not re.search(r"\d$", n or ""):
        return n
    kn = re.sub(r"\s*아파트$", "", rows[0]["name"] or "").replace(" ", "")
    if re.fullmatch(re.escape(n.replace(" ", "")) + r"(차|단지)", kn):
        return kn
    m = re.fullmatch(r"(.+?)(\d+)", n.replace(" ", ""))
    km = re.fullmatch(r"([가-힣]{0,5}?)" + re.escape(m.group(1)) + r"(\d+(?:[,·]\d+)+)(차|단지)", kn)
    if not km or m.group(2) not in re.findall(r"\d+", km.group(2)):
        return n
    # 흔한 이름이면 K-apt 앞의 지명도 (대림1 · 신도림대림1,2차 → 신도림대림1차), 고유 이름은 번호 표기만 (대원칸타빌3 → 대원칸타빌3단지)
    return (km.group(1) if _gbase(n) in GENERIC_NAMES else "") + n.replace(" ", "") + km.group(3)


try:   # 단지 화면 이름 직접 지정 (단지번호 → 이름)
    with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools", "name_fix.json"), encoding="utf-8") as _f:
        NAME_FIX = {k: v for k, v in json.load(_f).items() if not k.startswith("_")}
except (OSError, ValueError):
    NAME_FIX = {}
BRAND_PRETTY = (("에스케이", "SK"), ("지에스", "GS"), ("엘지", "LG"), ("엘에이치", "LH"), ("케이씨씨", "KCC"), ("이편한", "e편한"))
_ALIAS = (("에스케이", "sk"), ("이편한", "e편한"), ("아이파크", "ipark"), ("지에스", "gs"), ("엘에이치", "lh"), ("케이씨씨", "kcc"), ("엘지", "lg"),
          ("더샵", "thesharp"), ("자이", "xi"), ("힐스테이트", "hillstate"), ("푸르지오", "prugio"), ("래미안", "raemian"), ("롯데캐슬", "lottecastle"),
          ("뷰", "view"), ("파크", "park"), ("시티", "city"), ("타워", "tower"), ("캐슬", "castle"))


def _nk(s):
    """이름 비교용: 공백·기호·'아파트' 없애고 영문·한글 브랜드 표기 통일 (SK VIEW = 에스케이뷰)."""
    t = re.sub(r"[\s()\-·.,_]", "", (s or "").lower())
    t = re.sub(r"아파트$", "", t)
    for ko, en in _ALIAS:
        t = t.replace(ko, en)
    return t


def stem_name(rows, n, dong):
    """국토부 이름이 브랜드만 있고 K-apt 이름이 '동 이름 + 그 브랜드'면 동 이름을 붙임 (에스케이뷰 → 하단SK뷰)."""
    d = ((dong or "").split() or [""])[-1]
    st = re.sub(r"(\d*동|\d*가|읍|면|리)$", "", d)
    if len(rows) != 1 or not st or n.startswith(st):
        return n
    return st + n if _nk(rows[0]["name"]) == _nk(st + n) else n


def pretty_name(n):
    for ko, en in BRAND_PRETTY:
        n = n.replace(ko, en)
    return n


_DONG_BRAND = re.compile(r"(원|부센트레빌|일(스위트|하이빌)|문굿모닝힐|양파라곤|신|화|성|아(?!이|트))")   # 동원·동부센트레빌·동일스위트·동문·동양·동신·동화·동성·동아


def _drop_dong(n):
    """동 번호 괄호·블록 번호 빼기 (Dashboard.disp_name 과 같은 규칙) — 현대8차(성수현대:91~95동) → 현대8차, ○○(606~614동)BL1-7 → ○○.
    레이카운티(2단지)·장미마을(동부)처럼 이름인 괄호는 그대로."""
    def drop(m):
        x = m.group(1)
        return "" if (re.search(r"\d", x) and "동" in x) or ":" in x or "~" in x else m.group(0)
    out = re.sub(r"\s*BL\d+(-\d+)?$", "", re.sub(r"\(([^)]*)\)", drop, n or "")).strip()
    return out or n


def disp_name(n, dong):
    """화면 이름 다듬기: 끝 '(1049)' 같은 지번 괄호, 앞에 붙은 동 이름 (구서동롯데캐슬골드2단지(1049) → 롯데캐슬골드2단지)."""
    m = re.sub(r"\s*\((산?\d+(-\d+)?)\)$", "", n or "") or n
    m = _drop_dong(m)   # 현대14차(203,204,205,206동) → 현대14차
    d =(dong or "").split()[-1] if dong else ""
    if d and m.startswith(d) and len(m) - len(d) >= 4 and not (d.endswith("동") and _DONG_BRAND.match(m[len(d):])):
        m = m[len(d):].lstrip()   # 단, 남천동원로얄듀크 = 남천 + 동원로얄듀크 처럼 '동○' 브랜드면 그대로
    return m


_APT_TAIL = re.compile(r"\s*아파트(?=\s*(?:\([^)]*\))?$|\s*\d+\s*(?:단지|차)$)")


def drop_apt(n):
    """화면 이름 끝 '아파트' 떼기 (네이버 표기 · Dashboard.drop_apt 와 같은 규칙 · 12.30)"""
    out = re.sub(r"\s*\d+동?(?:\s*[~∼,·]\s*\d+동?)+(?<=동)$", "", n or "")   # 끝 동 번호 범위 (푸른마을아파트101동~111동 → 푸른마을)
    out = re.sub(r"\s{2,}", " ", _APT_TAIL.sub("", out)).strip()
    return out if len(re.sub(r"\([^)]*\)", "", out).strip()) >= 2 else n


_PAREN = re.compile(r"\([^)]*\)")
MULTI_KAPT = re.compile(r"(\d+(?:\s*[,·]\s*\d+)+)\s*(차|단지)")   # K-apt 이름 '대우마리나1,2차' (여러 차수 한 줄)


def _core(s):
    """이름 비교용 알맹이: 괄호·'아파트' 빼고 _nk."""
    return _nk(_PAREN.sub("", s or "")).replace("아파트", "")


def _nums(s):
    return sorted(re.findall(r"\d+", _PAREN.sub("", s or "")))


def _stem(u):
    """법정동 이름에서 '동·가·읍·면'을 뗀 지명 (잠실동 → 잠실). '리'·한 글자면 '' (원리 → 원 같은 오류 방지)."""
    d = ((u or "").split() or [""])[-1]
    if not d or d.endswith("리"):
        return ""
    st = re.sub(r"(\d*동|\d*가|읍|면)$", "", re.sub(r"\d*가$", "", d))   # 당산동2가 → 당산
    return st if len(st) >= 2 else ""


# 흔한 단지 이름: 이름만으론 어느 단지인지 모르는 것 (국토부 단지명에서 번호·차·단지를 뗀 2~4글자가 전국 10개 넘는 시군구에 있는 것 + 진로·라이프 등).
# 이런 이름만 K-apt 이름·동 이름으로 바꾼다 (주공3 → 하안주공3단지, 미성 → 월계미성). 파크리오·트리지움 같은 고유 이름은 그대로 (K-apt 이름은 검색 별칭)
GENERIC_NAMES = frozenset((
    "현대", "주공", "삼성", "우성", "장미", "대림", "삼익", "한신", "동아", "성원", "부영", "대우", "한양", "신동아", "금호", "한성", "한일", "벽산", "극동", "쌍용", "무궁화", "대동", "경남", "삼호",
    "동원", "휴먼시아", "청구", "수정", "청솔", "중앙", "제일", "시영", "동남", "대원", "무지개", "로얄", "두산", "동신", "금강", "삼우", "롯데", "동산", "동부", "풍림", "목화", "건영", "효성",
    "은하", "삼환", "동양", "동성", "대진", "개나리", "한솔", "진흥", "산호", "럭키", "대성", "광명", "초원", "궁전", "한국", "태영", "신우", "삼보", "두산위브", "동일", "대명", "금성", "해오름",
    "태양", "상아", "삼일", "금호타운", "코오롱", "우림필유", "신성", "성지", "동진", "청우", "우정", "영남", "성우", "삼진", "백조", "미주", "미성", "목련", "푸른마을", "진주", "일신", "월드", "우방",
    "선경", "삼부", "보성", "그린빌", "그린", "한라", "평화", "코아루", "영진", "엘리시아", "신원", "세종", "세원", "동보", "동문", "낙원", "진성", "이화", "양지", "신한", "새한", "문화", "노블레스",
    "한울", "태산", "청호", "청송", "진달래", "우진", "신일", "소라", "서광", "부강", "보람", "미도", "라인", "덕산", "대영", "대신", "고려", "화성", "현대그린", "한진", "하나", "제일맨션", "정원",
    "정우", "임광", "유성", "우신", "우림", "우남", "아주", "아남", "송림", "상록", "동서", "동방", "동명", "대한", "건우", "거성", "강변", "한주", "한아름", "크로바", "영화", "영동", "신안", "신라",
    "세진", "성림", "선우", "서원", "삼창", "명성", "리치빌", "로얄맨션", "대호", "대아", "늘푸른", "경일", "강남", "현진", "한빛", "진우", "전원", "일성", "유원", "우영", "신흥", "신영", "세경",
    "삼원", "삼영", "미림", "명지", "동백", "대광", "금광", "진로", "라이프", "주택공사", "엘에이치", "lh",
))


# 브랜드만 있는 이름 (_nk 표기): K-apt 이름이 '지명 + 브랜드'면 지명을 붙임 (best_name F, 12.27)
BRAND_ONLY = frozenset(_nk(x) for x in (
    "SK뷰", "에스케이뷰", "래미안", "삼성래미안", "자이", "GS자이", "푸르지오", "대우푸르지오", "e편한세상", "이편한세상", "힐스테이트", "현대힐스테이트",
    "롯데캐슬", "아이파크", "현대아이파크", "더샵", "센트레빌", "동부센트레빌", "하늘채", "코오롱하늘채", "꿈에그린", "한화꿈에그린", "위브", "데시앙",
    "수자인", "한양수자인", "베르디움", "호반베르디움", "우미린", "어울림", "금호어울림", "스타힐스", "서희스타힐스", "해링턴플레이스", "예가", "쌍용예가",
    "스윗닷홈", "메르디앙", "아이원", "풍림아이원", "낙천대", "롯데낙천대", "블루밍", "벽산블루밍", "파밀리에", "신동아파밀리에", "아너스빌", "경남아너스빌",
    "리첸시아", "휴먼빌", "엘크루", "유보라", "반도유보라", "아이유쉘", "우방아이유쉘", "하이빌", "동일하이빌", "노블랜드", "대방노블랜드", "더샵",
))


def _gbase(n):
    """흔한 이름 확인용 알맹이: 앞 숫자, 끝 'N·N차·N단지·고층·저층' 떼기 (신동아아파트1 → 신동아, 주공아파트 5단지 → 주공)."""
    return re.sub(r"(제?\d+(단지|차)?|고층|저층)+$", "", re.sub(r"^\d+", "", _core(n)))


def _sfx(s):
    """번호 표기 통일: 7단지·7차 → 7 (상계주공7 ≈ 상계주공7단지)."""
    return re.sub(r"(\d+)(단지|차)", r"\1", s)


def old_name(rows, n, u):
    """예전 규칙 이름. 동 이름 붙이기(stem_name)는 흔한 이름일 때만 — 뉴비치·리센츠 같은 고유 이름은 국토부 이름 그대로 (네이버 표기와 같게, 남천뉴비치 ↛)."""
    k = kname(rows, n)
    return pretty_name(stem_name(rows, k, u) if _gbase(n) in GENERIC_NAMES else k)


_EN_BRAND = re.compile(r"sk|view|gs|lh|kcc|ipark|i-park|xi|park|city|tower|castle|class|hills?|the|vill|ville|apt", re.I)


def _latin(s):
    """브랜드 약자(SK·VIEW·GS …)를 빼고도 영문이 4글자 넘게 이어지는지 (LuxeOcean)."""
    return bool(re.search(r"[A-Za-z]{4,}", _EN_BRAND.sub(" ", _PAREN.sub("", s or ""))))


def best_name(rows, n, u, by):
    """화면 이름: (이름, K-apt 이름으로 바꿨는지).
    K-apt 행 1개 · 사용승인연도 ±1년 · 이름 속 숫자(단지 번호) 같음 · K-apt 이름에 임대/쉼표/(분양) 없음 일 때만, 그리고
      C) 끝 '아파트'만 다르면 떼기 (서초삼풍아파트 → 서초삼풍)
      N) 번호 표기만 다르면 K-apt 이름 (상계주공7(고층) → 상계주공7단지)
      흔한 이름(GENERIC_NAMES)일 때만
      A) K-apt 이름이 우리 이름을 품으면 K-apt 이름 (주공3 → 하안주공3단지, 신동아아파트1 → 방학신동아1단지)
      B) K-apt 이름이 동 이름으로 시작하면 동 이름 + 우리 이름 (주공아파트 5단지 → 잠실주공5단지, 미성 → 월계미성)
    고유 이름(파크리오·트리지움 …)은 그대로 두고 K-apt 이름은 검색 별칭으로만. 그 밖엔 예전 규칙 (타워팰리스1 → 타워팰리스1차)."""
    old = old_name(rows, n, u)
    m = re.fullmatch(r"(.+?주공)\s*(\d+)\s*(\((고층|저층)\))?", (n or "").strip())
    if m and m.group(1).replace(" ", "") != "주공":   # 상계주공7(고층)·상계주공1(고층·저층 합친 단지) → 상계주공7단지 · 상계주공1단지
        return pretty_name(m.group(1).replace(" ", "") + m.group(2) + "단지"), True
    if len(rows) != 1 or not str(by or "").isdigit():
        return old, False
    r = rows[0]
    kn = (r.get("name") or "").strip()
    if not (r.get("approval_date") or "")[:4].isdigit() or not _year_ok(r, by, 1) or re.search(r"임대|,|\(분양\)", kn):
        return old, False
    d, k = _core(n), _core(kn)
    if not d or not k or _nums(n) != _nums(kn):
        return old, False
    if _latin(n) and not _latin(kn) and all(h in kn.replace(" ", "") for h in re.findall(r"[가-힣]+", _PAREN.sub("", n))):
        # E) 국토부 영문 이름 · K-apt 한글 이름 (송도LuxeOceanSKVIEW → 송도럭스오션SK뷰, 네이버 표기)
        new = re.sub(r"\s*아파트$", "", kn).replace(" ", "")
        return (pretty_name(new), True) if new else (old, False)
    if d == k:   # C
        return (pretty_name(re.sub(r"\s*아파트$", "", old)), True) if re.search(r"\S\s*아파트$", old) and "(" not in old else (old, False)
    if d in BRAND_ONLY and k.endswith(d) and re.fullmatch(r"[가-힣]{2,4}", k[:-len(d)]) and not _nums(n):
        # F) 국토부 이름이 브랜드뿐이고 K-apt 이름이 '지명 + 그 브랜드' (SK뷰 · K-apt 충정로 skview → 충정로SK뷰, 네이버 표기) (12.27)
        b = pretty_name(re.sub(r"\s*아파트$", "", _PAREN.sub("", n)).replace(" ", ""))
        b = re.sub(r"(?i)sk-?view", "SK뷰", re.sub(r"(?i)i-?park", "아이파크", re.sub(r"[eE이]-?편한세상", "e편한세상", b)))   # 네이버 표기 (SK-VIEW → SK뷰)
        return k[:-len(d)] + b, True
    if _sfx(d) != _sfx(k) and _gbase(n) not in GENERIC_NAMES:
        return old, False   # 고유 이름: 그대로
    if d in k or _sfx(d) == _sfx(k):   # A (N: 번호 표기만 다른 경우 포함)
        # 괄호 속 브랜드가 K-apt 이름에 없으면 다른 단지일 수 있어 그대로 (장미마을(동부) ↛ 야탑장미마을코오롱)
        for p in re.findall(r"\(([^)]*)\)", n):
            pk = _nk(re.sub(r"\d+(단지|차)?|아파트|고층|저층|[,.]", "", p))
            if len(pk) >= 2 and not any(pk[i:i + 2] in _nk(kn) for i in range(len(pk) - 1)):
                return old, False
        if _sfx(d) == _sfx(k) and d not in k and not re.search(r"\d+(단지|차)", kn):
            return old, False   # K-apt 쪽이 번호만 (벽산첼시빌2차 ↛ 벽산첼시빌2)
        if _sfx(d) == _sfx(k) and re.search(r"\d+(단지|차)", d) and re.sub(r"\d+(단지|차)", "", d) == re.sub(r"\d+(단지|차)", "", k):
            return old, False   # '단지'↔'차' 표기만 다르면 국토부 이름 그대로 (샘머리2차 ↛ 샘머리2단지) — K-apt 이름은 검색 별칭
        new = re.sub(r"관리사무소|입주자대표회의|관리주체", "", kn.replace(" ", "")).replace("아파트", "") or kn.replace(" ", "")
    else:        # B
        st = _stem(u)
        # 동 이름이 이미 이름 안에 있으면 안 붙임 (여수웅천부영2차 ↛ 웅천여수웅천부영2차)
        if not st or not kn.replace(" ", "").startswith(st) or st in n or re.search(r"상가|유치원|오피스텔|\d+~\d+|,", n):
            return old, False
        new = st + _PAREN.sub("", n).replace(" ", "").replace("아파트", "")
        m = re.search(r"(\d+)$", new)
        kk = kn.replace(" ", "")
        if m and (re.search(r"주공\d+$", new) or f"{m.group(1)}단지" in kk):
            new += "단지"     # 주공12 → 하안주공12단지, 도량주공3 → 도량주공3단지
        elif m and f"{m.group(1)}차" in kk:
            new += "차"
        if len(new) > 13:
            return old, False   # 너무 길면 그대로 (금촌쇠재마을5단지뜨란채주공) — 검색 별칭으로만
    if _core(new) == d:
        return old, False   # 바꿔도 같은 이름 (래미안 크리시엘 아파트 관리사무소 → 래미안크리시엘)
    return pretty_name(new), True


_S_ALIAS = (("에스케이", "sk"), ("이편한", "e편한"), ("아이파크", "ipark"), ("지에스", "gs"), ("엘에이치", "lh"), ("케이씨씨", "kcc"),
            ("더샵", "thesharp"), ("자이", "xi"), ("힐스테이트", "hillstate"), ("힐스", "hills"), ("푸르지오", "prugio"), ("래미안", "raemian"),
            ("롯데캐슬", "lottecastle"), ("뷰", "view"), ("파크", "park"), ("시티", "city"), ("타워", "tower"),
            ("캐슬", "castle"), ("센트럴", "central"), ("팰리스", "palace"), ("하이츠", "heights"), ("리버", "river"), ("포레스트", "forest"), ("스퀘어", "square"), ("스카이", "sky"))


def snorm(s):
    """static/search.js 의 norm 과 같게 (검색 별칭 중복 확인용)."""
    t = re.sub(r"[\s()\-·.,_]", "", s or "").lower()
    for ko, en in _S_ALIAS:
        t = t.replace(en, ko)
    return t


def search_alias(dn, n, u, krows, merged=False):
    """검색 별칭: 국토부 이름 · K-apt 이름 중 화면 이름으로 이미 찾아지는 건 뺀다. '|' 로 이음 (없으면 '').
    '동 이름 + 화면 이름'(잠실동주공… · 잠실주공…)은 static/search.js 가 위치 칸으로 직접 만들어 여기엔 안 넣음 (search.json 크기)."""
    d = ((u or "").split() or [""])[-1]
    st = _stem(u)
    have = [snorm(x) for x in (dn, d + dn, st + dn if st else "") if x]
    out = []
    for x in [re.sub(r"\s*\((산?\d+(-\d+)?)\)$", "", n or "")] + [re.sub(r"\s*아파트$", "", r.get("name") or "") for r in (krows if merged or len(krows) <= 2 else [])]:
        t = snorm(x)
        if merged:   # 1·2단지 합친 단지: 'OO3단지' 는 'OO' 로 이미 찾아짐
            t2 = re.sub(r"제?\d+(단지|차)$", "", t)
            if t2 and any(t2 in h for h in have):
                continue
        if not t or any(t in h for h in have):
            continue
        have.append(t)
        out.append(x.strip())
    return "|".join(out)


def nland_q(dn, krows):
    """매물 버튼 검색어 이름: K-apt 이름과 앞부분만 같으면 그 앞부분 (삼호가든맨션 · K-apt 삼호가든아파트 → 삼호가든).
    네이버 검색은 앞부분이 맞으면 찾아서, 짧게 줘야 네이버 이름이 조금 달라도 (삼호가든 ↔ 삼호가든맨션) '결과 없음'으로 서울 지도가 뜨지 않음."""
    d = (dn or "").split("(")[0].replace(" ", "")
    if len(krows) != 1:
        return d
    kn = re.sub(r"아파트$", "", (krows[0].get("name") or "").replace(" ", ""))
    i = 0
    while i < min(len(d), len(kn)) and d[i] == kn[i]:
        i += 1
    p = d[:i]
    return p if 3 <= len(p) < len(d) and len(p) >= 0.6 * len(d) and not re.search(r"\d$", p) else d


_NL_FIN = None


def nland_fin(gu, dong, *names):
    """tools/nland_fin.json 에 넣은 단지면 True (매물 버튼 → fin.land 검색 목록)."""
    global _NL_FIN
    if _NL_FIN is None:
        try:
            with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools", "nland_fin.json"), encoding="utf-8") as f:
                _NL_FIN = {re.sub(r"\s", "", x) for x in json.load(f).get("list", [])}
        except Exception:
            _NL_FIN = set()
    g = ((gu or "").split() or [""])[-1]
    return any(re.sub(r"\s", "", f"{g}{dong or ''}{n or ''}") in _NL_FIN for n in names)


def nland_multi(name, others):
    """네이버부동산 모바일 검색(m.land)은 단지가 2개 이상 걸리면 '결과 없음' — 같은 동에 이름이 겹치는(5글자 이상 같은) 단지가 있으면 True."""
    from national import ckey as ck
    nk = lambda t: re.sub(r"제?\d+(차|단지|블럭|bl)", "", re.sub(r"\s", "", ck(t or "")))   # '금정산 2차 쌍용 예가' = '금정산쌍용예가' (차수·단지 번호 무시)
    k = nk(name)
    if not k:
        return False
    g = {k[i:i + 5] for i in range(len(k) - 4)} or {k}
    return any(any(x in o for x in g) for o in (nk(n) for n in others) if o)


def _int(v):
    try:
        return int(float(v))
    except (TypeError, ValueError):
        return 0


def info_from(rows, sido):
    """K-apt 행(1·2단지 등 여러 개면 합산) → 화면용 기본정보."""
    if not rows:
        return {}
    r0 = max(rows, key=lambda r: r["households"])
    hh = sum(r["households"] for r in rows)
    bd = sum(_int(r["buildings"]) for r in rows)
    mf = max(_int(r["max_floor"]) for r in rows)
    pk = sum(_int(r["parking"]) for r in rows)
    ad = min((r["approval_date"] or "99999999") for r in rows)
    road = (r0.get("road_addr") or "").replace(sido, "").strip()
    road = re.sub(r"^\S+[시군구] (\S+구 )?", "", road)     # '금정구 금강로 271' → '금강로 271'
    return {"hh": hh, "bd": bd, "mf": mf, "bl": (r0.get("builder") or "").strip(), "pk": round(pk / hh, 1) if hh and pk else 0,
            "ht": (r0.get("heating") or "").strip(), "cr": (r0.get("corridor") or "").strip(),
            "ad": ad if ad != "99999999" else "", "road": road, "kind": r0.get("kind") or "아파트"}


def pre_info(h, ncache):
    """청약홈 단지 + 입주자모집공고문 캐시 → info_from 과 같은 모양 (세대수·입주월·시공사·동수·최고층·주차)."""
    nt = ncache.get(h.get("id")) or {}
    gen = h.get("total") or sum(t[1] for t in h.get("types", []) if len(t) >= 5)
    hh = nt.get("total") if (nt.get("total") or 0) >= (gen or 0) else 0
    hh = hh or gen or 0
    mv = h.get("mvn") or ""
    pk = nt.get("pk") or 0
    return {"hh": hh, "bd": nt.get("bd", 0), "mf": nt.get("fl", 0), "bl": h.get("builder") or "",
            "pk": round(pk / hh, 1) if hh and pk and 0.3 <= pk / hh <= 4 else 0,
            "ad": mv if len(mv) == 6 else "", "road": "", "kind": "아파트"} if hh or mv else {}


def load_hist(hist_dir, key, src="sale"):
    p = os.path.join(hist_dir, f"{key}.json.gz" if src == "sale" else f"{src}_{key}.json.gz")
    if not os.path.exists(p):
        return {}
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return json.load(f).get("apts", {})


def _fl(f):
    return int(f) if str(f).lstrip("-").isdigit() else 0


def collect(hist, sale, rent, oldest_ym, rhist=None):
    """단지번호별 {n, c, u, j, by, s: [[계약일, 금액, 층, 동, 면적, 등기]], r: [[계약일, 보증금, 월세, 층, 면적]]}."""
    apts = {}
    for k, a in hist.items():
        if "|" in k:          # 단지번호가 없는 옛 거래는 묶기 어려워 제외
            continue
        apts[k] = {"n": a["n"], "c": a["c"], "u": a.get("u", ""), "j": a.get("j", ""), "by": a.get("by", ""),
                   "s": [[int(x[0]), x[1], _fl(x[2]), x[3] or "", x[4], x[5] or ""] for x in a["t"] if str(x[0])[:6] < oldest_ym],
                   "r": []}
    for t in sale:
        k = t.get("s")
        if not k:
            continue
        a = apts.setdefault(k, {"n": t["n"], "c": t.get("c", ""), "u": t.get("u", ""), "j": t.get("j", ""),
                                "by": t.get("by", ""), "s": [], "r": []})
        a["n"] = t["n"]                       # 최근 이름 우선
        if t.get("by") and not a["by"]:
            a["by"] = t["by"]
        if t.get("j") and not a["j"]:
            a["j"] = t["j"]
        a["s"].append([int(t["dt"]), t["p"], _fl(t["f"]), t.get("dong", ""), t["a"], t.get("rg", "")])
    for t in rent:
        k = t.get("s")
        if not k:
            continue
        a = apts.setdefault(k, {"n": t["n"], "c": t.get("c", ""), "u": t.get("u", ""), "j": "", "by": "", "s": [], "r": []})
        a["r"].append([int(t["dt"]), t["p"], t.get("m") or 0, _fl(t["f"]), t["a"]] + ([1] if t.get("ct") == "갱신" else []))   # 끝 1 = 갱신 계약 (최근 자료만 있음)
    for k, a in (rhist or {}).items():   # 과거 전월세 (2011년~, history 브랜치) — 매매·최근 거래가 있는 단지에만 붙임
        if k in apts:
            apts[k]["r"].extend([int(x[0]), x[1], (x[5] if len(x) > 5 else 0) or 0, _fl(x[2]), x[4]] for x in a["t"] if str(x[0])[:6] < oldest_ym)
    for a in apts.values():
        a["s"].sort(key=lambda x: -x[0])
        a["r"].sort(key=lambda x: -x[0])
    return apts


def merge_orphans(apts, ckey, store):
    """국토부가 같은 단지의 거래 몇 건을 다른 단지번호로 따로 올린 경우 (서대구역서한이다음더퍼스트 27170-2464·2465, 새 지번):
    같은 법정동·같은 이름에서 거래가 가장 많은 단지 옆 300m 안에 있고 거래가 3건 이하인 조각을 그쪽에 합친다 (12.29).
    위치(poi.json)를 모르면 합치지 않음."""
    import math
    try:
        with open(os.path.join(store, "poi.json"), encoding="utf-8") as f:
            xy = {k: (v["x"], v["y"]) for k, v in json.load(f).items() if isinstance(v, dict) and v.get("x")}
    except (OSError, ValueError):
        return {}
    groups = defaultdict(list)
    for k, a in apts.items():
        groups[(a["c"], a["u"], ckey(a["n"]))].append(k)
    alias = {}
    n_of = lambda k: len(apts[k]["s"]) + len(apts[k]["r"])
    for ks in groups.values():
        if len(ks) < 2:
            continue
        main = max(ks, key=n_of)
        if n_of(main) < 30 or main not in xy:
            continue
        for k in ks:
            if k == main or n_of(k) > 3 or k not in xy:
                continue
            (x1, y1), (x2, y2) = xy[main], xy[k]
            if math.hypot((x1 - x2) * 90000, (y1 - y2) * 111000) > 300:
                continue
            a, b = apts.pop(k), apts[main]
            b["s"] = sorted(b["s"] + a["s"], key=lambda x: -x[0])
            b["r"] = sorted(b["r"] + a["r"], key=lambda x: -x[0])
            alias[k] = main
    if alias:
        print(f"🧩 같은 이름 단지의 조각 단지번호 {len(alias)}곳을 합침 (300m 안 · 거래 3건 이하)")
    return alias


def merge_rebuild(apts, ckey):
    """재건축: 같은 법정동·같은 지번에 15년 넘게 뒤 준공한 새 단지(다른 단지번호·이름)가 있고, 옛 단지 거래가 새 단지
    준공 해까지 끝난 경우 — 옛 단지 거래를 새 단지의 'o'(재건축 전)로 옮긴다. 최고가·신고가·그래프엔 섞지 않고 목록 아래에만.
    (반도보라맨션 1985 → 한화포레나부산대연 2026, 대연동 455-25) {옛 단지번호: 새 단지번호} 반환."""
    groups = defaultdict(list)
    for k, a in apts.items():
        if (a["j"] or "").strip() and a["c"] and str(a["by"]).isdigit() and not a.get("mem"):
            groups[(a["c"], a["j"].strip())].append(k)
    alias = {}
    for ks in groups.values():
        if len(ks) < 2:
            continue
        new = max(ks, key=lambda k: (int(apts[k]["by"]), len(apts[k]["s"])))
        b, nb = apts[new], int(apts[new]["by"])
        if not b["s"] and not b["r"]:
            continue
        for k in sorted(ks, key=lambda k: -int(apts[k]["by"])):
            a = apts[k]
            if k == new or nb - int(a["by"]) < 15 or ckey(a["n"]) == ckey(b["n"]):
                continue
            if max([x[0] for x in a["s"] + a["r"]], default=0) // 10000 > nb:
                continue   # 새 단지 준공 뒤에도 거래가 있으면 다른 단지
            o = b.setdefault("o", {"n": a["n"], "by": int(a["by"]), "s": [], "r": []})
            o["s"] += a["s"]
            o["r"] += a["r"]
            alias[k] = new
    for k in alias:
        apts.pop(k)
    for a in apts.values():
        if a.get("o"):
            a["o"]["s"].sort(key=lambda x: -x[0])
            a["o"]["r"].sort(key=lambda x: -x[0])
    return alias


NUM = re.compile(r"(제?\d+단지|\d+차)\)?$")
DAN = re.compile(r"\(?제?\d+단지\)?$")


def merge_split(apts, ckey, idx=None):
    """국토부가 한 단지를 'OO아파트'(입주 초기)와 'OO1단지'로 따로 등록한 경우: 번호 없는 쪽을 같은 법정동의
    같은 이름 번호 단지 중 거래가 가장 많은 곳에 합친다. {합쳐진 단지번호: 대표 단지번호} 반환."""
    groups = defaultdict(list)
    for k, a in apts.items():
        groups[(a["c"], a["u"], ckey(a["n"]))].append(k)
    alias = {}
    for ks in groups.values():
        if len(ks) < 2:
            continue
        numbered = [k for k in ks if NUM.search(apts[k]["n"].replace(" ", ""))]
        plain = [k for k in ks if k not in numbered]
        if not numbered or not plain:
            continue
        lot = lambda k: (apts[k]["j"] or "").split("-")[0]   # 본번 (지번 앞자리)
        for k in plain:
            # 지번(본번)이 같은 번호 단지에만 합침 — 대연SKVIEWHills(1903) 과 대연SKVIEWHills(2단지)(1909) 처럼 지번이 다르면 다른 단지
            same = [n for n in numbered if lot(n) and lot(n) == lot(k)]
            if lot(k) and not same and all(lot(n) for n in numbered):
                # 지번이 달라도 준공연도가 같으면 한 단지 (재개발 단지가 입주 초기엔 옛 지번 'OO아파트'로, 이후 'OO1단지'로 등록됨
                # — 래미안어반파크아파트(250-76) → 래미안어반파크1단지(415)). 이름에 'N단지·N차'가 든 건(예미지7단지아파트) 다른 단지
                yr = apts[k]["by"]   # 2015년 이후 준공만 (오래된 'OO마을'·'파라다이스' 같은 흔한 이름은 다른 단지일 수 있어 그대로)
                if not yr or yr < "2015" or re.search(r"\d+(단지|차)", apts[k]["n"]):
                    continue
                same = [n for n in numbered if apts[n]["by"] == yr]
                if not same:
                    continue
            to = max(same or numbered, key=lambda k: len(apts[k]["s"]) + len(apts[k]["r"]))
            a, b = apts.pop(k), apts[to]
            b["s"] = sorted(b["s"] + a["s"], key=lambda x: -x[0])
            b["r"] = sorted(b["r"] + a["r"], key=lambda x: -x[0])
            b["by"] = b["by"] or a["by"]
            alias[k] = to
    # 'OO1단지 · OO2단지 · OO3단지'(같은 법정동·같은 이름): 단지 번호를 떼고 한 단지로 합친다 ('N차'는 별개 단지라 그대로)
    groups = defaultdict(list)
    for k, a in apts.items():
        if DAN.search(a["n"].replace(" ", "")):
            groups[(a["c"], a["u"], ckey(a["n"]))].append(k)
    def sep_kapt(ks):   # K-apt 에 단지 번호별로 따로 등록돼 있으면 (마곡엠밸리2단지 … 15단지) 따로 둠 — 네이버도 단지별 (12.27)
        if not idx:
            return False
        a0 = apts[ks[0]]
        key = ckey(a0["n"])
        near = lambda x: x == key or (len(x) == len(key) and sum(p != q for p, q in zip(x, key)) <= 1)   # 엠벨리 ↔ 엠밸리 같은 한 글자 표기 차이
        kn = {m.group(1) for r in idx[1].get((a0["u"] or "").split()[-1] if a0["u"] else "", [])
              for m in [re.search(r"(\d+)단지", r["name"] or "")] if m and near(ckey(r["name"]))}
        mine = {m.group(1) for k in ks for m in [re.search(r"(\d+)단지", apts[k]["n"])] if m}
        return len(mine & kn) >= 2
    for ks in groups.values():
        if len(ks) < 2 or sep_kapt(ks):
            continue
        to = max(ks, key=lambda k: len(apts[k]["s"]) + len(apts[k]["r"]))
        b = apts[to]
        b["mem"] = [(apts[k]["j"], apts[k]["n"]) for k in ks]   # K-apt 세대수 합산용
        b["n"] = DAN.sub("", b["n"]).strip() or b["n"]
        for k in ks:
            if k == to:
                continue
            a = apts.pop(k)
            b["s"] = sorted(b["s"] + a["s"], key=lambda x: -x[0])
            b["r"] = sorted(b["r"] + a["r"], key=lambda x: -x[0])
            b["by"] = min(x for x in (b["by"], a["by"]) if x) if (b["by"] or a["by"]) else b["by"]
            alias[k] = to
    # 동·구가 달라도: 이름에 '(OO동)'이 붙은 같은 이름(6글자 이상)은 한 단지로 (예: 래미안포레스티지1단지(장전동) → 래미안포레스티지)
    PAREN = re.compile(r"\([^)]*[동리가]\)$")   # 괄호 안이 동 이름일 때만 (번지 등은 다른 단지)
    base = lambda n: DAN.sub("", PAREN.sub("", n.replace(" ", ""))) or n
    groups = defaultdict(list)
    for k, a in apts.items():
        groups[ckey(base(a["n"]))].append(k)
    for key, ks in groups.items():
        if len(ks) < 2 or len(key) < 6:
            continue
        # 동이 다른데 합치는 건 이름에 '(OO동)'이 직접 붙은 경우만 (예: 명륜아이파크2단지(복천동)는 명륜아이파크와 다른 단지)
        if not any(PAREN.search(apts[k]["n"].replace(" ", "")) for k in ks):
            continue
        tail = lambda k: PAREN.search(apts[k]["n"].replace(" ", "")) or DAN.search(apts[k]["n"].replace(" ", "")) or apts[k].get("mem")
        if sum(1 for k in ks if not tail(k)) > 1:
            continue   # 꼬리 없는 같은 이름이 여럿이면 체인 브랜드(다른 단지)일 수 있어 그대로
        to = max(ks, key=lambda k: len(apts[k]["s"]) + len(apts[k]["r"]))
        b = apts[to]
        b["mem"] = (b.get("mem") or [(b["j"], b["n"])]) + [m for k in ks if k != to for m in (apts[k].get("mem") or [(apts[k]["j"], apts[k]["n"])])]
        b["n"] = base(b["n"]) if len(base(b["n"])) >= 2 else b["n"]
        for k in ks:
            if k == to:
                continue
            a = apts.pop(k)
            b["s"] = sorted(b["s"] + a["s"], key=lambda x: -x[0])
            b["r"] = sorted(b["r"] + a["r"], key=lambda x: -x[0])
            alias[k] = to
    # 국토부가 한 단지를 '상계주공1(고층)'·'상계주공1(저층)'으로 나눠 신고: 같은 법정동이면 한 단지로 (네이버·K-apt 도 한 단지)
    HL = re.compile(r"(.+?)\s*(\d+)\s*\((고층|저층)\)$")
    groups = defaultdict(list)
    for k, a in apts.items():
        m = HL.match(a["n"].strip())
        if m:
            groups[(a["c"], a["u"], m.group(1).replace(" ", "") + m.group(2))].append(k)
    for (c, u, nm), ks in groups.items():
        to = max(ks, key=lambda k: len(apts[k]["s"]) + len(apts[k]["r"]))
        b = apts[to]
        b["n"] = nm   # 상계주공1 → 화면 이름은 best_name 이 상계주공1단지로
        for k in ks:
            if k == to:
                continue
            a = apts.pop(k)
            b["s"] = sorted(b["s"] + a["s"], key=lambda x: -x[0])
            b["r"] = sorted(b["r"] + a["r"], key=lambda x: -x[0])
            b["by"] = min(x for x in (b["by"], a["by"]) if x) if (b["by"] or a["by"]) else b["by"]
            alias[k] = to
    # 국토부가 한 단지를 'OO(A동)'·'OO(B동)'처럼 영문 동으로 나눠 신고: 같은 법정동이면 한 단지로 (네이버도 한 단지 — 중화동 한솔e · 12.30)
    AB = re.compile(r"(.+?)\s*\(([A-Za-z])동\)$")
    groups = defaultdict(list)
    for k, a in apts.items():
        m = AB.match(a["n"].strip())
        if m:
            groups[(a["c"], a["u"], m.group(1).replace(" ", ""))].append(k)
    for (c, u, nm), ks in groups.items():
        if len(ks) < 2:
            continue
        to = max(ks, key=lambda k: len(apts[k]["s"]) + len(apts[k]["r"]))
        b = apts[to]
        b["mem"] = [m for k in ks for m in (apts[k].get("mem") or [(apts[k]["j"], apts[k]["n"])])]
        b["n"] = nm
        for k in ks:
            if k == to:
                continue
            a = apts.pop(k)
            b["s"] = sorted(b["s"] + a["s"], key=lambda x: -x[0])
            b["r"] = sorted(b["r"] + a["r"], key=lambda x: -x[0])
            b["by"] = min(x for x in (b["by"], a["by"]) if x) if (b["by"] or a["by"]) else b["by"]
            alias[k] = to
    # 직접 합치는 단지 (tools/merge_manual.json — 법정동이 달라도: 리첸시아용산 A 원효로1가 · B 문배동 · 12.30)
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "tools", "merge_manual.json"), encoding="utf-8") as _f:
            _mm = [v for k, v in json.load(_f).items() if not k.startswith("_")]
    except Exception:
        _mm = []
    for codes, nm in _mm:
        ks = [k for k in codes if k in apts]
        if len(ks) < 2:
            continue
        to = max(ks, key=lambda k: len(apts[k]["s"]) + len(apts[k]["r"]))
        b = apts[to]
        b["mem"] = [m for k in ks for m in (apts[k].get("mem") or [(apts[k]["j"], apts[k]["n"])])]
        b["n"] = nm
        for k in ks:
            if k == to:
                continue
            a = apts.pop(k)
            b["s"] = sorted(b["s"] + a["s"], key=lambda x: -x[0])
            b["r"] = sorted(b["r"] + a["r"], key=lambda x: -x[0])
            b["by"] = min(x for x in (b["by"], a["by"]) if x) if (b["by"] or a["by"]) else b["by"]
            alias[k] = to
    # 같은 법정동·같은 이름인데 국토부 단지번호만 둘로 나뉘고 지번이 없는 경우 (지번 없는 신축 전월세 신고 — 에코델타시티푸르지오린
    # 26440-327·328): 한 단지로 (지도에 같은 자리 마커가 둘 겹치지 않게). 지번이 하나라도 있으면 다른 단지일 수 있어 그대로
    # (26.12 전국 1년치 기준 걸리는 곳: 이 단지 하나)
    nolot = lambda k: not re.search(r"\d", apts[k]["j"] or "")
    groups = defaultdict(list)
    for k, a in apts.items():
        groups[(a["c"], a["u"], a["n"].replace(" ", ""))].append(k)
    for ks in groups.values():
        if len(ks) < 2 or len(apts[ks[0]]["n"].replace(" ", "")) < 8 or not all(nolot(k) for k in ks):   # 8글자 이상만 (짧은 빌라 이름은 같은 동에 다른 건물일 수 있음)
            continue
        to = max(ks, key=lambda k: len(apts[k]["s"]) + len(apts[k]["r"]))
        b = apts[to]
        for k in ks:
            if k == to:
                continue
            a = apts.pop(k)
            b["s"] = sorted(b["s"] + a["s"], key=lambda x: -x[0])
            b["r"] = sorted(b["r"] + a["r"], key=lambda x: -x[0])
            b["by"] = b["by"] or a["by"]
            alias[k] = to
    for k, to in list(alias.items()):   # 두 단계로 합쳐진 곳은 최종 대표로
        while to in alias:
            to = alias[to]
        alias[k] = to
    return alias


def merge_rebuild_kapt(apts, ckey, idx):
    """재건축 (지번이 바뀐 경우): 옛 단지 지번에 지금 K-apt 에 15년 넘게 뒤 승인된 새 단지가 있고, 같은 법정동에 그 K-apt 단지에
    연결되는 새 단지 페이지가 있으면 (지번이 달라도) 옛 단지 거래를 새 단지의 '재건축 전'으로 옮긴다 (시영1·시영2 → 헬리오시티,
    진주 → 잠실래미안아이파크). 옛 단지 거래가 새 단지 승인 해 뒤에도 있으면 다른 단지라 그대로. {옛 단지번호: 새 단지번호} 반환."""
    by_lot = idx[0]
    newof = defaultdict(list)   # K-apt 단지코드 → 그 단지에 연결되는 국토부 단지 (거래 있는 곳)
    for k, b in apts.items():
        if (b["s"] or b["r"]) and not b.get("mem"):
            rows = find_kapt(idx, b["u"], b["j"], b["n"], ckey, b.get("by"))
            if len(rows) == 1:
                newof[rows[0]["kapt_code"]].append(k)
    alias = {}
    for k, a in list(apts.items()):
        if a.get("mem") or a.get("o") or not (a["j"] or "").strip() or not str(a["by"]).isdigit() or not (a["s"] or a["r"]):
            continue
        dong = (a["u"] or "").split()[-1] if a["u"] else ""
        for r in by_lot.get((dong, _jn(a["j"])), []):
            ay = (r.get("approval_date") or "")[:4]
            if not ay.isdigit() or int(ay) - int(a["by"]) < 15:
                continue
            if max([x[0] for x in a["s"] + a["r"]], default=0) // 10000 > int(ay):
                continue   # 새 단지 승인 뒤에도 거래가 있으면 다른 단지
            news = [x for x in newof.get(r["kapt_code"], []) if x != k and x not in alias and apts[x]["c"] == a["c"] and apts[x]["u"] == a["u"]]
            if len(news) != 1:
                continue
            b = apts[news[0]]
            o = b.get("o")
            if o:
                if a["n"] not in o["n"].split("·"):
                    o["n"] += "·" + a["n"]
                o["by"] = min(o["by"], int(a["by"]))
            else:
                o = b["o"] = {"n": a["n"], "by": int(a["by"]), "s": [], "r": []}
            o["s"] += a["s"]
            o["r"] += a["r"]
            alias[k] = news[0]
            break
    for k in alias:
        apts.pop(k)
    for a in apts.values():
        if a.get("o"):
            a["o"]["s"].sort(key=lambda x: -x[0])
            a["o"]["r"].sort(key=lambda x: -x[0])
    return alias


RANK_TYPES = ("59", "74", "84")
RANK_MIN = 1   # 최근 1년 해당 타입 거래 1건 이상이면 순위에 포함


PRE_RANKS = {}   # 분양권 단지 {주택관리번호: 순위} — presale.build 에서 씀
MIDX = {}   # 시도 키 → 중학교 진로 색인 (presale.build 에서도 씀)
NEARG = {}   # 시도 키 → 주변 시세 격자 {(칸x, 칸y): [(경도, 위도, 59행, 84행), ...]} — presale.build 에서도 씀
NEARK = {}   # 시도 키 → [(경도, 위도, 단지번호, 이름, {타입: [1년 최고가, 계약일, 최근 거래가, 계약일]})] — 분양기록 '지금 시세'
NEAR_R, NEAR_CELL = 2000, 0.025   # 반경 2km, 격자 한 칸 ≈ 2.2~2.8km
NINFO = {}   # 단지번호 → (세대수, 입주 'YYYYMM'/'YYYY') — 주변 시세 줄 (페이지를 만들기 전에 채움, 12.27)


def near_index(skey, apts, pcache, now):
    """좌표 있는 단지마다 최근 1년 59·84 매매 최고가 행 → 격자. 행: [이름, 동, 금액, 계약일, 단지번호]"""
    d1y, g, kx = int(f"{now.year - 1}{now:%m%d}"), {}, []
    for k, a in apts.items():
        c = pcache.get(k) or {}
        if not c.get("x") or not a["s"]:
            continue
        best, last = {}, {}
        for t in a["s"]:
            if t[0] < d1y or not t[4]:
                continue
            ty = str(int(float(t[4])))   # 전용 정수 ㎡ 타입 (59·84 외 타입도 — 청약 단지 비교용)
            if ty not in best or t[1] > best[ty][2]:
                best[ty] = [a["n"], a["u"] or "", t[1], str(t[0]), k, 1 if len(t) > 6 and t[6] else 0]   # 끝: 분양권 거래
            if ty not in last or t[0] >= last[ty][1]:
                last[ty] = [t[1], t[0]]
        if best:
            x, y = float(c["x"]), float(c["y"])
            g.setdefault((int(x // NEAR_CELL), int(y // NEAR_CELL)), []).append((x, y, best))
            kx.append((x, y, k, a["n"], {ty: [b[2], b[3], last[ty][0], str(last[ty][1])] for ty, b in best.items()}))
    NEARG[skey] = g
    NEARK[skey] = kx


def near_at(skey, x, y, types=("59", "84"), me=None):
    """반경 2km 안 단지들의 타입별(기본 59·84) 최고가 Top 5 (+ 거리 km). 좌표가 없으면 None → 구 기준(near/{시군구}.json).
    me(단지번호): 이 단지가 Top 5 밖이면 6번째로 붙임 (12.27 단지 페이지 — 순위 없이 파란색)"""
    g = NEARG.get(skey)
    if not g or not x or not y:
        return None
    x, y = float(x), float(y)
    cx, cy, out = int(x // NEAR_CELL), int(y // NEAR_CELL), {}
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            for px, py, best in g.get((cx + i, cy + j), ()):
                d = poi._dist(x, y, px, py)
                if d <= NEAR_R:
                    for ty, r in best.items():
                        if ty in types:
                            hh, ad = NINFO.get(r[4]) or (0, "")
                            out.setdefault(ty, []).append(r[:5] + [round(d / 1000, 1), hh or 0, ad or "", r[5]])   # [이름, 동, 금액, 계약일, 단지번호, km, 세대수, 입주, 분양권]
    def top(v):
        v = sorted(v, key=lambda r: -r[2])
        t = v[:5]
        if me and not any(r[4] == me for r in t):
            t += [r for r in v if r[4] == me][:1]
        return t
    out = {ty: top(v) for ty, v in out.items()}
    return out or None


PAGE_X = {}   # 단지 페이지 순위·초등학교·역 {"시도/단지번호": {rk, sc, st}} — 카페 글 (12.24)
PAGE_MF = {}   # 단지 페이지 최고층수 {"시도/단지번호": 층} — 카페 글 저층·중층·고층 (12.24)
PAGE_INFO = {}   # 단지 페이지 세대수·입주 {"시도/단지번호": (세대수, 'YYYYMM' 또는 'YYYY')} — 실거래 카드도 같은 값 (K-apt 지번 기준)
CODE_DN = {}   # {단지번호: 단지 페이지 이름} — Dashboard.PAGE_NAME 으로 넘김
PAGE_DN = {}   # 단지 페이지 이름 {"시도/단지번호": 화면 이름} — 최고가·인기단지·거래활발도 목록도 같은 이름으로 (12.29 대연SKVIEWHills → 대연SK뷰힐스)
# 단지 페이지 그리기를 여러 프로세스로 (1.2): 계산은 그대로 한 곳에서 · 그리기(tpl.render)+쓰기만 fork 자식들이 나눠 함
# (자식은 부모 메모리를 그대로 물려받아 ctx 를 넘기지 않음 · 결과는 파일뿐 · 실패하면 한 곳에서 다시)
_RJ, _RT, _RSEC = [], None, [0.0]


def _rw(i):
    p, c = _RJ[i]
    with open(p, "w", encoding="utf-8") as f:
        f.write(_RT.render(c))
    return 0


def _rflush():
    global _RJ
    if not _RJ:
        return
    import time as _t
    t0 = _t.time()
    n = min(int(os.environ.get("RENDER_PROCS", "0") or 0) or (os.cpu_count() or 1), 8)
    done = False
    if n > 1 and len(_RJ) >= 200:
        try:
            import multiprocessing as mp
            with mp.get_context("fork").Pool(n) as pool:
                pool.map_async(_rw, range(len(_RJ)), chunksize=64).get(timeout=1200)   # 멈추면 20분 뒤 한 곳에서
            done = True
        except Exception as e:
            print(f"⚠️ 단지 페이지 나눠 그리기 실패 → 한 곳에서: {str(e)[:120]}")
    if not done:
        for i in range(len(_RJ)):
            _rw(i)
    _RJ = []
    _RSEC[0] += _t.time() - t0


FAV_SUM = {}   # 관심단지 목록 요약 {"시도": {"apt/단지번호": [최근 매매일, 금액, 분양권(1), 3개월 건수, 추세 %, 1년 건수, 최근 전세일, 보증금]}} (12.29)


def fav_sum(s, r, now, pre=False):
    """관심단지 목록 한 줄 요약 — 3개월 건수·추세는 단지 페이지 '거래 활발도'(apt.js act)와 같은 계산
    (신고 기한 30일 앞당긴 3개월·1년 · 매매 + 입주 전·등기 전 분양권)."""
    import datetime as _dt
    ago = lambda d: int((now - _dt.timedelta(days=d)).strftime("%Y%m%d"))
    le, l3, l1 = ago(30), ago(30 + 92), ago(30 + 365)
    inw = lambda t: l1 < t[0] <= le
    sm = s   # 입주한 단지: 1년 안 분양권도 늘 셈 (12.29 — 단지 페이지 '거래 활발도'와 같은 기준)
    c3, c1 = sum(1 for t in sm if l3 < t[0] <= le), sum(1 for t in sm if inw(t))
    ch = round((c3 * 4 / c1 - 1) * 100) if c1 else 0
    t0 = max(s, key=lambda t: t[0]) if s else None
    j = max((t for t in r if not t[2]), key=lambda t: t[0], default=None)   # 전세 (월세 0)
    return [t0[0] if t0 else 0, t0[1] if t0 else 0, 1 if t0 and (pre or (len(t0) > 6 and t0[6])) else 0, c3, ch, c1,
            j[0] if j else 0, j[1] if j else 0]


PAGE_HH = {}   # 단지 페이지 세대수 {"시도/단지번호": 세대수} — 거래활발도 단지별이 같은 세대수를 쓰도록


def pp5984(S, PY, now):
    """59·84 평당가 비교 — static/apt.js pp() 와 같은 계산: 최근 92일 매매, 공급면적 평형(모르면 둘 다 전용÷0.75 추정).
    → [더 비싼 타입(59/84), 몇 % (소수 첫째 자리)] · 둘 중 하나라도 거래가 없거나 같으면 None"""
    import datetime as _dt
    t = now - _dt.timedelta(days=92)
    d92 = t.year * 10000 + t.month * 100 + t.day

    def py_of(a):
        for k, v in PY.items():
            if abs(float(k) - float(a)) < 0.006:
                return v
        return 0

    def est(a):
        return round(float(a) / 0.75 / 3.3058)

    def pick(f):
        g = {59: [], 84: []}
        for x in S:
            if not x[4]:
                continue
            ty, py = int(float(x[4])), f(x[4])
            if int(x[0]) >= d92 and py and ty in g:
                g[ty].append((x[1], py))
        return g
    g = pick(py_of)
    if not g[59] or not g[84]:
        g = pick(est)
    if not g[59] or not g[84]:
        return None
    u = {ty: round(sum(p / py for p, py in v) / len(v)) for ty, v in g.items()}
    if u[59] == u[84]:
        return None
    hi = 59 if u[59] > u[84] else 84
    return [hi, round((max(u.values()) / min(u.values()) - 1) * 100, 1)]


def price_ranks(apts, now, pre_rows=None):
    """59·74(70~77㎡)·84 타입별 시도 내 매매가 순위 (최근 1년 개별 거래 최고가 기준, 20위까지) — 분양권 포함.
    pre_rows {주택관리번호: [[계약일, 금액, 층, 면적]]}: 매매 단지로 합쳐지지 않은 분양권 단지 (키 ('pre', 주택관리번호)).
    최근 1년 = 최고가 페이지 '최근1년'과 같은 월 단위 (작년 다음 달 ~ 이번 달).
    {단지번호: [[타입, 순위, '13.2억', 거래수, 비교 단지 수]]}"""
    y, m = now.year - 1, now.month + 1
    if m == 13:
        y, m = y + 1, 1
    d365 = (y * 100 + m) * 100
    pool = {g: [] for g in RANK_TYPES}
    src = [(k, [(t[0], t[1], t[4]) for t in a["s"]]) for k, a in apts.items()]
    src += [(("pre", hid), [(r[0], r[1], r[3]) for r in rows]) for hid, rows in (pre_rows or {}).items()]
    for k, rows in src:
        by = defaultdict(list)
        for dt, p, area in rows:
            if dt >= d365:
                ai = int(area)
                g = "59" if ai == 59 else "74" if 70 <= ai <= 77 else "84" if ai == 84 else ""   # 74 타입 = 전용 70~77㎡
                if g in pool:
                    by[g].append(p)
        for g, ps in by.items():
            if len(ps) >= RANK_MIN:
                pool[g].append((max(ps), k, len(ps)))   # 개별 거래 중 최고가 기준
    out = defaultdict(list)
    for g in RANK_TYPES:
        lst = sorted(pool[g], key=lambda x: -x[0])
        for avg, k, n in lst[:20]:
            rk = 1 + sum(1 for x in lst if x[0] > avg)   # 같은 금액은 같은 순위 (최고가 페이지와 같은 방식)
            out[k].append([g, rk, f"{avg / 10000:.1f}억", n, len(lst)])
    return out


TODAY_NEW = {}   # 지도 '오늘' 버튼 (1.1): 단지 주소 → 그날(마지막 공개일) 새로 공개된 매매 [[계약일, 금액, 층, 면적], …] — geo/today.json
TODAY_D = ['']
GEO = []   # 내 주변·지도 단지(앱): [이름, 위도, 경도, 주소, 위치, 입주연도, 세대수, 최근 거래 [계약일, 금액, 층, 면적], 종류('s' 매매 · 'b' 분양권), 최근 1개월 신고가(1), 평형, 지도 요약(geo_sum)]
SCHOOL_APTS = {}   # 학군: {시도폴더: {배정 초등학교: [[단지, 주소, 세대수], ...]}} (통학구역)
BLDG = {}   # 마지막으로 만든 시도의 건축물대장 캐시·법정동 이름 함수 (national.py 카드 평형용)


def type_labels(sd, houses, ckey):
    """청약홈 단지 → {(시군구코드, 이름키): [[전용면적, '84A'], ...]} (글자 있는 타입만)."""
    import applyhome
    out = {}
    for h in houses or []:
        ty = [[t[4], t[2]] for t in h.get("types", []) if len(t) >= 5 and t[2][-1:].isalpha()]
        if not ty:
            continue
        gu = next((n for c, n in sd["codes"].items() if applyhome.gu_in(n.split()[-1], h["addr"])), "")
        code = next((c for c, n in sd["codes"].items() if n == gu), "")
        if code:
            out.setdefault((code, ckey(h["name"])), []).extend(ty)
    return out


def _mback(now, m):
    """now 에서 m개월 전 날짜 (YYYYMMDD 정수)"""
    y, mo = now.year, now.month - m
    while mo < 1:
        mo, y = mo + 12, y - 1
    return y * 10000 + mo * 100 + min(now.day, 28)


def _clean(L):
    """튀는 낮은 거래 빼기: 같은 평형 앞뒤 6개월(적으면 12개월) 다른 거래 3건 이상의 중간값보다 30% 넘게 낮은 거래 (직거래·특수거래 등) — L: [(계약일, 금액), ...]"""
    mi = lambda d: (d // 10000) * 12 + (d // 100) % 100
    by = defaultdict(list)
    for t in L:
        by[mi(t[0])].append(t[1])
    out = []
    for t in L:
        i = mi(t[0])
        for w in (6, 12):   # 앞뒤 6개월 — 거래가 드물면 12개월까지 (단지 페이지 그래프와 같은 기준)
            nb = sorted(v for k in range(i - w, i + w + 1) for v in by.get(k, ()))
            nb.remove(t[1])
            if len(nb) < 3:
                continue
            h = len(nb) // 2
            md = nb[h] if len(nb) % 2 else (nb[h - 1] + nb[h]) / 2
            if t[1] < md * 0.7:
                break
            out.append(t)
            break
        else:
            out.append(t)
    return out


def geo_sum(sale, rent, now, pyc=None, top=6):
    """지도 마커·목록용 요약 — 대표 평형(최근 3개월 거래 가장 많은 평형) 기준.
    sale: [(계약일, 금액, 평형키)], rent: [(계약일, 보증금, 월세, 평형키)], pyc(평형키) → 평
    반환 {"a": 평형키, "y": 평, "s": [매매 평균, 건수, 기간], "j": [전세 …], "w": [보증금, 월세, 건수, 기간], "h": 대표 평형 최근 1개월 신고가 1/0, "q": 최근 5년 분기(3개월) 평균 20칸(0.1억, 마지막 칸 = 이번 달까지), "t": [[평형키, 평, 매매, 전세, 월세, 신고가], ...] (대표 평형은 [평형키, 평])}
    기간: 1 = 최근 1개월 평균, 3 = 최근 3개월 평균, 0 = 최근 1년 안 마지막 거래 1건"""
    d1, d3, d12, d60 = (_mback(now, m) for m in (1, 3, 12, 60))
    cnt = Counter(t[2] for t in sale if t[0] >= d3) or Counter(t[2] for t in sale if t[0] >= d12) or Counter(t[3] for t in rent if t[0] >= d12)
    if not cnt:
        return None
    rep = cnt.most_common(1)[0][0]

    def pick(L):   # L: 같은 평형 [(계약일, 금액)] 최신순
        L6 = _clean([t for t in L if t[0] >= _mback(now, 6)])
        for d, m in ((d1, 1), (d3, 3)):
            v = [t[1] for t in L6 if t[0] >= d]
            if v:
                return [round(sum(v) / len(v)), len(v), m]
        v = [t for t in L if t[0] >= d12]
        return [v[0][1], 1, 0] if v else None
    S = sorted(((t[0], t[1]) for t in sale if t[2] == rep), reverse=True)
    J = sorted(((t[0], t[1]) for t in rent if t[3] == rep and not t[2]), reverse=True)
    W = sorted(((t[0], t[1], t[2]) for t in rent if t[3] == rep and t[2]), reverse=True)
    o = {"a": rep, "y": (pyc(rep) if pyc else 0) or 0}
    s, j = pick(S), pick(J)
    if s:
        o["s"] = s
    if j:
        o["j"] = j
    def wpick(W):   # 월세: 보증금 평균과 같은 거래들의 월세 평균
        w = pick([(t[0], t[1]) for t in W])
        if not w:
            return None
        ws = [t for t in W if t[0] >= (d1 if w[2] == 1 else d3)] if w[2] else W[:1]
        return [w[0], round(sum(t[2] for t in ws) / len(ws)), w[1], w[2]]

    def hiof(k):   # 최근 1개월 안에 그 평형이 예전 최고가를 넘은 거래
        mx = None
        for t in sorted((t for t in sale if t[2] == k), key=lambda t: t[0]):
            if mx is not None and t[1] > mx and t[0] >= d1:
                return 1
            mx = t[1] if mx is None else max(mx, t[1])
        return 0
    w = wpick(W)
    if w:
        o["w"] = w
    if hiof(rep):   # 대표 평형(마커에 보이는 평형)이 신고가일 때만
        o["h"] = 1
    # 최근 5년 추이 (목록 작은 그래프): 모든 단지 같은 기간 — 3개월씩 20칸 (가로 = 실제 시간, 그래프 아래 시작·끝 연도)
    mo = lambda d: (d // 10000) * 12 + (d // 100) % 100 - 1
    SC = _clean(list(S))
    if SC:
        m1 = now.year * 12 + now.month - 1
        w, nb = 3, 20
        m0 = m1 - nb * w + 1
        q = [[] for _ in range(nb)]
        for t in SC:
            i = (mo(t[0]) - m0) // w
            if 0 <= i < nb:
                q[i].append(t[1])
        if sum(1 for v in q if v) >= 3:
            o["q"] = [round(sum(v) / len(v) / 1000) if v else 0 for v in q]
    tc = Counter(t[2] for t in sale if t[0] >= d60) + Counter(t[3] for t in rent if t[0] >= d60)
    # 평형들: [평형키, 평, 매매, 전세, 월세, 신고가] — 대표 평형 말고는 평형별 시세도 (지도 평형 필터: 범위 안 평형으로 마커 표시)
    o["t"] = []
    for k, _ in tc.most_common(top):   # 분양권은 84A·84B 처럼 타입이 잘게 나뉘어 더 많이
        e = [k, (pyc(k) if pyc else 0) or 0]
        if k != rep:
            ks = pick(sorted(((t[0], t[1]) for t in sale if t[2] == k), reverse=True))
            kj = pick(sorted(((t[0], t[1]) for t in rent if t[3] == k and not t[2]), reverse=True))
            kw = wpick(sorted(((t[0], t[1], t[2]) for t in rent if t[3] == k and t[2]), reverse=True))
            if ks or kj or kw:
                e += [ks or 0, kj or 0, kw or 0, hiof(k)]
        o["t"].append(e)
    return o


def _sup_budget(key):
    """시도별 건축물대장 공급면적 조회 한도 — BLDG_SUP_BY='11=4000,41=4000' 이 있으면 그 시도는 그 값 (남은 단지가 몰린 서울·경기에 하루 한도 몰아주기 · 12.23)."""
    by = dict(x.split("=", 1) for x in os.environ.get("BLDG_SUP_BY", "").split(",") if "=" in x)
    return int(by.get(str(key), os.environ.get("BLDG_SUP_MAX", "250")))


def build(sd, sdir, sdb, hist_dir, oldest_ym, now, env, site, l2slug, l2_of, ckey, site_url, store="store", pre=None, houses=None, pre_all=None, pyf=None, pre_orphan=None):
    """pre {주택관리번호: (청약홈 단지, 분양권 거래)}: 입주예정월이 지난 분양권 — 같은 시군구·같은 이름의 매매 단지가
    있으면 그 단지 거래에 분양권 거래를 합친다. 반환: (단지번호 집합, 검색 목록, 주소 목록, {주택관리번호: 단지번호})."""
    """시도 하나의 단지 페이지를 만들고 (단지번호 집합, 검색 목록, 주소 목록) 반환."""
    hist = load_hist(hist_dir, sd["key"])
    if not hist:
        return set(), [], [], {}, {}
    apts = collect(hist, sdb["sale"]["trades"], sdb["rent"]["trades"], oldest_ym, load_hist(hist_dir, sd["key"], "rent"))
    _td = now.strftime("%Y%m%d"); TODAY_D[0] = _td; _tn = defaultdict(list)   # 그날 새로 공개된 매매 (지도 '오늘' 버튼)
    for t in sdb["sale"]["trades"]:
        if t.get("seen") == _td and t.get("s"):
            _tn[t["s"]].append([int(t["dt"]), t["p"], _fl(t["f"]), round(float(t["a"]), 2)])
    idx = kapt_index(sd["sido"])
    alias = merge_split(apts, ckey, idx)
    alias.update(merge_orphans(apts, ckey, store))
    xrows = defaultdict(list)   # 계약 해제 매매 (최근 수집분) — 목록에만 회색 '해제'로 표시, 통계·신고가 계산에는 넣지 않음
    for t in sdb["sale"].get("cx", []):
        if t.get("s"):
            xrows[alias.get(t["s"], t["s"])].append([int(t["dt"]), t["p"], _fl(t["f"]), t.get("dong", ""), t["a"], t.get("x", "")])
    moved, pinfo = {}, {}   # pinfo {단지번호: 청약홈 단지} — K-apt 등록 전 새 아파트 기본정보용
    if pre:
        import applyhome
        names = defaultdict(list)
        for k, a in apts.items():
            if a["s"] or a["r"]:   # 입주 뒤 전월세만 먼저 신고된 단지도 (청담르엘: 매매 0건)
                names[(a["c"], ckey(a["n"]))].append(k)
                if applyhome.name_alias(a["n"]) != a["n"]:   # 공고 이름과 아주 다른 단지 (tools/name_alias.json)
                    names[(a["c"], ckey(applyhome.name_alias(a["n"])))].append(k)
        codes = {c: n for c, n in sd["codes"].items()}
        import presale
        for hid, (h, rows) in pre.items():
            c = presale.code_of(sd, h)
            ks = names.get((c, ckey(h["name"])))
            for tn in sorted(presale.TNAMES.get(hid, ())):   # 공고 이름과 다르면 실거래(분양권) 단지명으로 (예: 공고 포레나 평택화양 ↔ 매매 한화포레나평택화양)
                ks = ks or names.get((c, ckey(tn)))
            if not ks:   # 매매 쪽 이름에 단지 번호·'아파트'가 더 붙은 경우 (장위자이레디언트 ↔ 장위자이레디언트(1단지)) — 앞·뒤로 그대로 들어 있고 길이 70% 이상
                tks = {ckey(x) for x in presale.TNAMES.get(hid, ())} | {ckey(h["name"])}
                ks = [k for (cc, nk), v in names.items() if cc == c for x in tks
                      if min(len(nk), len(x)) >= 6 and min(len(nk), len(x)) >= 0.7 * max(len(nk), len(x)) and
                      (nk.startswith(x) or x.startswith(nk) or nk.endswith(x) or x.endswith(nk)) for k in v]
            if not ks:
                continue
            k = max(ks, key=lambda x: (len(apts[x]["s"]), len(apts[x]["r"])))
            apts[k]["s"] = sorted(apts[k]["s"] + [[dt, p, f, "", a, "", 1] for dt, p, f, a in rows], key=lambda x: -x[0])
            moved[hid] = k
            pinfo[k] = h
        if moved:
            print(f"🔁 {sd['short']}: 입주한 분양권 {len(moved)}곳 거래를 매매 단지로 옮김")
    if pre_orphan:   # 청약홈 공고를 못 찾은 분양권 (옛 공고): 같은 구·군·같은 이름의 입주한 단지 페이지에 '분양권'으로 (12.29)
        nm = defaultdict(list)
        for k, a in apts.items():
            if a["s"] or a["r"]:
                nm[(a["c"], ckey(a["n"]))].append(k)
        got, done_k = 0, set(moved.values())
        for (c, nk), rows in pre_orphan.items():
            ks = [k for k in nm.get((c, nk), []) if k not in done_k]
            if not ks:
                continue
            k = max(ks, key=lambda x: (len(apts[x]["s"]), len(apts[x]["r"])))
            by = int(str(apts[k].get("by") or "0")[:4] or 0)
            if by and by < now.year - 3:
                continue   # 준공 3년이 넘은 단지는 같은 이름의 다른(옛) 분양권일 수 있어 뺌
            rows = [r for r in rows if r[0] >= ((by or now.year) - 5) * 10000]   # 준공(모르면 올해) 5년 전부터 — 같은 이름 옛 단지 거래 빼기
            if not rows:
                continue
            have = {(x[0], x[1], _fl(x[2]), x[4]) for x in apts[k]["s"]}
            add = [[dt, p, _fl(f), "", a, "", 1] for dt, p, f, a in rows if (dt, p, _fl(f), a) not in have]
            if add:
                apts[k]["s"] = sorted(apts[k]["s"] + add, key=lambda x: -x[0])
                got += 1
        if got:
            print(f"🔁 {sd['short']}: 공고 못 찾은 분양권 {got}곳 거래를 입주한 단지 페이지에 붙임")
    rb = merge_rebuild(apts, ckey)
    rb.update(merge_rebuild_kapt(apts, ckey, idx))   # 지번이 바뀐 재건축 (K-apt 로 확인)
    if rb:
        alias.update(rb)
        alias.update({k: rb[to] for k, to in alias.items() if to in rb})   # 옛 단지로 합쳐졌던 번호도 새 단지로
        print(f"🏗️ {sd['short']}: 재건축 전 단지 {len(rb)}곳 거래를 새 단지 '재건축 전'으로 붙임")
    ppath = os.path.join(store, "poi.json")   # 주변 정보 (카카오·TAGO) — 거래 많은 단지부터 조금씩 채움
    pcache = poi.load(ppath)
    order = sorted(apts, key=lambda k: -(len(apts[k]["s"]) + len(apts[k]["r"])))
    poi.update(pcache, {k: (f"{sd['short']} {sd['codes'].get(apts[k]['c'], '')} {apts[k]['u']} {apts[k]['j']}".strip(), apts[k]["n"])
                        for k in order if apts[k]["j"]}, now, budget=int(os.environ.get("POI_MAX", "1500")))
    poi.update(pcache, {k: (f"{sd['short']} {sd['codes'].get(apts[k]['c'], '')} {apts[k]['u']}".strip(), apts[k]["n"], True)   # 지번 없는 단지(전월세만 신고된 새 아파트 · 에코델타시티 푸르지오 린 등): 이름으로 — 거래 많은 곳부터 조금씩
                        for k in order if not apts[k]["j"] and apts[k]["u"] and (apts[k]["s"] or apts[k]["r"])}, now, budget=int(os.environ.get("POI_NJ_MAX", "150")))
    zones = schoolzone.load(store, sd["key"], now.replace(tzinfo=None))   # 배정 초등학교 (통학구역)
    poi.assign(pcache, order, zones, "z3")
    poi.amen(pcache, order, "a1", budget=int(os.environ.get("AMEN_MAX", "1500")))   # 학원가·상권 (나의 예산)
    poi.mid(pcache, order, schoolzone.load_mid(store, sd["key"], now.replace(tzinfo=None)), "m1", budget=int(os.environ.get("MID_MAX", "1500")))   # 중학교 배정 구역
    import school
    MIDX[sd["key"]] = school.mid_index(school.load(store, os.environ.get("SCHOOLINFO_API_KEY", ""), now), sd)
    poi.save(ppath, pcache)
    bpath = os.path.join(store, "bldg.json")   # K-apt 에 없는 작은 단지 → 건축물대장 (거래 많은 단지부터)
    bcache = bldg.load(bpath)
    import notice
    ncache = notice.load(os.path.join(store, "notice.json")) if pinfo else {}
    bname = lambda a: " ".join(x for x in (sd["sido"], "" if sd["codes"].get(a["c"], "") == "세종시" else sd["codes"].get(a["c"], ""), a["u"] or "") if x)
    bldg.fill(bcache, [(apts[k]["c"], bname(apts[k]), apts[k]["j"]) for k in order
                       if apts[k]["j"] and not apts[k].get("mem") and not find_kapt(idx, apts[k]["u"], apts[k]["j"], apts[k]["n"], ckey, apts[k].get("by"))],
              os.environ.get("MOLIT_API_KEY", ""), now, budget=int(os.environ.get("BLDG_MAX", "150")))
    mates = defaultdict(list)   # 같은 지번에 있는 다른 단지 (대우마리나1·2차가 한 지번) — 차수별 세대수·위치 나누기
    for k in order:
        if apts[k]["j"] and not apts[k].get("mem"):
            mates[(apts[k]["c"], apts[k]["u"], apts[k]["j"])].append(k)
    multi = lambda rows: len(rows) == 1 and MULTI_KAPT.search(rows[0].get("name") or "")
    bldg.fill_groups(bcache, [(apts[k]["c"], bname(apts[k]), apts[k]["j"]) for k in order
                              if len(mates[(apts[k]["c"], apts[k]["u"], apts[k]["j"])]) > 1 and multi(find_kapt(idx, apts[k]["u"], apts[k]["j"], apts[k]["n"], ckey, apts[k].get("by")))],
                     os.environ.get("MOLIT_API_KEY", ""), now)
    poi.relocate(pcache, {k: (f"{sd['short']} {sd['codes'].get(apts[k]['c'], '')} {apts[k]['u']} {apts[k]['j']}".strip(), apts[k]["u"], apts[k]["n"])
                          for ks in mates.values() if len(ks) > 1 for k in ks}, now)   # 같은 지번이면 주소 좌표가 같아 이름으로 다시
    poi.save(ppath, pcache)
    bldg.save(bpath, bcache)
    ranks = price_ranks(apts, now, {hid: rows for hid, rows in (pre_all or {}).items() if hid not in moved})
    PRE_RANKS.clear()
    PRE_RANKS.update({k[1]: v for k, v in ranks.items() if isinstance(k, tuple)})
    tlab = type_labels(sd, houses, ckey)
    import applyhome
    by_id = {h["id"]: h for h in list(houses or []) + applyhome.old_houses()}
    old_lab = {(c, "".join(sorted(n))): v for (c, n), v in type_labels(sd, applyhome.old_houses(), ckey).items()}   # 2020년 이전 분양 단지 — 글자 순서만 달라도 (명지 더샵 ↔ 더샵명지)
    recent2 = int(f"{now.year - int(os.environ.get('BLDG_SUP_YEARS', '2'))}{now:%m%d}")   # 최근 2년 거래 면적만 찾음 (카드는 새 거래) · 전수조사 실행은 10년 (BLDG_SUP_YEARS)
    # 공급면적(카드 평형) — 청약홈 공고가 없는 단지만 건축물대장 전유공용면적으로 (거래 많은 단지부터, 한 번 찾으면 계속 씀)
    bldg.fill_sup(bcache, [(apts[k]["c"], bname(apts[k]), apts[k]["j"], {round(x[4], 4) for x in apts[k]["s"] + apts[k]["r"] if x[4] and x[0] >= recent2})
                           for k in order if apts[k]["j"] and not apts[k].get("mem") and not tlab.get((apts[k]["c"], ckey(apts[k]["n"])))
                           and not old_lab.get((apts[k]["c"], "".join(sorted(ckey(applyhome.name_alias(apts[k]["n"]))))))
                           # 직접 이은 공고(tools/type_link.json)·직접 넣은 평형(tools/apt_manual.json) 단지는 반영한 걸로 — 조회·남은 수에서 뺌
                           and not applyhome.type_link((sd["codes"].get(apts[k]["c"], "").split() or [""])[-1], apts[k]["n"])
                           and not applyhome.apt_manual((sd["codes"].get(apts[k]["c"], "").split() or [""])[-1], apts[k]["n"]).get("py")],
                  os.environ.get("MOLIT_API_KEY", ""), now, budget=_sup_budget(sd["key"]))
    bldg.save(bpath, bcache)
    BLDG.update(cache=bcache, name=bname)
    tpl = env.get_template("apt.html")
    global _RT
    _RT = tpl
    out_dir = os.path.join(site, sdir, APT_DIR)
    os.makedirs(out_dir, exist_ok=True)
    l2_name = {l["key"]: l["name"] for l in sd["l2"]}
    near_index(sd["key"], apts, pcache, now)   # 주변 시세(반경 2km) 후보
    done, search, urls = set(), [], []
    by_cu = defaultdict(list)   # 같은 시군구·동 단지 (매물 링크: 이름 겹침 확인)
    for x, ax in apts.items():
        if ax["s"] or ax["r"]:
            by_cu[(ax["c"], ax["u"])].append(x)
    dshort = defaultdict(int)
    for x, ax in apts.items():
        if ax["s"] or ax["r"]:
            dshort[(ax["c"], ax["u"], disp_name(ax["n"], ax["u"]))] += 1
    dapt = defaultdict(int)   # '아파트'·동 번호 범위를 뗀 이름이 같은 동에 겹치는지 (개나리1,4동·개나리2,3동 → 둘 다 '개나리' 가 되지 않게 · 12.30)
    for x, ax in apts.items():
        if ax["s"] or ax["r"]:
            dapt[(ax["c"], ax["u"], drop_apt(disp_name(ax.get("dn") or ax["n"], ax["u"])))] += 1
    kfound, renamed, rcount = {}, {}, defaultdict(int)   # K-apt 행 · K-apt 이름으로 바꾼 화면 이름
    for x, ax in apts.items():
        if not ax["s"] and not ax["r"]:
            continue
        if ax.get("mem"):   # 1·2·3단지를 합친 단지: 각 단지 K-apt 행을 모아 합산 (재건축된 옛 단지 지번에 새 단지가 붙지 않게 준공연도도 넘김)
            rows, seen = [], set()
            for j, nm in ax["mem"]:
                for r in find_kapt(idx, ax["u"], j, nm, ckey, ax.get("by")):
                    if id(r) not in seen:
                        seen.add(id(r))
                        rows.append(r)
            kfound[x] = rows
            continue
        kfound[x] = find_kapt(idx, ax["u"], ax["j"], ax["n"], ckey, ax.get("by"))
        ax["dn"], ren = best_name(kfound[x], ax["n"], ax["u"], ax.get("by"))   # 화면 이름 (찾기·타입 연결은 a["n"] 그대로)
        if ren:
            renamed[x] = ax["dn"]
        rcount[(ax["c"], ax["u"], snorm(disp_name(ax["dn"], ax["u"]) if not ren else ax["dn"]))] += 1
    for x, nm in list(renamed.items()):   # 바꾼 이름이 같은 동 다른 단지와 겹치면 예전 규칙으로
        ax = apts[x]
        if rcount[(ax["c"], ax["u"], snorm(nm))] > 1:
            ax["dn"] = old_name(kfound[x], ax["n"], ax["u"])
            renamed.pop(x)
    NINFO.clear()
    for k, a in apts.items():   # 주변 시세 줄에 쓸 세대수·입주 (아래 페이지 루프와 같은 출처 — 여러 차수 나누기는 빼고)
        if a["s"] or a["r"]:
            i0 = info_from(kfound[k], sd["sido"]) or ({} if a.get("mem") else bldg.get(bcache, a["c"], bname(a), a["j"])) or (pre_info(pinfo[k], ncache) if k in pinfo else {})
            am = applyhome.apt_manual((sd["codes"].get(a["c"], "").split() or [""])[-1], a["n"])   # 직접 넣은 세대수·사용승인 (tools/apt_manual.json)
            if am.get("hh") or am.get("ad"):
                i0 = dict(i0 or {}, **{x: am[x] for x in ("hh", "ad") if am.get(x)})
            ad0 = (i0 or {}).get("ad") or ""
            NINFO[k] = ((i0 or {}).get("hh") or 0, ad0[:6] if len(ad0) >= 6 else str(a["by"]) if str(a.get("by") or "").isdigit() else "")
    for k, a in apts.items():
        if not a["s"] and not a["r"]:
            continue
        gu = sd["codes"].get(a["c"], "")
        krows = kfound[k]
        info = info_from(krows, sd["sido"])
        if not info and not a.get("mem"):
            info = bldg.get(bcache, a["c"], bname(a), a["j"])   # K-apt 에 없는 작은 단지: 건축물대장
        if not info and k in pinfo:   # 갓 입주한 새 아파트 (K-apt·건축물대장 등록 전): 청약홈 공고 정보로
            info = pre_info(pinfo[k], ncache)
        if info and len(krows) == 1:   # K-apt 가 '대우마리나1,2차' 처럼 여러 차수를 한 줄로: 건축물대장 동별로 이 차수만 (못 나누면 합계라고 밝힘)
            mm = MULTI_KAPT.search(krows[0].get("name") or "")
            nums = re.findall(r"\d+", _PAREN.sub("", a["n"]))
            if mm and len(nums) <= 1:
                oth = [((re.findall(r"\d+", _PAREN.sub("", apts[x]["n"])) or [""])[-1], apts[x].get("by") or "")
                       for x in mates.get((a["c"], a["u"], a["j"]), []) if x != k]
                g = bldg.split(bcache, a["c"], bname(a), a["j"], nums[0] if nums else "", a.get("by") or "", oth) if oth else {}
                if g:
                    info = dict(info, hh=g["hh"], bd=g["bd"], mf=g["mf"] or info.get("mf"), ad=g["ad"] or info.get("ad"))
                else:
                    info = dict(info, hhs="·".join(re.findall(r"\d+", mm.group(1))) + mm.group(2) + " 합계")
        am = applyhome.apt_manual((gu.split() or [""])[-1], a["n"])   # 직접 넣은 세대수·사용승인 (tools/apt_manual.json) — K-apt 가 여러 지번을 한 줄로 묶은 단지 등
        if am.get("hh") or am.get("ad"):
            info = dict(info or {}, **{x: am[x] for x in ("hh", "ad") if am.get(x)})
            info.pop("hhs", None)
        dn = a.get("dn") or a["n"]
        if k not in renamed and dshort.get((a["c"], a["u"], disp_name(dn, a["u"]))) == 1:   # 같은 동에 같은 이름이 되면 그대로
            dn = disp_name(dn, a["u"])
        dn = re.sub(r"SK-?VIEW", "SK뷰", dn)
        if dapt.get((a["c"], a["u"], drop_apt(dn)), 0) <= 1:
            dn = drop_apt(dn)   # 끝 '아파트'·동 번호 범위 떼기 (네이버 표기 · 같은 동에 같은 이름이 되면 그대로)
        dn = NAME_FIX.get(k) or dn   # 직접 정한 이름 (tools/name_fix.json) · SKVIEW → SK뷰 (네이버 표기, 12.28)
        a["dn2"] = dn
        if a.get("mem"):
            nl_fin = True   # 1·2단지 합친 단지 — 네이버엔 따로 있음
        else:
            own = {id(r) for r in find_kapt(idx, a["u"], a["j"], a["n"], ckey, a.get("by"))}
            nl_fin = len(own) > 1 or nland_multi(a["n"], [r["name"] for r in idx[1].get((a["u"] or "").split()[-1] if a["u"] else "", []) if id(r) not in own]
                                                + [apts[x]["n"] for x in by_cu.get((a["c"], a["u"]), []) if x != k])
        nl_fin = nl_fin or nland_fin(gu, a["u"], a["n"], dn)   # 직접 넣은 단지 (tools/nland_fin.json)
        l2k = l2_of.get(a["c"])
        crumbs = [("전국", "../../index.html"), (sd["short"], "../index.html")]
        if l2k and len(sd["l2"]) > 1:
            crumbs.append((l2_name[l2k], f"../{l2slug[l2k]}.html"))
        crumbs.append((dn, None))
        loc = " ".join(x for x in (sd["short"], gu, a["u"]) if x)
        ad = info.get("ad") or ""
        built = (f"{ad[2:4]}년 {int(ad[4:6])}월" if len(ad) >= 6 else
                 f"{str(a['by'])[2:]}년" if a["by"] else "")
        year = int(ad[:4]) if ad else (int(a["by"]) if str(a["by"]).isdigit() else 0)
        age = f"{now.year - year + 1}년차" if year and year <= now.year else ("입주예정" if year else "")
        data = {"s": a["s"], "r": a["r"], "by": year, "hh": info.get("hh", 0)}
        if xrows.get(k):
            data["x"] = sorted(xrows[k], key=lambda x: -x[0])
        if a.get("o"):   # 재건축 전 단지 거래 (목록 맨 아래, 계약일 최신순일 때만)
            data["o"] = a["o"]
        lab = tlab.get((a["c"], ckey(a["n"]))) or old_lab.get((a["c"], "".join(sorted(ckey(applyhome.name_alias(a["n"]))))))
        lid = None if lab else applyhome.type_link((gu.split() or [""])[-1], a["n"])
        if lid:   # 이름이 달라 못 잇던 단지 — 전국 스캔으로 찾은 공고 (tools/type_link.json)
            lh = by_id.get(lid)
            lab = [[t[4], t[2]] for t in (lh or {}).get("types", []) if len(t) >= 5 and t[2][-1:].isalpha()] or None
        if lab:   # 청약홈 분양 단지: 거래 면적 → 84A 같은 타입 (면적이 정확히 같을 때만)
            areas = {x[4] for x in a["s"]} | {x[4] for x in a["r"]}
            tl = {}
            for ar in areas:
                labs = applyhome.area_labels(lab, ar)
                if len(labs) == 1:   # 같은 면적에 타입이 여럿이면 글자 안 붙임
                    tl[str(ar)] = labs.pop()
        else:
            tl = {}
        for ar in {x[4] for x in a["s"]} | {x[4] for x in a["r"]}:   # 직접 넣은 타입 (tools/type_manual.json) — 우선
            ml = applyhome.type_manual((gu.split() or [""])[-1], a["n"], ar)
            if ml:
                tl[str(ar)] = ml
        if tl:
            data["tl"] = tl
        if pyf:   # 59·84 평당가: 면적 → 공급면적 평형 (청약 공고·건축물대장으로 확인된 것만)
            pyd = {}
            for ar in {x[4] for x in a["s"] if x[4] and int(x[4]) in (59, 84)}:
                try:
                    py = pyf({"c": a["c"], "n": a["n"], "d": gu, "u": a["u"], "j": a["j"], "a": ar})
                except Exception:
                    py = None
                if py:
                    pyd[str(ar)] = py
            if pyd:
                data["py"] = pyd
        pp = pp5984(a["s"], data.get("py") or {}, now)   # 59·84 평당가 비교 (단지 페이지 apt.js 와 같은 계산) — 카페 글
        pg = {}   # 평형 묶기 (단지 페이지 평형 버튼): 전용 정수 → 평 — 지도 단지 카드와 같은 계산 (확인된 공급면적, 없으면 전용 ÷ 0.75)
        pgc, pya = {}, {}   # 같은 정수 m² 에 공급 평이 다른 타입(84A 33평 · 84B 34평)이 섞이면 거래가 가장 많은 쪽 (12.28)
        for x in a["s"] + a["r"]:
            if not x[4]:
                continue
            if x[4] not in pya:
                try:
                    v = pyf({"c": a["c"], "n": a["n"], "d": gu, "u": a["u"], "j": a["j"], "a": x[4]}) if pyf else None
                except Exception:
                    v = None
                pya[x[4]] = v or round(float(x[4]) / 0.75 / 3.3058)
            c = pgc.setdefault(str(int(x[4])), {})
            c[pya[x[4]]] = c.get(pya[x[4]], 0) + 1
        for m2, c in pgc.items():   # 변수 이름 k 는 단지번호 — 덮어쓰지 않게
            pg[m2] = max(c, key=lambda v, c=c: (c[v], -v))
        if pg:   # 늘 저장 — 단지 페이지 m² | 평 토글 (12.28 · 예전엔 같은 평이 있을 때만: 평형 버튼 묶기용)
            data["pg"] = pg
        l2n = l2_name[l2k] if l2k and len(sd["l2"]) > 1 else gu   # 인기단지(실시간 검색)용: 지역 2단계 이름
        for sn, _ in ((pcache.get(k) or {}).get("as") or []):
            SCHOOL_APTS.setdefault(sdir, {}).setdefault(sn, []).append([dn, f"{sdir}/{APT_DIR}/{k}.html", info.get("hh") or 0])
        PAGE_HH[f"{sdir}/{k}"] = info.get("hh") or 0
        PAGE_DN[f"{sdir}/{k}"] = dn
        CODE_DN[k] = dn   # 실거래 카드·리스트도 단지 페이지와 같은 이름 (Dashboard.card_name · 12.30)
        FAV_SUM.setdefault(sdir, {})[f"{APT_DIR}/{k}"] = fav_sum(a["s"], a["r"], now)
        gc = pcache.get(k) or {}
        if gc.get("x") and a["s"]:
            t0 = a["s"][0]
            try:   # 평형: 단지 카드와 같은 계산 (청약 공고 → 건축물대장 공급면적, 없으면 전용 ÷ 0.75)
                gpy = pyf({"c": a["c"], "n": a["n"], "d": gu, "u": a["u"], "j": a["j"], "a": t0[4]}) if pyf and t0[4] else None
            except Exception:
                gpy = None
            gpy = gpy or (round(float(t0[4]) / 0.75 / 3.3058) if t0[4] else 0)
            amap = {}   # 평형키(전용 정수) → 실제 면적 (평 계산용)
            for x in a["s"] + a["r"]:
                if x[4]:
                    amap.setdefault(int(x[4]), x[4])

            def pyc(ai):
                try:
                    v = pyf({"c": a["c"], "n": a["n"], "d": gu, "u": a["u"], "j": a["j"], "a": amap.get(ai, ai)}) if pyf else None
                except Exception:
                    v = None
                return v or round(float(amap.get(ai, ai)) / 0.75 / 3.3058)
            gs = geo_sum([(x[0], x[1], int(x[4])) for x in a["s"] if x[4]], [(x[0], x[1], x[2] or 0, int(x[4])) for x in a["r"] if x[4]], now, pyc) or {}
            gs["sd"] = sd["short"]
            GEO.append([dn, round(float(gc["y"]), 5), round(float(gc["x"]), 5), f"{sdir}/{APT_DIR}/{k}.html", " ".join(x for x in (gu.split()[-1] if gu else "", a["u"]) if x),
                        year or 0, info.get("hh") or 0, [t0[0], t0[1], t0[2], int(t0[4])], "b" if len(t0) > 6 and t0[6] else "s", gs.get("h", 0), gpy, gs])   # [11] 지도 요약 (geo_sum)
            if k in _tn:
                TODAY_NEW[f"{sdir}/{APT_DIR}/{k}.html"] = sorted(_tn[k], key=lambda x: -x[0])
        PAGE_MF[f"{sdir}/{k}"] = info.get("mf") or 0
        _pc = pcache.get(k) or {}
        _sc = (_pc.get("as") or [None])[0] or _pc.get("sc")
        PAGE_X[f"{sdir}/{k}"] = {k2: v for k2, v in {
            "rk": {g: rk for g, rk, *_ in ranks.get(k, [])},   # 시도 매매가 순위 (타입별 · 20위까지) — 카페 글 (12.24)
            "sc": [_sc[0], _sc[1] or 0, 1 if _pc.get("as") else 0] if _sc and _sc[0] else None,   # 초등학교 [이름, 걸어서 분, 배정 여부]
            "st": [_pc["st"][0], _pc["st"][1]] if _pc.get("st") else None,   # 가까운 역 [이름, 걸어서 분]
            "pp": pp,   # [더 비싼 타입, 평당 몇 % 비싼지] (최근 3개월 매매 평균)
        }.items() if v}
        PAGE_INFO[f"{sdir}/{k}"] = (info.get("hh") or None, (ad[:6] if len(ad) >= 6 else str(year) if year else None))
        pm = {"p": f"{sdir}/{APT_DIR}/{k}.html", "n": dn, "s": sdir, "g": l2n, "d": a["u"], "y": int(ad[:6]) if len(ad) >= 6 and ad[:6].isdigit() else year, "h": info.get("hh", 0), "k": 0}   # y: 입주 YYYYMM (없으면 연도) — 실시간 검색 25.06 (12.29)
        ctx = {"pm": pm, "ranks": ranks.get(k, []), "sido_short": sd["short"], "name": dn, "nq_name": dn.split("(")[0].replace(" ", "") if k in NAME_FIX else nland_q(dn, krows), "nl_fin": nl_fin, "loc": loc, "loc2": " ".join(x for x in (gu, a["u"]) if x), "poi": pcache.get(k) if (pcache.get(k) or {}).get("x") else None, "fav": [dn, f"{sd['short']} {gu} {a['u']}".strip(), f"{sdir}/{APT_DIR}/{k}.html"], "jibun": a["j"], "road": info.get("road", ""), "info": info,
               "near": f"../near/{a['c']}.json", "selfk": k, "nearr": near_at(sd["key"], (pcache.get(k) or {}).get("x"), (pcache.get(k) or {}).get("y"), me=k), "mid": __import__("school").mid_card(MIDX.get(sd["key"]), (pcache.get(k) or {}).get("mz"), gu), "cmeta": {"hh": info.get("hh") or 0, "pk": info.get("pk") or 0, "ad": ad[:6] if len(ad) >= 6 and not ad.startswith("9999") else (str(year) if year else ""),   # 단지비교용
                         "sc": ((pcache.get(k) or {}).get("as") or [None])[0] or (pcache.get(k) or {}).get("sc"), "sca": bool((pcache.get(k) or {}).get("as")),
                         "st": (pcache.get(k) or {}).get("st")},
               "meta": f"{built}({age})" if built and age else built or age,   # 20년 8월(7년차) — 주상복합 여부는 안 씀   # 20년 8월(7년차)
               "crumbs": crumbs, "root": "../../", "data": data, "today": now.strftime("%Y%m%d"),
               "map_q": (" ".join(x for x in (sd["sido"], "" if gu == "세종시" else gu, a["u"], a["j"]) if x) if re.fullmatch(r"(산\s*)?\d+(-\d+)?", (a["j"] or "").strip())
                         else f"{sd['short']} {gu} {a['u']} {a['n']}".replace("  ", " ")),   # 지번 주소로 찾으면 그 단지만 (이름으로 찾으면 주변 상가·중개업소까지)
               "page_url": f"{site_url}/{sdir}/{APT_DIR}/{k}",   # 대표 주소는 .html 없이 (Cloudflare Pages 가 .html 주소를 이쪽으로 넘김)
               "seo_title": f"{dn} 실거래가 ({sd['short']} {gu} {a['u']}) | 옆집얼마",
               "seo_desc": f"{sd['short']} {gu} {a['u']} {dn} 아파트 매매·전월세 실거래가와 시세 흐름 — 2006년부터 평형별 거래 내역, 신고가, 거래량 | 옆집얼마"}
        r2 = os.environ.get("R2_OUT")   # R2 를 쓰면 거래 데이터는 따로 JSON 으로 (페이지는 가볍게)
        if r2:
            jd = os.path.join(r2, sdir, APT_DIR)
            os.makedirs(jd, exist_ok=True)
            with open(os.path.join(jd, f"{k}.json"), "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
            ctx["data"] = None
            ctx["data_url"] = f"{os.environ.get('R2_PUBLIC', 'https://data.nextdoorprice.com')}/{sdir}/{APT_DIR}/{k}.json?v={ctx['today']}"
        _RJ.append((os.path.join(out_dir, f"{k}.html"), ctx))   # 그리기는 모아서 나눠 (_rflush)
        if len(_RJ) >= 2000:
            _rflush()
        done.add(k)
        als = search_alias(dn, a["n"], a["u"], krows, bool(a.get("mem")))   # 검색 별칭 (국토부·K-apt·동 이름+이름)
        search.append([dn, f"{sd['short']} {gu} {a['u']}".strip(), f"{sdir}/{APT_DIR}/{k}.html", len(a["s"])] + ([als] if als else []))
        urls.append(ctx["page_url"])
    _rflush()
    # 주변 시세 (단지분석 탭): 시군구별 최근 1년 59·84타입 단지별 최고가 Top 5 → {시도}/near/{시군구코드}.json (apt/ 는 R2 로 가므로 밖에 둠)
    d1y, near = int(f"{now.year - 1}{now:%m%d}"), {}
    for k in done:
        a = apts[k]
        for t in a["s"]:
            if t[0] < d1y or not t[4]:
                continue
            ty = {59: "59", 84: "84"}.get(int(float(t[4])))
            if not ty:
                continue
            cur = near.setdefault(a["c"], {}).setdefault(ty, {}).get(k)
            if not cur or t[1] > cur[2]:
                hh, ym = PAGE_INFO.get(f"{sdir}/{k}") or (None, None)
                near[a["c"]][ty][k] = [a.get("dn2") or a["n"], a["u"] or "", t[1], str(t[0]), k, hh or 0, f"{ym[2:4]}.{ym[4:6]}" if ym and len(ym) >= 6 else ""]
    ndir = os.path.join(site, sdir, "near")
    os.makedirs(ndir, exist_ok=True)
    for c, by in near.items():
        out = {"g": (sd["codes"].get(c, "") or "").split()[-1] if sd["codes"].get(c) else ""}
        out.update({ty: sorted(v.values(), key=lambda r: -r[2])[:5] for ty, v in by.items()})
        with open(os.path.join(ndir, f"{c}.json"), "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    for k, to in alias.items():   # 합친 단지번호 → 대표 단지 페이지로 이동
        if to in done:
            with open(os.path.join(out_dir, f"{k}.html"), "w", encoding="utf-8") as f:
                f.write(f'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url={to}.html">'
                        f'<link rel="canonical" href="{to}.html"><script>location.replace("{to}.html")</script>')
            done.add(k)
    print(f"🏢 {sd['short']}: 단지 페이지 {len(done):,}개 (K-apt 정보 연결 포함) · 그리기 {_RSEC[0]:.0f}초 (누적)")
    al = {k: (to, apts[to]["n"]) for k, to in alias.items() if to in apts}
    al.update({to: (to, apts[to]["n"]) for k, to in alias.items() if to in apts})   # 대표 단지도 합친 이름으로
    return done, search, urls, moved, al
