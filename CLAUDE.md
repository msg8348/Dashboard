# 옆집얼마 (nextdoorprice.com)

작업 전에 읽을 문서:
- `docs/ARCHITECTURE.md` — 사이트 전체 구조 (생성기·배포·알림 서버·주소 구조·데이터 출처·운영 규칙)
- `cloudflare/stats/README.md` — 내 사이트 현황 (지표 정의)
- `app/README.md` — iOS 앱
- `docs/TODO.md` — 나중에 할 일 · 운영 규칙

규칙 요약:
- 사용자에게는 한국어로, 시각은 KST.
- 사용자가 `ㅂㄹㅍ`(또는 '브리핑')라고 하면: ① 지금 진행 상황(돌고 있는 배포·실행) + 남은 할 일 브리핑 ② 돌고 있는 작업이 있으면 끝날 때 알려 주기.
- 저장소는 공개 — 키·토큰은 GitHub Secrets / Cloudflare 에만. 로그·코드에 남기지 않음.
- 화면(templates·static·theme.py)만 고쳤으면 **UI.yml 이 자동으로 3~5분 배포** — 전체 배포(Dashboard.yml) 돌리지 않음. 카페 공유 도우미(kshare.html)는 Kshare.yml 이 자동.
- 전체 배포(Dashboard.yml `fetch: false`)는 파이썬·데이터·apt.html·pre.html 을 고쳤을 때만, 모아서 하루 1~2번. 돌거나 기다리는 실행이 있으면 새로 실행하지 않음 (겹치면 취소돼 낭비). 자세한 건 ARCHITECTURE.md '배포·운영 규칙'.
- 일·월요일(KST)은 실거래 수집 안 함 (national.py 가 수동 배포여도 화면만 만듦).
