// 옆집얼마 정기 실행용 Cloudflare Worker (Cron Triggers)
// GitHub 예약 실행이 자주 누락돼, Cloudflare가 정해진 시각에 GitHub Actions 실행을 대신 요청한다.
// 설정: Worker → Settings → Variables and Secrets 에 GH_TOKEN (GitHub Fine-grained token, 이 저장소 Actions: Read and write) 를 Secret 으로 저장
// Cron Trigger (UTC 기준) 세 개:
//   0 20 * * MON-FRI = KST 화~토 05:00 (일·월 제외). 확인 모드: 새 공개가 있을 때만 수집·배포
//   0 22 * * MON-FRI = KST 화~토 07:00 재확인 (05시에 이미 받았으면 바로 끝남) — 12.24~ GitHub 예약 대신 (늦게 와서 11시 실행을 밀어냈음)
//   0 2 * * *    = KST 매일 11:00 화면만 + 건축물대장 공급면적 전수조사 (12.23~ GitHub 예약 대신 · 정시성)
//   30 22 * * SUN-FRI = KST 월~토 07:30 카페 자동 업로드 (AutoPost.yml · 월 주간 · 화~토 일간) (12.28)
//   → 11:00 예약은 12.31~ '0 2,5,8,11,14 * * *' 하나로 묶음: 2시(UTC)=11:00 전수조사, 5·8·11·14시(UTC)=KST 14·17·20·23시 화면만 (EXTRA_UNTIL 까지)
//     계정 전체 예약 5개 한도(무료) 때문에 새 예약을 못 늘려서 시각만 덧붙임 (12.31)

// 11시(화면만+전수조사) 실행을 건너뛸 날 (KST) — 그날 다른 시각에 수동으로 돌렸을 때
const SKIP_11 = ["2026-12-27"];   // 12.27: 09시로 앞당김
const EXTRA_UNTIL = "2027-01-07";   // 하루 여러 번 화면만 배포 — 이 날(KST)까지만. 끝나면 아무것도 안 함 (12.31 · '당분간')

export default {
  async scheduled(event, env, ctx) {
    const kst = new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);
    const [mi, hr0] = event.cron.split(" ");
    const hr = hr0.includes(",") ? String(new Date(event.scheduledTime || Date.now()).getUTCHours()) : hr0;   // 여러 시각을 묶은 예약: 지금 몇 시(UTC)에 울렸는지로 구분
    if (["5", "8", "11", "14"].includes(hr)) { if (kst <= EXTRA_UNTIL) ctx.waitUntil(dispatch(env, { fetch: "false" })); return; }   // 14·17·20·23시: 화면만 (평형 조회 없음 — 하루 한도는 11시 전수조사 몫)
    if (mi === "30") { ctx.waitUntil(dispatch(env, {}, "AutoPost.yml")); return; }   // 07:30 카페 자동 업로드   // 요일 표기(1-5 · MON-FRI)와 상관없이 시각으로 구분 — Cloudflare 숫자 요일은 1=일요일이라 '1-5'가 일~목(KST 월~금)으로 돌았음 → MON-FRI 로 (12.28)
    if (hr === "2" && SKIP_11.includes(kst)) return;   // 그날은 11시 실행을 앞당겨 수동으로 돌림
    const inputs = hr === "2" ? { fetch: "false", sup: "true" }
      : hr === "22" ? { fetch: "true", probe: "true", skip_done: "true" }
      : { fetch: "true", probe: "true" };
    ctx.waitUntil(dispatch(env, inputs));
  },
  // 주소로 접속해도 아무것도 실행하지 않음 (누구나 실행시키지 못하게)
  async fetch() {
    return new Response("ok");
  },
};

function dispatch(env, inputs, wf = "Dashboard.yml") {
  return fetch(`https://api.github.com/repos/msg8348/Dashboard/actions/workflows/${wf}/dispatches`, {
    method: "POST",
    headers: {
      Authorization: `Bearer ${env.GH_TOKEN}`,
      Accept: "application/vnd.github+json",
      "X-GitHub-Api-Version": "2022-11-28",
      "User-Agent": "nextdoorprice-cron",
    },
    body: JSON.stringify({ ref: "main", inputs }),
  });
}
