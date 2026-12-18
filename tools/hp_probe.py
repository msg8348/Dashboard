"""분양 홈페이지에서 '입지' 소개 글자를 읽을 수 있는지 시험 (Probe.yml 로 수동 실행, 결과는 로그로만).
python tools/hp_probe.py [단지 수]  — 최근 모집공고 단지부터 분양 홈페이지가 있는 곳을 읽어
입지·프리미엄·환경 메뉴를 찾아 글자에서 역·학교·공원·도로 같은 이름을 뽑아 보여줌."""
import collections
import re
import sys
from urllib.parse import urljoin, urlparse

import requests

N = int(sys.argv[1]) if len(sys.argv) > 1 else 40
UA = {"User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.0 Mobile/15E148 Safari/604.1"}
MENU = re.compile(r"입지|location|premium|프리미엄|환경|교통|생활|loc\b|sub0?1", re.I)
KW = re.compile(r"([가-힣A-Za-z0-9]{1,12}(?:역|초등학교|초|중학교|고등학교|중|고|대학교|공원|IC|나들목|JC|대교|병원|백화점|마트|도서관|호수공원|천|강|산|해수욕장|터미널|시청|구청|산업단지|국가산단|테크노밸리))(?![가-힣])")
BAD = {"초", "중", "고", "역", "산", "강", "천", "공원", "마트", "병원"}


def text(html):
    html = re.sub(r"<script[\s\S]*?</script>|<style[\s\S]*?</style>|<!--[\s\S]*?-->", " ", html, flags=re.I)
    return " ".join(re.sub(r"<[^>]+>", " ", html).replace("&nbsp;", " ").split())


def get(s, u):
    try:
        r = s.get(u, timeout=15, allow_redirects=True)
        r.encoding = r.apparent_encoding if not r.encoding or r.encoding.lower() == "iso-8859-1" else r.encoding
        return r.status_code, r.text, r.url
    except Exception as e:
        return 0, str(e)[:80], u


def main():
    st = requests.get("https://raw.githubusercontent.com/msg8348/Dashboard/data/applyhome.json", timeout=60).json()
    hs = [h for h in st["houses"] if (h.get("hp") or "").strip()]
    hs.sort(key=lambda h: h.get("pbl") or "", reverse=True)
    stat = collections.Counter()
    for h in hs[:N]:
        hp = h["hp"].strip()
        hp = hp if hp.startswith("http") else "http://" + hp
        s = requests.Session(); s.headers.update(UA)
        code, html, final = get(s, hp)
        if code != 200:
            stat["접속 실패"] += 1; print(f"✗ {h['name']} | {hp} | {code} {html[:60] if not code else ''}"); continue
        pages, seen = [(final, html)], {final}
        for m in re.finditer(r"<i?frame[^>]+src=[\"']([^\"']+)", html, re.I):   # 프레임 안 본문
            u = urljoin(final, m.group(1))
            if u not in seen and len(pages) < 3:
                c, t, f = get(s, u); seen.add(u)
                if c == 200: pages.append((f, t))
        links = []
        for p_url, p_html in list(pages):
            for m in re.finditer(r"<a[^>]+href=[\"']([^\"'#]+)[\"'][^>]*>([\s\S]{0,200}?)</a>", p_html, re.I):
                u, lab = urljoin(p_url, m.group(1)), text(m.group(2))
                if urlparse(u).netloc == urlparse(final).netloc and (MENU.search(lab) or MENU.search(u)) and u not in seen:
                    links.append((u, lab)); seen.add(u)
        for u, lab in links[:4]:
            c, t, f = get(s, u)
            if c == 200: pages.append((f, t))
        alltxt = " ".join(text(t) for _, t in pages)
        kws = collections.Counter(k for k in KW.findall(alltxt) if k not in BAD and not re.fullmatch(r"\d+.*", k))
        imgs = sum(len(re.findall(r"<img", t, re.I)) for _, t in pages)
        tag = "읽힘" if len(kws) >= 3 else ("글자 적음" if len(alltxt) < 800 else "키워드 적음")
        stat[tag] += 1
        print(f"{'✓' if tag == '읽힘' else '·'} {h['name']} | {final[:60]} | 쪽 {len(pages)} (입지 메뉴 {len(links)}) | 글자 {len(alltxt):,} · 그림 {imgs} | {', '.join(k for k, _ in kws.most_common(10))}")
    print("\n요약:", dict(stat))


if __name__ == "__main__":
    main()
