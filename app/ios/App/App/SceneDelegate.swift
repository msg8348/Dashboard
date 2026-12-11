import UIKit

// SwiftUI owns the window. URL delivery stays in App.swift's .onOpenURL.
// 여기서는 홈 화면 아이콘을 꾹 눌러 나오는 바로가기(Quick Actions)만 처리해요.
class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options connectionOptions: UIScene.ConnectionOptions) {
        if let item = connectionOptions.shortcutItem { route(item) }   // 앱이 꺼져 있다가 바로가기로 켜질 때
    }

    func windowScene(_ windowScene: UIWindowScene, performActionFor shortcutItem: UIApplicationShortcutItem, completionHandler: @escaping (Bool) -> Void) {
        route(shortcutItem)
        completionHandler(true)
    }

    private func route(_ item: UIApplicationShortcutItem) {
        if let path = item.userInfo?["path"] as? String { NdpRouter.open(path) }
    }
}
