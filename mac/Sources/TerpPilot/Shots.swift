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
        func shot(_ n: String, _ w: NSWindow) { if let i = grab?(.null, 1 << 3, UInt32(w.windowNumber), 1)?.takeRetainedValue() { try? NSBitmapImageRep(cgImage: i).representation(using: .png, properties: [:])?.write(to: dir.appendingPathComponent(n + ".png")) } }
        func wait(_ s: Double, _ until: () -> Bool = { false }) async { let end = Date() + s; while Date() < end && !until() { try? await Task.sleep(for: .milliseconds(20)) } }
        Task { @MainActor in
            await wait(1); check("the bar is on screen", bar.isVisible)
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
            t.pretend(.listening, open: true, "")
            t.demoTalkUp(at: 2)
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
            ("welcome-claude", welcome(2) { $0.prefs.brain = .claude }),
            ("welcome-0", welcome(0)), ("welcome-1", welcome(1)), ("welcome-2", welcome(2)), ("welcome-3", welcome(3)), ("welcome-own", welcome(2) { $0.prefs.brain = .server; $0.prefs.serverModel = "qwen3-32b" }),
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
