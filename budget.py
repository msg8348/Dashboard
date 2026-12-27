"""나의 예산 — 대출 규제 기본값(RULES) + 예산 맞춤 추천용 단지 목록(site/bud/{시도}.json).

RULES 는 일반 무주택(또는 1주택 처분 조건) 시민 · 은행권 기준의 기본값이다. 정책이 바뀌면 여기만 고친다.
(26.11 기준 조사 초안: 금융위 6.27·10.15 대책, 스트레스 DSR, 지방세 — 화면에 '실제 한도는 은행 심사에 따라 다름' 안내)
"""
import json
import os
import statistics
from collections import defaultdict
from datetime import timedelta

RULES = {
    "asof": "26.11",
    "dsr": 40,                                   # 은행권 차주 DSR (%)
    "regions": {                                 # LTV(%) · 생애최초 LTV(%) · 스트레스 금리(%p) · 금액 상한 [[시가 이하(만원), 상한(만원)]...]
        "reg": {"name": "규제지역", "ltv": 40, "ltv1": 70, "stress": 3.0, "cap": [[150000, 60000], [250000, 40000], [10**9, 20000]]},
        "cap": {"name": "수도권 비규제", "ltv": 70, "ltv1": 70, "stress": 3.0, "cap": [[150000, 60000], [250000, 40000], [10**9, 20000]]},   # 10.15: 수도권·규제지역 구간 상한 (12.27)
        "local": {"name": "지방", "ltv": 70, "ltv1": 80, "stress": 0.75, "cap": []},
    },
    "acq_first_cut": 200,                        # 생애최초 취득세 감면 (만원, 12억 이하)
    "acq_first_max": 120000,
    "gift_ded": 5000,                            # 직계존속 증여재산공제 (만원, 10년 합산)
    "gift_ded_marry": 10000,                     # 혼인·출산 추가 공제
    "brands": ["래미안", "힐스테이트", "디에이치", "푸르지오", "써밋", "e편한세상", "이편한세상", "아크로", "자이",
               "더샵", "롯데캐슬", "르엘", "SK뷰", "SKVIEW", "에스케이뷰", "아이파크", "IPARK"],
}
SIDO_REGION = {"11": "reg", "41": "cap", "28": "cap"}   # 시도 기본 지역 구분 (서울 전역 규제, 경기·인천 수도권, 나머지 지방)
# 경기 규제지역 (25.10.15 12곳 + 26.7.1 화성 동탄구·용인 기흥구·구리) — 단지별 "rg": 1 → 화면이 규제지역 LTV 로 계산 (12.27)
REG41 = {"41290", "41210", "41450", "41430", "41310", "41131", "41133", "41135", "41111", "41115", "41117", "41173", "41463", "41465"}
DONGTAN = {"반송동", "석우동", "능동", "영천동", "청계동", "오산동", "목동", "산척동", "신동", "장지동", "송동", "중동", "방교동", "금곡동", "여울동"}   # 화성시(41590) 동탄구 법정동


def _ty(a):
    ai = int(a)
    return 59 if ai == 59 else 74 if 70 <= ai <= 77 else 84 if ai == 84 else 0


def build(site, sd, sdir, sale, cinfo, l2_of, l2_name, apt_pages, pcache, today, alias=None, midf=None, pre=None):
    alias = alias or {}
    """단지·평형별 예상가 = 최근 실거래 평균 → site/bud/{sdir}.json
    기간: 최근 1개월에 3건 이상이면 1개월, 아니면 2개월, 그래도 아니면 3개월 (3건 안 돼도 3개월).
    3개월에 거래가 아예 없으면 1건 나올 때까지 한 달씩 늘리되 최대 6개월 — 6개월 넘은 거래만 있으면 뺌 (12.26 운영자 지정)"""
    def mago(m):   # 오늘에서 m개월 전 날짜 (YYYYMMDD) — 달 끝 넘으면 그 달 말일
        y, mo = today.year, today.month - m
        while mo <= 0:
            y, mo = y - 1, mo + 12
        import calendar
        return f"{y:04d}{mo:02d}{min(today.day, calendar.monthrange(y, mo)[1]):02d}"
    d6 = "0"
    by, meta = defaultdict(list), {}
    for t in sale:
        s = t.get("s")
        if s in alias:   # 1·2·3단지를 합친 단지는 대표 단지로
            s = alias[s][0]
        if not s or s not in apt_pages or str(t["dt"]) < d6:
            continue
        ty = _ty(t["a"])
        if not ty:
            continue
        by[(s, ty)].append(t)
        if s not in meta:
            hh, ap = cinfo(t)
            yr = int(ap[:4]) if ap and str(ap)[:4].isdigit() else (int(t["by"]) if str(t.get("by", "")).isdigit() else 0)
            p = pcache.get(s) or {}
            sc = (p.get("as") or [p.get("sc")])[0]   # 배정 초등학교 우선, 없으면 가까운 초등학교
            meta[s] = {"n": alias.get(t.get("s"), (0, t["n"]))[1], "g": l2_name.get(l2_of.get(t.get("c")), (t.get("d") or "").split()[-1]), "d": t.get("u", ""),
                       "y": yr, "h": hh or 0, "sc": sc, "st": p.get("st"), "p": f"{sdir}/apt/{s}.html", "t": {},
                       "ac": p.get("ac"), "fd": p.get("fd"), "mt": p.get("mt"),
                       "lo": round(p["x"], 4) if p.get("x") else None, "la": round(p["y"], 4) if p.get("y") else None}   # 좌표 — 직주근접 거리
            c5 = str(t.get("c") or "")[:5]
            if sd["key"] == "41" and (c5 in REG41 or (c5 == "41590" and (t.get("u") or "").split()[-1:] and (t.get("u") or "").split()[-1] in DONGTAN)):
                meta[s]["rg"] = 1
            m = midf(p.get("mz"), meta[s]["g"]) if midf else None   # 학군: 갈 수 있는 중학교 중 특목·자사고 진학률이 가장 높은 곳
            if m and m.get("ms"):
                b = max(m["ms"], key=lambda x: x[3] + x[4] + x[5])
                meta[s]["sp"] = [b[0], round(b[3] + b[4] + b[5], 1), m.get("avg")]   # [중학교, 진학률 %, 시군구 평균 %]
    # 분양권 (12.27): 입주 전 분양권 페이지가 있는 단지 — 프리미엄 포함 최근 분양권 실거래 평균을 예상가로, 일반 단지와 같은 방식
    #   화면은 '분양권도 추천해 주세요'를 골랐을 때만 후보에 넣음 ("pr": 1, "mv": 입주 예정 YYYYMM)
    for t in pre or []:
        if t.get("x"):   # 해제된 거래
            continue
        ty = _ty(t["a"])
        if not ty:
            continue
        try:
            hh, mv, extra = cinfo(dict(t, src="pre"))
        except Exception:
            continue
        h = str((extra or {}).get("h") or "")
        if not h.startswith("pre/"):   # 분양권 페이지 없는 단지·입주 후 매매로 옮겨 간 단지는 뺌
            continue
        s = h
        by[(s, ty)].append(t)
        if s not in meta:
            mv = str(mv or "")
            p = pcache.get(f"pre:{h[4:]}") or {}
            ex = extra or {}
            sc = (p.get("as") or [p.get("sc")])[0] or ex.get("sc")
            meta[s] = {"n": t["n"], "g": l2_name.get(l2_of.get(t.get("c")), (t.get("d") or "").split()[-1]), "d": t.get("u", ""),
                       "y": int(mv[:4]) if mv[:4].isdigit() else 0, "mv": mv if len(mv) == 6 else "", "pr": 1,
                       "h": hh or 0, "sc": sc, "st": p.get("st") or ex.get("st"), "p": f"{sdir}/{h}.html", "t": {},
                       "ac": p.get("ac"), "fd": p.get("fd"), "mt": p.get("mt"),
                       "lo": round(p["x"], 4) if p.get("x") else None, "la": round(p["y"], 4) if p.get("y") else None}
            c5 = str(t.get("c") or "")[:5]
            if sd["key"] == "41" and (c5 in REG41 or (c5 == "41590" and (t.get("u") or "").split()[-1:] and (t.get("u") or "").split()[-1] in DONGTAN)):
                meta[s]["rg"] = 1
            m = midf(p.get("mz"), meta[s]["g"]) if midf and p.get("mz") else None
            if m and m.get("ms"):
                b = max(m["ms"], key=lambda x: x[3] + x[4] + x[5])
                meta[s]["sp"] = [b[0], round(b[3] + b[4] + b[5], 1), m.get("avg")]
    for (s, ty), ts in by.items():
        ts.sort(key=lambda x: -int(x["dt"]))
        m = 1
        while True:
            w = [x for x in ts if str(x["dt"]) >= mago(m)]
            if len(w) >= 3 or (m >= 3 and w) or m >= 6:
                break
            m += 1
        if not w:   # 6개월 넘은 거래만 있는 단지·타입은 추천에서 뺌 (12.26 운영자 지정)
            continue
        meta[s]["t"][str(ty)] = [round(statistics.mean(x["p"] for x in w)), len(w),
                                 [[str(x["dt"]), x["p"], x.get("f", "")] for x in w[:3]], m]   # [평균, 건수, 최근 3건, 기간(개월)]
    meta = {s: v for s, v in meta.items() if v["t"]}   # 남은 타입이 없는 단지는 뺌
    os.makedirs(os.path.join(site, "bud"), exist_ok=True)
    with open(os.path.join(site, "bud", f"{sdir}.json"), "w", encoding="utf-8") as f:
        json.dump({"g": [l["name"] for l in sd["l2"]] if len(sd["l2"]) > 1 else [], "a": list(meta.values()),
                   "region": SIDO_REGION.get(sd["key"], "local")}, f, ensure_ascii=False, separators=(",", ":"))
