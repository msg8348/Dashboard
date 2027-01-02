"""전국 아파트 실거래 대시보드 생성기.

    python national.py            # 국토부 실거래 갱신(가능한 만큼) → site/ 아래 전국·시도·시군구 페이지 생성
    python national.py --no-fetch # 저장된 데이터로 페이지만 생성

저장 위치 (STORE_DIR, 기본 store/ — 워크플로에서 'data' 브랜치로 보관)
    store/{sale,pre,rent}/{시도코드}.json.gz   시도별 13개월 실거래 (매매·분양권·전월세)
    store/indicators.json                      분기마다 고정하는 시도별 지표단지
    store/regions.json                         지역 목록 (공동주택 단지 목록 API 확인 결과)

수집 순서: ① 어제까지 받았던 지역의 최근 3개월(신규 공개분 판별) ② 처음 받는 지역의 최근 3개월 ③ 나머지 과거 달.
호출 한도에 걸리면 그 출처는 멈추고 받은 데까지 저장한 뒤 다음 실행에서 이어 받는다.
"""
import argparse
import theme
import gzip
import hashlib
import json
import os
import re
import shutil
import time
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta

from jinja2 import Environment, FileSystemLoader

import Dashboard as D
import applyhome
import bldg
import complex as CX
D.PAGE_NAME = CX.CODE_DN   # 실거래 카드·리스트 이름 = 단지 페이지 이름 (같은 dict · 12.30)
import presale as PS
import kapt
import regions

KS_STUB = """<!doctype html><html lang="ko"><head><meta charset="utf-8"><meta name="robots" content="noindex,nofollow"><meta name="viewport" content="width=device-width,initial-scale=1,maximum-scale=1,user-scalable=no"><title>옆집얼마</title></head><body><script>
fetch('/ks/__KEY__.html', { cache: 'no-store' }).then(r => { if (!r.ok) throw r.status; return r.text(); }).then(h => { document.open(); document.write(h); document.close(); })
  .catch(e => { document.body.textContent = '불러오지 못했어요 (' + e + ') — 새로고침해 주세요'; });
</script></body></html>"""   # 카페 공유 도우미 껍데기 — 본문은 R2 (빠른 배포 Kshare.yml)

STORE = os.environ.get("STORE_DIR", "store")
SITE = "site"
SLUG_NAMES = {}   # "/busan/dongrae-gu" → "부산 동래구"
SITE_URL = "https://nextdoorprice.com"
CONTACT_EMAIL = "contact@nextdoorprice.com"   # 개인정보 보호 문의 · 사이트 개선 · 비즈니스 협업
regions.PATH = os.path.join(STORE, "regions.json")
IND_PATH = os.path.join(STORE, "indicators.json")
HIST = os.environ.get("HIST_DIR", "hist")
BUSAN = "26"
PAR_FETCH = os.environ.get("FETCH_PAR", "1") == "1"   # 매매·분양권·전월세 동시 수집 (끄려면 FETCH_PAR=0)
PAR_WORKERS = int(os.environ.get("FETCH_PAR_WORKERS", "8"))   # 동시 수집 때 출처당 동시 요청 수 (합 24)
WORKERS = int(os.environ.get("FETCH_WORKERS", "12"))   # 동시 요청 수 (국토부 응답이 느린 날 대비해 8 → 12)
BUDGET = {"sale": 45, "pre": 10, "rent": 30}   # 출처별 수집 시간 한도(분) — 매매 먼저, 합쳐 85분 (느린 날 5시간 넘겨 배포 못 하던 문제)
APT_SIDOS = {"11", "12", "26", "27", "28", "30", "31", "36", "41", "43", "44", "47", "48", "50", "51", "52"}   # 단지 페이지를 연 시도 — 과거 매매 수집 완료(26.11.22)로 전 시도


# ---------------------------------------------------------------- 저장소
def dbpath(src, key):
    return os.path.join(STORE, src, f"{key}.json.gz")


HH_ALL = {}   # 시도별 역대 최고가 (저장 전에 기준값에서 다시 뺌)
HH_ALL_R = {}   # 시도별 역대 전세 최고가 (같은 방식)
# 공휴일 (대체공휴일 포함) — 그 다음 날은 국토부 새 공개가 적어 수집하지 않음 (일·월처럼) · 매년 12월에 다음 해 추가 (docs/TODO.md)
HOLIDAYS = {
    "20270101", "20270206", "20270207", "20270208", "20270209", "20270301", "20270505", "20270513", "20270606",
    "20270815", "20270816", "20270914", "20270915", "20270916", "20271003", "20271004", "20271009", "20271011",
    "20271225", "20271227",
}
HOLD_MIN = int(os.environ.get("HOLD_MIN", "300"))   # 전국 신규 매매가 이보다 적은 날(공휴일 다음날 등)은 신규로 치지 않고 다음 수집일 신규와 합침 — 평일은 1,000건 이상 (12.25)
PENDING_DAYS = {"20261122", "20261220"}   # 신규에서 빼고 다음 평일 수집 때 다시 넣을 공개일 (11.22·12.20 일요일 수동 배포분)


def id_wo_dong(i):
    """거래 ID 에서 '동' 부분만 뺀 값 — '…|가격|동#순번' → '…|가격#순번'."""
    b, _, n = i.rpartition("#")
    return b.rsplit("|", 1)[0] + "#" + n


def repair_seen(dbs):
    """2026-12-03·04: 국토부가 등기된 거래에 '동'을 채워 ID 가 바뀌면서 예전 거래가 그날 신규로 다시 잡힌 것 → 원래 공개일로 되돌림 (한 번만, 같은 결과)."""
    p = os.path.join("tools", "repair_seen_20261204.json")
    if not os.path.exists(p):
        return
    with open(p, encoding="utf-8") as f:
        fix = json.load(f)
    n = 0
    for k, m in fix.items():
        src, key = k.split("/")
        for t in dbs.get(src, {}).get(key, {}).get("trades", []):
            if t["id"] in m and t.get("seen") in ("20261203", "20261204"):
                t["seen"] = m[t["id"]]
                n += 1
    if n:
        print(f"🩹 동 번호가 붙어 다시 신규로 잡혔던 거래 {n:,}건 → 원래 공개일로 되돌림")


def load_db(src, key):
    p = dbpath(src, key)
    if os.path.exists(p):
        with gzip.open(p, "rt", encoding="utf-8") as f:
            return json.load(f)
    return {"version": 3, "trades": [], "fetched": []}


def save_db(src, key, db):
    os.makedirs(os.path.dirname(dbpath(src, key)), exist_ok=True)
    with gzip.open(dbpath(src, key), "wt", encoding="utf-8", compresslevel=6) as f:
        json.dump(db, f, ensure_ascii=False, separators=(",", ":"))


def migrate_busan():
    """예전 부산 전용 DB(data/*.json)를 시도별 저장소로 옮김 (최초 1회)."""
    if os.path.exists(dbpath("sale", BUSAN)) or not os.path.exists(D.SOURCES["sale"][1]):
        return
    for src in D.SOURCES:
        path = D.SOURCES[src][1]
        if not os.path.exists(path):
            continue
        with open(path, encoding="utf-8") as f:
            old = json.load(f)
        for t in old["trades"]:
            t["c"] = D.BUSAN_LAWD_CD.get(t["d"], "")
        old["fetched"] = [f"{D.BUSAN_LAWD_CD[x.split('|')[0]]}|{x.split('|')[1]}" for x in old.get("fetched", [])
                          if x.split("|")[0] in D.BUSAN_LAWD_CD]
        old["version"] = 3
        save_db(src, BUSAN, old)
        print(f"📦 부산 {D.SOURCES[src][2]} {len(old['trades']):,}건 이전")


# ---------------------------------------------------------------- 수집
def update(src, dbs, sidos, today, max_calls=40000, minutes=70, workers=None):
    today_s = today.strftime("%Y%m%d")
    months = D.month_list(today, D.WINDOW_MONTHS)
    oldest = months[-1]
    rm = D.REFRESH_MONTHS if today.weekday() == 5 or today.day <= 5 else 2   # 매일 다시 받는 개월: 이번 달·지난달 (신고 기한 30일) — 3개월 전(늦은 해제·정정)은 토요일·월초 5일만 → 호출 1/3 줄임
    tasks = []
    for sd in sidos:
        fetched = set(dbs[sd["key"]]["fetched"])
        ipf = set(dbs[sd["key"]].setdefault("ipf", [])) if src == "pre" else None   # 분양권: 입주권 표시(ip)를 넣은 뒤 받은 달 (12.25~)
        for code, name in sd["codes"].items():
            for i, ym in enumerate(months):
                k = f"{code}|{ym}"
                if k in fetched:
                    if i < rm:
                        tasks.append((0, sd["key"], code, name, ym))
                    elif ipf is not None and k not in ipf:   # 입주권 표시 전에 받은 달 → 한 번 다시 받음
                        tasks.append((2, sd["key"], code, name, ym))
                else:
                    tasks.append((1 if i < D.REFRESH_MONTHS else 2, sd["key"], code, name, ym))
    tasks.sort()
    groups = {}   # 시도별 {(코드, 연월): [거래]} — 필요할 때만 만든다
    xgroups = {}   # 시도별 {(코드, 연월): [계약 해제 거래]} — 단지 페이지 목록 표시용 (통계 제외)

    def grp(key):
        if key not in groups:
            g = defaultdict(list)
            for t in dbs[key]["trades"]:
                g[(t.get("c", ""), t["dt"][:6])].append(t)
            groups[key] = g
            xg = defaultdict(list)
            for t in dbs[key].get("cx", []):
                xg[(t.get("c", ""), t["dt"][:6])].append(t)
            xgroups[key] = xg
        return groups[key]

    calls = ok = errs = streak = 0
    started = time.time()
    fetched_sets = {k: set(db["fetched"]) for k, db in dbs.items()}
    stop, i = False, 0
    W = workers or WORKERS
    with ThreadPoolExecutor(W) as ex:   # 여러 지역을 동시에 요청 (순서대로 처리)
        while i < len(tasks) and not stop:
            if calls >= max_calls or time.time() - started > minutes * 60:
                print(f"⏸️ 시간·호출 한도 — 남은 {len(tasks) - i}건은 다음 실행에서 이어 받음")
                break
            batch = tasks[i:i + W * 2]
            i += len(batch)
            futs = [(t, cl, ex.submit(D.fetch_month, src, t[3], t[2], t[4], cl)) for t in batch for cl in [[]]]
            for (phase, key, code, name, ym), cl, fut in futs:
                calls += 1
                try:
                    fresh = fut.result()
                except D.QuotaError as e:
                    if not stop:
                        print(f"⛔ {e} — 남은 분량은 다음 실행에서 이어 받음")
                    stop = True
                    continue
                except D.FetchError as e:
                    errs += 1
                    streak += 1
                    if errs <= 5:
                        print("⚠️", e)
                    if streak >= 30:
                        print("⛔ 연속 실패가 많아 이 출처는 중단")
                        stop = True
                    continue
                streak = 0
                ok += 1
                db = dbs[key]
                g = grp(key)
                k = f"{code}|{ym}"
                known = k in fetched_sets[key]
                old_ids = {t["id"]: t for t in g.get((code, ym), [])}
                old_alt = {}   # 같은 거래인데 국토부가 나중에 '동'을 채워 ID 가 바뀐 경우 (등기 뒤 동 번호가 붙음) → 동 빼고 비교
                for t in g.get((code, ym), []):
                    old_alt.setdefault(id_wo_dong(t["id"]), t)
                for t in fresh:
                    t["c"] = code
                    prev = old_ids.get(t["id"]) or old_alt.get(id_wo_dong(t["id"]))
                    t["seen"] = prev["seen"] if prev else (today_s if known else "")
                g[(code, ym)] = fresh
                for t in cl:
                    t["c"] = code
                xgroups[key][(code, ym)] = cl
                if not known:
                    db["fetched"].append(k)
                    fetched_sets[key].add(k)
                if src == "pre":
                    db.setdefault("ipf", []).append(k)
    for key, g in groups.items():
        dbs[key]["trades"] = [t for (c, ym), ts in g.items() if ym >= oldest for t in ts]
        for t in dbs[key]["trades"]:
            if t.get("seen") == "0":   # 보류해 둔 거래는 이번 수집일의 신규로
                t["seen"] = today_s
        dbs[key]["cx"] = [t for (c, ym), ts in xgroups[key].items() if ym >= oldest for t in ts]
    for db in dbs.values():
        db["fetched"] = sorted(x for x in set(db["fetched"]) if x.split("|")[1] >= oldest)
        if "ipf" in db:
            db["ipf"] = sorted(x for x in set(db["ipf"]) if x.split("|")[1] >= oldest)
    total = sum(len(sd["codes"]) for sd in sidos) * len(months)
    have = sum(len(db["fetched"]) for db in dbs.values())
    print(f"✅ {D.SOURCES[src][2]}: 호출 {calls}회(성공 {ok}, 실패 {errs}) · 지역·월 {have}/{total} · {time.time() - started:.0f}초")
    if src == "pre":   # 입주권 표시 확인용 (12.25)
        print(f"🏷️ 분양권 중 입주권 {sum(1 for db in dbs.values() for t in db['trades'] if t.get('ip')):,}건 · 입주권 표시로 다시 받은 지역·월 {sum(len(db.get('ipf', [])) for db in dbs.values())}/{total}")
    return sum(1 for t in tasks[i:] if t[0] < 2) + errs, ok   # 이번에 못 받은 최근 개월 수 (다음 확인 실행이 이어 받음) · 성공한 호출 수


def ip_only(dbs, sidos, today, minutes=60):
    """입주권 표시만 채움 (12.27): 입주권 표시(ip) 전에 받은 분양권 달을 다시 받아, 이미 있는 거래에 ip 만 붙임.
    거래를 더하거나 빼지 않고 seen(신규 공개일)·금액도 그대로 — 오늘 실거래 업데이트 결과는 바뀌지 않음"""
    months = D.month_list(today, D.WINDOW_MONTHS)
    tasks = []
    for sd in sidos:
        db = dbs[sd["key"]]
        fetched, ipf = set(db["fetched"]), set(db.setdefault("ipf", []))
        for code, name in sd["codes"].items():
            for ym in months:
                k = f"{code}|{ym}"
                if k in fetched and k not in ipf:
                    tasks.append((sd["key"], code, name, ym))
    byk = {}
    for key, db in dbs.items():
        for t in db["trades"]:
            byk.setdefault((key, t["id"]), t)
            byk.setdefault((key, "~" + id_wo_dong(t["id"])), t)
    calls = done = tagged = errs = 0
    started = time.time()
    with ThreadPoolExecutor(WORKERS) as ex:
        for i in range(0, len(tasks), WORKERS * 2):
            if time.time() - started > minutes * 60:
                break
            batch = tasks[i:i + WORKERS * 2]
            futs = [(t, ex.submit(D.fetch_month, "pre", t[2], t[1], t[3], [])) for t in batch]
            stop = False
            for (key, code, name, ym), fut in futs:
                calls += 1
                try:
                    fresh = fut.result()
                except D.QuotaError as e:
                    print(f"⛔ {e}"); stop = True; continue
                except D.FetchError as e:
                    errs += 1
                    if errs <= 5:
                        print("⚠️", e)
                    continue
                except Exception as e:   # 예상 못 한 오류도 보이게 (12.27 첫 실행: 72번 모두 실패, 원인 안 보임)
                    errs += 1
                    if errs <= 5:
                        print("⚠️", type(e).__name__, str(e)[:200])
                    continue
                for f in fresh:
                    if f.get("ip"):
                        t = byk.get((key, f["id"])) or byk.get((key, "~" + id_wo_dong(f["id"])))
                        if t is not None and not t.get("ip"):
                            t["ip"] = 1; tagged += 1
                dbs[key]["ipf"].append(f"{code}|{ym}"); done += 1
            if stop or (errs >= 24 and not done):
                break
    left = len(tasks) - done
    print(f"🏷️ 입주권만 표시: 다시 받은 지역·월 {done}/{len(tasks)} · 새로 입주권 표시 {tagged}건 · 실패 {errs} · 남은 {left} · 전체 입주권 {sum(1 for db in dbs.values() for t in db['trades'] if t.get('ip')):,}건 · {time.time() - started:.0f}초")


# ---------------------------------------------------------------- 지표단지
def quarter(today):
    return f"{today.year}Q{(today.month - 1) // 3 + 1}"


def kapt_rows_by_l2(sd):
    """K-apt 단지(아파트·주상복합)를 레벨2 로 나눔."""
    idx = {}
    for l in sd["l2"]:
        idx[D.normalize(l["name"])] = l["key"]
        for n in l["codes"].values():
            idx[D.normalize(n)] = l["key"]
            idx[D.normalize(n.split()[-1]) if not sd["metro"] else D.normalize(n)] = l["key"]
    # 일반구가 생긴 시 (예: K-apt '화성동탄구' → 화성시)
    stems = [(D.normalize(l["name"][:-1]), l["key"]) for l in sd["l2"] if l["name"].endswith("시") and not sd["metro"]]
    out = defaultdict(list)
    for r in kapt.load():
        if r["sido"] != sd["sido"] or not kapt.is_apartment(r):
            continue
        s = D.normalize(r["sigungu"])
        if not s and len(sd["l2"]) == 1:   # 세종처럼 시군구가 없는 곳
            out[sd["l2"][0]["key"]].append(r)
            continue
        k = idx.get(s) or next((k for st, k in stems if s.startswith(st)), None)
        if k:
            out[k].append(r)
    return out


def ckey(name):
    """단지 비교용 이름: 표기 차이(에스/S, 이편한/e편한, '아파트')와 'n단지' 를 없앤 이름 — 1·2단지는 한 단지로 본다."""
    n = D.normalize(name).lower()
    for x, y in (("에스", "s"), ("이편한", "e편한"), ("아이파크", "ipark"), ("아파트", "")):
        n = n.replace(x, y)
    return re.sub(r"(제?\d+단지|\d+블럭|[a-z]\d+bl)$", "", n) or n


def match_households(key, rows):
    """K-apt 세대수: 같은 이름 단지 합계, 없으면 이름이 포함되는 단지 중 가장 비슷한 곳."""
    same = [r for r in rows if ckey(r["name"]) == key]
    if same:
        return sum(r["households"] for r in same)
    best = None
    for r in rows:
        m = ckey(r["name"])
        if key and m and (key in m or m in key):
            score = -abs(len(m) - len(key))
            if best is None or score > best[0]:
                best = (score, r)
    return best[1]["households"] if best else 0


def pick_indicators(sd, sale, today, kapt_l2, l2_of, complete):
    """레벨2 마다 지표단지 1곳 (분기 고정). complete: 13개월을 다 받은 레벨2 키 집합 — 이곳만 분기 값으로 저장."""
    st = {}
    if os.path.exists(IND_PATH):
        with open(IND_PATH, encoding="utf-8") as f:
            st = json.load(f)
    q = quarter(today)
    if st.get("quarter") != q:
        st = {"quarter": q, "picks": {}}
    saved = st["picks"].setdefault(sd["key"], {})
    d1 = (today - timedelta(days=365)).strftime("%Y%m%d")
    by = defaultdict(list)
    for t in sale:
        if t["dt"] > d1:
            by[l2_of.get(t.get("c"), "")].append(t)
    picks = {}
    for l in sd["l2"]:
        if l["key"] in saved:
            picks[l["key"]] = saved[l["key"]]
            continue
        ts = by.get(l["key"], [])
        if not ts:
            continue
        cx = defaultdict(list)
        for t in ts:
            cx[ckey(t["n"])].append(t)

        def summary(k, lst):
            names = Counter(t["n"] for t in lst)
            p84 = [t["p"] for t in lst if 78 <= t["a"] <= 88]
            name = names.most_common(1)[0][0]
            if len(names) > 1:   # 1·2단지 등을 묶은 경우 '(1단지)' 같은 꼬리를 뗀 이름으로 표시
                name = re.sub(r"\s*\(?제?\d+단지\)?$", "", name) or name
            return {"key": k, "names": sorted(names), "name": name,
                    "n84": len(p84), "avg84": round(sum(p84) / len(p84)) if p84 else 0, "n": len(lst)}
        rows = [summary(k, lst) for k, lst in cx.items()]
        with84 = [r for r in rows if r["n84"]]
        if with84:
            top5 = sorted(with84, key=lambda r: -r["avg84"])[:5]
            p = max(top5, key=lambda r: (r["n84"], r["avg84"]))
            p["rule"] = ""
        else:
            p = max(rows, key=lambda r: r["n"])
            p["rule"] = "거래 최다 대체"
        p["households"] = match_households(p["key"], kapt_l2.get(l["key"], []))
        picks[l["key"]] = p
        if l["key"] in complete:
            saved[l["key"]] = p
    os.makedirs(os.path.dirname(IND_PATH), exist_ok=True)
    with open(IND_PATH, "w", encoding="utf-8") as f:
        json.dump(st, f, ensure_ascii=False, indent=1)
    return picks


# ---------------------------------------------------------------- 페이지
def subset(dbs, codes):
    return {src: {"trades": [t for t in db["trades"] if t.get("c") in codes], "highs3": db.get("highs3", {})}
            for src, db in dbs.items()}


def pre_orphans(sd, sdb, oldest_ym, houses):
    """청약홈 공고를 못 찾은 분양권 거래 (옛 공고 등) → {(시군구코드, 단지키): [[계약일, 금액, 층, 면적]]} — 최근 13개월 + 과거(history).
    입주 뒤 같은 구·군·같은 이름 단지 페이지 실거래에 '분양권'으로 붙임 (12.29 브레인시티2BL: 순위엔 분양권 120건인데 단지 페이지엔 0건)."""
    out = defaultdict(list)
    for t in sdb["pre"]["trades"]:
        if t.get("c") and not match_house(houses, sd, t):
            out[(t["c"], ckey(t["n"]))].append([int(t["dt"]), t["p"], t["f"], t["a"]])
    p = os.path.join(HIST, f"pre_{sd['key']}.json.gz")
    if os.path.exists(p):
        with gzip.open(p, "rt", encoding="utf-8") as f:
            db = json.load(f)
        for a in db.get("apts", {}).values():
            if not a.get("c") or match_house(houses, sd, {"d": sd["codes"].get(a["c"], ""), "n": a["n"]}):
                continue
            out[(a["c"], ckey(a["n"]))] += [[int(x[0]), x[1], x[2], x[4]] for x in a["t"] if str(x[0])[:6] < oldest_ym and not (len(x) > 6 and x[6])]
    return out


def pre_history(key):
    """과거 분양권(2020년~, history 브랜치) → {(시군구코드, 단지키): [전용면적, ...]}"""
    p = os.path.join(HIST, f"pre_{key}.json.gz")
    out = defaultdict(list)
    if os.path.exists(p):
        with gzip.open(p, "rt", encoding="utf-8") as f:
            db = json.load(f)
        for a in db.get("apts", {}).values():
            out[(a["c"], ckey(a["n"]))] += [(r[4], int(r[0])) for r in a["t"] if not (len(r) > 6 and r[6])]   # (전용면적, 계약일) — 입주권 빼고 (손바뀜은 분양권만, 12.25)
    return out


def same_type(area, ref):
    """84·59 는 타입으로, 기타는 전용면적 ±1.5㎡ 로 같은 평형 판단."""
    t = D.area_type(ref)
    return D.area_type(area) == t if t != "기타" else abs(area - ref) <= 1.5


def hi_type(a):
    """최고가 평형: 59 · 74(전용 70~77㎡) · 84 — 단지 페이지 매매가 순위와 같은 기준, 나머지 0(기타)."""
    ai = int(a)
    return 59 if ai == 59 else 74 if 70 <= ai <= 77 else 84 if ai == 84 else 0


def hi_build(sd, sdir, sdb, cinfo, l2_of, l2_name):
    """site/hi/{시도}/{연도}.json — {"m": [[단지키, 이름, 구·군, 동, 입주년, 분양권]], "t": [[단지번호, 종류(0 매매·1 분양권·2 전세), 평형, 월, 금액, 층, 계약일, 면적]]}
    (단지·종류·평형·월마다 최고 거래 1건). site/hi/{시도}.json = {"y": [연도...], "g": [구·군...], "d": {구·군: [동...]}}.
    매매는 과거 수집(2006~)+최근 13개월, 분양권은 과거(2020~)+최근, 전세는 최근 13개월."""
    l2 = lambda c, d="": l2_name.get(l2_of.get(c), (d or "").split()[-1] if d else "")
    meta, best = {}, {}

    def put(k, m, kind, t_dt, p, f, a):
        y, mo = str(t_dt)[:4], int(str(t_dt)[4:6] or 0)
        if not y.isdigit() or not mo or not p:
            return
        if k not in meta:
            meta[k] = m
        kk = (y, k, kind, hi_type(a), mo)
        if kk not in best or p > best[kk][0]:
            best[kk] = (p, str(f), int(str(t_dt)[6:8] or 0), round(a, 1))

    def sale_key(t):
        if t.get("s") in D.APT_ALIAS:
            return f"{sdir}/apt/{D.APT_ALIAS[t['s']][0]}.html"
        return f"{sdir}/apt/{t['s']}.html" if t.get("s") and t["s"] in D.APT_PAGES else f"{t['n']}|{l2(t.get('c'), t.get('d'))}"
    for t in sdb["sale"]["trades"]:
        hh, ap = cinfo(t)
        yr = int(ap[:4]) if ap and ap[:4].isdigit() else (int(t["by"]) if str(t.get("by", "")).isdigit() else 0)
        put(sale_key(t), [D.APT_ALIAS.get(t.get("s"), (0, t["n"]))[1], l2(t.get("c"), t.get("d")), t.get("u", ""), yr, 0], 0, t["dt"], t["p"], t.get("f", ""), t["a"])
    for t in sdb["rent"]["trades"]:
        if t.get("m"):
            continue   # 전세만 (월세 제외)
        hh, ap = cinfo(t)
        yr = int(ap[:4]) if ap and ap[:4].isdigit() else 0
        put(sale_key(t), [D.APT_ALIAS.get(t.get("s"), (0, t["n"]))[1], l2(t.get("c"), t.get("d")), t.get("u", ""), yr, 0], 2, t["dt"], t["p"], t.get("f", ""), t["a"])
    for t in sdb["pre"]["trades"]:
        hh, mv, extra = cinfo(dict(t, src="pre"))
        k = f"{sdir}/{extra['h']}.html" if extra.get("h") else f"{t['n']}|{l2(t.get('c'), t.get('d'))}"
        moved = str(extra.get("h", "")).startswith("apt/")   # 입주한 단지: 등기 전이라 분양권으로 신고된 거래도 매매 단지 한 줄로 (단지 페이지와 같게)
        put(k, [t["n"], l2(t.get("c"), t.get("d")), t.get("u", ""), int(str(mv)[:4]) if mv else 0, 0 if moved else 1], 0 if moved else 1, t["dt"], t["p"], t.get("f", ""), t["a"])
    # 과거 수집분 (최근 13개월 창 이전)
    oldest = min((str(t["dt"])[:6] for t in sdb["sale"]["trades"]), default="999999")
    for src, kind in (("", 0), ("pre_", 1)):
        pth = os.path.join(HIST, f"{src}{sd['key']}.json.gz")
        if not os.path.exists(pth):
            continue
        with gzip.open(pth, "rt", encoding="utf-8") as f:
            apts = json.load(f).get("apts", {})
        for ak, a in apts.items():
            code = a.get("c", "")
            if kind == 0:
                k = (f"{sdir}/apt/{D.APT_ALIAS[ak][0]}.html" if ak in D.APT_ALIAS else
                     f"{sdir}/apt/{ak}.html" if ak in D.APT_PAGES else f"{a['n']}|{l2(code)}")
                m = [D.APT_ALIAS.get(ak, (0, a["n"]))[1], l2(code), a.get("u", ""), int(a["by"]) if str(a.get("by", "")).isdigit() else 0, 0]
            else:
                k = f"{a['n']}|{l2(code)}"
                m = [a["n"], l2(code), a.get("u", ""), 0, 1]
            for x in a["t"]:
                if str(x[0])[:6] < oldest:
                    put(k, m, kind, x[0], x[1], x[2], x[4])
    for k, m in meta.items():   # 단지 페이지가 있으면 페이지와 같은 이름 (12.29)
        dn = CX.PAGE_DN.get(k.replace("/apt/", "/").removesuffix(".html")) if k.endswith(".html") else None
        if dn:
            m[0] = dn
    base = os.path.join(SITE, "hi", sdir)
    os.makedirs(base, exist_ok=True)
    years = sorted({kk[0] for kk in best})
    for y in years:
        keys, idx, rows = [], {}, []
        for (yy, k, kind, ty, mo), (p, f, dd, a) in best.items():
            if yy != y:
                continue
            if k not in idx:
                idx[k] = len(keys)
                keys.append([k] + meta[k])
            rows.append([idx[k], kind, ty, mo, p, f, dd, a])
        with open(os.path.join(base, f"{y}.json"), "w", encoding="utf-8") as f:
            json.dump({"m": keys, "t": rows}, f, ensure_ascii=False, separators=(",", ":"))
    dongs = defaultdict(set)
    for m in meta.values():
        if m[1] and m[2]:
            dongs[m[1]].add(m[2])
    with open(os.path.join(SITE, "hi", f"{sdir}.json"), "w", encoding="utf-8") as f:
        json.dump({"y": years, "g": [l["name"] for l in sd["l2"]] if len(sd["l2"]) > 1 else [],
                   "d": {g: sorted(v) for g, v in dongs.items()}}, f, ensure_ascii=False, separators=(",", ":"))


def pop_periods(today):
    """인기단지 '많이 산 단지' 기간: (키, 이름, 시작, 끝) — 계약일 기준. 지난달 · 올해 · 작년 (연도 선택은 'y연도')."""
    f = lambda d: d.strftime("%Y%m%d")
    m1 = today.replace(day=1)
    pm_end = m1 - timedelta(days=1)
    y = today.year
    return [("lm", "지난달", f(pm_end.replace(day=1)), f(pm_end)), ("ty", "올해", f"{y}0101", f(today)),
            ("py", "작년", f"{y - 1}0101", f"{y - 1}1231")]


def pop_live_periods(today):
    """인기단지 '실시간 검색' 기간: 어제 · 지난주(월~일) · 이번달 · 지난달 — 화면에서 /rank 로 조회."""
    f = lambda d: d.strftime("%Y%m%d")
    yd = today - timedelta(days=1)
    mon = today - timedelta(days=today.weekday())
    m1 = today.replace(day=1)
    pm_end = m1 - timedelta(days=1)
    return [["yd", "어제", f(yd), f(yd)], ["lw", "지난주", f(mon - timedelta(days=7)), f(mon - timedelta(days=1))],
            ["tm", "이번달", f(m1), f(today)], ["lm", "지난달", f(pm_end.replace(day=1)), f(pm_end)]]


def act_cx(sd, sdir, sdb, cinfo, l2_of, l2_name, now, houses=(), top=10, min_hh=500):
    """거래활발도 '단지별': 시도 안 500세대 이상 아파트 회전율 Top — 매매 거래만 (분양권 제외, 2026-12-17 결정).
    기간: 단지 페이지 '거래 활발도'와 같은 기준 — 신고 기한(계약 후 30일) 때문에 한 달 앞당긴 3개월(92일)·1년(365일),
    건수·회전율·추세 모두 같은 기간 (2026-12-28 통일). 세대수: 단지 페이지와 같은 값(K-apt)."""
    lag = now - timedelta(days=D.TREND_LAG)
    le, l3 = lag.strftime("%Y%m%d"), (lag - timedelta(days=92)).strftime("%Y%m%d")
    l1 = (lag - timedelta(days=365)).strftime("%Y%m%d")
    st, _ = D.trend_year(now, lag)   # 저장소(13개월) 첫날 전날 — 1년 앞부분이 그보다 앞이면 과거 실거래(history)에서 채움
    lab = f"{lag.month}.{lag.day}"
    g = {}
    trades = sdb["sale"]["trades"]
    if st > l1:   # 단지 페이지와 같은 1년 건수가 되게 (예: 11.26~11.30 거래)
        gap = [{"dt": str(x[0]), "s": k, "n": a["n"], "c": a.get("c", "")}
               for k, a in CX.load_hist(HIST, sd["key"]).items() if "|" not in k for x in a.get("t", []) if l1 < str(x[0]) <= st]
        trades = trades + gap

    def add(key, name, l2, h, dt):
        it = g.setdefault(key, {"name": name, "district": l2, "c1": 0, "c3": 0, "t1": 0, "t3": 0, "hhs": {}, "hp": 0, "h": h, "le": lab})
        it["c1"] += 1
        it["c3"] += dt > l3
        it["t1"] += 1
        it["t3"] += dt > l3
        return it
    for t in trades:
        dt = str(t.get("dt", ""))
        if not (l1 < dt <= le):
            continue
        s = t.get("s")
        k = D.APT_ALIAS[s][0] if s in D.APT_ALIAS else s if s and s in D.APT_PAGES else None
        l2 = l2_name.get(l2_of.get(t.get("c")), "")
        it = add(f"{sdir}/apt/{k}.html" if k else f"{t['n']}|{l2}", D.APT_ALIAS.get(s, (0, t["n"]))[1], l2, f"{sdir}/apt/{k}.html" if k else "", dt)
        hh, _ = cinfo(t)
        if hh:
            it["hhs"][t["n"]] = hh   # 통합 단지(예: 1·2·3단지)는 이름별 세대수 합
    # 입주한 단지(단지 페이지로 이어지는 분양권): 1년 안 분양권 거래도 셈 — 단지 페이지 '거래 활발도'와 같은 기준 (12.29 롯데캐슬인피니엘)
    pg = {}
    for t in sdb["pre"]["trades"]:
        dt = str(t.get("dt", ""))
        if not (l1 < dt <= le):
            continue
        hh, _, extra = cinfo(dict(t, src="pre"))
        h = str(extra.get("h", ""))
        if h.startswith("apt/"):
            p = pg.setdefault(f"{sdir}/{h}.html", [0, 0, t, hh])
            p[0] += 1
            p[1] += dt > l3
    for k, (p1, p3, t0, hh) in pg.items():
        it = g.get(k)
        if not it:
            pk = k.replace("/apt/", "/").removesuffix(".html")
            it = g[k] = {"name": CX.PAGE_DN.get(pk) or t0["n"], "district": l2_name.get(l2_of.get(t0.get("c")), ""), "c1": 0, "c3": 0, "t1": 0, "t3": 0, "hhs": {t0["n"]: hh} if hh else {}, "hp": 0, "h": k, "le": lab}
        it["c1"] += p1; it["t1"] += p1; it["c3"] += p3; it["t3"] += p3
    if pg:
        print(f"📊 거래활발도 {sd['short']}: 분양권 함께 센 입주 단지 {len(pg)}곳 · 분양권 {sum(v[0] for v in pg.values()):,}건")
    out = []
    for it in g.values():
        if not it["c1"]:   # 추세 비교용(한 달 앞당긴 1년)에만 걸린 단지는 빼기
            continue
        hh = sum(it.pop("hhs").values())
        pk = it["h"].replace("/apt/", "/").removesuffix(".html") if it["h"] else ""
        hh = CX.PAGE_HH.get(pk) or hh
        it["name"] = CX.PAGE_DN.get(pk) or it["name"]   # 단지 페이지와 같은 이름 (12.29)   # 단지 페이지가 있으면 페이지와 같은 세대수(K-apt 지번 기준)
        it.pop("hp")
        if hh < min_hh:
            continue
        it.update(households=hh, r1=it["c1"] / hh * 100, r3=it["c3"] / hh * 100)
        out.append(D.add_trend(it))
    out = sorted(out, key=lambda i: (-i["r3"], -i["r1"]))[:top]
    m3 = max([i["r3"] for i in out] + [0.01]); m1 = max([i["r1"] for i in out] + [0.01])
    for i in out:
        i["w3"], i["w1"] = round(i["r3"] / m3 * 100, 1), round(i["r1"] / m1 * 100, 1)
    return out


def hist_highs(sd, src="sale"):
    """과거 실거래(history 브랜치)의 신고가 비교 단위별 역대 최고가 — 신고가·전고점을 역대 기준으로 (2026-11-22 결정).
    src="rent": 과거 전세(2011년~, 월세 제외)의 역대 최고 보증금 → 전세 신고가도 역대 기준."""
    pth = os.path.join(HIST, f"{sd['key']}.json.gz" if src == "sale" else f"rent_{sd['key']}.json.gz")
    out = {}
    if not os.path.exists(pth):
        return out
    with gzip.open(pth, "rt", encoding="utf-8") as f:
        apts = json.load(f).get("apts", {})
    for a in apts.values():
        d = sd["codes"].get(a.get("c", ""))
        if not d:
            continue
        for x in a.get("t", []):
            if src == "rent" and len(x) > 5 and x[5]:   # 월세 제외 (전세만)
                continue
            k = D.high_key({"d": d, "n": a["n"], "a": x[4]})
            if x[1] > out.get(k, 0):
                out[k] = x[1]
                if src == "sale":
                    D.HIGH_DT[k] = (x[1], x[0])   # 역대 최고가의 계약일 (카페 글 전고점 시기)
    return out


POP_ALL = {"cnt": defaultdict(Counter), "meta": {}, "x": defaultdict(dict), "years": set(), "p": None, "pl": None}   # 인기단지 전국 (시도별로 모음)



def won(p):
    """만원 → '8억400' / '9,500' (홈·RSS 신고가 문구)"""
    e, m = divmod(int(p), 10000)
    return f"{e}억{m:,}" if e and m else f"{e}억" if e else f"{m:,}"


def wonm(p):
    """만원 → '8억400만' / '30억' (문장용)"""
    return won(p) + ("만" if int(p) % 10000 else "")


def hl_pick(home, n, per=1, must=()):
    """오늘 신고가 중 금액 큰 순, 시도마다 per개까지 → n개 (서울만 나오지 않게). must 시도는 신고가가 있으면 꼭 넣음"""
    nm = lambda h: "전남광주" if h["short"] == "광주전남" else h["short"]
    allh = sorted(((nm(h), x) for h in home if h.get("ready") for x in h.get("hl", [])), key=lambda t: -t[1]["p"])
    out, used = [], {}
    first = [next(t for t in allh if t[0] == m) for m in must if any(t[0] == m for t in allh)]   # 꼭 넣을 시도의 최고 신고가
    for sn, x in first + [t for t in allh if t not in first]:
        if used.get(sn, 0) < per:
            used[sn] = used.get(sn, 0) + 1
            out.append(dict(x, sido=sn, pw=won(x["p"]), bw=won(x["b"]) if x.get("b") else "", dw=("+" + won(x["p"] - x["b"])) if x.get("b") and x["p"] > x["b"] else ""))   # dw: 상승 금액
        if len(out) >= n:
            break
    return sorted(out, key=lambda x: -x["p"])


def rss_write(home, tot, now, keep):
    """검색엔진(네이버 서치어드바이저)용 RSS: 날마다 전국 요약 1개 + 시도별 요약 + 신고가 단지 한 곳씩(시도마다 최대 5곳).
    지난 글은 store/rss.json 에 14일치 쌓아 두고 site/rss.xml 로 낸다."""
    from xml.sax.saxutils import escape
    from email.utils import format_datetime
    path = os.path.join(STORE, "rss.json")
    try:
        with open(path, encoding="utf-8") as f:
            items = json.load(f)
    except (OSError, ValueError):
        items = []
    day = now.strftime("%Y%m%d")
    md = f"{now.month}월 {now.day}일"
    pub = format_datetime(now)
    nm = lambda h: "전남광주" if h["short"] == "광주전남" else h["short"]
    ready = sorted([h for h in home if h.get("ready")], key=lambda h: -h["cnt"])
    one = lambda x, gu=True: f"{x['n']}" + (f"({x['sido']} {x['gu']})" if gu else "") + f" {x['ty']} {wonm(x['p'])} 원"
    hl = hl_pick(home, 3)
    t0 = f"{md} 전국 아파트 신고가 {tot['high']:,}건" + (f" — {hl[0]['n']} {won(hl[0]['p'])}" if hl else "")
    s0 = (", ".join(one(x) for x in hl) + f" 등 전국 {tot['high']:,}건의 거래가 같은 단지·평형 최고가를 경신했습니다." if hl else "")
    s0 += f" 새로 공개된 매매 실거래는 {tot['cnt']:,}건(분양권 포함), 전월세는 {tot['rent']:,}건입니다."
    # 요약 글(홈·지역) 외에 신고가 단지를 한 곳씩 따로 글로 → 매일 새 단지 주소가 실림 (네이버가 단지 페이지를 찾아오게)
    cx = lambda x: x.get("href") and "/index.html" not in x["href"]
    new = [{"id": f"{day}-all", "d": day, "pub": pub, "link": f"{SITE_URL}/", "t": t0, "s": s0.strip()}]
    for h in ready:
        if not h["cnt"]:
            continue
        hs = [dict(x, sido=nm(h)) for x in h.get("hl", [])][:5]
        t = f"{md} {nm(h)} 아파트 " + (f"신고가 {h['high']}건 · " if h["high"] else "") + f"신규 실거래 {h['cnt']:,}건"
        s = (", ".join(f"{x['n']}({x['gu']}) {x['ty']} {wonm(x['p'])}" + (f"(이전 {wonm(x['b'])})" if x.get("b") else "") for x in hs)
             + (" 등이 신고가를 기록했습니다. " if hs else ""))
        s += f"{h['sido']}에서 새로 공개된 매매 실거래는 {h['cnt']:,}건, 전월세는 {h['rent']:,}건입니다."
        new.append({"id": f"{day}-{h['key']}", "d": day, "pub": pub, "link": f"{SITE_URL}/{h['href']}", "t": t, "s": s})
        for x in hs:   # 신고가 단지 한 곳씩 (시도마다 최대 5곳)
            if not cx(x):
                continue
            new.append({"id": f"{day}-{x['href']}", "d": day, "pub": pub, "link": f"{SITE_URL}/{x['href']}",
                        "t": f"{x['n']} {x['ty']} {wonm(x['p'])} 신고가 ({nm(h)} {x['gu']})",
                        "s": f"{md} 새로 공개된 실거래에서 {nm(h)} {x['gu']} {x['n']} {x['ty']} 매매가 {wonm(x['p'])}에 거래돼 같은 평형 최고가를 경신했습니다."
                             + (f" 이전 최고가는 {wonm(x['b'])}입니다." if x.get("b") else "")})
    if not tot["cnt"] and not tot["rent"]:   # 공개 없는 날(주말 등)은 새 글 없이 지난 글만
        new = []
    ids = {x["id"] for x in new}
    items = new + [x for x in items if x["id"] not in ids and x.get("d", "") >= (now - timedelta(days=13)).strftime("%Y%m%d")]
    if keep:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(items, f, ensure_ascii=False, separators=(",", ":"))
    out = ['<?xml version="1.0" encoding="UTF-8"?>', '<rss version="2.0"><channel>',
           "<title>옆집얼마 | 우리동네 아파트 실거래가 알리미</title>", f"<link>{SITE_URL}/</link>",
           "<description>전국 아파트 신규 실거래·신고가를 매일 요약합니다.</description>", "<language>ko</language>",
           f"<lastBuildDate>{pub}</lastBuildDate>"]
    for x in items:
        lk = re.sub(r"/index\.html$", "/", x["link"])
        lk = re.sub(r"\.html$", "", lk)   # 사이트맵과 같은 .html 없는 주소 (.html 주소는 넘겨주기(리다이렉트)가 한 번 더 생겨 네이버 수집이 늦어짐)
        out.append(f"<item><title>{escape(x['t'])}</title><link>{escape(lk)}</link>"
                   f"<description>{escape(x['s'])}</description><pubDate>{x['pub']}</pubDate>"
                   f'<guid isPermaLink="false">nextdoorprice-{x["id"]}</guid></item>')
    out.append("</channel></rss>")
    with open(os.path.join(SITE, "rss.xml"), "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    print(f"📰 RSS: 글 {len(items)}개")

def pop_all_write():
    """site/pop/all.json — 전국 '많이 산 단지' (시도 파일과 같은 모양, 구·군 없음).
    전국 1~3위는 자기 시도에서도 1~3위라 카드 값(평균가·6개월)은 시도에서 계산한 걸 씀."""
    A = POP_ALL
    if not A["p"]:
        return
    today = datetime.now(D.KST)
    ys = sorted((y for y in A["years"] if int(y) < today.year - 1), reverse=True)
    out = {"p": A["p"], "y": ys, "pl": A["pl"], "m": {}, "r": {}, "x": {}, "g": []}
    for pk, c in A["cnt"].items():
        top = sorted(c.items(), key=lambda kv: (-kv[1], -(A["meta"][kv[0]][3] or 0), kv[0]))[:20]   # PC·폰 20위
        out["r"][pk] = {"": top}
        out["x"][pk] = {"": [A["x"][pk].get(k) for k, _ in top[:3]]}
    out["m"] = {k: A["meta"][k] for per in out["r"].values() for k, _ in per[""]}
    with open(os.path.join(SITE, "pop", "all.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))


def pop_build(sd, sdir, sdb, cinfo, l2_of, l2_name, houses=()):
    """site/pop/{시도}.json — {"p": 많이 산 단지 기간 [[키, 이름, 시작, 끝]], "y": [선택 연도...], "pl": 실시간 검색 기간,
    "m": {단지키: [이름, 구·군, 동, 입주년, 세대수, 분양권]}, "r": {기간키: {"": [[단지키, 건수]...], 구·군: [...]}} (상위 10)}.
    단지키 = 페이지 주소(시도/apt/…) 또는 '이름|구·군'. 매매만, 계약일 기준 (최근 13개월 + 과거 수집분)."""
    today = datetime.now(D.KST)
    periods = pop_periods(today)
    meta, rows = {}, []
    l2n = lambda c, d="": l2_name.get(l2_of.get(c), (d or "").split()[-1] if d else "")
    for t in sdb["sale"]["trades"]:   # 많이 산 단지: 매매 + 분양권 (아래)
        l2 = l2n(t.get("c"), t.get("d"))
        hh, ap = cinfo(t)
        k = (f"{sdir}/apt/{D.APT_ALIAS[t['s']][0]}.html" if t.get("s") in D.APT_ALIAS else
             f"{sdir}/apt/{t['s']}.html" if t.get("s") and t["s"] in D.APT_PAGES else f"{t['n']}|{l2}")
        yr = int(ap[:4]) if ap and ap[:4].isdigit() else (int(t["by"]) if str(t.get("by", "")).isdigit() else 0)
        if k not in meta:
            meta[k] = [CX.PAGE_DN.get(k.replace("/apt/", "/").removesuffix(".html")) or D.APT_ALIAS.get(t.get("s"), (0, t["n"]))[1], l2, t.get("u", ""), yr, hh or 0, 0]   # 단지 페이지 이름 (12.29)
        rows.append((k, l2, str(t.get("dt", "")), t.get("p") or 0, t.get("a") or 0))
    oldest = min((r[2][:6] for r in rows), default="999999")
    pth = os.path.join(HIST, f"{sd['key']}.json.gz")   # 과거 매매 (최근 13개월 창 이전) — 작년·연도 선택용
    if os.path.exists(pth):
        with gzip.open(pth, "rt", encoding="utf-8") as f:
            apts = json.load(f).get("apts", {})
        for ak, a in apts.items():
            l2 = l2n(a.get("c", ""))
            k = (f"{sdir}/apt/{D.APT_ALIAS[ak][0]}.html" if ak in D.APT_ALIAS else
                 f"{sdir}/apt/{ak}.html" if ak in D.APT_PAGES else f"{a['n']}|{l2}")
            for x in a.get("t", []):
                dt = str(x[0])
                if dt[:6] >= oldest:
                    continue
                if k not in meta:
                    meta[k] = [D.APT_ALIAS.get(ak, (0, a["n"]))[1], l2, a.get("u", ""), int(a["by"]) if str(a.get("by", "")).isdigit() else 0, 0, 0]
                rows.append((k, l2, dt, x[1] if len(x) > 1 else 0, x[4] if len(x) > 4 else 0))
    # 분양권 (최근 13개월 + 과거 수집분): 분양권 페이지(또는 입주 후 옮겨 간 매매 단지)로 묶음, 모집공고일 이전 거래는 옛 단지라 뺌
    hcache = {}
    if not hasattr(pop_build, "nt"):   # 입주자모집공고문에서 읽은 총 세대수 (조합원 포함) — 분양권도 분양 세대 대신 전체 세대수 (1.2)
        try:
            with open(os.path.join(STORE, "notice.json"), encoding="utf-8") as f:
                pop_build.nt = json.load(f)
        except Exception:
            pop_build.nt = {}

    def pre_row(t):
        hk = (t.get("c"), t["n"])
        if hk not in hcache:
            h = match_house(houses, sd, t)
            tot = int(((pop_build.nt.get(h["id"]) or {}).get("total") or 0)) if h else 0
            hcache[hk] = (int(re.sub(r"\D", "", (h or {}).get("pbl") or "")[:8] or 0), tot if h and tot >= (h.get("total") or 0) else 0)
        if int(str(t["dt"])[:8] or 0) < hcache[hk][0]:
            return
        l2 = l2n(t.get("c"), t.get("d"))
        hh, mv, extra = cinfo(dict(t, src="pre"))
        hh = hcache[hk][1] or hh
        k = f"{sdir}/{extra['h']}.html" if extra.get("h") else f"{t['n']}|{l2}"
        if k not in meta:
            meta[k] = [t["n"], l2, t.get("u", ""), int(str(mv)[:4]) if mv else 0, hh or 0, 0 if k.startswith(f"{sdir}/apt/") else 1]
        rows.append((k, l2, str(t["dt"]), t.get("p") or 0, t.get("a") or 0))
    for t in sdb["pre"]["trades"]:
        pre_row(t)
    oldest_p = min((str(t["dt"])[:6] for t in sdb["pre"]["trades"]), default="999999")
    pth = os.path.join(HIST, f"pre_{sd['key']}.json.gz")
    if os.path.exists(pth):
        with gzip.open(pth, "rt", encoding="utf-8") as f:
            papts = json.load(f).get("apts", {})
        for a in papts.values():
            c = a.get("c", "")
            for x in a.get("t", []):
                if str(x[0])[:6] < oldest_p:
                    pre_row({"n": a["n"], "c": c, "d": sd["codes"].get(c, ""), "u": a.get("u", ""), "a": x[4], "p": x[1], "dt": x[0]})
    years = sorted({r[2][:4] for r in rows if r[2][:4].isdigit()}, reverse=True)
    ys = [y for y in years if int(y) < today.year - 1]   # 작년은 버튼이 따로 있음
    allp = [(pk, nm, a, b) for pk, nm, a, b in periods] + [(f"y{y}", f"{y[2:]}년", f"{y}0101", f"{y}1231") for y in ys]
    out = {"p": [list(x) for x in periods], "y": ys, "pl": pop_live_periods(today), "m": {}, "r": {}}
    idx = defaultdict(list)   # 단지 → [(계약일, 금액, 면적)] (1~3위 카드: 최다 타입 평균가 · 최근 6개월 거래)
    for k, l2, dt, pr, ar in rows:
        idx[k].append((dt, pr, ar))

    def card(k, a, b):
        num = lambda v: float(v) if str(v).replace(".", "", 1).isdigit() else 0
        tr = [(int(num(x[2])), num(x[1])) for x in idx[k] if a <= x[0] <= b and num(x[2])]
        ty = Counter(t for t, _ in tr).most_common(1)
        ty = ty[0][0] if ty else 0
        ps = [p for t, p in tr if t == ty and p]
        y, m = int(b[:4]), int(b[4:6])
        ms = [f"{(y * 12 + m - 1 - i) // 12}{(y * 12 + m - 1 - i) % 12 + 1:02d}" for i in range(5, -1, -1)]
        cnt = Counter(x[0][:6] for x in idx[k])
        return [round(sum(ps) / len(ps)) if ps else 0, ty, [cnt.get(mm, 0) for mm in ms]]
    out["x"] = {}
    for pk, nm, a, b in allp:
        by = defaultdict(lambda: defaultdict(int))
        for k, l2, dt, _, _ in rows:
            if a <= dt <= b:
                by[""][k] += 1
                by[l2][k] += 1
        # 같은 건수면 신축(입주년 늦은 단지) 먼저
        out["r"][pk] = {g: sorted(c.items(), key=lambda kv: (-kv[1], -(meta[kv[0]][3] or 0), kv[0]))[:20] for g, c in by.items()}   # PC·폰 20위
        out["x"][pk] = {g: [card(k, a, b) for k, _ in lst[:3]] for g, lst in out["r"][pk].items()}
        # 전국: 전국 20위 안이면 시도에서도 20위 안이라 시도 상위 20만 모음 (주소 없는 단지는 시도를 붙여 안 섞이게)
        gk = lambda k: k if k.endswith(".html") else f"{k}|{sdir}"
        for k, n in out["r"][pk].get("", []):
            POP_ALL["cnt"][pk][gk(k)] += n
            if gk(k) not in POP_ALL["meta"]:
                mm = list(meta[k])
                mm[1] = f"{sd['short']} {mm[1]}".strip()
                POP_ALL["meta"][gk(k)] = mm
        for (k, _), cx in zip(out["r"][pk].get("", [])[:3], out["x"][pk].get("", [])):
            POP_ALL["x"][pk][gk(k)] = cx
    POP_ALL["years"].update(years)
    POP_ALL["p"], POP_ALL["pl"] = out["p"], out["pl"]
    used = {k for per in out["r"].values() for lst in per.values() for k, _ in lst}
    out["m"] = {k: meta[k] for k in used}
    out["g"] = [l["name"] for l in sd["l2"]] if len(sd["l2"]) > 1 else []
    os.makedirs(os.path.join(SITE, "pop"), exist_ok=True)
    with open(os.path.join(SITE, "pop", f"{sdir}.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, separators=(",", ":"))


OLD_SIDO = {"전북": "전라북도", "강원": "강원도"}   # 청약홈 주소의 예전 시도 이름 (경북 → '경상북도' 는 sd["sido"] 로)


def match_house(houses, sd, t):
    """분양권 거래 → 청약홈 분양 단지 (같은 시군구 + 단지명).
    시군구 이름이 바뀐 곳(화성 효행구·인천 영종구·세종 등)은 같은 시도 안에서 이름이 같은(또는 6자 이상 포함) 단지로 한 번 더 찾음."""
    gu = t["d"].split()[-1]
    k = ckey(t["n"])
    dn = lambda n: (re.search(r"(\d+)\s*단지", n or "") or [None, None])[1]   # 'N단지' 번호 — ckey 는 1·2단지를 같게 보므로 번호가 같은 공고를 먼저
    tn = dn(t["n"])
    in_sido = lambda h: any(x in h["addr"] for x in (sd["short"][:2], sd["sido"], OLD_SIDO.get(sd["short"], "-"))) or sd["short"] == "광주전남"
    best = None
    for h in houses:
        if gu not in h["addr"] or not in_sido(h):
            continue
        hk = ckey(h["name"])
        if hk == k or (k and hk and (k in hk or hk in k)):
            score = (dn(h["name"]) == tn, hk == k, -abs(len(hk) - len(k)), h["id"])
            if best is None or score > best[0]:
                best = (score, h)
    if best is None and k:
        city = t["d"].split()[0] if " " in t["d"] else ""
        for h in houses:
            if not in_sido(h) or (city and city not in h["addr"]):
                continue
            hk = ckey(h["name"])
            if hk == k or (min(len(hk), len(k)) >= 6 and (k in hk or hk in k)):
                score = (dn(h["name"]) == tn, hk == k, -abs(len(hk) - len(k)), h["id"])
                if best is None or score > best[0]:
                    best = (score, h)
    return best[1] if best else None


def subset_asof(dbs, codes, day):
    """그날(day, YYYYMMDD)까지 공개된 거래만 + 그날의 신고가 기준값 — 지난 날짜 화면용."""
    out = {}
    for src, db in dbs.items():
        out[src] = {"trades": [t for t in db["trades"] if t.get("c") in codes and (t.get("seen") or "") <= day],
                    "highs3": (db.get("highs3_by") or {}).get(day, {})}
    return out


def date_opts(days, cur, fname, archived):
    """날짜 선택 목록 [(라벨, 주소, 선택)] — 오늘 페이지는 ./, 지난 날짜는 ./d{날짜}/ 폴더."""
    out = []
    for i, d in enumerate(days):
        lbl = f"{d[2:4]}.{d[4:6]}.{d[6:]}"
        if i == 0:
            href = f"../{fname}" if archived else fname
        else:
            href = f"../d{d}/{fname}" if archived else f"d{d}/{fname}"
        out.append((lbl, href, d == cur))
    return out


def avg84(sale, today, days=30):
    d0 = (today - timedelta(days=days)).strftime("%Y%m%d")
    p = [t["p"] for t in sale if t["dt"] > d0 and 78 <= t["a"] <= 88]
    if not p:
        return "-"
    from decimal import Decimal, ROUND_HALF_UP   # 만원 → 억, 소수 둘째 자리에서 반올림 (예: 12.79억 → 12.8억)
    eok = (Decimal(sum(p)) / len(p) / 10000).quantize(Decimal("0.1"), rounding=ROUND_HALF_UP)
    return f"{eok}억"


def redirect(old, new):
    """예전 주소(/r/26/…)로 들어오면 새 주소로 이동하는 작은 페이지."""
    path = os.path.join(SITE, old)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    up = "../" * old.count("/")
    with open(path, "w", encoding="utf-8") as f:
        f.write(f'<!doctype html><meta charset="utf-8"><meta http-equiv="refresh" content="0; url={up}{new}">'
                f'<link rel="canonical" href="{up}{new}"><script>location.replace("{up}{new}")</script>')


PROBE_CODES = ["11680", "41135", "26350", "11650"]   # 강남구 · 성남 분당구 · 해운대구 · 서초구
PROBE_MIN = int(os.environ.get("PROBE_MIN", "10"))   # 네 곳 합쳐 이만큼 늘어야 전체 수집 (공휴일 다음 날 몇 건만 들어온 날은 쉼 · 보통 날 25~75건 · 12.31)


TODO_FILE = os.path.join(STORE, "fetch_todo.json")
SUB_REC = []   # 청약 전용 배포용 시도별 입력값 (UI_SNAP=1 일 때만)


def probe(dbs, sidos, today):
    """국토부에 새 거래가 공개됐는지 몇 곳만 빠르게 확인 (이번 달·지난달 매매 건수 비교)."""
    try:
        with open(TODO_FILE) as f:
            left = json.load(f).get("left", 0)
        if left:
            print(f"🔁 지난 실행에서 못 받은 {left}건이 있어 이어서 수집")
            return True
    except (OSError, ValueError):
        pass
    names = {c: n for sd in sidos for c, n in sd["codes"].items()}
    months = D.month_list(today, 2)
    up = 0
    for code in PROBE_CODES:
        if code not in names:
            continue
        key = code[:2]
        for ym in months:
            try:
                fresh = D.fetch_month("sale", names[code], code, ym)
            except D.FetchError as e:
                print("⚠️ 확인 실패 — 전체 수집 진행:", e)   # 일시 오류일 수 있어 수집은 해 봄 (통째로 실패하면 배포 안 하고 끝남)
                return True
            have = sum(1 for t in dbs["sale"].get(key, {}).get("trades", []) if t.get("c") == code and t["dt"][:6] == ym)
            if len(fresh) != have:
                print(f"🔎 {names[code]} {ym} {have}→{len(fresh)}건")
            up += max(0, len(fresh) - have)
    if up >= PROBE_MIN:
        print(f"🔔 새 공개 확인: 확인 지역 4곳 +{up}건 (기준 {PROBE_MIN}건) — 전체 수집 시작")
        return True
    print(f"💤 새 공개 {up}건 — 기준 {PROBE_MIN}건 미만이라 이번 실행은 건너뜀" if up else "💤 아직 새로 공개된 거래 없음 — 이번 실행은 건너뜀")
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-fetch", action="store_true")
    ap.add_argument("--max-calls", type=int, default=40000)
    ap.add_argument("--minutes", type=float, default=85, help="전체 수집 시간 한도(분) — 출처별 한도는 BUDGET")
    ap.add_argument("--probe", action="store_true", help="새 공개가 있을 때만 수집·배포 (예약 실행용)")
    ap.add_argument("--skip-if-done", action="store_true", help="오늘 신규 공개분을 이미 수집했으면 건너뜀 (GitHub 보조 예약 실행용 — 주 실행은 Cloudflare)")
    ap.add_argument("--only", default="", help="시도 코드만 (예: 26,41) — 시험용")
    ap.add_argument("--ip-only", action="store_true", help="분양권 입주권 표시만 채움 (거래·신규 공개일은 그대로, 화면만 다시 만듦)")
    args = ap.parse_args()
    if not args.no_fetch and datetime.now(D.KST).weekday() in (6, 0):   # 일·월(KST)은 국토부 새 공개가 거의 없음 → 수집하면 그날이 '신규 공개일'로 잡혀 홈이 1~2건으로 바뀜. 수동 배포라도 화면만
        args.no_fetch = True
        print("🗓️ 일·월요일은 실거래를 수집하지 않음 — 저장된 데이터로 화면만 만듦")
    hol_next = (datetime.now(D.KST) - timedelta(days=1)).strftime("%Y%m%d") in HOLIDAYS   # 어제가 공휴일 (1.2)
    if hol_next and not args.no_fetch:
        if args.probe or args.skip_if_done:   # 예약 실행: 아무것도 바꾸지 않고 끝 (그날 공개분은 다음 수집일 신규로 같이 잡힘)
            print("🗓️ 어제가 공휴일이라 오늘은 실거래를 수집하지 않음 — 화면은 전 수집일 그대로")
            open("SKIP_DEPLOY", "w").close()
            return
        args.no_fetch = True
        print("🗓️ 어제가 공휴일이라 실거래를 수집하지 않음 — 저장된 데이터로 화면만 만듦")
    if not args.no_fetch:   # 아침 수집 실행은 빨리 끝나게: 건축물대장 공급면적(카드 평형) 조회는 화면만 다시 만드는 실행(오후 예약·수동 배포)에서만
        os.environ.setdefault("BLDG_SUP_MAX", "0")
    now = datetime.now(D.KST)

    migrate_busan()
    sidos = regions.build(regions.load(now))
    if args.only:
        sidos = [s for s in sidos if s["key"] in args.only.split(",")]
    print(f"🗺️ {len(sidos)}개 시도 · {sum(len(s['codes']) for s in sidos)}개 시군구")

    dbs = {src: {sd["key"]: load_db(src, sd["key"]) for sd in sidos} for src in D.SOURCES}
    repair_seen(dbs)
    for src in dbs:   # 보류한 공개일(주말 수동 배포로 잡힌 거래) → seen "0": 다음 평일 수집 때 그날 신규로 다시 셈
        for db in dbs[src].values():
            for t in db["trades"]:
                if t.get("seen") in PENDING_DAYS:
                    t["seen"] = "0"
            for d in PENDING_DAYS:
                (db.get("highs3_by") or {}).pop(d, None)
    if args.skip_if_done and any(t.get("seen") == now.strftime("%Y%m%d") for db in dbs["sale"].values() for t in db["trades"]):
        print("✅ 오늘 공개분은 이미 수집·배포됨 (주 실행) — 보조 실행은 건너뜀")
        open("SKIP_DEPLOY", "w").close()
        return
    if args.probe and D.MOLIT_API_KEY and not args.no_fetch and not probe(dbs, sidos, now):
        open("SKIP_DEPLOY", "w").close()
        return
    if args.ip_only and D.MOLIT_API_KEY:
        ip_only(dbs["pre"], sidos, now)
    if D.MOLIT_API_KEY and not args.no_fetch:
        t0, todo, oks = time.time(), 0, 0
        if PAR_FETCH:   # 매매·분양권·전월세를 동시에 (1.1~ · 차례로 받으면 34분 → 가장 긴 것 하나만큼) — 출처마다 저장소가 따로라 안전
            with ThreadPoolExecutor(len(D.SOURCES)) as px:
                futs = {src: px.submit(update, src, dbs[src], sidos, now, args.max_calls, min(BUDGET.get(src, 30), args.minutes), PAR_WORKERS) for src in D.SOURCES}
                for src, fu in futs.items():
                    n_left, n_ok = fu.result()
                    todo += n_left; oks += n_ok
            print(f"⏱ 국토부 수집 (동시) {time.time() - t0:.0f}초")
        for src in ([] if PAR_FETCH else D.SOURCES):   # 매매 → 분양권 → 전월세 순서, 전체 시간 한도 안에서만 (남은 건 다음 실행에서 이어 받음)
            left = args.minutes - (time.time() - t0) / 60
            if left < 3:
                print(f"⏸️ 수집 시간 한도({args.minutes:.0f}분) — {D.SOURCES[src][2]}는 다음 실행에서 받음")
                todo += 1
                continue
            n_left, n_ok = update(src, dbs[src], sidos, now, args.max_calls, min(BUDGET.get(src, 30), left))
            todo += n_left; oks += n_ok
        if not oks:   # 국토부 API 가 통째로 응답 없음(점검·장애) → 같은 화면을 몇 시간 들여 다시 만들지 않고 끝냄, 다음 확인 실행(매시)에서 다시
            print("⛔ 국토부 API 응답이 전혀 없어 이번 실행은 배포하지 않음 — 다음 확인 실행에서 다시 수집")
            open("SKIP_DEPLOY", "w").close()
            return
        try:   # 덜 받았으면 표시 → 08시 확인 실행이 새 공개가 없어 보여도 이어 받음
            with open(TODO_FILE, "w") as f:
                json.dump({"day": now.strftime("%Y%m%d"), "left": todo}, f)
        except OSError:
            pass
    elif not D.MOLIT_API_KEY:
        print("⚠️ MOLIT_API_KEY 가 없어 저장된 데이터로만 만듭니다.")
    td = now.strftime("%Y%m%d")
    n_new = sum(1 for db in dbs["sale"].values() for t in db["trades"] if t.get("seen") == td)
    if n_new and (n_new < HOLD_MIN or hol_next):   # 아주 일부만 공개된 날 · 공휴일 다음 날: 단지 페이지·시세엔 넣고, 리스트·카드·주요거래·알림은 전 수집일 그대로
        print(f"⏳ 오늘 신규 매매 {n_new}건 ({'어제 공휴일' if hol_next else f'< {HOLD_MIN}'}) — 오늘 신규로 치지 않음 (화면은 전 수집일 기준)")
        for src in dbs:
            for db in dbs[src].values():
                for t in db["trades"]:
                    if t.get("seen") == td:
                        t["seen"] = "0"
                (db.get("highs3_by") or {}).pop(td, None)
    if hol_next:   # 공휴일 다음 날: 보류한 거래는 단지 페이지·시세에도 넣지 않음 → 다음 수집일에 모든 화면에 신규로 (저장본엔 그대로 두고 저장할 때 되돌림 · 1.2)
        nh = 0
        for src in dbs:
            for db in dbs[src].values():
                held = [t for t in db["trades"] if t.get("seen") == "0"]
                if held:
                    db["trades"] = [t for t in db["trades"] if t.get("seen") != "0"]
                    db["_held"] = held
                    nh += len(held)
        if nh:
            print(f"🗓️ 공휴일 다음 날 — 보류 거래 {nh:,}건은 화면에 안 넣음 (다음 수집일에 신규로)")

    # 오늘 새로 공개된 거래가 아직 없으면(국토부 공개 전 새벽 등) 마지막으로 신규 거래가 잡힌 날 기준으로 표시
    fallback = False
    last = max((t.get("seen") or "" for src in ("sale", "rent") for db in dbs[src].values() for t in db["trades"]), default="")
    if last and last < now.strftime("%Y%m%d"):
        now = now.replace(year=int(last[:4]), month=int(last[4:6]), day=int(last[6:]))
        fallback = True
        print(f"🗓️ 오늘 신규 공개 거래가 아직 없어 {last} 기준으로 표시")
        for src in ("sale", "rent"):   # 그날 기준으로 저장해 둔 신고가 기준값 사용
            for key, db in dbs[src].items():
                prev = (db.get("highs3_by") or {}).get(last)
                if prev is None and key == BUSAN and os.path.exists(D.SOURCES[src][1]):   # 예전 부산 전용 DB(11.13 기준)
                    with open(D.SOURCES[src][1], encoding="utf-8") as f:
                        prev = json.load(f).get("highs3")
                db["highs3"] = prev or {}
    # 부산 11.13 신고가 기준값: 날짜별 보관 이전이라 예전 부산 전용 DB 값 사용
    for src in ("sale", "rent"):
        db = dbs[src].get(BUSAN)
        if db is not None and "20261113" not in (db.get("highs3_by") or {}) and os.path.exists(D.SOURCES[src][1]):
            with open(D.SOURCES[src][1], encoding="utf-8") as f:
                legacy = json.load(f).get("highs3")
            if legacy:
                db.setdefault("highs3_by", {})["20261113"] = legacy
    # 청약홈 갱신 주기는 실제 오늘 기준 (신규 공개가 없는 날 표시 기준일(now)로 하면 주말·월요일엔 갱신이 멈춤)
    houses = applyhome.load(os.path.join(STORE, "applyhome.json"), D.MOLIT_API_KEY, datetime.now(D.KST))
    try:   # 분양기록: 지난 공고 경쟁률 (2020년~ 한 번 받아 보관)
        applyhome.past_cmp(os.path.join(STORE, "cmp_past.json"), D.MOLIT_API_KEY, houses, datetime.now(D.KST))
    except Exception as e:
        print(f"⚠️ 지난 청약 경쟁률 건너뜀: {str(e)[:150]}")
    today_s = now.strftime("%Y%m%d")
    d7 = (now - timedelta(days=30)).strftime("%Y%m%d")   # 날짜 선택: 공개일 7일치 (오늘 + 지난 공개일 6개 · 주말·월요일 빼고 · 12.29 — 예전엔 달력 7일)
    seen_days = {t.get("seen") for src in ("sale", "rent") for db in dbs[src].values() for t in db["trades"]}
    days = [today_s] + sorted((d for d in seen_days if d and d7 <= d < today_s), reverse=True)[:6]
    print(f"🗓️ 날짜 선택: {', '.join(days)}")
    theme.build()   # static/dark.css (다크 모드) — asset_ver 보다 먼저
    env = Environment(loader=FileSystemLoader("templates"), autoescape=True)
    env.globals["AV"] = D.asset_ver()   # js·css 내용이 바뀌면 주소도 바뀜 (같은 날 다시 배포해도 브라우저가 새 파일을 받음)
    theme.install(env, env.globals["AV"])   # 모든 페이지에 화면 모드(시스템·밝게·어둡게) + 페이지별 다크 색
    tpl = env.get_template("report_template.html")
    shutil.rmtree(SITE, ignore_errors=True)
    if os.path.isdir("static"):   # 아이콘·매니페스트
        shutil.copytree("static", SITE)
    months = D.month_list(now, D.WINDOW_MONTHS)
    urls = []
    home = []
    act_nat, act_sidos = {"s": [], "g": [], "c": []}, []   # 홈 '거래활발도'
    bud_sidos = []   # 나의 예산
    sub_sidos = []   # 청약단지
    # 알림 서버(cloudflare/push)가 읽는 오늘의 알림 재료: 관심단지별 신규 거래 문구, 지역별 요약 숫자
    push = {"date": now.strftime("%Y%m%d"), "built": datetime.now(D.KST).strftime("%Y%m%d"), "new": not fallback, "apts": {}, "regions": {}}

    def pwon(p):   # 알림용 금액: 1억 이상은 소수 둘째 자리까지 (백만 단위 반올림) → '11.26억' / '7.8억' / '21억', 1억 미만은 '9,500만'
        if p < 10000:
            return D.fmt_short(p)
        t = (p + 50) // 100
        return f"{t // 100}.{t % 100:02d}".rstrip("0").rstrip(".") + "억"

    def eok(p):   # 알림용 짧은 금액: 112600 → '11.26억', 85000 → '8.5억'
        return ("%.2f" % (p / 10000)).rstrip("0").rstrip(".") + "억"
    def push_msg(c):
        kind = {"sale": "매매", "pre": "분양권"}.get(c["k"], "월세" if c.get("m") else "전세")
        price = eok(c["p"]) + (f"/{c['m']:,}" if c.get("m") else "")
        fl = f" {c['f']}층" if str(c.get("f", "")).lstrip("-").isdigit() else ""
        return f"{kind} {c.get('tl') or str(round(c['a'])) + '㎡'} {price}{fl}" + (" 신고가" if c.get("up") else "")
    def push_sale(c):   # 관심단지 알림(매매만): '84타입 8.5억 12층 신고가' (분양권은 앞에 '분양권')
        fl = f" {c['f']}층" if str(c.get("f", "")).lstrip("-").isdigit() else ""
        return ("분양권 " if c["k"] == "pre" else "") + f"{c.get('tl') or str(round(c['a'])) + '㎡'} {eok(c['p'])}{fl}" + (" 신고가" if c.get("up") else "")
    def push_top(cards):   # 주요거래 알림 둘째 줄: 오늘 신규 84타입 금액 상위 2건 (단지 중복 없이, 84타입이 없으면 59타입) → '서면 써밋 더뉴 11.26억 · 래미안어반파크1단지 7.8억'
        for ty in ("84타입", "59타입"):
            top, seen = [], set()
            for c in sorted((c for c in cards if c["k"] in ("sale", "pre") and c.get("ty") == ty), key=lambda c: -c["p"]):
                if c["n"] not in seen:
                    seen.add(c["n"])
                    top.append(f"{c['n']} {eok(c['p'])}")   # 알림은 짧게: 11억2,600 → 11.26억
                if len(top) == 2:
                    break
            if top:
                return " · ".join(top)
        return ""
    search = []
    pre_dup = []   # 검색에서 뺀 분양권 (이름, 단지 페이지 이름, 위치, 위치)
    moved_paths = {}
    import prof
    prof.start()   # 지역별 페이지 만들기 — 어느 계산이 오래 걸리는지 표본으로 (1.2 · 결과 안 바뀜)
    for sd in sidos:
        key = sd["key"]
        sdb = {src: dbs[src][key] for src in D.SOURCES}
        fetched = set(sdb["sale"]["fetched"])
        l2_of = {c: l["key"] for l in sd["l2"] for c in l["codes"]}
        l2_name = {l["key"]: l["name"] for l in sd["l2"]}
        for t in sdb["sale"]["trades"]:
            t["l2"] = l2_name.get(l2_of.get(t.get("c")), t["d"])
        ready = bool(fetched)
        l2_word = "구·군" if sd["metro"] else "시·군"
        sdir = regions.sido_slug(sd["short"])        # 주소: /busan/ , /busan/haeundae-gu.html
        l2slug, used = {}, set()
        for l in sd["l2"]:
            sl = regions.slug(l["name"]) or l["key"]
            if sl in used or sl == "index":
                sl = f"{sl}-{l['key']}"
            used.add(sl)
            l2slug[l["key"]] = sl
            SLUG_NAMES[f"/{sdir}/{sl}"] = f"{sd['short']} {l['name']}"   # 현황 페이지 순위용 이름표
        os.makedirs(os.path.join(SITE, sdir), exist_ok=True)
        tlc = {}   # 타입 글자·공급면적 평형 (카드·단지 페이지 59·84 평당가)

        def tlabel(t, sd=sd, tlc=tlc):
            """청약홈 단지(같은 시군구·같은 이름)의 주택형 전용면적과 거래 면적이 같으면 약식표기 (84A …)."""
            ml = applyhome.type_manual(t["d"].split()[-1] if t.get("d") else "", t["n"], t["a"])
            if ml:   # 직접 넣은 타입 (tools/type_manual.json)
                return ml
            labs = applyhome.area_labels([(x[4], x[2]) for x in ttypes(t)], t["a"])
            if len(labs) == 1:   # 같은 면적에 타입이 여럿(84A·84B 면적 같음)이면 글자를 붙이지 않음
                lab = labs.pop()
                return lab if lab[-1].isalpha() else ""
            return ""

        def ttypes(t, sd=sd, tlc=tlc):
            """이 거래 단지의 청약홈 주택형 목록 (같은 시군구·같은 이름의 공고 · 옛 공고 · 직접 이은 공고)."""
            k = (t.get("c"), t["n"])
            if k not in tlc:
                h = match_house(houses, sd, t)
                if h and t.get("src") != "pre" and ckey(h["name"]) != ckey(t["n"]):
                    h = None   # 매매·전월세는 이름이 정확히 같을 때만 (같은 이름의 옛 단지 오인 방지)
                if not h and t.get("src") != "pre":   # 2020년 이전 분양 단지 (청약홈 옛 공고) — 이름이 같거나, 글자 순서만 다르거나(명지 더샵 ↔ 더샵명지), 직접 넣은 옛 이름
                    tn = dict(t, n=applyhome.name_alias(t["n"]))
                    kk = sorted(ckey(tn["n"]))
                    gu = t["d"].split()[-1]
                    h = next((x for x in applyhome.old_houses() if applyhome.gu_in(gu, x["addr"]) and sorted(ckey(x["name"])) == kk), None)
                    lid = None if h else applyhome.type_link(gu, t["n"])
                    if lid:   # 이름이 달라 못 잇던 단지 — 전국 스캔으로 찾은 공고 (tools/type_link.json)
                        h = next((x for x in list(houses) + applyhome.old_houses() if x["id"] == lid), None)
                tlc[k] = [x for x in (h or {}).get("types", []) if len(x) >= 5]
            return tlc[k]
        D.TYPE_LABEL = tlabel
        def tpy(t, sd=sd):
            """평형 — 직접 넣은 평형, 청약홈 공고 공급면적, 없으면 건축물대장 공급면적 (둘 다 없으면 None → 전용면적 환산)."""
            py = applyhome.py_manual(t["d"].split()[-1] if t.get("d") else "", t["n"], t["a"]) or applyhome.area_py(ttypes(t), t["a"])   # 직접 넣은 평형 (tools/apt_manual.json) 우선
            if not py and CX.BLDG and t.get("j") and t.get("c"):
                py = bldg.py_of(CX.BLDG["cache"], t["c"], CX.BLDG["name"]({"c": t["c"], "u": t.get("u", "")}), t["j"], t["a"])
            return py
        D.TYPE_PY = tpy
        aptn = {}   # 단지명 → [(주소 낱말, 단지 페이지)] — 청약홈 공고를 못 찾은 분양권 거래를 같은 이름 단지 페이지로
        if key in APT_SIDOS:   # 단지 페이지 (과거 실거래가 있는 시도)
            pby = PS.group(sd, sdb, HIST, months[-1], houses, match_house)
            D.PRE_BY[key] = pby
            done, srch, aurls, moved, alias = CX.build(sd, sdir, sdb, HIST, months[-1], now, env, SITE, l2slug, l2_of, ckey, SITE_URL, STORE,
                                                pre=PS.moving(pby, houses, now), houses=houses, pre_all=pby, pyf=D.TYPE_PY, pre_orphan=pre_orphans(sd, sdb, months[-1], houses))
            D.APT_PAGES |= done
            D.APT_ALIAS.update(alias)
            D.PRE_MOVED.update(moved)
            for x in srch:
                aptn.setdefault(ckey(x[0]), []).append((x[1].split(), x[2][len(sdir) + 1:-5]))
            sm = {x[2]: x for x in srch}   # 입주 후 매매 단지로 옮겨 간 분양권: 관심단지에 남은 예전 주소 → 새 주소 (moved.json)
            for hid, k in moved.items():
                np_ = f"{sdir}/apt/{k}.html"
                if np_ in sm:
                    moved_paths[f"{sdir}/pre/{hid}.html"] = [np_, sm[np_][0], sm[np_][1]]
            search += srch
            urls += aurls
            done, srch, aurls = PS.build(sd, sdir, sdb, HIST, months[-1], now, env, SITE, l2slug, l2_of, houses, match_house, STORE, SITE_URL,
                                         by=pby, moved=moved, ranks=CX.PRE_RANKS)
            D.PRE_PAGES |= done
            # 같은 시군구에 같은 이름(별칭 포함)의 단지 페이지가 있는 분양권은 검색 목록에서 빼고 단지 페이지 하나만 (청담 르엘 · 분양권 ↔ 청담르엘)
            nk = lambda n: CX.snorm(n).replace("아파트", "")
            byname = defaultdict(list)
            for x in sm.values():
                for n in {x[0], *(x[4].split("|") if len(x) > 4 else [])}:
                    byname[nk(n)].append(x)
            keep = []
            for x in srch:
                gu = x[1].replace(" · 분양권", "").strip() + " "
                hid = x[2].rsplit("/", 1)[-1][:-5]
                hit = next((a for n in {x[0], *PS.TNAMES.get(hid, ())} for a in byname.get(nk(n), []) if a[1].startswith(gu)), None)
                if hit:
                    hit[3] = max(hit[3], x[3])   # 검색 순위는 분양권 거래 수도 반영
                    pre_dup.append((x[0], hit[0], x[1], hit[1]))
                else:
                    keep.append(x)
            search += keep
            urls += aurls
        base = {"date_label": now.strftime("%y.%m.%d"), "date_full": now.strftime("%Y%m%d"), "notices": [],
                "l2_word": l2_word, "home_href": "../index.html", "root": "../", "site_url": SITE_URL,
                "l2opts": sorted([(l["name"], f"{l2slug[l['key']]}.html") for l in sd["l2"]]) if len(sd["l2"]) > 1 else [],   # 가나다순
                "dates": date_opts(days, today_s, "index.html", False), "apt_base": f"../{sdir}/"}
        if not ready:
            base["notices"].append("이 지역은 실거래 데이터를 수집하고 있습니다. 며칠 안에 채워집니다.")
        # --- 레벨1
        kapt_l2 = kapt_rows_by_l2(sd)
        ccache = {}
        mcache = {}   # 단지 최고층수 (K-apt) — cinfo 가 채움
        D.HIGH_DT = {}

        pre_hist = pre_history(key)
        pre_now = defaultdict(list)
        for t in sdb["pre"]["trades"]:
            if not t.get("ip"):   # 손바뀜(분양 세대 중 거래)은 분양권만 — 입주권 빼고 (12.25)
                pre_now[(t.get("c"), ckey(t["n"]))].append((t["a"], int(t["dt"])))
        pcache = {}
        _pp = []

        def _pre_poi(_pp=_pp):   # 분양권 카드용 위치 정보 (처음 쓸 때 한 번만 읽음)
            if not _pp:
                import poi as _P
                _pp.append(_P.load(os.path.join(STORE, "poi.json")))
            return _pp[0]

        def cinfo(t, kapt_l2=kapt_l2, l2_of=l2_of, ccache=ccache, mcache=mcache, sd=sd, sdir=sdir, pre_hist=pre_hist, pre_now=pre_now, pcache=pcache, aptn=aptn):
            """실거래 카드용 단지 세대수·사용승인일 (K-apt). 분양권은 청약홈 입주예정월·공급세대수 + 분양 이후 누적 거래."""
            if t.get("src") == "pre":
                ck = (t.get("c"), ckey(t["n"]), D.area_type(t["a"]) if D.area_type(t["a"]) != "기타" else round(t["a"]))
                if ck not in pcache:
                    areas = pre_hist.get(ck[:2], []) + pre_now.get(ck[:2], [])
                    h = match_house(houses, sd, t)
                    since = int(re.sub(r"\D", "", (h or {}).get("pbl") or "")[:8] or 0)   # 모집공고 이전 거래는 같은 이름의 옛 단지
                    pc = sum(1 for a, d in areas if same_type(a, t["a"]) and d >= since)
                    extra = {"pc": pc}
                    if h and h["id"] in D.PRE_PAGES:
                        extra["h"] = f"pre/{h['id']}"   # 분양권 페이지
                    if h and (pp := _pre_poi().get(f"pre:{h['id']}")):   # 카페 글: 분양권도 초등학교(배정 예정)·역 (12.24)
                        _sc = (pp.get("as") or [None])[0] or pp.get("sc")
                        if _sc and _sc[0]:
                            extra["sc"] = [_sc[0], _sc[1] or 0, 2 if pp.get("as") else 0]   # 2 = 배정 예정 (입주 전)
                        if pp.get("st"):
                            extra["st"] = [pp["st"][0], pp["st"][1]]
                    if h and h["id"] in D.PRE_MOVED:   # 12.29: 위 주변 정보 if 의 elif 였어서, 위치 정보가 있는 단지는 링크가 빠졌음 (드파인 광안)
                        extra["h"] = f"apt/{D.PRE_MOVED[h['id']]}"   # 입주 후 매매 단지로 옮겨 간 곳
                    elif not extra.get("h") and (ap := next((r for w, r in aptn.get(ckey(t["n"]), []) if (t.get("d") or "-").split()[-1] in w), None)):
                        extra["h"] = ap   # 옛 공고라 청약홈에 없지만 같은 구·군에 같은 이름 단지 페이지가 있음
                    if extra.get("h", "").startswith("apt/") and (px := CX.PAGE_X.get(f"{sdir}/{extra['h'][4:]}")):   # 입주한 단지: 단지 페이지와 같은 학교·역 소요시간 (12.29 드파인 광안 — 분양 공고 주소 기준이라 달랐음)
                        for k2 in ("sc", "st"):
                            if px.get(k2):
                                extra[k2] = list(px[k2])
                    if h:
                        sup = sum(n for a, n, *_ in h["types"] if same_type(a, t["a"]))
                        if sup:
                            extra["sup"] = sup
                        pcache[ck] = (h["total"] or None, h["mvn"] or None, extra)
                    else:
                        pcache[ck] = (None, None, extra)
                return pcache[ck]
            pk = t.get("s")
            pi = CX.PAGE_INFO.get(f"{sdir}/{D.APT_ALIAS[pk][0] if pk in D.APT_ALIAS else pk}") if pk else None
            if pi and (pi[0] or pi[1]):
                return pi   # 단지 페이지가 있으면 페이지와 같은 세대수·입주 (이름이 K-apt 와 달라도 지번으로 찾은 값)
            k2 = l2_of.get(t.get("c"))
            ck = (k2, ckey(t["n"]), t.get("u") or "")   # 같은 이름이라도 법정동이 다르면 다른 단지
            if ck not in ccache:
                rows = kapt_l2.get(k2, [])
                same = [r for r in rows if ckey(r["name"]) == ck[1]]
                if not same:   # 이름이 조금 다르면: 같은 법정동을 먼저, 이름 길이 차이가 가장 작은 단지 하나
                    cand = [r for r in rows if ck[1] and (ck[1] in ckey(r["name"]) or ckey(r["name"]) in ck[1])]
                    cand.sort(key=lambda r: (r.get("dongri") != t.get("u"), abs(len(ckey(r["name"])) - len(ck[1]))))
                    same = cand[:1]
                mcache[ck] = max((CX._int(r.get("max_floor")) for r in same), default=0)   # 최고층 (카페 글)
                ccache[ck] = ((sum(r["households"] for r in same) or None),
                              (min((r.get("approval_date") or "9") for r in same) if same else None)) if same else (None, None)
                if ccache[ck][1] == "9":
                    ccache[ck] = (ccache[ck][0], None)
            return ccache[ck]

        def max_floor(t, mcache=mcache, l2_of=l2_of, sdir=sdir):
            """실거래 카드용 단지 최고층수: 단지 페이지(K-apt 지번 기준) → K-apt 이름 맞춤. 분양권은 없음 (0)."""
            if t.get("src") == "pre":
                return 0
            pk = t.get("s")
            mf = CX.PAGE_MF.get(f"{sdir}/{D.APT_ALIAS[pk][0] if pk in D.APT_ALIAS else pk}") if pk else 0
            if mf:
                return mf
            cinfo(t)   # mcache 채움
            return mcache.get((l2_of.get(t.get("c")), ckey(t["n"]), t.get("u") or ""), 0)
        D.MAX_FLOOR = max_floor
        D.PAGE_EXTRA = lambda t, sdir=sdir: (CX.PAGE_X.get(f"{sdir}/{D.APT_ALIAS[t['s']][0] if t['s'] in D.APT_ALIAS else t['s']}") if t.get("s") and t.get("src") != "pre" else None)   # 카페 글: 순위·초등학교·역

        hh_all = hist_highs(sd)   # 역대 최고가를 신고가 기준값에 더함 (오늘·지난 날짜 화면 모두) — 저장할 때는 다시 뺌(매번 history 에서 읽음)
        for h in [sdb["sale"].setdefault("highs3", {})] + list((sdb["sale"].get("highs3_by") or {}).values()):
            for k, v in hh_all.items():
                if v > h.get(k, 0):
                    h[k] = v
        hh_rent = hist_highs(sd, "rent")   # 전세 신고가도 역대(2011년~) 기준
        for h in [sdb["rent"].setdefault("highs3", {})] + list((sdb["rent"].get("highs3_by") or {}).values()):
            for k, v in hh_rent.items():
                if v > h.get(k, 0):
                    h[k] = v
        sale_ctx, rent_ctx, highs_s, highs_r = D.build_trades(subset(sdb, set(sd["codes"])), now, cinfo)
        HH_ALL[key], HH_ALL_R[key] = hh_all, hh_rent
        # 홈 '주요거래': 오늘 신규 매매·분양권 (타입별 금액순은 화면에서) — site/major/{시도}.json
        os.makedirs(os.path.join(SITE, "major"), exist_ok=True)
        with open(os.path.join(SITE, "major", f"{sdir}.json"), "w", encoding="utf-8") as f:
            json.dump({"d": now.strftime("%y.%m.%d"), "c": [[c["n"], c["gu"], c["ty"], c.get("py") or 0, str(c.get("f", "")), c["p"],
                                                            1 if c["k"] == "pre" else 0, 1 if c.get("up") else 0, c.get("h", ""), c.get("si", "")]
                                                           for c in sale_ctx["cards"] if c["k"] in ("sale", "pre")]},
                      f, ensure_ascii=False, separators=(",", ":"))
        favc = [dict(c, nw=1) for c in sale_ctx["cards"] if c.get("h")]   # 관심단지 화면용 (최근 7일, 단지 페이지 있는 거래) · nw=오늘 공개분
        if not fallback:   # 날짜별 기준값도 보관 (최근 3일) — 신규 공개가 없는 날 전날 기준으로 다시 보여줄 때 사용
            for src, h in (("sale", highs_s), ("rent", highs_r)):
                by = sdb[src].setdefault("highs3_by", {})
                by[now.strftime("%Y%m%d")] = h
                for d in sorted(by)[:-8]:
                    by.pop(d)
            sdb["sale"]["highs3"], sdb["rent"]["highs3"] = highs_s, highs_r
        l2_hh = {l2_name[k]: sum(r["households"] for r in rows) for k, rows in kapt_l2.items()}
        if key == BUSAN:
            ind_args = (l2_hh, D.INDICATOR_COMPLEXES, "d", [l["name"] for l in sd["l2"]])
            ind = D.build_indicator(sdb["sale"]["trades"], now, *ind_args)
            rule = "부산 지표단지 21곳 (직접 지정)"
        else:
            complete = {l["key"] for l in sd["l2"] if all(f"{c}|{ym}" in fetched for c in l["codes"] for ym in months)}
            picks = pick_indicators(sd, sdb["sale"]["trades"], now, kapt_l2, l2_of, complete)
            cx = {l2_name[k]: [{"name": p["name"], "households": p["households"],
                                "keywords": p.get("names") or [p["name"]], "exact": True, "avg84": D.fmt_short(p["avg84"]) if p["avg84"] else "",
                                "rule": p.get("rule", "")}] for k, p in picks.items()}
            ind_args = (l2_hh, cx, "l2", [l["name"] for l in sd["l2"]])
            ind = D.build_indicator(sdb["sale"]["trades"], now, *ind_args)
            rule = f"{l2_word}별 최근 1년 84타입 평균거래가 상위 5위 안에서 거래량 최다 단지 · 84타입 거래가 없으면 거래 최다 단지 · {quarter(now)} 고정"
        ctx = dict(base, sale=sale_ctx, rent=rent_ctx, indicator=ind, has_ind=bool(ind["count"]), level=1,
                   hi={"s": sdir, "g": "", "n": sd["short"]} if key in APT_SIDOS else None,
                   region=sd["short"], region_full=sd["sido"], ind_rule=rule,
                   crumbs=[("전국", "../index.html"), (sd["short"], None)], page_url=f"{SITE_URL}/{sdir}/",
                   seo_title=f"{sd['short']} 아파트 실거래가·신고가 | 옆집얼마",
                   seo_desc=f"{sd['short']} 아파트 실거래가와 신고가를 매일 알려드립니다. {sd['sido']} {l2_word}별 신규 매매·전월세 최고가와 지표단지 거래량 — 옆집얼마")
        urls.append(f"{SITE_URL}/{sdir}/")
        redirect(f"r/{key}/index.html", f"{sdir}/index.html")   # 예전 주소 → 새 주소
        with open(os.path.join(SITE, sdir, "index.html"), "w", encoding="utf-8") as f:
            f.write(tpl.render(ctx))
        # 홈 '거래활발도': 이 시도의 지표단지·구군 조각 + 전국 순위 재료
        nm_s = "전남광주" if sd["short"] == "광주전남" else sd["short"]
        cx = act_cx(sd, sdir, sdb, cinfo, l2_of, l2_name, now, houses, top=20)
        ind["cx"] = cx[:20]   # 거래활발도 '단지별순위' Top 20
        act_nat["c"] += [dict(i, sido=("전남광주" if sd["short"] == "광주전남" else sd["short"])) for i in cx]   # '전국단지순위' 후보 (시도별 상위 20)
        if ind["count"] or ind["gus"] or ind["cx"]:
            os.makedirs(os.path.join(SITE, "act"), exist_ok=True)
            with open(os.path.join(SITE, "act", f"{sdir}.html"), "w", encoding="utf-8") as f:
                f.write(env.get_template("_act_frag.html").render(ind=ind, region=sd["short"], l2_word=l2_word))
            act_sidos.append([nm_s, sdir])
        if ind.get("gu_rate"):
            t = ind["gu_total"]
            act_nat["s"].append({"n": nm_s, "c3": t["c3"], "c1": t["c1"], "r3": t["r3"], "r1": t["r1"], "trend": t["trend"], "change": t["change"], "h": f"{sdir}/index.html"})
            for g in ind["gus"]:
                if (g.get("hh") or 0) >= 20000:   # 작은 시군구 제외 (아파트 2만세대 이상)
                    act_nat["g"].append({"n": f"{nm_s} {g['name']}", "c3": g["c3"], "c1": g["c1"], "r3": g["r3"], "r1": g["r1"], "trend": g["trend"], "change": g["change"]})
        # --- 레벨2
        chips = []
        if len(sd["l2"]) > 1:
            for l in sd["l2"]:
                s2, r2, _, _ = D.build_trades(subset(sdb, set(l["codes"])), now, cinfo)
                c2 = dict(base, sale=s2, rent=r2, indicator=None, has_ind=False, level=2,
                          hi={"s": sdir, "g": l["name"], "n": sd["short"]} if key in APT_SIDOS else None,
                          dates=date_opts(days, today_s, f"{l2slug[l['key']]}.html", False),
                          region=l["name"], region_full=f"{sd['sido']} {l['name']}",
                          crumbs=[("전국", "../index.html"), (sd["short"], "index.html"), (l["name"], None)],
                          page_url=f"{SITE_URL}/{sdir}/{l2slug[l['key']]}",
                          seo_title=f"{sd['short']} {l['name']} 아파트 실거래가·신고가 | 옆집얼마",
                          seo_desc=f"{sd['short']} {l['name']} 아파트 실거래가와 신고가를 매일 알려드립니다. {l['name']} 신규 매매·전세 최고가 — 옆집얼마")
                urls.append(f"{SITE_URL}/{sdir}/{l2slug[l['key']]}")
                redirect(f"r/{key}/{l['key']}.html", f"{sdir}/{l2slug[l['key']]}.html")
                with open(os.path.join(SITE, sdir, f"{l2slug[l['key']]}.html"), "w", encoding="utf-8") as f:
                    f.write(tpl.render(c2))
                chips.append({"name": l["name"], "href": f"{sdir}/{l2slug[l['key']]}.html", "cnt": s2["cnt"], "high": s2["high_cnt"]})
        chips.sort(key=lambda c: c["name"])   # 지역 선택 시트도 가나다순
        for c in sale_ctx["cards"]:
            if c.get("h"):
                pa = push["apts"].setdefault(f"{sdir}/{c['h']}.html", {"n": c["n"], "t": [], "s": []})
                if len(pa["t"]) < 5:
                    pa["t"].append(push_msg(c))
                if c["k"] in ("sale", "pre") and len(pa["s"]) < 5:   # 매매만 (금액 높은 순으로 들어옴): [문구, 금액, 신고가]
                    pa["s"].append([push_sale(c), c["p"], 1 if c.get("up") else 0])
        nm = "전남광주" if sd["short"] == "광주전남" else sd["short"]
        push["regions"][f"{sdir}/index.html"] = {"n": nm, "c": sale_ctx["cnt"], "h": sale_ctx["high_cnt"], "r": rent_ctx["cnt"], "t": push_top(sale_ctx["cards"])}
        import subscr, notice as NT   # 청약단지: 최근 60일 모집공고 단지 (전 시도)
        sk_names = {subscr.nkey(n) for x in search if x[1].split()[:1] == [sd["short"]] for n in {x[0], *(x[4].split("|") if len(x) > 4 else [])}}
        ci_memo, sub_ci = {}, cinfo
        if os.environ.get("UI_SNAP") == "1":   # 청약 전용 배포(tools/sub_fast.py)용: 이 시도 입력값 기록 (cinfo 는 본 값만)
            def sub_ci(t, f=cinfo, m=ci_memo):
                r = f(t)
                m[subscr.ci_key(t)] = r
                return r
        nsub = subscr.build(SITE, STORE, sd, sdir, sdb["sale"]["trades"], houses, now, D.APT_ALIAS, D.APT_PAGES,
                            NT.load(os.path.join(STORE, "notice.json")), sub_ci, skip=D.PRE_PAGES | set(D.PRE_MOVED), moved=D.PRE_MOVED, pre_by=D.PRE_BY.get(key, {}), pre_pages=D.PRE_PAGES,
                            skip_names=sk_names)
        if os.environ.get("UI_SNAP") == "1":
            d4 = (now - timedelta(days=400)).strftime("%Y%m%d")
            SUB_REC.append({"sd": sd, "sdir": sdir, "ci": ci_memo, "skip_names": sk_names, "pre_by": D.PRE_BY.get(key, {}),
                            "sale": [{k: t[k] for k in ("dt", "a", "s", "n", "c", "p", "u") if k in t} for t in sdb["sale"]["trades"] if str(t["dt"]) >= d4]})
        if nsub[1]:
            sub_sidos.append(["전남광주" if sd["short"] == "광주전남" else sd["short"], sdir, nsub[0]])
        if key in APT_SIDOS:   # 최고가: 연도별 단지·타입·월 최고 거래 (과거 데이터 있는 해부터)
            hi_build(sd, sdir, sdb, cinfo, l2_of, l2_name)
            import budget, poi as POI   # 나의 예산: 예산 맞춤 추천용 단지 목록
            budget.build(SITE, sd, sdir, sdb["sale"]["trades"], cinfo, l2_of, l2_name, D.APT_PAGES,
                         POI.load(os.path.join(STORE, "poi.json")), now, D.APT_ALIAS,
                         midf=lambda mz, gu, k=key: __import__("school").mid_card(CX.MIDX.get(k), mz, gu),
                         pre=sdb["pre"]["trades"])
            bud_sidos.append(["전남광주" if sd["short"] == "광주전남" else sd["short"], sdir])
        if key in APT_SIDOS:   # 인기단지 '많이 산 단지': 기간·지역별 거래 많은 단지 (주 단위는 공개일, 월·연 단위는 계약일)
            pop_build(sd, sdir, sdb, cinfo, l2_of, l2_name, houses)
        # --- 지난 날짜 (최근 7일 중 신규 공개가 있었던 날) — /{시도}/d{날짜}/
        for dd in days[1:]:
            day = now.replace(year=int(dd[:4]), month=int(dd[4:6]), day=int(dd[6:]))
            ddir = os.path.join(SITE, sdir, f"d{dd}")
            os.makedirs(ddir, exist_ok=True)
            arch = dict(base, date_label=day.strftime("%y.%m.%d"), date_full=dd, home_href="../../index.html", root="../../", apt_base=f"../../{sdir}/",
                        archive=True, page_url=None)
            s1, r1, _, _ = D.build_trades(subset_asof(sdb, set(sd["codes"]), dd), day, cinfo)
            favc += [c for c in s1["cards"] if c.get("h")]
            ind_d = D.build_indicator([t for t in sdb["sale"]["trades"] if (t.get("seen") or "") <= dd], day, *ind_args)
            cd = dict(arch, sale=s1, rent=r1, indicator=ind_d, has_ind=bool(ind_d["count"]), level=1,
                      region=sd["short"], region_full=sd["sido"], ind_rule=rule,
                      crumbs=[("전국", "../../index.html"), (sd["short"], None)],
                      dates=date_opts(days, dd, "index.html", True), seo_title=ctx["seo_title"], seo_desc=ctx["seo_desc"])
            with open(os.path.join(ddir, "index.html"), "w", encoding="utf-8") as f:
                f.write(tpl.render(cd))
            if len(sd["l2"]) > 1:
                for l in sd["l2"]:
                    sl = l2slug[l["key"]]
                    s2, r2, _, _ = D.build_trades(subset_asof(sdb, set(l["codes"]), dd), day, cinfo)
                    c2 = dict(arch, sale=s2, rent=r2, indicator=None, has_ind=False, level=2,
                              region=l["name"], region_full=f"{sd['sido']} {l['name']}",
                              crumbs=[("전국", "../../index.html"), (sd["short"], "index.html"), (l["name"], None)],
                              dates=date_opts(days, dd, f"{sl}.html", True),
                              seo_title=f"{sd['short']} {l['name']} 아파트 실거래가·신고가 | 옆집얼마", seo_desc="")
                    with open(os.path.join(ddir, f"{sl}.html"), "w", encoding="utf-8") as f:
                        f.write(tpl.render(c2))
        if key in APT_SIDOS:
            os.makedirs(os.path.join(SITE, "fav"), exist_ok=True)
            with open(os.path.join(SITE, "fav", f"{sdir}.json"), "w", encoding="utf-8") as f:
                json.dump(favc, f, ensure_ascii=False, separators=(",", ":"))
            with open(os.path.join(SITE, "fav", f"s_{sdir}.json"), "w", encoding="utf-8") as f:   # 관심단지 목록 요약 (최근 가격 · 3개월 거래 · 12.29)
                json.dump(CX.FAV_SUM.get(sdir, {}), f, ensure_ascii=False, separators=(",", ":"))
        home.append({"key": key, "short": sd["short"], "sido": sd["sido"], "href": f"{sdir}/index.html",
                     "ready": ready, "cnt": sale_ctx["cnt"], "high": sale_ctx["high_cnt"], "rent": rent_ctx["cnt"],
                     "avg84": avg84(sdb["sale"]["trades"], now), "l2_word": l2_word, "chips": chips,
                     "hl": [{"n": c["n"], "gu": c["gu"], "ty": f"{int(c['a'])}㎡" if c.get("a") else c["ty"],   # 신고가: 실제 전용면적 (62.19㎡ 를 '59타입'으로 묶지 않게)
                             "p": c["p"], "b": c.get("b"), "href": f"{sdir}/{c['h']}.html" if c.get("h") else f"{sdir}/index.html"}
                            for c in sorted((c for c in sale_ctx["cards"] if c["k"] in ("sale", "pre") and c.get("up")), key=lambda c: -c["p"])[:8]],
                     "mj": [{"n": c["n"], "p": c["p"], "href": f"{sdir}/{c['h']}.html" if c.get("h") else f"{sdir}/index.html"}   # 위젯 '오늘 주요거래' (신고가 제외 가격순)
                            for c in sorted((c for c in sale_ctx["cards"] if c["k"] in ("sale", "pre") and not c.get("up")), key=lambda c: -c["p"])[:8]]})
        print(f"🧾 {sd['short']}: 신규 매매 {sale_ctx['cnt']} · 신고가 {sale_ctx['high_cnt']} · 페이지 {1 + len(chips)}개")
    prof.stop("⏱ 지역별 페이지 만들기 — 오래 걸린 곳")

    # 홈 막대그래프: 최근 30일 날짜별 '신규 공개 매매' 건수 (홈 숫자와 같은 기준 = 그날 새로 공개된 매매+분양권)
    # 날마다 store/home_daily.json 에 {날짜: {"_": 전국, 시도코드: 건수}} 로 쌓는다 (지역 즐겨찾기 시 그 시도 그래프).
    # 처음 한 번은 거래의 공개일(seen)로 아는 날을 채운다 (전국 수집 시작 11.14 부터).
    dpath = os.path.join(STORE, "home_daily.json")
    try:
        with open(dpath, encoding="utf-8") as f:
            hist_d = json.load(f)
    except (OSError, ValueError):
        hist_d = {}
    hist_d = {d: (v if isinstance(v, dict) else {"_": v}) for d, v in hist_d.items() if d not in PENDING_DAYS}
    today_d = now.strftime("%Y%m%d")
    if not args.only:   # 일부 시도만 만든 시험 빌드는 기록하지 않음
        from collections import Counter
        for sd in sidos:
            sc = Counter(t.get("seen") for src in ("sale", "pre") for t in dbs[src][sd["key"]]["trades"])
            for d, c in sc.items():
                if d and "20261114" <= d < today_d and sd["key"] not in hist_d.get(d, {}):
                    hist_d.setdefault(d, {})[sd["key"]] = c
        for d, v in hist_d.items():
            if "_" not in v:
                v["_"] = sum(c for k, c in v.items() if k != "_")
        hist_d[today_d] = dict({h["key"]: h["cnt"] for h in home}, _=sum(h["cnt"] for h in home))
        hist_d = dict(sorted(hist_d.items())[-120:])
        with open(dpath, "w", encoding="utf-8") as f:
            json.dump(hist_d, f, separators=(",", ":"))
    else:
        hist_d.setdefault(today_d, dict({h["key"]: h["cnt"] for h in home}, _=sum(h["cnt"] for h in home)))
    # 공개일만 이어 붙인 30칸: 기록이 있는 날 + 기록 시작(11.14) 전의 화~토 자리 (일·월·공휴일 등 공개 없는 날은 건너뜀)
    ddays, dd = [], now
    while len(ddays) < 30:
        ds = dd.strftime("%Y%m%d")
        if hist_d.get(ds, {}).get("_") or (ds < "20261114" and dd.weekday() in (1, 2, 3, 4, 5)):
            ddays.append(ds)
        dd -= timedelta(days=1)
    ddays.reverse()
    daily = [[d, hist_d.get(d, {}).get("_")] for d in ddays]
    daily_by = {k: [hist_d.get(d, {}).get(k) for d in ddays] for k in ["_"] + [h["key"] for h in home]}
    # 홈 막대그래프: 최근 1년(52주) 주별 '계약일' 매매 건수 (월요일 시작 주). 신고 기한이 계약 후 30일이라
    # 그 주 일요일이 30일 안인 최근 주는 아직 늘어나는 중 → 빗금 ('신고 중'). DB 는 13개월치라 1년이 다 들어 있음
    wk0 = (now - timedelta(days=now.weekday())).replace(hour=0, minute=0, second=0, microsecond=0)
    wks = [(wk0 - timedelta(weeks=i)).strftime("%Y%m%d") for i in range(51, -1, -1)]
    wcut = (now - timedelta(days=36)).strftime("%Y%m%d")   # 주 시작(월)이 이보다 뒤면 그 주 일요일이 30일 안
    wfade = sum(1 for w in wks if w > wcut)
    import collections   # (위 'from collections import Counter' 가 함수 안에 있어 Counter 는 여기서 지역 이름)
    wk_by = {"_": collections.Counter()}
    for sd in sidos:
        c = collections.Counter()
        for t in dbs["sale"][sd["key"]]["trades"]:
            dt = str(t.get("dt") or "")
            if dt >= wks[0] and dt <= today_d:
                d0 = datetime.strptime(dt, "%Y%m%d")
                c[(d0 - timedelta(days=d0.weekday())).strftime("%Y%m%d")] += 1
        wk_by[sd["key"]] = c
        wk_by["_"].update(c)
    weekly_by = {k: [c.get(w, 0) for w in wks] for k, c in wk_by.items()}
    # 주요거래 이미지의 '거래량 추이': 시도별 최근 1년 주별 계약 매매(wk, 홈과 같은 기준) + 예전 60일 공개일 신규(t) → major/{시도}.json 에 덧붙임
    d60 = (now - timedelta(days=59)).strftime("%Y%m%d")
    for h in home:
        mp = os.path.join(SITE, "major", f"{h['href'].split('/')[0]}.json")
        if os.path.exists(mp):
            with open(mp, encoding="utf-8") as f:
                mj = json.load(f)
            mj["t"] = [[d, v[h["key"]]] for d, v in sorted(hist_d.items()) if d >= d60 and d <= today_d and v.get(h["key"])]
            mj["wk"] = [wks, weekly_by.get(h["key"]) or [0] * len(wks), wfade]   # 홈 막대와 같은 기준: 최근 1년 주별 계약 매매 · 마지막 wfade 주는 신고 중
            with open(mp, "w", encoding="utf-8") as f:
                json.dump(mj, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(SITE, "moved.json"), "w", encoding="utf-8") as f:
        json.dump(moved_paths, f, ensure_ascii=False, separators=(",", ":"))
    subw = {}   # 홈 '청약' 칸: 시도별 청약 접수 기간 [시작, 끝] (특별공급~2순위, 안 끝난 것만) — 오늘 기준 접수 중 수는 화면에서 셈
    for _nm, sdir, _n in sub_sidos:
        try:
            with open(os.path.join(SITE, "sub", f"{sdir}.json"), encoding="utf-8") as f:
                shs = json.load(f).get("h", [])
        except (OSError, ValueError):
            continue
        for x in shs:
            sc = x.get("sch") or {}
            ds = [d for d in (sc.get("sp1"), sc.get("r1a") or sc.get("rc1"), sc.get("r2")) if d]
            if ds and ds[-1] >= today_d:
                subw.setdefault(sdir, []).append([ds[0], ds[-1]])
    hc = {"date_label": now.strftime("%y.%m.%d"), "sidos": home, "subw": subw, "site_url": SITE_URL, "daily": daily, "daily_by": daily_by, "wks": wks, "weekly": weekly_by["_"], "weekly_by": weekly_by, "wfade": wfade,
          "tot": {k: sum(h[k] for h in home) for k in ("cnt", "high", "rent")},
          "max_cnt": max([h["cnt"] for h in home] + [1]), "hl5": hl_pick(home, 7, must=("부산", "대구"))}
    with open(os.path.join(SITE, "index.html"), "w", encoding="utf-8") as f:
        f.write(env.get_template("home.html").render(hc))
    def wg(n, c, h, r, u, hl, mj):   # 신고가 3 · 주요거래 3 — 같은 단지는 한 번만 (신고가 쪽 우선)
        seen, out = set(), {"hl": [], "mj": []}
        for k, lst in (("hl", hl), ("mj", mj)):
            for x in lst:
                if len(out[k]) < 3 and (x["n"], x["href"]) not in seen:
                    seen.add((x["n"], x["href"]))
                    out[k].append({"n": x["n"], "p": x["p"], "u": x["href"]})
        return {"n": n, "c": c, "h": h, "r": r, "u": u, **out}
    with open(os.path.join(SITE, "widget.json"), "w", encoding="utf-8") as f:   # 앱 홈 화면 위젯 (관심지역 · 없으면 전국)
        json.dump({"d": now.strftime("%m.%d"),
                   "all": wg("전국", hc["tot"]["cnt"], hc["tot"]["high"], hc["tot"]["rent"], "index.html",
                             sorted((x for h in home for x in h["hl"]), key=lambda x: -x["p"]),
                             sorted((x for h in home for x in h.get("mj", [])), key=lambda x: -x["p"])),
                   "s": {h["key"]: wg(h["short"], h["cnt"], h["high"], h["rent"], h["href"], h["hl"], h.get("mj", [])) for h in home}},
                  f, ensure_ascii=False, separators=(",", ":"))
    try:
        rss_write(home, hc["tot"], now, not args.only)
    except Exception as e:
        print(f"⚠ RSS 실패: {type(e).__name__}: {e}")
    import weekly   # 주간변동률 (한국부동산원 주간 아파트 매매·전세가격지수)
    weekly.build(SITE, STORE, datetime.now(D.KST))
    with open(os.path.join(SITE, "weekly.html"), "w", encoding="utf-8") as f:
        f.write(env.get_template("weekly.html").render(today=now.strftime("%Y%m%d")))
    with open(os.path.join(SITE, "major.html"), "w", encoding="utf-8") as f:   # 주요거래 (시도·구군별 오늘 신규 매매 타입별 Top 15)
        f.write(env.get_template("major.html").render(today=now.strftime("%Y%m%d"),
                sidos=[["전남광주" if h["short"] == "광주전남" else h["short"], h["href"].split("/")[0]] for h in home]))
    with open(os.path.join(SITE, "draft-f428e712.html"), "w", encoding="utf-8") as f:   # 블로그 초안 (검색 제외 · 메뉴 없음 · 알기 어려운 주소)
        f.write(env.get_template("blog.html").render(today=now.strftime("%Y%m%d"),
                sidos=[["전남광주" if h["short"] == "광주전남" else h["short"], h["href"].split("/")[0]] for h in home]))
    share_dir = re.sub(r"[^A-Za-z0-9_-]", "", os.environ.get("SHARE_PATH", ""))   # 카톡 공유 도우미 (운영자 전용): 주소는 GitHub Secrets 에만 — 코드·로그에 남기지 않음
    if len(share_dir) >= 12:
        os.makedirs(os.path.join(SITE, share_dir), exist_ok=True)
        # 본문은 R2(/ks/{해시}.html)에 두고 숨은 주소엔 불러오는 껍데기만 — 카페 공유 화면만 고친 날 전체 배포(30분) 없이 Kshare.yml 이 1~2분에 올림 (12.23)
        ks_sidos = [["전남광주" if h["short"] == "광주전남" else h["short"], h["href"].split("/")[0]] for h in home]
        ks_key = hashlib.sha256(share_dir.encode()).hexdigest()[:24]   # 숨은 주소를 되돌릴 수 없는 이름
        os.makedirs(os.path.join(SITE, "ks"), exist_ok=True)
        with open(os.path.join(SITE, "ks", f"{ks_key}.html"), "w", encoding="utf-8") as f:
            f.write(env.get_template("kshare.html").render(today=now.strftime("%Y%m%d"), sidos=ks_sidos))
        with open(os.path.join(SITE, "ks", f"{ks_key}.json"), "w", encoding="utf-8") as f:   # 빠른 배포가 같은 값으로 다시 그리도록
            json.dump({"sidos": ks_sidos}, f, ensure_ascii=False)
        with open(os.path.join(SITE, share_dir, "index.html"), "w", encoding="utf-8") as f:
            f.write(KS_STUB.replace("__KEY__", ks_key))
        os.makedirs(os.path.join(SITE, share_dir, "home"), exist_ok=True)   # 운영 센터: 지표 요약 + 운영 도구 바로가기 (같은 비밀번호)
        with open(os.path.join(SITE, share_dir, "home", "index.html"), "w", encoding="utf-8") as f:
            f.write(env.get_template("ops.html").render(today=now.strftime("%Y%m%d")))
    with open(os.path.join(SITE, "pop.html"), "w", encoding="utf-8") as f:   # 인기단지 (많이 산 단지 · 실시간 검색)
        f.write(env.get_template("pop.html").render(today=now.strftime("%Y%m%d"),
                sidos=[["전남광주" if h["short"] == "광주전남" else h["short"], h["href"].split("/")[0]] for h in home if h["key"] in APT_SIDOS]))
    act_nat["s"].sort(key=lambda r: -r["r3"])
    act_nat["g"] = sorted(act_nat["g"], key=lambda r: -r["r3"])[:20]   # 전국 시군구 상위 20
    act_nat["c"] = sorted(act_nat["c"], key=lambda r: (-r["r3"], -r["r1"]))[:20]   # 전국 단지 상위 20 (500세대 이상·분양권 제외)
    with open(os.path.join(SITE, "act.html"), "w", encoding="utf-8") as f:   # 거래활발도 (단지별순위(전국·시도) · 시도별순위 · 시군구순위 · 시도별상세)
        f.write(env.get_template("act.html").render(today=now.strftime("%Y%m%d"), nat=act_nat, sidos=act_sidos,
                date_label=now.strftime("%y.%m.%d")))
    import rate, budget   # 금리 (한국은행 ECOS, 하루 한 번)
    rate_d = rate.build(STORE)
    for kind, title in (("privacy", "개인정보처리방침"), ("terms", "이용안내·저작권"), ("contact", "문의하기")):   # 메뉴 맨 아래 작은 글씨 링크
        with open(os.path.join(SITE, f"{kind}.html"), "w", encoding="utf-8") as f:
            f.write(env.get_template("policy.html").render(today=now.strftime("%Y%m%d"), kind=kind, title=title, email=CONTACT_EMAIL))
    with open(os.path.join(SITE, "rate.html"), "w", encoding="utf-8") as f:
        f.write(env.get_template("rate.html").render(today=now.strftime("%Y%m%d"), rate=rate_d))
    mort = (rate_d.get("mort") or [[None, 4.5]])[-1]
    with open(os.path.join(SITE, "budget.html"), "w", encoding="utf-8") as f:   # 나의 예산 (예산 계산 + 맞춤 추천)
        f.write(env.get_template("budget.html").render(today=now.strftime("%Y%m%d"), rules=budget.RULES, sidos=bud_sidos,
                mort={"v": mort[1], "m": mort[0] or ""}))
    with open(os.path.join(SITE, "sub.html"), "w", encoding="utf-8") as f:   # 청약단지
        f.write(env.get_template("sub.html").render(today=now.strftime("%Y%m%d"), sidos=sub_sidos, naver_map_id=os.environ.get("NAVER_MAP_ID", "").strip()))
    with open(os.path.join(SITE, "hi.html"), "w", encoding="utf-8") as f:   # 최고가 (기간·지역·평형별)
        f.write(env.get_template("hi.html").render(today=now.strftime("%Y%m%d"),
                sidos=[["전남광주" if h["short"] == "광주전남" else h["short"], h["href"].split("/")[0]] for h in home if h["key"] in APT_SIDOS]))
    import subscr as _sub
    push["subs"] = _sub.EV   # 관심 청약 일정 알림
    _sub.write_map(SITE, D.PRE_PAGES | set(D.PRE_MOVED))   # 지도의 청약 단지 마커 (분양권 거래 생기면 빼고 일반 말풍선)
    if SUB_REC:   # 청약 전용 배포(Sub.yml · tools/sub_fast.py)가 쓸 입력값 — ui_fast.py save 가 저장본에 같이 넣음
        import pickle
        with open("sub_rec.pkl", "wb") as f:
            pickle.dump({"recs": SUB_REC, "alias": D.APT_ALIAS, "apt_pages": D.APT_PAGES, "pre_pages": D.PRE_PAGES, "pre_moved": D.PRE_MOVED,
                         "cx": {k: getattr(CX, k) for k in ("NEARG", "NINFO", "NEARK", "PAGE_INFO")}, "near_r": CX.NEAR_R}, f, protocol=pickle.HIGHEST_PROTOCOL)
        print(f"🏗️ 청약 전용 배포 기록 {len(SUB_REC)}개 시도 · {os.path.getsize('sub_rec.pkl') / 1e6:.0f}MB")
    with open(os.path.join(SITE, "push.json"), "w", encoding="utf-8") as f:
        json.dump(push, f, ensure_ascii=False, separators=(",", ":"))
    with open(os.path.join(SITE, "nearby.html"), "w", encoding="utf-8") as f:   # 내 주변 단지 (앱 메뉴)
        f.write(env.get_template("nearby.html").render(today=now.strftime("%Y%m%d")))
    with open(os.path.join(SITE, "map.html"), "w", encoding="utf-8") as f:   # 지도 (앱 메뉴) — 네이버 지도 Client ID 는 GitHub Secrets(NAVER_MAP_ID), 없으면 목록(nearby)으로 안내
        f.write(env.get_template("map.html").render(today=now.strftime("%Y%m%d"), naver_map_id=os.environ.get("NAVER_MAP_ID", "").strip(),
                                                    data_base=os.environ.get("R2_PUBLIC", "https://data.nextdoorprice.com") if os.environ.get("R2_OUT") else ""))   # 단지 카드: 거래 데이터 JSON (R2) — 없으면 단지 페이지 안의 데이터
    with open(os.path.join(SITE, "settings.html"), "w", encoding="utf-8") as f:   # 설정 (화면 모드 · 나중에 알림)
        f.write(env.get_template("settings.html").render(today=now.strftime("%Y%m%d"),   # 알림 지역 고르기용 (시·도 → 구·군)
                regs=[[h["key"], "전남광주" if h["short"] == "광주전남" else h["short"], h["href"].split("/")[0]] for h in home]))
    if CX.GEO:   # 내 주변 단지용 좌표: 0.2도(약 20km) 칸마다 geo/{위도칸}_{경도칸}.json
        cells = defaultdict(list)
        for g in CX.GEO:
            cells[f"{int(g[1] * 5)}_{int(g[2] * 5)}"].append(g)
        os.makedirs(os.path.join(SITE, "geo"), exist_ok=True)
        for c, v in cells.items():
            with open(os.path.join(SITE, "geo", f"{c}.json"), "w", encoding="utf-8") as f:
                json.dump(v, f, ensure_ascii=False, separators=(",", ":"))
        print(f"📍 내 주변 단지 좌표 {len(CX.GEO):,}곳 · {len(cells)}칸")
        with open(os.path.join(SITE, "geo", "today.json"), "w", encoding="utf-8") as f:   # 지도 '오늘' 버튼: 그날 새로 공개된 매매 단지 (1.1)
            json.dump({"d": CX.TODAY_D[0], "a": CX.TODAY_NEW}, f, ensure_ascii=False, separators=(",", ":"))
        print(f"⚡ 지도 오늘 공개 단지 {len(CX.TODAY_NEW):,}곳 ({CX.TODAY_D[0]})")
        # 동네 고르기: 시·도 → 구·군 → 동 목록(geo/rg/idx.json)과 구·군마다 단지 파일(geo/rg/{시도폴더}-{번호}.json)
        sname = {h["href"].split("/")[0]: ("전남광주" if h["short"] == "광주전남" else h["short"]) for h in home}
        tree = defaultdict(lambda: defaultdict(list))
        for g in CX.GEO:
            sd_, w = g[3].split("/")[0], (g[4] or "").split()
            if not w:
                continue
            gu, dong = (w[0], " ".join(w[1:])) if len(w) > 1 else ((sname.get(sd_, ""), w[0]) if sd_ == "sejong" else (w[0], ""))
            tree[sd_][gu].append([*g[:11], dong])   # 지도 요약([11])은 빼고 가볍게
        os.makedirs(os.path.join(SITE, "geo", "rg"), exist_ok=True)
        idx = []
        for sd_ in [h["href"].split("/")[0] for h in home]:
            if sd_ not in tree:
                continue
            gus = []
            for i, gu in enumerate(sorted(tree[sd_])):
                v = tree[sd_][gu]
                cnt = defaultdict(int)
                for x in v:
                    if x[-1]:
                        cnt[x[-1]] += 1
                gus.append([gu, sorted(cnt.items())])
                with open(os.path.join(SITE, "geo", "rg", f"{sd_}-{i}.json"), "w", encoding="utf-8") as f:
                    json.dump(v, f, ensure_ascii=False, separators=(",", ":"))
            idx.append([sd_, sname.get(sd_, sd_), gus])
        with open(os.path.join(SITE, "geo", "rg", "idx.json"), "w", encoding="utf-8") as f:
            json.dump(idx, f, ensure_ascii=False, separators=(",", ":"))
        print(f"🏘️ 동네 고르기: 시·도 {len(idx)}곳 · 구·군 {sum(len(x[2]) for x in idx)}곳")
    with open(os.path.join(SITE, "fav.html"), "w", encoding="utf-8") as f:   # 관심단지 (기기에 저장한 단지의 최근 7일 거래)
        f.write(env.get_template("fav.html").render(today=now.strftime("%Y%m%d"),
                regs=[[h["key"], "전남광주" if h["short"] == "광주전남" else h["short"], h["href"].split("/")[0]] for h in home]))
    try:   # 학군 (학교알리미 공시 · 통학구역 배정 단지) — 실패해도 다른 페이지는 그대로
        import school
        sch = school.pages(school.load(STORE, os.environ.get("SCHOOLINFO_API_KEY", ""), now), sidos, regions.sido_slug,
                           {d: {n: sorted(v, key=lambda x: -x[2]) for n, v in m.items()} for d, m in CX.SCHOOL_APTS.items()})
        if sch:
            os.makedirs(os.path.join(SITE, "school"), exist_ok=True)
            for d, v in sch.items():
                with open(os.path.join(SITE, "school", f"{d}.json"), "w", encoding="utf-8") as f:
                    json.dump(v, f, ensure_ascii=False, separators=(",", ":"))
            order = [regions.sido_slug(sd["short"]) for sd in sidos]
            with open(os.path.join(SITE, "school.html"), "w", encoding="utf-8") as f:
                f.write(env.get_template("school.html").render(today=now.strftime("%Y%m%d"),
                        sidos=[[d, sch[d]["name"]] for d in order if d in sch]))
    except Exception as e:
        print(f"⚠ 학군 페이지 실패: {type(e).__name__}: {e}")
    try:   # 입주·미분양 (K-apt 사용승인 · 청약홈 입주예정 · KOSIS 미분양·인구)
        import supply
        sup = supply.build(SITE, STORE, os.environ.get("KOSIS_API_KEY", ""), sidos, houses, now, D.PRE_PAGES, __import__("subscr").IDS)
        if sup:
            with open(os.path.join(SITE, "supply.html"), "w", encoding="utf-8") as f:
                f.write(env.get_template("supply.html").render(today=now.strftime("%Y%m%d"), sidos=sup))
    except Exception as e:
        print(f"⚠ 입주·미분양 페이지 실패: {type(e).__name__}: {e}")
    try:
        pop_all_write()
    except Exception as e:
        print(f"⚠ 인기단지 전국 실패: {type(e).__name__}: {e}")
    with open(os.path.join(SITE, "cmp.html"), "w", encoding="utf-8") as f:   # 단지비교 (최대 3곳 · 로그인하면 계정에 저장)
        f.write(env.get_template("cmp.html").render(today=now.strftime("%Y%m%d")))
    with open(os.path.join(SITE, "slugnames.json"), "w", encoding="utf-8") as f:   # 지역 페이지 주소 → 이름 (현황 페이지 순위용)
        json.dump(SLUG_NAMES, f, ensure_ascii=False, separators=(",", ":"))
    if pre_dup:
        print(f"🔎 검색: 단지 페이지와 이름이 같은 분양권 {len(pre_dup)}곳은 단지 페이지 하나만 (예: {', '.join(d[0] + '→' + d[1] for d in pre_dup[:3])})")
    try:   # 청약 단지 중 단지·분양권 페이지가 없는 것 → 검색하면 청약 상세 (같은 시군구에 같은 이름 단지 페이지가 있으면 그쪽만)
        import subscr as _sb
        _nk = lambda n: CX.snorm(n).replace("아파트", "")
        _have = {(x[1].split()[0], _nk(n)) for x in search for n in {x[0], *(x[4].split("|") if len(x) > 4 else [])}}   # (시도, 이름)
        _add = [x for x in _sb.SEARCH if (x[1].split()[0], _nk(x[0])) not in _have]
        search += _add
        print(f"🔎 검색: 청약 단지 {len(_add)}곳 추가 (단지 페이지 없는 곳 → 청약 상세)")
    except Exception as e:
        print(f"⚠ 검색 청약 단지 실패: {type(e).__name__}: {e}")
    with open(os.path.join(SITE, "search.json"), "w", encoding="utf-8") as f:   # 단지 검색 목록 [이름, 위치, 주소, 거래수, (별칭 'a|b' — 있을 때만)]
        json.dump(sorted(search, key=lambda a: -a[3]), f, ensure_ascii=False, separators=(",", ":"))
    # 검색엔진용: 사이트맵 · robots.txt
    today_iso = now.strftime("%Y-%m-%d")
    menus = [f"{SITE_URL}/{m}" for m in ("major", "hi", "weekly", "act", "pop", "cmp", "school", "sub", "rate", "budget", "supply")   # 홈 메뉴 페이지
             if os.path.exists(os.path.join(SITE, f"{m}.html"))]
    allu = list(dict.fromkeys([f"{SITE_URL}/"] + menus + urls))
    parts = [allu[i:i + 20000] for i in range(0, len(allu), 20000)]   # 사이트맵 한 파일 2만 개씩 (네이버·구글 한도 5만 개 아래로)
    # 단지·분양권 페이지의 '최종 수정일'은 페이지 내용이 실제로 바뀐 날 (매일 오늘 날짜를 붙이면 검색엔진이 무시함).
    # store/page_mod.json: {주소: [내용 해시, 바뀐 날]} — 홈·메뉴·지역 페이지는 매일 바뀌므로 오늘
    mpath = os.path.join(STORE, "page_mod.json")
    try:
        with open(mpath, encoding="utf-8") as f:
            pmod = json.load(f)
    except (OSError, ValueError):
        pmod = {}
    lastmod = {}
    for u in allu:
        rel = u[len(SITE_URL) + 1:]
        if "/apt/" not in rel and "/pre/" not in rel:
            continue
        try:
            with open(os.path.join(SITE, rel), "rb") as f:
                hsh = hashlib.md5(f.read()).hexdigest()[:12]
        except OSError:
            continue
        o = pmod.get(rel)
        if not o or o[0] != hsh:
            o = pmod[rel] = [hsh, today_iso]
        lastmod[u] = o[1]
    if not args.only:
        with open(mpath, "w", encoding="utf-8") as f:
            json.dump(pmod, f, separators=(",", ":"))
    for n, part in enumerate(parts, 1):
        with open(os.path.join(SITE, f"sitemap-{n}.xml"), "w", encoding="utf-8") as f:
            f.write('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
            for u in part:
                f.write(f"<url><loc>{u}</loc><lastmod>{lastmod.get(u, today_iso)}</lastmod></url>\n")
            f.write("</urlset>\n")
    with open(os.path.join(SITE, "sitemap.xml"), "w", encoding="utf-8") as f:   # 사이트맵 인덱스 (제출 주소는 그대로 sitemap.xml)
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for n in range(1, len(parts) + 1):
            f.write(f"<sitemap><loc>{SITE_URL}/sitemap-{n}.xml</loc><lastmod>{today_iso}</lastmod></sitemap>\n")
        f.write("</sitemapindex>\n")
    print(f"🗺️ 사이트맵: 주소 {len(allu):,}개 · 파일 {len(parts)}개")
    with open(os.path.join(SITE, "robots.txt"), "w", encoding="utf-8") as f:
        f.write(f"User-agent: *\nAllow: /\nDisallow: /r/\n\nSitemap: {SITE_URL}/sitemap.xml\n")
    if D.MOLIT_API_KEY:
        for src in D.SOURCES:
            for sd in sidos:
                db = dbs[src][sd["key"]]
                for t in db["trades"]:
                    t.pop("l2", None)
                hh = HH_ALL.get(sd["key"]) if src == "sale" else HH_ALL_R.get(sd["key"]) if src == "rent" else None
                if hh:   # 역대 최고가(history)는 매번 다시 읽으므로 저장본에서 빼서 크기를 줄임
                    strip = lambda h: {k: v for k, v in h.items() if v > hh.get(k, 0)}
                    db["highs3"] = strip(db.get("highs3") or {})
                    db["highs3_by"] = {d: strip(h) for d, h in (db.get("highs3_by") or {}).items()}
                if db.get("_held"):
                    db["trades"] += db.pop("_held")
                save_db(src, sd["key"], db)
    print(f"✅ site/ 생성 완료 ({len(home)}개 시도)")
    if theme.UI_REC:   # 화면 빠른 배포(UI.yml)용: 페이지마다 템플릿·넘긴 값 — tools/ui_fast.py save 가 사이트 파일과 짝지어 R2(비공개)에 묶어 둠
        import pickle
        with open("ui_rec.pkl", "wb") as f:
            pickle.dump(theme.UI_REC, f, protocol=pickle.HIGHEST_PROTOCOL)
        print(f"🧩 화면 빠른 배포 기록 {len(theme.UI_REC):,}개 · {os.path.getsize('ui_rec.pkl') / 1e6:.0f}MB")


if __name__ == "__main__":
    main()
