"""분양 홈페이지에서 분양사가 내세우는 주변 장소 이름 (청약 상세 '분양사가 강조하는 곳' 칩).
- 홈페이지 첫 화면 + 입지·프리미엄·환경 메뉴 몇 쪽의 글자에서 역·학교·공원·백화점 같은 이름 후보를 뽑고,
  카카오 장소 검색으로 단지 근처에 실제로 있는 곳만 남김 (홍보 문장은 가져오지 않고 장소 이름만).
- store/hpkw.json 에 {주택관리번호: [[이름...], 날짜, 규칙 버전]} 으로 한 번만 저장. 못 읽었으면 공고 후 30일 안은 2일, 그 뒤엔 14일 뒤 다시."""
import collections
import re
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from urllib.parse import urljoin, urlparse

import requests

import poi

VER = 1
BUDGET = [60]   # 한 번 실행에 새로 읽을 홈페이지 수
UA = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"}
MENU = re.compile(r"입지|location|premium|프리미엄|환경|교통|생활", re.I)
SUF = r"역|초등학교|중학교|고등학교|여중|여고|초|중|고|공원|IC|나들목|백화점|아울렛|마트|대학교|병원|도서관|호수|해수욕장|시청|구청|군청|산업단지|산단|테크노밸리"
CAND = re.compile(r"([가-힣A-Za-z0-9]{1,10}(?:" + SUF + r"))(?![가-힣A-Za-z])")
STOP = re.compile(r"^(?:[A-Za-z0-9]+|.*작은도서관|동호수|어린이공원|소공원|근린공원|모집공고|입주자모집공고|공고|광고|최고|신고|부동산|지하철역|전철역|기차역|전역|광역|역|초|중|고|공원|마트|병원|초중고|"
                  r".*(하고|되고|있고|없고|않고|이고|지고|르고|우고|두고|오고|보고|주고|가고|내고|담고|닿고|높고|좋고|넓고|많고|깊고|가깝고|빠르고|쉽고|크고))$")
NEAR_M = {"역": 3000, "교": 3000, "초": 3000, "중": 3000, "고": 3000}   # 끝 글자별 거리 한도 (기본 8km · IC 포함, 산단·해수욕장·관청 15km)
LONG = re.compile(r"(산업단지|산단|테크노밸리|해수욕장|시청|구청|군청)$")


def _text(html):
    html = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>|<!--[\s\S]*?-->", " ", html, flags=re.I)
    return " ".join(re.sub(r"<[^>]+>", " ", html).replace("&nbsp;", " ").split())


def _get(s, u):
    try:
        r = s.get(u, timeout=12)
        if r.status_code != 200 or "html" not in r.headers.get("content-type", "html"):
            return None, u
        if not r.encoding or r.encoding.lower() == "iso-8859-1":
            r.encoding = r.apparent_encoding
        return r.text[:600000], r.url
    except Exception:
        return None, u


def candidates(hp):
    """홈페이지 글자에서 장소 이름 후보 → Counter (읽지 못하면 빈 Counter)"""
    s = requests.Session()
    s.headers.update(UA)
    html, final = _get(s, hp)
    if not html:
        return collections.Counter()
    host = urlparse(final).netloc
    pages, seen = [(final, html)], {final}
    for m in re.finditer(r"<i?frame[^>]+src=[\"']([^\"']+)", html, re.I):   # 프레임 안 본문
        u = urljoin(final, m.group(1))
        if u not in seen and len(pages) < 3:
            seen.add(u)
            t, f = _get(s, u)
            if t:
                pages.append((f, t))
    links = []
    for p_url, p_html in list(pages):
        for m in re.finditer(r"<a[^>]+href=[\"']([^\"'#]+)[\"'][^>]*>([\s\S]{0,200}?)</a>", p_html, re.I):
            u = urljoin(p_url, m.group(1))
            if urlparse(u).netloc == host and u not in seen and (MENU.search(_text(m.group(2))) or MENU.search(u)):
                seen.add(u)
                links.append(u)
    for u in links[:4]:
        t, f = _get(s, u)
        if t:
            pages.append((f, t))
    txt = " ".join(_text(t) for _, t in pages)
    return collections.Counter(k for k in CAND.findall(txt) if not STOP.match(k) and not k[0].isdigit())


def _school(c):
    """학교 이름이면 (앞부분, 정식 끝말) — '대신초' → ('대신', '초등학교')"""
    for full in ("초등학교", "중학교", "고등학교"):
        if c.endswith(full):
            return c[: -len(full)], full
    for a, full in (("여중", "여자중학교"), ("여고", "여자고등학교"), ("초", "초등학교"), ("중", "중학교"), ("고", "고등학교")):
        if c.endswith(a) and len(c) >= len(a) + 2:
            return c[: -len(a)], full
    return None


def verify(c, x, y):
    """카카오 장소 검색으로 단지 근처에 있는 곳인지 — 있으면 True
    (가까운 순으로 찾으면 '○○역 약국' 같은 가게가 앞에 오므로 역·학교는 분류로 좁혀 찾음)"""
    lim = 15000 if LONG.search(c) else NEAR_M.get(c[-1], 8000)
    near = lambda d: int(d.get("distance") or 99999) <= lim
    sch = _school(c)
    if sch:
        stem, full = sch
        return any(near(d) and (d.get("place_name") or "").replace(" ", "") == stem + full
                   for d in poi._k("search/keyword.json", query=stem + full, category_group_code="SC4", x=x, y=y, radius=lim, sort="distance"))
    if c[-1] in "초중고" and not c.endswith("여고"):
        return False
    if c.endswith("역"):
        if any(near(d) and (d.get("place_name") or "").replace(" ", "").startswith(c)
               for d in poi._k("search/keyword.json", query=c, category_group_code="SW8", x=x, y=y, radius=lim, sort="distance")):
            return True
        lim = 6000   # 기차역(KTX·SRT)
        return any(near(d) and (d.get("place_name") or "").replace(" ", "").startswith(c) and "기차" in (d.get("category_name") or "")
                   for d in poi._k("search/keyword.json", query=c, x=x, y=y, radius=lim))
    return any(near(d) and (d.get("place_name") or "").replace(" ", "").startswith(c)
               for d in poi._k("search/keyword.json", query=c, x=x, y=y, radius=min(lim, 20000)))


def pick(cnt, x, y, n=5):
    """후보 많이 나온 순으로 카카오 확인 (최대 25번) → 근처에 있는 이름 n개"""
    out = []
    for c, _ in cnt.most_common(25):
        if any(c in o or o in c for o in out):
            continue
        if verify(c, x, y):
            out.append(c)
            if len(out) >= n:
                break
    return out


def collect(houses, cache, coords, today, workers=6):
    """houses: [{id, hp}], coords: {id: (x, y)} → {id: [이름...]} (cache 갱신)"""
    td = today.strftime("%Y%m%d")
    todo, res = [], {}
    for h in houses:
        hid, hp = h["id"], h.get("hp")
        c = cache.get(hid)
        pbl = (h.get("pbl") or "").replace("-", "")[:8]
        recent = pbl.isdigit() and len(pbl) == 8 and (today - datetime.strptime(pbl, "%Y%m%d")).days <= 30
        wait = 2 if recent else 14   # 못 읽었으면: 공고 후 30일 안(청약 진행 중) 2일마다, 그 뒤엔 14일마다 다시
        fresh = c and c[2] == VER and (c[0] or (today - datetime.strptime(c[1], "%Y%m%d")).days < wait)
        if fresh or not hp or hid not in coords:
            res[hid] = c[0] if c else []
            continue
        if BUDGET[0] <= 0 or not poi.KAKAO:
            res[hid] = c[0] if c else []
            continue
        BUDGET[0] -= 1
        todo.append(h)

    def one(h):
        try:
            x, y = coords[h["id"]]
            return h["id"], pick(candidates(h["hp"]), x, y)
        except Exception:
            return h["id"], []
    with ThreadPoolExecutor(workers) as ex:
        for hid, names in ex.map(one, todo):
            cache[hid] = [names, td, VER]
            res[hid] = names
    return res
