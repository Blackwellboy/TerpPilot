#if DEBUG
import AppKit
import SwiftUI
import TerpCore

/// `TerpPilot --shots FOLDER`: a picture of every state, made by the app from its own windows. For working on how it looks.
@MainActor enum Shots {
    private typealias Grab = @convention(c) (CGRect, UInt32, UInt32, UInt32) -> Unmanaged<CGImage>?
    private static let grab: Grab? = dlsym(UnsafeMutableRawPointer(bitPattern: -2), "CGWindowListCreateImage").map { unsafeBitCast($0, to: Grab.self) }

    /// `TerpPilot --type N`: opens and closes the bar's text box N times. It takes the keyboard while it runs.
    static func type(_ times: Int) {
        let t = Assistant(store: Store(folder: FileManager.default.temporaryDirectory.appendingPathComponent("terp-try-\(UUID().uuidString)")))
        t.prefs.ready = true; t.prefs.speaks = false; t.prefs.bar = true
        let bar = CapsulePanel(t); setvbuf(stdout, nil, _IOLBF, 0)
        Task { @MainActor in
            try? await Task.sleep(for: .seconds(0.6))
            var took = 0
            for i in 0..<times {
                t.typing = true; try? await Task.sleep(for: .milliseconds([60, 200, 450][i % 3])); if bar.isKeyWindow { took += 1 }
                t.typing = false; try? await Task.sleep(for: .milliseconds([40, 150, 300][i % 3]))
            }
            print("opened \(times) times, took the keyboard \(took) times"); exit(0)
        }
    }

    /// `TerpPilot --idle SECONDS`: how much of a processor core the bar needs while nothing happens, and then the window with it.
    static func idle(_ seconds: Double) {
        let t = Assistant(store: Store(folder: FileManager.default.temporaryDirectory.appendingPathComponent("terp-try-\(UUID().uuidString)")))
        t.prefs.ready = true; t.prefs.speaks = false; t.prefs.bar = true
        let bar = CapsulePanel(t); setvbuf(stdout, nil, _IOLBF, 0)
        func used() -> Double { var r = rusage(); getrusage(RUSAGE_SELF, &r); return Double(r.ru_utime.tv_sec + r.ru_stime.tv_sec) + Double(r.ru_utime.tv_usec + r.ru_stime.tv_usec) / 1e6 }
        func measure(_ what: String) async {
            try? await Task.sleep(for: .seconds(2.5))
            let from = used(), at = Date(); try? await Task.sleep(for: .seconds(seconds))
            print("\(what): \((1000 * (used() - from) / Date().timeIntervalSince(at)).rounded() / 10) % of a core")
        }
        Task { @MainActor in
            await measure("only the bar")
            let w = Delegate.window(MainView(terp: t, nav: Nav())); w.orderFront(nil); await measure("the bar and the window")
            w.contentView = nil; w.close(); await measure("the window closed again")
            withExtendedLifetime(bar) { exit(0) }
        }
    }

    /// `TerpPilot --drag FOLDER`: moves the bar about with a mouse that is made up and only its own window hears of.
    static func drag(to folder: String) {
        let dir = URL(fileURLWithPath: folder); try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let t = Assistant(store: Store(folder: FileManager.default.temporaryDirectory.appendingPathComponent("terp-try-\(UUID().uuidString)")))
        t.prefs.ready = true; t.prefs.speaks = false; t.prefs.bar = true
        let bar = CapsulePanel(t); setvbuf(stdout, nil, _IOLBF, 0)
        var bad = 0, at = CGPoint.zero
        bar.mouse = { at }
        func check(_ what: String, _ ok: Bool) { print(ok ? "ok  " : "BAD ", what); if !ok { bad += 1 } }
        func wait(_ s: Double) async { try? await Task.sleep(for: .seconds(s)) }
        func shot(_ n: String) { if let i = grab?(.null, 1 << 3, UInt32(bar.windowNumber), 1)?.takeRetainedValue() { try? NSBitmapImageRep(cgImage: i).representation(using: .png, properties: [:])?.write(to: dir.appendingPathComponent(n + ".png")) } }
        func send(_ k: NSEvent.EventType) {
            let p = CGPoint(x: at.x - bar.frame.minX, y: at.y - bar.frame.minY)
            if let e = NSEvent.mouseEvent(with: k, location: p, modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: bar.windowNumber, context: nil, eventNumber: 0, clickCount: 1, pressure: k == .leftMouseUp ? 0 : 1) { NSApp.postEvent(e, atStart: false) }
        }
        func pull(from a: CGPoint, to b: CGPoint) async {
            at = a; send(.leftMouseDown); await wait(0.03)
            for i in 1...6 { at = CGPoint(x: a.x + (b.x - a.x) * CGFloat(i) / 6, y: a.y + (b.y - a.y) * CGFloat(i) / 6); send(.leftMouseDragged); await wait(0.016) }
            send(.leftMouseUp); await wait(0.45)
        }
        func inside() -> Bool { NSScreen.screens.contains { $0.frame.insetBy(dx: -1, dy: -1).contains(bar.bar) } }
        DispatchQueue.main.asyncAfter(deadline: .now() + 50) { print("BAD  too slow"); exit(3) }
        Task { @MainActor in
            await wait(0.8)
            let s = NSScreen.main!.frame, usual = bar.bar
            check("it starts under the middle", abs(usual.midX - s.midX) < 2 && usual.minY < s.midY)
            for (name, to) in [("top-left", CGPoint(x: s.minX + 20, y: s.maxY - 60)), ("top-right", CGPoint(x: s.maxX - 20, y: s.maxY - 60)), ("middle", CGPoint(x: s.midX + 40, y: s.midY + 90)), ("bottom-right", CGPoint(x: s.maxX - 20, y: s.minY + 20)), ("bottom-left", CGPoint(x: s.minX + 20, y: s.minY + 20)), ("free", CGPoint(x: s.minX + s.width * 0.25, y: s.minY + s.height * 0.3))] {
                let b = bar.bar; await pull(from: CGPoint(x: b.minX + 24, y: b.midY), to: to)
                let small = bar.bar, spot = t.prefs.spot
                check("dragged to \(name): \(Int(small.midX)), \(Int(small.midY))", inside() && spot != nil && (name != "free" && name != "middle" || hypot(small.minX + 24 - to.x, small.midY - to.y) < 3))
                t.pretend(.holding, "Should I do this?", question: "Send: “Hi, we’ll be closed on Monday, December 28.”"); await wait(0.5)
                check("  a question there is on the screen: \(Int(bar.bar.width)) x \(Int(bar.bar.height))", inside() && bar.bar.height > 120); if name == "top-right" { shot("drag-question") }
                t.pretend(.listening, ""); await wait(0.5)
                let over = bar.bar.insetBy(dx: -6, dy: -6).contains(NSEvent.mouseLocation)          // your own mouse lies on it, so it shows its buttons
                check("  and small it is there too: \(Int(bar.bar.width)) wide\(over ? ", under your mouse" : "")", inside() && (over || bar.bar.width < 90))
                t.pretend(.asleep, open: false, ""); await wait(0.45)
                check("  and it comes back to its place", hypot(bar.bar.minX - small.minX, bar.bar.minY - small.minY) < 2)
            }
            t.typing = true; await wait(0.35)
            var b = bar.bar; await pull(from: CGPoint(x: b.midX, y: b.midY), to: CGPoint(x: b.midX + 150, y: b.midY + 60))
            check("dragged by its empty text box: from \(b.integral) to \(bar.bar.integral), the real mouse at \(NSEvent.mouseLocation)", abs(bar.bar.midX - b.midX - 150) < 3 && abs(bar.bar.minY - b.minY - 60) < 3 && t.typing)
            b = bar.bar; at = CGPoint(x: b.midX, y: b.midY); send(.leftMouseDown); await wait(0.03); send(.leftMouseUp); await wait(0.2)
            (bar.firstResponder as? NSTextView)?.insertText("hello there", replacementRange: NSRange(location: NSNotFound, length: 0)); await wait(0.15)
            check("a click in the text box still writes there", (bar.firstResponder as? NSTextView)?.string == "hello there"); shot("drag-type")
            b = bar.bar; await pull(from: CGPoint(x: b.maxX - 40, y: b.midY), to: CGPoint(x: b.maxX - 140, y: b.midY + 30))
            check("dragged by Send, and nothing was sent", abs(bar.bar.maxX - b.maxX + 100) < 3 && t.typing && t.history.isEmpty && !t.busy)
            t.typing = false; await wait(0.4)
            t.pretend(.holding, "Should I do this?", question: "Send: “Hi”"); await wait(0.5)
            async let answer = t.pretendAsk("Send: “Hi”"); await wait(0.5)
            b = bar.bar; at = CGPoint(x: b.minX + 100, y: b.minY + 35); send(.leftMouseDown); await wait(0.05); send(.leftMouseUp)
            check("a click on “No, leave it” is still a click", await answer == false)
            let other = CapsulePanel(t); await wait(0.6); check("the next start finds the same place", hypot(other.bar.midX - bar.bar.midX, other.bar.minY - bar.bar.minY) < 3); other.orderOut(nil)
            CapsuleBar.always = true; let third = CapsulePanel(t); bar.orderOut(nil); third.mouse = { at }; t.pretend(.asleep, open: false, ""); await wait(0.7); CapsuleBar.always = false
            @MainActor func press() async {
                let r = third.bar; at = CGPoint(x: r.maxX - 27, y: t.prefs.spot?.top == true ? r.minY + 26 : r.maxY - 26); let p = CGPoint(x: at.x - third.frame.minX, y: at.y - third.frame.minY)
                for k in [NSEvent.EventType.leftMouseDown, .leftMouseUp] { if let e = NSEvent.mouseEvent(with: k, location: p, modifierFlags: [], timestamp: ProcessInfo.processInfo.systemUptime, windowNumber: third.windowNumber, context: nil, eventNumber: 0, clickCount: 1, pressure: 1) { NSApp.postEvent(e, atStart: false) }; await wait(0.05) }
                await wait(0.2)
            }
            t.prefs.speaks = true; t.sample(""); await wait(0.15); let spoke = t.speaking; await press()
            check("the speaker button ends the voice in the middle of a sentence", spoke && !t.prefs.speaks && !t.speaking)
            await press(); check("and turns it on again", t.prefs.speaks); t.prefs.speaks = false; third.orderOut(nil); bar.orderFrontRegardless()
            t.prefs.spot = nil; t.pretend(.asleep, open: false, ""); await wait(0.5); check("put back in Settings", abs(bar.bar.midX - NSScreen.screens.first { $0.frame.intersects(bar.bar) }!.frame.midX) < 2)
            print(bad == 0 ? "all right" : "\(bad) wrong"); exit(bad == 0 ? 0 : 1)
        }
    }

    /// No connection or Keychain access. Exercise the same decisions as Settings and Doctor.
    private static func modelChoices(_ check: (String, Bool) -> Void) {
        let first = DoctorMac.AccountCheck(.antigravity), retry = DoctorMac.AccountCheck(.antigravity)
        var account = AccountStatus(first)
        account.signed = .yes
        account.receive([("old", "Previous plan")], from: first)
        check("a confirmed Antigravity plan offers its models", account.gemini.map(\.id) == ["old"])
        account = AccountStatus(retry)
        check("Check again clears both the sign-in and the previous plan immediately",
              account.signed == nil && account.gemini.isEmpty && !account.offersModels)
        account.signed = .yes
        check("a status-only retry requests a fresh list", !retry.signing && account.offersModels)
        account.receive([("new", "Current plan")], from: retry)
        account.receive([("old", "Late answer")], from: first)
        check("a late list from the previous account is ignored", account.gemini.map(\.id) == ["new"])
        account.receive([], from: retry)
        check("an unsuccessful model lookup leaves no choices", account.gemini.isEmpty)
        for status in [Doctor.Sign.no, .unknown, .key] {
            let unconfirmed = DoctorMac.AccountCheck(.antigravity)
            account = AccountStatus(unconfirmed)
            account.signed = status
            account.receive([("old", "Previous plan")], from: unconfirmed)
            check("an unconfirmed sign-in offers no previous choices", !account.offersModels && account.gemini.isEmpty)
        }

        let root = "http://127.0.0.1:1234"
        var asked = Preferences()
        asked.brain = .server; asked.serverAddress = root + "/"; asked.serverModel = "second"
        let found = (address: root + "/v1", names: ["first", "second"])
        do {
            let list = try ServerModels(found, for: asked)
            check("Find keeps both choices at /v1 and preserves a selected model",
                  list.address == found.address && list.at(found.address)?.names == found.names && list.model == "second")
            check("Doctor directs a pathless server to Find models", try DoctorChecks.modelTrouble(asked, found)?.contains("Find models") == true)
            var fallback = Doctor.Facts(), queried = false
            func savedKey() -> Bool { queried = true; return true }
            try DoctorChecks.checkModels(.needsKey(host: "127.0.0.1", viaFallback: true), asked, &fallback, hasKey: savedKey())
            check("a key on the host cannot validate a failed configured route",
                  !queried && !fallback.untried && fallback.trouble?.contains("Find models") == true)
            var edited = asked
            edited.serverAddress = list.address + "/"
            var configured = Doctor.Facts(), missing = Doctor.Facts()
            let direct = WebBrain.ModelProbe.needsKey(host: "127.0.0.1", viaFallback: false)
            try DoctorChecks.checkModels(direct, edited, &configured, hasKey: savedKey())
            check("a protected configured route with a saved key stays untested", queried && configured.untried && configured.trouble == nil)
            try DoctorChecks.checkModels(direct, edited, &missing, hasKey: false)
            check("a protected configured route still needs its missing key", !missing.untried && missing.trouble?.contains("wants a key") == true)
            check("Doctor and chat agree on the trailing slash", try DoctorChecks.modelTrouble(edited, found) == nil)
            check("a different address hides old choices and invalidates a pending search",
                  list.at(edited.serverAddress) == nil && !ServerModels.current(asked, edited))
            check("an empty list cannot confirm a model", try DoctorChecks.modelTrouble(edited, (found.address, [])) != nil)
            check("Doctor still accepts a local model's latest tag", try DoctorChecks.modelTrouble(edited, (found.address, ["second:latest"])) == nil)
            let single = try ServerModels((found.address, ["only"]), for: asked)
            check("a single offered model is filled in", single.model == "only")
            edited = asked; edited.serverModel = "new"
            check("a late search cannot replace a newly typed model", !ServerModels.current(asked, edited))
            edited = asked; edited.brain = .apple
            check("a late search cannot change another brain", !ServerModels.current(asked, edited))
            check("discovery cannot transfer a key to a different port",
                  (try? ServerModels(("http://127.0.0.1:4321/v1", found.names), for: asked)) == nil)
        } catch { check("model discovery settings", false) }
    }

    /// No audio or networking. Deliver callbacks by hand, including after cancellation.
    private static func checkPlayback(_ check: (String, Bool) -> Void) {
        let a = "https://voice.invalid/a", b = "https://voice.invalid/b"
        check("reply credentials belong to one service and path",
              Keychain.speechVoice(a) != Keychain.speechVoice(b) && Keychain.speechVoice(a) != Keychain.speechServer(a))
        let voice = Voice()
        var sent = [String](), here = [String](), edges = [Bool]()
        var ends = [(Bool) -> Void](), tasks = [Task<Void, Never>]()
        voice.changed = { edges.append($0) }
        voice.localForTest = { text, _ in here.append(text) }
        voice.playbackForTest = { text, address, key, done in
            sent.append("\(address) \(key) \(text)")
            ends.append(done)
            let task = Task { @MainActor in }
            tasks.append(task)
            return task
        }
        func say(_ text: String) { voice.say(text, voice: "", .en) }
        let first = SpeechServerConfig(ttsEnabled: true, ttsAddress: a)
        var second = SpeechServerConfig(ttsEnabled: true, ttsAddress: b)
        say("default")
        voice.configureSpeechServer(first, key: "one")
        say("first"); say("private")
        voice.configureSpeechServer(second, key: "one")
        say("second"); say("next")
        ends.first?(false)
        check("changing servers cancels old requests and drops queued text",
              tasks.first?.isCancelled == true && sent == ["\(a) one first", "\(b) one second"]
              && here == ["default"] && edges == [true, false, true])
        let secondClip = ends.last
        secondClip?(true)
        secondClip?(false)
        check("an old playback deadline cannot stop the next clip",
              sent.count == 3 && sent.last == "\(b) one next" && edges == [true, false, true] && here == ["default"])
        let prior = ends.last
        say("old queue")
        voice.configureSpeechServer(second, key: "two")
        say("fresh")
        prior?(true)
        check("rotating credentials discards queued speech", sent.count == 4 && sent.last == "\(b) two fresh")
        voice.sayLocal("approval", voice: "", .en)
        ends.last?(false)
        check("approval stays local and supersedes remote speech",
              here == ["default", "approval"] && sent.count == 4 && tasks.last?.isCancelled == true)
        say("last"); say("unsent")
        second.ttsEnabled = false
        voice.configureSpeechServer(second, key: "")
        ends.last?(false)
        say("off")
        check("opting out silences callbacks without replaying old text",
              here == ["default", "approval", "off"] && sent.count == 5 && tasks.allSatisfy { $0.isCancelled })
        voice.configureSpeechServer(first, key: "one")
        say("interrupted")
        let interrupted = ends.last
        voice.hush()
        say("reply"); say("continued")
        interrupted?(false)
        check("Stop cannot leave a late callback that unmutes a new reply",
              edges.last == true && sent.count == 7 && here.last == "off")
        ends.last?(false)
        check("a current failure falls back in order and unmutes once",
              here.suffix(2) == ["reply", "continued"] && edges.suffix(2) == [true, false] && sent.count == 7)

        // Mid-reply offline drop: sentence 1 finishes on a local Kokoro server,
        // sentence 2 drops offline with sentence 3 queued. Only the unfinished
        // sentences fall back to Mac in order, new replies stay on Mac during
        // the 20-second cooldown, and remote speech resumes once cooldown ends.
        let kokoro = Voice()
        let droppedAt = Date(timeIntervalSinceReferenceDate: 1_000)
        var clock = droppedAt
        var kSent: [String] = [], kLocal: [String] = [], kEdges: [Bool] = []
        var kEnds: [(Bool) -> Void] = []
        kokoro.nowForTest = { clock }
        kokoro.changed = { kEdges.append($0) }
        kokoro.localForTest = { text, _ in kLocal.append(text) }
        kokoro.playbackForTest = { text, address, _, done in
            kSent.append("\(address) \(text)")
            kEnds.append(done)
            return Task { @MainActor in }
        }
        let kokoroAddr = "http://127.0.0.1:8880/v1"
        kokoro.configureSpeechServer(
            SpeechServerConfig(ttsEnabled: true, ttsAddress: kokoroAddr, ttsModel: "kokoro", ttsVoice: "bf_lily"),
            key: ""
        )
        kokoro.say("First sentence.", voice: "", .en)
        kokoro.say("Second sentence.", voice: "", .en)
        kokoro.say("Third sentence.", voice: "", .en)
        kEnds.first?(true)
        check("mid-reply advances to the next sentence after sentence 1 succeeds",
              kSent == ["\(kokoroAddr) First sentence.", "\(kokoroAddr) Second sentence."]
              && kLocal.isEmpty && kEdges == [true])
        kEnds.last?(false)
        check("dropping offline mid-reply finishes remaining sentences on Mac without repeating sentence 1",
              kLocal == ["Second sentence.", "Third sentence."] && kSent.count == 2 && kEdges == [true, false])
        clock = droppedAt.addingTimeInterval(19.999)
        kokoro.say("Fourth sentence.", voice: "", .en)
        check("replies just before 20 seconds go straight to Mac without hitting the offline server",
              kLocal == ["Second sentence.", "Third sentence.", "Fourth sentence."] && kSent.count == 2)
        clock = droppedAt.addingTimeInterval(20)
        kokoro.say("Fifth sentence.", voice: "", .en)
        kEnds.last?(true)
        check("remote speech resumes exactly 20 seconds after the failure",
              kSent == ["\(kokoroAddr) First sentence.", "\(kokoroAddr) Second sentence.", "\(kokoroAddr) Fifth sentence."]
              && kLocal.count == 3 && kEdges == [true, false, true, false])

        let notices = Voice()
        var readings = [(String, Tongue)]()
        notices.localForTest = { readings.append(($0, $1)) }
        let staleNotice = notices.replyID
        notices.stopReplies()
        let activeNotice = notices.replyID
        notices.sayNotices([.init(text: "Reminder: walk", language: .en, reply: activeNotice)], voice: "", speed: 1)
        check("an immediate reminder keeps its English voice", readings.count == 1 && readings[0].0 == "Reminder: walk" && readings[0].1 == .en)
        readings.removeAll()
        notices.sayNotices([.init(text: "Reminder: walk", language: .en, reply: activeNotice),
                            .init(text: "withdrawn", language: .fr, reply: staleNotice),
                            .init(text: "Votre minuteur est terminé", language: .fr, reply: activeNotice),
                            .init(text: "silent", language: .en, reply: nil),
                            .init(text: "Helper finished", language: .en, reply: activeNotice)], voice: "", speed: 1)
        check("delayed notices keep their own voices and skip muted or withdrawn replies",
              readings.map { $0.0 } == ["Reminder: walk", "Votre minuteur est terminé", "Helper finished"]
                && readings.map { $0.1 } == [.en, .fr, .en])

        // Wake results can wait upstream of the player. Deliver a late
        // callback both ways, directly and while a follow-up is still live.
        let pending = Voice()
        var delivered: [String] = []
        pending.localForTest = { text, _ in delivered.append("local " + text) }
        var complete: ((Bool) -> Void)?
        pending.playbackForTest = { text, address, _, done in
            complete = done
            delivered.append(address + " " + text)
            return Task { @MainActor in }
        }
        func result(_ text: String, _ route: UUID, held: Bool) -> UUID? {
            pending.result(text, from: route, voice: "", .en, speed: 1, wakeCall: held ? 7 : nil, listening: held)
        }
        func revoked(_ label: String, change: () -> Void) {
            let captured = pending.replyID
            let queued = result("private", captured, held: true)
            change()
            let late = result("delayed", captured, held: true)
            _ = result("direct", captured, held: false)
            let drained = pending.wakeReplies.take(call: 7, listening: false)
            pending.sayNotices([.init(text: "old", language: .fr, reply: captured)], voice: "", speed: 1)
            check(label, queued != nil && late == nil && drained.isEmpty && delivered.isEmpty)
        }
        revoked("enabling server speech cannot forward a deferred Apple reply") {
            pending.configureSpeechServer(first, key: "one")
        }
        second.ttsEnabled = true
        revoked("a different reply destination cannot inherit a wake reply") {
            pending.configureSpeechServer(second, key: "one")
        }
        revoked("key rotation revokes queued and unfinished replies") {
            pending.configureSpeechServer(second, key: "two")
        }
        revoked("changing the voice model revokes pending text") {
            second.ttsModel = "other"
            pending.configureSpeechServer(second, key: "two")
        }
        revoked("opting out and back in cannot revive the original reply") {
            pending.configureSpeechServer(SpeechServerConfig(), key: "")
            pending.configureSpeechServer(second, key: "two")
        }
        revoked("Stop also withdraws an in-flight result") { pending.stopReplies() }
        let current = pending.replyID
        let held = result("kept", current, held: true)
        pending.configureSpeechServer(second, key: "two")
        second.enabled = true
        second.address = "https://transcription.invalid/v1"
        pending.configureSpeechServer(second, key: "two")
        let kept = pending.wakeReplies.take(call: 7, listening: false)
        _ = result("fresh", current, held: false)
        check("unchanged speech and transcription-only edits preserve replies",
              held != nil && kept.map(\.text) == ["kept"] && delivered == ["\(b) fresh"])
        pending.stopReplies()

        delivered.removeAll()
        let route = pending.replyID
        func receipt(held: Bool) {
            _ = pending.result("declined draft", from: route, voice: "", .en, speed: 1,
                               wakeCall: held ? 7 : nil, listening: held, localOnly: true)
        }
        receipt(held: false)
        _ = result("first", route, held: true)
        receipt(held: true)
        _ = result("last", route, held: true)
        pending.speakHeld(call: 7, listening: true, enabled: true, voice: "", speed: 1)
        check("an immediate refusal stays local and a wake result waits", delivered == ["local declined draft"])
        pending.speakHeld(call: 7, listening: false, enabled: true, voice: "", speed: 1)
        check("a mixed wake batch stays in order and never sends a refused draft",
              delivered == ["local declined draft", "local first", "local declined draft", "local last"])
        delivered.removeAll()
        receipt(held: true)
        pending.speakHeld(call: 7, listening: false, enabled: false, voice: "", speed: 1)
        check("muting drains protected replies silently", pending.wakeReplies.isEmpty && delivered.isEmpty)
        _ = result("old", route, held: false)
        _ = result("queued", route, held: false)
        let stale = complete
        _ = result("waiting", route, held: true)
        pending.preview("sample", voice: "", .en, speed: 1.25)
        stale?(false)
        pending.speakHeld(call: 7, listening: false, enabled: true, voice: "", speed: 1)
        check("a preview replaces playback without handing old audio to the next reply",
              delivered == ["\(b) old", "local sample", "\(b) waiting"])
        pending.stopReplies()
    }

    /// Session state and the exact review text, without reading a file,
    /// opening a confirmation panel or creating a process.
    private static func localTools(_ check: (String, Bool) -> Void) {
        let config = MCPServerConfig(name: "fixture", enabled: true, command: "/Example/Test Server",
                                     args: ["two words", "a\"b", ""], tools: ["read", "write"], readOnly: ["read"], allowWrite: false)
        var session = MCPSession([config])
        guard let server = session.servers.first, let details = MCPSettings.details(server),
              let json = try? JSONSerialization.jsonObject(with: Data(details.utf8)) as? [String: Any] else {
            check("there is a complete server review", false); return
        }
        check("a file cannot enable a server", !server.enabled)
        check("the review shows the exact argument boundaries and only permitted tools",
              json["name"] as? String == config.name && json["command"] as? String == config.command &&
              json["args"] as? [String] == config.args && json["tools"] as? [String] == ["read"])
        let stale = session.revision
        session = MCPSession([config])
        check("reloading the same server invalidates an old confirmation", !session.change(server, from: stale, enabled: true))
        var changed = server; changed.args = ["different"]
        let current = session.revision
        check("a matching name cannot substitute different arguments", !session.change(changed, from: current, enabled: true))
        check("only the reviewed server can be selected", session.change(server, from: current, enabled: true))
        let active = session.servers[0], revision = session.revision
        check("stopping retires the selection", session.change(active, from: revision, enabled: false) && !session.servers[0].enabled)
        check("a previous confirmation cannot restart it", !session.change(server, from: current, enabled: true))
        let reviewed = session.revision
        check("the stopped server can be reviewed again", session.change(server, from: reviewed, enabled: true))
        let running = session.revision
        session.retire()
        check("retiring a planner keeps the configuration but revokes the running session",
              session.servers == [server] && session.revision != running)
        check("the former approval cannot start the retained server", !session.change(server, from: reviewed, enabled: true))
    }

    private static func localGuides(_ check: (String, Bool) -> Void) {
        var p = Preferences()
        check("the built-in planner has no guide destination", p.brain == .apple && p.skillDestination == nil)
        p.brain = .claude; p.claudeModel = "steps"; p.thinkerModel = "questions"
        check("the guide names the planner, not the questions model", p.skillDestination == "Claude Code (steps)")
        p.brain = .server; p.serverModel = "org/example"
        p.serverAddress = "https://models.invalid:8443/private/v1?token=hidden"
        check("the destination omits paths and queries", p.skillDestination == "https models.invalid:8443 (org:example)")
        let snapshot = p
        p.serverAddress = "https://models.invalid:8443/other/v1"
        check("a matching label cannot carry approval to another path", p.skillDestination == snapshot.skillDestination && !p.sameBrain(as: snapshot))
        p.serverAddress = "https://someone:secret@models.invalid/v1"
        check("addresses with credentials cannot be reviewed", p.skillDestination == nil)
        p.serverAddress = "https://studio/v1"
        check("a host that could be replaced by a .local address is ineligible", p.skillDestination == nil)
        p.serverAddress = "http://localhost:1234/v1"
        check("the loopback server remains identifiable", p.skillDestination == "http localhost:1234 (org:example)")
        p = snapshot; p.serverModel = "/Users/example/weights"
        check("model paths stay out of the prompt", p.skillDestination == nil)
        p.serverModel = "sk-not-a-model"
        check("a key pasted into the model field stays out of the prompt", p.skillDestination == nil)
        let saved = try? JSONDecoder().decode(Preferences.self, from: Data(#"{"skills":true}"#.utf8))
        check("a saved setting cannot opt in to guides", saved == Preferences())
    }

    /// `TerpPilot --try FOLDER`: the real assistant, bar and window, with a store of their own, given harmless commands.
    static func live(to folder: String) {
        let dir = URL(fileURLWithPath: folder); try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        let t = Assistant(store: Store(folder: FileManager.default.temporaryDirectory.appendingPathComponent("terp-try-\(UUID().uuidString)")))
        t.prefs.ready = true; t.prefs.speaks = false; t.prefs.bar = true
        let w = Delegate.window(MainView(terp: t, nav: Nav())), bar = CapsulePanel(t); w.orderFront(nil)
        var bad = 0
        setvbuf(stdout, nil, _IOLBF, 0)
        DispatchQueue.main.asyncAfter(deadline: .now() + 55) { print("BAD  too slow: \(t.phase) “\(t.line)” “\(t.sub)” question “\(t.question)”"); exit(3) }
        func check(_ what: String, _ ok: Bool) { print(ok ? "ok  " : "BAD ", what); if !ok { bad += 1 } }
        modelChoices(check)
        let watched = Assistant(store: Store(folder: dir.appendingPathComponent("setup-watch")))
        watched.prefs.ready = true
        watched.pretend(.asleep, open: false, "", watches: [Watch(picture: "Ready", "Build", goal: "open Calculator")])
        watched.restartSetup()
        check("a pending watch blocks setup changes", watched.prefs.ready && watched.setupOriginal == nil)
        let beforeSetup = t.prefs
        t.restartSetup()
        t.prefs.liveVoice = true
        check("rerunning setup preserves saved choices until finished", !t.prefs.ready && t.store.load("settings", Preferences()) == beforeSetup)
        t.stageKey("anthropic", "unsaved-test-value")
        let replySlot = Keychain.speechVoice(SpeechServer.grok)
        t.stageKey(replySlot, "")
        t.prefs.speechServer.ttsEnabled = false
        check("explicit reply key deletion survives switching off the voice", t.setupRemovals == [replySlot])
        let lookupRevision = t.setupRevision
        check("setup stages a key before confirmation", t.pendingKey("anthropic") == "unsaved-test-value")
        t.cancelSetup()
        check("cancel drops key edits and invalidates in-flight model discovery", t.pendingKey("anthropic") == nil && t.setupRemovals.isEmpty && lookupRevision != t.setupRevision)
        check("cancel restores the current setup", t.prefs == beforeSetup && t.setupOriginal == nil)
        t.restartSetup()
        t.prefs.speechServer.ttsAddress = SpeechServer.grok
        t.prefs.speechServer.ttsEnabled = true
        t.stageKey(replySlot, "test-only")
        t.stageKey("anthropic", "")
        var attemptedSlots: [String] = []
        t.completeSetup(keys: SetupKeys(read: { _ in Data([1]) }) { slot, _, _ in
            attemptedSlots.append(slot); return slot != "anthropic"
        })
        check("failed removal blocks voice activation", attemptedSlots == ["anthropic"] && t.setupError != nil && !t.prefs.ready)
        t.cancelSetup()
        check("failed confirmation can be discarded", t.prefs == beforeSetup && t.pendingKey(replySlot) == nil)
        t.restartSetup()
        t.prefs.brain = .anthropic
        t.prefs.speechServer.ttsAddress = SpeechServer.grok
        t.prefs.speechServer.ttsEnabled = true
        t.stageKey("anthropic", "replacement")
        t.stageKey(replySlot, "test-only")
        let otherSlot = Keychain.server("https://other.example/v1")
        t.stageKey(otherSlot, "discarded-choice")
        let originalKeys = ["anthropic": Data([1]), otherSlot: Data([2])]
        var fakeKeys = originalKeys
        attemptedSlots = []
        t.completeSetup(keys: SetupKeys(read: { fakeKeys[$0] }) { slot, _, value in
            attemptedSlots.append(slot)
            guard slot != replySlot else { return false }
            fakeKeys[slot] = value
            return true
        })
        check("a failed voice save restores the original model key and keeps both changes for retry",
              attemptedSlots == ["anthropic", replySlot, "anthropic"] && fakeKeys == originalKeys &&
              t.pendingKey("anthropic") == "replacement" && t.pendingKey(replySlot) == "test-only" &&
              t.setupError != nil && !t.prefs.ready && t.store.load("settings", Preferences()) == beforeSetup)
        t.cancelSetup()
        check("cancel leaves the restored and unrelated keys intact", fakeKeys == originalKeys && t.prefs == beforeSetup)
        t.restartSetup()
        t.prefs.liveVoice = true
        t.completeSetup()
        check("confirm commits the new setup", t.prefs.ready && t.store.load("settings", Preferences()).liveVoice)
        t.prefs = beforeSetup
        localTools(check)
        localGuides(check)
        check("guide loading starts off in the app's own folder", t.guides == .off &&
              t.skillsFolder == t.store.folder.appendingPathComponent("Skills", isDirectory: true))
        check("launch loads no tool configuration", t.mcpFile == .unread && t.mcpSession.servers.isEmpty)
        // The isolated store starts with Apple's planner. No model or server is contacted.
        check("Apple Intelligence cannot start local tools or load guides", t.prefs.brain == .apple && !t.canStartMCP && !t.canLoadSkills)
        t.prefs.brain = .chatgpt
        check("a supported planner can review servers and load guides when idle", t.canStartMCP && t.canLoadSkills)
        t.prefs.brain = .apple
        func shot(_ n: String, _ w: NSWindow) { if let i = grab?(.null, 1 << 3, UInt32(w.windowNumber), 1)?.takeRetainedValue() { try? NSBitmapImageRep(cgImage: i).representation(using: .png, properties: [:])?.write(to: dir.appendingPathComponent(n + ".png")) } }
        func wait(_ s: Double, _ until: () -> Bool = { false }) async { let end = Date() + s; while Date() < end && !until() { try? await Task.sleep(for: .milliseconds(20)) } }
        Task { @MainActor in
            checkPlayback(check)
            // A disconnected live call and inert job exercise the real approval,
            // close and result routes. Capture either speech destination in memory.
            do {
                let a = Assistant(store: Store(folder: dir.appendingPathComponent("approval-\(UUID().uuidString)")))
                a.prefs.ready = true; a.prefs.speaks = true; a.prefs.buttonApprovals = false
                let voice = a.demoVoice
                var spoken = [String]()
                voice.localForTest = { text, _ in spoken.append("Mac " + text) }
                voice.playbackForTest = { text, _, _, _ in
                    spoken.append("server " + text)
                    return Task { @MainActor in }
                }
                voice.configureSpeechServer(SpeechServerConfig(ttsEnabled: true, ttsAddress: "https://voice.invalid/test"), key: "")
                for route in ["approve", "decline", "already stopped", "hang up", "stop", "lock", "new job", "new owner", "quiet"] {
                    spoken.removeAll()
                    a.demoLiveJob()
                    if route == "already stopped" { a.stopReading() }
                    let old = voice.replyID
                    _ = voice.result("queued", from: old, voice: "", .en, speed: 1, wakeCall: 7, listening: true)
                    async let choice = a.pretendAsk("Continue the practice task?")
                    await wait(1) { a.phase == .holding }
                    a.reply(true)
                    check("live approval closes playback and requires a click: \(route)",
                          a.phase == .holding && !a.open && !a.speaking && voice.replyID != old && voice.wakeReplies.isEmpty)
                    a.agePromptForTest(by: 1)
                    if route == "stop" { a.stop() }
                    else if route == "lock" { a.awayFromKeyboard() }
                    else { a.click(route != "decline", asked: a.questionID) }
                    if a.phase == .holding { a.reply(false) }
                    let yes = await choice
                    switch route {
                    case "hang up": a.hangUp()
                    case "new job": a.demoJob(Task {})
                    case "new owner": voice.configureSpeechServer(SpeechServerConfig(), key: "")
                    case "quiet": a.said("quiet mode")
                    default: break
                    }
                    a.demoLiveReceipt(yes ? "Approved" : "Declined")
                    let expected = route == "approve" ? ["Mac Approved"] : route == "decline" ? ["Mac Declined"] : []
                    check("only the active live task gets its local receipt: \(route)",
                          yes == !["decline", "stop", "lock"].contains(route) && spoken == expected && (route != "quiet" || a.quiet))
                }
            }
            await wait(1); check("the bar is on screen", bar.isVisible)
            if let count = FolderCount(files: 12, folders: 1, place: "desktop") {
                // No microphone, model or access to the runner's actual folders.
                let a = Assistant(store: Store(folder: dir.appendingPathComponent("count-practice-\(UUID().uuidString)")))
                a.prefs.ready = true; a.prefs.speaks = false
                let key = NSApp.keyWindow
                let draw = "Draw it on my screen"
                a.demoCount(count)
                a.hangUp(keep: true)
                a.said("Can you write that on the screen so I can see it?", spoken: true)
                check("a local count survives an automatic key release", a.overlay.readout?.count == count && a.canStopForTest)
                check("showing it preserves focus and history", NSApp.keyWindow === key && a.history.isEmpty && !a.busy)
                a.stop()
                check("Stop removes a count immediately", a.overlay.readout == nil)
                a.said(draw)
                check("a display request cannot replay an old answer", a.overlay.readout == nil && !a.busy)
                a.demoCount(count, age: 46); a.said(draw)
                check("an expired count is unavailable", a.overlay.readout == nil)
                a.demoCount(count); a.hangUp(); a.said(draw)
                check("explicit hang-up forgets the offer", a.overlay.readout == nil)
                a.demoCount(count); a.sendDraft(draw, fromLink: true) {}
                check("a link cannot retrieve a count", a.overlay.readout == nil)
                a.demoCount(count); a.clearHistory(); a.said(draw)
                check("clearing history also revokes the offer", a.overlay.readout == nil)
                a.demoCount(count); a.said(draw)
                check("a new count works after Stop", a.overlay.readout?.count == count && a.history.isEmpty)
                a.said(draw)
                check("only the immediate follow-up can display it", a.overlay.readout == nil && a.history.isEmpty)
                let phrase = "show it on screen"
                a.services.put(Routine(name: phrase, goals: ["set a timer for 15 minutes"]))
                a.demoCount(count)
                a.said(phrase)
                check("a live count wins for one turn", a.overlay.readout?.count == count && a.alarms.isEmpty)
                a.demoCount(count, age: 46)
                a.said(phrase)
                await wait(4) { a.alarms.count == 1 && !a.busy }
                check("an expired count leaves a saved routine available", a.overlay.readout == nil && a.alarms.count == 1)
                a.said(phrase)
                await wait(4) { a.alarms.count == 2 && !a.busy }
                check("the same routine also works without a count", a.alarms.count == 2 && a.overlay.readout == nil)
            } else { check("a built-in place can be counted", false) }
            for (say, right) in [("set a timer for 10 minutes", { t.alarms.count == 1 }), ("remember that Ada likes tea", { t.notes.count == 1 }),
                                 ("when I say quiet time, set a timer for 5 minutes and set a timer for 6 minutes", { t.routines.count == 1 })] as [(String, () -> Bool)] {
                let n = t.history.count, from = Date(); t.said(say); await wait(8) { t.history.count > n && !t.busy }
                check("\(say)  →  \(t.line)  (\(Int(Date().timeIntervalSince(from) * 1000)) ms)", right())
            }
            t.said("quiet time"); await wait(8) { t.alarms.count == 3 && !t.busy }; check("the routine ran both parts: \(t.alarms.count) timers", t.alarms.count == 3)
            t.said("Set"); await wait(4) { t.line == "Set what?" }; check("half a sentence  →  \(t.line)", t.line == "Set what?")
            await wait(0.3); t.said("a timer for 7 minutes"); await wait(8) { t.alarms.count == 4 && !t.busy }; check("and the rest of it: \(t.alarms.count) timers, “\(t.history.first?.goal ?? "")”", t.alarms.count == 4)
            // Feed two recognition results through the assistant without opening a microphone.
            // The first pause is longer than the old cutoff. No half request goes to the model.
            // A press declined before setup has the same cleanup as a
            // failed microphone start. Its release belongs to neither Home nor a new call.
            t.prefs.ready = false
            t.demoTalkDown(at: 1)
            check("declining Talk leaves no held key", !t.hasTalkPressForTest && !t.open)
            t.prefs.ready = true
            let firstEscape = Date(timeIntervalSinceReferenceDate: 100)
            await t.demoDictation(from: 8)
            t.escape(at: firstEscape)
            check("one Escape leaves an opening dictation alone", t.phase == .opening && !t.open)
            t.escape(at: firstEscape.addingTimeInterval(0.2))
            check("double Escape cancels dictation before the microphone opens", t.phase == .asleep && !t.canStopForTest)
            await t.demoDictation(from: 10, to: 10.1)
            check("a quick dictation tap explains the hold", !t.open && t.line.hasPrefix("Hold "))
            await t.demoDictation(from: 11, to: 12.2)
            check("queued key events retain their physical hold duration", t.open)
            await wait(3) { !t.open }
            check("a real hold without audio reports an empty capture", !t.open && t.line == "I heard nothing")
            await t.demoDictation(from: 13, to: 14, hearing: ["Stop", "Stop by the store"])
            await wait(3) { !t.open }
            check("a partial Stop followed by prose reaches the missing target check",
                  !t.open && t.line == t.ui("Click in a text box and try dictating again."))

            let undone = Locked(wrappedValue: false)
            t.demoRewritten { undone.wrappedValue = true }
            await t.demoDictation(from: 14.1, to: 14.9, hearing: ["Undo that"])
            await wait(4) { undone.wrappedValue && !t.busy }
            check("a recent rewrite can be undone away from the text field", undone.wrappedValue && !t.busy)
            await t.demoDictation(from: 14.95, to: 15.55, hearing: ["Undo that"])
            await wait(3) { !t.open }
            check("a second hold cannot undo an older job away from a field",
                  !t.open && t.line == t.ui("Click in a text box and try dictating again."))

            // Real writer queue, inert destinations. Hold the first just before
            // its final permission check and put another behind it.
            for route in ["double Escape", "spoken Stop"] {
                let (started, ready) = AsyncStream<Void>.makeStream()
                let (delay, release) = AsyncStream<Void>.makeStream()
                let stale = Locked(wrappedValue: false), queued = Locked(wrappedValue: false)
                let first = t.demoWriter { permit in
                    ready.finish()
                    for await _ in delay {}
                    stale.wrappedValue = permit.wrappedValue
                }
                for await _ in started {}
                let second = t.demoWriter { _ in queued.wrappedValue = true }
                check("writers still count after hang-up", !t.open && !t.dictating && t.canStopForTest)
                if route == "double Escape" {
                    let now = firstEscape.addingTimeInterval(2)
                    t.escape(at: now)
                    check("one Escape keeps pending dictation", t.canStopForTest)
                    t.escape(at: now.addingTimeInterval(0.2))
                } else {
                    await t.demoDictation(from: 15, to: 16, hearing: ["Stop!"])
                    check("a partial Stop waits for the release to settle", t.open)
                    await wait(3) { !t.open }
                }
                check("\(route) revokes the pending sheet", !t.open && !t.canStopForTest)
                let (hold, finish) = AsyncStream<Void>.makeStream()
                let written = Locked(wrappedValue: false)
                let fresh = t.demoWriter { permit in
                    for await _ in hold {}
                    written.wrappedValue = permit.wrappedValue
                }
                release.finish()
                await first.value; await second.value
                check("\(route) prevents both stale writes without clearing a new one",
                      !stale.wrappedValue && !queued.wrappedValue && t.canStopForTest)
                finish.finish(); await fresh.value
                check("a fresh write completes and clears pending work", written.wrappedValue && !t.canStopForTest)
            }
            await t.demoDictation(from: 17, to: 18)
            t.stop()
            t.pretend(.listening, open: true, "")
            t.demoTalkUp(at: 2)
            await wait(0.5)
            check("a stopped dictation cannot end a new call", t.open && !t.busy && t.line.isEmpty)
            check("an old release leaves the next call open", t.open && !t.hasTalkPressForTest)
            for (start, rest, whole) in [
                ("I want you", "set a timer for 8 minutes", "I want you to set a timer for 8 minutes"),
                ("Can you?", "set a timer for 9 minutes", "Can you set a timer for 9 minutes"),
                ("How about", "a timer for 11 minutes", "How about a timer for 11 minutes"),
                ("How about", "a timer for ten minutes for the pasta, please", "How about a timer for ten minutes for the pasta, please"),
            ] {
                let n = t.history.count, alarms = t.alarms.count
                t.said(start, spoken: true)
                await wait(0.95)
                check("waits after “\(start)”", !t.busy && t.line == start && t.sub == "Listening…" && t.history.count == n && t.alarms.count == alarms)
                t.said(rest, spoken: true)
                await wait(4) { t.history.count > n && !t.busy }
                check("one local request for “\(whole)”", t.history.count == n + 1 && t.alarms.count == alarms + 1
                      && t.history.first?.goal == whole && t.history.first?.usedModel == false)
            }
            t.pretend(.asleep, open: false, t.line)
            // A scheduled request and a watch have just fired. Keep them
            // queued before letting the real dispatcher write both receipts.
            let scheduled = "set a timer for 12 minutes", follow = "set a timer for 13 minutes"
            let watch = Watch(picture: "Finished", "Build", goal: follow)
            let beforeQueue = ContinuousClock.now, count = t.history.count
            t.enqueueDue(scheduled)
            t.enqueueDue(follow, after: watch)
            let queued = ContinuousClock.now
            check("both triggers start their clocks at enqueue", t.waiting.count == 2 &&
                  t.waiting.allSatisfy { $0.accepted.map { (beforeQueue...queued).contains($0) } == true } &&
                  t.waiting.first?.due == true && t.waiting.last?.after?.id == watch.id)
            await wait(0.2)
            t.demoNext()
            await wait(6) { t.history.count >= count + 2 && !t.busy }
            for goal in [scheduled, follow] {
                let record = t.history.prefix(2).first { $0.goal == goal }
                check("history includes the queue delay for \(goal)", record?.status == .done &&
                      (record?.timing?.elapsedMS ?? 0) >= (record?.ms ?? 0) + 150 && record?.timing?.modelCalls == 0)
            }
            if CommandLine.arguments.contains("--ask") {           // uses the model of this Mac
                let from = Date(); t.said("what is seven times eight?"); await wait(30) { !t.busy && t.line != "" && Date().timeIntervalSince(from) > 0.3 }
                check("a question to the Mac's own model  →  \(t.line)  (\(Int(Date().timeIntervalSince(from) * 1000)) ms)", t.line.contains("56") || t.line.lowercased().contains("fifty-six"))
            }
            await wait(0.5); shot("try-window", w); shot("try-bar", bar)
            // Two identical prompts. Finish a click on the first after the
            // second has been on screen long enough to allow a real yes.
            async let first = t.pretendAsk("Send: “Hi”")
            await wait(1) { t.phase == .holding }
            let prior = t.questionID
            t.click(true, asked: prior)
            check("a click already in flight cannot approve", t.phase == .holding)
            t.click(false, asked: prior)
            if t.phase == .holding { t.reply(true) }
            let declined = await first
            check("a fresh no works immediately", !declined)
            async let second = t.pretendAsk("Send: “Hi”")
            await wait(1) { t.phase == .holding }
            let current = t.questionID
            await wait(0.75)
            t.click(true, asked: prior)
            t.click(false, asked: prior)
            check("old clicks cannot answer a repeated question", current != prior && t.phase == .holding)
            t.click(true, asked: current)
            if t.phase == .holding { t.reply(false) }
            let confirmed = await second
            check("a fresh yes can answer the new question", confirmed)
            t.prefs.buttonApprovals = false
            t.prefs.brain = .server
            async let tool = t.pretendAsk("Use MCP tool fixture.read", mcp: true)
            await wait(1) { t.phase == .holding }
            t.disableSkills()
            check("turning off guides preserves an MCP question", t.phase == .holding)
            t.said("yes", spoken: true); t.reply(true)
            check("MCP ignores spoken and automatic yes even when other requests accept them", t.phase == .holding)
            t.awayFromKeyboard()
            let cancelled = t.phase != .holding
            if !cancelled { t.reply(false) }
            let authorized = await tool
            check("lock cancels the pending tool question", cancelled && !authorized)
            async let reviewed = t.pretendAsk("Use MCP tool fixture.read", mcp: true)
            await wait(1) { t.phase == .holding }
            t.agePromptForTest(by: 1)
            t.click(true, asked: t.questionID)
            if t.phase == .holding { t.reply(false) }
            let clicked = await reviewed
            check("a fresh click can approve this tool call", clicked)
            t.prefs.brain = .chatgpt
            let priorModel = t.prefs.chatgptModel
            for action in ["disable", "reload", "model", "lock", "click", "apple"] {
                let destination = t.prefs.skillDestination ?? ""
                check("the guide prompt has a supported destination before \(action)", !destination.isEmpty)
                async let shared = t.pretendAsk("Share guide with \(destination)", skill: true)
                await wait(1) { t.phase == .holding }
                t.agePromptForTest(by: 1)
                t.said("yes", spoken: true); t.reply(true)
                check("a guide needs its own click before \(action)", t.phase == .holding)
                let asked = t.questionID
                switch action {
                case "disable": t.disableSkills()
                case "reload": t.reloadSkills()       // the pending job prevents a new scan
                case "model": t.prefs.chatgptModel = "new-model"
                case "lock": t.awayFromKeyboard()
                case "apple": t.prefs.brain = .apple
                default: t.click(true, asked: asked)
                }
                let resolved = t.phase != .holding
                t.click(true, asked: asked)
                if t.phase == .holding { t.reply(false) }
                let allowed = await shared
                check("guide approval after \(action)", resolved && allowed == (action == "click") && t.guides == .off)
            }
            t.prefs.chatgptModel = priorModel
            t.prefs.brain = .server
            async let switching = t.pretendAsk("Use MCP tool fixture.read", mcp: true)
            await wait(1) { t.phase == .holding }
            let held = t.phase == .holding, revision = t.mcpSession.revision
            t.prefs.brain = .apple
            let retired = t.phase != .holding && t.mcpSession.revision != revision
            if t.phase == .holding { t.reply(false) }
            let allowed = await switching
            check("switching to Apple Intelligence revokes the session and pending tool approval", held && retired && !allowed)
            for (name, end, want) in [("yes", { t.reply(true) }, true), ("no", { t.reply(false) }, false), ("saying yes", { t.said("yes") }, true), ("saying no", { t.said("no") }, false), ("stop", { t.stop() }, false)] as [(String, () -> Void, Bool)] {
                async let a = t.pretendAsk("Send: “Hi”"); await wait(1) { t.phase == .holding }; await wait(0.2)
                if name == "yes" { shot("try-hold", bar) }
                end(); let got = await a; check("a question answered with \(name) gives \(got)", got == want)
            }
            t.stop(); await wait(0.3)
            for route in ["click", "voice", "button"] {
                async let old = t.pretendAsk("Send: “Hi”")
                await wait(1) { t.phase == .holding }
                t.agePromptForTest()
                switch route {
                case "click": t.click(true, asked: t.questionID)
                case "voice": t.said("yes", spoken: true)
                default: t.reply(true)
                }
                let answered = t.phase != .holding
                if !answered { t.reply(false) }
                let accepted = await old
                check("an expired \(route) cannot approve between timer ticks", answered && !accepted && t.line == "Leaving it")
            }
            // Feed a buffered answer through the real receipt and dispatch
            // paths. No microphone, model or action behind the prompt.
            t.pretend(.listening, open: true, "")
            let oldSettings = try? JSONDecoder().decode(Preferences.self, from: Data("{}".utf8))
            check("older settings keep spoken approvals", oldSettings?.buttonApprovals == false)
            for route in ["default", "switch", "no", "stop", "click"] {
                t.prefs.buttonApprovals = route != "default" && route != "switch"
                async let pending = t.pretendAsk("Send: “Hi”")
                await wait(1) { t.phase == .holding }
                let prompt = t.questionID
                t.demoHear("Can you stop")
                t.demoCommit(finishing: true)
                check("a partial stop cannot take over an approval at release", t.phase == .holding && t.questionID == prompt)
                t.demoHear("yes")
                if route == "switch" {
                    t.prefs.buttonApprovals = true
                    check("the click requirement persists", t.store.load("settings", Preferences()).buttonApprovals)
                    t.prefs.buttonApprovals = false
                }
                t.demoCommit()
                if route != "default" {
                    if t.phase == .holding { t.said("yes", spoken: true) }
                    if t.phase == .holding { t.reply(true) }
                    check("a yes without a click leaves the prompt open (\(route))", t.phase == .holding && t.sub == "Click Yes to approve")
                    if route == "click" {
                        await wait(0.75)
                        t.click(true, asked: prior)
                        check("a stale click still cannot approve", t.phase == .holding)
                        t.click(true, asked: prompt)
                    } else if t.phase == .holding {
                        t.said(route == "stop" ? "stop" : "no", spoken: true)
                        check("a spoken decline or Stop still closes the prompt (\(route))", t.phase != .holding)
                    }
                }
                if t.phase == .holding { t.reply(false) }
                let accepted = await pending
                check("approval result for \(route)", accepted == (route == "default" || route == "click"))
            }
            // Releasing a press must not turn a final prefix into a click.
            // No microphone or action. The answer goes to the real continuation.
            t.prefs.buttonApprovals = false
            for correction in ["Yes, cancel that", "Yeah, no.", ""] {
                t.pretend(.listening, open: true, "")
                async let pending = t.pretendAsk("Send: “Hi”")
                await wait(1) { t.phase == .holding }
                t.demoHear("Yes")
                t.demoCommit(finishing: true)
                let held = t.phase == .holding
                if held, !correction.isEmpty { t.demoHear(correction) }
                if held { t.demoPause() }
                let resolved = t.phase != .holding
                if !resolved { t.reply(false) }
                let accepted = await pending
                check("release waits for a settled answer (\(correction))",
                      held && resolved && accepted == correction.isEmpty && t.waiting.isEmpty)
            }
            // Exercise the approval timer itself. A refusal that starts a new
            // job with the same words is not a successful interruption.
            for route in ["voice", "buttons", "typed", "revised"] {
                t.prefs.buttonApprovals = route == "buttons"
                t.pretend(.listening, "")
                async let pending = t.pretendAsk("Send: “Hi”")
                await wait(1) { t.phase == .holding }
                let replacement = "No, open Calculator instead"
                if route == "typed" {
                    var cleared = false
                    t.sendDraft("Can you stop?", fromLink: true) { cleared = true }
                    check("a link cannot dismiss an approval", !cleared && t.phase == .holding)
                    t.sendDraft("Can you stop?") { cleared = true }
                    check("the owner's typed interruption was submitted", cleared)
                } else {
                    t.demoHear(route == "buttons" ? "Scrap that" : "Can you stop")
                    if route == "revised" { t.demoHear(replacement) }
                    t.demoPause()
                }
                let dismissed = t.phase != .holding
                if !dismissed { t.reply(false) }
                let accepted = await pending
                let expected = route == "revised" ? [replacement] : []
                check("the approval declines and only an explicit replacement queues (\(route))",
                      dismissed && !accepted && t.waiting.map(\.goal) == expected)
                t.stop()
            }
            t.prefs.buttonApprovals = false
            // Feed volatile revisions through the same receipt check as the
            // timer. Use an inert working state, no microphone, job or voice.
            t.pretend(.working, "Working")
            for (start, whole) in [("Can you stop", "Can you stop the timer?"), ("Scrap that", "Scrap that idea"),
                                   ("That’ll do", "That’ll do nicely"), ("I said stop", "I said “stop”")] {
                t.demoHear(start)
                t.demoSettleStop(after: 0.2)
                t.demoSettleStop(after: 1, quiet: 0.1)
                t.demoHear(whole)
                t.demoSettleStop(after: 2)
                check("a revised interruption keeps working: \(whole)", t.line == "Working")
            }
            t.demoHear("Can you stop")
            t.demoBuffer("Can you stop the music?")
            t.demoSettleStop(after: 1)
            check("a newer receipt wins before its callback arrives", t.line == "Working")
            t.demoHear("Scrap that")
            t.demoBuffer("Scrap that")
            t.demoSettleStop(after: 1)
            check("even identical words need the current receipt", t.line == "Working")
            t.demoHear("Scrap that")
            t.demoHear("")
            t.demoSettleStop(after: 1)
            check("a withdrawn interruption cannot halt a job", t.line == "Working")
            t.demoHear("That’ll do")
            t.demoCommit(finishing: true)
            check("key release cannot rush a spoken interruption", t.line == "Working" && t.demoBuffered == "That’ll do")
            t.demoSettleStop(after: 1)
            check("a settled request stops the running job", t.line == "Stopped")
            t.pretend(.working, "Working")
            t.demoPlayback("I heard you say, can you stop, before.")
            t.demoHear("Can you stop")
            t.demoSettleStop(after: 1)
            check("playback does not stop itself", t.line == "Working")
            t.said("Can you stop")
            check("a typed request during that playback still stops", t.line == "Stopped" && t.waiting.isEmpty)
            t.demoPlayback("Working on the file.")
            t.pretend(.working, "Working")
            t.demoHear("I said stop")
            t.demoSettleStop(after: 1)
            check("a distinct settled request can interrupt playback", t.line == "Stopped")
            t.said("dictation")
            t.demoHear("Scrap that")
            t.demoSettleStop(after: 1)
            check("an extended interruption during playback does not end dictation", t.dictating)
            t.stop()
            t.demoPlayback("")
            t.pretend(.working, "Working")
            t.demoHear("Stop!")
            check("legacy Stop still works immediately", t.line == "Stopped")
            t.stop()
            // Give the dispatcher two distinct, inert task identities. The
            // owner of a request can't change while its callback is delayed.
            for replacement in ["Scrap that", "Stop!", "Open Calculator"] {
                t.pretend(.working, "First")
                t.demoJob(Task {})
                t.demoHear("Can you stop", from: 0, to: 600)
                t.demoBuffer(replacement)
                t.demoSettleStop(after: 1)
                t.demoJob(Task {})
                t.pretend(.working, "Second")
                t.demoHear(replacement, from: 0, to: 600)
                t.demoCommit(finishing: true)
                t.demoSettleStop(after: 1)
                check("a delayed revision “\(replacement)” cannot affect another job",
                      t.line == "Second" && t.waiting.isEmpty && t.demoBuffered == nil)
                t.demoJob(nil); t.stop()
            }
            for fresh in [false, true] {
                t.pretend(.working, "First")
                t.demoJob(Task {})
                t.demoHear("Scrap that", from: 0, to: 600)
                t.demoHear("", from: 0, to: 600)
                t.demoJob(Task {})
                t.pretend(.working, "Second")
                t.demoSettleStop(after: 2)
                t.demoHear("Can you stop", from: fresh ? 800 : 0, to: fresh ? 1400 : 600)
                t.demoSettleStop(after: 1)
                check("only new audio after a withdrawal can stop the next job (fresh: \(fresh))",
                      t.line == (fresh ? "Stopping" : "Second") && t.waiting.isEmpty)
                t.demoJob(nil); t.stop()
            }
            t.pretend(.working, "Working")
            t.said("Can you stop", spoken: true)
            t.demoHear("Can you")
            t.demoBuffer("Can you stop")
            t.demoCommit(finishing: true)
            check("neither bare speech nor a substituted final receipt bypasses the pause",
                  t.line == "Working" && t.waiting.isEmpty && t.demoBuffered == nil)
            t.demoHear("Can you stop")
            t.demoHear("Can you stop the timer?")
            t.demoCommit()
            check("a correction for the same job still queues once", t.waiting.map(\.goal) == ["Can you stop the timer?"])
            t.stop()
            // Hold the dispatcher in its working state so the actual settled
            // request is visible in the queue without running it.
            for (first, whole, scrolling) in [
                ("Cancel", "Cancel the timer in the kitchen", false),
                ("Stop!", "Stop the print job", false), ("Stop", "Stop listening", false),
                ("Stop", "Stop the print job", true), ("Stop", "Stop listening", true)
            ] {
                let pending = Watch(picture: "Uploaded", "Files", goal: "open Calculator")
                t.pretend(.working, open: true, "Working", watches: [pending])
                let age = t.demoSpeechAge
                t.demoHear(first, scrolling: scrolling)
                check("“\(first)” halts work before the pause without splitting the utterance", pending.cancelled && t.demoSpeechAge == age && t.waiting.isEmpty)
                t.demoHear(whole)
                check("no preview while “\(whole)” is still changing", t.waiting.isEmpty && t.open)
                t.demoPause()
                if whole == "Stop listening" {
                    check("the whole request closes the microphone", !t.open && t.waiting.isEmpty)
                    await t.demoAfterClose()
                } else {
                    check("the complete request reaches the queue once", t.waiting.map(\.goal) == [whole])
                }
                t.stop()
            }
            // Only the initial Stop sees a moving page. The revision arrives
            // after it has stopped and another task is already waiting.
            for whole in ["Stop scrolling", "Stop the scroll please"] {
                let pending = Watch(picture: "Uploaded", "Files", goal: "open Calculator")
                t.pretend(.listening, open: true, "Scrolling", watches: [pending])
                let age = t.demoSpeechAge
                t.demoHear("Stop", scrolling: true)
                check("Stop acts immediately during auto-scroll", pending.cancelled && t.demoSpeechAge == age)
                let later = Watch(picture: "Finished", "Build", goal: "open Calculator")
                t.pretend(.working, open: true, "Stopped", watches: [later])
                t.demoHear(whole); t.demoPause()
                check("“\(whole)” ends only the original scroll", !later.cancelled && t.demoSpeechAge != age && t.waiting.isEmpty)
                t.demoHear("Stop"); t.demoHear(whole); t.demoPause()
                check("a fresh “\(whole)” without scrolling remains a request", later.cancelled && t.waiting.map(\.goal) == [whole])
                t.stop()
            }
            for tail in ["Stop!", "Stop stop", "Stop, can you stop", "Cancel, scrap that", "Yes", "Cancel, yes", "the print job", ""] {
                t.pretend(.working, open: true, "Working")
                t.demoHear(tail.hasPrefix("Cancel") ? "Cancel" : "Stop")
                let later = Watch(picture: "Finished", "Build", goal: "open Calculator")
                t.pretend(.working, open: true, "Stopped", watches: [later])
                t.demoHear(tail); t.demoCommit()
                check("a revision “\(tail)” neither stops twice nor issues a new request", !later.cancelled && t.waiting.isEmpty)
                t.stop()
            }
            // A withdrawal can outlast the pause without ending the original
            // audio range. A revision must not interrupt newer work.
            for replacement in ["Stop", "Can you stop", "Open Calculator", "Yes", "Stop the print job"] {
                t.pretend(.working, open: true, "Working")
                t.demoHear("Stop", from: 0, to: 600)
                let later = Watch(picture: "Finished", "Build", goal: "open Calculator")
                t.pretend(.working, open: true, "Stopped", watches: [later])
                t.demoHear("", from: 0, to: 600)
                t.demoPause()
                t.demoHear(replacement, from: 0, to: 600)
                t.demoPause()
                let expected = replacement == "Stop the print job" ? [replacement] : []
                check("withdrawn Stop revised to “\(replacement)” keeps its original owner",
                      !later.cancelled && t.waiting.map(\.goal) == expected)
                t.stop()
            }
            t.pretend(.working, open: true, "Working")
            t.demoHear("Stop", from: 0, to: 600)
            t.demoHear("", from: 0, to: 600)
            t.demoPause()
            t.demoHear("Open Calculator", from: 800, to: 1600)
            t.demoPause()
            check("new speech after a withdrawal can still be queued", t.waiting.map(\.goal) == ["Open Calculator"])
            t.stop()
            // No withdrawal or cut between jobs. A's provisional phrase is
            // still pending when the next job hears a standalone “No, stop!”.
            let stops: [(base: Int64, onset: Int64?, fresh: Bool)] = [
                (2000, nil, false), (4000, 480, false), (6000, 832, true)
            ]
            for sample in stops {
                t.pretend(.working, "First")
                t.demoJob(Task {})
                let age = t.demoSpeechAge
                t.demoHear("Can you stop", from: sample.base, to: sample.base + 600)
                t.demoSettleStop(after: 0.2)
                t.demoJob(Task {})
                let second = Watch(picture: "Finished", "Build", goal: "open Calculator")
                t.pretend(.working, "Second", watches: [second])
                check("the two jobs share the pending phrase (\(sample.base))",
                      t.demoSpeechAge == age && t.demoBuffered == "Can you stop")
                if let onset = sample.onset {
                    t.demoHear("No, stop!", from: sample.base + onset, to: sample.base + 1216)
                } else {
                    t.demoHear("No, stop!")
                }
                check("only independent audio stops the second job immediately (\(sample.base))",
                      second.cancelled == sample.fresh && t.line == (sample.fresh ? "Stopping" : "Second") && t.waiting.isEmpty)
                if sample.fresh, let onset = sample.onset {
                    t.demoJob(Task {})
                    let third = Watch(picture: "Uploaded", "Files", goal: "open Calculator")
                    t.pretend(.working, "Third", watches: [third])
                    t.demoHear("No, stop!", from: sample.base + onset, to: sample.base + 1280)
                    t.demoCommit(finishing: true)
                    check("a repeated final Stop cannot interrupt a third job", !third.cancelled && t.line == "Third" && t.waiting.isEmpty)
                } else {
                    t.demoSettleStop(after: 1)
                    check("a stale Stop cannot fire later (\(sample.base))", !second.cancelled && t.line == "Second" && t.waiting.isEmpty)
                }
                t.demoJob(nil); t.stop()
            }
            // No callback reached the assistant before the routine advanced.
            // A revised hypothesis has the same owner as the delayed original.
            for (i, revision) in ["", "I said stop", "Stop", "Open Calculator"].enumerated() {
                let start = Int64(8000 + i * 2000)
                t.pretend(.working, "First")
                t.demoJob(Task {})
                t.demoHear("Wrong window, stop", from: start, to: start + 600, deliver: false)
                t.demoJob(Task {})
                t.pretend(.working, "Second")
                t.demoDeliver()
                if !revision.isEmpty { t.demoHear(revision, from: start, to: start + 600) }
                t.demoSettleStop(after: 1)
                check("late first transcript and revision “\(revision)” cannot reach the next job",
                      t.line == "Second" && t.demoBuffered == nil && t.waiting.isEmpty)
                t.demoHear("Wrong window, stop", from: start + 800, to: start + 1500)
                t.demoSettleStop(after: 1)
                check("a new interruption still reaches the second job (\(i))", t.line == "Stopping")
                t.demoJob(nil); t.stop()
            }
            for mode in ["distinct", "echo", "revised", "late echo", "late command", "new job"] {
                t.pretend(.working, "Working")
                t.demoJob(Task {})
                t.demoPlayback(mode == "echo" ? "I said stop before." : "Can you stop the timer?")
                t.demoHear("I said stop")
                t.demoSettleStop(after: 0.3)
                t.demoSpeechEnded()
                if mode == "revised" { t.demoHear("I said stop the timer") }
                if mode == "new job" { t.demoJob(Task {}) }
                t.demoPlaybackTail()
                if mode == "late echo" { t.demoHear("Can you stop") }
                if mode == "late command" { t.demoHear("Can you stop the timer?"); t.demoCommit() }
                t.demoSettleStop(after: 0.66)
                check("neither playback cut rushes an interruption (\(mode))", t.line == "Working")
                t.demoSettleStop(after: 0.8)
                check("only the distinct interruption survives playback (\(mode))",
                      t.line == (mode == "distinct" ? "Stopping" : "Working") && t.demoBuffered == nil && t.waiting.isEmpty)
                t.demoJob(nil); t.stop()
            }
            t.pretend(.working, open: true, "Working")
            t.demoHear("Stop"); t.demoHear("yes")
            async let shadow = t.pretendAsk("Send: “Hi”")
            await wait(1) { t.phase == .holding }
            t.demoCommit()
            check("an interrupted phrase cannot answer the next question", t.phase == .holding)
            t.demoHear("Cancel")
            check("Cancel still declines a live approval immediately", t.phase != .holding)
            if t.phase == .holding { t.reply(false) }
            check("the shadow yes never counted", await shadow == false)
            t.demoHear("Cancel"); t.mute(); t.demoHear("Cancel the print job"); t.demoCommit(); t.mute()
            check("muting drops an interrupted sentence", t.waiting.isEmpty)
            t.demoHear("Stop"); t.hangUp(); t.demoHear("Stop the print job"); t.demoCommit()
            check("no tail after hang-up", !t.open && t.waiting.isEmpty)
            t.pretend(.asleep, open: false, "")
            // Use the real Stop paths with inert watches and an isolated store.
            for route in ["voice", "escape", "approval"] {
                let pending = Watch(picture: "Uploaded", "Files", goal: "open Calculator")
                let reminder = Watch(picture: "Finished", "Build")
                t.pretend(.asleep, open: false, "", watches: [pending, reminder])
                t.stopReading()
                t.awayFromKeyboard()
                check("narration and idle screen lock leave the requested follow-up in place",
                      !pending.cancelled && t.watches.contains { $0.id == pending.id })
                switch route {
                case "voice": t.said("stop", spoken: true)
                case "escape":
                    let now = Date()
                    t.escape(at: now)
                    check("one Escape leaves the watch alone", !pending.cancelled)
                    t.escape(at: now.addingTimeInterval(0.2))
                default:
                    async let asked = t.pretendAsk("Send: “Hi”")
                    await wait(1) { t.phase == .holding }
                    t.said("stop", spoken: true)
                    if t.phase == .holding { t.reply(false) }
                    let accepted = await asked
                    check("Stop declines the pending approval", !accepted)
                }
                let late = Watch(picture: "Uploaded", "Files", goal: "open Calculator")
                t.register(late)
                check("\(route) cancels deferred actions and keeps reminders", pending.cancelled && late.cancelled &&
                      !reminder.cancelled && t.watches.map(\.id) == [reminder.id])
                t.remove(reminder)
            }
            // The card and its controls use German. Approval still belongs to
            // the original action, including after a wrong spoken answer.
            t.prefs.language = .de
            let message = "Zeile 1\n$1 “Ada”"
            let translated = "Senden in Mail: “\(message)”"
            async let german = t.pretendAsk("Send “\(message)” in Mail", caption: translated)
            await wait(1) { t.phase == .holding }
            check("German approval keeps the complete message", t.question == translated && t.line == "Soll ich das tun?")
            t.said("Ja, lösch es")
            check("a spoken delete cannot approve a send", t.phase == .holding)
            if t.phase == .holding { t.said("Nein") }
            if t.phase == .holding { t.reply(true) }
            let sent = await german
            check("German no declines the original send", !sent)
            t.prefs.language = .en
            t.typing = true; await wait(0.4); check("typing makes the bar take the keyboard", bar.isKeyWindow); shot("try-typing", bar); t.typing = false; await wait(0.3); check("and gives it back", !bar.isKeyWindow)
            t.start(); check("the shortcut is ours", !t.shortcutTaken)
            check("the dictation shortcut is ours", !t.penTaken && t.penName == "⌃⌥D")
            let malformed = try? JSONDecoder().decode(Preferences.self, from: Data(#"{"penShortcut":"invalid","buttonApprovals":true}"#.utf8))
            check("a malformed shortcut never silently claims a key or resets manual approval", malformed?.penShortcut == -1 && malformed?.buttonApprovals == true)
            for value in ["null", #""invalid""#, "false", "1.25"] {
                let saved = #"{"shortcut":\#(value),"buttonApprovals":true}"#
                let prefs = try? JSONDecoder().decode(Preferences.self, from: Data(saved.utf8))
                check("a damaged talk shortcut stays unavailable (\(value))", prefs?.shortcut == -1 && prefs?.buttonApprovals == true)
            }
            let legacy = try? JSONDecoder().decode(Preferences.self, from: Data("{}".utf8))
            check("no shortcut preference keeps the default", legacy?.shortcut == 0)
            t.prefs.penShortcut = 1
            check("switching the dictation shortcut rebinds it", !t.penTaken && t.penName == "⌃⌥E")
            t.prefs.penShortcut = 0
            check("switching the dictation shortcut back works", !t.penTaken && t.penName == "⌃⌥D")
            // No receipt at End. The reader can publish its first result and
            // correction before the main actor receives either callback.
            var finalWords: [String] = []
            await t.demoListening()
            var clearedDrafts = 0
            t.request("dictation")
            t.sendDraft("Meeting notes") { clearedDrafts += 1 }
            t.sendDraft("Stop", fromLink: true) { clearedDrafts += 1 }
            check("typed and linked drafts stay put during call dictation",
                  t.dictating && t.open && t.draftHint != nil && clearedDrafts == 0)
            t.demoEndCall { finalWords.append($0) }
            t.sendDraft("Meeting notes") { clearedDrafts += 1 }
            t.demoBuffer("Open male")
            t.demoBuffer("Open Mail")
            t.end()
            await wait(2) { !t.open }
            check("ending call dictation takes the delayed final words exactly once",
                  !t.open && !t.dictating && finalWords == ["Open Mail"])
            for cancel in ["stop", "mute", "lock"] {
                await t.demoListening()
                t.request("dictation")
                t.demoEndCall { finalWords.append($0) }
                switch cancel {
                case "stop": t.stop()
                case "mute": t.mute(); t.mute()
                default: t.awayFromKeyboard()
                }
                t.demoBuffer("Discard this")
                await wait(2) { !t.open }
                check("\(cancel) revokes a draining call dictation", !t.open && finalWords == ["Open Mail"])
            }
            await t.demoListening()
            t.demoBuffer("Open Calculator")
            t.demoEndCall { finalWords.append($0) }
            check("an ordinary call closes without submitting a command", !t.open && finalWords == ["Open Mail"])
            // Model audio that was admitted before release, with no words yet.
            // An empty call with no reader has nothing left to drain.
            let (pendingRead, deliverRead) = AsyncStream<Void>.makeStream()
            let heldReader = Task { for await _ in pendingRead {} }
            await t.demoListening(reading: heldReader)
            t.demoPenDown(at: 6)
            check("no editable target leaves the call open without entering dictation",
                  t.open && !t.dictating && t.line == t.ui("Click in a text box and try dictating again."))
            t.demoRewritten {}
            let stalePen = t.demoPenDown(at: 7, pending: true)
            t.demoPenUp(at: 7.6)
            check("release during the target check cancels only this press", t.open && !t.dictating && !t.canStopForTest)
            let currentPen = t.demoPenDown(at: 8, pending: true)
            t.sendDraft("Meeting notes") { clearedDrafts += 1 }
            check("checking a dictation target keeps the draft", clearedDrafts == 0 && t.draftHint != nil)
            t.demoResolvePen(stalePen)
            check("an old target check cannot open the microphone for a new press",
                  stalePen != nil && currentPen != nil && !t.dictating)
            t.demoResolvePen(currentPen)
            t.sendDraft("Meeting notes") { clearedDrafts += 1 }
            t.demoPenUp(at: 8.8)
            t.sendDraft("Meeting notes") { clearedDrafts += 1 }
            check("neither holding nor releasing a key spends a draft", t.dictating && clearedDrafts == 0)
            await wait(0.12)
            check("an empty first poll is not the last transcript", t.open && t.dictating)
            t.demoHear("Stop by the store")
            deliverRead.finish()
            await wait(3) { !t.dictating }
            check("a transcript posted after release belongs to the held press",
                  t.open && !t.dictating && t.line == t.ui("Click in a text box and try dictating again."))
            t.demoPenDown(at: 10)
            check("dictation key works while already listening", t.dictating && t.open)
            t.demoTalkDown(at: 10.02); t.demoTalkUp(at: 10.05)
            check("Talk cannot force dictation to finish early", t.open && t.dictating)
            t.demoPenUp(at: 10.1)
            check("short dictation tap keeps an open call alive", t.open && !t.dictating && t.line.contains("⌃⌥D"))
            t.demoSpeechEnded()
            t.demoPenDown(at: 11); t.demoPenUp(at: 10.1)
            t.demoBuffer("First words")
            await wait(0.45)
            check("a delayed cut after narration keeps the first words of a newer hold", t.demoBuffered == "First words")
            check("a stale key-up cannot end the next press", t.dictating && t.open)
            t.sendDraft("Stop") { clearedDrafts += 1 }
            t.demoPenUp(at: 12)
            check("a cancelled live press cannot write on release", !t.open && !t.dictating && !t.canStopForTest)
            check("manual Stop is still available in a draft", clearedDrafts == 1 && t.draftHint == nil)
            t.sendDraft("Stop", fromLink: true) { clearedDrafts += 1 }
            check("a manual retry clears a link once after dictation", clearedDrafts == 2)
            t.hangUp()
            let old = Set(NSApp.windows.map(\.windowNumber))
            t.overlay.touch(CGRect(x: 300, y: 300, width: 120, height: 34), amber: false); t.overlay.mark(CGRect(x: 520, y: 290, width: 180, height: 50), "Search"); await wait(0.9)
            let glass = NSApp.windows.filter { !old.contains($0.windowNumber) && $0.isVisible }
            check("the overlay lets clicks through", !glass.isEmpty && glass.allSatisfy(\.ignoresMouseEvents))
            if let i = grab?(CGRect(x: 240, y: 230, width: 540, height: 190), 1 << 3, UInt32(glass.first?.windowNumber ?? 0), 0)?.takeRetainedValue() { try? NSBitmapImageRep(cgImage: i).representation(using: .png, properties: [:])?.write(to: dir.appendingPathComponent("try-overlay.png")) }
            t.overlay.clear(); await wait(1.4); check("and goes away", !NSApp.windows.contains { !old.contains($0.windowNumber) && $0.isVisible })
            print(bad == 0 ? "all right" : "\(bad) wrong"); exit(bad == 0 ? 0 : 1)
        }
    }

    static func run(to folder: String) {
        let locked = (CGSessionCopyCurrentDictionary() as? [String: Any])?["CGSSessionScreenIsLocked"] as? Bool == true
        Field.Painter.always = true; Field.Painter.plain = locked
        let dir = URL(fileURLWithPath: folder); try? FileManager.default.createDirectory(at: dir, withIntermediateDirectories: true)
        func store() -> Store { Store(folder: FileManager.default.temporaryDirectory.appendingPathComponent("terp-shots-\(UUID().uuidString)")) }
        var ends: [NSWindow] = []           // shown from their end
        let day = Date()
        let past = [Record(at: day, goal: "Turn the volume to 30", say: "Volume 30", status: .done, steps: ["Volume 30"], ms: 40, usedModel: false, app: "Music"),
                    Record(at: day - 600, goal: "Add an order for Dana, two wall clocks, high priority", say: "I added a high-priority order for Dana for two wall clocks.", status: .done, steps: ["Wrote “Dana” in Customer", "Wrote “Wall clock” in Item", "Wrote “2” in Quantity", "Pressed High priority", "Pressed Add order"], ms: 4900, usedModel: true, app: "Order Desk"),
                    Record(at: day - 1500, goal: "Send the note to the warehouse", say: "Okay, I left it. Nothing was sent.", status: .declined, steps: [], ms: 2300, usedModel: true, app: "Order Desk"),
                    Record(at: day - 90000, goal: "What is this page about?", say: "It compares three espresso machines under 500 dollars and prefers the second.", status: .answer, steps: [], ms: 3100, usedModel: true, app: "Safari"),
                    Record(at: day - 93000, goal: "Click subscribe", say: "I could not confirm that it worked. Please check the window.", status: .unproven, steps: ["Pressed Subscribe"], ms: 6100, usedModel: true, app: "Safari")]
        let rs = [Routine(name: "stream mode", goals: ["open OBS", "mute the sound", "turn on dark mode"]), Routine(name: "good morning", goals: ["open Mail", "go to news.ycombinator.com", "tell me the top story"])]
        func window(_ ready: Bool, _ page: Nav.Place, _ f: (Assistant) -> Void = { _ in }) -> NSWindow {
            let t = Assistant(store: store()), n = Nav(); t.prefs.ready = ready; n.at = page; f(t); if t.phase != .asleep { t.permits.hands = true; t.permits.reach = .all; t.permits.mic = true }
            let w = Delegate.window(MainView(terp: t, nav: n)); w.orderFront(nil); return w
        }
        func welcome(_ s: Int, _ f: (Assistant) -> Void = { _ in }) -> NSWindow { let t = Assistant(store: store()); f(t); let w = Delegate.window(Welcome(terp: t, step: s).background(Look.deep).ignoresSafeArea().foregroundStyle(Look.ink).tint(Look.lime).preferredColorScheme(.dark)); w.orderFront(nil); return w }
        func capsule(_ hover: Bool = false, _ f: (Assistant) -> Void) -> NSWindow {
            let t = Assistant(store: store()); t.prefs.ready = true; f(t)
            let w = NSWindow(contentRect: NSRect(x: 100, y: 100, width: 520, height: 330), styleMask: [.borderless], backing: .buffered, defer: false)
            w.isReleasedWhenClosed = false; w.contentView = NSHostingView(rootView: ZStack { LinearGradient(colors: [.init(white: 0.86), .init(red: 0.45, green: 0.58, blue: 0.72)], startPoint: .top, endPoint: .bottom); CapsuleBar(terp: t, hovered: hover) }); w.orderFront(nil); return w
        }
        /// The numbers as they lie over another window.
        func numbered() -> NSWindow {
            let names = ["Reply", "Reply all", "Forward", "Archive", "Delete", "Edit", "Edit"], o = Overlay()
            let w = NSWindow(contentRect: NSRect(x: 100, y: 100, width: 640, height: 150), styleMask: [.borderless], backing: .buffered, defer: false)
            let at = names.indices.map { CGRect(x: 30 + CGFloat($0 % 4) * 150, y: 26 + CGFloat($0 / 4) * 60, width: 120, height: 32) }
            w.isReleasedWhenClosed = false
            w.contentView = NSHostingView(rootView: ZStack(alignment: .topLeading) {
                Color(white: 0.93)
                ForEach(names.indices, id: \.self) { i in Text(names[i]).font(.system(size: 13)).foregroundStyle(.black).frame(width: 120, height: 32).background(.white, in: .rect(cornerRadius: 7)).position(x: at[i].midX, y: at[i].midY) }
                Glass(overlay: o, origin: .zero, size: CGSize(width: 640, height: 150))
            }.frame(width: 640, height: 150))
            w.orderFront(nil); o.numbers(at); return w
        }
        let all: [(String, NSWindow)] = [
            ("home", window(true, .home)), ("home-heard", window(true, .home) { $0.pretend(.listening, "Add an order for Dana, two wall clocks", yours: true) }),
            ("home-working", window(true, .home) { $0.pretend(.working, "Wrote “Dana” in Customer") }), ("home-hold", window(true, .home) { $0.pretend(.holding, "Should I do this?", question: "Send: “Hi, we’ll be closed on Monday, December 28.”") }),
            ("home-timer", window(true, .home) { $0.pretend(.asleep, open: false, "", alarms: [Alarm(at: Date() + 540, what: "pasta"), Alarm(at: Date() + 3000, what: "call Ada back")]) }),
            ("home-plans", window(true, .home) { $0.pretend(.asleep, open: false, "", alarms: [Alarm(at: Date() + 540, what: "pasta")], plans: [Planned(title: "Alarm", when: "Tomorrow at 6:30 AM", icon: "alarm"), Planned(title: "Open my calendar", when: "Every weekday at 9:00 AM", icon: "repeat")]) }), ("examples", window(true, .say)),
            ("home-watch", window(true, .home) { $0.pretend(.asleep, open: false, "", alarms: [Alarm(at: Date() + 540, what: "pasta")], watches: [Watch(picture: "“Build Succeeded” in Xcode", "Xcode")]) }), ("home-undo", window(true, .home) { $0.pretend(.listening, "Safari left half, Notes right half", took: "0.2 s", undo: true) }),
            ("numbers", numbered()), ("history", window(true, .history) { $0.pretend(.asleep, open: false, "", history: past) }), ("history-empty", window(true, .history)), ("routines", window(true, .routines) { $0.pretend(.asleep, open: false, "", routines: rs) }), ("routines-empty", window(true, .routines)),
            ("memory", window(true, .memory) { $0.pretend(.asleep, open: false, "", notes: ["Prefers metric units", "Mom's birthday is on the 4th of May"]) }), ("settings", window(true, .settings)), ("settings-all", { let w = window(true, .settings) { $0.prefs.brain = .server }; w.setContentSize(NSSize(width: 960, height: 1720)); return w }()),
            ("settings-claude", { let w = window(true, .settings) { $0.prefs.brain = .claude }; w.setContentSize(NSSize(width: 960, height: 1720)); return w }()), ("settings-gemini", { let w = window(true, .settings) { $0.prefs.brain = .antigravity }; w.setContentSize(NSSize(width: 960, height: 1720)); return w }()),
            ("settings-end", { let w = window(true, .settings) { $0.pretend(.asleep, open: false, "", privates: [Shut(name: "Slack", bundle: "com.example.slack"), Shut(name: "chase.com"), Shut(name: "Payroll")]) }; w.setContentSize(NSSize(width: 960, height: 1100)); ends.append(w); return w }()),
            ("welcome-claude", welcome(1) { $0.prefs.brain = .claude }),
            ("welcome-0", welcome(0)), ("welcome-1", welcome(1)), ("welcome-2", welcome(2)), ("welcome-3", welcome(3)), ("welcome-own", welcome(1) { $0.prefs.brain = .server; $0.prefs.serverModel = "qwen3-32b" }),
            ("cap-tiny", capsule { $0.pretend(.listening, "") }), ("cap-heard", capsule { $0.pretend(.listening, "Add an order for Dana, two wall clocks, high priority, and then tell me how many there are", yours: true) }),
            ("cap-working", capsule { $0.pretend(.working, "Wrote “Dana” in Customer") }), ("cap-hold", capsule { $0.pretend(.holding, "Should I do this?", sub: "Say yes or no", question: "Send: “Hi, we’ll be closed on Monday, December 28.”") }),
            ("cap-done", capsule { $0.pretend(.listening, "I added a high-priority order for Dana for two wall clocks.", took: "4.9 s") }), ("cap-undo", capsule { $0.pretend(.listening, "Safari left half, Notes right half", took: "0.2 s", undo: true) }), ("cap-which", capsule { $0.pretend(.listening, "Which one? Say its number", took: "0.0 s") }), ("cap-hover", capsule(true) { $0.pretend(.listening, "") }), ("cap-silent", capsule(true) { $0.prefs.speaks = false; $0.pretend(.listening, "") }), ("cap-off", capsule { $0.pretend(.asleep, open: false, "") }),
            ("diagram", DiagramWindow.sample(dark: true)), ("diagram-light", DiagramWindow.sample(dark: false)),
            ("cap-type", capsule { $0.pretend(.asleep, open: false, ""); $0.typing = true }),
        ]
        DispatchQueue.main.asyncAfter(deadline: .now() + 2) {
            func scroller(_ v: NSView?) -> NSScrollView? { guard let v else { return nil }; if let s = v as? NSScrollView { return s }; for c in v.subviews { if let s = scroller(c) { return s } }; return nil }
            for w in ends { if let s = scroller(w.contentView), let d = s.documentView { s.contentView.scroll(to: NSPoint(x: 0, y: d.isFlipped ? d.frame.height - s.contentView.bounds.height : 0)); s.reflectScrolledClipView(s.contentView) } }
        }
        DispatchQueue.main.asyncAfter(deadline: .now() + 3) {
            if locked { print("The screen is locked, so the views draw themselves: no glass, no shadows") }
            for (name, w) in all {
                if locked {
                    guard let v = w.contentView, let r = v.bitmapImageRepForCachingDisplay(in: v.bounds) else { continue }
                    v.layoutSubtreeIfNeeded(); v.cacheDisplay(in: v.bounds, to: r)
                    try? r.representation(using: .png, properties: [:])?.write(to: dir.appendingPathComponent(name + ".png")); continue
                }
                guard let i = grab?(.null, 1 << 3, UInt32(w.windowNumber), 1)?.takeRetainedValue() else { print("no picture of \(name)"); continue }
                try? NSBitmapImageRep(cgImage: i).representation(using: .png, properties: [:])?.write(to: dir.appendingPathComponent(name + ".png"))
            }
            print("\(all.count) pictures"); exit(0)
        }
    }
}
#endif
