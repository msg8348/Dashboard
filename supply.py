"""입주·미분양 메뉴 — 시도별 site/supply/{시도}.json

입주물량
  · 입주 완료: K-apt 단지 기본정보의 사용승인일·세대수 (아파트·주상복합, 관리 대상 단지라 소규모 단지는 빠질 수 있음)
  · 입주 예정: 청약홈 분양정보(APT)의 입주예정월·공급세대수 (이번 달 이후)
  · 적정 수요: 주민등록인구 × 0.5% (업계 관행 추정치)
미분양
  · KOSIS 국토교통부 '시·군·구별 미분양현황' (116 / DT_MLTM_2082, 매월)
인구
  · KOSIS 행정안전부 '행정구역(시군구)별 주민등록인구' (101 / DT_1B040A3, 총인구수 T20, 최근 달)

KOSIS 는 사흘마다 다시 받고(실패하면 저장본), 키는 로그에 남기지 않음.
"""
import json
import os
import time
from collections import defaultdict

import requests

import kapt
import regions

KB = "https://kosis.kr/openapi/"
UNSOLD = ("116", "DT_MLTM_2082")
POP = ("101", "DT_1B040A3")
UNSOLD_ITM = "13103871087T1"
UNSOLD_FROM = 2010
REFRESH_DAYS = 3
NEED = 0.005   # 적정 수요 = 인구 × 0.5%


def _kget(key, path, **q):
    """KOSIS 호출 (오류 메시지에 키가 섞이지 않게 예외를 감춤)"""
    q.update(apiKey=key, format="json", jsonVD="Y")
    msg = ""
    for a in range(5):
        try:
            r = requests.get(KB + path, params=q, timeout=(30, 120), headers={"User-Agent": "Mozilla/5.0"})
            if r.status_code == 200:
                j = r.json()
                if isinstance(j, dict) and j.get("err"):
                    msg = f"{j.get('err')} {j.get('errMsg', '')}"
                    if str(j.get("err")) == "30":   # 데이터 없음
                        return []
                else:
                    return j
            else:
                msg = f"HTTP {r.status_code}"
        except (requests.RequestException, ValueError) as e:
            msg = type(e).__name__
        time.sleep(5 * (a + 1))
    raise RuntimeError(f"KOSIS {path} 실패: {msg}")


def kosis_load(store, key, now):
    """{"ts", "u": {시도: {구·군 또는 '계': {yyyymm: 호}}}, "pop": {시도: 인구}, "gpop": {시도: {구·군: 인구}}, "pym"}"""
    path = os.path.join(store, "kosis.json")
    old = {}
    if os.path.exists(path):
        try:
            with open(path, encoding="utf-8") as f:
                old = json.load(f)
        except Exception:
            old = {}
    if not key or (old.get("ts", 0) > time.time() - REFRESH_DAYS * 86400 and old.get("u")):
        return old
    out = dict(old)
    ym = now.strftime("%Y%m")
    try:   # 미분양: 시도마다 전체 기간
        meta = _kget(key, "statisticsData.do", method="getMeta", type="ITM", orgId=UNSOLD[0], tblId=UNSOLD[1])
        sido_ids = [(m["ITM_ID"], m["ITM_NM"]) for m in meta if (m.get("OBJ_ID_SN") == "1" or str(m.get("ITM_ID", "")).startswith("13102871087A."))
                    and m.get("ITM_NM") not in ("전국", "계", "합계")]
        print("KOSIS 미분양 분류:", len(meta), "개 ·", [(m.get("OBJ_ID"), m.get("OBJ_ID_SN"), m.get("ITM_ID"), m.get("ITM_NM")) for m in meta[:4]])
        u = {}
        for cid, nm in sido_ids:   # 한 번에 4만 셀 제한 → 3년씩
            d = u.setdefault(regions.short(nm), {})
            for y0 in range(UNSOLD_FROM, now.year + 1, 3):
                rows = _kget(key, "Param/statisticsParameterData.do", method="getList", orgId=UNSOLD[0], tblId=UNSOLD[1],
                             itmId=UNSOLD_ITM, objL1=cid, objL2="ALL", prdSe="M", startPrdDe=f"{y0}01", endPrdDe=min(ym, f"{y0 + 2}12"))
                for r in rows:
                    try:
                        d.setdefault(r.get("C2_NM") or "계", {})[r["PRD_DE"]] = int(float(r["DT"]))
                    except (KeyError, TypeError, ValueError):
                        pass
                time.sleep(0.3)
        if u:
            out["u"], out["ts"] = u, time.time()   # 실패하면 다음 실행에 다시 시도
        print(f"KOSIS 미분양: 시도 {len(u)}곳 · 최근 {max((m for d in u.values() for m in d.get('계', {})), default='-')}")
    except Exception as e:
        print(f"⚠ KOSIS 미분양 실패(저장본 사용): {e}")
    try:   # 인구: 최근 달
        rows = _kget(key, "Param/statisticsParameterData.do", method="getList", orgId=POP[0], tblId=POP[1],
                     itmId="T20", objL1="ALL", prdSe="M", newEstPrdCnt="1")
        pop, gpop, names = {}, defaultdict(dict), {}
        for r in rows:
            c, n = str(r.get("C1") or ""), (r.get("C1_NM") or "").strip()
            if len(c) == 2:
                names[c] = regions.short(n)
        cities = {str(r.get("C1"))[:4] for r in rows if len(str(r.get("C1") or "")) == 5 and str(r.get("C1")).endswith("0")
                  and (r.get("C1_NM") or "").strip().endswith("시")}
        for r in rows:
            c, n = str(r.get("C1") or ""), (r.get("C1_NM") or "").strip()
            try:
                v = int(float(r["DT"]))
            except (KeyError, TypeError, ValueError):
                continue
            if len(c) == 2:
                pop[names[c]] = v
            elif len(c) == 5 and names.get(c[:2]) and v and not (c[:4] in cities and not c.endswith("0")):   # 일반구는 시에 합침
                gpop[names[c[:2]]][n] = v
        if pop:
            out["pop"], out["gpop"], out["pym"] = pop, dict(gpop), (rows[0].get("PRD_DE") if rows else "")
        print(f"KOSIS 인구: 시도 {len(pop)}곳 ({out.get('pym')})")
    except Exception as e:
        print(f"⚠ KOSIS 인구 실패(저장본 사용): {e}")
    os.makedirs(store, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))
    return out


def _knames(sd):
    """KOSIS 시도 이름 (전남광주 통합 → 광주·전남 합산)"""
    return ["광주", "전남", "광주전남"] if sd["short"] == "광주전남" else [sd["short"]]   # 26년 7월부터 통합 이름


# 행정구역 개편 전 이름 → 지금 이름 (미분양 시계열 이어 붙이기)
RENAMED = {"인천": {"남구": "미추홀구"}, "경기": {"여주군": "여주시"}, "충남": {"당진군": "당진시"},
           "충북": {"청원군": "청주시"}, "경남": {"마산시": "창원시", "진해시": "창원시"}}


def _gu(word, metro=True):
    """구·군·시 이름 (도 지역 K-apt '용인기흥구' → '용인시')"""
    if not word or word[-1] not in "구군시":
        return ""
    if not metro and word[-1] == "구" and len(word) >= 4:
        return word[:2] + "시"
    return word


def build(site, store, key, sidos, houses, now, pre_pages=(), sub_ids=None):
    """site/supply/{시도}.json 쓰고 [[이름, 시도 폴더]] 반환. 입주 예정 단지 링크: 분양권 페이지 → 없으면 청약홈 모집공고"""
    ks = kosis_load(store, key, now)
    rows = kapt.load()
    ym = now.strftime("%Y%m")
    os.makedirs(os.path.join(site, "supply"), exist_ok=True)
    out, alld = [], []
    for sd in sidos:
        sdir = regions.sido_slug(sd["short"])
        kn = _knames(sd)
        y = defaultdict(lambda: [0, 0])                # 연도: [입주 완료, 입주 예정]
        gy = defaultdict(lambda: defaultdict(lambda: [0, 0]))
        for r in rows:   # 입주 완료 (K-apt 사용승인)
            if r["sido"] != sd["sido"] or not kapt.is_apartment(r):
                continue
            ad = (r.get("approval_date") or "")[:6]
            if len(ad) < 4 or not ad[:4].isdigit() or not r["households"] or ad > ym:
                continue
            yr = int(ad[:4])
            g = _gu((r.get("sigungu") or "").split()[0] if r.get("sigungu") else "", sd["metro"]) or sd["short"]
            y[yr][0] += r["households"]
            gy[g][yr][0] += r["households"]
        plan, seen = [], set()
        for h in houses or ():   # 입주 예정 (청약홈)
            w = (h.get("addr") or "").split()
            mv = h.get("mvn") or ""
            if len(w) < 2 or len(mv) != 6 or mv < ym or not h.get("total"):
                continue
            if regions.short(w[0]) not in kn and regions.short(w[0]) != sd["short"]:
                continue
            k = (h.get("name"), mv)
            if k in seen:
                continue
            seen.add(k)
            g = _gu(w[1]) or sd["short"]
            yr = int(mv[:4])
            y[yr][1] += h["total"]
            gy[g][yr][1] += h["total"]
            dong = next((x for x in w[2:] if x[-1] in "동리가읍면" and not x[0].isdigit()), "")
            link = f"{sdir}/pre/{h['id']}.html" if h.get("id") in pre_pages else f"sub.html?s={sub_ids[h['id']]}#{h['id']}" if h.get("id") in (sub_ids or {}) else (h.get("url") or "")   # 분양권 페이지 → 청약 상세 → 청약홈 공고
            plan.append([h.get("name") or "", " ".join(x for x in (g if g != sd["short"] else "", dong) if x), mv, h["total"], link])
        plan.sort(key=lambda r: (r[2], -r[3]))
        pop = sum((ks.get("pop") or {}).get(n, 0) for n in kn)
        gpop = {}
        for n in kn:
            gpop.update((ks.get("gpop") or {}).get(n, {}))
        # 미분양: 월 목록 + 계·구군 배열
        us = [(ks.get("u") or {}).get(n, {}) for n in kn]
        months = sorted({m for d in us for m in d.get("계", {})})
        ut = [sum(d.get("계", {}).get(m, 0) for d in us) for m in months]
        ug = {}
        rn = {}
        for n in kn:
            rn.update(RENAMED.get(n, {}))
        for d in us:
            for g, s in d.items():
                if g != "계" and any(s.values()):
                    a = ug.setdefault(rn.get(g, g), [0] * len(months))
                    for i, m in enumerate(months):
                        a[i] += s.get(m, 0)
        if not y and not months:
            continue
        yrs = sorted(y)
        data = {"n": "전남광주" if sd["short"] == "광주전남" else sd["short"], "pop": pop, "need": round(pop * NEED), "pym": ks.get("pym", ""),
                "ys": yrs, "y": [y[k] for k in yrs],
                "g": {g: {"y": sorted(v), "v": [v[k] for k in sorted(v)], "need": round(gpop.get(g, 0) * NEED)} for g, v in gy.items() if g != sd["short"]},
                "plan": plan, "um": months, "ut": ut, "ug": ug, "ym": ym}
        with open(os.path.join(site, "supply", f"{sdir}.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        out.append([data["n"], sdir])
        alld.append(data)
    if alld:   # 전국: 시도 합계 (구·군 자리에 시도)
        ty = defaultdict(lambda: [0, 0])
        for d in alld:
            for yr, v in zip(d["ys"], d["y"]):
                ty[yr][0] += v[0]
                ty[yr][1] += v[1]
        months = sorted({m for d in alld for m in d["um"]})
        ug = {}
        for d in alld:
            mi = dict(zip(d["um"], d["ut"]))
            if any(mi.values()):
                ug[d["n"]] = [mi.get(m, 0) for m in months]
        pop = (ks.get("pop") or {}).get("전국") or sum(d["pop"] for d in alld)
        plan = sorted(([r[0], f"{d['n']} {r[1]}".strip(), r[2], r[3], r[4]] for d in alld for r in d["plan"]), key=lambda r: (r[2], -r[3]))
        yrs = sorted(ty)
        data = {"n": "전국", "pop": pop, "need": round(pop * NEED), "pym": ks.get("pym", ""), "ys": yrs, "y": [ty[k] for k in yrs],
                "g": {d["n"]: {"y": d["ys"], "v": d["y"], "need": d["need"]} for d in alld}, "plan": plan,
                "um": months, "ut": [sum(v[i] for v in ug.values()) for i in range(len(months))], "ug": ug, "ym": ym, "nat": 1}
        with open(os.path.join(site, "supply", "all.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        out.insert(0, ["전국", "all"])
    print(f"입주·미분양: 시도 {len(out)}곳")
    return out
