function ndEv(k) { try { navigator.sendBeacon('https://nextdoorprice-push.newreds22.workers.dev/ev', 'img|' + k); } catch (e) {} }   // 이미지 저장·공유 횟수 (개인정보 없음)
// 최고가 (기간·지역·평형별 단지 최고 거래 순위) — 홈 메뉴 페이지(hi.html)와 지역 페이지 '최고가' 탭 공용
// NDPHi(el, { root, sidos: [[이름, 시도]], s: 고정 시도, g: 고정 구·군, v })
(function () {
  const css = `
.hiw .sels2{display:flex;gap:6px;margin-bottom:8px}
.hiw .sels2{gap:4px}.hiw .sels2[hidden]{display:none}.hiw .h-ty>button{flex:1 1 0;padding:0}   /* 84·59·74·전체 알약: 한 줄을 4등분해 꽉 채움 */   /* 선택 상자는 팝업으로 옮겨져 빈 칸 — 탭 줄 아래 간격이 알약 아래보다 넓어 보이던 것 */
.hiw .sels2 select{flex:1 1 0;min-width:0;font:inherit;font-size:13px;font-weight:700;height:36px;border:1px solid #d6dbe2;border-radius:10px;padding:0 15px 0 3px;color:#17202c;text-overflow:ellipsis;white-space:nowrap;text-align:center;text-align-last:center;
  -webkit-appearance:none;appearance:none;background:#fff url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 10 6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%238a94a3' stroke-width='1.6' stroke-linecap='round'/%3E%3C/svg%3E") no-repeat right 5px center/8px 5px}
.hiw .sels2 .h-gu,.hiw .sels2 .h-dong{flex-grow:1.3}.hiw .sels2 .h-sido,.hiw .sels2 .h-yr{flex-grow:.8}
.hiw .sels2.five select{font-size:12.5px;padding:0 14px 0 2px;background-position:right 4px center}
.hiw .sels2 select[hidden]{display:none}
.hiw .sels2 .h-k{flex:none;width:62px;border:0;color:#fff;background-color:#2754d6;font-weight:800;padding:0 16px 0 3px;background-image:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 10 6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%23ffffff' stroke-width='1.6' stroke-linecap='round'/%3E%3C/svg%3E")}
.hiw .sels2 .h-k.j{background-color:#0f8a74}
.hiw .sels2.six{flex-wrap:wrap;row-gap:6px}.hiw .sels2.six select{flex:1 1 calc(33.3% - 4px);font-size:13px}.hiw .sels2.six .h-k{width:auto}   /* 6칸이면 3칸씩 두 줄 */   /* 매매(남색)·전세(초록)를 눈에 띄게 */
.hiw .seg{display:flex;background:#e2e6ec;border-radius:14px;padding:4px;margin-bottom:8px}
.hiw .seg button{flex:1;font:inherit;font-size:13.5px;font-weight:800;color:#4a5566;border:0;background:none;border-radius:10px;height:32px;padding:0;cursor:pointer}
.hiw .seg button.on{background:#fff;color:#17202c;box-shadow:0 1px 3px rgba(20,30,60,.12)}
.hiw .r{display:flex;align-items:center;gap:10px;padding:10px 2px;border-top:1px solid #f0f2f5;text-decoration:none;color:inherit}
.hiw .rk{width:24px;height:24px;border-radius:50%;background:#eef1f6;color:#4a5566;font-size:12.5px;font-weight:800;display:grid;place-items:center;flex:none}
.hiw .rk.t3{background:#e0472c;color:#fff}
.hiw .nm{flex:1;min-width:0}
.hiw .nm b{display:flex;align-items:center;gap:5px;font-size:15px;font-weight:800;white-space:nowrap;overflow:hidden}
.hiw .nm b span{overflow:hidden;text-overflow:ellipsis}
.hiw .nm small{display:block;font-size:12px;color:#8a94a3;font-weight:400;margin-top:1px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.hiw .pt{font-style:normal;font-size:11px;font-weight:800;color:#d12f62;background:#fde8ee;border-radius:6px;padding:1px 6px;flex:none}
.hiw .pr{text-align:right;flex:none}.hiw .pr b{display:block;font-size:16px;font-weight:800;color:#2754d6}.hiw .pr.j b{color:#0f6b5c}
.hiw .pr small{font-size:11.5px;color:#8a94a3;font-weight:400}.hiw .pr .ty{font-style:normal}
.hiw .empty{text-align:center;color:#8a94a3;font-size:14px;padding:34px 0;line-height:1.6;border-top:1px solid #f0f2f5}
.hiw .bd+.r{border-top:0}.hiw .bd{display:flex;align-items:baseline;gap:6px;margin:10px 0 0;padding:5px 11px 3px;line-height:15px;background:#f0f2fa;border-left:4px solid #2c3563;border-radius:4px 8px 8px 4px}.hiw .bd span{font-size:13px;font-weight:900;color:#2c3563}.hiw .bd em{font-style:normal;font-size:11.5px;color:#7a84a8;font-weight:600}html.dk .hiw .bd{background:#232c3f;border-left-color:#8a9ae0}html.dk .hiw .bd span{color:#c9d1ff}html.dk .hiw .bd em{color:#9aa3c4}.hiw .bd~.r{padding:8px 2px}   /* 가격대 머리글: 연한 바탕 + 왼쪽 남색 띠 · 묶음 안 줄 간격 조금 좁게 (12.29) */
.hiw .note{font-size:11.5px;color:#8a94a3;text-align:right;padding:6px 0 4px}
.hiw .h-sh{display:flex;justify-content:flex-end;padding:4px 0 6px}
.hiw .h-sh button{display:inline-flex;align-items:center;gap:5px;font:inherit;font-size:13px;font-weight:700;color:#17202c;background:#fff;border:1.5px solid #c9d0da;border-radius:10px;padding:5px 11px;cursor:pointer}
.hiw .h-sh button:disabled{opacity:.55}.hiw .h-sh svg{width:14px;height:14px}
.hiw .h-cap{display:none}
.hiw .r.me{background:#fff7d6;border-radius:10px}
.hiw .h-kt>button[data-k=s]{color:#2754d6}.hiw .h-kt>button[data-k=j]{color:#0f8a74}.hiw .h-kt>button[data-k]{opacity:.8}.hiw .h-kt>button[data-k].on{opacity:1;border-bottom-color:currentColor}   /* 매매 파랑 · 전세 초록 (실거래 종류 탭과 같은 색) */
html.dk .hiw .h-kt>button[data-k=s]{color:#8fa9f5 !important}html.dk .hiw .h-kt>button[data-k=j]{color:#5fd0a6 !important}html.dk .hiw .h-kt>button[data-k].on{border-bottom-color:currentColor !important}`;
  const st = document.createElement('style'); st.textContent = css; document.head.appendChild(st);
  const esc = t => String(t).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]));
  const eok = p => { const e = Math.floor(p / 1e4), r = p % 1e4; return (e ? e + '억' : '') + (r ? (e ? ' ' : '') + r.toLocaleString() : '') || '0'; };
  const opt = (v, l, on) => `<option value="${esc(v)}"${on ? ' selected' : ''}>${esc(l)}</option>`;
  const getj = u => fetch(u).then(r => r.json());
  const idx = {}, yc = {};

  window.NDPHi = function (el, o) {
    const root = o.root || '', key = 'ndp_hi' + (o.s ? ':' + o.s + ':' + (o.g || '') : '');
    const S = { s: o.s || '', g: o.g || '', d: '', y: '', m: '', k: 's', t: 84 };
    try { Object.assign(S, JSON.parse(sessionStorage.getItem(key)) || {}); } catch (e) {}
    if (o.url) {   // 단지 페이지 '매매가 순위'에서 들어올 때: ?s=시도&t=84&k=s&y=r1&hl=단지 페이지
      const q = new URLSearchParams(location.search);
      if (q.get('s')) o.q = 1, Object.assign(S, { s: q.get('s'), g: '', d: '', m: '', k: q.get('k') || 's', t: +(q.get('t') || 84), y: q.get('y') || '' });
      o.hl = q.get('hl') || '';
    }
    if (o.s) S.s = o.s;
    if (o.g) S.g = o.g;
    el.classList.add('hiw');
    el.innerHTML = `<div class="fxu h-kt"><button type="button" data-k="s">매매</button><button type="button" data-k="j">전세</button><button class="h-rb" aria-label="지역·기간"></button></div><div class="sels2" hidden><select class="h-sido" aria-label="시도"${o.s ? ' hidden' : ''}>${(o.sidos || []).map(x => opt(x[1], x[0])).join('')}</select><select class="h-gu" aria-label="구·군"></select><select class="h-dong" aria-label="동"></select><select class="h-yr" aria-label="연도"></select><select class="h-mo" aria-label="월"></select></div>
      <div class="fxp h-ty"><button type="button" data-t="84">84</button><button type="button" data-t="59">59</button><button type="button" data-t="74">74</button><button type="button" data-t="0">전체</button></div>
      <div class="h-cap"></div><div class="h-list"></div><div class="note h-note"></div><div class="h-sh"><button type="button"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 15V3"/><path d="M7 8l5-5 5 5"/><path d="M4 14v5a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-5"/></svg>공유</button></div>`;
    const Q = {}; ['.h-sido', '.h-gu', '.h-dong', '.h-yr', '.h-mo'].forEach(c => { Q[c] = el.querySelector(c); });   // 선택 상자는 지역 시트로 옮겨지므로 미리 잡아 둠
    const $ = c => Q[c] || el.querySelector(c);
    const sel = $('.h-sido');
    if (!o.s) {   // 기본: 홈 지역 즐겨찾기 → 서울 (단지 페이지에서 시도를 정해 들어오면 그대로)
      const FV = (() => { try { return localStorage.getItem('ndp_region_fav_dir') || ''; } catch (e) { return ''; } })();
      const has = v => !!v && [...sel.options].some(x => x.value === v);
      if (!o.hl && !o.q && S.fv !== FV) { S.fv = FV; S.s = ''; S.g = ''; S.d = ''; }
      S.s = has(S.s) ? S.s : has(FV) ? FV : has('seoul') ? 'seoul' : sel.value;
      sel.value = S.s;
    }

    async function render() {
      try { sessionStorage.setItem(key, JSON.stringify(S)); } catch (e) {}
      const ix = idx[S.s] = idx[S.s] || await getj(`${root}hi/${S.s}.json?v=${o.v || ''}`);
      if (S.y !== 'r1' && !ix.y.includes(S.y)) S.y = ix.y[ix.y.length - 1] || '';   // 기본: 올해
      const gu = $('.h-gu'), dong = $('.h-dong');
      gu.hidden = !ix.g.length || !!o.g;
      gu.innerHTML = opt('', '구전체', !S.g) + ix.g.map(g => opt(g, g, g === S.g)).join('');
      const ds = ix.d[S.g] || [];
      S.d = '';   // 동 단위 선택은 안 씀 (시도·구까지만)
      dong.hidden = true;
      dong.innerHTML = opt('', '동전체', !S.d) + ds.map(d => opt(d, d, d === S.d)).join('');
      $('.h-yr').innerHTML = opt('r1', '최근1년', S.y === 'r1') + ix.y.slice().reverse().map(y => opt(y, y.slice(2) + '년', y === S.y)).join('');
      $('.h-mo').hidden = S.y === 'r1';
      $('.h-mo').innerHTML = opt('', '월전체', !S.m) + Array.from({ length: 12 }, (_, i) => opt(String(i + 1), (i + 1) + '월', String(i + 1) === S.m)).join('');
      el.querySelectorAll('.h-kt [data-k]').forEach(b => b.classList.toggle('on', b.dataset.k === (S.k === 'j' ? 'j' : 's')));
      fx.upd();
      el.querySelectorAll('.h-ty button').forEach(b => b.classList.toggle('on', +b.dataset.t === +S.t));
      const list = $('.h-list');
      if (!S.y) { list.innerHTML = '<div class="empty">데이터가 없어요</div>'; return; }
      // 최근 1년: 올해 + 작년(이번 달 다음 달부터) 두 파일을 합쳐 봄
      const now = new Date(), cy = String(now.getFullYear()), cm = now.getMonth() + 1;
      const yrs = S.y === 'r1' ? [String(+cy - 1), cy].filter(y => ix.y.includes(y)) : [S.y];
      const files = [];
      for (const y of yrs) {
        const ck = S.s + y;
        if (!yc[ck]) list.innerHTML = '<div class="empty">불러오는 중…</div>';
        yc[ck] = yc[ck] || await getj(`${root}hi/${S.s}/${y}.json?v=${o.v || ''}`);
        files.push([y, yc[ck]]);
      }
      const best = new Map();
      for (const [y, d] of files) for (const r of d.t) {
        const [mi, kind, ty, mo, p] = r;
        if ((S.k === 'j') !== (kind === 2)) continue;
        if (+S.t && ty !== +S.t) continue;
        if (S.y === 'r1' ? (y === cy ? mo > cm : mo <= cm) : (S.m && mo !== +S.m)) continue;
        const m = d.m[mi];
        if (S.g && m[2] !== S.g) continue;
        if (S.d && m[3] !== S.d) continue;
        const k = m[0] + ':' + kind;
        if (!best.has(k) || p > best.get(k)[1][4]) best.set(k, [m, r, y]);
      }
      const rs = [...best.values()].sort((a, b) => b[1][4] - a[1][4]).slice(0, 20);
      const rkOf = p => 1 + rs.filter(x => x[1][4] > p).length;   // 같은 금액은 같은 순위 (단지 페이지 매매가 순위와 같은 방식)
      // 가격대 묶음 (12.29): 서울 10억 · 1위 20억 이상 5억 · 나머지 1억 단위
      const bs = S.s === 'seoul' ? 100000 : rs.length && rs[0][1][4] >= 200000 ? 50000 : 10000;
      const bOf = p => Math.floor(p / bs) * bs;
      const bN = {}; rs.forEach(x => { const b = bOf(x[1][4]); bN[b] = (bN[b] || 0) + 1; });
      const bLb = b => bs === 50000 ? `${b / 10000}억~${b / 10000 + 5}억` : `${b / 10000}억대`;
      let bPrev = null;
      list.innerHTML = rs.length ? rs.map(([m, [mi, kind, ty, mo, p, f, dd, a], ry], j) => {
        const bb = bOf(p), bh = bb !== bPrev ? (bPrev = bb, `<div class="bd" data-b="${bb}"><span>${bLb(bb)}</span><em>${bN[bb]}곳</em></div>`) : '';
        const i = rkOf(p) - 1;
        const pre = kind === 1;
        const loc = S.d ? '' : S.g ? m[3] : m[2];   // 전체: 구·군 / 구·군 선택: 동 / 동 선택: 생략
        const sub = [loc, m[4] ? String(m[4]).slice(2) + '년' + (pre ? (+m[4] >= new Date().getFullYear() ? ' 예정' : ' 입주') : '') : ''].filter(Boolean).join(' · ');   // 입주가 지난 분양권(등기 전)은 '예정' 대신 '입주'
        const when = `${ry.slice(2)}.${String(mo).padStart(2, '0')}.${String(dd).padStart(2, '0')}`;
        const inner = `<span class="rk ${i < 3 ? 't3' : ''}">${i + 1}</span><span class="nm"><b><span>${esc(m[1])}</span>${pre ? '<i class="pt">분양권</i>' : ''}</b><small>${esc(sub)}</small></span>`
          + `<span class="pr ${kind === 2 ? 'j' : ''}"><b>${eok(p)}</b><small><i class="ty">${ty || Math.round(a) + '㎡'} · </i>${/^-?\d+$/.test(f) ? f + '층' : esc(f)} · ${when}</small></span>`;
        const me = o.hl && m[0] === o.hl ? ' me' : '';
        return bh + (m[0].endsWith('.html') ? `<a class="r${me}" data-b="${bb}" href="${esc(root + m[0] + (a ? '?a=' + Math.floor(a) : ''))}">${inner}</a>` : `<div class="r${me}" data-b="${bb}">${inner}</div>`);
      }).join('') : '<div class="empty">이 조건에 맞는 거래가 없어요</div>';
      const meEl = o.hl && list.querySelector('.r.me');
      if (meEl && !o.scrolled) { o.scrolled = true; setTimeout(() => meEl.scrollIntoView({ block: 'center', behavior: 'smooth' }), 150); }
      $('.h-note').textContent = `국토부 실거래 · 계약일 기준 · 기간 중 단지별 최고 거래${S.k === 'j' ? ' (전세는 최근 1년)' : ''}`;
    }
    // 공유: 지금 보이는 순위를 이미지 한 장으로 (필터 대신 조건을 글로)
    const capTitle = () => {
      const sn = o.name || ((o.sidos || []).find(x => x[1] === S.s) || [''])[0];
      const reg = [sn, S.g, S.d].filter(Boolean).join(' ');
      const cond = [S.y === 'r1' ? '최근 1년' : `${S.y}년${S.m ? ' ' + S.m + '월' : ''}`, S.k === 'j' ? '전세' : '매매', +S.t ? S.t + '타입' : '전체 평형'].join(' · ');
      return [reg + ' 최고가', cond];
    };
    const loadH2C = () => window.html2canvas ? Promise.resolve() : new Promise((ok, no) => {
      const sc = document.createElement('script'); sc.src = '/html2canvas.min.js'; sc.onload = ok; sc.onerror = no; document.head.appendChild(sc);
    });
    const shBtn = $('.h-sh button');
    const capFiles = async cafe => {   // cafe: 카페 공유 글용 — 둘째 장(11~20위)은 머리띠 없이 · 첫 장은 아래 주소 줄 없이 이어지게 (1.2)
        await loadH2C();
        if (document.fonts && document.fonts.ready) await document.fonts.ready;
        const id = 'hi' + Date.now(); el.dataset.cap = id;
        const [t1, t2] = capTitle();
        const n = el.querySelectorAll('.h-list .r').length;
        const parts = n > 10 && !cafe ? [[0, 10], [10, 20]] : [[0, n]];   // 카페 글: 20위까지 한 장으로 길게 (1.2)   // 10위씩 나눠서
        const files = [];
        for (const [from, to] of parts) {
          const canvas = await html2canvas(el, { scale: 2, backgroundColor: '#ffffff', useCORS: true, windowWidth: 520, scrollX: 0, scrollY: -window.scrollY,
            onclone: doc => {
              const c = doc.querySelector(`[data-cap="${id}"]`);
              const pg = c.closest('.page'); if (pg) pg.hidden = false;
              Object.assign(c.style, { width: '500px', padding: '16px 18px 10px', background: '#fff', borderRadius: '0', border: '0' });
              c.querySelectorAll('.sels2, .fxu, .fxp, .h-sh').forEach(x => { x.style.display = 'none'; });
              c.querySelectorAll('.r.me').forEach(x => x.classList.remove('me'));
              if (+S.t) c.querySelectorAll('.pr .ty').forEach(x => x.remove());   // 제목에 타입이 있으면 순위마다 '84 ·' 생략   // 저장 이미지엔 해당 단지 강조 없음
              c.querySelectorAll('.h-list .r').forEach((r, i) => { if (i < from || i >= to) r.style.display = 'none'; });
              const rows = [...c.querySelectorAll('.h-list .r')];
              c.querySelectorAll('.h-list .bd').forEach(h => {   // 이 장에 그 가격대 줄이 없으면 머리글도 숨김 · 앞 장에서 이어지면 '이어서'
                const ix = rows.map((r, i) => r.dataset.b === h.dataset.b ? i : -1).filter(i => i >= 0);
                if (!ix.some(i => i >= from && i < to)) h.style.display = 'none';
                else if (ix[0] < from) { if (cafe) h.style.display = 'none'; else h.querySelector('em').textContent += ' · 앞 장에서 이어서'; }   // 카페 글: 앞 장과 이어지는 가격대 머리글은 빼고 바로 이어서 (1.2)
              });
              const cap = c.querySelector('.h-cap');
              cap.style.display = cafe && from ? 'none' : 'block';
              const br = doc.querySelector('.topbar .brand');   // 맨 위 옆집얼마 로고
              Object.assign(cap.style, { background: '#1c2340', margin: '-16px -18px 14px', padding: '16px 18px 14px' });   // 남색 머리띠 (1.1)
              cap.innerHTML = `<div style="display:flex;align-items:center;justify-content:space-between;gap:10px"><div style="flex:1;min-width:0"><div style="line-height:1.3;font-size:21.5px;font-weight:900;color:#fff">${esc(t1)}${parts.length > 1 ? ` <span style="font-size:15.5px;color:#aab3c5;font-weight:700">${from + 1}~${to}위</span>` : ''}</div><div style="font-size:14.5px;font-weight:700;color:#fff;opacity:.75;margin-top:4px">${esc(t2)}</div></div><div class="cap-logo" style="flex:none;line-height:0"></div></div>`;
              const _lt = lg => { lg.querySelectorAll('[fill="#2c3563"]').forEach(e => e.setAttribute('fill', '#f2f4f8')); lg.querySelectorAll('[stroke="#2c3563"]').forEach(e => e.setAttribute('stroke', '#f2f4f8')); lg.querySelectorAll('[fill="#fff"]').forEach(e => e.setAttribute('fill', '#1c2340')); const i = lg.querySelector('.brand-tx b i'), m = lg.querySelector('.brand-tx b em'), s = lg.querySelector('.brand-tx small'); if (i) i.style.color = '#f2f4f8'; if (m) m.style.color = '#6fb398'; if (s) s.style.color = '#c3cad6'; };   // 남색 띠 위 밝은 로고 (1.1)
              if (br) { const lg = br.cloneNode(true); lg.style.gap = '5.6px'; Object.assign(lg.querySelector('.brand-ic').style, { width: '30px', height: '22px' }); lg.querySelector('.brand-tx b').style.fontSize = '13px'; const sm = lg.querySelector('.brand-tx small'); if (sm) { sm.style.fontSize = '6.5px'; sm.style.marginTop = '2px'; } _lt(lg); cap.querySelector('.cap-logo').appendChild(lg); }
              const mk = doc.createElement('div'); mk.textContent = 'nextdoorprice.com';
              Object.assign(mk.style, { textAlign: 'center', fontSize: '11.5px', color: '#a3abb7', letterSpacing: '.6px', padding: '4px 0 2px' });
              if (!cafe || to >= n || parts.length < 2) c.appendChild(mk);
              // 저장 이미지 글자 +1.5px (로고 제외 · 12.29)
              const fz = doc.createElement('style'); fz.textContent = `.hiw .nm b{font-size:16.5px}.hiw .nm small{font-size:13.5px}.hiw .pt{font-size:12.5px;line-height:1;display:inline-flex;align-items:center;height:20px;padding:0 7px 1px}.hiw .pr b{font-size:17.5px}.hiw .pr small{font-size:13px}.hiw .rk{font-size:14px;width:26px;height:26px}.hiw .note{display:none}.hiw .pr .ty{font-style:normal}.hiw .bd{line-height:17px;padding:2.8px 11px 5.2px}.hiw .bd span{font-size:14.5px}.hiw .bd em{font-size:13px}`; doc.head.appendChild(fz);
            } });
          const blob = await new Promise(r => canvas.toBlob(r, 'image/png'));
          files.push(new File([blob], `${t1.replace(/\s+/g, '_')}_${S.y === 'r1' ? '최근1년' : S.y}${S.m ? '_' + S.m + '월' : ''}${parts.length > 1 ? `_${from + 1}-${to}위` : ''}.png`, { type: 'image/png' }));
        }
        return files;
    };
    el.capFiles = capFiles;   // 카페 공유 화면이 숨은 창으로 불러 씀
    shBtn.onclick = async () => {
      const label = shBtn.innerHTML; shBtn.disabled = true; shBtn.textContent = '준비 중…';
      try {
        const files = await capFiles(0);
        if (typeof shareFiles === 'function') { window.EVK = 'hi'; shareFiles(files); }   // 지역 페이지: 공용 공유(미리보기 포함)
        else if (ndEv('hi'), navigator.canShare && navigator.canShare({ files })) await navigator.share({ files }).catch(() => {});
        else files.forEach(f => { const a = document.createElement('a'); a.href = URL.createObjectURL(f); a.download = f.name; a.click(); });
      } catch (e) { alert('이미지를 만들지 못했습니다: ' + e); }
      finally { shBtn.disabled = false; shBtn.innerHTML = label; }
    };
    sel.onchange = () => { S.s = sel.value; S.g = S.d = ''; render(); };
    $('.h-gu').onchange = e => { S.g = e.target.value; S.d = ''; render(); };
    $('.h-dong').onchange = e => { S.d = e.target.value; render(); };
    $('.h-yr').onchange = e => { S.y = e.target.value; render(); };
    $('.h-mo').onchange = e => { S.m = e.target.value; render(); };
    $('.h-kt').onclick = e => { const b = e.target.closest('[data-k]'); if (b) { S.k = b.dataset.k; render(); } };
    $('.h-ty').onclick = e => { const b = e.target.closest('button'); if (b) { S.t = +b.dataset.t; render(); } };
    const fx = NDPFx.sheet($('.h-rb'), o.g ? '기간' : '지역·기간', [['시도', sel], ['구·군', $('.h-gu')], ['연도', $('.h-yr')], ['월', $('.h-mo')]],
      () => { const T = NDPFx.txt, rg = [T(sel), S.g].filter(Boolean).join(' '), pd = S.y === 'r1' ? '최근 1년' : [T($('.h-yr')), S.m ? S.m + '월' : ''].filter(Boolean).join(' ');
        return [rg || ($('.h-gu').hidden ? '' : '전체'), pd].filter(Boolean).join(' · '); });
    render();
  };
})();
