import Foundation

/// One JSON line from a brain, or one step made here.
public struct Step: @unchecked Sendable, CustomStringConvertible {
    public let raw: [String: Any]
    /// Private return channel for an interactive count, never parsed or serialized.
    var folderTally: Locked<FolderCount?>?
    public init(_ raw: [String: Any]) { self.raw = raw }

    public static func parse(_ line: String) -> Step? {
        guard let d = line.data(using: .utf8), let o = try? JSONSerialization.jsonObject(with: d) as? [String: Any] else { return nil }
        return Step(o)
    }

    public var act: String { string("do") ?? "" }
    public var id: Int? { int("id") }
    public var say: String { string("say") ?? "" }

    public func string(_ k: String) -> String? {
        switch raw[k] {
        case let s as String: s
        case let n as NSNumber: n.stringValue
        default: nil
        }
    }
    public func int(_ k: String) -> Int? {
        if let n = raw[k] as? NSNumber { return CFGetTypeID(n) == CFBooleanGetTypeID() || n.doubleValue != n.doubleValue.rounded() || abs(n.doubleValue) > 1e9 ? nil : n.intValue }          // 1.9 is no control
        return (raw[k] as? String).flatMap { Int($0.trimmingCharacters(in: .whitespaces)) }
    }
    public func double(_ k: String) -> Double? { (raw[k] as? NSNumber)?.doubleValue ?? (raw[k] as? String).flatMap(Double.init) }
    public func bool(_ k: String) -> Bool { (raw[k] as? NSNumber)?.boolValue ?? false }
    public func strings(_ k: String) -> [String] { (raw[k] as? [Any])?.compactMap { $0 as? String } ?? string(k).map { [$0] } ?? [] }
    /// Only an explicit JSON object can request a tool's defaults with {}.
    public var mcpArguments: [String: Any]? {
        guard let args = raw["args"] as? [String: Any], JSONSerialization.isValidJSONObject(args) else { return nil }
        return args
    }

    public var description: String {
        (try? JSONSerialization.data(withJSONObject: raw, options: [.sortedKeys, .withoutEscapingSlashes])).flatMap { String(data: $0, encoding: .utf8) } ?? act
    }

    /// What it did, for the bar and the history.
    public func told(_ name: String?) -> String {
        let n = (name ?? "").flat.cut(48)
        switch act {
        case "click": return n.isEmpty ? "Pressed a control" : "Pressed \(n)"
        case "set": return "Wrote “\((string("value") ?? "").flat.cut(40))”" + (n.isEmpty ? "" : " in \(n)")
        case "type": return "Typed “\((string("text") ?? "").flat.cut(40))”"
        case "replace": return "Changed the selected text"
        case "watch": return "Watching"
        case "key": return "Pressed \(string("keys") ?? "a key")"
        case "menu": return "Chose \(strings("path").joined(separator: " › "))"
        case "point":
            let how = ["double": "Double-clicked", "right": "Right-clicked", "hover": "Pointed at", "press": "Held the mouse on"][string("how") ?? ""] ?? "Clicked"
            return how + " " + (string("on").map { $0.flat.cut(48) } ?? "a place")
        case "drag": return "Dragged" + (string("on").map { " " + $0.flat.cut(48) } ?? "")
        case "hold": return "Held \(string("keys") ?? "a key")"
        case "turn": return "Turned"
        case "wheel": return "Turned the wheel"
        case "wait": return "Waited"
        case "run": return "Ran “\((string("command") ?? "").flat.cut(48))”"
        case "scroll": return "Scrolled \(string("way") ?? "down")"
        case "open": return "Opened \(string("app") ?? n)"
        case "go": return "Went to \(URL(string: string("url") ?? "")?.host ?? "a page")"
        case "window": return n.isEmpty ? "Changed window" : "Switched to \(n)"
        case "mark": return n.isEmpty ? "Marked it" : "Marked \(n)"
        case "timer": return string("cancel") != nil ? "Cancelled the timer" : "Set a timer"
        case "remember": return "Remembered that"
        case "forget": return "Forgot that"
        case "private": return bool("list") ? "Looked up what is private" : bool("off") ? "Looks there again" : "Keeps out of it"
        case "routine": return "Saved the routine \(string("name") ?? "")"
        case "find": return "Looked for files"
        case "skill": return raw["name"] == nil ? "Searched local skills" : "Read a local skill"
        case "mcp": return "Used \(string("server") ?? "mcp").\(string("tool") ?? "")"
        case "undo": return "Took it back"
        case "pc":
            let a = string("act") ?? ""
            return a == "volume" ? "Volume \(int("to") ?? 0)" : a.capital
        default: return Knacks.of(act)?.told(self) ?? act.capital
        }
    }
}
