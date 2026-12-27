import Foundation
import Testing
@testable import TerpCore

@Suite struct WakePhrase {
    @Test(arguments: [
        ("Hey Terp, open YouTube.", "Open YouTube."), ("hey terp open youtube", "Open youtube"), ("Hey, Terp. Open YouTube", "Open YouTube"), ("Hay turp open YouTube", "Open YouTube"),
        ("Hey Derp, what's the time?", "What's the time?"), ("Hey Turk open Safari", "Open Safari"), ("Hey twerp, stop", "Stop"), ("HeyTerp open Notes", "Open Notes"),
        ("Hey TerpPilot, open Notes", "Open Notes"), ("hey terp pilot open notes", "Open notes"), ("Hey turb pilot. Open notes", "Open notes"),
        ("Hey Terp, hey Terp, open Notes", "Open Notes"), ("Hey Terp is Discord open?", "Is Discord open?"), ("Hey Terp is my battery low", "Is my battery low"),
        ("Hey Terp, is a tomato a fruit?", "Is a tomato a fruit?"), ("Hey Terp, say hey Terp", "Say hey Terp"), ("Hey Terp, “open Notes”", "Open Notes”"), ("Hey Terp … open Notes", "Open Notes"),
    ]) func found(_ said: String, _ want: String) { #expect(Wake.find(said) == want) }

    @Test(arguments: ["Hey Terp", "hey terp.", "Hey, Terp!", "Hey Turp?", "Hey Terp, um", "Hey TerpPilot", "Hey Terp. Hey Terp."]) func only(_ said: String) { #expect(Wake.find(said) == "") }

    @Test(arguments: [("The film was fine and my password is tulip. Hey Terp, open Notes", "Open Notes"), ("okay see you later hey Terp open Notes", "Open Notes"), ("I told him no. Hey Terp, call mom", "Call mom")])
    func forgetsWhatWasBefore(_ said: String, _ want: String) { #expect(Wake.find(said) == want) }

    @Test(arguments: [
        "", "Hey", "Hey Ter", "Hey Terry, open the door", "Hey Terri", "Hey there, open it", "Hey Kirk open YouTube", "Hey Herb", "Hey Trip, come here", "Hey turn up the volume", "Hey Derek", "Hey Perk", "Hey terps", "Hey Siri, open YouTube",
        "Terp, open YouTube", "Terp is great", "I use Terp every day", "open YouTube", "Okay Terp open YouTube", "a terp", "They terp", "Put the tarp over it, hey",
        "You just say hey Terp and it opens", "You say, “Hey Terp, open YouTube”", "I said hey Terp to it", "It is called hey Terp", "The words are hey Terp", "With the hey Terp thing", "It wakes to hey Terp",
        "Hey Terp's new version is out", "Hey Terp is a good name", "Hey Terp doesn't work", "Hey Terp is what you say", "Hey Terp fans",
    ]) func not(_ said: String) { #expect(Wake.find(said) == nil) }

    @Test func alsoAfterMending() { #expect(Wake.find(Words.mend("hey turk pilot, open notes")) == "Open notes"); #expect(Wake.find(Words.mend("Hey tarp open notes")) == "Open notes") }
}

@Suite struct WakeTurns {
    @Test func inOneBreath() {
        var t = WakeTurn()
        #expect(t.heard("Hey", at: 0) == .none)
        #expect(t.heard("Hey Terp", at: 0.3) == .woke(""))
        #expect(t.heard("Hey Terp open", at: 0.6) == .woke("Open"))
        #expect(t.heard("Hey Terp, open YouTube.", at: 1) == .woke("Open YouTube."))
        #expect(t.tick(at: 1.4) == .none)
        #expect(t.tick(at: 2) == .request("Open YouTube."))
        #expect(!t.called && t.tick(at: 9) == .none)
    }
    @Test func onlyThePhraseThenTheRest() {
        var t = WakeTurn()
        #expect(t.heard("Hey Terp.", at: 0) == .woke(""))
        #expect(t.tick(at: 0.5) == .none); #expect(t.tick(at: 1) == .waits); #expect(t.tick(at: 2) == .none)
        #expect(t.heard("Hey Terp. Open Notes", at: 3) == .woke("Open Notes"))
        #expect(t.tick(at: 4) == .request("Open Notes"))
    }
    @Test func nothingComes() {
        var t = WakeTurn()
        _ = t.heard("Hey Terp", at: 0); _ = t.tick(at: 1)
        #expect(t.tick(at: 5) == .none); #expect(t.tick(at: 6.5) == .gaveUp); #expect(!t.called)
    }
    @Test func itWasSomebodyElse() {
        var t = WakeTurn()
        #expect(t.heard("Hey Terp", at: 0) == .woke("")); #expect(t.heard("Hey Terry, how are you", at: 0.4) == .gaveUp); #expect(!t.called)
        #expect(t.heard("Hey Terp is", at: 5) == .woke("Is")); #expect(t.heard("Hey Terp is a funny name", at: 5.3) == .gaveUp)
    }
    @Test func halfASentenceGetsMoreTime() {
        var t = WakeTurn()
        _ = t.heard("Hey Terp, open Notes and", at: 0)
        #expect(t.tick(at: 1.5) == .none); #expect(t.tick(at: 2) == .request("Open Notes and"))
    }
    @Test func aTelevisionDoesNotHoldItOpen() {
        var t = WakeTurn()
        _ = t.heard("Hey Terp, open Notes", at: 0)
        #expect(t.tick(at: 1, voice: true) == .none); #expect(t.tick(at: 2.1, voice: true) == .request("Open Notes"))
        for i in 0..<40 { _ = t.heard("Hey Terp, open Notes" + String(repeating: " bla", count: i), at: 10 + Double(i)) }
        if case .request = t.tick(at: 49.1, voice: true) {} else { Issue.record("it goes on for ever") }
    }
    @Test func otherTalkIsDropped() {
        var t = WakeTurn()
        #expect(t.heard("my password is tulip", at: 0) == .none); #expect(t.tick(at: 1) == .none); #expect(t.tick(at: 2.1) == .forget); #expect(t.tick(at: 9) == .none)
        #expect(t.heard(String(repeating: "and so on ", count: 30), at: 10) == .forget)
    }
}

@Suite struct WakeGates {
    private func feed(_ g: inout WakeGate<Int>, _ n: ClosedRange<Int>, _ level: Float) -> (through: [Int], overs: Int) {
        var all: [Int] = [], overs = 0
        for i in n { let (s, o) = g.take(i, level: level, seconds: 0.1); all += s; overs += o ? 1 : 0 }
        return (all, overs)
    }
    /// With the short gaps every voice has.
    private func talk(_ g: inout WakeGate<Int>, _ n: ClosedRange<Int>) -> (through: [Int], overs: Int) {
        n.reduce(into: ([], 0)) { r, i in let one = feed(&g, i...i, i % 4 == 0 ? 0.004 : 0.06); r.0 += one.through; r.1 += one.overs }
    }
    @Test func aQuietRoomCostsNothing() {
        var g = WakeGate<Int>()
        let r = feed(&g, 1...600, 0.001)
        #expect(r.through.isEmpty && r.overs == 0 && !g.voice && g.seconds < 1)
        #expect(feed(&g, 601...601, 0.05).through == Array(594...601))          // with the moment before it
        #expect(g.voice && g.seconds == 0)
    }
    @Test func aBreathEnds() {
        var g = WakeGate<Int>()
        _ = feed(&g, 1...20, 0.001); _ = feed(&g, 21...30, 0.05)
        let r = feed(&g, 31...60, 0.001)
        #expect(r.overs == 1); #expect((9...10).contains(r.through.count))
        #expect(!feed(&g, 61...62, 0.05).through.isEmpty)
    }
    @Test func steadyNoiseIsNoVoice() {
        var g = WakeGate<Int>()
        _ = feed(&g, 1...200, 0.02)
        #expect(feed(&g, 201...400, 0.02).through.isEmpty)
        #expect(!feed(&g, 401...403, 0.09).through.isEmpty)
        var loud = WakeGate<Int>()
        _ = feed(&loud, 1...200, 0.3); #expect(loud.needs < 0.1)
    }
    @Test func aTelevisionIsLookedAtOnlyInTheBeginning() {
        var g = WakeGate<Int>()
        _ = feed(&g, 1...20, 0.001)
        let r = talk(&g, 21...320)
        #expect(r.through.count < 85 && r.overs == 1 && g.seconds <= 3.01)
        #expect(feed(&g, 321...324, 0.001).through.isEmpty); #expect(!feed(&g, 325...326, 0.05).through.isEmpty)
    }
    @Test func norWhenThereWasAPauseBeforeItWasKnown() {
        var g = WakeGate<Int>()
        _ = feed(&g, 1...20, 0.001)
        var all = talk(&g, 21...97).through
        all += feed(&g, 98...106, 0.001).through; g.call(); all += talk(&g, 107...110).through
        #expect(all == Array(14...110))
    }
    @Test func nothingIsLostAfterThePhrase() {
        var g = WakeGate<Int>()
        _ = feed(&g, 1...20, 0.001)
        var all = talk(&g, 21...105).through                              // the phrase came last, and the gate has shut meanwhile
        #expect(all.last! < 105)
        g.call()
        all += feed(&g, 106...130, 0.001).through
        #expect(all == Array(14...130))
        g.rest(); #expect(g.seconds == 0 && feed(&g, 131...150, 0.001).through.isEmpty)
    }
}
