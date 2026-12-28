import Foundation
import Testing
@testable import TerpCore

private func privacyAsked(_ t: String) -> [String: String]? { PrivacyKnack().asked(Reflexes.plain(t), t) }
private func privacyRecord(_ goal: String, _ ago: Double) -> Record { Record(at: Date().addingTimeInterval(-ago), goal: goal, say: "Okay", status: .done, steps: [], ms: 1, usedModel: false, app: "Notes") }

/// Serves the knacks without macOS. `answer`: what a knack would have said.
private final class PrivacyDesk: Services {
    let store = temporary(), answer: String?
    var removals: [Helpers.Removal] = []
    init(_ answer: String? = nil) { self.answer = answer }
    var moment: Moment { Moment(store: store, erase: { [self] scope, work in removals.append(scope); try work() }) }
    func ready(_ step: Step, _ screen: Screen?, heard: Bool) throws -> Step { try Knacks.of(step.act)?.ready(step, moment, heard: heard) ?? step }
    func serve(_ step: Step, _ screen: Screen?) throws -> String { try answer ?? Knacks.of(step.act)?.serve(step, moment) ?? "" }
    func facts() -> String { "" }
    var goals: [String] { store.load("history", [Record]()).map(\.goal) }
}

@Suite struct PrivacyOfAnswers {
    @Test func theHistoryGetsNoClipboard() async {
        let desk = PrivacyDesk("On the clipboard: hunter2")
        let (p, _) = pilot(Desk(Fake(form)), [], desk)
        let o = await p.run("what's on my clipboard")
        #expect(o?.say == "On the clipboard: hunter2")
        #expect(o?.kept == "Looked at the clipboard.")
        // The next job begins with nothing of it.
        let n = await p.run("clear the clipboard")
        #expect(n?.say == "On the clipboard: hunter2"); #expect(n?.kept == nil)
    }
    @Test(arguments: ["set", "type"])
    func aPrivateReadEchoedInALaterStepDoesNotSurviveRestart(_ act: String) {
        let store = temporary(), value = "private fixture 851"
        let step = Step(["do": act, "text": value, "value": value]).told("Draft")
        var o = Pilot.Outcome(status: .done, say: value, steps: [step], ms: 1, usedModel: false, aloud: false)
        #expect(o.historySteps == [step] && step.contains(value))
        o.kept = "Looked at the clipboard."
        #expect(o.steps == [step] && o.historySteps.isEmpty)
        let record = Record(goal: "copy to draft", say: o.kept ?? o.say, status: o.status, steps: o.historySteps, ms: o.ms, usedModel: false, app: "Notes")
        #expect(store.save("history", [record]))
        let saved = Store(folder: store.folder).load("history", [Record]())
        #expect(saved.count == 1 && saved.first?.say == o.kept && saved.first?.steps.isEmpty == true)
    }
    @Test func norWhatABrainMadeOfIt() async {
        let desk = PrivacyDesk("On the clipboard: hunter2")
        let (p, b) = pilot(Desk(Fake(form)), [#"{"do":"clipboard","act":"read"}"# + "\n" + #"{"do":"look"}"#, #"{"do":"answer","say":"It is a password, hunter2"}"#], desk)
        let o = await p.run("what kind of thing did I copy there")
        #expect(b.asked.count == 2); #expect(o?.say.contains("hunter2") == true)
        #expect(o?.kept == "Looked at the clipboard.")
    }
    @Test(arguments: [["do": "clipboard", "act": "read"], ["do": "snippet", "act": "read", "name": "iban"], ["do": "papers"], ["do": "pictures", "act": "read"], ["do": "list", "act": "read"], ["do": "pin", "on": "Maria"],
                      ["do": "reminders", "how": "read"], ["do": "calendar", "when": "today"], ["do": "event", "title": "Lunch"], ["do": "redpen"], ["do": "whatchanged"]])
    func quiet(_ s: [String: String]) { #expect(Knacks.of(s["do"]!)?.quiet(Step(s)) == true) }
    @Test(arguments: [["do": "clipboard", "act": "clear"], ["do": "snippet", "act": "delete", "name": "iban"], ["do": "pictures", "act": "small"], ["do": "list", "act": "add"], ["do": "pin", "on": "Maria", "note": "Cash"],
                      ["do": "reminders", "how": "add"], ["do": "calendar", "act": "warn"], ["do": "weather"], ["do": "quick"], ["do": "privacy", "act": "have"]])
    func plain(_ s: [String: String]) { #expect(Knacks.of(s["do"]!)?.quiet(Step(s)) == false) }
}

@Suite struct PrivacyWords {
    @Test(arguments: ["What leaves this Mac?", "what leaves my computer", "where does my data go", "does anything leave this mac"]) func goes(_ t: String) { #expect(privacyAsked(t)?["act"] == "where") }
    @Test(arguments: ["What do you have on me?", "what do you know about me", "what have you saved about me", "tell me what you've got on me".replacingOccurrences(of: "you've got", with: "do you have")]) func has(_ t: String) { #expect(privacyAsked(t)?["act"] == "have") }
    @Test(arguments: ["Delete everything you have on me.", "please forget everything about me", "wipe all the data you've stored about me", "delete everything you know about us"]) func wipes(_ t: String) { #expect(privacyAsked(t)?["act"] == "wipe") }
    @Test(arguments: [("Forget the last ten minutes", "ten minutes"), ("forget everything from the last half an hour", "half an hour"), ("forget the last hour", "hour"), ("forget what I said in the last 5 minutes", "5 minutes"), ("forget everything I said today", "today"),
                      ("Forget what I just said.", "last"), ("forget the last thing I asked you", "last"), ("forget my last request", "last")])
    func forgets(_ t: String, _ what: String) { #expect(privacyAsked(t) == ["do": "privacy", "act": "forget", "for": what]) }
    @Test(arguments: ["forget it", "forget that", "delete everything", "delete all", "delete everything in this folder", "clear the history", "delete the last ten emails", "forget the last page", "forget the last ten",
                      "delete the last ten minutes of the video", "what do you have", "what do you know about Berlin", "what leaves at ten", "remove me from this group", "delete my account", "forget my town", "forget the snippet address",
                      "what do you have on me and my sister", "write that you should forget what I just said", "clear", "forget what I said to Ada", "wipe the disk"])
    func leaves(_ t: String) { #expect(privacyAsked(t) == nil) }
    @Test func isNoStopAndNoCorrection() {
        for t in ["forget what I just said", "forget the last ten minutes"] {
            #expect(!Words.isStop(t)); #expect(!Slips.isDropped(t)); #expect(Slips.merged(t, into: "open notes") == nil); #expect(Knacks.asked(t)?["do"] == "privacy")
        }
        #expect(Knacks.asked("forget my town")?["do"] == "weather")
    }
    @Test func times() {
        #expect(PrivacyKnack.seconds("ten minutes") == 600); #expect(PrivacyKnack.seconds("half an hour") == 1800); #expect(PrivacyKnack.seconds("couple of days") == 172_800)
        for t in ["zero minutes", "minutes ago", "songs", "0 hours", ""] { #expect(PrivacyKnack.seconds(t) == nil) }
    }
}

@Suite struct PrivacyDeeds {
    @Test func anUnrelatedRequestStartsNoHelpersButOldHistoryKeepsTheTimeRule() throws {
        let desk = PrivacyDesk(), row = privacyRecord("open Notes", 10)
        #expect(desk.store.save("history", [row]))
        _ = try PrivacyKnack.forget("last", desk.moment)
        #expect(desk.removals == [.linked([])])
        let file = desk.store.folder.appendingPathComponent("history.json")
        #expect(desk.store.save("history", [row]))
        var rows = try #require(JSONSerialization.jsonObject(with: Data(contentsOf: file)) as? [[String: Any]])
        rows[0].removeValue(forKey: "startedHelpers")
        try JSONSerialization.data(withJSONObject: rows).write(to: file)
        let old = try #require(desk.store.load("history", [Record]()).first)
        #expect(old.startedHelpers == nil)
        _ = try PrivacyKnack.forget("last", desk.moment)
        #expect(desk.removals.last == .since(old.at.addingTimeInterval(-2)))
    }
    @Test func forgetsOnlyThatTime() async {
        let desk = PrivacyDesk(); desk.store.save("history", [privacyRecord("b", 60), privacyRecord("a", 300), privacyRecord("old", 3600)])
        desk.store.save("memory", ["likes tea"])
        let (p, _) = pilot(Desk(Fake(form)), [], desk)
        let o = await p.run("forget the last ten minutes")          // their own words, so nothing is asked
        #expect(o?.status == .done); #expect(o?.say.hasPrefix("I forgot 2 requests from the last ten minutes") == true)
        #expect(desk.goals == ["old"]); #expect(desk.store.load("memory", [String]()) == ["likes tea"])
        #expect(desk.removals.count == 1)
        guard case .since(let date) = desk.removals.first else { Issue.record("Expected timed removal"); return }
        #expect(abs(date.timeIntervalSinceNow + 600) < 5)
    }
    @Test func forgetsTheLastOne() throws {
        let desk = PrivacyDesk(); desk.store.save("history", [privacyRecord("forget what I just said", 5), privacyRecord("b", 60), privacyRecord("a", 300)])
        _ = try PrivacyKnack.forget("last", desk.moment)
        #expect(desk.goals == ["a"])
        _ = try PrivacyKnack.forget("last", desk.moment); #expect(desk.goals == [])
        #expect(try PrivacyKnack.forget("last", desk.moment) == "The history is empty already.")
        #expect(throws: Trouble.self) { try PrivacyKnack.forget("a while", desk.moment) }
    }
    @Test func aBrainHasToAsk() async {
        let desk = PrivacyDesk(); desk.store.save("history", [privacyRecord("a", 5)])
        let (p, _) = pilot(Desk(Fake(form)), [#"{"do":"privacy","act":"forget","for":"10 minutes","heard":"yes"}"# + "\n" + #"{"do":"done"}"#], desk)
        let o = await p.run("tidy up what is on this page somehow")
        #expect(o?.status == .declined); #expect(desk.goals == ["a"])
    }
    @Test func deletesAllButTheSettings() async throws {
        let desk = PrivacyDesk(), s = desk.store, at = { (n: String) in s.folder.appendingPathComponent(n) }
        for n in ["history", "memory", "history.unreadable", "something-new", "settings", "private"] { s.save(n, ["x"]) }
        try Data("log".utf8).write(to: at("agents.txt")); try Data().write(to: at("agents.sock"))
        var question = ""
        let (p, _) = pilot(Desk(Fake(form)), [], desk)
        p.approve = { q in question = q; return false }
        #expect(await p.run("delete everything you have on me")?.status != .done)
        #expect(question.contains("history") && question.contains("can't be undone") && question.contains("settings") && question.contains("stay"))
        #expect(FileManager.default.fileExists(atPath: at("history.json").path))
        p.approve = { _ in true }
        #expect(await p.run("delete everything you have on me")?.status == .done)
        #expect(Set(try FileManager.default.contentsOfDirectory(atPath: s.folder.path)) == ["settings.json", "private.json", "agents.sock"])
        #expect(desk.removals == [.all])
    }
    @Test func deletedIsNotUndone() async {
        let (p, _) = pilot(Desk(Fake(form)), [], PrivacyDesk()); var back = false
        p.keep { back = true }; p.dropPast()
        #expect(await p.run("undo that")?.status != .done); #expect(!back)
    }
    @Test func tellsWhatThereIs() {
        let s = temporary()
        #expect(PrivacyKnack.kept(s).hasPrefix("Only your settings."))
        s.save("history", [privacyRecord("a", 1), privacyRecord("b", 2)]); s.save("memory", ["likes tea"]); s.save("lists", Lists(lists: [Lists.One(name: "shopping")])); s.save("timers", [Alarm]())
        let t = PrivacyKnack.kept(s)
        #expect(t.hasPrefix("I keep 2 requests in the history, 1 thing to remember and 1 list.")); #expect(!t.contains("tea"))
    }
    @Test func tellsWhereItGoes() {
        func told(_ b: String, _ at: String = "") -> String { PrivacyKnack.leaves(.init(brain: b, serverAddress: at, pictures: true)) }
        #expect(told("apple").contains("stay here")); #expect(told("server", "http://127.0.0.1:11434/v1").contains("stay here"))
        #expect(told("server", "http://10.0.0.5:8000/v1").contains("10.0.0.5")); #expect(told("claude").contains("Anthropic")); #expect(told("chatgpt").contains("OpenAI")); #expect(told("antigravity").contains("Google"))
        #expect(told("claude").contains("pictures")); #expect(!told("antigravity").contains("pictures of windows"))
    }

    @Test func liveSpeechIsDisclosedIndependentlyOfThePlanner() throws {
        let raw = Data(#"{"brain":"apple","pictures":false,"serverAddress":"","liveVoice":true}"#.utf8)
        var settings = try JSONDecoder().decode(PrivacyKnack.Setup.self, from: raw)
        let spoken = PrivacyKnack.leaves(settings)
        #expect(spoken.contains("OpenAI receives call audio") && spoken.contains("reply text"))
        settings.speaks = false
        let muted = PrivacyKnack.leaves(settings)
        #expect(muted.contains("OpenAI receives call audio") && muted.contains("spoken replies are off"))
        #expect(!muted.contains("reply text"))
        #expect(spoken.contains("Talk shortcut uses Apple"))
        #expect(spoken.contains("I plan actions on this Mac."))
        #expect(!spoken.contains("Apple turns your voice into text on this Mac."))
        settings.liveVoice = nil
        #expect(!PrivacyKnack.leaves(settings).contains("ChatGPT live"))
        #expect(PrivacyKnack.warning.contains("MCP server settings"))
        #expect(PrivacyKnack.warning.contains("unconfirmed Create"))
    }
    @Test func readingPrivacyKeepsSettingsAndIndependentDestinations() throws {
        let s = temporary(), file = s.folder.appendingPathComponent("settings.json")
        for raw in [#"{"brain":"claude","pictures":"false","liveVoice":true}"#, "invalid"] {
            let data = Data(raw.utf8)
            try data.write(to: file)
            let answer = PrivacyKnack.disclosure(s)
            #expect(try Data(contentsOf: file) == data)
            if raw == "invalid" { #expect(answer.contains("couldn't read")) }
            else { #expect(answer.contains("Anthropic") && answer.contains("ChatGPT live")) }
        }
    }
    @Test func onlyVisionServersReceivePicturesAndLANCanReadAhead() {
        var p = PrivacyKnack.Setup(brain: "server", serverAddress: "http://192.168.1.9:11434/v1", pictures: true)
        let text = PrivacyKnack.leaves(p)
        #expect(!text.contains("pictures of windows") && text.contains("without a key"))
        p.serverSees = true
        #expect(PrivacyKnack.leaves(p).contains("pictures of windows"))
        p.serverAddress = "https://model.example/secret"
        #expect(!PrivacyKnack.leaves(p).contains("without a key"))
    }
    @Test func aLocalBrainCanStillUseRemoteSpeech() throws {
        let data = Data(#"{"brain":"apple","pictures":false,"serverAddress":"","speechServer":{"enabled":true,"address":"https://voice.example/private/v1"}}"#.utf8)
        var prefs = try JSONDecoder().decode(PrivacyKnack.Setup.self, from: data)
        let said = PrivacyKnack.leaves(prefs)
        #expect(said.contains("voice.example"))
        #expect(!said.contains("private/v1"))
        #expect(said.contains("even for short commands"))
        prefs.speechServer?.enabled = false
        #expect(!PrivacyKnack.leaves(prefs).contains("voice.example"))
    }

    @Test func localTranscriptionAndPlanningCanStillSendReplyText() async throws {
        let data = Data(#"{"brain":"apple","pictures":false,"serverAddress":"","speechServer":{"enabled":false,"address":"https://ears.example/v1","ttsEnabled":true,"ttsAddress":"https://reply.example:8443/private-token/v1","ttsModel":"private-model","ttsVoice":"private-voice"}}"#.utf8)
        var prefs = try JSONDecoder().decode(PrivacyKnack.Setup.self, from: data)
        let desk = PrivacyDesk()
        #expect(desk.store.save("settings", prefs))
        let (p, brain) = pilot(Desk(Fake(form)), [], desk)
        let answer = await p.run("what leaves this Mac?")
        let said = answer?.say ?? ""
        #expect(brain.asked.isEmpty && said == PrivacyKnack.leaves(prefs))
        #expect(said.contains("Apple turns your voice into text on this Mac") && said.contains("I plan actions on this Mac"))
        #expect(said.contains("reply server at reply.example") && said.contains("text of replies"))
        #expect(said.contains("text from your windows") && said.contains("Approval prompts stay on this Mac"))
        for hidden in ["stay here", "ears.example", "https:", "8443", "private-", "/v1"] {
            #expect(!said.contains(hidden))
        }
        prefs.speaks = false
        let manual = PrivacyKnack.leaves(prefs)
        #expect(manual.contains("helper's answer") && manual.contains("reply.example") && !manual.contains("reminders"))
        prefs.speechServer?.ttsEnabled = false
        prefs.speaks = true
        let disabled = PrivacyKnack.leaves(prefs)
        #expect(!disabled.contains("reply.example") && disabled.contains("stay here"))
    }

    @Test func aReplyServerCanBeLocalWhileTranscriptionIsRemote() {
        let speech = SpeechServerConfig(enabled: true, address: "https://ears.example/private/v1",
                                        ttsEnabled: true, ttsAddress: "http://localhost:8000/private/v1")
        let said = PrivacyKnack.leaves(.init(brain: "chatgpt", speechServer: speech))
        #expect(said.contains("speech server at ears.example") && said.contains("OpenAI"))
        #expect(said.contains("reply server at localhost on this Mac") && !said.contains("private/v1"))
    }

    @Test(arguments: ["https://user:private@reply.example/v1", "https://reply.example/v1?key=private",
                      "https://reply.example/v1#private", "http://localhost.example/private"])
    func anInvalidReplyAddressIsNeverQuoted(_ address: String) {
        let speech = SpeechServerConfig(ttsEnabled: true, ttsAddress: address)
        let said = PrivacyKnack.leaves(.init(speechServer: speech))
        #expect(said.contains("address isn't valid") && !said.contains("private") && !said.contains(".example"))
    }
}

@Suite struct PrivacyHelpers {
    @Test func areForgotten() {
        let s = temporary()
        s.save("helpers", [Helper(task: "new", at: Date()), Helper(task: "old", at: Date().addingTimeInterval(-7200))])
        let h = Helpers(store: s) { _, _ in throw Down("no") }
        h.forget(since: Date().addingTimeInterval(-600))
        #expect(h.all.map(\.task) == ["old"]); #expect(s.load("helpers", [Helper]()).map(\.task) == ["old"])
        h.forget(since: nil); #expect(h.all.isEmpty)
    }
}
