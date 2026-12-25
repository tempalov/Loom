import Foundation
import LinuxPortal
import PlatformServices
import XCTest

final class ProxySmokeTests: XCTestCase {
    func testTheAppFollowsTheProxySettingsOfTheDesktop() throws {
        guard ProcessInfo.processInfo.environment["LOOM_PROXY_SMOKE"] == "1" else { throw XCTSkip("LOOM_PROXY_SMOKE is not set") }
        XCTAssertTrue(LinuxPlatform.install())
        let suite = "ProxySmokeTests-" + UUID().uuidString
        let settings = try XCTUnwrap(UserDefaults(suiteName: suite)), url = try XCTUnwrap(URL(string: "https://149.154.167.50"))
        defer { settings.removePersistentDomain(forName: suite) }
        let follower = SystemProxyFollower(service: Platform.current.systemProxy, network: Platform.current.network, url: url, settings: settings)
        let routes = Routes()
        let observation = follower.observe { routes.add($0.route) }
        defer { observation.cancel() }

        func set(_ arguments: String...) throws {
            let process = Process()
            process.executableURL = URL(fileURLWithPath: "/usr/bin/gsettings")
            process.arguments = arguments
            try process.run()
            process.waitUntilExit()
            XCTAssertEqual(process.terminationStatus, 0, arguments.joined(separator: " "))
        }
        func check(_ expected: SystemProxyRoute, _ step: String) {
            let start = Date()
            while routes.last != expected, Date().timeIntervalSince(start) < 10 { RunLoop.main.run(until: Date(timeIntervalSinceNow: 0.01)) }
            print("proxy smoke: \(step): \(routes.last) after \(Int(Date().timeIntervalSince(start) * 1000)) ms")
            XCTAssertEqual(routes.last, expected, step)
        }

        check(.direct, "no proxy")
        try set("set", "org.gnome.system.proxy.http", "host", "10.0.0.1")
        try set("set", "org.gnome.system.proxy.http", "port", "3128")
        try set("set", "org.gnome.system.proxy.https", "host", "10.0.0.1")
        try set("set", "org.gnome.system.proxy.https", "port", "3128")
        try set("set", "org.gnome.system.proxy", "mode", "manual")
        check(.http(SystemProxyEndpoint(host: "10.0.0.1", port: 3128)), "an HTTP proxy is turned on")
        try set("set", "org.gnome.system.proxy.socks", "host", "10.0.0.2")
        try set("set", "org.gnome.system.proxy.socks", "port", "1080")
        check(.socks5(SystemProxyEndpoint(host: "10.0.0.2", port: 1080)), "a SOCKS5 proxy is added")
        try set("reset-recursively", "org.gnome.system.proxy")
        check(.direct, "everything is reset")
    }

    private final class Routes: @unchecked Sendable {
        private let lock = NSLock()
        private var routes = [SystemProxyRoute.waiting]
        var last: SystemProxyRoute { lock.withLock { routes[routes.count - 1] } }
        func add(_ route: SystemProxyRoute) { lock.withLock { routes.append(route) } }
    }
}
