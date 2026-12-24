"""건축물대장(건축HUB 표제부) — K-apt 에 없는 작은 단지(의무관리 대상이 아닌 150세대 미만 등)의 세대수·동수·층수·사용승인일·주차.

전유공용면적 — 호별 전유 + 주건축물 공용(계단실·벽체·승강기) = 공급면적 → 카드 평형 (청약홈 공고가 없는 옛 단지).

store/bldg.json = {"bjd": {"서울특별시 서초구 방배동": "10100" | ""}, "lot": {"11650|10100|0|0807|0005": {...} | {}},
                   "sup": {"11650|10100|0|0807|0005": {"a": {"84.97": 109.47, ...}, "pg": [읽은 쪽], "n": 전체 쪽수, "t": "YYYYMMDD"}}}
한 번 찾은 값은 계속 씀 (빈 결과는 90일 뒤 다시 확인). 매일 갱신마다 거래 많은 단지부터 BLDG_MAX 건까지만 새로 부름.
"""
import json
import os
import re
from datetime import datetime

STAN = "https://apis.data.go.kr/1741000/StanReginCd/getStanReginCdList"
TITLE = "https://apis.data.go.kr/1613000/BldRgstHubService/getBrTitleInfo"
EXPOS = "https://apis.data.go.kr/1613000/BldRgstHubService/getBrExposPubuseAreaInfo"
SUP_THREADS = int(os.environ.get("BLDG_SUP_THREADS", "10"))   # 동시에 받는 단지 수 (전수조사 실행은 12 · 16은 연결 끊김이 많았음 12.23)
SUP_PAGES = 8   # 단지마다 최대 몇 쪽(100줄)까지 — 쪽을 고르게 흩어 읽어 거래된 면적을 다 찾으면 멈춤


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            c = json.load(f)
    except Exception:
        c = {}
    c.setdefault("bjd", {})
    c.setdefault("lot", {})
    c.setdefault("sup", {})
    c.setdefault("grp", {})
    return c


def save(path, c):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(c, f, ensure_ascii=False, separators=(",", ":"))


def lot_key(sig, bjd, jibun):
    j = (jibun or "").strip()
    m = re.fullmatch(r"(산)?\s*(\d+)(?:-(\d+))?", j)
    if not m or not bjd:
        return ""
    return f"{sig}|{bjd}|{'1' if m.group(1) else '0'}|{m.group(2).zfill(4)}|{(m.group(3) or '0').zfill(4)}"


def get(c, sig, bjd_name, jibun):
    """캐시에서 화면용 기본정보 (complex.info_from 과 같은 모양) — 없으면 {}."""
    k = lot_key(sig, c["bjd"].get(bjd_name, ""), jibun)
    v = c["lot"].get(k) if k else None
    if not v or not v.get("hh"):
        return {}
    hh = v["hh"]
    return {"hh": hh, "bd": v.get("bd", 0), "mf": v.get("mf", 0), "bl": "", "pk": round(v["pk"] / hh, 1) if v.get("pk") else 0,
            "ht": "", "cr": "", "ad": v.get("ad", ""), "road": "", "kind": "아파트", "src": "bld"}


def _items(r):
    body = r.json()["response"]["body"]
    it = (body.get("items") or {}).get("item") or []
    return it if isinstance(it, list) else [it]


def fill(c, want, key, now, budget=1500):
    """want: [(시군구코드5, '서울특별시 서초구 방배동', '807-5'), ...] (먼저 올수록 먼저). API 호출 수를 반환."""
    if not key or budget <= 0:
        return 0
    import requests
    key = requests.utils.unquote(key)
    today = now.strftime("%Y%m%d")
    calls, fails, got = 0, 0, 0
    for sig, bname, jibun in want:
        if calls >= budget or fails >= 20:
            break
        if bname not in c["bjd"]:
            calls += 1
            try:
                r = requests.get(STAN, params={"serviceKey": key, "pageNo": 1, "numOfRows": 10, "type": "json", "locatadd_nm": bname}, timeout=(5, 30))
                rows = next((p["row"] for p in r.json()["StanReginCd"] if "row" in p), [])
                code = next((str(x["region_cd"]) for x in rows if " ".join(str(x.get("locatadd_nm", "")).split()) == bname), "")
                c["bjd"][bname] = code[5:10] if code[:5] == sig else ""
                fails = 0
            except Exception:
                fails += 1
                continue
        k = lot_key(sig, c["bjd"][bname], jibun)
        if not k:
            continue
        old = c["lot"].get(k)
        if old is not None and (old.get("hh") or _days(old.get("t", ""), today) < 90):
            continue
        _, bjd, plat, bun, ji = k.split("|")
        calls += 1
        try:
            r = requests.get(TITLE, params={"serviceKey": key, "sigunguCd": sig, "bjdongCd": bjd, "platGbCd": plat, "bun": bun, "ji": ji,
                                            "numOfRows": 100, "pageNo": 1, "_type": "json"}, timeout=(5, 30))
            items = _items(r)
            fails = 0
        except Exception:
            fails += 1
            continue
        main = [x for x in items if "주건축물" in str(x.get("mainAtchGbCdNm") or "") and
                any(w in str(x.get("mainPurpsCdNm") or "") + str(x.get("etcPurps") or "") for w in ("공동주택", "아파트"))]
        hh = sum(int(x.get("hhldCnt") or 0) for x in main)
        if not main or not hh:
            c["lot"][k] = {"t": today}
            continue
        ads = [str(x.get("useAprDay") or "").strip() for x in main if str(x.get("useAprDay") or "").strip().isdigit()]
        pk = sum(int(x.get(f) or 0) for x in main for f in ("indrAutoUtcnt", "oudrAutoUtcnt", "indrMechUtcnt", "oudrMechUtcnt"))
        c["lot"][k] = {"hh": hh, "bd": len(main), "mf": max(int(x.get("grndFlrCnt") or 0) for x in main),
                       "ad": min(ads) if ads else "", "pk": pk, "t": today}
        got += 1
    if calls:
        print(f"🏢 건축물대장: {calls}회 호출 · 새로 찾은 단지 {got}곳 (저장 {sum(1 for v in c['lot'].values() if v.get('hh'))}곳)")
    return calls


def fill_groups(c, want, key, now, budget=300):
    """K-apt 가 '대우마리나1,2차' 처럼 여러 차수를 한 줄로 둔 단지: 지번의 표제부를 동별로 저장 (차수별 세대수·사용승인일 나누기용).
    want: [(시군구코드5, '부산광역시 해운대구 우동', '1388-4'), ...]. c["grp"][lot] = {"t": 날짜, "d": [[동이름, 세대수, 사용승인일, 지상층], ...]}"""
    if not key or budget <= 0:
        return 0
    import requests
    key = requests.utils.unquote(key)
    today = now.strftime("%Y%m%d")
    calls, fails, got = 0, 0, 0
    for sig, bname, jibun in dict.fromkeys(want):
        if calls >= budget or fails >= 10:
            break
        if bname not in c["bjd"]:
            calls += 1
        bjd = _bjd(c, sig, bname, key, requests)
        k = lot_key(sig, bjd, jibun) if bjd else None
        if not k:
            continue
        old = c["grp"].get(k)
        if old is not None and (old.get("d") or _days(old.get("t", ""), today) < 90):
            continue
        _, b, plat, bun, ji = k.split("|")
        rows, page = [], 1
        try:
            while page <= 5:
                calls += 1
                r = requests.get(TITLE, params={"serviceKey": key, "sigunguCd": sig, "bjdongCd": b, "platGbCd": plat, "bun": bun, "ji": ji,
                                                "numOfRows": 100, "pageNo": page, "_type": "json"}, timeout=(5, 30))
                it = _items(r)
                rows += it
                if len(it) < 100:
                    break
                page += 1
            fails = 0
        except Exception as ex:
            fails += 1
            rr = locals().get("r")
            msg = re.sub(r"\s+", " ", re.sub(r"<[^>]+>|serviceKey=\S+", " ", getattr(rr, "text", "") or ""))[:120] if rr is not None else ""
            print("  표제부 실패", k, type(ex).__name__, getattr(rr, "status_code", ""), msg)   # 인증키가 든 주소는 찍지 않음
            continue
        d = [[str(x.get("dongNm") or "").strip(), int(x.get("hhldCnt") or 0), str(x.get("useAprDay") or "").strip(), int(x.get("grndFlrCnt") or 0)]
             for x in rows if "주건축물" in str(x.get("mainAtchGbCdNm") or "") and int(x.get("hhldCnt") or 0) > 0 and
             any(w in str(x.get("mainPurpsCdNm") or "") + str(x.get("etcPurps") or "") for w in ("공동주택", "아파트"))]
        c["grp"][k] = {"t": today, "d": d}
        got += 1 if d else 0
    if calls:
        print(f"🏢 건축물대장 차수 나누기: {calls}회 호출 · {got}곳")
    return calls


def split(c, sig, bjd_name, jibun, num, by, others):
    """한 지번에 여러 차수가 있는 단지 → 이 차수만의 {hh, bd, mf, ad} (못 나누면 {}).
    num: 단지 이름의 차수 번호 ('2'), by: 실거래 건축년도, others: 같은 지번 다른 차수들의 [(번호, 건축년도)]."""
    k = lot_key(sig, c["bjd"].get(bjd_name, ""), jibun) if c["bjd"].get(bjd_name) else None
    d = ((c["grp"].get(k) or {}).get("d") or []) if k else []
    if not d or not num:
        return {}
    mine = []
    years = [y for _, y in others]
    if by and by not in years and len({r[2][:4] for r in d}) > 1:   # 1차 1991 · 2차 1992 처럼 사용승인 연도가 다르면 연도로
        mine = [r for r in d if r[2][:4] == by]
    if not mine:   # 동 번호 첫 자리 = 차수 (101~114동 1차, 201~207동 2차)
        nums = {n for n, _ in others} | {num}
        lead = lambda r: (re.match(r"\D*(\d)\d{2}\D*$", r[0]) or [None, None])[1]
        if all(lead(r) for r in d) and {lead(r) for r in d} <= nums:
            mine = [r for r in d if lead(r) == num]
    if not mine or len(mine) == len(d):
        return {}
    ads = [r[2] for r in mine if r[2].isdigit()]
    return {"hh": sum(r[1] for r in mine), "bd": len(mine), "mf": max(r[3] for r in mine), "ad": min(ads) if ads else ""}


def _bjd(c, sig, bname, key, requests):
    """'서울특별시 송파구 잠실동' → 법정동 코드 뒤 5자리 (캐시). 실패하면 None."""
    if bname not in c["bjd"]:
        try:
            r = requests.get(STAN, params={"serviceKey": key, "pageNo": 1, "numOfRows": 10, "type": "json", "locatadd_nm": bname}, timeout=(5, 30))
            rows = next((p["row"] for p in r.json()["StanReginCd"] if "row" in p), [])
            code = next((str(x["region_cd"]) for x in rows if " ".join(str(x.get("locatadd_nm", "")).split()) == bname), "")
            c["bjd"][bname] = code[5:10] if code[:5] == sig else ""
        except Exception as e:
            if os.environ.get("BLDG_DEBUG"):
                print("  bjd 실패", bname, type(e).__name__)   # 예외 내용엔 인증키가 든 주소가 있어 이름만
            return None
    return c["bjd"][bname]


def _near(d, area, tol):
    a = float(area or 0)
    return [v for k, v in d.items() if abs(float(k) - a) < tol]


def py_of(c, sig, bname, jibun, area):
    """건축물대장 공급면적으로 평형 (네이버와 같게 ÷3.3 을 소수 첫째 자리로 맞춘 뒤 버림) — 모르면 None."""
    k = lot_key(sig, c["bjd"].get(bname, ""), jibun)
    e = c["sup"].get(k) if k else None
    if not e or not e.get("a"):
        return None
    sup = _near(e["a"], area, 0.00006) or _near(e["a"], area, 0.006)
    # 전용률(전용 ÷ 공급)이 너무 낮으면 공용에 주차장·상가 등이 섞인 값 → 모름 (전용면적 환산으로) · 97% 초과도 모름
    # 하한: 전용 60㎡ 이상 70% · 소형 60% (12.24~ — 문현삼성 84 가 공급 141㎡·전용률 60% 로 42평(실제 110㎡·33평), 두산위브포세이돈2 113 이 61% 로 56평)
    lo = 0.7 if float(area or 0) >= 60 else 0.6
    sup = [x for x in sup if lo <= float(area or 0) / x <= 0.97]
    pys = {int(round(x / 3.3, 1)) for x in sup}
    return pys.pop() if len(pys) == 1 else None


def _page_order(n):
    """1쪽, 가운데, 1/4, 3/4 … 처럼 고르게 흩어진 쪽 번호."""
    out = []
    for f in (0, .5, .25, .75, .125, .375, .625, .875, .0625, .3125, .5625, .8125):
        p = 1 + int(f * n)
        if p not in out and p <= n:
            out.append(p)
    return out


def fill_sup(c, want, key, now, budget=600):
    """want: [(시군구코드5, '서울특별시 송파구 잠실동', '19', {거래 전용면적, ...}), ...] (먼저 올수록 먼저). API 호출 수를 반환."""
    if not key or budget <= 0:
        return 0
    import requests
    from collections import Counter, defaultdict
    key = requests.utils.unquote(key)
    today = now.strftime("%Y%m%d")
    import time
    from collections import Counter
    st = {"calls": 0, "fails": 0, "got": 0, "why": Counter(), "stop": ""}
    FAIL_MAX = int(os.environ.get("BLDG_SUP_FAILS", "20"))   # 연속 실패가 이만큼이면 그만 (API 장애)
    end = time.time() + float(os.environ.get("BLDG_SUP_SEC", "75"))   # 시도마다 시간 한도 — 남은 단지는 다음 실행에서 (배포 시간 줄이기)
    late = lambda: time.time() > end

    def one(item):
        """단지 하나 — 최대 SUP_PAGES+16 번 호출."""
        sig, bname, jibun, areas = item
        if st["calls"] >= budget or st["fails"] >= FAIL_MAX or late():
            return
        if bname not in c["bjd"]:
            st["calls"] += 1
        bjd = _bjd(c, sig, bname, key, requests)
        if bjd is None:
            st["fails"] += 1
            return
        k = lot_key(sig, bjd, jibun)
        if not k:
            return
        e = c["sup"].setdefault(k, {"a": {}, "pg": [], "n": 0, "t": today})
        need = lambda: [a for a in areas if not (_near(e["a"], a, 0.00006) or _near(e["a"], a, 0.006))]
        if not need():
            return
        if e["n"] and sum(1 for x in e["pg"] if isinstance(x, int)) >= min(SUP_PAGES, e["n"]):
            if _days(e.get("t", ""), today) < 180:   # 읽을 만큼 읽었음 — 반년 뒤 새 면적이 있으면 다시
                return
            e["pg"] = []
        _, b, plat, bun, ji = k.split("|")
        rows = []   # 이번 실행에서 읽은 [전유, 공급] (호마다)
        # 먼저 호수로 거름 ('501' → 모든 동의 501호 = 라인마다 타입이 고르게), 그다음 전체 목록에서 고르게 흩어진 쪽
        hos = [f"{f}{n:02d}" for f in (5, 3) for n in range(1, 9)]   # 5층 1~8호 (5층이 없는 낮은 단지는 3층)
        while st["calls"] < budget and need() and not late():
            q = next((h for h in hos if h not in e["pg"] and not (h[:-2] == "3" and e.get("ho5") is not False)), None)
            if q is None:
                pages = _page_order(e["n"]) if e["n"] else [1]
                q = next((x for x in pages if x not in e["pg"]), None)
                if q is None or sum(1 for x in e["pg"] if isinstance(x, int)) >= SUP_PAGES:
                    break
            p = q
            st["calls"] += 1
            prm = {"serviceKey": key, "sigunguCd": sig, "bjdongCd": b, "platGbCd": plat, "bun": bun, "ji": ji, "numOfRows": 100, "_type": "json"}
            prm.update({"hoNm": q, "pageNo": 1} if isinstance(q, str) else {"pageNo": q})
            body = None
            for tr in range(3):   # 실패하면 5초·10초 쉬고 다시 — 최대 3번 (12.24: 건축HUB 가 '서비스 연결실패'·연결 끊김으로 절반쯤 실패해서 한 번 더로는 모자람)
                r = None
                try:
                    r = requests.get(EXPOS, params=prm, timeout=(5, 25))
                    body = r.json()["response"]["body"]
                    break
                except Exception as ex1:
                    st["why"][f"{type(ex1).__name__}{' ' + str(r.status_code) if r is not None else ''}"] += 1   # 인증키가 든 주소는 찍지 않음 — 이름·상태코드만
                    body = None
                    if tr < 2:
                        time.sleep(5 * (tr + 1))   # 서버가 바쁠 때(연결 끊김·503) 바로 다시 보내면 또 거절 — 조금 길게 쉼
            try:
                if body is None:
                    raise RuntimeError("retry")
                it = (body.get("items") or {}).get("item") or []
                it = it if isinstance(it, list) else [it]
                st["fails"] = 0
            except Exception as ex:
                if os.environ.get("BLDG_DEBUG"):
                    print("  전유공용 실패", k, p, type(ex).__name__, getattr(locals().get("r"), "status_code", ""))   # 인증키가 든 주소는 찍지 않음
                st["fails"] += 1
                break
            e["pg"].append(p)
            e["t"] = today
            if isinstance(q, str):
                mine = [x for x in it if re.sub(r"\D", "", str(x.get("hoNm") or "")) == q]
                if it and not mine:   # 호수 거르기가 안 먹음 (다른 호가 옴) — 호수 방식은 그만
                    e["pg"] += [h for h in hos if h not in e["pg"]]
                it = mine
                if os.environ.get("BLDG_DEBUG"):
                    print("  호", q, "총", body.get("totalCount"), "받은", len(it), "면적", sorted({round(float(x.get("area") or 0), 2) for x in it if "전유" in str(x.get("exposPubuseGbCdNm"))}))
                if q == "501":
                    e["ho5"] = bool(it)   # 501호가 없으면 3층으로
                if not it:
                    e["pg"] += [h for h in hos if h[:-2] == q[:-2] and h > q and h not in e["pg"]]   # 빈 라인이 나오면 그 층 뒤 라인은 그만
            elif not e["n"]:
                e["n"] = max(1, -(-int(body.get("totalCount") or 0) // 100))
            ho = defaultdict(lambda: [0.0, 0.0])
            cut = (it[-1].get("dongNm"), it[-1].get("hoNm")) if len(it) >= 100 else None   # 100줄을 꽉 채웠으면 마지막 호는 잘렸을 수 있음
            for x in it:
                if (x.get("dongNm"), x.get("hoNm")) == cut:
                    continue
                try:
                    v = float(x.get("area") or 0)
                except (TypeError, ValueError):
                    continue
                g = ho[(x.get("dongNm"), x.get("hoNm"))]
                if "전유" in str(x.get("exposPubuseGbCdNm")) and "주건축물" in str(x.get("mainAtchGbCdNm")):
                    g[0] += v
                elif "공용" in str(x.get("exposPubuseGbCdNm")) and "주건축물" in str(x.get("mainAtchGbCdNm")):
                    g[1] += v
            rows += [[round(ex, 4), round(ex + pu, 4), isinstance(q, str)] for ex, pu in ho.values() if ex and pu]
            # 면적마다 가장 많이 나온 공급면적 (쪽 경계에서 잘린 호는 공용이 덜 잡혀 소수라 걸러짐) — 2호 이상, 다 읽었거나 호수로 거른 것은 1호도
            by, sure = defaultdict(Counter), set()
            for ex, sp, ok in rows:
                by[ex][sp] += 1
                if ok:
                    sure.add(ex)   # 호수로 거른 결과는 호가 통째로 옴
            whole = bool(e["n"]) and sum(1 for x in e["pg"] if isinstance(x, int)) >= e["n"]
            new = {f"{ex:.4f}": sp for ex, cnt in by.items() for sp, m in [cnt.most_common(1)[0]] if m >= 2 or whole or ex in sure}
            e["a"] = dict(new, **e["a"])   # 이미 찾은 면적은 그대로
        if e["a"]:
            st["got"] += 1

    from concurrent.futures import ThreadPoolExecutor
    want = list(want)

    def left(item):   # 아직 못 찾은 면적이 있는 단지 (캐시만 봄 · 호출 없음) — 다 읽었고 반년 안 된 단지는 뺌
        sig, bname, jibun, areas = item
        k = lot_key(sig, c["bjd"].get(bname, ""), jibun)
        e = c["sup"].get(k) if k else None
        if not e:
            return bool(areas)
        if not [a for a in areas if not (_near(e["a"], a, 0.00006) or _near(e["a"], a, 0.006))]:
            return False
        return not (e["n"] and sum(1 for x in e["pg"] if isinstance(x, int)) >= min(SUP_PAGES, e["n"]) and _days(e.get("t", ""), today) < 180)
    with ThreadPoolExecutor(SUP_THREADS) as ex:   # 호출마다 1초쯤 걸려 여러 단지를 함께
        for i in range(0, len(want), SUP_THREADS * 4):
            if st["calls"] >= budget or st["fails"] >= FAIL_MAX or late():
                st["stop"] = "호출 한도" if st["calls"] >= budget else "연속 실패" if st["fails"] >= FAIL_MAX else "시간 한도"
                break
            list(ex.map(one, want[i:i + SUP_THREADS * 4]))
    if not st["stop"] and (st["calls"] >= budget or st["fails"] >= FAIL_MAX or late()):
        st["stop"] = "호출 한도" if st["calls"] >= budget else "연속 실패" if st["fails"] >= FAIL_MAX else "시간 한도"
    if st["calls"]:
        print(f"📐 건축물대장 공급면적: {st['calls']}회 호출 · {st['got']}곳 (저장 {sum(1 for v in c['sup'].values() if v.get('a'))}곳 · 남은 {sum(1 for x in want if left(x))}곳{' · 멈춤: ' + st['stop'] if st['stop'] else ''}{' · 실패 ' + ', '.join(f'{k} {v}' for k, v in st['why'].most_common(4)) if st['why'] else ''})")
    return st["calls"]


def _days(a, b):
    try:
        return (datetime.strptime(b, "%Y%m%d") - datetime.strptime(a, "%Y%m%d")).days
    except ValueError:
        return 999
