import Foundation

// What the windows show and let you change, without the windows.

/// An alarm, a reminder or a request for later, as a row.
public struct Planned: Identifiable, Equatable, Sendable {
    public let id: UUID, title: String, when: String, icon: String
    public init(id: UUID = UUID(), title: String, when: String, icon: String) { self.id = id; self.title = title; self.when = when; self.icon = icon }
}
extension AgendaKnack {
    /// The next one first.
    public static func shown(_ store: Store) -> [Planned] { AgendaKnack().rows(store) }
    func rows(_ store: Store) -> [Planned] {
        let t = now(), cal = calendar()
        return store.load(Self.file, PlanBook()).plans.sorted { $0.at < $1.at }.map { p in
            let what = p.what.hasPrefix("to ") ? String(p.what.dropFirst(3)) : p.what
            let icon = p.comesBack ? "repeat" : p.kind == .alarm ? "alarm" : p.kind == .reminder ? "bell" : "calendar"
            return Planned(id: p.id, title: what.isEmpty ? "Alarm" : what.capital, when: Self.moment(p, now: t, cal).capital, icon: icon)
        }
    }
    public static func cancel(_ id: UUID, _ store: Store) throws { try AgendaKnack().drop(id, store) }
}

/// Arrow up in a text box: what was asked before, one after the other. Arrow down comes back to what was being written.
public struct Recall: Sendable {
    private var at: Int?, draft = ""
    public init() {}
    public static func past(_ history: [Record]) -> [String] {
        var seen = Set<String>()
        return Array(history.map(\.goal.flat).filter { !$0.isEmpty && seen.insert($0.lowercased()).inserted }.prefix(50))
    }
    /// The text for the box, or nothing if there is no other one.
    public mutating func up(_ past: [String], now: String) -> String? {
        if let i = at, past.indices.contains(i), past[i] == now {
            guard i + 1 < past.count else { return nil }
            at = i + 1; return past[i + 1]
        }
        guard let first = past.first else { return nil }          // the first time, or it was changed since: that is a new text now
        draft = now; at = 0
        if first == now, past.count > 1 { at = 1; return past[1] }
        return first
    }
    public mutating func down(_ past: [String], now: String) -> String? {
        guard let i = at, past.indices.contains(i), past[i] == now else { at = nil; return nil }
        if i == 0 || i == 1 && past[0] == draft { at = nil; return draft }
        at = i - 1; return past[i - 1]
    }
}

extension Record {
    public var durationLabel: String {
        let value = timing?.elapsedMS ?? ms
        if value >= 60_000 { return "\(value / 60_000) min \(value / 1000 % 60) s" }
        return value < 100 ? "\(value) ms" : String(format: "%.1f s", Double(value) / 1000)
    }
    public var timingDetail: String? {
        guard let timing else { return nil }
        let calls = timing.modelCalls == 1 ? "1 model call" : "\(timing.modelCalls) model calls"
        return "\(durationLabel) total · \(calls) · \(timing.plannerCalls) for planning"
    }
    public func has(_ words: String) -> Bool { Seek.has(words, in: ([goal, say, app] + steps).joined(separator: " ")) }
    /// How it ended, for whoever does not see the colour.
    public var ended: String {
        switch status {
        case .done, .answer: "Done"
        case .ask: "Asked back"
        case .declined: "Not done, you said no"
        case .stopped: "Stopped"
        case .unproven: "Not sure that it worked"
        case .fail, .error: "Did not work"
        }
    }
    public func written(_ zone: TimeZone = .current) -> String {
        let f = DateFormatter(); f.locale = Locale(identifier: "en_US_POSIX"); f.timeZone = zone; f.dateFormat = "yyyy-MM-dd HH:mm"
        let did = steps.enumerated().map { "\($0 + 1). \($1)" }
        var lines = [f.string(from: at) + (app.isEmpty ? "" : ", " + app), "", "You: " + goal, "Terp: " + (say.isEmpty ? ended : say)]
        if let timingDetail { lines.append(timingDetail) }
        if !did.isEmpty { lines += [""] + did }
        return lines.joined(separator: "\n") + "\n"
    }
    /// A text file of its own. Nothing that is there is written over.
    public func save(in folder: URL) throws -> URL {
        let name = String(goal.capital.filter { $0.isLetter || $0.isNumber || $0 == " " || $0 == "-" }.prefix(60)).trimmingCharacters(in: .whitespaces), base = name.isEmpty ? "Request" : name
        for n in 1..<200 {
            let to = folder.appendingPathComponent(n == 1 ? base + ".txt" : "\(base) \(n).txt")
            if FileManager.default.fileExists(atPath: to.path) { continue }
            do { try Data(written().utf8).write(to: to, options: .withoutOverwriting) } catch { throw Trouble("I could not write the file in \(folder.lastPathComponent)") }
            return to
        }
        throw Trouble("there are too many files with that name in \(folder.lastPathComponent)")
    }
}
