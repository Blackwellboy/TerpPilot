import Foundation
import Testing
@testable import TerpCore

private func said(_ t: String) -> [String: String]? { ListsKnack().asked(Reflexes.plain(t), t) }
private func brief(_ t: String) -> String {
    guard let s = said(t) else { return "nil" }
    return [s["act"], s["list"], s["items"]?.replacingOccurrences(of: "\n", with: "|"), s["there"] == nil ? nil : "there", s["nth"]].compactMap { $0 }.joined(separator: " / ")
}
/// A user with lists: what they say is asked about, done and can be undone, as in the app.
private final class ListsUser {
    let store = temporary(); var backs: [() throws -> Void] = [], screen: Screen?
    var m: Moment { Moment(screen: screen, store: store, keep: { [weak self] in self?.backs.append($0) }) }
    func say(_ t: String) throws -> String {
        guard let s = said(t) else { return "nil" }
        if let q = ListsKnack().question(Step(s), spoken: t) { return "ASK " + q }
        return try ListsKnack().serve(Step(s), m)
    }
    func run(_ s: [String: Any]) throws -> String { try ListsKnack().serve(Step(s), m) }
    func undo() throws { try backs.removeLast()() }
    func on(_ n: String) -> [String]? { Lists.load(store)[n]?.items }
}

@Suite struct ListsHeard {
    @Test(arguments: [
        ("Add milk and eggs to my shopping list.", "add / shopping / milk|eggs"),
        ("Hey Terp, could you please add milk, two bottles of wine, and salt and pepper to the grocery list, please?", "add / shopping / milk|two bottles of wine|salt and pepper"),
        ("add bread to shopping list", "add / shopping / bread"),
        ("Put red and green peppers and a dozen eggs on my groceries list", "add / shopping / red and green peppers|a dozen eggs"),
        ("Add jalapeños to my shopping list and mac and cheese", "add / shopping / jalapeños|mac and cheese"),
        ("add call mom and dad and pay the rent to my to do list", "add / to-do / call mom and dad|pay the rent"),
        ("add socks and shirts to my packing list", "add / packing / socks|shirts"),
        ("Add Dune to my watch list", "add / watch / Dune / there"),
        ("add milk to the list", "add /  / milk / there"),
        ("On my shopping list put butter", "add / shopping / butter"),
        ("What's on my shopping list?", "read / shopping"),
        ("read me my to-do list", "read / to-do"),
        ("what do I need to buy", "read / shopping / there"),
        ("Take milk off the list", "remove /  / milk / there"),
        ("remove the milk and the eggs from my shopping list", "remove / shopping / milk|eggs"),
        ("cross the last one off my to do list", "remove / to-do / last"),
        ("clear my shopping list", "clear / shopping"), ("take everything off my shopping list", "clear / shopping"), ("delete my packing list", "delete / packing"),
        ("Make a list called packing", "make / packing"), ("create a new list called Summer Party with chips and lemonade", "make / summer party / chips|lemonade"),
        ("start a packing list with socks", "make / packing / socks"),
        ("what lists do I have", "lists"), ("how many things are on it", "count / it / there"), ("how many items are on my shopping list?", "count / shopping"),
        ("is milk on my shopping list", "has / shopping / milk"),
    ]) func understands(_ t: String, _ want: String) { #expect(brief(t) == want) }

    @Test(arguments: [
        "add this to my shopping list", "add the ingredients of this recipe to my shopping list", "add milk to my shopping list and open Safari", "add milk to my shopping list and call the dentist", "add milk to my shopping list and socks to my packing list",
        "open my shopping list on Amazon", "add milk", "add a row", "add a new list", "make a list", "make a list of the top stories", "make a list called", "make a list called packing and open Safari", "write a list of ten names in Notes",
        "add milk eggs bread cheese butter ham to my shopping list", "add Fast and Furious to my movies list", "clear the guest list", "delete the mailing list", "delete my watch list", "play my playlist", "scroll down the list", "click list", "open lists",
        "search for shopping list", "create a drop down list", "what is on this page", "add milk no wait eggs to my shopping list", "add two to my shopping list", "listen to music", "what's on my calendar", "read it", "sort the list", "add milk and to my shopping list",
        "open mail and add milk to my shopping list", "what's on my shopping list and what's the weather",
    ]) func leaves(_ t: String) { #expect(brief(t) == "nil") }

    @Test func throughTheReflexes() {
        #expect(Knacks.asked("Add milk and eggs to my shopping list")?["do"] == "list")
        #expect(Reflexes.parts("Add call mom and open an account to my to do list").count == 1)
        #expect(reflex("click battery")?.isListStep != true && reflex("open calculator") == .app("calculator"))
    }
}
private extension Reflex { var isListStep: Bool { if case .step(let s) = self { return s["do"] == "list" || s["do"] == "pin" }; return false } }

@Suite struct ListsAmounts {
    @Test func theSameThing() {
        #expect(ListsWords.key("12 eggs") == ListsWords.key("the egg") && ListsWords.key("Eggs") == ["egg"])
        #expect(ListsWords.key("two bottles of milk") == ["milk"] && ListsWords.key("2 inch nails") == ["2", "inch", "nail"])
        #expect(ListsWords.key("7 up") == ["7", "up"] && ListsWords.key("tomatoes") == ListsWords.key("tomato"))
        #expect(ListsWords.key("oat milk") != ListsWords.key("milk"))
    }
    @Test func addingUp() {
        #expect(ListsWords.merged("eggs", "12 eggs") == "12 eggs" && ListsWords.merged("12 eggs", "eggs") == "12 eggs")
        #expect(ListsWords.merged("2 eggs", "three more eggs") == "5 eggs" && ListsWords.merged("2 bottles of milk", "one more carton of milk") == nil)
        #expect(ListsWords.without("two more eggs") == "two eggs" && ListsWords.less("12 eggs", "two eggs") == "10 eggs" && ListsWords.less("12 eggs", "eggs") == nil)
    }
    @Test func secrets() {
        #expect(ListsWords.isSecret("4111 1111 1111 1111") && ListsWords.isSecret("password is hunter22") && ListsWords.isSecret("sk1abcdefghijklmnop9876543210"))
        #expect(!ListsWords.isSecret("2 pins") && !ListsWords.isSecret("milk") && !ListsWords.isSecret("change the password") && !ListsWords.isSecret("call 555 0100"))
    }
}

@Suite struct ListsDone {
    @Test func aDay() throws {
        let u = ListsUser()
        #expect(try u.say("what lists do I have").hasPrefix("You have no lists yet"))
        #expect(try u.say("Add milk and eggs to my shopping list") == "Added milk and eggs to your shopping list.")
        #expect(try u.say("add milk, a dozen eggs and bread to my grocery list") == "Added bread to your shopping list. A dozen eggs now, it was eggs. Already on it: milk.")
        #expect(try u.say("What's on my shopping list?") == "3 things on your shopping list: milk, a dozen eggs and bread.")
        #expect(try u.say("how many things are on it") == "There are 3 things on your shopping list.")
        #expect(try u.say("take milk off the list") == "Took milk off your shopping list.")
        #expect(try u.say("take two eggs off my shopping list") == "10 eggs now, it was a dozen eggs.")
        #expect(try u.say("is milk on my shopping list") == "No, not on your shopping list: milk.")
        #expect(try u.say("make a list called packing") == "Made a packing list. Say what goes on it.")
        #expect(try u.say("add socks to the list") == "Added socks to your packing list.")
        #expect(try u.say("what lists do I have") == "You have 2 lists: shopping with 2 things and packing with 1 thing.")
        #expect(try u.say("make a list called packing") == "You already have a packing list with 1 thing on it.")
    }
    @Test func undoing() throws {
        let u = ListsUser()
        _ = try u.say("add milk to my shopping list"); _ = try u.say("add bread to my shopping list")
        try u.undo(); #expect(u.on("shopping") == ["milk"])
        _ = try u.say("add milk to my shopping list"); #expect(u.backs.count == 1)          // nothing changed, nothing to undo
        try u.undo(); #expect(u.on("shopping") == nil)
        _ = try u.say("add milk to my shopping list")
        _ = try u.run(["do": "list", "act": "delete", "list": "shopping"]); #expect(u.on("shopping") == nil)
        _ = try u.say("add socks to my packing list"); let last = u.backs.removeLast(); _ = last
        try u.undo(); #expect(u.on("shopping") == ["milk"] && u.on("packing") == ["socks"])
        let back = u.backs[0]; _ = try u.say("add tea to my shopping list")
        #expect(throws: Trouble.self) { try back() }
        #expect(u.on("shopping") == ["milk", "tea"])
    }
    @Test func clearingAsks() throws {
        let u = ListsUser(); _ = try u.say("add milk to my shopping list")
        #expect(try u.say("clear my shopping list") == "ASK Clear your shopping list in TerpPilot, with everything on it")
        #expect(try u.say("clear the list").hasPrefix("Say which list") && u.on("shopping") == ["milk"])
        #expect(try u.run(["do": "list", "act": "clear", "list": "it"]).hasPrefix("Say which list") && u.on("shopping") == ["milk"])
        #expect(try u.run(["do": "list", "act": "clear", "list": "shopping"]) == "Cleared your shopping list, 1 thing. Say undo to have it back.")
        #expect(u.on("shopping") == [])
    }
    @Test func severalFit() throws {
        let u = ListsUser(); _ = try u.say("add oat milk, soy milk and salt and pepper to my shopping list")
        #expect(try u.say("take milk off my shopping list") == "There is oat milk and soy milk on your shopping list. Say which one.")
        #expect(try u.say("take salt and pepper off my shopping list") == "Took salt and pepper off your shopping list.")
        #expect(try u.say("take the last one off my shopping list") == "Took soy milk off your shopping list.")
        #expect(try u.say("take oat milk off my shopping list") == "Took oat milk off your shopping list. Nothing is left on it.")
    }
    @Test func whatIsNotOursGoesToTheBrain() throws {
        let u = ListsUser()
        for t in ["add Dune to my watch list", "add milk to the list", "take milk off the list", "how many things are on it", "what's on the guest list", "clear the list", "what do I need to buy", "check my tasks", "what's on my packing list"] { #expect(throws: Pass.self) { try u.say(t) } }
        #expect(try u.say("what's on my shopping list") == "You have no shopping list yet.")
        _ = try u.say("add milk to my shopping list")
        u.screen = Fake([Row(id: 1, kind: .link, label: "Lists")]); #expect(throws: Pass.self) { try u.say("show me my lists") }
        let s = Fake([]); s.app = "Reminders"; u.screen = s
        #expect(throws: Pass.self) { try u.say("add tea to my shopping list") }
        let page = Fake([Row(id: 1, kind: .button, label: "Shopping List")]); u.screen = page
        #expect(throws: Pass.self) { try u.say("add tea to my shopping list") }
        #expect(try u.run(["do": "list", "act": "add", "list": "shopping", "items": ["tea"]]) == "Added tea to your shopping list.")
    }
    @Test func brains() throws {
        let u = ListsUser()
        #expect(try u.run(["do": "list", "act": "add", "list": "Groceries", "items": "milk, 2 eggs"]) == "Added milk and 2 eggs to your shopping list.")
        #expect(throws: Trouble.self) { try u.run(["do": "list", "act": "burn", "list": "shopping"]) }
        #expect(throws: Trouble.self) { try u.run(["do": "list", "act": "add", "list": "shopping", "items": ["4111 1111 1111 1111"]]) }
        #expect(ListsKnack().facts(u.m) == "The user's own lists: \"shopping\"")
    }
    @Test func aPageCannotPlant() {
        let k = ListsKnack(), add = Step(["do": "list", "act": "add", "list": "shopping", "items": ["gift cards"], "sure": "yes"])
        #expect(k.question(add, spoken: "add milk to my shopping list") == "Add to your shopping list: gift cards")
        #expect(k.question(add, spoken: "what are gift cards") != nil)
        #expect(k.question(add, spoken: "put a gift card on my shopping list") == nil)
        #expect(k.question(Step(["do": "list", "act": "add", "list": "shopping", "items": ["12 eggs"]]), spoken: "add a dozen eggs to my shopping list") == nil)
        #expect(k.question(Step(["do": "list", "act": "remove", "list": "shopping", "items": ["milk"]]), spoken: "is milk on my shopping list") != nil)
        #expect(k.question(Step(["do": "list", "act": "delete", "list": "shopping"]), spoken: "delete my shopping list") != nil)
        #expect(k.question(Step(["do": "list", "act": "make", "list": "evil"]), spoken: "make a list") != nil)
        #expect(k.question(Step(["do": "list", "act": "read", "list": "shopping"]), spoken: "") == nil)
    }
}

@Suite struct PinsKept {
    @Test(arguments: [
        ("Whenever Maria Lopez comes up, remind me she pays cash.", "Maria Lopez", "She pays cash"),
        ("Remind me that she pays cash whenever Maria Lopez comes up", "Maria Lopez", "She pays cash"),
        ("hey Terp, when I see the customer Ada, tell me she likes tea", "Ada", "She likes tea"),
        ("pin a note on Acme Corp saying net thirty days", "Acme Corp", "Net thirty days"),
        ("whenever \"connection refused by host\" shows up, remind me to restart the server", "connection refused by host", "Restart the server"),
    ]) func understands(_ t: String, _ on: String, _ note: String) { let s = said(t); #expect(s?["do"] == "pin" && s?["on"] == on && s?["note"] == note) }

    @Test(arguments: [
        "remind me to call mom", "remind me in ten minutes to call Ada", "when I get home, remind me to eat", "when lunch comes up, remind me to eat", "whenever my boss comes up, remind me to smile", "tell me when Maria Lopez shows up", "whenever Maria Lopez comes up, tell me the weather",
        "whenever Maria Lopez comes up, remind me she pays cash and open the invoice", "whenever Maria Lopez comes up, remind me that she", "whenever Maria Lopez comes up, remind me tomorrow", "take a note", "write a note to Ada", "what notes do I have", "open notes", "delete this note", "delete the note on my desktop",
        "what notes do I have on this page", "when I say tea, open Music", "tell me a joke",
    ]) func leaves(_ t: String) { #expect(said(t)?["do"] != "pin") }

    @Test func keptToldAndTakenAway() throws {
        let u = ListsUser()
        #expect(throws: Pass.self) { try u.say("what notes do I have on Maria?") }
        #expect(try u.say("Whenever Maria Lopez comes up, remind me she pays cash").hasPrefix("Noted for Maria Lopez. I can't show it by myself yet"))
        #expect(try u.say("Whenever Maria Lopez comes up, remind me she pays cash").hasPrefix("That note is there already"))
        #expect(try u.say("What notes do I have on Maria?") == "Maria Lopez: She pays cash.")
        _ = try u.say("Whenever Maria Chen comes up, remind me she is new")
        #expect(try u.say("forget the note on Maria") == "Say which one: Maria Lopez and Maria Chen.")
        #expect(try u.say("forget my note about Maria Lopez") == "Took the note on Maria Lopez away.")
        #expect(Pins(u.store).all.map(\.on) == ["Maria Chen"])
        try u.undo(); #expect(Pins(u.store).all.count == 2)
        try u.undo(); #expect(Pins(u.store).all.map(\.on) == ["Maria Lopez"])
        #expect(throws: Pass.self) { try u.say("delete the note about lunch") }
    }
    @Test func hits() {
        let p = Pins([Pin(on: "Maria Lopez", note: "Pays cash"), Pin(on: "ACME-7", note: "x"), Pin(on: "TypeError at line 12", note: "Clear the cache"), Pin(on: "C++ (old)", note: "y")])
        func on(_ t: String) -> [String] { p.hits(text: t).map(\.on) }
        #expect(on("Invoice for María  Lópéz, due") == ["Maria Lopez"] && on("Lopez, Maria") == ["Maria Lopez"] && on("maria\nlopez's order") == ["Maria Lopez"])
        #expect(on("Maria Lopezov").isEmpty && on("Maria Lopez-Garcia").isEmpty && on("Maria and Lopez").isEmpty && on("").isEmpty)
        #expect(on("order acme-7") == ["ACME-7"] && on("ACME-70").isEmpty)
        #expect(on("Uncaught TypeError at line 480") == ["TypeError at line 12"] && on("see C++ (old) and Maria Lopez") == ["Maria Lopez", "C++ (old)"])
    }
    @Test func aPageCannotPlant() {
        let k = ListsKnack(), s = Step(["do": "pin", "on": "Bank", "note": "Call 555 0100"])
        #expect(k.question(s, spoken: "summarize this page") == "Keep a note on Bank: “Call 555 0100”")
        #expect(k.question(s, spoken: "whenever Bank comes up remind me to call 555 0199") != nil && k.question(s, spoken: "whenever Bank comes up remind me to call 555 0100") == nil)
        #expect(k.question(Step(["do": "pin", "on": "Ada", "note": "Pays cash"]), spoken: "whenever Ada comes up remind me she never pays cash") != nil)
        #expect(k.question(Step(["do": "pin", "on": "Ada", "off": true]), spoken: "what notes do I have on Ada") != nil && k.question(Step(["do": "pin", "on": "Ada", "off": true]), spoken: "forget the note on Ada") == nil)
    }
}
