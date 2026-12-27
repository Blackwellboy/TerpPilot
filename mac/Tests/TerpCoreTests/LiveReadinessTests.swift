import Testing
@testable import TerpCore

/// Deliver synthetic results. No call runs and no microphone is opened.
@Suite struct LiveReadinessTests {
    private func signedIn(_ state: inout LiveReadiness, planner: String = "claude") throws {
        state.check(for: planner)
        let account = try #require(state.request)
        state.receive(.yes, from: account)
    }

    private func probe(_ state: inout LiveReadiness) throws -> CodexCall {
        let call = state.beginProbe(for: "claude")
        return try #require(call)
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
        #expect(state.probe === current && !state.ready(for: "claude"))
        state.finish(current, connected: true)
        #expect(state.ready(for: "claude") && !state.ready(for: "chatgpt"))
        let retest = state.beginProbe(for: "claude")
        #expect(retest != nil && !state.ready(for: "claude"))
        state.finish(current, connected: true)
        #expect(!state.ready(for: "claude"))
        state.reset()
    }

    @Test func switchingAwayAndBackRejectsBothStaleCallbacks() throws {
        var state = LiveReadiness()
        try signedIn(&state)
        let old = try #require(state.request)
        let previous = try probe(&state)
        state.check(for: "chatgpt")
        state.check(for: "claude")
        state.receive(.yes, from: old)
        #expect(state.status == nil)
        let current = try #require(state.request)
        state.receive(.yes, from: current)
        state.finish(previous, connected: true)
        #expect(!state.ready(for: "claude"))
        let accepted = try probe(&state)
        state.finish(accepted, connected: true)
        state.finish(previous, connected: false)
        #expect(state.ready(for: "claude"))
        state.check(for: "claude", signIn: true)
        #expect(!state.ready(for: "claude") && state.status == nil)
    }

    @Test func leavingLiveCancelsThePendingTest() throws {
        var state = LiveReadiness()
        try signedIn(&state)
        let call = try probe(&state)
        state.reset()
        state.finish(call, connected: true)
        #expect(state.request == nil && state.probe == nil && !state.ready(for: "claude"))
    }

    @Test(arguments: [Doctor.Sign.no, .key, .unknown, .notNeeded])
    func onlyTheSelectedPlanCanStartATest(_ sign: Doctor.Sign) throws {
        var state = LiveReadiness()
        state.check(for: "chatgpt")
        let account = try #require(state.request)
        state.receive(sign, from: account)
        let denied = state.beginProbe(for: "chatgpt")
        #expect(denied == nil && !state.ready(for: "chatgpt"))
        try signedIn(&state, planner: "chatgpt")
        let stale = state.beginProbe(for: "claude")
        #expect(stale == nil)
    }
}
