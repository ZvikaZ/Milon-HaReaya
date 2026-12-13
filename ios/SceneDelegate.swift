// The native part of the iPhone app (docs/plan-ios-app.md 3). ios/configure.mjs puts this file in place of the
// SceneDelegate.swift that Capacitor's template generates: one file, so the Xcode project needs no new source entry.
//
//  - SceneDelegate: the template's, forwarding every call to Capacitor's proxy as it does, and taking the phone's
//    search (Spotlight) results itself: Capacitor's proxy drops any user activity but a web page's.
//  - MainViewController: the web view, with the back swipe.
//  - MilonPlugin ("Milon" in the page): the book's entries in Spotlight, and the entry chosen there sent to the
//    page as the event "open" (site/src/native.ts onOpen).
import Capacitor
import CoreSpotlight
import UIKit
import UniformTypeIdentifiers

class SceneDelegate: UIResponder, UIWindowSceneDelegate {
    var window: UIWindow?

    func scene(_ scene: UIScene, willConnectTo session: UISceneSession, options connectionOptions: UIScene.ConnectionOptions) {
        guard let windowScene = scene as? UIWindowScene else { return }
        // a cold start from a Spotlight result: the activity comes here, before the page or the plugin exist
        for activity in connectionOptions.userActivities {
            MilonPlugin.take(activity)
        }
        #if DEBUG
        // the simulator test only (ios/sim_test.sh): simctl cannot send a user activity, so an entry is named by
        // `-milonOpen <id>` and goes the same way as a Spotlight result
        let args = ProcessInfo.processInfo.arguments
        if let i = args.firstIndex(of: "-milonOpen"), i + 1 < args.count {
            MilonPlugin.open(args[i + 1])
        }
        #endif

        window = UIWindow(windowScene: windowScene)
        window?.rootViewController = MainViewController()
        window?.makeKeyAndVisible()

        SceneDelegateProxy.shared.scene(scene, willConnectTo: session, options: connectionOptions)
    }

    func scene(_ scene: UIScene, openURLContexts URLContexts: Set<UIOpenURLContext>) {
        SceneDelegateProxy.shared.scene(scene, openURLContexts: URLContexts)
    }

    func scene(_ scene: UIScene, continue userActivity: NSUserActivity) {
        MilonPlugin.take(userActivity)
        SceneDelegateProxy.shared.scene(scene, continue: userActivity)
    }
}

class MainViewController: CAPBridgeViewController {
    override func capacitorDidLoad() {
        bridge?.registerPluginInstance(MilonPlugin())
        // a swipe from the screen's edge goes back, as the site's own back does (the site closes a sheet first)
        webView?.allowsBackForwardNavigationGestures = true
    }
}

@objc(MilonPlugin)
class MilonPlugin: CAPPlugin, CAPBridgedPlugin {
    let identifier = "MilonPlugin"
    let jsName = "Milon"
    let pluginMethods: [CAPPluginMethod] = []

    /// the loaded plugin, once the page's bridge has it
    static weak var current: MilonPlugin?
    /// an entry chosen before the plugin was loaded (a cold start)
    static var pending: String?

    /// A Spotlight result: its item's id is the entry's id.
    static func take(_ activity: NSUserActivity) {
        guard activity.activityType == CSSearchableItemActionType,
              let id = activity.userInfo?[CSSearchableItemActivityIdentifier] as? String else { return }
        open(id)
    }

    static func open(_ id: String) {
        DispatchQueue.main.async {
            if let p = current {
                p.send(id)
            } else {
                pending = id
            }
        }
    }

    /// retainUntilConsumed: a page whose listener is not there yet gets it when it listens
    private func send(_ id: String) {
        notifyListeners("open", data: ["id": id], retainUntilConsumed: true)
    }

    override func load() {
        MilonPlugin.current = self
        if let id = MilonPlugin.pending {
            MilonPlugin.pending = nil
            send(id)
        }
        DispatchQueue.global(qos: .utility).async { self.indexBook() }
    }

    // ---- the book in Spotlight: every entry with a headword, again only when the book inside the app changed ----

    private static let indexedKey = "milon.spotlight.built"
    private static let domain = "entries"

    private func indexBook() {
        guard let data = Bundle.main.resourceURL?.appendingPathComponent("public/data"),
              let tocBytes = try? Data(contentsOf: data.appendingPathComponent("toc.json")),
              let toc = try? JSONSerialization.jsonObject(with: tocBytes) as? [String: Any],
              let built = toc["built"] as? String else { return }
        if UserDefaults.standard.string(forKey: MilonPlugin.indexedKey) == built { return }
        guard let rowBytes = try? Data(contentsOf: data.appendingPathComponent("index/entries.json")),
              let rows = try? JSONSerialization.jsonObject(with: rowBytes) as? [[Any]] else { return }
        var titles: [Int: String] = [:]
        for s in (toc["sections"] as? [[String: Any]]) ?? [] {
            if let n = s["sec"] as? Int, let t = s["title"] as? String { titles[n] = t }
        }
        // entries.json's rows: [id, headword or null, chunk, section, snippet file]
        var items: [CSSearchableItem] = []
        for r in rows {
            guard r.count >= 4, let id = r[0] as? String, let hw = r[1] as? String, !hw.isEmpty else { continue }
            let attrs = CSSearchableItemAttributeSet(contentType: UTType.text)
            attrs.title = hw
            let sec = (r[3] as? Int).flatMap { titles[$0] } ?? ""
            attrs.contentDescription = sec.isEmpty ? "מילון הראיה" : "מילון הראיה · " + sec
            items.append(CSSearchableItem(uniqueIdentifier: id, domainIdentifier: MilonPlugin.domain, attributeSet: attrs))
        }
        print("MILON spotlight: indexing \(items.count) entries of \(built)")
        CSSearchableIndex.default().deleteSearchableItems(withDomainIdentifiers: [MilonPlugin.domain]) { error in
            if let error = error {
                print("MILON spotlight error: \(error.localizedDescription)")
                return
            }
            self.add(items, from: 0, built: built)
        }
    }

    /// 500 at a time; the book's stamp is kept only after the last batch, so a failure indexes again next time
    private func add(_ items: [CSSearchableItem], from: Int, built: String) {
        if from >= items.count {
            UserDefaults.standard.set(built, forKey: MilonPlugin.indexedKey)
            print("MILON spotlight: indexed \(items.count) of \(built)")
            return
        }
        let to = min(from + 500, items.count)
        CSSearchableIndex.default().indexSearchableItems(Array(items[from..<to])) { error in
            if let error = error {
                print("MILON spotlight error: \(error.localizedDescription)")
                return
            }
            self.add(items, from: to, built: built)
        }
    }
}
