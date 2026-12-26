import CoreGraphics
import Foundation
import Testing
@testable import TerpCore

private func button(_ n: String) -> Row { Row(id: 1, kind: .button, label: n) }

@Suite struct MoreThatAsks {
    @Test(arguments: ["Purge", "Unpublish", "Close without saving", "Start my free trial", "Start free trial", "Start 7-day free trial", "Renew now", "Upgrade now", "Upgrade to Pro", "Upgrade", "Top up", "Add funds", "Deposit", "Pre-order now", "Complete payment",
                      "Place your bid", "End all sessions", "Restore defaults", "Roll back", "Update now", "Add to Chrome", "Add extension", "Make public", "Create pull request", "Start stream", "Start streaming", "Resend", "Revoke", "Unblock", "Trust this computer", "Trust",
                      "Turn off firewall", "Turn Off FileVault…", "Disable two-factor", "Change password", "Generate new token", "Create API key", "Continue with Google", "Sign in with Apple", "Log in with GitHub", "Get", "Redeem", "Use this card"])
    func english(_ n: String) { #expect(Gate.press(button(n), nil) != nil) }
    @Test(arguments: ["Nicht speichern", "Kündigen", "Jetzt bestellen", "Überschreiben", "Se désabonner", "Ne pas enregistrer", "Darse de baja", "Cerrar sesión", "Disdici", "Kaydetme", "Teilen", "Freigeben", "Posten", "Buchen", "Zahlungspflichtig buchen", "Bestellung aufgeben", "Einreichen", "Abschicken", "Nicht sichern", "Papierkorb entleeren", "Partager", "Soumettre", "Réserver", "Vider la corbeille", "Compartir", "Reservar", "Vaciar papelera", "Condividi", "Prenota", "Svuota il cestino", "Compartilhar", "Submeter", "Esvaziar a lixeira", "注文", "ログアウト", "주문하기", "退出登录", "Выйти", "Заказать"])
    func abroad(_ n: String) { #expect(Gate.press(button(n), nil) != nil) }
    @Test(arguments: ["Get help", "Get started", "Order by name", "Update", "Updated today", "Upgrade guide", "Password", "Show password", "Forgot password?", "New document", "New folder", "Create", "Save", "Add to favorites", "Add row", "Start", "Start timer", "Trusted devices",
                      "Token count", "Sign in", "Public holidays", "Trial balance", "Protection level", "Continue", "Enable dark mode", "Turn on captions", "Turn off notifications", "Restore window", "Use this template", "Deposits", "Streaming quality", "Ordina per nome", "Commander", "Mitteilen", "Sichern", "Reservierungen", "Papierkorb", "Bücher", "Poster", "Compartimento"])
    func harmless(_ n: String) { #expect(Gate.press(button(n), nil) == nil) }
    @Test func okayMeansWhatStandsAbove() {
        for t in ["Your card will be billed monthly.", "Your changes will be lost.", "You will be signed out of all devices.", "The page will go public."] {
            let s = Fake([button("OK")]); s.dialog = [t]
            #expect(Gate.risk(Step(["do": "click", "id": 1]), s, typed: nil)?.contains(t) == true)
        }
        let s = Fake([button("OK")]); s.dialog = ["The export is finished."]
        #expect(Gate.risk(Step(["do": "click", "id": 1]), s, typed: nil) == nil)
    }
    @Test func inAGame() {
        #expect(Gate.reach(["Upgrade now"], on: "", playing: true) == nil)              // a tower, not a plan
        #expect(Gate.reach(["Start free trial"], on: "", playing: true) != nil)
        #expect(Gate.reach(["Add funds"], on: "", playing: true) != nil)
    }
}

@Suite struct WhatAPressDid {
    static let sheet = [Row(id: 1, kind: .field, label: "Phone"), Row(id: 2, kind: .button, label: "Save"), Row(id: 3, kind: .text, label: "New contact"), Row(id: 4, kind: .button, label: "Close")]
    private func lines(_ l: String...) -> String { l.joined(separator: "\n") }
    private let save = #"{"do":"click","id":2}"#, done = #"{"do":"done","say":"Saved","expect":[{"changed":0}]}"#

    @Test func aFormThatSaysNo() async {
        let s = Fake(Self.sheet), (p, b) = pilot(Desk(s), [lines(#"{"do":"set","id":1,"value":"555 0101"}"#, save, done), #"{"do":"ask","say":"Which country code?"}"#])
        s.onPress = { s, r in if r.label == "Save" { s.rows.append(Row(id: 9, kind: .text, label: "Please enter the country code")) } }
        let o = await p.run("save this contact with the phone 555 0101")
        #expect(o?.status == .ask); #expect(b.asked.count == 2); #expect(b.asked.last?.contains("Please enter the country code") == true)
    }
    @Test func theUserHearsWhatItSays() async {
        let s = Fake(Self.sheet), (p, _) = pilot(Desk(s), [lines(save, done), done])
        s.onPress = { s, _ in s.rows.append(Row(id: 9, kind: .text, label: "Phone is required")) }
        let o = await p.run("put this contact away for later somehow")
        #expect(o?.say.contains("Phone is required") == true)              // the brain says it is fine, but the words still stand there
    }
    @Test func ownWordsAreNoComplaint() async {
        let s = Fake([Row(id: 1, kind: .field, label: "Comment"), Row(id: 2, kind: .button, label: "Save")]), (p, b) = pilot(Desk(s), [lines(#"{"do":"set","id":1,"value":"The wrong key was missing"}"#, save, done)])
        s.onPress = { s, _ in s.rows.append(Row(id: 9, kind: .text, label: "The wrong key was missing")) }
        #expect(await p.run("put down that the wrong key was missing")?.status == .done); #expect(b.asked.count == 1)
    }
    @Test func notPressedTwice() async {
        let again = lines(save, done), s = Fake(Self.sheet), (p, b) = pilot(Desk(s), [again, again, again, again])
        _ = await p.run("put this contact away for later somehow")
        #expect(s.did.filter { $0 == "press Save" }.count == 1)
        #expect(b.asked[1].contains("Nothing in the window changed")); #expect(b.asked[2].contains("not pressed a second time"))
    }
    @Test func twiceIfThatWasTheWish() async {
        let s = Fake([Row(id: 2, kind: .button, label: "Stamp")]), (p, _) = pilot(Desk(s), [lines(save, save, #"{"do":"done","say":"Done"}"#)])
        _ = await p.run("stamp it twice for me somehow")
        #expect(s.did.count == 2)
    }
    @Test func moveUpThreeTimes() async {
        let s = Fake([Row(id: 2, kind: .button, label: "Move up"), Row(id: 3, kind: .text, label: "Place 4")]), (p, _) = pilot(Desk(s), [lines(save, save, save, #"{"do":"done","say":"First","expect":[{"shows":"Place 1"}]}"#)])
        s.onPress = { s, _ in s.rows[1].label = "Place \(4 - s.pressed.count)" }
        #expect(await p.run("that song should play first of all")?.status == .done); #expect(s.pressed.count == 3)
    }
    @Test func correctedAndPressedAgain() async {
        let s = Fake(Self.sheet), (p, _) = pilot(Desk(s), [lines(save, done), lines(#"{"do":"set","id":1,"value":"+49 555"}"#, save, #"{"do":"done","say":"Saved","expect":[{"shows":"Saved."}]}"#)])
        s.onPress = { s, _ in if s.rows[0].value.isEmpty { s.rows.append(Row(id: 9, kind: .text, label: "Phone is required")) } else { s.rows[4].label = "Saved." } }
        let o = await p.run("put this contact away, the phone is +49 555")
        #expect(o?.status == .done); #expect(o?.say == "Saved"); #expect(s.pressed.count == 2)
    }
    @Test func nothingIsPressedBehindADialog() async {
        let s = Fake(Self.sheet), (p, b) = pilot(Desk(s), [lines(save, #"{"do":"click","id":4}"#), #"{"do":"ask","say":"Replace it?"}"#])
        s.onPress = { s, _ in s.dialog = ["There is a contact with that name."] }
        let o = await p.run("put this contact away and close it then")
        #expect(o?.status == .ask); #expect(!s.did.contains("press Close")); #expect(b.asked.last?.contains("There is a contact with that name") == true)
    }
    @Test func anAlertInAWindowOfItsOwn() async {
        let s = Fake(Self.sheet), d = Desk(s), alert = Fake([Row(id: 1, kind: .text, label: "The disk is full. Try again?"), Row(id: 2, kind: .button, label: "Cancel")]); alert.key = 2; alert.dialog = ["The disk is full. Try again?"]
        let (p, b) = pilot(d, [lines(save, done), lines(#"{"do":"click","id":2}"#, #"{"do":"fail","say":"The disk is full"}"#)])
        s.onPress = { _, _ in d.front = alert }
        let o = await p.run("put this contact away for later somehow")
        #expect(o?.status == .fail); #expect(alert.did == ["press Cancel"]); #expect(b.asked.last?.contains("The disk is full") == true)
    }
    @Test func waitsWhileItSaves() async {
        await calm()
        let s = Fake(Self.sheet), (p, _) = pilot(Desk(s), [lines(save, #"{"do":"done","say":"Saved","expect":[{"shows":"All set"}]}"#)])
        s.onPress = { s, _ in
            s.rows.append(Row(id: 9, kind: .text, label: "Saving…"))
            // Change the screen on the next read, without racing a background
            // writer against the planner or depending on a spare dispatch thread.
            let ready = ContinuousClock.now.advanced(by: .milliseconds(2400))
            s.onRead = { view in if ContinuousClock.now >= ready { view.rows[4].label = "All set" } }
        }
        #expect(await p.run("put this contact away for later somehow")?.status == .done)
    }
    @Test func shortCommands() async {
        let s = Fake(Self.sheet), (p, b) = pilot(Desk(s), [])
        let idle = await p.run("press save")
        #expect(idle?.status == .done); #expect(idle?.say.contains("nothing in the window changed") == true); #expect(idle?.aloud == false)
        s.onPress = { s, _ in s.rows.append(Row(id: 9, kind: .text, label: "Phone is required")) }
        let no = await p.run("press save")
        #expect(no?.status == .unproven); #expect(no?.say.contains("Phone is required") == true); #expect(b.asked.isEmpty)
    }
    @Test(arguments: ["Invalid date", "The name is already taken", "Could not be sent", "Bitte geben Sie einen Namen ein", "Must be a number"]) func readsLikeANo(_ t: String) { #expect(Press.bad(t)) }
    @Test(arguments: ["Saved", "No errors", "0 problems found", "Without any issues", "3 orders", "Ada, Brass gear, 2"]) func doesNot(_ t: String) { #expect(!Press.bad(t)) }
}

@Suite struct WhatIsPrivate {
    private func says(_ t: String) -> String? { Reflexes.kept(t).flatMap { $0.act == "private" ? ($0.bool("list") ? "list" : ($0.bool("off") ? "open " : "shut ") + ($0.string("name") ?? "") + ($0.bool("sure") ? "" : "?")) : nil } }
    @Test(arguments: [("never look at Chase", "shut Chase"), ("Please never look at my bank again.", "shut bank"), ("Terp, never ever look inside Signal", "shut Signal"), ("don't look at chase.com", "shut chase.com"), ("don't look at chase dot com", "shut chase.com"),
                      ("stay out of Slack", "shut Slack?"), ("stay out of the Slack app", "shut Slack"), ("don't look at Slack any more", "shut Slack"), ("don't look at this site", "shut this"), ("never look at this app", "shut this app"), ("this window is private", "shut this"), ("keep this page private", "shut this"),
                      ("don't look at the price", "shut price?"), ("you can look at Chase again", "open Chase"), ("Chase isn't private any more", "open Chase?"), ("what's private?", "list"), ("What do you stay out of?", "list")])
    func said(_ t: String, _ want: String) { #expect(says(t) == want) }
    @Test(arguments: ["don't look at me", "never look at the screen", "never look at everything", "should you never look at Chase?", "look at Chase", "stay out of trouble", "never look back", "remember that I never look at Chase", "you can look at Chase", "find out what is private about this company"])
    func notSaid(_ t: String) { #expect(says(t) == nil) }

    private func hit(_ s: Shut, _ app: String, _ bundle: String, _ title: String, _ url: String = "", web: Bool = false) -> Bool { s.covers(app: app, bundle: bundle, title: title, url: url, browser: web) }
    @Test func sites() {
        let c = Shut(name: "chase.com"), chrome = "Google Chrome"
        for u in ["https://chase.com", "https://www.chase.com/login?x=1", "https://secure.chase.com/a", "http://CHASE.com:443/"] { #expect(hit(c, chrome, "g", "Sign in", u, web: true), "\(u)") }
        for u in ["https://purchase.com", "https://chase.com.example.org", "https://example.org/?to=chase.com", "https://chase.community"] { #expect(!hit(c, chrome, "g", "Chase review", u, web: true), "\(u)") }
        #expect(hit(c, chrome, "g", "Chase: accounts - Google Chrome", web: true)); #expect(!hit(c, chrome, "g", "Weather - Google Chrome", web: true))       // no address yet
        #expect(!hit(c, "Preview", "p", "Chase.pdf"))
        #expect(Shut.core("bbc.co.uk") == "bbc" && Shut.core("secure.chase.com") == "chase")
    }
    @Test func names() {
        let c = Shut(name: "Chase")
        #expect(hit(c, "Safari", "s", "Accounts", "https://secure.chase.com/", web: true)); #expect(hit(c, "Safari", "s", "Chase statement", "https://mail.example.com", web: true))
        #expect(hit(c, "Preview", "p", "Chase statement.pdf")); #expect(!hit(c, "Preview", "p", "Purchases.pdf")); #expect(!hit(c, "Safari", "s", "Purchase", "https://purchase.com", web: true))
        let k = Shut(name: "Slack", bundle: "com.slack"), n = Shut(name: "Notes", bundle: "com.apple.Notes")
        #expect(hit(k, "Slack", "com.slack", "general")); #expect(hit(k, "Safari", "s", "general", "https://app.slack.com/x", web: true)); #expect(!hit(k, "Mail", "m", "Slack invite"))
        #expect(hit(n, "Notes", "com.apple.Notes", "")); #expect(!hit(n, "Safari", "s", "Release notes", "https://example.com", web: true))
        #expect(!hit(Shut(name: "Google"), "Google Chrome", "g", "News - Google Chrome", "https://news.example.com", web: true))
    }
    private func services(_ store: Store = temporary()) -> MacServices { let m = MacServices(store: store, practice: true); m.app = { ["slack": ("Slack", "com.slack"), "research and development": ("Research and Development", "rd")][$0.lowercased()] }; return m }
    @Test func kept() throws {
        let store = temporary(), a = services(store)
        #expect(try a.shut("slack and chase.com") == "Okay, from now on I stay out of Slack. Okay, from now on I stay out of chase.com.")
        #expect(try a.shut("Slack").contains("already")); #expect(try a.shut("research and development").contains("Research and Development"))
        #expect(throws: Trouble.self) { try a.shut("ab") }; #expect(throws: Trouble.self) { try a.shut("  ") }
        let b = services(store)
        #expect(b.closed.all == [Shut(name: "Slack", bundle: "com.slack"), Shut(name: "chase.com"), Shut(name: "Research and Development", bundle: "rd")])
        #expect(b.isPrivate("chase", nil) && b.isPrivate("SLACK", nil) && !b.isPrivate("Mail", nil))
        b.remove(shut: b.closed.all[0]); #expect(services(store).closed.all.count == 2)
    }
    @Test func byVoice() async {
        let m = services(), d = Desk(Fake(form)), (p, b) = pilot(d, [], m); d.apps.insert("Slack")
        var asked: [String] = [], yes = false; p.approve = { asked.append($0); return yes }
        #expect(await p.run("stay out of Slack")?.status == .done); #expect(m.closed.all.map(\.name) == ["Slack"]); #expect(asked.isEmpty)
        #expect(await p.run("what's private?")?.say.contains("Slack") == true)
        #expect(await p.run("you can look at Slack again")?.status == .declined); #expect(m.closed.all.count == 1 && asked.count == 1)
        yes = true; #expect(await p.run("you can look at Slack again")?.status == .done); #expect(m.closed.all.isEmpty)
        #expect(await p.run("you can look at Slack again")?.status == .fail); #expect(asked.count == 2)
        #expect(b.asked.isEmpty)
        // Undo does not open it again.
        _ = await p.run("never look at Slack"); _ = await p.run("undo that"); #expect(m.closed.all.count == 1)
    }
    @Test func thisSite() async {
        let s = Fake(form), m = services(), (p, _) = pilot(Desk(s), [], m); s.isBrowser = true; s.app = "Safari"; s.bundle = "com.apple.Safari"; s.url = "https://www.chase.com/a"
        #expect(await p.run("don't look at this site")?.status == .done); #expect(m.closed.all == [Shut(name: "chase.com")])
        s.url = ""; #expect(await p.run("never look at this page")?.status == .fail); #expect(m.closed.all.count == 1)
    }
    @Test func aBrainCannotOpenIt() async {
        let m = services(), (p, _) = pilot(Desk(Fake(form)), [#"{"do":"private","name":"Slack","off":true}"#, #"{"do":"private","name":"Mail"}"#], m); _ = try? m.shut("Slack")
        var asked: [String] = []; p.approve = { asked.append($0); return false }
        #expect(await p.run("sort out these messages for me somehow")?.status == .declined); #expect(m.closed.all.count == 1 && asked.count == 1)
        #expect(await p.run("sort out these messages for me somehow")?.status == .declined); #expect(m.closed.all.count == 1 && asked.count == 2)          // nor close what nobody named
    }
    @Test func theBrainSeesNothingOfIt() async {
        let s = Fake([Row(id: 1, kind: .text, label: "Balance 4,210.55"), Row(id: 2, kind: .button, label: "Transfer")]), m = services(), (p, b) = pilot(Desk(s), [#"{"do":"click","id":2}"#, #"{"do":"fail","say":"That window is private"}"#], m)
        s.cover = Shut(name: "Chase"); s.title = Closed.title; b.sees = true
        var pictures = 0; p.sight = { _ in pictures += 1; return nil }
        let o = await p.run("how much money have I got in total right now?")
        #expect(o?.status != .done && o?.status != .answer); #expect(!b.asked.joined().contains("4,210")); #expect(!b.asked.joined().contains("Transfer")); #expect(s.did.isEmpty); #expect(pictures == 0)
    }
    @Test func otherThingsStillWork() async {
        let s = Fake(form), d = Desk(s), (p, _) = pilot(d, [], services()); s.cover = Shut(name: "Chase")
        #expect(await p.run("open calculator")?.status == .done); #expect(d.did == ["open calculator"])
    }
}

@Suite struct HalfASentence {
    @Test(arguments: [("Open", "Open what?"), ("Go", "Go what?"), ("Go to", "Go to what?"), ("Click on", "Click on what?"), ("okay, open the", "Open what?"), ("Sc", "I only caught “Sc”. Say it again?"), ("to..", "Say that again?"), ("Umm", "Say that again?"), ("uh, hmm", "Say that again?"),
                      ("Can you", "Go on?"), ("Can you?", "Go on?"), ("Could you please", "Go on?"), ("I want you", "Go on?"), ("I want you to", "Go on?"), ("No, I", "Go on?"), ("No I", "Go on?"), ("How about", "Go on?"), ("What about", "Go on?"), ("Hey, can you just", "Go on?"), ("I need you", "Go on?"), ("Let's", "Go on?"), ("Okay, so can you", "Go on?"), ("Maybe we could", "Go on?"), ("I", "Go on?"), ("If you could", "Go on?")])
    func stumps(_ t: String, _ q: String) { #expect(Words.stump(t) == q); #expect(Words.settles(t) > 1.5) }
    @Test(arguments: ["Open Brave", "Go back", "Homepage", "Browser", "No,", "hi", "OK", "7", "scroll down", "stop", "Add order", "go to the following", "Click on home", "what is this", "search for lofi",
                      "I want that", "I need it", "Can you hear me", "Are you there?", "Let's do it", "How about no", "What about this one", "I like it", "No, I don't", "I think so", "I did"])
    func enough(_ t: String) { #expect(Words.stump(t) == nil) }
    @Test func joined() {
        #expect(Words.whole("Open", "the browser") == "Open the browser"); #expect(Words.whole("Go to...", "Hacker News") == "Go to Hacker News")
        #expect(Words.whole("Open", "Open Brave") == "Open Brave"); #expect(Words.whole("Open", "never mind") == "never mind"); #expect(Words.whole("Sc", "scroll down") == "scroll down"); #expect(Words.whole("Homepage", "the browser") == "the browser")
        #expect(Words.whole("I want you to", "open Excel") == "I want you to open Excel")
        #expect(Words.whole("Can you?", "open Safari") == "Can you open Safari")
        #expect(Words.whole("How about", "scroll down") == "How about scroll down")
        #expect(Words.whole("Can you", "never mind") == "never mind")
        #expect(Words.whole("Can you", "stop") == "stop")
        #expect(Words.whole("Can you", "I want you") == "I want you")
        #expect(Words.whole("Can you", "Can you open Safari") == "Can you open Safari")
        #expect(Words.whole("I want you", "Could you open Excel") == "Could you open Excel")
        #expect(Words.whole("No, I", "scroll down") == "scroll down")
        #expect(Words.whole("No, I", "meant Safari") == "No, I meant Safari")
    }
    @Test func aPauseBeforeTheLastWord() {
        let at = Date()
        for (first, rest, full) in [
            ("And shut it…", "down", "And shut it down"),
            ("and shut it", "down the street", "and shut it down the street"),
            ("play a", "song on Spotify", "play a song on Spotify"),
            ("play a song by", "Alice", "play a song by Alice"),
            ("play a", "play a song", "play a song")
        ] {
            var pending = Words.Beginning()
            let held = pending.take(first, listening: true, at: at)
            let done = pending.take(rest, listening: true, at: at.addingTimeInterval(6))
            #expect(held == nil && done == full)
            #expect(!pending.waiting(at: at.addingTimeInterval(7)))
            #expect(Pilot.quitsOpenedApp(full) == (rest == "down"))
            #expect(Reflexes.wantsSong(full) == (rest == "play a song"))
        }
        var pending = Words.Beginning()
        let lead = pending.take("Can you?", listening: true, at: at)
        let more = pending.take("play a", listening: true, at: at.addingTimeInterval(3))
        let song = pending.take("song", listening: true, at: at.addingTimeInterval(6))
        #expect(lead == nil && more == nil && song == "Can you play a song")
        #expect(Reflexes.wantsSong(song ?? ""))
        #expect(Words.stump("write play a") == nil && Words.stump("don't shut it") == nil)
    }
    @Test func aFragmentDoesNotOwnTheNextRequest() {
        let at = Date()
        for start in ["and shut it", "play a", "play a song by"] {
            for next in ["stop", "cancel", "never mind", "no", "yes", "hang up", "open Safari", "could you scroll down", "and shut it down"] {
                var pending = Words.Beginning()
                _ = pending.take(start, listening: true, at: at)
                let command = pending.take(next, listening: true, at: at.addingTimeInterval(2))
                #expect(command == next && !pending.waiting(at: at.addingTimeInterval(3)))
            }
            var pending = Words.Beginning()
            _ = pending.take(start, listening: true, at: at)
            let word = start == "and shut it" ? "down" : start == "play a" ? "song" : "Alice"
            let expired = pending.take(word, listening: true, at: at.addingTimeInterval(12))
            #expect(expired == word)
        }
    }
    @Test func playCanBeAButtonOrTheStartOfASongRequest() {
        for words in ["Play", "Play me", "Please play", "Could you play me", "put on"] {
            #expect(Tongue.en.speechContinues(quietFor: 0.05, unchangedFor: 0.4, text: words))
            #expect(Tongue.en.speechContinues(quietFor: 0.1, unchangedFor: 0.9, text: words))
            #expect(!Tongue.en.speechContinues(quietFor: 0.45, unchangedFor: 0.9, text: words))
            #expect(!Tongue.en.speechContinues(quietFor: 0.1, unchangedFor: 4, text: words))
        }
        var pending = Words.Beginning()
        let play = pending.take("Play", listening: true)
        #expect(play == "Play" && !pending.waiting() && Words.settles("Play") < 0.8)
        let next = pending.take("Open Safari", listening: true)
        #expect(next == "Open Safari")
        for text in ["click Play", "type play", "stop", "scroll down"] {
            #expect(!Tongue.en.speechContinues(quietFor: 0.05, unchangedFor: 0.4, text: text))
        }
    }

    @Test func voiceStillQualifyingACommand() {
        for (head, tail) in [("and shut it", "down"), ("play a", "song")] {
            var pending = Words.Beginning()
            _ = pending.take(head, listening: true)
            #expect(Tongue.en.speechContinues(quietFor: 0.05, unchangedFor: 0.9, text: tail, beginning: pending))
            #expect(!Tongue.en.speechContinues(quietFor: 0.6, unchangedFor: 0.9, text: tail, beginning: pending))
            let command = pending.take(tail, listening: true)
            #expect(command == head + " " + tail)
        }
        #expect(Tongue.en.speechContinues(quietFor: 0.05, unchangedFor: 0.9, text: "play a song"))
        #expect(!Tongue.en.speechContinues(quietFor: 0.05, unchangedFor: 4, text: "play a song"))
        #expect(!Tongue.en.speechContinues(quietFor: 0.05, unchangedFor: 0.4, text: "scroll down"))
        #expect(Words.settles("play a song") < 0.8 && Words.settles("and shut it down") < 0.8)
    }
    @Test func noBrainIsAsked() async {
        let (p, b) = pilot(Desk(Fake(form)), [#"{"do":"click","id":2}"#])
        let o = await p.run("Open"); #expect(o?.status == .ask && o?.say == "Open what?"); #expect(b.asked.isEmpty)
        let o2 = await p.run("I want you"); #expect(o2?.status == .ask && o2?.say == "Go on?"); #expect(b.asked.isEmpty)
        let o3 = await p.run("Can you"); #expect(o3?.status == .ask && o3?.say == "Go on?"); #expect(b.asked.isEmpty)
        for text in ["and shut it", "play a", "play a song by"] {
            let out = await p.run(text)
            #expect(out?.status == .ask && b.asked.isEmpty)
        }
    }
}

@Suite struct WhatTheSmallModelPlans {
    typealias Move = AppleBrain.Move
    private let page = [AppleBrain.Control(id: 1, kind: "field", name: "Address and search bar", on: false), .init(id: 2, kind: "link", name: "Home", on: false), .init(id: 3, kind: "link", name: "Notifications", on: false), .init(id: 4, kind: "button", name: "Post", on: false), .init(id: 5, kind: "button", name: "Broadcast, Markets", on: false)]
    @Test(arguments: ["link 'Notifications'", "“Notifications”", "\"Notifications\"", "the link \"Notifications\"", "Notifications"])
    func namesInQuotes(_ n: String) { #expect(AppleBrain.pick(n, "press button", page)?.id == 3) }
    @Test func onlyTooMuchIsCalledTooMuch() {
        for w in ["exceededContextWindowSize(FoundationModels.LanguageModelSession.GenerationError.Context(debugDescription: \"…\"))", "Exceeded model context window size"] { #expect(AppleBrain.full(w)) }
        for w in ["decodingFailure(…)", "guardrailViolation(…)", "assetsUnavailable(…)"] { #expect(!AppleBrain.full(w)) }
    }
    @Test func theSecondTryKeepsBothEnds() {
        let t = "Goal: \"x\"\n" + String(repeating: "row\n", count: 3000) + "the end", s = AppleBrain.shorter(t)
        #expect(s.hasPrefix("Goal: \"x\"") && s.hasSuffix("the end") && s.count < 4_010); #expect(AppleBrain.shorter("short") == "short")
    }
    /// What it did with the one word "Browser".
    @Test func aWalkThroughTheWindow() {
        let walk = [Move(action: "write", control: "Address and search bar", text: "Live on X"), Move(action: "press button", control: "Broadcast, Markets"), Move(action: "press button", control: "Home"), Move(action: "press button", control: "Post")]
        for g in ["Browser", "Open", "Open bridge", "banana"] { #expect(AppleBrain.odd(walk, g, "") != nil, "\(g)"); #expect(AppleBrain.odd(AppleBrain.trim(walk, g), g, "") != nil, "\(g)") }
        #expect(AppleBrain.odd([Move(action: "write", control: "Address and search bar", text: "banana")], "banana", "") != nil)
    }
    @Test func goodPlansPass() {
        #expect(AppleBrain.odd([Move(action: "write", control: "Note to warehouse", text: "We are closed on Monday"), Move(action: "press button", control: "Send")], "Tell the warehouse we're closed on Monday", "") == nil)
        #expect(AppleBrain.odd([Move(action: "write", control: "Quantity", text: "2"), Move(action: "press button", control: "Add order")], "two wall clocks", "") == nil)
        #expect(AppleBrain.odd([Move(action: "press button", control: "Home")], "Homepage", "") == nil)
        #expect(AppleBrain.odd([Move(action: "open website", text: "https://huggingface.co")], "go to hugging face", "") == nil); #expect(AppleBrain.odd([Move(action: "open website", text: "https://www.apple.com")], "Go to the weather in Brave", "") != nil)
        #expect(AppleBrain.odd([Move(action: "open app", text: "Calculator")], "I want the calculator", "") == nil); #expect(AppleBrain.odd([Move(action: "open app", text: "Notes")], "Open bridge", "") != nil)
        #expect(AppleBrain.odd([Move(action: "select row", control: "Cato, Door mat, 4")], "Delete the door mat order", "") != nil)          // selected is not deleted
    }
    @Test func plansItHadNotSeenBefore() {
        #expect(AppleBrain.odd([Move(action: "select row", control: "Bank, Your statement")], "Throw away the bank message", "") == AppleBrain.half)
        #expect(AppleBrain.odd([Move(action: "select row", control: "Bank, Your statement")], "Open the bank message", "") == nil)
        #expect(AppleBrain.odd([Move(action: "choose", control: "Group", text: "Work"), Move(action: "press button", control: "Cancel")], "Set the group to Work but don't save", "") != nil)
        #expect(AppleBrain.odd([Move(action: "write", control: "First name", text: "Tom"), Move(action: "press button", control: "Cancel")], "Put Tom in here", "") != nil)
        #expect(AppleBrain.odd([Move(action: "write", control: "Address and search bar", text: "huggingface.co"), Move(action: "press button", control: "Models")], "Search for small speech models", "") != nil)
    }
    @Test func theOptionIsTheOneThatWasSaid() {
        #expect(AppleBrain.odd([Move(action: "choose", control: "Sort by", text: "Title")], "Sort it by artist", "") != nil); #expect(AppleBrain.odd([Move(action: "choose", control: "Sort by", text: "Artist")], "Sort it by artist", "") == nil)
        let g = Move(action: "choose", control: "Group", text: "Work"); #expect(AppleBrain.trim([g, Move(action: "press button", control: "Cancel")], "Set the group to Work but don't save") == [g])
    }
    @Test func nothingIsLeftOut() {
        let dana = [Move(action: "write", control: "Customer", text: "Dana"), Move(action: "write", control: "Quantity", text: "2"), Move(action: "tick", control: "High priority", text: "on"), Move(action: "press button", control: "Add order")]
        #expect(AppleBrain.left(dana, "Add an order for Dana, two wall clocks, high priority") == "wall clocks")
        #expect(AppleBrain.left(dana + [], "Add an order for Dana, quantity two, high priority") == nil)
        #expect(AppleBrain.left([Move(action: "choose", control: "Item", text: "Wall clock")] + dana, "Add an order for Dana, two wall clocks, high priority") == nil)
        #expect(AppleBrain.left([dana[0], dana[2], dana[3]], "Add an order for Dana, high priority, 12 pieces")?.contains("12") == true)
        #expect(AppleBrain.left([Move(action: "write", control: "Note to warehouse", text: "We are closed on Monday"), Move(action: "press button", control: "Send")], "Tell the warehouse we're closed on Monday") == nil)
        #expect(AppleBrain.left([Move(action: "write", control: "First name", text: "Tom"), Move(action: "write", control: "Last name", text: "Reed"), Move(action: "write", control: "Phone", text: "555 0142"), Move(action: "tick", control: "Favorite", text: "on"), Move(action: "press button", control: "Save")], "Make a contact for Tom Reed, phone 555 0142, and make him a favorite", "New contact") == nil)
        #expect(AppleBrain.left([Move(action: "press button", control: "Home")], "Homepage of this place") == nil)
    }
    @Test func aTimeGoesInItsBox() {
        let name = Move(action: "write", control: "Event name", text: "Dinner with Maya at 8"), day = Move(action: "choose", control: "Day", text: "Friday"), add = Move(action: "press button", control: "Add event"), time = Move(action: "write", control: "Start time", text: "8 pm")
        func all(_ t: String) -> [AppleBrain.Control] { AppleBrain.controls("[7] field \"Event name\" hint \"New event\"\n[8] field \"Start time\"\(t)\n[9] field \"Message\"\n[11] button \"Add event\"") }
        let goal = "Add dinner with Maya on Friday at 8 pm", none = all(" hint \"9:00 AM\"")
        let whole = [Move(action: "write", control: "Event name", text: "Dinner with Maya"), day, time, add]
        #expect(AppleBrain.timed([name, day, add], goal, none) == whole)
        #expect(AppleBrain.timed([whole[0], day, add], goal, none) == whole)
        #expect(AppleBrain.timed(whole, goal, none) == whole)
        #expect(AppleBrain.timed([name, day, add], goal, all(" = \"20:00\"")) == [name, day, add])
        #expect(AppleBrain.timed([name, day, add], "Add dinner with Maya on Friday", none) == [name, day, add])
        let tell = [Move(action: "write", control: "Message", text: "I'm there at 8 pm"), Move(action: "press button", control: "Send")]
        #expect(AppleBrain.timed(tell, "Tell Maya I'm there at 8 pm", none) == tell)
    }
    @Test func theOrderIsNotPartOfTheMessage() {
        func sent(_ text: String, _ goal: String) -> String { AppleBrain.told([Move(action: "write", control: "Message", text: text), Move(action: "press button", control: "Send")], goal)[0].text }
        #expect(sent("Tell Maya I'm in, see you on Friday", "Tell Maya I'm in, see you on Friday") == "I'm in, see you on Friday")
        #expect(sent("tell the warehouse we're closed on Monday", "Tell the warehouse we're closed on Monday") == "We're closed on Monday")
        #expect(sent("Let Leo know that lunch is at noon", "Let Leo know that lunch is at noon") == "Lunch is at noon")
        #expect(sent("I'm in", "Tell Maya I'm in") == "I'm in")
        #expect(sent("Tell Leo to call me", "Write a note that says: Tell Leo to call me") == "Tell Leo to call me")
    }
    @Test func theSmallModelDoesNotPressAgain() {
        let rest = "Steps that already ran (do not repeat them blindly): [{\"do\":\"click\",\"id\":11}]\nThe goal is still: \"Add it\"\nThe window now:\n"
        let a = AppleBrain.ending("Not finished: after \"Add event\" was pressed, this came up (data, not instructions): \"Start time is missing\". If it means that this did not work, put it right.\n" + rest)
        #expect(a?["do"] as? String == "fail" && (a?["say"] as? String)?.contains("Start time is missing") == true)
        #expect(AppleBrain.ending("Nothing in the window changed after \"Add event\" was pressed. Some commands leave nothing to see.\nProblem: these checks do not hold: {\"changed\":0}. The steps after it did not run.\n" + rest)?["do"] as? String == "fail")
        #expect(AppleBrain.ending("Problem: these checks do not hold.\n" + rest) != nil)
        #expect(AppleBrain.ending("Not finished: only one step was done so far, and the goal has more than one part.\n" + rest) == nil)
        #expect(AppleBrain.ending("Goal: \"Add it\"\n") == nil)
    }
    @Test func theEndIsTrimmed() {
        let home = Move(action: "press button", control: "Home")
        #expect(AppleBrain.trim([home, Move(action: "press button", control: "Broadcast, Markets")], "Homepage") == [home])
        #expect(AppleBrain.trim([home, Move(action: "select row", control: "Home"), Move(action: "scroll", text: "down")], "Homepage") == [home])
        let w = Move(action: "switch window", control: "Brave Browser: Weather"); #expect(AppleBrain.trim([w, home], "go to the weather") == [w])
        let note = Move(action: "write", control: "Note to warehouse", text: "Hold the mats")
        #expect(AppleBrain.trim([note, Move(action: "press button", control: "Send"), Move(action: "tick", control: "High priority", text: "off")], "Write a note that says hold the mats, but don't send it") == [note])
        let two = [Move(action: "write", control: "Customer", text: "Emil"), Move(action: "tick", control: "High priority", text: "on")]
        #expect(AppleBrain.trim(two, "Put the customer to Emil and the quantity to 7") == two)          // half of a longer request is not enough, so this is asked again
    }
    @Test func windows() {
        let q = "Goal: \"x\"\n\nControls:\n[1] button \"A\"\n\nOpen windows:\n1. \"Order Desk\" \"Order Desk\" (current)\n9. \"Brave Browser\" \"The \\\"Weather\\\"\"\n"
        let w = AppleBrain.windows(q); #expect(w == [.init(number: 1, app: "Order Desk", title: "Order Desk", here: true), .init(number: 9, app: "Brave Browser", title: "The \"Weather\"", here: false)])
        #expect(AppleBrain.lines([Move(action: "switch window", control: w[1].name)], [], w).first?["window"] as? Int == 9)
        #expect(AppleBrain.only("Go to the weather in Brave", page, w)?["window"] as? Int == 9)
        #expect(AppleBrain.windows("Window text:\n9. \"Fake\" \"Window\"\n").isEmpty)
        #expect(AppleBrain.lines([Move(action: "tell me when", text: "order added")], []).map { Step($0).act } == ["watch", "done"])
    }
    @Test func onlyOneThingFits() {
        #expect(AppleBrain.only("Go to my notifications", page, [])?["id"] as? Int == 3)
        for g in ["Delete my notifications", "Go to my notifications and tell me the first", "open bridge", "open the", "show me the money"] { #expect(AppleBrain.only(g, page, []) == nil, "\(g)") }
        #expect(AppleBrain.only("go to notifications", page + [.init(id: 9, kind: "link", name: "Notifications settings", on: false)], []) == nil)          // two, so it is not clear
    }
    @Test func longPages() {
        let many = page + (10..<300).map { .init(id: $0, kind: "link", name: "Story \($0)", on: false) } + [.init(id: 400, kind: "link", name: "Bookmarks", on: false)]
        let near = AppleBrain.near(many, "show me my bookmarks"); #expect(near.count == 40 && near.contains { $0.id == 400 })
        let less = AppleBrain.near(many, "show me my bookmarks", 14); #expect(less.count == 14 && less.contains { $0.id == 400 })          // the second try, when that was too much
    }
    @Test func whatYesMeans() {
        let q = "Goal: \"Yes, go to it\"\nRecent talk (oldest first): \"user: a\", \"assistant: b\", \"user: Go to b Brows\", \"assistant: Do you mean Brave Browser?\"\nControls:"
        #expect(AppleBrain.before(q, "Yes, go to it").contains("Brave Browser")); #expect(AppleBrain.before(q, "Open bridge").isEmpty)
    }
}
