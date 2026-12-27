import Foundation
import Testing
@testable import TerpCore

@Suite struct RequestTimingTests {
    @Test func countCallsNotStepsOrStreamedSentences() async {
        let (p, b) = pilot(Desk(Fake(form)), [#"{"do":"look"}"#, #"{"do":"think"}"#, "A message box. You can send it."])
        let answer = await p.run("what is this window for?")
        #expect(answer?.status == .answer && b.asked.count == 3)
        #expect(answer?.modelCalls == b.asked.count && answer?.plannerCalls == 2)
        let local = await p.run("open calculator", quick: true)
        #expect(local?.status == .done && b.asked.count == 3)
        #expect(local?.modelCalls == 0 && local?.plannerCalls == 0)
    }

    @Test func stopOnSecondThinkingPreventsTheNextDispatch() async {
        let (p, b) = pilot(Desk(Fake(form)), [#"{"do":"look"}"#, #"{"do":"answer","say":"Ready"}"#])
        var turns = 0
        p.emit = { [weak p] event in
            guard case .thinking = event else { return }
            turns += 1
            if turns == 2 { p?.halt() }
        }
        let stopped = await p.run("what is this window for?")
        #expect(turns == 2 && stopped?.status == .stopped)
        #expect(b.asked.count == 1 && stopped?.modelCalls == 1 && stopped?.plannerCalls == 1)
        let fresh = await p.run("what is this window for?")
        #expect(fresh?.say == "Ready" && b.asked.count == 2)
        #expect(fresh?.modelCalls == 1 && fresh?.plannerCalls == 1)
    }

    private final class Broken: Brain, @unchecked Sendable {
        let name = "test", room = 48_000, sees = false
        var interrupt: () -> Void = {}
        func ask(_ text: String, picture: Data?, onText: @escaping @Sendable (String) -> Void) async throws -> String {
            interrupt()
            throw Down("Could not finish")
        }
        func stop() {}
        func fresh() {}
    }

    @Test func setupFailureAndStopBeforeDispatchAreNotModelCalls() async {
        let b = Broken(), p = Pilot(desktop: Desk(Fake(form)), services: nil, planner: { throw Down("Unavailable") }, thinker: { _ in b })
        let goal = "what is this window for?"
        let unavailable = await p.run(goal)
        #expect(unavailable?.status == .error && unavailable?.modelCalls == 0)
        p.planner = { b }
        let failed = await p.run(goal)
        #expect(failed?.status == .error && failed?.modelCalls == 1 && failed?.plannerCalls == 1)
        b.interrupt = { [weak p] in p?.halt() }
        let stopped = await p.run(goal)
        #expect(stopped?.status == .stopped && stopped?.modelCalls == 1)
        p.arm(); p.halt()
        let cancelled = await p.run(goal, armed: true)
        #expect(cancelled?.status == .stopped && cancelled?.modelCalls == 0)
    }

    @Test func theReceiptIncludesQueueAndApprovalTimeButNoNewContent() async throws {
        let (p, b) = pilot(Desk(Fake(form)), [#"{"do":"set","id":1,"value":"Hi Ada"}"# + "\n" + #"{"do":"click","id":2}"#])
        let start = ContinuousClock.now
        let queue = [Turn(goal: "tell Ada hi and post it", accepted: start)]
        let turn = queue[try #require(Turns.next(queue, writing: false))]
        var answered: ContinuousClock.Instant?
        p.approve = { _ in answered = start.advanced(by: .milliseconds(63_250)); return false }
        let result = await p.run(turn.goal)
        let outcome = try #require(result)
        #expect(outcome.status == .declined && b.asked.count == 1)
        let timing = Record.Timing(outcome, since: try #require(turn.accepted), until: try #require(answered))
        #expect(timing.elapsedMS == 63_250 && timing.plannerCalls == 1 && timing.modelCalls == 1)
        var r = Record(goal: "Request", say: "Declined", status: outcome.status, steps: [], ms: 12, usedModel: true, app: "Notes")
        let old = try JSONEncoder().encode(r)
        let prior = try JSONDecoder().decode(Record.self, from: old)
        #expect(prior.timingDetail == nil && prior.durationLabel == "12 ms" && !prior.written().contains("model call"))
        r.timing = timing
        let data = try JSONEncoder().encode(r)
        let saved = try JSONDecoder().decode(Record.self, from: data)
        #expect(saved == r && saved.ms == 12 && saved.durationLabel == "1 min 3 s")
        #expect(saved.written().contains("1 min 3 s total · 1 model call · 1 for planning"))
        let metadata = try JSONSerialization.jsonObject(with: JSONEncoder().encode(timing)) as? [String: Int]
        #expect(metadata == ["elapsedMS": 63_250, "modelCalls": 1, "plannerCalls": 1])
    }
}
