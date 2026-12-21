# 옆집얼마 iOS 앱

[Capacitor](https://capacitorjs.com)로 nextdoorprice.com 을 앱으로 띄워요. 화면은 사이트 그대로라서 **사이트를 배포하면 앱도 바로 바뀌어요** (앱 업데이트 심사 필요 없음). 앱 자체(아이콘, 푸시, 애플 로그인 같은 기능)를 바꿀 때만 Xcode로 다시 빌드해 올려요.

| 항목 | 값 |
|---|---|
| 앱 이름 | 옆집얼마 |
| 번들 ID | `com.nextdoorprice.app` |
| 기기 | 아이폰 전용, 세로 화면 |
| 최소 iOS | 16 |

## 맥 준비 (처음 한 번)

1. **macOS 최신 업데이트** (시스템 설정 → 일반 → 소프트웨어 업데이트)
2. **Xcode** — Mac App Store 에서 설치 → 한 번 실행해서 추가 구성요소 설치 (시뮬레이터는 안 받아도 됨)
3. **Node.js 24 LTS** — https://nodejs.org 에서 LTS 설치
4. **Xcode 계정** — Xcode → Settings → Accounts → `+` → 애플 개발자 계정(아내분 Apple ID, 또는 초대받은 남편분 Apple ID)

## 코드 받기 (처음 한 번)

터미널(응용 프로그램 → 유틸리티 → 터미널)에서:

```bash
cd ~
git clone https://github.com/msg8348/Dashboard.git
cd Dashboard/app
npm install
npx cap sync ios
npx cap open ios
```

마지막 줄에서 Xcode 가 열려요.

## 아이폰에 설치해 보기

1. 아이폰을 케이블로 맥에 연결 → 아이폰에서 "이 컴퓨터를 신뢰" 허용
2. 아이폰 설정 → 개인정보 보호 및 보안 → **개발자 모드** 켜기 (재시동됨)
3. Xcode 왼쪽에서 `App` 선택 → **Signing & Capabilities** 탭 → Team 에서 개발자 계정 선택
4. Xcode 위쪽 기기 선택에서 내 아이폰 고르기 → ▶ (Run)

## 바뀐 코드 받기 (다음부터)

```bash
cd ~/Dashboard
git pull
cd app
npm install
npx cap sync ios
```

그다음 Xcode 에서 ▶.

## 앱 전용 기능

| 기능 | 어디에 |
|---|---|
| 당겨서 새로고침 · 별점 요청(5·20·60번째 실행) · 바로가기/위젯/링크로 이동 | `ios/App/App/CapacitorView.swift` |
| 홈 화면 아이콘 꾹 누르기 바로가기 (관심단지·내 주변 단지·단지 검색·주요거래) | `Info.plist` 의 `UIApplicationShortcutItems`, `SceneDelegate.swift` |
| 내 주변 단지 (위치) | 사이트 `nearby.html` + `@capacitor/geolocation` |
| 햅틱 · 위젯에 관심지역 넘기기 | 사이트 `static/search.js` 끝부분 (앱 안에서만 동작) |
| 홈 화면 위젯 | `ios/NdpWidget/NdpWidget.swift` (아래 순서로 한 번 추가) |

### 위젯 추가 (처음 한 번, Xcode)

1. Xcode 메뉴 File → New → **Target…** → **Widget Extension** → Next
2. Product Name: `NdpWidget` · **Include Live Activity / Include Configuration App Intent 둘 다 체크 해제** → Finish → "Activate" 누르기
3. 왼쪽에 생긴 `NdpWidget` 폴더의 `NdpWidget.swift` 내용을 전부 지우고, 이 저장소 `app/ios/NdpWidget/NdpWidget.swift` 내용으로 바꾸기
   (같이 생긴 `NdpWidgetBundle.swift` 는 삭제 — Move to Trash)
4. `App` 타깃 → Signing & Capabilities → **+ Capability → App Groups** → `group.com.nextdoorprice.app` 체크
5. `NdpWidget` 타깃 → Signing & Capabilities → Team 선택 → **+ Capability → App Groups** → `group.com.nextdoorprice.app` 체크
6. `NdpWidget` 타깃 → General → Minimum Deployments 를 **iOS 17.0** 으로 (위젯 편집에 App Intent 사용 — 앱 자체는 iOS 16 그대로)
7. ▶ 실행 → 아이폰 홈 화면 길게 누르기 → 왼쪽 위 + → "옆집얼마" 위젯 추가

위젯 (홈 화면 작은·중간·큰 칸 + 잠금화면 한 줄·직사각형·원), 화~토 오전 7:10 · 8:00 · 9:00 자동으로 새로 불러옴 (그 외엔 위젯 오른쪽 위 ↻ 새로고침 · 앱 열 때)
- 위젯 편집(길게 누르기)에서 **보여줄 목록**: 관심단지 / 관심지역, **지역**: 앱에서 정한 관심지역 또는 시도 직접 선택
- 관심단지: 앱 관심단지 목록 위에서부터 작은 칸 3 · 중간 칸 6 · 큰 칸 14곳 — 최근 매매가 · 직전 같은 평형 대비 ▲▼ · 거래일, 오늘 새 거래면 초록 점
- 관심지역: 그 시도의 최근 공개일 매매를 높은 가격순 (`major/{시도}.json`) — 단지명 · 가격 · 평형
- 제목 옆 날짜 `관심단지 (26.12.12)` = 보이는 가장 최근 거래일
- 잠금화면: 한 줄·직사각형 = 관심단지 첫 단지 최근 거래, 원 = 오늘 새 거래가 있는 관심단지 수
- 관심단지·관심지역은 사이트(static/search.js)가 앱 안에서 `WidgetBridge.set({fav, region, regionDir})` 로 App Group 에 넣음

### 링크를 앱으로 열기 (승인 후)

`App.entitlements` 에 `applinks:nextdoorprice.com` 을 넣어 두었어요. 애플 승인 후 팀 ID 를 알려 주시면 사이트에 확인 파일(`/.well-known/apple-app-site-association`)을 올려 마무리해요.

## Apple로 로그인 설정 (처음 한 번)

앱에 카카오 로그인이 있어서 애플 규정(4.8)상 **Apple로 로그인**도 있어야 해요. 사이트와 앱 모두 웹 방식으로 같은 버튼을 써요(Xcode 설정 불필요). 키 4개가 GitHub Secrets 에 들어가면 버튼이 자동으로 보여요.

[developer.apple.com](https://developer.apple.com/account) → Certificates, Identifiers & Profiles 에서:

1. **Identifiers → App IDs → `com.nextdoorprice.app`** → Capabilities 에서 **Sign In with Apple** 체크 → Save
2. **Identifiers → `+` → Services IDs** → Description `옆집얼마 웹 로그인`, Identifier `com.nextdoorprice.web` → Continue → Register
3. 방금 만든 `com.nextdoorprice.web` 열기 → **Sign In with Apple** 체크 → Configure
   - Primary App ID: `com.nextdoorprice.app`
   - Domains and Subdomains: `nextdoorprice-push.newreds22.workers.dev`
   - Return URLs: `https://nextdoorprice-push.newreds22.workers.dev/auth/apple/cb`
   - Next → Done → Continue → Save
4. **Keys → `+`** → Key Name `옆집얼마 로그인` → **Sign In with Apple** 체크 → Configure → Primary App ID `com.nextdoorprice.app` → Save → Continue → Register → **Download** (`AuthKey_XXXXXXXXXX.p8`, 한 번만 받을 수 있어요) · 화면의 **Key ID** 적어두기
5. 오른쪽 위 계정 이름 아래 **Team ID** (10자리) 적어두기

GitHub 저장소 → Settings → Secrets and variables → Actions → New repository secret 으로 4개 넣기 (채팅에 붙여넣지 말기):

| 이름 | 값 |
|---|---|
| `APPLE_SERVICES_ID` | `com.nextdoorprice.web` |
| `APPLE_TEAM_ID` | Team ID (10자리) |
| `APPLE_KEY_ID` | Key ID (10자리) |
| `APPLE_PRIVATE_KEY` | `.p8` 파일을 텍스트 편집기로 열어 `-----BEGIN PRIVATE KEY-----` 부터 `-----END PRIVATE KEY-----` 까지 전부 |

넣은 뒤 Actions → **Push** 워크플로를 Run workflow 로 한 번 돌리면 알림 서버에 키가 들어가고, 메뉴·관심단지 저장 창에 **Apple로 로그인** 버튼이 생겨요.

계정 삭제: 메뉴의 로그인 영역 **계정 삭제**(또는 개인정보처리방침의 저장 정보 삭제)를 누르면 저장된 관심단지·조건을 지우고, Apple 로그인이었으면 애플에 연결 해제(토큰 폐기)까지 요청해요.

## 앱스토어에 올리기

1. Xcode 위쪽 기기 선택 → **Any iOS Device (arm64)**
2. 메뉴 Product → **Archive**
3. 끝나면 뜨는 Organizer 창 → **Distribute App** → App Store Connect → Upload
4. 30분쯤 뒤 App Store Connect → TestFlight 에서 아이폰으로 먼저 확인 → 심사 제출

버전을 올릴 때는 Xcode `App` → General → Version(예: 1.0.1) 과 Build(1 → 2) 를 올려요.

## 파일

| 파일 | 내용 |
|---|---|
| `capacitor.config.json` | 앱 ID·이름, 띄울 주소, 앱 안에서 열 도메인(카카오 로그인 등) |
| `www/offline.html` | 인터넷이 끊겼을 때 보이는 화면 |
| `ios/` | Xcode 프로젝트 (아이콘: `ios/App/App/Assets.xcassets/AppIcon.appiconset`) |
| `../static/search.js` 끝부분 | 앱 안에서만: 바깥 링크(네이버 부동산·지도)를 앱 안 브라우저 창으로 열기 |

키·비밀번호는 이 폴더에 넣지 않아요 (공개 저장소). 애플 로그인·푸시 키는 GitHub Secrets / Cloudflare 에만 둬요.

## 안드로이드 (구글 플레이)

`android/` — iOS 와 같은 방식(사이트를 띄움). 맥·안드로이드 스튜디오 없이 GitHub Actions 로 빌드해요.

| 항목 | 값 |
|---|---|
| 패키지 이름 | `com.nextdoorprice.app` |
| 최소 안드로이드 | 8.0 (API 26) |
| 알림 | Firebase (FCM) — 앱 빌드에 `google-services.json`, 알림 서버에 서비스 계정 키 |

### 업로드 키 (처음 한 번)

GitHub 저장소 → Settings → Secrets and variables → Actions 에 3개: `ANDROID_KEYSTORE`(키 파일 base64) · `ANDROID_KEYSTORE_PASS` · `ANDROID_KEY_ALIAS`. 키는 저장소에 넣지 않아요. 잃어버려도 플레이 콘솔(앱 서명 → 업로드 키 재설정)에서 바꿀 수 있어요.

### 알림 (Firebase, 처음 한 번)

1. [Firebase 콘솔](https://console.firebase.google.com) → 프로젝트 만들기 (이름 예: `nextdoorprice`, 애널리틱스 꺼도 됨)
2. 프로젝트 개요 → **Android 앱 추가** → 패키지 이름 `com.nextdoorprice.app` → 앱 등록 → **google-services.json 다운로드**
3. 프로젝트 설정(톱니) → **서비스 계정** → **새 비공개 키 생성** → JSON 파일 다운로드
4. GitHub Secrets 에 2개 (파일을 텍스트 편집기로 열어 내용 전체를 붙여넣기, 채팅에는 붙여넣지 말기):
   - `ANDROID_GOOGLE_SERVICES` ← google-services.json 내용
   - `FCM_SERVICE_ACCOUNT` ← 서비스 계정 JSON 내용
5. Actions → **PUSH** Run workflow (알림 서버에 키 넣기) → Actions → **ANDROID** Run workflow (알림 들어간 앱 빌드)

앱이 알림을 쓸 수 있는 빌드인지는 사용자 에이전트 `ndp-fcm` 으로 사이트가 판단해요 (`capacitor.config.json` `android.appendUserAgent`, google-services.json 없이 빌드하면 자동으로 빠짐).

### 빌드해서 올리기

1. Actions → **ANDROID** → Run workflow (버전 이름 예: `1.0`) → 약 5분
2. 끝난 실행 화면 아래 **Artifacts** 에서 `.aab` 받기 (zip 풀기)
3. 플레이 콘솔 → 테스트 → 비공개 테스트(또는 내부 테스트) → 새 버전 만들기 → `.aab` 올리기

버전 코드는 실행 번호로 자동으로 올라가요. 앱 화면은 사이트라서 사이트 배포만으로 바뀌고, 앱 자체를 바꿀 때만 다시 빌드해요.
