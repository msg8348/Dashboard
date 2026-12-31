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
// 단지 페이지: 평형 선택 · 월평균 그래프(한 손가락=그 달, 두 손가락/끌기=기간 수익률) · 매매/전월세 표 · 거래 활발도
(async function () {
  let D;
  try {   // 거래 데이터: R2(data.nextdoorprice.com) 또는 페이지 안
    D = typeof DATA_URL !== 'undefined' ? await fetch(DATA_URL).then(r => { if (!r.ok) throw new Error(r.status); return r.json(); })
      : JSON.parse(document.getElementById('adata').textContent);
  } catch (e) {
    document.querySelectorAll('#hil, #actb').forEach(x => x.innerHTML = '<div class="none">거래 정보를 불러오지 못했어요. 잠시 후 다시 열어 주세요.</div>');
    return;
  }
  const S = D.s || [], R = D.r || [];                      // S: [계약일, 금액, 층, 동, 면적, 등기]  R: [계약일, 보증금, 월세, 층, 면적, 갱신(1)]
  const $ = id => document.getElementById(id);
  const won = v => { const e = Math.floor(v / 10000), r = v % 10000; return (e ? e + '억' : '') + (r ? (e ? ' ' : '') + r.toLocaleString() : '') || '0'; };
  const eok = v => (Math.round(v / 1000) / 10).toFixed(1) + '억';
  const dL = d => { const s = String(d); return `${s.slice(2, 4)}.${s.slice(4, 6)}.${s.slice(6, 8)}`; };
  const ymL = ym => { const s = String(ym); return `${s.slice(2, 4)}.${s.slice(4, 6)}`; };
  const ymOf = d => Math.floor(d / 100);
  const mIdx = ym => Math.floor(ym / 100) * 12 + (ym % 100) - 1;
  const mdiff = (a, b) => { const n = mIdx(b) - mIdx(a), y = Math.floor(n / 12), m = n % 12; return (y ? y + '년' : '') + (m ? m + '개월' : '') || '0개월'; };
  const ago = days => { const t = new Date(+TODAY.slice(0, 4), +TODAY.slice(4, 6) - 1, +TODAY.slice(6, 8) - days); return t.getFullYear() * 10000 + (t.getMonth() + 1) * 100 + t.getDate(); };
  const d365 = ago(365), d92 = ago(92);
  const af = a => String(Math.floor(a));   // 전용면적 정수
  // 같은 평이면 한 평형으로 묶음 — 108㎡·109㎡가 둘 다 44평이면 '108·109㎡' 하나 (지도 단지 카드의 44평 탭과 같은 묶음)
  const REP = {}, MEM = {};
  { const fp = Object.assign({}, D.pg || {}), byP = {};   // pg: 전용 정수 → 평 (지도 단지 카드와 같은 계산)
    Object.keys(fp).sort((a, b) => a - b).forEach(f => { const p = fp[f]; if (!byP[p]) byP[p] = f; REP[f] = byP[p]; (MEM[byP[p]] = MEM[byP[p]] || []).push(f); }); }
  const grp = a => REP[af(a)] || af(a);
  const UNIT = 'm';   // 평형 버튼: 위 m² · 아래 평 (m²|평 전환 버튼 없앰 12.28)
  const PYi = {}, PYc = {}; Object.entries(D.py || {}).forEach(([a, v]) => { const i = String(Math.floor(+a)); if (!v) return; const c = PYc[i] = PYc[i] || {}; c[v] = (c[v] || 0) + 1; if (!PYi[i] || c[v] > c[PYi[i]]) PYi[i] = v; });   // 같은 정수 m² 에 평이 다른 타입이 섞이면 가장 많은 쪽   // py: 확인된 공급 평 (청약홈 공고 단지) — pg 가 아직 없는 페이지도
  const PGv = k => (D.pg && D.pg[k]) || PYi[k] || Math.round(+k / 0.75 / 3.3058);   // 평: 단지 데이터(확인된 공급면적) · 아직 없으면 전용 ÷ 0.75 추정 (다음 전체 배포부터 모든 단지에 들어감)
  const tyN = k => UNIT === 'p' ? PGv(k) + '평' : (MEM[k] && MEM[k].length > 1 ? MEM[k].join('·') : k) + '㎡';   // 평 = 확인된 공급면적 (없으면 전용 ÷ 0.75 추정)
  const dong = v => {   // 동 칸 정리 (국토부 원자료): '102동(아파트)' → 102동 · '현대아이파크 101동' → 101동 · 단지 이름만 든 칸('대연동동일스위트'·'헤리츠아파트3차')은 생략
    v = String(v || '').replace(/\s*\([^)]*\)/g, '').trim();
    if (!v) return '';
    if (/^\d+$/.test(v)) return v + '동 ';
    const m = v.match(/\S*\d+동$/);
    if (m) return m[0] + ' ';
    return (v.match(/[가-힣]/g) || []).length >= 4 ? '' : v + ' ';
  };

  // ---- 평형(전용면적 정수) 목록: 기본은 84
  const cnt = {};
  S.forEach(t => { const g = grp(t[4]); cnt[g] = (cnt[g] || 0) + 1; });
  R.forEach(t => { const g = grp(t[4]); if (!(g in cnt)) cnt[g] = 0; });
  const TYPES = Object.keys(cnt).sort((a, b) => a - b);
  let cur = (() => {   // 처음 평형: 지도·실거래 카드·리스트에서 넘긴 평형(?a=) → 84㎡ → 84에 가장 가까운 평형(±5) → 전체
    let q = ''; try { q = new URLSearchParams(location.search).get('a') || ''; } catch (e) {}
    if (REP[q]) q = REP[q];
    if (TYPES.includes(q)) return q;
    if (/^\d+$/.test(q)) { const near = TYPES.filter(k => Math.abs(k - q) <= 3).sort((a, b) => Math.abs(a - q) - Math.abs(b - q)); if (near[0]) return near[0]; }   // 59·84 처럼 대표 평형으로 넘어온 경우 가장 가까운 평형
    const e = REP['84'] || '84'; if (TYPES.includes(e)) return e;
    const n = TYPES.filter(k => Math.abs(k - 84) <= 5).sort((a, b) => Math.abs(a - 84) - Math.abs(b - 84));
    return n[0] || 'all';
  })();
  let shown = 20, full = true;   // full = 목록 전용 화면 (그래프 숨김, 처음 화면) · 20건씩 · 그래프/목록 전환해도 길이 유지
  const isCur = t => cur === 'all' || grp(t[4]) === cur;
  const tyS = k => UNIT === 'p' ? (MEM[k] && MEM[k].length > 1 ? MEM[k].join('·') : k) + '㎡' : PGv(k) + '평';   // 알약 아랫줄 = 다른 단위 (12.28 시안 5)
  const curL = () => cur === 'all' ? '전체 평형' : tyN(cur);
  // 신고가 = 같은 평형에서 그때까지의 최고가를 넘은 거래 (전체 보기에서도 평형별로 판단)
  const HI = new Set(), AREAS = {};
  { const best = {}; S.slice().reverse().forEach(t => { const g = grp(t[4]); if (t[1] > (best[g] || 0)) { if (best[g]) HI.add(t); best[g] = t[1]; } }); }
  const HIJ = new Set();   // 전세 신고가 = 같은 평형 전세에서 그때까지(2011년~)의 최고 보증금을 넘은 거래
  { const best = {}; R.slice().reverse().forEach(t => { if (t[2]) return; const g = grp(t[4]); if (t[1] > (best[g] || 0)) { if (best[g]) HIJ.add(t); best[g] = t[1]; } }); }
  S.concat(R).forEach(t => (AREAS[grp(t[4])] = AREAS[grp(t[4])] || new Set()).add(t[4]));
  const AF = {}; S.concat(R).forEach(t => (AF[af(t[4])] = AF[af(t[4])] || new Set()).add(t[4]));   // 같은 전용 정수 안에 면적이 여럿이면 소수까지

  function drawTypes() {
    const box = $('types'), sl = box.scrollLeft;
    box.innerHTML = TYPES.length > 1 ? ['all', ...TYPES].map(k => `<button type="button" class="${k === cur ? 'on' : ''}" data-k="${k}">${k === 'all' ? '전체<i>평형</i>' : tyN(k) + '<i>' + tyS(k) + '</i>'}</button>`).join('') : '';
    box.scrollLeft = sl;
    box.querySelectorAll('button').forEach(b => b.onclick = () => { cur = b.dataset.k; shown = 20; draw(); });
    if (!box._init) { box._init = 1; const on = box.querySelector('.on'); if (on) box.scrollLeft = Math.max(0, on.offsetLeft - box.clientWidth / 2 + on.offsetWidth / 2); }   // 처음: 선택한 평형이 보이게
  }

  const KS = new Set(['s']);   // 거래유형 복수 선택: 's' 매매 · 'j' 전세 · 'w' 월세 (기본 매매, 하나는 꼭 남김)
  let kind = 's';   // 그래프용: 's' 매매만 · 'j' 전월세만 · 'a' 매매+전월세
  document.querySelectorAll('#kinds [data-k]').forEach(b => b.onclick = () => {
    const k = b.dataset.k;
    if (KS.has(k)) { if (KS.size === 1) return; KS.delete(k); } else KS.add(k);
    kind = !KS.has('s') ? 'j' : KS.size === 1 ? 's' : 'a';
    shown = 20; b.classList.toggle('on', KS.has(k)); draw();
  });
  const avg = a => a.length ? a.reduce((s, x) => s + x, 0) / a.length : 0;

  function draw() {
    drawTypes();
    const T = S.filter(isCur);              // 매매 (최신순, 전체 = 모든 평형)
    const RT = R.filter(isCur), J = RT.filter(t => !t[2]);   // 전월세 · 전세만
    hiLine(T, J);
    list(T, RT);
    if (!full) chart(lowOut(T), J);
  }
  const tyL = t => (D.tl && D.tl[String(t[4])]) || ((D.by >= 2020 && AF[af(t[4])].size > 1) ? String(Math.floor(t[4] * 100 + 1e-6) / 100) : af(t[4]));   // 면적은 소수 둘째 자리까지(59.9987 → 59.99), ㎡ 없이 짧게   // 청약홈 타입(84A) → 없으면 2020년 이후 여러 면적은 면적 그대로

  function hiLine(T, J) {   // 한 줄: 매매 최고 ○억 yy.mm · 전세 최고 ○억 yy.mm (넘치면 글자를 줄여 한 줄 유지)
    const mx = a => a.reduce((x, y) => !x || y[1] > x[1] ? y : x, null);
    const part = (lab, t, c) => `${lab} 최고 ` + (t ? `<b class="${c}">${won(t[1])}</b> <i>${ymL(ymOf(t[0]))}</i>` : '<b>-</b>');
    const el = $('hil');
    el.style.fontSize = '';
    el.innerHTML = part('매매', mx(T), 's') + '<span>·</span>' + part('전세', mx(J), 'j');
    for (let f = 13; el.scrollWidth > el.clientWidth && f > 10; ) el.style.fontSize = (f -= 0.5) + 'px';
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
  function list(T, RT) {   // 계약일(그 달 첫 거래만 yy.mm) · 구분 · 타입 · 금액 · 동/층 · 비고(등기 / 갱신 / 해제)
    // 계약 해제 건 (목록에만, 회색). 같은 날·금액·층·면적의 정상 거래가 있으면 '해제 후 재등록' → 해제 줄은 빼고 정상 거래에 '재등록'
    const KY = t => `${t[0]}|${t[1]}|${t[2]}|${t[4]}`, OK = new Set(T.map(KY)), RG = new Set();
    const X = (D.x || []).filter(t => AREAS[grp(t[4])] && isCur(t) && !(OK.has(KY(t)) && RG.add(KY(t))));
    const L = (KS.has('s') ? T.map(t => ['s', t]).concat(X.map(t => ['x', t])) : []).concat(RT.filter(t => KS.has(t[2] > 0 ? 'w' : 'j')).map(t => ['r', t]));
    L.sort((a, b) => soCmp(a[1], b[1])); soHead();
    const O = D.o && cur === 'all' && SK === 'd' && SD < 0   // 재건축 전 단지 거래: 전체 평형 · 계약일 최신순일 때 목록 맨 아래에 (통계·신고가엔 안 씀)
      ? (KS.has('s') ? D.o.s.map(t => ['os', t]) : []).concat((D.o.r || []).filter(t => KS.has(t[2] > 0 ? 'w' : 'j')).map(t => ['or', t])).sort((a, b) => b[1][0] - a[1][0]) : [];
    L.push(...O);
    let prev = 0, ob = 0;
    $('rows').innerHTML = L.length ? L.slice(0, shown).map(([k, t]) => {
      const ym = ymOf(t[0]), nm = SK !== 'd' || ym !== prev; prev = ym;   // 금액순이면 줄마다 연.월
      const ol = k[0] === 'o', bar = ol && !ob++ ? `<tr class="obar"><td colspan="5">재건축 전 · <b>${D.o.n}</b> <span>(${D.o.by}년 준공)</span></td></tr>` : '';
      if (bar) prev = ym;
      const d = bar + `<tr class="${nm || bar ? 'm1' : ''}${ol ? ' old' : ''}"><td class="dt"><b>${nm || bar ? ymL(ym) : ''}</b><span>${String(t[0]).slice(6)}</span></td>`;
      if (k === 'os') return d + `<td class="p"><span class="kd s">매매</span><span class="pv">${won(t[1])}</span></td><td class="ty">${af(t[4])}</td><td class="df">${dong(t[3])}${t[2]}층</td><td class="nt"></td></tr>`;
      if (k === 'or') { const w = t[2] > 0; return d + `<td class="p ${w ? 'w' : 'j'}"><span class="kd ${w ? 'w' : 'j'}">${w ? '월세' : '전세'}</span>${w ? won(t[1]) + '/' + t[2].toLocaleString() : '<span class="pv">' + won(t[1]) + '</span>'}</td><td class="ty">${af(t[4])}</td><td class="df">${t[3]}층</td><td class="nt"></td></tr>`; }
      if (k === 'x') return d + `<td class="p xr"><span class="kd x">매매</span><span class="pv">${won(t[1])}</span></td>` +
        `<td class="ty xr">${tyL(t)}</td><td class="df xr">${dong(t[3])}${t[2]}층</td><td class="nt"><span class="nb xb">해제</span></td></tr>`;
      if (k === 's') return d + `<td class="p"><span class="kd ${t[6] ? 'b' : 's'}">${t[6] ? '분양권' : '매매'}</span><span class="pv">${won(t[1])}</span>${HI.has(t) ? '<span class="stk">신고가</span>' : ''}</td>` +
        `<td class="ty">${tyL(t)}</td><td class="df">${dong(t[3])}${t[2]}층</td><td class="nt">${RG.has(KY(t)) ? '<span class="nb">재등록</span>' : t[5] ? '<span class="nb">등기</span>' : ''}</td></tr>`;
      const w = t[2] > 0;
      return d + `<td class="p ${w ? 'w' : 'j'}"><span class="kd ${w ? 'w' : 'j'}">${w ? '월세' : '전세'}</span>${w ? won(t[1]) + '/' + t[2].toLocaleString() : '<span class="pv">' + won(t[1]) + '</span>' + (HIJ.has(t) ? '<span class="stk">신고가</span>' : '')}</td>` +
        `<td class="ty">${tyL(t)}</td><td class="df">${t[3]}층</td><td class="nt">${t[5] ? '<span class="nb">갱신</span>' : ''}</td></tr>`;
    }).join('') : `<tr><td colspan="5" class="none">${curL()} ${['s', 'j', 'w'].filter(k => KS.has(k)).map(k => ({ s: '매매', j: '전세', w: '월세' })[k]).join('·')} 거래가 없습니다</td></tr>`;
    const tb = $('rows').closest('table');   // 신고가 스티커 열 맞춤: 보이는 금액 중 가장 긴 폭
    tb.style.setProperty('--pvw', '0px');
    tb.style.setProperty('--pvw', Math.max(0, ...[...tb.querySelectorAll('.pv')].map(e => e.getBoundingClientRect().width)) + 'px');
    const mb = $('more');
    mb.style.display = shown < L.length ? '' : 'none';
    mb.textContent = `더보기 (${(L.length - shown).toLocaleString()}건 남음)`;
    mb.onclick = () => { shown += 20; draw(); };
  }

  // 그래프 월평균에서 튀는 낮은 매매 빼기 (직거래·특수거래 등): 같은 평형 앞뒤 6개월(적으면 12개월) 다른 거래 3건 이상의 중간값보다 30% 넘게 낮으면 제외 — 목록엔 그대로
  function lowOut(T) {
    const by = {};
    T.forEach(t => { const k = grp(t[4]); (by[k] = by[k] || []).push([mIdx(ymOf(t[0])), t[1], t]); });
    return T.filter(t => {
      const L = by[grp(t[4])], m = mIdx(ymOf(t[0]));
      for (const w of [6, 12]) {
        const nb = L.filter(x => x[2] !== t && Math.abs(x[0] - m) <= w).map(x => x[1]).sort((a, b) => a - b);
        if (nb.length < 3) continue;
        const h = nb.length >> 1, md = nb.length % 2 ? nb[h] : (nb[h - 1] + nb[h]) / 2;
        return t[1] >= md * 0.7;
      }
      return true;
    });
  }

  // ---- 그래프: 매매 월평균(파랑) + 전세 월평균(초록) 동시, 아래 = 선택한 쪽 거래량 막대 (가로축은 실제 시간)
  // 그래프를 처음 볼 때·평형을 바꿀 때: 선을 왼쪽부터 그려 나감 (막대는 살짝 나타남) — 처음엔 화면에 들어올 때 · 움직임 줄이기 설정이면 안 함
  let lineSeen = false, lineIO = null;
  function linePlay(box, svg) {
    if (!svg.animate || (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches)) return;
    const go = () => {
      svg.querySelectorAll('path.ln').forEach((p, k) => p.animate([{ strokeDasharray: '1 1', strokeDashoffset: 1 }, { strokeDasharray: '1 1', strokeDashoffset: 0 }], { duration: 1500, delay: k * 150, easing: 'cubic-bezier(.35,.6,.25,1)', fill: 'backwards' }));
      svg.querySelectorAll('rect.vb').forEach(r => r.animate([{ opacity: 0 }, { opacity: 1 }], { duration: 500, easing: 'ease-out' }));
    };
    if (lineSeen || !('IntersectionObserver' in window)) { lineSeen = true; go(); return; }
    svg.querySelectorAll('path.ln').forEach(p => { p.style.strokeDasharray = '1 1'; p.style.strokeDashoffset = '1'; });   // 화면에 들어오기 전엔 선을 숨겨 둠
    if (lineIO) lineIO.disconnect();
    const io = lineIO = new IntersectionObserver(es => { if (!es.some(e => e.isIntersecting)) return; io.disconnect(); lineSeen = true;
      svg.querySelectorAll('path.ln').forEach(p => { p.style.strokeDasharray = p.style.strokeDashoffset = ''; }); go(); }, { threshold: .35 });
    io.observe(box);
  }
  function chart(T, J) {
    const box = $('chart'), svg = $('svg'), tip = $('tip'), rngEl = $('rng');
    const bs = {}, bj = {};
    T.forEach(t => { const ym = ymOf(t[0]); (bs[ym] = bs[ym] || []).push(t[1]); });
    J.forEach(t => { const ym = ymOf(t[0]); (bj[ym] = bj[ym] || []).push(t[1]); });
    const M = [...new Set([...Object.keys(bs), ...Object.keys(bj)])].map(Number).sort((a, b) => a - b)
      .map(ym => ({ ym, s: bs[ym] ? avg(bs[ym]) : null, sn: (bs[ym] || []).length, j: bj[ym] ? avg(bj[ym]) : null, jn: (bj[ym] || []).length }));
    if (!M.length) { box.classList.add('empty'); svg.innerHTML = ''; tip.style.display = rngEl.style.display = 'none'; svg.style.display = 'none'; if (!box.querySelector('.msg')) box.insertAdjacentHTML('beforeend', '<div class="msg">거래가 없습니다</div>'); return; }
    box.classList.remove('empty'); svg.style.display = ''; const msg = box.querySelector('.msg'); if (msg) msg.remove();
    const K = kind === 'j' ? 'j' : 's', KN = K + 'n', ALL = kind === 'a';
    const W = svg.clientWidth || 660, H = svg.clientHeight || 250;
    const P = { l: 44, r: 12, t: 40, b: 22 }, VH = 40, PB = H - P.b - VH - 10, vb = H - P.b;
    const m0 = mIdx(M[0].ym), m1 = Math.max(mIdx(M[M.length - 1].ym), m0 + 1);
    const xs = i => P.l + (W - P.l - P.r) * (mIdx(M[i].ym) - m0) / (m1 - m0);
    const xm = m => P.l + (W - P.l - P.r) * (m - m0) / (m1 - m0);
    const vals = M.flatMap(m => [m.s, m.j]).filter(v => v !== null);
    let mn = Math.min(...vals), mx = Math.max(...vals);
    if (mx - mn < mx * 0.1) { mn -= mx * 0.05; mx += mx * 0.05; }
    mn *= 0.97; mx *= 1.02;
    const ys = v => P.t + (PB - P.t) * (1 - (v - mn) / (mx - mn));
    const cntOf = m => ALL ? m.sn + m.jn : m[KN], nmax = Math.max(1, ...M.map(cntOf)), vs = n => VH * n / nmax;
    let g = '';
    for (let k = 0; k < 4; k++) { const v = mn + (mx - mn) * k / 3; g += `<line x1="${P.l}" x2="${W - P.r}" y1="${ys(v)}" y2="${ys(v)}" stroke="#eef0f4"/><text x="${P.l - 6}" y="${ys(v) + 4}" font-size="10" text-anchor="end" fill="#8a94a3">${eok(v)}</text>`; }
    g += `<text x="${P.l - 6}" y="${vb - 2}" font-size="10" text-anchor="end" fill="#8a94a3">거래량</text><line x1="${P.l}" x2="${W - P.r}" y1="${vb}" y2="${vb}" stroke="#e3e7ee"/>`;
    const y0 = Math.floor(M[0].ym / 100), y1 = Math.floor(M[M.length - 1].ym / 100), step = Math.max(1, Math.ceil((y1 - y0 + 1) / 6));
    for (let y = y0 + (M[0].ym % 100 > 1 ? 1 : 0); y <= y1; y += step) { const x = xm(y * 12); if (x >= P.l && x <= W - P.r) g += `<line x1="${x}" x2="${x}" y1="${vb}" y2="${vb + 4}" stroke="#c9d0da"/><text x="${x}" y="${H - 6}" font-size="10" text-anchor="middle" fill="#8a94a3">${String(y).slice(2)}년</text>`; }
    const bw = Math.max(1.2, Math.min(8, (W - P.l - P.r) / (m1 - m0 + 1) * 0.7));
    const bar = (i, y, h, c) => `<rect class="vb" data-i="${i}" data-c="${c}" x="${xs(i) - bw / 2}" y="${y}" width="${bw}" height="${h}" rx="1" fill="${c}"/>`;
    const bars = M.map((m, i) => ALL ? (m.sn ? bar(i, vb - vs(m.sn), vs(m.sn), '#c9d2e4') : '') + (m.jn ? bar(i, vb - vs(m.sn + m.jn), vs(m.jn), '#c4e3d9') : '')
      : m[KN] ? bar(i, vb - vs(m[KN]), vs(m[KN]), '#c9d2e4') : '').join('');
    const line = (key, col, w) => { const pts = M.map((m, i) => m[key] === null ? null : [xs(i), ys(m[key])]).filter(Boolean); return pts.length ? `<path d="${pts.map((p, i) => (i ? 'L' : 'M') + p[0].toFixed(1) + ',' + p[1].toFixed(1)).join('')}" pathLength="1" class="ln" fill="none" stroke="${col}" stroke-width="${w}" stroke-linejoin="round"/>` : ''; };
    const front = ALL ? line('j', '#0f9b7a', 2.1) + line('s', '#2754d6', 2.2) : K === 's' ? line('j', '#0f9b7a', 1.6) + line('s', '#2754d6', 2.2) : line('s', '#2754d6', 1.6) + line('j', '#0f9b7a', 2.2);
    svg.innerHTML = g + '<path id="area" d=""/>' + bars + front +
      '<line id="vl" stroke="#2c3563" stroke-dasharray="3 3" style="display:none"/><line id="vl2" stroke="#2c3563" stroke-dasharray="3 3" style="display:none"/>' +
      '<circle id="dot" r="5" fill="#2754d6" stroke="#fff" stroke-width="2" style="display:none"/><circle id="dotj" r="5" fill="#0f9b7a" stroke="#fff" stroke-width="2" style="display:none"/><circle id="dot2" r="5" fill="#2c3563" stroke="#fff" stroke-width="2" style="display:none"/>';
    linePlay(box, svg);
    const q = id => svg.querySelector('#' + id);
    const idx = cx => { const r = svg.getBoundingClientRect(), x = cx - r.left; let bi = 0, bd = 1e9; M.forEach((m, i) => { const d = Math.abs(xs(i) - x); if (d < bd) { bd = d; bi = i; } }); return bi; };
    const vline = (i, vl) => { const l = q(vl); l.setAttribute('x1', xs(i)); l.setAttribute('x2', xs(i)); l.setAttribute('y1', P.t - 6); l.setAttribute('y2', vb); l.style.display = ''; };
    const dot = (id, i, v) => { const d = q(id); if (v === null) { d.style.display = 'none'; return; } d.setAttribute('cx', xs(i)); d.setAttribute('cy', ys(v)); d.style.display = ''; };
    const paint = f => svg.querySelectorAll('.vb').forEach(b => b.setAttribute('fill', f(+b.dataset.i) || b.dataset.c));
    function one(i) {                                       // 그 달 매매·전세 평균
      q('dot2').style.display = q('vl2').style.display = 'none'; q('area').setAttribute('d', ''); rngEl.style.display = 'none';
      paint(j => j === i ? '#2c3563' : null);
      const m = M[i]; vline(i, 'vl'); dot('dot', i, m.s); dot('dotj', i, m.j);
      tip.innerHTML = `${String(m.ym).slice(0, 4)}년 ${+String(m.ym).slice(4)}월` +
        (m.s !== null ? `<b>매매 ${eok(m.s)} <small>${m.sn}건</small></b>` : '') + (m.j !== null ? `<b class="jt">전세 ${eok(m.j)} <small>${m.jn}건</small></b>` : '');
      tip.style.display = 'block';
      const top = Math.min(...[m.s, m.j].filter(v => v !== null).map(ys));
      tip.style.left = Math.max(64, Math.min(W - 60, xs(i))) + 'px'; tip.style.top = Math.max(60, top + 2) + 'px';
    }
    function two(a, b) {                                    // 기간 상승액 · 상승률 (선택한 쪽: 매매 또는 전세)
      if (a > b) [a, b] = [b, a];
      while (a < b && M[a][K] === null) a++;
      while (b > a && M[b][K] === null) b--;
      if (a === b) return one(a);
      tip.style.display = 'none'; q('dotj').style.display = 'none';
      vline(a, 'vl'); vline(b, 'vl2'); dot('dot', a, M[a][K]); dot('dot2', b, M[b][K]);
      paint(j => j >= a && j <= b ? '#2c3563' : '#dde3ee');
      const A = M[a], B = M[b], diff = B[K] - A[K], pct = diff / A[K] * 100, up = diff >= 0, sg = up ? '+' : '-';
      const seg = M.slice(a, b + 1).map((m, k) => m[K] === null ? null : `${xs(a + k)},${ys(m[K])}`).filter(Boolean).join(' L');
      q('area').setAttribute('d', `M${xs(a)},${PB} L${seg} L${xs(b)},${PB} Z`);
      q('area').setAttribute('fill', up ? 'rgba(224,71,44,.14)' : 'rgba(39,84,214,.14)');
      rngEl.innerHTML = `${K === 's' ? '매매' : '전세'} ${ymL(A.ym)}~${ymL(B.ym)} (${mdiff(A.ym, B.ym)})&nbsp; <b class="${up ? 'up' : 'dn'}">${sg}${(Math.abs(diff) / 10000).toFixed(2)}억 (${sg}${Math.round(Math.abs(pct))}%)</b>`;
      rngEl.style.display = 'block';
    }
    const touch = e => { const t = e.touches; if (t.length >= 2) { e.preventDefault(); two(idx(t[0].clientX), idx(t[1].clientX)); } else if (t.length === 1) { const i = idx(t[0].clientX); hapticTick(svg, i); one(i); } };
    if (!svg._bound) { svg.addEventListener('touchstart', e => svg._h(e), { passive: false }); svg.addEventListener('touchmove', e => svg._h(e), { passive: false }); svg._bound = 1; }
    svg._h = touch;
    let drag = null;
    svg.onmousedown = e => { drag = idx(e.clientX); };
    svg.onmousemove = e => { if (drag !== null && e.buttons) two(drag, idx(e.clientX)); };   // 마우스를 올리기만 해서는 안 뜸 (누를 때만)
    svg.onmouseup = e => { const j = idx(e.clientX); if (drag === j) one(j); drag = null; };
    // 처음에는 시세 표시 없이 (그래프를 누를 때만)
    tip.style.display = rngEl.style.display = 'none'; q('area').setAttribute('d', '');
    ['dot', 'dot2', 'dotj', 'vl', 'vl2'].forEach(id => q(id).style.display = 'none');
    paint(() => null);
  }

  // ---- 거래 활발도 (매매 전체 타입)
  (function fixOld() {   // 예전 틀(apt.html)로 만든 페이지 — 다음 전체 배포 전까지: 새 머리(결론 문장·공유 버튼 위)를 JS 로 만듦 (12.28)
    const a = $('act'); if (!a || $('acth')) return;
    const st = a.querySelector('.sec-t'), btn = $('sumshare'), f = $('actf');
    if (st) { const h = document.createElement('div'); h.className = 'ahd'; h.innerHTML = '<div><small class="ak" id="actk"></small><h2 id="acth"></h2></div>'; st.replaceWith(h); if (btn) { btn.classList.add('pico'); btn.setAttribute('aria-label', '공유'); btn.querySelectorAll('svg~*').forEach(x => x.remove()); [...btn.childNodes].forEach(x => { if (x.nodeType === 3) x.remove(); }); h.appendChild(btn); } }
    if (btn && !btn.textContent.trim()) btn.append('공유');   // 공유 버튼은 기호 + '공유' (12.29 통일)
    if (f) f.remove();
    const pc = $('ppc'), ps = pc && pc.querySelector('.sec-t');
    if (ps) { const d = `${TODAY.slice(2, 4)}.${TODAY.slice(4, 6)}.${TODAY.slice(6, 8)}`; ps.outerHTML = `<small class="ak">59·84 평당가 · 최근 3개월 매매 평균 · ${d} 기준</small><h2 class="ah" id="pph"></h2>`; }
  })();

  (function act() {   // 실거래 신고는 계약 후 30일까지 → 최근 한 달은 덜 들어와 있어 30일 앞당긴 3개월·1년으로 (거래활발도 순위 스티커와 같은 기준)
    const le = ago(30), l3 = ago(30 + 92), l1 = ago(30 + 365), md = d => `${+String(d).slice(4, 6)}.${+String(d).slice(6, 8)}`;
    const inW = t => t[0] > l1 && t[0] <= le;
    const PREI = S.some(t => t[6] && inW(t));   // 입주한 단지: 1년 안 분양권(입주 전·등기 전 전매)도 늘 셈 (12.29 — 거래활발도 순위와 같은 기준)   // 새 입주 단지: 1년 거래 대부분이 분양권(등기 전 전매)이면 분양권도 셈 (12.29 드파인광안)
    const SM = S;   // 보통은 매매만 (분양권·입주권 제외 — 거래활발도 순위와 같은 기준)
    const c3 = SM.filter(t => t[0] > l3 && t[0] <= le).length, c1 = SM.filter(t => t[0] > l1 && t[0] <= le).length;
    const q = c1 ? c3 * 4 / c1 : 0, ch = c1 ? Math.round((q - 1) * 100) : 0;   // 최근 3개월 속도(×4) ÷ 1년 — 최대 4배 (1년 안에 3개월이 들어 있음)
    const rt = n => D.hh ? (n / D.hh * 100).toFixed(1) + '%' : '';
    $('actk').textContent = `거래 활발도${PREI ? ' · 분양권 포함' : ''} · 신고 끝난 한 달 전(~${md(le)})까지`;
    const w = !c1 ? '' : Math.abs(ch) < 5 ? '<span class="a0">평소와 비슷해요</span>' : ch > 0 ? `<span class="aup">${ch >= 30 ? '크게' : '조금'} 늘었어요</span>` : `<span class="adn">${ch <= -30 ? '크게' : '조금'} 줄었어요</span>`;
    $('acth').innerHTML = c1 ? `최근에 거래가 ${w} <small>(${ch > 0 ? '+' : ch < 0 ? '−' : ''}${Math.abs(ch)}%)</small>` : '최근 1년 거래가 없어요';
    // 막대: 1년 평균 = 초록 원. 1.6배까지 원은 가운데, 넘으면 막대 끝은 80→90%(4배)로만 늘고 원이 왼쪽으로 — 오른쪽 10%는 늘 비움 (12.28)
    const e = q <= 1.6 ? 50 * q : 80 + 10 * (Math.min(q, 4) - 1.6) / 2.4, mk = q <= 1.6 ? 50 : e / q;
    $('actb').innerHTML = `<div class="atop"><span><small>3개월</small> <b class="c3">${c3}건</b>${D.hh ? ` <i>(${rt(c3)} · 1년 기준 <em>${rt(c3 * 4)}</em>)</i>` : ''}</span>` +
      `<span><small>1년</small> <b class="g1">${c1}건</b></span></div>` +
      (c1 ? `<div class="abar"><i style="width:${e.toFixed(1)}%"></i><b style="left:${mk.toFixed(2)}%"></b></div><div class="alab"><span style="left:${mk.toFixed(2)}%">최근 1년${D.hh ? ' ' + rt(c1) : ''}</span></div>` : '');
  })();

  (function pp() {   // 59·84 평당가 — 최근 3개월 매매, 공급면적 평형을 아는 거래만 (둘 중 하나라도 없으면 칸을 숨김)
    const PY = D.py || {};
    const pyOf = a => { for (const k in PY) if (Math.abs(+k - a) < 0.006) return PY[k]; return 0; };
    const est = a => Math.round(a / 0.75 / 3.3058);   // 공급면적을 모르면 실거래 카드와 같은 추정 평형 (전용률 75%)
    const pick = f => { const g = { 59: [], 84: [] }; S.forEach(t => { const ty = Math.floor(t[4]), py = f(t[4]); if (t[0] >= d92 && py && g[ty]) g[ty].push([t[1], py]); }); return g; };
    let g = pick(pyOf), EST = false;
    if (!g[59].length || !g[84].length) { g = pick(est); EST = true; }   // 둘 중 하나라도 모르면 두 평형 모두 추정 평형으로 (섞지 않음)
    if (!g[59].length || !g[84].length) return;
    const avg = v => v.reduce((a, b) => a + b, 0) / v.length;   // 평균 (사이트 전체 평균으로 통일)
    const mode = v => { const c = {}; v.forEach(x => { c[x] = (c[x] || 0) + 1; }); return +Object.keys(c).sort((a, b) => c[b] - c[a])[0]; };
    const one = ty => { const v = g[ty]; return { n: v.length, p: avg(v.map(x => x[0])), u: Math.round(avg(v.map(x => x[0] / x[1]))), py: mode(v.map(x => x[1])) }; };
    const a = one(59), b = one(84), hi = a.u > b.u ? 59 : b.u > a.u ? 84 : 0;
    const won = v => Math.round(v).toLocaleString('ko-KR');
    const eok = v => { const e = Math.floor(v / 10000), m = Math.round(v % 10000); return (e ? e + '억' : '') + (m ? (e ? ' ' : '') + m.toLocaleString('ko-KR') : ''); };
    const r = hi ? (Math.max(a.u, b.u) / Math.min(a.u, b.u) - 1) * 100 : 0, mx = Math.max(a.u, b.u), same = r < 1;   // 1% 안쪽이면 '비슷해요'
    const row = (ty, x) => { const on = !same && hi === ty; return `<div class="pr${on ? ' on' : ''}"><div><b>${ty}타입</b> <i>${x.py}평 · ${x.n}건 · ${eok(x.p)}</i><span>${won(x.u)}만</span></div><div class="pbar"><i style="width:${Math.max(8, 90 * (1 - (mx - x.u) / mx * 2)).toFixed(1)}%"></i></div></div>`; };
    $('pph').innerHTML = same ? `59·84 평당가가 <span class="a0">비슷해요</span> <small>평당 ${won(Math.abs(a.u - b.u))}만 차이</small>`
      : `<span class="aup">${hi}</span>가 평당 <span class="aup">${r.toFixed(1)}%</span> 비싸요 <small>평당 +${won(Math.abs(a.u - b.u))}만</small>`;
    $('ppb').innerHTML = row(59, a) + row(84, b);   // 추정 평형 문구는 안 보임 (12.29)
    $('ppc').hidden = false;
  })();


  // 탭: 실거래 · 단지분석 (주소 #a 로 단지분석 바로 열기)
  const tabs = $('tabs'), tb = document.querySelector('.topbar');
  const setTab = t => {
    tabs.querySelectorAll('[data-t]').forEach(x => x.classList.toggle('on', x.dataset.t === t));
    $('pane-a').hidden = t !== 'a'; $('sale').hidden = t === 'a';
    if (t !== 'a') draw();
  };
  tabs.querySelectorAll('[data-t]').forEach(b => b.onclick = () => {
    setTab(b.dataset.t);
    try { history.replaceState(null, '', b.dataset.t === 'a' ? '#a' : location.pathname + location.search); } catch (e) {}
    const y = tabs.getBoundingClientRect().top + window.scrollY - (tb ? tb.offsetHeight : 0);
    if (window.scrollY > y) window.scrollTo(0, y);   // 탭 줄이 위에 붙어 있을 때 바꾸면 내용 맨 위부터
  });
  function setFull(f) { full = f; $('sale').classList.toggle('full', f); $('back').textContent = f ? '그래프' : '목록'; }
  function toSale() {   // 실거래 카드 맨 위(필터)가 탭 줄 바로 아래 오도록
    const y = $('sale').getBoundingClientRect().top + window.scrollY - (tb ? tb.offsetHeight : 0) - 6;
    window.scrollTo(0, Math.max(0, y));
  }
  $('back').onclick = () => { setFull(!full); draw(); toSale(); };   // 목록 길이(shown)는 그대로

  if (location.hash === '#a') setTab('a'); else draw();
  const fitL = () => {   // 주차·학교·역 줄: 넘치면 주차를 빼고, 그래도 넘치면 학교·역 이름 뒤를 … (분은 남김)
    const l = $('lns'); if (!l) return;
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
  document.addEventListener('click', e => {   // 공동통학구역 '외 N' — 학교 목록 펼치기 (fitL 이 줄을 다시 그려도 되게 위임)
    const b = e.target.closest('.sx'), p = $('sxp'); if (!b || !p) return;
    p.hidden = !p.hidden;
    document.querySelectorAll('.sx').forEach(x => x.setAttribute('aria-expanded', String(!p.hidden)));
  });
  let rw = window.innerWidth;
  window.addEventListener('resize', () => { if (window.innerWidth !== rw) { rw = window.innerWidth; fitL(); if (!$('sale').hidden) draw(); } });
})();

// 단지 정보 이미지 공유 — 두 장 (매매가 순위·59·84 평당가가 둘 다 없으면 한 장): ① 기본정보 + 매매가 순위·거래 활발도·59·84 ② 기본정보 + 주변 정보·중학교 진학실적 (주변 시세는 뺌 · 12.28)
const CAP2 = ['npoi', 'mid'];   // 두 번째 장에 들어가는 카드 (주변 시세는 이미지에서 뺌)
async function capSummary(part) {
  const el = document.getElementById('summary');
  const canvas = await html2canvas(el, {
    scale: 2, backgroundColor: '#eef1f4', useCORS: true, windowWidth: 420, scrollX: 0, scrollY: -window.scrollY,
    onclone: doc => {
      const c = doc.getElementById('summary');
      c.querySelectorAll('#tabs, #sale, #nprc').forEach(x => x.remove());   // 이미지: 단지 정보 + 단지분석만 (주변 시세 뺌)
      const pa = c.querySelector('#pane-a'); if (pa) pa.hidden = false;
      if (part) [...pa.children].forEach(x => { if (CAP2.includes(x.id) !== (part === 2)) x.remove(); });
      c.style.width = '400px'; c.style.padding = '16px';
      const br = doc.querySelector('.topbar .brand');
      if (br) { const b = br.cloneNode(true); b.classList.add('cap-brand'); c.insertBefore(b, c.firstChild); capLogo(b); }
      c.querySelectorAll('.aside, .pshr, .favs, #mid .note').forEach(x => x.style.display = 'none');
      c.querySelectorAll('.card').forEach(x => x.style.marginBottom = '8px');   // 큰 흰 카드 사이 간격 8px 로 통일 (맨 위 카드만 12px 이던 것 · 12.29)   // 중학교 진학실적 아래 작은 안내도 뺌 (12.29)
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
    const has1 = ['rank', 'ppc'].some(id => { const x = document.getElementById(id); return x && !x.hidden; });   // 매매가 순위·59·84 평당가가 둘 다 없으면 첫 장이 짧아서 한 장으로 (12.31)
    const blobs = has2 && has1 ? [await capSummary(1), await capSummary(2)] : [await capSummary(0)];
    const name = ((document.querySelector('h1') || {}).textContent || '단지').trim();
    const files = blobs.map((b, i) => new File([b], `${name}_${TODAY}${blobs.length > 1 ? '_' + (i + 1) : ''}.png`, { type: 'image/png' }));
    ndEv('apt');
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
