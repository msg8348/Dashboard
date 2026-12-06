"""건축물대장(건축HUB 표제부) — K-apt 에 없는 작은 단지(의무관리 대상이 아닌 150세대 미만 등)의 세대수·동수·층수·사용승인일·주차.

store/bldg.json = {"bjd": {"서울특별시 서초구 방배동": "10100" | ""}, "lot": {"11650|10100|0|0807|0005": {...} | {}}}
한 번 찾은 값은 계속 씀 (빈 결과는 90일 뒤 다시 확인). 매일 갱신마다 거래 많은 단지부터 BLDG_MAX 건까지만 새로 부름.
"""
import json
import os
import re
from datetime import datetime

STAN = "https://apis.data.go.kr/1741000/StanReginCd/getStanReginCdList"
TITLE = "https://apis.data.go.kr/1613000/BldRgstHubService/getBrTitleInfo"


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            c = json.load(f)
    except Exception:
        c = {}
    c.setdefault("bjd", {})
    c.setdefault("lot", {})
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


def _days(a, b):
    try:
        return (datetime.strptime(b, "%Y%m%d") - datetime.strptime(a, "%Y%m%d")).days
    except ValueError:
        return 999
