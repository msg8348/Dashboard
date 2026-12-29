"""단지 주변 정보: 좌표 · 가장 가까운 초등학교 · 지하철역(가장 가까운 출구) · 버스정류장, 도보 시간(추정).

- 카카오 로컬 API (KAKAO_API_KEY): 주소→좌표, 초등학교(SC4), 지하철역(SW8)·출구
- 국토교통부 TAGO 버스정류소정보 (MOLIT_API_KEY): 좌표 근처 정류장
- 도보 시간 = 직선거리 × 1.3 ÷ 분당 67m (올림) — 네이버 길찾기와 몇 분 차이 날 수 있음
결과는 store/poi.json 에 단지번호별로 저장 (한 번 찾으면 180일 유지).
"""
import json
import math
import re
import os
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime

import requests

KAKAO = os.environ.get("KAKAO_API_KEY", "")
MOLIT = requests.utils.unquote(os.environ.get("MOLIT_API_KEY", ""))
API = "https://dapi.kakao.com/v2/local"
TAGO = "https://apis.data.go.kr/1613000/BusSttnInfoInqireService/getCrdntPrxmtSttnList"
KEEP_DAYS = 180
FIND_V = 2   # 위치 찾기 규칙 버전 (못 찾은 단지는 바뀌면 다시)
LOC_V = 2   # 청약·분양권(sub:·pre:) 위치 규칙 버전 — 바뀌면 찾은 곳도 다시 (모델하우스 좌표로 잘못 찾은 곳 바로잡기)
NOT_SITE = re.compile(r"모델하우스|견본주택|홍보관|분양사무소|분양홍보")
MAX_STATION_M = 2000   # 이보다 멀면 지하철 '-'
MAX_BUS_M = 800
MAX_SCHOOL_M = 2000


def walk_min(m):
    return max(1, math.ceil(float(m) * 1.3 / 67))


def _k(path, **p):
    for attempt in range(3):
        try:
            r = requests.get(f"{API}/{path}", headers={"Authorization": f"KakaoAK {KAKAO}"}, params=p, timeout=15)
            if r.status_code == 200:
                return r.json().get("documents", [])
            if r.status_code in (401, 403):
                raise RuntimeError(f"카카오 {r.status_code} {r.text[:120]}")
        except requests.RequestException:
            pass
        time.sleep(1 + attempt)
    return []


def _dist(x1, y1, x2, y2):
    dx = (float(x2) - float(x1)) * 111320 * math.cos(math.radians(float(y1)))
    dy = (float(y2) - float(y1)) * 110540
    return math.hypot(dx, dy)


def bus(x, y):
    """TAGO: 좌표 근처 정류장 중 가장 가까운 곳 [이름, 거리m]."""
    try:
        r = requests.get(TAGO, params={"serviceKey": MOLIT, "gpsLati": y, "gpsLong": x, "_type": "json", "numOfRows": 30},
                         timeout=6)
        it = r.json()["response"]["body"]["items"]
        it = (it or {}).get("item") or []
        it = it if isinstance(it, list) else [it]
    except Exception:
        return False                      # 서비스 미승인·오류 → 버스 칸 숨김
    best = None
    for s in it:
        d = _dist(x, y, s.get("gpslong"), s.get("gpslati"))
        if best is None or d < best[1]:
            best = [str(s.get("nodenm") or ""), round(d)]
    return best if best and best[1] <= MAX_BUS_M else None


def find(addr, name, nj=False):
    """주소(시 구 동 지번) → {x, y, sc: [학교, 분], st: [역, 분], bus: [정류장, 분]}. nj: 지번 없음 (주소로 찾으면 동 한가운데가 나오므로 이름으로만)"""
    d = None if nj else _k("search/address.json", query=addr)
    if not d and not nj:   # '강동동 5048-5 에코델타시티 공동6BL' 처럼 지번 뒤 말이 붙으면 주소 검색이 실패 → 지번까지만
        w = addr.split()
        j = next((i for i, x in enumerate(w) if re.fullmatch(r"산?\d+(-\d+)?", x)), None)
        if j is not None and j + 1 < len(w):
            d = _k("search/address.json", query=" ".join(w[:j + 1]))
    if not d:   # 이름 검색: 모델하우스·견본주택(대개 다른 동에 있음)은 빼고
        d = [z for z in _k("search/keyword.json", query=f"{addr.split()[-1 if nj else -2] if len(addr.split()) > 2 else ''} {name}".strip())
             if not NOT_SITE.search(f"{z.get('place_name', '')} {z.get('category_name', '')}")]
    if not d:   # 새 택지(에코델타시티 등)는 지번 주소가 아직 없음 → 단지 이름으로 (같은 시·구의 아파트만)
        w = addr.split()
        gu = w[1] if len(w) > 2 else ""
        core = re.sub(r"\([^)]*\)", "", name).strip()
        for q in dict.fromkeys(x for x in (core, re.sub(r"^(서울|부산|대구|인천|광주|대전|울산|세종|경기|강원|충북|충남|전북|전남|경북|경남|제주)", "", core).strip(), f"{w[0] if w else ''} {core}".strip()) if x):
            docs = [z for z in _k("search/keyword.json", query=q) if (not gu or gu in (z.get("address_name") or "")) and "아파트" in (z.get("category_name") or "") and "상가" not in (z.get("place_name") or "")]
            if docs:
                d = docs
                break
    if not d:
        return None
    return around(d[0]["x"], d[0]["y"])


def around(x, y):
    """좌표 → {x, y, sc, st, bus} (가까운 초등학교·역 출구·버스정류장)"""
    out = {"x": round(float(x), 6), "y": round(float(y), 6)}
    sc = [z for z in _k("search/category.json", category_group_code="SC4", x=x, y=y, radius=MAX_SCHOOL_M, sort="distance")
          if z["category_name"].endswith("초등학교")]
    if sc:
        out["sc"] = [sc[0]["place_name"].replace("초등학교", "초"), walk_min(sc[0]["distance"])]
    st = _k("search/category.json", category_group_code="SW8", x=x, y=y, radius=MAX_STATION_M, sort="distance")
    best = None
    for s in st[:2]:   # 가까운 역 두 곳의 출구 중 가장 가까운 출구
        exits = [z for z in _k("search/keyword.json", query=f"{s['place_name']} 출구", x=x, y=y, radius=MAX_STATION_M, sort="distance")
                 if z["category_name"].endswith("지하철출구")]
        d_ = int(exits[0]["distance"]) if exits else int(s["distance"])
        if best is None or d_ < best[1]:
            best = [s["place_name"].split()[0], d_]
    if best:
        out["st"] = [best[0], walk_min(best[1])]
    b = bus(x, y)
    if b is not False:
        out["bk"] = 1                     # 버스 정보 확인됨 (없으면 '-')
    if b:
        out["bus"] = [b[0], walk_min(b[1])]
    return out


RELOC = "k2"   # 위치 다시 찾기 규칙 버전 (바꾸면 전부 다시)


def _tokens(n):
    """'아름마을(삼호)' → ['아름마을', '삼호'], '대우마리나2' → ['대우마리나'] (번호·차·단지·아파트 뺀 2글자 이상)"""
    t = re.sub(r"\d+\s*(차|단지)?|아파트", " ", n)
    return [w for w in re.split(r"[^0-9A-Za-z가-힣]+", t) if len(w) >= 2]


def relocate(cache, targets, today, budget=300):
    """한 지번에 여러 단지(대우마리나1·2차)가 있으면 주소 좌표가 같음 → 카카오 장소 검색으로 단지 이름 위치를 찾아 다시 (규칙 버전마다 한 번).
    targets: {단지번호: (주소, 동, 실거래 단지명)}. 주소 좌표에서 500m 안, 이름 낱말이 모두 들어 있고 번호(1·2차)가 같은 '아파트'만 (상가 제외)."""
    if not KAKAO:
        return 0
    t = today.strftime("%Y%m%d")
    todo = [k for k in targets if (cache.get(k) or {}).get("x") and cache[k].get("kw") != RELOC][:budget]
    used, moved = {}, 0
    for k in todo:
        addr, u, n = targets[k]
        c = cache[k]
        try:
            if "ax" not in c:   # 처음 찾은 주소 좌표 (예전 규칙으로 옮겼으면 주소로 다시)
                d = _k("search/address.json", query=addr) if c.get("kw") else None
                c["ax"], c["ay"] = (round(float(d[0]["x"]), 6), round(float(d[0]["y"]), 6)) if d else (c["x"], c["y"])
            ax, ay = c["ax"], c["ay"]
            docs = _k("search/keyword.json", query=f"{u} {n}", x=ax, y=ay, radius=500, sort="distance")
        except RuntimeError:
            continue
        num = re.findall(r"\d+", re.sub(r"\([^)]*\)", "", n))
        toks = _tokens(n)
        best = None
        for z in docs:
            pn = z.get("place_name") or ""
            core = re.sub(r"\d+동$", "", pn.replace(" ", ""))
            if "아파트" not in (z.get("category_name") or "") or "상가" in pn or not toks or not all(w in core for w in toks):
                continue
            if re.findall(r"\d+", re.sub(r"\d+동", "", core)) != num:
                continue
            best = z
            break
        c["kw"] = RELOC
        to = (best["x"], best["y"]) if best and (best["x"], best["y"]) not in used else (ax, ay)
        if best and to == (best["x"], best["y"]):
            used[to] = k
        if _dist(c["x"], c["y"], to[0], to[1]) < 1:
            continue
        try:
            new = around(to[0], to[1])
        except RuntimeError:
            c.pop("kw", None)
            continue
        dm = int(_dist(ax, ay, to[0], to[1]))
        for f in ("sc", "st", "bus", "bk", "amv", "asv", "mzv"):   # 학교 배정·학원가·중학교는 새 좌표로 다시
            c.pop(f, None)
        c.update(new)
        moved += 1
        print(f"📍 {u} {n}: " + (f"'{best['place_name']}' 위치로 (주소에서 {dm}m)" if to != (ax, ay) else "주소 위치로 되돌림"))
    if todo:
        print(f"📍 같은 지번 단지 위치 다시 찾기: {moved}/{len(todo)}곳")
    return moved


def update(cache, targets, today, budget=1500, workers=6):
    """targets: {단지번호: (주소, 이름)}. 캐시에 없거나 오래된 곳만 budget 개까지 찾는다."""
    if not KAKAO:
        return 0
    t = today.strftime("%Y%m%d")
    todo = [(k, a, n, nj) for k, (a, n, *r) in targets.items() for nj in [bool(r and r[0])]
            if k not in cache or (datetime.strptime(t, "%Y%m%d") - datetime.strptime(cache[k].get("d", "20000101"), "%Y%m%d")).days > KEEP_DAYS
            or (k[:4] in ("sub:", "pre:") and cache[k].get("x") and cache[k].get("lv") != LOC_V)
            or (not cache[k].get("x") and (cache[k].get("fv") != FIND_V or (datetime.strptime(t, "%Y%m%d") - datetime.strptime(cache[k].get("d", "20000101"), "%Y%m%d")).days >= 14))]   # 못 찾은 곳: 규칙이 바뀌면 바로, 아니면 14일마다 다시
    todo = todo[:budget]
    done = 0

    def job(item):
        k, a, n, nj = item
        try:
            return k, find(a, n, nj)
        except RuntimeError as e:
            return k, e

    # 버스 정보가 빠진 단지(TAGO 승인 전에 찾은 곳): 좌표로 버스만 다시
    nob = [k for k in targets if k in cache and cache[k].get("x") and not cache[k].get("bk")
           and (datetime.strptime(t, "%Y%m%d") - datetime.strptime(cache[k].get("bkt", "20000101"), "%Y%m%d")).days >= 7][:budget]   # 실패한 곳은 7일 뒤 다시 (매번 300곳 다시 묻느라 시도마다 몇 분씩 걸려서)

    def bjob(k):
        return k, bus(cache[k]["x"], cache[k]["y"])

    with ThreadPoolExecutor(workers * 2) as ex:   # TAGO 응답이 느려 버스만 따로 더 많이 동시에
        nb = 0
        for k, b in ex.map(bjob, nob):
            if b is False:
                cache[k]["bkt"] = t
                continue
            cache[k]["bk"] = 1
            if b:
                cache[k]["bus"] = [b[0], walk_min(b[1])]
            nb += 1
        if nob:
            print(f"🚌 버스정류장 {nb}/{len(nob)}곳 채움")
    with ThreadPoolExecutor(workers) as ex:
        for k, r in ex.map(job, todo):
            if isinstance(r, RuntimeError):
                print("⛔", r)
                break
            cache[k] = dict(r or {}, d=t, **({"lv": LOC_V} if k[:4] in ("sub:", "pre:") else {})) if r else {"d": t, "fv": FIND_V}
            done += 1
    print(f"📍 주변 정보 {done}곳 새로 찾음 (남은 곳 {max(0, len([1 for k in targets if k not in cache]))})")
    return done


def _kc(path, **p):
    """카카오 검색 결과 수 (meta.total_count, 최대 45개 페이지 제한과 무관한 전체 개수)."""
    for attempt in range(3):
        try:
            r = requests.get(f"{API}/{path}", headers={"Authorization": f"KakaoAK {KAKAO}"}, params=dict(p, size=1), timeout=15)
            if r.status_code == 200:
                js = r.json()
                return js.get("meta", {}).get("total_count", 0), js.get("documents", [])
            if r.status_code in (401, 403):
                raise RuntimeError(f"카카오 {r.status_code} {r.text[:120]}")
        except requests.RequestException:
            pass
        time.sleep(1 + attempt)
    return None, []


def amen(cache, keys, ver="a1", budget=1500, workers=6):
    """학원가 · 상권: 단지 반경 500m 학원(AC5) 수, 음식점(FD6)+카페(CE7) 수, 1km 안 가장 가까운 대형마트(MT1).
    {ac: 학원 수, fd: 음식점·카페 수, mt: [이름, 도보 분]} — 나의 예산 추천용."""
    if not KAKAO:
        return 0
    todo = [k for k in keys if k in cache and cache[k].get("x") and cache[k].get("amv") != ver][:budget]

    def job(k):
        x, y = cache[k]["x"], cache[k]["y"]
        ac, _ = _kc("search/category.json", category_group_code="AC5", x=x, y=y, radius=500)
        fd, _ = _kc("search/category.json", category_group_code="FD6", x=x, y=y, radius=500)
        ce, _ = _kc("search/category.json", category_group_code="CE7", x=x, y=y, radius=500)
        mt = _k("search/category.json", category_group_code="MT1", x=x, y=y, radius=1000, sort="distance")
        if ac is None or fd is None:
            return k, None
        return k, {"ac": ac, "fd": fd + (ce or 0), "mt": [mt[0]["place_name"], walk_min(mt[0]["distance"])] if mt else None}

    n = 0
    with ThreadPoolExecutor(workers) as ex:
        for k, r in ex.map(job, todo):
            if r:
                cache[k].update(r, amv=ver)
                n += 1
    if todo:
        print(f"🏫 학원가·상권 {n}/{len(todo)}곳 채움")
    return n


# 지하철역과 지하·실내로 직접 이어진 단지 (직결·연결 확인된 곳) — 단지번호: 연결역.
# 찾은 가장 가까운 역이 그 역이고 도보 3분 이내로 나오면 1분으로 (출구까지 직선거리 추정이라 실제보다 길게 나옴)
LINKED = {
    "11650-3500": "고속터미널역",    # 반포자이
    "11650-5126": "신반포역",        # 래미안 원베일리
    "11680-365": "도곡역",           # 타워팰리스 2차
    "11740-5273": "둔촌오륜역",      # 올림픽파크 포레온
    "11170-3122": "신용산역",        # 래미안 용산 더 센트럴
    "11170-2907": "신용산역",        # 아스테리움 용산
    "11170-2917": "서울역",          # 센트레빌 아스테리움 서울
    "11530-3480": "신도림역",        # 신도림 디큐브시티
    "28185-747": "센트럴파크역",     # 송도 아트윈 푸르지오
    "11710-8865": "송파역",          # 헬리오시티
    "11740-4628": "상일동역",        # 고덕 그라시움
    "11680-601": "도곡역",           # 대치 동부센트레빌
    "11740-4289": "강동역",          # 래미안 강동팰리스
    "41290-435": "과천역",           # 과천 센트럴파크 푸르지오 써밋
    "11440-5495": "합정역",          # 마포 한강 푸르지오
    "11140-1099": "회현역",          # SK리더스뷰 남산
    "11140-1226": "신당역",          # 청계천 두산위브 더제니스
    "11215-2478": "건대입구역",      # 자양 더샵 스타시티
    "41463-929": "기흥역",           # 힐스테이트 기흥
    "41450-450": "미사역",           # 미사역 파라곤
    "41360-3984": "다산역",          # 다산자이 아이비플레이스
    "26350-2114": "센텀시티역",      # 대우 트럼프월드센텀
    "27110-603": "중앙로역",         # 더샵 중앙로역센터폴
    "41465-466": "성복역",           # 성복역 롯데캐슬 골드타운
    "11215-6132": "구의역",          # 롯데캐슬 이스트폴
    "41287-302": "탄현역",           # 일산 두산위브 더제니스
    "41410-1629": "금정역",          # 힐스테이트 금정역
}


# 몇 분으로 나오든 연결역 1분으로 (운영자가 직접 확인한 곳)
LINKED_ALWAYS = {
    "26350-2114": "센텀시티역",      # 대우 트럼프월드센텀
    "26500-1384": "광안역",          # 광안동 SK뷰
    "pre:2025000415": "벡스코역",    # 베뉴브 해운대 (분양)
}


# 역까지 걸리는 시간을 운영자가 직접 확인해 고친 곳 (출구까지 직선거리 추정이 실제와 다를 때) — 단지번호: [역, 분]
ST_FIX = {
    "pre:2025000311": ["남천역", 8],   # 써밋 리미티드 남천 (분양) — 12.24 운영자 확인
    "26500-2456": ["남천역", 7],   # 남천자이 — 12.25 운영자 확인 (추정 10분)
    "26290-2632": ["대연역", 5],   # 대연SK뷰힐스 — 12.29 운영자 확인 (추정 10분)
}


# 초등학교까지 걸리는 시간을 운영자가 직접 확인해 고친 곳 (학교 위치 직선거리 추정이 실제와 다를 때) — 단지번호: [학교, 분]
SC_FIX = {
    "26500-2455": ["남천초", 3],   # 더샵남천프레스티지 — 12.28 운영자 확인 (추정 7분)
    "26230-2866": ["양동초", 2],   # 양정포레힐즈스위첸 — 12.29 운영자 확인 (추정 5분)
    "26470-1678": ["양동초", 2],   # 연산롯데캐슬골드포레 — 12.29 운영자 확인 (추정 5분)
    "26260-2234": ["온샘초", 5],   # 동래래미안아이파크 — 12.29 운영자 확인 (추정 8분)
    "26500-29": ["광남초", 5],   # 삼익비치 — 12.29 운영자 확인 (추정 9분)
    "pre:2023000069": ["신연초", 5],   # 두산위브더제니스 오션시티 (분양권) — 12.29 운영자 확인 (추정 7분)
    "sub:2023000069": ["신연초", 5],
    "pre:2023000287": ["신연초", 5],   # 대연 디아이엘 (분양권) — 12.29 운영자 확인 (추정 9분)
    "sub:2023000287": ["신연초", 5],
}


# 대형마트까지 걸리는 시간을 운영자가 직접 확인해 고친 곳 — 단지번호: 분 (마트 이름은 그대로)
MT_FIX = {
    "26290-3238": 2,   # 더비치푸르지오써밋 — 12.29 운영자 확인 (추정 4분)
}


# 단지 땅과 배정 초등학교 땅이 맞닿은 단지 (브이월드 연속지적도로 판정 · tools/vw/vw_judge.py, 한국 IP에서 실행) — 단지번호: 1
ADJ_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "school_adj.json")


def linked(cache):
    for k, stn in LINKED.items():
        st = (cache.get(k) or {}).get("st")
        if st and st[0] == stn and st[1] <= 3:
            st[1] = 1
    for k, stn in LINKED_ALWAYS.items():
        if (cache.get(k) or {}).get("x"):   # 위치를 찾은 단지만
            cache[k]["st"] = [stn, 1]
    for k, m in MT_FIX.items():
        mt = (cache.get(k) or {}).get("mt")
        if mt:
            mt[1] = m
    for k, st in ST_FIX.items():
        if (cache.get(k) or {}).get("x"):
            cache[k]["st"] = list(st)
    try:
        with open(ADJ_PATH, encoding="utf-8") as f:
            adj = json.load(f)
    except (OSError, ValueError):
        adj = {}   # 판정 파일이 없거나 깨지면 기존 방식(도보 분)만
    for k, c in cache.items():
        if isinstance(c, dict):
            c.pop("cp", None)
            if adj.get(k):
                c["cp"] = 1
    for k, (nm, m) in SC_FIX.items():
        c = cache.get(k) or {}
        if c.get("as") and c["as"][0][0] == nm:   # 배정 학교
            c["as"][0][1] = m
        if c.get("sc") and c["sc"][0] == nm:   # 가장 가까운 학교
            c["sc"][1] = m
    return cache


def load(path):
    return linked(_load(path))


def _load(path):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            s = f.read()
        try:
            return json.loads(s)
        except ValueError:   # 중간에 잘린 파일(저장 중 중단) — 온전한 단지까지만 살림
            out, dec, i = {}, json.JSONDecoder(), 1
            try:
                while s[i] == '"':
                    k, i = dec.raw_decode(s, i)
                    v, i = dec.raw_decode(s, i + 1)
                    out[k] = v
                    if s[i] != ",":
                        break
                    i += 1
            except (ValueError, IndexError):
                pass
            print(f"⚠️ {os.path.basename(path)} 가 잘려 있어 {len(out)}곳만 살림")
            return out
    return {}


def save(path, cache):
    linked(cache)   # 위치를 새로 찾은 직결 단지도 1분으로
    tmp = path + ".tmp"   # 다 쓴 뒤 바꿔치기 — 중단돼도 원본이 잘리지 않게
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, separators=(",", ":"))
    os.replace(tmp, path)


def school_walk(x, y, name):
    """배정 학교(예: '남천초')까지 도보 분 — 카카오에서 그 학교 위치를 찾아 직선거리로."""
    q = name + "등학교" if name.endswith("초") else name
    for z in _k("search/keyword.json", query=q, x=x, y=y, radius=20000, sort="distance"):
        if z["category_name"].endswith("초등학교") and z["place_name"].replace(" ", "").startswith(name[:-1] if name.endswith("초") else name):
            return walk_min(z["distance"])
    return None


def assign(cache, keys, zones, ver, budget=2000, workers=6):
    """통학구역(학구도)으로 배정 초등학교 채우기: cache[k]['as'] = [[학교, 도보분], ...]."""
    import schoolzone
    if not zones or not KAKAO:
        return 0
    todo = [k for k in keys if k in cache and cache[k].get("x") and cache[k].get("asv") != ver][:budget]

    def job(k):
        c = cache[k]
        names = schoolzone.schools_at(zones, c["x"], c["y"])
        return k, [[n, school_walk(c["x"], c["y"], n) if i == 0 else None] for i, n in enumerate(names[:4])]

    with ThreadPoolExecutor(workers) as ex:
        for k, r in ex.map(job, todo):
            cache[k]["as"] = r
            cache[k]["asv"] = ver
    if todo:
        print(f"🏫 배정 초등학교 {len(todo)}곳 확인 (찾음 {sum(1 for k in todo if cache[k]['as'])})")
    return len(todo)


def mid(cache, keys, zones, ver="m1", budget=1500, workers=6):
    """중학교 배정: 단지가 속한 중학구(한 학교) 또는 학교군 안의 중학교를 가까운 순으로.
    cache[k]['mz'] = {'n': 구역 이름, 't': '학구'|'학교군', 'ms': [[학교 이름, 도보 분], ...최대 3]}"""
    import schoolzone
    if not zones or not KAKAO:
        return 0
    todo = [k for k in keys if k in cache and cache[k].get("x") and cache[k].get("mzv") != ver][:budget]

    def job(k):
        c = cache[k]
        zs = schoolzone.zones_at(zones, c["x"], c["y"])
        if not zs:
            return k, None
        z = zs[0]
        ms, seen = [], set()
        for page in (1, 2, 3):
            docs = _k("search/keyword.json", query="중학교", category_group_code="SC4", x=c["x"], y=c["y"], radius=8000, sort="distance", page=page)
            for d in docs:
                nm = d["place_name"].replace(" ", "")
                if not d.get("category_name", "").endswith("중학교") or not nm.endswith("중학교") or nm in seen:
                    continue
                seen.add(nm)
                if schoolzone.in_zone(z, d["x"], d["y"]):
                    ms.append([nm, walk_min(d["distance"])])
            if len(ms) >= 3 or len(docs) < 15:
                break
        return k, {"n": z["n"], "t": "학교군" if "학교군" in z["n"] else "학구", "ms": ms[:3]}

    with ThreadPoolExecutor(workers) as ex:
        for k, r in ex.map(job, todo):
            cache[k]["mz"] = r
            cache[k]["mzv"] = ver
    if todo:
        print(f"🏫 중학교 배정 {len(todo)}곳 확인 (학교 찾음 {sum(1 for k in todo if (cache[k].get('mz') or {}).get('ms'))})")
    return len(todo)
