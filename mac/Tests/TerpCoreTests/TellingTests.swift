import Foundation
import Testing
@testable import TerpCore

@Suite struct TellingTests {
    @Test(arguments: [".", "", "...", " , ", "?"]) func aYesThatIsTakenBackIsGone(_ next: String) {
        var t = Telling()
        #expect(t.hear("Yes.") == "Yes.")
        #expect(t.hear(next) == "")
        #expect(t.hear(next) == nil)                // once is enough
        #expect(t.hear("No.") == "No.")
    }
    @Test func aBreathIsNotTold() {
        var t = Telling()
        #expect(t.hear(".") == nil); #expect(t.hear("") == nil); #expect(t.hear(" ... ,") == nil)
        #expect(t.hear(". Can you play the video?") == "Can you play the video?")
        #expect(t.hear(".. Can you play the video?") == "Can you play the video?")
    }
    @Test(arguments: [".gitignore", ".5 percent", ".env, please"]) func aDotOfTheWordStays(_ s: String) {
        var t = Telling()
        #expect(t.hear(s) == s)
        #expect(t.hear(". " + s) == s)
    }
    @Test func afterACutOnlyWhatIsLeftCanBeTakenBack() {
        var t = Telling()
        _ = t.hear("Yes.")
        #expect(t.cut("") == ""); #expect(t.hear(".") == nil)
        #expect(t.cut(" and close it") == "and close it"); #expect(t.hear(".") == "")
        _ = t.hear("Yes.")
        #expect(t.cut(".") == ""); #expect(t.hear(".") == nil)
    }
    @Test func aWakePhraseThatIsTakenBackEndsTheCall() {
        var t = Telling(), turn = WakeTurn()
        #expect(t.hear("Hey Terp").map { turn.heard($0, at: 1) } == .woke(""))
        #expect(t.hear(".").map { turn.heard($0, at: 1.2) } == .gaveUp)
        #expect(!turn.called)
    }
}
