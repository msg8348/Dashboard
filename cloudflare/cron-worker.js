// 옆집얼마 정기 실행용 Cloudflare Worker (Cron Triggers)
// GitHub 예약 실행이 자주 누락돼, Cloudflare가 정해진 시각에 GitHub Actions 실행을 대신 요청한다.
// 설정: Worker → Settings → Variables and Secrets 에 GH_TOKEN (GitHub Fine-grained token, 이 저장소 Actions: Read and write) 를 Secret 으로 저장
// Cron Trigger (UTC 기준) 세 개:
//   0 20 * * MON-FRI = KST 화~토 05:00 (일·월 제외). 확인 모드: 새 공개가 있을 때만 수집·배포
//   0 22 * * MON-FRI = KST 화~토 07:00 재확인 (05시에 이미 받았으면 바로 끝남) — 12.24~ GitHub 예약 대신 (늦게 와서 11시 실행을 밀어냈음)
//   0 2 * * MON-FRI = KST 월~금 11:00 청약 전용 배포 (Sub.yml · 청약 목록·상세·지도 + 주간변동률 · 5~10분) (12.31~)
//   30 22 * * SUN-FRI = KST 화~토 07:30 카페 자동 업로드 (AutoPost.yml · 일간) — 월요일 07:30 은 건너뜀 (지난주요약은 월 20:00 · 1.1)
//   0 2,11 * * * = 02시(UTC)는 월~금만 위 청약 전용 배포 · 11시(UTC)는 일요일 = KST 일요일 20:00 주간변동률 · 월요일 = KST 월요일 20:00 지난주요약 카페 주간변동률 글 (AutoPost.yml · 카페 공유 화면에서 '주간변동률 글'을 켠 때만 올림) (1.1)
//   ※ 무료 요금제는 계정 전체 예약 5개까지라 11:00 청약 배포 예약과 한 줄로 묶음 (요일은 아래 코드가 UTC 요일로 거름)
//   ※ 11:00 화면+평형 전수조사 예약은 12.31 에 뺌 — 평형은 다 채웠고, 화면(전체) 배포는 사용자가 요청할 때만 수동으로

export default {
  async scheduled(event, env, ctx) {
    const kst = new Date(Date.now() + 9 * 3600e3).toISOString().slice(0, 10);
    const [mi, hr0] = event.cron.split(" ");
    const hr = hr0.includes(",") ? String(new Date(event.scheduledTime || Date.now()).getUTCHours()) : hr0;   // 여러 시각을 묶은 예약: 지금 몇 시(UTC)에 울렸는지로 구분
    const ud = new Date(event.scheduledTime || Date.now()).getUTCDay();   // UTC 요일 (0 = 일)
    if (mi === "30") { if (ud !== 0) ctx.waitUntil(dispatch(env, {}, "AutoPost.yml")); return; }   // 07:30 일간 (UTC 일요일 22:30 = KST 월요일 07:30 은 건너뜀 → 지난주요약은 20:00)   // 07:30 카페 자동 업로드   // 요일 표기(1-5 · MON-FRI)와 상관없이 시각으로 구분 — Cloudflare 숫자 요일은 1=일요일이라 '1-5'가 일~목(KST 월~금)으로 돌았음 → MON-FRI 로 (12.28)
    if (hr === "11") { if (ud === 0 || ud === 1) ctx.waitUntil(dispatch(env, {}, "AutoPost.yml")); return; }   // 일요일 20:00 주간변동률 · 월요일 20:00 지난주요약 (종류는 kshare AUTO 가 KST 요일로 고름)
    if (hr === "2") { if (ud >= 1 && ud <= 5) ctx.waitUntil(dispatch(env, {}, "Sub.yml")); return; }   // 월~금 11:00 청약 전용 배포   // 11:00 청약 전용 배포
    const inputs = hr === "22" ? { fetch: "true", probe: "true", skip_done: "true" }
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
