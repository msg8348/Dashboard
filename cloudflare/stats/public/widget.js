// 내 사이트 현황 위젯 (Scriptable) — 옆집얼마 · 매일자람
// 홈 화면: 작은·중간·큰 / 잠금 화면: 직사각형·원형·한 줄
// 아래 KEY 에 현황 페이지 접속 키를 넣어 주세요 (이 휴대폰 안에만 저장돼요).
const KEY = '여기에_접속_키';
const BASE = 'https://nextdoorprice-stats.newreds22.workers.dev';

const fam = config.widgetFamily || 'medium';
const fm = FileManager.local();
const dir = fm.joinPath(fm.documentsDirectory(), 'mysites');
if (!fm.fileExists(dir)) fm.createDirectory(dir);

const REFRESH = !config.runsInWidget && !config.runsInAccessoryWidget && (args.queryParameters || {}).refresh === '1';   // 새로고침 띠를 눌러 앱이 열린 경우
async function getData() {
  const cache = fm.joinPath(dir, 'last.json');
  try {
    const r = new Request(`${BASE}/api/stats${REFRESH ? '?fresh=1' : ''}`);
    r.headers = { 'x-key': KEY };
    r.timeoutInterval = 20;
    const j = await r.loadJSON();
    if (j && j.at) { fm.writeString(cache, JSON.stringify(j)); return j; }
  } catch (e) {}
  return fm.fileExists(cache) ? JSON.parse(fm.readString(cache)) : null;   // 인터넷이 안 되면 마지막 값
}
async function logo(name) {
  const p = fm.joinPath(dir, name);
  if (fm.fileExists(p)) return fm.readImage(p);
  try { const img = await new Request(`${BASE}/${name}`).loadImage(); fm.writeImage(p, img); return img; } catch (e) { return null; }
}

const C = {
  bg: Color.dynamic(new Color('#ffffff'), new Color('#1c2230')),
  blk: Color.dynamic(new Color('#f4f6f9'), new Color('#2a3142')),
  ink: Color.dynamic(new Color('#17202c'), new Color('#ffffff')),
  mut: Color.dynamic(new Color('#8a94a3'), new Color('#9aa4b8')),
  nd: Color.dynamic(new Color('#2b3a67'), new Color('#7d93d6')),
  jr: new Color('#f08a5d'), red: new Color('#e0472c'),
};
const n = v => v == null ? '-' : Number(v).toLocaleString();
const sg = v => v == null ? '-' : '+' + Number(v).toLocaleString();
const PAGE = `${BASE}/`;   // 키는 주소에 넣지 않음 (현황 페이지가 이 기기 Safari 에 기억)

function txt(st, s, size, color, weight = 'bold') {
  const t = st.addText(String(s));
  t.font = weight === 'heavy' ? Font.heavySystemFont(size) : weight === 'bold' ? Font.boldSystemFont(size) : Font.mediumSystemFont(size);
  t.textColor = color; t.lineLimit = 1; t.minimumScaleFactor = 0.6;
  return t;
}
function header(w, at, small) {
  const h = w.addStack(); h.centerAlignContent();
  txt(h, (small ? at.slice(11) : at.slice(5).replace('-', '.')) + ' 갱신', 11, C.mut);
  h.addSpacer();
  // 새로고침 띠: 이 부분만 누르면 숫자를 새로 받음 (중간·큰 위젯. 작은 위젯은 iOS 가 부분 터치를 지원하지 않아 아이콘만)
  const b = h.addStack(); b.size = new Size(small ? 22 : 112, 22); b.cornerRadius = 11; b.backgroundColor = C.blk; b.centerAlignContent();
  const ic = b.addImage(SFSymbol.named('arrow.clockwise').image); ic.imageSize = new Size(12, 12); ic.tintColor = C.ink;
  if (!small) { b.addSpacer(5); txt(b, '새로고침', 11, C.ink); b.url = `scriptable:///run/${encodeURIComponent(Script.name())}?refresh=1`; }
  // 그 밖의 곳을 누르면 현황 페이지 — 위젯 자체는 iOS 가 15분 안팎마다 새로 그림
  w.addSpacer(5);
}
function title(st, img, name) {
  const t = st.addStack(); t.centerAlignContent();
  if (img) { const i = t.addImage(img); i.imageSize = new Size(17, 17); i.cornerRadius = 4; t.addSpacer(5); }
  txt(t, name, 12.5, C.ink, 'heavy');
}
function kv(st, k, v, size = 17) {
  const r = st.addStack(); r.centerAlignContent();
  txt(r, k, 11, C.mut, 'medium'); r.addSpacer(); txt(r, v, size, C.ink, 'heavy');
}
function block(w) { const b = w.addStack(); b.layoutVertically(); b.backgroundColor = C.blk; b.cornerRadius = 13; b.setPadding(7, 9, 7, 9); return b; }
function bars(st, vals, color, h = 60) {   // 막대그래프를 그림으로 그려 넣음 (위젯 폭에 맞춤)
  const W = Math.round(Device.screenSize().width * 0.866 - 44), n = Math.max(1, vals.length), m = Math.max(1, ...vals);
  const dc = new DrawContext(); dc.size = new Size(W * 2, h * 2); dc.opaque = false; dc.respectScreenScale = false;
  const gap = 6, bw = (W * 2 - gap * (n - 1)) / n;
  vals.forEach((v, i) => {
    const bh = Math.max(4, Math.round(v / m * (h * 2 - 2)));
    const p = new Path(); p.addRoundedRect(new Rect(i * (bw + gap), h * 2 - bh, bw, bh), 5, 5);
    dc.addPath(p); dc.setFillColor(i === n - 1 ? C.red : color); dc.fillPath();
  });
  const img = st.addImage(dc.getImage()); img.imageSize = new Size(W, h);
}

function bars24(st, h24, color, h = 62) {   // 최근 24시간: 막대 24개 + 아래 시각(0·6·12·18시, 맨 끝 '지금')
  const W = Math.round(Device.screenSize().width * 0.866 - 44), S = 2, L = 13;
  const vals = h24.map(x => x[1]), n = 24, m = Math.max(1, ...vals);
  const dc = new DrawContext(); dc.size = new Size(W * S, (h + L) * S); dc.opaque = false; dc.respectScreenScale = false;
  const gap = 3 * S, bw = (W * S - gap * (n - 1)) / n;
  dc.setFont(Font.boldSystemFont(9 * S)); dc.setTextColor(new Color('#8a94a3')); dc.setTextAlignedCenter();
  h24.forEach(([hr, v], i) => {
    const x = i * (bw + gap), bh = Math.max(3 * S, Math.round(v / m * (h * S - 2)));
    const p = new Path(); p.addRoundedRect(new Rect(x, h * S - bh, bw, bh), 3, 3);
    dc.addPath(p); dc.setFillColor(i === n - 1 ? C.red : color); dc.fillPath();
    const lab = i === n - 1 ? '지금' : (hr % 6 === 0 && i < n - 2 ? `${hr}시` : '');
    if (lab) dc.drawTextInRect(lab, new Rect(x + bw / 2 - 30 * S, h * S + 1 * S, 60 * S, L * S));
  });
  const img = st.addImage(dc.getImage()); img.imageSize = new Size(W, h + L);
}

async function build(d) {
  const w = new ListWidget(); w.url = PAGE;
  const nd = d?.nd || {}, jr = d?.jr || {}, jw = jr.web || {}, u = jr.users || {};
  const [lnd, ljr] = await Promise.all([logo('logo-nd.png'), logo('logo-jr.png')]);
  const at = d?.at || '----.--.-- --:--';

  // ---- 잠금 화면 (사이트 이름 대신 영문 약칭: nextdoor · jaram)
  if (fam === 'accessoryInline') { w.addText(`nextdoor ${n(nd.today?.v)} · jaram ${sg(u.today)}`); return w; }
  if (fam === 'accessoryCircular') {
    w.addAccessoryWidgetBackground = true;
    const s = w.addStack(); s.layoutVertically(); s.centerAlignContent();
    const a = s.addText(n(nd.today?.v)); a.font = Font.heavySystemFont(16); a.centerAlignText();
    const b = s.addText(sg(u.today)); b.font = Font.boldSystemFont(12); b.centerAlignText();
    return w;
  }
  if (fam === 'accessoryRectangular') {   // 4줄: 왼쪽 이름 칸 · 오른쪽 숫자 칸(모두 오른쪽 정렬)
    const F = 11.5, row = w.addStack(); row.size = new Size(Math.round(Device.screenSize().width * 0.4), 0);
    const L = row.addStack(); L.layoutVertically(); row.addSpacer(6);
    const R = row.addStack(); R.layoutVertically();
    const lab = s1 => { const t = L.addText(s1); t.font = Font.boldSystemFont(F); t.lineLimit = 1; };
    const val = (s1, sz = F, op = 1) => { const st = R.addStack(); st.addSpacer(); const t = st.addText(s1); t.font = op < 1 ? Font.mediumSystemFont(sz) : Font.heavySystemFont(sz); t.textOpacity = op; t.lineLimit = 1; t.minimumScaleFactor = 0.7; };
    lab('nextdoor'); lab(' '); lab('jaram'); lab(' ');
    val(`방문 ${n(nd.today?.v)} · 주 ${n(nd.week?.v)}`);
    val(`페이지 ${n(nd.today?.pv)} · 주 ${n(nd.week?.pv)}`);
    val(`가입 ${sg(u.today)} · ${n(u.total)}`);
    val(at.slice(11) + ' 갱신', 9.5, 0.7);
    return w;
  }

  // ---- 홈 화면
  w.backgroundColor = C.bg; w.setPadding(10, 11, 10, 11);
  header(w, at, fam === 'small');
  if (fam === 'small') {
    const a = block(w); title(a, lnd, '옆집얼마');
    const ar = a.addStack(); ar.bottomAlignContent(); txt(ar, n(nd.today?.v), 28, C.ink, 'heavy'); ar.addSpacer(); txt(ar, '오늘 방문', 10.5, C.mut, 'medium');
    w.addSpacer(5);
    const b = block(w); title(b, ljr, '매일자람');
    const br = b.addStack(); br.bottomAlignContent(); txt(br, sg(u.today), 28, C.ink, 'heavy'); br.addSpacer(); txt(br, `신규 · 누적 ${n(u.total)}`, 10.5, C.mut, 'medium');
  } else if (fam === 'large' && /24/.test(String(args.widgetParameter || ''))) {   // 큰 위젯 ② 최근 24시간
    const sum = a => (a || []).reduce((t, x) => t + x[1], 0);
    const ndc = Device.isUsingDarkAppearance() ? new Color('#7d93d6') : new Color('#2b3a67');
    const a = block(w); const at1 = a.addStack(); title(at1, lnd, '옆집얼마'); at1.addSpacer(); txt(at1, `24시간 ${n(sum(nd.h24))}명`, 10.5, C.mut, 'medium');
    a.addSpacer(3); const r = a.addStack(); const c1 = r.addStack(); c1.layoutVertically(); kv(c1, '오늘 방문', n(nd.today?.v));
    r.addSpacer(14); const c2 = r.addStack(); c2.layoutVertically(); kv(c2, '지난 1시간', n((nd.h24 || []).slice(-1)[0]?.[1]));
    a.addSpacer(5); if (nd.h24) bars24(a, nd.h24, ndc);
    w.addSpacer();
    const b = block(w); const bt = b.addStack(); title(bt, ljr, '매일자람'); bt.addSpacer(); txt(bt, jw.h24 ? `24시간 ${n(sum(jw.h24))}명` : '', 10.5, C.mut, 'medium');
    b.addSpacer(3); const r2 = b.addStack(); const d1 = r2.addStack(); d1.layoutVertically(); kv(d1, '오늘 방문', n(jw.today?.v));
    r2.addSpacer(14); const d2 = r2.addStack(); d2.layoutVertically(); kv(d2, '오늘 가입', sg(u.today));
    b.addSpacer(5); if (jw.h24) bars24(b, jw.h24, C.jr);
  } else if (fam === 'large') {
    const a = block(w); const at1 = a.addStack(); title(at1, lnd, '옆집얼마'); at1.addSpacer(); txt(at1, `이번 주 ${n(nd.week?.v)} · 누적 ${n(nd.total?.v)}`, 10.5, C.mut, 'medium');
    a.addSpacer(3); const r = a.addStack(); const c1 = r.addStack(); c1.layoutVertically(); kv(c1, '오늘 방문', n(nd.today?.v));
    r.addSpacer(14); const c2 = r.addStack(); c2.layoutVertically(); kv(c2, '페이지뷰', n(nd.today?.pv));
    a.addSpacer(5); bars(a, (nd.d14 || []).map(x => x[1]), Device.isUsingDarkAppearance() ? new Color('#7d93d6') : new Color('#2b3a67')); a.addSpacer(2);
    const ca = a.addStack(); ca.addSpacer(); txt(ca, '최근 14일 방문자', 9.5, C.mut, 'medium');
    w.addSpacer();
    const b = block(w); const bt = b.addStack(); title(bt, ljr, '매일자람'); bt.addSpacer(); txt(bt, `가족 공간 ${n(jr.families)}`, 10.5, C.mut, 'medium');
    b.addSpacer(3);
    const r2 = b.addStack(); const d1 = r2.addStack(); d1.layoutVertically(); kv(d1, '오늘 방문', n(jw.today?.v)); kv(d1, '이번 주 신규', sg(u.week));
    r2.addSpacer(14); const d2 = r2.addStack(); d2.layoutVertically(); kv(d2, '신규 가입', sg(u.today)); kv(d2, '누적 가입', n(u.total));
    b.addSpacer(5); bars(b, (u.d14 || []).map(x => x[1]), C.jr); b.addSpacer(2);
    const cb = b.addStack(); cb.addSpacer(); txt(cb, '최근 14일 신규 가입', 9.5, C.mut, 'medium');
  } else {   // medium (네 줄)
    const row = w.addStack();
    const a = block(row); title(a, lnd, '옆집얼마'); a.addSpacer(3);
    kv(a, '오늘 방문', n(nd.today?.v)); kv(a, '페이지뷰', n(nd.today?.pv)); kv(a, '이번 주 방문', n(nd.week?.v)); kv(a, '이번 달 방문', n(nd.month?.v));
    row.addSpacer(6);
    const b = block(row); title(b, ljr, '매일자람'); b.addSpacer(3);
    kv(b, '오늘 방문', n(jw.today?.v)); kv(b, '신규 가입', sg(u.today)); kv(b, '이번 주 가입', sg(u.week)); kv(b, '누적 가입', n(u.total));
  }
  w.refreshAfterDate = new Date(Date.now() + 15 * 60e3);
  return w;
}

const data = await getData();
const widget = await build(data);
if (config.runsInWidget || config.runsInAccessoryWidget) Script.setWidget(widget);
else if (REFRESH) {   // 새로고침: 새 숫자를 받아 저장 → 홈으로 돌아가면 위젯이 새 숫자로 그려짐
  const a = new Alert(); a.title = '새로고침 완료'; a.message = `${data?.at || ''} 기준\n홈 화면으로 돌아가면 위젯에 반영돼요.`; a.addAction('확인'); await a.present();
} else await widget.presentLarge();   // 앱에서 실행: 미리보기
Script.complete();
