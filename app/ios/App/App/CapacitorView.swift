import SwiftUI
import UIKit
import Capacitor
import StoreKit
import WidgetKit
import WebKit
import AuthenticationServices

public struct CapacitorView: UIViewControllerRepresentable {
    public func makeUIViewController(context: Context) -> CAPBridgeViewController {
        MainViewController()
    }

    public func updateUIViewController(_ vc: CAPBridgeViewController, context: Context) {}
}

// MARK: - 앱 안 이동 (아이콘 바로가기 · 위젯 · 링크) → 웹뷰에서 그 주소 열기

enum NdpRouter {
    static let site = "https://nextdoorprice.com/"
    static let note = Notification.Name("ndpOpen")
    static var pending: URL?

    /// path: "fav.html" 같은 사이트 안 경로, 또는 nextdoorprice.com 전체 주소
    static func open(_ path: String) {
        let url: URL?
        if path.hasPrefix("https://") {
            url = URL(string: path)
        } else {
            url = URL(string: site + path.trimmingCharacters(in: CharacterSet(charactersIn: "/")))
        }
        guard let u = url, let host = u.host, host == "nextdoorprice.com" || host.hasSuffix(".nextdoorprice.com") else { return }
        pending = u
        NotificationCenter.default.post(name: note, object: nil)
    }

    /// nextdoorprice://open?u=fav.html (위젯) · https://nextdoorprice.com/... (유니버설 링크)
    static func handle(_ url: URL) -> Bool {
        if url.scheme == "nextdoorprice" {
            let u = URLComponents(url: url, resolvingAgainstBaseURL: false)?.queryItems?.first { $0.name == "u" }?.value ?? ""
            open(u)
            return true
        }
        if url.scheme == "https", let host = url.host, host == "nextdoorprice.com" || host == "www.nextdoorprice.com" {
            open(url.absoluteString)
            return true
        }
        return false
    }
}

// MARK: - 메인 화면: 당겨서 새로고침 · 바로가기 이동 · 별점 요청 · 위젯 연결 플러그인

class MainViewController: CAPBridgeViewController {
    private let refresher = UIRefreshControl()
    private let houses = HouseRefreshView()   // 기본 뱅글뱅글 대신 옆집얼마 집 두 채
    private let topCover = UIView()           // 상태바 영역 덮개: 스크롤한 내용이 시계·배터리 뒤로 비치지 않게
    private let bottomCover = UIView()        // 아래 홈 표시줄 칸: 기본은 투명 · 지도 페이지처럼 아래 카드가 붙는 화면은 카드 색으로 (JS: AppUI.setBottom)
    private var loadingObs: NSKeyValueObservation?
    private var offsetObs: NSKeyValueObservation?
    private static let bgLight = UIColor(red: 0xee / 255.0, green: 0xf1 / 255.0, blue: 0xf4 / 255.0, alpha: 1)
    private static let bgDark = UIColor(red: 0x0e / 255.0, green: 0x13 / 255.0, blue: 0x1c / 255.0, alpha: 1)
    private var navGuard: NavGuard?

    override func capacitorDidLoad() {
        bridge?.registerPluginInstance(WidgetBridgePlugin())
        bridge?.registerPluginInstance(AppleLoginPlugin())
        bridge?.registerPluginInstance(AppUIPlugin())
        guard let wv = webView else { return }
        if let inner = wv.navigationDelegate {   // 사용자가 멈춘 로딩(새로고침 연타·뒤로 스와이프 등)은 '인터넷 연결 안 됨' 화면으로 보내지 않음
            navGuard = NavGuard(inner)
            wv.navigationDelegate = navGuard
        }
        refresher.addTarget(self, action: #selector(pullRefresh), for: .valueChanged)
        wv.scrollView.refreshControl = refresher
        wv.scrollView.bounces = true
        refresher.tintColor = .clear
        houses.translatesAutoresizingMaskIntoConstraints = false
        refresher.addSubview(houses)
        NSLayoutConstraint.activate([
            houses.centerXAnchor.constraint(equalTo: refresher.centerXAnchor),
            houses.centerYAnchor.constraint(equalTo: refresher.centerYAnchor),
            houses.widthAnchor.constraint(equalToConstant: 42),
            houses.heightAnchor.constraint(equalToConstant: 31)
        ])
        offsetObs = wv.scrollView.observe(\.contentOffset, options: [.new]) { [weak self] sv, _ in
            guard let self = self, !self.refresher.isRefreshing else { return }
            let pull = -(sv.contentOffset.y + sv.adjustedContentInset.top)
            self.houses.setProgress(min(max(pull / 80, 0), 1))
        }
        topCover.isUserInteractionEnabled = false
        topCover.backgroundColor = Self.bgLight
        topCover.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(topCover)
        NSLayoutConstraint.activate([
            topCover.topAnchor.constraint(equalTo: view.topAnchor),
            topCover.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            topCover.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            topCover.bottomAnchor.constraint(equalTo: view.safeAreaLayoutGuide.topAnchor)
        ])
        bottomCover.isUserInteractionEnabled = false
        bottomCover.backgroundColor = .clear
        bottomCover.translatesAutoresizingMaskIntoConstraints = false
        view.addSubview(bottomCover)
        NSLayoutConstraint.activate([
            bottomCover.topAnchor.constraint(equalTo: view.safeAreaLayoutGuide.bottomAnchor),
            bottomCover.leadingAnchor.constraint(equalTo: view.leadingAnchor),
            bottomCover.trailingAnchor.constraint(equalTo: view.trailingAnchor),
            bottomCover.bottomAnchor.constraint(equalTo: view.bottomAnchor)
        ])
        wv.allowsBackForwardNavigationGestures = true   // 화면 왼쪽 끝에서 밀면 뒤로 · 오른쪽 끝에서 밀면 앞으로 (사파리처럼)
        loadingObs = wv.observe(\.isLoading, options: [.new]) { [weak self] w, _ in
            if !w.isLoading { DispatchQueue.main.async { self?.endRefresh(); self?.syncWidget() } }
        }
        // 위젯: 앱을 나갈 때도 관심단지·관심지역을 위젯 저장소로 (사이트 JS 와 별개로 앱이 직접 읽음)
        NotificationCenter.default.addObserver(self, selector: #selector(syncWidget), name: UIApplication.willResignActiveNotification, object: nil)
        NotificationCenter.default.addObserver(self, selector: #selector(openPending), name: NdpRouter.note, object: nil)
        if NdpRouter.pending != nil {
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.3) { [weak self] in self?.openPending() }
        }
    }

    /// 웹뷰 localStorage 의 관심단지(ndp_fav)·관심지역을 App Group 에 저장 → 위젯 다시 그림 (바뀐 경우만)
    @objc func syncWidget() {
        let js = "JSON.stringify({f:localStorage.getItem('ndp_fav')||'[]',r:localStorage.getItem('ndp_region_fav')||'',d:localStorage.getItem('ndp_region_fav_dir')||''})"
        webView?.evaluateJavaScript(js) { v, _ in
            guard let s = v as? String, let o = (try? JSONSerialization.jsonObject(with: Data(s.utf8))) as? [String: String],
                  let g = UserDefaults(suiteName: WidgetBridgePlugin.group) else { return }
            let fav = o["f"] ?? "[]", region = o["r"] ?? "", dir = o["d"] ?? ""
            if g.string(forKey: "fav") == fav && g.string(forKey: "region") == region && g.string(forKey: "regionDir") == dir { return }
            g.set(fav, forKey: "fav"); g.set(region, forKey: "region"); g.set(dir, forKey: "regionDir")
            WidgetCenter.shared.reloadAllTimelines()
        }
    }

    @objc private func pullRefresh() {
        UIImpactFeedbackGenerator(style: .light).impactOccurred()
        houses.setProgress(1)
        houses.startHop()
        webView?.reload()
        DispatchQueue.main.asyncAfter(deadline: .now() + 8) { [weak self] in self?.endRefresh() }   // 혹시 끝 신호를 못 받아도
    }

    /// 아래 홈 표시줄 칸 색 ('#rrggbb', 빈 값이면 투명 = 원래대로)
    func setBottom(_ hex: String) {
        var c = UIColor.clear
        let h = hex.hasPrefix("#") ? String(hex.dropFirst()) : hex
        if h.count == 6, let v = UInt32(h, radix: 16) {
            c = UIColor(red: CGFloat((v >> 16) & 0xff) / 255, green: CGFloat((v >> 8) & 0xff) / 255, blue: CGFloat(v & 0xff) / 255, alpha: 1)
        }
        bottomCover.backgroundColor = c
    }

    private func endRefresh() {
        refresher.endRefreshing()
        houses.stopHop()
    }

    /// 사이트가 상태바 글자색을 바꿀 때(다크 모드) 덮개 색도 같이
    override var preferredStatusBarStyle: UIStatusBarStyle {
        let s = super.preferredStatusBarStyle
        topCover.backgroundColor = s == .lightContent ? Self.bgDark : Self.bgLight
        return s
    }

    @objc private func openPending() {
        guard let u = NdpRouter.pending, let wv = webView else { return }
        NdpRouter.pending = nil
        wv.load(URLRequest(url: u))
    }

    override func viewDidAppear(_ animated: Bool) {
        super.viewDidAppear(animated)
        askReviewIfDue()
    }

    /// 앱을 5번째·20번째·60번째 열었을 때만 애플 별점 창 요청 (애플이 1년에 최대 3번만 실제로 보여 줌)
    private func askReviewIfDue() {
        let d = UserDefaults.standard
        let n = d.integer(forKey: "ndp_open_count") + 1
        d.set(n, forKey: "ndp_open_count")
        guard [5, 20, 60].contains(n) else { return }
        DispatchQueue.main.asyncAfter(deadline: .now() + 4) { [weak self] in
            guard let scene = self?.view.window?.windowScene else { return }
            AppStore.requestReview(in: scene)
        }
    }
}

// MARK: - 당겨서 새로고침 아이콘: 사이트 로고의 집 두 채 (당기는 만큼 올라오고, 새로고침 중엔 번갈아 콩콩)

final class HouseRefreshView: UIView {
    private let left = CALayer(), right = CALayer()

    override init(frame: CGRect) {
        super.init(frame: frame)
        isUserInteractionEnabled = false
        // 로고 SVG (viewBox 60×44) 그대로: 남색 집 + 흰 창, 녹색 집 + 살구색 창
        left.addSublayer(Self.shape("M3 19 L17 5 L31 19 V41 H3 Z", fill: 0x2c3563, stroke: true))
        left.addSublayer(Self.rect(CGRect(x: 9, y: 22, width: 7, height: 7), fill: 0xffffff))
        right.addSublayer(Self.shape("M25 26 L40 12 L55 26 V41 H25 Z", fill: 0x5f9a86, stroke: true))
        right.addSublayer(Self.rect(CGRect(x: 36, y: 27, width: 8, height: 8), fill: 0xd7a77a))
        for l in [left, right] { layer.addSublayer(l) }
        setProgress(0)
    }
    required init?(coder: NSCoder) { fatalError() }

    override func layoutSubviews() {
        super.layoutSubviews()
        let k = bounds.width / 60
        CATransaction.begin(); CATransaction.setDisableActions(true)
        for l in [left, right] {
            l.bounds = CGRect(x: 0, y: 0, width: 60, height: 44)
            l.position = CGPoint(x: bounds.midX, y: bounds.midY)
            l.transform = CATransform3DMakeScale(k, k, 1)
        }
        CATransaction.commit()
    }

    /// p 0~1: 왼쪽 집이 먼저, 오른쪽 집이 뒤따라 아래에서 올라옴
    func setProgress(_ p: CGFloat) {
        CATransaction.begin(); CATransaction.setDisableActions(true)
        let a = min(max(p / 0.6, 0), 1), b = min(max((p - 0.3) / 0.7, 0), 1)
        left.opacity = Float(a); right.opacity = Float(b)
        left.sublayerTransform = CATransform3DMakeTranslation(0, (1 - a) * 14, 0)
        right.sublayerTransform = CATransform3DMakeTranslation(0, (1 - b) * 14, 0)
        CATransaction.commit()
    }

    func startHop() {
        for (l, delay) in [(left, 0.0), (right, 0.22)] {
            let h = CAKeyframeAnimation(keyPath: "sublayerTransform.translation.y")
            h.values = [0, -9, 0, 0]
            h.keyTimes = [0, 0.25, 0.5, 1]
            h.timingFunctions = [CAMediaTimingFunction(name: .easeOut), CAMediaTimingFunction(name: .easeIn), CAMediaTimingFunction(name: .linear)]
            h.duration = 0.9
            h.repeatCount = .infinity
            h.beginTime = CACurrentMediaTime() + delay
            l.add(h, forKey: "hop")
        }
    }

    func stopHop() {
        left.removeAnimation(forKey: "hop"); right.removeAnimation(forKey: "hop")
        setProgress(0)
    }

    private static func color(_ hex: Int) -> CGColor {
        UIColor(red: CGFloat((hex >> 16) & 255) / 255, green: CGFloat((hex >> 8) & 255) / 255, blue: CGFloat(hex & 255) / 255, alpha: 1).cgColor
    }
    private static func shape(_ d: String, fill: Int, stroke: Bool) -> CAShapeLayer {
        let path = UIBezierPath(), t = d.split(separator: " ")
        var i = 0, x: CGFloat = 0, y: CGFloat = 0
        while i < t.count {   // M x y / L x y / V y / H x / Z 만 쓰는 짧은 경로
            let c = t[i]
            if c.hasPrefix("M") || c.hasPrefix("L") {
                x = CGFloat(Double(c.dropFirst()) ?? 0); y = CGFloat(Double(t[i + 1]) ?? 0); i += 2
                if c.hasPrefix("M") { path.move(to: CGPoint(x: x, y: y)) } else { path.addLine(to: CGPoint(x: x, y: y)) }
            } else if c.hasPrefix("V") {
                y = CGFloat(Double(c.dropFirst()) ?? 0); i += 1; path.addLine(to: CGPoint(x: x, y: y))
            } else if c.hasPrefix("H") {
                x = CGFloat(Double(c.dropFirst()) ?? 0); i += 1; path.addLine(to: CGPoint(x: x, y: y))
            } else { path.close(); i += 1 }
        }
        let l = CAShapeLayer()
        l.path = path.cgPath
        l.fillColor = color(fill)
        if stroke { l.strokeColor = color(fill); l.lineWidth = 4; l.lineJoin = .round }
        return l
    }
    private static func rect(_ r: CGRect, fill: Int) -> CAShapeLayer {
        let l = CAShapeLayer()
        l.path = UIBezierPath(roundedRect: r, cornerRadius: 1.5).cgPath
        l.fillColor = color(fill)
        return l
    }
}

// MARK: - 위젯에 관심지역·관심단지 넘기기 (JS: Capacitor.registerPlugin('WidgetBridge').set({...}))

@objc(WidgetBridgePlugin)
public class WidgetBridgePlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "WidgetBridgePlugin"
    public let jsName = "WidgetBridge"
    public let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "set", returnType: CAPPluginReturnPromise)
    ]
    static let group = "group.com.nextdoorprice.app"

    @objc func set(_ call: CAPPluginCall) {
        guard let d = UserDefaults(suiteName: WidgetBridgePlugin.group) else { call.resolve(); return }
        d.set(call.getString("region") ?? "", forKey: "region")        // 관심지역 시도 코드 (없으면 없음)
        d.set(call.getString("regionDir") ?? "", forKey: "regionDir")  // 관심지역 시도 폴더 (busan 등)
        d.set(call.getString("fav") ?? "[]", forKey: "fav")            // 관심단지 [[이름, 위치, 주소]] JSON — 목록 순서 그대로
        WidgetCenter.shared.reloadAllTimelines()
        call.resolve()
    }
}

// MARK: - 화면 꾸밈 (JS: Capacitor.registerPlugin('AppUI').setBottom({ color: '#ffffff' }))

@objc(AppUIPlugin)
public class AppUIPlugin: CAPPlugin, CAPBridgedPlugin {
    public let identifier = "AppUIPlugin"
    public let jsName = "AppUI"
    public let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "setBottom", returnType: CAPPluginReturnPromise)
    ]

    @objc func setBottom(_ call: CAPPluginCall) {
        let hex = call.getString("color") ?? ""
        DispatchQueue.main.async { (self.bridge?.viewController as? MainViewController)?.setBottom(hex) }
        call.resolve()
    }
}

// MARK: - Apple로 로그인 (아이폰 기본 창 · Face ID) — JS: Capacitor.registerPlugin('AppleLogin').signIn() → { code }
// 이름·이메일은 요청하지 않음. code 는 알림 서버(/auth/apple/app)가 애플과 바꿔 로그인 처리

@objc(AppleLoginPlugin)
public class AppleLoginPlugin: CAPPlugin, CAPBridgedPlugin, ASAuthorizationControllerDelegate, ASAuthorizationControllerPresentationContextProviding {
    public let identifier = "AppleLoginPlugin"
    public let jsName = "AppleLogin"
    public let pluginMethods: [CAPPluginMethod] = [
        CAPPluginMethod(name: "signIn", returnType: CAPPluginReturnPromise)
    ]
    private var pending: CAPPluginCall?

    @objc func signIn(_ call: CAPPluginCall) {
        DispatchQueue.main.async {
            self.pending?.reject("cancel", "cancel")
            self.pending = call
            let req = ASAuthorizationAppleIDProvider().createRequest()
            req.requestedScopes = []
            let c = ASAuthorizationController(authorizationRequests: [req])
            c.delegate = self
            c.presentationContextProvider = self
            c.performRequests()
        }
    }

    public func presentationAnchor(for controller: ASAuthorizationController) -> ASPresentationAnchor {
        bridge?.webView?.window ?? ASPresentationAnchor()
    }

    public func authorizationController(controller: ASAuthorizationController, didCompleteWithAuthorization authorization: ASAuthorization) {
        guard let cred = authorization.credential as? ASAuthorizationAppleIDCredential,
              let d = cred.authorizationCode, let code = String(data: d, encoding: .utf8) else {
            pending?.reject("error", "nocode"); pending = nil; return
        }
        pending?.resolve(["code": code]); pending = nil
    }

    public func authorizationController(controller: ASAuthorizationController, didCompleteWithError error: Error) {
        let cancel = (error as? ASAuthorizationError)?.code == .canceled
        let ns = error as NSError   // 원인 구분용 오류 번호 (예: 1000 = 권한·Apple 계정 문제) → 화면의 (A1 E1000)
        pending?.reject(cancel ? "cancel" : "error", cancel ? "cancel" : "E\(ns.code)"); pending = nil
    }
}

// MARK: - 진짜 연결 실패일 때만 오프라인 화면 (취소·중단된 로딩은 무시)

final class NavGuard: NSObject, WKNavigationDelegate {
    private weak var inner: WKNavigationDelegate?
    init(_ inner: WKNavigationDelegate) { self.inner = inner }

    override func responds(to sel: Selector!) -> Bool {
        super.responds(to: sel) || (inner?.responds(to: sel) ?? false)
    }
    override func forwardingTarget(for sel: Selector!) -> Any? {
        (inner?.responds(to: sel) ?? false) ? inner : nil
    }

    /// 새 이동이 이전 로딩을 끊은 경우 (NSURLErrorCancelled -999, WebKit 102 'Frame load interrupted', 204 플러그인 처리)
    private static func interrupted(_ e: Error) -> Bool {
        let n = e as NSError
        if n.domain == NSURLErrorDomain { return n.code == NSURLErrorCancelled }
        return n.domain == "WebKitErrorDomain" && (n.code == 102 || n.code == 204)
    }

    /// 잠깐 끊긴 연결(앱 복귀 직후·와이파이↔LTE 전환·느린 응답)은 오프라인 화면 전에 조용히 다시 시도
    private static let transient: Set<Int> = [
        NSURLErrorTimedOut, NSURLErrorNetworkConnectionLost, NSURLErrorNotConnectedToInternet,
        NSURLErrorCannotConnectToHost, NSURLErrorCannotFindHost, NSURLErrorDNSLookupFailed,
        NSURLErrorSecureConnectionFailed, NSURLErrorDataNotAllowed, NSURLErrorInternationalRoamingOff
    ]
    private var retries = 0

    private func retried(_ w: WKWebView, _ e: Error) -> Bool {
        let n = e as NSError
        guard n.domain == NSURLErrorDomain, Self.transient.contains(n.code), retries < 3 else { return false }
        retries += 1
        let url = (n.userInfo[NSURLErrorFailingURLErrorKey] as? URL) ?? w.url
        let delay = Double(retries) * 1.2   // 1.2초 → 2.4초 → 3.6초
        DispatchQueue.main.asyncAfter(deadline: .now() + delay) { [weak w] in
            guard let w = w else { return }
            if let u = url, u.scheme == "https" { w.load(URLRequest(url: u)) } else { w.reload() }
        }
        return true
    }

    func webView(_ w: WKWebView, didFinish nav: WKNavigation!) {
        retries = 0
        inner?.webView?(w, didFinish: nav)
    }

    func webView(_ w: WKWebView, didFail nav: WKNavigation!, withError e: Error) {
        if Self.interrupted(e) || retried(w, e) { return }
        retries = 0
        inner?.webView?(w, didFail: nav, withError: e)
    }

    func webView(_ w: WKWebView, didFailProvisionalNavigation nav: WKNavigation!, withError e: Error) {
        if Self.interrupted(e) || retried(w, e) { return }
        retries = 0
        inner?.webView?(w, didFailProvisionalNavigation: nav, withError: e)
    }
}
