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
4. `App` 타깃 → Signing & Capabilities → **App Groups** 에 `group.com.nextdoorprice.app` 체크 되어 있는지 확인
5. `NdpWidget` 타깃 → Signing & Capabilities → Team 선택 → **+ Capability → App Groups** → `group.com.nextdoorprice.app` 체크
6. `NdpWidget` 타깃 → General → Minimum Deployments 를 **iOS 16.0** 으로
7. ▶ 실행 → 아이폰 홈 화면 길게 누르기 → 왼쪽 위 + → "옆집얼마" 위젯 추가

위젯은 관심지역(홈에서 별 표시한 지역)이 있으면 그 지역, 없으면 전국의 오늘 신규 매매·신고가를 보여 주고 1시간마다 새로 불러와요.

### 링크를 앱으로 열기 (승인 후)

`App.entitlements` 에 `applinks:nextdoorprice.com` 을 넣어 두었어요. 애플 승인 후 팀 ID 를 알려 주시면 사이트에 확인 파일(`/.well-known/apple-app-site-association`)을 올려 마무리해요.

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
