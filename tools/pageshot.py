"""메뉴 페이지 상단 여백 점검: 390px 폭으로 열어 상단 블록들의 위치(세로 간격)와 스크린샷(base64 JPEG)을 출력.
사용: python tools/pageshot.py [페이지 ...]  (Probe 워크플로에서 실행 — 이 컨테이너에선 사이트 접속 불가)"""
import base64, json, subprocess, sys

subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
from playwright.sync_api import sync_playwright

BASE = "https://nextdoorprice.com/"
PAGES = [a for a in sys.argv[1:] if a.endswith(".html")] or ["weekly.html", "hi.html", "pop.html", "major.html", "act.html", "school.html", "sub.html",
                         "supply.html", "budget.html", "rate.html", "cmp.html", "fav.html"]
JS = """() => {
  const wrap = document.querySelector('.wrap') || document.body, out = [];
  const nm = e => e.tagName.toLowerCase() + (e.id ? '#' + e.id : '') + (e.className && typeof e.className === 'string' ? '.' + e.className.trim().split(/\\s+/).join('.') : '');
  const vis = e => { const r = e.getBoundingClientRect(), cs = getComputedStyle(e); return r.height > 4 && cs.display !== 'none' && cs.visibility !== 'hidden'; };
  const walk = (el, d) => [...el.children].forEach(c => {
    if (!vis(c) || ['SCRIPT', 'STYLE', 'LINK'].includes(c.tagName)) return;
    const r = c.getBoundingClientRect(); if (r.top > 900) return;
    const card = /\\b(card|sec)\\b/.test(c.className) || c.tagName === 'SECTION';
    out.push([d, nm(c).slice(0, 60), Math.round(r.top), Math.round(r.bottom), getComputedStyle(c).position]);
    if (!card && d < 2 && r.height > 60) walk(c, d + 1);
  });
  walk(wrap, 0);
  // 눈에 보이는 상자(배경·테두리 있는 가장 바깥 요소)의 세로 띠 — 위아래 간격 점검용
  const tb = document.querySelector('.topbar'), tbb = tb ? tb.getBoundingClientRect().bottom : 0, boxes = [];
  const seen = e => { const cs = getComputedStyle(e); return (cs.backgroundColor !== 'rgba(0, 0, 0, 0)' && cs.backgroundColor !== getComputedStyle(document.body).backgroundColor) || parseFloat(cs.borderTopWidth) > 0 || parseFloat(cs.borderBottomWidth) > 0; };
  const find = el => [...el.children].forEach(c => { if (c === tb || !vis(c)) return; const r = c.getBoundingClientRect(); if (r.top > 450) return;
    if (seen(c) && r.height > 20) boxes.push([Math.round(r.top - tbb), Math.round(r.bottom - tbb), nm(c).slice(0, 30)]); else find(c); });
  find(wrap); boxes.sort((a, b) => a[0] - b[0]);
  const bands = []; boxes.forEach(b => { const l = bands[bands.length - 1]; if (l && b[0] < l[1] - 2) { l[1] = Math.max(l[1], b[1]); l[2] += ' ' + b[2]; } else bands.push([...b]); });
  return { out, bands: bands.slice(0, 5) };
}"""
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 390, "height": 900})
    for i, path in enumerate(PAGES):
        try:
            pg.goto(BASE + path, wait_until="networkidle", timeout=45000)
        except Exception as e:
            print("==FAIL", path, e)
            continue
        pg.wait_for_timeout(1500)
        print("==PAGE", path, json.dumps(pg.evaluate(JS), ensure_ascii=False))
        img = pg.screenshot(type="jpeg", quality=60, clip={"x": 0, "y": 0, "width": 390, "height": 700})
        print(f"==PNG{i}==" + base64.b64encode(img).decode() + "==END==")
    b.close()
