// 단지 검색: 아래에서 올라오는 검색창 + 최근 검색 기록(이 기기에만 저장). 모든 페이지 공용.
// 복제 방지: 다른 주소에 복사본이 올라가면 원래 사이트 같은 페이지로 이동 (미리보기·로컬·번역은 제외)
(function () {
  const h = location.hostname;
  if (!h || /(^|\.)nextdoorprice\.com$|\.pages\.dev$|^localhost$|^127\.0\.0\.1$|^\[?::1\]?$|\.translate\.goog$|googleusercontent\.com$/.test(h)) return;
  try { location.replace('https://nextdoorprice.com' + location.pathname + location.search + location.hash); } catch (e) {}
})();
// ---- PC 화면 (넓은 화면 + 마우스) — 맨 왼쪽 메뉴 줄 · 그 옆 검색창(고정) + 모바일 화면(iframe 430px) · 나머지 지도(map.html?pc=1)
// 왼쪽에서 페이지를 옮기면 주소창도 따라감 · 단지 페이지면 지도가 그 단지로 · 지도의 단지 링크는 왼쪽에서 열림
// '지도' 메뉴: 왼쪽 칸 = 지도에 보이는 단지 목록(지도 안 아래 목록을 왼쪽에 세움) · 칸 접기(‹ ›) · 주요거래는 지도 옆에 크게
(function () {
  const W = window, D = document, path = location.pathname;
  let P = null; try { P = W.parent !== W && W.parent.NDPPC; } catch (e) {}
  if (P || D.documentElement.classList.contains('pclt')) {   // PC 화면은 무조건 라이트 — 예전 화면 모드 스크립트가 든 페이지(단지·분양권 페이지는 전체 배포 때만 새로 그려짐)도 여기서 다크를 끔 (12.30)
    const H = D.documentElement, off = () => { if (H.classList.contains('dk')) H.classList.remove('dk'); };
    off(); try { new MutationObserver(off).observe(H, { attributes: true, attributeFilter: ['class'] }); } catch (e) {}
  }
  if (P || D.documentElement.classList.contains('pclt')) {   // PC: 드롭다운(select)을 윈도우 기본 목록 대신 4칸 버튼 판으로 (앱 지역 선택과 같은 모양 · 시안 B · 12.30)
    const st = D.createElement('style');
    st.textContent = '.ndsp{position:fixed;z-index:2147483600;background:#fff;border-radius:16px;box-shadow:0 10px 30px rgba(20,30,60,.18);padding:12px;display:grid;grid-template-columns:repeat(4,1fr);gap:6px;width:300px;box-sizing:border-box;max-height:70vh;overflow-y:auto;font-family:Pretendard,"Apple SD Gothic Neo","Malgun Gothic",sans-serif}'
      + '.ndsp button{font:inherit;font-size:14px;font-weight:700;border:0;border-radius:10px;background:#f0f2f5;color:#17202c;padding:10px 2px;cursor:pointer;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.ndsp button:hover{background:#e4e8ee}.ndsp button.on{background:#2c3563;color:#fff}.ndsp button:disabled{opacity:.4;cursor:default}'
      + '.ndsp.a{grid-template-columns:1fr;gap:0;padding:6px;border-radius:14px;width:auto}.ndsp.a button{background:none;text-align:left;font-size:15px;padding:9px 12px;border-radius:9px}.ndsp.a button:hover{background:#f1f3f7}.ndsp.a button.on{background:#2c3563;color:#fff}';   // .a: 작은 팝업 안 선택 상자(인기단지 등 지역 ⌄ 팝업) — 목록형 (시안 A)
    D.head.appendChild(st);
    let pop = null;
    const shut = () => { if (pop) { pop.remove(); pop = null; } };
    D.addEventListener('mousedown', e => {
      if (pop && pop.contains(e.target)) return;
      const sel = e.target.closest && e.target.closest('select');
      if (!sel || sel.multiple || sel.disabled || e.button !== 0) { shut(); return; }
      e.preventDefault(); if (pop && pop._s === sel) { shut(); return; } shut();
      pop = D.createElement('div'); pop.className = sel.closest('.fxo') ? 'ndsp a' : 'ndsp'; pop._s = sel;
      if (pop.classList.contains('a')) pop.style.minWidth = Math.max(140, sel.getBoundingClientRect().width) + 'px';
      [...sel.options].forEach(o => { if (o.hidden) return; const b = D.createElement('button'); b.type = 'button'; b.textContent = o.textContent; b.title = o.textContent; b.disabled = o.disabled; if (o.selected) b.className = 'on';
        b.onclick = () => { sel.value = o.value; shut(); sel.dispatchEvent(new Event('input', { bubbles: true })); sel.dispatchEvent(new Event('change', { bubbles: true })); }; pop.appendChild(b); });
      D.body.appendChild(pop);
      const r = sel.getBoundingClientRect(), w = pop.offsetWidth, h = pop.offsetHeight;
      pop.style.left = Math.max(8, Math.min(r.left, innerWidth - w - 8)) + 'px';
      pop.style.top = (r.bottom + 6 + h > innerHeight - 8 && r.top - 6 - h > 8 ? r.top - 6 - h : r.bottom + 6) + 'px';
    }, true);
    D.addEventListener('keydown', e => { if (e.key === 'Escape') shut(); });
    addEventListener('resize', shut); D.addEventListener('scroll', e => { if (pop && !pop.contains(e.target)) shut(); }, true);
  }
  { const st = D.createElement('style'); st.textContent = 'html{-webkit-user-select:none;user-select:none;-webkit-touch-callout:none}input,textarea,select,[contenteditable],[contenteditable] *{-webkit-user-select:text;user-select:text;-webkit-touch-callout:default}'; D.head.appendChild(st);
    D.addEventListener('copy', e => { const t = e.target; if (!(t && t.closest && t.closest('input,textarea,[contenteditable]'))) e.preventDefault(); }); }   // 앱·웹 모두: 글자 드래그(선택)·복사 막기 · 길게 눌러 나오는 메뉴도 끔 · 입력칸은 그대로
  if (P) {   // 이 페이지가 PC 화면 안쪽
    {   // PC: 컴퓨터는 이미지 '공유'가 안 됨 → 공유 대신 저장 (이미지는 내려받기, 링크는 복사) · 저장 버튼이 따로 있으면 공유 버튼은 숨김
      const N = W.navigator, toast = m => { const t = D.createElement('div'); t.textContent = m; t.style.cssText = 'position:fixed;left:50%;bottom:28px;transform:translateX(-50%);z-index:2147483600;background:rgba(23,32,44,.92);color:#fff;font:700 13.5px/1 Pretendard,sans-serif;padding:11px 16px;border-radius:999px;pointer-events:none'; D.body.appendChild(t); setTimeout(() => t.remove(), 1800); };
      const dl = f => { const u = URL.createObjectURL(f), a = D.createElement('a'); a.href = u; a.download = f.en || f.name || 'nextdoorprice.png'; D.body.appendChild(a); a.click(); a.remove(); setTimeout(() => URL.revokeObjectURL(u), 5000); };
      try {
        Object.defineProperty(N, 'canShare', { configurable: true, value: d => !!(d && d.files && d.files.length) });
        Object.defineProperty(N, 'share', { configurable: true, value: async d => {
          if (d && d.files && d.files.length) { d.files.forEach(dl); toast('이미지를 저장했어요'); return; }
          try { await N.clipboard.writeText((d && d.url) || location.href); toast('링크를 복사했어요'); } catch (e) {}
        } });
      } catch (e) {}
      const fix = root => (root.querySelectorAll ? root.querySelectorAll('button') : []).forEach(b => {
        const al = (b.getAttribute('aria-label') || '') + (b.title || '');   // 아이콘만 있는 작은 공유 버튼(카드 실거래·리스트 등)도
        if (b.dataset.pcs) return; if (!/공유/.test(b.textContent + al) || /저장/.test(b.textContent)) return;
        b.dataset.pcs = '1';
        const sib = b.parentElement && [...b.parentElement.children].find(x => x !== b && x.tagName === 'BUTTON' && /저장/.test(x.textContent));
        if (sib) { b.style.display = 'none'; return; }   // 공유하기 · 저장하기 → 저장하기만
        const w = D.createTreeWalker(b, NodeFilter.SHOW_TEXT); for (let n; (n = w.nextNode());) n.nodeValue = n.nodeValue.replace(/공유/g, '저장');
        if (b.getAttribute('aria-label')) b.setAttribute('aria-label', b.getAttribute('aria-label').replace(/공유/g, '저장'));
        if (b.title) b.title = b.title.replace(/공유/g, '저장'); else if (!b.textContent.trim()) b.title = '이미지 저장';   // 기호·모양은 그대로 · 마우스를 올리면 '이미지 저장'
      });
      const go = () => { fix(D); new MutationObserver(ms => ms.forEach(m => m.addedNodes.forEach(n => n.nodeType === 1 && (n.tagName === 'BUTTON' ? fix(n.parentElement || D) : fix(n))))).observe(D.body, { childList: true, subtree: true }); };
      if (D.readyState === 'loading') D.addEventListener('DOMContentLoaded', go); else go();
    }
    D.addEventListener('keydown', e => { if (e.key === '/' && !/^(INPUT|TEXTAREA|SELECT)$/.test((e.target || {}).tagName || '') && !e.target.isContentEditable) { e.preventDefault(); P.search(); } });   // '/' = 검색
    if (/[?&]pw=/.test(location.search)) {   // 주요거래 크게: 링크는 왼쪽에서
      D.documentElement.classList.add('pw');
      const b = D.createElement('base'); b.target = 'ndpl'; D.head.appendChild(b);
      D.addEventListener('click', e => { const a = e.target.closest && e.target.closest('a[href]:not([download])'); if (a && !a.target && P.fromW && a.origin === location.origin && !/^#/.test(a.getAttribute('href'))) P.fromW(); }, true);   // 여기서 연 단지 화면의 '뒤로' → 이 칸 다시 열기
      if (!/\/major(\.html)?$/.test(location.pathname)) {   // 주간변동률 등: 제목 줄 빼고 칸 너비에 맞춰 크게 · 닫기 버튼
        const st = D.createElement('style'); st.textContent = 'html.pw .topbar{display:none!important}html.pw body{padding-top:56px!important}.ndp-pwx{position:fixed;top:16px;right:24px;z-index:50;height:34px;padding:0 14px;border-radius:10px;background:#2b3a67;color:#fff;border:0;font:inherit;font-size:13px;font-weight:800;cursor:pointer;box-shadow:0 2px 8px rgba(20,30,60,.18)}'
          + '.ndp-pwr{display:flex;align-items:center;justify-content:flex-end;gap:8px;margin-bottom:8px}.ndp-pwr>.tabs,.ndp-pwr>.fxu{flex:1;min-width:0;margin-bottom:0!important}.ndp-pwr{gap:14px}.ndp-pwr .ndp-pwx{position:static;flex:none;box-shadow:none}html.pw.pwr body{padding-top:8px!important}'; D.head.appendChild(st);
        const go = () => { const x = D.createElement('button'); x.type = 'button'; x.className = 'ndp-pwx'; x.textContent = '닫기 ✕'; x.onclick = () => P.close();
          const tb = /\/weekly(\.html)?$/.test(location.pathname) && D.getElementById('tabs');   // 주간변동률: 닫기는 탭 줄 위 오른쪽
          if (tb) { const r = D.createElement('div'); r.className = 'ndp-pwr'; tb.parentNode.insertBefore(r, tb); r.append(x);   // 12.31: 닫기는 맨 위 오른쪽 한 줄 · 탭 줄은 그 아래 (탭이 늘어 겹쳐서)
            D.documentElement.classList.add('pwr'); } else D.body.appendChild(x); };
        if (D.readyState === 'loading') D.addEventListener('DOMContentLoaded', go); else go();
      }
    } else if (/[?&]pc=1/.test(location.search)) {   // 지도
      D.documentElement.classList.add('pcm');
      const b = D.createElement('base'); b.target = 'ndpl'; D.head.appendChild(b);
      const st = D.createElement('style');
      st.textContent = 'html.pcm .wrap{display:none}html.pcm #mw{top:0!important;bottom:0!important;left:0;transition:none}html.pcm #bL{display:none}html.pcm .rb{top:auto;bottom:24px;right:16px}'
        + 'html.pcm:not(.pll) .sh:not(.one){display:none}'
        + 'html.pcm .sh.one{display:none!important}'   // 단지를 누르면 작은 카드 없이 바로 왼쪽 단지 정보 (map.html choose · 12.30)   // 지도만 볼 때: 아래 목록 없이 · 단지를 누르면 카드만 왼쪽 아래에
        + ':is(html.pcm:not(.pll),html.pcm.pll.pcc) .sh.one{zoom:1.012;padding-top:0;left:calc(14px / 1.012);right:auto;top:calc(93px * .9 / 1.012);bottom:auto;width:calc(402px / 1.012);max-width:none;margin:0;border-radius:calc(18px * .9 / 1.012);box-shadow:0 6px 24px rgba(20,30,60,.22)}html.pcm:not(.pll):not(.pov) .sh.one{top:calc(18px * .9 / 1.012)}html.pcm .sh.one .nv .mt{margin:4px 0 13px}html.pcm .sh.one .nv .ty{margin-bottom:13px}html.pcm .sh.one .nv .pr span{margin-bottom:3px}html.pcm .sh.one .nv .pr>div:not(.r){flex:none}html.pcm .sh.one .nv .pr .r{flex:0 1 auto;min-width:0}html.pcm .sh.one .nv .pr .r svg{width:100%;height:auto}html.pcm .sh.one .nv .tx{margin-top:11px;font-size:calc(12.5px * 1.1 / 1.15)}html.pcm .sh.one .nv .tx .it{white-space:nowrap}:is(html.pcm:not(.pll),html.pcm.pll.pcc) .sh.one .hd{display:none}html.pcm .sh.one .bt,html.pcm .sh.one .pls{display:none}html.pcm .sh.one .nv{background:transparent!important;padding:2px 2px 0}html.pcm .sh.one .nv .h{justify-content:flex-start;gap:6px}html.pcm .sh.one .nv .h>div{flex:1}html.pcm .sh.one .favb{order:-1;margin:-3px -2px 0 -6px;transform-origin:top left}html.pcm .sh.one .pdt{display:grid;place-items:center;flex:none;height:30px;padding:0 11px;border-radius:9px;background:var(--teal);color:#fff;font-size:13.5px;font-weight:800;text-decoration:none;margin-top:-2px}:is(html.pcm:not(.pll),html.pcm.pll.pcc) .sh.one .bd{padding-top:14px}'
        + 'html.pll .sh{display:flex!important;left:0;right:auto;top:0;bottom:0;width:430px;max-width:none;height:auto!important;margin:0;border-radius:0;padding-top:68px;box-shadow:2px 0 14px rgba(20,30,60,.12);transition:none}'
        + 'html.pll .sh .gr,html.pll .smr{display:none}html.pll .sh .hd{cursor:default}html.pll #mw{left:430px}'
        + 'html.pll.pcc .sh:not(.one){display:none!important}html.pll.pcc #mw{left:0}'
        + 'html.pll:not(.pcc) .sh.one{bottom:auto;border-radius:0 0 18px 0;box-shadow:2px 4px 18px rgba(20,30,60,.18)}html.pll:not(.pcc):has(.sh.one) #mw{left:0}html.pll:not(.pcc):has(.sh.one) .fl{left:calc(50% + 215px)}';   // 목록 칸에서 단지를 고르면: 카드 높이만 칸으로 · 아래는 지도
      { let one = null; const ob = () => { const sh = D.getElementById('sh'); if (!sh) return; new MutationObserver(() => { const o = sh.classList.contains('one'); if (o === one) return; const was = one; one = o; if (was !== null && D.documentElement.classList.contains('pll') && !D.documentElement.classList.contains('pcc')) { try { window.ndpWide && window.ndpWide(o); } catch (e) {} } }).observe(sh, { attributes: true, attributeFilter: ['class'] }); one = sh.classList.contains('one'); }; if (D.readyState === 'loading') D.addEventListener('DOMContentLoaded', ob); else ob(); }
      D.head.appendChild(st);
    } else {   // 왼쪽 화면: 지도 링크 → 지도 · 주요거래 → 지도 옆에 크게
      D.documentElement.classList.add('pcl');
      { const st = D.createElement('style'); st.textContent = 'html.pcl button[aria-label="단지 검색"],html.pcl a.sbtn[aria-label="관심단지"],html.pcl [aria-label="메뉴"]{display:none!important}html.pcl:not(.sdet) .topbar:has(>h1.ptl):not(:has(.aq)){display:none!important}html.pcl .tabw,html.pcl .tabs4{top:0!important}'; D.head.appendChild(st); }   // 검색은 맨 위 고정 검색창 하나로 · 제목 줄(홈·제목·★·☰)도 왼쪽 메뉴와 겹쳐서 뺌 (지역 경로가 있는 줄은 남김)
      if (/^\/(index(_t)?(\.html)?)?$/.test(path)) { const st = D.createElement('style'); st.textContent = 'html.pcl .top,html.pcl .tiles,html.pcl .menu,html.pcl .srow{display:none!important}html.pcl .ssheet:not(.top) .srow{display:flex!important}html.pcl body{padding-top:6px}html.pcl .hero .v{font-size:37px}'; D.head.appendChild(st); }   // 홈: 메뉴 줄·검색창과 겹치는 칸은 빼고
      D.addEventListener('click', e => {
        const a = e.target.closest && e.target.closest('a[href]'); if (!a || a.target === '_blank') return;
        let u; try { u = new URL(a.href, location.href); } catch (_) { return; }
        if (u.origin === location.origin && /\/map\.html$/.test(u.pathname)) { e.preventDefault(); P.map(u.href); }
        else if (u.origin === location.origin && /\/major\.html$/.test(u.pathname)) { e.preventDefault(); P.major(u.searchParams.get('s') || ''); }
        else if (u.origin === location.origin && /\/weekly\.html$/.test(u.pathname)) { e.preventDefault(); P.wide(u.href); }
      }, true);
    }
    return;
  }
  if (W.top !== W || W.Capacitor || navigator.standalone || /[?&](pc=1|pw=)/.test(location.search)) return;
  if (/bot|crawl|spider|slurp|yeti|daum|headless|lighthouse/i.test(navigator.userAgent)) return;
  try { if (matchMedia('(display-mode: standalone)').matches || !matchMedia('(min-width: 1100px) and (hover: hover) and (pointer: fine)').matches) return; } catch (e) { return; }
  const ROOT = (D.currentScript ? D.currentScript.src.replace(/search\.js(\?.*)?$/, '') : '/');
  const isMap = /\/map(\.html)?$/.test(path), isMajor = /\/major(\.html)?$/.test(path);   // 실제 사이트는 .html 없는 주소로 넘어감 (/major)
  const MAJS = isMajor ? (new URLSearchParams(location.search).get('s') || '') : null, MAPQ = isMap ? location.search : '';
  const RAIL = [["실거래", "__list", "<svg viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#2c3563\" stroke-width=\"2.1\" stroke-linejoin=\"round\" stroke-linecap=\"round\"><path d=\"M3 20.5h18\"/><path d=\"M5 20.5V5h7v15.5M12 20.5V10h7v10.5\"/><path d=\"M8 8.5h1M8 12h1M8 15.5h1M15 13.5h1M15 17h1\"/></svg>"], ["카드실거래", "__card", "<svg viewBox=\"0 0 32 32\"><rect x=\"8\" y=\"4\" width=\"20\" height=\"14\" rx=\"3\" fill=\"#dbe5ff\"/><rect x=\"4\" y=\"11\" width=\"20\" height=\"15\" rx=\"3\" fill=\"#2754d6\"/><path d=\"M8 17h7M8 21h11\" stroke=\"#fff\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/></svg>"], ["관심단지", "fav.html", "<svg viewBox=\"0 0 24 24\"><path fill=\"#f5b301\" stroke=\"#f5b301\" stroke-width=\"1.9\" stroke-linejoin=\"round\" d=\"M12 3.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.2-4.1 5.8-.8z\"/></svg>"], ["청약", "sub.html", "<svg viewBox=\"0 0 24 24\" fill=\"none\" stroke=\"#5a3f86\" stroke-width=\"2.1\" stroke-linejoin=\"round\" stroke-linecap=\"round\"><rect x=\"3.5\" y=\"5\" width=\"17\" height=\"15\" rx=\"2.5\"/><path d=\"M3.5 10h17M8 3v4M16 3v4M8 14h3\"/></svg>"], "-", ["주요거래", "major.html", "<svg viewBox=\"0 0 32 32\"><rect x=\"6\" y=\"4.5\" width=\"20\" height=\"23\" rx=\"3.5\" fill=\"#dbe5ff\"/><rect x=\"6\" y=\"4.5\" width=\"20\" height=\"23\" rx=\"3.5\" fill=\"none\" stroke=\"#2754d6\" stroke-width=\"2.4\"/><path d=\"M11 11.5h10M11 16h10M11 20.5h6\" stroke=\"#2754d6\" stroke-width=\"2.4\" stroke-linecap=\"round\"/></svg>"], ["최고가", "hi.html", "<svg viewBox=\"0 0 32 32\"><rect x=\"5\" y=\"19\" width=\"5\" height=\"9\" rx=\"1.2\" fill=\"#fbd3c9\"/><rect x=\"13.5\" y=\"15\" width=\"5\" height=\"13\" rx=\"1.2\" fill=\"#f19a85\"/><rect x=\"22\" y=\"11\" width=\"5\" height=\"17\" rx=\"1.2\" fill=\"#e0472c\"/><path d=\"M19.5 8.5l1.5-5 2.5 3 1-3.5 1 3.5 2.5-3 1.5 5z\" fill=\"#f5b316\"/></svg>"], ["인기단지", "pop.html", "<svg viewBox=\"7 4 18 25\"><path d=\"M8 11.5l2-6 4 3.5 2-4.5 2 4.5 4-3.5 2 6z\" fill=\"#f5b316\"/><rect x=\"8\" y=\"13\" width=\"16\" height=\"15\" rx=\"2\" fill=\"#2754d6\"/><path d=\"M12 17.5h2M18 17.5h2M12 22h2M18 22h2\" stroke=\"#fff\" stroke-width=\"1.9\" stroke-linecap=\"round\"/></svg>"], ["단지비교", "cmp.html", "<svg viewBox=\"0 0 32 32\"><path d=\"M2 17l5-4.5 5 4.5v9H2z\" fill=\"#2c3563\" stroke=\"#2c3563\" stroke-width=\"1.6\" stroke-linejoin=\"round\"/><rect x=\"4.6\" y=\"18.5\" width=\"3\" height=\"3\" rx=\".7\" fill=\"#fff\"/><path d=\"M12 17l5-4.5 5 4.5v9H12z\" fill=\"#5f9a86\" stroke=\"#5f9a86\" stroke-width=\"1.6\" stroke-linejoin=\"round\"/><rect x=\"15.4\" y=\"19.5\" width=\"3.4\" height=\"3.4\" rx=\".7\" fill=\"#d7a77a\"/><circle cx=\"21.5\" cy=\"9.5\" r=\"6.3\" fill=\"#fff\" fill-opacity=\".9\" stroke=\"#2c3563\" stroke-width=\"2.4\"/><path d=\"M26.2 14.2L30 18\" stroke=\"#2c3563\" stroke-width=\"2.8\" stroke-linecap=\"round\"/><path d=\"M18.5 9.5h6\" stroke=\"#e0472c\" stroke-width=\"2\" stroke-linecap=\"round\"/></svg>"], ["주간변동률", "weekly.html", "<svg viewBox=\"0 0 32 32\"><rect x=\"4\" y=\"5\" width=\"11\" height=\"10\" rx=\"2.5\" fill=\"#f6c7bc\"/><rect x=\"17\" y=\"5\" width=\"11\" height=\"10\" rx=\"2.5\" fill=\"#e0472c\"/><rect x=\"4\" y=\"17\" width=\"11\" height=\"10\" rx=\"2.5\" fill=\"#2754d6\"/><rect x=\"17\" y=\"17\" width=\"11\" height=\"10\" rx=\"2.5\" fill=\"#c9d6f7\"/></svg>"], ["AI단지추천", "budget.html", "<svg viewBox=\"0 0 32 32\"><path d=\"M4.5 15.5L16 6l11.5 9.5V28h-23z\" fill=\"#2f55d4\"/><path d=\"M2.8 16L16 5.2 29.2 16\" fill=\"none\" stroke=\"#2f55d4\" stroke-width=\"2.6\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/><text x=\"15.6\" y=\"22.8\" text-anchor=\"middle\" font-family=\"Pretendard,sans-serif\" font-weight=\"900\" font-size=\"10\" fill=\"#fff\" >AI</text><path d=\"M26.5 1.8l1.2 2.9 2.9 1.2-2.9 1.2-1.2 2.9-1.2-2.9-2.9-1.2 2.9-1.2z\" fill=\"#f5b316\"/></svg>"], ["학군", "school.html", "<svg viewBox=\"2 4 28 24\"><path d=\"M16 7L3 13l13 6 13-6z\" fill=\"#2c3563\"/><path d=\"M8.5 16v5.5c0 1.8 3.4 3.5 7.5 3.5s7.5-1.7 7.5-3.5V16L16 19.5z\" fill=\"#3d4a85\"/><path d=\"M27 13.5v7\" stroke=\"#f5b316\" stroke-width=\"1.8\" stroke-linecap=\"round\"/><circle cx=\"27\" cy=\"21.5\" r=\"1.8\" fill=\"#f5b316\"/></svg>"], ["입주물량", "supply.html", "<svg viewBox=\"0 0 32 32\"><rect x=\"6\" y=\"4\" width=\"20\" height=\"24\" rx=\"2.5\" fill=\"#2754d6\"/><rect x=\"9.5\" y=\"8\" width=\"3\" height=\"3\" rx=\".6\" fill=\"#f5b316\"/><rect x=\"14.5\" y=\"8\" width=\"3\" height=\"3\" rx=\".6\" fill=\"#fff\"/><rect x=\"19.5\" y=\"8\" width=\"3\" height=\"3\" rx=\".6\" fill=\"#f5b316\"/><rect x=\"9.5\" y=\"13\" width=\"3\" height=\"3\" rx=\".6\" fill=\"#fff\"/><rect x=\"14.5\" y=\"13\" width=\"3\" height=\"3\" rx=\".6\" fill=\"#f5b316\"/><rect x=\"19.5\" y=\"13\" width=\"3\" height=\"3\" rx=\".6\" fill=\"#f5b316\"/><rect x=\"9.5\" y=\"18\" width=\"3\" height=\"3\" rx=\".6\" fill=\"#f5b316\"/><rect x=\"14.5\" y=\"18\" width=\"3\" height=\"3\" rx=\".6\" fill=\"#fff\"/><rect x=\"19.5\" y=\"18\" width=\"3\" height=\"3\" rx=\".6\" fill=\"#fff\"/><rect x=\"13.5\" y=\"22.5\" width=\"5\" height=\"5.5\" rx=\"1\" fill=\"#fff\"/></svg>"], ["거래활발도", "act.html", "<svg viewBox=\"0 0 32 32\"><path d=\"M4 22a12 12 0 0 1 24 0\" fill=\"none\" stroke=\"#e7ebf1\" stroke-width=\"5\" stroke-linecap=\"round\"/><path d=\"M4 22a12 12 0 0 1 6-10.4\" fill=\"none\" stroke=\"#2754d6\" stroke-width=\"5\" stroke-linecap=\"round\"/><path d=\"M10 11.6A12 12 0 0 1 22 11.6\" fill=\"none\" stroke=\"#f5b316\" stroke-width=\"5\"/><path d=\"M22 11.6A12 12 0 0 1 28 22\" fill=\"none\" stroke=\"#e0472c\" stroke-width=\"5\" stroke-linecap=\"round\"/><path d=\"M16 22l6.5-7\" stroke=\"#2c3563\" stroke-width=\"2.6\" stroke-linecap=\"round\"/><circle cx=\"16\" cy=\"22\" r=\"2.8\" fill=\"#2c3563\"/></svg>"], ["금리", "rate.html", "<svg viewBox=\"0 0 32 32\"><path d=\"M3 12L16 5l13 7z\" fill=\"#2754d6\"/><rect x=\"6\" y=\"14\" width=\"3\" height=\"10\" rx=\".8\" fill=\"#7c9bec\"/><rect x=\"11.5\" y=\"14\" width=\"3\" height=\"10\" rx=\".8\" fill=\"#7c9bec\"/><rect x=\"17.5\" y=\"14\" width=\"3\" height=\"10\" rx=\".8\" fill=\"#7c9bec\"/><rect x=\"23\" y=\"14\" width=\"3\" height=\"10\" rx=\".8\" fill=\"#7c9bec\"/><rect x=\"3\" y=\"25\" width=\"26\" height=\"3\" rx=\"1\" fill=\"#2c3563\"/><circle cx=\"16\" cy=\"9.5\" r=\"1.6\" fill=\"#f5b316\"/></svg>"]];   // 더보기 없앰 — 메뉴를 모두 바깥에 · 지도 버튼은 넣지 않음 (PC 는 오른쪽이 늘 지도 · 12.29)
  let mf = null, wf = null, mode = isMap ? 'list' : 'page', cl = false;
  let mj = false, mjc = false, mjh = '', wc = false;   // wc: 주요거래 칸을 손잡이로 접었는지   // 주요거래 칸이 열려 있는지 · 열기 전 접기 상태
  const isHome = /^\/(index(_t)?(\.html)?)?$/.test(path);   // 처음 접속(홈): 항상 왼쪽 실거래 화면 펼친 채로 시작
  try { cl = !isHome && localStorage.getItem('ndp_pc_cl') === '1'; } catch (e) {}
  const box = D.createElement('div'); box.id = 'pcs';
  box.innerHTML = '<nav class="rl">' + '<a class="lg" data-h="index.html" title="옆집얼마 홈"><svg viewBox="0 0 60 44"><path d="M3 19 L17 5 L31 19 V41 H3 Z" fill="#2b3a67"/><rect x="9" y="22" width="7" height="7" rx="1.5" fill="#fff"/><path d="M25 26 L40 12 L55 26 V41 H25 Z" fill="#5c9e86"/><rect x="37" y="30" width="6" height="6" rx="1.2" fill="#e9b07a"/></svg></a>'
    + RAIL.map(r => r === '-' ? '<i class="ln"></i>' : `<a data-h="${r[1]}"><span class="ic">${r[2]}</span>${r[0]}</a>`).join('')
    + '<span class="sp"></span><a class="me" data-h="settings.html" title="설정·로그인"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2"><circle cx="12" cy="8" r="4"/><path d="M4 21c1.5-4 4.5-6 8-6s6.5 2 8 6"/></svg></a></nav>'
    + '<div class="lc"><div class="sb"><button type="button" class="in"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg>단지명 초성으로 검색<kbd>/</kbd></button></div><iframe class="l" name="ndpl" title="옆집얼마"></iframe></div>'
    + '<button type="button" class="tg" aria-label="왼쪽 칸 접기"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="M15 5l-7 7 7 7"/></svg></button>';
  const lc = box.querySelector('.lc'), lf = box.querySelector('.l'), sb = box.querySelector('.sb'), tg = box.querySelector('.tg');
  const mw = () => { try { return mf && mf.contentWindow; } catch (e) { return null; } };
  const lw = () => { try { return lf.contentWindow; } catch (e) { return null; } };
  const lay = () => {   // 모드·접기 상태 → 화면 배치
    const list = mode === 'list';
    box.classList.toggle('cl', cl); box.classList.toggle('list', list);
    const shut = mj ? wc : cl;   // 주요거래·주간변동률 칸이 열려 있으면 손잡이는 그 칸 오른쪽 끝에
    tg.style.left = mj ? (76 + (wc || !wf ? 0 : parseFloat(wf.style.width) || wW())) + 'px' : '';
    tg.innerHTML = `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" stroke-linejoin="round"><path d="${shut ? 'M9 5l7 7-7 7' : 'M15 5l-7 7 7 7'}"/></svg>`;
    tg.setAttribute('aria-label', mj ? (wc ? '칸 펼치기' : '칸 접기') : cl ? '왼쪽 칸 펼치기' : '왼쪽 칸 접기');
    try { const h = mf.contentDocument.documentElement; h.classList.toggle('pll', list); h.classList.toggle('pcc', cl); h.classList.toggle('pov', cl && !mj); } catch (e) {}
    setTimeout(() => { const w = mw(); try { w && w.ndpResize && w.ndpResize(); } catch (e) {} }, 30);
    rail();
  };
  const rail = () => {   // 지금 보는 메뉴 표시
    let p = ''; try { p = lf.contentWindow.location.pathname; } catch (e) {}
    let f = p.split('/').pop() || 'index'; if (!/\.html$/.test(f)) f += '.html';   // 실제 사이트 주소엔 .html 이 없음
    box.querySelectorAll('.rl a[data-h]').forEach(a => a.classList.toggle('on', !a.classList.contains('lg') && !a.classList.contains('me') && (mj ? a.dataset.h === mjh : mode === 'list' ? a.dataset.h === '#map' : a.dataset.h === f || (a.dataset.h === '__list' && f === 'index.html' && /\/[a-z-]+\/index(\.html)?$|\/[a-z-]+\/?$/.test(p)))));   // 실거래: 지역 실거래 화면
  };
  const mapAt = href => {   // href: map.html?c=..&y=..&x=.. (없으면 지도 그대로)
    let q = null; try { const u = new URL(href, location.href).searchParams; if (u.get('c') && u.get('y') && u.get('x')) q = [u.get('c'), +u.get('y'), +u.get('x')]; } catch (e) {}
    if (!mf) {
      mf = D.createElement('iframe'); mf.className = 'm'; mf.title = '지도';
      mf.src = ROOT + 'map.html?pc=1' + (q ? '&c=' + encodeURIComponent(q[0]) + '&y=' + q[1] + '&x=' + q[2] : MAPQ.replace(/^\?/, '&'));
      mf.addEventListener('load', lay);
      box.appendChild(mf); return;
    }
    if (q) { try { if (mf.contentWindow.ndpFocus && mf.contentWindow.ndpFocus(q[0], q[1], q[2])) return; } catch (e) {} const to = ROOT + 'map.html?pc=1&c=' + encodeURIComponent(q[0]) + '&y=' + q[1] + '&x=' + q[2]; try { mf.contentWindow.location.replace(to); } catch (e) { mf.src = to; } }   // replace: 뒤로가기 기록에 지도 이동이 쌓이지 않게
  };
  const major = sd => wide(ROOT + 'major.html?pw=1' + (sd ? '&s=' + encodeURIComponent(sd) : ''));
  const wide = href => {   // 주요거래·주간변동률: 왼쪽 칸은 접고 그 화면만 (화면 절반쯤), 남는 자리는 지도
    let u = href; try { const x = new URL(href, location.href); x.searchParams.set('pw', '1'); u = x.href; mjh = x.pathname.split('/').pop(); } catch (e) {}
    if (!mj) { mjc = cl; mj = true; } if (mode === 'list') mode = 'page'; cl = true; box.classList.add('mj'); lay();
    if (!wf) { wf = D.createElement('iframe'); wf.className = 'w'; wf.title = '주요거래'; wf.src = u; box.insertBefore(wf, mf || null); }
    else { try { wf.contentWindow.location.replace(u); } catch (e) { wf.src = u; } }
    wf.style.width = wW() + 'px'; wf.hidden = false; wc = false; if (!mf) mapAt('');
    wf.classList.remove('in'); void wf.offsetWidth; wf.classList.add('in'); lay();
  };
  const unpick = () => { const w = mw(); try { w && w.ndpUnpick && w.ndpUnpick(); } catch (e) {} };   // 지도에 떠 있는 단지 카드 닫기
  const wW = () => Math.max(420, Math.min(1200, Math.round((W.innerWidth - 76) * 0.4)));   // 주요거래 칸: 메뉴 빼고 화면 40% (12.31 · 전엔 1/3) (표는 칸에 맞춰 작게 · 아래로 스크롤 · 12.30)
  W.addEventListener('resize', () => { if (wf && !wf.hidden) { wf.style.width = wW() + 'px'; lay(); setTimeout(() => { const w = mw(); try { w && w.ndpResize && w.ndpResize(); } catch (e) {} }, 30); } });
  const closeW = () => { if (wf) wf.hidden = true; wc = false; if (mj) { mj = false; cl = mjc; box.classList.remove('mj'); lay(); } setTimeout(() => { const w = mw(); try { w && w.ndpResize && w.ndpResize(); } catch (e) {} }, 30); };
  let ret = null;   // 주요거래·주간변동률 칸에서 단지를 열었을 때: {prev: 그 전 왼쪽 화면, cur: 연 단지 화면} — 단지 화면에서 뒤로 가면 그 칸 다시 열기
  const reopenW = () => { if (!wf) return; if (!mj) { mjc = cl; mj = true; } if (mode === 'list') mode = 'page'; cl = true; box.classList.add('mj'); wf.style.width = wW() + 'px'; wf.hidden = false; wc = false; lay(); setTimeout(() => { const w = mw(); try { w && w.ndpResize && w.ndpResize(); } catch (e) {} }, 30); };   // 닫아 둔 칸을 그대로 (스크롤·지역 선택 유지)
  const page = href => { closeW(); mode = 'page'; cl = false; save(); unpick(); lf.src = href; lay(); };   // 다른 메뉴 → 주요거래 칸·지도 단지 카드 닫기
  const save = () => { try { localStorage.setItem('ndp_pc_cl', cl ? '1' : '0'); } catch (e) {} };
  const search = () => {   // 검색창: 지도 목록이면 지도 안에서(그 단지로 이동), 아니면 왼쪽 화면에서
    if (mj) closeW();
    const inMap = mode === 'list' || (cl && !!mf);   // 왼쪽 칸이 접혀 있으면 펼치지 않고 지도 위에서 검색 (커서만 · 12.30)
    const w = inMap ? mw() : lw();
    try { w && w.focus && w.focus(); } catch (e) {}   // 칸(iframe)에 먼저 초점을 줘야 바로 글자가 쳐짐
    try { w && w.openSearch && w.openSearch(); } catch (e) {}
  };
  W.NDPPC = { sopen: (w, on) => { if (w === lw() || w === mw()) box.classList.toggle('so', !!on); }, map: href => { mapAt(href); }, left: href => { lf.src = href; }, major, wide, close: closeW, search,
    fromW: () => { let h = ''; try { h = lf.contentWindow.location.href; } catch (_) {} ret = { prev: h, cur: null }; },
    list: () => { closeW(); mode = 'list'; cl = false; save(); unpick(); lay(); },   // 카드의 '목록 보기': 왼쪽 칸에 지도 목록
    picked: () => { closeW(); if (mode !== 'list' && !cl) { cl = true; save(); lay(); } },   // 지도에서 단지를 누름: 주요거래 칸 닫고 왼쪽 화면도 접기 (지도 목록 칸이면 그 칸에 카드)
    size: px => { if (wf) { wf.style.width = Math.round(px) + 'px'; lay(); setTimeout(() => { const w = mw(); try { w && w.ndpResize && w.ndpResize(); } catch (e) {} }, 30); } } };
  box.querySelector('.rl').addEventListener('click', e => {
    const a = e.target.closest('a[data-h]'); if (!a) return; e.preventDefault();
    const h = a.dataset.h;
    if (h === '#map') { closeW(); mode = 'list'; cl = true; save(); unpick(); if (!mf) mapAt(''); lay(); return; }   // 지도: 다른 칸·단지 카드 모두 닫고 지도만 (목록은 › 로 펼침)
    if (h === '#more') { closeW(); if (mode === 'list' || cl) { mode = 'page'; cl = false; save(); lay(); } try { lw().openMenu(); } catch (_) {} return; }
    if (h === '__list') {   // 실거래: 관심지역 리스트형 · 없으면 서울 리스트형 + '서울 실거래로 이동해요' 안내 (홈 상단 박스와 같은 문구 · 12.30) — 홈은 맨 위 로고
      let d = ''; try { d = localStorage.getItem('ndp_region_fav_dir') || ''; } catch (_) {}
      if (/^[a-z-]+$/.test(d)) { page(ROOT + d + '/index.html'); return; }
      page(ROOT + 'seoul/index.html');
      box.querySelectorAll('.pah,.pah-dim').forEach(x => x.remove());
      const dm = D.createElement('div'), sh = D.createElement('div'); dm.className = 'pah-dim'; sh.className = 'pah';
      sh.innerHTML = '<div class="grab"></div><h3>서울 실거래로 이동해요</h3><p>관심지역을 정하기 전에는 <b>서울</b> 지역이 보여요.<br>카카오 로그인 후 지역 카드 위쪽 <b style="color:#f5b301">★</b>을 누르면 관심지역으로 정할 수 있어요.</p><div class="r2"><button type="button" class="a">관심지역 정하기</button><button type="button" class="p">서울 보기</button></div>';
      const shut = () => { dm.remove(); sh.remove(); };
      dm.onclick = shut; sh.querySelector('.p').onclick = shut; sh.querySelector('.a').onclick = () => { shut(); page(ROOT + 'index.html'); };
      box.appendChild(dm); box.appendChild(sh); return;
    }
    if (h === '__card') { let d = ''; try { d = localStorage.getItem('ndp_region_fav_dir') || ''; } catch (_) {} page(ROOT + (/^[a-z-]+$/.test(d) ? d : 'seoul') + '/index.html?v=card'); return; }   // 카드실거래: 관심지역(없으면 서울) 카드형
    if (h === 'major.html') { unpick(); major(''); return; }
    if (h === 'weekly.html') { unpick(); wide(ROOT + h); return; }
    page(ROOT + h);
  });
  sb.querySelector('.in').onclick = search;
  tg.onclick = () => { if (mj) { wc = !wc; if (wf) { wf.hidden = wc; if (!wc) { wf.classList.remove('in'); void wf.offsetWidth; wf.classList.add('in'); } } lay(); return; } cl = !cl; save(); lay(); };   // 주요거래·주간변동률 칸: 손잡이로 접고 펴기 (닫기는 칸 안 '닫기')
  D.addEventListener('keydown', e => { if (e.key === '/' && !/^(INPUT|TEXTAREA|SELECT)$/.test((e.target || {}).tagName || '')) { e.preventDefault(); search(); } });
  const st = D.createElement('style');
  st.textContent = 'html.pcs,html.pcs body{overflow:hidden!important;height:100%}html.pcs{-webkit-user-select:none;user-select:none}#pcs input{-webkit-user-select:text;user-select:text}html.pcs body>*:not(#pcs):not(.ndp-ld){display:none!important}'
    + '#pcs{position:fixed;inset:0;z-index:2147483000;display:flex;background:#eef1f4;font-family:Pretendard,"Apple SD Gothic Neo","Malgun Gothic",sans-serif}#pcs [hidden]{display:none!important}'
    + '#pcs .rl{width:76px;flex:none;background:#fff;border-right:1px solid #e3e7ee;display:flex;flex-direction:column;padding:10px 0;overflow-y:auto;scrollbar-width:none;z-index:4}'
    + '#pcs .rl a{display:flex;flex-direction:column;align-items:center;gap:2px;padding:5px 0;font-size:11px;font-weight:700;color:#4a5566;letter-spacing:-.3px;text-decoration:none;cursor:pointer}#pcs .rl a:hover{background:#f3f5f8}'
    + '#pcs .rl .ic{width:26px;height:26px;display:grid;place-items:center}#pcs .rl .ic svg{width:23px;height:23px}'
    + '#pcs .rl a{position:relative}#pcs .rl a.on{background:#e8ecf8;color:#2c3563;font-weight:800}#pcs .rl a.on::before{content:"";position:absolute;left:0;top:6px;bottom:6px;width:3px;border-radius:0 3px 3px 0;background:#2c3563}'
    + '#pcs .pah-dim{position:absolute;left:76px;top:0;bottom:0;width:430px;background:rgba(15,22,40,.45);z-index:20}#pcs .pah{position:absolute;left:76px;bottom:0;width:430px;box-sizing:border-box;background:#fff;border-radius:24px 24px 0 0;z-index:21;padding:12px 22px 24px;color:#17202c}#pcs .pah .grab{width:44px;height:5px;background:#d9dee6;border-radius:3px;margin:0 auto 14px}#pcs .pah h3{font-size:19px;font-weight:800;margin:0}#pcs .pah p{font-size:13px;letter-spacing:-.2px;color:#4a5566;line-height:1.6;margin:8px 0 0;word-break:keep-all}#pcs .pah b{color:#17202c}#pcs .pah .r2{display:flex;gap:8px;margin-top:14px}#pcs .pah .r2 button{flex:1;height:48px;border-radius:14px;border:0;font:inherit;font-size:15px;font-weight:800;cursor:pointer;background:#eef1f5;color:#17202c}#pcs .pah .r2 .p{background:#2c3563;color:#fff}#pcs .rl .lg{padding:4px 0 10px}#pcs .rl .lg svg{width:36px;height:27px}#pcs .rl .ln{display:block;height:1px;background:#eceff3;margin:4px 12px}#pcs .rl .sp{flex:1;min-height:8px}'
    + '#pcs .rl .me{width:40px;height:40px;border-radius:50%;background:#eef1f4;margin:4px auto 0;padding:0;justify-content:center;color:#6b7686}#pcs .rl .me svg{width:22px;height:22px}'
    + '#pcs .rl .me{position:sticky;bottom:6px;flex:none;box-shadow:0 0 0 6px #fff,0 -10px 14px 6px #fff}html.dk #pcs .rl .me{box-shadow:0 0 0 6px #181f2c,0 -10px 14px 6px #181f2c}'   // 창이 낮아도 프로필 버튼은 맨 아래에 항상 (메뉴만 스크롤 · 12.31)
    + '@media (max-height:860px){#pcs .rl{padding:8px 0}#pcs .rl a{padding:4.5px 0;font-size:11px}#pcs .rl .ic{height:24px}#pcs .rl .ic svg{width:21px;height:21px}#pcs .rl .lg{padding:3px 0 8px}#pcs .rl .ln{margin:3px 12px}}'
    + '@media (max-height:760px){#pcs .rl{padding:6px 0}#pcs .rl a{padding:3px 0;font-size:10.5px}#pcs .rl .ic{height:22px}#pcs .rl .ic svg{width:20px;height:20px}#pcs .rl .lg{padding:2px 0 6px}#pcs .rl .ln{margin:2px 12px}}'   // 낮은 창(14인치 사파리 등): 메뉴 간격 조금 줄임
    + '#pcs .lc{width:430px;flex:none;height:100%;display:flex;flex-direction:column;background:#eef1f4;box-shadow:2px 0 14px rgba(20,30,60,.12);position:relative;z-index:2}'
    + '#pcs .l{flex:1;min-height:0;width:100%;border:0;background:#eef1f4}#pcs.so .sb{visibility:hidden}#pcs.so .l{margin-top:-68px}'
    + '#pcs .sb{height:68px;flex:none;padding:14px 14px 8px;background:#eef1f4}'
    + '#pcs .sb .in{width:100%;height:46px;display:flex;align-items:center;gap:10px;background:#fff;border:2px solid #2c3563;border-radius:14px;padding:0 14px;font:inherit;font-size:15.5px;color:#8a93a3;font-weight:600;cursor:text;box-shadow:0 2px 8px rgba(20,30,60,.08)}'
    + '#pcs .sb .in svg{width:21px;height:21px;color:#2c3563;flex:none}#pcs .sb kbd{margin-left:auto;font:inherit;font-size:11.5px;color:#9aa3b2;border:1px solid #dfe3ea;border-radius:6px;padding:1px 6px;position:relative}#pcs .sb kbd::after{content:"/ 키로 바로 검색";position:absolute;right:-6px;top:calc(100% + 12px);white-space:nowrap;background:#171c3b;color:#fff;font-size:12.5px;font-weight:700;padding:6px 10px;border-radius:8px;box-shadow:0 4px 14px rgba(20,28,60,.18);opacity:0;visibility:hidden;transition:opacity .15s;z-index:5;pointer-events:none}#pcs .sb kbd:hover::after{opacity:1;visibility:visible;transition-delay:.15s}'
    + '#pcs.list .sb,#pcs.cl .sb{position:fixed;left:76px;top:0;width:430px;z-index:5}#pcs.list .lc,#pcs.cl .lc{display:flex!important;width:0;box-shadow:none}#pcs.list .l,#pcs.cl .l{display:none}'
    + '#pcs.list .sb{background:#fff}#pcs.cl .sb{background:transparent;padding-left:16px}#pcs.cl .sb .in{box-shadow:0 3px 12px rgba(20,30,60,.22)}'
    + '#pcs .tg{position:fixed;left:506px;top:50%;transform:translateY(-50%);width:24px;height:56px;border:1px solid #dfe4ea;border-left:0;border-radius:0 10px 10px 0;background:#fff;z-index:6;display:grid;place-items:center;cursor:pointer;box-shadow:3px 0 8px rgba(20,30,60,.10);padding:0;color:#4a5566}#pcs .tg svg{width:14px;height:14px}'
    + '#pcs.cl .tg{left:76px}#pcs.mj .sb{display:none!important}'
    + '#pcs .w{flex:none;width:520px;height:100%;border:0;background:#eef1f4;box-shadow:2px 0 14px rgba(20,30,60,.10);position:relative;z-index:1}'
    + '#pcs .m{flex:1;min-width:0;height:100%;border:0;background:#eef1f4}'
    + '#pcs .w.in{animation:pcin .28s ease-out}@keyframes pcin{from{opacity:0;transform:translateX(-40px)}to{opacity:1;transform:none}}'
    + 'html.dk #pcs,html.dk #pcs .lc,html.dk #pcs .l,html.dk #pcs .m,html.dk #pcs .w,html.dk #pcs .sb{background:#0f141d}html.dk #pcs .rl,html.dk #pcs .tg{background:#181f2c;border-color:#283141;color:#c9d1dc}'
    + 'html.dk #pcs .rl a{color:#c9d1dc}html.dk #pcs .rl a.on{background:#26304a;color:#fff}html.dk #pcs .rl a.on::before{background:#8ea2ec}html.dk #pcs .rl .ic [stroke="#2c3563"]{stroke:#c9d1dc}html.dk #pcs .rl .ic [fill="#2c3563"]{fill:#c9d1dc}html.dk #pcs .rl .ic [fill="#3d4a85"]{fill:#8e9bb3}html.dk #pcs .rl .ic [stroke="#5a3f86"]{stroke:#a98bd6}html.dk #pcs .sb .in{background:#181f2c;border-color:#6d82d0}html.dk #pcs.list .sb{background:#181f2c}html.dk #pcs.cl .sb{background:transparent}';
  D.head.appendChild(st);
  lf.src = isMap || isMajor ? ROOT + 'index.html' : location.href;   // 지도·주요거래 주소로 들어오면 왼쪽은 홈
  lf.addEventListener('load', () => {
    box.classList.remove('so');   // 검색에서 단지로 넘어간 뒤(검색창을 닫지 않고 페이지가 바뀜) 위 검색칸 다시 보이게
    let d, u; try { d = lf.contentDocument; u = lf.contentWindow.location; } catch (e) { return; }
    if (!d || !u || u.origin !== location.origin) return;
    try { if (u.href !== location.href) history.replaceState(history.state, '', u.pathname + u.search + u.hash); } catch (e) {}
    if (d.title) D.title = d.title;
    if (mode === 'list' && lf.dataset.ok) { mode = 'page'; }   // 지도 목록에서 단지를 누르면 왼쪽에 단지 화면
    let back = false;
    if (ret) { if (ret.cur === null) ret.cur = u.href; else if (u.href === ret.prev) { back = true; ret = null; } else if (u.href !== ret.cur) ret = null; }
    if (lf.dataset.ok) closeW();   // 왼쪽에서 다른 화면으로 가면 주요거래 칸 닫기
    lf.dataset.ok = '1';
    if (cl && mode === 'page' && lf.dataset.cl) { cl = false; save(); }
    lf.dataset.cl = '1';
    const a = d.querySelector('a.nmap[href*="map.html?"]');
    if (a) mapAt(a.href); else unpick();   // 단지 화면이면 지도를 그 단지로 · 아니면 지도 카드 닫기
    lay();
    if (back) reopenW();   // 주요거래에서 연 단지 화면 → 뒤로: 주요거래 칸 다시
  });
  D.documentElement.classList.add('pcs');
  D.body.appendChild(box);
  lay();
  if (isMap || !/\/(apt|pre)\//.test(path)) mapAt('');   // 오른쪽은 처음부터 지도 (단지 화면이면 왼쪽이 뜰 때 그 단지로 열림)
  if (isMajor) major(MAJS);
})();
// 단지 페이지 '뒤로' 버튼용: 이 탭(앱 화면)에서 바로 전에 본 사이트 페이지 기억 — 앱(WKWebView)은 document.referrer 가 비어 와서 referrer 대신 씀
if (!/[?&]pc=1/.test(location.search)) try { const ss = sessionStorage; if (ss.getItem('ndp_cur') !== location.href) { ss.setItem('ndp_prev', ss.getItem('ndp_cur') || ''); ss.setItem('ndp_cur', location.href); } } catch (e) {}   // 같은 페이지를 다시 읽으면(네이버 매물 보고 돌아옴 등) 바로 전 페이지 기억을 그대로 (12.27)   // PC 화면 오른쪽 지도는 빼고
(function () {
  const me = document.currentScript, ROOT = me ? me.src.replace(/search\.js(\?.*)?$/, '') : '/';
  const KEY = 'ndp_recent';
  const copy = () => {
    if (document.querySelector('.ndp-copy')) return;
    const d = document.createElement('div');
    d.className = 'ndp-copy';
    d.textContent = '© ' + new Date().getFullYear() + ' 옆집얼마 · nextdoorprice.com';
    d.style.cssText = 'text-align:center;font-size:11px;color:#9aa3b0;font-weight:500;padding:18px 16px 22px;font-family:inherit;letter-spacing:-.1px';
    document.body.appendChild(d);
  };
  if (document.body) copy(); else document.addEventListener('DOMContentLoaded', copy);
  const HOME = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linejoin="round"><path d="M3.5 11L12 4l8.5 7"/><path d="M6 9.5V20h12V9.5"/></svg>';
  const css = `
.sdim{position:fixed;inset:0;background:rgba(15,22,40,.45);z-index:60}
.ssheet{position:fixed;left:0;right:0;bottom:0;margin:0 auto;max-width:720px;height:80vh;height:80dvh;background:#fff;border-radius:24px 24px 0 0;z-index:61;padding:10px 16px 16px;transform:translateY(105%);transition:transform .28s ease;display:flex;flex-direction:column;font-family:'Pretendard','Apple SD Gothic Neo','Malgun Gothic',sans-serif;color:#17202c;visibility:hidden}
.ssheet.open{transform:none;visibility:visible}
.ssheet .grab{width:44px;height:5px;background:#d9dee6;border-radius:3px;margin:0 auto 12px;flex:none}
.ssheet .srow{display:flex;align-items:center;gap:4px;flex:none}
.ssheet .sback,.ssheet .sgo{width:40px;height:40px;border:0;background:none;display:grid;place-items:center;color:#17202c;cursor:pointer;flex:none;padding:0}
.ssheet .sback svg{width:26px;height:26px}.ssheet .sgo svg{width:24px;height:24px}
.ssheet .sbox{flex:1;display:flex;align-items:center;background:#f0f1f3;border-radius:14px;padding:0 8px 0 14px;min-width:0}
.ssheet .sbox input{flex:1;border:0;outline:0;background:transparent;font:inherit;font-size:16.5px;padding:12px 0;min-width:0;color:#17202c}
.ssheet .sclr{width:24px;height:24px;border-radius:50%;border:0;background:#8f949c;color:#fff;font-size:17px;line-height:1;display:grid;place-items:center;cursor:pointer;flex:none;padding:0}
.ssheet .sclr[hidden]{display:none}
.ssheet .sres{overflow:auto;margin-top:12px;-webkit-overflow-scrolling:touch}
.ssheet .srh{display:flex;justify-content:space-between;align-items:center;font-size:13px;font-weight:800;color:#4a5566;margin:4px 2px 6px}
.ssheet .srh button{border:0;background:none;font:inherit;font-size:12.5px;color:#8a94a3;font-weight:700;cursor:pointer}
.ssheet .si{display:flex;align-items:center;gap:10px;padding:11px 4px;border-bottom:1px solid #f0f2f5;cursor:pointer;text-decoration:none;color:inherit}
.ssheet .si .ic{width:30px;height:30px;border-radius:50%;background:#f1f3f6;display:grid;place-items:center;flex:none;color:#4a5566}.ssheet .si .ic svg{width:15px;height:15px}
.ssheet .si b{display:block;font-size:15.5px;font-weight:800}.ssheet .si b u{text-decoration:none;color:#2754d6}
.ssheet .si small{display:block;font-size:12.5px;color:#8a94a3;margin-top:1px}
.ssheet .si .t{flex:1;min-width:0}.ssheet .si .del{border:0;background:none;color:#b4bcc8;font-size:20px;padding:4px 8px;cursor:pointer}
.ssheet .srg{display:grid;grid-template-columns:1fr 1fr;gap:6px}   /* 최근 검색: 2열 */
.ssheet .srg .si{gap:2px;padding:8px 2px 8px 11px;border:0;background:#f5f6f8;border-radius:12px;min-width:0}
.ssheet .srg .si b{font-size:14px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.ssheet .srg .si small{font-size:11.5px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.ssheet .srg .si .del{font-size:17px;padding:2px 6px;flex:none}
.ssheet .empty2{text-align:center;color:#8a94a3;font-size:14px;padding:30px 0;line-height:1.6}
/* 위에서 여는 검색 (휴대폰): 머리의 돋보기 자리에서 검색칸이 옆으로 펼쳐지고(메뉴 이름은 사라짐) 그 아래로 최근 검색·결과 */
.sdim.top{top:var(--sb,0px)}
.ssheet.top{justify-content:flex-start;align-items:stretch;top:var(--sb,0px);bottom:auto;left:10px;right:10px;margin:4px auto 0;height:auto;max-height:calc(100vh - var(--sb,0px) - 16px);max-height:var(--smh,calc(100dvh - var(--sb,0px) - 16px));border-radius:16px;padding:12px 12px 12px;transform:translateY(-10px);opacity:0;transition:transform .3s cubic-bezier(.22,.8,.24,1),opacity .22s ease;box-shadow:0 8px 28px rgba(20,30,60,.22)}
.ssheet.top.open{transform:none;opacity:1}
.ssheet.top .grab,.ssheet.top .srow{display:none}.ssheet.top .sres{margin-top:0}.ssheet.top .srh{margin-top:0}
.stf{position:fixed;z-index:62;display:flex;align-items:center;gap:6px;background:#fff;border:1.5px solid #2c3563;border-radius:12px;padding:0 6px 0 11px;overflow:hidden;box-sizing:border-box;transition:width .34s cubic-bezier(.22,.8,.24,1);will-change:width;font-family:'Pretendard','Apple SD Gothic Neo','Malgun Gothic',sans-serif}
.stf>svg{width:19px;height:19px;flex:none;color:#17202c}
.stf .sbox{opacity:0;transition:opacity .2s ease .1s}.stf.on .sbox{opacity:1}.stf.off .sbox{opacity:0;transition:opacity .1s}   /* 칸이 펼쳐지는 동안 글자칸은 살짝 늦게 나타남 */
@media (prefers-reduced-motion:reduce){.stf,.ssheet.top,.stf .sbox{transition:none}}
/* PC 화면 안쪽: 위 검색칸 자리에서 아래로 펼쳐짐 */
.sdim.pct{background:linear-gradient(#eef1f4 0 68px,rgba(20,28,50,.28) 68px)}html.dk .sdim.pct{background:linear-gradient(#0f141d 0 68px,rgba(0,0,0,.4) 68px)}   /* 위 검색칸이 있던 줄은 원래 배경 그대로 */
.ssheet.pct{top:14px;bottom:auto;left:14px;right:14px;max-width:none;margin:0;height:auto;max-height:50vh;border:2px solid #2c3563;border-radius:14px;padding:0;transform:none;opacity:0;transition:none;box-shadow:0 12px 32px rgba(20,30,60,.2)}
.ssheet.pct.open{opacity:1}
html.pcm .ssheet.pct{left:16px;right:auto;width:400px}
.ssheet.pct .empty2{display:none}
@keyframes pctin{from{opacity:0;transform:translateY(-6px)}to{opacity:1;transform:none}}.ssheet.pct.open .sres{animation:pctin .2s cubic-bezier(.22,.8,.24,1)}   /* 검색칸 줄은 위 검색칸과 같은 자리·모양 그대로, 아래 목록만 펼쳐짐 */
.ssheet.pct{background:#fff;overflow:hidden}html.dk .ssheet.pct{background:#181f2c}
.ssheet.pct .grab,.ssheet.pct .sback{display:none}
.ssheet.pct .srow{display:flex!important;height:42px;padding:0 10px 0 14px;gap:10px}   /* 위 검색칸(.sb .in)과 같은 안쪽 여백·간격 */
.ssheet.pct .sgo{order:-1;width:21px;height:42px;color:#2c3563;pointer-events:none}.ssheet.pct .sgo svg{width:21px;height:21px;stroke-width:2.4}
.ssheet.pct .sbox{background:transparent;padding:0;border-radius:0}.ssheet.pct .sbox input{font-size:15.5px;padding:10px 0;font-weight:600;color:#17202c}.ssheet.pct .sbox input::placeholder{color:#8a93a3;font-weight:600}
.ssheet.pct .sres{margin:0;padding:8px 12px 10px;border-top:1px solid #eef1f4}
html.dk .ssheet.pct{border-color:#6d82d0}html.dk .ssheet.pct .sbox{background:transparent}html.dk .ssheet.pct .sres{border-color:#262f3f}html.dk .ssheet.pct .sgo{color:#c5d0ff}
.stf .sbox{background:transparent!important;padding:0!important;min-width:0;flex:1;display:flex;align-items:center;height:100%}.stf .sbox input{flex:1;border:0;outline:0;background:transparent;font:inherit;font-size:16px;padding:0;height:100%;min-width:0;color:#17202c;-webkit-appearance:none;appearance:none}
.stf .sclr{width:22px;height:22px;border-radius:50%;border:0;background:#8f949c;color:#fff;font-size:16px;line-height:1;display:grid;place-items:center;cursor:pointer;flex:none;padding:0;margin-left:4px}.stf .sclr[hidden]{display:none}html.dk .stf .sbox input{color:#e9edf3}
html.dk .stf{background:#252c3a;border-color:#8ea2ff}html.dk .stf>svg{color:#e9edf3}
html.srch-on .topbar>.ptl,html.srch-on .topbar>.brand,html.srch-on .topbar>.tcrumb,html.srch-on .top>.brand,html.srch-on .top .dt{opacity:0;transition:opacity .18s ease}`;
  // ---- 관심단지 (이 기기에 저장): [[단지명, 위치, 주소(시도/apt/번호.html)], ...]
  const FKEY = 'ndp_fav';
  const Fav = {
    get() { try { return JSON.parse(localStorage.getItem(FKEY)) || []; } catch (e) { return []; } },
    set(a, quiet) { try { localStorage.setItem(FKEY, JSON.stringify(a)); } catch (e) {} Push.later(); if (!quiet) Cloud.later(); try { window.dispatchEvent(new Event('ndpfavset')); } catch (e) {} },   // ndpfavset: 앱 위젯에 관심단지 넘김
    has(p) { return Fav.get().some(x => x[2] === p); },
    add(it) { if (Fav.has(it[2])) return true; if (Gate.need()) { Gate.ask(it); return false; } Fav.set([it, ...Fav.get()]); return true; },
    remove(p) { Fav.set(Fav.get().filter(x => x[2] !== p)); },
    toggle(it) { if (Fav.has(it[2])) { Fav.remove(it[2]); return false; } return Fav.add(it); },
  };
  // 입주 후 매매 단지로 옮겨 간 분양권: 관심단지에 남은 예전 분양권 주소를 새 단지 주소·이름으로 바꿈 (하루 한 번)
  const SJS = (document.currentScript && document.currentScript.src) || '';
  Fav.migrate = async (root) => {
    const l = Fav.get();
    if (!l.some(x => x[2].includes('/pre/'))) return false;
    const day = new Date().toISOString().slice(0, 10);
    let mv;
    const url = SJS ? new URL(`moved.json?v=${day}`, SJS).href : `${root || ''}moved.json?v=${day}`;
    try { mv = await fetch(url).then(r => r.ok ? r.json() : {}); } catch (e) { return false; }
    let ch = false;
    const out = [];
    for (const x of l) {
      const m = mv[x[2]];
      if (m) { ch = true; if (!out.some(y => y[2] === m[0]) && !l.some(y => y[2] === m[0])) out.push([m[1], m[2], m[0]]); }
      else out.push(x);
    }
    if (ch) Fav.set(out);
    return ch;
  };
  // 관심 버튼 누른 뒤 무슨 일이 생기는지 아래 토스트로 안내 (로그인 안내 시트가 뜬 경우는 조용히)
  let toastT;
  Fav.toast = (html, ms) => {
    let t = document.querySelector('.ndp-toast');
    if (!t) {
      const st = document.createElement('style');
      st.textContent = `.ndp-toast{position:fixed;left:50%;bottom:calc(22px + env(safe-area-inset-bottom));transform:translate(-50%,16px);width:max-content;max-width:calc(100% - 32px);box-sizing:border-box;background:#1d2433;color:#fff;border-radius:14px;padding:12px 16px;font-family:inherit;font-size:14px;line-height:1.45;letter-spacing:-.2px;z-index:90;opacity:0;pointer-events:none;transition:opacity .2s,transform .2s;box-shadow:0 8px 24px rgba(15,22,40,.25)}
.ndp-toast.on{opacity:1;transform:translate(-50%,0);pointer-events:auto}
.ndp-st{display:inline-block;width:1.15em;height:1.15em;vertical-align:-.2em;fill:#f5b301;stroke:#f5b301;stroke-width:1.9;stroke-linejoin:round;margin-right:.1em}.ndp-toast{word-break:keep-all}.ndp-toast b{font-weight:800}.ndp-toast small{display:block;color:#b9c1ce;font-size:12.5px;margin-top:2px}
.ndp-toast .row{display:flex;align-items:center;gap:14px}.ndp-toast .row>div{flex:1;min-width:0}
.ndp-toast a{flex:none;color:#ffd84d;font-weight:800;font-size:13.5px;text-decoration:none;white-space:nowrap}`;
      document.head.appendChild(st);
      t = document.createElement('div'); t.className = 'ndp-toast'; t.setAttribute('role', 'status'); document.body.appendChild(t);
    }
    t.innerHTML = html; t.classList.add('on'); clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove('on'), ms || 3200);
  };
  Fav.say = (was, now) => {
    if (was === now) return;
    if (!now) return Fav.toast('<div class="row"><div>관심단지에서 뺐어요<small>이 단지의 실거래 알림도 더 이상 오지 않아요</small></div></div>', 2400);
    const v = (() => { try { return JSON.parse(localStorage.getItem('ndp_notify')) || {}; } catch (e) { return {}; } })();
    const off = !v.fav || ('Notification' in window && !(Push.pn && Push.pn()) && Notification.permission !== 'granted');
    Fav.toast(`<div class="row"><div><svg class="ndp-st" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.2-4.1 5.8-.8z"/></svg><b>관심단지에 담았어요</b><small>${off ? '알림을 켜면 새 실거래를 알려드려요' : '새 실거래가 뜨면 알림으로 알려드려요'}</small></div>${off ? `<a href="${ROOT}settings.html">알림 켜기 ›</a>` : `<a href="${ROOT}fav.html">관심단지 ›</a>`}</div>`);
  };
  window.NDPFav = Fav;
  // ---- 카카오·Apple 로그인: 관심단지를 계정에 저장 (알림 서버 /auth/kakao · /auth/apple · /me/fav) — 토큰은 이 기기 localStorage
  const AKEY = 'ndp_auth', AUTH_API = 'https://nextdoorprice-push.newreds22.workers.dev';
  let cloudT;
  const Cloud = {
    token() { try { return localStorage.getItem(AKEY) || ''; } catch (e) { return ''; } },
    on() { return !!Cloud.token(); },
    async ready() {   // 서버에 로그인 키가 설정됐는지 (창마다 한 번) — 카카오·Apple 중 하나라도 되면 true
      try { const v = sessionStorage.getItem('ndp_kok'); if (v && sessionStorage.getItem('ndp_kok_a')) return v === '1'; } catch (e) {}
      const j = await fetch(AUTH_API + '/auth/ok').then(r => r.json()).catch(() => ({}));
      const ok = !!(j.kakao || j.apple);
      try { sessionStorage.setItem('ndp_kok', ok ? '1' : '0'); sessionStorage.setItem('ndp_kok_k', j.kakao ? '1' : '0'); sessionStorage.setItem('ndp_kok_a', j.apple ? '1' : '0'); } catch (e) {}
      return ok;
    },
    has(p) { try { return sessionStorage.getItem('ndp_kok_' + p[0]) === '1' && (p !== 'apple' || Cloud.appleOk()); } catch (e) { return false; } },
    appleOk() { const u = navigator.userAgent || ''; return Cloud.app() || /Macintosh|iPhone|iPad|iPod/.test(u) || (/Safari\//.test(u) && !/Chrome|Chromium|CriOS|Edg|OPR|Android/.test(u)); },   // Apple 로그인은 앱(iOS)·맥·아이폰·사파리에서만 (윈도우·안드로이드 크롬엔 안 보임 · 12.30)   // 'kakao' | 'apple' 로그인 가능한지 (ready() 뒤)
    prov() { try { return localStorage.getItem(AKEY + '_p') || 'kakao'; } catch (e) { return 'kakao'; } },   // 지금 로그인한 방법
    app() { const C = window.Capacitor; return !!(C && C.isNativePlatform && C.isNativePlatform() && C.isPluginAvailable && C.isPluginAvailable('AppleLogin')); },   // 앱(빌드 4~): Apple 로그인은 아이폰 기본 창
    async native() {   // Face ID 한 번 → code → 알림 서버가 애플과 확인 → 세션 토큰
      let code = '';
      try { const C = window.Capacitor, P = (C.Plugins && C.Plugins.AppleLogin) || C.registerPlugin('AppleLogin'); code = (await P.signIn()).code || ''; }   // 앱 안에는 registerPlugin 이 없음 (@capacitor/core 를 안 씀) → Capacitor.Plugins
      catch (e) { if (!/cancel/.test(String((e && (e.code || e.message)) || ''))) alert('로그인을 마치지 못했어요. 다시 시도해 주세요.\n(A1' + ((e && e.code && e.code !== 'error') ? ' ' + String(e.code).replace(/[^\w]/g, '').slice(0, 20) : '') + ')'); return; }   // 괄호 안: 원인 구분용 짧은 코드
      const j = await fetch(AUTH_API + '/auth/apple/app', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ code }) }).then(r => r.json()).catch(() => ({ why: 'net' }));
      if (!j.tok) { alert('로그인을 마치지 못했어요. 다시 시도해 주세요.\n(A2 ' + String(j.why || '-').replace(/[^\w]/g, '').slice(0, 30) + ')'); return; }
      Cloud.fin(j.tok, 'apple');
    },
    fin(tok, p) {   // 로그인 끝: 토큰 저장 → 계정 목록 받아오기 → 기다리던 관심단지 담기
      try { sessionStorage.setItem('ndp_kok', '1'); localStorage.setItem(AKEY, tok); localStorage.setItem(AKEY + '_p', p); sessionStorage.setItem('ndp_pull', '1'); } catch (e) {}
      Cloud.pull(true).catch(() => {}).then(() => RgSync.pull()).then(() => Gate.done()).then(() => window.dispatchEvent(new Event('ndpauth')));
    },
    login(p) {   // PC 화면(왼쪽·지도 칸 iframe)에서는 카카오·애플 로그인 화면이 칸 안에 안 열리므로(외부 사이트가 막음) 창 전체를 옮김 → 끝나면 이 페이지로 돌아옴
      if (p === 'apple' && Cloud.app()) { Cloud.native(); return; }
      const u = AUTH_API + '/auth/' + (p === 'apple' ? 'apple' : 'kakao') + '?r=' + encodeURIComponent(location.pathname);
      try { if (window.top !== window && window.top.location.origin === location.origin) { window.top.location.href = u; return; } } catch (e) {}
      location.href = u;
    },
    req(path, opt) { return fetch(AUTH_API + path, Object.assign({}, opt, { headers: Object.assign({ Authorization: 'Bearer ' + Cloud.token(), 'Content-Type': 'application/json' }, (opt || {}).headers) })); },
    drop() {   // 로그아웃·세션 만료: 이 기기의 관심단지도 비움 (다시 로그인하면 계정 목록이 돌아옴)
      try { localStorage.removeItem(AKEY); localStorage.removeItem(AKEY + '_p'); } catch (e) {}
      if (Fav.get().length) { Fav.set([], true); window.dispatchEvent(new Event('ndpfav')); }
      if (RgSync.cur().k) { try { localStorage.removeItem('ndp_region_fav'); localStorage.removeItem('ndp_region_fav_dir'); } catch (e) {} window.dispatchEvent(new Event('ndprg')); }   // 관심지역도 로그인해야만
      window.dispatchEvent(new Event('ndpauth'));
    },
    async logout() { await Cloud.req('/me/logout', { method: 'POST' }).catch(() => {}); Cloud.drop(); },
    async wipe() { await Cloud.req('/me/delete', { method: 'POST' }).catch(() => {}); Cloud.drop(); },
    later() { if (!Cloud.on()) return; clearTimeout(cloudT); cloudT = setTimeout(() => Cloud.push().catch(() => {}), 600); },
    async push() { const r = await Cloud.req('/me/fav', { method: 'PUT', body: JSON.stringify({ fav: Fav.get() }) }); if (r.status === 401) Cloud.drop(); return r.ok; },
    async getData(k) { const r = await Cloud.req('/me/data?k=' + k); if (r.status === 401) { Cloud.drop(); return null; } return r.ok ? (await r.json()).v : null; },   // 저장한 조건 (bud·cmp)
    async putData(k, v) { const r = await Cloud.req('/me/data?k=' + k, { method: 'PUT', body: JSON.stringify({ v }) }); if (r.status === 401) Cloud.drop(); return r.ok; },
    async pull(merge) {   // 계정 목록을 이 기기에 — 처음 로그인 때는 이 기기 목록과 합침
      const r = await Cloud.req('/me/fav');
      if (r.status === 401) { Cloud.drop(); return; }
      const j = await r.json();
      const srv = Array.isArray(j.fav) ? j.fav : null, loc = Fav.get();
      const out = merge || !srv ? [...(srv || []), ...loc.filter(x => !(srv || []).some(y => y[2] === x[2]))] : srv;
      const ch = JSON.stringify(out) !== JSON.stringify(loc);
      Fav.set(out, true);
      if (merge || !srv || JSON.stringify(out) !== JSON.stringify(srv)) await Cloud.push();
      if (ch) window.dispatchEvent(new Event('ndpfav'));
    },
  };
  window.NDPAuth = Cloud;
  // 관심지역(시도)도 로그인 계정에 저장 → 다른 기기에서 같은 관심지역 (값: ndp_region_fav = 시도 코드, ndp_region_fav_dir = 시도 폴더)
  const RgSync = {
    sent: null,
    cur() { try { return { k: localStorage.getItem('ndp_region_fav') || '', d: localStorage.getItem('ndp_region_fav_dir') || '' }; } catch (e) { return { k: '', d: '' }; } },
    async push() { if (!Cloud.on()) return; const v = RgSync.cur(), s = JSON.stringify(v); if (s === RgSync.sent) return; if (await Cloud.putData('rg', v).catch(() => false)) RgSync.sent = s; },
    async pull() {   // 계정 값이 있으면 이 기기에 — 계정에 아직 없으면 이 기기 값을 올림
      const v = await Cloud.getData('rg').catch(() => null);
      if (!v || typeof v !== 'object') { if (RgSync.cur().k) await RgSync.push(); return; }
      RgSync.sent = JSON.stringify({ k: v.k || '', d: v.d || '' });
      if (RgSync.sent === JSON.stringify(RgSync.cur())) return;
      try { if (v.k) { localStorage.setItem('ndp_region_fav', v.k); localStorage.setItem('ndp_region_fav_dir', v.d || ''); } else { localStorage.removeItem('ndp_region_fav'); localStorage.removeItem('ndp_region_fav_dir'); } } catch (e) {}
      window.dispatchEvent(new Event('ndprg'));
    },
  };
  window.addEventListener('ndprg', () => { if (Cloud.on()) setTimeout(() => RgSync.push(), 300); });
  // 관심단지·관심지역 저장은 무조건 로그인 후에만 — 로그인 전에 누른 단지는 로그인하고 돌아오면 저장
  const Gate = {
    need() { return !Cloud.on(); },
    async show(title, text, onClose) {   // 로그인 방법(카카오·Apple)을 확인한 뒤 안내 시트
      if (await Cloud.ready().catch(() => false)) Gate.sheet(title, text, onClose);
      else { try { sessionStorage.removeItem('ndp_kok'); } catch (e) {} if (onClose) onClose(); alert('로그인을 잠시 사용할 수 없어요. 잠시 후 다시 시도해 주세요.'); }
    },
    ask(it) {
      try { sessionStorage.setItem('ndp_pend', JSON.stringify(it)); } catch (e) {}
      Gate.show('<svg class="ndp-st" viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.2-4.1 5.8-.8z"/></svg>관심단지 저장', '로그인하면 관심단지를 저장하고<br>어느 기기에서나 볼 수 있어요', () => { try { sessionStorage.removeItem('ndp_pend'); } catch (e) {} });
    },
    rg() {   // 관심지역 고르기 전: 로그인 안 했으면 안내 시트 띄우고 true
      if (Cloud.on()) return false;
      Gate.show('📍 관심지역 저장', '로그인하면 관심지역을 저장하고<br>어느 기기에서나 볼 수 있어요');
      return true;
    },
    sheet(title, text, onClose) {   // 로그인 안내 시트 (관심단지·조건 저장 공통)
      let g = document.getElementById('ndpGate');
      if (!g) {
        const st = document.createElement('style');
        st.textContent = `.ndg-dim{position:fixed;inset:0;background:rgba(15,22,40,.45);z-index:80}.ndg{position:fixed;left:0;right:0;bottom:0;z-index:81;background:#fff;border-radius:20px 20px 0 0;padding:22px 20px calc(20px + env(safe-area-inset-bottom));font-family:Pretendard,'Apple SD Gothic Neo','Malgun Gothic',sans-serif;max-width:520px;margin:0 auto;text-align:center}
.ndp-st{display:inline-block;width:1.15em;height:1.15em;vertical-align:-.2em;fill:#f5b301;stroke:#f5b301;stroke-width:1.9;stroke-linejoin:round;margin-right:.1em}.ndg b{display:block;font-size:18px;font-weight:800;color:#17202c}.ndg p{font-size:14px;color:#5b6676;margin:8px 0 16px;line-height:1.5}
.ndg .kb,.ndg .ab{display:flex;align-items:center;justify-content:center;gap:7px;width:100%;font:inherit;font-size:16px;font-weight:700;border:0;border-radius:12px;padding:14px;background:#FEE500;color:rgba(0,0,0,.85);cursor:pointer}.ndg .kb svg,.ndg .ab svg{width:18px;height:18px}.ndg .ab{margin-top:8px;background:#000;color:#fff}.ndg .ab[hidden],.ndg .kb[hidden]{display:none}
.ndg .no{margin-top:8px;width:100%;font:inherit;font-size:14px;font-weight:700;border:0;background:none;color:#8a94a3;padding:10px;cursor:pointer}`;
        document.head.appendChild(st);
        g = document.createElement('div'); g.id = 'ndpGate';
        g.innerHTML = `<div class="ndg-dim"></div><div class="ndg" role="dialog" aria-label="로그인"><b></b><p></p><button type="button" class="kb"><svg viewBox="0 0 24 24"><path fill="#000" d="M12 3C6.5 3 2 6.6 2 11c0 2.8 1.9 5.3 4.7 6.7l-1 3.6c-.1.3.3.6.6.4l4.2-2.8c.5.1 1 .1 1.5.1 5.5 0 10-3.6 10-8S17.5 3 12 3z"/></svg>카카오 로그인</button><button type="button" class="ab" hidden><svg viewBox="0 0 24 24"><path fill="currentColor" d="M16.4 12.6c0-2.6 2.1-3.8 2.2-3.9-1.2-1.8-3.1-2-3.7-2-1.6-.2-3.1.9-3.9.9-.8 0-2-.9-3.4-.9-1.7 0-3.3 1-4.2 2.6-1.8 3.1-.5 7.7 1.3 10.2.9 1.2 1.9 2.6 3.2 2.6 1.3-.1 1.8-.8 3.3-.8 1.6 0 2 .8 3.4.8 1.4 0 2.3-1.3 3.1-2.5 1-1.4 1.4-2.8 1.4-2.9 0 0-2.7-1-2.7-4.1zM13.9 4.9c.7-.9 1.2-2 1.1-3.2-1 0-2.3.7-3 1.6-.7.8-1.2 2-1.1 3.1 1.1.1 2.3-.6 3-1.5z"/></svg>Apple 로그인</button><button type="button" class="no">다음에 할게요</button></div>`;
        document.body.appendChild(g);
        const close = () => { g.hidden = true; if (g._close) g._close(); };
        g.querySelector('.ndg-dim').onclick = close; g.querySelector('.no').onclick = close;
        g.querySelector('.kb').onclick = () => Cloud.login('kakao');
        g.querySelector('.ab').onclick = () => Cloud.login('apple');
      }
      g.querySelector('.kb').hidden = !Cloud.has('kakao'); g.querySelector('.ab').hidden = !Cloud.has('apple');
      g.querySelector('.ndg b').innerHTML = title; g.querySelector('.ndg p').innerHTML = text; g._close = onClose;   // 제목도 코드 안 문구만 (별 아이콘)
      g.hidden = false;
    },
    async done() {   // 로그인하고 돌아옴 → 누르려던 단지 저장
      let it = null; try { it = JSON.parse(sessionStorage.getItem('ndp_pend')); sessionStorage.removeItem('ndp_pend'); } catch (e) {}
      if (Array.isArray(it) && it.length >= 3 && Cloud.on()) { Fav.add(it); window.dispatchEvent(new Event('ndpfav')); }
    },
  };
  window.NDPGate = Gate;
  try {
    const h = location.hash, m = /[#&]ndp_login=([A-Za-z0-9_-]{20,80})/.exec(h), mp = /[#&]p=(apple|kakao)\b/.exec(h);
    if (document.documentElement.classList.contains('pcs')) {   // PC 화면 바깥 틀: 로그인 결과는 안쪽 왼쪽 칸(같은 주소로 열림)이 처리 — 여기서는 주소만 정리
      if (m || /ndp_login_err=/.test(h)) history.replaceState(null, '', location.pathname + location.search);
      throw 0;
    }
    if (m || /ndp_login_err=/.test(h)) history.replaceState(null, '', location.pathname + location.search);
    if (m) Cloud.fin(m[1], mp ? mp[1] : 'kakao');
    else if (/ndp_login_err=/.test(h)) { const w = (/ndp_login_err=(\w{1,20})/.exec(h) || [])[1] || '-'; setTimeout(() => alert('로그인을 마치지 못했어요. 다시 시도해 주세요.\n(' + (mp ? mp[1][0].toUpperCase() : 'W') + '3 ' + w + ')'), 300); }
    else if (!Cloud.on()) {   // 로그인 안 했으면 관심단지·관심지역 없음 (로그인 전 기기에 남은 값 정리)
      if (RgSync.cur().k) try { localStorage.removeItem('ndp_region_fav'); localStorage.removeItem('ndp_region_fav_dir'); } catch (e) {}
      if (Fav.get().length) { try { localStorage.setItem(FKEY, '[]'); } catch (e) {} setTimeout(() => Push.later(), 0); }   // Push 는 아래에서 정의 → 다음 틱에 알림 서버에도 반영
    }
    else if (Cloud.on() && !sessionStorage.getItem('ndp_pull')) { sessionStorage.setItem('ndp_pull', '1'); Cloud.pull(false).catch(() => {}); RgSync.pull().catch(() => {}); }   // 다른 기기에서 바꾼 목록·관심지역 (창마다 한 번)
  } catch (e) {}
  if (!Cloud.on()) Cloud.ready().catch(() => {});   // 로그인 가능 여부를 미리 확인 — 메뉴를 안 열어도 관심단지 추가 시 로그인 안내가 뜨게
  try { if (sessionStorage.getItem('ndp_mig') !== new Date().toDateString()) { sessionStorage.setItem('ndp_mig', new Date().toDateString()); Fav.migrate().then(ch => { if (ch) window.dispatchEvent(new Event('ndpfav')); }); } } catch (e) {}
  // ---- 알림: 이 기기의 선택(ndp_notify)과 관심단지를 알림 서버에 저장 (cloudflare/push)
  const PUSH_API = 'https://nextdoorprice-push.newreds22.workers.dev';
  const nGet = () => { try { return JSON.parse(localStorage.getItem('ndp_notify')) || {}; } catch (e) { return {}; } };
  const subOf = v => v.sub === undefined ? !!v.fav : !!v.sub;   // 관심 청약 알림 (예전엔 관심단지 실거래와 같은 스위치)
  const u8 = s => { s = s.replace(/-/g, '+').replace(/_/g, '/'); const b = atob(s + '='.repeat((4 - s.length % 4) % 4)); return Uint8Array.from(b, c => c.charCodeAt(0)); };
  let pushT;
  const Push = {
    later() { clearTimeout(pushT); pushT = setTimeout(() => Push.sync().catch(() => {}), 800); },   // 관심단지가 바뀌면 서버에도 반영
    async sync(create) {
      if (Push.pn()) return Push.app(create);
      if (!('serviceWorker' in navigator) || !('PushManager' in window) || !('Notification' in window)) return 'unsupported';
      const v = nGet(), on = v.fav || v.daily || subOf(v) || v.rate;
      const reg = await navigator.serviceWorker.getRegistration();
      if (!reg) return 'no-sw';
      let sub = await reg.pushManager.getSubscription();
      if (!on) {   // 알림 끔 → 서버에서 지우고 구독 해제
        if (sub) { await fetch(PUSH_API + '/unsub', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ endpoint: sub.endpoint }) }).catch(() => {}); await sub.unsubscribe().catch(() => {}); }
        return 'off';
      }
      if (Notification.permission !== 'granted') return 'denied';
      if (!sub) {
        if (!create) return 'none';
        const { key } = await (await fetch(PUSH_API + '/vapid')).json();
        sub = await reg.pushManager.subscribe({ userVisibleOnly: true, applicationServerKey: u8(key) });
      }
      const r = await fetch(PUSH_API + '/sub', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ sub: sub.toJSON(), favOn: !!v.fav, subOn: subOf(v), fav: Fav.get().map(x => x[2]), daily: !!v.daily, rateOn: !!v.rate, region: v.region || '', rname: v.rname || '' }) });
      return r.ok ? 'ok' : 'server';
    },
  };
  // iOS 앱: Apple 푸시 (기기 토큰을 알림 서버에 저장 — 웹 알림과 같은 선택·관심단지)
  Push.droid = () => { const C = window.Capacitor; return !!(C && C.getPlatform && C.getPlatform() === 'android'); };
  Push.pn = () => { const C = window.Capacitor; return C && C.isNativePlatform && C.isNativePlatform() && !(Push.droid() && !/ndp-fcm/.test(navigator.userAgent)) && C.Plugins && C.Plugins.PushNotifications; };   // 안드로이드: Firebase 가 들어간 빌드(사용자 에이전트 ndp-fcm)부터
  Push.token = () => new Promise((ok, no) => {   // 애플에서 기기 토큰 받기
    const P = Push.pn(), hs = [], end = () => hs.forEach(h => h && h.remove && h.remove());
    const t = setTimeout(() => { end(); no(new Error('timeout')); }, 15000);
    Promise.all([P.addListener('registration', r => { clearTimeout(t); end(); ok(r.value); }), P.addListener('registrationError', e => { clearTimeout(t); end(); no(e); })])
      .then(a => { hs.push(...a); return Push.droid() && P.createChannel ? P.createChannel({ id: 'ndp', name: '옆집얼마 알림', description: '관심단지 실거래 · 관심 청약 · 주요거래 소식 · 금통위 결과', importance: 4 }).catch(() => {}) : null; })   // 안드로이드 알림 종류(채널)
      .then(() => P.register()).catch(e => { clearTimeout(t); end(); no(e); });
  });
  Push.app = async create => {
    const P = Push.pn(), v = nGet(), on = v.fav || v.daily || subOf(v) || v.rate;
    let tok = ''; try { tok = localStorage.getItem('ndp_apns') || ''; } catch (e) {}
    const post = (path, body) => fetch(PUSH_API + path, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    const tk = t => Push.droid() ? { fcm: t } : { apns: t };   // 안드로이드는 Firebase 토큰
    if (!on) { if (tok) await post('/unsub', tk(tok)).catch(() => {}); return 'off'; }
    let perm = (await P.checkPermissions()).receive;
    if (perm !== 'granted') {
      if (!create || perm === 'denied') return perm === 'denied' ? 'denied' : 'none';
      perm = (await P.requestPermissions()).receive;   // 휴대폰 알림 허용 창
      if (perm !== 'granted') return 'denied';
    }
    const day = new Date().toDateString(); let td = ''; try { td = localStorage.getItem('ndp_apns_d') || ''; } catch (e) {}
    if (!tok || create || td !== day) { tok = await Push.token(); try { localStorage.setItem('ndp_apns', tok); localStorage.setItem('ndp_apns_d', day); } catch (e) {} }   // 토큰은 바뀔 수 있어 하루 한 번 새로 받음
    let hi = false; try { hi = create && !localStorage.getItem('ndp_apns_hi'); } catch (e) {}
    const r = await post('/sub', { ...tk(tok), favOn: !!v.fav, subOn: subOf(v), fav: Fav.get().map(x => x[2]), daily: !!v.daily, rateOn: !!v.rate, region: v.region || '', rname: v.rname || '', hello: hi });
    if (r.ok && hi) try { localStorage.setItem('ndp_apns_hi', '1'); } catch (e) {}
    return r.ok ? 'ok' : 'server';
  };
  Push.perm = async () => { const P = Push.pn(); return P ? (await P.checkPermissions()).receive : ''; };   // 'granted' | 'denied' | 'prompt'
  if (Push.pn()) {   // 알림을 누르면 그 화면으로 · 앱을 열 때마다 토큰·관심단지 갱신
    Push.pn().addListener('pushNotificationActionPerformed', a => { const u = a && a.notification && a.notification.data && a.notification.data.url; location.href = new URL(u || '', location.origin + '/').href; });
    setTimeout(() => { const v = nGet(); let td = ''; try { td = localStorage.getItem('ndp_apns_d'); } catch (e) {} if ((v.fav || v.daily || subOf(v) || v.rate) && td !== new Date().toDateString()) Push.sync().catch(() => {}); }, 1500);   // 하루 한 번
  }
  window.NDPPush = Push;
  // ---- 인기단지 '실시간 검색': 단지·분양권 페이지를 보면 서버에 1회 기록 (같은 기기·같은 단지는 하루 한 번, 개인 정보 없음)
  (function hit() {
    const m = window.PAGE_META;
    if (!m || !m.p || !navigator.sendBeacon) return;
    const day = new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10), k = 'ndp_hit';
    let seen = {};
    try { seen = JSON.parse(localStorage.getItem(k)) || {}; } catch (e) {}
    if (seen.d !== day) seen = { d: day, p: [] };
    if (seen.p.includes(m.p)) return;
    seen.p.push(m.p);
    try { localStorage.setItem(k, JSON.stringify(seen)); } catch (e) {}
    navigator.sendBeacon(PUSH_API + '/hit', new Blob([JSON.stringify(m)], { type: 'text/plain' }));
  })();
  // ---- 들어온 곳: 옆집얼마 앱 · 홈 화면 아이콘 · 네이버 카페 글 링크(?from=cafe)로 연 방문 (세션마다 1번, 종류만 — 현황판 '검색 유입'에서 '직접'과 나눠 셈)
  (function src() {
    let cafe = false;
    try {   // 카페 글 링크 표시: 주소에서 지움 (복사·공유된 주소로 다시 세지 않게) · 들어온 곳 정보가 없을 때만 셈 (있으면 현황판이 그 주소로 셈)
      const u = new URL(location.href);
      const fr = u.searchParams.get('from') || '';
      if (/^cafe(-[a-z0-9-]{1,30})?$/.test(fr)) {   // cafe · cafe-busan 같은 카페별 꼬리표
        const pk = u.searchParams.get('pk') || ''; u.searchParams.delete('pk');   // 카페 글 하나마다 꼬리표 (12.24)
        u.searchParams.delete('from'); history.replaceState(history.state, '', u.pathname + u.search + u.hash);
        let rh = ''; try { rh = document.referrer ? new URL(document.referrer).hostname : ''; } catch (e) {}
        cafe = !rh;
        // 카페별 유입: 꼬리표마다 세션에 1번 (카페 공유 '현황'에서 카페마다 오늘 들어온 수)
        try { if (navigator.sendBeacon && !sessionStorage.getItem('ndp_fr_' + fr)) { sessionStorage.setItem('ndp_fr_' + fr, '1'); navigator.sendBeacon(PUSH_API + '/ev', 'fr|' + fr); } } catch (e) {}
        try { if (/^[a-z2-9]{6}$/.test(pk) && navigator.sendBeacon && !sessionStorage.getItem('ndp_fp_' + pk)) { sessionStorage.setItem('ndp_fp_' + pk, '1'); navigator.sendBeacon(PUSH_API + '/ev', 'fp|' + pk); } } catch (e) {}   // 글마다 유입: 세션에 1번
      }
    } catch (e) {}
    if (!navigator.sendBeacon) return;
    const C = window.Capacitor, app = !!(C && C.isNativePlatform && C.isNativePlatform());
    const pwa = !app && ((window.matchMedia && matchMedia('(display-mode: standalone)').matches) || navigator.standalone === true);
    if (!app && !pwa && !cafe) return;
    try { if (sessionStorage.getItem('ndp_src')) return; sessionStorage.setItem('ndp_src', '1'); } catch (e) { return; }
    try { navigator.sendBeacon(PUSH_API + '/ev', 'src|' + (app ? 'app' : pwa ? 'pwa' : 'cafe')); } catch (e) {}
  })();
  // ---- 체류시간: 화면이 보이는 동안만 재서, 숨겨질 때(앱 전환·닫기) 초만 보냄 (화면 종류·초만, 개인 정보 없음)
  (function dwell() {
    if (!navigator.sendBeacon) return;
    const seg = location.pathname.split('/').filter(Boolean).map(x => x.replace(/\.html$/, ''));
    const KN = ['major', 'hi', 'weekly', 'act', 'pop', 'sub', 'supply', 'rate', 'budget', 'fav', 'cmp', 'school'];
    const pg = seg.includes('apt') ? 'apt' : seg.includes('pre') ? 'pre' : !seg.length || (seg.length === 1 && seg[0] === 'index') ? 'home'
      : seg[0] === 'blog' ? 'other' : seg.length === 1 && !location.pathname.endsWith('/') ? (KN.includes(seg[0]) ? seg[0] : 'other') : 'region';
    let acc = 0, t0 = document.visibilityState === 'visible' ? Date.now() : 0, first = 1, cum = 0;   // cum: 이 화면 누적 초 (구간별 분포용)
    const flush = () => {
      if (t0) { acc += Date.now() - t0; t0 = 0; }
      const sec = Math.round(acc / 1000);
      if (sec < 1) return;
      acc = 0;
      const d = Math.min(sec, 1800); cum += d;
      try { navigator.sendBeacon(PUSH_API + '/dw', `${pg}|${d}|${first}|${cum}`); first = 0; } catch (e) {}
    };
    document.addEventListener('visibilitychange', () => { if (document.visibilityState === 'hidden') flush(); else t0 = Date.now(); });
    window.addEventListener('pagehide', flush);
  })();
  window.NDPRoot = ROOT;
  // ---- 오른쪽 위 ☰ 메뉴: 모든 페이지 같은 구성 (홈화면 + 홈 메뉴 순서)
  (() => {
    // 카드실거래: 홈에서 즐겨찾기한 지역(없으면 서울)의 실거래 카드형
    const cardHref = () => { let d = ''; try { d = localStorage.getItem('ndp_region_fav_dir') || ''; } catch (e) {} return `${/^[a-z-]+$/.test(d) ? d : 'seoul'}/index.html?v=card`; };
    const ITEMS = [["index.html", "<svg viewBox=\"0 0 60 44\" style=\"width:30px;height:22px\"><path d=\"M3 19 L17 5 L31 19 V41 H3 Z\" fill=\"#2c3563\" stroke=\"#2c3563\" stroke-width=\"4\" stroke-linejoin=\"round\"/><rect x=\"9\" y=\"22\" width=\"7\" height=\"7\" rx=\"1.5\" fill=\"#fff\"/><path d=\"M25 26 L40 12 L55 26 V41 H25 Z\" fill=\"#5f9a86\" stroke=\"#5f9a86\" stroke-width=\"4\" stroke-linejoin=\"round\"/><rect x=\"36\" y=\"27\" width=\"8\" height=\"8\" rx=\"1.5\" fill=\"#d7a77a\"/></svg>", "홈화면"], ["major.html", "<svg viewBox=\"0 0 32 32\"><rect x=\"6\" y=\"4.5\" width=\"20\" height=\"23\" rx=\"3.5\" fill=\"#dbe5ff\"/><rect x=\"6\" y=\"4.5\" width=\"20\" height=\"23\" rx=\"3.5\" fill=\"none\" stroke=\"#2754d6\" stroke-width=\"2.4\"/><path d=\"M11 11.5h10M11 16h10M11 20.5h6\" stroke=\"#2754d6\" stroke-width=\"2.4\" stroke-linecap=\"round\"/></svg>", "주요거래"], ["sub.html", "<svg viewBox=\"0 0 32 32\"><rect x=\"3\" y=\"6\" width=\"26\" height=\"22\" rx=\"4\" fill=\"#d9cffb\"/><path d=\"M3 10a4 4 0 0 1 4-4h18a4 4 0 0 1 4 4v3H3z\" fill=\"#7048e8\"/><path d=\"M9 3.5v5M23 3.5v5\" stroke=\"#7048e8\" stroke-width=\"2.4\" stroke-linecap=\"round\"/><path d=\"M10 21l6-5 6 5v5H10z\" fill=\"#7048e8\"/><rect x=\"14.5\" y=\"22\" width=\"3\" height=\"4\" fill=\"#fff\"/></svg>", "청약단지"], ["__card", "<svg viewBox=\"0 0 32 32\"><rect x=\"8\" y=\"4\" width=\"20\" height=\"14\" rx=\"3\" fill=\"#dbe5ff\"/><rect x=\"4\" y=\"11\" width=\"20\" height=\"15\" rx=\"3\" fill=\"#2754d6\"/><path d=\"M8 17h7M8 21h11\" stroke=\"#fff\" stroke-width=\"2\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/></svg>", "카드실거래"], ["hi.html", "<svg viewBox=\"0 0 32 32\"><rect x=\"5\" y=\"19\" width=\"5\" height=\"9\" rx=\"1.2\" fill=\"#fbd3c9\"/><rect x=\"13.5\" y=\"15\" width=\"5\" height=\"13\" rx=\"1.2\" fill=\"#f19a85\"/><rect x=\"22\" y=\"11\" width=\"5\" height=\"17\" rx=\"1.2\" fill=\"#e0472c\"/><path d=\"M19.5 8.5l1.5-5 2.5 3 1-3.5 1 3.5 2.5-3 1.5 5z\" fill=\"#f5b316\"/></svg>", "최고가"], ["pop.html", "<svg viewBox=\"7 4 18 25\"><path d=\"M8 11.5l2-6 4 3.5 2-4.5 2 4.5 4-3.5 2 6z\" fill=\"#f5b316\"/><rect x=\"8\" y=\"13\" width=\"16\" height=\"15\" rx=\"2\" fill=\"#2754d6\"/><path d=\"M12 17.5h2M18 17.5h2M12 22h2M18 22h2\" stroke=\"#fff\" stroke-width=\"1.9\" stroke-linecap=\"round\"/></svg>", "인기단지"], ["cmp.html", "<svg viewBox=\"0 0 32 32\"><path d=\"M2 17l5-4.5 5 4.5v9H2z\" fill=\"#2c3563\" stroke=\"#2c3563\" stroke-width=\"1.6\" stroke-linejoin=\"round\"/><rect x=\"4.6\" y=\"18.5\" width=\"3\" height=\"3\" rx=\".7\" fill=\"#fff\"/><path d=\"M12 17l5-4.5 5 4.5v9H12z\" fill=\"#5f9a86\" stroke=\"#5f9a86\" stroke-width=\"1.6\" stroke-linejoin=\"round\"/><rect x=\"15.4\" y=\"19.5\" width=\"3.4\" height=\"3.4\" rx=\".7\" fill=\"#d7a77a\"/><circle cx=\"21.5\" cy=\"9.5\" r=\"6.3\" fill=\"#fff\" fill-opacity=\".9\" stroke=\"#2c3563\" stroke-width=\"2.4\"/><path d=\"M26.2 14.2L30 18\" stroke=\"#2c3563\" stroke-width=\"2.8\" stroke-linecap=\"round\"/><path d=\"M18.5 9.5h6\" stroke=\"#e0472c\" stroke-width=\"2\" stroke-linecap=\"round\"/></svg>", "단지비교"], ["weekly.html", "<svg viewBox=\"0 0 32 32\"><rect x=\"4\" y=\"5\" width=\"11\" height=\"10\" rx=\"2.5\" fill=\"#f6c7bc\"/><rect x=\"17\" y=\"5\" width=\"11\" height=\"10\" rx=\"2.5\" fill=\"#e0472c\"/><rect x=\"4\" y=\"17\" width=\"11\" height=\"10\" rx=\"2.5\" fill=\"#2754d6\"/><rect x=\"17\" y=\"17\" width=\"11\" height=\"10\" rx=\"2.5\" fill=\"#c9d6f7\"/></svg>", "주간변동률"], ["budget.html", "<svg viewBox=\"0 0 32 32\"><path d=\"M4.5 15.5L16 6l11.5 9.5V28h-23z\" fill=\"#2f55d4\"/><path d=\"M2.8 16L16 5.2 29.2 16\" fill=\"none\" stroke=\"#2f55d4\" stroke-width=\"2.6\" stroke-linecap=\"round\" stroke-linejoin=\"round\"/><text x=\"15.6\" y=\"22.8\" text-anchor=\"middle\" font-family=\"Pretendard,sans-serif\" font-weight=\"900\" font-size=\"10\" fill=\"#fff\" >AI</text><path d=\"M26.5 1.8l1.2 2.9 2.9 1.2-2.9 1.2-1.2 2.9-1.2-2.9-2.9-1.2 2.9-1.2z\" fill=\"#f5b316\"/></svg>", "AI단지추천"], ["school.html", "<svg viewBox=\"2 4 28 24\"><path d=\"M16 7L3 13l13 6 13-6z\" fill=\"#2c3563\"/><path d=\"M8.5 16v5.5c0 1.8 3.4 3.5 7.5 3.5s7.5-1.7 7.5-3.5V16L16 19.5z\" fill=\"#3d4a85\"/><path d=\"M27 13.5v7\" stroke=\"#f5b316\" stroke-width=\"1.8\" stroke-linecap=\"round\"/><circle cx=\"27\" cy=\"21.5\" r=\"1.8\" fill=\"#f5b316\"/></svg>", "학군"], ["supply.html", "<svg viewBox=\"0 0 32 32\"><rect x=\"6\" y=\"4\" width=\"20\" height=\"24\" rx=\"2.5\" fill=\"#2754d6\"/><rect x=\"9.5\" y=\"8\" width=\"3\" height=\"3\" rx=\".6\" fill=\"#f5b316\"/><rect x=\"14.5\" y=\"8\" width=\"3\" height=\"3\" rx=\".6\" fill=\"#fff\"/><rect x=\"19.5\" y=\"8\" width=\"3\" height=\"3\" rx=\".6\" fill=\"#f5b316\"/><rect x=\"9.5\" y=\"13\" width=\"3\" height=\"3\" rx=\".6\" fill=\"#fff\"/><rect x=\"14.5\" y=\"13\" width=\"3\" height=\"3\" rx=\".6\" fill=\"#f5b316\"/><rect x=\"19.5\" y=\"13\" width=\"3\" height=\"3\" rx=\".6\" fill=\"#f5b316\"/><rect x=\"9.5\" y=\"18\" width=\"3\" height=\"3\" rx=\".6\" fill=\"#f5b316\"/><rect x=\"14.5\" y=\"18\" width=\"3\" height=\"3\" rx=\".6\" fill=\"#fff\"/><rect x=\"19.5\" y=\"18\" width=\"3\" height=\"3\" rx=\".6\" fill=\"#fff\"/><rect x=\"13.5\" y=\"22.5\" width=\"5\" height=\"5.5\" rx=\"1\" fill=\"#fff\"/></svg>", "입주·미분양"], ["act.html", "<svg viewBox=\"0 0 32 32\"><path d=\"M4 22a12 12 0 0 1 24 0\" fill=\"none\" stroke=\"#e7ebf1\" stroke-width=\"5\" stroke-linecap=\"round\"/><path d=\"M4 22a12 12 0 0 1 6-10.4\" fill=\"none\" stroke=\"#2754d6\" stroke-width=\"5\" stroke-linecap=\"round\"/><path d=\"M10 11.6A12 12 0 0 1 22 11.6\" fill=\"none\" stroke=\"#f5b316\" stroke-width=\"5\"/><path d=\"M22 11.6A12 12 0 0 1 28 22\" fill=\"none\" stroke=\"#e0472c\" stroke-width=\"5\" stroke-linecap=\"round\"/><path d=\"M16 22l6.5-7\" stroke=\"#2c3563\" stroke-width=\"2.6\" stroke-linecap=\"round\"/><circle cx=\"16\" cy=\"22\" r=\"2.8\" fill=\"#2c3563\"/></svg>", "거래활발도"], ["rate.html", "<svg viewBox=\"0 0 32 32\"><path d=\"M3 12L16 5l13 7z\" fill=\"#2754d6\"/><rect x=\"6\" y=\"14\" width=\"3\" height=\"10\" rx=\".8\" fill=\"#7c9bec\"/><rect x=\"11.5\" y=\"14\" width=\"3\" height=\"10\" rx=\".8\" fill=\"#7c9bec\"/><rect x=\"17.5\" y=\"14\" width=\"3\" height=\"10\" rx=\".8\" fill=\"#7c9bec\"/><rect x=\"23\" y=\"14\" width=\"3\" height=\"10\" rx=\".8\" fill=\"#7c9bec\"/><rect x=\"3\" y=\"25\" width=\"26\" height=\"3\" rx=\"1\" fill=\"#2c3563\"/><circle cx=\"16\" cy=\"9.5\" r=\"1.6\" fill=\"#f5b316\"/></svg>", "금리"]];
    // 홈화면 아래에 지도 (웹·앱 모두)
    { ITEMS.splice(1, 0, ["map.html", "<svg viewBox=\"0 0 32 32\"><path d=\"M16 2.5c-5.6 0-9.8 4.2-9.8 9.6 0 7.2 9.8 15.6 9.8 15.6s9.8-8.4 9.8-15.6c0-5.4-4.2-9.6-9.8-9.6z\" fill=\"#0f8a74\"/><path d=\"M10.6 12.6L16 8l5.4 4.6V18H10.6z\" fill=\"#fff\"/><rect x=\"14.6\" y=\"14\" width=\"2.8\" height=\"4\" fill=\"#0f8a74\"/></svg>", "지도"]); }
    const mcss = `.ndm-dim{position:fixed;inset:0;background:rgba(15,22,40,.45);z-index:63}.ndm-dim[hidden]{display:none}
.ndm{position:fixed;top:0;right:0;height:100%;width:min(320px,82vw);background:#fff;z-index:61;transform:translateX(100%);transition:transform .25s ease;box-shadow:-8px 0 30px rgba(20,30,60,.18);overflow:auto;z-index:64;font-family:Pretendard,'Apple SD Gothic Neo','Malgun Gothic',sans-serif}
.ndm.open{transform:none}
.ndm-top{display:flex;justify-content:space-between;align-items:center;padding:14px 14px 10px 24px;font-size:18px;color:#17202c}
.ndm-tb{display:inline-flex;align-items:center;gap:4px}.ndm-set{display:inline-flex;align-items:center;gap:5px;height:36px;padding:0 12px;border-radius:999px;border:1px solid #dfe5ea;color:#4a5566;font-size:14px;font-weight:700;text-decoration:none}.ndm-set svg{width:18px;height:18px}
.ndm-x{width:40px;height:40px;border:0;background:transparent;display:grid;place-items:center;cursor:pointer;color:#17202c}.ndm-x svg{width:24px;height:24px}
.ndm-list{border-top:1px solid #e6eaf0;padding:10px 14px 24px;display:grid;grid-template-columns:1fr 1fr;gap:6px}
.ndm-list .ndm-it{padding:9px 8px;gap:9px;font-size:15px;border-radius:12px;letter-spacing:-.3px}.ndm-list .ndm-it em{display:none}.ndm-list .ndm-it .l{white-space:nowrap}
.ndm-list .ndm-it.w{grid-column:1/-1;padding:9px 10px 9px 8px}.ndm-list .ndm-it.w em{display:inline}
.ndm-it{display:flex;align-items:center;gap:12px;padding:10px 24px;font-size:16px;font-weight:700;color:#17202c;text-decoration:none}.ndm-it:hover{background:#f4f6fa}
.ndm-it .l{flex:1}.ndm-it em{font-style:normal;font-size:13px;color:#8a94a3}
.ndm-ic{width:38px;height:38px;border-radius:12px;background:#f2f4f7;display:grid;place-items:center;flex:none}.ndm-ic svg{width:22px;height:22px}
.ndm-btns{display:inline-flex;align-items:center;gap:8px}
.ndm-acc{border-top:1px solid #e6eaf0;padding:12px 24px}.ndm-acc[hidden]{display:none}
.ndm-acc .kb,.ndm-acc .ab{display:flex;align-items:center;justify-content:center;gap:7px;width:100%;font:inherit;font-size:15px;font-weight:700;border:0;border-radius:12px;padding:12px;background:#FEE500;color:rgba(0,0,0,.85);cursor:pointer}
.ndm-acc .kb svg,.ndm-acc .ab svg,.ndm-acc .kd svg{width:16px;height:16px}.ndm-acc .lr{display:flex;gap:8px}.ndm-acc .lr button{flex:1;min-width:0;white-space:nowrap;padding:12px 6px;letter-spacing:-.3px}.ndm-acc .ab{background:#000;color:#fff}.ndm-acc .kd.ad{background:#000;color:#fff}.ndm-acc small{display:block;font-size:12px;color:#8a94a3;margin-top:7px;text-align:center}
.ndm-acc .on{display:flex;align-items:center;gap:9px;font-size:14.5px;font-weight:700;color:#17202c}.ndm-acc .on span{flex:1;min-width:0;white-space:nowrap;letter-spacing:-.4px;overflow:hidden;text-overflow:ellipsis}.ndm-acc .on:has(.del){gap:6px;font-size:13.5px}.ndm-acc .on:has(.del) .out{font-size:12.5px;padding:6px 10px;flex:none}.ndm-acc .on .del{font-size:11.5px;line-height:1.25;text-align:center}
.ndm-acc .kd{width:26px;height:26px;border-radius:50%;background:#FEE500;display:grid;place-items:center;flex:none}.ndm-acc .kd svg{width:13px;height:13px}
.ndm-acc .del{display:block;margin:0 2px 0 0;flex:none;font:inherit;font-size:12px;font-weight:600;border:0;background:none;color:#a3abb7;text-decoration:underline;cursor:pointer;padding:2px 0}.ndm-acc .out{font:inherit;font-size:13px;font-weight:700;border:1px solid #d6dce4;background:#fff;border-radius:999px;padding:6px 12px;color:#4a5566;cursor:pointer}
.ndm-st{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin:6px 24px 0;padding-top:14px;border-top:1px solid #e6eaf0}.ndm-st .st{display:flex;align-items:center;justify-content:center;gap:7px;height:46px;border-radius:12px;background:#111;color:#fff;text-decoration:none}
.ndm-st .st svg{width:21px;height:21px;flex:none}.ndm-st .st span{display:flex;flex-direction:column;line-height:1.1;text-align:left}.ndm-st .st small{font-size:9.5px;font-weight:600;opacity:.85}.ndm-st .st b{font-size:15px;font-weight:800;letter-spacing:-.2px}
.ndm-st .st.off{background:#fff;color:#4a5566;border:1px solid #dfe5ea}.ndm-st .st.off svg{opacity:.55}.ndm-st .st.off small{color:#e5484d;opacity:1;font-weight:800}
.ndm-st+.ndm-foot{border-top:0!important;margin-top:0}
.ndm-foot{border-top:1px solid #e6eaf0;margin:4px 24px 0;padding:14px 0 28px;display:flex;flex-wrap:wrap;gap:4px 12px;font-size:12px}
.ndm-foot a{color:#8a94a3;text-decoration:none}.ndm-foot a:hover{color:#4a5566}.ndm-foot span{width:100%;color:#a3abb7;font-size:11.5px;margin-top:4px}`;
    const st = document.createElement('style'); st.textContent = mcss; document.head.appendChild(st);
    const box = document.createElement('div');
    box.innerHTML = `<div class="ndm-dim" hidden></div><aside class="ndm" aria-hidden="true" aria-label="메뉴"><div class="ndm-top"><b>메뉴</b><span class="ndm-tb"><a class="ndm-set" href="${ROOT}settings.html" aria-label="설정"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="3"/><path d="M19.4 15a1.7 1.7 0 0 0 .3 1.8l.1.1a2 2 0 1 1-2.8 2.8l-.1-.1a1.7 1.7 0 0 0-1.8-.3 1.7 1.7 0 0 0-1 1.5V21a2 2 0 1 1-4 0v-.1a1.7 1.7 0 0 0-1.1-1.5 1.7 1.7 0 0 0-1.8.3l-.1.1a2 2 0 1 1-2.8-2.8l.1-.1a1.7 1.7 0 0 0 .3-1.8 1.7 1.7 0 0 0-1.5-1H3a2 2 0 1 1 0-4h.1a1.7 1.7 0 0 0 1.5-1.1 1.7 1.7 0 0 0-.3-1.8l-.1-.1a2 2 0 1 1 2.8-2.8l.1.1a1.7 1.7 0 0 0 1.8.3H9a1.7 1.7 0 0 0 1-1.5V3a2 2 0 1 1 4 0v.1a1.7 1.7 0 0 0 1 1.5 1.7 1.7 0 0 0 1.8-.3l.1-.1a2 2 0 1 1 2.8 2.8l-.1.1a1.7 1.7 0 0 0-.3 1.8V9a1.7 1.7 0 0 0 1.5 1H21a2 2 0 1 1 0 4h-.1a1.7 1.7 0 0 0-1.5 1z"/></svg><span>설정</span></a><button class="ndm-x" type="button" aria-label="닫기"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg></button></span></div><div class="ndm-acc" hidden></div>`
      + `<div class="ndm-list">${ITEMS.map(([h, ic, l]) => `<a class="ndm-it${h === 'index.html' || h === 'map.html' ? ' w' : ''}" href="${ROOT}${h === '__card' ? cardHref() : h}"${h === '__card' ? ' data-card="1"' : ''}><span class="ndm-ic">${ic}</span><span class="l">${l}</span><em>›</em></a>`).join('')}</div>`
      + (window.Capacitor && Capacitor.isNativePlatform && Capacitor.isNativePlatform() ? '' : `<div class="ndm-st"><a class="st" href="https://apps.apple.com/kr/app/%EC%98%86%EC%A7%91%EC%96%BC%EB%A7%88/id6846661219" target="_blank" rel="noopener" aria-label="App Store에서 옆집얼마 받기"><svg viewBox="0 0 24 24" aria-hidden="true"><path fill="currentColor" d="M16.37 12.6c-.02-2.3 1.88-3.4 1.96-3.46-1.07-1.56-2.73-1.78-3.32-1.8-1.41-.14-2.76.83-3.48.83-.72 0-1.82-.81-3-.79-1.54.02-2.96.9-3.76 2.28-1.6 2.78-.41 6.9 1.15 9.16.76 1.1 1.67 2.34 2.86 2.3 1.15-.05 1.58-.74 2.97-.74 1.39 0 1.78.74 2.99.72 1.24-.02 2.02-1.12 2.77-2.23.87-1.28 1.23-2.52 1.25-2.58-.03-.01-2.4-.92-2.42-3.66zM14.1 5.86c.63-.77 1.06-1.83.94-2.9-.91.04-2.02.61-2.67 1.37-.58.67-1.1 1.76-.96 2.8 1.02.08 2.06-.52 2.69-1.27z"/></svg><span><small>Download on the</small><b>App Store</b></span></a><a class="st" href="https://play.google.com/apps/testing/com.nextdoorprice.app" data-gp target="_blank" rel="noopener" aria-label="Google Play 테스트 버전 받기"><svg viewBox="0 0 24 24" aria-hidden="true"><path fill="#34a853" d="M3.6 2.3c-.2.2-.3.6-.3 1v17.4c0 .4.1.8.3 1l9.7-9.7z"/><path fill="#fbbc04" d="M16.5 15.2 13.3 12l3.2-3.2 3.8 2.2c1.1.6 1.1 1.6 0 2.2z"/><path fill="#ea4335" d="M16.5 15.2 13.3 12l-9.7 9.7c.4.4 1 .4 1.7 0z"/><path fill="#4285f4" d="M16.5 8.8 5.3 2.3c-.7-.4-1.3-.4-1.7 0l9.7 9.7z"/></svg><span><small>테스트 버전 받기</small><b>Google Play</b></span></a></div>`)   // 앱 받기 (웹에서만 · 12.24)
      + `<div class="ndm-foot"><a href="${ROOT}privacy.html">개인정보처리방침</a><a href="${ROOT}terms.html">이용안내·저작권</a><a href="${ROOT}contact.html">문의하기</a><span>contact@nextdoorprice.com</span></div></aside>`;
    document.body.appendChild(box);
    box.addEventListener('click', e => { const a = e.target.closest('[data-card]'); if (a) a.href = ROOT + cardHref(); });
    const dim = box.querySelector('.ndm-dim'), dr = box.querySelector('.ndm');
    const acc = box.querySelector('.ndm-acc');
    const KS = '<svg viewBox="0 0 24 24"><path fill="#000" d="M12 3C6.5 3 2 6.6 2 11c0 2.8 1.9 5.3 4.7 6.7l-1 3.6c-.1.3.3.6.6.4l4.2-2.8c.5.1 1 .1 1.5.1 5.5 0 10-3.6 10-8S17.5 3 12 3z"/></svg>';
    const AS = '<svg viewBox="0 0 24 24"><path fill="currentColor" d="M16.4 12.6c0-2.6 2.1-3.8 2.2-3.9-1.2-1.8-3.1-2-3.7-2-1.6-.2-3.1.9-3.9.9-.8 0-2-.9-3.4-.9-1.7 0-3.3 1-4.2 2.6-1.8 3.1-.5 7.7 1.3 10.2.9 1.2 1.9 2.6 3.2 2.6 1.3-.1 1.8-.8 3.3-.8 1.6 0 2 .8 3.4.8 1.4 0 2.3-1.3 3.1-2.5 1-1.4 1.4-2.8 1.4-2.9 0 0-2.7-1-2.7-4.1zM13.9 4.9c.7-.9 1.2-2 1.1-3.2-1 0-2.3.7-3 1.6-.7.8-1.2 2-1.1 3.1 1.1.1 2.3-.6 3-1.5z"/></svg>';
    const paintAcc = async () => {   // 카카오·Apple 로그인 · 로그아웃 (로그인 안 했으면 항상 버튼 보임 — Apple 은 서버에 키가 있을 때만)
      acc.hidden = false;
      const ap = Cloud.prov() === 'apple';
      if (!Cloud.on()) await Cloud.ready();
      const html = Cloud.on()
        ? `<div class="on"><i class="kd${ap ? ' ad' : ''}">${ap ? AS : KS}</i><span>${ap ? 'Apple' : '카카오'} 로그인 중</span><button type="button" class="del" aria-label="계정 삭제">계정<br>삭제</button><button type="button" class="out">로그아웃</button></div>`   // 계정 삭제를 로그인 줄에 (12.24)
        : `<div class="lr"><button type="button" class="kb">${KS}카카오 로그인</button>${Cloud.has('apple') ? `<button type="button" class="ab">${AS}Apple 로그인</button>` : ''}</div><small>로그인해서 관심단지 소식을 챙겨보세요</small>`;
      [acc, document.getElementById('ndpAcc')].filter(Boolean).forEach(acc => {   // 메뉴 + 설정 화면 '계정' 칸(PC 는 메뉴가 없어서 · 12.30)
      acc.innerHTML = html;
      const b = acc.querySelector('.kb'), a = acc.querySelector('.ab'), o = acc.querySelector('.out');
      const go = p => async () => { if (await Cloud.ready()) Cloud.login(p); else { try { sessionStorage.removeItem('ndp_kok'); } catch (e) {} alert('로그인을 잠시 사용할 수 없어요. 잠시 뒤 다시 시도해 주세요.'); } };
      if (b) b.onclick = go('kakao');
      if (a) a.onclick = go('apple');
      const d = acc.querySelector('.del');   // 계정 삭제: 저장된 관심단지·조건을 지우고 로그아웃 (Apple 은 연결 해제까지) — 앱스토어 규정상 앱 안에서 바로 찾을 수 있게
      if (d) d.onclick = async () => { if (!confirm('계정을 삭제할까요?\n계정에 저장된 관심단지·조건이 모두 지워지고 로그아웃돼요. 되돌릴 수 없어요.')) return; await Cloud.wipe(); alert('계정을 삭제했어요.'); };
      if (o) o.onclick = async () => { if (!confirm('로그아웃할까요? 관심단지는 계정에 남아 있고, 다시 로그인하면 볼 수 있어요.')) return; await Cloud.logout(); };
      });
    };
    window.addEventListener('ndpauth', paintAcc);
    paintAcc();
    window.openMenu = () => { paintAcc(); dim.hidden = false; dr.classList.add('open'); dr.setAttribute('aria-hidden', 'false'); };
    window.closeMenu = () => { dim.hidden = true; dr.classList.remove('open'); dr.setAttribute('aria-hidden', 'true'); };
    dim.onclick = window.closeMenu; box.querySelector('.ndm-x').onclick = window.closeMenu;
    document.addEventListener('keydown', e => { if (e.key === 'Escape') window.closeMenu(); });
    // 오른쪽 위 버튼 줄: 하위 페이지는 모두 🔍 단지 검색 · ★ 관심단지 · ☰ 메뉴 (홈은 ☰ 만 — 검색·즐겨찾기는 본문에 있음)
    const bar = document.querySelector('.topbar, .top');
    if (bar) {
      const isHome = !!document.querySelector('.srow');
      const ICON = {
        fav: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"><path d="M12 3.6l2.6 5.3 5.8.8-4.2 4.1 1 5.8-5.2-2.7-5.2 2.7 1-5.8-4.2-4.1 5.8-.8z"/></svg>',
        search: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg>',
        menu: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M4 6h16M4 12h16M4 18h16"/></svg>' };
      const old = [...bar.querySelectorAll('a, button')].filter(x => !x.closest('.brand, .homeb, .ptl, .tcrumb'));   // 로고·제목(?버튼)·경로 줄 링크는 그대로
      const cls = ((old[0] && old[0].className) || 'menu-btn').replace(/\bon\b/, '').trim();
      const holder = (old[0] && old[0].parentElement !== bar) ? old[0].parentElement : null;
      old.forEach(x => x.remove());
      const mk = (k) => {
        const e = document.createElement(k === 'fav' ? 'a' : 'button');
        e.className = cls; e.innerHTML = ICON[k];
        e.querySelector('svg').classList.add('ic');
        if (k === 'fav') { e.href = ROOT + 'fav.html'; e.setAttribute('aria-label', '관심단지'); if (/\/fav\.html/.test(location.pathname)) e.classList.add('on'); }
        else { e.type = 'button'; e.setAttribute('aria-label', k === 'menu' ? '메뉴' : '단지 검색'); e.onclick = () => (k === 'menu' ? window.openMenu() : window.openSearch && window.openSearch()); }
        return e;
      };
      const box = holder || (() => { const w = document.createElement('span'); w.className = 'ndm-btns'; bar.appendChild(w); return w; })();
      (isHome ? ['menu'] : ['search', 'fav', 'menu']).forEach(k => box.appendChild(mk(k)));
      if (!holder) box.style.display = 'inline-flex';
    }
  })();
  // 단지·분양권 페이지의 별 버튼 (data-fav='[이름, 위치, 주소]')
  document.querySelectorAll('[data-fav]').forEach(b => {
    const it = JSON.parse(b.dataset.fav);
    const paint = () => { const on = Fav.has(it[2]); b.classList.toggle('on', on); b.setAttribute('aria-pressed', on); b.setAttribute('aria-label', on ? '관심단지 해제' : '관심단지 추가'); };
    b.onclick = () => { const was = Fav.has(it[2]); Fav.toggle(it); paint(); Fav.say(was, Fav.has(it[2])); };
    window.addEventListener('ndpfav', paint);   // 예전 분양권 주소가 새 단지 주소로 바뀌었을 때
    paint();
  });
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  const wrap = document.createElement('div');
  wrap.innerHTML = `<div class="sdim" hidden></div><div class="ssheet" role="dialog" aria-label="단지 검색"><div class="grab"></div><div class="srow">
<button class="sback" type="button" aria-label="뒤로"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round"><path d="M15 5l-7 7 7 7"/></svg></button>
<div class="sbox"><input placeholder="단지명 초성으로 검색" autocomplete="off" enterkeyhint="search" aria-label="단지명"><button class="sclr" type="button" aria-label="지우기" hidden>×</button></div>
<button class="sgo" type="button" aria-label="검색"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg></button>
</div><div class="sres"></div></div>`;
  document.body.appendChild(wrap);
  const dim = wrap.querySelector('.sdim'), sheet = wrap.querySelector('.ssheet'), inp = wrap.querySelector('input'),
    clr = wrap.querySelector('.sclr'), res = wrap.querySelector('.sres');
  let LIST = null, hits = [];
  // 영문·한글 브랜드 표기를 하나로 (SK뷰 = 에스케이뷰, e편한세상 = 이편한세상 …) — 단지명·검색어 모두에 적용
  const ALIAS = [['에스케이', 'sk'], ['이편한', 'e편한'], ['아이파크', 'ipark'], ['지에스', 'gs'], ['엘에이치', 'lh'], ['케이씨씨', 'kcc'],
    ['더샵', 'thesharp'], ['자이', 'xi'], ['힐스테이트', 'hillstate'], ['힐스', 'hills'], ['푸르지오', 'prugio'], ['래미안', 'raemian'],
    ['롯데캐슬', 'lottecastle'], ['뷰', 'view'], ['파크', 'park'], ['시티', 'city'], ['타워', 'tower'],
    ['캐슬', 'castle'], ['센트럴', 'central'], ['팰리스', 'palace'], ['하이츠', 'heights'], ['리버', 'river'], ['포레스트', 'forest'], ['스퀘어', 'square'], ['스카이', 'sky']];
  const norm = s => {
    let t = s.replace(/[\s()\-·.,_]/g, '').toLowerCase();
    for (const [ko, en] of ALIAS) t = t.split(en).join(ko);
    return t;
  };
  // 초성 검색: 'ㄹㅁㅇ' → 래미안, 'ㅎㅅ테이트' 처럼 초성·글자 섞어도 됨
  const CHO = 'ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ';
  const cho = t => [...t].map(c => { const k = c.charCodeAt(0) - 0xAC00; return k >= 0 && k < 11172 ? CHO[Math.floor(k / 588)] : c; }).join('');
  const isCho = c => CHO.includes(c);
  const hasCho = q => [...q].some(isCho);
  // LIST 한 줄: [이름, 위치, 주소, 거래수, 이름(정규화), 이름 초성(필요할 때), 별칭+동이름붙인 이름(정규화, '|'로 이음), 별칭 원문, 별칭 초성]
  function choAt(a, q, al) {   // 단지명(al: 별칭)(정규화)에서 q가 맞는 첫 위치 (-1: 없음)
    const n = al ? a[6] : a[4], c = al ? (a[8] || (a[8] = cho(n))) : (a[5] || (a[5] = cho(n))), Q = [...q];
    for (let i = 0; i + Q.length <= n.length; i++) {
      let ok = true;
      for (let j = 0; j < Q.length && ok; j++) ok = isCho(Q[j]) ? c[i + j] === Q[j] : n[i + j] === Q[j];
      if (ok) return i;
    }
    return -1;
  }
  const esc = s => s.replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const getRecent = () => { try { return JSON.parse(localStorage.getItem(KEY)) || []; } catch (e) { return []; } };
  const setRecent = a => { try { localStorage.setItem(KEY, JSON.stringify(a.slice(0, 20))); } catch (e) {} };
  function load() {
    if (LIST) return Promise.resolve(LIST);
    // search.json 줄: [이름, 위치, 주소, 거래수, (별칭 'a|b')] — 별칭 = 국토부·K-apt 이름 등 (예: 주공아파트 5단지 ↔ 잠실5단지)
    // 별칭 칸에 '동 이름 + 단지명'도 더함 (잠실동 '주공5단지' → 잠실주공5단지 · 잠실동주공5단지) — '리'·한 글자 지명, 분양권('서울 강남구 · 분양권')은 빼고
    const dongAl = a => {
      const d = a[1].includes('·') ? '' : a[1].split(' ').pop() || '', st = /리$/.test(d) ? '' : d.replace(/(\d*동|\d*가|읍|면)$/, '');
      return (d ? d + a[0] : '') + (st.length >= 2 && st !== d ? '|' + st + a[0] : '');
    };
    return fetch(ROOT + 'search.json').then(r => r.json()).then(j => (LIST = j.map(a => [a[0], a[1], a[2], a[3], norm(a[0]), null, norm((a[4] ? a[4] + '|' : '') + dongAl(a)), a[4] || '', null])))
      .catch(() => (LIST = []));
  }
  function aliasOf(a, q) {   // 별칭으로만 찾은 단지: 어느 별칭이 맞았는지 (목록 아래 작은 글씨로)
    const xs = a[7] ? a[7].split('|') : [];   // 동 이름으로 맞은 거면 '' (위치 칸에 이미 보임)
    return xs.find(x => hasCho(q) ? choAt([0, 0, 0, 0, '', '', norm(x)], q, true) >= 0 : norm(x).includes(q)) || '';
  }
  function hl(name, q) {
    const i = name.indexOf(q);
    return i < 0 ? esc(name) : esc(name.slice(0, i)) + '<u>' + esc(q) + '</u>' + esc(name.slice(i + q.length));
  }
  let shown = null;                        // 지금 목록을 그린 검색어 — 같은 글자면 다시 그리지 않음 (한글 입력 확정·키보드 내려갈 때 input 이 또 와서 목록이 바뀌는 사이 누른 줄이 엇갈리던 것)
  function render() {
    const raw = inp.value.trim(), q = norm(raw);
    clr.hidden = !inp.value;
    if (q && LIST && q === shown) return;
    shown = q && LIST ? q : null;
    if (!q) {
      const r = getRecent();
      res.innerHTML = r.length
        ? '<div class="srh">최근 검색<button type="button" data-clear>전체 삭제</button></div>' +
          '<div class="srg">' + r.slice(0, 16).map((a, i) => `<div class="si" data-r="${i}"><span class="t"><b>${esc(a[0])}</b><small>${esc(a[1])}</small></span><button class="del" type="button" data-del="${i}" aria-label="삭제">×</button></div>`).join('') + '</div>'
        : '<div class="empty2">단지명을 입력하세요<br><small>전국 아파트 단지 · 초성으로도 찾을 수 있어요 (예: ㄹㅁㅇ)</small></div>';
      return;
    }
    if (!LIST) { res.innerHTML = '<div class="empty2">불러오는 중…</div>'; load().then(render); return; }
    // 순위: 이름 첫머리 → 이름 중간 → 별칭(국토부·K-apt 이름)만 맞음 → 앞뒤 바꿔 맞음(르엘청담 → 청담르엘), 같으면 거래 많은 순
    const tk = raw.split(/\s+/).map(norm).filter(Boolean), swp = hasCho(q) ? [] : tk.length > 1 ? [tk]   // 띄어 쓴 낱말은 순서 상관없이 다 들어 있으면
      : q.length >= 4 ? Array.from({ length: q.length - 3 }, (_, i) => [q.slice(i + 2), q.slice(0, i + 2)]) : [];   // 붙여 쓴 4자 이상: 두 토막(각 2자 이상)으로 나눠 앞뒤 바꾼 것
    const rank = hasCho(q)
      ? a => { const i = choAt(a, q); return i === 0 ? 0 : i > 0 ? 1 : a[6] && choAt(a, q, true) >= 0 ? 2 : -1; }
      : a => a[4].startsWith(q) ? 0 : a[4].includes(q) ? 1 : a[6] && a[6].includes(q) ? 2 : swp.length && swp.some(ps => ps.every(p => a[4].includes(p)) || (a[6] && ps.every(p => a[6].includes(p)))) ? 3 : -1;
    // 이름이 숫자만 다른 단지(상계주공1(고층)·2단지·…·16단지)는 묶어서 번호 순으로 — 괄호·'단지'·'차'는 무시, 묶음끼리는 거래 많은 순
    hits = LIST.map(a => [a, rank(a)]).filter(x => x[1] >= 0);
    const gk = x => x[1] + '|' + x[0][0].replace(/\([^)]*\)|단지|차/g, '').replace(/\d+/g, '#'), best = {};
    hits.forEach(x => { const g = gk(x); best[g] = Math.max(best[g] || 0, x[0][3]); });
    const nums = x => (x[0][0].match(/\d+/g) || []).map(Number);
    const byNum = (x, y) => { const p = nums(x), q = nums(y); for (let i = 0; i < Math.min(p.length, q.length); i++) if (p[i] !== q[i]) return p[i] - q[i]; return p.length - q.length; };
    hits = hits.sort((x, y) => { const gx = gk(x), gy = gk(y);
      return (x[1] - y[1]) || (best[gy] - best[gx]) || (gx < gy ? -1 : gx > gy ? 1 : 0) || byNum(x, y) || y[0][3] - x[0][3]; }).slice(0, 60);
    const via = hits.map(x => x[1] === 2 ? aliasOf(x[0], q) : '');
    hits = hits.map(x => x[0]);
    res.innerHTML = hits.length
      ? hits.map((a, i) => `<div class="si" data-h="${i}"><span class="ic">${HOME}</span><span class="t"><b>${hl(a[0], raw)}</b><small>${esc(a[1])}${via[i] ? ' · ' + hl(via[i], raw) : ''}</small></span></div>`).join('')
      : `<div class="empty2">'${esc(raw)}' 검색 결과가 없습니다<br><small>단지명 일부나 초성으로 다시 검색해 보세요</small></div>`;
  }
  let pickFn = null;                       // 관심단지 추가 모드: 결과를 누르면 이동 대신 추가
  function go(a) {
    if (pickFn) { const f = pickFn; close(); f([a[0], a[1], a[2]]); return; }
    setRecent([[a[0], a[1], a[2]], ...getRecent().filter(x => x[2] !== a[2])]);
    if (window.ndpSearchPick && window.ndpSearchPick(ROOT + a[2], a)) { close(); return; }   // 지도: 페이지 이동 대신 지도 안에서 그 단지로
    location.href = ROOT + a[2];
  }
  // 처음 손가락이 닿은 항목 기억 — 아이폰은 누르는 순간 키보드가 내려가며 목록이 밀려, click 이 그 아래 다른 단지에 떨어짐
  // 손가락이 닿은 순간의 단지(줄이 아니라 단지 자체)를 기억 — 그 사이 목록이 다시 그려져도 누른 단지로 감
  let downT = null, downA = null, downAt = 0;
  res.addEventListener('pointerdown', e => { downT = e.target.closest('[data-clear],[data-del],[data-r],[data-h]'); downA = downT && downT.dataset.h !== undefined ? hits[+downT.dataset.h] : null; downAt = Date.now(); }, { passive: true });
  res.addEventListener('click', e => {
    const hit = e.target.closest('[data-clear],[data-del],[data-r],[data-h]');
    const fresh = Date.now() - downAt < 1500, a = fresh ? downA : null;
    const t = downT && fresh && (res.contains(downT) || a) ? downT : hit;
    downT = null; downA = null;
    if (!t) return;
    if (a && t.dataset.h !== undefined) { go(a); return; }
    if (t.dataset.clear !== undefined) { setRecent([]); render(); }
    else if (t.dataset.del !== undefined) { e.stopPropagation(); const r = getRecent(); r.splice(+t.dataset.del, 1); setRecent(r); render(); }
    else if (t.dataset.r !== undefined) go(getRecent()[+t.dataset.r]);
    else go(hits[+t.dataset.h]);
  });
  const PH = '단지명 초성으로 검색', sbox = wrap.querySelector('.sbox'), srow = wrap.querySelector('.srow');
  let tf = null, tfW = 0;   // 위에서 연 검색칸 · 접힐 때 돌아갈 너비 (돋보기 버튼 크기)
  function close() {
    dim.hidden = true; sheet.classList.remove('open'); inp.blur(); pickFn = null; inp.placeholder = PH;
    if (sheet.classList.contains('pct')) { try { window.parent.NDPPC.sopen(window, false); } catch (e) {} setTimeout(() => { if (!sheet.classList.contains('open')) { sheet.classList.remove('pct'); dim.classList.remove('pct'); } }, 230); }
    if (tf) {   // 검색칸을 돋보기 자리로 접고 메뉴 이름 다시
      const f = tf; tf = null; f.classList.remove('on'); f.classList.add('off'); f.style.width = tfW + 'px'; document.documentElement.classList.remove('srch-on');
      setTimeout(() => { srow.insertBefore(sbox, srow.querySelector('.sgo')); f.remove(); sheet.classList.remove('top'); dim.classList.remove('top'); }, 340);
    }
  }
  const vis = el => { if (!el) return null; const r = el.getBoundingClientRect(); return r.width > 0 && r.height > 0 ? r : null; };
  function topRoom() {   // 위에서 열 수 있으면 머리 줄 자리 계산 (휴대폰 · PC 화면 안쪽은 빼고)
    try { if (window.parent !== window && window.parent.NDPPC) return null; } catch (e) {}
    if (innerWidth > 760) return null;
    const tb = [...document.querySelectorAll('.topbar,.wrap>.top')].find(x => { const r = vis(x); return r && r.bottom > 20 && r.top < 80; });
    if (!tb) return null;
    const R = tb.getBoundingClientRect(), hb = tb.querySelector(':scope>.homeb'), q = tb.querySelector('[aria-label="단지 검색"]');
    const lead = [hb, tb.querySelector(':scope>.brand:not(.brand-off)'), tb.querySelector(':scope>.ptl,:scope>.tcrumb')].map(vis).filter(Boolean);
    const L = hb && vis(hb) ? vis(hb).right + 8 : lead.length ? Math.min(...lead.map(r => r.left)) : R.left;
    const btns = [...tb.querySelectorAll('a,button')].filter(b => b !== q && b !== hb && !b.closest('.brand') && !b.closest('.tcrumb') && vis(b) && vis(b).left > L + 60);
    const qr = vis(q), Rr = btns.length ? Math.min(...btns.map(b => vis(b).left)) - 6 : qr ? qr.right : R.right;
    const ref = qr || (btns[0] && vis(btns[0])) || { top: R.top + 8, height: 40 };
    return { tb: R, L, R: Rr, top: ref.top, h: ref.height, w0: qr ? qr.width : 40 };
  }
  // 위로 연 검색: 뒤로(‹)를 누르면 페이지를 떠나지 않고 검색만 닫음
  document.addEventListener('click', e => { if (tf && e.target.closest && e.target.closest('.homeb')) { e.preventDefault(); e.stopPropagation(); close(); } }, true);
  const fitH = () => { if (!tf) return; const vv = window.visualViewport, H = vv ? vv.height + vv.offsetTop : innerHeight, t = parseFloat(document.documentElement.style.getPropertyValue('--sb')) || 0; sheet.style.setProperty('--smh', Math.max(160, H - t - 14) + 'px'); };
  if (window.visualViewport) { visualViewport.addEventListener('resize', fitH); visualViewport.addEventListener('scroll', fitH); }
  window.openSearch = function (pick) {
    pickFn = typeof pick === 'function' ? pick : null;
    inp.placeholder = pickFn ? '추가할 단지명 검색' : PH;
    const T = !tf && topRoom();
    let P = null; try { P = window.parent !== window && window.parent.NDPPC; } catch (e) {}
    if (P && !T) { sheet.classList.add('pct'); dim.classList.add('pct'); try { P.sopen && P.sopen(window, true); } catch (e) {} }
    if (T) {   // 돋보기 자리에서 검색칸이 왼쪽으로 펼쳐짐 · 아래로 최근 검색
      document.documentElement.style.setProperty('--sb', Math.round(T.tb.bottom) + 'px');
      tf = document.createElement('div'); tf.className = 'stf';
      tf.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/></svg>';
      tfW = T.w0; tf.style.cssText = `top:${T.top}px;height:${T.h}px;right:${innerWidth - T.R}px;width:${tfW}px`;
      tf.appendChild(sbox); document.body.appendChild(tf);
      sheet.classList.add('top'); dim.classList.add('top'); document.documentElement.classList.add('srch-on');
      void tf.offsetWidth;   // 처음 너비를 먼저 그려야 펼쳐지는 움직임이 끊기지 않음
      tf.style.width = Math.max(tfW, T.R - T.L) + 'px'; tf.classList.add('on');
      fitH();
    }
    dim.hidden = false; sheet.classList.add('open'); inp.value = ''; shown = null; render(); load();
    try { inp.focus({ preventScroll: true }); } catch (e) {}
    setTimeout(() => inp.focus(), 250);
  };
  window.closeSearch = close;
  dim.onclick = close;
  wrap.querySelector('.sback').onclick = close;
  clr.onclick = () => { inp.value = ''; shown = null; render(); inp.focus(); };
  // 단지로 갔다가 뒤로 오면 예전 검색창이 빈 칸에 예전 목록으로 열려 있던 것 — 닫아 둠
  addEventListener('pageshow', e => { if (e.persisted && sheet.classList.contains('open')) close(); });
  const submit = () => { if (inp.value.trim() && hits.length) go(hits[0]); };
  wrap.querySelector('.sgo').onclick = submit;
  inp.addEventListener('input', render);
  inp.addEventListener('keydown', e => { if (e.key === 'Enter') submit(); if (e.key === 'Escape') close(); });
})();

// 맨 위로 버튼: 아래로 내려가 있다가 위로 스크롤하면 오른쪽 아래에 나타남. 모든 페이지 공용.
(function () {
  const st = document.createElement('style');
  st.textContent = `
.totop{position:fixed;right:16px;bottom:calc(20px + env(safe-area-inset-bottom));width:48px;height:48px;border-radius:14px;border:1px solid #d6dbe2;background:rgba(255,255,255,.92);-webkit-backdrop-filter:blur(6px);backdrop-filter:blur(6px);color:#5b6472;display:grid;place-items:center;padding:0;cursor:pointer;z-index:19;box-shadow:0 2px 10px rgba(20,30,60,.08);opacity:0;transform:translateY(12px);pointer-events:none;transition:opacity .2s,transform .2s,bottom .3s ease}
.totop.show{opacity:1;transform:none;pointer-events:auto}
.totop svg{width:24px;height:24px}
.totop.nav{bottom:calc(84px + env(safe-area-inset-bottom))}`;
  document.head.appendChild(st);
  const b = document.createElement('button');
  b.className = 'totop'; b.type = 'button'; b.setAttribute('aria-label', '맨 위로');
  b.innerHTML = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round"><path d="M12 20V4"/><path d="M5 11l7-7 7 7"/></svg>';
  b.onclick = () => window.scrollTo({ top: 0, behavior: 'smooth' });
  const add = () => document.body.appendChild(b);
  document.body ? add() : document.addEventListener('DOMContentLoaded', add);
  let last = window.scrollY, hideT;
  window.addEventListener('scroll', () => {
    const y = window.scrollY, nav = document.getElementById('bnav');
    b.classList.toggle('nav', !!nav && !nav.classList.contains('hide'));   // 아래 탭 막대가 보이면 그 위로
    if (y < 300) b.classList.remove('show');
    else if (y < last - 4) b.classList.add('show');     // 위로 스크롤
    else if (y > last + 4) b.classList.remove('show');  // 아래로 스크롤
    if (Math.abs(y - last) > 4) last = y;
    clearTimeout(hideT); hideT = setTimeout(() => b.classList.remove('show'), 3000);   // 멈추고 3초 지나면 숨김
  }, { passive: true });
})();
// ---- 누르는 효과: 버튼·버튼처럼 생긴 링크를 누르면 96% 로 살짝 작아졌다가 부드럽게 돌아옴 (모든 페이지 공용)
//      transform 대신 scale 속성을 써서 원래 있던 위치·회전 효과와 겹치지 않음. '동작 줄이기' 설정이면 끔.
(function () {
  // 화면을 두 번 빠르게 눌러도 확대되지 않게
  { const st = document.createElement('style'); st.textContent = 'html{touch-action:manipulation}'; document.head.appendChild(st); }
  // 두 손가락으로 벌려 확대하는 것도 막음 — 사파리는 viewport user-scalable=no 를 무시해서 gesture 이벤트로 막음 (12.24)
  //   지도 페이지(map)는 지도 확대에 써야 해서 제외 · 크롬(안드로이드)은 viewport 설정으로 막힘
  if (!/\/map(\.html)?$/.test(location.pathname)) ['gesturestart', 'gesturechange'].forEach(t => document.addEventListener(t, e => e.preventDefault(), { passive: false }));
  if (!Element.prototype.animate || (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches)) return;
  // 버튼 · 버튼 모양 링크 · 눌러서 이동하는 카드(실거래 카드·목록 줄 [data-h], 상단 대시보드 [role=link]) · onclick 이 달린 상자
  const SEL = 'button, [role="button"], [role="link"], [onclick], .tcard[data-h], .r[data-h], input[type="button"], input[type="submit"], a[class], label[for], summary, select';
  const NO = '[data-nopress], .ndm, .ndm-dim, .aside > a, .sc .as > a';   // 메뉴 서랍·어두운 배경 자체는 제외 (안쪽 항목은 적용)
  // 카드 아래에 꽉 붙은 지도·매물 / 지도·청약홈 공고 버튼도 제외 — 작아지면 카드 가장자리와 떨어져 옆에 빈 공간이 보임 (대신 배경색이 진해짐)
  const DOWN = 140, UP = 300;   // 작아지는 시간 · 돌아오는 시간 (ms)
  let cur = null, downA = null, t0 = 0;
  const LIVE = new Set(), TIMERS = new Set();   // 진행 중인 효과 (다른 페이지로 갈 때 모두 정리)
  const track = a => { LIVE.add(a); a.addEventListener('cancel', () => LIVE.delete(a)); return a; };   // 다 작아진 뒤(finish)에도 크기가 남아 있으니 cancel 될 때만 목록에서 뺌
  const scaleOf = el => { const s = getComputedStyle(el).scale; return s && s !== 'none' ? s.split(' ')[0] : '1'; };
  document.addEventListener('pointerdown', e => {
    if (e.button > 0) return;
    const el = e.target.closest(SEL);
    if (!el || el.disabled || el.matches(NO) || el.getAttribute('aria-disabled') === 'true') return;
    release();
    cur = el;
    t0 = performance.now();
    downA = track(el.animate([{ scale: scaleOf(el) }, { scale: '0.96' }], { duration: DOWN, easing: 'cubic-bezier(.33,1,.68,1)', fill: 'forwards' }));
  }, { passive: true });
  function release(e) {
    if (!cur) return;
    const el = cur, a1 = downA;
    cur = downA = null;
    const back = () => {   // 지금 크기에서 원래 크기로 천천히 (끝에서 부드럽게 멈춤)
      const a2 = track(el.animate([{ scale: scaleOf(el) }, { scale: '1' }], { duration: UP, easing: 'cubic-bezier(.22,1,.36,1)', fill: 'forwards' }));
      a2.onfinish = () => { a1 && a1.cancel(); a2.cancel(); };
    };
    // 살짝 톡 누른 경우에도 작아지는 게 보이도록, 다 작아진 뒤에 돌아옴 (스크롤로 풀릴 땐 바로)
    const wait = e && e.type === 'pointerup' ? Math.max(0, DOWN - (performance.now() - t0)) : 0;
    if (wait) { const t = setTimeout(() => { TIMERS.delete(t); back(); }, wait); TIMERS.add(t); } else back();
  }
  ['pointerup', 'pointercancel', 'dragstart'].forEach(t => document.addEventListener(t, release, { passive: true }));
  window.addEventListener('scroll', release, { passive: true, capture: true });   // 누른 채로 스크롤하면 바로 돌아옴
  window.addEventListener('blur', release);
  // 카드를 눌러 다른 페이지로 갔다가 '뒤로'로 돌아오면, 브라우저가 그 순간 화면을 그대로 보관해 둬서
  // 작아진 채로 남거나 늦게 돌아오던 문제 → 페이지를 떠날 때·돌아올 때 효과를 모두 지워 원래 크기로
  const reset = () => { cur = downA = null; TIMERS.forEach(clearTimeout); TIMERS.clear(); [...LIVE].forEach(a => a.cancel());
    if (document.getAnimations) document.getAnimations().forEach(a => { const k = a.effect && a.effect.getKeyframes && a.effect.getKeyframes(); if (k && k.some(f => f.scale)) a.cancel(); }); };
  window.addEventListener('pagehide', reset);
  window.addEventListener('pageshow', reset);
  document.addEventListener('visibilitychange', () => { if (document.hidden) reset(); });
})();
// 세그먼트 버튼(회색 바탕 + 흰 선택칸): 선택칸이 살짝 크게 떠 있고, 미끄러지듯 이동하며 한 번 커졌다 돌아옴
(function () {
  if (!window.MutationObserver) return;
  const st = document.createElement('style');
  st.textContent = '.sgs{isolation:isolate;touch-action:pan-y;-webkit-user-select:none;user-select:none}.sgs.sgdr>.sgth{transition:none}'
    + '.sgs>button{position:relative;z-index:1}.sgs>button.on{background:transparent!important;box-shadow:none!important}'
    + '.sgth{position:absolute;left:0;top:0;z-index:0;pointer-events:none;transition:transform .32s cubic-bezier(.3,.7,.2,1.15),width .32s cubic-bezier(.3,.7,.2,1),height .32s;will-change:transform}'
    + '.sgth>b{position:absolute;inset:0;border-radius:inherit;background:#fff;box-shadow:0 4px 12px rgba(20,30,60,.16),0 1px 2px rgba(20,30,60,.08);transition:transform .16s ease-out}.sgmv>.sgth>b{transform:scale(1.07)}'
    + '@media (prefers-reduced-motion:reduce){.sgth,.sgth>b{transition:none}.sgmv>.sgth>b{transform:none}}';
  document.head.appendChild(st);
  const segs = new Set();
  const white = c => /^rgba?\(255, 255, 255(, 1)?\)$/.test(c);
  function scan() {
    document.querySelectorAll('button.on').forEach(b => {
      const p = b.parentElement;
      if (!p || segs.has(p) || p.id === 'fl' || p.querySelectorAll(':scope>button').length < 2) return;   // 지도 필터 줄(여러 개 켜짐)은 제외
      const cs = getComputedStyle(b);
      if (!white(cs.backgroundColor) || white(getComputedStyle(p).backgroundColor)) return;
      const th = document.createElement('i');
      th.className = 'sgth'; th.setAttribute('aria-hidden', 'true'); th.innerHTML = '<b></b>';
      th.style.borderRadius = (parseFloat(cs.borderTopLeftRadius) || 8) + 2 + 'px';   // 선택칸이 버튼보다 3px씩 커서 살짝 떠 보임
      if (getComputedStyle(p).position === 'static') p.style.position = 'relative';   // sticky 등은 유지
          p.classList.add('sgs'); p.insertBefore(th, p.firstChild); p._th = th; segs.add(p);
    });
  }
  // 회색 바탕이 ::before 로 그려진 경우(단지 탭) 바탕 안쪽 여백보다 크게 키우지 않음
  function gap(p, b) {
    const bf = getComputedStyle(p, '::before');
    if (bf.content === 'none' || bf.position !== 'absolute') return 3;
    const room = Math.min(b.offsetLeft - (parseFloat(bf.left) || 0), b.offsetTop - (parseFloat(bf.top) || 0));
    return Math.max(0, Math.min(3, room - 2));
  }
  function place() {
    segs.forEach(p => {
      if (!p.isConnected) { segs.delete(p); return; }
      const th = p._th, b = p.querySelector(':scope>button.on');
      if (!b || !b.offsetWidth) { th.style.opacity = '0'; return; }
      const first = !th._ok || th.style.opacity === '0', g = gap(p, b), tf = `translate(${b.offsetLeft - g}px,${b.offsetTop - g}px)`;
      if (first) th.style.transition = 'none';
      else if (th._tf !== tf) { p.classList.add('sgmv'); clearTimeout(p._mv); p._mv = setTimeout(() => p.classList.remove('sgmv'), 170); }   // 이동할 때 살짝 커졌다 돌아옴
      th.style.opacity = '1';
      th.style.width = b.offsetWidth + g * 2 + 'px'; th.style.height = b.offsetHeight + g * 2 + 'px';
      th.style.transform = tf; th._tf = tf; th._g = g;
      if (first) { th.offsetWidth; th.style.transition = ''; th._ok = 1; }
    });
  }
  let q = 0;
  const run = () => { if (q) return; q = requestAnimationFrame(() => { q = 0; scan(); place(); }); };
  new MutationObserver(run).observe(document.body, { subtree: true, childList: true, attributes: true, attributeFilter: ['class', 'hidden'] });
  // 선택칸을 손가락으로 끌어 옮기기: 놓은 자리에서 가장 가까운 버튼이 선택됨
  let dr = null;
  document.addEventListener('pointerdown', e => {
    const p = e.target.closest && e.target.closest('.sgs');
    if (!p || !segs.has(p) || (e.pointerType === 'mouse' && e.button !== 0)) return;
    const on = p.querySelector(':scope>button.on'); if (!on) return;
    dr = { p, x0: e.clientX, y0: e.clientY, bx: on.offsetLeft - (p._th._g ?? 3), go: false, id: e.pointerId };
  }, { passive: true });
  document.addEventListener('pointermove', e => {
    if (!dr || e.pointerId !== dr.id) return;
    const dx = e.clientX - dr.x0, dy = e.clientY - dr.y0;
    if (!dr.go) {
      if (Math.abs(dy) > 10 && Math.abs(dy) > Math.abs(dx)) { dr = null; return; }   // 세로 스크롤
      if (Math.abs(dx) < 8) return;
      dr.go = true; dr.p.classList.add('sgdr');
      try { dr.p.setPointerCapture(e.pointerId); } catch (err) {}
    }
    const p = dr.p, th = p._th, bs = [...p.querySelectorAll(':scope>button')];
    const g = th._g ?? 3, lo = Math.min(...bs.map(b => b.offsetLeft)) - g, hi = Math.max(...bs.map(b => b.offsetLeft + b.offsetWidth)) + g - th.offsetWidth;
    const x = Math.max(lo, Math.min(hi, dr.bx + dx));
    dr.x = x; th.style.transform = th.style.transform.replace(/translate\(\s*[-\d.]+px/, `translate(${x}px`);
  });
  const end = e => {
    if (!dr || e.pointerId !== dr.id) return;
    const d = dr; dr = null;
    if (!d.go) return;
    d.p.classList.remove('sgdr');
    const th = d.p._th, c = d.x + th.offsetWidth / 2;
    let best = null, bd = 1e9;
    d.p.querySelectorAll(':scope>button').forEach(b => { const m = Math.abs(b.offsetLeft + b.offsetWidth / 2 - c); if (m < bd) { bd = m; best = b; } });
    d.p._nc = Date.now();   // 끌기 끝의 click 은 무시
    th._tf = '';
    if (best && !best.classList.contains('on')) best.click(); else run();
    d.p._nc = Date.now();
  };
  document.addEventListener('pointerup', end); document.addEventListener('pointercancel', end);
  document.addEventListener('click', e => {   // 끌기 직후 손을 뗀 자리 버튼의 click 막기 (끌어서 고른 버튼은 위에서 직접 누름)
    const p = e.target.closest && e.target.closest('.sgs');
    if (p && p._nc && Date.now() - p._nc < 60 && e.isTrusted) { e.stopPropagation(); e.preventDefault(); }
  }, true);
  addEventListener('resize', run); addEventListener('load', run);
  if (document.fonts && document.fonts.ready) document.fonts.ready.then(run);
  run();
})();

// 옆집얼마 iOS 앱(Capacitor) 안에서 열렸을 때만: 바깥 사이트(네이버 부동산·지도 등)는 앱 안 브라우저 창으로 열고 닫으면 앱으로 돌아옴
(function () {
  const C = window.Capacitor;
  if (!C || !C.isNativePlatform || !C.isNativePlatform()) return;
  document.documentElement.classList.add('ndp-app');
  // 저장하기: 앱(웹뷰)은 <a download> 내려받기를 못 함 → 아이폰 공유창으로 넘김 ('이미지 저장'·'파일에 저장')
  (function () {
    const N = navigator, sh0 = N.share && N.share.bind(N), BL = new Map(), oc = URL.createObjectURL.bind(URL), orv = URL.revokeObjectURL.bind(URL);
    URL.createObjectURL = o => { const u = oc(o); if (o instanceof Blob) BL.set(u, o); return u; };
    URL.revokeObjectURL = u => { setTimeout(() => BL.delete(u), 10000); orv(u); };
    const fromData = (h) => { const m = /^data:([^;,]+)?(;base64)?,(.*)$/s.exec(h); if (!m) return null; const raw = m[2] ? atob(m[3]) : decodeURIComponent(m[3]); const b = new Uint8Array(raw.length); for (let i = 0; i < raw.length; i++) b[i] = raw.charCodeAt(i); return new Blob([b], { type: m[1] || 'application/octet-stream' }); };
    let Q = null;
    const say = m => { try { if (window.Fav && Fav.toast) Fav.toast(m); } catch (_) {} };
    const grab = a => {
      if (!a || !a.hasAttribute || !a.hasAttribute('download')) return false;
      const h = a.href || '', b = BL.get(h) || (h.startsWith('data:') ? fromData(h) : null);
      if (!b) return false;
      const f = b instanceof File && b.name ? b : new File([b], a.download || b.name || 'nextdoorprice.png', { type: b.type || 'image/png' });
      if (!Q) { Q = []; queueMicrotask(() => { const fs = Q; Q = null;
        if (sh0 && (!N.canShare || N.canShare({ files: fs }))) sh0({ files: fs }).catch(e => { if (!e || e.name !== 'AbortError') say('저장하지 못했어요. 다시 눌러 주세요.'); });
        else say('이 화면에서는 저장할 수 없어요.'); }); }
      Q.push(f); return true;
    };
    const ck = HTMLAnchorElement.prototype.click;
    HTMLAnchorElement.prototype.click = function () { if (!grab(this)) ck.call(this); };   // a.click() 으로 내려받는 곳
    document.addEventListener('click', e => { const a = e.target && e.target.closest && e.target.closest('a[download]'); if (a && grab(a)) e.preventDefault(); }, true);   // 직접 누르는 내려받기 링크
  })();
  // 햅틱: 누를 수 있는 것(버튼·링크·탭·칩·카드·지도 마커 등)을 누르면 모두 살짝 '톡' — 글자·빈 곳은 안 함
  const H = C.Plugins && C.Plugins.Haptics;
  const TAP = 'button, a[href], [role="button"], [role="tab"], [role="link"], [role="switch"], [role="option"], summary, label, select, input[type="checkbox"], input[type="radio"], input[type="range"], .favb, .fbtn, [data-fav], [onclick]';
  const hapOn = () => { try { return localStorage.getItem('ndp_haptic') !== '0'; } catch (_) { return true; } };   // 설정 > 진동에서 끌 수 있음
  const tappable = t => { if (!t || !t.closest) return null; const b = t.closest(TAP); if (b) return b;
    for (let el = t, i = 0; el && el !== document.body && i < 6; el = el.parentElement, i++) { try { if (getComputedStyle(el).cursor === 'pointer') return el; } catch (_) { return null; } } return null; };   // 손가락 모양 커서 = 누를 수 있는 곳 (지도 마커·목록 줄 등)
  let hT = 0;   // 라벨을 누르면 안쪽 체크박스 클릭이 한 번 더 생김 → 한 번만
  if (H) document.addEventListener('click', e => { const b = tappable(e.target); if (b && !b.disabled && hapOn() && e.timeStamp - hT > 80 && (hT = e.timeStamp)) H.impact({ style: 'LIGHT' }).catch(() => {}); }, true);
  if (H) document.addEventListener('change', e => { if (e.target && e.target.tagName === 'SELECT' && hapOn()) H.impact({ style: 'LIGHT' }).catch(() => {}); }, true);   // 선택창에서 고를 때
  // 위젯: 관심지역(시도)을 앱 공용 저장소로 넘김
  try {
    const W = (C.Plugins && C.Plugins.WidgetBridge) || (C.registerPlugin ? C.registerPlugin('WidgetBridge') : null);
    let last = '';
    const sync = () => { try {
      const v = { region: localStorage.getItem('ndp_region_fav') || '', regionDir: localStorage.getItem('ndp_region_fav_dir') || '', fav: JSON.stringify(window.NDPFav ? NDPFav.get().filter(x => !x[2].startsWith('sub.html')).slice(0, 14) : []) }, k = JSON.stringify(v);
      if (W && k !== last) { last = k; W.set(v).catch(() => { last = ''; }); }
    } catch (_) {} };
    if (W) { sync(); addEventListener('storage', sync); addEventListener('pageshow', sync); addEventListener('ndpfavset', sync); addEventListener('ndprg', sync); document.addEventListener('visibilitychange', sync); }
  } catch (_) {}
  // 화면 모드(밝게·어둡게)에 맞춰 위쪽 상태 표시줄 글자색
  const SB = C.Plugins && C.Plugins.StatusBar;
  const sbar = () => { if (SB) SB.setStyle({ style: document.documentElement.classList.contains('dk') || window.NDP_SB_DARK ? 'DARK' : 'LIGHT' }).catch(() => {}); };   // NDP_SB_DARK: 어두운 전체 화면(AI단지추천 미리보기 등)이 떠 있는 동안 흰 글자
  window.ndpSbar = sbar; sbar(); addEventListener('ndptheme', sbar);
  // 아이콘 바로가기 '단지 검색'
  if (location.hash === '#search' && typeof window.openSearch === 'function') setTimeout(() => window.openSearch(), 300);
  const own = h => h === location.hostname || /(^|\.)nextdoorprice\.com$/.test(h) || /(^|\.)kakao\.com$/.test(h) || /^(appleid|idmsa)\.apple\.com$/.test(h) || /\.workers\.dev$/.test(h);
  document.addEventListener('click', e => {
    const a = e.target.closest && e.target.closest('a[href]');
    if (!a || e.defaultPrevented) return;
    let u; try { u = new URL(a.href, location.href); } catch (_) { return; }
    if (!/^https?:$/.test(u.protocol) || (own(u.hostname) && !u.pathname.startsWith('/pdf/'))) return;   // 모집공고문 PDF 는 앱 안 브라우저로 (닫기 버튼)
    const B = C.Plugins && C.Plugins.Browser;
    if (!B) return;
    e.preventDefault();
    B.open({ url: u.href });
  }, true);
})();
// 페이지 넘어갈 때 늦어지면(0.35초 넘게) 가운데에 옆집얼마 로고가 콩콩 (두 집이 번갈아 뜀) — 새 페이지가 뜨면 저절로 사라짐
(() => {
  const D = document; let T = 0, el = null;
  const css = '.ndp-ld{position:fixed;inset:0;z-index:2147483500;display:grid;place-items:center;pointer-events:none;background:rgba(238,241,244,.35);opacity:0;transition:opacity .18s}.ndp-ld.on{opacity:1}'
    + '.ndp-ld i{width:92px;height:92px;border-radius:26px;background:#fff;display:grid;place-items:center;box-shadow:0 8px 28px rgba(20,30,60,.16)}.ndp-ld svg{width:56px;height:42px;overflow:visible}'
    + '.ndp-ld .h1,.ndp-ld .h2{transform-box:fill-box;transform-origin:50% 100%;animation:ndphop 1.1s infinite cubic-bezier(.3,0,.4,1)}.ndp-ld .h2{animation-delay:.55s}'
    + '@keyframes ndphop{0%,100%{transform:translateY(0) scale(1.06,.94)}15%{transform:translateY(0) scale(1)}45%{transform:translateY(-12px) scale(.97,1.04)}75%{transform:translateY(0) scale(1)}}'
    + 'html.dk .ndp-ld{background:rgba(15,20,29,.35)}html.dk .ndp-ld i{background:#181f2c;box-shadow:0 8px 28px rgba(0,0,0,.4)}';
  const show = () => {
    if (!el) {
      const s = D.createElement('style'); s.textContent = css; D.head.appendChild(s);
      el = D.createElement('div'); el.className = 'ndp-ld'; el.setAttribute('aria-hidden', 'true');
      el.innerHTML = '<i><svg viewBox="0 0 60 44"><g class="h1"><path d="M3 19 L17 5 L31 19 V41 H3 Z" fill="#2c3563" stroke="#2c3563" stroke-width="4" stroke-linejoin="round"/><rect x="9" y="22" width="7" height="7" rx="1.5" fill="#fff"/></g><g class="h2"><path d="M25 26 L40 12 L55 26 V41 H25 Z" fill="#5f9a86" stroke="#5f9a86" stroke-width="4" stroke-linejoin="round"/><rect x="36" y="27" width="8" height="8" rx="1.5" fill="#d7a77a"/></g></svg></i>';
    }
    D.body.appendChild(el); requestAnimationFrame(() => el.classList.add('on'));
    T = setTimeout(hide0, 10000);   // 다운로드 등으로 페이지가 안 바뀌어도 남지 않게
  };
  const hide0 = () => { clearTimeout(T); T = 0; if (el) { el.classList.remove('on'); el.remove(); } };
  const arm0 = () => { if (T) return; T = setTimeout(show, 350); };
  let PL = null; try { if (window.parent !== window && window.parent.NDPLD) PL = window.parent.NDPLD; } catch (e) {}   // PC 화면 안쪽(지도·왼쪽 칸): 로고는 화면 전체 가운데에 (바깥 화면이 띄움)
  window.NDPLD = { arm: arm0, hide: hide0 };
  const arm = () => { if (PL) { try { PL.arm(); return; } catch (e) {} } arm0(); };
  const hide = () => { if (PL) { try { PL.hide(); return; } catch (e) {} } hide0(); };
  D.addEventListener('click', e => {
    if (e.defaultPrevented || e.button || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey) return;
    const a = e.target.closest && e.target.closest('a[href]'); if (!a || a.hasAttribute('download') || (a.target && a.target !== '_self')) return;
    let u; try { u = new URL(a.href, location.href); } catch (_) { return; }
    if (u.origin !== location.origin || (u.pathname === location.pathname && u.search === location.search)) return;   // 다른 사이트 · 같은 페이지 안 이동(#)은 제외
    setTimeout(() => { if (!e.defaultPrevented) arm(); }, 0);   // 다른 처리기가 막은 클릭(지도 패널 등)은 제외
  });
  window.addEventListener('beforeunload', arm);
  window.addEventListener('pagehide', hide);
  window.addEventListener('pageshow', e => { if (PL || e.persisted) hide(); });   // '뒤로'로 돌아왔을 때 남아 있지 않게 (PC 화면은 바깥 로고 끔) — 새로 연 페이지에선 끄지 않음: 지도처럼 처음부터 로고를 켜 둔 걸 지워 버리던 것
})();

// 저장·공유 전에 미리보기 창: 저장될 이미지를 먼저 보여 주고 [닫기 | 저장 · 공유] (실거래 카드형은 바로 — NDP_NOPV)
// 모든 페이지 공용: 이미지 파일을 공유(navigator.share)하거나 내려받기(<a download>) 하려는 순간을 가로채서 창을 띄움
(function () {
  const W = window, D = document, N = navigator;
  let pass = false;   // 창에서 '저장 · 공유'를 눌러 원래 동작을 할 때는 다시 가로채지 않음
  const skip = () => pass || W.NDP_NOPV;
  const dk = () => D.documentElement.classList.contains('dk');
  let st = null;
  const css = () => { if (st) return; st = D.createElement('style'); st.textContent = `
.ndpv-d{position:fixed;inset:0;z-index:2147483000;background:rgba(15,20,40,.55);-webkit-backdrop-filter:blur(2px);backdrop-filter:blur(2px);opacity:0;transition:opacity .18s}
.ndpv{position:fixed;left:10px;right:10px;bottom:calc(16px + env(safe-area-inset-bottom));max-width:520px;margin:0 auto;max-height:calc(100% - 70px - env(safe-area-inset-top));z-index:2147483001;background:#fff;border-radius:24px;display:flex;flex-direction:column;overflow:hidden;box-shadow:0 12px 40px rgba(0,0,0,.3);font-family:Pretendard,-apple-system,'Apple SD Gothic Neo',sans-serif;transform:translateY(24px);opacity:0;transition:transform .22s ease,opacity .18s}
.ndpv.on,.ndpv-d.on{opacity:1;transform:none}
.ndpv .hd{display:flex;align-items:baseline;justify-content:space-between;gap:10px;padding:16px 18px 10px}
.ndpv .hd b{font-size:17px;font-weight:800;color:#171c3b;flex:none}.ndpv .hd span{font-size:12.5px;color:#8a93a6;font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.ndpv .im{flex:0 1 auto;min-height:0;overflow:auto;-webkit-overflow-scrolling:touch;overscroll-behavior:contain;margin:0 14px;border-radius:14px;background:#eef1f4;padding:10px;border:1px solid #e3e7ee;display:flex;flex-direction:column;gap:10px}
.ndpv .im img{width:100%;display:block;border-radius:8px;box-shadow:0 2px 10px rgba(20,30,60,.12);-webkit-touch-callout:default;filter:none!important;opacity:1!important}
.ndpv .tip{position:static;pointer-events:auto;background:none;border-radius:0;white-space:normal;font-weight:400;line-height:normal;text-align:center;font-size:12.5px;color:#7a8396;padding:10px 12px 0}
.ndpv .bt{display:flex;gap:8px;padding:12px 14px 14px}
.ndpv .bt button{height:48px;border-radius:24px;border:0;font:inherit;font-size:15.5px;font-weight:800;cursor:pointer}
.ndpv .bt .x{flex:0 0 96px;background:#f0f2f6;color:#34404f}.ndpv .bt .s{flex:1;background:#171c3b;color:#fff}
.ndpv.dk{background:#1d2433}.ndpv.dk .hd b{color:#eef1f6}.ndpv.dk .im{background:#151b27;border-color:#2a3345}.ndpv.dk .bt .x{background:#2a3345;color:#d6dbe6}.ndpv.dk .bt .s{background:#eef1f6;color:#171c3b}`; D.head.appendChild(st); };
  const label = fs => fs.length > 1 ? `이미지 ${fs.length}장` : String(fs[0].name || '').replace(/\.png$/i, '').replace(/_/g, ' ').trim();
  let tipOK = null;   // 길게 눌러 사진에 저장: 웹(터치)은 됨 · 앱은 사진 저장 권한 문구가 있는 빌드 4부터
  const tip = () => {
    if (tipOK !== null) return Promise.resolve(tipOK);
    const C = W.Capacitor;
    if (C && C.isNativePlatform && C.isNativePlatform()) {
      const A = C.Plugins && C.Plugins.App;
      return (A && A.getInfo ? A.getInfo().then(i => +i.build >= 4, () => false) : Promise.resolve(false)).then(v => (tipOK = v));
    }
    return Promise.resolve(tipOK = !!(W.matchMedia && W.matchMedia('(pointer:coarse)').matches));
  };
  let open = false;
  const show = (files, go) => new Promise(res => {
    if (open) return res(false);
    open = true; css();
    const urls = files.map(f => URL.createObjectURL(f));
    const d = D.createElement('div'); d.className = 'ndpv-d';
    const s = D.createElement('div'); s.className = 'ndpv' + (dk() ? ' dk' : ''); s.setAttribute('role', 'dialog'); s.setAttribute('aria-modal', 'true'); s.setAttribute('aria-label', '이미지 미리보기');
    s.innerHTML = `<div class="hd"><b>이미지 미리보기</b><span></span></div><div class="im"></div><div class="tip" hidden>이미지를 길게 누르면 사진에 바로 저장돼요</div><div class="bt"><button type="button" class="x">닫기</button><button type="button" class="s">저장 · 공유</button></div>`;
    s.querySelector('.hd span').textContent = label(files);
    urls.forEach((u, i) => { const im = new Image(); im.src = u; im.alt = files[i].name || '저장할 이미지'; s.querySelector('.im').appendChild(im); });
    tip().then(v => { s.querySelector('.tip').hidden = !v; });
    D.body.appendChild(d); D.body.appendChild(s);
    requestAnimationFrame(() => { d.classList.add('on'); s.classList.add('on'); });
    const ov = D.documentElement.style.overflow; D.documentElement.style.overflow = 'hidden';
    const end = ok => {
      if (!open) return; open = false;
      D.documentElement.style.overflow = ov; d.remove(); s.remove(); D.removeEventListener('keydown', kd, true);
      setTimeout(() => urls.forEach(u => URL.revokeObjectURL(u)), 60000);
      res(ok);
    };
    const kd = e => { if (e.key === 'Escape') { e.preventDefault(); end(false); } };
    D.addEventListener('keydown', kd, true);
    d.onclick = () => end(false);
    s.querySelector('.x').onclick = () => end(false);
    s.querySelector('.s').onclick = () => { pass = true; try { go(); } finally { pass = false; } end(true); };   // 이 누름(터치)으로 바로 공유·저장
  });
  // 1) 이미지 공유
  const sh = N.share;
  if (sh) {
    const wrap = function (d) {
      if (skip() || !d || !d.files || !d.files.length) return sh.call(N, d);
      let r = null;
      return show([...d.files], () => { r = sh.call(N, d); }).then(ok => {
        if (!ok) throw new DOMException('미리보기에서 닫음', 'AbortError');
        return r;
      });
    };
    try { Object.defineProperty(N, 'share', { configurable: true, writable: true, value: wrap }); } catch (e) { try { N.share = wrap; } catch (_) {} }
  }
  // 2) 이미지 내려받기 (저장하기) — 같은 순간 여러 장이면 한 창에
  const blobs = new Map(), oc = URL.createObjectURL.bind(URL);
  URL.createObjectURL = o => { const u = oc(o); if (o instanceof Blob) blobs.set(u, o); return u; };
  const fromData = h => { const m = /^data:(image\/[^;,]+)(;base64)?,(.*)$/s.exec(h); if (!m) return null; try { const raw = m[2] ? atob(m[3]) : decodeURIComponent(m[3]), u = new Uint8Array(raw.length); for (let i = 0; i < raw.length; i++) u[i] = raw.charCodeAt(i); return new Blob([u], { type: m[1] }); } catch (_) { return null; } };
  const fileOf = a => { const b = blobs.get(a.href) || (a.href.startsWith('data:') ? fromData(a.href) : null); if (!b || !/^image\//.test(b.type || 'image/png')) return null; return b instanceof File && b.name ? b : new File([b], a.download || 'nextdoorprice.png', { type: b.type || 'image/png' }); };
  const ck = HTMLAnchorElement.prototype.click;
  let Q = null;
  const take = a => {
    if (skip() || !a.hasAttribute('download')) return false;
    const f = fileOf(a); if (!f) return false;
    if (!Q) { Q = []; queueMicrotask(() => { const q = Q; Q = null; show(q.map(x => x.f), () => q.forEach(x => { x.a.href = URL.createObjectURL(x.f); ck.call(x.a); })); }); }
    Q.push({ a, f }); return true;
  };
  HTMLAnchorElement.prototype.click = function () { if (!take(this)) ck.call(this); };
  W.addEventListener('click', e => {   // 화면에 있는 내려받기 링크를 직접 누를 때
    const a = e.target && e.target.closest && e.target.closest('a[download]');
    if (a && !skip() && e.isTrusted && take(a)) { e.preventDefault(); e.stopImmediatePropagation(); }
  }, true);
})();

// ---- 구글 플레이 '테스트 버전 받기' (비공개 테스트 · 12.31): 누르면 2단계 안내창 — ① 테스터 그룹 가입 ② 테스트 참여·설치
(function () {
  const D = document, GRP = 'https://groups.google.com/g/nextdoorprice_early', TST = 'https://play.google.com/apps/testing/com.nextdoorprice.app';
  let el = null;
  const close = () => { if (el) { el.remove(); el = null; } };
  const open = () => {
    close();
    if (!D.getElementById('ndgp-css')) {
      const st = D.createElement('style'); st.id = 'ndgp-css';
      st.textContent = '.ndgp{position:fixed;inset:0;z-index:2000;background:rgba(15,22,40,.45);display:flex;align-items:flex-end;justify-content:center}'
        + '.ndgp .sh{background:#fff;border-radius:22px 22px 0 0;padding:12px 20px calc(26px + env(safe-area-inset-bottom));width:100%;max-width:480px;box-sizing:border-box;color:#17202c;font-family:inherit}'
        + '.ndgp .gb{width:44px;height:5px;background:#d9dee6;border-radius:3px;margin:0 auto 16px}.ndgp h3{margin:0 0 4px;font-size:19px;font-weight:800}.ndgp p{margin:0 0 16px;color:#6b7686;font-size:13.5px;line-height:1.5}'
        + '.ndgp .sp{display:flex;gap:12px;align-items:center;padding:14px;border:1px solid #e3e7ee;border-radius:14px;margin-bottom:10px}.ndgp .n{width:28px;height:28px;border-radius:50%;background:#12a150;color:#fff;display:grid;place-items:center;font-weight:800;flex:none}'
        + '.ndgp .sp div{flex:1;min-width:0}.ndgp .sp b{display:block;font-size:15px}.ndgp .sp small{color:#6b7686;font-size:12.5px}'
        + '.ndgp .bt{flex:none;background:#17202c;color:#fff;border-radius:10px;padding:9px 12px;font-size:13.5px;font-weight:800;text-decoration:none}.ndgp .bt.g{background:#12a150}.ndgp .f{font-size:12px;color:#8b95a1;margin-top:8px}'
        + 'html.dk .ndgp .sh{background:#181f2c;color:#eef1f6}html.dk .ndgp .sp{border-color:#283141}html.dk .ndgp .bt{background:#eef1f6;color:#17202c}html.dk .ndgp .bt.g{background:#12a150;color:#fff}';
      D.head.appendChild(st);
    }
    el = D.createElement('div'); el.className = 'ndgp'; el.setAttribute('role', 'dialog'); el.setAttribute('aria-label', '안드로이드 테스트 버전 받기');
    el.innerHTML = '<div class="sh"><div class="gb"></div><h3>안드로이드 테스트 버전 받기</h3><p>정식 출시 전 테스트 버전이에요. 두 단계만 하면 플레이 스토어에서 바로 받을 수 있어요.</p>'
      + `<div class="sp"><span class="n">1</span><div><b>테스터 그룹 가입</b><small>구글 계정으로 '그룹 가입' 누르기</small></div><a class="bt" href="${GRP}" target="_blank" rel="noopener">가입하기</a></div>`
      + `<div class="sp"><span class="n">2</span><div><b>테스트 참여 · 설치</b><small>'테스터 되기' → 플레이 스토어에서 설치</small></div><a class="bt g" href="${TST}" target="_blank" rel="noopener">참여하기</a></div>`
      + '<div class="f">가입 후 반영까지 몇 분 걸릴 수 있어요 · 같은 구글 계정으로 해 주세요</div></div>';
    el.addEventListener('click', e => { if (e.target === el) close(); });
    D.body.appendChild(el);
  };
  D.addEventListener('click', e => { const a = e.target.closest && e.target.closest('[data-gp]'); if (!a) return; e.preventDefault(); e.stopPropagation(); open(); }, true);
  D.addEventListener('keydown', e => { if (e.key === 'Escape') close(); });
})();
