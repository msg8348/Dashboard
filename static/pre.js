// 그래프 지점이 바뀔 때 짧은 햅틱 (안드로이드: vibrate / iOS 18+: 숨은 스위치 토글)
function hapticTick(el, i) {
  if (el._hi === i) return; const first = el._hi === undefined; el._hi = i; if (first) return;
  try {
    if (navigator.vibrate) { navigator.vibrate(8); return; }
    const l = document.createElement('label'), c = document.createElement('input');
    l.ariaHidden = 'true'; l.style.display = 'none'; c.type = 'checkbox'; c.setAttribute('switch', ''); l.appendChild(c);
    document.head.appendChild(l); l.click(); l.remove();
  } catch (e) {}
}
function ndEv(k) { try { navigator.sendBeacon('https://nextdoorprice-push.newreds22.workers.dev/ev', 'img|' + k); } catch (e) {} }   // 이미지 저장·공유 횟수 (개인정보 없음)
// 분양권 페이지: 타입별 분양가·프리미엄 표 · 평형 선택 · 월평균 그래프(분양가 점선) · 거래표
(function () {
  const D = JSON.parse(document.getElementById('pdata').textContent);
  const TYL = new Set(D.ty.map(t => t[0]));   // 공고 타입 이름 — 거래 타입이 면적 숫자(같은 면적 타입이 여럿)인 거래가 있으면 거래표 머리글을 '프리미엄(추정)'
  if (D.t.some(t => !TYL.has(t[3]))) { const h = document.querySelector('#rows')?.closest('table')?.querySelector('th.pm'); if (h) h.innerHTML = '프리미엄<small class="es">(추정)</small>'; }
  const TY = D.ty, T = D.t, SCAN = new Set(D.scan || []), BAL = D.bal || {}, AIR = D.air || {};   // AIR: 시스템 에어컨(가장 많이 다는 안) — 확장비처럼 분양가(t[4])에 이미 더해져 있음
    // BAL: 타입별 발코니 확장비(만원) — T 의 분양가(t[4])에 이미 더해져 있음                 // TY: [약식표기, 세대수, 최고분양가]  T: [계약일, 금액, 층, 약식표기, 분양가, 상세여부]
  const $ = id => document.getElementById(id);
  const won = v => { const e = Math.floor(v / 10000), r = v % 10000; return (e ? e + '억' : '') + (r ? (e ? ' ' : '') + r.toLocaleString() : '') || '0'; };
  const pm = v => (v >= 0 ? '+' : '-') + (Math.abs(v) >= 10000 ? parseFloat((Math.abs(v) / 10000).toFixed(2)) + '억' : Math.abs(v).toLocaleString() + '만');
  const eok = v => (Math.round(v / 1000) / 10).toFixed(1) + '억';
  const eok2 = v => (v / 10000).toFixed(2).replace(/0$/, '') + '억';
  const dL = d => { const s = String(d); return `${s.slice(2, 4)}.${s.slice(4, 6)}.${s.slice(6, 8)}`; };
  const avg = a => a.length ? a.reduce((s, x) => s + x, 0) / a.length : 0;
  const r100 = v => Math.round(v / 100) * 100;
  const mIdx = ym => Math.floor(ym / 100) * 12 + (ym % 100) - 1;
  const ago = days => { const t = new Date(+TODAY.slice(0, 4), +TODAY.slice(4, 6) - 1, +TODAY.slice(6, 8) - days); return t.getFullYear() * 10000 + (t.getMonth() + 1) * 100 + t.getDate(); };
  const d92 = ago(92);
  const grp = l => l.replace(/[A-Za-z]+$/, '').replace(/\.\d+$/, '');   // 84A → 84, 타입을 못 가른 면적 84.98 → 84

  // 타입별 분양가·프리미엄 표
  const hasBal = Object.keys(BAL).length > 0, hasAir = Object.keys(AIR).length > 0;
  if ((hasBal || hasAir) && $('lgsp')) $('lgsp').textContent = '분양가+' + [hasBal && '확장비', hasAir && '에어컨'].filter(Boolean).join('·') + ' 평균';
  $('pcap').textContent = (SCAN.size === TY.length ? '층별 분양가 기준' : SCAN.size ? '층별 · 일부 평균(추정)' : '평균 분양가(추정) 기준') + (hasBal || hasAir ? ' · ' + [hasBal && '확장비', hasAir && '에어컨'].filter(Boolean).join('·') + ' 제외' : '');
  $('ptab').innerHTML = TY.map(([l, n, top]) => {
    const r = T.filter(t => t[3] === l && t[0] >= d92 && !t[6] && !t[7]), m = avg(r.map(t => t[1])), p = avg(r.map(t => t[1] - t[4]));
    const rg = D.rng[l];
    const sp = rg ? (rg[0] === rg[1] ? eok2(rg[0]) : `${eok2(rg[0])}~${eok2(rg[1])}`) : (D.est && D.est[l] ? '평균 약 ' + eok2(D.est[l]) : top ? '최고 ' + eok2(top) : '-');
    return `<tr><td><b>${l}</b></td><td>${n.toLocaleString()}</td><td>${sp}</td><td>${m ? won(r100(m)) : '-'}</td><td class="pm ${p < 0 ? 'n' : ''}">${r.length ? pm(r100(p)) : '-'}</td></tr>`;
  }).join('');
  const grpTxt = O => {   // '84A·84B 2,200만 · 59A 1,650만' 처럼 같은 금액은 묶어서
    const by = {}; Object.entries(O).forEach(([l, v]) => (by[v] = by[v] || []).push(l));
    return Object.entries(by).map(([v, ls]) => `${ls.join('·')} ${(+v).toLocaleString()}만`).join(' · ');
  };
  const balTxt = grpTxt(BAL);
  $('pnote').textContent = (SCAN.size
    ? '프리미엄 = 거래가 − 그 타입·층의 분양가(모집공고문)' + (hasBal ? ' − 발코니 확장비' : '') + (hasAir ? ' − 시스템 에어컨' : '') + '. 분양권 거래에는 동이 없어 같은 층 구간 분양가의 평균으로 계산해요.'
    : '이 단지는 모집공고문의 층별 분양가를 읽지 못해, 프리미엄을 그 타입 평균 분양가(추정) 대비로 계산해요. 평균 분양가는 청약홈 최고 분양가에 다른 단지 공고문의 평균÷최고 비율을 곱해 추정한 값이에요.')
    + (T.some(t => t[7]) ? ' 입주권(조합원 물건) 거래는 \'입주권\'으로 표시하고 평균 프리미엄에서 뺐어요.' : '')
    + (hasBal ? ` 분양권 거래가에는 발코니 확장비가 포함돼 있어 빼고 계산했어요 (확장비 ${balTxt}).` : (D.bin ? ' 이 단지는 발코니 확장이 분양가에 이미 포함돼 있어(일괄 확장) 확장비를 따로 빼지 않았어요.' : ' 발코니 확장비 정보가 없어 프리미엄에 확장비가 포함돼 있을 수 있어요.'))
    + (hasAir ? ` 시스템 에어컨도 분양권 거래가에 포함되는 경우가 많아, 가장 많이 다는 안(전체 설치) 금액을 같이 뺐어요 (${grpTxt(AIR)}).` : '')
    + ' 그 밖의 유상 옵션(가전·마감재 등) 선택 여부에 따라 실제 프리미엄은 다를 수 있어요.';   // 개별 옵션 안내 (12.24)

  const PYG = g => { const c = {}; TY.forEach(r => { if (grp(r[0]) === g && r[3]) c[r[3]] = (c[r[3]] || 0) + (r[1] || 1); }); const k = Object.keys(c).sort((a, b) => c[b] - c[a])[0]; return k || '-'; };   // 평형 버튼 아래 평: 그 평형 타입 중 세대가 가장 많은 타입의 공급 평 (모집공고) (12.28)
  const G = [...new Set(TY.map(t => grp(t[0])))].filter(g => T.some(t => grp(t[3]) === g));
  let cur = 'all';   // 처음엔 전체 평형
  let shown = 20, full = true;   // full = 목록 전용 화면 (그래프 숨김, 처음 화면) · 20건씩 · 그래프/목록 전환해도 길이 유지
  const inCur = g => cur === 'all' || g === cur;

  function draw() {
    $('types').innerHTML = G.length > 1 ? ['all', ...G].map(g => `<button type="button" class="${g === cur ? 'on' : ''}" data-k="${g}">${g === 'all' ? '전체<i>평형</i>' : g + '㎡<i>' + PYG(g) + '평</i>'}</button>`).join('') : '';
    $('types').querySelectorAll('button').forEach(b => b.onclick = () => { cur = b.dataset.k; shown = 20; draw(); });
    const R = T.filter(t => inCur(grp(t[3]))), sup = TY.filter(t => inCur(grp(t[0]))).reduce((s, t) => s + t[1], 0);
    if (!R.length) return;
    const last = R[0], max = R.reduce((a, b) => b[1] > a[1] ? b : a), rec = R.filter(t => t[0] >= d92 && !t[6] && !t[7]), ap = avg(rec.map(t => t[1] - t[4]));   // 평균 프리미엄: 특이·입주권(조합원 분양가라 일반분양가와 비교 안 됨) 빼고
    const st = $('stats');   // 한 줄: 최고가 ○억 yy.mm · 평균 프리미엄(최근 3개월) · 손바뀜 n% (넘치면 글자 줄여 한 줄)
    st.style.fontSize = '';
    st.innerHTML = `최고가 <b class="r">${won(max[1])}</b> <i>${String(max[0]).slice(2, 4)}.${String(max[0]).slice(4, 6)}</i><span>·</span>` +
      `평균 프리미엄 <b class="${ap < 0 ? 'n' : 'p'}">${rec.length ? pm(r100(ap)) : '-'}</b><span>·</span>` +
      `손바뀜 <b class="n">${sup ? Math.round(R.filter(t => !t[7]).length / sup * 100) : 0}%</b>`;   // 손바뀜은 분양권만 (t[7] 입주권 빼고, 12.25)
    for (let f = 13; st.scrollWidth > st.clientWidth && f > 10; ) st.style.fontSize = (f -= 0.5) + 'px';
    $('miss').hidden = full || TY.filter(t => inCur(grp(t[0]))).every(t => SCAN.has(t[0]));
    if (!full) chart(R.filter(t => !t[6]).length ? R.filter(t => !t[6]) : R);
    let pym = 0;   // 계약일: 그 달 첫 거래만 yy.mm, 나머지는 일만 (금액순이면 줄마다)
    soHead();
    const KY = t => `${t[0]}|${t[1]}|${t[2]}|${t[3]}`, OK = new Set(R.map(KY)), X = (D.x || []).filter(t => inCur(grp(t[3])) && !OK.has(KY(t))), XS = new Set(X), L = R.concat(X);   // 계약 해제 건 (목록에만, 회색) — 같은 날·금액·층·타입 정상 거래가 있으면 재등록으로 보고 뺌
    $('rows').innerHTML = L.sort(soCmp).slice(0, shown).map(t => { const ym = Math.floor(t[0] / 100), nm = SK !== 'd' || ym !== pym, x = XS.has(t); pym = ym; return `<tr${nm ? ' class="m1"' : ''}><td class="dt"><b>${nm ? String(t[0]).slice(2, 4) + '.' + String(t[0]).slice(4, 6) : ''}</b><span>${String(t[0]).slice(6, 8)}</span></td><td class="p${x ? ' xr' : t[7] ? ' ipr' : ''}">${won(t[1])}</td><td${x ? ' class="xr"' : ''}>${t[2]}층</td><td class="ty${x ? ' xr' : ''}">${t[3]}</td>` + (x ? '<td class="p pm"><span class="nb xb">해제</span></td></tr>' : t[7] ? '<td class="p pm" title="입주권(조합원 물건) — 일반분양가 기준 프리미엄이 맞지 않아 평균에서 뺐어요"><span class="nb ipb">입주권</span></td></tr>' : t[6] ? `<td class="p pm xr" title="분양가의 60% 미만 — 일괄 매입·지분 거래 등으로 보여 평균에서 뺐어요">특이</td></tr>` : `<td class="p pm ${t[1] < t[4] ? 'n' : ''}">${pm(t[1] - t[4])}</td></tr>`); }).join('');
    const mb = $('more');
    mb.style.display = shown < L.length ? '' : 'none';
    mb.textContent = `더보기 (${(L.length - shown).toLocaleString()}건 남음)`;
    mb.onclick = () => { shown += 20; draw(); };
  }


  // 표 머리 '계약일'·'금액' 누르면 정렬 (같은 칸 다시 누르면 오름↔내림) — 기본: 계약일 최신순
  let SK = 'd', SD = -1;
  const soCmp = (x, y) => (SK === 'd' ? SD * (x[0] - y[0]) : SD * (x[1] - y[1]) || y[0] - x[0]);
  function soHead() {
    document.querySelectorAll('th[data-so]').forEach(th => {
      const on = th.dataset.so === SK; th.classList.toggle('on', on);
      th.querySelector('i').textContent = on ? (SD < 0 ? '▼' : '▲') : '↕';
      th.setAttribute('aria-sort', on ? (SD < 0 ? 'descending' : 'ascending') : 'none');
      th.onclick = () => { if (SK === th.dataset.so) SD = -SD; else { SK = th.dataset.so; SD = -1; } draw(); };
    });
  }
  function chart(R) {
    const svg = $('svg'), tip = $('tip');
    const by = {};
    R.forEach(t => { const ym = Math.floor(t[0] / 100); (by[ym] = by[ym] || []).push(t[1]); });
    const M = Object.keys(by).map(Number).sort((a, b) => a - b).map(ym => ({ ym, n: by[ym].length, avg: avg(by[ym]) }));
    const sp = avg(R.map(t => t[4]));
    const W = svg.clientWidth || 660, H = svg.clientHeight || 250, P = { l: 44, r: 12, t: 30, b: 22 }, VH = 40, PB = H - P.b - VH - 10, vb = H - P.b;
    const m0 = mIdx(M[0].ym), m1 = Math.max(mIdx(M[M.length - 1].ym), m0 + 1);
    const pad = M.length === 1 ? 0.5 : 0;
    const xs = i => P.l + (W - P.l - P.r) * (M.length === 1 ? 0.5 : (mIdx(M[i].ym) - m0) / (m1 - m0));
    let mn = Math.min(sp, ...M.map(m => m.avg)), mx = Math.max(sp, ...M.map(m => m.avg));
    if (mx - mn < mx * 0.08) { mn -= mx * 0.04; mx += mx * 0.04; }
    mn *= 0.98; mx *= 1.02;
    const ys = v => P.t + (PB - P.t) * (1 - (v - mn) / (mx - mn));
    const nmax = Math.max(...M.map(m => m.n));
    let g = '';
    for (let k = 0; k < 4; k++) { const v = mn + (mx - mn) * k / 3; g += `<line x1="${P.l}" x2="${W - P.r}" y1="${ys(v)}" y2="${ys(v)}" stroke="#eef0f4"/><text x="${P.l - 6}" y="${ys(v) + 4}" font-size="10" text-anchor="end" fill="#8a94a3">${eok(v)}</text>`; }
    g += `<path d="M${xs(0)},${ys(sp)} ${M.map((m, i) => `L${xs(i)},${ys(m.avg)}`).join(' ')} L${xs(M.length - 1)},${ys(sp)} Z" fill="rgba(224,71,44,.12)"/>`;
    g += `<line x1="${P.l}" x2="${W - P.r}" y1="${ys(sp)}" y2="${ys(sp)}" stroke="#c2185b" stroke-dasharray="5 4" stroke-width="1.6"/><text x="${W - P.r - 4}" y="${ys(sp) + 14}" font-size="10.5" font-weight="700" text-anchor="end" fill="#c2185b">${R.some(t => BAL[t[3]]) ? '분양가+확장비' : '분양가'} ${eok(sp)}</text>`;
    const bw = Math.max(3, Math.min(14, (W - P.l - P.r) / (m1 - m0 + 1) * 0.6));
    g += M.map((m, i) => `<rect class="vb" data-i="${i}" x="${xs(i) - bw / 2}" y="${vb - VH * m.n / nmax}" width="${bw}" height="${VH * m.n / nmax}" rx="1.5" fill="#c9d2e4"/>`).join('');
    const step = Math.max(1, Math.ceil(M.length / 7));
    g += M.map((m, i) => i % step ? '' : `<text x="${xs(i)}" y="${H - 6}" font-size="10" text-anchor="middle" fill="#8a94a3">${String(m.ym).slice(2, 4)}.${String(m.ym).slice(4)}</text>`).join('');
    g += `<text x="${P.l - 6}" y="${vb - 2}" font-size="10" text-anchor="end" fill="#8a94a3">거래량</text><line x1="${P.l}" x2="${W - P.r}" y1="${vb}" y2="${vb}" stroke="#e3e7ee"/>`;
    g += `<path d="${M.map((m, i) => (i ? 'L' : 'M') + xs(i) + ',' + ys(m.avg)).join('')}" fill="none" stroke="#2754d6" stroke-width="2"/>` + M.map((m, i) => `<circle cx="${xs(i)}" cy="${ys(m.avg)}" r="2.6" fill="#2754d6"/>`).join('');
    g += '<circle id="dot" r="5" fill="#2754d6" stroke="#fff" stroke-width="2" style="display:none"/>';
    svg.innerHTML = g;
    const dot = svg.querySelector('#dot');
    const idx = cx => { const r = svg.getBoundingClientRect(), x = cx - r.left; let bi = 0, bd = 1e9; M.forEach((m, i) => { const d = Math.abs(xs(i) - x); if (d < bd) { bd = d; bi = i; } }); return bi; };
    function one(i) {
      const m = M[i];
      dot.setAttribute('cx', xs(i)); dot.setAttribute('cy', ys(m.avg)); dot.style.display = '';
      svg.querySelectorAll('.vb').forEach(b => b.setAttribute('fill', +b.dataset.i === i ? '#2c3563' : '#c9d2e4'));
      tip.innerHTML = `${String(m.ym).slice(0, 4)}년 ${+String(m.ym).slice(4)}월<b>평균 ${eok(m.avg)}</b>거래 ${m.n}건 · 프리미엄 ${pm(r100(m.avg - sp))}`;
      tip.style.display = 'block';
      tip.style.left = Math.max(80, Math.min(W - 80, xs(i))) + 'px'; tip.style.top = Math.max(52, ys(m.avg) + 2) + 'px';
    }
    svg.onmousemove = e => one(idx(e.clientX));
    svg.ontouchstart = svg.ontouchmove = e => { if (e.touches.length === 1) { const i = idx(e.touches[0].clientX); hapticTick(svg, i); one(i); } };
    one(M.length - 1);
  }

  (function act() {   // 거래 활발도 — 단지 페이지와 같은 모양: 결론 문장 + 막대 (신고 끝난 한 달 전까지) + 손바뀜 한 줄 (12.28)
    const a = $('act'), st = a && a.querySelector('.sec-t'), btn = $('sumshare'), f = a && a.querySelector('.actf');
    if (st) {
      const h = document.createElement('div'); h.className = 'ahd';
      h.innerHTML = '<div><small class="ak" id="actk"></small><h2 id="acth"></h2></div>'; st.replaceWith(h);
      if (btn) { btn.classList.add('pico'); btn.setAttribute('aria-label', '공유'); [...btn.childNodes].forEach(x => { if (x.nodeType === 3 || (x.tagName && x.tagName !== 'svg' && x.tagName !== 'SVG')) x.remove(); }); btn.append('공유'); h.appendChild(btn); }   // 기호 + '공유' (12.29 통일)
    }
    if (f) f.remove();
    const le = ago(30), l3 = ago(30 + 92), l1 = ago(30 + 365), md = d => `${+String(d).slice(4, 6)}.${+String(d).slice(6, 8)}`;
    const c3 = T.filter(t => t[0] > l3 && t[0] <= le).length, c1 = T.filter(t => t[0] > l1 && t[0] <= le).length;
    const q = c1 ? c3 * 4 / c1 : 0, ch = c1 ? Math.round((q - 1) * 100) : 0;
    const rt = n => D.hh ? (n / D.hh * 100).toFixed(1) + '%' : '';
    $('actk').textContent = `거래 활발도 · 분양권 · 신고 끝난 한 달 전(~${md(le)})까지`;
    const w = !c1 ? '' : Math.abs(ch) < 5 ? '<span class="a0">평소와 비슷해요</span>' : ch > 0 ? `<span class="aup">${ch >= 30 ? '크게' : '조금'} 늘었어요</span>` : `<span class="adn">${ch <= -30 ? '크게' : '조금'} 줄었어요</span>`;
    $('acth').innerHTML = c1 ? `최근에 거래가 ${w} <small>(${ch > 0 ? '+' : ch < 0 ? '−' : ''}${Math.abs(ch)}%)</small>` : '최근 1년 거래가 없어요';
    const e = q <= 1.6 ? 50 * q : 80 + 10 * (Math.min(q, 4) - 1.6) / 2.4, mk = q <= 1.6 ? 50 : e / q;
    $('actb').innerHTML = `<div class="atop"><span><small>3개월</small> <b class="c3">${c3}건</b>${D.hh ? ` <i>(${rt(c3)} · 1년 기준 <em>${rt(c3 * 4)}</em>)</i>` : ''}</span>` +
      `<span><small>1년</small> <b class="g1">${c1}건</b></span></div>` +
      (c1 ? `<div class="abar"><i style="width:${e.toFixed(1)}%"></i><b style="left:${mk.toFixed(2)}%"></b></div><div class="alab"><span style="left:${mk.toFixed(2)}%">최근 1년${D.hh ? ' ' + rt(c1) : ''}</span></div>` : '');
  })();
  (function pp() {   // 59·84 평당가 — 최근 3개월 분양권 거래(입주권 빼고), 두 평형 모두 3건 이상일 때만 (12.28)
    const PY = {}, AR = {}; TY.forEach(r => { PY[r[0]] = r[3]; AR[r[0]] = r[4]; });
    const g = { 59: [], 84: [] };
    T.forEach(t => { const a = AR[t[3]], py = PY[t[3]], k = a && Math.floor(a); if (t[0] >= d92 && !t[7] && py && g[k]) g[k].push([t[1], py]); });
    if (g[59].length < 3 || g[84].length < 3) return;
    const avg = v => v.reduce((a, b) => a + b, 0) / v.length;
    const mode = v => { const c = {}; v.forEach(x => { c[x] = (c[x] || 0) + 1; }); return +Object.keys(c).sort((a, b) => c[b] - c[a])[0]; };
    const one = ty => { const v = g[ty]; return { n: v.length, p: avg(v.map(x => x[0])), u: Math.round(avg(v.map(x => x[0] / x[1]))), py: mode(v.map(x => x[1])) }; };
    const a = one(59), b = one(84), hi = a.u > b.u ? 59 : b.u > a.u ? 84 : 0;
    const won = v => Math.round(v).toLocaleString('ko-KR');
    const eok = v => { const e = Math.floor(v / 10000), m = Math.round(v % 10000); return (e ? e + '억' : '') + (m ? (e ? ' ' : '') + m.toLocaleString('ko-KR') : ''); };
    const r = hi ? (Math.max(a.u, b.u) / Math.min(a.u, b.u) - 1) * 100 : 0, mx = Math.max(a.u, b.u), same = r < 1;
    const row = (ty, x) => `<div class="pr${!same && hi === ty ? ' on' : ''}"><div><b>${ty}타입</b> <i>${x.py}평 · ${x.n}건 · ${eok(x.p)}</i><span>${won(x.u)}만</span></div><div class="pbar"><i style="width:${Math.max(8, 90 * (1 - (mx - x.u) / mx * 2)).toFixed(1)}%"></i></div></div>`;
    const h = same ? `59·84 평당가가 <span class="a0">비슷해요</span> <small>평당 ${won(Math.abs(a.u - b.u))}만 차이</small>`
      : `<span class="aup">${hi}</span>가 평당 <span class="aup">${r.toFixed(1)}%</span> 비싸요 <small>평당 +${won(Math.abs(a.u - b.u))}만</small>`;
    const sec = document.createElement('section'); sec.className = 'card'; sec.id = 'ppc';
    sec.innerHTML = `<small class="ak">59·84 평당가 · 최근 3개월 분양권 거래 평균 · ${TODAY.slice(2, 4)}.${TODAY.slice(4, 6)}.${TODAY.slice(6, 8)} 기준</small><h2 class="ah">${h}</h2><div class="ppg">${row(59, a) + row(84, b)}</div>`;
    const ac = $('act'); if (ac) ac.after(sec);
  })();
  if (D.gen) {   // 분양 세대 대비 분양권 거래(손바뀜) — 입주권(t[7]) 빼고 (거래 활발도는 둘 다)
    const n = T.filter(t => !t[7]).length, pct = Math.round(n / D.gen * 100);
    $('turn').innerHTML = `<span>분양 <b>${D.gen.toLocaleString()}</b>세대 · <b>${n.toLocaleString()}</b>회 <b class="tg">손바뀜 (${pct}%)</b></span>`   // 횟수(회) — 같은 집 여러 번 거래 포함 (12.29);
  } else $('turn').remove();
  const nm = document.querySelector('.nmap[data-lat]');   // 네이버지도 앱: 단지 위치 핀
  if (nm && /Android/i.test(navigator.userAgent))   // 아이폰은 https 링크 그대로 (묻는 창 없이 네이버지도 앱이 열림)
   nm.addEventListener('click', e => {
    e.preventDefault();
    const web = nm.href, t = Date.now();
    location.href = `nmap://place?lat=${nm.dataset.lat}&lng=${nm.dataset.lng}&name=${encodeURIComponent(nm.dataset.name)}&appname=nextdoorprice.com`;
    const tm = setTimeout(() => { if (!document.hidden && Date.now() - t < 3500) location.href = web; }, 2500);   // 앱이 열리면(화면이 숨으면) 웹 검색 안 함
    const stop = () => clearTimeout(tm); window.addEventListener('pagehide', stop, { once: true }); document.addEventListener('visibilitychange', stop, { once: true }); window.addEventListener('blur', stop, { once: true });
  });

  function setFull(f) { full = f; $('ptr').classList.toggle('full', f); $('back').textContent = f ? '그래프' : '목록'; }
  // 탭: 실거래(분양가·프리미엄 + 분양권 실거래) · 단지분석(순위·거래 활발도) — 주소 #a 로 단지분석 바로 열기
  const tabs = $('tabs'), tb = document.querySelector('.topbar');
  const setTab = t => {
    tabs.querySelectorAll('[data-t]').forEach(x => x.classList.toggle('on', x.dataset.t === t));
    $('pane-a').hidden = t !== 'a'; $('pane-t').hidden = t === 'a';
    if (t !== 'a') draw();
  };
  tabs.querySelectorAll('[data-t]').forEach(b => b.onclick = () => {
    setTab(b.dataset.t);
    try { history.replaceState(null, '', b.dataset.t === 'a' ? '#a' : location.pathname + location.search); } catch (e) {}
    const y = tabs.getBoundingClientRect().top + window.scrollY - (tb ? tb.offsetHeight : 0);
    if (window.scrollY > y) window.scrollTo(0, y);   // 탭 줄이 위에 붙어 있을 때 바꾸면 내용 맨 위부터
  });
  function toSale() {   // 분양권 실거래 카드 맨 위가 탭 줄 바로 아래 오도록
    const y = $('ptr').getBoundingClientRect().top + window.scrollY - (tb ? tb.offsetHeight : 0) - 6;
    window.scrollTo(0, Math.max(0, y));
  }
  $('back').onclick = () => { setFull(!full); draw(); toSale(); };   // 목록 길이(shown)는 그대로
  if (location.hash === '#a') setTab('a'); else draw();
  const fitL = () => {   // 주차·학교·역 줄: 넘치면 주차를 빼고, 그래도 넘치면 학교·역 이름 뒤를 … (분은 남김)
    const l = document.getElementById('lns'); if (!l) return;
    if (l.dataset.h === undefined) l.dataset.h = l.innerHTML; else l.innerHTML = l.dataset.h;   // 화면 폭이 바뀌면 원래대로 되돌린 뒤 다시 맞춤
    const pk = l.querySelector('.pk');   // 넘치면 주차부터 뺌 (글자 크기는 그대로)
    if (pk && l.scrollWidth > l.clientWidth) { const nx = pk.nextElementSibling; if (nx && nx.tagName === 'I') nx.remove(); pk.remove(); }
    for (let n = 0; l.scrollWidth > l.clientWidth && n < 200; n++) {
      const bs = [...l.querySelectorAll('b')].map(b => [b, b.getBoundingClientRect().width]).sort((x, y) => y[1] - x[1]);
      const t = bs.length ? bs[0][0].textContent.replace(/…$/, '') : '';   // 가장 긴 이름을 한 글자씩 줄여 '…' (빈칸 없이 분과 붙게)
      if (t.length < 3) break;
      bs[0][0].textContent = t.slice(0, -1) + '…';
    }
  };
  fitL();
  let rw = window.innerWidth;
  window.addEventListener('resize', () => { if (window.innerWidth !== rw) { rw = window.innerWidth; fitL(); if (!full && !$('pane-t').hidden) draw(); } });
})();

// 단지 정보 이미지 공유 — 단지 페이지와 같이 두 장: ① 기본정보 + 매매가 순위·거래 활발도 ② 기본정보 + 주변 정보·중학교 진학실적 (12.29)
const CAP2 = ['npoi', 'mid'];   // 두 번째 장에 들어가는 카드 (주변 시세는 이미지에서 뺌)
async function capSummary(part) {
  const el = document.getElementById('summary');
  const canvas = await html2canvas(el, {
    scale: 2, backgroundColor: '#eef1f4', useCORS: true, windowWidth: 420, scrollX: 0, scrollY: -window.scrollY,
    onclone: doc => {
      const c = doc.getElementById('summary');
      c.querySelectorAll('#tabs, #nprc').forEach(x => x.remove());   // 이미지: 단지 정보 + 단지분석만 (주변 시세 뺌)
      const pa = c.querySelector('#pane-a'); if (pa) pa.hidden = false;
      if (part && pa) [...pa.children].forEach(x => { if (CAP2.includes(x.id) !== (part === 2)) x.remove(); });
      c.style.width = '400px'; c.style.padding = '16px';
      const br = doc.querySelector('.topbar .brand');
      if (br) { const b = br.cloneNode(true); b.classList.add('cap-brand'); c.insertBefore(b, c.firstChild); capLogo(b); }
      c.querySelectorAll('.aside, .pshr, .favs, #mid .note').forEach(x => x.style.display = 'none');
      c.querySelectorAll('.card').forEach(x => x.style.marginBottom = '8px');   // 큰 흰 카드 사이 간격 8px 로 통일 (맨 위 카드만 12px 이던 것 · 12.29)
      c.style.paddingBottom = '8px';   // 맨 아래 주소는 뺌 — 맨 위 한 줄 로고에 주소가 있음 · 마지막 카드 아래 8px + 8px = 위·옆과 같은 16px 여백 (12.29)
    }
  });
  return new Promise(r => canvas.toBlob(r, 'image/png'));
}
async function shareSummary(btn) {
  const label = btn.innerHTML;
  btn.disabled = true; btn.textContent = '준비 중…';
  try {
    if (document.fonts && document.fonts.ready) await document.fonts.ready;
    const pa = document.getElementById('pane-a');
    const has2 = pa && [...pa.children].some(x => CAP2.includes(x.id) && !x.hidden);
    const blobs = has2 ? [await capSummary(1), await capSummary(2)] : [await capSummary(0)];
    const name = (((document.querySelector('h1') || {}).firstChild || {}).textContent || '단지').trim();
    const files = blobs.map((b, i) => new File([b], `${name}_분양권_${TODAY}${blobs.length > 1 ? '_' + (i + 1) : ''}.png`, { type: 'image/png' }));
    ndEv('pre');
    if (navigator.canShare && navigator.canShare({ files })) {
      try { await navigator.share({ files }); }
      catch (e) { if (e.name !== 'AbortError') blobs.forEach(b => window.open(URL.createObjectURL(b), '_blank')); }
    } else {
      files.forEach(f => { const a = document.createElement('a'); a.href = URL.createObjectURL(f); a.download = f.name; document.body.appendChild(a); a.click(); a.remove(); });
    }
  } catch (e) { alert('이미지를 만들지 못했습니다: ' + e); }
  finally { btn.disabled = false; btn.innerHTML = label; }
}

function capLogo(b) {   // 저장 이미지 로고: 한 줄 (집 기호 + 옆집얼마 | nextdoorprice.com) · 오른쪽 끝 · 카드 바로 위 (12.29)
  Object.assign(b.style, { display: 'flex', alignItems: 'center', width: 'max-content', margin: '0 0 6px auto', gap: '5px', lineHeight: '1' });
  const i = b.querySelector('.brand-ic'); if (i) { i.setAttribute('width', '22'); i.setAttribute('height', '16'); Object.assign(i.style, { width: '22px', height: '16px' }); }
  const tx = b.querySelector('.brand-tx'); if (tx) Object.assign(tx.style, { flexDirection: 'row', alignItems: 'center', gap: '5px', lineHeight: '1' });
  const t = b.querySelector('.brand-tx b'); if (t) Object.assign(t.style, { fontSize: '13px', letterSpacing: '-.3px' });
  const s = b.querySelector('.brand-tx small');
  if (s) { s.textContent = 'nextdoorprice.com'; Object.assign(s.style, { fontSize: '11px', fontWeight: '600', color: '#8a94a3', letterSpacing: '.2px', margin: '0', paddingLeft: '7px', borderLeft: '1px solid #c9d0da', lineHeight: '10px' }); }
}

function siteMark(doc, el) {   // 저장 이미지 맨 아래 가운데 작은 회색 주소
  const m = doc.createElement('div');
  m.textContent = 'nextdoorprice.com';
  Object.assign(m.style, { textAlign: 'center', fontSize: '10px', color: '#a3abb7', fontWeight: '400', margin: '-6px 0 0', padding: '0 0 2px', letterSpacing: '.6px', gridColumn: '1 / -1', width: '100%' });
  el.appendChild(m);
}

// 실거래 필터 고정: 상단 바·탭 바로 아래 위치 계산, 붙었을 때 모서리 각지게
(() => {
  const fw = document.querySelector('.fwrap'); if (!fw) return;
  const tb = document.querySelector('.topbar'), tabs = document.getElementById('tabs');
  let top = 0;
  { const r = document.getElementById('rows'); const t = r && r.closest('table'); if (t) t.classList.add('thfix'); }   // 표 머리 고정
  const calc = () => { top = tabs && tabs.offsetHeight && tabs.parentElement.contains(fw) && getComputedStyle(tabs).position === 'sticky' ? (parseFloat(getComputedStyle(tabs).top) || 0) + tabs.offsetHeight : (tb ? tb.offsetHeight : 0); fw.style.setProperty('--fwt', top + 'px'); document.documentElement.style.setProperty('--tht', top + fw.offsetHeight + 'px'); chk(); };
  const chk = () => fw.classList.toggle('stuck', fw.getBoundingClientRect().top <= top + 1 && window.scrollY > 0);
  addEventListener('scroll', chk, { passive: true }); addEventListener('resize', calc); calc();
  if (window.ResizeObserver) new ResizeObserver(calc).observe(fw);   // 필터 높이가 바뀌면(글꼴·평형 버튼) 표 머리 위치 다시
})();
