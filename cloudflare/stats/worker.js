// 내 사이트 현황 (옆집얼마 · 매일자람) — Cloudflare Worker
// GET /api/stats   : 두 사이트 숫자 JSON (현황 페이지 · 아이폰 위젯 공용). ACCESS_KEY 또는 비밀번호 로그인 토큰(x-tok)이 맞아야 응답.
// GET /api/ops     : 운영 센터용 요약 (오늘·어제·2일 전 방문자·가입자). 비밀번호 토큰(x-tok) — nextdoorprice.com 에서 호출
// GET·POST /api/cafe : 카페 자동 업로드 설정 (켜기·끄기, 오전·오후 시각, 카페 사이 간격). 비밀번호 토큰(x-tok)
// GET /api/runs    : 실행·예약 탭 — GitHub Actions 실행 시간·횟수 (30분 보관). ACCESS_KEY 또는 x-tok
// POST /api/pin…   : 숫자 4자리 비밀번호 설정·로그인 (현황 페이지 · 카톡 공유 도우미)
// 그 밖의 주소      : public/ 의 현황 페이지 · 로고 (숫자 없는 정적 파일)
//
// 비밀값 (Cloudflare → Workers → nextdoorprice-stats → Settings → Variables and Secrets 에서 '암호화'로 저장)
//   ACCESS_KEY           : 아무 긴 문자열. 현황 페이지·위젯이 이 값을 같이 보내야 숫자를 줌
//   CF_STATS_TOKEN       : Cloudflare API 토큰 (Account Analytics · Read)
//   ND_SITE_TAG          : 옆집얼마 Web Analytics 사이트 태그
//   JR_SITE_TAG          : 매일자람 Web Analytics 사이트 태그
//   JR_SUPABASE_URL      : 매일자람 Supabase 주소 (https://xxxx.supabase.co)
//   JR_SUPABASE_KEY      : (선택) 매일자람 Supabase secret 키 — 통계 함수가 가입자 수까지 주면 지워도 됨
//   JR_PUBLIC_KEY        : 매일자람 공개 키 (sb_publishable_…)
//   JARAM_STATS_KEY      : 매일자람 통계 전용 열쇠 (jaram_stats_…) — get_jaram_stats 에만 쓰임
//   ASC_ISSUER_ID · ASC_KEY_ID · ASC_P8 : App Store Connect API 키 (권한 '판매') — 앱 다운로드 수 (운영 센터)
//   GH_TOKEN             : (선택) GitHub 읽기 토큰 — 없어도 됨 (공개 저장소 · 시간당 60번 한도라 30분 보관)
//   ASC_VENDOR           : App Store Connect 판매자 번호 (결제 및 재무 보고서 화면 왼쪽 위)
// 배포 때 넣는 값: ACCOUNT_ID (GitHub Secrets R2_ACCOUNT_ID)

const KST = 9 * 3600e3;
const ND_START = '2026-11-14';   // 옆집얼마 누적 시작일
const JR_START = '2026-11-01';   // 매일자람 누적 시작일 (웹 분석을 켠 날 이후면 그 전은 0)

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    if (url.pathname === '/api/stats') return stats(req, env, ctx, url);
    if (url.pathname === '/api/ops') return ops(req, env, ctx, url);
    if (url.pathname.startsWith('/api/pin')) return pinApi(req, env, url);
    if (url.pathname === '/api/cafe') return cafeCfg(req, env);
    if (url.pathname === '/api/runs') return runsApi(req, env, url);
    const res = await env.ASSETS.fetch(req);
    if (/\.(js|html)$/.test(url.pathname) || url.pathname === '/') {   // 한글이 깨지지 않게 utf-8 명시 (위젯 스크립트 복사용)
      const h = new Headers(res.headers);
      h.set('content-type', (url.pathname.endsWith('.js') ? 'text/plain' : 'text/html') + '; charset=utf-8');
      if (!url.pathname.endsWith('.js')) h.set('cache-control', 'no-cache');   // 화면을 고쳐 배포하면 바로 새 화면 (휴대폰·홈 화면 앱이 예전 화면을 붙잡지 않게)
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

function same(a, b) { if (a.length !== b.length) return false; let d = 0; for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i); return d === 0; }
async function ipKey(req) {
  const day = kstDay(Date.now()), ip = req.headers.get('CF-Connecting-IP') || '';
  const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(day + '|' + ip + '|stats'));
  return day + ':' + [...new Uint8Array(h)].slice(0, 8).map(b => b.toString(16).padStart(2, '0')).join('');
}
async function failed(env, k, add) {   // 틀린 횟수 (add 면 1 더함)
  if (!env.HITS) return 0;
  try {
    await env.HITS.prepare('CREATE TABLE IF NOT EXISTS stats_fail (k TEXT PRIMARY KEY, n INTEGER NOT NULL DEFAULT 0)').run();
    if (add) return (await env.HITS.prepare('INSERT INTO stats_fail (k, n) VALUES (?1, 1) ON CONFLICT(k) DO UPDATE SET n = n + 1 RETURNING n').bind(k).first()).n;
    return ((await env.HITS.prepare('SELECT n FROM stats_fail WHERE k = ?1').bind(k).first()) || {}).n || 0;
  } catch (e) { return 0; }
}
// ---------- 숫자 4자리 비밀번호 (현황 페이지 · 카톡 공유 도우미 공용) ----------
// 처음 설정·변경은 접속 키(ACCESS_KEY)로 들어온 화면에서만. 맞으면 180일짜리 로그인 토큰을 줌 (기기·홈 화면 앱마다 한 번)
// 무차별 대입 막기: 한 IP 하루 5번 · 전체 하루 10번 틀리면 그날 비밀번호 로그인 중지, 마지막 성공 뒤 누적 30번 틀리면 접속 키로 다시 설정할 때까지 중지
const PIN_TTL = 180 * 86400e3, PIN_ORIGINS = ['https://nextdoorprice.com', 'https://www.nextdoorprice.com'];
async function hex(t) { const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(t)); return [...new Uint8Array(h)].map(b => b.toString(16).padStart(2, '0')).join(''); }
async function pinDb(env) {
  await env.HITS.batch([
    env.HITS.prepare('CREATE TABLE IF NOT EXISTS auth_pin (id INTEGER PRIMARY KEY, salt TEXT, h TEXT, bad INTEGER NOT NULL DEFAULT 0)'),
    env.HITS.prepare('CREATE TABLE IF NOT EXISTS auth_sess (h TEXT PRIMARY KEY, exp INTEGER NOT NULL, app TEXT)'),
    env.HITS.prepare('CREATE TABLE IF NOT EXISTS stats_fail (k TEXT PRIMARY KEY, n INTEGER NOT NULL DEFAULT 0)'),
  ]);
}
async function sessOk(env, tok) {
  if (!env.HITS || !/^[\w-]{30,80}$/.test(tok || '')) return false;
  try { await pinDb(env); const r = await env.HITS.prepare('SELECT exp FROM auth_sess WHERE h = ?1').bind(await hex('s|' + tok)).first(); return !!(r && r.exp > Date.now()); } catch (e) { return false; }
}
async function ghOidc(auth) {   // GitHub Actions OIDC 토큰 확인: 서명(GitHub 공개키) · 발급자 · 대상 · 만료 · 저장소 · 워크플로(main 의 AutoPost.yml)
  try {
    const t = auth.replace(/^Bearer\s+/i, ''), [h, p, sg] = t.split('.'); if (!sg) return null;
    const dec = x => JSON.parse(new TextDecoder().decode(b64d(x))), H = dec(h), P = dec(p);
    if (H.alg !== 'RS256') return null;
    const ks = await fetch('https://token.actions.githubusercontent.com/.well-known/jwks').then(r => r.json()), jwk = (ks.keys || []).find(k => k.kid === H.kid);
    if (!jwk) return null;
    const key = await crypto.subtle.importKey('jwk', { kty: jwk.kty, n: jwk.n, e: jwk.e, alg: 'RS256', ext: true }, { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['verify']);
    if (!(await crypto.subtle.verify('RSASSA-PKCS1-v1_5', key, b64d(sg), new TextEncoder().encode(h + '.' + p)))) return null;
    const now = Date.now() / 1e3;
    if (P.iss !== 'https://token.actions.githubusercontent.com' || P.aud !== 'nextdoorprice-autopost' || !(P.exp > now) || !(P.nbf === undefined || P.nbf <= now + 60)) return null;
    if (P.repository !== 'msg8348/Dashboard' || P.ref !== 'refs/heads/main' || P.workflow_ref !== 'msg8348/Dashboard/.github/workflows/AutoPost.yml@refs/heads/main') return null;
    return P;
  } catch (e) { return null; }
}
function b64d(x) { const s = atob(x.replace(/-/g, '+').replace(/_/g, '/') + '==='.slice((x.length + 3) % 4)); return Uint8Array.from(s, ch => ch.charCodeAt(0)); }
async function pinApi(req, env, url) {
  const o = req.headers.get('Origin') || '', cors = PIN_ORIGINS.includes(o) ? { 'Access-Control-Allow-Origin': o, 'Access-Control-Allow-Headers': 'content-type, x-key, x-tok', 'Access-Control-Allow-Methods': 'POST, OPTIONS', Vary: 'Origin' } : {};
  const out = (j, st = 200) => new Response(JSON.stringify(j), { status: st, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', ...cors } });
  if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors });
  if (req.method !== 'POST' || !env.HITS) return out({ error: 'bad' }, 400);
  await pinDb(env);
  const b = await req.json().catch(() => ({}));
  const pin = typeof b.pin === 'string' && /^\d{4}$/.test(b.pin) ? b.pin : '';
  const row = await env.HITS.prepare('SELECT salt, h, bad FROM auth_pin WHERE id = 1').first();
  if (url.pathname === '/api/pin/check') return out({ ok: await sessOk(env, req.headers.get('x-tok')), set: !!(row && row.h) });
  if (url.pathname === '/api/pin/gh') {   // 카페 자동 업로드 (AutoPost.yml): GitHub Actions 가 실행마다 발급하는 OIDC 서명 토큰 → 2시간짜리 로그인 토큰 (비밀값 없이 · 이 저장소 main 의 AutoPost.yml 실행만) (12.28)
    const c = await ghOidc(req.headers.get('authorization') || '');
    if (!c) return out({ error: 'key' }, 401);
    const tok = crypto.randomUUID().replace(/-/g, '') + crypto.randomUUID().replace(/-/g, '');
    await env.HITS.prepare('INSERT INTO auth_sess (h, exp, app) VALUES (?1, ?2, ?3)').bind(await hex('s|' + tok), Date.now() + 2 * 3600e3, 'autopost').run();
    return out({ ok: true, tok });
  }
  if (url.pathname === '/api/pin/set') {   // 접속 키로 들어온 화면에서만 설정·변경
    const key = req.headers.get('x-key') || '';
    if (!env.ACCESS_KEY || !same(key, env.ACCESS_KEY)) return out({ error: 'key' }, 401);
    if (!pin) return out({ error: 'pin' }, 400);
    const salt = crypto.randomUUID();
    await env.HITS.batch([
      env.HITS.prepare('INSERT INTO auth_pin (id, salt, h, bad) VALUES (1, ?1, ?2, 0) ON CONFLICT(id) DO UPDATE SET salt = ?1, h = ?2, bad = 0').bind(salt, await hex(salt + '|' + pin)),
      env.HITS.prepare('DELETE FROM auth_sess'),   // 바꾸면 다른 기기 로그인은 모두 끊음
      env.HITS.prepare("DELETE FROM stats_fail WHERE k LIKE 'pin%'"),   // 오늘 잠금도 풂
    ]);
    return out({ ok: true });
  }
  if (url.pathname === '/api/pin') {   // 비밀번호 → 180일 토큰
    if (!row || !row.h) return out({ error: 'unset' }, 409);
    const day = kstDay(Date.now()), ipk = 'pin:' + await ipKey(req), allk = 'pinall:' + day;
    if (row.bad >= 30 || await failed(env, allk) >= 10 || await failed(env, ipk) >= 5) return out({ error: 'locked' }, 429);
    if (!pin || !same(await hex(row.salt + '|' + pin), row.h)) {
      await failed(env, ipk, true); await failed(env, allk, true);
      await env.HITS.prepare('UPDATE auth_pin SET bad = bad + 1 WHERE id = 1').run();
      return out({ error: 'pin', left: Math.max(0, Math.min(5 - await failed(env, ipk), 10 - await failed(env, allk), 30 - row.bad - 1)) }, 401);
    }
    const tok = crypto.randomUUID().replace(/-/g, '') + crypto.randomUUID().replace(/-/g, '');
    await env.HITS.batch([
      env.HITS.prepare('INSERT INTO auth_sess (h, exp, app) VALUES (?1, ?2, ?3)').bind(await hex('s|' + tok), Date.now() + PIN_TTL, String(b.app || '').slice(0, 10)),
      env.HITS.prepare('UPDATE auth_pin SET bad = 0 WHERE id = 1'),
      env.HITS.prepare('DELETE FROM auth_sess WHERE exp < ?1').bind(Date.now()),
    ]);
    return out({ ok: true, tok });
  }
  return out({ error: 'bad' }, 404);
}
// ---------- 운영 센터 (오늘의 공유 주소 아래 /home/) : 두 사이트의 오늘·어제·2일 전 방문자 · 신규 가입 · 누적 가입만 ----------
async function ops(req, env, ctx, url) {
  const o = req.headers.get('Origin') || '', cors = PIN_ORIGINS.includes(o) ? { 'Access-Control-Allow-Origin': o, 'Access-Control-Allow-Headers': 'x-tok', 'Access-Control-Allow-Methods': 'GET, OPTIONS', Vary: 'Origin' } : {};
  const out = (j, st = 200) => new Response(JSON.stringify(j), { status: st, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', ...cors } });
  if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors });
  const r = await stats(req, env, ctx, new URL(url.origin + '/api/stats'));
  const j = await r.json().catch(() => ({ error: 'bad' }));
  if (r.status !== 200) return out(j, r.status);
  const now = Date.now(), ds = [0, 1, 2].map(i => kstDay(now - i * 86400e3));
  const pick = (rows, d, i = 1) => { const x = (rows || []).find(x => x[0] === d); return x ? x[i] || 0 : (rows ? 0 : null); };
  const side = (web, users) => ({
    v: ds.map(d => web && !web.error ? pick(web.days, d) : null),
    s: ds.map(d => users ? pick(users.days, d) : null),
    st: users ? users.total : null,
  });
  const nd = j.nd || {}, jr = j.jr || {}, dl = await appDl(env, now).catch(e => ({ days: {}, err: String(e.message || e).slice(0, 60) }));
  const app = k => ({ n: ds.map(d => dl.days[d] ? dl.days[d][k] : null), t: Object.values(dl.days).reduce((a, x) => a + (x[k] || 0), 0) });
  return out({ at: j.at, days: ds, nd: { ...side(nd.error ? null : nd, nd.users), a: app('nd') }, jr: { ...side(jr.web, jr.users), a: app('jr') }, aerr: dl.err });
}
// ---------- 앱 다운로드 (App Store Connect 판매 보고서, 하루 1장 · 미국 태평양 시간 기준 · 다음 날 확정) ----------
// 첫 다운로드(제품 유형 1 · 1F · 1T)의 Units 만 셈. 확정된 날은 D1(stats_day, 'asc|날짜')에 보관해서 다시 안 물음
const ASC_START = '2026-12-18', JR_APP = '6846411585', ASC_FIRST = new Set(['1', '1F', '1T']);
let ASC_MEM = { t: 0, v: null };
const b64u = b => btoa(String.fromCharCode(...new Uint8Array(b))).replace(/=+$/, '').replace(/\+/g, '-').replace(/\//g, '_');
async function ascJwt(env) {
  const der = Uint8Array.from(atob(env.ASC_P8.replace(/-----[^-]+-----/g, '').replace(/\s+/g, '')), c => c.charCodeAt(0));
  const key = await crypto.subtle.importKey('pkcs8', der, { name: 'ECDSA', namedCurve: 'P-256' }, false, ['sign']);
  const enc = o => b64u(new TextEncoder().encode(JSON.stringify(o))), now = Math.floor(Date.now() / 1000);
  const body = enc({ alg: 'ES256', kid: env.ASC_KEY_ID.trim(), typ: 'JWT' }) + '.' + enc({ iss: env.ASC_ISSUER_ID.trim(), iat: now, exp: now + 600, aud: 'appstoreconnect-v1' });
  return body + '.' + b64u(await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, key, new TextEncoder().encode(body)));
}
async function ascDay(env, jwt, d) {   // { nd, jr } · 그날 보고서가 없으면 null
  const q = new URLSearchParams({ 'filter[frequency]': 'DAILY', 'filter[reportType]': 'SALES', 'filter[reportSubType]': 'SUMMARY', 'filter[vendorNumber]': env.ASC_VENDOR.trim(), 'filter[reportDate]': d, 'filter[version]': '1_0' });
  const r = await fetch('https://api.appstoreconnect.apple.com/v1/salesReports?' + q, { headers: { Authorization: 'Bearer ' + jwt, Accept: 'application/a-gzip' } });
  if (r.status === 404) return null;
  if (!r.ok) throw new Error('ASC ' + r.status);
  const buf = new Uint8Array(await r.arrayBuffer());   // 보통 gzip — 이미 풀려 오면 그대로
  const txt = buf[0] === 0x1f && buf[1] === 0x8b ? await new Response(new Blob([buf]).stream().pipeThrough(new DecompressionStream('gzip'))).text() : new TextDecoder().decode(buf);
  const [h, ...rows] = txt.trim().split('\n').map(l => l.split('\t')), ix = n => h.indexOf(n);
  const iT = ix('Product Type Identifier'), iU = ix('Units'), iA = ix('Apple Identifier'), iN = ix('Title'), o = { nd: 0, jr: 0 };
  for (const x of rows) {
    if (!ASC_FIRST.has((x[iT] || '').trim())) continue;
    const u = +x[iU] || 0;
    if ((x[iA] || '').trim() === JR_APP) o.jr += u; else if ((x[iN] || '').includes('옆집')) o.nd += u;
  }
  return o;
}
async function appDl(env, now) {   // { days: {날짜: {nd, jr}}, err }
  if (!env.ASC_P8 || !env.ASC_KEY_ID || !env.ASC_ISSUER_ID || !env.ASC_VENDOR || !env.HITS) return { days: {}, err: 'set' };
  if (ASC_MEM.v && now - ASC_MEM.t < 10 * 60e3) return ASC_MEM.v;
  await env.HITS.prepare('CREATE TABLE IF NOT EXISTS stats_day (k TEXT PRIMARY KEY, v TEXT NOT NULL)').run();
  const got = await env.HITS.prepare("SELECT k, v FROM stats_day WHERE k >= 'asc|' AND k < 'asc|~'").all();
  const days = {}; for (const x of got.results) days[x.k.slice(4)] = JSON.parse(x.v);
  const yday = kstDay(now - 86400e3), old = kstDay(now - 3 * 86400e3), ask = [];
  for (let t = Date.parse(ASC_START + 'T00:00:00+09:00'); kstDay(t) <= yday; t += 86400e3) if (!days[kstDay(t)]) ask.push(kstDay(t));
  let err = null;
  try {
    const jwt = await ascJwt(env);
    for (const d of ask.slice(0, 15)) {
      const o = await ascDay(env, jwt, d);
      if (!o && d > old) continue;   // 아직 안 나온 보고서 (최근 이틀) — 다음에 다시
      days[d] = o || { nd: 0, jr: 0 };   // 오래된 날에 보고서가 없으면 0건
      await env.HITS.prepare('INSERT OR REPLACE INTO stats_day (k, v) VALUES (?1, ?2)').bind('asc|' + d, JSON.stringify(days[d])).run().catch(() => {});
    }
  } catch (e) { err = String(e.message || e).slice(0, 60); }
  const v = { days, err };
  if (!err) ASC_MEM = { t: now, v };
  return v;
}
// ---------- 카페 자동 업로드 설정 (오늘의 공유 '카페 공유' 화면에서 저장 · 나중에 업로드 예약 작업이 읽음) ----------
const CAFE_DEF = { on: false, am: { on: true, t: '09:10' }, pm: { on: false, t: '17:10' }, gap: 2, cafes: [] };
async function cafeCfg(req, env) {
  const o = req.headers.get('Origin') || '', cors = PIN_ORIGINS.includes(o) ? { 'Access-Control-Allow-Origin': o, 'Access-Control-Allow-Headers': 'content-type, x-tok', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS', Vary: 'Origin' } : {};
  const out = (j, st = 200) => new Response(JSON.stringify(j), { status: st, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', ...cors } });
  if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors });
  if (!env.HITS) return out({ error: 'bad' }, 500);
  if (!(await sessOk(env, req.headers.get('x-tok')))) return out({ error: 'key' }, 401);
  await env.HITS.prepare('CREATE TABLE IF NOT EXISTS cafe_cfg (id INTEGER PRIMARY KEY, v TEXT NOT NULL)').run();
  const row = await env.HITS.prepare('SELECT v FROM cafe_cfg WHERE id = 1').first();
  let cur = row ? { ...CAFE_DEF, ...JSON.parse(row.v) } : CAFE_DEF;
  if (row && !cur.g2) {   // 12.31: 카페 사이 2분을 새로 넣으면서 처음 한 번 2분으로 맞춤 (그 뒤엔 고른 값 그대로)
    cur = { ...cur, gap: 2, g2: 1 };
    await env.HITS.prepare('UPDATE cafe_cfg SET v = ?1 WHERE id = 1').bind(JSON.stringify(cur)).run();
  }
  if (req.method === 'GET') return out(cur);
  if (req.method !== 'POST') return out({ error: 'bad' }, 405);
  const b = await req.json().catch(() => ({}));
  const tm = (x, d) => (x && typeof x === 'object') ? { on: !!x.on, t: /^([01]\d|2[0-3]):[0-5]\d$/.test(x.t) ? x.t : d.t } : d;
  const cafes = Array.isArray(b.cafes) ? b.cafes.filter(c => c && /^\d{1,12}$/.test(c.c) && /^\d{1,8}$/.test(c.m)).slice(0, 30)   // 올릴 카페 목록: 이름 · 카페 번호 · 게시판 번호 · 링크 꼬리표 · 자동 업로드 대상 · 지역(여러 개)
    .map(c => ({ n: String(c.n || '').slice(0, 30), c: String(c.c), m: String(c.m), f: String(c.f || 'cafe').replace(/[^\w-]/g, '').slice(0, 30) || 'cafe', a: !!c.a, s: (Array.isArray(c.s) ? c.s : c.s ? [c.s] : []).map(x => String(x).replace(/[^a-z]/g, '').slice(0, 12)).filter(Boolean).slice(0, 20) , g: (Array.isArray(c.g) ? c.g : []).map(x => String(x).replace(/[^가-힣A-Za-z0-9]/g, '').slice(0, 10)).filter(Boolean).slice(0, 5) })) : (cur.cafes || []);
  const v = { on: !!b.on, am: tm(b.am, cur.am), pm: tm(b.pm, cur.pm), gap: [0, 1, 2, 3, 5, 10].includes(+b.gap) ? +b.gap : cur.gap, cafes, g2: 1, wv: !!b.wv };   // wv: 일요일 20:00 주간변동률 글 켜기 (1.1)
  await env.HITS.prepare('INSERT INTO cafe_cfg (id, v) VALUES (1, ?1) ON CONFLICT(id) DO UPDATE SET v = ?1').bind(JSON.stringify(v)).run();
  return out(v);
}
let LAST = null;   // 마지막 응답 (1분)
async function stats(req, env, ctx, url) {
  const key = url.searchParams.get('k') || req.headers.get('x-key') || '';
  // 접속 키를 하루 20번 넘게 틀린 IP 는 그날 잠금 (D1 에 IP 해시만)
  const ipk = await ipKey(req);
  if (await failed(env, ipk) >= 20) return json({ error: 'locked' }, 429);
  const tok = req.headers.get('x-tok') || '';
  if (!(env.ACCESS_KEY && key && same(key, env.ACCESS_KEY)) && !(tok && await sessOk(env, tok))) { await failed(env, ipk, true); return json({ error: 'key' }, 401); }
  const fresh = url.searchParams.get('fresh') === '1';
  const cache = caches.default, ck = new Request('https://stats.cache/v2');
  if (!fresh) {
    if (LAST && Date.now() - LAST.t < 60e3) return json(LAST.out);
    const hit = await cache.match(ck);
    if (hit) return json(await hit.json());
  }
  const now = Date.now();
  const [nd, jr, ndImg, ndDw, ndDb, ndMem, cfu, ref, ndSrc, ndDev, dl] = await Promise.all([
    site(env, env.ND_SITE_TAG, ND_START, now, 30, true).catch(e => ({ error: String(e.message || e) })),
    jaram(env, now).catch(e => ({ error: String(e.message || e) })),
    // 옆집얼마 이미지 저장·공유 횟수 [[날짜, 화면, 횟수]] (알림 서버 D1 의 events)
    env.HITS ? env.HITS.prepare("SELECT day, page, SUM(n) AS n FROM events WHERE ev = 'img' GROUP BY day, page").all()
      .then(r => r.results.map(x => [`${x.day.slice(0, 4)}-${x.day.slice(4, 6)}-${x.day.slice(6)}`, x.page, x.n])).catch(() => []) : Promise.resolve(null),
    // 옆집얼마 체류시간 [[날짜, 화면, 방문 수, 초 합계]] (알림 서버 D1 의 dwell)
    env.HITS ? env.HITS.prepare("SELECT day, page, n, s FROM dwell").all()
      .then(r => r.results.map(x => [`${x.day.slice(0, 4)}-${x.day.slice(4, 6)}-${x.day.slice(6)}`, x.page, x.n, x.s])).catch(() => []) : Promise.resolve(null),
    // 체류시간 구간별 방문 수 [[날짜, 화면, 구간, 수]] (dwbin)
    env.HITS ? env.HITS.prepare("SELECT day, page, b, n FROM dwbin").all()
      .then(r => r.results.map(x => [`${x.day.slice(0, 4)}-${x.day.slice(4, 6)}-${x.day.slice(6)}`, x.page, x.b, x.n])).catch(() => []) : Promise.resolve(null),
    // 옆집얼마 로그인 가입자 [[처음 로그인 ms, 'kakao'|'apple']] (알림 서버 D1 의 members)
    env.HITS ? env.HITS.prepare('SELECT at, p FROM members').all().then(r => r.results.map(x => [x.at, x.p])).catch(() => null) : Promise.resolve(null),
    cfUsage(env, now).catch(e => ({ error: String(e.message || e) })),
    refDays(env, env.ND_SITE_TAG, now).catch(e => ({ error: String(e.message || e) })),
    // 옆집얼마 앱 · 홈 화면 아이콘으로 연 방문 [[날짜, 'app'|'pwa', 수]] (알림 서버 D1 의 events, ev='src')
    env.HITS ? env.HITS.prepare("SELECT day, page, SUM(n) AS n FROM events WHERE ev = 'src' GROUP BY day, page").all()
      .then(r => r.results.map(x => [`${x.day.slice(0, 4)}-${x.day.slice(4, 6)}-${x.day.slice(6)}`, x.page, x.n])).catch(() => []) : Promise.resolve(null),
    devices(env, env.ND_SITE_TAG, now).catch(() => null),
    // 앱 다운로드 {days: {날짜: {nd, jr}}, err} (App Store Connect · 하루 늦게 확정)
    appDl(env, now).catch(e => ({ days: {}, err: String(e.message || e).slice(0, 60) })),
  ]);
  if (nd && !nd.error) nd.cf = cfu;
  if (nd && !nd.error) nd.ref = ref && !ref.error ? Object.assign(ref, { src: ndSrc || [] }) : ref;
  if (nd && !nd.error) { nd.imgs = ndImg; nd.dwell = ndDw; nd.dwbin = ndDb; nd.users = ndMem ? members(ndMem, now) : null; nd.dev = ndDev; }
  const out = { at: new Date(now + KST).toISOString().slice(0, 16).replace('T', ' '), nd, jr, app: dl };
  if ((nd && nd.error) || (jr && jr.error && !jr.users) || (jr && jr.web && jr.web.error)) return json(out);   // 오류 결과는 보관하지 않음 (다음 요청에서 다시)
  LAST = { t: now, out };
  ctx.waitUntil(cache.put(ck, new Response(JSON.stringify(out), { headers: { 'cache-control': 'max-age=60' } })));
  return json(out);
}

function members(rows, now) {   // 가입자: 오늘·이번 주 신규, 누적, 카카오·Apple, 날짜별·최근 24시간 신규
  const R = ranges(now), at = rows.map(x => x[0]);
  const cnt = s => at.filter(t => t >= s).length;
  const join = {}, h0 = Math.floor(now / 3600e3) * 3600e3 - 23 * 3600e3, jh = new Array(24).fill(0);
  for (const t of at) { const d = kstDay(t); join[d] = (join[d] || 0) + 1; if (t >= h0) jh[Math.min(23, Math.floor((t - h0) / 3600e3))]++; }
  const days = [];
  for (let t = kstMidnight(Math.min(Date.parse(ND_START + 'T00:00:00+09:00'), ...at)); t <= R.today; t += 86400e3) { const d = kstDay(t); days.push([d, join[d] || 0]); }
  return { today: cnt(R.today), week: cnt(R.week), total: at.length, kakao: rows.filter(x => x[1] === 'kakao').length, apple: rows.filter(x => x[1] === 'apple').length,
    days, h24: jh.map((n, i) => [new Date(h0 + i * 3600e3 + KST).getUTCHours(), n]) };
}

// ---- 기기: 모바일(휴대폰·태블릿·앱) / PC 방문 — 오늘 · 최근 7일 · 최근 30일 (Cloudflare 웹 분석 deviceType, 요청 한 번)
async function devices(env, tag, now) {
  if (!tag || !env.CF_STATS_TOKEN || !env.ACCOUNT_ID) return null;
  const R = ranges(now), f = s => `{siteTag: "${tag}", datetime_geq: "${new Date(s).toISOString()}", datetime_lt: "${new Date(now).toISOString()}"}`;
  const g = (k, s) => `${k}: rumPageloadEventsAdaptiveGroups(limit: 10, filter: ${f(s)}) { sum { visits } dimensions { deviceType } }`;
  const r = await fetch('https://api.cloudflare.com/client/v4/graphql', {
    method: 'POST', headers: { Authorization: `Bearer ${env.CF_STATS_TOKEN}`, 'content-type': 'application/json' },
    body: JSON.stringify({ query: `query { viewer { accounts(filter: {accountTag: "${env.ACCOUNT_ID}"}) { ${g('t', R.today)} ${g('w', R.today - 6 * 86400e3)} ${g('m', R.today - 29 * 86400e3)} } } }` }),
  });
  const j = await r.json();
  if (j.errors) return null;
  const a = j.data.viewer.accounts[0], sp = rows => { const o = { m: 0, pc: 0 }; for (const x of rows || []) o[x.dimensions.deviceType === 'desktop' ? 'pc' : 'm'] += x.sum.visits || 0; return o; };
  return { today: sp(a.t), d7: sp(a.w), d30: sp(a.m) };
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
// 하루 단위로 받아야 정확함 — 긴 기간을 한 번에 물으면 Cloudflare 가 표본(약 10%)만 읽고 ×10 해서 10단위 추정치가 나옴
// 지난 날 결과는 바뀌지 않으므로 메모리 + D1(stats_day)에 보관 — workers.dev 에서는 Cache API 가 동작하지 않고,
// 매번 30일치를 새로 물으면 요청 한 번에 외부 호출 50개 제한(Too many subrequests)을 넘음
const MEM = new Map();
const DAY_NEW_MAX = 12;   // 한 번 요청에서 사이트마다 새로 묻는 지난 날 수 (나머지는 다음 요청에서 채움)
async function dayLoad(env, tag) {   // D1 에 보관된 지난 날을 한 번에 메모리로
  if (!env.HITS) return;
  try {
    await env.HITS.prepare('CREATE TABLE IF NOT EXISTS stats_day (k TEXT PRIMARY KEY, v TEXT NOT NULL)').run();
    const r = await env.HITS.prepare('SELECT k, v FROM stats_day WHERE k >= ?1 AND k < ?2').bind(tag + '|', tag + '|~').all();
    for (const x of r.results) if (!MEM.has(x.k)) MEM.set(x.k, JSON.parse(x.v));
  } catch (e) {}
}
async function dayStat(env, tag, day, isToday) {   // 하루치 { v 방문, pv 페이지뷰, top 페이지별 }
  const mk = tag + '|' + day;
  if (!isToday && MEM.has(mk)) return MEM.get(mk);
  const s = Date.parse(day + 'T00:00:00+09:00'), e = Math.min(s + 86400e3, Date.now());
  const a = await gql(env, tag, s, e, 't: rumPageloadEventsAdaptiveGroups(limit: 1, filter: FILTER) { count sum { visits } } '
    + 'p: rumPageloadEventsAdaptiveGroups(limit: 300, orderBy: [count_DESC], filter: FILTER) { count dimensions { requestPath } }');
  const out = { v: a.t[0]?.sum.visits || 0, pv: a.t[0]?.count || 0, top: a.p.map(r => [r.dimensions.requestPath || '/', r.count]) };
  if (!isToday) {
    MEM.set(mk, out);
    if (env.HITS) await env.HITS.prepare('INSERT OR REPLACE INTO stats_day (k, v) VALUES (?1, ?2)').bind(mk, JSON.stringify(out)).run().catch(() => {});
  }
  return out;
}
async function daily(env, tag, start, end) {   // (30일보다 오래된 날만) 시간 단위로 받아 날짜별로 합침 — 추정치일 수 있음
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
const normP = p0 => { const p = p0 || '/'; return p.endsWith('/index.html') ? p.slice(0, -10) : p.replace(/\.html$/, ''); };   // 같은 페이지의 .html 있는·없는 주소를 합침
async function pathTop(env, tag, s, e) {   // 기간 하나의 페이지별 페이지뷰 (짧은 기간용)
  const a = await gql(env, tag, s, e, 'p: rumPageloadEventsAdaptiveGroups(limit: 500, orderBy: [count_DESC], filter: FILTER) { count dimensions { requestPath } }');
  return a.p.map(r => [r.dimensions.requestPath, r.count]);
}
const NM = new Map();   // 옆집얼마 단지·분양권 이름표 — 원본 페이지(R2)의 PAGE_META 에서 읽어 메모리에 보관
async function pageName(env, p) {
  const m = p.match(/^\/([a-z-]+\/(?:apt|pre)\/[\w-]+?)(?:\.html)?$/);
  if (!m || !env.SITE) return null;
  if (NM.has(m[1])) return NM.get(m[1]);
  let v = null;
  try {
    const obj = await env.SITE.get(`pages/${m[1]}.html`);
    const mm = obj && (await obj.text()).match(/window\.PAGE_META = (\{.*?\});<\/script>/);
    if (mm) { const j = JSON.parse(mm[1]); v = [j.n, [SIDO_KO[j.s] || '', j.g].filter(Boolean).join(' ') + (j.k ? ' · 분양권' : '')]; }
  } catch (e) {}
  if (NM.size > 3000) NM.clear();
  NM.set(m[1], v);
  return v;
}
let SLUGS = null;   // 지역 페이지 주소 → 이름 (사이트의 slugnames.json, 6시간 보관)
async function slugNames() {
  if (SLUGS && Date.now() - SLUGS.t < 6 * 3600e3) return SLUGS.m;
  try { const r = await fetch('https://nextdoorprice.pages.dev/slugnames.json'); if (r.ok) SLUGS = { t: Date.now(), m: await r.json() }; } catch (e) {}
  if (!SLUGS) SLUGS = { t: Date.now() - 5.5 * 3600e3, m: {} };
  return SLUGS.m;
}
const SIDO_KO = { seoul: '서울', busan: '부산', gyeonggi: '경기', incheon: '인천', daegu: '대구', daejeon: '대전', ulsan: '울산', sejong: '세종', gangwon: '강원', chungbuk: '충북', chungnam: '충남', jeonbuk: '전북', gyeongbuk: '경북', gyeongnam: '경남', jeju: '제주', 'gwangju-jeonnam': '광주전남' };
async function site(env, tag, startDay, now, topN = 30, names = false) {
  if (!tag || !env.CF_STATS_TOKEN || !env.ACCOUNT_ID) return { error: '설정 필요 (사이트 태그·토큰)' };
  const R = ranges(now), start = Date.parse(startDay + 'T00:00:00+09:00'), todayS = kstDay(now);
  const h0 = Math.floor(now / 3600e3) * 3600e3 - 23 * 3600e3;   // 최근 24시간 (지금 시간대 포함)
  const dayList = [];
  for (let t = kstMidnight(start); t <= R.today; t += 86400e3) dayList.push(kstDay(t));
  const recent = dayList.slice(-30), older = dayList.slice(0, -30);   // 최근 30일은 하루씩 정확히, 그 전은 추정치
  const hoursP = gql(env, tag, h0, now, 'h: rumPageloadEventsAdaptiveGroups(limit: 100, filter: FILTER) { count sum { visits } dimensions { datetimeHour } }');
  const oldP = older.length ? daily(env, tag, start, Date.parse(recent[0] + 'T00:00:00+09:00')) : Promise.resolve({});
  const st = {};
  await dayLoad(env, tag);
  // 보관 안 된 지난 날은 최근 날짜부터 DAY_NEW_MAX 개까지만 새로 물음 (처음 한두 번만 해당 — 다음 요청에서 마저 채움)
  const miss = recent.filter(d => d !== todayS && !MEM.has(tag + '|' + d)).slice(-DAY_NEW_MAX);
  const ask = recent.filter(d => d === todayS || MEM.has(tag + '|' + d) || miss.includes(d));
  for (let i = 0; i < ask.length; i += 10) {   // 10일씩 나눠서 (한꺼번에 너무 많이 묻지 않게)
    const part = ask.slice(i, i + 10);
    (await Promise.all(part.map(d => dayStat(env, tag, d, d === todayS)))).forEach((x, j) => { st[part[j]] = x; });
  }
  const old = await oldP, hours = await hoursP;
  const all = dayList.map(d => { const x = st[d] || old[d] || {}; return [d, x.v || 0, x.pv || 0]; });   // [날짜, 방문, 페이지뷰]
  const from = ms => { const k = kstDay(ms); return all.filter(x => x[0] >= k).reduce((o, x) => ({ v: o.v + x[1], pv: o.pv + x[2] }), { v: 0, pv: 0 }); };
  // 인기 페이지: 그래프 기간마다 (24시간 · 14일 · 30일 · 1년 · 전체). 30일 안쪽은 날짜별 정확한 값을 합침
  const [t24, tOld] = await Promise.all([
    pathTop(env, tag, h0, now).catch(() => []),
    older.length ? pathTop(env, tag, start, Date.parse(recent[0] + 'T00:00:00+09:00')).catch(() => []) : Promise.resolve([]),
  ]);
  const rank = (...lists) => {
    const m = {}; for (const l of lists) for (const [p0, c] of l) { const p = normP(p0); m[p] = (m[p] || 0) + c; }
    return Object.entries(m).sort((x, y) => y[1] - x[1]).slice(0, topN);
  };
  const dayTops = n => dayList.slice(-n).map(d => (st[d] || {}).top || []);
  const y1 = kstDay(R.today - 364 * 86400e3);
  const tops = { '24h': rank(t24), '14d': rank(...dayTops(14)), '30d': rank(...dayTops(30)),
    '1y': rank(...dayTops(30), older.length && older[0] >= y1 ? tOld : []), all: rank(...dayTops(30), tOld) };
  if (names) {   // 단지·분양권 주소에 이름표 붙이기
    const ps = [...new Set(Object.values(tops).flat().map(x => x[0]))];
    const sl = await slugNames();
    const nv = Object.fromEntries(await Promise.all(ps.map(async p => { const q = p.replace(/\.html$/, ''); return [p, sl[q] ? [sl[q]] : await pageName(env, p)]; })));
    for (const k in tops) tops[k] = tops[k].map(([p, c]) => nv[p] ? [p, c, ...nv[p]] : [p, c]);
  }
  const top = tops['30d'];
  // 지도 사용량: 지도 화면(/map) 페이지뷰 = 네이버 지도 불러온 횟수 (이번 달 · 오늘) — 네이버 클라우드 월 한도와 비교용
  const mapOf = d => ((st[d] || {}).top || []).reduce((a, [p, c]) => a + (normP(p) === '/map' ? c : 0), 0), m0 = kstDay(R.month);
  const mapv = { today: mapOf(todayS), month: dayList.filter(d => d >= m0).reduce((a, d) => a + mapOf(d), 0) };
  const hm = {};
  for (const r of hours.h) hm[Date.parse(r.dimensions.datetimeHour)] = [r.sum.visits, r.count];
  const h24 = [];   // [한국 시(0~23), 방문, 페이지뷰]
  for (let i = 0; i < 24; i++) { const t = h0 + i * 3600e3, x = hm[t] || [0, 0]; h24.push([new Date(t + KST).getUTCHours(), x[0], x[1]]); }
  const span = (a, b) => { const ka = kstDay(a), kb = kstDay(b); return all.filter(x => x[0] >= ka && x[0] < kb).reduce((o, x) => ({ v: o.v + x[1], pv: o.pv + x[2] }), { v: 0, pv: 0 }); };
  const md = new Date(R.month + KST), pm = Date.UTC(md.getUTCFullYear(), md.getUTCMonth() - 1, 1) - KST;
  const prev = { yday: span(R.today - 86400e3, R.today), lweek: span(R.week - 7 * 86400e3, R.week), lmonth: span(pm, R.month) };   // 어제 · 지난주 · 지난달 (전체 기간)
  return { today: from(R.today), week: from(R.week), month: from(R.month), total: from(start), prev, d14: all.slice(-14), days: all, top, tops, h24, mapv };
}

// ---- 들어온 곳 (검색 유입): 날짜별 방문을 들어온 사이트(refererHost)로 나눔 — 첫날부터, 하루씩
// [날짜, 네이버, 구글, 카카오톡·SNS, 그 외(직접·다음 등 다른 검색 포함), 전체, 네이버 카페]. 지난 날은 D1(stats_day, 'ref|' 키)에 보관,
// 보관 안 된 날은 요청마다 REF_NEW_MAX 개씩만 새로 물음 (외부 호출 50개 제한)
const REF_NEW_MAX = 4;
const refKind = h => { h = String(h || '').toLowerCase();
  if (/(^|\.)cafe\.naver\.com$/.test(h)) return 5;   // 네이버 카페 (26.12.16부터 따로 — 전엔 네이버 검색에 섞임)
  if (/(^|\.)naver\.com$/.test(h)) return 1;
  if (/(^|\.)google\.[a-z.]+$/.test(h)) return 2;
  if (/(^|\.)(kakao\.com|kakaocorp\.com|instagram\.com|facebook\.com|t\.co|x\.com|twitter\.com|band\.us|youtube\.com|threads\.net)$/.test(h)) return 3;
  return 4; };
async function refDay(env, tag, day, isToday) {
  const mk = 'ref|' + tag + '|' + day;
  if (!isToday && MEM.has(mk)) return MEM.get(mk);
  const s = Date.parse(day + 'T00:00:00+09:00'), e = Math.min(s + 86400e3, Date.now());
  const a = await gql(env, tag, s, e, 'r: rumPageloadEventsAdaptiveGroups(limit: 200, orderBy: [sum_visits_DESC], filter: FILTER) { sum { visits } dimensions { refererHost } }');
  const out = [0, 0, 0, 0, 0, 0];
  for (const r of a.r) { const v = r.sum.visits || 0; if (!v || /(^|\.)nextdoorprice\.com$/.test(r.dimensions.refererHost || '')) continue; out[refKind(r.dimensions.refererHost)] += v; out[0] += v; }
  if (!isToday) {
    MEM.set(mk, out);
    if (env.HITS) await env.HITS.prepare('INSERT OR REPLACE INTO stats_day (k, v) VALUES (?1, ?2)').bind(mk, JSON.stringify(out)).run().catch(() => {});
  }
  return out;
}
async function refDays(env, tag, now) {
  if (!tag || !env.CF_STATS_TOKEN || !env.ACCOUNT_ID) return { error: '설정 필요' };
  if (env.HITS) {
    try {
      await env.HITS.prepare('CREATE TABLE IF NOT EXISTS stats_day (k TEXT PRIMARY KEY, v TEXT NOT NULL)').run();
      const r = await env.HITS.prepare('SELECT k, v FROM stats_day WHERE k >= ?1 AND k < ?2').bind('ref|' + tag + '|', 'ref|' + tag + '|~').all();
      for (const x of r.results) if (!MEM.has(x.k)) MEM.set(x.k, JSON.parse(x.v));
    } catch (e) {}
  }
  const today = kstMidnight(now), todayS = kstDay(now), list = [];
  for (let t = Date.parse(ND_START + 'T00:00:00+09:00'); t <= today; t += 86400e3) list.push(kstDay(t));   // 첫날부터 전부 (누적 그래프)
  const miss = list.filter(d => d !== todayS && !MEM.has('ref|' + tag + '|' + d)).slice(-REF_NEW_MAX);
  const ask = list.filter(d => d === todayS || MEM.has('ref|' + tag + '|' + d) || miss.includes(d));
  const res = await Promise.all(ask.map(d => refDay(env, tag, d, d === todayS)));
  return { days: ask.map((d, i) => { const o = res[i]; return [d, o[1], o[2], o[3], o[4], o[0], o[5] || 0]; }), wait: list.length - ask.length };
}

// ---- Cloudflare 하루 요청 한도 (무료 플랜: Workers + Pages Functions 합쳐 하루 10만 회, UTC 0시 = 한국 오전 9시에 0부터)
// 단지·분양권 페이지(Pages Functions)와 알림·조회수·현황 Worker 요청을 날짜(UTC)별로 합침. 최근 8일.
async function cfq(env, body) {
  const r = await fetch('https://api.cloudflare.com/client/v4/graphql', {
    method: 'POST', headers: { Authorization: `Bearer ${env.CF_STATS_TOKEN}`, 'content-type': 'application/json' },
    body: JSON.stringify({ query: `query { viewer { accounts(filter: {accountTag: "${env.ACCOUNT_ID}"}) { ${body} } } }` }),
  });
  const j = await r.json();
  if (j.errors) throw new Error(j.errors[0]?.message || 'error');
  return j.data.viewer.accounts[0];
}
async function cfUsage(env, now) {
  if (!env.CF_STATS_TOKEN || !env.ACCOUNT_ID) return { error: '설정 필요' };
  const d1 = new Date(now).toISOString().slice(0, 10), d0 = new Date(now - 7 * 86400e3).toISOString().slice(0, 10);
  const flt = `{date_geq: "${d0}", date_leq: "${d1}"}`, err = [];
  const [w, p] = await Promise.all([
    cfq(env, `w: workersInvocationsAdaptive(limit: 2000, filter: ${flt}) { sum { requests } dimensions { date scriptName } }`).then(a => a.w).catch(e => { err.push('Workers: ' + e.message); return []; }),
    cfq(env, `p: pagesFunctionsInvocationsAdaptiveGroups(limit: 100, filter: ${flt}) { sum { requests } dimensions { date } }`).then(a => a.p).catch(e => { err.push('Pages: ' + e.message); return []; }),
  ]);
  const days = {}, by = {};
  const add = (d, name, n) => { days[d] = (days[d] || 0) + n; if (d === d1) by[name] = (by[name] || 0) + n; };
  for (const r of w) add(r.dimensions.date, r.dimensions.scriptName || '?', r.sum.requests);
  for (const r of p) add(r.dimensions.date, 'pages', r.sum.requests);
  const list = [];
  for (let t = Date.parse(d0); t <= Date.parse(d1); t += 86400e3) { const d = new Date(t).toISOString().slice(0, 10); list.push([d, days[d] || 0]); }
  return { day: d1, today: days[d1] || 0, by: Object.entries(by).sort((a, b) => b[1] - a[1]), days: list, err: err.length ? err.join(' · ') : null };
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
// 매일자람 원자료
//  - 화면·가입 전환·이미지: JARAM_STATS_KEY 가 있으면 통계 전용 함수 get_jaram_stats (공개 키 + 통계 열쇠 — 기록·계정은 못 읽음)
//  - 가입자·가족 공간·오늘 기록: 통계 함수가 주면 그 값, 아니면 secret 키(JR_SUPABASE_KEY 가 sb_secret_ 일 때만)
async function jrRaw(env, R) {
  const since = new Date(R.today).toISOString(), today = kstDay(R.today);
  const pub = env.JR_PUBLIC_KEY || (env.JR_SUPABASE_KEY && env.JR_SUPABASE_KEY.startsWith('sb_publishable_') ? env.JR_SUPABASE_KEY : '');
  const secretOK = !!env.JR_SUPABASE_KEY && !env.JR_SUPABASE_KEY.startsWith('sb_publishable_');
  const rows = (a, k) => Array.isArray(a) ? a.map(x => [x.day, x[k], x.n]) : null;
  let st = null, stErr = null;
  if (env.JARAM_STATS_KEY && pub) {
    const from = [JR_START, kstDay(R.today - 399 * 86400e3)].sort()[1];   // 최대 400일
    try {
      const r = await fetch(env.JR_SUPABASE_URL.replace(/\/$/, '') + '/rest/v1/rpc/get_jaram_stats', {
        method: 'POST', headers: { apikey: pub, 'content-type': 'application/json' },
        body: JSON.stringify({ p_key: env.JARAM_STATS_KEY, p_from: from, p_to: today }) });
      if (!r.ok) throw new Error(`매일자람 통계 함수 ${r.status}`);
      st = await r.json();
    } catch (e) { stErr = String(e.message || e); }
  }
  const out = { users: null, fam: null, logsToday: null, familiesToday: null,
    screens: st ? rows(st.screens, 'screen') : stErr ? { error: stErr } : null,
    imgs: st ? rows(st.images, 'kind') : stErr ? { error: stErr } : null,
    funnel: st ? rows(st.funnel, 'step') : null };
  if (st && Array.isArray(st.users)) {   // 통계 함수가 가입자 등도 주는 경우 (확장 후)
    out.users = st.users.map(t => Date.parse(t)); out.fam = (st.families || []).map(t => Date.parse(t));
    out.logsToday = st.logs_today ?? null; out.familiesToday = st.families_today ?? null;
  }
  if (!secretOK) return out;
  const count = async q => { const r = await sb(env, q, { method: 'HEAD', headers: { Prefer: 'count=exact' } }); return +(r.headers.get('content-range') || '0/0').split('/')[1] || 0; };
  const tri = (path, k) => sb(env, path).then(r => r.json()).then(a => rows(a, k)).catch(e => ({ error: String(e.message || e) }));
  const jobs = [];
  if (!out.users) jobs.push((async () => {
    const users = [];
    for (let p = 1; p < 50; p++) {   // auth 사용자 목록 (1,000명씩)
      const j = await (await sb(env, `/auth/v1/admin/users?page=${p}&per_page=1000`)).json();
      const list = j.users || [];
      users.push(...list.map(u => Date.parse(u.created_at)));
      if (list.length < 1000) break;
    }
    const [famRows, logsToday, fams] = await Promise.all([
      sb(env, '/rest/v1/families?select=created_at&limit=100000').then(r => r.json()),
      count(`/rest/v1/docs?select=id&coll=eq.logs&updated_at=gte.${since}`),
      sb(env, `/rest/v1/docs?select=family_id&coll=eq.logs&updated_at=gte.${since}&limit=10000`).then(r => r.json()),
    ]);
    Object.assign(out, { users, fam: famRows.map(x => Date.parse(x.created_at)), logsToday, familiesToday: new Set(fams.map(x => x.family_id)).size });
  })());
  if (!st) jobs.push(
    tri(`/rest/v1/screen_views?select=day,screen,n&day=gte.${JR_START}&limit=100000`, 'screen').then(v => { out.screens = v; }),
    tri(`/rest/v1/image_saves?select=day,kind,n&day=gte.${JR_START}&limit=100000`, 'kind').then(v => { out.imgs = v; }),
    tri(`/rest/v1/funnel_events?select=day,step,n&day=gte.${JR_START}&limit=100000`, 'step').then(v => { out.funnel = Array.isArray(v) ? v : null; }));
  await Promise.all(jobs);
  return out;
}
async function jaram(env, now) {
  const R = ranges(now);
  const web = env.JR_SITE_TAG ? site(env, env.JR_SITE_TAG, JR_START, now, 20).catch(e => ({ error: String(e.message || e) })) : Promise.resolve({ error: '설정 필요 (사이트 태그)' });
  if (!env.JR_SUPABASE_URL || !(env.JR_SUPABASE_KEY || env.JARAM_STATS_KEY)) return { web: await web, error: '설정 필요 (Supabase)' };
  const raw = await jrRaw(env, R), users = raw.users;
  const extra = { screens: raw.screens, imgs: raw.imgs, funnel: raw.funnel, today: kstDay(now) };
  if (!users) return { web: await web, ...extra, error: '가입자·가족 수는 매일자람 통계 함수에 추가되면 보여요' };
  const cnt = s => users.filter(t => t >= s).length;
  const join = {}, h0 = Math.floor(now / 3600e3) * 3600e3 - 23 * 3600e3, jh = new Array(24).fill(0);
  for (const t of users) { const d = kstDay(t); join[d] = (join[d] || 0) + 1; if (t >= h0) jh[Math.min(23, Math.floor((t - h0) / 3600e3))]++; }
  const days = [];   // 시작일(또는 첫 가입일)부터 오늘까지 날짜별 신규 가입
  const first = Math.min(Date.parse(JR_START + 'T00:00:00+09:00'), ...users);
  for (let t = kstMidnight(first); t <= R.today; t += 86400e3) { const d = kstDay(t); days.push([d, join[d] || 0]); }
  const h24 = jh.map((n, i) => [new Date(h0 + i * 3600e3 + KST).getUTCHours(), n]);
  const ft = raw.fam, fc = s => ft.filter(t => t >= s).length;
  return {
    web: await web,
    users: { today: cnt(R.today), week: cnt(R.week), month: cnt(R.month), total: users.length, d14: days.slice(-14), days, h24 },
    families: ft.length, fam: { today: fc(R.today), week: fc(R.week), total: ft.length },
    logsToday: raw.logsToday, familiesToday: raw.familiesToday, ...extra,
  };
}

// ---------- 실행·예약 탭: GitHub Actions 실행 시간 (공개 저장소라 키 없이 읽음 · 선택 GH_TOKEN) ----------
// 30분 동안 D1(runs_cache)에 보관 — GitHub 키 없는 조회는 시간당 60번까지라 자주 묻지 않음. 실패하면 보관본을 그대로
const GH_REPO = 'msg8348/Dashboard', RULE_START = Date.parse('2026-12-31T08:00:00Z');   // 정기 일정을 05·07시만 남긴 때 (그 뒤 실행만으로 횟수 추정)
const PEND_RE = /\.py$|^templates\/(apt|pre)\.html$|^tools\/.*\.json$|^data\//;   // 화면 배포(전체 배포)가 있어야 반영되는 파일
function runKey(r) {
  const f = (r.path || '').split('/').pop().replace(/\.ya?ml$/, '');
  if (f === 'Dashboard') {
    const k = new Date(Date.parse(r.created_at) + KST), h = k.getUTCHours(), m = k.getUTCMinutes();
    return h === 5 && m < 10 ? 'col' : h === 7 && m < 10 ? 'chk' : 'full';   // 예약은 정각에 요청됨 — 그 밖은 화면 배포(요청)
  }
  return { AutoPost: 'post', History: 'hist', Sub: 'sub', UI: 'ui', Kshare: 'ks', Push: 'srv', Stats: 'srv', Cron: 'srv', Android: 'and' }[f] || 'etc';
}
async function gh(env, path) {
  const h = { 'user-agent': 'nextdoorprice-stats', accept: 'application/vnd.github+json' };
  if (env.GH_TOKEN) h.authorization = 'Bearer ' + env.GH_TOKEN;
  const r = await fetch('https://api.github.com/repos/' + GH_REPO + path, { headers: h });
  if (!r.ok) throw new Error('GitHub ' + r.status);
  return r.json();
}
async function runsCalc(env, now) {
  const k = new Date(now + KST), mStart = Date.UTC(k.getUTCFullYear(), k.getUTCMonth(), 1) - KST;
  const wStart = Math.max(RULE_START, now - 30 * 86400e3), aStart = now - 30 * 86400e3;
  const since = Math.min(mStart, aStart), runs = [];
  for (let p = 1; p <= 25; p++) {
    const j = await gh(env, `/actions/runs?per_page=100&page=${p}&created=%3E%3D${new Date(since).toISOString().slice(0, 19)}Z`);
    runs.push(...(j.workflow_runs || []));
    if ((j.workflow_runs || []).length < 100) break;
  }
  const R = {}, live = [];
  const row = key => R[key] || (R[key] = { m: [0, 0], w: [0, 0], d: [] });
  let lastFull = null, lastDeploy = null;
  for (const r of runs) {
    if (!r.run_started_at) continue;
    const st = Date.parse(r.run_started_at), cr = Date.parse(r.created_at), done = r.status === 'completed';
    const min = Math.min(360, Math.max(1, Math.ceil(((done ? Date.parse(r.updated_at) : now) - st) / 60e3)));
    const x = row(runKey(r));
    if (cr >= mStart) { x.m[0]++; x.m[1] += min; }
    if (cr >= wStart) { x.w[0]++; x.w[1] += min; }
    if (done && r.conclusion === 'success' && cr >= aStart) x.d.push(min);
    if (!done) live.push([runKey(r), st]);
    const rk = runKey(r);
    if (rk === 'full' && done && r.conclusion !== 'cancelled' && (!lastFull || cr > lastFull.t)) lastFull = { t: cr, c: r.conclusion, min };
    if ((rk === 'full' || rk === 'col') && done && r.conclusion === 'success' && min >= 10 && (!lastDeploy || cr > lastDeploy.t)) lastDeploy = { t: cr, sha: r.head_sha };
  }
  for (const x of Object.values(R)) {   // 회당 시간: 최근 성공한 실행 7번의 가운뎃값 (튀는 실행에 덜 흔들리게)
    const d = x.d.slice(0, 7).sort((a, b) => a - b); x.a = [x.d.length, d.length ? d[d.length >> 1] : 0]; delete x.d;   // 최근 7번 (요즘 하는 일 기준)
  }
  let pend = null;   // 마지막 전체 배포 뒤 main 에 들어온 변경 중 전체 배포가 있어야 반영되는 것
  if (lastDeploy) {
    try {
      const c = await gh(env, `/compare/${lastDeploy.sha}...main`), list = (c.commits || []).slice(-15), hit = [];
      for (const x of list) {
        const d = await gh(env, '/commits/' + x.sha);
        if ((d.files || []).some(f => PEND_RE.test(f.filename))) hit.push(String(x.commit.message || '').split('\n')[0].replace(/\s*\(#\d+\)$/, '').slice(0, 60));
      }
      pend = { n: hit.length, list: hit, more: (c.commits || []).length > 15 };
    } catch (e) { pend = null; }
  }
  let cafe = null;
  try {
    const cr = env.HITS && await env.HITS.prepare('SELECT v FROM cafe_cfg WHERE id = 1').first();
    if (cr) { const v = JSON.parse(cr.v); cafe = { on: !!v.on, gap: +v.gap || 0, n: (v.cafes || []).filter(c => c.a).length, all: (v.cafes || []).length }; }
  } catch (e) {}
  return { at: now, mStart, wDays: (now - wStart) / 86400e3, rows: R, live, lastFull, pend, cafe };
}
async function runsApi(req, env, url) {
  const key = url.searchParams.get('k') || req.headers.get('x-key') || '', tok = req.headers.get('x-tok') || '';
  const ipk = await ipKey(req);
  if (await failed(env, ipk) >= 20) return json({ error: 'locked' }, 429);
  if (!(env.ACCESS_KEY && key && same(key, env.ACCESS_KEY)) && !(tok && await sessOk(env, tok))) { await failed(env, ipk, true); return json({ error: 'key' }, 401); }
  if (!env.HITS) return json({ error: 'db' }, 500);
  await env.HITS.prepare('CREATE TABLE IF NOT EXISTS runs_cache (id INTEGER PRIMARY KEY, t INTEGER NOT NULL, v TEXT NOT NULL)').run();
  const c = await env.HITS.prepare('SELECT t, v FROM runs_cache WHERE id = 1').first(), now = Date.now();
  const age = c ? now - c.t : Infinity, fresh = url.searchParams.get('fresh') === '1';
  if (c && (age < 30 * 60e3 && !(fresh && age > 5 * 60e3))) return json(JSON.parse(c.v));
  try {
    const v = await runsCalc(env, now);
    await env.HITS.prepare('INSERT INTO runs_cache (id, t, v) VALUES (1, ?1, ?2) ON CONFLICT(id) DO UPDATE SET t = ?1, v = ?2').bind(now, JSON.stringify(v)).run();
    return json(v);
  } catch (e) {
    if (c) return json({ ...JSON.parse(c.v), stale: String(e.message || e).slice(0, 40) });
    return json({ error: String(e.message || e).slice(0, 60) }, 502);
  }
}
