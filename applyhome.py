"""청약홈 분양정보 (한국부동산원) — 분양권 카드용 입주예정월·공급세대수·주택형별 공급세대수.

공공데이터포털 '한국부동산원_청약홈 분양정보 조회 서비스' (odcloud)
    APT 분양정보 상세  : /getAPTLttotPblancDetail  (HOUSE_MANAGE_NO, HOUSE_NM, HSSPLY_ADRES, TOT_SUPLY_HSHLDCO, MVN_PREARNGE_YM …)
    APT 주택형별 상세  : /getAPTLttotPblancMdl     (HOUSE_MANAGE_NO, HOUSE_TY '084.9779A', SUPLY_HSHLDCO, SPSPLY_HSHLDCO …)

load(path, key) → [{id, name, addr, total, mvn, url(공고 페이지), builder, pbl(모집공고일),
                     types: [[전용면적, 세대수, 약식표기, 최고 분양가(만원), 전용면적(정밀)], ...]}]  (7일마다 다시 받음, 실패하면 저장본)
"""
import json
import os
import re
import time
from datetime import datetime

import requests

BASE = "https://api.odcloud.kr/api/ApplyhomeInfoDetailSvc/v1"
REFRESH_DAYS = 1   # 청약 일정(청약단지 메뉴) 때문에 매일
DIAG = {}   # 서비스별 첫 응답 요약 (전체 건수·항목·첫 줄·오류) — applyhome.json 에 같이 저장해 원인 확인용


def _pages(op, key, per=1000, max_pages=200, base=None, extra=None):
    page, out = 1, []
    base = base or BASE
    while page <= max_pages:
        r = None
        for attempt in range(3):
            try:
                r = requests.get(f"{base}/{op}", params=dict({"page": page, "perPage": per, "serviceKey": requests.utils.unquote(key),
                                                         "returnType": "JSON"}, **(extra or {})), timeout=(10, 90))
                if r.status_code == 200:
                    break
            except requests.RequestException:
                r = None
            time.sleep(3 * (attempt + 1))
        if r is None or r.status_code != 200:
            DIAG[op] = {"err": f"{getattr(r, 'status_code', '-')} {(r.text[:300] if r is not None else '')}"}
            raise RuntimeError(f"청약홈 {op} {page}쪽 실패: {getattr(r, 'status_code', '-')} {(r.text[:150] if r is not None else '')}")
        j = r.json()
        rows = j.get("data") or []
        if page == 1:
            DIAG[op] = {"total": j.get("totalCount"), "match": j.get("matchCount"), "keys": list(rows[0].keys()) if rows else [],
                        "row0": {k: str(v)[:40] for k, v in (rows[0].items() if rows else [])}}
            print(f"🏗️ 청약홈 {op}: 전체 {j.get('totalCount', '?')}건 · 항목 {list(rows[0].keys())[:14] if rows else '-'}")
        out += rows
        if not rows or page * per >= int(j.get("totalCount") or j.get("matchCount") or 0):
            break
        page += 1
    return out


def _num(v):
    try:
        return int(float(str(v).replace(",", "")))
    except (TypeError, ValueError):
        return 0


SCH = {   # 청약홈 접수 일정 필드
    "sp1": "SPSPLY_RCEPT_BGNDE", "sp2": "SPSPLY_RCEPT_ENDDE",
    "r1a": "GNRL_RNK1_CRSPAREA_RCPTDE", "r1b": "GNRL_RNK1_ETC_AREA_RCPTDE", "r2": "GNRL_RNK2_CRSPAREA_RCPTDE",
    "rc1": "RCEPT_BGNDE", "rc2": "RCEPT_ENDDE", "win": "PRZWNER_PRESNATN_DE",
    "ct1": "CNTRCT_CNCLS_BGNDE", "ct2": "CNTRCT_CNCLS_ENDDE",
}


def _d(v):
    """'2026-11-18' → '20261118'"""
    v = re.sub(r"\D", "", str(v or ""))[:8]
    return v if len(v) == 8 else ""


CMP = "https://api.odcloud.kr/api/ApplyhomeInfoCmpetRtSvc/v1"   # 청약 신청·당첨자 정보 (경쟁률 · 당첨 가점)


def _f(row, *names):
    """필드 이름이 서비스마다 조금씩 달라 후보 중 먼저 있는 값"""
    for n in names:
        if row.get(n) not in (None, ""):
            return row.get(n)
    return None


def competition(key, since):
    """{주택관리번호: {"c": {주택형: [1순위 해당지역 경쟁률, 접수 건수, 공급]}, "s": {주택형: [최저, 최고, 평균 가점]}}} — 실패해도 빈 값."""
    out = {}
    cond = {"cond[HOUSE_MANAGE_NO::GTE]": since}
    try:
        _pages("getAPTLttotPblancCmpet", key, base=CMP, extra=cond, max_pages=1, per=1)
    except Exception:   # 조건 검색을 지원하지 않으면 조건 없이 (최근 것부터 오는지 모르니 넉넉히)
        DIAG["cmp_probe"] = DIAG.get("getAPTLttotPblancCmpet")
        cond = {}
    try:
        for r in _pages("getAPTLttotPblancCmpet", key, base=CMP, extra=cond, max_pages=60):
            hid = str(r.get("HOUSE_MANAGE_NO") or "")
            ty = str(_f(r, "HOUSE_TY", "HOUSE_TY_NM") or "").strip()
            rank = str(_f(r, "SUBSCRPT_RANK_CODE", "RANK") or "")
            area = str(_f(r, "RESIDE_SENM", "RESIDE_SECD", "RESIDNT_PRIOR_SENM") or "")
            if not hid or not ty or rank not in ("1", "1순위", "01"):
                continue
            if area and not any(x in area for x in ("해당", "01", "1")):
                continue
            rate = str(_f(r, "CMPET_RATE", "CMPET_RT") or "")
            m = re.match(r"\s*\(?\s*([\d.]+)", rate.replace(",", ""))
            out.setdefault(hid, {"c": {}, "s": {}})["c"][ty] = [float(m.group(1)) if m else None, _num(_f(r, "REQ_CNT", "RCEPT_CO")), _num(_f(r, "SUPLY_HSHLDCO"))]
    except Exception as e:
        print(f"⚠️ 청약 경쟁률 받기 실패: {str(e)[:200]}")
    try:
        for r in _pages("getAptLttotPblancScore", key, base=CMP, extra=cond, max_pages=60):
            hid = str(r.get("HOUSE_MANAGE_NO") or "")
            ty = str(_f(r, "HOUSE_TY", "HOUSE_TY_NM") or "").strip()
            area = str(_f(r, "RESIDE_SENM", "RESIDE_SECD") or "")
            if not hid or not ty or (area and not any(x in area for x in ("해당", "01", "1"))):
                continue
            lo, hi, av = (_num(_f(r, a, b)) for a, b in (("LWET_SCORE", "MIN_SCORE"), ("TOP_SCORE", "MAX_SCORE"), ("AVRG_SCORE", "AVG_SCORE")))
            if lo or hi:
                out.setdefault(hid, {"c": {}, "s": {}})["s"][ty] = [lo, hi, av]
    except Exception as e:
        print(f"⚠️ 청약 당첨 가점 받기 실패: {str(e)[:200]}")
    print(f"🏆 청약 경쟁률 {sum(1 for v in out.values() if v['c'])}곳 · 당첨 가점 {sum(1 for v in out.values() if v['s'])}곳")
    return out


def fetch(key):
    det = _pages("getAPTLttotPblancDetail", key)
    mdl = _pages("getAPTLttotPblancMdl", key)
    types = {}
    for m in mdl:
        hid = str(m.get("HOUSE_MANAGE_NO") or "")
        ty = str(m.get("HOUSE_TY") or "")
        mt = re.match(r"\s*0*(\d+(?:\.\d+)?)", ty)
        if not hid or not mt:
            continue
        n = _num(m.get("SUPLY_HSHLDCO")) + _num(m.get("SPSPLY_HSHLDCO"))   # 일반공급 + 특별공급
        letter = re.sub(r"[^A-Za-z]", "", ty[mt.end():])
        # [전용면적, 세대수, 약식표기(84A · 글자가 없으면 99), 최고 분양가(만원), 전용면적(소수 넷째 자리), 특별공급 세대수, 공급면적]
        try:
            sup = float(m.get("SUPLY_AR") or 0)
        except (TypeError, ValueError):
            sup = 0
        types.setdefault(hid, []).append([round(float(mt.group(1)), 2), n, f"{int(float(mt.group(1)))}{letter.upper()}",
                                          _num(m.get("LTTOT_TOP_AMOUNT")), float(mt.group(1)), _num(m.get("SPSPLY_HSHLDCO")), sup])
    since = f"{datetime.now().year - 1}000000"   # 작년부터
    cmp = competition(key, since)
    out = []
    for d in det:
        hid = str(d.get("HOUSE_MANAGE_NO") or "")
        if not hid:
            continue
        out.append({"id": hid, "name": str(d.get("HOUSE_NM") or ""), "addr": str(d.get("HSSPLY_ADRES") or ""),
                    "total": _num(d.get("TOT_SUPLY_HSHLDCO")), "mvn": re.sub(r"\D", "", str(d.get("MVN_PREARNGE_YM") or ""))[:6],
                    "types": types.get(hid, []), "url": str(d.get("PBLANC_URL") or ""),
                    "builder": str(d.get("CNSTRCT_ENTRPS_NM") or "").strip(), "pbl": str(d.get("RCRIT_PBLANC_DE") or ""),
                    # 청약 일정 · 규제 (청약단지 메뉴)
                    "sch": {k: _d(d.get(f)) for k, f in SCH.items() if _d(d.get(f))},
                    "kind": str(d.get("HOUSE_DTL_SECD_NM") or ""), "hp": str(d.get("HMPG_ADRES") or ""),
                    "tel": str(d.get("MDHS_TELNO") or "").strip(),   # 모델하우스 전화
                    "reg": [x for x, f in (("투기과열지구", "SPECLT_RDN_EARTH_AT"), ("조정대상지역", "MDAT_TRGET_AREA_SECD"), ("분양가상한제", "PARCPRC_ULS_AT"))
                            if str(d.get(f) or "").upper() in ("Y", "1")],
                    "cmp": cmp.get(hid)})
    return out


def load(path, key, today=None):
    today = today or datetime.now()
    st = None
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            st = json.load(f)
    fresh = st and st.get("v") == 6 and (today.date() - datetime.strptime(st["date"], "%Y%m%d").date()).days < REFRESH_DAYS
    if fresh and not any((h.get("cmp") or {}).get("c") for h in st.get("houses", [])):
        fresh = False   # 경쟁률이 하나도 없으면(인증 실패 등) 하루 안 기다리고 다시 받기
    if fresh and not any(h.get("types") for h in st.get("houses", [])):
        fresh = False   # 주택형 정보가 하나도 없으면(청약홈 주택형 API 가 0건 준 날 · 12.29 자정) 다시 받기
    if key and not fresh:
        try:
            rows = fetch(key)
            old = {h["id"]: h.get("types") for h in (st or {}).get("houses", []) if h.get("types")}
            if rows and old and sum(1 for r in rows if r["types"]) < len(old) // 2:   # 주택형 API 가 비거나 크게 모자라면 저장본 주택형으로 채움
                for r in rows:
                    if not r["types"] and old.get(r["id"]):
                        r["types"] = old[r["id"]]
                print(f"⚠️ 청약홈 주택형 정보가 모자라 저장본으로 채움 ({len(old):,}곳)")
            if rows:
                st = {"v": 6, "date": today.strftime("%Y%m%d"), "houses": rows, "diag": DIAG}
                os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(st, f, ensure_ascii=False, separators=(",", ":"))
                print(f"🏗️ 청약홈 분양정보 {len(rows):,}개 단지 저장 (주택형 정보 {sum(1 for r in rows if r['types']):,}개)")
        except Exception as e:
            print(f"⚠️ 청약홈 분양정보 갱신 실패 — {'저장본' if st else '정보 없이'} 진행: {str(e)[:200]}")
    return (st or {}).get("houses", [])


def past_cmp(path, key, houses, today=None):
    """분양기록용 경쟁률·당첨 가점: 2020년부터 한 번 받아 두고(cmp_past.json), 매일 받는 최근 공고 값도 합쳐 계속 보관 →
    청약홈 정보에 경쟁률이 없는 지난 공고에 채움. 실패하면 다음 실행에서 다시."""
    st = {}
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                st = json.load(f)
        except Exception:
            st = {}
    keep, dirty = st.get("cmp") or {}, False
    if key and not st.get("v"):
        c = competition(key, "2020000000")
        if sum(1 for v in c.values() if v["c"]) > 500:
            keep.update(c); st["v"] = 1; dirty = True
    for h in houses:
        c = h.get("cmp") or {}
        if c.get("c") and keep.get(h["id"]) != c:
            keep[h["id"]] = c; dirty = True
        elif not c.get("c") and keep.get(h["id"]):
            h["cmp"] = keep[h["id"]]
    if dirty:
        st["cmp"], st["date"] = keep, (today or datetime.now()).strftime("%Y%m%d")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False, separators=(",", ":"))
    print(f"🏆 지난 청약 경쟁률 보관 {sum(1 for v in keep.values() if v.get('c')):,}곳")
    return houses


_OLD = None


def old_houses():
    """2020년 이전 청약 공고(청약홈 상세 화면에서 한 번 모은 것, tools/old_houses.json) — 매매·전월세 거래 타입 글자(84A …) 용."""
    global _OLD
    if _OLD is None:
        try:
            with open(os.path.join(os.path.dirname(__file__) or ".", "tools", "old_houses.json"), encoding="utf-8") as f:
                _OLD = [h for h in json.load(f) if any(t[2][-1:].isalpha() for t in h.get("types", []))]
            for h in _OLD:   # '해운대 센트럴 푸르지오 (부산)' → '해운대 센트럴 푸르지오' (옛 공고는 이름 끝에 지역을 붙인 경우가 많음)
                h["name"] = re.sub(r"\s*[(（][^)）]*[)）]\s*$", "", h["name"]).strip() or h["name"]
                h["name"] = re.sub(r"^(부산|대구|인천|광주|대전|울산|서울|세종|경기|강원|충북|충남|전북|전남|경북|경남|제주)\s+", "", h["name"])   # '부산 연지 꿈에그린' → '연지 꿈에그린'
        except Exception:
            _OLD = []
    return _OLD


_ALIAS = None


_LINK = None


def type_link(gu, name):
    """실거래 단지(시군구 마지막 이름·단지명) → 청약홈 주택관리번호 (tools/type_link.json — 이름이 달라 못 잇는 단지)."""
    global _LINK
    if _LINK is None:
        try:
            with open(os.path.join(os.path.dirname(__file__) or ".", "tools", "type_link.json"), encoding="utf-8") as f:
                _LINK = {k: v for k, v in json.load(f).items() if not k.startswith("_")}
        except Exception:
            _LINK = {}
    return _LINK.get(gu + "|" + re.sub(r"\s+", "", name or ""))


def gu_in(gu, addr):
    """시군구 이름이 공고 주소에 있나 — 세종은 실거래 '세종시', 공고 '세종특별자치시'."""
    return gu in addr or (gu == "세종시" and "세종" in addr)


def area_labels(pairs, area):
    """[(전용면적, 타입)] 중 거래 면적에 맞는 타입 집합 — 소수 넷째 자리까지 같은 것이 있으면 그것만 (84.9849 → 84A, 84.984 → 84B),
    없으면 ±0.006 (실거래가 84.98 처럼 둘째 자리까지만 오거나 공고 값과 끝자리가 조금 다를 때)."""
    a = float(area or 0)
    ex = {l for x, l in pairs if abs(x - a) < 0.00006}
    return ex or {l for x, l in pairs if abs(x - a) < 0.006}


def area_py(rows, area):
    """공고 주택형 [.., 전용면적(넷째 자리)=4, .., 공급면적=6] 중 거래 면적에 맞는 것의 평형.
    네이버 부동산과 같게 공급면적 ÷ 3.3 을 소수 첫째 자리로 맞춘 뒤 버림 (양정자이더샵 89.09㎡ → 27평, 101.44㎡ → 30평, 103.23㎡ → 31평).
    맞는 주택형이 여럿이어도 평형이 같으면 그 값, 다르거나 공급면적이 없으면 None."""
    a = float(area or 0)
    hit = [x for x in rows if len(x) > 6 and abs(x[4] - a) < 0.00006] or [x for x in rows if len(x) > 6 and abs(x[4] - a) < 0.006]
    pys = {int(round(x[6] / 3.3, 1)) for x in hit if x[6]}
    return pys.pop() if len(pys) == 1 and len(hit) == sum(1 for x in hit if x[6]) else None


_APTM = None


def apt_manual(gu, name):
    """직접 넣은 단지 정보 (tools/apt_manual.json) — K-apt 가 여러 지번을 한 줄로 묶었거나 공고·건축물대장으로 평형을 못 찾는 단지.
    {"hh": 세대수, "ad": "YYYYMM" 사용승인, "py": {전용면적: 평형}} 중 넣은 것만. 없으면 {}."""
    global _APTM
    if _APTM is None:
        try:
            with open(os.path.join(os.path.dirname(__file__) or ".", "tools", "apt_manual.json"), encoding="utf-8") as f:
                _APTM = {k: v for k, v in json.load(f).items() if not k.startswith("_")}
        except Exception:
            _APTM = {}
    return _APTM.get((gu or "") + "|" + re.sub(r"\s+", "", name or "")) or {}


def py_manual(gu, name, area):
    """직접 넣은 평형 (tools/apt_manual.json 의 py) — 넷째 자리까지 넣은 면적은 정확히, 둘째 자리까지면 ±0.006. 없으면 None."""
    a = float(area or 0)
    pys = {int(v) for x, v in (apt_manual(gu, name).get("py") or {}).items() if abs(float(x) - a) < (0.00006 if round(float(x), 2) != float(x) else 0.006)}
    return pys.pop() if len(pys) == 1 else None


_MANUAL = None


def type_manual(gu, name, area):
    """직접 넣은 타입 글자 (tools/type_manual.json) — 공고에 없는 조합원 타입 등. 없으면 ''."""
    global _MANUAL
    if _MANUAL is None:
        try:
            with open(os.path.join(os.path.dirname(__file__) or ".", "tools", "type_manual.json"), encoding="utf-8") as f:
                _MANUAL = {k: {float(a): l for a, l in v.items()} for k, v in json.load(f).items() if not k.startswith("_")}
        except Exception:
            _MANUAL = {}
    m = _MANUAL.get(gu + "|" + re.sub(r"\s+", "", name or ""))
    a = float(area or 0)
    # 넷째 자리까지 넣은 면적은 정확히 같을 때만 (남천자이 59.9884=59A2 ↔ 59.9902 는 다른 타입), 둘째 자리까지면 ±0.006
    labs = {l for x, l in (m or {}).items() if abs(x - a) < (0.00006 if round(x, 2) != x else 0.006)}
    return labs.pop() if len(labs) == 1 else ""


def name_alias(name):
    """실거래 단지명 → 분양 공고 때 이름 (브랜드가 바뀐 단지: 연지 꿈에그린 → 포레나부산초읍 등). tools/name_alias.json 에서 직접 넣음."""
    global _ALIAS
    if _ALIAS is None:
        try:
            with open(os.path.join(os.path.dirname(__file__) or ".", "tools", "name_alias.json"), encoding="utf-8") as f:
                _ALIAS = {re.sub(r"\s+", "", k): v for k, v in json.load(f).items() if not k.startswith("_")}
        except Exception:
            _ALIAS = {}
    return _ALIAS.get(re.sub(r"\s+", "", name or ""), name)

