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
document.addEventListener('touchstart', () => {}, { passive: true });   // iOS Safari: 버튼 :active(눌림 효과)가 터치에도 보이게
