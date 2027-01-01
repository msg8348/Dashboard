// 옆집얼마 알림 서버 (Cloudflare Worker)
// - 사이트의 '알림 켜기' → POST /sub 로 기기별 구독·선택(관심단지, 주요거래 소식 지역)을 KV 에 저장
// - 5분마다(cron) 사이트의 push.json(그날 알림 재료)을 읽어
//     ① 새 공개일이면: 관심단지에 새 거래가 있는 기기에 '관심단지 실거래' 알림
//     ② 한국시간 07시 이후 하루 한 번: 주요거래 소식을 켠 기기에 관심지역 요약·대표 거래 알림 (누르면 지역 페이지)
//     ③ 한국시간 08시 이후 하루 한 번: 관심 청약(관심단지에 담은 청약 단지)의 특별공급·1순위·2순위·발표·계약 당일 알림
//   기기가 많으면 한 번에 BATCH 개씩 나눠 보내고 다음 실행에서 이어 보냄.
// - 단지·분양권 페이지 조회 수(/hit) → D1, 인기단지 '실시간 검색' 순위(/rank)
// - 알림 서명 키(VAPID)는 처음 요청 때 만들어 KV 에 보관 (밖으로 나가는 건 공개키뿐)
// - 카카오 로그인(/auth/kakao) + 관심단지 저장(/me/fav)·조건 저장(/me/data): 카카오 회원번호는 해시로만, 관심단지·비교 단지 주소와 AI단지추천 입력값만 KV 에 보관
//   (secret: KAKAO_REST_KEY, 선택 KAKAO_CLIENT_SECRET · 카카오 개발자 콘솔 Redirect URI = 이 Worker 의 /auth/kakao/cb)
// - 네이버 카페 글쓰기(/naver/…): 운영자(카페 공유 도우미 비밀번호 로그인)만 — 네이버 로그인 토큰은 D1(naver_tok)에만
//   (secret: NAVER_CAFE_CLIENT_ID · NAVER_CAFE_CLIENT_SECRET · 네이버 개발자센터 Callback URL = 이 Worker 의 /naver/callback)
// 배포: .github/workflows/Push.yml (wrangler)

const SITE = 'https://nextdoorprice.com';
const ORIGINS = [SITE, 'https://www.nextdoorprice.com', 'http://localhost:8765'];
const DW_PAGES = ['home', 'region', 'apt', 'pre', 'major', 'hi', 'weekly', 'act', 'pop', 'sub', 'supply', 'rate', 'budget', 'fav', 'cmp', 'school', 'other'];   // 체류시간 화면 종류
const DW_BINS = [10, 30, 60, 180, 600];   // 체류시간 구간: 10초 미만 · 10~30초 · 30초~1분 · 1~3분 · 3~10분 · 10분 이상
const dwBin = s => { const i = DW_BINS.findIndex(x => s < x); return i < 0 ? DW_BINS.length : i; };
const EV_PAGES = ['report', 'major', 'hi', 'weekly', 'act', 'card', 'fav', 'apt', 'pre', 'rate'];   // 이미지 저장 버튼이 있는 화면
const BATCH = 15;            // 한 번 실행에 보내는 기기 수 (무료 요금제 CPU 한도 고려)
const SUMMARY_HOUR = 7;      // 한국시간 아침 요약 시각
const SUMMARY_LATE = 10;     // 이 시각까지 오늘 배포가 안 끝나면 '반영이 늦어지고 있어요' 로 보냄
const built = data => String(data.built || data.date || '');   // push.json 을 만든 날 (예전 파일엔 built 가 없어 date 로)
const SUB_HOUR = 8;          // 관심 청약 일정 알림 시각 (그날 일정이 있는 단지)
const RPRE_HOUR = 20;        // 금통위 전날 미리 알림 시각
const RATE_HOUR = 11;        // 금통위 결정 날: 이 시각부터 한국은행(ECOS) 기준금리를 10분마다 확인 → 결과 알림 (결정 이틀 뒤까지)
// 금통위 통화정책방향 결정회의 (한국은행 발표 일정 — 해마다 추가 · templates/rate.html MPC 와 같게)
const MPC = ['20261126', '20270114', '20270225', '20270409', '20270527', '20270715', '20270826', '20271015', '20271125'];

export default {
  async fetch(req, env, ctx) {
    const url = new URL(req.url);
    const origin = req.headers.get('Origin') || '';
    const cors = {
      'Access-Control-Allow-Origin': ORIGINS.includes(origin) ? origin : SITE,
      'Access-Control-Allow-Methods': 'GET, POST, PUT, OPTIONS',
      'Access-Control-Allow-Headers': 'Content-Type, Authorization',
      'Vary': 'Origin',
    };
    const json = (o, status = 200) => new Response(JSON.stringify(o), { status, headers: { ...cors, 'Content-Type': 'application/json' } });
    if (url.pathname.startsWith('/naver/')) {   // 네이버 카페 글쓰기 (운영자 전용) — x-tok 헤더를 허락하는 자체 CORS 라 OPTIONS 보다 먼저
      try { return await naver(req, env, url); } catch (e) { return new Response(JSON.stringify({ error: 'server' }), { status: 500, headers: { 'content-type': 'application/json', ...(NV_ORIGINS.includes(origin) ? { 'Access-Control-Allow-Origin': origin, Vary: 'Origin' } : {}) } }); }
    }
    if (req.method === 'OPTIONS') return new Response(null, { headers: cors });
    try {
      if (url.pathname.startsWith('/auth/') || url.pathname.startsWith('/me/')) return await auth(req, env, url, json);
      if (url.pathname === '/vapid') return json({ key: (await vapid(env)).pub });
      if (url.pathname === '/opentime') {   // 새벽 공개 시각 측정 결과 (최근 14일)
        if (url.searchParams.get('try') === '1') return json(await openTime(env, Date.now(), true) || { off: 1 });
        const l = await env.SUBS.list({ prefix: 'ot:' }), out = {};
        for (const x of l.keys.map(x => x.name).sort().slice(-14)) out[x.slice(3)] = JSON.parse(await env.SUBS.get(x) || 'null');
        return json({ on: !!env.MOLIT_API_KEY, days: out });
      }
      if (url.pathname === '/sub' && req.method === 'POST') {   // 알림 켜기·관심단지 변경 저장 (12.13 #693 정리 때 실수로 빠졌던 것 복구)
        if (!(await allow(env, req, 'sub', 30))) return json({ ok: false, error: 'too many' }, 429);   // 한 IP 하루 30번까지
        const b = await req.json();
        if (b && typeof b.apns === 'string') return json(await subApns(env, b));   // iOS 앱 (Apple 푸시)
        if (b && typeof b.fcm === 'string') return json(await subFcm(env, b));   // 안드로이드 앱 (Firebase)
        const s = b && b.sub;
        if (!s || typeof s.endpoint !== 'string' || !/^https:\/\//.test(s.endpoint) || !s.keys || !s.keys.p256dh || !s.keys.auth) return json({ ok: false, error: 'bad subscription' }, 400);
        const rec = {
          sub: { endpoint: s.endpoint, keys: { p256dh: String(s.keys.p256dh), auth: String(s.keys.auth) } },
          fav: Array.isArray(b.fav) ? b.fav.filter(p => typeof p === 'string' && p.length < 120).slice(0, 200) : [],
          favOn: !!b.favOn,
          subOn: b.subOn === undefined ? !!b.favOn : !!b.subOn,   // 관심 청약 (예전 앱·웹은 관심단지 스위치와 같이)
          daily: !!b.daily,
          rateOn: !!b.rateOn,   // 금통위 결과 (결정 날 · 전날 저녁)
          region: typeof b.region === 'string' ? b.region.slice(0, 120) : '',
          rname: typeof b.rname === 'string' ? b.rname.slice(0, 40) : '',
          at: Date.now(),
        };
        if (!rec.favOn && !rec.subOn && !rec.daily && !rec.rateOn) { await env.SUBS.delete(await subKey(s.endpoint)); return json({ ok: true, removed: true }); }
        await env.SUBS.put(await subKey(s.endpoint), JSON.stringify(rec));
        return json({ ok: true });
      }
      if (url.pathname === '/unsub' && req.method === 'POST') {
        const b = await req.json();
        if (b && typeof b.endpoint === 'string') await env.SUBS.delete(await subKey(b.endpoint));
        if (b && typeof b.apns === 'string' && /^[0-9a-f]{64,200}$/.test(b.apns)) await env.SUBS.delete(await subKey('apns:' + b.apns));
        if (b && typeof b.fcm === 'string' && FCM_RE.test(b.fcm)) await env.SUBS.delete(await subKey('fcm:' + b.fcm));
        return json({ ok: true });
      }
      if (url.pathname === '/ev' && req.method === 'POST') {   // 이미지 저장·공유 1회 ('img|화면') · 앱/홈 아이콘 방문 ('src|app|pwa') — 날짜·종류·화면·횟수만
        if (!env.HITS) return json({ ok: false });
        const [ev, page] = String(await req.text()).slice(0, 40).split('|');
        // img: 이미지 저장·공유 / src: 옆집얼마 앱('app')·홈 화면 아이콘('pwa')·네이버 카페 글 링크('cafe', 들어온 곳 정보 없을 때)로 연 방문 (기기 세션마다 1번 — 현황판 '검색 유입')
        // fr: 카페 글 링크 꼬리표(cafe · cafe-busan …)로 들어온 방문 — 꼬리표마다 세션 1번 (카페 공유 현황의 카페별 '유입')
        if (!(ev === 'img' && EV_PAGES.includes(page)) && !(ev === 'src' && (page === 'app' || page === 'pwa' || page === 'cafe')) && !(ev === 'fr' && /^cafe(-[a-z0-9-]{1,30})?$/.test(page || '')) && !(ev === 'fp' && /^[a-z2-9]{6}$/.test(page || ''))) return json({ ok: false }, 400);   // fp: 카페 글 하나(pk)로 들어온 방문 (12.24)
        await ensureTables(env);
        if (!(await allow(env, req, 'ev', 100))) return json({ ok: false }, 429);   // 한 IP 하루 100번까지
        await env.HITS.prepare('INSERT INTO events (day, ev, page, n) VALUES (?1, ?2, ?3, 1) ON CONFLICT(day, ev, page) DO UPDATE SET n = n + 1').bind(kstDate(), ev, page).run();
        return json({ ok: true });
      }
      if (url.pathname === '/dw' && req.method === 'POST') {   // 체류시간 ('화면|초|첫번째') — 날짜·화면별 횟수·초 합계만
        if (!env.HITS) return json({ ok: false });
        const [page, sec, first, cumS] = String(await req.text()).slice(0, 40).split('|');
        const n = parseInt(sec, 10);
        if (!DW_PAGES.includes(page) || !(n >= 1 && n <= 1800)) return json({ ok: false }, 400);
        await ensureTables(env);
        if (!(await allow(env, req, 'dw', 600))) return json({ ok: false }, 429);   // 한 IP 하루 600번까지
        await env.HITS.prepare('INSERT INTO dwell (day, page, n, s) VALUES (?1, ?2, ?3, ?4) ON CONFLICT(day, page) DO UPDATE SET n = n + ?3, s = s + ?4')
          .bind(kstDate(), page, first === '1' ? 1 : 0, n).run();
        // 구간별 분포: 이 화면 누적 초가 속한 구간 (다시 보내면 이전 구간에서 빼고 새 구간에 더함)
        const cum = parseInt(cumS, 10);
        if (cum >= n && cum <= 86400) {
          const nb = dwBin(cum), ob = first === '1' ? -1 : dwBin(cum - n), day = kstDate(), up = 'INSERT INTO dwbin (day, page, b, n) VALUES (?1, ?2, ?3, ?4) ON CONFLICT(day, page, b) DO UPDATE SET n = n + ?4';
          if (nb !== ob) await env.HITS.batch([env.HITS.prepare(up).bind(day, page, nb, 1)].concat(ob >= 0 ? [env.HITS.prepare(up).bind(day, page, ob, -1)] : []));
        }
        return json({ ok: true });
      }
      if (url.pathname === '/hit' && req.method === 'POST') {   // 단지·분양권 페이지 조회 1회 (기기마다 하루 한 번)
        if (!env.HITS) return json({ ok: false });
        const b = JSON.parse(await req.text() || '{}');
        const p = String(b.p || '');
        if (!/^[a-z-]+\/(apt|pre)\/[\w-]+\.html$/.test(p)) return json({ ok: false }, 400);
        const day = kstDate(), sido = p.split('/')[0];
        // 단지 이름·구·동 등은 사이트가 보낸 값을 믿지 않고 원본 페이지(R2)에서 읽음 → 없는 주소·가짜 이름은 기록 안 됨
        const m = await pageMeta(env, p);
        if (!m) return json({ ok: false }, 404);
        await ensureTables(env);
        // 같은 IP·같은 단지는 하루 한 번만, 한 IP 하루 300곳까지 (순위 부풀리기 방지)
        const ip = await ipKey(req, day);
        const first = (await env.HITS.prepare('INSERT OR IGNORE INTO seen (day, ip, k) VALUES (?1, ?2, ?3)').bind(day, ip, p).run()).meta.changes;
        if (!first || !(await allow(env, req, 'hit', 300))) return json({ ok: true, dup: true });
        await env.HITS.batch([
          env.HITS.prepare('INSERT INTO hits (day, path, sido, n) VALUES (?1, ?2, ?3, 1) ON CONFLICT(day, path) DO UPDATE SET n = n + 1').bind(day, p, sido),
          env.HITS.prepare('INSERT INTO meta (path, name, sido, l2, dong, yr, hh, pre) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8) ON CONFLICT(path) DO UPDATE SET name = ?2, l2 = ?4, dong = ?5, yr = ?6, hh = ?7, pre = ?8')
            .bind(p, String(m.n || '').slice(0, 60), sido, String(m.g || '').slice(0, 30), String(m.d || '').slice(0, 20), +m.y || 0, +m.h || 0, m.k ? 1 : 0),
        ]);
        return json({ ok: true });
      }
      if (url.pathname === '/rank') {   // 실시간 검색 순위: ?s=busan&from=YYYYMMDD&to=YYYYMMDD&g=해운대구
        if (!env.HITS) return json({ items: [] });
        const cache = caches.default, ck = new Request(url.toString());
        const hit = await cache.match(ck);
        if (hit) return new Response(hit.body, { headers: { ...cors, 'Content-Type': 'application/json' } });
        const s = url.searchParams.get('s') || '', g = url.searchParams.get('g') || '';
        const from = url.searchParams.get('from') || '', to = url.searchParams.get('to') || '';
        if (!/^[a-z-]+$/.test(s) || !/^\d{8}$/.test(from) || !/^\d{8}$/.test(to)) return json({ items: [] }, 400);
        await ensureTables(env);
        const all = s === 'all';   // 전국: 시도 구분 없이
        const q = (t) => env.HITS.prepare(`SELECT h.path, SUM(h.n) AS n, MAX(h.sido) AS sido, m.name, m.l2, m.dong, m.yr, m.hh, m.pre FROM hits h JOIN meta m ON m.path = h.path
          WHERE ${all ? '?1 = ?1' : 'h.sido = ?1'} AND h.day BETWEEN ?2 AND ?3 ${g && !all ? 'AND m.l2 = ?4' : ''} GROUP BY h.path ORDER BY n DESC, h.path LIMIT 20`).bind(...[s, from, t, ...(g && !all ? [g] : [])]).all();
        const now = (await q(to)).results;
        const today = kstDate(), y = kstDate(-1);
        let prev = null;
        if (to >= today && y >= from) prev = new Map((await q(y)).results.map((r, i) => [r.path, i]));
        const items = now.map((r, i) => ({ ...r, chg: prev ? (prev.has(r.path) ? prev.get(r.path) - i : 'new') : null }));
        const res = json({ items, at: Date.now() });
        const out = new Response(res.body, res);
        out.headers.set('Cache-Control', 'public, max-age=60');
        await cache.put(ck, out.clone());
        return out;
      }
      if (url.pathname === '/kick') {   // 매일 갱신이 끝나면 GitHub Actions 가 호출 → 바로 확인 (중복 발송은 날짜로 막음)
        ctx.waitUntil(run(env));
        return json({ ok: true });
      }
      return new Response('옆집얼마 알림 서버', { headers: cors });
    } catch (e) {
      return json({ ok: false, error: String(e && e.message || e) }, 500);
    }
  },
  async scheduled(event, env, ctx) {
    ctx.waitUntil(run(env));
    ctx.waitUntil(cleanup(env).catch(() => {}));
    ctx.waitUntil(memberBackfill(env).catch(() => {}));
    ctx.waitUntil(openTime(env, event.scheduledTime).catch(() => {}));
  },
};

// ───────── 국토부 실거래 새벽 공개 시각 측정 (12.22 — GitHub OpenTime.yml 대신, Actions 사용량 0) ─────────
// 화~토 KST 03:55 기준 건수 → 04:00·04:15·04:30·04:45 에 몇 개 구만 다시 세어 늘었으면 그 시각을 KV 'ot:날짜' 에 남기고 그날은 끝
// 결과 보기: GET /opentime (최근 14일 · 건수와 시각만, 키 없음)
const OT_CODES = ['11680', '41135', '26350', '11650'];   // 강남구 · 성남 분당구 · 해운대구 · 서초구 (national.py PROBE_CODES 와 같음)
const OT_SLOTS = [235, 240, 255, 270, 285];   // 03:55(기준) · 04:00 · 04:15 · 04:30 · 04:45 (자정부터 분)
async function openTime(env, t, dry) {
  if (!env.MOLIT_API_KEY) return;
  const k = new Date((t || Date.now()) + 9 * 3600e3), dow = k.getUTCDay();
  if (!dry && (dow < 2 || dow > 6)) return;   // 일·월요일(KST)은 새 공개 없음
  const hm = k.getUTCHours() * 60 + k.getUTCMinutes(), slot = dry ? -1 : OT_SLOTS.find(s => hm >= s && hm < s + 5);
  if (slot === undefined) return;
  const day = k.toISOString().slice(0, 10), key = 'ot:' + day;
  const rec = dry ? { chk: [] } : JSON.parse(await env.SUBS.get(key) || '{"chk":[]}');
  if (rec.hit || rec.chk.some(c => c.s === slot)) return;
  const yms = [0, 1].map(i => { const d = new Date(Date.UTC(k.getUTCFullYear(), k.getUTCMonth() - i, 1)); return `${d.getUTCFullYear()}${String(d.getUTCMonth() + 1).padStart(2, '0')}`; });
  const sk = (() => { try { return decodeURIComponent(env.MOLIT_API_KEY); } catch (e) { return env.MOLIT_API_KEY; } })();
  const n = {}, err = [];
  await Promise.all(OT_CODES.flatMap(c => yms.map(async ym => {
    const q = new URLSearchParams({ serviceKey: sk, LAWD_CD: c, DEAL_YMD: ym, pageNo: '1', numOfRows: '1' });
    try {
      const r = await fetch('https://apis.data.go.kr/1613000/RTMSDataSvcAptTradeDev/getRTMSDataSvcAptTradeDev?' + q, { cf: { cacheTtl: 0 } });
      const m = (await r.text()).match(/<totalCount>(\d+)<\/totalCount>/);
      if (m) n[c + ':' + ym] = +m[1]; else err.push(c + ':' + ym + ' ' + r.status);
    } catch (e) { err.push(c + ':' + ym + ' 실패'); }
  })));
  if (dry) return { n, err };   // 지금 국토부에 닿는지만 (저장 안 함)
  const at = k.toISOString().slice(11, 19);
  const base = rec.base || (rec.chk.length ? rec.chk[rec.chk.length - 1].n : null);
  const diff = base ? Object.keys(n).filter(x => x in base && n[x] !== base[x]) : [];
  if (slot === 235) rec.base = n;
  else if (diff.length) rec.hit = at;
  rec.chk.push({ s: slot, at, n, ...(diff.length ? { diff } : {}), ...(err.length ? { err } : {}) });
  await env.SUBS.put(key, JSON.stringify(rec), { expirationTtl: 40 * 86400 });
}

// ───────── 발송 작업 ─────────
async function run(env) {
  const st = JSON.parse(await env.SUBS.get('_state') || '{}');
  let data;
  try {
    const r = await fetch(`https://nextdoorprice.pages.dev/push.json?t=${Date.now()}`, { cf: { cacheTtl: 0 } });   // 봇 차단과 무관한 Pages 주소에서 읽음
    if (!r.ok) return;
    data = await r.json();
  } catch (e) { return; }
  const today = kstDate();
  if (!st.job) {
    const rj = await rateJob(env, st, today).catch(() => null);   // 금통위 결과·전날 알림이 먼저 (시간이 중요)
    if (rj) st.job = rj;
    else if (st.dirty) { delete st.dirty; await save(env, st); }
  }
  if (!st.job) {
    if (data.new && data.date && data.date > (st.favDate || '')) st.job = { type: 'fav', date: data.date, cursor: null, sent: 0 };
    else if (kstHour() >= SUMMARY_HOUR && today > (st.sumDate || '') && kstNow().getUTCDay() > 1 && (built(data) >= today.replace(/-/g, '') || kstHour() >= SUMMARY_LATE)) st.job = { type: 'sum', date: today, cursor: null, sent: 0 };   // 오늘 배포가 아직이면 기다렸다가(5분마다 확인) 끝나면 바로 · 10시까지 안 끝나면 '늦어져요' (12.30)   // 일·월요일은 새 실거래 공개가 없어 주요거래 소식 쉼 (12.25: 주석이 대입을 덮어 화~토 주요거래·청약 알림이 안 나가던 것 고침)
    else if (kstHour() >= SUB_HOUR && today > (st.subDate || '') && data.subs) st.job = { type: 'sub', date: today, cursor: null, sent: 0 };   // 관심 청약: 일정 당일 아침
    else return;
  }
  const job = st.job;
  const list = await env.SUBS.list({ prefix: 's:', cursor: job.cursor || undefined, limit: BATCH });
  const keys = await vapid(env);
  for (const k of list.keys) {
    const rec = JSON.parse(await env.SUBS.get(k.name) || 'null');
    if (!rec) continue;
    const msg = job.type === 'rate' || job.type === 'rpre' ? rateMsg(rec, st, job.type) : job.type === 'fav' ? favMsg(rec, data) : job.type === 'sub' ? subMsg(rec, data, job.date) : sumMsg(rec, data);
    if (!msg) continue;
    const res = rec.apns ? await sendApns(env, rec, msg, k.name).catch(() => null) : rec.fcm ? await sendFcm(env, rec, msg).catch(() => null) : await sendPush(rec.sub, msg, keys).catch(() => null);
    if (res && (res.status === 404 || res.status === 410)) await env.SUBS.delete(k.name);   // 알림을 끄거나 앱을 지운 기기
    else if (res && res.ok) job.sent++;
  }
  if (list.list_complete) {
    if (job.type === 'fav') st.favDate = job.date; else if (job.type === 'sub') st.subDate = job.date; else if (job.type === 'rate') st.rateDate = job.date; else if (job.type === 'rpre') st.rpreDate = job.date; else st.sumDate = job.date;
    st.last = { type: job.type, date: job.date, sent: job.sent, at: Date.now() };
    st.job = null;
  } else job.cursor = list.cursor;
  await save(env, st);
}
const save = (env, st) => env.SUBS.put('_state', JSON.stringify(st));

// ───────── 금통위 결과 알림 (한국은행 ECOS 기준금리 · secret ECOS_API_KEY — 주소에 키가 들어가 기록하지 않음) ─────────
async function ecosBase(env, from, to) {   // [[날짜, 기준금리]] (722Y001 한국은행 기준금리 · 항목 0101000 · 일별)
  const r = await fetch(`https://ecos.bok.or.kr/api/StatisticSearch/${encodeURIComponent(env.ECOS_API_KEY)}/json/kr/1/5000/722Y001/D/${from}/${to}/0101000`, { cf: { cacheTtl: 0 } });
  if (!r.ok) return null;
  const rows = ((await r.json()).StatisticSearch || {}).row || [];
  return rows.map(x => [String(x.TIME), +x.DATA_VALUE]).filter(x => x[0] && isFinite(x[1]));
}
const ymdShift = (d, days) => new Date(Date.UTC(+d.slice(0, 4), +d.slice(4, 6) - 1, +d.slice(6)) + days * 864e5).toISOString().slice(0, 10).replace(/-/g, '');
async function rateJob(env, st, today) {
  if (!env.ECOS_API_KEY) return null;
  const h = kstHour(), tmr = kstDate(1);
  if (MPC.includes(tmr) && h >= RPRE_HOUR && (st.rpreDate || '') < tmr) {   // 전날 저녁: 지금 금리
    const rows = await ecosBase(env, ymdShift(today, -40), today);
    if (!rows || !rows.length) return null;
    st.rpre = { d: tmr, v: rows[rows.length - 1][1] };
    return { type: 'rpre', date: tmr, cursor: null, sent: 0 };
  }
  const d = MPC.find(x => x <= today && x >= kstDate(-2) && (st.rateDate || '') < x);   // 결정 날 ~ 이틀 뒤
  if (!d || (today === d && h < RATE_HOUR)) return null;
  if (st.rateChk && Date.now() - st.rateChk < 9 * 60e3) return null;   // 10분마다 확인
  st.rateChk = Date.now(); st.dirty = 1;
  const rows = await ecosBase(env, ymdShift(d, -1100), today);
  if (!rows) return null;
  const before = rows.filter(x => x[0] < d), after = rows.filter(x => x[0] >= d);
  if (!before.length || !after.length) return null;   // 아직 결과가 안 올라옴
  let lc = null;   // 결정 전 마지막 변경 [날짜, 인상]
  for (let i = before.length - 1; i > 0; i--) if (before[i][1] !== before[i - 1][1]) { lc = [before[i][0], before[i][1] > before[i - 1][1]]; break; }
  st.rate = { d, a: before[before.length - 1][1], b: after[0][1], lc, nx: MPC.find(x => x > d) || '' };
  delete st.dirty;
  return { type: 'rate', date: d, cursor: null, sent: 0 };
}
function rateMsg(rec, st, type) {   // 제목 1줄 + 본문 1줄
  if (!rec.rateOn) return null;
  const md = d => `${d.slice(4, 6)}.${d.slice(6)}(${'일월화수목금토'[new Date(Date.UTC(+d.slice(0, 4), +d.slice(4, 6) - 1, +d.slice(6))).getUTCDay()]})`;
  const p = v => v.toFixed(2) + '%';
  if (type === 'rpre') { const r = st.rpre; return r && { title: '📅 내일 금통위 · 기준금리 발표', body: `지금 ${p(r.v)} · ${md(r.d)} 오전 10시쯤 발표`, url: 'rate.html', tag: 'rpre-' + r.d }; }
  const r = st.rate; if (!r) return null;
  const dl = `${r.d.slice(2, 4)}.${r.d.slice(4, 6)}.${r.d.slice(6)}`, nx = r.nx ? ` · 다음 금통위 ${md(r.nx)}` : '';
  if (r.a === r.b) return { title: `🏦 기준금리 ${p(r.b)} 동결 (${dl})`, body: (r.lc ? `${r.lc[0].slice(2, 4)}.${r.lc[0].slice(4, 6)} ${r.lc[1] ? '인상' : '인하'} 이후 동결` : '동결') + nx, url: 'rate.html', tag: 'rate-' + r.d };
  const up = r.b > r.a;
  return { title: `${up ? '📈' : '📉'} 기준금리 ${Math.abs(r.b - r.a).toFixed(2)}%p ${up ? '인상' : '인하'} (${dl})`, body: `${p(r.a)} → ${p(r.b)}` + nx, url: 'rate.html', tag: 'rate-' + r.d };
}

function favMsg(rec, data) {   // 관심단지 알림: 매매만 — 여러 단지면 단지마다 대표 매매 한 줄(최대 3줄), 한 단지면 그 단지 매매 최대 3줄
  if (!rec.favOn || !rec.fav || !rec.fav.length) return null;
  const hit = rec.fav.filter(p => data.apts && data.apts[p] && data.apts[p].s && data.apts[p].s.length);
  if (!hit.length) return null;
  if (hit.length === 1) {
    const a = data.apts[hit[0]];
    return { title: `⭐ ${a.n} 오늘의 매매 소식`, body: a.s.slice(0, 3).map(x => x[0]).join('\n'), url: hit[0], tag: 'fav-' + data.date };
  }
  const top = hit.map(p => { const a = data.apts[p], b = a.s.find(x => x[2]) || a.s[0]; return { n: a.n, l: b[0], p: b[1], up: b[2] }; })
    .sort((x, y) => (y.up - x.up) || (y.p - x.p));   // 신고가 먼저, 그다음 금액 높은 순
  const lines = top.slice(0, 3).map(x => `${x.n} ${x.l.replace(/^(분양권 )?\S+타입 |^(분양권 )?\d+㎡ /, '$1$2')}`);
  if (top.length > 3) lines[2] += ` 외 ${top.length - 3}곳`;
  return { title: `⭐ 관심단지 ${top.length}곳 오늘의 매매 소식`, body: lines.join('\n'), url: 'fav.html', tag: 'fav-' + data.date };
}
function subMsg(rec, data, today) {   // 관심 청약: 오늘이 특별공급·1순위·2순위·발표·계약 날이면 (단지가 여럿이면 한 줄씩)
  if (!(rec.subOn === undefined ? rec.favOn : rec.subOn) || !rec.fav || !data.subs) return null;
  const md = d => `${+d.slice(4, 6)}.${+d.slice(6)}(${'일월화수목금토'[new Date(Date.UTC(+d.slice(0, 4), +d.slice(4, 6) - 1, +d.slice(6))).getUTCDay()]})`;
  const hit = rec.fav.map(p => [p, data.subs[p]]).filter(([, s]) => s && s.ev && s.ev.some(e => e[0] === today));
  if (!hit.length) return null;
  if (hit.length === 1) {
    const [p, s] = hit[0], i = s.ev.findIndex(e => e[0] === today), nx = s.ev[i + 1];
    const lb = s.ev[i][1];
    const nxl = nx ? `\n다음 일정: ${nx[1]} ${md(nx[0])}` : '';
    if (/발표/.test(lb)) return { title: '📅 관심 청약 당첨자 발표 알림', body: `${s.n} · 오늘 발표\n청약홈에서 당첨 여부를 확인하세요`, url: p, tag: 'sub-' + today };
    if (/계약/.test(lb)) return { title: `📅 ${s.n} 오늘 계약 시작`, body: '계약 일정을 확인하세요' + nxl, url: p, tag: 'sub-' + today };
    return { title: `📅 관심 청약 오늘 ${lb}`, body: `${s.n} · D-day` + nxl, url: p, tag: 'sub-' + today };   // 특별공급·1순위·2순위
  }
  const lines = hit.slice(0, 3).map(([, s]) => `${s.n} · ${s.ev.find(e => e[0] === today)[1]}`);
  if (hit.length > 3) lines[2] += ` 외 ${hit.length - 3}곳`;
  return { title: `📅 관심 청약 ${hit.length}곳 오늘 일정`, body: lines.join('\n'), url: 'fav.html', tag: 'sub-' + today };
}
function sumMsg(rec, data) {   // 주요거래 소식 (예전 '아침 요약'과 합침): 관심지역 숫자 요약 + 오늘 대표 거래
  if (!rec.daily || !rec.region) return null;
  const sido = rec.region.split('/')[0] + '/index.html';   // 주요거래 소식은 시·도 단위 (예전에 구·군을 고른 기기도 그 시·도로)
  const g = data.regions && data.regions[sido];
  const td = kstNow().toISOString().slice(0, 10).replace(/-/g, ''), late = built(data) < td;
  const dl = ` (${td.slice(2, 4)}.${td.slice(4, 6)}.${td.slice(6)})`;   // 제목은 오늘 날짜
  const name = (g && g.n) || '관심지역';
  const nums = g ? `신규 매매 ${g.c.toLocaleString()}건 · 신고가 ${g.h.toLocaleString()}건` + (g.r != null ? ` · 전월세 ${g.r.toLocaleString()}건` : '') : '';
  if (!late && !data.new) return null;   // 국토부 새 공개가 없는 날(배포는 끝남)은 주요거래 알림 안 보냄 (12.30)
  const body = late ? '오늘 실거래 반영이 늦어지고 있어요\n반영되면 앱에서 바로 확인할 수 있어요'   // 10시까지 오늘 배포가 안 끝남 — 지난 숫자는 안 붙임
    : !g ? '오늘의 실거래를 확인해 보세요'
    : nums + (g.t ? `\n${g.t}` : '');
  return { title: `🔥 ${name} 오늘의 주요거래${dl}`, body, url: 'major.html?s=' + encodeURIComponent(rec.region.split('/')[0]), tag: 'sum' };   // 누르면 그 시도 주요거래 화면
}

let tablesReady = false;
async function ensureTables(env) {
  if (tablesReady) return;
  await env.HITS.batch([
    env.HITS.prepare('CREATE TABLE IF NOT EXISTS hits (day TEXT NOT NULL, path TEXT NOT NULL, sido TEXT NOT NULL, n INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (day, path))'),
    env.HITS.prepare('CREATE INDEX IF NOT EXISTS hits_sido_day ON hits (sido, day)'),
    env.HITS.prepare('CREATE TABLE IF NOT EXISTS meta (path TEXT PRIMARY KEY, name TEXT, sido TEXT, l2 TEXT, dong TEXT, yr INTEGER, hh INTEGER, pre INTEGER)'),
    env.HITS.prepare('CREATE TABLE IF NOT EXISTS dwell (day TEXT NOT NULL, page TEXT NOT NULL, n INTEGER NOT NULL DEFAULT 0, s INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (day, page))'),
    env.HITS.prepare('CREATE TABLE IF NOT EXISTS dwbin (day TEXT NOT NULL, page TEXT NOT NULL, b INTEGER NOT NULL, n INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (day, page, b))'),
    env.HITS.prepare('CREATE TABLE IF NOT EXISTS events (day TEXT NOT NULL, ev TEXT NOT NULL, page TEXT NOT NULL, n INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (day, ev, page))'),
    // 남용 방지 (IP 는 날짜를 섞은 해시로만, 이틀 뒤 지움)
    env.HITS.prepare('CREATE TABLE IF NOT EXISTS seen (day TEXT NOT NULL, ip TEXT NOT NULL, k TEXT NOT NULL, PRIMARY KEY (day, ip, k))'),
    env.HITS.prepare('CREATE TABLE IF NOT EXISTS lim (day TEXT NOT NULL, ip TEXT NOT NULL, kind TEXT NOT NULL, n INTEGER NOT NULL DEFAULT 0, PRIMARY KEY (day, ip, kind))'),
  ]);
  tablesReady = true;
}
// ---- 남용 방지
async function ipKey(req, day) {   // IP 그대로 저장하지 않음: 날짜와 섞어 해시 앞 16자리만
  const ip = req.headers.get('CF-Connecting-IP') || '';
  const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(day + '|' + ip + '|nextdoorprice'));
  return [...new Uint8Array(h)].slice(0, 8).map(b => b.toString(16).padStart(2, '0')).join('');
}
async function allow(env, req, kind, max) {   // 한 IP 가 하루 max 번까지
  if (!env.HITS) return true;
  await ensureTables(env);
  const day = kstDate(), ip = await ipKey(req, day);
  const r = await env.HITS.prepare('INSERT INTO lim (day, ip, kind, n) VALUES (?1, ?2, ?3, 1) ON CONFLICT(day, ip, kind) DO UPDATE SET n = n + 1 RETURNING n').bind(day, ip, kind).first();
  return !r || r.n <= max;
}
const META = new Map();   // 단지 페이지 정보 (메모리 보관)
async function pageMeta(env, p) {
  if (META.has(p)) return META.get(p);
  if (!env.SITE) return null;
  const obj = await env.SITE.get('pages/' + p);
  let m = null;
  if (obj) { const mm = (await obj.text()).match(/window\.PAGE_META = (\{.*?\});<\/script>/); if (mm) try { m = JSON.parse(mm[1]); } catch (e) {} }
  if (META.size > 5000) META.clear();
  META.set(p, m);
  return m;
}
async function cleanup(env) {   // 남용 방지 기록은 이틀 지나면 지움 (하루 한 번)
  if (!env.HITS || kstNow().getUTCMinutes() >= 5 || kstHour() !== 3) return;
  await ensureTables(env);
  const old = kstDate(-2);
  await env.HITS.batch([env.HITS.prepare('DELETE FROM seen WHERE day < ?1').bind(old), env.HITS.prepare('DELETE FROM lim WHERE day < ?1').bind(old)]);
}
const kstNow = () => new Date(Date.now() + 9 * 3600e3);
const kstHour = () => kstNow().getUTCHours();
const kstDate = (d = 0) => new Date(Date.now() + 9 * 3600e3 + d * 864e5).toISOString().slice(0, 10).replace(/-/g, '');

async function opsSend(env, msg) {   // 운영자 기기(ops:devs)에 알림 — 지워진 기기는 목록에서 뺌
  const devs = JSON.parse(await env.SUBS.get('ops:devs') || '[]'), keep = []; let n = 0;
  const keys = devs.some(d => d.sub) ? await vapid(env) : null;
  for (const d of devs) {
    const r = d.apns ? await sendApns(env, d, msg).catch(() => null) : d.fcm ? await sendFcm(env, d, msg).catch(() => null) : await sendPush(d.sub, msg, keys).catch(() => null);
    if (r && (r.status === 404 || r.status === 410)) continue;
    if (r && r.ok) n++;
    keep.push(d);
  }
  if (keep.length !== devs.length) await env.SUBS.put('ops:devs', JSON.stringify(keep));
  return n;
}
async function subKey(endpoint) {
  const h = await crypto.subtle.digest('SHA-256', new TextEncoder().encode(endpoint));
  return 's:' + b64u(new Uint8Array(h)).slice(0, 32);
}

// ───────── iOS 앱 알림 (Apple 푸시 APNs) ─────────
// secret: APNS_KEY_ID · APNS_PRIVATE_KEY(.p8 내용, 'Apple Push Notifications service' 키) + APPLE_TEAM_ID
// 기기 토큰은 KV 's:'+sha256('apns:'+토큰) 에 웹 알림 구독과 같은 모양으로 보관 (rec.apns). Xcode 로 설치한 개발용 앱은 sandbox 서버 (rec.sb)
const APNS_TOPIC = 'com.nextdoorprice.app';
const apnsOn = env => !!(env.APNS_KEY_ID && env.APNS_PRIVATE_KEY && env.APPLE_TEAM_ID);
let apnsTok = null;
async function apnsJWT(env) {   // 애플 규정: 20분~1시간마다 새로 (여기서는 40분)
  if (apnsTok && Date.now() - apnsTok.at < 40 * 60e3) return apnsTok.t;
  const pem = String(env.APNS_PRIVATE_KEY).replace(/-----[^-]+-----/g, '').replace(/\s+/g, '');
  const der = Uint8Array.from(atob(pem), c => c.charCodeAt(0));
  const key = await crypto.subtle.importKey('pkcs8', der, { name: 'ECDSA', namedCurve: 'P-256' }, false, ['sign']);
  const part = o => b64u(enc.encode(JSON.stringify(o)));
  const head = part({ alg: 'ES256', kid: String(env.APNS_KEY_ID).trim() }) + '.' + part({ iss: String(env.APPLE_TEAM_ID).trim(), iat: Math.floor(Date.now() / 1000) });   // 붙여넣을 때 섞인 공백·줄바꿈 제거
  const sig = await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, key, enc.encode(head));
  apnsTok = { t: head + '.' + b64u(new Uint8Array(sig)), at: Date.now() };
  return apnsTok.t;
}
async function sendApns(env, rec, msg, kvKey) {   // 결과: 200 성공 · 410 지울 기기 (앱 삭제·알림 끔·잘못된 토큰)
  if (!apnsOn(env)) return null;
  const jwt = await apnsJWT(env);
  const body = JSON.stringify({ aps: { alert: { title: msg.title, body: msg.body }, sound: 'default', 'thread-id': String(msg.tag || '').split('-')[0] || 'ndp' }, url: msg.url || '' });
  const go = sb => fetch(`https://api${sb ? '.sandbox' : ''}.push.apple.com/3/device/${rec.apns}`, { method: 'POST', body, headers: {
    authorization: 'bearer ' + jwt, 'apns-topic': APNS_TOPIC, 'apns-push-type': 'alert', 'apns-priority': '10',
    'apns-expiration': String(Math.floor(Date.now() / 1000) + 86400), ...(msg.tag ? { 'apns-collapse-id': String(msg.tag).slice(0, 64) } : {}) } });
  let r = await go(!!rec.sb);
  if (r.status === 400 || r.status === 403) {   // 개발용·배포용 서버가 바뀐 기기 → 반대쪽으로 한 번 더
    const why = (await r.json().catch(() => ({}))).reason || '';
    if (why !== 'BadDeviceToken' && why !== 'BadEnvironmentKeyInToken' && why !== 'InvalidProviderToken') return r;   // 키가 개발용·배포용 한쪽 전용이면 InvalidProviderToken 으로 옴
    const r2 = await go(!rec.sb);
    if (r2.ok) { rec.sb = !rec.sb; if (kvKey) await env.SUBS.put(kvKey, JSON.stringify(rec)); return r2; }
    return why === 'BadDeviceToken' && r2.status === 400 ? new Response(null, { status: 410 }) : r2;
  }
  return r;
}
async function subApns(env, b) {   // 앱이 알림 설정을 저장 (POST /sub {apns, favOn, fav, daily, region, rname, hello})
  const tok = String(b.apns).toLowerCase();
  if (!/^[0-9a-f]{64,200}$/.test(tok)) return { ok: false, error: 'bad token' };
  const kvKey = await subKey('apns:' + tok);
  const old = JSON.parse(await env.SUBS.get(kvKey) || 'null');
  const rec = {
    apns: tok, sb: old ? !!old.sb : false,
    fav: Array.isArray(b.fav) ? b.fav.filter(p => typeof p === 'string' && p.length < 120).slice(0, 200) : [],
    favOn: !!b.favOn, subOn: b.subOn === undefined ? !!b.favOn : !!b.subOn, daily: !!b.daily, rateOn: !!b.rateOn,
    region: typeof b.region === 'string' ? b.region.slice(0, 120) : '',
    rname: typeof b.rname === 'string' ? b.rname.slice(0, 40) : '',
    at: Date.now(), ...(old && old.hi ? { hi: 1 } : {}),
  };
  if (!rec.favOn && !rec.subOn && !rec.daily && !rec.rateOn) { await env.SUBS.delete(kvKey); return { ok: true, removed: true }; }
  await env.SUBS.put(kvKey, JSON.stringify(rec));
  if ((b.hello || !rec.hi) && apnsOn(env)) {   // 처음 켰을 때 확인 알림 1회 (실제로 보내진 뒤에야 hi 로 기억)
    const r = await sendApns(env, rec, { title: '🔔 옆집얼마 알림이 켜졌어요', body: [rec.favOn ? '관심단지 실거래' : '', rec.subOn ? '관심 청약' : '', rec.daily ? '주요거래' : '', rec.rateOn ? '금통위 결과' : ''].filter(Boolean).join(' · ') + ' 소식을 알려드릴게요', url: '', tag: 'hello' }, kvKey).catch(() => null);
    if (r && r.ok) { rec.hi = 1; await env.SUBS.put(kvKey, JSON.stringify(rec)); }
    return { ok: true, push: r ? r.status : 0 };
  }
  return { ok: true };
}

// ───────── 안드로이드 앱 푸시 (Firebase Cloud Messaging HTTP v1) ─────────
// secret: FCM_SERVICE_ACCOUNT (Firebase 프로젝트 설정 → 서비스 계정 → 새 비공개 키 JSON 전체)
// 기기 토큰은 KV 's:'+sha256('fcm:'+토큰) 에 (rec.fcm)
const FCM_RE = /^[A-Za-z0-9_:\-]{100,400}$/;
const fcmOn = env => !!env.FCM_SERVICE_ACCOUNT;
let fcmTok = null;
async function fcmAccess(env) {   // 서비스 계정으로 구글 접근 토큰 (1시간짜리 → 50분마다 새로)
  if (fcmTok && Date.now() - fcmTok.at < 50 * 60e3) return fcmTok;
  const sa = JSON.parse(env.FCM_SERVICE_ACCOUNT);
  const pem = String(sa.private_key).replace(/-----[^-]+-----/g, '').replace(/\s+/g, '');
  const der = Uint8Array.from(atob(pem), c => c.charCodeAt(0));
  const key = await crypto.subtle.importKey('pkcs8', der, { name: 'RSASSA-PKCS1-v1_5', hash: 'SHA-256' }, false, ['sign']);
  const part = o => b64u(enc.encode(JSON.stringify(o)));
  const now = Math.floor(Date.now() / 1000);
  const head = part({ alg: 'RS256', typ: 'JWT' }) + '.' + part({ iss: sa.client_email, scope: 'https://www.googleapis.com/auth/firebase.messaging', aud: 'https://oauth2.googleapis.com/token', iat: now, exp: now + 3600 });
  const sig = await crypto.subtle.sign('RSASSA-PKCS1-v1_5', key, enc.encode(head));
  const r = await fetch('https://oauth2.googleapis.com/token', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
    body: new URLSearchParams({ grant_type: 'urn:ietf:params:oauth:grant-type:jwt-bearer', assertion: head + '.' + b64u(new Uint8Array(sig)) }) });
  const j = await r.json();
  if (!j.access_token) throw new Error('fcm token');
  fcmTok = { t: j.access_token, project: sa.project_id, at: Date.now() };
  return fcmTok;
}
async function sendFcm(env, rec, msg) {   // 결과: 200 성공 · 410 지울 기기 (앱 삭제·잘못된 토큰)
  if (!fcmOn(env)) return null;
  const a = await fcmAccess(env);
  const tag = String(msg.tag || '').slice(0, 64);
  const body = JSON.stringify({ message: { token: rec.fcm, notification: { title: msg.title, body: msg.body }, data: { url: msg.url || '' },
    android: { priority: 'high', ttl: '86400s', ...(tag ? { collapse_key: tag } : {}), notification: { channel_id: 'ndp', ...(tag ? { tag } : {}), color: '#171C3B', sound: 'default' } } } });
  const r = await fetch(`https://fcm.googleapis.com/v1/projects/${a.project}/messages:send`, { method: 'POST', body, headers: { authorization: 'Bearer ' + a.t, 'Content-Type': 'application/json' } });
  if (r.status === 404) return new Response(null, { status: 410 });   // UNREGISTERED
  if (r.status === 400) {
    const why = JSON.stringify(await r.json().catch(() => ({})));
    if (/registration token/i.test(why)) return new Response(null, { status: 410 });   // 잘못된 기기 토큰만 (다른 400 은 그대로)
  }
  return r;
}
async function subFcm(env, b) {   // 안드로이드 앱이 알림 설정을 저장 (POST /sub {fcm, favOn, fav, daily, region, rname, hello})
  const tok = String(b.fcm);
  if (!FCM_RE.test(tok)) return { ok: false, error: 'bad token' };
  const kvKey = await subKey('fcm:' + tok);
  const old = JSON.parse(await env.SUBS.get(kvKey) || 'null');
  const rec = {
    fcm: tok,
    fav: Array.isArray(b.fav) ? b.fav.filter(p => typeof p === 'string' && p.length < 120).slice(0, 200) : [],
    favOn: !!b.favOn, subOn: b.subOn === undefined ? !!b.favOn : !!b.subOn, daily: !!b.daily, rateOn: !!b.rateOn,
    region: typeof b.region === 'string' ? b.region.slice(0, 120) : '',
    rname: typeof b.rname === 'string' ? b.rname.slice(0, 40) : '',
    at: Date.now(), ...(old && old.hi ? { hi: 1 } : {}),
  };
  if (!rec.favOn && !rec.subOn && !rec.daily && !rec.rateOn) { await env.SUBS.delete(kvKey); return { ok: true, removed: true }; }
  await env.SUBS.put(kvKey, JSON.stringify(rec));
  if ((b.hello || !rec.hi) && fcmOn(env)) {   // 처음 켰을 때 확인 알림 1회
    const r = await sendFcm(env, rec, { title: '🔔 옆집얼마 알림이 켜졌어요', body: [rec.favOn ? '관심단지 실거래' : '', rec.subOn ? '관심 청약' : '', rec.daily ? '주요거래' : '', rec.rateOn ? '금통위 결과' : ''].filter(Boolean).join(' · ') + ' 소식을 알려드릴게요', url: '', tag: 'hello' }).catch(() => null);
    if (r && r.ok) { rec.hi = 1; await env.SUBS.put(kvKey, JSON.stringify(rec)); }
    return { ok: true, push: r ? r.status : 0 };
  }
  return { ok: true };
}

// ───────── Web Push (RFC 8291 aes128gcm + RFC 8292 VAPID) ─────────
const enc = new TextEncoder();
function b64u(buf) {
  let s = '';
  for (const b of new Uint8Array(buf)) s += String.fromCharCode(b);
  return btoa(s).replace(/\+/g, '-').replace(/\//g, '_').replace(/=+$/, '');
}
function unb64u(s) {
  s = s.replace(/-/g, '+').replace(/_/g, '/');
  const bin = atob(s + '='.repeat((4 - s.length % 4) % 4));
  return Uint8Array.from(bin, c => c.charCodeAt(0));
}
const cat = (...a) => { const o = new Uint8Array(a.reduce((n, x) => n + x.length, 0)); let i = 0; for (const x of a) { o.set(x, i); i += x.length; } return o; };

async function vapid(env) {
  let v = JSON.parse(await env.SUBS.get('_vapid') || 'null');
  if (!v) {
    const kp = await crypto.subtle.generateKey({ name: 'ECDSA', namedCurve: 'P-256' }, true, ['sign', 'verify']);
    v = { jwk: await crypto.subtle.exportKey('jwk', kp.privateKey), pub: b64u(await crypto.subtle.exportKey('raw', kp.publicKey)) };
    await env.SUBS.put('_vapid', JSON.stringify(v));
  }
  if (!v.key) v.key = await crypto.subtle.importKey('jwk', v.jwk, { name: 'ECDSA', namedCurve: 'P-256' }, false, ['sign']);
  return v;
}
async function vapidJWT(aud, v) {
  const head = b64u(enc.encode(JSON.stringify({ typ: 'JWT', alg: 'ES256' })));
  const body = b64u(enc.encode(JSON.stringify({ aud, exp: Math.floor(Date.now() / 1000) + 12 * 3600, sub: SITE })));
  const sig = await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, v.key, enc.encode(`${head}.${body}`));
  return `${head}.${body}.${b64u(sig)}`;
}
async function hkdf(salt, ikm, info, len) {
  const k = await crypto.subtle.importKey('raw', ikm, 'HKDF', false, ['deriveBits']);
  return new Uint8Array(await crypto.subtle.deriveBits({ name: 'HKDF', hash: 'SHA-256', salt, info }, k, len * 8));
}
export async function encryptPayload(sub, payload) {
  const uaPub = unb64u(sub.keys.p256dh), auth = unb64u(sub.keys.auth);
  const as = await crypto.subtle.generateKey({ name: 'ECDH', namedCurve: 'P-256' }, true, ['deriveBits']);
  const asPub = new Uint8Array(await crypto.subtle.exportKey('raw', as.publicKey));
  const uaKey = await crypto.subtle.importKey('raw', uaPub, { name: 'ECDH', namedCurve: 'P-256' }, false, []);
  const shared = new Uint8Array(await crypto.subtle.deriveBits({ name: 'ECDH', public: uaKey }, as.privateKey, 256));
  const ikm = await hkdf(auth, shared, cat(enc.encode('WebPush: info\0'), uaPub, asPub), 32);
  const salt = crypto.getRandomValues(new Uint8Array(16));
  const cek = await hkdf(salt, ikm, enc.encode('Content-Encoding: aes128gcm\0'), 16);
  const nonce = await hkdf(salt, ikm, enc.encode('Content-Encoding: nonce\0'), 12);
  const key = await crypto.subtle.importKey('raw', cek, 'AES-GCM', false, ['encrypt']);
  const ct = new Uint8Array(await crypto.subtle.encrypt({ name: 'AES-GCM', iv: nonce }, key, cat(enc.encode(payload), new Uint8Array([2]))));
  const rs = new Uint8Array([0, 0, 16, 0]);   // 4096
  return cat(salt, rs, new Uint8Array([asPub.length]), asPub, ct);
}
export async function sendPush(sub, msg, v) {
  const aud = new URL(sub.endpoint).origin;
  const body = await encryptPayload(sub, JSON.stringify(msg));
  return fetch(sub.endpoint, {
    method: 'POST',
    headers: {
      TTL: '86400',
      Urgency: 'normal',
      'Content-Encoding': 'aes128gcm',
      'Content-Type': 'application/octet-stream',
      Authorization: `vapid t=${await vapidJWT(aud, v)}, k=${v.pub}`,
    },
    body,
  });
}

// ───────── 카카오·Apple 로그인 · 관심단지 저장 ─────────
// 세션: 무작위 토큰(사이트 localStorage) → KV 'ss:'+sha256(토큰) = 사용자키 (180일)
// 사용자: KV 'u:'+sha256('kakao:'+회원번호 | 'apple:'+애플 사용자 번호) = { fav: [[단지명, 위치, 주소]...], bud: {AI단지추천 조건}, cmp: [[단지명, 위치, 주소]...], rg: {관심지역 k·d}, at }
const SESSION_TTL = 180 * 86400;
// 가입자 수 (사이트 현황용): D1 members = { k 사용자키(이미 해시), p 'kakao'|'apple', at 처음 로그인 ms } — 계정 삭제하면 지움
async function memberTable(env) {
  await env.HITS.prepare('CREATE TABLE IF NOT EXISTS members (k TEXT PRIMARY KEY, p TEXT NOT NULL, at INTEGER NOT NULL)').run();
}
async function memberAdd(env, uid, p, at = Date.now()) {
  if (!env.HITS) return;
  try { await memberTable(env); await env.HITS.prepare('INSERT OR IGNORE INTO members (k, p, at) VALUES (?1, ?2, ?3)').bind(uid, p, at).run(); } catch (e) {}
}
// 이 기능 전에 로그인한 사람을 한 번만 채움: 살아 있는 세션(ss:)의 사용자키 — 로그인 시각 = 만료 - 180일, Apple 은 ar: 키가 있는 사람
async function memberBackfill(env) {
  if (!env.HITS || await env.SUBS.get('_mb_done')) return;
  await memberTable(env);
  const first = {};
  let cursor;
  do {
    const l = await env.SUBS.list({ prefix: 'ss:', cursor });
    for (const k of l.keys) {
      const uid = await env.SUBS.get(k.name);
      if (!uid || !uid.startsWith('u:')) continue;
      const at = k.expiration ? k.expiration * 1000 - SESSION_TTL * 1000 : Date.now();
      if (!first[uid] || at < first[uid]) first[uid] = at;
    }
    cursor = l.list_complete ? null : l.cursor;
  } while (cursor);
  for (const [uid, at] of Object.entries(first)) await memberAdd(env, uid, (await env.SUBS.get('ar:' + uid)) ? 'apple' : 'kakao', at);
  await env.SUBS.put('_mb_done', String(Date.now()));
}
const FAV_MAX = 200;
async function sha(s) { return b64u(new Uint8Array(await crypto.subtle.digest('SHA-256', enc.encode(s)))).slice(0, 32); }
function rand() { return b64u(crypto.getRandomValues(new Uint8Array(32))); }
const safeBack = r => (typeof r === 'string' && /^\/[A-Za-z0-9_\-./]*$/.test(r) && !r.startsWith('//') ? r : '/fav.html');
async function who(req, env) {
  const m = /^Bearer ([A-Za-z0-9_-]{20,80})$/.exec(req.headers.get('Authorization') || '');
  if (!m) return null;
  return await env.SUBS.get('ss:' + await sha(m[1]));
}
function cleanFav(a) {
  if (!Array.isArray(a)) return null;
  const out = [], seen = new Set();
  for (const x of a) {
    if (!Array.isArray(x) || x.length < 3) continue;
    const [n, loc, p] = x.map(v => String(v == null ? '' : v));
    if (!(/^[a-z0-9-]+\/(apt|pre)\/[A-Za-z0-9_-]+\.html$/.test(p) || /^sub\.html\?s=[a-z-]+#\d{6,14}$/.test(p)) || seen.has(p)) continue;   // 단지·분양권 · 관심 청약
    seen.add(p); out.push([n.slice(0, 60), loc.slice(0, 60), p]);
    if (out.length >= FAV_MAX) break;
  }
  return out;
}
const cleanBud = v => {   // AI단지추천 입력 조건 (숫자·선택값 몇 개) — 4KB 넘으면 거절
  if (!v || typeof v !== 'object' || Array.isArray(v)) return null;
  const t = JSON.stringify(v);
  return t.length <= 4000 ? JSON.parse(t) : null;
};
const cleanRg = v => {   // 관심지역: { k: 시도 코드, d: 시도 폴더 } — 해제는 빈 값
  if (!v || typeof v !== 'object') return null;
  const k = String(v.k == null ? '' : v.k), d = String(v.d == null ? '' : v.d);
  if (!k && !d) return { k: '', d: '' };
  return /^[0-9A-Za-z_-]{1,12}$/.test(k) && /^[a-z-]{2,24}$/.test(d) ? { k, d } : null;
};
const cleanMf = v => {   // 지도 필터: { t 거래유형, b 분양권만, yc [평형 구간 번호들], p [가격 눈금], a 입주연차, h 세대수 } — 작은 정수만
  if (!v || typeof v !== 'object') return null;
  const n = (x, lo, hi) => Number.isInteger(x) && x >= lo && x <= hi, r = (a, lo, hi) => Array.isArray(a) && a.length === 2 && n(a[0], lo, hi) && n(a[1], lo, hi);
  const yc = Array.isArray(v.yc) && v.yc.length <= 10 && v.yc.every(i => n(i, 0, 9)) ? [...new Set(v.yc)] : null;
  return n(v.t, 0, 2) && yc && r(v.p, 0, 50) && n(v.a, 0, 10) && n(v.h, 0, 10) ? { t: v.t, b: v.b ? 1 : 0, yc, p: v.p, a: v.a, h: v.h } : null;
};
const DATA = { bud: cleanBud, cmp: a => { const f = cleanFav(a); return f && f.slice(0, 3); }, rg: cleanRg, mf: cleanMf, un: v => v === 'p' || v === 'm' ? v : null };   // un: 단지 평형 버튼 단위 m²·평 (12.28)   // 단지비교: 최대 3곳 · 관심지역 · 지도 필터
async function auth(req, env, url, json) {
  const self = url.origin;
  const redirect = self + '/auth/kakao/cb';
  if (url.pathname === '/auth/ok') return json({ kakao: !!env.KAKAO_REST_KEY, apple: appleOn(env) });   // 사이트가 로그인 버튼을 보일지
  if (url.pathname.startsWith('/auth/apple')) return await appleAuth(req, env, url, json);
  if (url.pathname === '/auth/kakao') {   // 로그인 시작 → 카카오 동의 화면
    if (!env.KAKAO_REST_KEY) return new Response('카카오 로그인 준비 중이에요', { status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
    const st = rand();
    await env.SUBS.put('st:' + st, safeBack(url.searchParams.get('r')), { expirationTtl: 600 });
    const q = new URLSearchParams({ client_id: env.KAKAO_REST_KEY, redirect_uri: redirect, response_type: 'code', state: st });
    return Response.redirect('https://kauth.kakao.com/oauth/authorize?' + q, 302);
  }
  if (url.pathname === '/auth/kakao/cb') {   // 카카오 → 코드 → 회원번호 → 세션 토큰을 사이트로 (#ndp_login=)
    const st = url.searchParams.get('state') || '', code = url.searchParams.get('code') || '';
    const back = st && await env.SUBS.get('st:' + st);
    if (st) await env.SUBS.delete('st:' + st);
    const fail = m => Response.redirect(SITE + (back || '/fav.html') + '#ndp_login_err=' + encodeURIComponent(m) + '&p=kakao', 302);
    if (!back) return fail('expired');
    if (!code) return fail(url.searchParams.get('error') || 'cancel');
    const body = new URLSearchParams({ grant_type: 'authorization_code', client_id: env.KAKAO_REST_KEY, redirect_uri: redirect, code });
    if (env.KAKAO_CLIENT_SECRET) body.set('client_secret', env.KAKAO_CLIENT_SECRET);
    const t = await fetch('https://kauth.kakao.com/oauth/token', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded;charset=utf-8' }, body }).then(r => r.json()).catch(() => ({}));
    if (!t.access_token) return fail('token');
    const me = await fetch('https://kapi.kakao.com/v2/user/me', { headers: { Authorization: 'Bearer ' + t.access_token } }).then(r => r.json()).catch(() => ({}));
    if (!me.id) return fail('user');
    const uid = 'u:' + await sha('kakao:' + me.id);   // 회원번호 원문은 저장하지 않음
    await memberAdd(env, uid, 'kakao');
    const tok = rand();
    await env.SUBS.put('ss:' + await sha(tok), uid, { expirationTtl: SESSION_TTL });
    return Response.redirect(SITE + back + '#ndp_login=' + tok, 302);
  }
  const uid = await who(req, env);
  if (!uid) return json({ ok: false, error: 'login' }, 401);
  if (url.pathname === '/me/fav' && req.method === 'GET') {
    const v = JSON.parse(await env.SUBS.get(uid) || 'null');
    return json({ ok: true, fav: v ? v.fav : null });
  }
  if (url.pathname === '/me/fav' && req.method === 'PUT') {
    const fav = cleanFav((await req.json().catch(() => ({}))).fav);
    if (!fav) return json({ ok: false, error: 'bad' }, 400);
    const cur = JSON.parse(await env.SUBS.get(uid) || 'null') || {};
    await env.SUBS.put(uid, JSON.stringify(Object.assign(cur, { fav, at: Date.now() })));
    return json({ ok: true, n: fav.length });
  }
  if (url.pathname === '/me/data') {   // 저장한 조건: ?k=bud (AI단지추천) | cmp (단지비교) | rg (관심지역) | mf (지도 필터) | un (평형 단위)
    const k = url.searchParams.get('k') || '';
    if (!DATA[k]) return json({ ok: false, error: 'bad' }, 400);
    const cur = JSON.parse(await env.SUBS.get(uid) || 'null') || {};
    if (req.method === 'GET') return json({ ok: true, v: cur[k] == null ? null : cur[k] });
    if (req.method === 'PUT') {
      const v = DATA[k]((await req.json().catch(() => ({}))).v);
      if (!v) return json({ ok: false, error: 'bad' }, 400);
      cur[k] = v; cur.at = Date.now();
      await env.SUBS.put(uid, JSON.stringify(cur));
      return json({ ok: true });
    }
  }
  if (url.pathname === '/me/logout' && req.method === 'POST') {
    const m = /^Bearer (.+)$/.exec(req.headers.get('Authorization') || '');
    await env.SUBS.delete('ss:' + await sha(m[1]));
    return json({ ok: true });
  }
  if (url.pathname === '/me/delete' && req.method === 'POST') {   // 저장된 관심단지·조건 지우고 로그아웃 (다른 기기 세션은 만료까지 남지만 데이터는 없음)
    const m = /^Bearer (.+)$/.exec(req.headers.get('Authorization') || '');
    await env.SUBS.delete(uid);
    await env.SUBS.delete('ss:' + await sha(m[1]));
    if (env.HITS) await env.HITS.prepare('DELETE FROM members WHERE k = ?1').bind(uid).run().catch(() => {});   // 가입자 수에서 빠짐
    const art = await env.SUBS.get('ar:' + uid);   // Apple 로그인 사용자: 애플에 연결 해제(토큰 폐기) 요청 — 앱스토어 계정 삭제 규정
    if (art) {
      const cid = (await env.SUBS.get('arc:' + uid)) || env.APPLE_SERVICES_ID;   // 앱 기본 창으로 로그인했으면 앱 번들 ID 로 폐기
      await env.SUBS.delete('ar:' + uid); await env.SUBS.delete('arc:' + uid);
      if (appleOn(env)) await fetch('https://appleid.apple.com/auth/revoke', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' },
        body: new URLSearchParams({ client_id: cid, client_secret: await appleSecret(env, cid), token: art, token_type_hint: 'refresh_token' }) }).catch(() => {});
    }
    return json({ ok: true });
  }
  return json({ ok: false }, 404);
}

// ───────── Apple로 로그인 (웹 방식 — 사이트·앱 둘 다) ─────────
// secret: APPLE_SERVICES_ID(Services ID) · APPLE_TEAM_ID · APPLE_KEY_ID · APPLE_PRIVATE_KEY(.p8 내용) — 4개 다 있어야 버튼이 보임
// 애플 개발자 사이트 Services ID 의 Return URL = 이 Worker 의 /auth/apple/cb
// 이름·이메일은 요청하지 않음(scope 없음). 애플 사용자 번호(sub)는 카카오처럼 해시로만 저장. 연결 해제용 refresh token 만 KV 'ar:'+사용자키 에 보관
const appleOn = env => !!(env.APPLE_SERVICES_ID && env.APPLE_TEAM_ID && env.APPLE_KEY_ID && env.APPLE_PRIVATE_KEY);
async function appleSecret(env, cid = env.APPLE_SERVICES_ID) {   // client_secret = ES256 JWT (.p8 키로 서명, 10분) — 웹은 Services ID, 앱은 번들 ID
  const pem = String(env.APPLE_PRIVATE_KEY).replace(/-----[^-]+-----/g, '').replace(/\s+/g, '');
  const der = Uint8Array.from(atob(pem), c => c.charCodeAt(0));
  const key = await crypto.subtle.importKey('pkcs8', der, { name: 'ECDSA', namedCurve: 'P-256' }, false, ['sign']);
  const now = Math.floor(Date.now() / 1000);
  const part = o => b64u(enc.encode(JSON.stringify(o)));
  const head = part({ alg: 'ES256', kid: env.APPLE_KEY_ID }) + '.' + part({ iss: env.APPLE_TEAM_ID, iat: now, exp: now + 600, aud: 'https://appleid.apple.com', sub: cid });
  const sig = await crypto.subtle.sign({ name: 'ECDSA', hash: 'SHA-256' }, key, enc.encode(head));
  return head + '.' + b64u(new Uint8Array(sig));
}
const APPLE_APP = 'com.nextdoorprice.app';   // iOS 앱 번들 ID (같은 팀이라 애플 사용자 번호가 웹 로그인과 같음)
async function appleToken(env, cid, body) {   // code → 애플 토큰 → 사용자 번호(sub). id_token 은 애플 토큰 서버(HTTPS)에서 바로 받은 값 — 발급자·대상만 확인
  body.set('client_id', cid); body.set('client_secret', await appleSecret(env, cid)); body.set('grant_type', 'authorization_code');
  const t = await fetch('https://appleid.apple.com/auth/token', { method: 'POST', headers: { 'Content-Type': 'application/x-www-form-urlencoded' }, body }).then(r => r.json()).catch(() => ({}));
  let sub = '';
  try {
    const pl = JSON.parse(new TextDecoder().decode(unb64u(String(t.id_token).split('.')[1])));
    if (pl.iss === 'https://appleid.apple.com' && pl.aud === cid) sub = String(pl.sub || '');
  } catch (e) {}
  if (!sub) return { why: String(t.error || (t.id_token ? 'aud' : 'net')).replace(/[^\w]/g, '').slice(0, 30) };   // 실패 이유(애플 오류 이름만 · 비밀 없음) — 화면 안내용
  const uid = 'u:' + await sha('apple:' + sub);   // 사용자 번호 원문은 저장하지 않음
  if (t.refresh_token) {
    await env.SUBS.put('ar:' + uid, t.refresh_token);
    if (cid === env.APPLE_SERVICES_ID) await env.SUBS.delete('arc:' + uid); else await env.SUBS.put('arc:' + uid, cid);
  }
  await memberAdd(env, uid, 'apple');
  const tok = rand();
  await env.SUBS.put('ss:' + await sha(tok), uid, { expirationTtl: SESSION_TTL });
  return { tok };
}
async function appleAuth(req, env, url, json) {
  const redirect = url.origin + '/auth/apple/cb';
  if (url.pathname === '/auth/apple/app' && req.method === 'POST') {   // iOS 앱 기본 창(Face ID)에서 받은 code → 세션 토큰
    if (!appleOn(env)) return json({ ok: false }, 503);
    const b = await req.json().catch(() => ({}));
    const code = typeof b.code === 'string' && /^[\w.-]{10,400}$/.test(b.code) ? b.code : '';
    const r = code ? await appleToken(env, APPLE_APP, new URLSearchParams({ code })) : { why: 'code' };
    return r.tok ? json({ ok: true, tok: r.tok }) : json({ ok: false, why: r.why }, 400);
  }
  if (url.pathname === '/auth/apple') {   // 로그인 시작 → 애플 로그인 화면
    if (!appleOn(env)) return new Response('Apple 로그인 준비 중이에요', { status: 503, headers: { 'Content-Type': 'text/plain; charset=utf-8' } });
    const st = rand();
    await env.SUBS.put('st:' + st, safeBack(url.searchParams.get('r')), { expirationTtl: 600 });
    const q = new URLSearchParams({ client_id: env.APPLE_SERVICES_ID, redirect_uri: redirect, response_type: 'code', response_mode: 'form_post', state: st });
    return Response.redirect('https://appleid.apple.com/auth/authorize?' + q, 302);
  }
  if (url.pathname === '/auth/apple/cb') {   // 애플 → (POST) 코드 → 토큰 교환 → 사용자 번호 → 세션 토큰을 사이트로 (#ndp_login=)
    const f = req.method === 'POST' ? await req.formData().catch(() => null) : url.searchParams;
    const g = k => (f && f.get(k)) || '';
    const st = g('state'), code = g('code');
    const back = st && await env.SUBS.get('st:' + st);
    if (st) await env.SUBS.delete('st:' + st);
    const fail = m => Response.redirect(SITE + (back || '/fav.html') + '#ndp_login_err=' + encodeURIComponent(m) + '&p=apple', 303);
    if (!back) return fail('expired');
    if (!code || !appleOn(env)) return fail(g('error') || 'cancel');
    const tok = (await appleToken(env, env.APPLE_SERVICES_ID, new URLSearchParams({ code, redirect_uri: redirect }))).tok;
    if (!tok) return fail('token');
    return Response.redirect(SITE + back + '#ndp_login=' + tok + '&p=apple', 303);
  }
  return new Response('not found', { status: 404 });
}

// ---------- 네이버 카페 글쓰기 (운영자 전용) ----------
// POST /naver/start   → 네이버 로그인 주소 (state 는 KV 10분)        GET /naver/callback → 토큰 저장 후 '연결됐어요' 창
// GET  /naver/status  → 연결 여부·별명                              POST /naver/off     → 연결 끊기 (토큰 삭제)
// POST /naver/post    → 카페 글쓰기 (multipart: club, menu, subject, content, image… · 본문의 <img src='#0'> 자리에 첨부 사진 순서대로)
// 운영자 확인: 현황 서버와 같은 D1 의 비밀번호 로그인 세션(auth_sess) — 요청 머리글 x-tok
const NV_ORIGINS = ['https://nextdoorprice.com', 'https://www.nextdoorprice.com'];
const NV_CB = 'https://nextdoorprice-push.newreds22.workers.dev/naver/callback';
const nvHex = async t => [...new Uint8Array(await crypto.subtle.digest('SHA-256', new TextEncoder().encode(t)))].map(b => b.toString(16).padStart(2, '0')).join('');
async function nvSess(env, tok) {
  if (!env.HITS || !/^[\w-]{30,80}$/.test(tok || '')) return false;
  try { const r = await env.HITS.prepare('SELECT exp FROM auth_sess WHERE h = ?1').bind(await nvHex('s|' + tok)).first(); return !!(r && r.exp > Date.now()); } catch (e) { return false; }
}
async function nvDb(env) {
  await env.HITS.batch([
    env.HITS.prepare('CREATE TABLE IF NOT EXISTS naver_tok (id INTEGER PRIMARY KEY, v TEXT NOT NULL)'),
    env.HITS.prepare('CREATE TABLE IF NOT EXISTS naver_post (t INTEGER NOT NULL, club TEXT, menu TEXT, subject TEXT, url TEXT, err TEXT)'),
  ]);
  if (!nvDb.pk) { await env.HITS.prepare('ALTER TABLE naver_post ADD COLUMN pk TEXT').run().catch(() => {}); nvDb.pk = 1; }   // 글마다 유입 꼬리표 (12.24) — 이미 있으면 그냥 넘어감
  if (!nvDb.f) { await env.HITS.prepare('ALTER TABLE naver_post ADD COLUMN f TEXT').run().catch(() => {}); nvDb.f = 1; }   // 어느 카페 줄(링크 꼬리표)로 올린 글인지 — 한 게시판에 지역 여러 줄(대전·세종) (12.28)
}
async function nvGet(env) { const r = await env.HITS.prepare('SELECT v FROM naver_tok WHERE id = 1').first(); return r ? JSON.parse(r.v) : null; }
const nvPut = (env, v) => env.HITS.prepare('INSERT INTO naver_tok (id, v) VALUES (1, ?1) ON CONFLICT(id) DO UPDATE SET v = ?1').bind(JSON.stringify(v)).run();
async function nvAccess(env) {   // 접근 토큰 (만료 5분 전이면 새로 받음)
  const t = await nvGet(env);
  if (!t) return null;
  if (t.exp - Date.now() > 300e3) return t.at;
  const q = new URLSearchParams({ grant_type: 'refresh_token', client_id: env.NAVER_CAFE_CLIENT_ID, client_secret: env.NAVER_CAFE_CLIENT_SECRET, refresh_token: t.rt });
  const j = await (await fetch('https://nid.naver.com/oauth2.0/token?' + q)).json().catch(() => ({}));
  if (!j.access_token) return null;
  await nvPut(env, { ...t, at: j.access_token, exp: Date.now() + (+j.expires_in || 3600) * 1000 });
  return j.access_token;
}
const nvPage = (msg, ok) => new Response(`<!doctype html><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>네이버 연결</title>
<body style="font-family:-apple-system,sans-serif;display:grid;place-items:center;min-height:90vh;margin:0;text-align:center;color:#191f28">
<div><div style="font-size:44px">${ok ? '✅' : '⚠️'}</div><p style="font-size:17px;font-weight:700">${msg}</p><p style="color:#8b95a1;font-size:14px">이 창을 닫고 카페 공유 화면으로 돌아가세요.</p></div>
<script>try{opener&&opener.postMessage({naver:${ok ? 1 : 0}},'https://nextdoorprice.com');setTimeout(()=>close(),1200)}catch(e){}</script></body>`, { headers: { 'content-type': 'text/html; charset=utf-8', 'cache-control': 'no-store' } });
async function naver(req, env, url) {
  const o = req.headers.get('Origin') || '';
  const cors = NV_ORIGINS.includes(o) ? { 'Access-Control-Allow-Origin': o, 'Access-Control-Allow-Headers': 'content-type, x-tok', 'Access-Control-Allow-Methods': 'GET, POST, OPTIONS', Vary: 'Origin' } : {};
  const out = (j, st = 200) => new Response(JSON.stringify(j), { status: st, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', ...cors } });
  if (req.method === 'OPTIONS') return new Response(null, { status: 204, headers: cors });
  const keyOk = !!(env.NAVER_CAFE_CLIENT_ID && env.NAVER_CAFE_CLIENT_SECRET);
  await nvDb(env);
  const mi = url.pathname.match(/^\/naver\/img\/([0-9a-f]{64})\.(png|jpg)$/);
  if (mi && req.method === 'GET') {   // 카페 글 본문 사진 (네이버 카페가 이 주소로 불러감 · 누구나 볼 수 있는 카드 이미지)
    const { value, metadata } = await env.SUBS.getWithMetadata('nvimg:' + mi[1], { type: 'arrayBuffer' });
    if (!value) return new Response('없음', { status: 404 });
    return new Response(value, { headers: { 'content-type': (metadata && metadata.t) || 'image/png', 'cache-control': 'public, max-age=31536000, immutable', 'access-control-allow-origin': '*' } });
  }
  if (url.pathname === '/naver/callback') {
    if (!keyOk) return nvPage('네이버 키가 아직 서버에 없어요', false);
    const code = url.searchParams.get('code') || '', st = url.searchParams.get('state') || '';
    if (!code || !/^[\w-]{20,80}$/.test(st) || !(await env.SUBS.get('nvst:' + st))) return nvPage(url.searchParams.get('error') ? '연결을 취소했어요' : '연결 시간이 지났어요. 다시 눌러 주세요', false);
    await env.SUBS.delete('nvst:' + st);
    const q = new URLSearchParams({ grant_type: 'authorization_code', client_id: env.NAVER_CAFE_CLIENT_ID, client_secret: env.NAVER_CAFE_CLIENT_SECRET, code, state: st });
    const j = await (await fetch('https://nid.naver.com/oauth2.0/token?' + q)).json().catch(() => ({}));
    if (!j.access_token || !j.refresh_token) return nvPage('네이버 연결에 실패했어요', false);
    let nick = '';
    try { const me = await (await fetch('https://openapi.naver.com/v1/nid/me', { headers: { Authorization: 'Bearer ' + j.access_token } })).json(); nick = String((me.response || {}).nickname || '').slice(0, 30); } catch (e) {}
    await nvPut(env, { at: j.access_token, rt: j.refresh_token, exp: Date.now() + (+j.expires_in || 3600) * 1000, nick, t: Date.now() });
    return nvPage(`네이버 연결됐어요${nick ? ` (${nick})` : ''}`, true);
  }
  if (!(await nvSess(env, req.headers.get('x-tok')))) return out({ error: 'key' }, 401);
  if (url.pathname === '/naver/run' && req.method === 'POST') {   // 최고가·인기 '모든 카페에 올리기' (1.2) → 예약 Worker(서비스 연결 CRON · GitHub 실행 키를 가진 쪽)가 AutoPost.yml 실행
    if (!env.CRON) return out({ error: '서버 연결 준비 전 (알림 서버 다시 배포 필요)' }, 503);
    const b = await req.json().catch(() => ({})), job = typeof b.job === 'string' && /^(hi:[sj]:(84|59|74|0)|pop:(lm|ty))$/.test(b.job) ? b.job : '';
    if (!job) return out({ error: 'bad' }, 400);
    const last = +(await env.SUBS.get('ops:run') || 0);
    if (Date.now() - last < 60e3) return out({ error: 'busy' }, 429);   // 두 번 눌림 방지 (1분)
    await env.SUBS.put('ops:run', String(Date.now()));
    const r = await env.CRON.fetch('https://cron/run', { method: 'POST', headers: { 'content-type': 'application/json', 'x-tok': req.headers.get('x-tok') || '' }, body: JSON.stringify({ job }) });
    const j = await r.json().catch(() => ({}));
    return out(r.ok && j.ok ? { ok: true } : { error: j.error || '실행 요청 실패' }, r.ok ? 200 : 502);
  }
  if (url.pathname === '/naver/ops/dev' && req.method === 'POST') {   // 자동 업로드 결과 알림 받을 기기 (운영자 휴대폰 · 최대 3대) (12.28)
    const b = await req.json().catch(() => ({})), devs = JSON.parse(await env.SUBS.get('ops:devs') || '[]');
    let rec = null, id = '';
    if (typeof b.apns === 'string' && /^[0-9a-f]{64,200}$/.test(b.apns)) { id = 'apns:' + b.apns; const old = JSON.parse(await env.SUBS.get(await subKey(id)) || 'null'); rec = { apns: b.apns, sb: !!(old && old.sb) }; }
    else if (typeof b.fcm === 'string' && FCM_RE.test(b.fcm)) { id = 'fcm:' + b.fcm; rec = { fcm: b.fcm }; }
    else if (b.sub && typeof b.sub.endpoint === 'string' && /^https:\/\//.test(b.sub.endpoint) && b.sub.keys) { id = b.sub.endpoint; rec = { sub: b.sub }; }
    if (!rec) return out({ error: 'bad' }, 400);
    rec.id = await subKey(id); rec.at = Date.now(); rec.nm = String(b.nm || '').slice(0, 20);
    const nd = [rec, ...devs.filter(x => x.id !== rec.id)].slice(0, 3);
    await env.SUBS.put('ops:devs', JSON.stringify(nd));
    if (b.test) await opsSend(env, { title: '옆집얼마 운영 알림', body: '이 기기로 카페 자동 업로드 결과를 받아요 ✓', tag: 'ops-test' });
    return out({ ok: true, n: nd.length });
  }
  if (url.pathname === '/naver/ops/off' && req.method === 'POST') { await env.SUBS.delete('ops:devs'); return out({ ok: true, n: 0 }); }
  if (url.pathname === '/naver/ops/send' && req.method === 'POST') {   // 자동 업로드(AutoPost.yml)가 끝나면 결과 한 줄
    const b = await req.json().catch(() => ({}));
    const n = await opsSend(env, { title: String(b.title || '카페 자동 업로드').slice(0, 60), body: String(b.body || '').slice(0, 200), url: /^\/[\w\/#.-]*$/.test(b.url || '') ? b.url : '/', tag: 'ops-auto' });
    return out({ ok: true, sent: n });
  }
  if (url.pathname === '/naver/status') {
    const t = keyOk ? await nvGet(env) : null;
    const last = await env.HITS.prepare('SELECT t, club, menu, subject, url, err, pk, f FROM naver_post WHERE t > ?1 ORDER BY t DESC LIMIT 400').bind(Date.now() - 8 * 864e5).all()   // 게시 현황: 최근 8일.catch(() => ({ results: [] }));
    let fr = {};   // 오늘(KST) 꼬리표별 유입 수
    try { const q = await env.HITS.prepare("SELECT page, n FROM events WHERE day = ?1 AND ev = 'fr'").bind(kstDate()).all(); for (const x of q.results || []) fr[x.page] = x.n; } catch (e) {}
    let fp = {};   // 글마다 유입 (최근 8일 · 글 꼬리표 pk 별 합계)
    try { const q = await env.HITS.prepare("SELECT page, SUM(n) AS n FROM events WHERE ev = 'fp' AND day >= ?1 GROUP BY page").bind(kstDate(-8)).all(); for (const x of q.results || []) fp[x.page] = x.n; } catch (e) {}
    let frd = [];   // 통계 탭: 최근 1년 날짜·꼬리표별 유입 [날짜, 꼬리표, 수]
    try { const q = await env.HITS.prepare("SELECT day, page, n FROM events WHERE ev = 'fr' AND day >= ?1").bind(kstDate(-366)).all(); frd = (q.results || []).map(x => [x.day, x.page, x.n]); } catch (e) {}
    const ops = JSON.parse(await env.SUBS.get('ops:devs') || '[]').length;   // 결과 알림 받는 기기 수
    return out({ key: keyOk, on: !!t, nick: t ? t.nick : '', since: t ? t.t : 0, posts: last.results || [], fr, fp, frd, ops });
  }
  if (req.method !== 'POST') return out({ error: 'bad' }, 405);
  if (!keyOk) return out({ error: 'nokey' }, 503);
  if (url.pathname === '/naver/start') {
    const st = crypto.randomUUID().replace(/-/g, '');
    await env.SUBS.put('nvst:' + st, '1', { expirationTtl: 600 });
    const q = new URLSearchParams({ response_type: 'code', client_id: env.NAVER_CAFE_CLIENT_ID, redirect_uri: NV_CB, state: st });
    return out({ url: 'https://nid.naver.com/oauth2.0/authorize?' + q });
  }
  if (url.pathname === '/naver/off') { await env.HITS.prepare('DELETE FROM naver_tok WHERE id = 1').run(); return out({ ok: true }); }
  if (url.pathname === '/naver/try') {   // 원인 찾기: 글자만 짧은 글 1개를 방식별로 차례로 (처음 성공하면 멈춤 · 글은 최대 1개)
    const f = await req.formData().catch(() => null);
    const club = String(f && f.get('club') || ''), menu = String(f && f.get('menu') || '');
    if (!/^\d{1,12}$/.test(club) || !/^\d{1,8}$/.test(menu)) return out({ error: 'bad' }, 400);
    const at = await nvAccess(env);
    if (!at) return out({ error: 'login' }, 401);
    const H = { Authorization: 'Bearer ' + at }, res = [];
    const me = await fetch('https://openapi.naver.com/v1/nid/me', { headers: H }).catch(() => null);
    res.push({ v: 'token', st: me ? me.status : 0 });
    const s = '옆집얼마 연결 테스트', c = '연결 테스트 글이에요. 지워도 돼요.';
    const enc = encodeURIComponent, V = [
      ['form2', () => ({ body: new URLSearchParams({ subject: enc(s), content: enc(c) }) })],   // 공식 예제 (값을 한 번 인코딩 + 폼 인코딩)
      ['form1', () => ({ body: new URLSearchParams({ subject: s, content: c }) })],
      ['multi0', () => { const d = new FormData(); d.append('subject', s); d.append('content', c); return { body: d }; }],
      ['multi1', () => { const d = new FormData(); d.append('subject', enc(s)); d.append('content', enc(c)); return { body: d }; }],
    ];
    for (const [v, mk] of V) {
      const r = await fetch(`https://openapi.naver.com/v1/cafe/${club}/menu/${menu}/articles`, { method: 'POST', headers: H, ...mk() }).catch(() => null);
      const raw = r ? await r.text().catch(() => '') : ''; let j = {}; try { j = JSON.parse(raw); } catch (e) {}
      const e0 = (j.message && j.message.error) || {}, ok = !!(r && r.ok && ((j.message || {}).result || {}).articleId);
      res.push({ v, st: r ? r.status : 0, code: e0.code || j.errorCode || '', msg: String(e0.msg || j.errorMessage || raw.slice(0, 80)).slice(0, 80), ok });
      if (ok) break;
    }
    return out({ res });
  }
  if (url.pathname === '/naver/post') {
    const f = await req.formData().catch(() => null);
    const club = String(f && f.get('club') || ''), menu = String(f && f.get('menu') || ''), subject = String(f && f.get('subject') || '').slice(0, 200), tagf = String(f && f.get('f') || '').replace(/[^\w@-]/g, '').slice(0, 40) || null, content = String(f && f.get('content') || '');
    if (!/^\d{1,12}$/.test(club) || !/^\d{1,8}$/.test(menu) || !subject.trim() || !content.trim()) return out({ error: 'bad' }, 400);
    const at = await nvAccess(env);
    if (!at) return out({ error: 'login' }, 401);
    const ims = f.getAll('image').filter(x => x && typeof x === 'object' && x.size).slice(0, 20);
    const pk = [...crypto.getRandomValues(new Uint8Array(6))].map(v => 'abcdefghijkmnpqrstuvwxyz23456789'[v % 32]).join('');   // 이 글의 유입 꼬리표 (12.24)
    const c1 = content.replace(/"/g, "'").replace(/([?&;]from=cafe(?:-[a-z0-9-]{1,30})?)(?=[#'&]|$)/g, `$1&pk=${pk}`);   // 글 속 옆집얼마 링크마다 pk 를 붙임 → 이 글로 들어온 수를 따로 셈   // 본문 HTML 속성의 큰따옴표 → 작은따옴표 (큰따옴표가 있으면 카페 API 가 403 · 999 로 거절 — naveridlogin-API #108)
    // 사진: 첨부 파일로 보내면 네이버가 본문 맨 앞에 모으고 자리(<img src='#0' />)는 무시함 (12.22~23 테스트)
    // → 사진을 이 서버에 저장(같은 사진은 한 번만 · 내용 해시)하고 본문 자리에 그 주소를 넣음 — 주소 그림은 본문 그 자리에 보임 (12.23 테스트 ✓)
    const att = new Set(String(f.get('attach') || '').split(',').filter(x => /^\d{1,2}$/.test(x)).map(Number));   // 첨부로 보낼 사진 번호 (주요거래 큰 사진) — 네이버 사진 서버에 올라가 고화질 · 글 맨 앞에 감 (12.23)
    const urls = [];   // 모든 사진을 이 서버에도 저장 (첨부가 거절되면 주소 사진으로 다시 보내려고)
    for (const x of ims) {
      const b = await x.arrayBuffer(), jp = /jpe?g/.test(x.type), h = [...new Uint8Array(await crypto.subtle.digest('SHA-256', b))].map(v => v.toString(16).padStart(2, '0')).join('');
      if (!(await env.SUBS.get('nvimg:' + h, { type: 'stream' }).then(s => (s && s.cancel(), !!s)))) await env.SUBS.put('nvimg:' + h, b, { metadata: { t: jp ? 'image/jpeg' : 'image/png' } });
      urls.push(`https://nextdoorprice.com/ci/${h}.${jp ? 'jpg' : 'png'}`);   // 사이트 주소로 (카페 글에 알림 서버 주소가 안 보이게 · Pages Function /ci/ 가 꺼내 줌) — 12.23 실제 사진 테스트 H 에서 네이버가 이 주소 사진을 잘 가져가는 것 확인 (curl 기본 UA 만 403)
    }
    const send = async (att, wrap) => {   // att: 첨부로 보낼 번호 · wrap: 링크 없는 본문 사진을 원본 주소로 감쌀지
      const fd = new FormData();   // 제목·본문은 URL 인코딩한 값으로 (공식 예제와 같게)
      fd.append('subject', encodeURIComponent(subject));
      const c1a = c1.replace(/(?:<p[^>]*><br><\/p>\s*)*<p[^>]*><img src='#(\d+)'\s*\/?><\/p>(?:\s*<p[^>]*><br><\/p>)*/g, (m, k) => att.has(+k) ? '' : m);   // 첨부로 빠진 사진 자리는 위아래 빈 줄까지 지움 — 첨부 다음 한 줄은 아래에서 한 번만 (12.23)
      const c2 = c1a.replace(/(<a\s[^>]*>\s*)?<img src='#(\d+)'((?:\s+(?:width|height)='\d{1,4}')*)\s*\/?>/g, (m, la, k, wa) => att.has(+k) || !urls[+k] ? (la || '') : la || !wrap ? `${la || ''}<img src='${urls[+k]}'${wa || ''} />` : `<a href='${urls[+k]}'><img src='${urls[+k]}'${wa || ''} /></a>`);   // 링크 없는 본문 사진은 누르면 원본(선명한 사진)이 열리게 — 길게 눌러 저장 (12.23) · 빈 줄 정리는 하지 않음 (단지 사이 빈 줄 두 번을 살림)
      const c3 = c2.trim();   // 첨부 사진 아래 빈 줄은 안 넣음 — 앱이 첨부 사진 아래 여백을 따로 줘서 빈 줄이 있으면 너무 넓음 (1건 글 12.23 · 주요거래 글도 12.24)   // 1건 글(카드 한 장): 빈 줄 없이 — 앱이 첨부 사진 아래 여백을 따로 줘서, 작은 빈 줄(7px)도 한 줄로 보였음 (12.23)   // 첨부 사진(글 맨 앞) 다음에 한 줄 띄우고 글 시작 (12.23)
      fd.append('content', encodeURIComponent(c3 || '<p><br></p>'));
      ims.forEach((x, i) => { if (att.has(i)) fd.append('image', new Blob([x], { type: /jpe?g/.test(x.type) ? 'image/jpeg' : 'image/png' }), `image${i + 1}.${/jpe?g/.test(x.type) ? 'jpg' : 'png'}`); });
      const r = await fetch(`https://openapi.naver.com/v1/cafe/${club}/menu/${menu}/articles`, { method: 'POST', headers: { Authorization: 'Bearer ' + at }, body: fd });
      const raw = await r.text().catch(() => ''); let j = {}; try { j = JSON.parse(raw); } catch (e) {}
      const res = ((j.message || {}).result) || {}, link = res.articleUrl || (res.articleId ? `https://cafe.naver.com/ca-fe/cafes/${club}/articles/${res.articleId}` : '');
      const e0 = (j.message && j.message.error) || {};   // 원인 찾기: HTTP 상태 · 네이버 코드 · 보낸 사진 수·본문 길이 (토큰·키는 안 남김)
      const err = r.ok && link ? '' : `${String(j.errorMessage || e0.msg || (typeof j.message === 'string' ? j.message : '') || raw.slice(0, 120) || '응답 없음').slice(0, 160)} [${r.status}${e0.code || j.errorCode ? ' · ' + (e0.code || j.errorCode) : ''} · 사진 ${ims.length} · 본문 ${content.length}자]`;
      return { link, err, st: r.status };
    };
    // 403 · 999 가 가끔 남 (같은 글을 다시 보내면 올라간 적 있음 · 12.23) → 한 번 더 → 첨부 없이 → 사진 링크 없이. 어느 방법으로 올라갔는지 기록
    const tries = [[att, true, ''], [att, true, '다시'], [att, true, '세 번째'], [new Set(), true, '첨부 없이'], [new Set(), false, '사진 링크 없이']].filter((t, k) => k < 3 || att.size || !t[1]);
    let link = '', err = '', how = '', errs = [];
    for (const [k, [a, w, h]] of tries.entries()) {
      if (k) await new Promise(ok => setTimeout(ok, k === 2 ? 4000 : 1500));   // 첨부 사진은 화질이 좋아서 세 번까지 (세 번째는 4초 쉬고 · 12.24)
      const o = await send(a, w); if (o.link) { link = o.link; how = h; err = ''; break; }
      err = o.err; errs.push(o.err); if (o.st !== 403) break;   // 403 만 다시 (로그인 풀림 · 횟수 초과 · 서버 오류는 다시 보내도 같거나 두 번 올라갈 수 있음)
    }
    await env.HITS.prepare('INSERT INTO naver_post (t, club, menu, subject, url, err, pk, f) VALUES (?1, ?2, ?3, ?4, ?5, ?6, ?7, ?8)').bind(Date.now(), club, menu, how ? `${subject} · (${how} 올라감)` : subject, link, err, link ? pk : null, tagf).run();   // 다시 보내서 올라갔으면 게시 현황에 방법 표시 — 원인 찾기
    return link ? out({ ok: true, url: link, how }) : out({ error: err }, 502);
  }
  return out({ error: 'bad' }, 404);
}
