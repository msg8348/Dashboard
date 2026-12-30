"""다크 모드 CSS 만들기 — 모든 페이지의 CSS(템플릿 <style>, static/*.css, search.js 등이 넣는 CSS)에서 색이 든 규칙을 찾아
'html.dk 선택자{바뀐 색}' 규칙으로 바꿔 static/dark.css 로 쓴다 (사이트 만들 때마다 새로 만듦 → 화면을 고쳐도 다크 모드가 따라감).

화면 모드: 페이지 <head> 의 theme_head() 가 localStorage 'ndp_theme' (system·light·dark, 기본 system) 를 보고
<html class="dk"> 를 붙인다 — 시스템 모드면 기기 설정(prefers-color-scheme)을 따른다.
색 바꾸는 규칙:
  배경 — 흰색은 카드색, 페이지 바탕(#eef1f4 등)은 가장 어둡게, 옅은 회색 칸은 카드보다 한 단계 밝게, 옅은 색 배경(분홍·하늘 등)은 같은 색의 어두운 톤
  글자 — 진한 글자는 밝게, 파랑·빨강 같은 색 글자는 같은 색을 밝게
  선 — 옅은 선은 어두운 선으로
  진한 색 배경(남색 박스·파란 버튼)은 그대로
수동 보정은 아래 EXTRA 에.
"""
import colorsys
import glob
import os
import re

OUT = os.path.join("static", "dark.css")
PRE = "html.dk"

# 자주 쓰는 회색들은 정확히 정해 둔다 (나머지는 밝기로 계산)
BG = {"ffffff": "181f2c", "eef1f4": "0e131c", "eef1f5": "222b3b", "f2f4f7": "222b3b", "f6f8fa": "212a39", "f4f6f9": "212a39",
      "f4f6fa": "232c3c", "f7f8fb": "1d2534", "fbfcfd": "151b27", "f8fafc": "1d2534", "e2e6ec": "1d2534", "f0f2f5": "252e3e",
      "eceff3": "252e3e", "e6e9ef": "1d2534", "f6f7f9": "212a39", "f3f5f8": "212a39", "e7ebf1": "2a3446"}
SOLID = {"var(--blue)": "#2f5fe8", "var(--red)": "#c9503a", "var(--teal)": "#12806d", "var(--violet)": "#6a4be0",
         "var(--vio)": "#6a4be0", "var(--vio2)": "#6a4be0", "var(--green)": "#1d8a55"}
FG = {"7048e8": "a48ff7", "5b3cc4": "9b86f2", "17202c": "e9edf3", "1b2230": "e9edf3", "222222": "e9edf3", "2a3342": "d9dfe8", "4a5566": "b3bccb", "5b6472": "a2acbb",
      "6b7684": "98a2b2", "8a94a3": "8591a3", "000000": "e9edf3"}
LINE = {"e6eaef": "283141", "dfe5ea": "283141", "d6dce4": "323c4e", "e6eaf0": "283141", "d6dbe2": "323c4e", "e3e8ee": "283141"}


def _hex(c):
    c = c.lower().lstrip("#")
    if len(c) in (3, 4):
        c = "".join(x * 2 for x in c[:3]) + (c[3] * 2 if len(c) == 4 else "")
    return c


def _rgb(h):
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def _out(r, g, b, a=None):
    r, g, b = (max(0, min(255, round(x * 255))) for x in (r, g, b))
    return f"rgba({r},{g},{b},{a})" if a is not None else f"#{r:02x}{g:02x}{b:02x}"


def _lum(r, g, b):
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def map_color(rgb, kind, a=None):
    """kind: bg · fg · line · shadow"""
    r, g, b = rgb
    h, l, s = colorsys.rgb_to_hls(r, g, b)
    key = _out(r, g, b)[1:]
    if kind == "shadow":
        return _out(0, 0, 0, round(min(0.6, (a if a is not None else 1) * 2.2), 2)) if l < 0.5 else _out(r, g, b, a)
    if kind == "bg":
        if key in BG:
            return "#" + BG[key] if a is None else _out(*_rgb(BG[key]), a)
        if l > 0.8:
            if s < 0.18:   # 옅은 회색 칸
                v = 0.14 + (1 - l) * 0.9
                return _out(*colorsys.hls_to_rgb(0.61, v, 0.22), a)
            return _out(*colorsys.hls_to_rgb(h, 0.17 if l < 0.95 else 0.15, min(0.55, s * 0.55)), a)   # 옅은 색 배경 → 같은 색 어두운 톤
        if l < 0.16 and s < 0.3:   # 거의 검정 (토스트 등) — 카드보다 밝게
            return _out(*colorsys.hls_to_rgb(0.61, 0.24, 0.2), a)
        return _out(r, g, b, a)   # 진한 색 배경은 그대로
    if kind == "fg":
        if key in FG:
            return "#" + FG[key] if a is None else _out(*_rgb(FG[key]), a)
        if l > 0.9:
            return _out(r, g, b, a)   # 흰 글자는 그대로 (색 버튼 위)
        if s < 0.15:   # 회색 글자: 밝기 뒤집기
            return _out(*colorsys.hls_to_rgb(h, max(0.55, min(0.92, 1.02 - l * 0.85)), s), a)
        if _lum(r, g, b) < 0.45:   # 진한 색 글자 → 밝게
            return _out(*colorsys.hls_to_rgb(h, max(l, 0.66), min(0.85, s * 0.8)), a)
        return _out(r, g, b, a)
    if kind == "line":
        if key in LINE:
            return "#" + LINE[key]
        if l > 0.75:
            v = 0.14 + (1 - l) * 0.55 if s < 0.2 else 0.3
            return _out(*colorsys.hls_to_rgb(h if s >= 0.2 else 0.61, v, min(0.4, s) if s >= 0.2 else 0.2), a)
        if l < 0.3 and s < 0.3:
            return _out(*colorsys.hls_to_rgb(0.61, 0.75, 0.15), a)   # 진한 회색 선 → 밝은 선
        return _out(r, g, b, a)
    return _out(r, g, b, a)


COLOR = re.compile(r"#[0-9a-fA-F]{3,8}\b|rgba?\([^)]*\)")
PROPS = {"background": "bg", "background-color": "bg", "color": "fg", "fill": "fg", "stroke": "fg", "caret-color": "fg",
         "text-decoration-color": "line", "outline": "line", "outline-color": "line", "box-shadow": "shadow", "text-shadow": "shadow",
         "column-rule": "line"}


def kind_of(prop):
    if prop in PROPS:
        return PROPS[prop]
    if prop.startswith("border"):
        return "line"
    if prop.startswith("--"):
        return None   # 변수는 이름으로 판단 (아래)
    return None


def var_kind(name, val):
    n = name.lower()
    if any(k in n for k in ("line", "bd", "border")):
        return "line"
    if n.strip("-") == "cl" or any(k in n for k in ("bg", "surf", "card", "paper")):
        return "bg"
    if any(k in n for k in ("ink", "muted", "tx", "text", "fg", "blue", "red", "teal", "amber", "green", "navy", "acc", "vio")):
        return "navy" if n.strip("-") == "navy" else "fg"
    return None


def conv_value(val, kind):
    def one(m):
        t = m.group(0)
        if t.startswith("#"):
            h = _hex(t)
            if len(h) not in (6, 8):
                return t
            a = round(int(h[6:8], 16) / 255, 2) if len(h) == 8 else None
            return map_color(_rgb(h[:6]), kind, a)
        nums = re.findall(r"[\d.]+%?", t)
        if len(nums) < 3:
            return t
        try:
            rgb = tuple(float(x) / 255 for x in nums[:3])
            a = float(nums[3]) if len(nums) > 3 and not nums[3].endswith("%") else None
        except ValueError:
            return t
        return map_color(rgb, kind, a)
    parts = re.split(r"(url\([^)]*\))", val)   # url(...) 안(그림 주소)은 그대로
    return "".join(x if x.startswith("url(") else COLOR.sub(one, x) for x in parts)


def parse(css):
    """(media 또는 '', 선택자, 선언문) 목록 — @media 한 단계만 따라감, @keyframes·@font-face 는 건너뜀."""
    css = re.sub(r"/\*.*?\*/", "", css, flags=re.S)
    out, i, n = [], 0, len(css)
    stack = []   # media 이름 스택
    buf = ""
    while i < n:
        c = css[i]
        if c == "{":
            head = buf.strip()
            buf = ""
            if head.startswith("@media") or head.startswith("@supports"):
                stack.append(head)
                i += 1
                continue
            if head.startswith("@"):
                depth, j = 1, i + 1   # @keyframes 등은 통째로 건너뜀
                while j < n and depth:
                    depth += {"{": 1, "}": -1}.get(css[j], 0)
                    j += 1
                i = j
                continue
            j = css.find("}", i)
            if j < 0:
                break
            out.append((" and ".join(stack), head, css[i + 1:j]))
            i = j + 1
            continue
        if c == "}":
            if stack:
                stack.pop()
            buf = ""
            i += 1
            continue
        buf += c
        i += 1
    return out


def prefix(sel):
    res = []
    for s in sel.split(","):
        s = s.strip()
        if not s or "%" in s or s.startswith(("from", "to")):
            continue
        if s in (":root", "html"):
            res.append(PRE)
        elif s.startswith("html"):
            res.append(PRE + s[4:])
        elif s.startswith(":root"):
            res.append(PRE + s[5:])
        else:
            res.append(f"{PRE} {s}")
    return ",".join(res)


def convert(css):
    rules, seen = [], set()
    for media, sel, body in parse(css):
        if "{{" in sel or "{%" in sel or not sel or sel.startswith("@") or "html.dk" in sel:   # 이미 다크용으로 직접 쓴 규칙은 그대로 둠
            continue
        decls, resets = [], []
        for d in body.split(";"):
            if ":" not in d:
                continue
            p, v = d.split(":", 1)
            p, v = p.strip().lower(), v.strip()
            vv = v.replace(" ", "").replace("!important", "")
            if p in ("background", "background-color", "border", "border-color", "box-shadow") and vv in ("none", "0", "transparent", "0none"):
                resets.append(f"{p}:{v}")   # 앞 규칙을 지우는 값(배경 없음·테두리 없음): 같은 선택자의 다크 규칙이 앞에 있으면 같이 넣어야 순서대로 이김
                continue
            if p in ("background", "background-color") and vv in SOLID:   # 흰 글자를 얹는 진한 색 배경: 다크에서 밝아진 변수 대신 진한 색 그대로
                decls.append(f"{p}:{SOLID[vv]}")
                continue
            if p in ("color", "fill", "stroke") and v.replace(" ", "").startswith("var(--navy)"):   # 네이비 글자: 다크에선 --navy 가 어두운 배경색이라 밝은 남색으로
                decls.append(f"{p}:#93a5e8")
                continue
            if not COLOR.search(re.sub(r"url\([^)]*\)", "", v)) or "{{" in v:
                continue
            k = kind_of(p)
            if p == "box-shadow" and "100vmax" in v:   # 상단 바를 화면 끝까지 늘리는 그림자 = 배경색
                k = "bg"
            if p.startswith("--"):
                k = var_kind(p, v)
                if k == "navy":
                    decls.append(f"{p}:#26305c")
                    continue
            if not k:
                continue
            nv = conv_value(v, k)
            if nv != v:
                decls.append(f"{p}:{nv}")
        if decls:
            seen.add(sel.strip())
            decls += resets
        elif sel.strip() in seen:
            decls = resets
        if decls:
            ps = prefix(sel)
            if ps:
                r = f"{ps}{{{';'.join(decls)}}}"
                rules.append((media, r))
    return rules


def static_sources():
    """여러 페이지가 같이 쓰는 CSS: static/*.css, static/*.js 안의 CSS 문자열 (search.js 메뉴·검색창 등)."""
    for f in sorted(glob.glob("static/*.css")):
        if f.endswith("dark.css"):
            continue
        with open(f, encoding="utf-8") as fp:
            yield f, fp.read()
    for f in sorted(glob.glob("static/*.js")):
        with open(f, encoding="utf-8") as fp:
            t = fp.read()
        for m in re.finditer(r"`([^`]*\{[^`]*\})`|'((?:[^'\\\n]|\\.)*\{[^'\n]*\})'", t):
            s = m.group(1) or m.group(2) or ""
            if re.search(r"[.#a-z][\w\-.#:>\s\[\]=\"']*\{[^}]*:", s) and COLOR.search(s):
                yield f, re.sub(r"\$\{[^}]*\}", "", s)


def join(rules):
    plain, media = [], {}
    for m, r in rules:
        (media.setdefault(m, []) if m else plain).append(r)
    return "".join(plain) + "".join(m + "{" + "".join(rs) + "}" for m, rs in media.items())


# 계산으로는 안 맞는 곳 직접 보정
EXTRA = """
html.dk{color-scheme:dark}
html.dk body{background:#0e131c}
html.dk img:not([src$=".svg"]){filter:brightness(.92)}
html.dk .kb{color:rgba(0,0,0,.85) !important;background:#FEE500 !important}
html.dk .brand-tx b i{color:#f2f4f8 !important}
html.dk .brand-tx b em{color:#6fb398 !important}
html.dk svg [fill="#2c3563"]{fill:#8e9bd6}
html.dk svg [stroke="#2c3563"]{stroke:#8e9bd6}
html.dk svg.brand-ic [fill="#2c3563"]{fill:#f2f4f8}
html.dk svg.brand-ic [stroke="#2c3563"]{stroke:#f2f4f8}
html.dk svg.brand-ic [fill="#fff"],html.dk svg.brand-ic [fill="#ffffff"]{fill:#0e131c}
html.dk svg [fill="#3d4a85"]{fill:#6c79b8}
html.dk svg [fill="#2a3342"]{fill:#c9d0dc}
html.dk .hero,html.dk .all{background:#1f2850;border:1px solid #2e3866}
html.dk .sgth>b{background:#2e3a50 !important;box-shadow:0 2px 8px rgba(0,0,0,.35) !important}
html.dk .sgs>button.on{background:transparent !important}
html.dk input,html.dk select,html.dk textarea{background:#181f2c;color:#e9edf3;border-color:#323c4e}
html.dk .rkc.lt{color:var(--c)}
html.dk .rkc.cs:not(.lt){background:#2f5fe8}html.dk .rkc.cj:not(.lt){background:#12806d}html.dk .rkc.cr:not(.lt){background:#c9503a}html.dk .rkc.cg:not(.lt){background:#6a4be0}
html.dk #sale .kinds button.on{color:#fff !important}
html.dk .hiw .sels2 .h-k{background-color:#2754d6;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 10 6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%23ffffff' stroke-width='1.6' stroke-linecap='round'/%3E%3C/svg%3E")}html.dk .hiw .sels2 .h-k.j{background-color:#0f8a74}
html.dk .chip.cs{background:#2f5fe8 !important}html.dk .chip.cj{background:#12806d !important}
html.dk svg [stroke="#eef1f5"],html.dk svg [stroke="#eef1f4"],html.dk svg [stroke="#eef0f4"],html.dk svg [stroke="#e3e7ee"],html.dk svg [stroke="#e6eaef"]{stroke:#2a3342}
html.dk svg [stroke="#c9d0da"]{stroke:#3d485c}
html.dk svg line[stroke="#17202c"]{stroke:#e9edf3}
html.dk .rw .rt{background:#566279 !important}html.dk .rw .rf{background:#a3b4f0 !important}
html.dk .rw input::-webkit-slider-thumb{border-color:#93a5e8}html.dk .rw input::-moz-range-thumb{border-color:#93a5e8}
html.dk .fl .fill{background:linear-gradient(90deg,#2a3970,#3f56a8) !important;border-right-color:#b4c2f5 !important}
html.dk #tabs.tabs{background:#141a25 !important;border:1px solid #283141}html.dk #tabs.tabs button{color:#7f8a9c}html.dk #tabs.tabs button.on{background:#3d4f8c !important;color:#fff !important;box-shadow:0 1px 6px rgba(0,0,0,.4) !important}html.dk .spark i{background:#b45a5a !important}html.dk .spark i:last-child{background:#ff6b6b !important}html.dk .hero .spark i{background:rgba(255,255,255,.5) !important}html.dk .hero .spark i:last-child{background:#ffd43b !important}
html.dk input::placeholder,html.dk textarea::placeholder{color:#6f7a8c}
"""


def build():
    """static/dark.css (공용 CSS 의 다크 규칙 + 직접 보정)."""
    seen, rules = set(), []
    for f, css in static_sources():
        for x in convert(css):
            if x not in seen:
                seen.add(x)
                rules.append(x)
    css = "/* 자동 생성 (theme.py) — 직접 고치지 마세요 */\n" + join(rules) + "\n" + EXTRA.strip() + "\n"
    with open(OUT, "w", encoding="utf-8") as fp:
        fp.write(css)
    return len(rules), len(css)


# <head> 바로 뒤에 넣는 것: 화면 모드 정하기 (그리기 전에 실행 → 깜빡임 없음) + 다크 CSS
HEAD = ("<script>(function(){var d=document.documentElement,m,q=window.matchMedia&&matchMedia('(prefers-color-scheme: dark)');"
        "try{m=localStorage.getItem('ndp_theme')}catch(e){}m=m||'system';"
        # PC 화면(넓은 화면 + 마우스 · 앱·홈 화면 앱 아님)은 무조건 라이트 — 안쪽 칸(iframe)도 맨 바깥 창으로 판단 (12.30)
        "var pc=(function(){try{var w=window.top;return!w.Capacitor&&!w.navigator.standalone&&w.matchMedia('(min-width: 1100px) and (hover: hover) and (pointer: fine)').matches&&!w.matchMedia('(display-mode: standalone)').matches}catch(e){return false}})();d.classList.toggle('pclt',pc);"
        "function a(){var k=!pc&&(m==='dark'||(m==='system'&&q&&q.matches));d.classList.toggle('dk',!!k);"
        "var t=document.querySelector('meta[name=theme-color]');if(t){t.dataset.l=t.dataset.l||t.content;t.content=k?'#0e131c':t.dataset.l}"
        "try{window.dispatchEvent(new Event('ndptheme'))}catch(e){}}"
        "a();if(q&&q.addEventListener)q.addEventListener('change',function(){if(m==='system')a()});"
        "document.addEventListener('DOMContentLoaded',a);"
        # 뒤로 가기로 다시 보인 페이지(앱 홈 등)도 설정에서 바꾼 화면 모드를 다시 읽음 (12.24)
        "function r(){try{m=localStorage.getItem('ndp_theme')||'system'}catch(e){}a()}"
        "window.addEventListener('pageshow',r);window.addEventListener('storage',r);"
        "document.addEventListener('visibilitychange',function(){if(!document.hidden)r()});"
        "window.ndpTheme=function(v){if(!v)return m;m=v;try{localStorage.setItem('ndp_theme',v)}catch(e){}a();return m};"
        # 이미지 저장(html2canvas)은 다크 모드여도 항상 밝은 화면으로
        "var h;try{Object.defineProperty(window,'html2canvas',{configurable:true,get:function(){return h},set:function(f){"
        "h=typeof f!=='function'?f:function(el,o){o=Object.assign({},o);var c=o.onclone;o.onclone=function(x,y){x.documentElement.classList.remove('dk');return c&&c(x,y)};return f(el,o)}}})}catch(e){}"
        "})()</script>"
        # PC 화면(넓은 화면+마우스): search.js 가 PC 배치(#pcs)를 만들기 전 모바일 화면이 잠깐 보이지 않게 가림 — 조건은 search.js 와 같게
        # search.js 가 없는 페이지면 바로, 그 밖에도 3초 지나면 무조건 다시 보이게 (안전장치)
        "<script>(function(){var d=document.documentElement,n=navigator;try{if(window.top!==window||n.standalone||/[?&](pc=1|pw=)/.test(location.search)"
        "||/bot|crawl|spider|slurp|yeti|daum|headless|lighthouse/i.test(n.userAgent)||matchMedia('(display-mode: standalone)').matches"
        "||!matchMedia('(min-width: 1100px) and (hover: hover) and (pointer: fine)').matches)return}catch(e){return}"
        "d.classList.add('pcb');var s=document.createElement('style');s.textContent='html.pcb body>*:not(#pcs){visibility:hidden!important}';document.head.appendChild(s);"
        "var off=function(){d.classList.remove('pcb')};setTimeout(off,3000);"
        "document.addEventListener('DOMContentLoaded',function(){if(window.Capacitor||!document.querySelector('script[src*=\\\"search.js\\\"]'))off()})"
        "})()</script>"
        '<link rel="stylesheet" href="/dark.css?v={av}">')
_cache = {}


def page_dark(css):
    """한 페이지 <style> 안 CSS → 그 페이지 전용 다크 규칙 (같은 이름 class 가 페이지마다 색이 달라도 안 섞이게)."""
    r = _cache.get(css)
    if r is None:
        r = _cache[css] = join(convert(css))
    return r


STYLE = re.compile(r"(<style[^>]*>)(.*?)(</style>)", re.S)


def postprocess(html, av=""):
    if "<head>" not in html or "ndp_theme" in html:
        return html
    html = html.replace("<head>", "<head>" + HEAD.replace("{av}", av), 1)
    return STYLE.sub(lambda m: m.group(1) + m.group(2) + page_dark(m.group(2)) + m.group(3), html)


UI_SKIP = {"apt.html", "pre.html"}   # 단지·분양권 페이지(R2) — 빠른 배포 대상 아님 (수만 개)
UI_REC = []   # 화면 빠른 배포용 기록: (템플릿 이름, 출력 md5, 넘긴 값 pickle) — UI_SNAP=1 일 때만 (tools/ui_fast.py)


def _record(name, ctx, html):
    import hashlib
    import pickle
    try:
        blob = pickle.dumps(ctx, protocol=pickle.HIGHEST_PROTOCOL)
    except Exception:
        return
    if len(blob) < 80_000_000:
        UI_REC.append((name, hashlib.md5(html.encode("utf-8")).hexdigest(), blob))


def install(env, av=""):
    """jinja 환경의 모든 템플릿 출력에 다크 모드를 붙인다."""
    base = env.template_class
    snap = os.environ.get("UI_SNAP") == "1"

    class T(base):
        def render(self, *a, **k):
            html = postprocess(super().render(*a, **k), av)
            if snap and self.name not in UI_SKIP:
                _record(self.name, dict(*a, **k), html)
            return html

    env.template_class = T
    return env


if __name__ == "__main__":
    print(build())
