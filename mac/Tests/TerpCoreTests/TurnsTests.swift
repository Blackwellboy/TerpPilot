import Foundation
import Testing
@testable import TerpCore

/// "At five, open Mail" comes due while something else goes on.
@Suite struct TurnsTests {
    private let mine = Turn(goal: "open Notes"), due = Turn(goal: "open Mail", due: true)

    @Test func nothingBeginsByItselfInADictation() {
        #expect(Turns.next([due], writing: true) == nil); #expect(Turns.next([due], writing: false) == 0)
        #expect(Turns.next([due, mine], writing: true) == 1); #expect(Turns.next([], writing: false) == nil)
    }
    @Test(arguments: [Pilot.Status.declined, .error, .ask, .fail, .done]) func anotherJobDoesNotTakeItAlong(_ s: Pilot.Status) {
        let l = Turns.left([due], s, chain: nil, corrected: false); #expect(l.waits == [due] && l.lost.isEmpty)
    }
    @Test func aStopIsForAllAndIsTold() {
        let l = Turns.left([mine, due], .stopped, chain: nil, corrected: false)
        #expect(l.waits.isEmpty && l.lost.count == 1 && l.lost[0].contains("open Mail"))
        #expect(Turns.left([mine, due], .stopped, chain: nil, corrected: true).waits == [mine, due])
    }
    @Test func whatTheUserSaidGoesWithTheJob() { #expect(Turns.left([mine, due], .error, chain: nil, corrected: false).waits == [due]) }
    @Test func aRoutineEndsWithTheStepThatFailed() {
        let step = Turn(goal: "press Send", of: 4, due: true)
        for s in [Pilot.Status.error, .fail, .declined] { #expect(Turns.left([step, due], s, chain: 4, corrected: false).waits == [due]) }
        #expect(Turns.left([step, due], .done, chain: 4, corrected: false).waits == [step, due])
    }

    @Test func hangingUpSilencesQueuedRepliesWithoutDroppingWork() throws {
        let first = UUID(), next = UUID()
        let queued = Turn(goal: "Read the answer", reply: .init(first, enabled: true))
        let typed = Turn(goal: "Open Notes", reply: .init(next, enabled: true))
        let pending = Turns.left([queued, typed], .done, chain: nil, corrected: false).waits
        let i = try #require(Turns.next(pending, writing: false))
        #expect(pending[i].goal == queued.goal)
        #expect(pending[i].reply.token(current: first) == first)
        #expect(pending[i].reply.token(current: next) == nil)
        #expect(pending[i].reply.token(current: next, explicit: true) == nil)
        #expect(pending.last?.reply.token(current: next) == next)
        let silent = Turn.Reply(next, enabled: false)
        #expect(silent.token(current: next) == nil)
        #expect(silent.token(current: next, explicit: true) == next)
    }

    @Test(arguments: [true, false])
    func everyRoutineStepKeepsTheOriginalReplyOwner(_ due: Bool) throws {
        let original = UUID(), later = UUID(), start = ContinuousClock.now
        let request = Turn(goal: "Morning", due: due, accepted: start, reply: .init(original, enabled: true))
        let steps = request.expanded(["Open Mail", "Read my agenda"], run: 3)
        #expect(steps.map(\.goal) == ["Open Mail", "Read my agenda"])
        #expect(steps.allSatisfy { $0.of == 3 && $0.due == due && $0.reply.token(current: original) == original })
        #expect(steps.first?.accepted == start && steps.last?.accepted == nil)
        let left = Turns.left(Array(steps.dropFirst()), .done, chain: 3, corrected: false).waits
        let i = try #require(Turns.next(left, writing: false))
        #expect(left[i].goal == "Read my agenda")
        #expect(left[i].reply.token(current: later) == nil)
    }
}
