"""분양권 단지 페이지 (/{시도}/pre/{청약홈 주택관리번호}.html).

- 청약홈: 입주예정월 · 타입(84A…)별 공급세대 · 최고 분양가
- 입주자모집공고문(PDF): 타입·층별 분양가, 총 세대수 (notice.py) — 못 읽으면 최고 분양가 기준
- 분양권 실거래: 최근 13개월(store/pre) + 과거(history 브랜치 pre_{시도}.json.gz, 2020년~)
"""
import gzip
import json
import os
import re
from collections import Counter, defaultdict

import notice
import poi

PRE_DIR = "pre"


MANUAL_BAL = None


def jibun_q(addr):
    """'부산광역시 해운대구 재송동 856-6번지 일원' → '부산광역시 해운대구 재송동 856-6' (지도 검색: 지번이면 그 땅만)."""
    m = re.match(r"\s*(.*?[동리가읍면]\s+(?:산\s*)?\d+(?:-\d+)?)(?:번지|\s|$|,|\()", addr or "")
    return re.sub(r"([가-힣])\d+동(?=\s)", r"\1동", m.group(1)) if m else ""   # 대연3동(행정동) → 대연동


def balcony(h, nt, types):
    """타입별 발코니 확장비(만원): 공고문에서 읽은 값 + 수동 입력(tools/balcony_manual.json, 우선)."""
    global MANUAL_BAL
    if MANUAL_BAL is None:
        try:
            with open(os.path.join(os.path.dirname(__file__) or ".", "tools", "balcony_manual.json"), encoding="utf-8") as f:
                MANUAL_BAL = {k.replace(" ", ""): v for k, v in json.load(f).items() if not k.startswith("_")}
        except Exception:
            MANUAL_BAL = {}
    out = {k: v for k, v in (nt.get("bal") or {}).items() if not k.startswith("_") and 300 <= v <= 6000}
    name = h["name"].replace(" ", "")
    man = next((v for k, v in MANUAL_BAL.items() if k in name or name in k), None)
    if man:
        for t in types:
            lab = t[2]
            g = lab.rstrip("ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz")
            if lab in man:
                out[lab] = man[lab]
            elif g in man:
                out[lab] = man[g]
    for t in types:   # 공고문 표에서 못 찾은 타입 = 같은 전용 평형(84A ↔ 84B, 차이 1㎡ 미만) 타입의 확장비 (보통 같은 금액)
        if t[2] not in out:
            sib = [out[x[2]] for x in types if x[2] in out and int(x[4]) == int(t[4])]
            if sib and max(sib) - min(sib) <= max(sib) * 0.1:
                out[t[2]] = round(sum(sib) / len(sib) / 10) * 10
    return out


def clean_prices(prices, types):
    """공고문에서 읽은 층별 분양가 중 그 타입 최고 분양가(청약홈)의 70% 미만·102% 초과 줄은 뺌
    (대지비·건축비 칸이나 다른 타입 금액이 섞여 읽힌 줄 — 1층도 보통 최고가의 80% 이상)."""
    tops = {t[2]: t[3] for t in types if len(t) > 3 and t[3]}
    out = {}
    for l, rows in prices.items():
        tp = tops.get(l)
        kept = [r for r in rows if not tp or tp * 0.7 <= r[2] <= tp * 1.02]
        if kept:
            out[l] = kept
    return out


def odd(p, ref):
    """분양가의 60% 미만 거래 = 일괄 매입·지분 거래 등 특이 거래 → [1] (프리미엄 평균·지도 요약에서 뺌, 목록엔 '특이'로)."""
    return [1] if ref and p < ref * 0.6 else []


def ipk(row, key):
    """입주권 거래면 행 8번째(t[7])에 1 (7번째 특이 칸은 0으로 채움)."""
    return row + [0] * (7 - len(row)) + [1] if key in IP else row


def label_of(types, area):
    """거래 전용면적 → 청약홈 약식표기 (가장 가까운 주택형, 같은 평형 안에서만)."""
    best = None
    for t in types:
        d = abs(t[4] - area)
        if int(t[4]) == int(area) or d < 1:
            if best is None or d < best[0]:
                best = (d, t)
    return best[1] if best else None


def same_area(types, t):
    """label_of 로 고른 주택형과 전용면적이 같은(±0.006) 다른 타입까지 — 2개 이상이면 거래만으로 타입을 못 가름."""
    return [x for x in types if abs(x[4] - t[4]) < 0.006]


def load_hist(hist_dir, key):
    p = os.path.join(hist_dir, f"pre_{key}.json.gz")
    if not os.path.exists(p):
        return {}
    with gzip.open(p, "rt", encoding="utf-8") as f:
        return json.load(f).get("apts", {})


def _fl(f):
    return int(f) if str(f).lstrip("-").isdigit() else 0


IP = set()   # 입주권 거래 (계약일, 금액, 층, 면적) — 거래 활발도엔 넣고 손바뀜(분양 세대 중 거래)엔 뺌 (12.25)
TNAMES = defaultdict(set)   # 주택관리번호 → 실거래(분양권) 단지명들 — 입주 후 매매 단지 찾을 때 (공고 이름과 다른 경우가 많음)


def group(sd, sdb, hist_dir, oldest_ym, houses, match_house):
    """분양권 거래 → {주택관리번호: [[계약일, 금액, 층, 면적]]} (최근 13개월 + 과거). 모집공고일 이전 거래는 같은 이름의 옛 단지라 뺌."""
    by = defaultdict(list)
    for t in sdb["pre"]["trades"]:
        h = match_house(houses, sd, t)
        if h:
            by[h["id"]].append([int(t["dt"]), t["p"], _fl(t["f"]), t["a"]])
            TNAMES[h["id"]].add(t["n"])
            if t.get("ip"):
                IP.add((int(t["dt"]), t["p"], _fl(t["f"]), t["a"]))
    for a in load_hist(hist_dir, sd["key"]).values():
        t = {"d": sd["codes"].get(a["c"], ""), "n": a["n"]}
        h = match_house(houses, sd, t)
        if h:
            by[h["id"]] += [[int(x[0]), x[1], _fl(x[2]), x[4]] for x in a["t"] if str(x[0])[:6] < oldest_ym]
            IP.update((int(x[0]), x[1], _fl(x[2]), x[4]) for x in a["t"] if len(x) > 6 and x[6] and str(x[0])[:6] < oldest_ym)
            TNAMES[h["id"]].add(a["n"])
    pbl = {h["id"]: int(re.sub(r"\D", "", h.get("pbl") or "")[:8] or 0) for h in houses}
    for hid in list(by):
        by[hid] = [r for r in by[hid] if r[0] >= pbl.get(hid, 0)]
        if not by[hid]:
            del by[hid]
    return by


def code_of(sd, house):
    """청약홈 주소 → 시군구 코드."""
    words = house["addr"].split() + (["세종시"] if house["addr"].replace(" ", "").startswith("세종") else [])
    gu = max((n for c, n in sd["codes"].items() if n.split()[-1] in words), key=len, default="")   # '강서구'를 '서구'로 오인하지 않게
    return next((c for c, n in sd["codes"].items() if n == gu), "")


def moving(by, houses, now):
    """입주예정월이 지난 분양권 단지 {주택관리번호: (단지 정보, 거래)} — 매매 단지가 생겼으면 그쪽으로 옮김."""
    ym = now.strftime("%Y%m")
    hmap = {h["id"]: h for h in houses}
    return {hid: (hmap[hid], rows) for hid, rows in by.items() if (hmap[hid].get("mvn") or "999999") <= ym}


_DANJI = re.compile(r"\s*\(?\s*\d+\s*단지\s*\)?")


def annex(houses, by, moved):
    """딸린 작은 단지 {작은 쪽 주택관리번호: 큰 쪽} — 이름이 'N단지'만 다르고 같은 날 공고·같은 동·같은 입주월,
    작은 쪽이 300세대 이하이면서 큰 쪽의 1/3 이하, 타입 이름이 겹치지 않을 때 (예: 힐스테이트 가야 2단지 81 → 1단지 406)."""
    grp = defaultdict(list)
    for h in houses:
        if not _DANJI.search(h.get("name") or "") or h["id"] in moved:
            continue
        dong = next((w for w in h["addr"].split() if w[-1] in "동리가읍면" and not w[0].isdigit()), "")
        grp[(" ".join(_DANJI.sub(" ", h["name"]).split()), dong, h.get("pbl"), h.get("mvn"))].append(h)
    out = {}
    for (base, dong, _, _), hs in grp.items():
        if len(hs) < 2 or not dong or not any(h["id"] in by for h in hs):
            continue
        tot = lambda h: h.get("total") or sum(t[1] for t in h.get("types", []) if len(t) >= 5)
        big = max(hs, key=tot)
        labs = {t[2] for t in big.get("types", []) if len(t) >= 5}
        for h in hs:
            if h is big or not tot(h) or tot(h) > 300 or tot(h) * 3 > tot(big):
                continue
            mine = {t[2] for t in h.get("types", []) if len(t) >= 5}
            if mine & labs:
                continue
            labs |= mine
            out[h["id"]] = big["id"]
    return out


def build(sd, sdir, sdb, hist_dir, oldest_ym, now, env, site, l2slug, l2_of, houses, match_house, store, site_url,
          by=None, moved=None, ranks=None):
    """시도 하나의 분양권 페이지. moved {주택관리번호: 매매 단지번호}: 입주 후 매매 단지로 옮겨 간 곳 → 주소만 넘김.
    (주택관리번호 집합, 검색 목록, 주소 목록) 반환."""
    moved = moved or {}
    by = by if by is not None else group(sd, sdb, hist_dir, oldest_ym, houses, match_house)
    hmap = {h["id"]: h for h in houses}
    ppath = os.path.join(store, "poi.json")   # 주변 정보 (단지 페이지와 같은 저장소, 키 'pre:주택관리번호')
    pcache = poi.load(ppath)

    def clean(addr):
        a = re.sub(r"\(.*?\)|번지|일원|외\s*\d+\s*필지|일대", " ", addr.replace(sd["sido"], sd["short"]))
        return " ".join(a.split())
    poi.update(pcache, {f"pre:{hid}": (clean(hmap[hid]["addr"]), hmap[hid]["name"]) for hid in by if hid not in moved},
               now, budget=300)
    import schoolzone
    poi.assign(pcache, [f"pre:{hid}" for hid in by], schoolzone.load(store, sd["key"], now.replace(tzinfo=None)), "z3")
    poi.amen(pcache, [f"pre:{hid}" for hid in by], "a1", budget=300)   # 학원·음식점·대형마트 (단지분석 주변 정보)
    poi.mid(pcache, [f"pre:{hid}" for hid in by], schoolzone.load_mid(store, sd["key"], now.replace(tzinfo=None)), "m1", budget=300)   # 중학교 배정 구역
    poi.save(ppath, pcache)
    npath = os.path.join(store, "notice.json")
    cache = notice.load(npath)
    budget = [int(os.environ.get("NOTICE_MAX", "40"))]
    tpl = env.get_template("pre.html")
    out_dir = os.path.join(site, sdir, PRE_DIR)
    os.makedirs(out_dir, exist_ok=True)
    l2_name = {l["key"]: l["name"] for l in sd["l2"]}
    done, search, urls = set(), [], []
    for hid, seq in moved.items():   # 예전 분양권 주소 → 매매 단지 페이지
        with open(os.path.join(out_dir, f"{hid}.html"), "w", encoding="utf-8") as f:
            to = f"../apt/{seq}.html"
            f.write(f'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url={to}">'
                    f'<link rel="canonical" href="{to}"><script>location.replace("{to}")</script>')
    # 평균 분양가 ÷ 최고 분양가 비율 (공고문을 읽은 타입들의 중간값) — 못 읽은 타입은 최고 분양가 × 이 비율로 평균 추정
    ratios = []
    for hh in houses:
        pr = clean_prices((cache.get(hh["id"]) or {}).get("prices") or {}, hh.get("types", []))
        for t in hh.get("types", []):
            if len(t) >= 4 and t[3] and pr.get(t[2]):
                ratios.append(sum(r[2] for r in pr[t[2]]) / len(pr[t[2]]) / t[3])
    ratios.sort()
    g_ratio = ratios[len(ratios) // 2] if ratios else 0.95

    xby = defaultdict(list)   # 계약 해제 분양권 (최근 수집분) — 목록에만 회색 '해제'로 표시, 통계 제외
    for t in sdb["pre"].get("cx", []):
        h = match_house(houses, sd, t)
        if h:
            xby[h["id"]].append([int(t["dt"]), t["p"], _fl(t["f"]), t["a"]])
    tdb, _td = defaultdict(list), now.strftime("%Y%m%d")   # 그날 새로 공개된 분양권 (지도 '오늘' 버튼 · 1.1)
    for t in sdb["pre"]["trades"]:
        if t.get("seen") == _td:
            h = match_house(houses, sd, t)
            if h:
                tdb[h["id"]].append([int(t["dt"]), t["p"], _fl(t["f"]), round(float(t["a"]), 2)])
    kidx = None
    ax = annex([h for h in houses if code_of(sd, h)], by, moved)   # 딸린 작은 단지(2단지 등) → 큰 단지 페이지에 합침
    kids, own_ty = defaultdict(list), {}   # own_ty: 합친 거래 → 원래 단지 타입 (타입은 자기 단지 안에서만 고름)
    for sm, bg in ax.items():
        kids[bg].append(sm)
        for r in by.get(sm, []):
            own_ty[tuple(r)] = [t for t in hmap[sm].get("types", []) if len(t) >= 5]
        for r in by.get(bg, []):
            own_ty.setdefault(tuple(r), [t for t in hmap[bg].get("types", []) if len(t) >= 5])
        by[bg] = list(by.get(bg, [])) + list(by.pop(sm, []))
        xby[bg] += xby.pop(sm, [])
        tdb[bg] += tdb.pop(sm, [])
        with open(os.path.join(out_dir, f"{sm}.html"), "w", encoding="utf-8") as f:   # 작은 단지 주소 → 합친 페이지
            f.write(f'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url={bg}.html">'
                    f'<link rel="canonical" href="{bg}.html"><script>location.replace("{bg}.html")</script>')
        done.add(sm)
    if ax:
        print(f"🔗 {sd['short']}: 딸린 단지 합침 " + ", ".join(f"{hmap[s]['name']} → {hmap[b]['name']}" for s, b in ax.items()))
    for hid, rows in sorted(by.items(), key=lambda kv: -len(kv[1])):
        if hid in moved:
            continue
        h = hmap[hid]
        nt = notice.get(h, cache, now.replace(tzinfo=None), budget) or {}
        if kids.get(hid):   # 합친 단지: 이름에서 'N단지' 빼고, 타입·세대·공고문(분양가·확장비) 합침
            hs = [h] + [hmap[k] for k in kids[hid]]
            nts = [nt] + [notice.get(x, cache, now.replace(tzinfo=None), budget) or {} for x in hs[1:]]
            h = dict(h, name=" ".join(_DANJI.sub(" ", h["name"]).split()), total=sum((x.get("total") or 0) for x in hs) or None,
                     types=[t for x in hs for t in x.get("types", [])])
            nt = dict(nt, prices={k: v for x in reversed(nts) for k, v in (x.get("prices") or {}).items()},
                      bal={k: v for x in reversed(nts) for k, v in (x.get("bal") or {}).items()},
                      air={k: v for x in reversed(nts) for k, v in (x.get("air") or {}).items()},
                      total=sum(x.get("total") or 0 for x in nts) if all(x.get("total") for x in nts) else 0,
                      pk=sum(x.get("pk") or 0 for x in nts) if all(x.get("pk") for x in nts) else 0,
                      bd=sum(x.get("bd") or 0 for x in nts), fl=max(x.get("fl") or 0 for x in nts))
        types = [t for t in h.get("types", []) if len(t) >= 5]
        if not types:
            continue
        prices = clean_prices(nt.get("prices") or {}, h.get("types", []))   # 읽은 타입만 층별, 나머지는 추정 평균 분양가
        own = [sum(r[2] for r in prices[t[2]]) / len(prices[t[2]]) / t[3] for t in h.get("types", [])
               if len(t) >= 4 and t[3] and prices.get(t[2])]
        ratio = sorted(own)[len(own) // 2] if own else g_ratio
        est = {t[2]: round(t[3] * ratio / 10) * 10 for t in h.get("types", []) if len(t) >= 4 and t[3]}
        bal = balcony(h, nt, types)   # 타입별 발코니 확장비(만원) — 분양권 거래가에 포함돼 프리미엄에서 뺌
        air = {k: v for k, v in (nt.get("air") or {}).items() if 100 <= v <= 3000}   # 시스템 에어컨(가장 많이 다는 안, 만원) — 거래가에 포함되는 경우가 많아 같이 뺌
        trades = []
        for dt, p, f, a in sorted(rows, key=lambda r: -r[0]):
            tys = own_ty.get((dt, p, f, a)) or types
            t = label_of(tys, a)
            if not t:
                continue
            cand = same_area(tys, t)
            if len(cand) > 1:   # 같은 면적 타입이 여럿(디에이치 방배 84A·84C 둘 다 84.98)이면 신고 자료로 못 가름 → 면적 숫자로, 분양가는 후보 중 가장 낮은 값 (프리미엄은 화면에 '추정') (12.24~, 예전엔 후보 평균)
                bs = [notice.price_at(prices, c[2], f, c[3]) if prices else 0 for c in cand]
                ref = min((b or est.get(c[2]) or c[3]) + bal.get(c[2], 0) + air.get(c[2], 0) for b, c in zip(bs, cand))
                trades.append(ipk([dt, p, f, f"{int(a * 100 + 1e-6) / 100:g}", ref, 1 if all(bs) else 0] + odd(p, ref), (dt, p, f, a)))
                continue
            base = notice.price_at(prices, t[2], f, t[3]) if prices else 0
            ref = (base or est.get(t[2]) or t[3]) + bal.get(t[2], 0) + air.get(t[2], 0)
            trades.append(ipk([dt, p, f, t[2], ref, 1 if base else 0] + odd(p, ref), (dt, p, f, a)))
        if not trades:
            continue
        gu = max((n for c, n in sd["codes"].items() if n.split()[-1] in h["addr"].split()), key=len, default="")   # '강서구'를 '서구'로 오인하지 않게
        code = next((c for c, n in sd["codes"].items() if n == gu), "")
        crumbs = [("전국", "../../index.html"), (sd["short"], "../index.html")]
        l2k = l2_of.get(code)
        if l2k and len(sd["l2"]) > 1:
            crumbs.append((l2_name[l2k], f"../{l2slug[l2k]}.html"))
        crumbs.append((h["name"], None))
        mv = h.get("mvn") or ""
        gen = sum(t[1] for t in types)
        total = nt.get("total") if nt.get("total", 0) >= gen else 0
        hh = f"총 {total:,}세대 (일반분양 {h.get('total') or gen:,})" if total and total != (h.get("total") or gen) else f"분양 {h.get('total') or gen:,}세대"
        gen_n = h.get("total") or gen
        mvd = len(mv) == 6 and mv <= now.strftime("%Y%m")   # 입주월이 지났으면 '입주' (등기 전이라 아직 분양권으로 신고되는 단지)
        meta = f"{mv[2:4]}년 {int(mv[4:6])}월 {'입주' if mvd else '입주예정'}" if len(mv) == 6 else ""
        hh_all = total or gen_n
        pk = round(nt["pk"] / hh_all, 1) if nt.get("pk") and hh_all and 0.3 <= nt["pk"] / hh_all <= 4 else 0
        # ty: [타입, 세대, 최고 분양가, 평, 전용] — 지도 카드는 같은 전용(84A·84B)을 한 평형으로 묶음
        data = {"ty": [[t[2], t[1], t[3], int(round(t[6] / 3.3, 1)) if len(t) > 6 and t[6] else round(t[4] / 0.75 / 3.3058), t[4]] for t in types], "t": trades, "bal": bal, "air": air, "bin": 1 if (nt.get("bal") or {}).get("_in") and not bal else 0, "scan": sorted(prices), "est": est, "hh": hh_all, "gen": gen_n,
                "rng": {l: [min(r[2] for r in v), max(r[2] for r in v)] for l, v in (prices or {}).items()}}
        xs = [[dt, p, f, t[2]] for dt, p, f, a in sorted(xby.get(hid, []), key=lambda r: -r[0]) for t0 in [label_of(types, a)] if t0 for t in [t0 if len(same_area(types, t0)) == 1 else [0, 0, f"{int(a * 100 + 1e-6) / 100:g}"]]]
        if xs:
            data["x"] = xs
        pp = pcache.get(f"pre:{hid}") or {}
        dong = next((w for w in h["addr"].split() if w[-1] in "동리가읍면" and not w[0].isdigit()), "")
        if pp.get("x"):   # 내 주변 단지(앱)
            import complex as _cx

            def _ar(lb):   # 타입 → 전용 정수 (84A·84B → 84) — 지도에서는 같은 평형으로 묶음
                ty = next((x for x in types if x[2] == lb or (str(lb).replace(".", "", 1).isdigit() and abs(x[4] - float(lb)) < 0.006)), None)
                return int(ty[4]) if ty else 0

            _tc = Counter(t[3] for t in trades)

            def _apy(k):   # 전용 정수 → 평 (그 전용에서 거래가 가장 많은 타입, 같으면 세대 많은 타입의 공급면적)
                ty = max((x for x in types if int(x[4]) == k), key=lambda x: (_tc.get(x[2], 0), x[1]), default=None)
                return _pyc(ty[2]) if ty else 0

            def _pyc(lb):   # 타입 → 평 (공고 공급면적) — 지도 평형 필터가 대표 타입 말고 다른 타입으로도 찾게
                ty = next((x for x in types if x[2] == lb or (str(lb).replace(".", "", 1).isdigit() and abs(x[4] - float(lb)) < 0.006)), None)
                return int(round(ty[6] / 3.3, 1)) if ty and len(ty) > 6 and ty[6] else round(ty[4] / 0.75 / 3.3058) if ty else 0
            _cx.GEO.append([h["name"], round(float(pp["y"]), 5), round(float(pp["x"]), 5), f"{sdir}/{PRE_DIR}/{hid}.html", " ".join(x for x in ((gu.split() or [""])[-1], dong) if x),
                            int(mv[:4]) if len(mv) >= 4 else 0, hh_all, [trades[0][0], trades[0][1], trades[0][2], trades[0][3]], "b",
                            (_gs := _cx.geo_sum([(int(t[0]), t[1], _ar(t[3])) for t in trades if _ar(t[3]) and len(t) < 7], [], now, _apy) or {}).get("h", 0),   # 같은 전용(84A·84B → 84)으로 묶어서
                            (lambda ty: int(round(ty[6] / 3.3, 1)) if ty and len(ty) > 6 and ty[6] else round(ty[4] / 0.75 / 3.3058) if ty else 0)(next((x for x in types if x[2] == trades[0][3] or (trades[0][3].replace(".", "", 1).isdigit() and abs(x[4] - float(trades[0][3])) < 0.006)), None)), dict(_gs, sd=sd["short"])])   # 평형: 공고 공급면적 · [11] 지도 요약 (같은 타입 1개월·3개월 평균, 최근 1개월 신고가)
            if tdb.get(hid):
                _cx.TODAY_NEW[f"{sdir}/{PRE_DIR}/{hid}.html"] = sorted(tdb[hid], key=lambda x: -x[0])
        # 주변 시세(반경 2km): 분양권 단지는 매매 단지 목록에 없어서 이 단지 분양권 거래(최근 1년 59·84 최고가)를 직접 넣음
        nearr, selfk = __import__("complex").near_at(sd["key"], pp.get("x"), pp.get("y")), f"../{PRE_DIR}/{hid}"   # near.js 링크: ../apt/ + ../pre/번호
        if pp.get("x"):
            d1y, sb = int(f"{now.year - 1}{now:%m%d}"), {}
            for dt, p, f, a in rows:
                ty = {59: "59", 84: "84"}.get(int(float(a))) if a and int(dt) >= d1y else None
                if ty and (ty not in sb or p > sb[ty][2]):
                    sb[ty] = [h["name"], dong, p, str(dt), selfk, 0.0, h.get("total") or 0, h.get("mvn") or "", 1]
            if sb:
                nearr = dict(nearr or {})
                for ty, r in sb.items():
                    nearr[ty] = sorted((nearr.get(ty) or []) + [r], key=lambda r: -r[2])[:5]
        cx = __import__("complex")
        if kidx is None:
            kidx = cx.kapt_index(sd["sido"])
        nl_fin = cx.nland_multi(h["name"], [r["name"] for r in kidx[1].get(dong, [])]
                                + [hmap[x]["name"] for x in by if x != hid and x in hmap and dong and dong in hmap[x]["addr"].split()])
        __import__("complex").FAV_SUM.setdefault(sdir, {})[f"{PRE_DIR}/{hid}"] = __import__("complex").fav_sum(
            [[int(t[0]), t[1]] for t in trades if len(t) < 7], [], now, pre=True)   # 관심단지 목록 요약 (12.29)
        pm = {"p": f"{sdir}/{PRE_DIR}/{hid}.html", "n": h["name"], "s": sdir, "g": l2_name.get(l2k, gu) if l2k and len(sd["l2"]) > 1 else gu,
              "d": dong, "y": int(mv) if len(mv) == 6 and mv.isdigit() else 0, "h": hh_all, "k": 1}   # 인기단지(실시간 검색)용
        ctx = {"ranks": (ranks or {}).get(hid, []), "sido_short": sd["short"], "pm": pm, "poi": pp if pp.get("x") else None, "name": h["name"], "nl_fin": nl_fin, "fav": [h["name"], f"{sd['short']} {gu} · 분양권", f"{sdir}/{PRE_DIR}/{hid}.html"], "addr": h["addr"].replace(sd["sido"], sd["short"]), "loc2": gu + (" " + next((w for w in h["addr"].split() if w[-1] in "동리가읍면" and not w[0].isdigit()), "") if gu else ""), "meta": meta, "crumbs": crumbs,
               "near": f"../near/{code}.json" if code else "", "nearr": nearr, "selfk": selfk, "mid": __import__("school").mid_card(__import__("complex").MIDX.get(sd["key"]), pp.get("mz"), gu), "near_base": "../apt/", "cmeta": {"hh": hh_all, "pk": pk, "ad": mv if len(mv) == 6 else "", "sc": (pp.get("as") or [None])[0] or pp.get("sc"), "sca": bool(pp.get("as")), "st": pp.get("st")},   # 단지비교용
               "root": "../../", "today": now.strftime("%Y%m%d"), "data": data, "map_q": jibun_q(h["addr"]) or f"{h['addr']} {h['name']}",
               "info": {"gen": h.get("total") or gen, "total": total, "mv": f"{mv[:4]}.{mv[4:]}" if len(mv) == 6 else "-",
                        "pbl": (h.get("pbl") or "")[:7].replace("-", "."), "builder": h.get("builder") or "-", "n": len(trades),
                        "hh": hh_all, "bd": nt.get("bd", 0), "mf": nt.get("fl", 0), "pk": pk},
               "page_url": f"{site_url}/{sdir}/{PRE_DIR}/{hid}",   # 대표 주소는 .html 없이
               "seo_title": f"{h['name']} 분양권 실거래가·프리미엄 ({sd['short']} {gu}) | 옆집얼마",
               "seo_desc": f"{h['name']} 분양권 실거래가와 타입·층별 분양가 대비 프리미엄, {'입주' if mvd else '입주예정'} {mv[:4]}년 — 옆집얼마"}
        with open(os.path.join(out_dir, f"{hid}.html"), "w", encoding="utf-8") as f:
            f.write(tpl.render(ctx))
        done.add(hid)
        search.append([h["name"], f"{sd['short']} {gu} · 분양권".strip(), f"{sdir}/{PRE_DIR}/{hid}.html", len(trades)])
        urls.append(ctx["page_url"])
    notice.save(npath, cache)
    scanned = sum(1 for hid in done if (cache.get(hid) or {}).get("prices"))
    print(f"🏗️ {sd['short']}: 분양권 페이지 {len(done)}개 (상세 분양가 읽음 {scanned}개)")
    return done, search, urls
