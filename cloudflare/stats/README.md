# 내 사이트 현황 (stats)

옆집얼마(nextdoorprice.com)와 매일자람의 방문·가입·이용 지표를 한 화면에서 보는 개인용 현황판.

- 주소: https://nextdoorprice-stats.newreds22.workers.dev (접속 키 필요, 검색 노출 안 함)
- 배포: `cloudflare/stats/**` 가 main 에 들어오면 `.github/workflows/Stats.yml` 이 자동 배포
- 아이폰 위젯: `public/widget.js` (Scriptable 앱용, 같은 `/api/stats` 사용)

## 구조

```
브라우저 / 위젯 ──GET /api/stats (x-key)──▶ stats Worker (worker.js)
                                              ├─ Cloudflare Web Analytics (GraphQL)  ← 두 사이트 방문·페이지뷰
                                              ├─ D1 nextdoorprice-hits (읽기 위주)   ← 옆집얼마 자체 수집 지표
                                              ├─ R2 nextdoorprice-data (읽기)        ← 단지·분양권 페이지 이름표
                                              └─ 매일자람 Supabase                   ← 가입자·가족·기록·화면·전환
```

- 화면은 `public/index.html` 한 장. 숫자는 모두 `/api/stats` JSON 에서 그림.
- `ACCESS_KEY` 가 틀리면 401, 같은 IP 가 하루 20번 넘게 틀리면 그날 잠금(D1 `stats_fail`).
- 응답은 1분 보관(메모리·Cache API). `?fresh=1` 이면 새로 계산. 오류 난 결과는 보관하지 않음.
- 무료 플랜 Worker 는 요청 한 번에 외부 호출 50개 제한 → 지난 날 웹 분석 결과는 D1 `stats_day` 에 보관해서 다시 쓰고, 보관 안 된 날은 요청마다 사이트당 12일까지만 새로 물음.

## 옆집얼마 지표 (`nd`)

| 지표 | 출처 | 뜻 |
|---|---|---|
| 방문 `v` | Web Analytics `sum.visits` | 다른 사이트·직접 입력으로 들어온 방문 횟수 (같은 사람 여러 번 가능) |
| 페이지뷰 `pv` | Web Analytics `count` | 페이지 로드 수 |
| today / week / month / total | 위를 KST 날짜로 합산 | 이번 주 = 월요일부터, 누적 = 2026-11-14(`ND_START`)부터 |
| prev.yday / lweek / lmonth | 같은 방식 | 어제 · 지난주 · 지난달 |
| days / h24 | 날짜별 · 최근 24시간 시간별 `[날짜·시, 방문, 페이지뷰]` | 최근 30일은 하루씩 정확히, 그 전은 시간 단위 합산(추정치일 수 있음) |
| tops | 기간별 많이 본 페이지 Top 30 | 단지·분양권 주소는 R2 원본의 `PAGE_META` 로 이름표 |
| imgs | D1 `events` (ev='img') | 화면별 이미지 저장·공유 횟수 — 사이트의 `/ev` 비콘 |
| dwell | D1 `dwell` | 화면별 체류 횟수·초 합계 → 평균 체류시간 — `/dw` 비콘 (화면이 보이는 동안만) |
| dwbin | D1 `dwbin` | 체류시간 구간별 횟수 (10초 미만 … 10분 이상) |
| users | D1 `members` | 카카오·Apple 로그인 가입자: 오늘·이번 주 신규, 누적, 카카오/Apple, 날짜별·24시간 신규 |
| dev | Web Analytics `sum.visits` 를 `deviceType` 으로 나눔 (요청 한 번) | 모바일/PC 방문: `today`·`d7`(최근 7일)·`d30`(최근 30일) 각 `{m, pc}` — desktop = PC, mobile·tablet(앱 포함) = 모바일 |
| mapv | Web Analytics `/map` 페이지뷰 | 지도 사용량: 이번 달·오늘 지도 화면 열린 횟수 (= 네이버 지도 불러온 횟수 근사). 화면에서 네이버 클라우드 월 한도 600만 회와 비교 · 월말 예상 |
| ref | Web Analytics `sum.visits` 를 `refererHost` 로 나눔 (최근 30일, 하루씩 · D1 `stats_day` 의 `ref|` 키에 보관) + D1 `events` (ev='src') | 검색 유입: `days` = `[날짜, 네이버, 구글, 카카오톡·SNS, 그 외(직접·다음 등), 전체, 네이버 카페(cafe.naver.com)]`, `src` = 옆집얼마 앱('app')·홈 화면 아이콘('pwa')·네이버 카페 글 링크('cafe' = `?from=cafe` 이고 들어온 곳 정보 없음)으로 연 방문 `[날짜, 종류, 수]` — 사이트가 세션마다 1번 `/ev` 로 'src|app·pwa·cafe' 보냄(26.12.16부터). 화면에서 '그 외'에서 앱·홈 아이콘·카페 링크를 빼 '직접 · 기타'로 표시, 네이버 카페 = cafe.naver.com 방문 + 'cafe'. 기간 = 오늘·이번 주·이번 달·누적(보관된 날부터) |
| cf | GraphQL `workersInvocationsAdaptive` + `pagesFunctionsInvocationsAdaptiveGroups` (UTC 날짜) | Cloudflare 하루 요청: 단지·분양권 페이지(Pages Functions) + 알림·조회수·현황 Worker 합계. 화면에서 무료 한도 하루 10만 회와 비교 · 최근 7일 최고. 한국 오전 9시에 0부터 |

`members` 는 알림 서버(`cloudflare/push`)가 처음 로그인할 때 넣고 계정 삭제 때 지움. 이 기능 전 가입자는 살아 있는 세션으로 한 번 채워서 가입 날짜가 대략적임.

같은 D1 의 `hits`(단지·분양권 조회, 기기당 하루 1번)·`meta` 는 사이트의 '실시간 검색 순위'(`/rank`)용이고 현황판에는 아직 안 씀.

## 매일자람 지표 (`jr`)

| 지표 | 출처 | 뜻 |
|---|---|---|
| web | Web Analytics (`JR_SITE_TAG`) | 방문·페이지뷰, 누적은 2026-11-01(`JR_START`)부터 |
| users | Supabase (통계 함수 `get_jaram_stats` 또는 secret 키) | 카카오 로그인 가입자: 오늘·이번 주 신규, 누적, 날짜별 |
| fam / families | Supabase `families` | 가족 공간 수 |
| familiesToday / logsToday | Supabase `docs` (coll=logs) | 오늘 기록한 가족 수 · 기록 수 → 가족당 평균 기록 |
| screens / imgs | `screen_views` · `image_saves` | 화면별 열람 수 · 이미지 저장 수 |
| funnel | `funnel_events` | 첫 화면 → 미리보기 → 카카오 시작 → 로그인 → 가입 전환 (기기별 하루 1번) |

## 비밀값

Cloudflare Worker 설정에 암호화로 저장 (값은 저장소에 없음): `ACCESS_KEY`, `CF_STATS_TOKEN`, `ND_SITE_TAG`, `JR_SITE_TAG`, `JR_SUPABASE_URL`, `JR_SUPABASE_KEY`, `JR_PUBLIC_KEY`, `JARAM_STATS_KEY`. `ACCOUNT_ID` 는 배포 때 GitHub Secrets 에서 넣음.

## 읽을 때 주의

- Web Analytics 는 광고 차단·JS 꺼짐이면 안 셈 → 실제보다 적게 나올 수 있음.
- 긴 기간을 한 번에 물으면 Cloudflare 가 표본만 읽고 추정(10단위)함 → 최근 30일은 하루씩 따로 물음.
- 앱(iOS)은 nextdoorprice.com 을 그대로 띄우므로 앱 사용도 옆집얼마 방문에 함께 잡힘.
