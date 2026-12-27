import Foundation

/// Reads what macOS's own small programs print. What is not there is nothing, never a guess.
enum HealthReads {
    // MARK: programs

    struct Proc: Equatable { let pid: Int, cpu: Double, kb: Double, path: String }
    private static let row = Rule(#"\s*(\d+)\s+(\d+[.,]\d+)\s+(\d+)\s+(\S.*?)\s*"#)
    /// `ps -Awwxo pid=,pcpu=,rss=,comm=`
    static func procs(_ text: String) -> [Proc] {
        text.split(separator: "\n").compactMap { l in
            guard let m = row.full(String(l)), let pid = Int(m[1] ?? ""), let cpu = Double((m[2] ?? "").replacingOccurrences(of: ",", with: ".")), let kb = Double(m[3] ?? ""), let path = m[4] else { return nil }
            return Proc(pid: pid, cpu: cpu, kb: kb, path: path)
        }
    }
    private static let outer = Rule(#"^(/.*?/([^/]+)\.app)/"#), web = Rule(#"/com\.apple\.WebKit\.(?:WebContent|GPU|Networking)\b"#)
    static let pages = "web pages"
    /// The app a helper belongs to: "Google Chrome Helper (Renderer)" is Google Chrome. An app has a path, anything else has none.
    static func owner(_ path: String) -> (name: String, app: String?) {
        if web.has(path) { return (pages, nil) }
        if let m = outer.find(path), let app = m[1], let name = m[2] { return (name, app) }
        return (path.split(separator: "/").last.map(String.init) ?? path, nil)
    }
    /// One app with all its helpers. `cpu` is in percent of one core.
    struct Load: Equatable { let name: String, app: String?, cpu: Double, kb: Double }
    static func loads(_ all: [Proc]) -> [Load] {
        var out: [String: Load] = [:]
        for p in all {
            let (name, app) = owner(p.path), key = app ?? name, was = out[key]
            out[key] = Load(name: name, app: app, cpu: (was?.cpu ?? 0) + p.cpu, kb: (was?.kb ?? 0) + p.kb)
        }
        return Array(out.values).sorted { ($0.cpu, $0.kb, $1.name) > ($1.cpu, $1.kb, $0.name) }
    }

    // MARK: memory

    private static let entry = Rule(#"([\w.]+)[:=] ?(.*)"#)
    /// `sysctl NAME NAME`
    static func sysctl(_ text: String) -> [String: String] {
        var out: [String: String] = [:]
        for l in text.split(separator: "\n") { if let m = entry.full(String(l)), let k = m[1], let v = m[2] { out[k] = v.trimmingCharacters(in: .whitespaces) } }
        return out
    }
    private static let page = Rule(#"page size of (\d+) bytes"#), count = Rule(#""?([^":]+)"?:\s+(\d+)\.?"#)
    /// `vm_stat`: the bytes in use, counted as Activity Monitor does.
    static func used(_ text: String) -> Double? {
        guard let size = page.find(text)?[1].flatMap(Double.init) else { return nil }
        var n: [String: Double] = [:]
        for l in text.split(separator: "\n") { if let m = count.full(String(l)), let k = m[1], let v = m[2].flatMap(Double.init) { n[k] = v } }
        guard let own = n["Anonymous pages"], let wired = n["Pages wired down"], let packed = n["Pages occupied by compressor"] else { return nil }
        return size * (max(0, own - (n["Pages purgeable"] ?? 0)) + wired + packed)
    }
    private static let boot = Rule(#"\bsec = (\d+)"#)
    static func booted(_ value: String?) -> Date? { value.flatMap { boot.find($0)?[1] }.flatMap(Double.init).map { Date(timeIntervalSince1970: $0) } }

    // MARK: battery and disk

    struct Battery: Equatable { var percent: Int, state: String, minutes: Int?, plugged: Bool }
    private static let cell = Rule(#"-InternalBattery-\d+[^\n]*?\t?\s*(\d+)%; ?([^;\n]+?)(?:;([^\n]*))?(?=\n|$)"#), left = Rule(#"(\d+):(\d\d) remaining"#)
    /// `pmset -g batt`
    static func battery(_ text: String) -> Battery? {
        guard let m = cell.find(text), let n = Int(m[1] ?? ""), let state = m[2] else { return nil }
        let t = left.find(m[3] ?? ""), min = t.flatMap { t in Int(t[1] ?? "").flatMap { h in Int(t[2] ?? "").map { 60 * h + $0 } } }
        return Battery(percent: n, state: state.replacingOccurrences(of: " present: true", with: "").trimmingCharacters(in: .whitespaces), minutes: min == 0 ? nil : min, plugged: text.contains("'AC Power'"))
    }
    /// `system_profiler SPPowerDataType`, `SPHardwareDataType`: "Key: value", deeper or not.
    static func profile(_ text: String, _ key: String) -> String? {
        for l in text.split(separator: "\n") {
            let p = l.trimmingCharacters(in: .whitespaces)
            if p.hasPrefix(key + ": ") { return String(p.dropFirst(key.count + 2)).trimmingCharacters(in: .whitespaces) }
        }
        return nil
    }
    private static let space = Rule(#".*?\s+(\d+)\s+\d+\s+(-?\d+)\s+\d+%\s+/.*"#)
    /// `df -kP PATH`: all and free, in bytes
    static func disk(_ text: String) -> (all: Double, free: Double)? {
        for l in text.split(separator: "\n").dropFirst() {
            if let m = space.full(String(l)), let all = Double(m[1] ?? ""), let free = Double(m[2] ?? ""), all > 0 { return (all * 1024, max(0, free) * 1024) }
        }
        return nil
    }

    // MARK: network

    struct Card: Equatable { let name: String, up: Bool, address: String? }
    private static let inet = Rule(#"\n\s+inet (\d+\.\d+\.\d+\.\d+)"#), begins = Rule(#"^([a-z]+\d+): flags="#, .anchorsMatchLines)
    /// `ifconfig`
    static func cards(_ text: String) -> [Card] {
        let all = begins.all(text)
        return all.enumerated().map { i, m in
            let end = i + 1 < all.count ? all[i + 1].range.lowerBound : text.endIndex, block = String(text[m.range.lowerBound..<end])
            let a = inet.find(block)?[1]
            return Card(name: m[1] ?? "", up: !block.contains("status: inactive"), address: a.flatMap { $0.hasPrefix("169.254.") || $0.hasPrefix("127.") ? nil : $0 })
        }
    }
    private static let port = Rule(#"Hardware Port: ([^\n]+)\nDevice: (\w+)"#)
    /// `networksetup -listallhardwareports`: "en0" is "Wi-Fi"
    static func ports(_ text: String) -> [String: String] {
        port.all(text).reduce(into: [:]) { out, m in if let k = m[2], let v = m[1] { out[k] = v } }
    }
    static func isWifi(_ port: String) -> Bool { ["wi-fi", "airport"].contains(port.lowercased()) }
    private static let out = Rule(#"interface: (\w+)"#)
    /// `route -n get default`
    static func way(_ text: String) -> String? { out.find(text)?[1] }
    private static let ssid = Rule(#"\n\s*SSID : ([^\n]+)"#)
    enum Name: Equatable { case known(String), hidden }
    /// `ipconfig getsummary en0`
    static func network(_ text: String) -> Name {
        guard let n = ssid.find(text)?[1]?.trimmingCharacters(in: .whitespaces), !n.isEmpty, !n.hasPrefix("<") else { return .hidden }
        return .known(n)
    }
    enum Reach: Equatable { case works(Double?), door, names, none }
    /// curl of Apple's own test page, and how curl ended
    static func reach(_ code: Int, _ text: String) -> Reach {
        if code == 6 { return .names }
        guard code == 0, let last = text.split(separator: "\n").last?.split(separator: " "), last.count == 2, last[0] != "000" else { return .none }
        // Any other page than Apple's own came from somebody in between: a hotel, a train.
        return last[0] == "200" && text.contains("Success") ? .works(Double(last[1])) : .door
    }

    // MARK: printers

    struct Printer: Equatable { let queue: String, name: String, paused: Bool, busy: Bool, alerts: [String]; var jobs = 0 }
    private static let printer = Rule(#"^printer (\S+) (.*)$"#, .anchorsMatchLines), job = Rule(#"^(\S+)-\d+\s"#, .anchorsMatchLines)
    /// `lpstat -l -p` and `lpstat -o`
    static func printers(_ text: String, jobs: String) -> [Printer] {
        let all = printer.all(text), waiting = job.all(jobs).compactMap { $0[1] }
        return all.enumerated().map { i, m in
            let end = i + 1 < all.count ? all[i + 1].range.lowerBound : text.endIndex, block = String(text[m.range.lowerBound..<end])
            let queue = m[1] ?? "", rest = m[2] ?? "", name = profile(block, "Description") ?? ""
            return Printer(queue: queue, name: name.isEmpty ? queue.replacingOccurrences(of: "_", with: " ") : name, paused: rest.hasPrefix("disabled"), busy: rest.hasPrefix("now printing"),
                           alerts: (profile(block, "Alerts") ?? "").split(whereSeparator: { $0 == " " || $0 == "," }).map(String.init), jobs: waiting.filter { $0 == queue }.count)
        }
    }
    /// `lpstat -d`
    static func usual(_ text: String) -> String? { text.split(separator: "\n").compactMap { l in l.range(of: "system default destination: ").map { String(l[$0.upperBound...]) } }.first }
}
