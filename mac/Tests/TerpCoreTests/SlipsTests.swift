import Foundation
import Testing
@testable import TerpCore

private func fixed(_ said: String, _ last: String) -> String? { Slips.merged(said, into: last)?.goal }

@Suite struct SlipsBetweenRequests {
    /// What was asked, what is said then, and what is meant now.
    static let plain: [(String, String, String)] = [
        ("order three pizzas", "no wait, make that four", "order four pizzas"), ("order three pizzas", "No, four.", "order four pizzas"), ("order 3 pizzas", "make that 4", "order 4 pizzas"),
        ("order three pizzas", "actually four", "order four pizzas"), ("order three pizzas and two colas", "no, four pizzas", "order four pizzas and two colas"), ("order three pizzas", "no, I said four", "order four pizzas"),
        ("order three pizzas", "no, order four", "order four pizzas"), ("order three pizzas", "Can you make that four?", "order four pizzas"),
        ("Send the report to Emil", "I meant Ada, not Emil", "Send the report to Ada"), ("Send the report to Emil", "Ada, not Emil", "Send the report to Ada"), ("Send the report to Emil", "no, not Emil, Ada", "Send the report to Ada"),
        ("Send the report to Emil", "no, to Ada", "Send the report to Ada"), ("Send the report to Emil", "No, send it to Ada instead.", "Send the report to Ada"), ("Send the report to Emil", "I meant Ada", "Send the report to Ada"),
        ("Send the report to Emile", "I meant Ada, not Emil", "Send the report to Ada"), ("send the report to emil", "I meant Ada, not Emil", "send the report to Ada"), ("Text Emil's sister", "no, Ada", "Text Ada's sister"),
        ("Tell Emil about Berlin", "I meant Ada instead of Emil", "Tell Ada about Berlin"),
        ("click the red button", "actually the blue one", "click the blue button"), ("click the red button", "no, the blue one", "click the blue button"), ("open the second result", "no, the third one", "open the third result"),
        ("click the red button", "not the red one, the blue one", "click the blue button"), ("press the left arrow", "no, right", "press the right arrow"),
        ("Book a table for Thursday", "no, Friday", "Book a table for Friday"), ("Book a table for Thursday", "Friday instead", "Book a table for Friday"), ("Book a table for Thursday at 4", "no, Friday at 5", "Book a table for Friday at 5"),
        ("Book a table for Thursday", "no, Friday at 5", "Book a table for Friday at 5"), ("Meet Ada on Thursday at 5 pm", "no, at six", "Meet Ada on Thursday at six pm"), ("Meet Ada on Thursday at 5 pm", "no, 3:30", "Meet Ada on Thursday at 3:30 pm"),
        ("Come on June 5th", "I meant June 6th", "Come on June 6th"), ("set a timer for ten minutes", "no, fifteen", "set a timer for fifteen minutes"), ("set a timer for ten minutes", "make it half an hour", "set a timer for half an hour"),
        ("set a timer for an hour", "no, two", "set a timer for two hours"), ("set the volume to 40", "no, 50", "set the volume to 50"), ("transfer $40", "sorry, 45", "transfer $45"),
        ("Open Notes", "no, Mail", "Open Mail"), ("Open Notes", "No, open Mail.", "open Mail"), ("Open Notes", "actually open Mail", "open Mail"), ("open notes", "no, mail", "open mail"), ("play some jazz", "no wait, rock", "play some rock"),
        ("play jazz", "play rock instead", "play rock"), ("Text Ada Friday works", "no, Saturday", "Text Ada Saturday works"), ("Text Ada", "no, text Emil", "text Emil"), ("Email Ada the list", "oh sorry, I meant Emil", "Email Emil the list"), ("play jazz", "play rock, not jazz", "play rock"), ("Write Ada a letter", "no, open the calculator", "open the calculator"), ("open the link in Safari", "no, in Chrome", "open the link in Chrome"),
    ]
    @Test(arguments: plain) func fits(_ c: (String, String, String)) { #expect(Slips.merged(c.1, into: c.0) == .init(goal: c.2, exact: true), "\(c.0) | \(c.1)") }

    /// It is a correction, and the place is not plain: a brain gets both.
    @Test(arguments: [("write a poem in Notes", "no, make it shorter"), ("order shoes", "actually the blue ones"), ("ask Emil to meet Berta", "no, Ada"), ("write to Ada and send it", "no, don't send it"), ("call me from 3 to 5", "no, 6"),
                      ("open the folder", "no, the other one"), ("search for shoes in Safari", "no, Boots"), ("write a letter to Ada", "no wait, without the greeting"), ("order a pizza", "no, make that two"), ("call 555-1234", "no, 5"), ("draw a house", "I meant the big one"), ("write a poem", "no, delete it")])
    func both(_ c: (String, String)) {
        let m = Slips.merged(c.1, into: c.0)
        #expect(m?.exact == false && m?.goal.hasPrefix(c.0 + ". Correction: ") == true, "\(c.0) | \(c.1) | \(m?.goal ?? "nothing")")
    }

    @Test(arguments: ["no", "No.", "no wait", "wait", "actually", "stop", "no, stop", "never mind", "yes", "yes, do it", "no thanks", "No, thanks.", "no problem", "No worries.", "no idea", "no, that's fine", "no, it's good", "no, that's wrong", "no, I'm on the phone", "no way", "no, not now",
                      "no more", "nobody called", "one moment", "wait a second", "wait for the page to load", "wait until it's done", "actually, that's great", "I mean it", "I mean, it's fine", "I meant to ask you something", "I meant that as a joke", "sorry about that", "actually Ada called me", "no, Ada called me", "no, the phone rang",
                      "no, what time is it?", "actually, what's the weather on Friday?", "what is four times five", "actually who is Ada?", "no, yes", "no, okay", "no, on second thought", "no, for now",
                      "open Mail", "open Mail too", "and also open Mail", "actually, also order four colas", "no, and then open Mail", "actually open Mail", "then order two colas", "order four colas", "and four colas", "four", "Friday", "Ada", "the blue one", "make it louder", "make that bold", "make a list of four things", "actually write Ada a letter",
                      "remind me on Friday to call Ada", "send Emil four pictures", "it's not Friday, it's Thursday that I like", "tell Ada we meet on Friday instead", "Ada is not here", "not bad", "thanks, that's not what I expected but great"])
    func isNoCorrection(_ t: String) { let m = Slips.merged(t, into: "order three pizzas for Emil on Thursday"); #expect(m == nil, "\(t) | \(m?.goal ?? "")") }

    @Test func sayingTheSameIsNoCorrection() { #expect(fixed("no, three", "order three pizzas") == nil); #expect(fixed("I meant Ada", "text Ada") == nil) }
    @Test func aSendAfterDoNotSend() { #expect(fixed("no, send it", "write to Ada, but don't send it") == nil) }
    @Test func twiceInARow() { #expect(fixed("no, five", fixed("no wait, make that four", "order three pizzas")!) == "order five pizzas") }
    @Test func nothingBefore() { #expect(fixed("no, four", "") == nil) }

    @Test(arguments: ["no wait, make that", "I meant", "no, make it", "make that...", "no wait", "change it to", "no, actually"]) func hangs(_ t: String) { #expect(Slips.hangs(t)); #expect(Words.settles(t) > 1.5) }
    @Test(arguments: ["no", "wait", "stop", "make that four", "no thanks", "what did you make", "that's what I meant", "yes"]) func isWhole(_ t: String) { #expect(!Slips.hangs(t)) }
    @Test func onlyTheBeginning() { for t in ["no", "no wait", "wait", "actually"] { #expect(Slips.isOnlyCue(t)) }; for t in ["", "okay", "no, four", "open Mail"] { #expect(!Slips.isOnlyCue(t)) } }
}

@Suite struct SlipsInOneSentence {
    /// The first ones are those of the Windows version, see lab/dictate_test.py.
    @Test(arguments: [
        ("Let's meet on Tuesday, no, make that Thursday, at the coffee place.", "Let's meet on Thursday at the coffee place."), ("Let's meet on Tuesday. No, make that Thursday.", "Let's meet on Thursday."),
        ("Let's meet Tuesday at 3, no, make that Thursday.", "Let's meet Thursday at 3."), ("Let's meet Tuesday at 3, no wait, make it Thursday at 4.", "Let's meet Thursday at 4."), ("Let's meet Tuesday at 3, no, Thursday at 4.", "Let's meet Thursday at 4."),
        ("We need five chairs, no, make that six chairs, and two tables.", "We need six chairs and two tables."), ("It costs $40, sorry, $45 per month.", "It costs $45 per month."), ("Come on June 5th, I mean June 6th, please.", "Come on June 6th please."),
        ("Send it to John, I mean Jane, by noon.", "Send it to Jane by noon."), ("Ask Tom, no, make that Jerry.", "Ask Jerry."), ("We fly to New York, no, make that Boston.", "We fly to Boston."), ("I want the red one, no, make that the blue one.", "I want the blue one."),
        ("We need 5, no, 6 chairs.", "We need 6 chairs."), ("Call me Monday, sorry, Tuesday morning.", "Call me Tuesday morning."),
        ("Text Ada, no, text Emil that I'm late", "text Emil that I'm late"), ("Open Notes, no, no, Mail", "Open Mail"), ("Set the volume to forty, uh, no, fifty", "Set the volume to fifty"), ("search for shoes, no, boots", "search for boots"),
        ("open Notes, no, Mail", "open Mail"), ("Open Notes. No, Mail.", "Open Mail."), ("open notes, no, mail", "open mail"), ("Open Notes, no wait, open Mail.", "open Mail."), ("Open Notes, actually open Mail", "open Mail"),
        ("Mute the music and open Notes, no, open Mail", "Mute the music and open Mail"), ("click the red button, no, the blue one", "click the blue button"), ("set a timer for ten, no, fifteen minutes", "set a timer for fifteen minutes"),
        ("turn it up, no, turn it down", "turn it down"), ("open Notes, no, Mail, no, Safari", "open Safari"), ("Send the report to Emil, no, to Ada", "Send the report to Ada"), ("Click Save, no, Cancel", "Click Cancel"),
    ]) func means(_ c: (String, String)) { #expect(Slips.settled(c.0) == c.1) }

    @Test(arguments: [
        "Is it Monday? No, Tuesday.", "Of the ten hotels there were no five star ones.", "Did Tom come? No, Anna did.", "It is broken, I mean it.", "We can actually make it work by Friday.", "This is a test. No, make that a priority.",
        "I love it. Actually, it's Friday already.", "Please make that happen today.", "On Monday I work, on Tuesday I rest, well, mostly.", "I can't on Monday, actually Tuesday works better.", "It's not Monday, actually Tuesday.",
        "I like Monday, well, Tuesday is better.", "Tuesday doesn't work, sorry, Wednesday does.", "I finished chapter 3, well, two pages are missing.", "We need five, I mean, five is plenty.",
        "The shop is open from 9 to 5, no, 9 to 6.", "At nine thirty, no, ten.", "It costs $5 to $10, no, $6 to $10.", "Open Monday to Friday, no, Monday to Saturday.", "My number is 555-1234, no, 555-1235.", "On 5/12/2027, no, 5/13/2027.",
        "tell Ada no, I can't come", "Tell Ada, no, I can't come", "write \"open Notes, no, Mail\" in the box", "search for no country for old men", "open Mail", "no, open Mail", "No wait, make that four", "No, not Emil, Ada", "write that there is no milk, no bread and no salt",
        "play No, No, Nanette", "Write Ada a mail, no, make it short", "Ask Ada if she wants tea, no, coffee is better", "search for the song Wait, Actually", "Tell Emil I'm coming, no need to wait", "Open Notes, wait a moment, and open Mail", "Play the song Yes, no, maybe", "Open Notes and write hello, no matter what", "text Emil that I'm late, sorry", "Say sorry, actually say nothing to Ada about it",
    ]) func stays(_ t: String) { #expect(Slips.settled(t) == t) }

    @Test(arguments: ["Open Notes, no, never mind", "order three pizzas. Forget it.", "Play some jazz, never mind"]) func isDropped(_ t: String) { #expect(Slips.isDropped(t)) }
    @Test(arguments: ["Tell Ada, never mind", "write to Emil: never mind", "never mind", "that's wrong, forget it", "Open Nevermind by Nirvana", "open Notes"]) func isNotDropped(_ t: String) { #expect(!Slips.isDropped(t)) }
}

@Suite struct SlipsAndTheJob {
    @Test func whatTheBrainIsTold() {
        let f = Slips.fix("order three pizzas", steps: ["Opened Safari", "Pressed Add"], granted: [], over: false, exact: true)
        #expect(f.thinks && f.isOne && f.note.contains("\"Pressed Add\"") && f.note.contains("stopped on the way") && f.note.contains("\"order three pizzas\""))
        #expect(!Slips.fix("open Notes", steps: ["Opened Notes"], granted: [], over: true, exact: true).thinks)          // that can simply be done anew
        #expect(!Slips.fix("open Notes", steps: [], granted: [], over: false, exact: true).thinks)
        #expect(Slips.fix("open Notes", steps: [], granted: [], over: false, exact: false).thinks)
        #expect(Slips.fix("set a timer", steps: ["Set a timer"], granted: [], over: true, exact: true).thinks)          // or there would be two of them
        #expect(Slips.fix("send it", steps: [], granted: ["Press “Send”"], over: true, exact: true).note.contains("Never send"))
    }

    /// Corrected twice, and the second time before it had even looked.
    @Test func whatRanIsNotForgotten() {
        let one = Slips.fix("order three pizzas", steps: ["Pressed Add"], granted: ["Press “Add”"], over: false, exact: true)
        let two = Slips.fix("order four pizzas", steps: [], granted: one.granted, over: false, exact: true, before: one)
        #expect(two.thinks && two.note.contains("Pressed Add") && !two.note.contains("Nothing of it") && two.granted == one.granted)
    }

    /// Two timers would ring. So a short command is not taken by itself when it corrects something that is there already.
    @Test func theBrainGetsTheNote() async {
        let (p, b) = pilot(Desk(Fake(form)), [#"{"do":"done","say":"Fifteen."}"#])
        _ = await p.run("set a timer for fifteen minutes", fix: Slips.fix("set a timer for ten minutes", steps: ["Set a timer"], granted: [], over: true, exact: true))
        #expect(b.asked.count >= 1 && b.asked[0].contains("The user corrected the request before") && b.asked[0].contains("Set a timer") && b.asked[0].contains("fifteen"))
    }
    @Test func aShortOneNeedsNoBrain() async {
        let d = Desk(Fake(form)), (p, b) = pilot(d, [])
        let music = Fake([]); music.app = "Music"; music.bundle = "com.apple.Music"
        d.onOpen = { _ in music }
        let o = await p.run("open music", fix: Slips.fix("open calculator", steps: ["Opened Calculator"], granted: [], over: true, exact: true))
        #expect(o?.status == .done && d.did == ["open music"] && b.asked.isEmpty)
    }

    /// It asks once more, and says that this went out before.
    @Test func nothingIsSentTwiceUnnoticed() async {
        final class Heard: @unchecked Sendable { var all: [String] = [] }
        let s = Fake(form), h = Heard(), (p, _) = pilot(Desk(s), [#"{"do":"click","id":2}"#, #"{"do":"done"}"#])
        p.approve = { h.all.append($0); return true }
        let o = await p.run("press the button that sends the thing to Emil please")
        #expect(h.all.count == 1 && o?.granted == h.all && s.pressed == [2])
        let (q, _) = pilot(Desk(s), [#"{"do":"click","id":2}"#]); q.approve = { h.all.append($0); return false }
        let again = await q.run("press the button that sends the thing to Ada please", fix: Slips.fix("send it to Emil", steps: o!.steps, granted: o!.granted, over: true, exact: true))
        #expect(again?.status == .declined && s.pressed == [2] && h.all.count == 2 && h.all.last?.contains("went out once already") == true && again?.granted == o?.granted)
        #expect(Words.verdict("send it", to: Slips.again(h.all[0], [h.all[0]])) == Words.verdict("send it", to: h.all[0]))
    }
    /// What a new request asks has nothing to do with it.
    @Test func aNewRequestBeginsAnew() async {
        let (p, b) = pilot(Desk(Fake(form)), [#"{"do":"done"}"#, #"{"do":"done"}"#])
        _ = await p.run("tidy up this whole draft for me", fix: Slips.fix("x", steps: ["Pressed Go"], granted: ["Press “Send”"], over: true, exact: true))
        let n = b.asked.count, o = await p.run("tidy up this whole draft once more")
        #expect(o?.granted == [] && b.asked.dropFirst(n).allSatisfy { !$0.contains("corrected the request") })
    }
}
