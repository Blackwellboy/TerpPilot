import Foundation
import Testing
@testable import TerpCore

/// Sound devices that are only made up.
private final class SoundDesk: @unchecked Sendable {
    var out: [SoundDevice], mics: [SoundDevice], levels: [String: Int], chosen: [String] = [], deaf = false, back: [() throws -> Void] = []
    init(_ out: [SoundDevice] = SoundDesk.usual, mics: [SoundDevice] = SoundDesk.usualMics, levels: [String: Int] = ["mm": 50]) { self.out = out; self.mics = mics; self.levels = levels }
    static let usual = [SoundDevice(uid: "m", name: "MacBook Pro Speakers", way: .builtIn, isOn: true), SoundDevice(uid: "a", name: "Ada’s AirPods Pro", way: .bluetooth), SoundDevice(uid: "t", name: "LG TV", way: .hdmi)]
    static let usualMics = [SoundDevice(uid: "mm", name: "MacBook Pro Microphone", way: .builtIn), SoundDevice(uid: "a", name: "Ada’s AirPods Pro", way: .bluetooth, isOn: true), SoundDevice(uid: "y", name: "Yeti Stereo Microphone", way: .usb)]
    func put(_ uid: String, _ mic: Bool) {
        chosen.append(uid); if deaf { return }
        if mic { mics = mics.map { var d = $0; d.isOn = d.uid == uid; return d } } else { out = out.map { var d = $0; d.isOn = d.uid == uid; return d } }
    }
    func say(_ step: [String: String]) throws -> String {
        let rig = SoundRig(list: { self.list($0) }, use: { self.put($0, $1) }, level: { self.levels[$0] }, setLevel: { if self.levels[$0] == nil { return false }; self.levels[$0] = $1; return true })
        return try SpeakersKnack(rig: rig).serve(Step(step), Moment(store: temporary(), keep: { self.back.append($0) }))
    }
    func list(_ mic: Bool) -> [SoundDevice] { mic ? mics : out }
    func ask(_ words: String) throws -> String { guard let s = Knacks.asked(words), s["do"] == "sound" else { throw Trouble("not understood") }; return try say(s) }
}

@Suite struct SpeakersWords {
    @Test(arguments: [("switch the sound to my headphones", "my headphones"), ("Play sound through the TV.", "the TV"), ("could you put the audio on the LG TV please", "the LG TV"), ("use my AirPods", "my AirPods"), ("switch to the speakers", "the speakers"),
                      ("change the sound output to HDMI", "HDMI"), ("play it through the bluetooth speaker", "the bluetooth speaker"), ("switch the audio back to the MacBook speakers", "the MacBook speakers"), ("Switch the sound to Ada’s AirPods Pro", "Ada’s AirPods Pro")])
    func plays(_ t: String, _ to: String) { #expect(Knacks.asked(t) == ["do": "sound", "act": "play", "to": to, "heard": "yes"]) }

    @Test(arguments: [("use the MacBook microphone", "the MacBook"), ("switch my mic to the Yeti", "the Yeti"), ("use my AirPods as the microphone", "my AirPods"), ("switch to the headset mic", "the headset")])
    func hears(_ t: String, _ to: String) { #expect(Knacks.asked(t) == ["do": "sound", "act": "mic", "to": to, "heard": "yes"]) }

    @Test(arguments: [("set the microphone volume to 70", "70"), ("turn my mic up to seventy five percent", "75"), ("mic volume 40", "40"), ("set the volume of my microphone to half", "50"), ("turn my mic down a bit", "quieter"), ("turn up the microphone", "louder"), ("set the input volume to 30", "30")])
    func levels(_ t: String, _ to: String) { #expect(Knacks.asked(t) == ["do": "sound", "act": "level", "to": to]) }

    @Test(arguments: [("which speakers am I using?", "list"), ("what can I play sound on?", "list"), ("What sound devices do I have?", "list"), ("where is the sound playing", "list"), ("which microphone am I using", "mics"), ("what microphones are there", "mics"), ("what's my microphone volume", "level")])
    func asks(_ t: String, _ act: String) { #expect(Knacks.asked(t) == ["do": "sound", "act": act]) }

    @Test(arguments: ["set the sound to forty five", "turn the volume to 30", "turn the sound up", "mute the sound", "put the sound on mute", "turn the brightness up a bit", "search for headphones", "open sound settings", "click speakers", "go to headphones", "buy the headphones",
                      "use headphones when you go out", "switch to the headphones tab", "switch the sound to my headphones and play some jazz", "play the sound of rain", "play it on the TV", "play some music on the speakers", "write that the speakers are too loud",
                      "which headphones should I buy", "what speakers do you recommend", "turn my mic on", "mute my microphone", "use the microphone", "set the microphone to mute", "how do I change the sound output to HDMI", "connect my AirPods", "don't use the headphones", "input 5", "type use the headphones"])
    func isNotMine(_ t: String) { #expect(SpeakersKnack().asked(Reflexes.plain(t), t) == nil) }

    @Test func throughTheReflexes() {
        #expect(reflex("switch the sound to my headphones") == .step(["do": "sound", "act": "play", "to": "my headphones", "heard": "yes"]))
        #expect(reflex("set the sound to 45 percent") == .step(["do": "pc", "act": "volume", "to": "45"]))
        #expect(Reflexes.parts("switch the sound to my headphones and open mail").count == 2)
    }
}

@Suite struct SpeakersMeant {
    private func names(_ want: String, _ all: [SoundDevice] = SoundDesk.usual) -> [String] { SpeakersKnack.fits(want, all).map(\.name) }
    private let many = SoundDesk.usual + [SoundDevice(uid: "e", name: "External Headphones", way: .builtIn), SoundDevice(uid: "s", name: "Studio Display Speakers", way: .usb), SoundDevice(uid: "j", name: "JBL Flip 5", way: .bluetooth), SoundDevice(uid: "b", name: "BlackHole 2ch", way: .made)]

    @Test func few() {
        #expect(names("my headphones") == ["Ada’s AirPods Pro"]); #expect(names("the air pods") == ["Ada’s AirPods Pro"]); #expect(names("Aida's AirPods") == ["Ada’s AirPods Pro"]); #expect(names("the television") == ["LG TV"])
        #expect(names("HDMI") == ["LG TV"]); #expect(names("the MacBook") == ["MacBook Pro Speakers"]); #expect(names("built-in speakers") == ["MacBook Pro Speakers"]); #expect(names("speakers") == ["MacBook Pro Speakers"])
    }
    @Test func several() {
        #expect(names("headphones", many) == ["Ada’s AirPods Pro", "External Headphones"]); #expect(names("external headphones", many) == ["External Headphones"])
        #expect(names("speakers", many) == ["MacBook Pro Speakers", "Studio Display Speakers", "JBL Flip 5"]); #expect(names("laptop speakers", many) == ["MacBook Pro Speakers"])
        #expect(names("the bluetooth speaker", many) == ["JBL Flip 5"]); #expect(names("the jbl", many) == ["JBL Flip 5"]); #expect(names("studio display", many) == ["Studio Display Speakers"]); #expect(names("black hole", many) == ["BlackHole 2ch"])
    }
    @Test func onlyMaybe() {
        let sony = [SoundDevice(uid: "m", name: "Mac mini Speakers", way: .builtIn, isOn: true), SoundDevice(uid: "x", name: "Cosmo", way: .bluetooth), SoundDevice(uid: "d", name: "DELL U2720Q", way: .displayPort)]
        #expect(names("headphones", sony) == ["Cosmo"]); #expect(names("the tv", sony) == ["DELL U2720Q"]); #expect(names("monitor", sony) == ["DELL U2720Q"]); #expect(names("the airpods", sony).isEmpty)
    }
    @Test func nobody() { for w in ["Ada", "Adas", "Spanish", "the kitchen", "MacBook Air speakers", "", "the", "the other one", "Ben's AirPods"] { #expect(names(w).isEmpty, "\(w)") } }
    @Test func theOther() { #expect(names("the other one", Array(SoundDesk.usual.prefix(2))) == ["Ada’s AirPods Pro"]) }
}

@Suite struct SpeakersDone {
    @Test func switchesAndBack() throws {
        let d = SoundDesk()
        #expect(try d.ask("switch the sound to my headphones") == "Sound now plays on Ada’s AirPods Pro.")
        #expect(d.back.count == 1); try d.back[0](); #expect(d.out.first { $0.isOn }?.uid == "m")
        #expect(try d.ask("use the MacBook speakers") == "Sound plays on MacBook Pro Speakers already."); #expect(d.back.count == 1)
    }
    @Test func whatChangedSinceStays() throws { let d = SoundDesk(); _ = try d.ask("use my AirPods"); d.put("t", false); #expect(throws: Trouble.self) { try d.back[0]() }; #expect(d.out.last?.isOn == true) }
    @Test func microphone() throws {
        let d = SoundDesk()
        #expect(try d.ask("use the MacBook microphone") == "The microphone is now MacBook Pro Microphone."); #expect(d.out[0].isOn)
        #expect(try d.ask("set the microphone volume to 70") == "MacBook Pro Microphone is now at 70 percent."); try d.back[1](); #expect(d.levels["mm"] == 50)
        #expect(try d.ask("turn my mic down") == "MacBook Pro Microphone is now at 40 percent.")
        #expect(try d.ask("set my mic to 0").contains("neither do I"))
    }
    @Test func noKnob() { let d = SoundDesk(); let e = #expect(throws: Trouble.self) { try d.ask("set the microphone volume to 70") }; #expect(e?.description.contains("does not let me") == true); #expect(d.back.isEmpty) }
    @Test func asksWhich() {
        let d = SoundDesk(SoundDesk.usual + [SoundDevice(uid: "e", name: "External Headphones", way: .builtIn)]), e = #expect(throws: Trouble.self) { try d.ask("switch to my headphones") }
        #expect(e?.description.contains("Ada’s AirPods Pro and External Headphones") == true); #expect(d.chosen.isEmpty)
    }
    @Test func unknown() {
        let d = SoundDesk([SoundDesk.usual[0]])
        #expect(throws: Pass.self) { try d.ask("change the audio to Spanish") }; #expect(throws: Trouble.self) { try d.ask("play sound through the TV") }
        #expect(throws: Trouble.self) { try d.say(["do": "sound", "act": "play", "to": "Spanish"]) }; #expect(d.chosen.isEmpty)
    }
    @Test func neverClaimsWhatIsNotSo() { let d = SoundDesk(); d.deaf = true; #expect(throws: Trouble.self) { try d.ask("use my AirPods") } }
    @Test func tells() throws {
        let d = SoundDesk()
        #expect(try d.ask("which speakers am I using?") == "Sound plays on MacBook Pro Speakers. You can also use Ada’s AirPods Pro and LG TV.")
        #expect(try d.ask("which microphone am I using?").hasPrefix("The microphone in use is Ada’s AirPods Pro."))
        #expect(try SoundDesk([]).ask("what can I play sound on") == "This Mac has nothing to play sound on right now.")
    }
    @Test func practiceTouchesNothing() { #expect(throws: Trouble.self) { try SpeakersKnack().serve(Step(["do": "sound", "act": "list"]), Moment(store: temporary())) } }
    @Test func whatNobodySaidIsAsked() {
        let k = SpeakersKnack(), play = Step(["do": "sound", "act": "play", "to": "LG TV"]), mic = Step(["do": "sound", "act": "mic", "to": "BlackHole"])
        #expect(k.question(play, spoken: "play the sound on the tv") == nil); #expect(k.question(play, spoken: "the LG TV") == nil); #expect(k.question(play, spoken: "summarize this page") != nil)
        #expect(k.question(mic, spoken: "summarize this page")?.contains("BlackHole") == true); #expect(k.question(mic, spoken: "switch the sound to my headphones") != nil); #expect(k.question(Step(["do": "sound", "act": "list"]), spoken: "hi") == nil)
        #expect(k.question(Step(["do": "sound", "act": "level", "to": 0]), spoken: "read this") != nil)
    }
}
