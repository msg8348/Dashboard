"""학군: 학교알리미 공시 — 중학교 졸업생 진로(특목고 진학) · 초등학교 학생 수·학급당 학생·교사 1인당 학생.

공식 OpenAPI(openApi.do)는 졸업생 진로(52)가 '데이터 없음'으로만 와서, 학교알리미 '공개용 데이터' 화면이 쓰는
openData.do 를 본인 인증키(SCHOOLINFO_API_KEY)로 부른다. 한 번에 전국 학교가 온다 (LCTNSCCODE=0).
저장본(store/school.json)은 7일마다 새로 받고, 실패하면 저장본을 쓴다.
"""
import json
import os
import re
import time
from datetime import datetime

import requests

URL = "https://www.schoolinfo.go.kr/openData.do"
H = {"User-Agent": "Mozilla/5.0"}
KEEP_DAYS = 7
# 졸업생 진로(52) 칼럼 — 학교알리미 센텀중 공시 화면과 맞춰 확인 (TOTAL13 무직·미상, TOTAL14 대안교육)
MID = ("TOTAL2", "TOTAL3", "TOTAL4", "TOTAL5", "TOTAL6", "TOTAL7", "TOTAL8", "TOTAL9", "TOTAL10", "TOTAL11")
#       졸업자    일반고    특성화고   과학고    외고·국제  예고·체고  마이스터   자사고    자공고     기타(영재학교 등)
SELECT = re.compile(r"국제중|예술중|예원학교|체육중|선화")   # 전국·광역 단위로 뽑는 중학교 (배정 학교와 따로 표시)


def _n(v):
    try:
        return int(float(v or 0))
    except (TypeError, ValueError):
        return 0


def _f(v):
    try:
        return round(float(v or 0), 1)
    except (TypeError, ValueError):
        return 0


def _call(key, api, knd, yr):
    """전국 목록 (실패하면 None — 사유만 출력, 키는 찍지 않음)."""
    for i in range(3):
        try:
            j = requests.post(URL, data={"APIKEY": key, "APITYPE": api, "DEPTHNO": "0", "SCHULKNDCODE": knd,
                                         "PBANYR": str(yr), "LCTNSCCODE": "0"}, headers=H, timeout=180).json()
        except Exception as e:
            print(f"   학교알리미 {api}/{knd}/{yr}: {type(e).__name__}")
            time.sleep(5 * (i + 1))
            continue
        if j.get("resultCode") == "success":
            return j.get("list") or []
        print(f"   학교알리미 {api}/{knd}/{yr}: {j.get('resultMsg')}")
        return None
    return None


def _addr(x):
    a = (x.get("ADRCD_NM") or "").split()
    return (a[0] if a else ""), " ".join(a[1:2])


def _latest(key, api, knd, now):
    """가장 최근 공시 연도의 목록 (올해 → 작년)."""
    for yr in (now.year, now.year - 1):
        rows = _call(key, api, knd, yr)
        if rows:
            return yr, rows
    return None, None


def fetch(key, now):
    if not key:
        return None
    out = {"t": now.strftime("%Y%m%d")}
    yr, rows = _latest(key, "52", "03", now)   # 중학교 졸업생 진로
    if not rows:
        return None
    prev = _call(key, "52", "03", yr - 1) or []
    pv = {x.get("SCHUL_CODE"): [_n(x.get(c)) for c in ("TOTAL2", "TOTAL5", "TOTAL6", "TOTAL9")] for x in prev}
    mid = []
    for x in rows:
        v = [_n(x.get(c)) for c in MID]
        if not v[0] or x.get("PBAN_EXCP_YN") == "Y":
            continue
        sido, gu = _addr(x)
        mid.append([x.get("SCHUL_CODE"), x.get("SCHUL_NM"), sido, gu, x.get("FOND_SC_CODE") or ""] + v + [pv.get(x.get("SCHUL_CODE"))])
    out["mid"] = {"y": yr, "rows": mid}

    ey, erows = _latest(key, "09", "02", now)   # 초등학교 학년별·학급별 학생 수
    if erows:
        hist = {}
        for y in (ey - 1, ey - 2):
            for x in _call(key, "09", "02", y) or []:
                hist.setdefault(x.get("SCHUL_CODE"), {})[y] = _n(x.get("COL_S_SUM"))
        ele = []
        for x in erows:
            st = _n(x.get("COL_S_SUM"))
            if not st or x.get("PBAN_EXCP_YN") == "Y":
                continue
            sido, gu = _addr(x)
            h = hist.get(x.get("SCHUL_CODE"), {})
            ele.append([x.get("SCHUL_CODE"), x.get("SCHUL_NM"), sido, gu, x.get("FOND_SC_CODE") or "",
                        [h.get(ey - 2) or 0, h.get(ey - 1) or 0, st], _n(x.get("COL_C_SUM")), _f(x.get("COL_SUM")),
                        _n(x.get("TEACH_CNT")), _f(x.get("TEACH_CAL"))])
        out["ele"] = {"y": ey, "rows": ele}
    return out


def load(store, key, now):
    p = os.path.join(store, "school.json")
    st = None
    if os.path.exists(p):
        with open(p, encoding="utf-8") as f:
            st = json.load(f)
    if st and (now.replace(tzinfo=None) - datetime.strptime(st["t"], "%Y%m%d")).days < KEEP_DAYS and st.get("ele"):   # now 은 KST(시간대 있음)
        return st
    new = fetch(key, now)
    if new and (new.get("ele") or not (st or {}).get("ele")):
        if not new.get("ele") and st:
            new["ele"] = st.get("ele")
        os.makedirs(store, exist_ok=True)
        with open(p, "w", encoding="utf-8") as f:
            json.dump(new, f, ensure_ascii=False, separators=(",", ":"))
        print(f"🏫 학교알리미: 중학교 {len(new['mid']['rows'])}곳({new['mid']['y']}) · 초등학교 {len((new.get('ele') or {}).get('rows') or [])}곳")
        return new
    if st:
        print("🏫 학교알리미: 새로 받지 못해 저장본 사용")
    return st


def short(name):
    """'남천초등학교' → '남천초' (통학구역 이름과 맞춤)."""
    return re.sub(r"초등학교$", "초", re.sub(r"중학교$", "중", name or ""))


def sido_match(tok, sd):
    """학교알리미 주소 첫 단어 ↔ 사이트 시도 (짧은 이름으로 맞춤: 경상남도→경남, 전남광주통합특별시→광주전남)."""
    import regions
    return bool(tok) and (tok == sd["sido"] or regions.short(tok) == sd["short"])


def pages(st, sidos, sido_slug, apts_by):
    """시도별 학군 데이터 {폴더: {...}}. apts_by[폴더][학교 짧은 이름] = [[단지, 주소, 세대수], ...] (통학구역 배정)."""
    out = {}
    if not st:
        return out
    for sd in sidos:
        sdir = sido_slug(sd["short"])
        mid = [r[1:] for r in st["mid"]["rows"] if sido_match(r[2], sd)]
        ele = [r[1:] for r in (st.get("ele") or {}).get("rows", []) if sido_match(r[2], sd)]
        if not mid and not ele:
            continue
        ap = apts_by.get(sdir, {})
        for r in mid:
            r.append(1 if SELECT.search(r[0]) else 0)
        for r in ele:
            r.append(ap.get(short(r[0]), [])[:40])
        out[sdir] = {"name": sd["short"], "my": st["mid"]["y"], "ey": (st.get("ele") or {}).get("y"), "mid": mid, "ele": ele}
    return out


def mid_index(st, sd):
    """시도 중학교 진로 색인: 이름 → 행, 시군구 → [졸업생, 특목·자사 진학] (단지분석 '중학교 진학실적')."""
    rows = [r for r in ((st or {}).get("mid") or {}).get("rows", []) if sido_match(r[2], sd)]
    if not rows:
        return None
    gu = {}
    for r in rows:
        g = gu.setdefault(r[3], [0, 0])
        g[0] += r[5]
        g[1] += r[8] + r[9] + r[12]
    return {"by": {r[1].replace(" ", ""): r for r in rows}, "gu": gu, "y": st["mid"]["y"]}


def mid_card(ix, mz, gu):
    """poi 'mz'(구역·중학교) + 진로 → {n 구역, t 학구|학교군, ms [[이름, 도보분, 졸업, 과학%, 외고·국제%, 자사%]], g 시군구, avg %, y 공시연도}."""
    if not ix or not mz or not mz.get("ms"):
        return None
    ms = []
    for nm, w in mz["ms"]:
        r = ix["by"].get(nm.replace(" ", ""))
        if not r or not r[5]:
            continue
        ms.append([short(r[1]), w, r[5]] + [round(v / r[5] * 100, 1) for v in (r[8], r[9], r[12])])
    if not ms:
        return None
    g = (gu or "").split()[0] if gu else ""
    a = ix["gu"].get(g)
    zn = re.sub(r"\s+", " ", mz.get("n") or "").strip()
    t = "학구" if re.search(r"학구\)?$", zn) else "학교군"   # '○○중학구'만 한 학교 배정 ('9학군'·'1구역' 등은 학교군)
    return {"n": zn, "t": t, "ms": ms, "g": g, "y": ix["y"],
            "avg": round(a[1] / a[0] * 100, 1) if a and a[0] else None,
            "mx": max(15, max(m[3] + m[4] + m[5] for m in ms))}
