// 카페 자동 업로드 (AutoPost.yml) — 화면 없는 브라우저로 카페 공유 페이지를 열고 window.AUTO() 를 부름
// 환경변수: SHARE_PATH (숨은 주소 — 값은 찍지 않음), TOK (서버가 GitHub 확인 후 준 2시간 로그인), DRY=1 이면 연습 (안 올림)
// 그날 실거래 공개가 아직이면 5분마다 다시 확인 (최대 WAIT_MIN 분)
// 로그는 공개 저장소에 남으므로 카페 이름·주소는 찍지 않음 (카페 번호 · 지역 · 결과만)
const { chromium } = require('playwright');

const share = (process.env.SHARE_PATH || '').replace(/[^A-Za-z0-9_-]/g, '');
const job = /^(hi:[sj]:(84|59|74|0)|pop:(lm|ty))$/.test(process.env.JOB || '') ? process.env.JOB : '';   // 최고가 · 인기 글 (카페 공유 화면 버튼으로 요청 · 1.2)
const JL = job ? (job[0] === 'h' ? '최고가' : '인기') + ' 글 · ' : '';
const tok = process.env.TOK || '', dry = process.env.DRY === '1', wv = process.env.WV === '1', waitMin = +(process.env.WAIT_MIN || 180);
if (share.length < 12 || !tok) { console.log('설정 없음 (SHARE_PATH · TOK)'); process.exit(1); }
const url = `https://nextdoorprice.com/${share}/#cafe`;
const sleep = ms => new Promise(r => setTimeout(r, ms));
const NVA = 'https://nextdoorprice-push.newreds22.workers.dev';
const names = xs => {   // 실패한 지역 이름: 같은 이름은 ×2 · 길면 '외 N곳' (알림 본문이 잘리지 않게 이름 부분 40자 안)
  const c = new Map(); xs.forEach(x => { const l = x.l || x.x; c.set(l, (c.get(l) || 0) + 1); });
  const ls = [...c].map(([l, n]) => n > 1 ? `${l}×${n}` : l), out = []; let len = 0, left = xs.length;
  for (const [k, l] of ls.entries()) { if (out.length && len + l.length + 2 > 40) break; out.push(l); len += l.length + 2; left -= c.get([...c.keys()][k]); }
  return out.join(', ') + (left > 0 ? ` 외 ${left}곳` : '');
};
const notify = async (title, body) => {   // 운영자 휴대폰에 결과 알림 (카페 공유 > 자동업로드 > 결과 알림에 등록한 기기)
  try { const r = await fetch(NVA + '/naver/ops/send', { method: 'POST', headers: { 'x-tok': tok, 'content-type': 'application/json' }, body: JSON.stringify({ title: (dry ? '[연습] ' : '') + title, body, url: `/${share}/#cafe` }) }); const j = await r.json().catch(() => ({})); console.log(`📱 결과 알림 ${j.sent || 0}대`); } catch (e) { console.log('📱 결과 알림 못 보냄'); }
};

(async () => {
  const br = await chromium.launch();
  const ctx = await br.newContext({ viewport: { width: 430, height: 900 }, deviceScaleFactor: 2, locale: 'ko-KR', timezoneId: 'Asia/Seoul' });
  await ctx.addInitScript(t => { try { localStorage.setItem('ks_tok', JSON.stringify(t)); } catch (e) {} }, tok);
  const page = await ctx.newPage();
  page.on('dialog', d => d.dismiss());
  const open = async () => {
    await page.goto(url, { waitUntil: 'networkidle', timeout: 120e3 });
    await page.waitForFunction(() => typeof window.AUTO === 'function', null, { timeout: 60e3 });
    await page.evaluate(() => document.fonts && document.fonts.ready);
  };
  const t0 = Date.now();
  let r;
  for (;;) {
    await open();
    r = await page.evaluate(o => window.AUTO({ check: true, ...o }), { dry, wv, job });
    if (r.err || r.skip) break;
    if (r.ready) break;
    if (Date.now() - t0 > waitMin * 60e3) { r = { skip: `오늘 실거래 공개가 ${waitMin}분 안에 안 올라옴`, late: 1 }; break; }
    console.log(`오늘 공개 전 — 5분 뒤 다시 (할 일 ${r.todo}건)`);
    await sleep(5 * 60e3);
  }
  if (r.err || r.skip) {
    console.log(r.err ? `❌ ${r.err}` : `⏭ 건너뜀: ${r.skip}`);
    if (r.err) await notify(/로그인/.test(r.err) ? '네이버 로그인 풀림 — 자동 업로드 못 함' : '카페 자동 업로드 못 함', r.err);
    else if (r.late) await notify('카페 자동 업로드 못 함', `오늘 실거래 공개가 ${Math.round(waitMin / 60)}시간 넘게 늦어 올리지 않았어요`);
    await br.close(); process.exit(r.err ? 1 : 0);
  }
  console.log(`${r.job ? JL : ''}${r.wv ? '주간변동률' : r.wk ? '주간' : '일간'} · 켜 둔 카페·지역 ${r.jobs}건 · 남은 ${r.todo}건${r.noRg ? ` · 지역 없는 카페 ${r.noRg}곳은 건너뜀` : ''}${dry ? ' · 연습 (안 올림)' : ''}`);
  page.setDefaultTimeout(0);
  r = await page.evaluate(o => window.AUTO(o), { dry, wv, job });
  const res = r.res || [];
  res.forEach(x => console.log(`${x.ok ? '✅' : '·'} 카페 ${x.i + 1}번 · ${x.x} · ${x.r}${x.t ? ` · 제목 ${x.t.length}자` : ''}`));
  const ok = res.filter(x => x.ok).length, bad = res.filter(x => /^실패/.test(x.r)).length;
  console.log(`끝 — 올림 ${ok} · 실패 ${bad} · 그 밖 ${res.length - ok - bad}`);
  const none = res.filter(x => x.r === '신규 거래 없음' || x.r === '자료 없음').length, done = res.filter(x => x.r === '이미 올림').length, prac = res.filter(x => /^연습/.test(x.r)).length, login = res.some(x => /로그인/.test(x.r));
  if (ok || bad || none || prac) await notify(login ? '네이버 로그인 풀림 — 다시 연결해 주세요' : bad ? `카페 자동 업로드 · ${bad}곳 실패` : `카페 자동 업로드 · ${prac || ok}곳 ${prac ? '만듦' : '올림'}`,
    [prac ? `${prac}곳 글 만들기 확인 (안 올림)` : `${ok}곳 올림`, bad && `${bad}곳 실패 (${names(res.filter(x => /^실패/.test(x.r)))})`, none && `거래 없음 ${none}곳`, done && `이미 올림 ${done}곳`].filter(Boolean).join(' · ') + ` · ${r.job ? JL.slice(0, -3) : r.wv ? '주간변동률' : r.wk ? '주간' : '일간'}`);
  await br.close();
  process.exit(bad ? 1 : 0);
})().catch(async e => { console.log('❌ ' + String(e && e.message || e).replace(/https?:\/\/\S+/g, '(주소)')); await notify('카페 자동 업로드 오류', '실행 중 오류가 났어요 — 게시 현황을 확인해 주세요'); process.exit(1); });
