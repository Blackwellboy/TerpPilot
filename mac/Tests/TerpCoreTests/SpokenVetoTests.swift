import AVFoundation
import Testing
@testable import TerpCore

@Suite struct SpokenVetoTests {
    private let span = CMTimeRange(start: CMTime(value: 1, timescale: 10), duration: CMTime(value: 4, timescale: 10))

    @Test func aPartialYesCannotAuthorizeWhileWaitingForACorrection() throws {
        let ears = Ears()
        ears.pretendCall()
        ears.cut(question: true)
        ears.got("Yes", span, false)
        let pending = try #require(ears.latest)
        #expect(Tongue.en.verdict(pending.text, to: "Send this message?") == true)
        #expect(Levels.answerTiming(true, unchanged: 1, quiet: 0.8) == .submit)
        #expect(ears.consumeApproval(pending) == nil)
        ears.got("Yes, cancel that", span, true)
        let amended = try #require(ears.latest)
        #expect(ears.consumeApproval(pending) == nil)
        #expect(Tongue.en.verdict(amended.text) == false && Tongue.en.onlyAnswer(amended.text))
        #expect(ears.consume(amended)?.text == amended.text)
    }

    @Test func anUnchangedYesStillWorksWhenItBecomesFinal() throws {
        let ears = Ears()
        ears.pretendCall()
        ears.cut(question: true)
        ears.got("Yes", span, false)
        let first = try #require(ears.latest)
        ears.got("Yes", span, true)
        let final = try #require(ears.latest)
        #expect(ears.consumeApproval(first) == nil)
        #expect(ears.consumeApproval(final)?.text == "Yes")
        #expect(ears.consumeApproval(final) == nil)
    }

    @Test func aSecondFinalBeforeSettlementVetoesTheFirst() throws {
        for (first, last) in [("Yes", "cancel that"), ("Yeah", "no."), ("Yes", "wait"), ("Yes", "don't do it")] {
            let ears = Ears()
            ears.pretendCall()
            ears.cut(question: true)
            ears.got(first, span, true)
            let early = try #require(ears.latest)
            #expect(Levels.answerTiming(true, unchanged: 0.4, quiet: 0.4) == .wait)
            let tail = CMTimeRange(start: CMTime(value: 9, timescale: 10), duration: CMTime(value: 5, timescale: 10))
            ears.got(last, tail, true)
            let full = try #require(ears.latest)
            #expect(ears.consumeApproval(early) == nil)
            #expect(Tongue.en.verdict(full.text) == false && Tongue.en.onlyAnswer(full.text))
        }
    }

    @Test func aWithdrawalDoesNotQueueAReplacementCommand() {
        for answer in ["Yes, cancel that", "Yeah, no.", "Yes, don't do it", "Yes, wait", "Okay yes, stop"] {
            #expect(Tongue.en.verdict(answer, to: "Send this message?") == false)
            #expect(Tongue.en.onlyAnswer(answer))
        }
        #expect(!Tongue.en.onlyAnswer("No, send it to Ada instead"))
    }

    @Test func aBatchVetoStaysLocalAndSupersedesYes() async throws {
        let ears = Ears(recognize: { _, _, _ in Issue.record("Uploaded an approval"); return "" },
                        local: { samples in samples.first == Float(0.2) ? "yes" : "cancel that" })
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        ears.cut(question: true)
        ears.capture([Float](repeating: 0.2, count: 4000), age: ears.age)
        await ears.flush()
        let first = try #require(ears.latest)
        #expect(first.text == "yes")
        ears.capture([Float](repeating: 0.3, count: 4000), age: ears.age)
        #expect(ears.consumeApproval(first) == nil)
        await ears.flush()
        let full = try #require(ears.latest)
        #expect(ears.consumeApproval(first) == nil)
        #expect(Tongue.en.verdict(full.text) == false && Tongue.en.onlyAnswer(full.text))
        await ears.stop()
    }
}
