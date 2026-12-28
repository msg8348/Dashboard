// 단지분석 '주변 시세': 같은 시군구 최근 1년 59·84타입 단지별 최고가 Top 5 (near/{시군구}.json)
(() => {
  const s = document.getElementById('nprc'); if (!s) return;
  const $ = id => document.getElementById(id);
  const esc = x => String(x).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  const won = v => { const e = Math.floor(v / 10000), r = v % 10000; return (e ? e + '억' : '') + (r ? (e ? ' ' : '') + r.toLocaleString() : '') || '0'; };
  const me = s.dataset.self, base = s.dataset.base || '';
  const ym = v => !v ? '' : v.length >= 6 ? `${v.slice(2, 4)}.${v.slice(4, 6)}` : `${v}년`;   // 입주 26.08 (월 모르면 2008년)
  const v = typeof TODAY !== 'undefined' ? TODAY : '';
  const emb = document.getElementById('nrdata');   // 반경 2km (페이지에 들어 있음) · 없으면 같은 구 파일
  (emb ? Promise.resolve(Object.assign(JSON.parse(emb.textContent), { r: 2 })) : fetch(s.dataset.src + '?v=' + v).then(r => r.ok ? r.json() : null)).then(d => {
    const tys = d ? ['59', '84'].filter(t => (d[t] || []).length) : [];
    if (!tys.length) return;
    let T = tys.find(t => d[t].some(r => r[4] === me)) || (tys.includes('84') ? '84' : tys[0]);
    $('nprg').textContent = `${d.r ? `반경 ${d.r}km · ` : d.g ? d.g + ' · ' : ''}최근 1년 최고가 순`;
    const draw = () => {
      const sg = $('nseg');   // 버튼은 한 번만 만들고 'on' 만 바꿈 — 다시 만들면 공통 선택칸(search.js .sgth)이 지워져 선택 표시가 안 보였음 (12.28)
      if (!sg.querySelector('button')) sg.innerHTML = tys.map(t => `<button type="button" data-t="${t}">${t}타입</button>`).join('');
      sg.querySelectorAll('button').forEach(b => b.classList.toggle('on', b.dataset.t === T));
      $('nrows').innerHTML = d[T].map((r, i) => `<tr${r[4] === me ? ' class="me"' : ''}><td><a href="${base}${esc(r[4])}.html">${i < 5 ? `${i + 1}. ` : ''}${esc(r[0])}</a><small>${r[8] ? '<i class="npre">분양권</i>' : ''}${(d.r ? [r.length < 9 ? r[1] : ym(r[7]), r[6] ? r[6].toLocaleString() + '세대' : '', r[4] === me ? '이 단지' : r[5] + 'km'] : [r[1], r[5] ? r[5].toLocaleString() + '세대' : '', r[6]]).filter(Boolean).map(esc).join(' · ')}</small></td>`
        + `<td class="p"><b>${won(r[2])}</b><small>${r[3].slice(2, 4)}.${r[3].slice(4, 6)}.${r[3].slice(6)}</small></td></tr>`).join('');
      $('nseg').querySelectorAll('button').forEach(b => b.onclick = () => { T = b.dataset.t; draw(); });
    };
    draw(); s.hidden = false;
  }).catch(() => {});
})();
// 단지분석 '주변 정보': 목록형 (시안 2) + 결론 문장 · 초품아급(초등 5분 이내) · 역세권(역 10분 이내) 꼬리표 (12.28)
(() => {
  const sec = document.getElementById('npoi'), box = sec && sec.querySelector('.npoi'); if (!box || box.dataset.v) return;
  const esc = x => String(x).replace(/[&<>"]/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' })[c]);
  const KIND = { '🏫': '초등학교', '🚇': '지하철', '🚌': '버스', '📚': '500m 안', '🍽️': '500m 안', '🛒': '대형마트' };
  let sc = null, st = null; const cp = sec.dataset.cp === '1';
  const rows = [...box.children].map(d => {
    const t = d.textContent.trim(), e = Object.keys(KIND).find(k => t.startsWith(k)); if (!e || e === '🚌') return '';   // 버스 정류장은 뺌 (12.28)
    const m = t.slice(e.length).trim().match(/^(.*?)\s*(\d+)\s*(분|곳)$/), nm = m ? m[1] : t.slice(e.length).trim(), n = m ? +m[2] : null, u = m ? m[3] : '';
    let tag = '', g = false, nn = nm === '버스' ? '버스 정류장' : nm, kd = e === '🚌' ? '' : KIND[e];
    if (e === '🏫') { nn = nm.replace(/초$/, '초등학교'); kd = ''; if (n != null) { sc = n; if (cp) { tag += '<span class="asg stg s1">초품아</span>'; g = true; } else if (n <= 5) { tag += '<span class="asg stg">초품아급</span>'; g = true; } } }   // 초품아: 단지 땅과 학교 땅이 맞닿음 (지적도 판정)
    if (e === '🚇' && n != null) { st = n; if (n <= 10) { tag = `<span class="asg stg${n <= 5 ? ' s1' : ''}">${n <= 5 ? '초역세' : '역세'}</span>`; g = true; } }   // 위 단지 정보와 같은 기준 (5분 초역세 · 10분 역세)
    if (e === '📚' && n >= 100) tag = '<span class="asg stg">학원밀집</span>';
    if (e === '🍽️' && n >= 200) tag = '<span class="asg stg">상권우수</span>';
    return `<div class="nr"><span class="ne">${e}</span><b>${esc(nn)}</b>${tag}<i>${kd}</i><em${g ? ' class="g"' : ''}>${n != null ? n + u : ''}</em></div>`;
  }).join('');
  if (!rows) { sec.hidden = true; return; }   // 버스만 있던 단지
  const nearS = sc != null && (cp || sc <= 5), nearT = st != null && st <= 10;
  const h = nearS && nearT ? '초등학교·지하철역 <span class="g">모두 가까워요</span>'
    : cp ? `초등학교가 <span class="g">단지와 맞닿아 있어요</span> <small>· 걸어서 ${sc}분</small>`
    : nearT && sc != null ? `지하철역 <span class="g">걸어서 ${st}분</span> <small>· 초등학교 ${sc}분</small>`
    : sc != null ? `초등학교 <span${nearS ? ' class="g"' : ''}>걸어서 ${sc}분</span>${st != null ? ` <small>· 지하철역 ${st}분</small>` : ''}`
    : st != null ? `지하철역 <span${nearT ? ' class="g"' : ''}>걸어서 ${st}분</span>` : '주변 정보';
  const t = sec.querySelector('.sec-t');
  if (t) t.outerHTML = `<small class="ak">주변 정보 · 걸어서</small><h2 class="ah">${h}</h2>`;
  box.innerHTML = rows; box.className = 'npoi nl'; box.dataset.v = '2';
  sec.querySelectorAll('.note').forEach(x => x.remove());   // 아래 작은 글씨 안내 생략 (각 줄에 '500m 안' 표시)
})();
document.addEventListener('touchstart', () => {}, { passive: true });   // iOS Safari: 버튼 :active(눌림 효과)가 터치에도 보이게
