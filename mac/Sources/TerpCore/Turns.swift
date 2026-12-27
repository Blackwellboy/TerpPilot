import Foundation

/// Speech alone can wait for a wake follow-up. Never save the request here:
/// reading the selection again could read a different document.
public struct WakeReplies {
    public typealias Line = (text: String, tongue: Tongue)
    private var call: Int?
    private var lines: [(text: String, tongue: Tongue, localOnly: Bool)] = []
    /// Keep a mixed batch in order on one local player. Withdrawing the
    /// protected line removes the restriction if nothing else requires it.
    public var localSpeechOnly: Bool { lines.contains { $0.localOnly } }
    public private(set) var last: UUID?
    public init() {}
    public var isEmpty: Bool { lines.isEmpty }
    public mutating func clear() { self = Self() }

    /// False means speak now. Later lines stay behind a deferred line.
    public mutating func hold(_ text: String, by tongue: Tongue, call: Int, listening: Bool, localOnly: Bool = false) -> Bool {
        if self.call != call { clear() }
        guard listening || !isEmpty else { return false }
        self.call = call
        if !text.isEmpty {
            lines.append((text, tongue, localOnly))
            last = UUID()
        }
        return true
    }
    /// A correction may replace only the answer to the last finished job.
    /// A follow-up can have a different answer, or none at all.
    public mutating func withdraw(_ receipt: UUID?) {
        guard let receipt, receipt == last else { return }
        _ = lines.popLast()
        last = nil
    }
    public mutating func take(call: Int, listening: Bool) -> [Line] {
        guard self.call == call else { clear(); return [] }
        guard !listening else { return [] }
        defer { clear() }
        return lines.map { ($0.text, $0.tongue) }
    }
}

/// What comes next. `of`: the run of a routine it belongs to. `after`: what had to happen first. `fix`: it corrects the request before.
/// `due`: nobody said it just now, its time has come.
public struct Turn: Equatable {
    /// A waiting task can still run after its call ends. Its answer belongs
    /// to the voice generation that accepted it, including in a routine.
    public struct Reply: Equatable {
        private let generation: UUID?
        private let enabled: Bool
        public init(_ generation: UUID? = nil, enabled: Bool = false) {
            self.generation = generation; self.enabled = enabled
        }

        /// An explicit read-aloud can override the preference, never Stop.
        public func token(current: UUID, explicit: Bool = false) -> UUID? {
            generation == current && (enabled || explicit) ? generation : nil
        }
    }

    public var goal: String, of: Int?, after: Watch?, fix: Slips.Fix?, due: Bool
    public var accepted: ContinuousClock.Instant?
    public let reply: Reply
    public init(goal: String, of: Int? = nil, after: Watch? = nil, fix: Slips.Fix? = nil, due: Bool = false, accepted: ContinuousClock.Instant? = nil, reply: Reply = Reply()) {
        self.goal = goal; self.of = of; self.after = after; self.fix = fix; self.due = due
        self.accepted = accepted; self.reply = reply
    }
    /// It stands by itself, and has nothing to do with the job that is running or with what is being said.
    public var alone: Bool { due || after != nil }

    public func expanded(_ goals: [String], run: Int) -> [Turn] {
        goals.enumerated().map { i, goal in
            Turn(goal: goal, of: run, due: alone, accepted: i == 0 ? accepted : nil, reply: reply)
        }
    }
}

/// The order in which requests are done, and what becomes of them when one does not work out.
public enum Turns {
    /// `writing`: somebody is dictating or in the middle of a sentence. Then nothing begins by itself, or their words would land in the window that it opens.
    public static func next(_ all: [Turn], writing: Bool) -> Int? { all.firstIndex { !writing || !$0.alone } }

    /// What still waits when a job has ended, and what is given up and has to be told. `chain`: the run of a routine that the job belonged to.
    public static func left(_ all: [Turn], _ status: Pilot.Status, chain: Int?, corrected: Bool) -> (waits: [Turn], lost: [String]) {
        if status == .stopped, !corrected { return ([], lost(all)) }
        var all = all
        if [.declined, .error, .ask].contains(status), !corrected { all.removeAll { !$0.alone } }
        // The steps of a routine build on each other, so nothing goes on after one that did not work.
        if let chain, ![.done, .answer].contains(status) { all.removeAll { $0.of == chain } }
        return (all, [])
    }
    /// Of those that are dropped, the ones that nobody would miss until it is too late.
    public static func lost(_ all: [Turn]) -> [String] { all.filter(\.due).map { "I did not do this, because you said stop: \($0.goal.cut(80))" } }
}
