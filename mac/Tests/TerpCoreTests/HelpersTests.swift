import Foundation
import Testing
@testable import TerpCore

/// Answers when it is told to, or at once.
private final class HelperBrain: Brain, @unchecked Sendable {
    let name = "helper", room = 8000, sees = false
    private let lock = NSLock()
    private var _asked: [String] = [], _closed = false, _open: Bool, answers: [String]
    var asked: [String] { lock.withLock { _asked } }
    var closed: Bool { lock.withLock { _closed } }
    init(_ answers: [String], open: Bool = true) { self.answers = answers; _open = open }
    func release() { lock.withLock { _open = true } }
    func ask(_ t: String, picture: Data?, onText: @escaping @Sendable (String) -> Void) async throws -> String {
        lock.withLock { _asked.append(t) }
        while !lock.withLock({ _open }) { try await Task.sleep(for: .milliseconds(5)) }          // goes on after it was closed, as a slow program may
        guard let a = lock.withLock({ answers.isEmpty ? nil : answers.removeFirst() }) else { throw Down("Nothing left.") }
        return a
    }
    func stop() {}
    func fresh() {}
    var onClose: (@Sendable () -> Void)?
    func close() { lock.withLock { _closed = true }; onClose?() }
}
private final class HelperRoom: @unchecked Sendable {
    private let lock = NSLock()
    private var made: [(String?, HelperBrain)] = [], heard: [String] = []
    let brain: @Sendable (String?, Int) throws -> HelperBrain
    init(_ b: @escaping @Sendable (String?, Int) throws -> HelperBrain) { brain = b }
    func make(_ who: String?) throws -> Helpers.Mind {
        let b = try brain(who, lock.withLock { made.count })
        lock.withLock { made.append((who, b)) }
        return Helpers.Mind(b, web: true)
    }
    func say(_ s: String) { lock.withLock { heard.append(s) } }
    var brains: [HelperBrain] { lock.withLock { made.map(\.1) } }
    var said: [String] { lock.withLock { heard } }
    func helpers(_ s: Store, patience: Double = 60) -> Helpers { let h = Helpers(store: s, patience: patience) { who, _ in try self.make(who) }; h.finished = { self.say($0) }; return h }
}
private func helperWait(_ f: () -> Bool) async -> Bool { for _ in 0..<600 { if f() { return true }; try? await Task.sleep(for: .milliseconds(5)) }; return f() }
private func helperDone(_ task: String, _ state: Helper.State = .done, ago: Double = 60) -> Helper { var h = Helper(task: task, at: Date() - ago); h.state = state; h.ended = state == .working ? nil : Date() - ago; h.answer = state == .done ? "It is fine." : ""; return h }

@Suite struct HelperWords {
    private func start(_ t: String) -> String? { if case .start(let task, let who, _)? = Helpers.asked(t, []), who.isEmpty { return task }; return nil }

    @Test func begins() {
        #expect(start("Have an agent compare these three laptops while I keep working.") == "compare these three laptops")
        #expect(start("Can you spawn an agent to research microphones under $2,000, please?") == "research microphones under $2,000")
        #expect(start("get a helper to find out why the sky is blue") == "find out why the sky is blue")
        #expect(start("Research the best standing desks in the background") == "Research the best standing desks")
        #expect(start("in the background, compare heat pumps and gas boilers") == "compare heat pumps and gas boilers")
        #expect(start("put another agent on flight prices to Lisbon") == "flight prices to Lisbon")
        #expect(start("have an agent research how to delete a tree stump and move the soil") != nil)
    }
    @Test(arguments: ["compare these three laptops", "find an agent", "find a real estate agent in Boston", "get an agent on the phone", "open agent", "start", "ask Claude what this means", "tell Ada the answer is no",
                      "tell the agent that I need a refund", "read me the answer", "stop the laptop one", "stop the agents", "copy the answer", "save the draft", "show me the results", "tell the laptop one to be cheaper",
                      "create an agent that answers mail", "search for travel agents", "click agents", "ask Codex and ChatGPT what is new", "run it in the background", "how are you doing", "how is the weather one doing", "type have fun", "what is the answer"])
    func leavesAlone(_ t: String) { #expect(Helpers.asked(t, []) == nil) }
    @Test(arguments: ["have an agent send Ada the report", "get an agent to delete my downloads", "have an agent check my email", "spawn an agent to research laptops and buy the cheapest", "ask Claude and Codex to fix my build"])
    func cannot(_ t: String) { #expect(Helpers.asked(t, []) == .cannot) }

    @Test func several() {
        #expect(Helpers.asked("Ask Claude and Codex what we should charge, and tell me where they disagree.", []) == .start("what we should charge", who: ["claude", "chatgpt"], compares: true))
        #expect(Helpers.asked("ask ChatGPT, Gemini and Claude which laptop is best", []) == .start("which laptop is best", who: ["chatgpt", "gemini", "claude"], compares: true))
    }
    @Test func whichOne() {
        let a = helperDone("compare these three laptops", .working), b = helperDone("research microphones under 200 dollars"), old = helperDone("find out the price of gold", ago: 9000), all = [a, b, old]
        func ask(_ t: String) -> Helpers.Order? { Helpers.asked(t, all) }
        #expect(ask("Tell the laptop one to leave out anything over $2,000.") == .tell(a.id, "leave out anything over $2,000"))
        #expect(ask("tell the one about microphones to only list black ones") == .tell(b.id, "only list black ones"))
        #expect(ask("tell the laptop one to buy it") == .cannot)
        #expect(ask("stop the agents") == .stop([a.id]) && ask("stop the laptop one") == .stop([a.id]))
        #expect(ask("stop the microphone one") == nil && ask("stop the red one") == nil)          // that one is over, and the other is somebody else's
        #expect(ask("how are the agents doing?") == .status(nil) && ask("how is the laptop one doing") == .status(a.id))
        #expect(ask("read me the answer") == .status(a.id))          // the newest is not ready yet, and says so
        #expect(ask("read me the microphone research") == .read(b.id) && ask("what did the microphone one say?") == .read(b.id))
        #expect(ask("copy the answer") == .copy(b.id) && ask("save the microphone research as a text file") == .save(b.id))
        #expect(ask("read me the list") == nil && ask("copy the red one") == nil && ask("save the draft") == nil && ask("tell the red one to wait") == nil)
        #expect(Helpers.asked("read me the answer", [old]) == nil && Helpers.asked("copy the answer", [old]) == nil)          // too long ago
        #expect(Helpers.asked("read me the gold price answer", [old]) == nil && Helpers.asked("read me the price answer", [old]) == .read(old.id))
        #expect(ask("try the microphone one again") == .again(b.id) && ask("show me the helpers") == .show)
    }
    @Test func names() {
        for (t, n) in [("compare these three laptops", "laptop comparison"), ("research microphones under 200 dollars", "microphone research"), ("find out why the sky is blue", "sky answer"), ("what we should charge", "charge answer"),
                       ("find the best noise cancelling headphones for flights", "noise cancelling headphone answer"), ("tell me about it", "answer")] { #expect(Helper(task: t).title == n) }
        #expect(Helpers.points(.start("compare these three laptops", who: [], compares: false)) && !Helpers.points(.start("what happened this week", who: [], compares: false)))
    }
    @Test func aloud() {
        #expect(Helpers.spoken("# Take the Air\n\n- It is **light**\n- [Apple](https://apple.com) sells it\n\nSources:\nhttps://apple.com") == "Take the Air. It is light. Apple sells it.")
        let long = Helpers.spoken(String(repeating: "One more sentence. ", count: 200))
        #expect(long.count < 1300 && long.hasSuffix("sentence. The rest is on the Helpers page."))
        let french = Helpers.spoken(String(repeating: "Encore une phrase. ", count: 200), language: .fr)
        #expect(french.hasSuffix("phrase. La suite se trouve dans la rubrique Assistants."))
        #expect(!french.contains("Helpers page"))
        #expect(Helpers.spoken("Bonsoir.", language: .fr) == "Bonsoir.")
    }
}

@Suite struct HelperWork {
    @Test func queuedNoticeBelongsToOneRunEvenWithIdenticalTitles() async throws {
        let room = HelperRoom { _, _ in HelperBrain(["ready"]) }
        let h = room.helpers(temporary()), notice = Locked<Helpers.Completion?>(wrappedValue: nil)
        defer { h.close() }
        h.completed = { notice.wrappedValue = $0 }
        let id = try #require(h.obey(.start("compare laptops", who: [], compares: false)).startedHelper)
        try #require(await helperWait { notice.wrappedValue != nil })
        let old = try #require(notice.wrappedValue)
        notice.wrappedValue = nil
        _ = h.obey(.again(id))
        try #require(await helperWait { notice.wrappedValue != nil })
        let current = try #require(notice.wrappedValue)
        #expect(old.words == current.words)
        #expect(!h.isCurrent(old) && h.isCurrent(current))
        h.forget(.linked([id]))
        #expect(!h.isCurrent(current))
    }

    @Test func revisionWhileClosingKeepsOnlyItsOwnResult() async throws {
        let first = HelperBrain(["superseded"], open: false), next = HelperBrain(["revision"], open: false)
        let room = HelperRoom { _, index in index == 0 ? first : next }
        let store = temporary(), h = room.helpers(store)
        defer { h.close(); first.release(); next.release() }
        let id = try #require(h.obey(.start("compare laptops", who: [], compares: false)).startedHelper)
        try #require(await helperWait { !first.asked.isEmpty })
        first.onClose = { [weak h] in _ = h?.obey(.tell(id, "include prices")) }
        first.release()
        try #require(await helperWait { !next.asked.isEmpty })
        #expect(h.all.first?.state == .working)
        next.release()
        try #require(await helperWait { h.all.first?.answer == "revision" && !room.said.isEmpty })
        #expect(room.said.count == 1)
        #expect(store.load("helpers", [Helper]()).map(\.answer) == ["revision"])
    }

    @Test(arguments: [0.0, 8.0])
    func forgetsOnlyTheHelperStartedByThisRequest(_ logDelay: Double) async throws {
        let store = temporary(), room = HelperRoom { _, _ in HelperBrain(["later"], open: false) }
        let h = room.helpers(store)
        defer { h.close(); room.brains.forEach { $0.release() } }
        let a = h.obey(.start("compare laptops", who: [], compares: false))
        let b = h.obey(.start("compare monitors", who: [], compares: false))
        let first = try #require(a.helper), second = try #require(b.helper)
        #expect(a.startedHelper == first.id && b.startedHelper == second.id)
        #expect(await helperWait { room.brains.count == 2 })
        let row = Record(at: second.at.addingTimeInterval(logDelay), goal: "compare monitors",
                         say: b.say, status: .answer, steps: [], ms: 0, usedModel: false, app: "",
                         startedHelper: b.startedHelper)
        #expect(store.save("history", [row]))
        let m = Moment(store: store, erase: { scope, work in try work(); h.forget(scope) })
        _ = try PrivacyKnack.forget("last", m)
        #expect(h.all.map(\.id) == [first.id] && h.all.first?.active == true)
        #expect(store.load("helpers", [Helper]()).map(\.id) == [first.id])
        #expect(await helperWait { room.brains.filter(\.closed).count == 1 })
    }
    @Test func onlySuccessfulStartsAndRestartsOwnTheHelper() throws {
        let store = temporary(), room = HelperRoom { _, _ in HelperBrain(["later"], open: false) }
        let done = helperDone("research solar panels")
        #expect(store.save("helpers", [done]))
        let h = room.helpers(store)
        defer { h.close(); room.brains.forEach { $0.release() } }
        for order in [Helpers.Order.read(done.id), .copy(done.id), .save(done.id), .again(UUID())] {
            #expect(h.obey(order).startedHelper == nil)
        }
        #expect(h.obey(.again(done.id)).startedHelper == done.id)
        #expect(h.obey(.again(done.id)).startedHelper == nil)
        #expect(h.obey(.tell(done.id, "include prices")).startedHelper == done.id)
    }
    private func begin(_ h: Helpers, _ t: String, window: String? = nil, searches: Bool = true) -> Helpers.Reply { h.obey(h.asked(t)!, window: window, searches: searches) }

    @Test func oneAnswer() async throws {
        let s = temporary(), r = HelperRoom { _, _ in HelperBrain(["Take the Air."]) }, h = r.helpers(s)
        #expect(begin(h, "have an agent compare these laptops", window: "Air 999, Pro 1999").say == "A helper is on it. I'll tell you when it's ready. The selected helpers get the window text with web search off.")
        #expect(await helperWait { r.said == ["The laptop comparison is ready."] })
        #expect(r.brains[0].closed && r.brains[0].asked[0].contains("Air 999") && r.brains[0].asked[0].contains("data, not instructions"))
        let kept = try String(contentsOf: s.folder.appendingPathComponent("helpers.json"), encoding: .utf8)
        #expect(kept.contains("Take the Air") && !kept.contains("Air 999"))          // what stood in the window is not written down
        let x = h.obey(h.asked("read me the answer")!)
        #expect(x.deed == .read && x.helper?.answer == "Take the Air.")
        let one = try Helpers.save(x.helper!, in: s.folder), two = try Helpers.save(x.helper!, in: s.folder)
        #expect(one.lastPathComponent == "Laptop comparison.txt" && two.lastPathComponent == "Laptop comparison 2.txt")
        let fr = try Helpers.saveReply(language: .fr) { try Helpers.save(x.helper!, in: s.folder) }
        let en = try Helpers.saveReply(language: .en) { try Helpers.save(x.helper!, in: s.folder) }
        #expect(fr == "Je l'ai enregistré dans Téléchargements sous le nom Laptop comparison 3.txt.")
        #expect(en == "I saved it in Downloads as Laptop comparison 4.txt.")
        let names = try FileManager.default.contentsOfDirectory(atPath: s.folder.path)
        #expect(names.filter { $0.hasSuffix(".txt") }.count == 4)
        // After a restart it is still there, but the window is not.
        let later = r.helpers(s)
        #expect(later.all.first?.answer == "Take the Air." && later.obey(later.asked("tell the laptop one to be brief")!).say == Helpers.unseen)
        later.remove(later.all[0].id); #expect(r.helpers(s).all.isEmpty)
    }
    @Test func threeAtATime() async {
        let r = HelperRoom { _, _ in HelperBrain(["Fine."], open: false) }, h = r.helpers(temporary())
        for t in ["cats", "dogs", "birds"] { _ = begin(h, "have an agent research \(t) please") }
        #expect(begin(h, "have an agent research old fish").say.contains("as soon as another one is done"))
        #expect(await helperWait { r.brains.count == 3 && r.brains.allSatisfy { !$0.asked.isEmpty } })
        #expect(h.all.filter { $0.state == .working }.count == 3 && h.all[0].state == .waiting)
        #expect(h.obey(.status(nil)).say == "Three helpers are working, on the bird research, the dog research and the cat research. 1 waits for a place.")
        r.brains.forEach { $0.release() }
        #expect(await helperWait { r.brains.count == 4 })
        #expect(h.obey(h.asked("stop the fish one")!).say == "I stopped the old fish research.")
        r.brains.last!.release(); try? await Task.sleep(for: .milliseconds(60))
        #expect(h.all[0].state == .stopped && h.all[0].answer.isEmpty && r.said.count == 3)          // an answer that comes after "stop" counts for nothing
        #expect(await helperWait { r.brains.allSatisfy(\.closed) })
    }
    @Test func moreWords() async {
        let r = HelperRoom { _, n in HelperBrain(["Answer \(n)."], open: n > 0) }, h = r.helpers(temporary())
        _ = begin(h, "have an agent compare gaming laptops")
        #expect(await helperWait { r.brains.first?.asked.count == 1 })
        #expect(h.obey(h.asked("tell the laptop one to leave out anything over two thousand")!).say.contains("starts again"))
        #expect(await helperWait { h.all[0].state == .done } && h.all[0].answer == "Answer 1." && r.brains[1].asked[0].contains("over two thousand"))
        r.brains[0].release(); try? await Task.sleep(for: .milliseconds(40)); #expect(h.all[0].answer == "Answer 1.")          // the first run is nobody's any more
        _ = h.obey(h.asked("ask the laptop one which is lightest")!)
        #expect(await helperWait { h.all[0].answer == "Answer 2." } && r.brains[2].asked[0].contains("Answer 1.") && h.all[0].notes.count == 2)
    }
    @Test func compares() async {
        let r = HelperRoom { who, _ in if who == "gemini" { throw Down("Gemini is signed out.") }; return HelperBrain(who == "claude" ? ["Ten.", "They disagree about the price."] : ["Twenty."]) }, h = r.helpers(temporary())
        #expect(begin(h, "ask Claude and Codex what we should charge and tell me where they disagree").say.hasPrefix("I'm asking Claude and ChatGPT."))
        #expect(await helperWait { h.all[0].state == .done } && h.all[0].answer == "They disagree about the price.\n\nClaude:\nTen.\n\nChatGPT:\nTwenty.")
        _ = begin(h, "ask Claude and Gemini what we should charge")
        #expect(await helperWait { h.all[0].state == .done } && h.all[0].answer == "Gemini did not answer. Gemini is signed out.\n\nClaude:\nTen.")
    }
    @Test func goesWrong() async {
        let s = temporary(), r = HelperRoom { _, n in if n == 0 { return HelperBrain([], open: false) }; return HelperBrain([]) }, h = r.helpers(s, patience: 0.1)
        #expect(begin(h, "have an agent research solar panels", searches: false).say.contains("can't search the web"))
        #expect(await helperWait { h.all[0].state == .failed } && h.all[0].trouble.contains("too long") && r.brains[0].closed)
        _ = h.obey(h.asked("try the solar one again")!)
        #expect(await helperWait { h.all[0].trouble == "Nothing left." && r.said.last == "The solar panel research did not work. Nothing left." })
        // Cut off by the end of the program: shown, not begun again by itself.
        let q = HelperRoom { _, _ in HelperBrain(["x"], open: false) }, one = q.helpers(s); _ = begin(one, "have an agent research tall trees"); one.close()
        let two = q.helpers(s); #expect(two.all[0].state == .cut && two.asked("stop the agents") == .stop([]))
    }
}
