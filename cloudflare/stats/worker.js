// 내 사이트 현황 (옆집얼마 · 매일자람) — Cloudflare Worker
// GET /api/stats   : 두 사이트 숫자 JSON (현황 페이지 · 아이폰 위젯 공용). ACCESS_KEY 가 맞아야 응답.
// 그 밖의 주소      : public/ 의 현황 페이지 · 로고 (숫자 없는 정적 파일)
//
// 비밀값 (Cloudflare → Workers → nextdoorprice-stats → Settings → Variables and Secrets 에서 '암호화'로 저장)
//   ACCESS_KEY           : 아무 긴 문자열. 현황 페이지·위젯이 이 값을 같이 보내야 숫자를 줌
//   CF_STATS_TOKEN       : Cloudflare API 토큰 (Account Analytics · Read)
//   ND_SITE_TAG          : 옆집얼마 Web Analytics 사이트 태그
//   JR_SITE_TAG          : 매일자람 Web Analytics 사이트 태그
//   JR_SUPABASE_URL      : 매일자람 Supabase 주소 (https://xxxx.supabase.co)
//   JR_SUPABASE_KEY      : 매일자람 Supabase service_role(secret) 키 — 브라우저로 나가지 않음
// 배포 때 넣는 값: ACCOUNT_ID (GitHub Secrets R2_ACCOUNT_ID)

const KST = 9 * 3600e3;
const ND_START = '2026-11-14';   // 옆집얼마 누적 시작일
const JR_START = '2026-11-01';   // 매일자람 누적 시작일 (웹 분석을 켠 날 이후면 그 전은 0)

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    if (url.pathname === '/api/stats') return stats(req, env, ctx, url);
    const res = await env.ASSETS.fetch(req);
    if (/\.(js|html)$/.test(url.pathname) || url.pathname === '/') {   // 한글이 깨지지 않게 utf-8 명시 (위젯 스크립트 복사용)
      const h = new Headers(res.headers);
      h.set('content-type', (url.pathname.endsWith('.js') ? 'text/plain' : 'text/html') + '; charset=utf-8');
      return new Response(res.body, { status: res.status, headers: h });
    }
    return res;
  },
};

function json(o, status = 200) {
  return new Response(JSON.stringify(o), {
    status, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store' },
  });
}

async function stats(req, env, ctx, url) {
  const key = url.searchParams.get('k') || req.headers.get('x-key') || '';
  if (!env.ACCESS_KEY || key !== env.ACCESS_KEY) return json({ error: 'key' }, 401);
  const fresh = url.searchParams.get('fresh') === '1';
  const cache = caches.default, ck = new Request('https://stats.cache/v2');
  if (!fresh) {
    const hit = await cache.match(ck);
    if (hit) return json(await hit.json());
  }
  const now = Date.now();
  const [nd, jr] = await Promise.all([
    site(env, env.ND_SITE_TAG, ND_START, now).catch(e => ({ error: String(e.message || e) })),
    jaram(env, now).catch(e => ({ error: String(e.message || e) })),
  ]);
  const out = { at: new Date(now + KST).toISOString().slice(0, 16).replace('T', ' '), nd, jr };
  ctx.waitUntil(cache.put(ck, new Response(JSON.stringify(out), { headers: { 'cache-control': 'max-age=60' } })));
  return json(out);
}

// ---- 날짜 (한국 시간)
const kstDay = ms => new Date(ms + KST).toISOString().slice(0, 10);
const kstMidnight = ms => { const d = new Date(ms + KST); d.setUTCHours(0, 0, 0, 0); return d.getTime() - KST; };
function ranges(now) {
  const today = kstMidnight(now), d = new Date(today + KST);
  const dow = (d.getUTCDay() + 6) % 7;   // 월요일 0
  const week = today - dow * 86400e3;
  const month = Date.UTC(d.getUTCFullYear(), d.getUTCMonth(), 1) - KST;
  return { today, week, month, d14: today - 13 * 86400e3 };
}

// ---- Cloudflare Web Analytics
async function gql(env, tag, start, end, body) {
  const flt = `{siteTag: "${tag}", datetime_geq: "${new Date(start).toISOString()}", datetime_lt: "${new Date(end).toISOString()}"}`;
  const q = `query { viewer { accounts(filter: {accountTag: "${env.ACCOUNT_ID}"}) { ${body.replaceAll('FILTER', flt)} } } }`;
  const r = await fetch('https://api.cloudflare.com/client/v4/graphql', {
    method: 'POST', headers: { Authorization: `Bearer ${env.CF_STATS_TOKEN}`, 'content-type': 'application/json' },
    body: JSON.stringify({ query: q }),
  });
  const j = await r.json();
  if (j.errors) throw new Error('Cloudflare 통계: ' + (j.errors[0]?.message || 'error'));
  return j.data.viewer.accounts[0];
}
async function totals(env, tag, start, end) {
  let v = 0, pv = 0;
  for (let s = start; s < end; s += 30 * 86400e3) {   // 한 번에 30일까지
    const a = await gql(env, tag, s, Math.min(s + 30 * 86400e3, end), 't: rumPageloadEventsAdaptiveGroups(limit: 1, filter: FILTER) { count sum { visits } }');
    if (a.t[0]) { v += a.t[0].sum.visits; pv += a.t[0].count; }
  }
  return { v, pv };
}
async function daily(env, tag, start, end) {   // 한국 날짜별 (시간 단위로 받아 합침 — 한 번에 30일 = 720행)
  const out = {}, jobs = [];
  for (let s = start; s < end; s += 30 * 86400e3) jobs.push(gql(env, tag, s, Math.min(s + 30 * 86400e3, end),
      'h: rumPageloadEventsAdaptiveGroups(limit: 1000, filter: FILTER) { count sum { visits } dimensions { datetimeHour } }'));
  for (const a of await Promise.all(jobs)) {
    for (const r of a.h) {
      const d = kstDay(Date.parse(r.dimensions.datetimeHour));
      out[d] = out[d] || { v: 0, pv: 0 };
      out[d].v += r.sum.visits; out[d].pv += r.count;
    }
  }
  return out;
}
async function topPages(env, tag, start, end, n) {
  const a = await gql(env, tag, start, end, 'p: rumPageloadEventsAdaptiveGroups(limit: 500, orderBy: [count_DESC], filter: FILTER) { count dimensions { requestPath } }');
  const m = {};
  for (const r of a.p) {
    let p = r.dimensions.requestPath || '/';
    if (p.endsWith('/index.html')) p = p.slice(0, -10);
    m[p] = (m[p] || 0) + r.count;
  }
  return Object.entries(m).sort((x, y) => y[1] - x[1]).slice(0, n);
}
async function site(env, tag, startDay, now, topN = 30) {
  if (!tag || !env.CF_STATS_TOKEN || !env.ACCOUNT_ID) return { error: '설정 필요 (사이트 태그·토큰)' };
  const R = ranges(now), start = Date.parse(startDay + 'T00:00:00+09:00');
  const h0 = Math.floor(now / 3600e3) * 3600e3 - 23 * 3600e3;   // 최근 24시간 (지금 시간대 포함)
  const [today, week, month, total, days, top, hours] = await Promise.all([
    totals(env, tag, R.today, now), totals(env, tag, R.week, now), totals(env, tag, R.month, now),
    totals(env, tag, start, now), daily(env, tag, start, now), topPages(env, tag, R.today - 29 * 86400e3, now, topN),
    gql(env, tag, h0, now, 'h: rumPageloadEventsAdaptiveGroups(limit: 100, filter: FILTER) { count sum { visits } dimensions { datetimeHour } }'),
  ]);
  const hm = {};
  for (const r of hours.h) hm[Date.parse(r.dimensions.datetimeHour)] = [r.sum.visits, r.count];
  const h24 = [];   // [한국 시(0~23), 방문, 페이지뷰]
  for (let i = 0; i < 24; i++) { const t = h0 + i * 3600e3, x = hm[t] || [0, 0]; h24.push([new Date(t + KST).getUTCHours(), x[0], x[1]]); }
  const all = [];   // 시작일부터 오늘까지 날짜별 [날짜, 방문, 페이지뷰]
  for (let t = kstMidnight(start); t <= R.today; t += 86400e3) { const d = kstDay(t); all.push([d, (days[d] || {}).v || 0, (days[d] || {}).pv || 0]); }
  return { today, week, month, total, d14: all.slice(-14), days: all, top, h24 };
}

// ---- 매일자람 (Supabase)
async function sb(env, path, opt = {}) {
  const r = await fetch(env.JR_SUPABASE_URL.replace(/\/$/, '') + path, {
    // 새 형식 키(sb_secret_…)는 apikey 헤더만, 예전 service_role(JWT)은 Authorization 도 같이
    ...opt, headers: { apikey: env.JR_SUPABASE_KEY, ...(env.JR_SUPABASE_KEY.startsWith('sb_') ? {} : { Authorization: `Bearer ${env.JR_SUPABASE_KEY}` }), ...(opt.headers || {}) },
  });
  if (!r.ok) {
    const k = env.JR_SUPABASE_KEY;
    const kind = k.startsWith('sb_secret_') ? 'secret' : k.startsWith('sb_publishable_') ? 'publishable(공개 키 — secret 키 필요)' : k.startsWith('eyJ') ? 'JWT' : '알 수 없는 형식';
    throw new Error(`Supabase ${r.status} · 키 종류 ${kind} · ${path.split('?')[0]}`);
  }
  return r;
}
async function jaram(env, now) {
  const R = ranges(now);
  const web = env.JR_SITE_TAG ? site(env, env.JR_SITE_TAG, JR_START, now, 20).catch(e => ({ error: String(e.message || e) })) : Promise.resolve({ error: '설정 필요 (사이트 태그)' });
  if (!env.JR_SUPABASE_URL || !env.JR_SUPABASE_KEY) return { web: await web, error: '설정 필요 (Supabase)' };
  // 가입자: auth 사용자 목록 (1,000명씩)
  const users = [];
  for (let p = 1; p < 50; p++) {
    const j = await (await sb(env, `/auth/v1/admin/users?page=${p}&per_page=1000`)).json();
    const list = j.users || [];
    users.push(...list.map(u => Date.parse(u.created_at)));
    if (list.length < 1000) break;
  }
  const cnt = s => users.filter(t => t >= s).length;
  const join = {}, h0 = Math.floor(now / 3600e3) * 3600e3 - 23 * 3600e3, jh = new Array(24).fill(0);
  for (const t of users) { const d = kstDay(t); join[d] = (join[d] || 0) + 1; if (t >= h0) jh[Math.min(23, Math.floor((t - h0) / 3600e3))]++; }
  const count = async q => { const r = await sb(env, q, { method: 'HEAD', headers: { Prefer: 'count=exact' } }); return +(r.headers.get('content-range') || '0/0').split('/')[1] || 0; };
  const since = new Date(R.today).toISOString();
  const [famRows, logsToday, fams] = await Promise.all([
    sb(env, '/rest/v1/families?select=created_at&limit=100000').then(r => r.json()),
    count(`/rest/v1/docs?select=id&coll=eq.logs&updated_at=gte.${since}`),
    sb(env, `/rest/v1/docs?select=family_id&coll=eq.logs&updated_at=gte.${since}&limit=10000`).then(r => r.json()),
  ]);
  const days = [];   // 시작일(또는 첫 가입일)부터 오늘까지 날짜별 신규 가입
  const first = Math.min(Date.parse(JR_START + 'T00:00:00+09:00'), ...users);
  for (let t = kstMidnight(first); t <= R.today; t += 86400e3) { const d = kstDay(t); days.push([d, join[d] || 0]); }
  const h24 = jh.map((n, i) => [new Date(h0 + i * 3600e3 + KST).getUTCHours(), n]);
  const ft = famRows.map(x => Date.parse(x.created_at)), fc = s => ft.filter(t => t >= s).length;
  return {
    web: await web,
    users: { today: cnt(R.today), week: cnt(R.week), month: cnt(R.month), total: users.length, d14: days.slice(-14), days, h24 },
    families: ft.length, fam: { today: fc(R.today), week: fc(R.week), total: ft.length },
    logsToday, familiesToday: new Set(fams.map(x => x.family_id)).size,
  };
}
