import SwiftUI
import Capacitor

@main
struct CapacitorApp: App {
    @UIApplicationDelegateAdaptor(AppDelegate.self) var appDelegate

    var body: some Scene {
        WindowGroup {
            CapacitorView()
                .ignoresSafeArea()
                .onOpenURL { url in
                    if NdpRouter.handle(url) { return }   // 위젯 (nextdoorprice://open?u=...)
                    SceneDelegateProxy.shared.handle(openURL: url)
                }
                .onContinueUserActivity(NSUserActivityTypeBrowsingWeb) { activity in
                    if let url = activity.webpageURL, NdpRouter.handle(url) { return }   // nextdoorprice.com 링크 → 앱에서 열기
                    SceneDelegateProxy.shared.handle(userActivity: activity)
                }
        }
    }
}
