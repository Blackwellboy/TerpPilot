import Foundation
import Testing
@testable import TerpCore

// What the windows show: the examples, the plans beside the timers, the search, and what was asked before.

private func sayingsPage() -> Fake {
    let f = Fake([Row(id: 1, kind: .field, label: "Search"), Row(id: 2, kind: .button, label: "Save"), Row(id: 3, kind: .slider, label: "Seek slider", value: "60")])
    f.app = "Safari"; f.isBrowser = true; f.url = "https://www.youtube.com/watch?v=abc"; f.menus = [["File", "Export…"]]
    return f
}
/// The ways a sentence goes that ask no model.
private func sayingIsFree(_ t: String) -> Bool {
    if Words.isStop(t) || Words.mode(t) != nil || Reflexes.kept(t) != nil || Knacks.asked(t) != nil || Reflexes.react(t) != nil { return true }
    let f = sayingsPage(), d = Desk(f)
    if t == "Press Enregistrer" { f.rows.append(Row(id: 4, kind: .button, label: "Enregistrer")) }
    d.apps = ["calculator", "music", "safari", "notes"]
    return Reflexes.find(t, screen: f, desktop: d) { f.rows } != nil
}

@Suite struct WindowsShowSayings {
    @Test func frenchCatalogue() {
        let groups = Sayings.with("", language: .fr)
        #expect(groups.count == Sayings.groups.count)
        let rows = groups.flatMap(\.all)
        #expect(rows.count == Sayings.groups.flatMap(\.all).count)
        #expect(Set(rows.map(\.text)).count == rows.count)
        #expect(Sayings.with("ecran capture", language: .fr).flatMap(\.all).isEmpty == false)
        #expect(Sayings.with("appels", language: .fr).first { $0.title == "Appels" }?.all.count == 4)
        for (en, fr) in zip(Sayings.groups, groups) {
            #expect(en.title != fr.title)
            for (original, row) in zip(en.all, fr.all) {
                #expect(original.text != row.text || row.text == "Pause")
                let command = Sayings.resolve(Words.mend(row.text), language: .fr)
                #expect(sayingIsFree(command) == original.free, "\(row.text) -> \(command)")
                #expect(Sayings.resolve(row.text, language: .en) == row.text)
                let spoken = row.text.lowercased().replacingOccurrences(of: "’", with: "'").replacingOccurrences(of: " ?", with: "") + "."
                #expect(Sayings.resolve(Words.mend(spoken), language: .fr) == command, "\(row.text)")
                if original.free { #expect(command != row.text || row.text == "Pause") }
            }
        }
        for phrase in ["Qui l’appelle", "Musique", "Ne quitte pas l’appel", "Quitte l’appel ?", "Écris coupe mon micro", "Installe VLC et ouvre Notes", "N’installe pas VLC", "Safari à gauche, Notes à droite ?"] {
            #expect(Sayings.resolve(phrase, language: .fr) == phrase)
        }
        #expect(Sayings.resolve("Mets le volume à trente.", language: .fr) == "Turn the volume to 30")
        #expect(Sayings.resolve("Insère mon adresse", language: .fr) == "Type the snippet called mon adresse")
    }

    @Test(arguments: Sayings.groups.flatMap(\.all)) func isWhatItSays(_ s: Saying) { #expect(sayingIsFree(s.text) == s.free) }
    @Test func everyKnackHasOne() {
        let acts = Set(Sayings.groups.flatMap(\.all).compactMap { Knacks.asked($0.text)?["do"] })
        for k in Knacks.all where !(k is DiagramKnack) { #expect(!k.acts.isDisjoint(with: acts), "\(k.acts)") }          // a diagram is always drawn by a brain
    }
    @Test func noneTwice() { let all = Sayings.groups.flatMap(\.all).map(\.text); #expect(Set(all).count == all.count); #expect(Set(Sayings.groups.map(\.title)).count == Sayings.groups.count) }
    @Test func search() {
        #expect(Sayings.with("").count == Sayings.groups.count)
        #expect(Sayings.with("mom remind").flatMap(\.all).map(\.text) == ["Remind me in ten minutes to call mom"])
        #expect(Sayings.with("calls").first { $0.title == "Calls" }?.all.count == 4)
        #expect(Sayings.with("zebra").isEmpty)
    }
}

@Suite struct WindowsShowPlans {
    private var cal: Calendar { var c = Calendar(identifier: .gregorian); c.timeZone = TimeZone(identifier: "America/New_York")!; return c }
    @Test func rowsAndCancel() throws {
        let c = cal, now = c.date(from: DateComponents(year: 2026, month: 12, day: 23, hour: 14))!, store = temporary(), k = AgendaKnack(now: { now }, calendar: { c })
        #expect(k.rows(store).isEmpty)
        store.save(AgendaKnack.file, PlanBook(plans: [
            Plan(kind: .run, what: "open my calendar", at: now + 90000, hour: 15, minute: 0, days: [0, 1, 2, 3, 4]), Plan(kind: .reminder, what: "to call Sam", at: now + 7200), Plan(kind: .alarm, what: "", at: now + 3600),
        ]))
        let r = k.rows(store)
        #expect(r.map(\.title) == ["Alarm", "Call Sam", "Open my calendar"]); #expect(r.map(\.icon) == ["alarm", "bell", "repeat"])
        #expect(r.map(\.when) == ["At 3:00 PM", "At 4:00 PM", "Every weekday at 3:00 PM"])
        try AgendaKnack.cancel(r[1].id, store)
        #expect(k.rows(store).map(\.title) == ["Alarm", "Open my calendar"])
        #expect(throws: Trouble.self) { try AgendaKnack.cancel(r[1].id, store) }
    }
}

@Suite struct WindowsShowPast {
    private func record(_ goal: String, _ say: String = "", _ steps: [String] = []) -> Record { Record(at: Date(timeIntervalSince1970: 0), goal: goal, say: say, status: .done, steps: steps, ms: 1, usedModel: false, app: "Notes") }
    @Test func upAndDown() {
        let past = Recall.past([record("open Mail"), record("Open  mail"), record("mute"), record("")])
        #expect(past == ["open Mail", "mute"])
        var r = Recall()
        #expect(r.down(past, now: "dra") == nil)
        #expect(r.up(past, now: "dra") == "open Mail"); #expect(r.up(past, now: "open Mail") == "mute"); #expect(r.up(past, now: "mute") == nil)
        #expect(r.down(past, now: "mute") == "open Mail"); #expect(r.down(past, now: "open Mail") == "dra"); #expect(r.down(past, now: "dra") == nil)
        #expect(r.up([], now: "x") == nil)
    }
    @Test func changedOnTheWay() {
        var r = Recall(); let past = ["open Mail", "mute"]
        _ = r.up(past, now: "")
        #expect(r.up(past, now: "open Maps") == "open Mail"); #expect(r.down(past, now: "open Mail") == "open Maps")          // nothing written is lost
        #expect(r.up(past, now: "open Mail") == "mute"); #expect(r.down(past, now: "mute") == "open Mail")
    }
    @Test func search() {
        let r = record("Open the café page", "It is open", ["Pressed “Menu”"])
        for t in ["", "cafe open", "MENU", "notes page"] { #expect(r.has(t)) }
        #expect(!r.has("cafe closed"))
    }
    @Test func aFileOfItsOwn() throws {
        let folder = temporary().folder, r = record("open Mail/Inbox?", "It is open", ["Opened Mail"])
        let a = try r.save(in: folder), b = try r.save(in: folder)
        #expect(a.lastPathComponent == "Open MailInbox.txt" && b.lastPathComponent == "Open MailInbox 2.txt")
        #expect(r.written(TimeZone(identifier: "UTC")!) == "1970-01-01 00:00, Notes\n\nYou: open Mail/Inbox?\nTerp: It is open\n\n1. Opened Mail\n")
    }
}
