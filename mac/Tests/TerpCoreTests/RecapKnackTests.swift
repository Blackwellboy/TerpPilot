import Foundation
import Testing
@testable import TerpCore

private var utc: Calendar { var c = Calendar(identifier: .gregorian); c.timeZone = TimeZone(identifier: "UTC")!; return c }
private let recapNow = ISO8601DateFormatter().date(from: "2026-12-23T15:00:00Z")!          // a Wednesday
private func recapRecord(_ goal: String, _ say: String = "Done", ago: Double = 60, _ status: Pilot.Status = .done, steps: [String] = [], model: Bool = false, app: String = "Notes") -> Record {
    Record(at: recapNow.addingTimeInterval(-ago), goal: goal, say: say, status: status, steps: steps, ms: 1000, usedModel: model, app: app)
}
private func recapMoment(_ l: [Record] = [], _ s: Screen? = nil, closed: [String] = []) -> Moment {
    let store = temporary(); if !l.isEmpty { store.save("history", l) }
    return Moment(screen: s, store: store, isPrivate: { closed.contains($0) })
}
private func recapSay(_ of: String, _ when: String, _ m: Moment) throws -> String { try RecapKnack.recap(of, when, m, now: recapNow, calendar: utc) }
private func recapSay(_ of: String, _ m: Moment) throws -> String { try recapSay(of, "", m) }

@Suite struct RecapWords {
    @Test(arguments: [("What did you just do?", "just"), ("what did you do", "just"), ("Say that again, please.", "again"), ("repeat that", "again"), ("What did you say?", "again"), ("what did I just say", "mine"),
                      ("What did I ask you today?", "asked"), ("what did you do this morning?", "did"), ("what have you done so far today", "did"), ("how much have I used you today?", "used"), ("how many things did I ask you yesterday", "used")])
    func history(_ t: String, _ of: String) { let k = Knacks.asked(t); #expect(k?["do"] == "recap" && k?["of"] == of) }
    @Test func times() {
        #expect(Knacks.asked("What did you do this morning?")?["when"] == "this morning")
        #expect(Knacks.asked("how many questions did I ask you in the last hour")?["when"] == "in the last hour")
        #expect(Knacks.asked("How much have I used you?")?["when"] == nil)
    }
    @Test(arguments: [("Copy that answer.", "copyanswer"), ("copy your last answer to the clipboard", "copyanswer"), ("What can you do?", "tips"), ("help", "tips"), ("what can I say here", "tips"), ("What can you do for me?", "tips"),
                      ("What changed since I last looked?", "whatchanged"), ("what's new since last time", "whatchanged"), ("what has changed here", "whatchanged")])
    func others(_ t: String, _ act: String) { #expect(Knacks.asked(t)?["do"] == act) }
    @Test(arguments: ["help me write a letter", "open help", "click help", "what can you do about this error", "what did you do to my file", "what did Ada ask you today", "what did I do yesterday", "copy that", "copy the answer", "copy the response", "copy this",
                      "what's new", "what changed", "what changed in the contract since last year", "repeat", "repeat this song", "say hello again to Ada", "how much did I spend today", "how much have I used today", "what did you say about the invoice",
                      "what did you just do and open mail", "how often do you update", "show me the history", "write what did you just do", "search for what can you do", "what is this page about", "what did you do on Monday"])
    func notTheirs(_ t: String) { #expect(RecapKnack.step(Reflexes.plain(t)) == nil) }
    @Test func oneRequest() { #expect(Reflexes.parts("What did you do this morning?").count == 1); #expect(reflex("what can you do", nil) == .step(["do": "tips"])) }
    @Test func askedFirst() {
        let k = RecapKnack()
        #expect(k.question(Step(["do": "recap", "of": "did"]), spoken: "summarize this page") != nil)
        #expect(k.question(Step(["do": "recap", "of": "did"]), spoken: "read my last mail from yesterday") != nil)
        for t in ["what did you do about the invoice yesterday", "did I ask you about the invoice", "when have I told you about Ada"] { #expect(k.question(Step(["do": "recap", "of": "asked"]), spoken: t) == nil, "\(t)") }
        #expect(k.question(Step(["do": "copyanswer"]), spoken: "what is this page about") != nil)
        for (t, s) in [("what did you just do", ["do": "recap", "of": "just"]), ("say that again", ["do": "recap", "of": "again"]), ("repeat that", ["do": "recap"]), ("how much have I used you today", ["do": "recap"]), ("copy that answer", ["do": "copyanswer"]), ("come again", ["do": "recap", "of": "again"])] {
            #expect(k.question(Step(s), spoken: t) == nil, "\(t)")
        }
    }
}

@Suite struct RecapHistory {
    let day = [recapRecord("what did you do today", "This is a recap", ago: 10),
               recapRecord("Turn the volume to 30", "Volume 30", ago: 120, steps: ["Volume 30"], app: "Music"),
               recapRecord("Send the note", "Okay, I left it.", ago: 3 * 3600 + 60, .declined, model: true),
               recapRecord("What is this about?", "Espresso machines.", ago: 4 * 3600, .answer, model: true),
               recapRecord("Open mail", "Opened Mail", ago: 5 * 3600, steps: ["Opened Mail"]),
               recapRecord("Dark mode", "Dark mode", ago: 24 * 3600)]
    @Test func theLastThing() throws {
        #expect(try recapSay("just", recapMoment(day)) == "You asked “Turn the volume to 30”, 2 minutes ago. What I did: Volume 30.")
        #expect(try recapSay("mine", recapMoment(day)).contains("Turn the volume to 30"))
        let many = [recapRecord("Add an order", "Added it", steps: ["a", "b", "c", "d", "e"])]
        #expect(try recapSay("just", recapMoment(many)) == "You asked “Add an order”, a minute ago. What I did: a, b, c and 2 more steps. Then I said: Added it.")
    }
    @Test func again() throws {
        #expect(try recapSay("again", recapMoment(day)) == "This is a recap")
        #expect(try recapSay("again", recapMoment([recapRecord("say that again", "wrong"), recapRecord("copy that answer", "Copied"), recapRecord("what is it", "A form")])) == "A form")
    }
    @Test func spans() throws {
        let m = recapMoment(day)
        #expect(try recapSay("asked", "today", m) == "Today you asked me 4 things. The last were “What is this about?”, “Send the note” and “Turn the volume to 30”.")
        #expect(try recapSay("did", "this morning", m) == "This morning I did one thing for you and answered one question. It was “Open mail”. One was not finished, or I could not confirm it.")
        #expect(try recapSay("asked", "yesterday", m) == "Yesterday you asked me one thing: “Dark mode”.")
        #expect(try recapSay("asked", "last night", m) == "I have nothing in my history for last night.")
        #expect(try recapSay("asked", "in the last hour", m).contains("one thing"))
        #expect(throws: Trouble.self) { try recapSay("asked", "on Monday", m) }
        #expect(throws: Trouble.self) { try recapSay("asked", "last week", m) }
    }
    @Test func usage() throws {
        #expect(try recapSay("used", "today", recapMoment(day)) == "Today you asked me 5 things. 3 of them needed no model, and I worked for 5 seconds.")
        #expect(try recapSay("used", recapMoment(day)).hasPrefix("Since December 22 you asked me 6 things"))
    }
    @Test func fullHistoryIsNotAll() throws {
        let l = (0..<500).map { recapRecord("thing \($0)", ago: Double($0)) }
        #expect(try recapSay("asked", "today", recapMoment(l)).contains("does not go back further"))
    }
    @Test func empty() { #expect(throws: Trouble.self) { try recapSay("just", recapMoment()) } }
    @Test func privateAppsGiveNothing() throws {
        let m = recapMoment([recapRecord("open my balance", "412 dollars", app: "Chase"), recapRecord("open mail")], closed: ["Chase"])
        for of in ["just", "again", "mine"] { #expect(throws: Trouble.self) { try recapSay(of, m) } }
        #expect(try recapSay("asked", "today", m) == "Today you asked me one thing: “open mail”.")
        #expect(throws: Trouble.self) { try RecapKnack().serve(Step(["do": "copyanswer"]), m) }
    }
    @Test func onlyRead() throws {
        let m = recapMoment(day), f = m.store.folder.appendingPathComponent("history.json"), before = try Data(contentsOf: f)
        for of in ["just", "again", "mine", "asked", "did", "used"] { _ = try recapSay(of, m) }
        #expect(try Data(contentsOf: f) == before)
        #expect(try FileManager.default.contentsOfDirectory(atPath: m.store.folder.path) == ["history.json"])
    }
    @Test func practiceLeavesTheClipboard() { #expect(throws: Trouble.self) { try RecapKnack().serve(Step(["do": "copyanswer"]), recapMoment(day)) } }
    @Test func wholeJob() async {
        let store = temporary(); store.save("history", [recapRecord("open mail", "Opened Mail")])
        let s = MacServices(store: store, practice: true), (p, b) = pilot(Desk(Fake(form)), [], s), o = await p.run("Say that again")
        #expect(withExtendedLifetime(s) { o?.say } == "Opened Mail" && b.asked.isEmpty)
    }
}

@Suite struct RecapTips {
    private func at(_ bundle: String, _ url: String = "") -> RecapKnack.Place { let s = Fake(form); s.bundle = bundle; s.url = url; s.isBrowser = !url.isEmpty; return RecapKnack.place(s) }
    @Test func places() {
        #expect(at("com.apple.Safari", "https://example.com") == .browser); #expect(at("com.apple.Safari", "https://www.youtube.com/watch?v=1") == .video)
        #expect(at("com.google.Chrome", "https://mail.google.com/mail/u/0/#inbox") == .mail); #expect(at("com.google.Chrome", "https://notyoutube.com/watch") == .browser)
        #expect(at("com.apple.mail") == .mail); #expect(at("com.apple.finder") == .files); #expect(at("com.apple.Terminal") == .terminal)
        #expect(at("com.apple.TextEdit") == .editor); #expect(at("com.spotify.client") == .music); #expect(at("test.other") == .any); #expect(RecapKnack.place(nil) == .any)
    }
    @Test func differentEachTime() {
        for l in RecapKnack.examples.values {
            #expect(Set(l).count == l.count && l.count % 2 == 0)
            let a = RecapKnack.pick(l, ["x", "y"], 0), b = RecapKnack.pick(l, ["x", "y"], 1)
            #expect(a.count == 3 && Set(a).isDisjoint(with: b))
        }
    }
    @Test func saysTheApp() {
        let s = Fake(form); s.app = "Music"; s.bundle = "com.apple.Music"
        let a = RecapKnack.tips(recapMoment([], s)), b = RecapKnack.tips(recapMoment([], s))
        #expect(a.hasPrefix("In Music, try “") && a != b)
        #expect(!RecapKnack.tips(recapMoment([], s, closed: ["Music"])).contains("In Music"))
    }
    /// What is said to work without a model does.
    @Test(arguments: ["skip ahead 30 seconds", "jump to 2:30", "skip the ad", "go back a minute", "start it over", "full screen", "new tab", "show numbers", "pause", "next song", "turn the volume to 30", "quieter", "louder", "scroll to the top", "turn on dark mode",
                      "set a timer for ten minutes", "remind me in one hour to answer this", "remind me in ten minutes to call mom", "search YouTube for lofi", "how do I print this?", "how do I export this?", "how do I rename this?"])
    func understood(_ t: String) {
        let s = Fake(form); s.isBrowser = true; s.url = "https://www.youtube.com/watch?v=1"; s.menus = [["File", "Print…"], ["File", "Export…"], ["File", "Rename"]]
        #expect(reflex(t, s) != nil)
    }
    @Test func sideBySide() { #expect(Reflexes.arrange(Reflexes.plain("Safari left, Notes right"))?.count == 2) }
    @Test func kept() { #expect(Reflexes.kept("remember that my locker is 12") != nil); #expect(Reflexes.kept("when I say tea time, open Music and turn the volume to 20")?.strings("goals").count == 2) }
}

@Suite struct RecapChanges {
    private func line(_ i: Int, _ t: String) -> Row { Row(id: i, kind: .text, label: t) }
    @Test func news() throws {
        let s = Fake(form), seen = RecapKnack.Seen(), m = recapMoment([], s)
        #expect(try RecapKnack.changed(m, now: recapNow, seen: seen).contains("have not looked at this window before"))
        #expect(try RecapKnack.changed(m, now: recapNow.addingTimeInterval(5), seen: seen) == "Since a moment ago, nothing I can read here has changed.")
        s.rows.append(line(9, "Ada: lunch?"))
        #expect(try RecapKnack.changed(m, now: recapNow.addingTimeInterval(305), seen: seen) == "Since I looked 5 minutes ago, one line is new or different: “Ada: lunch?”.")
        s.rows.removeAll { $0.id == 9 || $0.id == 2 }
        #expect(try RecapKnack.changed(m, now: recapNow.addingTimeInterval(306), seen: seen) == "Since a moment ago, nothing is new. 2 lines from before are not there any more.")
        s.rows = (0..<6).map { line($0, "other \($0)") }; _ = try RecapKnack.changed(m, now: recapNow, seen: seen)
        s.rows = (0..<6).map { line($0, "next \($0)") }
        #expect(try RecapKnack.changed(m, now: recapNow, seen: seen).contains("almost everything"))
        #expect(try FileManager.default.contentsOfDirectory(atPath: m.store.folder.path).isEmpty)
    }
    @Test func anotherPageIsNoNews() throws {
        let s = Fake(form), seen = RecapKnack.Seen(), m = recapMoment([], s); s.isBrowser = true; s.url = "https://a.example/1"
        _ = try RecapKnack.changed(m, seen: seen); s.url = "https://a.example/2"
        #expect(try RecapKnack.changed(m, seen: seen).contains("not looked at this page before"))
        s.url = "https://a.example/1#top"; #expect(try RecapKnack.changed(m, seen: seen).contains("nothing I can read"))
    }
    @Test func privateGivesNothing() {
        let s = Fake(form), t = Fake(form), u = Fake(form); s.cover = Shut(name: "Chase"); t.app = "Chase"; u.isBrowser = true; u.url = "https://www.chase.com/x"
        for x in [s, t, u] { #expect(throws: Trouble.self) { try RecapKnack.changed(recapMoment([], x, closed: ["Chase", "chase.com"]), seen: .init()) } }
        #expect(throws: Trouble.self) { try RecapKnack.changed(recapMoment(), seen: .init()) }
    }
    @Test func onlyTwelve() {
        let seen = RecapKnack.Seen()
        for i in 0..<14 { _ = seen.swap(i, .init(at: recapNow.addingTimeInterval(Double(i)), lines: [])) }
        #expect(seen.swap(13, .init(at: recapNow, lines: [])) != nil); #expect(seen.swap(0, .init(at: recapNow, lines: [])) == nil)
    }
}
