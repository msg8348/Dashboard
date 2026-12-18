"""분양 홈페이지 미리보기 (청약단지 상세 '공식 홈페이지' 카드) — store/og.json 캐시.

홈페이지가 카톡·SNS 공유용으로 공개한 대표 사진(og:image)·제목(og:title) 주소만 저장 (사진 파일은 저장·복사하지 않음).
https 사진만 (http 사진은 사이트에서 막힘). 14일마다 다시 확인, 실패한 곳은 3일 뒤 다시.
"""
import json
import os
import re
from concurrent.futures import ThreadPoolExecutor
from html import unescape
from urllib.parse import urljoin
from urllib.request import Request, urlopen

UA = "Mozilla/5.0 (compatible; nextdoorprice-linkpreview/1.0)"
_META = re.compile(r"<meta\b[^>]*>", re.I)
_ATTR = re.compile(r"""([a-zA-Z:_-]+)\s*=\s*("[^"]*"|'[^']*'|[^\s>]+)""")


def norm(u):
    """홈페이지 주소 정리 — 'www.x.co.kr' → 'http://www.x.co.kr'. 이상한 값이면 ''."""
    u = (u or "").strip()
    if not u or " " in u or "." not in u:
        return ""
    if not re.match(r"https?://", u, re.I):
        u = "http://" + u.lstrip("/")
    return u


def parse(html, base):
    """HTML 에서 og:image · og:title (없으면 twitter:image · <title>)."""
    meta = {}
    for m in _META.finditer(html):
        a = {k.lower(): unescape(v.strip("\"'")) for k, v in _ATTR.findall(m.group(0))}
        k = (a.get("property") or a.get("name") or "").lower()
        if k and a.get("content") and k not in meta:
            meta[k] = a["content"].strip()
    img = meta.get("og:image") or meta.get("og:image:secure_url") or meta.get("twitter:image") or ""
    img = urljoin(base, img) if img else ""
    if img.startswith("http://"):
        img = ""   # http 사진은 https 사이트에서 안 보임
    t = meta.get("og:title") or ""
    if not t:
        mt = re.search(r"<title[^>]*>(.*?)</title>", html, re.I | re.S)
        t = unescape(mt.group(1)).strip() if mt else ""
    return {"i": img[:500] if img.startswith("https://") else "", "t": " ".join(t.split())[:80]}


def fetch(url, timeout=8):
    with urlopen(Request(url, headers={"User-Agent": UA, "Accept": "text/html"}), timeout=timeout) as r:
        if "html" not in (r.headers.get("content-type") or "html").lower():
            return {"i": "", "t": ""}
        raw = r.read(400_000)
        cs = r.headers.get_content_charset() or ""
        if not cs:
            m = re.search(rb"charset=[\"']?([\w-]+)", raw[:4000], re.I)
            cs = m.group(1).decode() if m else "utf-8"
        try:
            html = raw.decode(cs, "replace")
        except LookupError:
            html = raw.decode("utf-8", "replace")
        return parse(html, r.geturl())


def load(path):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return {}


def save(path, cache):
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(cache, f, ensure_ascii=False, separators=(",", ":"))


def update(cache, urls, today, budget=80, workers=8):
    """urls 중 오래됐거나 처음인 곳만 받기 (한 번에 budget 곳). today = 'YYYYMMDD'."""
    from datetime import datetime
    td = datetime.strptime(today, "%Y%m%d")

    def stale(u):
        c = cache.get(u)
        if not c:
            return True
        age = (td - datetime.strptime(c.get("d", "20000101"), "%Y%m%d")).days
        return age >= (14 if (c.get("i") or c.get("t")) else 3)
    todo = [u for u in dict.fromkeys(urls) if u and stale(u)][:budget]

    def one(u):
        try:
            return u, fetch(u)
        except Exception:
            return u, {"i": "", "t": "", "e": 1}
    if todo:
        with ThreadPoolExecutor(workers) as ex:
            for u, r in ex.map(one, todo):
                cache[u] = dict(r, d=today)
        print(f"🖼️ 분양 홈페이지 미리보기 {len(todo)}곳 확인 (사진 있음 {sum(1 for u in todo if cache[u].get('i'))}곳)")
    return cache
