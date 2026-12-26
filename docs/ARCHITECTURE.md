# 옆집얼마 전체 구조

nextdoorprice.com — 국토교통부 아파트 실거래가를 매일 정리해 보여 주는 정적 사이트 + 알림·로그인 서버 + iOS 앱.

## 한눈에

```
[매일 KST 05:00 화~토]
 Cloudflare cron-worker ──▶ GitHub Actions Dashboard.yml (probe: 새 공개 있을 때만)
                              │
                              ├─ data 브랜치 → store/   (13개월 실거래·각종 캐시)
                              ├─ history 브랜치 → hist/ (과거 실거래: 매매 2006~ · 분양권 2020~ · 전월세 2011~)
                              │
                              ├─ python national.py      공공데이터 수집 → site/ 에 페이지·JSON 생성 (약 23분)
                              │
                              ├─ 단지·분양권 페이지 → R2(nextdoorprice-data/pages/)   (수만 개, 바뀐 것만)
                              ├─ 나머지 정적 파일 → Cloudflare Pages(nextdoorprice) 배포 (약 23분)
                              ├─ data 브랜치 저장 · R2 백업(최근 5개)
                              └─ 알림 서버 /kick  → 관심단지 실거래 알림

[보조 예약 — Cloudflare cron-worker] 화~토 KST 07:00 한 번 (05시에 이미 받았으면 바로 끝남 · 못 받았으면 다시 수집 · 12.24~ GitHub schedule 에서 옮김)
[임시 — 알림 서버 cron] 화~토 KST 03:55 기준 → 04:00·04:15·04:30·04:45 국토부 공개 여부만 기록 (KV ot:날짜 · GET /opentime · tools/ot_read.py · Actions 사용 없음)
[매일 KST 11:00 · Cloudflare 예약 Worker 가 실행] 수집 없이 화면만 다시 만들기 — 건축물대장 공급면적(카드 평형)을 시도별 한도까지 채움 (12.23~ 서울·경기 각 4,800회 · 나머지 25회). 12.22~ 전수조사(최근 10년 거래 면적) 중 · 로그 '남은 N곳' 이 0 근처가 되면 주 1회로 줄임
  (아침 수집 실행은 빨리 끝나도록 공급면적 조회를 건너뜀: BLDG_SUP_MAX=0)

 사용자 ─▶ nextdoorprice.com (Pages)
             ├─ 정적 파일 (cfsite/)
             └─ /{시도}/apt/*, /{시도}/pre/* → Pages Function 이 R2 에서 꺼내 줌

 사이트 JS ─▶ 알림 서버 nextdoorprice-push.newreds22.workers.dev (Worker + KV + D1)
             웹 푸시·APNs · 카카오/Apple 로그인 · 관심단지 동기화 · 조회수·체류시간·이미지 저장 기록

 iOS 앱 (Capacitor) = nextdoorprice.com 을 그대로 띄움 + 네이티브 푸시(APNs)
 사이트 현황 nextdoorprice-stats.newreds22.workers.dev — cloudflare/stats/README.md
```

## 저장소 폴더

| 위치 | 역할 |
|---|---|
| `national.py` | **메인 생성기.** 수집(update) → 시도·시군구 리포트, 홈, 메뉴 페이지, JSON, 사이트맵·RSS·push.json 생성 |
| `Dashboard.py` | 공용 함수·상수(국토부 API, KST, 카드 만들기 등). 원래 부산 전용 생성기에서 출발 |
| `regions.py` | 지역 체계: 시도 → 시군구 → 실거래 지역코드(LAWD_CD), 주소 slug |
| `complex.py` | 단지 페이지 `/{시도}/apt/{단지}.html` |
| `presale.py` | 분양권 페이지 `/{시도}/pre/{주택관리번호}.html` |
| `history.py` | 과거 실거래 수집 (History.yml 이 매일 08:17 이어서 실행) |
| `kapt.py` · `households.py` | K-apt 단지 기본정보 · 구별 세대수 |
| `bldg.py` | 건축물대장 — K-apt 에 없는 작은 단지 정보 |
| `applyhome.py` · `notice.py` · `subscr.py` | 청약홈 분양정보 · 입주자모집공고 PDF 분양가 · 청약단지 메뉴 · 분양기록(2020년~ 입주 끝난 단지: `sub/rec.json` 검색 목록 · `sub/rec_{시도}.json` 상세 · 지난 경쟁률은 store `cmp_past.json`) |
| `supply.py` | 입주·미분양 메뉴 |
| `weekly.py` | 주간변동률 (한국부동산원 주간 아파트 가격지수) |
| `rate.py` | 금리 (한국은행 ECOS) |
| `budget.py` | AI단지추천(나의 예산) 대출 규칙·추천 후보 |
| `school.py` · `schoolzone.py` | 학군(학교알리미) · 배정 초등학교(통학구역 SHP) |
| `poi.py` | 단지 주변: 좌표·초등학교·지하철역·버스 (카카오 로컬 API) |
| `theme.py` | 모든 CSS 에서 색 규칙을 찾아 다크모드 CSS(`static/dark.css` 등) 자동 생성 |
| `templates/` | Jinja2 템플릿. `home.html`(홈), `report_template.html`(시도·시군구 리포트), `apt.html`/`pre.html`(단지·분양권), 메뉴별(`major`, `hi`, `pop`, `act`, `cmp`, `fav`, `budget`, `school`, `sub`, `supply`, `weekly`, `rate`, `nearby`, `settings`, `policy`), `_` 로 시작하는 건 조각 |
| `static/` | 공용 JS·CSS·아이콘. `search.js` = 모든 페이지 공용(검색, 메뉴 서랍, 로그인, 관심단지 동기화, 알림 켜기, 체류시간 비콘, 앱 전용 처리 등) · `apt.js`/`pre.js` = 단지·분양권 그래프 · `hi.js` 최고가 · `near.js` 주변 시세 · `sw.js` 서비스 워커 |
| `cloudflare/cron-worker.js` | 예약 실행 Worker(nextdoorprice-cron · Cron.yml 이 자동 배포): GitHub 예약이 자주 빠지거나 늦어서 KST 화~토 05:00 수집 · 화~토 07:00 재확인(skip_done) · 매일 11:00 화면만+전수조사(sup) 를 Dashboard.yml 로 대신 실행 (12.24~ Dashboard.yml 의 GitHub 예약은 끔) |
| `cloudflare/pages/` | Pages 설정 + Function (`[[path]].js`: R2 의 단지·분양권 페이지 제공) |
| `cloudflare/push/` | 알림·로그인 서버 (아래) |
| `cloudflare/stats/` | 내 사이트 현황 (별도 문서) |
| `app/` | iOS 앱 (Capacitor 9, 번들 `com.nextdoorprice.app`) — `app/README.md` |
| `tools/` | 일회성 조사·백업·업로드 스크립트 (`r2_upload.py`, `r2_backup.py`, `*_probe.py` 등) |
| `docs/TODO.md` | 나중에 할 일 · 운영 규칙 |
| `store/`, `hist/`, `site/` | 실행 중에 생기는 폴더 (저장소 main 에는 없음 — data·history 브랜치와 빌드 결과) |

## 데이터 출처

| 데이터 | 출처 | 쓰는 곳 |
|---|---|---|
| 아파트 매매·분양권·전월세 실거래 | 국토교통부 실거래가 공개 API | 전부의 기본 |
| 단지 기본정보·세대수 | K-apt(공동주택관리정보) | 단지 페이지, 지표단지, 거래활발도 |
| 작은 단지 정보 | 건축HUB 건축물대장 | 단지 페이지 |
| 분양 일정·공급세대·분양가 | 청약홈(한국부동산원) + 모집공고 PDF | 분양권 페이지, 청약단지 |
| 주간 가격지수 | 한국부동산원 | 주간변동률 |
| 금리 | 한국은행 ECOS | 금리, AI단지추천 |
| 학교·통학구역 | 학교알리미, 학구도안내서비스 | 학군, 단지 페이지 |
| 주변 시설 | 카카오 로컬 API | 단지 페이지 |
| 입주물량·미분양 | 공공데이터 | 입주·미분양 |

국토부 실거래는 화~토 새벽에 전날 신고분이 공개됨 → 그 시각에 맞춰 수집. 호출 한도에 걸리면 받은 데까지 저장하고 다음 실행에서 이어 받음.

## 주소 구조 (site/)

| 주소 | 내용 |
|---|---|
| `/` (`index.html`) | 홈: 오늘 신규 매매·신고가, 시도 칩, 메뉴, 30일 막대그래프 |
| `/{시도}/` · `/{시도}/{시군구}.html` | 지역 리포트 (주요거래·최고가·거래활발도 탭 등), 날짜별 보관본 |
| `/{시도}/apt/{단지}.html` | 단지 페이지 (R2 → Function) |
| `/{시도}/pre/{번호}.html` | 분양권 페이지 (R2 → Function) |
| `major.html`, `hi.html`, `pop.html`, `act.html`, `cmp.html`, `fav.html`, `budget.html`, `school.html`, `sub.html`, `supply.html`, `weekly.html`, `rate.html`, `nearby.html`, `settings.html` | 메뉴 화면 |
| `privacy.html`, `terms.html`, `contact.html` | 개인정보처리방침 · 이용안내 · 문의 (`policy.html` 템플릿) |
| `major/`, `fav/`, `sub/`, `supply/`, `bud/`, `near/` … `*.json` | 화면이 불러 쓰는 데이터 |
| `push.json` | 알림 서버가 읽는 그날 알림 재료 (관심단지별 신규 거래, 지역 요약) |
| `widget.json` | 앱 홈 화면 위젯용 |
| `moved.json`, `slugnames.json` | 분양권→단지 이동 주소, 지역 주소→이름 |
| `rss.xml`, 사이트맵, `robots.txt` | 검색엔진용 |

## 알림·로그인 서버 (`cloudflare/push/worker.js`)

- **저장소:** KV `SUBS`(구독·세션·사용자 데이터), D1 `nextdoorprice-hits`(조회수·체류·이벤트·가입자), R2 읽기.
- **알림:** 5분마다 `push.json` 확인 → ① 새 공개일이면 관심단지 실거래 알림(보통 새벽 6시 전후) ② KST 07시 이후 하루 한 번 관심지역 주요거래 소식. 웹 푸시(VAPID) + 앱(APNs, `rec.apns`).
- **로그인:** 카카오(`/auth/kakao`), Apple(`/auth/apple`). 세션 KV `ss:` → 사용자 `u:`+sha256(공급자:번호). 원래 번호는 저장 안 함. `/me/fav`·`/me/data`(관심단지·AI단지추천·비교·관심지역), `/me/delete`(삭제 + Apple 토큰 폐기).
- **기록:** `/hit` 단지 조회(기기당 하루 1번, '실시간 검색 순위' `/rank`), `/ev` 이미지 저장, `/dw` 체류시간, `members` 가입자.
- 배포: `cloudflare/push/**` 변경 시 Push.yml 자동. 키(카카오·Apple·APNs)는 GitHub Secrets → Worker secret.

## 배포·운영 규칙

- **화면 빠른 배포 (UI.yml · 3~5분, 12.27~):** `templates/**` · `static/**` · `theme.py` 가 main 에 들어오면 자동. 마지막 전체 배포가 남긴 저장본(정적 사이트 + 페이지별 넘긴 값, R2 비공개 `ui/snap.tar`)을 받아 지금 템플릿으로 다시 그려 Pages 에 올림 (`tools/ui_fast.py`). 데이터는 마지막 전체 배포 그대로.
  - 반영 안 되는 것 → 전체 배포 필요: 단지·분양권 페이지 틀(`apt.html` · `pre.html`), 파이썬 코드(national.py 등), 데이터. 단, js·css 는 단지·분양권 페이지에도 바로 반영(av.txt).
  - 전체 배포가 돌거나 기다리는 중이면 UI.yml 은 건너뜀 → 그 전체 배포가 끝날 때 최신 main 의 화면 수정을 따라잡아 한 번 더 올림 (겹치지 않게).
- 파이썬·데이터·apt.html·pre.html 을 고친 수동 배포는 Dashboard.yml `fetch: false` (국토부 수집은 평일 자동 실행에만).
- **비용 규칙 (12.27~, 비공개 전환 대비):**
  1. 모아서 배포 — 화면 수정은 UI.yml 이 자동이라 전체 배포를 돌리지 않음. 전체 배포가 필요한 수정은 모아서 하루 1~2번, 가능하면 정기 실행(05·07·11시)에 실어 보냄.
  2. 겹치지 않게 — Dashboard.yml 이 돌거나 기다리는 중이면 새로 실행하지 않음 (기다리던 실행이 취소돼 시간이 버려짐). 정기 실행 30분 전부터도 수동 실행 안 함.
- 카페 공유 도우미(`templates/kshare.html`)만 고쳤으면 전체 배포 불필요: main 에 들어가면 **Kshare.yml 이 1~2분에 자동 반영** (R2 `pages/ks/{해시}.html` 만 바꿈 · 숨은 주소엔 불러오는 껍데기만 있음). 껍데기·지역 목록은 전체 배포(national.py → cf_split)가 만듦.
- Dashboard.yml 은 한 번에 하나(`concurrency: pages`). 빌드 약 60~70분. 새 요청이 오면 대기 중인 이전 요청은 취소됨.
- Worker 들(push·stats)은 해당 폴더가 main 에 들어오면 각자 워크플로로 몇 분 안에 배포.
- 저장소는 공개 → 키·비밀 주소는 GitHub Secrets / Cloudflare 에만. 로그에 찍지 않음.
- 네이버 부동산 등은 링크만 (수집 안 함).

## 로컬에서 확인

```
STORE_DIR=store HIST_DIR=hist POI_MAX=0 AMEN_MAX=0 python3 national.py --no-fetch --only 11   # 서울만
cd site && python3 -m http.server
```
(data·history 브랜치 내용을 store/·hist/ 에 받아 둬야 함)
