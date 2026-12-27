import Foundation
import Testing
@testable import TerpCore

/// What a hostile look at programs, shortcuts, links, calls, music and the health of the Mac has found.
@Suite struct PowerReview {
    private func ask(_ scalars: String) -> Door? { scalars.addingPercentEncoding(withAllowedCharacters: .alphanumerics).flatMap { URL(string: "terppilot://ask?text=" + $0) }.flatMap { Door($0) } }

    @Test func aLinkHidesNothing() {
        #expect(ask("open\u{E0101}\u{FE0F} mail\u{3164}\u{034F}") == .ask("open mail"))
        #expect(ask("Büro نص 日本") == .ask("Büro نص 日本"))
        #expect(ask("a" + String(repeating: "\u{0301}", count: 5000)) == nil)          // one letter to count, and a mountain to read
    }
    @Test func aLinkInAMailOpensNoMicrophone() {
        for id in ["com.apple.Safari", "com.google.Chrome.app.abc", "com.apple.mail", "com.tinyspeck.slackmacgap", "com.raycast.macosx"] { #expect(!Door.trusts(id, sent: true), "\(id)") }
        #expect(!Door.trusts(nil, sent: false)); #expect(Door.trusts(nil, sent: true))
        #expect(Door.trusts("com.apple.shortcuts", sent: true) && Door.trusts("com.stairways.keyboardmaestro.engine", sent: true))
    }

    @Test func aQuestionIsNoWishToBeHeard() {
        func q(_ act: String, _ said: String) -> String? { MeetingsKnack().question(Step(["do": "meeting", "act": act]), spoken: said) }
        for t in ["tell me whether my microphone is on", "is my microphone on in this call", "how do I unmute", "unmute me when they are all here", "did I unmute"] { #expect(q("unmute", t) != nil, "\(t)") }
        for t in ["is the camera on", "why is my camera on"] { #expect(q("camera on", t) != nil, "\(t)") }
        for t in ["find out who is on the call", "leave a message in Teams", "leave him a note on Slack", "should I leave the call", "log out of Discord"] { #expect(q("leave", t) != nil, "\(t)") }
        #expect(q("unmute", "unmute me, I want to say something") == nil); #expect(q("camera on", "turn my camera on please") == nil)
        for t in ["leave the Zoom meeting", "get me out of this call", "quit the video call", "drop out of the huddle"] { #expect(q("leave", t) == nil, "\(t)") }
    }

    private func software(_ t: String) -> [String: String]? { AppsKnack().asked(Reflexes.plain(t), t) }
    @Test func aButtonOnThePageIsNoPackage() {
        for t in ["install Grammarly on this page", "install Grammarly on this site", "install Grammarly there", "install uBlock in Chrome"] { #expect(software(t) == nil, "\(t)") }
        #expect(software("install Chrome")?["name"] == "chrome"); #expect(software("install VLC now please")?["name"] == "vlc")
    }
    @Test func stopEndsTheLookingUp() throws {
        let heard = Locked<Bool>(wrappedValue: false)
        let hands = AppsHands(brew: { "/opt/homebrew/bin/brew" }, run: { calls, _, stopped in if stopped() { heard.wrappedValue = true }; return calls.map { _ in nil } }, open: { _ in false }, has: { _ in false }, version: { "1" })
        let k = AppsKnack(hands), s = Step(["do": "software", "act": "install", "name": "vlc"])
        let same = try k.ready(s, Moment(store: temporary(), practice: false, stopped: { true }), heard: true)
        #expect(k.question(same, spoken: "install vlc") == nil && heard.wrappedValue)
    }

    @Test func askBeforeItIsNotAlwaysAShortcut() {
        let s = Step(["do": "shortcut", "rule": "ask"])
        #expect(throws: Pass.self) { try ShortcutsKnack.settle(s, heard: true, names: ["Lights"], shelf: .init(), selection: { nil }) }
        #expect(throws: Trouble.self) { try ShortcutsKnack.settle(s, heard: false, names: ["Lights"], shelf: .init(last: "Lights", at: Date()), selection: { nil }) }
    }

    @Test func aBatteryThatWasNotUnderstoodIsNotGone() {
        #expect(HealthKnack.wear("Strom:\n    Batterieinformationen:\n        Zyklen: 12\n").contains("did not tell")); #expect(HealthKnack.wear("").contains("did not tell"))
    }
    @Test func toolsKeepTheirLetters() throws {
        let r = try HealthHere.start("/usr/bin/env", [], seconds: 5, stopped: { false })
        #expect(r.text.contains("LANG=C\n") && r.text.contains("LC_CTYPE=en_US.UTF-8\n") && !r.text.contains("LC_ALL="))
        #expect(HealthReads.owner("/Applications/Büro.app/Contents/MacOS/Büro").app == "/Applications/Büro.app")
    }

    @Test func aPrivatePlayerIsNotStarted() {
        var opened = false
        let box = MusicBox(running: { _ in false }, installed: { _ in true }, open: { _, _ in opened = true }, script: { _, _, _ in "off" }, wait: { _ in })
        let m = Moment(store: temporary(), practice: false, isPrivate: { $0 == "Music" })
        #expect(throws: Trouble.self) { try MusicKnack().serve(Step(["do": "music", "act": "resume"]), m, box) }
        #expect(!opened)
    }
}
