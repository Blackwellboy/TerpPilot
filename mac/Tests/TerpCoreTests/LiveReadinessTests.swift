import Foundation
import Testing
@testable import TerpCore

/// Deliver synthetic results. No call runs and no microphone is opened.
@Suite @MainActor struct LiveReadinessTests {
    private func signedIn(_ state: inout LiveReadiness, planner: String = "claude") throws {
        state.check(for: planner)
        let account = try #require(state.request)
        state.receive(.yes, from: account)
    }

    private func probe(_ state: inout LiveReadiness, close: @escaping @MainActor () -> Void = {}) throws -> UUID {
        let attempt = state.beginProbe(for: "claude", close: close)
        return try #require(attempt)
    }

    @Test func aPlanSignInDoesNotProveVoiceAccess() throws {
        var state = LiveReadiness()
        try signedIn(&state)
        #expect(!state.ready(for: "claude"))
        let failed = try probe(&state)
        state.finish(failed, connected: false)
        #expect(state.passed == false && !state.ready(for: "claude"))
        try signedIn(&state)
        #expect(!state.ready(for: "claude"))
        let current = try probe(&state)
        state.finish(failed, connected: true)
        #expect(state.probe == current && !state.ready(for: "claude"))
        state.finish(current, connected: true)
        #expect(state.ready(for: "claude") && !state.ready(for: "chatgpt"))
        let retest = try probe(&state)
        #expect(retest != current && !state.ready(for: "claude"))
        state.finish(current, connected: true)
        #expect(!state.ready(for: "claude"))
        state.reset()
    }

    @Test func switchingAwayAndBackRejectsBothStaleCallbacks() throws {
        var state = LiveReadiness()
        try signedIn(&state)
        let old = try #require(state.request)
        var closed: [String] = []
        let previous = try probe(&state) { closed.append("previous") }
        state.check(for: "chatgpt")
        state.check(for: "claude")
        #expect(closed == ["previous"])
        state.receive(.yes, from: old)
        #expect(state.status == nil)
        let current = try #require(state.request)
        state.receive(.yes, from: current)
        state.finish(previous, connected: true)
        #expect(!state.ready(for: "claude"))
        let accepted = try probe(&state) { closed.append("current") }
        state.finish(previous, connected: true)
        #expect(closed == ["previous"] && state.probe == accepted)
        state.finish(accepted, connected: true)
        state.finish(previous, connected: false)
        #expect(state.ready(for: "claude"))
        state.check(for: "claude", signIn: true)
        #expect(!state.ready(for: "claude") && state.status == nil)
        #expect(closed == ["previous", "current"])
    }

    @Test func leavingLiveCancelsThePendingTest() throws {
        var state = LiveReadiness()
        try signedIn(&state)
        var closed = 0
        let call = try probe(&state) { closed += 1 }
        state.reset()
        #expect(closed == 1)
        state.finish(call, connected: true)
        state.reset()
        #expect(closed == 1)
        #expect(state.request == nil && state.probe == nil && !state.ready(for: "claude"))
    }

    @Test func checkingTheSameAccountAgainClosesOnlyTheOldProbe() throws {
        var state = LiveReadiness()
        try signedIn(&state)
        var closed: [Int] = []
        let first = try probe(&state) { closed.append(1) }
        try signedIn(&state)
        #expect(closed == [1] && !state.ready(for: "claude"))
        let second = try probe(&state) { closed.append(2) }
        let duplicate = state.beginProbe(for: "claude") { closed.append(3) }
        #expect(duplicate == nil)
        state.finish(first, connected: true)
        #expect(closed == [1] && state.probe == second)
        state.finish(second, connected: false)
        state.finish(first, connected: true)
        #expect(closed == [1, 2] && state.passed == false && !state.ready(for: "claude"))
    }

    @Test(arguments: [Doctor.Sign.no, .key, .unknown, .notNeeded])
    func onlyTheSelectedPlanCanStartATest(_ sign: Doctor.Sign) throws {
        var state = LiveReadiness()
        state.check(for: "chatgpt")
        let account = try #require(state.request)
        state.receive(sign, from: account)
        let denied = state.beginProbe(for: "chatgpt") {}
        #expect(denied == nil && !state.ready(for: "chatgpt"))
        try signedIn(&state, planner: "chatgpt")
        let stale = state.beginProbe(for: "claude") {}
        #expect(stale == nil)
    }
}
