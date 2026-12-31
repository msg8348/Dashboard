"""청약단지 메뉴 — 시도별 청약 일정·분양 단지 (site/sub/{시도}.json).

- 청약홈 분양정보(applyhome): 접수 일정·규제·타입별 공급세대·최고 분양가
- 주변 시세: 같은 시군구 최근 1년 매매 59·84타입 단지별 최고가 Top 5
- 주변 정보: 카카오(초등학교·지하철·버스·학원·음식점·카페·대형마트) — poi 캐시 키 'sub:{주택관리번호}'
"""
import json
import os
import re
from collections import defaultdict
from datetime import timedelta

import poi

# 관심 청약 알림 재료 (push.json 'subs'): 관심단지 주소 'sub.html?s={시도}#{주택관리번호}' → 단지명 · 일정 [[날짜, 이름], ...]
EV = {}
SEARCH = []   # 검색 목록에 넣을 청약 단지 (단지·분양권 페이지가 없는 것만): [이름, "시도 구 · 분양", 주소, 0]
IDS = {}   # 주택관리번호 → 시도폴더 (입주물량 목록 링크)
REC_SKIP = re.compile(r"취소분|잔여|분양전환|추가모집|공가|보류지|자격상실|재공급|무순위|임의공급")   # 본 공고가 아닌 다시 모집 (같은 주소 본 공고가 남도록 먼저 뺌)
REC = []   # 분양기록 검색 목록 (전 시도): [id, 이름, 시도, 구, 동, 세대수, 분양 'YYYYMM', 입주 'YYYYMM', 시도폴더] (write_map)
MAP = []   # 지도용 청약 단지: [id, 이름, 위도, 경도, 시도폴더, 일정 끝남 1/0] (write_map)
EV_KEYS = [("sp1", "특별공급"), ("r1a", "1순위 해당지역"), ("r1b", "1순위 기타지역"), ("r2", "2순위"), ("win", "당첨자 발표"), ("ct1", "계약")]


def events(sch, today):
    """오늘 이후 일정 — 같은 날은 한 줄로 (1순위 해당·기타 같은 날이면 '1순위')"""
    by = {}
    s = dict(sch or {})
    if not s.get("r1a") and s.get("rc1"):
        s["r1a"] = s["rc1"]
    for k, lb in EV_KEYS:
        d = s.get(k)
        if d and d >= today:
            by.setdefault(d, []).append(lb)
    out = []
    for d in sorted(by):
        l = by[d]
        if "1순위 해당지역" in l and "1순위 기타지역" in l:
            l = [x for x in l if x != "1순위 기타지역"]
            l[l.index("1순위 해당지역")] = "1순위"
        out.append([d, " · ".join(l)])
    return out

PREFIX = [("서울", "11"), ("부산", "26"), ("대구", "27"), ("인천", "28"), ("광주", "12"), ("전라남", "12"), ("전남", "12"),
          ("대전", "30"), ("울산", "31"), ("세종", "36"), ("경기", "41"), ("강원", "51"), ("충청북", "43"), ("충북", "43"),
          ("충청남", "44"), ("충남", "44"), ("전라북", "52"), ("전북", "52"), ("경상북", "47"), ("경북", "47"),
          ("경상남", "48"), ("경남", "48"), ("제주", "50")]


def ci_key(t):   # 청약 전용 배포(tools/sub_fast.py): 전체 배포 때 본 cinfo(t) 값을 다시 찾는 열쇠
    return (t.get("c"), t.get("s") or "", t.get("n"), str(t.get("dt")), t.get("p"), t.get("a"))


def nkey(n):   # 이름 비교용: 괄호 안(조합원 취소분·본청약·블록)·띄어쓰기·'아파트' 빼기
    return re.sub(r"\([^)]*\)|\s|아파트|본청약|[·\-]", "", n or "")


def sido_of(addr):
    t = (addr or "").split()[0] if addr else ""
    return next((k for p, k in PREFIX if t.startswith(p)), "")


def _ty(a):
    ai = int(a)
    return "59" if ai == 59 else "74" if 70 <= ai <= 77 else "84" if ai == 84 else ""


def hp_url(u):
    """분양 홈페이지 주소 정리 — 'www.x.co.kr' → 'http://www.x.co.kr'. 이상한 값이면 ''."""
    u = (u or "").strip()
    if not u or " " in u or "." not in u:
        return ""
    return u if re.match(r"https?://", u, re.I) else "http://" + u.lstrip("/")


CX_NEAR_R = [2000]


def build(site, store, sd, sdir, sale, houses, now, alias, apt_pages, notices, cinfo=None, skip=(), skip_names=(), moved=None, pre_by=None, pre_pages=()):
    """반환 (목록에 보이는 단지 수, 전체 단지 수).
    목록: 최근 1년 모집공고 (종료된 청약도 '종료'로). 숨김(o=1): 그보다 오래된 공고 중 아직 입주 전(입주 예정월이 다음 달 이후)이고
    분양권·단지 페이지가 없는 단지 — 청약 목록엔 안 보이고 지도 '분양' 마커·검색·입주물량 목록에서 청약 상세로 열림.
    skip: 분양권 페이지가 있거나 매매 단지로 옮겨 간 주택관리번호 · skip_names: 이 시도 단지·분양권 페이지 이름(nkey) — 같은 이름이면 숨김 단지로 안 넣음 (조합원 취소분 등 겹치는 공고)"""
    today = now.strftime("%Y%m%d")
    d60 = (now - timedelta(days=365)).strftime("%Y-%m-%d")   # 최근 1년 모집공고 (지난 공고는 목록에서 자동으로 빠짐)
    d1y = (now - timedelta(days=365)).strftime("%Y%m%d")
    mv0 = now.strftime("%Y%m")   # 숨김 단지: 입주 예정월이 다음 달 이후 (입주가 시작되면 매매 단지 페이지가 생기므로 빼서 지도 마커가 겹치지 않게)
    has_sch = lambda h: any((h.get("sch") or {}).get(k) for k in ("sp1", "r1a", "rc1", "r2", "rc2", "win"))   # 청약 일정(특별공급~발표)이 없는 단지는 뺌
    mine, old, seen = [], set(), set()
    ak = lambda h: re.sub(r"\s|일원|번지", "", h.get("addr") or "")
    for h in sorted(houses, key=lambda h: h.get("pbl") or "", reverse=True):   # 최근 공고부터 — 같은 주소의 지난 공고(추가·잔여세대 모집)는 한 번만
        if sido_of(h.get("addr")) != sd["key"] or not has_sch(h):
            continue
        if (h.get("pbl") or "") >= d60:
            mine.append(h); seen.add(ak(h))
        elif ak(h) not in seen and h.get("id") not in skip and nkey(h.get("name")) not in skip_names and len(h.get("mvn") or "") == 6 and h["mvn"] > mv0 and h.get("total"):
            mine.append(h); old.add(h["id"]); seen.add(ak(h))
    # 분양기록: 2020년 이후 공고 중 입주 예정월이 지난 단지 + 입주 전이어도 분양권 페이지가 있는 단지 (청약 목록과 겹치지 않게 · 같은 주소는 최근 공고 하나만)
    pre_by = pre_by or {}
    rec, mids, rseen = [], {h["id"] for h in mine}, {ak(h) for h in mine}
    for h in sorted(houses, key=lambda h: h.get("pbl") or "", reverse=True):
        mv = h.get("mvn") or ""
        if (sido_of(h.get("addr")) != sd["key"] or h["id"] in mids or (h.get("pbl") or "") < "2020-01-01" or len(mv) != 6 or (mv >= mv0 and not (h["id"] in pre_by and h["id"] in pre_pages))
                or not h.get("types") or (h.get("total") or 0) < 20 or ak(h) in rseen or REC_SKIP.search(h.get("name") or "")):
            continue
        rseen.add(ak(h)); rec.append(h)
    if not mine and not rec:
        return 0, 0
    codes = sd["codes"]

    def gu_of(addr):
        toks = addr.split()
        hit = [(c, n) for c, n in codes.items() if n.split()[-1] in toks]
        return max(hit, key=lambda x: len(x[1])) if hit else ("", "")

    # 주변 시세: 시군구 → 타입 → 단지별 최고가
    near = defaultdict(lambda: defaultdict(dict))
    for t in sale:
        if str(t["dt"]) < d1y:
            continue
        ty = str(int(float(t["a"])))   # 전용 정수 ㎡ (59·84 가 없는 단지는 자기 타입으로 비교)
        s = t.get("s")
        to, nm = alias.get(s, (s, t["n"])) if s else (None, t["n"])
        k = to or nm
        cur = near[t.get("c")][ty].get(k)
        if not cur or t["p"] > cur[2]:
            hh, ap = cinfo(t) if cinfo else (0, "")
            ym = f"{str(ap)[2:4]}.{str(ap)[4:6]}" if ap and len(str(ap)) >= 6 else ""
            near[t.get("c")][ty][k] = [nm, t.get("u", ""), t["p"], str(t["dt"]),
                                      f"{sdir}/apt/{to}.html" if to and to in apt_pages else "", hh or 0, ym]
    def tkey(t):   # 타입 묶음 키: 이름 앞 숫자(059.98A → '60' 아님, 59A → '59') — 없으면 전용면적 반올림
        m = re.match(r"\s*0*(\d+(?:\.\d+)?)", str(t[2] if len(t) > 2 else ""))
        v = float(m.group(1)) if m else (t[0] or 0)
        return str(int(v + 0.5)) if v else ""

    def near_of(p, code, h):
        """주변 비교: 좌표가 있으면 반경 2km 안 기축(최근 1년 최고가) + 입주 전 분양 단지(분양가 + 확장비)를 합쳐 높은 순 4곳, 없으면 같은 시군구 기축 Top 5.
        비교 타입은 59·84 — 둘 다 분양하지 않으면 가장 많이 분양하는 타입 하나 (12.27)
        행: [이름, 동, 금액, 날짜, 주소, 세대수, 입주 'YY.MM', 분양 단지면 1, 확장비를 몰라 빠졌으면 1]"""
        cnt = {}
        for t in h.get("types", []):
            k = tkey(t)
            if k:
                cnt[k] = cnt.get(k, 0) + (t[1] or 0)
        want = tuple(sorted(set(cnt) & {"59", "84"})) or ((max(cnt, key=cnt.get),) if cnt else ("59", "84"))
        CX = __import__("complex")
        if p.get("x") and p.get("y"):
            nr = CX.near_at(sd["key"], p.get("x"), p.get("y"), want) or {}
            out = {}
            for ty in want:
                rows = []
                for r in nr.get(ty, []):
                    hh, ad = CX.PAGE_INFO.get(f"{sdir}/{r[4]}") or (None, None)
                    ym = f"{ad[2:4]}.{ad[4:6]}" if ad and len(ad) >= 6 else ""
                    rows.append([r[0], r[1], r[2], r[3], f"{sdir}/apt/{r[4]}.html" if r[4] in apt_pages else "", hh or 0, ym])
                rows += pre_near(float(p["x"]), float(p["y"]), ty, h)
                if rows:
                    out[ty] = sorted(rows, key=lambda r: -r[2])[:4]
            if out:
                return {"near": out, "nrr": 1}
        return {"near": {ty: sorted(near[code][ty].values(), key=lambda x: -x[2])[:5] for ty in want if near[code].get(ty)} if code else {}}

    CANDS = []   # 비교용 분양 단지 (입주 전 · 좌표 있음): (경도, 위도, 공고, 이름 키) — 확장비를 읽은 뒤 채움

    def bal_of(hid):   # 발코니 확장비: 공고문 상세(notices) → 청약 상세(subinfo) → 역 연결과 같이 읽은 값(sublink)
        for b in ((notices.get(hid) or {}).get("bal"), (xc.get(hid) or {}).get("bal"), (sc.get(hid) or [None] * 4)[3] if len(sc.get(hid) or []) > 3 else None):
            if b:
                return b
        return None

    def bal_add(b, t, g):
        if not b or b.get("_in"):
            return 0
        nm = re.sub(r"^0*", "", re.sub(r"\.\d+", "", str(t[2] if len(t) > 2 else ""))).upper()
        if isinstance(b.get(nm), (int, float)):
            return b[nm]
        v = [x for k, x in b.items() if isinstance(x, (int, float)) and re.match(r"0*(\d+)", k) and re.match(r"0*(\d+)", k).group(1) == g]
        return max(v) if v else 0

    def pre_near(x, y, g, h):
        me = nkey(re.sub(r"\(.*?\)", "", h.get("name") or ""))
        rows = []
        for px, py, c, ck in CANDS:
            if c["id"] == h["id"] or ck == me or poi._dist(x, y, px, py) > CX_NEAR_R[0]:
                continue
            ts = [t for t in c.get("types", []) if len(t) >= 4 and t[3] and tkey(t) == g]
            if not ts:
                continue
            b = bal_of(c["id"])
            mv = c.get("mvn") or ""
            rows.append([c["name"], "", max(t[3] + bal_add(b, t, g) for t in ts), (c.get("pbl") or "").replace("-", ""),
                         f"{sdir}/pre/{c['id']}.html" if c["id"] in pre_pages else "", max((notices.get(c["id"]) or {}).get("total") or 0, c.get("total") or 0), f"{mv[2:4]}.{mv[4:6]}", 1] + ([] if b else [1]))   # 세대수: 분양 세대가 아니라 단지 전체 (공고문 '공급규모 총 N세대' · 분양권 페이지와 같은 값) (12.28)
        return rows

    # 주변 정보 (카카오)
    ppath = os.path.join(store, "poi.json")
    pc = poi.load(ppath)

    def clean(addr):
        a = re.sub(r"\(.*?\)|번지|일원|외\s*\d+\s*필지|일대", " ", addr)
        return " ".join(a.split())
    keys = [f"sub:{h['id']}" for h in mine]
    poi.update(pc, {f"sub:{h['id']}": (clean(h["addr"]), h["name"]) for h in mine}, now, budget=300)
    poi.update(pc, {f"sub:{h['id']}": (clean(h["addr"]), h["name"]) for h in rec if h["id"] not in pre_by}, now, budget=int(os.environ.get("REC_POI_MAX", "150")))   # 분양기록 (최근 공고부터 조금씩)
    poi.amen(pc, keys, "a1", budget=300)
    try:   # 배정 예정 초등학교: 통학구역(학구도) 안에 들면 — 단지·분양권 페이지와 같은 방식 (입주 때 구역이 바뀔 수 있어 '예정')
        import schoolzone
        poi.assign(pc, keys + [f"sub:{h['id']}" for h in rec], schoolzone.load(store, sd["key"], now.replace(tzinfo=None)), "z3", budget=300)
    except Exception as e:
        print(f"⚠️ 청약 배정학교 건너뜀: {str(e)[:120]}")
    poi.save(ppath, pc)
    lpath = os.path.join(store, "pdflink.json")   # 모집공고문 PDF 주소 (청약홈 공고 페이지에서 한 번만)
    try:
        with open(lpath, encoding="utf-8") as f:
            lc = json.load(f)
    except Exception:
        lc = {}
    import notice
    pdfs = {h["id"]: notice.pdf_url(h, lc, now.replace(tzinfo=None)) for h in mine}
    spath = os.path.join(store, "sublink.json")   # 모집공고문의 지하철역 연결 문장 (단지마다 한 번) — 청약 중 먼저, 분양기록은 최신 공고부터
    try:
        with open(spath, encoding="utf-8") as f:
            sc = json.load(f)
    except Exception:
        sc = {}
    sls, nsl = {}, 0
    for h in list(mine) + sorted(rec, key=lambda x: x.get("pbl") or "", reverse=True):
        c = sc.get(h["id"])
        if notice.sl_fresh(c, h):
            sls[h["id"]] = c[2]
            continue
        if notice.SL_BUDGET[0] <= 0 or nsl >= notice.SL_PER:
            continue
        nsl += 1
        link = pdfs.get(h["id"]) if h["id"] in pdfs else notice.pdf_url(h, lc, now.replace(tzinfo=None))
        sls[h["id"]] = notice.sublink_get(h, link, sc, now.replace(tzinfo=None))
    with open(spath, "w", encoding="utf-8") as f:
        json.dump(sc, f, ensure_ascii=False, separators=(",", ":"))
    sbal = {k: (sc.get(k) or [])[3] for k in sls if len(sc.get(k) or []) > 3 and sc[k][3]}   # 같은 공고문에서 읽은 발코니 확장비 (분양기록 '분양가 → 지금 시세'에 포함)
    print(f"🚇 역 연결 {sd['short']}: 확장비 {len(sbal)}곳 · 읽음 {sum(1 for h in list(mine) + rec if (sc.get(h['id']) or [0, 0, None])[2] is not None)}/{len(mine) + len(rec)} · 찾음 {sum(1 for v in sls.values() if v)}")
    with open(lpath, "w", encoding="utf-8") as f:
        json.dump(lc, f, ensure_ascii=False, separators=(",", ":"))
    kpath = os.path.join(store, "hpkw.json")   # 분양 홈페이지가 내세우는 주변 장소 (카카오로 근처 확인된 이름만)
    try:
        with open(kpath, encoding="utf-8") as f:
            kc = json.load(f)
    except Exception:
        kc = {}
    import hpkw
    coords = {h["id"]: (p["x"], p["y"]) for h in mine for p in [pc.get(f"sub:{h['id']}") or {}] if p.get("x") and p.get("y")}
    kws = hpkw.collect(sorted(({"id": h["id"], "hp": hp_url(h.get("hp")), "pbl": h.get("pbl") or ""} for h in mine), key=lambda x: x["pbl"], reverse=True),
                       kc, coords, now.replace(tzinfo=None))
    with open(kpath, "w", encoding="utf-8") as f:
        json.dump(kc, f, ensure_ascii=False, separators=(",", ":"))
    xpath = os.path.join(store, "subinfo.json")   # 모집공고문에서 읽은 발코니 확장비 · 중도금 조건 (단지마다 한 번)
    try:
        with open(xpath, encoding="utf-8") as f:
            xc = json.load(f)
    except Exception:
        xc = {}
    xs = {}
    notice.X_BUDGET[0] = int(os.environ.get("SUBINFO_MAX", "12"))   # 시도마다 따로 — 전 시도 합쳐 40곳이면 앞쪽 시도(서울·경기)에서 다 써서 부산 등은 계속 못 읽음 (12.25 괴정역)
    for h in sorted(mine, key=lambda x: x.get("pbl") or "", reverse=True):   # 최신 공고부터
        if not (h["id"] in notices and notices[h["id"]].get("bal")):
            xs[h["id"]] = notice.extra(h, pdfs.get(h["id"]), xc, now.replace(tzinfo=None))
    CX_NEAR_R[0] = __import__("complex").NEAR_R
    mxy = [(float(q["x"]), float(q["y"])) for h in mine for q in [pc.get(f"sub:{h['id']}") or {}] if q.get("x") and q.get("y")]
    for c in houses:   # 비교용 분양 단지: 이 시도 · 입주 전 · 좌표(청약·분양권 주변정보)가 있는 곳
        mv = c.get("mvn") or ""
        q = pc.get(f"sub:{c.get('id')}") or pc.get(f"pre:{c.get('id')}") or {}
        if "신혼희망" in (c.get("name") or ""):   # 신혼희망타운: 신혼부부만 청약 · 시세보다 크게 낮은 공공주택이라 일반 단지와 나란히 비교하지 않음 (12.27)
            continue
        if len(mv) == 6 and mv >= mv0 and q.get("x") and q.get("y") and c.get("types") and sido_of(c.get("addr")) == sd["key"]:
            CANDS.append((float(q["x"]), float(q["y"]), c, nkey(re.sub(r"\(.*?\)", "", c.get("name") or ""))))
    notice.X_BUDGET[0] = int(os.environ.get("SUBINFO_CMP_MAX", "6"))   # 비교에 들어가는데 확장비를 모르는 분양 단지 — 공고문을 시도마다 조금씩 읽음 (12.27)
    nb = 0
    for px, py, c, _ in sorted(CANDS, key=lambda z: z[2].get("pbl") or "", reverse=True):
        if notice.X_BUDGET[0] <= 0 or nb >= 3 * int(os.environ.get("SUBINFO_CMP_MAX", "6")):   # 공고 페이지를 못 찾는 곳이 많아도 몇 번만
            break
        if bal_of(c["id"]) or not any(poi._dist(px, py, x, y) <= CX_NEAR_R[0] for x, y in mxy):
            continue
        link = notice.pdf_url(c, lc, now.replace(tzinfo=None))   # 공공분양(LH·SH)은 청약홈에 공고문 PDF 가 없어 '' → '확장비 별도' 로 둠
        if link:
            notice.extra(c, link, xc, now.replace(tzinfo=None))
            nb += 1
    with open(xpath, "w", encoding="utf-8") as f:
        json.dump(xc, f, ensure_ascii=False, separators=(",", ":"))
    with open(lpath, "w", encoding="utf-8") as f:
        json.dump(lc, f, ensure_ascii=False, separators=(",", ":"))
    unk = {c["id"] for px, py, c, _ in CANDS if not bal_of(c["id"]) and any(poi._dist(px, py, x, y) <= CX_NEAR_R[0] for x, y in mxy)}
    print(f"🏗️ 주변 분양 비교 {sd['short']}: 후보 {len(CANDS)}곳 · 공고문 읽음 {nb}곳 · 아직 모름 {len(unk)}곳")
    out = []
    for h in mine:
        code, gname = gu_of(h["addr"])
        dong = next((w for w in h["addr"].split() if w[-1] in "동리가읍면" and not w[0].isdigit()), "")
        by = defaultdict(list)
        for t in h.get("types", []):
            if len(t) >= 4 and t[3]:
                ty = _ty(t[0])
                if ty:
                    by[ty].append(t[3])
        avg = {ty: round(sum(v) / len(v)) for ty, v in by.items()}
        cm = h.get("cmp") or {}

        def lab(ty):
            m = re.match(r"\s*0*(\d+(?:\.\d+)?)", ty)
            return f"{int(float(m.group(1)))}{re.sub(r'[^A-Za-z]', '', ty[m.end():]).upper()}" if m else ty
        cmpd = {lab(k): v for k, v in (cm.get("c") or {}).items()}
        score = {lab(k): v for k, v in (cm.get("s") or {}).items()}
        req = sum((v[1] or 0) for v in cmpd.values()); sup = sum((v[2] or 0) for v in cmpd.values())
        p = pc.get(f"sub:{h['id']}") or {}
        nt = notices.get(h["id"]) or {}
        out.append({
            "id": h["id"], "n": h["name"], "g": gname.split()[-1] if gname else "", "d": dong, "addr": h["addr"],
            "tot": h.get("total") or 0, "mv": h.get("mvn") or "", "b": h.get("builder") or "", "kind": h.get("kind") or "",
            "reg": h.get("reg") or [], "sch": h.get("sch") or {}, "pbl": (h.get("pbl") or "").replace("-", ""), "url": h.get("url") or "",
            "avg": avg, "ty": [[t[2], round(t[0], 2), t[1], t[5] if len(t) > 5 else None, t[3], round(t[6], 2) if len(t) > 6 and t[6] else None]
                   for t in h.get("types", []) if len(t) >= 4],   # [타입, 전용, 세대, 특별공급, 최고 분양가, 공급면적]
            "hp": hp_url(h.get("hp")), "tel": h.get("tel") or "", "pdf": pdfs.get(h["id"]) or "",   # 분양 홈페이지 · 모델하우스 전화 · 모집공고문 PDF
            "bd": nt.get("bd", 0), "fl": nt.get("fl", 0),
            "cmp": cmpd, "score": score, "cr": round(req / sup, 1) if sup and req else None,   # 1순위 해당지역 경쟁률 · 당첨 가점
            "poi": {k: p.get(k) for k in ("sc", "st", "bus", "ac", "fd", "mt") if p.get(k) is not None},
            **({"sca": 1} if (p.get("as") or [[None, None]])[0][1] else {}),   # 배정 예정 (도보 시간을 못 구하면 가까운 학교 그대로)
            "xy": [p["y"], p["x"]] if p.get("x") and p.get("y") else None,   # 위 단지정보 카드 '지도' 버튼
            **near_of(p, code, h),
        })
        x = xs.get(h["id"]) or {}
        bal = nt.get("bal") or x.get("bal") or sbal.get(h["id"])
        if bal:
            out[-1]["bal"] = bal   # 타입별 발코니 확장비(만원) 또는 {_in:1} = 분양가에 포함
        if x.get("mid"):
            out[-1]["mid"] = x["mid"]
        if x.get("ct"):
            out[-1]["ct"] = x["ct"]   # 계약 조건 {c 계약금% · m 중도금% · b 잔금% · n 횟수 · mp 회차% · d 날짜 · k · f 1차 정액(만원) · d30}
        if x.get("air"):
            out[-1]["air"] = x["air"]   # 시스템 에어컨 [[대수, 최저 만원, 최고 만원]]
        hh = max(nt.get("total") or 0, x.get("total") or 0)
        if hh > (out[-1]["tot"] or 0):
            out[-1]["hh"] = hh   # 모집공고문 '공급규모 총 N세대' (조합원·임대 포함 단지 전체)
        if sls.get(h["id"]):
            out[-1]["sl"] = sls[h["id"]]   # 모집공고문: 지하철역 연결 {st, m, ug, plan, x}   # free 무이자 · defer 이자후불제
        if kws.get(h["id"]):
            out[-1]["hk"] = kws[h["id"]]   # 분양사가 강조하는 곳 (칩)
        if h["id"] in old:
            out[-1]["o"] = 1   # 청약 목록에서 숨김
        if out[-1].get("sca"):
            out[-1]["poi"]["sc"] = p["as"][0][:2]
        IDS[h["id"]] = sdir
        if h["id"] not in skip:
            SEARCH.append([h["name"], f"{sd['short']} {out[-1]['g']} · 분양".replace("  ", " "), f"sub.html?s={sdir}#{h['id']}", 0])
    rout = recs(rec, pc, sd, sdir, gu_of, apt_pages, moved or {}, notices, sls, sbal, pre_by=pre_by, now=now)
    for o in out:
        ev = events(o["sch"], today)
        if ev:
            EV[f"sub.html?s={sdir}#{o['id']}"] = {"n": o["n"], "ev": ev}
    for o in out:   # 지도: 좌표 있는 단지 · 일정(계약 포함)이 다 끝났으면 1 ('분양' 빨간 말풍선)
        last = max([v for v in (o["sch"] or {}).values() if v] or [""])
        if o["xy"]:
            MAP.append([o["id"], o["n"], o["xy"][0], o["xy"][1], sdir, 1 if last and last < today else 0])
    os.makedirs(os.path.join(site, "sub"), exist_ok=True)
    with open(os.path.join(site, "sub", f"{sdir}.json"), "w", encoding="utf-8") as f:
        json.dump({"today": today, "h": out}, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(site, "sub", f"rec_{sdir}.json"), "w", encoding="utf-8") as f:   # 분양기록 상세 (검색에서 고를 때만 받음)
        json.dump({"today": today, "h": rout}, f, ensure_ascii=False, separators=(",", ":"))
    return sum(1 for o in out if not o.get("o")), len(out)


def _lab(ty):
    m = re.match(r"\s*0*(\d+(?:\.\d+)?)", ty)
    return f"{int(float(m.group(1)))}{re.sub(r'[^A-Za-z]', '', ty[m.end():]).upper()}" if m else ty


def _match(kx, x, y, name, hid, moved):
    """분양기록 단지 → 실거래 단지 (complex.NEARK 행): 분양권에서 옮겨 간 단지번호가 있으면 그것, 없으면 600m 안 이름이 비슷한 가장 가까운 단지."""
    from difflib import SequenceMatcher
    if hid in moved:
        r = next((e for e in kx if e[2] == moved[hid]), None)
        if r:
            return r
    if not x or not y:
        return None
    x, y, nk, best = float(x), float(y), nkey(re.sub(r"^\S+[시군구]\s+\S+[동리읍면가]\s+", "", name)), None
    for e in kx:
        if abs(e[0] - x) > 0.008 or abs(e[1] - y) > 0.006:
            continue
        d = poi._dist(x, y, e[0], e[1])
        ek = nkey(e[3])
        if d <= 600 and ek and nk and (min(len(ek), len(nk)) >= 3 and (ek in nk or nk in ek) or SequenceMatcher(None, ek, nk).ratio() >= 0.6) and (not best or d < best[0]):
            best = (d, e)
    return best and best[1]


def recs(rec, pc, sd, sdir, gu_of, apt_pages, moved, notices=None, sls=None, sbal=None, pre_by=None, now=None):
    """분양기록 상세 행 — 청약 상세와 같은 모양 + r(분양기록) · now {타입: [1년 최고가, 'yy.mm', 최근 거래가, 'yy.mm']} · ak(단지 페이지)
    입주 전 단지(분양권 페이지 있음): pre=1 · now 는 분양권 실거래 · ak 는 분양권 페이지"""
    CX = __import__("complex")
    kx, out, hit = CX.NEARK.get(sd["key"]) or [], [], 0
    ym = lambda d: f"{str(d)[2:4]}.{str(d)[4:6]}"
    for h in rec:
        code, gname = gu_of(h["addr"])
        dong = next((w for w in h["addr"].split() if w[-1] in "동리가읍면" and not w[0].isdigit()), "")
        cm = h.get("cmp") or {}
        cmpd = {_lab(k): v for k, v in (cm.get("c") or {}).items()}
        score = {_lab(k): v for k, v in (cm.get("s") or {}).items()}
        req = sum((v[1] or 0) for v in cmpd.values()); sup = sum((v[2] or 0) for v in cmpd.values())
        p = pc.get(f"sub:{h['id']}") or {}
        o = {"id": h["id"], "n": h["name"], "g": gname.split()[-1] if gname else "", "d": dong, "addr": h["addr"],
             "tot": h.get("total") or 0, "mv": h.get("mvn") or "", "b": h.get("builder") or "", "kind": h.get("kind") or "",
             "reg": h.get("reg") or [], "sch": {}, "pbl": (h.get("pbl") or "").replace("-", ""), "url": h.get("url") or "", "r": 1,
             "avg": {}, "near": {}, "ty": [[t[2], round(t[0], 2), t[1], t[5] if len(t) > 5 else None, t[3], round(t[6], 2) if len(t) > 6 and t[6] else None]
                                         for t in h.get("types", []) if len(t) >= 4],
             "cmp": cmpd, "score": score, "cr": round(req / sup, 1) if sup and req else None,
             "poi": {k: p.get(k) for k in ("sc", "st", "bus", "ac", "fd", "mt") if p.get(k) is not None},
             "xy": [p["y"], p["x"]] if p.get("x") and p.get("y") else None}
        if (p.get("as") or [[None, None]])[0][1]:
            o["sca"] = 1; o["poi"]["sc"] = p["as"][0][:2]
        bal = ((notices or {}).get(h["id"]) or {}).get("bal") or (sbal or {}).get(h["id"])
        if bal:
            o["bal"] = bal   # 모집공고문에서 읽은 발코니 확장비 (분양권 페이지 때 읽어 둔 것)
        if (sls or {}).get(h["id"]):
            o["sl"] = sls[h["id"]]
        mv0 = now.strftime("%Y%m") if now else "999999"
        if (h.get("mvn") or "") >= mv0 and (pre_by or {}).get(h["id"]):   # 입주 전: 지금 시세 = 분양권 거래 (최근 1년 타입별 최고가 · 최근 거래)
            d1y = int(f"{now.year - 1}{now:%m%d}")
            best, last = {}, {}
            for dt, pr, _f, a in pre_by[h["id"]]:
                if dt < d1y or not a or not pr:
                    continue
                ty = str(int(float(a)))
                if ty not in best or pr > best[ty][0]:
                    best[ty] = [pr, dt]
                if ty not in last or dt >= last[ty][1]:
                    last[ty] = [pr, dt]
            o["pre"] = 1
            q = pc.get(f"pre:{h['id']}") or {}
            if q.get("x") and q.get("y"):   # 분양권 페이지와 같은 좌표·걸리는 시간
                o["poi"] = {k: q.get(k) for k in ("sc", "st", "bus", "ac", "fd", "mt") if q.get(k) is not None}
                o["xy"] = [q["y"], q["x"]]
                o.pop("sca", None)
                if (q.get("as") or [[None, None]])[0][1]:
                    o["sca"] = 1; o["poi"]["sc"] = q["as"][0][:2]
            o["now"] = {ty: [b[0], ym(b[1]), last[ty][0], ym(last[ty][1])] for ty, b in best.items()}
            o["ak"] = f"{sdir}/pre/{h['id']}.html"
            out.append(o)
            REC.append([h["id"], h["name"], "전남광주" if sd["short"] == "광주전남" else sd["short"], o["g"], dong, o["tot"], o["pbl"][:6], o["mv"], sdir])
            continue
        m = _match(kx, p.get("x"), p.get("y"), h["name"], h["id"], moved)
        if m:
            hit += 1
            hh = (CX.PAGE_INFO.get(f"{sdir}/{m[2]}") or (None,))[0]
            if hh and hh > (o["tot"] or 0):
                o["hh"] = hh   # 단지 전체 세대수 (단지 페이지와 같은 값) — 분양한 세대보다 많으면 '총 N세대 (분양 M세대)'
            q = pc.get(m[2]) or {}
            if q.get("x") and q.get("y"):   # 실거래 단지와 이어지면 단지 페이지와 같은 좌표·걸리는 시간 (학교·역 분이 단지정보와 다르지 않게)
                o["poi"] = {k: q.get(k) for k in ("sc", "st", "bus", "ac", "fd", "mt") if q.get(k) is not None}
                o["xy"] = [q["y"], q["x"]]
                o.pop("sca", None)
                if (q.get("as") or [[None, None]])[0][1]:
                    o["sca"] = 1; o["poi"]["sc"] = q["as"][0][:2]
            o["now"] = {ty: [v[0], ym(v[1]), v[2], ym(v[3])] for ty, v in m[4].items()}
            if m[2] in apt_pages:
                o["ak"] = f"{sdir}/apt/{m[2]}.html"
        out.append(o)
        REC.append([h["id"], h["name"], "전남광주" if sd["short"] == "광주전남" else sd["short"], o["g"], dong, o["tot"], o["pbl"][:6], o["mv"], sdir])
    if rec:
        print(f"📜 분양기록 {sd['short']}: {len(rec)}곳 (입주 전·분양권 {sum(1 for o in out if o.get('pre'))} · 좌표 {sum(1 for o in out if o['xy'])} · 실거래 단지 연결 {hit})")
    return out


def write_map(site, pre=()):   # pre: 분양권 거래(페이지)가 생긴 주택관리번호 → 일정 끝난 단지는 '분양' 마커 빼고 일반 말풍선으로
    """지도에 띄울 청약 단지 (전 시도) → sub/map.json"""
    os.makedirs(os.path.join(site, "sub"), exist_ok=True)
    with open(os.path.join(site, "sub", "map.json"), "w", encoding="utf-8") as f:
        json.dump([m for m in MAP if not (m[5] and m[0] in pre)], f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(site, "sub", "rec.json"), "w", encoding="utf-8") as f:   # 분양기록 검색 목록 (팝업을 열 때만 받음)
        json.dump(sorted({r[0]: r for r in REC}.values(), key=lambda r: r[6], reverse=True), f, ensure_ascii=False, separators=(",", ":"))
