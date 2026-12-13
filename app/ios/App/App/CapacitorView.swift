import SwiftUI
import UIKit
import Capacitor
import StoreKit
import WidgetKit
import WebKit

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
    private var loadingObs: NSKeyValueObservation?
    private var navGuard: NavGuard?

    override func capacitorDidLoad() {
        bridge?.registerPluginInstance(WidgetBridgePlugin())
        guard let wv = webView else { return }
        if let inner = wv.navigationDelegate {   // 사용자가 멈춘 로딩(새로고침 연타·뒤로 스와이프 등)은 '인터넷 연결 안 됨' 화면으로 보내지 않음
            navGuard = NavGuard(inner)
            wv.navigationDelegate = navGuard
        }
        refresher.addTarget(self, action: #selector(pullRefresh), for: .valueChanged)
        wv.scrollView.refreshControl = refresher
        wv.scrollView.bounces = true
        wv.allowsBackForwardNavigationGestures = true   // 화면 왼쪽 끝에서 밀면 뒤로 · 오른쪽 끝에서 밀면 앞으로 (사파리처럼)
        loadingObs = wv.observe(\.isLoading, options: [.new]) { [weak self] w, _ in
            if !w.isLoading { DispatchQueue.main.async { self?.refresher.endRefreshing() } }
        }
        NotificationCenter.default.addObserver(self, selector: #selector(openPending), name: NdpRouter.note, object: nil)
        if NdpRouter.pending != nil {
            DispatchQueue.main.asyncAfter(deadline: .now() + 0.3) { [weak self] in self?.openPending() }
        }
    }

    @objc private func pullRefresh() {
        UIImpactFeedbackGenerator(style: .light).impactOccurred()
        webView?.reload()
        DispatchQueue.main.asyncAfter(deadline: .now() + 8) { [weak self] in self?.refresher.endRefreshing() }   // 혹시 끝 신호를 못 받아도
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
        d.set(call.getString("region") ?? "", forKey: "region")        // 관심지역 시도 코드 (없으면 전국)
        d.set(call.getString("regionName") ?? "", forKey: "regionName")
        WidgetCenter.shared.reloadAllTimelines()
        call.resolve()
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

    func webView(_ w: WKWebView, didFail nav: WKNavigation!, withError e: Error) {
        if Self.interrupted(e) { return }
        inner?.webView?(w, didFail: nav, withError: e)
    }

    func webView(_ w: WKWebView, didFailProvisionalNavigation nav: WKNavigation!, withError e: Error) {
        if Self.interrupted(e) { return }
        inner?.webView?(w, didFailProvisionalNavigation: nav, withError: e)
    }
}
