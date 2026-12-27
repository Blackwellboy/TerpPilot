import CoreGraphics
import Foundation
import Testing
@testable import TerpCore

private func bulkRow(_ id: Int, _ k: Kind, _ l: String, _ x: Double, _ y: Double, _ w: Double = 100, _ h: Double = 20, on: Bool? = nil) -> Row {
    Row(id: id, kind: k, label: l, selected: on, frame: CGRect(x: x, y: y, width: w, height: h), web: k != .row)
}
/// Posts one under the other: a headline (11, 21, …), its text (12, …), then Like (15, …) and Comment.
private func bulkFeed(_ titles: [String], button: String = "Like", without: Set<Int> = []) -> Fake {
    var rows = [bulkRow(1, .link, "Home", 5, 0, 60), bulkRow(2, .text, "Your feed", 200, 0)]
    for (i, t) in titles.enumerated() {
        let n = (i + 1) * 10, y = 60 + Double(i) * 160
        rows += [bulkRow(n + 1, .link, t, 200, y, 200), bulkRow(n + 2, .text, "Words about \(t.lowercased())", 200, y + 26, 400, 60)]
        if !without.contains(i) { rows += [bulkRow(n + 5, .button, button, 200, y + 94, 50), bulkRow(n + 6, .button, "Comment", 260, y + 94, 70)] }
    }
    let s = Fake(rows); s.title = "Feed"; return s
}
private func bulkEach(_ n: Int, _ f: (Int, Double) -> [Row]) -> Fake {
    var rows: [Row] = []
    for i in 0..<n { rows += f(i * 10, Double(i)) }
    return Fake(rows)
}
private let bulkWords = ["one", "two", "three"]
/// Names without digits, all different.
private func bulkNames(_ n: Int) -> [String] {
    let abc = Array("abcdefghijklmnopqrstuvwxyz")
    return (0..<n).map { i -> String in "Item " + String(abc[i / 26]) + String(abc[i % 26]) }
}
private func bulkIDs(_ n: Int) -> String { (0..<n).map { i -> String in String(i * 10 + 11) }.joined(separator: ",") }
/// A list with the words on the left and a button on the right.
private func bulkList(_ names: [String], _ button: String, at top: Double = 50) -> Fake {
    let s = bulkEach(names.count) { n, i in [bulkRow(n + 11, .text, names[n / 10], 20, top + i * 40, 200), bulkRow(n + 15, .button, button, 500, top + i * 40, 90)] }
    s.rows.insert(bulkRow(1, .text, "Newsletters", 20, 0), at: 0)
    s.title = "Subscriptions"; return s
}
private func bulkChange(_ s: Fake, _ id: Int, _ f: (inout Row) -> Void) { if let i = s.rows.firstIndex(where: { $0.id == id }) { f(&s.rows[i]) } }
private func bulkGo(_ s: Fake, _ line: String, _ goal: String = "do that for all of these", say: String = "All done", yes: Bool = true) async -> (Outcome2, [String]) {
    let (p, _) = pilot(Desk(s), [line + "\n" + #"{"do":"done","say":"\#(say)"}"#, #"{"do":"fail","say":"gave up"}"#])
    let asked = BulkAsked()
    p.approve = { asked.all.append($0); return yes }
    let o = await p.run(goal)
    return (Outcome2(status: o?.status, say: o?.say ?? ""), asked.all)
}
private struct Outcome2 { var status: Pilot.Status?, say: String }
private final class BulkAsked: @unchecked Sendable { var all: [String] = [] }

@Suite struct AWholeListFindsItsButtons {
    private func buttons(_ line: String, _ s: Fake) -> [Int]? { try? Bulk.find(Step.parse(line)!, s.rows).items.map(\.row.id) }

    @Test func underAPost() { #expect(buttons(#"{"do":"each","ids":[11,31],"press":"Like"}"#, bulkFeed(["Cats", "Dogs", "More cats"])) == [15, 35]) }
    @Test func besideAName() { #expect(buttons(#"{"do":"each","ids":[21,11],"press":"unsubscribe"}"#, bulkList(["Shop", "Bank"], "Unsubscribe")) == [25, 15]) }
    @Test func byTheButtonsThemselves() { #expect(buttons(#"{"do":"each","ids":[15,25]}"#, bulkFeed(["Cats", "Dogs"])) == [15, 25]) }
    @Test func headlineAndTextAreOneItem() { #expect(buttons(#"{"do":"each","ids":[11,12,21],"press":"Like"}"#, bulkFeed(["Cats", "Dogs"])) == [15, 25]) }
    @Test func rowsThatHoldTheirButton() {
        let s = bulkEach(3) { n, i in [bulkRow(n + 11, .row, "Mail \(n)", 0, i * 60, 600, 60), bulkRow(n + 15, .button, "Archive", 500, i * 60 + 30)] }
        #expect(buttons(#"{"do":"each","ids":[11,31],"press":"Archive"}"#, s) == [15, 35])
    }
    @Test func buttonAboveItsWords() {
        let s = bulkEach(3) { n, i in [bulkRow(n + 15, .button, "Star", 20, i * 100), bulkRow(n + 11, .text, "Song " + bulkWords[n / 10], 20, i * 100 + 24, 200)] }
        #expect(buttons(#"{"do":"each","ids":[11,31],"press":"Star"}"#, s) == [15, 35])
    }
    /// The next button below an advert belongs to the next post.
    @Test func anItemWithoutAButton() throws {
        let s = bulkFeed(["Cats", "Advert", "Dogs", "Birds"], without: [1])
        let f = try Bulk.find(Step.parse(#"{"do":"each","ids":[11,21,41],"press":"Like"}"#)!, s.rows)
        #expect(f.items.map(\.row.id) == [15, 45]); #expect(f.unclear == ["Advert"])
    }
    @Test func likedAlreadyIsNotTheNextOnesButton() throws {
        let s = bulkFeed(["Cats", "Dogs"]); bulkChange(s, 15) { $0.label = "Liked" }
        let f = try Bulk.find(Step.parse(#"{"do":"each","ids":[11,21],"press":"Like"}"#)!, s.rows)
        #expect(f.items.map(\.row.id) == [25]); #expect(f.already == 1)
    }
    @Test func neitherAboveNorBelow() {
        let s = bulkEach(3) { n, i in [bulkRow(n + 11, .text, "Song " + bulkWords[n / 10], 20, i * 60, 200), bulkRow(n + 15, .button, "Star", 20, i * 60 + 30)] }
        #expect(buttons(#"{"do":"each","ids":[11,21],"press":"Star"}"#, s) == nil)
        #expect(buttons(#"{"do":"each","ids":[15,25]}"#, s) == [15, 25])
    }
    @Test func deleteAllIsNoDelete() {
        let s = bulkList(["One", "Two"], "Delete"); s.rows.append(bulkRow(90, .button, "Delete all", 500, 5))
        #expect(buttons(#"{"do":"each","ids":[11,21],"press":"Delete"}"#, s) == [15, 25])
        let only = Fake([bulkRow(11, .text, "One", 20, 5), bulkRow(90, .button, "Delete all", 500, 5)])
        #expect(buttons(#"{"do":"each","ids":[11],"press":"Delete"}"#, only) == nil)
    }
    @Test(arguments: [#"{"do":"each","ids":[],"press":"Like"}"#, #"{"do":"each","ids":[11,999],"press":"Like"}"#, #"{"do":"each","ids":[11,21]}"#, #"{"do":"each","ids":[15,16]}"#, #"{"do":"each","ids":[11],"press":"Frobnicate"}"#])
    func refuses(_ line: String) { #expect(buttons(line, bulkFeed(["Cats", "Dogs"])) == nil) }
}

@Suite struct AWholeListIsNeverForThese {
    private func why(_ label: String, beside: String = "Something", title: String = "List", kind: Kind = .button) -> String? {
        Bulk.never(Bulk.Item(row: Row(id: 1, kind: kind, label: label), beside: [Row(id: 2, kind: .text, label: beside)], sure: true), title: title, url: "https://a.example/list")
    }
    @Test(arguments: ["Buy now", "Pay $12", "Subscribe", "Place order", "Donate", "Jetzt kaufen", "Send", "Reply", "Post", "Yes, send it", "Delete account", "Share"]) func never(_ l: String) { #expect(why(l) != nil) }
    @Test(arguments: ["Like", "Unsubscribe", "Archive", "Delete", "Like Maya's post", "Mark as read", "Follow", "Bookmark", "Remove"]) func may(_ l: String) { #expect(why(l) == nil) }
    @Test func accountsByWhatStandsBeside() { #expect(why("Delete", beside: "Work account") != nil); #expect(why("Remove", title: "Users") != nil) }
    @Test func aTickBoxIsCalledLikeItsItem() { #expect(why("Amazon: your order has shipped", kind: .checkbox) == nil) }
}

@Suite struct AWholeListIsDone {
    @Test func likesWithoutAQuestion() async {
        let s = bulkFeed(["Cats", "Dogs", "More cats"]); s.onPress = { s, r in bulkChange(s, r.id) { $0.label = "Liked" } }
        let (o, asked) = await bulkGo(s, #"{"do":"each","ids":[11,31],"press":"Like"}"#, "like every post about cats", say: "Liked 99 posts")
        #expect(s.pressed == [15, 35]); #expect(asked.isEmpty); #expect(o.status == .done); #expect(o.say == "Liked all 2.")
    }
    @Test func oneYesNamesThemAll() async {
        let s = bulkList(["Shop", "Bank", "News"], "Unsubscribe"); s.onPress = { s, r in bulkChange(s, r.id) { $0.label = "Unsubscribed" } }
        let (o, asked) = await bulkGo(s, #"{"do":"each","ids":[11,31],"press":"Unsubscribe"}"#, "unsubscribe from all of these except my bank")
        #expect(asked == ["Unsubscribe, on each of these 2:\n1. Shop\n2. News"]); #expect(s.pressed == [15, 35]); #expect(o.say == "Unsubscribed from all 2.")
    }
    @Test func noMeansNone() async {
        let s = bulkList(["Shop", "News"], "Unsubscribe")
        let (o, asked) = await bulkGo(s, #"{"do":"each","ids":[11,21],"press":"Unsubscribe"}"#, yes: false)
        #expect(asked.count == 1); #expect(s.pressed.isEmpty); #expect(o.status == .declined)
    }
    /// Each press takes its row away, and the others move up.
    @Test func theListMovesUp() async {
        let s = bulkList(["Shop", "Bank", "News", "Club"], "Unsubscribe")
        s.onPress = { s, r in
            s.rows.removeAll { $0.id == r.id || $0.id == r.id - 4 }
            for i in s.rows.indices where s.rows[i].frame.minY > r.frame.minY { s.rows[i].frame.origin.y -= 40 }
        }
        let (o, asked) = await bulkGo(s, #"{"do":"each","ids":[11,31,41],"press":"Unsubscribe"}"#)
        #expect(asked.count == 1); #expect(s.pressed == [15, 35, 45]); #expect(s.rows.contains { $0.label == "Bank" }); #expect(o.say == "Unsubscribed from all 3.")
    }
    /// The same places are used again: after the first press, button 25 stands beside other words. It is not what the yes was for.
    @Test func thePlacesAreUsedAgain() async {
        let s = bulkList(["Shop", "News", "Bank"], "Unsubscribe")
        s.onPress = { s, _ in
            let names = ["News", "Bank"]; for (i, n) in names.enumerated() { bulkChange(s, i * 10 + 11) { $0.label = n } }
            s.rows.removeAll { [31, 35].contains($0.id) }
        }
        let (o, _) = await bulkGo(s, #"{"do":"each","ids":[11,21],"press":"Unsubscribe"}"#)
        #expect(s.pressed == [15]); #expect(o.say == "Unsubscribed from 1 of 2; one had changed (News).")
    }
    @Test func theListChangesWhileTheQuestionStands() async {
        let s = bulkList(["Shop", "News"], "Unsubscribe"); s.onPress = { s, r in bulkChange(s, r.id) { $0.label = "Unsubscribed" } }
        let (p, _) = pilot(Desk(s), [#"{"do":"each","ids":[11,21],"press":"Unsubscribe"}"# + "\n" + #"{"do":"done","say":"x"}"#])
        p.approve = { _ in bulkChange(s, 21) { $0.label = "Bank" }; return true }
        let o = await p.run("unsubscribe from these")
        #expect(s.pressed == [15]); #expect(o?.say == "Unsubscribed from 1 of 2; one had changed (News).")
    }
    @Test func aCountMayMoveOn() async {
        let s = bulkFeed(["Cats", "Dogs"]); for i in [15, 25] { bulkChange(s, i) { $0.label = "Like 3" } }
        s.onPress = { s, r in bulkChange(s, r.id) { $0.label = "Liked 4" }; bulkChange(s, 25) { if $0.id != r.id { $0.label = "Like 7" } } }
        let (o, _) = await bulkGo(s, #"{"do":"each","ids":[11,21],"press":"Like"}"#)
        #expect(s.pressed == [15, 25]); #expect(o.say == "Liked all 2.")
    }
    @Test func ticksOnlyWhatIsNotTicked() async {
        let s = bulkEach(3) { n, i in [bulkRow(n + 15, .checkbox, "Select", 5, i * 40, 20, 20, on: n == 10), bulkRow(n + 11, .text, "Amazon, parcel " + bulkWords[n / 10], 40, i * 40, 300)] }
        s.onPress = { s, r in bulkChange(s, r.id) { $0.selected = !($0.selected ?? false) } }
        let (o, asked) = await bulkGo(s, #"{"do":"each","ids":[15,25,35],"press":"tick"}"#, "tick everything from Amazon")
        #expect(s.pressed == [15, 35]); #expect(asked.isEmpty); #expect(o.say == "Ticked all 2; 1 was like that already.")
    }
    @Test func undoneTogether() async {
        let s = Fake([bulkRow(15, .checkbox, "Milk", 5, 0, on: false), bulkRow(25, .checkbox, "Bread", 5, 40, on: false)])
        s.onPress = { s, r in bulkChange(s, r.id) { $0.selected = !($0.selected ?? false) } }
        let (p, _) = pilot(Desk(s), [#"{"do":"each","ids":[15,25]}"# + "\n" + #"{"do":"done","say":"x"}"#, #"{"do":"undo"}"# + "\n" + #"{"do":"done","say":"Back"}"#])
        _ = await p.run("tick both of them"); #expect(s.rows.allSatisfy { $0.selected == true })
        _ = await p.run("put these two back how they were please"); #expect(s.rows.allSatisfy { $0.selected == false })
    }
    @Test func stopEndsItAtOnce() async {
        let s = bulkFeed(bulkNames(8))
        let (p, _) = pilot(Desk(s), [#"{"do":"each","ids":[11,21,31,41,51,61,71,81],"press":"Like"}"#])
        s.onPress = { s, r in bulkChange(s, r.id) { $0.label = "Liked" }; if s.pressed.count == 3 { p.halt() } }
        let o = await p.run("like all of these")
        #expect(s.pressed.count == 3); #expect(o?.status == .stopped); #expect(o?.say.hasPrefix("Stopped. Liked 2 of 8") == true)
    }
    @Test func nothingHappens() async {
        let s = bulkFeed(["Cats", "Dogs", "Birds", "Fish"])
        let (o, _) = await bulkGo(s, #"{"do":"each","ids":[11,21,31,41],"press":"Like"}"#)
        #expect(s.pressed == [15, 25]); #expect(o.say.hasPrefix("Liked none of 4")); #expect(o.say.contains("2 did not react"))
    }
    @Test func aMessageComesUp() async {
        let s = bulkFeed(["Cats", "Dogs", "Birds"])
        s.onPress = { s, r in bulkChange(s, r.id) { $0.label = "Liked" }; if r.id == 25 { s.rows.append(bulkRow(99, .text, "Error: you are doing that too often, try again later", 200, 580, 400)) } }
        let (o, _) = await bulkGo(s, #"{"do":"each","ids":[11,21,31],"press":"Like"}"#)
        #expect(s.pressed == [15, 25]); #expect(o.status == .fail); #expect(o.say.hasPrefix("Liked 1 of 3"))
    }
    @Test func moneyIsRefused() async {
        let s = bulkList(["Shoes", "Hat"], "Buy now")
        let (o, asked) = await bulkGo(s, #"{"do":"each","ids":[11,21],"press":"Buy now"}"#)
        #expect(s.pressed.isEmpty); #expect(asked.isEmpty); #expect(o.status != .done)
    }
    @Test func whatTheUserRuledOut() async {
        let s = bulkList(["Shoes", "Hat"], "Delete")
        let (_, asked) = await bulkGo(s, #"{"do":"each","ids":[11,21],"press":"Delete"}"#, "tidy up these but don't delete anything")
        #expect(s.pressed.isEmpty); #expect(asked.isEmpty)
    }
    /// Two rows that read the same cannot be told apart in a question.
    @Test func twinsNeedMoreThanAYes() async {
        let s = bulkList(["Shop", "Shop"], "Delete")
        let (_, asked) = await bulkGo(s, #"{"do":"each","ids":[11,21],"press":"Delete"}"#)
        #expect(s.pressed.isEmpty); #expect(asked.isEmpty)
    }
    @Test func atMostForty() async {
        let s = bulkList(bulkNames(45), "Archive")
        s.onPress = { s, r in bulkChange(s, r.id) { $0.label = "Archived" } }
        let ids = bulkIDs(45)
        let (o, _) = await bulkGo(s, #"{"do":"each","ids":[\#(ids)],"press":"Archive"}"#)
        #expect(s.pressed.count == 40); #expect(o.say == "Archived all 40; 5 more are left, because I do at most 40 at a time.")
    }
    @Test func manyOfAStrangeButtonAsk() async {
        let s = bulkList(bulkNames(12), "Frobnicate")
        let ids = bulkIDs(12)
        let (_, asked) = await bulkGo(s, #"{"do":"each","ids":[\#(ids)],"press":"Frobnicate"}"#, yes: false)
        #expect(asked.count == 1); #expect(s.pressed.isEmpty)
    }
    @Test func notWhenOnlyWaiting() async {
        let s = bulkFeed(["Cats", "Dogs"])
        _ = await bulkGo(s, #"{"do":"each","ids":[11,21],"press":"Like"}"#, "tell me when there is a new post about cats")
        #expect(s.pressed.isEmpty)
    }
}
