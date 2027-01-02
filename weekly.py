"""주간변동률 메뉴 — 한국부동산원 전국주택가격동향(주간) 아파트 매매·전세가격지수 → site/weekly.json

R-ONE 부동산통계정보시스템 Open API (인증키: 환경변수 REB_API_KEY)
    통계표 목록  : /SttsApiTbl.do      → 이름에 '주간'·'아파트'·'매매가격지수'/'전세가격지수' 가 들어간 통계표를 찾음
    통계표 자료  : /SttsApiTblData.do  → 지역(CLS_FULLNM)·시점(WRTTIME_IDTFR_ID)·값(DTA_VAL)
지수로 이번 주 변동률(전주 대비)과 연초 대비 누적 변동률을 계산한다.
키가 없거나 받기에 실패하면 저장본(store/weekly.json)을 쓰고, 그것도 없으면 빈 화면(준비 중).
응답 모양이 예상과 다를 수 있어 서비스별 첫 응답 요약(diag)을 저장본에 함께 남긴다.
"""
import json
import os
import re
import time
from collections import defaultdict
from datetime import datetime

import requests

BASE = "https://www.reb.or.kr/r-one/openapi"
KEY = os.environ.get("REB_API_KEY", "")
DIAG = {}
NAT = ("전국", "수도권", "지방")


def _get(op, **params):
    r = None
    for i in range(4):   # 한국부동산원 서버가 가끔 느려서 다시 시도
        try:
            r = requests.get(f"{BASE}/{op}", params=dict({"KEY": KEY, "Type": "json"}, **params), timeout=(15, 120))
            break
        except requests.RequestException:
            if i == 3:
                raise
            time.sleep(5 * (i + 1))
    j = r.json()
    body = j.get(op.replace(".do", "")) or []
    head = next((b["head"] for b in body if "head" in b), [])
    rows = next((b["row"] for b in body if "row" in b), [])
    total = next((h.get("list_total_count") for h in head if isinstance(h, dict) and "list_total_count" in h), 0)
    if op not in DIAG:
        DIAG[op] = {"status": r.status_code, "keys": list(j.keys())[:5], "total": total,
                    "row0": {k: str(v)[:40] for k, v in (rows[0].items() if rows else [])},
                    "raw": r.text[:300] if not rows else ""}
    return rows, int(total or 0)


def _find_tables():
    """주간(DTACYCLE_CD=WK) 통계표 중 '매매가격지수'·'전세가격지수' — 이름에 '아파트'가 있으면 그쪽을 먼저."""
    rows, total = _get("SttsApiTbl.do", pIndex=1, pSize=1000)
    wk = [r for r in rows if str(r.get("DTACYCLE_CD", "")).upper() == "WK" or "(주)" in str(r.get("STATBL_NM", ""))]
    DIAG["wk_tables"] = [f"{r.get('STATBL_ID')} {r.get('STATBL_NM')}" for r in wk][:60]
    found = {}
    for k, w in (("s", "매매가격지수"), ("j", "전세가격지수")):
        cand = [r for r in wk if w in str(r.get("STATBL_NM", "")).replace(" ", "")]
        cand.sort(key=lambda r: (0 if "아파트" in str(r.get("STATBL_NM", "")) else 1, len(str(r.get("STATBL_NM", "")))))
        if cand:
            found[k] = (cand[0].get("STATBL_ID"), cand[0].get("STATBL_NM"))
    DIAG["tables"] = {k: v[1] for k, v in found.items()}
    return {k: v[0] for k, v in found.items()}


def _rows_at(tid, wk):
    """그 주(YYYYWW) 자료만 — 시점 조건으로 몇백 줄만 받음."""
    rows, _ = _get("SttsApiTblData.do", STATBL_ID=tid, DTACYCLE_CD="WK", WRTTIME_IDTFR_ID=wk, pIndex=1, pSize=1000)
    return [r for r in rows if str(r.get("WRTTIME_IDTFR_ID") or "") == wk]


def _series(tid, year, last=""):
    """{지역 전체이름: {시점: 지수}} — 최신 주 · 그 전 주 · 작년 마지막 주 세 시점만 받음.
    (전체 17만 줄을 쪽마다 받으면 한국부동산원 서버가 끊겨서, 시점을 지정해 필요한 주만)"""
    from datetime import date, timedelta
    out = defaultdict(dict)

    def put(rows):
        for r in rows:
            try:
                v = float(r.get("DTA_VAL"))
            except (TypeError, ValueError):
                continue
            out[str(r.get("CLS_FULLNM") or r.get("CLS_NM") or "")][str(r.get("WRTTIME_IDTFR_ID"))] = v
    wk = lambda d: f"{d.isocalendar()[0]}{d.isocalendar()[1]:02d}"
    d, latest = date.today(), None
    if last:   # 저장된 마지막 주의 다음 번호부터 차례로 (2027: 한국부동산원이 12.28 주를 202701 로 적어 ISO 주 번호와 한 주씩 어긋남 · 1.2)
        nxt, got, prev = last, None, None
        for _ in range(3):
            y, w = int(nxt[:4]), int(nxt[4:])
            cand = [f"{y}{w + 1:02d}"] + ([f"{y + 1}01"] if w >= 52 else [])
            hit = None
            for c in cand:
                rows = _rows_at(tid, c)
                if rows:
                    hit = c
                    put(rows)
                    break
            if not hit:
                break
            prev, got, nxt = got, hit, hit
        if got:
            put(_rows_at(tid, prev or last))
            latest_id = got
        else:
            put(_rows_at(tid, last))
            latest_id = last
        dec_rows = None
        for c in ([f"{year - 1}53", f"{year - 1}52"] if latest_id[:4] == str(year) else []):   # 작년 마지막 주 (연초 대비)
            dec_rows = _rows_at(tid, c)
            if dec_rows:
                put(dec_rows)
                break
        if got or out:
            DIAG["series"] = {"latest": latest_id, "regions": len(out), "by": "next-id"}
            return out
    for _ in range(4):   # 이번 주 자료가 아직 없으면 한 주씩 앞으로
        rows = _rows_at(tid, wk(d))
        if not rows and d.isocalendar()[1] == 53:   # 53주가 있는 해(2026): 한국부동산원이 마지막 주를 다음 해 1주로 적었을 수도 (1.2)
            rows = _rows_at(tid, f"{d.isocalendar()[0] + 1}01")
            if rows:
                DIAG["w53"] = f"{wk(d)} 없음 → {d.isocalendar()[0] + 1}01 로 받음"
        if rows:
            latest = d
            put(rows)
            break
        d -= timedelta(days=7)
    if latest is None:
        DIAG["series"] = "최근 4주 자료 없음 — 시점 조건이 안 먹는 듯"
        return out
    put(_rows_at(tid, wk(latest - timedelta(days=7))))
    dec = date(year - 1, 12, 28)   # 작년 마지막 주 (12/28 은 항상 그해 마지막 ISO 주)
    for _ in range(3):
        rows = _rows_at(tid, wk(dec))
        if rows:
            put(rows)
            break
        dec -= timedelta(days=7)
    DIAG["series"] = {"latest": wk(latest), "regions": len(out)}
    return out


HW = 260   # '연속' 탭: 지난 5년(260주 · 12.31 3년→5년) 주간 지수를 저장본에 쌓아 몇 주째 오르는지·내리는지 셈 (12.31)


def _wk(d):
    return f"{d.isocalendar()[0]}{d.isocalendar()[1]:02d}"


def _backfill(tid, hist, miss, budget):
    """저장본에 없는 지난 주들을 최신 주부터 거꾸로 한 주씩 받아 hist({지역: {주: 지수}})에 채움.
    한국부동산원 서버가 느려서 실행마다 budget 초까지만 — 다 채울 때까지 며칠에 걸쳐 이어 받음. 자료 없는 주는 miss 에 적어 다시 안 물음."""
    from datetime import date, timedelta
    have = {w for d in hist.values() for w in d}
    if not have:
        return 0, False
    last = max(have)
    y, w = int(last[:4]), int(last[4:])
    base = date.fromisocalendar(y, w, 4)
    t0, n = time.time(), 0
    for i in range(1, HW + 1):
        wk = _wk(base - timedelta(days=7 * i))
        if wk in have or wk in miss:
            continue
        if time.time() - t0 > budget:
            return n, False
        rows = None
        for k in range(3):   # 서버가 가끔 끊김 — 같은 주를 두 번 더 물어보고, 그래도 안 되면 다음 실행에
            try:
                rows = _rows_at(tid, wk)
                break
            except Exception:
                time.sleep(5 * (k + 1))
        if rows is None:
            return n, False
        n += 1
        if not rows:
            miss.append(wk)
            continue
        for r in rows:
            try:
                v = float(r.get("DTA_VAL"))
            except (TypeError, ValueError):
                continue
            hist.setdefault(str(r.get("CLS_FULLNM") or r.get("CLS_NM") or ""), {})[wk] = v
    return n, True


def _streak(d):
    """주별 지수 → (방향 +1/-1/0, 연속 주 수, 저장 기간 끝까지 이어졌는지). 보합(소수 둘째 자리 0.00)이면 끊김 (12.31 사용자) — 이번 주가 보합이면 순위에서 빠짐."""
    ts = sorted(d)
    ch = [round((d[b] / d[a] - 1) * 100, 2) for a, b in zip(ts, ts[1:]) if d[a]]
    if not ch or ch[-1] == 0:
        return 0, 0, False
    sgn = 1 if ch[-1] > 0 else -1
    n = 0
    for c in reversed(ch):
        if c * sgn <= 0:
            break
        n += 1
    return sgn, n, n == len(ch)


def _ybase(series, last):
    """올해 누적의 기준 주 (작년 마지막 주 · 'YYYYWW')"""
    ws = {t for d in series.values() for t in d if t[:4] < str(last)[:4]}
    return max(ws) if ws else ""


def _summarize(series, year):
    def chg(d):
        ts = sorted(d)
        if len(ts) < 2:
            return None, None, None
        now, prev = d[ts[-1]], d[ts[-2]]
        base = [t for t in ts if t[:4] < ts[-1][:4]]   # 올해 = 자료 기준 주의 해 (1.1: 새해 첫날 '올해 0.0%' 고침)
        ytd = (now / d[base[-1]] - 1) * 100 if base else None
        return ts[-1], (now / prev - 1) * 100, ytd
    nat, sido, sub, flat = {}, {}, defaultdict(list), []
    sidoy, suby, base_t = {}, defaultdict(list), ""   # 올해 누적 (지역별 탭 '올해' · 1.1)
    last = ""
    rows = []
    for full, d in series.items():
        t, w, y = chg(d)
        parts = [x for x in re.split(r"\s*>\s*", full or "") if x and x != "None"]
        if w is None or not parts:
            continue
        last = max(last, t)
        rows.append((parts, round(w, 2), round(y, 2) if y is not None else None, _streak(d)))
    parents = {p for parts, *_ in rows for p in parts[:-1]}   # 다른 지역의 상위(예: 수원시)면 잎이 아님
    stk = []
    for parts, w, y, sk in rows:
        name = parts[-1]
        if len(parts) == 1 and name == "지방권":
            name = "지방"
        if name in NAT and len(parts) == 1:
            nat[name] = w
            continue
        if len(parts) == 1 and re.search(r"(대광역시|개도|권)$", name):   # 5대광역시 · 8개도 같은 묶음은 뺌
            continue
        rest = [x for x in parts if x not in NAT]
        if not rest:
            continue
        sd = rest[0]
        if len(rest) == 1:
            sido[sd] = w
            if y is not None:
                sidoy[sd] = y
            continue
        if re.search(r"(권|지역)$", name) or name in parents:   # 권역 묶음·상위 시는 빼고 맨 아래 시군구만
            continue
        par = rest[-2]
        if sd == "서울":
            lab = name
        elif par.endswith("시") and par != sd and name.endswith("구"):
            lab = f"{par[:-1]} {name}"            # 수원 영통구
        elif sd == "전남광주" and name.endswith("구"):
            lab = f"광주 {name}"                   # 광주 북구 (전남광주 통합특별시의 옛 광주 구)
        elif sd in ("부산", "대구", "인천", "광주", "대전", "울산"):
            lab = f"{sd} {name}"                   # 부산 강서구
        else:
            lab = name[:-1] if name.endswith("시") and len(name) > 2 else name   # 광명 · 익산 · 군은 그대로
        sub[sd].append([lab.replace(f"{sd} ", ""), w])
        if y is not None:
            suby[sd].append([lab.replace(f"{sd} ", ""), y])   # 지도 칸 이름 (경기: 수원 영통구 · 광명)
        lab = f"{sd} {lab}" if sd in ("서울", "경기") else lab   # 순위·연속 목록: 서울 구·경기 시만 앞에 '서울'·'경기' (다른 도는 그대로 · 지도 칸 이름도 그대로 · 12.31)
        flat.append([lab, w, y])
        if sk[0]:
            stk.append([lab, sk[0] * sk[1], w, 1 if sk[2] else 0, y])   # [이름, ±연속 주 수, 이번 주, 저장 기간 끝까지(=그 이상), 올해 누적]
    flat.sort(key=lambda x: -x[1])
    ytd = sorted([f for f in flat if f[2] is not None], key=lambda x: -x[2])
    return {"t": last, "nat": nat, "sido": sido, "sub": dict(sub), "sidoy": sidoy, "suby": dict(suby), "yb": _ybase(series, last),
            "up": [f[:2] for f in flat[:10]], "dn": [f[:2] for f in flat[::-1][:10]], "ytd": [[f[0], f[2]] for f in ytd[:6]],
            "su": sorted([x for x in stk if x[1] > 0], key=lambda x: (-x[1], -x[2]))[:10],
            "sd": sorted([x for x in stk if x[1] < 0], key=lambda x: (x[1], x[2]))[:10]}


YR0 = 2026   # 지역별 '올해' 연도 고르기: 2026년부터 (1.1)


def _summ_all(series, year):
    """_summarize + 연도별 누적 (yrs: {'2026': {sido, sub, yb, t}} — 그해 마지막 자료 주 ÷ 작년 마지막 주)"""
    r = _summarize(series, year)
    last = str(r.get("t") or "")[:4]
    yrs = {}
    if last.isdigit():
        for y in range(YR0, int(last) + 1):
            sy = {f: {t: v for t, v in d.items() if t[:4] <= str(y)} for f, d in series.items()}
            sy = {f: d for f, d in sy.items() if any(t[:4] == str(y) for t in d)}
            if not sy:
                continue
            q = _summarize(sy, y)
            if q.get("sidoy"):
                yrs[str(y)] = {"sido": q["sidoy"], "sub": q["suby"], "yb": q["yb"], "t": q["t"]}
    r["yrs"] = yrs
    return r


def build(site, store, now=None):
    now = now or datetime.now()
    path = os.path.join(store, "weekly.json")
    st = None
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            st = json.load(f)
    fresh = st and st.get("fetched") == now.strftime("%Y%m%d") and st.get("v") == 2 and os.environ.get("WEEKLY_FORCE") != "1"   # 강제: 오늘 받았어도 다시 (Sub.yml force · 1.2)
    hist, miss, hdone = (st or {}).get("hist") or {}, (st or {}).get("miss") or {}, (st or {}).get("hdone") or {}
    if (st or {}).get("hw") != HW:   # 저장 기간을 늘렸으면 지난 주 채우기를 다시 이어 받음
        hdone = {}
    if KEY and os.environ.get("WEEKLY_NOFETCH") != "1" and (not fresh or not all(hdone.get(k) for k in ("s", "j"))):   # 오늘 받았어도 지난 주 채우기가 덜 끝났으면 이어 받음
        try:
            tabs = _find_tables()
            data = {}
            for k, tid in tabs.items():
                h = hist.setdefault(k, {})
                last = max((w for dd in h.values() for w in dd), default="")
                for full, d in _series(tid, now.year, last).items():
                    h.setdefault(full, {}).update(d)
                n, done = _backfill(tid, h, miss.setdefault(k, []), int(os.environ.get("WEEKLY_BF_SEC", "240")))
                hdone[k] = done
                wks = sorted({w for d in h.values() for w in d})
                keep = set(wks[-(HW + 1):])   # 저장본은 최근 HW+1 주만
                for full in list(h):
                    h[full] = {w: round(v, 3) for w, v in h[full].items() if w in keep}
                print(f"📈 주간 {k}: 지난 주 {n}개 더 받음 · 저장 {len(keep)}주{' (다 채움)' if done else ' (다음 실행에 이어서)'}")
                data[k] = _summ_all(h, now.year)
            if any(v.get("sido") for v in data.values()):
                st = {"v": 2, "fetched": now.strftime("%Y%m%d"), "data": data, "diag": DIAG, "hist": hist, "miss": miss, "hdone": hdone, "hw": HW}
                print("📈 주간변동률: " + ", ".join(f"{k} {v.get('t')}" for k, v in data.items()))
            else:
                st = dict(st or {}, diag=DIAG)
                print(f"⚠️ 주간변동률 자료 없음 — diag: {json.dumps(DIAG, ensure_ascii=False)[:400]}")
        except Exception as e:
            DIAG["err"] = str(e)[:300]
            st = dict(st or {}, diag=DIAG)
            print(f"⚠️ 주간변동률 받기 실패: {str(e)[:200]}")
        os.makedirs(store, exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump(st, f, ensure_ascii=False, separators=(",", ":"))
    elif not KEY:
        print("📈 REB_API_KEY 없음 — 주간변동률은 저장본 또는 준비 중")
    if (st or {}).get("hist"):   # 저장본 지수로 다시 셈 (계산 방식이 바뀌어도 바로 반영 · 1.1)
        try:
            re_ = {k: _summ_all(h, now.year) for k, h in st["hist"].items() if h}
            if all(v.get("sido") for v in re_.values()):
                st["data"] = re_
        except Exception as e:
            print(f"⚠️ 주간변동률 다시 셈 실패: {str(e)[:200]}")
    data = (st or {}).get("data") or {}
    with open(os.path.join(site, "weekly.json"), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
    return bool(data)
