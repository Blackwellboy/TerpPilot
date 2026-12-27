import AppKit
import TerpCore

/// Waits for "Hey Terp" while that is switched on, with ears of its own that hear on this Mac only. It writes nothing down and passes on nothing but a request that follows the phrase.
@MainActor final class Waker {
    var news: (WakeTurn.Event) -> Void = { _ in }
    /// The microphone is open for it, or not any more.
    var changed: (Bool) -> Void = { _ in }

    private let sieve = WakeSieve(), ears: Ears
    private var turn = WakeTurn(), on = false, quiet = false, round = 0, again = Date.distantPast, asked = Date.distantPast

    /// What the user speaks, so that the request behind the phrase is written down in it.
    var tongue: Tongue { get { ears.tongue } set { if newValue != ears.tongue { ears.tongue = newValue; close() } } }          // it opens again by itself
    /// Other ears that are still closing. The microphone is open for one of the two only.
    var before: Task<Void, Never>?
    private var closing: Task<Void, Never>?

    init() {
        ears = Ears(sieve: sieve)
        ears.heard = { [weak self] t, age in Task { @MainActor in if let self, self.on, !self.quiet, age == self.ears.age { self.got(self.turn.heard(t, at: Self.now)) } } }
        ears.broke = { [weak self] _ in self?.close(); self?.again = Date().addingTimeInterval(20) }
    }
    private static var now: Double { ProcessInfo.processInfo.systemUptime }
    var called: Bool { turn.called }

    /// Asked at every tick. `hush`: Terp speaks, so its own voice is not listened to.
    func look(want: Bool, hush: Bool) {
        if want, !on, Date() < again { return }
        var want = want
        if want, !on || Date().timeIntervalSince(asked) > 2 { asked = Date(); want = !Self.away }
        guard want else { close(); return }
        if !on { open() }
        if hush != quiet { quiet = hush; ears.muted = hush; if hush { forget() } }
        if on, !quiet { got(turn.tick(at: Self.now, voice: sieve.voice)) }
    }

    /// Locked, or another user is at the screen. The notifications say so too, but not to an app that started later.
    private static var away: Bool {
        guard let s = CGSessionCopyCurrentDictionary() as? [String: Any] else { return true }
        return s["CGSSessionScreenIsLocked"] as? Bool == true || s["kCGSSessionOnConsoleKey"] as? Bool == false
    }

    private func open() {
        on = true; round += 1; quiet = false; ears.muted = false; turn = WakeTurn(); sieve.rest()
        let mine = round, start = ears.open(after: before, hints: [Wake.phrase])
        Task {
            let got = await start.value
            guard mine == self.round else { return }
            if case .success = got { self.changed(true) } else { self.on = false; self.again = Date().addingTimeInterval(30) }          // no microphone right now. It tries again by itself
        }
    }
    @discardableResult func close() -> Task<Void, Never>? {
        guard on else { return closing }
        on = false; round += 1
        let was = turn.called
        turn = WakeTurn(); sieve.rest(); changed(false)
        if was { news(.gaveUp) }
        closing = ears.close()
        return closing
    }
    private func forget() { if turn.called { news(.gaveUp) }; turn = WakeTurn(); sieve.rest(); ears.cut(tell: false) }

    private func got(_ e: WakeTurn.Event) {
        switch e {
        case .none: return
        case .woke: sieve.call()
        case .waits: break
        case .request, .gaveUp, .forget: ears.cut(tell: false); if e != .forget { sieve.rest() }
        }
        news(e)
    }
}
