import Foundation
import Testing
@testable import TerpCore

/// A call made of plain values. `turns`: what a press changes.
private final class FakeCall: CallPlace {
    let app: String, front: Bool
    var buttons: [CallButton], pressed: [String] = [], turns: (FakeCall, CallButton) -> Void, bad: Error?, failing: Error?
    init(_ app: String, _ labels: [String], front: Bool = false, _ turns: @escaping (FakeCall, CallButton) -> Void = { _, _ in }) {
        self.app = app; self.front = front; self.turns = turns
        buttons = labels.enumerated().map { CallButton(id: $0.offset + 1, label: $0.element) }
    }
    func look() throws -> [CallButton] { if let bad { throw bad }; return buttons }
    func press(_ b: CallButton) throws { pressed.append(b.label); turns(self, b); if let failing { throw failing } }
    func rename(_ a: String, _ b: String) { for i in buttons.indices where buttons[i].label == a { buttons[i].label = b } }
}
private let zoomish: (FakeCall, CallButton) -> Void = { c, b in
    if b.label == "Mute my microphone" { c.rename(b.label, "Unmute my microphone") } else if b.label == "Unmute my microphone" { c.rename(b.label, "Mute my microphone") }
    if b.label == "Leave" { c.buttons = [] }
}
private func meeting(_ keep: @escaping (@escaping () throws -> Void) -> Void = { _ in }) -> Moment { Moment(store: temporary(), keep: keep) }
private func attend(_ act: String, _ calls: [FakeCall], _ m: Moment? = nil) throws -> String { try attend(act, "", calls, m) }
private func attend(_ act: String, _ app: String, _ calls: [FakeCall], _ m: Moment? = nil) throws -> String { try Meetings.run(act, app, calls, m ?? meeting(), pause: 0.002) }
private func why(_ f: () throws -> String) -> String { do { return "said: " + (try f()) } catch { return "\(error)" } }
private func button(_ label: String, _ app: String = "Zoom", on: Bool? = nil, menu: Bool = false) -> String {
    guard let (p, o) = Meetings.meant(CallButton(id: 1, label: label, on: on, menu: menu), app) else { return "-" }
    return "\(p) \(o.map(String.init) ?? "?")"
}

@Suite struct MeetingWords {
    @Test(arguments: [("Mute me.", "mute"), ("put me on mute", "mute"), ("can you please mute my mic", "mute"), ("turn my microphone off now", "mute"), ("unmute me please", "unmute"), ("take me off mute", "unmute"), ("Am I muted?", "muted"), ("is my mic on?", "muted"), ("my mic on", "muted"),
                      ("can they hear me?", "muted"), ("camera off", "camera off"), ("turn off my camera", "camera off"), ("stop my video", "camera off"), ("Turn my camera back on.", "camera on"), ("raise my hand", "raise hand"), ("put my hand down", "lower hand"),
                      ("is my camera on?", "seen"), ("leave the call", "leave"), ("get me out of this meeting", "leave"), ("leave the huddle", "leave"), ("mute me in this call", "mute")])
    func understood(_ t: String, _ act: String) { #expect(Knacks.asked(t) == ["do": "meeting", "act": act]) }
    @Test(arguments: [("mute me in Zoom", "mute", "Zoom"), ("mute me on Google Meet", "mute", "Meet"), ("leave the Teams call", "leave", "Teams"), ("leave zoom", "leave", "Zoom"), ("camera off in face time", "camera off", "FaceTime"), ("hang up the discord call", "leave", "Discord"), ("am I muted in the Slack huddle", "muted", "Slack"), ("leave my webex meeting", "leave", "Webex")])
    func withItsName(_ t: String, _ act: String, _ app: String) { #expect(Knacks.asked(t) == ["do": "meeting", "act": act, "app": app]) }
    @Test(arguments: ["mute", "mute it", "mute the sound", "mute the video", "unmute", "unmute it", "mute Anna", "mute everyone", "mute all", "mute the tab", "mute yourself", "quit zoom", "leave", "leave it", "leave a comment", "leave full screen", "leave teams", "leave the group", "open the camera", "open camera", "play the video", "stop the video", "stop video",
                      "raise the volume", "raise my hand and say hello", "call Ada", "hang up", "end the call", "end the meeting for everyone", "don't mute me", "why am I muted", "is the microphone in stock", "write that I leave the call at five", "remind me to leave the meeting", "leave the call in ten minutes", "search for camera off", "camera", "mute me on spotify"])
    func leftAlone(_ t: String) { #expect(Knacks.all.first { $0 is MeetingsKnack }?.asked(Reflexes.plain(t), t) == nil) }
    @Test func theSoundStays() { #expect(reflex("mute") == .step(["do": "pc", "act": "mute"])) }
}

@Suite struct MeetingButtons {
    @Test(arguments: [("Mute audio", "mic true"), ("Unmute audio", "mic false"), ("Mute mic (⌘⇧M)", "mic true"), ("Unmute mic ⌘⇧M", "mic false"), ("Turn off microphone (⌘ + d)", "mic true"), ("Mute, currently unmuted", "mic true"), ("Unmute, currently muted, ⌘⇧A", "mic false"), ("Mute my microphone, currently muted", "mic false"), ("Stop Video", "cam true"), ("Start Video", "cam false"),
                      ("Turn camera on", "cam false"), ("Raise Hand", "hand false"), ("Lower your hand", "hand true"), ("Leave", "leave ?"), ("Leave call", "leave ?"), ("End", "end ?"), ("End meeting for all", "end ?"), ("Mikrofon deaktivieren", "mic true"), ("Désactiver le micro", "mic true"), ("Activar cámara", "cam false"), ("Join now", "join ?")])
    func known(_ l: String, _ is: String) { #expect(button(l) == `is`) }
    @Test(arguments: ["Mute all", "Mute All…", "Mute Anna's microphone", "Mute notifications", "Mute tab", "Leave Server", "Leave a message", "Ask to unmute", "Video settings", "Microphone", "", "Mute participants upon entry", "Leave feedback", "Send"]) func others(_ l: String) { #expect(button(l) == "-") }
    @Test func thoseThatKeepTheirName() {
        #expect(button("Mute", "Discord", on: true) == "mic false" && button("Mute", "Discord", on: false) == "mic true" && button("Mute", "Discord") == "mic ?")
        #expect(button("Mute", "FaceTime", menu: true) == "mic ?" && button("Mute", "FaceTime", on: true, menu: true) == "mic false" && button("Mute", "Teams") == "mic true")
        #expect(button("Microphone", "Meet", on: true) == "mic true" && button("Camera", "Meet", on: false) == "cam false")
        #expect(button("Microphone", "FaceTime", on: true, menu: true) == "-")         // the name of a microphone to choose
    }
    @Test func pages() {
        #expect(Meetings.site("https://meet.google.com/abc-defg-hij?authuser=0") == "Meet" && Meetings.site("https://us02web.zoom.us/wc/123/join") == "Zoom" && Meetings.site("https://app.slack.com/client/T1") == "Slack" && Meetings.site("https://teams.microsoft.com/v2/") == "Teams")
        #expect(Meetings.site("https://meet.google.com/") == nil && Meetings.site("https://evil.com/?u=https://meet.google.com/abc") == nil && Meetings.site("https://meet.google.com.evil.com/abc") == nil && Meetings.site("https://zoom.us/pricing") == nil && Meetings.site("https://notzoom.us/j/1") == nil && Meetings.site("") == nil)
    }
}

@Suite struct MeetingCalls {
    let on = ["Mute my microphone", "Stop video", "Leave"], off = ["Unmute my microphone", "Stop video", "Leave"]

    @Test func mutesOnceAndReadsBack() throws {
        let c = FakeCall("Zoom", on, zoomish)
        #expect(try attend("mute", [c]) == "You are muted in Zoom." && c.pressed == ["Mute my microphone"])
        #expect(try attend("mute", [c]) == "Your microphone is muted already in Zoom." && c.pressed.count == 1)
        #expect(try attend("muted", [c]) == "Your microphone is muted in Zoom." && c.pressed.count == 1)
        #expect(try attend("unmute", [c]) == "You are unmuted in Zoom." && c.pressed.count == 2)
        #expect(try attend("seen", [c]) == "Your camera is on in Zoom.")
    }
    @Test func neverBlindly() {
        let c = FakeCall("Discord", ["Mute", "Disconnect"])
        #expect(why { try attend("mute", [c]) }.contains("does not tell me") && why { try attend("muted", [c]) }.contains("does not tell me") && c.pressed.isEmpty)
        #expect(why { try attend("camera off", [c]) }.contains("no camera button") && c.pressed.isEmpty)
        let host = FakeCall("Webex", ["Mute", "Mute", "Unmute", "Leave meeting"])
        #expect(why { try attend("mute", [host]) }.contains("cannot tell which") && host.pressed.isEmpty)
        let grey = FakeCall("Zoom", on); grey.buttons[1].enabled = false
        #expect(why { try attend("camera off", [grey]) }.contains("no camera button") && grey.pressed.isEmpty)
    }
    @Test func notBelievedUntilItShows() {
        let c = FakeCall("Zoom", on)
        do { _ = try attend("mute", [c]); Issue.record("it did not change") } catch { #expect(error is Unsure && c.pressed.count == 1) }
        // An app may report a problem for a press that did land.
        let d = FakeCall("Zoom", on, zoomish); d.failing = Unsure("a problem")
        #expect(why { try attend("mute", [d]) } == "said: You are muted in Zoom.")
        let e = FakeCall("Zoom", on); e.failing = Trouble("it is gone")
        #expect(why { try attend("mute", [e]) } == "it is gone")
    }
    @Test func theMenuFirst() throws {
        let c = FakeCall("Zoom", ["Mute", "Mute", "Mute audio"]) { c, b in c.rename("Mute audio", "Unmute audio") }
        c.buttons[2].menu = true
        #expect(try attend("mute", [c]) == "You are muted in Zoom." && c.pressed == ["Mute audio"])
        // A menu that never makes a tick says nothing, but the button in the window does.
        let f = FakeCall("FaceTime", ["Mute", "Mute", "End"]) { c, _ in c.buttons[1].on = true }
        f.buttons[0].menu = true; f.buttons[1].on = false
        #expect(try attend("mute", [f]) == "You are muted in FaceTime." && f.pressed.count == 1 && f.buttons[0].on == nil)
    }
    @Test func teamsShowsItTwice() throws {
        let c = FakeCall("Teams", ["Mute mic (⌘⇧M)", "Mute mic (⌘⇧M)", "Leave"]) { c, _ in c.rename("Mute mic (⌘⇧M)", "Unmute mic (⌘⇧M)") }
        #expect(try attend("mute", [c]) == "You are muted in Teams." && c.pressed.count == 1)
    }
    @Test func whichCall() throws {
        let z = FakeCall("Zoom", on, zoomish), t = FakeCall("Teams", on, zoomish), idle = FakeCall("Discord", ["Mute", "Deafen"])
        #expect(why { try attend("mute", [z, t]) }.contains("in Zoom and Teams") && z.pressed.isEmpty && t.pressed.isEmpty)
        #expect(why { try attend("leave", [z, t]) }.contains("Say which one") && z.pressed.isEmpty && t.pressed.isEmpty)
        #expect(try attend("mute", "Teams", [z, t]) == "You are muted in Teams." && z.pressed.isEmpty)
        #expect(try attend("mute", [idle, z]) == "You are muted in Zoom." && idle.pressed.isEmpty)
        #expect(why { try attend("mute", [idle]) }.contains("I see no call") && why { try attend("mute", "Slack", [z]) }.contains("no Slack call"))
        let a = FakeCall("Meet", on, zoomish), b = FakeCall("Meet", on, front: true, zoomish)
        #expect(try attend("mute", [a, b]) == "You are muted in Meet." && a.pressed.isEmpty && b.pressed.count == 1)
        #expect(why { try attend("mute", [a, FakeCall("Meet", on)]) }.contains("more than one Meet"))
        let dumb = FakeCall("Teams", on); dumb.bad = Trouble("no answer")
        #expect(why { try attend("mute", [dumb]) }.contains("Teams did not answer"))
    }
    @Test func leaves() throws {
        let c = FakeCall("Zoom", on, zoomish)
        #expect(try attend("leave", [c]) == "You left the Zoom call." && c.pressed == ["Leave"])
        // It asks once more. Ending it for everybody is never pressed.
        let z = FakeCall("Zoom", ["Mute audio", "Leave"]) { c, b in
            if b.label == "Leave" { c.buttons += [CallButton(id: 8, label: "End meeting for all"), CallButton(id: 9, label: "Leave meeting")] } else { c.buttons = [] }
        }
        #expect(try attend("leave", [z]) == "You left the Zoom call." && z.pressed == ["Leave", "Leave meeting"])
        let host = FakeCall("Zoom", ["Mute audio", "End"])
        #expect(why { try attend("leave", [host]) }.contains("host") && host.pressed.isEmpty)
        let face = FakeCall("FaceTime", ["Mute", "End"]) { c, _ in c.buttons = [] }
        #expect(try attend("leave", [face]) == "You left the FaceTime call.")
        let lobby = FakeCall("Meet", ["Turn off microphone", "Join now"])
        #expect(why { try attend("leave", [lobby]) }.contains("not joined") && lobby.pressed.isEmpty)
        let stays = FakeCall("Zoom", on)
        do { _ = try attend("leave", [stays]); Issue.record("it is still there") } catch { #expect(error is Unsure && stays.pressed.count == 1) }
    }
    @Test func undoNeverSwitchesOn() throws {
        var back: [() throws -> Void] = []
        let m = meeting { back.append($0) }, c = FakeCall("Zoom", on, zoomish)
        _ = try attend("mute", [c], m)
        #expect(throws: Trouble.self) { try back.removeLast()() }
        #expect(c.pressed.count == 1)
        _ = try attend("unmute", [c], m)
        try back.removeLast()()
        #expect(c.pressed.count == 3 && c.buttons[0].label == "Unmute my microphone")
    }
    @Test func stops() {
        let c = FakeCall("Zoom", on, zoomish), m = Moment(store: temporary(), stopped: { true })
        #expect(throws: Halt.self) { try attend("mute", [c], m) }
        #expect(c.pressed.isEmpty)
    }
}

@Suite struct MeetingQuestions {
    let k = MeetingsKnack()
    @Test func theirOwnWords() {
        for (act, said) in [("unmute", "unmute me"), ("unmute", "turn my microphone on"), ("camera on", "turn my camera on"), ("leave", "leave the call"), ("leave", "get me out of this meeting"), ("mute", "what is this"), ("camera off", ""), ("muted", "")] { #expect(k.question(Step(["do": "meeting", "act": act]), spoken: said) == nil, "\(act) \(said)") }
    }
    @Test func aPageCannot() {
        #expect(k.question(Step(["do": "meeting", "act": "unmute"]), spoken: "summarize this page") == "Turn your microphone on in the call")
        #expect(k.question(Step(["do": "meeting", "act": "Camera_On", "app": "zoom"]), spoken: "play the video") == "Turn your camera on in the Zoom call")
        #expect(k.question(Step(["do": "meeting", "act": "video on"]), spoken: "read this") != nil)
        #expect(k.question(Step(["do": "meeting", "act": "leave"]), spoken: "leave a comment") == "Leave the call")
        #expect(k.question(Step(["do": "meeting", "act": "unmute"]), spoken: "don’t unmute me") != nil)
    }
    @Test func everyPhraseIsEnough() {
        for t in ["unmute me", "take me off mute", "unmute my mic", "turn on my mic", "mic on", "camera on", "start my video", "turn my webcam back on", "leave the call", "exit the huddle", "leave zoom", "hang up the zoom call", "leave the voice channel"] {
            #expect(Knacks.asked(t).map { k.question(Step($0), spoken: t) } == .some(nil), "\(t)")
        }
    }
    @Test func practiceTouchesNothing() {
        #expect(throws: Trouble.self) { try k.serve(Step(["do": "meeting", "act": "mute"]), Moment(store: temporary())) }
        #expect(throws: Trouble.self) { try k.serve(Step(["do": "meeting", "act": "explode"]), Moment(store: temporary())) }
    }
}
