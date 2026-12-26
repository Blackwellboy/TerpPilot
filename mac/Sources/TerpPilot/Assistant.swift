import AppKit
import CoreMedia
import SwiftUI
import TerpCore

/// Terp, from the moment you press the key until the job is done. The windows only show what is in here.
@MainActor @Observable final class Assistant {
    enum Phase { case asleep, opening, listening, working, holding }

    // MARK: what is shown

    private(set) var phase = Phase.asleep
    private(set) var line = ""
    private(set) var sub = ""
    private(set) var yours = false                                // the words on screen are what you said
    private(set) var since = Date()
    private(set) var took = ""
    private(set) var question = ""
    private(set) var questionID = UUID()
    private(set) var speaking = false
    private(set) var muted = false
    private(set) var quiet = false
    private(set) var dictating = false {
        didSet {
            if dictating { ears.trackDictation { [desktop] in desktop.current()?.key } }
            else { ears.trackDictation(nil) }
        }
    }
    private(set) var failed = false
    typealias Next = Turn
    private(set) var waiting: [Next] = []
    private(set) var undoable = false                            // for a few seconds after something that can be taken back
    private(set) var watches: [Watch] = []
    var typing = false
    var given: String?                                           // words from a link or another program, on their way into the text box
    private(set) var history: [Record]
    private(set) var alarms: [Alarm]
    private(set) var plans: [Planned] = []                       // what is set for a time of day, see AgendaKnack
    private(set) var notes: [String]
    private(set) var routines: [Routine]
    private(set) var privates: [Shut]
    private(set) var helped: [Helper] = []                       // what helpers work on, and what they found
    var prefs: Preferences { didSet { if prefs != oldValue { store.save("settings", prefs); applied(oldValue) } } }
    private(set) var shortcut: String?             // the one macOS actually registered
    var shortcutTaken: Bool { !Shortcut.choices.indices.contains(prefs.shortcut) || shortcut != Shortcut.choices[prefs.shortcut].name }
    let permits = Permits(), overlay = Overlay()
    var levels: Levels { ears.levels }
    private var tongue: Tongue { prefs.language }
    /// Only fixed interface copy. Keep transcripts, model answers and the user's labels as they are.
    func ui(_ phrase: String) -> String { GermanText.localize(phrase, language: tongue) }
    /// Open the main window, on this page.
    var show: (String) -> Void = { _ in }

    var live: Bool { phase != .asleep && phase != .opening && open }
    var busy: Bool { phase == .working || phase == .holding }
    private(set) var open = false                                // the microphone is on
    private(set) var awaits = false                              // it is on, but only for "Hey Terp"
    var mood: Mark.Mood { phase == .holding ? .ask : phase == .working ? .working : failed ? .broken : open && !muted ? .on : .off }
    func retryShortcut() {
        // Reclaim the same key on Retry or after returning to this session.
        // Keep the release for a genuine push-to-talk or approval press.
        guard !locked, !isDown else { pendingRetry = true; return }
        pendingRetry = false
        shortcut = key.use(prefs.shortcut, refresh: true)
    }

    private func suspendKey(_ reason: TalkKeyState.Interruption) {
        talkKey.suspend(reason)
        key.discardEvents()
        penKey.discardEvents()
        waker.close()
        awayFromKeyboard()
        hangUp()
    }

    private func resumeKey(_ reason: TalkKeyState.Interruption) {
        guard talkKey.resume(reason) else { return }
        key.discardEvents()
        penKey.discardEvents()
        retryShortcut()
    }

    // MARK: parts

    @ObservationIgnored let store: Store
    @ObservationIgnored let services: MacServices
    @ObservationIgnored private let ears = Ears()
    @ObservationIgnored private let voice = Voice()
    @ObservationIgnored private let waker = Waker()
    @ObservationIgnored private var talkKey = TalkKeyState()
    @ObservationIgnored private var woken = false                // this call began with the phrase
    @ObservationIgnored private let desktop: MacDesktop
    @ObservationIgnored private let pilot: Pilot
    @ObservationIgnored private let key = Shortcut()
    @ObservationIgnored private let penKey = Shortcut(2)
    @ObservationIgnored private let helpers: Helpers
    @ObservationIgnored private var brains = Brains()
    @ObservationIgnored private var talk: [String] = [] { didSet { if talk.isEmpty { past = nil; pilot.forgetPlan() } } }
    @ObservationIgnored private var asked = ""                   // the last request the user gave. Only that one is corrected by "no, make that four"
    @ObservationIgnored private var doing = ""                   // what the job now is about
    @ObservationIgnored private var fixing: Slips.Merged?        // what the job is stopped for
    @ObservationIgnored private var past: (goal: String, out: Pilot.Outcome, fix: Slips.Fix?, at: Date)?
    @ObservationIgnored private var mending: Slips.Fix?          // what the job now was told about the one before
    @ObservationIgnored private var beginning = Words.Beginning()
    @ObservationIgnored private var heard = ""
    @ObservationIgnored private var changedAt = Date()
    @ObservationIgnored private var tried = ""
    @ObservationIgnored private var deaf = Date.distantPast
    @ObservationIgnored private var answer: CheckedContinuation<Bool, Never>?
    @ObservationIgnored private var job: Task<Void, Never>?
    @ObservationIgnored private var ticker: Timer?
    @ObservationIgnored private var pendingRetry = false
    @ObservationIgnored private var pushing = false
    @ObservationIgnored private var answerPress: Ears.AnswerPress?
    var answerHint: String {
        guard open, !muted else { return ui("Use the buttons to answer") }
        if endAfter, ears.needsAnswerHold {
            guard let shortcut else { return ui("Use the buttons to answer") }
            return tongue == .de ? "\(shortcut) gedrückt halten. \(tongue.choice)" : "Hold \(shortcut). \(tongue.choice)"
        }
        return tongue.choice
    }
    @ObservationIgnored private var escaped = Date.distantPast
    private var isDown: Bool { talkKey.down }
    @ObservationIgnored private var opening = false
    @ObservationIgnored private var lastWord = Date()
    @ObservationIgnored private var shownAt = Date()
    @ObservationIgnored private var endAfter = false
    @ObservationIgnored private var settling = false             // the key was let go just now, and the last word may still be on its way
    @ObservationIgnored private var aiming: Task<Int?, Never>?   // the window in front when this phrase of a dictation began
    @ObservationIgnored private var round = 0                    // which opening of the microphone this is
    @ObservationIgnored private var trying = false               // a short command runs while the sentence may still go on
    @ObservationIgnored private var trial: (goal: String, place: CMTime, began: Date?, shown: Bool)?          // that command. Once it is known and takes longer, it is shown like any other job
    @ObservationIgnored private var undoAt = Date()
    @ObservationIgnored private var chain: Int?                  // the run of a routine that the job now belongs to
    @ObservationIgnored private var runs = 0
    @ObservationIgnored private var book = 0                     // which dictation this is. "Scratch that" is only for this one
    @ObservationIgnored private var sheet = 0                    // "stop" ends what is still to be written, "done" does not
    @ObservationIgnored private var halting = false
    @ObservationIgnored private var instead = false              // the no came with something else to do
    @ObservationIgnored private var askedAt = ContinuousClock.now
    private var approvalExpired: Bool { askedAt.duration(to: .now) >= .seconds(180) }
    @ObservationIgnored private var wants = ""                   // the question without "For Claude: " in front, to compare a yes with
    @ObservationIgnored private var writer: Task<Void, Never>?
    @ObservationIgnored private var looking = false              // at what is waited for
    @ObservationIgnored private var lookedAt = Date.distantPast
    private var locked: Bool { !talkKey.available }
    private(set) var streamed = ""                               // of an answer that is still being written

    // Other programs, see OutsideServer.
    private(set) var guest: String?                              // whose goal runs
    @ObservationIgnored private var gate: OutsideServer?
    /// `only`: it looks at the windows of this one program and no others.
    init(store: Store = Store(), only: pid_t? = nil) {
        self.store = store
        let services = MacServices(store: store), desktop = MacDesktop(only: only, closed: services.closed), brains = brains
        self.services = services; self.desktop = desktop
        prefs = store.load("settings", Preferences()); history = store.load("history", [])
        alarms = services.alarms; notes = services.notes; routines = services.routines; privates = services.closed.all
        services.app = { [weak desktop] in desktop?.named($0) }
        pilot = Pilot(desktop: desktop, services: services, planner: { try await brains.planner() }, thinker: { try await brains.thinker(web: $0) })
        helpers = Helpers(store: store) { try brains.helper($0, web: $1) }
        brains.use(prefs); speakIn(prefs.language)
        helped = helpers.all
        helpers.changed = { [weak self] _ in Task { @MainActor in if let self { self.helped = self.helpers.all } } }
        helpers.finished = { [weak self] words in Task { @MainActor in self?.announce(words) } }
        services.stopped = { [weak pilot] in pilot?.halted ?? true }
        services.keep = { [weak pilot] in pilot?.keep($0) }
        services.erased = { [weak self, weak pilot] since in
            if since == nil { pilot?.dropPast() }
            DispatchQueue.main.async { MainActor.assumeIsolated { self?.forgot(since) } }          // before the job counts as over, and is written down
        }
        services.changed = { [weak self] in Task { @MainActor in self?.refresh() } }
        pilot.emit = { [weak self] e in DispatchQueue.main.async { MainActor.assumeIsolated { self?.on(e) } } }          // in this order, and all of them before the job counts as over
        pilot.approve = { [weak self] what in await self?.ask(what, caption: GermanText.approvalCaption) ?? false }
        pilot.room = { [weak self] w in await MainActor.run { self.map { $0.watches.count < 12 || $0.watches.contains { $0.same(as: w) } } ?? false } }
        ears.heard = { [weak self] t, age in Task { @MainActor in if age == self?.ears.age { self?.hear(t, age: age) } } }
        ears.serverHeard = { [weak self] phrase, age in self?.receive(phrase, age: age) }
        ears.broke = { [weak self] why in Task { @MainActor in self?.hangUp(); self?.tell(why, bad: true) } }
        ears.onServerNotice = { [weak self] note, age in
            Task { @MainActor in
                guard let self, self.ears.age == age else { return }
                if self.heardAge != age { self.heard = ""; self.tried = "" }
                if self.phase == .holding { self.sub = self.ui("I couldn't hear that. Use the buttons to answer."); return }
                self.put(note)
            }
        }
        applySpeechServer()
        voice.changed = { [weak self] on in self?.sounding(on) }
        waker.changed = { [weak self] on in self?.awaits = on }
        waker.news = { [weak self] e in self?.wake(e) }
        key.down = { [weak self] time in self?.keyDown(at: time) }
        key.up = { [weak self] time in self?.keyUp(at: time) }
        penKey.down = { [weak self] _ in self?.penDown() }
        penKey.up = { [weak self] _ in self?.penUp() }
        overlay.pointer = prefs.pointer; overlay.recorded = prefs.recorded; DiagramWindow.shared.recorded = prefs.recorded
        beat()
    }
    /// Twenty times a second while something goes on, twice while Terp sleeps.
    private func beat() {
        let idle = phase == .asleep && !open && !opening && line.isEmpty && job == nil && !waker.called
        let t = Timer(timeInterval: idle ? 0.5 : 0.05, repeats: false) { [weak self] _ in MainActor.assumeIsolated { self?.tick(); self?.beat() } }
        t.tolerance = idle ? 0.2 : 0.02
        RunLoop.main.add(t, forMode: .common)                       // also while a menu is open
        ticker = t
    }
    @ObservationIgnored private var looked = Date.distantPast
    /// An app without a window is put to sleep by App Nap, and an alarm would ring minutes late or be missed. The Mac itself may still sleep.
    @ObservationIgnored private var awake: NSObjectProtocol?
    func start() {
        awake = ProcessInfo.processInfo.beginActivity(options: .userInitiatedAllowingIdleSystemSleep, reason: "Timers, alarms and reminders")
        Keys.learn(); DiagramWindow.shared.start()
        Task.detached(priority: .utility) { Knacks.warm() }          // or the first request would wait for it
        DistributedNotificationCenter.default().addObserver(forName: .init("com.apple.Carbon.TISNotifySelectedKeyboardInputSourceChanged"), object: nil, queue: .main) { _ in MainActor.assumeIsolated { Keys.learn() } }
        // Nobody is there to talk to: the microphone closes, and nothing waits for a yes.
        func observe(_ center: NotificationCenter, _ event: Notification.Name, _ reason: TalkKeyState.Interruption, returning: Bool = false) {
            center.addObserver(forName: event, object: nil, queue: .main) { [weak self] _ in
                MainActor.assumeIsolated {
                    if returning { self?.resumeKey(reason) } else { self?.suspendKey(reason) }
                }
            }
        }
        let workspace = NSWorkspace.shared.notificationCenter
        observe(workspace, NSWorkspace.willSleepNotification, .sleep)
        observe(workspace, NSWorkspace.didWakeNotification, .sleep, returning: true)
        observe(workspace, NSWorkspace.sessionDidResignActiveNotification, .session)
        observe(workspace, NSWorkspace.sessionDidBecomeActiveNotification, .session, returning: true)
        let distributed = DistributedNotificationCenter.default()
        observe(distributed, .init("com.apple.screenIsLocked"), .lock)
        observe(distributed, .init("com.apple.screenIsUnlocked"), .lock, returning: true)
        // The numbers belong to the window they were made for.
        NSWorkspace.shared.notificationCenter.addObserver(forName: NSWorkspace.didActivateApplicationNotification, object: nil, queue: .main) { [weak self] _ in MainActor.assumeIsolated { if let p = self?.pilot { p.forgetPlan(); Task.detached { p.lookAgain() } } } }
        NotificationCenter.default.addObserver(forName: NSApplication.didBecomeActiveNotification, object: nil, queue: .main) { [weak self] _ in MainActor.assumeIsolated { self?.permits.look(); self?.listenForEscape() } }
        retryShortcut(); penName = penKey.usePen() ?? ""; pilot.sight = { [weak self] s in await Camera.of(s, keep: await MainActor.run { self?.prefs.pictures == true }, hidden: { self?.desktop.hidden() ?? [] }, closed: self?.services.closed) }
        openGate()
        if CGPreflightScreenCaptureAccess() { Task.detached(priority: .utility) { Eyes.warm() } }
        // Escape twice ends everything, in whichever app the mouse is being moved. The Escape that Terp presses in a game does not count.
        let twice: (NSEvent) -> Void = { [weak self] e in
            guard e.keyCode == 53, !e.isARepeat, e.cgEvent?.getIntegerValueField(.eventSourceUserData) != Fingers.mark else { return }
            MainActor.assumeIsolated { self?.escape(at: Date()) }
        }
        self.twice = twice; listenForEscape()
        NSEvent.addLocalMonitorForEvents(matching: .keyDown) { twice($0); return $0 }          // in Terp's own windows
    }

    private var canStop: Bool {
        job != nil || pilot.rolling || speaking || dictating || phase == .holding ||
            watches.contains(where: \.canAct) || waiting.contains { $0.after != nil }
    }

    func escape(at now: Date) {
        if (0..<0.7).contains(now.timeIntervalSince(escaped)), canStop { stop() }
        escaped = now
    }

    /// macOS passes on keys pressed in other apps only to one that was trusted when it asked for them. So it is asked for again once Accessibility is allowed.
    private func listenForEscape() {
        guard let twice, escapes == nil || trusted != permits.hands else { return }
        if let escapes { NSEvent.removeMonitor(escapes) }
        trusted = permits.hands; escapes = NSEvent.addGlobalMonitorForEvents(matching: .keyDown, handler: twice)
    }
    @ObservationIgnored private var twice: ((NSEvent) -> Void)?
    @ObservationIgnored private var escapes: Any?
    @ObservationIgnored private var trusted = false

    private func applied(_ old: Preferences) {
        // What was said to one brain is not passed on to another.
        if prefs.brain != old.brain || prefs.serverAddress != old.serverAddress { talk = [] }
        if old.speaks && !prefs.speaks { voice.hush() }          // also in the middle of a sentence
        if prefs.shortcut != old.shortcut { retryShortcut() }
        if prefs.speechServer != old.speechServer { applySpeechServer() }
        overlay.pointer = prefs.pointer; overlay.recorded = prefs.recorded; DiagramWindow.shared.recorded = prefs.recorded
        brains.use(prefs)
        if prefs.outside != old.outside { openGate() }
        if prefs.language != old.language { hangUp(); speakIn(prefs.language) }          // the ears open again in the new one
    }
    private func speakIn(_ t: Tongue) { ears.tongue = t; waker.tongue = t; pilot.tongue = t; Task.detached(priority: .utility) { t.warm() } }
    @ObservationIgnored private var heardAge = 0
    func applySpeechServer() {
        let config = prefs.speechServer
        let key = config.enabled ? Keychain.get(Keychain.speechServer(config.address)) : ""
        if ears.configureSpeechServer(config, key: key) {
            beginning.clear(); pilot.forgetOpenedApp()
            heard = ""; tried = ""
            put("Using Apple for the rest of this call. Please repeat any unfinished request.")
        }
    }
    private func refresh() {
        alarms = services.alarms; notes = services.notes; routines = services.routines
        guard privates != services.closed.all else { return }
        // A brain may still have such a window in its conversation. It begins a new one, but not in the middle of a job.
        privates = services.closed.all; talk = []; stale = true; renewIfStale()
    }
    @ObservationIgnored private var stale = false
    private func renewIfStale() { if stale, job == nil { stale = false; brains.reset() } }

    // MARK: the call

    // A failed or declined start has no call to hang up. Its eventual
    // release must never finish a later call made from Home.
    private func discardTalkPress() {
        answerPress = nil
        talkKey.discard()
        pushing = false
        if pendingRetry, !locked { retryShortcut() }
    }

    private func keyDown(at time: Double) {
        guard talkKey.press(at: time) else { return }
        pushing = !open && !opening
        if open, endAfter, ears.needsAnswerHold, phase == .holding {
            answerPress = ears.pressForAnswer(when: !settling && !speaking && Date() >= deaf)
            if answerPress == .listening { sub = ui("Listening for your answer…") }
            return
        }
        if open || opening { end() } else { call() }
    }
    /// By the user. What was dictated up to here still counts.
    func end() {
        if pen { return penUp() }
        // Only an explicit end of dictation drains text. Stop, mute, screen
        // lock and cancelling an approval must still discard pending audio.
        ears.finishCapture()
        guard dictating, !busy, !settling else { hangUp(); return }
        if !ears.transcribing {
            if !heard.isEmpty, heardAge == ears.age { commit() }
            hangUp()
            return
        }
        settling = true
        let mine = round
        Task {
            await ears.flush()
            guard mine == round else { return }
            if dictating, !busy, !heard.isEmpty, heardAge == ears.age { commit() }
            hangUp()
        }
    }
    private func keyUp(at time: Double) {
        guard let held = talkKey.release(at: time) else { return }
        defer { if pendingRetry { retryShortcut() } }
        let answering = answerPress != nil
        if let press = answerPress {
            answerPress = nil
            guard open, phase == .holding else { return }
            switch press.release(after: held) {
            case .hangUp: return end()
            case .ignore: return
            case .submit: sub = answerHint
            }
        } else {
            guard pushing, held > 0.4 else { return }      // held down: push to talk
        }
        ears.finishCapture()
        endAfter = true
        if !answering, phase == .holding {
            // A quick selection can ask before this first press ends. Its
            // remaining speech must not become the answer to that question.
            heard = ""; tried = ""; ears.cut(question: true)
            sub = answerHint
            return
        }
        settling = true
        let mine = round, prompt = questionID
        Task {
            // The microphone may still be opening, and the last word may still be on its way.
            while self.opening && mine == self.round { try? await Task.sleep(for: .milliseconds(50)) }
            guard mine == self.round, self.open, prompt == self.questionID else { return }
            await self.ears.flush()
            try? await Task.sleep(for: .milliseconds(380)); guard mine == self.round, self.open else { return }
            for _ in 0..<20 where Date().timeIntervalSince(self.changedAt) < 0.25 { try? await Task.sleep(for: .milliseconds(40)) }
            while self.trying && self.phase != .holding && mine == self.round && prompt == self.questionID { try? await Task.sleep(for: .milliseconds(40)) }
            guard mine == self.round, self.open, prompt == self.questionID else { return }
            self.settling = false
            if !self.heard.isEmpty, !self.speaking, self.heardAge == self.ears.age { self.commit() }          // also while something runs: then it waits its turn. An answer that is spoken would wipe it away
            self.finishPush()          // the numbers and the ring on the screen stay
        }
    }

    func toggle() { open || opening ? end() : call() }

    func call() {
        guard !locked, !open, !opening else { return }
        guard prefs.ready else { discardTalkPress(); return show("home") }
        opening = true; endAfter = false; woken = false; settling = false; failed = false; typing = false
        round += 1
        let mine = round, start = ears.open(after: waker.close())
        if phase == .asleep { phase = .opening; put(ui("One moment")) }
        Task {
            let got = await start.value
            guard mine == round else { return }             // ended or opened again meanwhile
            do {
                try got.get()
                open = true; heard = ""; tried = ""; lastWord = Date()
                if phase == .opening { phase = .listening }
                if pen { dictating = true }
                if !busy { put(ui(pen ? "Dictating" : "Listening"), pen ? ui("Let go to write it") : "") }
                NSSound(named: "Tink")?.play()
                names(); if !pen { Task { await brains.warm().value; if mine == round { readAhead() } } }
            } catch {
                discardTalkPress()
                pen = false; penDone = false; marked = nil; endAfter = false; settling = false
                if phase == .opening { phase = .asleep }
                tell((error as? Down)?.description ?? "The microphone could not be opened.", bad: true)
            }
            opening = false
            permits.look()
        }
    }

    /// Names that may be said next, so that they are written as they are spelled: apps, routines, and what the buttons in front are called. Never what stands in a field.
    private func names() {
        let desktop = desktop, ears = ears, own = routines.map(\.name)
        Task.detached {
            let s = desktop.current()?.twin(); try? s?.read()          // a job may be reading the same window
            let there = (s?.rows ?? []).filter { !$0.kind.holdsText && $0.kind != .text }.map { $0.label.flat }.filter { (3...40).contains($0.count) && $0.split(separator: " ").count <= 4 }
            var seen = Set<String>()
            ears.expect(Array((own + there.prefix(80) + desktop.names()).filter { seen.insert($0.lowercased()).inserted }.prefix(160)))
        }
    }

    /// `keep`: the numbers on the screen, for the next time the key is held down.
    func hangUp(keep: Bool = false) {
        beginning.clear()
        // Automatic end of a push-to-talk or wake-word turn keeps the offer.
        // An explicit hang-up still clears it.
        pilot.forgetOpenedApp(keepPlan: keep)
        if open || opening { waker.before = ears.close() }
        if !keep, job != nil { sheet += 1 }                 // what should be written after this job is not any more: nobody knows where the cursor is then
        discardTalkPress()
        round += 1; pen = false; penDone = false; marked = nil; open = false; opening = false; dictating = false; muted = false; ears.muted = false; endAfter = false; settling = false; heard = ""; aiming = nil
        if phase == .holding { sub = answerHint }
        if !busy { phase = .asleep; put("") }
        pilot.stopRolling(); if !keep { pilot.dropChoice() }
    }
    func mute() { beginning.clear(); pilot.forgetOpenedApp(); muted.toggle(); ears.muted = muted; heard = ""; tried = ""; aiming = nil; ears.cut(); put(ui(muted ? "Muted" : "Listening")) }

    // MARK: "Hey Terp"

    private func wake(_ e: WakeTurn.Event) {
        switch e {
        case .none, .forget: break
        case .woke(let t): if !busy { failed = false; took = ""; line = t.isEmpty ? "Yes?" : t; sub = ""; yours = !t.isEmpty; shownAt = Date() }
        case .waits: NSSound(named: "Tink")?.play()
        case .gaveUp: if !busy, !speaking { put("") }          // not what is being read out
        case .request(let t): obey(Words.mend(t))
        }
    }
    /// The words count as if they were typed, so they are never a yes. Then the microphone opens for "stop" and for answers, and closes when the job is over.
    private func obey(_ t: String) {
        if tongue.isStop(t) { return stop() }
        let known = tongue.command(t)
        if phase == .holding { call(); endAfter = true; woken = true; return put(line, tongue.choice) }
        if Words.isGoodbye(known) || tongue.verdict(t) != nil { return busy ? () : put("") }
        if Words.mode(known) == .dictate {
            call()
            let mine = round
            Task { while self.opening && mine == self.round { try? await Task.sleep(for: .milliseconds(50)) }; if mine == self.round, self.open { self.request(t) } }
            return
        }
        request(t)
        guard job != nil || !waiting.isEmpty else { return }
        call(); endAfter = true; woken = true
    }

    // MARK: hearing

    private func receive(_ phrase: Ears.ServerPhrase, age: Int) {
        guard open, !muted, age == ears.age else { return }
        if phrase.stops(tongue, dictating: dictating || pen) { stop(); return }
        if pen || phase == .holding { hear(phrase.text, age: age); return }
        if dictating || phrase.window != nil {
            // Final utterances are separate dictation units. In particular,
            // “done” never becomes the last word of the preceding sentence.
            ears.cut(ears.place, tell: false)
            heard = ""; tried = ""; aiming = nil
            guard dictating, !speaking, Date() >= deaf else { return }
            lastWord = Date()
            if Words.endsDictation(tongue.command(phrase.latest)) {
                dictating = false
                return tell(ui("Dictation is off"), aloud: false)
            }
            guard let target = phrase.window else {
                return tell("I couldn't check the dictation window. Please repeat that.", bad: true, aloud: false)
            }
            let words = Words.mend(phrase.latest)
            guard !Words.clean(words).isEmpty else { return }
            aiming = target
            write(words)
            return
        }
        hear(phrase.text, age: age)
    }


    @ObservationIgnored private var overheard = ""
    private func hear(_ text: String, age: Int? = nil) {
        guard open, !muted else { return }
        if speaking || Date() < deaf {              // it may be hearing itself. Only "stop" gets through
            overheard = text
            if tongue.isOpen(text) {                // "para": the end of it, or the beginning of what the voice itself is saying?
                Task { try? await Task.sleep(for: .milliseconds(400)); if self.speaking, self.overheard == text { self.ears.cut(); self.stop() } }
            } else if tongue.isStop(text) { ears.cut(); stop() }
            return
        }
        let current = age ?? ears.age
        guard text != heard || current != heardAge else { return }
        heardAge = current
        if dictating, !pen, heard.isEmpty { aiming = job == nil || unasked ? Task.detached { [desktop] in desktop.current()?.key } : nil }
        if heard.isEmpty { readAhead() }
        heard = text; changedAt = Date(); lastWord = Date()
        if phase == .listening { line = text; sub = ""; yours = true; took = ""; shownAt = Date() }
        // "Stop" never waits for a pause.
        if !tongue.isOpen(text), tongue.isStop(text) && (busy || trying || pilot.rolling) || pilot.rolling && tongue.isEnough(text) { ears.cut(); heard = ""; stop() }
    }

    /// Most requests are about the window in front. A model on the user's own machine reads it while they speak: when the microphone opens, and again with the first word, because it may be another window by then.
    private func readAhead() {
        guard phase == .listening, job == nil, !dictating, waiting.isEmpty, let b = brains.near else { return }
        Task.detached { [pilot] in pilot.readAhead(b) }
    }

    private func sounding(_ on: Bool) {
        speaking = on
        guard !on else { return }
        deaf = Date().addingTimeInterval(0.35); lastWord = Date(); heard = ""; ears.cut()
        let mine = round
        Task { try? await Task.sleep(for: .milliseconds(360)); guard !self.speaking, mine == self.round else { return }; self.ears.cut(); self.finishPush() }
    }

    private func tick() {
        waker.look(want: prefs.wake && prefs.ready && permits.mic && !locked && !open && !opening, hush: speaking || Date() < deaf)
        if waker.called { shownAt = Date() }
        for a in services.due() { ring(a) }
        askKnacks()
        if !watches.isEmpty, !looking, !locked, Date().timeIntervalSince(lookedAt) > 0.25 { lookOut() }
        if undoable, Date().timeIntervalSince(undoAt) > 9 { undoable = false }
        if let t = trial, let b = t.began, !t.shown, phase == .listening, Date().timeIntervalSince(b) > 0.3 { promote(t.goal, t.place, b) }
        if turn != nil, job == nil, !busy, !speaking { next() }
        if phase == .holding, approvalExpired { reply(false) }          // an old question is not answered by accident
        if !busy, !speaking, !locked, !talking, !late.isEmpty { let l = late.joined(separator: ". "); late = []; put(l); speak(l) }
        if !heard.isEmpty, open, !speaking, !ears.transcribing, heardAge == ears.age {
            let still = Date().timeIntervalSince(changedAt)
            // A no counts at once. After a yes there may still come a "wait".
            if phase == .holding, isDown {}                 // a tap or the tail of the original press cannot answer
            else if phase == .holding { let v = Slips.hangs(heard) ? nil : tongue.verdict(heard, to: wants); if still > (v == true ? 0.85 : v == false ? 0.35 : 1.2) { commit() } }
            else if pen {}                                  // it is written when the key is let go
            else if trying {}                               // the short command decides first, or it would be done twice
            else if !dictating, !pilot.onGrid(heard), tongue.speechContinues(quietFor: ears.levels.quietFor, unchangedFor: still, text: heard, beginning: beginning) {}
            else if !busy, !dictating, tried != heard, still > 0.32, pilot.chooses(heard) || !pilot.mayChoose(heard) && (Reflexes.shaped(tongue.command(heard)) || services.routine(for: heard) != nil) {
                tried = heard; early(heard)
            } else if still > (dictating ? 0.9 : pilot.onGrid(heard) ? 0.75 : tongue.settles(heard)) { commit() }
        }
        // What was said or done stays for a moment, then only the mark is left.
        if phase == .listening, heard.isEmpty, !line.isEmpty, !speaking, Date().timeIntervalSince(shownAt) > max(2.6, 1.2 + Double(line.count) * 0.055), line != "Muted" { put("") }
        if phase == .asleep, !line.isEmpty, !speaking, Date().timeIntervalSince(shownAt) > max(4, 1.4 + Double(line.count) * 0.06) { put(""); failed = false }
        // A microphone nobody talks to is closed again.
        if open, !busy, !speaking, !pilot.rolling, Date().timeIntervalSince(lastWord) > 180 { hangUp() }
        if Date().timeIntervalSince(looked) > 1.5 { looked = Date(); permits.look(); listenForEscape() }
    }

    private func commit() {
        let t = heard
        heard = ""; tried = ""; ears.cut(ears.place)
        guard !t.isEmpty else { return }
        said(t, spoken: true)
    }

    /// A finished short command does not have to wait for the pause after it.
    private func early(_ t: String) {
        guard job == nil, !beginning.waiting(), pilot.onGrid(t) || tongue.stump(t) == nil else { return }
        if pilot.continuesPlan(t) { return }       // "keep going … down" may still become a scroll
        if services.routine(for: t) != nil || Words.mode(tongue.command(t)) != nil || Words.voiceSpeed(tongue.command(t), current: prefs.voiceSpeed) != nil { return commit() }
        if helpers.asked(t) != nil { return }                       // no short command. The pause decides when it is all said
        begin(Slips.settled(t), quick: true)
    }

    /// From a link or another program. A text is only shown in the box: the user reads it and sends it, or not.
    func enter(_ door: Door, from browser: Bool) {
        guard prefs.ready else { return show("home") }
        guard phase != .holding else { return }               // nothing comes between a question and its answer
        switch door {
        case .ask(let t): typing = true; if !t.isEmpty { given = t }
        // A page could open the microphone and then talk to it through the speakers.
        case .listen:
            if browser { tell("A link wanted me to listen. " + (shortcut.map { "Press \($0)" } ?? "Click the microphone in TerpPilot") + " if you want to talk", aloud: false) }
            else { call() }
        }
    }

    /// From a button: always a new request. It never answers an open question, and is never written down as dictation.
    func request(_ t: String) { guard phase != .holding else { return }; beginning.clear(); dictating = false; said(t) }

    /// Something was said or typed.
    func said(_ raw: String, spoken: Bool = false) {
        var t = Words.mend(raw)
        guard !Words.clean(t).isEmpty else { return }          // a breath is sometimes written down as "."
        guard prefs.ready else { return show("home") }
        lastWord = Date()
        let known = tongue.command(t)                          // the English for it, if it is a short command in the user's language
        if tongue.isStop(t) { return stop() }
        if phase == .holding {
            beginning.clear()
            let yes = tongue.verdict(t, to: wants), own = job != nil && guest == nil          // a question for another program is not about what the user asked for
            if yes != true, own, let m = Slips.merged(t, into: doing) { asked = m.goal; fixing = m; instead = true; waiting = [Next(goal: m.goal)] + waiting.filter(\.alone); return reply(false) }          // "make that four": a no, and what is meant
            guard let yes else { return put(line, answerHint) }
            if !yes, !tongue.onlyAnswer(t) { instead = true; asked = t; waiting = [Next(goal: t)] + waiting.filter(\.alone) }        // "no, send it to Ada instead"
            return reply(yes)
        }
        if dictating {
            if Words.endsDictation(known) { dictating = false; return tell("Dictation is off", aloud: false) }
            return write(t)
        }
        if Words.isGoodbye(known) && open { voice.hush(); hangUp(); return }
        if Words.mode(known) != nil { beginning.clear() }
        if let speed = Words.voiceSpeed(known, current: prefs.voiceSpeed) {
            beginning.clear(); pilot.forgetOpenedApp()
            prefs.voiceSpeed = speed
            return tell("Okay, voice speed is now \(String(format: "%.2f", speed))x.")
        }
        if guest != nil, job != nil { endGuest() }          // the user comes first
        if Slips.isDropped(t) { beginning.clear(); if !busy, job == nil { put("Okay") }; return }          // "open Notes, no, never mind"
        t = Slips.settled(t)                                // "open Notes, no, Mail"
        if corrected(t) { return }
        if !pilot.onGrid(t) {
            guard let whole = beginning.take(t, listening: spoken && open && !endAfter, tongue: tongue) else {
                if !busy { put(t, ui("Listening…")) }
                return
            }
            t = whole
        } else { beginning.clear() }
        let mode = Words.mode(tongue.command(t))
        if mode != nil { pilot.forgetOpenedApp() }
        switch mode {
        case .hush: quiet = true; return tell("Quiet mode is on", aloud: false)
        case .loud: quiet = false; return tell("I can talk again")
        case .dictate where endAfter || isDown && pushing: return tell("Tap the key instead of holding it, then say “dictation”", aloud: false)          // the microphone is only open while the key is held
        case .dictate: dictating = true; book += 1; aiming = nil; written = written.filter { $0.key > book - 4 }; spoiled = spoiled.filter { $0 > book - 20 }; put(ui("Dictating"), ui("Say “done” to end")); return
        case nil: break
        }
        asked = t
        if busy || job != nil || !waiting.isEmpty { waiting.append(Next(goal: t)); sub = "Next: \(t.cut(44))"; return }
        if !pilot.continuesPlan(t), let r = services.routine(for: t) { asked = ""; return run(r) }
        begin(t, quick: false)
    }

    /// "No wait, make that four". What waits is changed where it stands, what runs is stopped, and what is done is done anew, by somebody who knows what is there already.
    private func corrected(_ t: String) -> Bool {
        if job != nil, Slips.isOnlyCue(t) { sub = "Say what should change"; return true }
        if let n = waiting.lastIndex(where: { $0.of == nil && !$0.alone && $0.goal == asked }) {          // behind it may stand what was waited for
            guard let m = Slips.merged(t, into: asked) else { return false }
            waiting[n].goal = m.goal; asked = m.goal; if fixing != nil { fixing = m } else if !m.exact { waiting[n].fix = Slips.Fix.unclear }
            sub = "Next: \(m.goal.cut(44))"; return true
        }
        if job != nil, guest == nil {
            guard doing == asked, !halting else { return false }
            guard let m = Slips.merged(t, into: doing) else { return false }
            asked = m.goal; fixing = m; instead = true; waiting.insert(Next(goal: m.goal), at: 0)
            voice.hush(); pilot.halt(); line = m.goal; sub = "Changing it"; yours = true
            return true
        }
        guard let p = past, p.goal == asked, p.out.status != .ask, Date().timeIntervalSince(p.at) < 45, let m = Slips.merged(t, into: p.goal) else { return false }
        asked = m.goal
        let fix = Slips.fix(p.goal, steps: p.out.steps, granted: p.out.granted, over: isOver(p.out), exact: m.exact, before: p.fix)
        if job != nil { waiting.insert(Next(goal: m.goal, fix: fix), at: 0); sub = "Next: \(m.goal.cut(44))" } else { begin(m.goal, quick: false, fix: fix) }          // another program's goal is just being stopped
        return true
    }

    private func isOver(_ o: Pilot.Outcome) -> Bool { ![.stopped, .declined, .error, .fail].contains(o.status) }

    /// `held`: with the key for dictation, which has a book of its own.
    private func write(_ t: String, held: Bool = false) {
        let desktop = desktop, tongue = tongue, before = writer, work = job, mine = sheet, book = held ? 0 : self.book
        let aim = aiming ?? (job == nil || unasked ? Task.detached { desktop.current()?.key } : nil); aiming = nil          // where it was said. It is not written anywhere else
        if job == nil { pilot.arm() }                       // from here on, "stop" is for this
        writer = Task.detached {
            await before?.value; await work?.value          // in the order they were said, and never into the middle of a job
            let target = await aim?.value
            guard await MainActor.run(body: { self.sheet == mine && !self.spoiled.contains(book) }), let s = desktop.current() else { return }
            if aim != nil, target != s.key { return await MainActor.run { self.tell("You went to another window, so I did not write “\(t.cut(40))”", bad: true, aloud: false) } }
            // In a terminal, typed words can run. Dictation stays out of there.
            let step = Step(["do": "type", "text": t])
            if Pilot.needsYes(step, s) { return await MainActor.run { self.tell("I don't dictate there. Click into a text box first.", aloud: self.wrong(book)) } }
            do {
                let box = s.focused(), old = await MainActor.run { self.written[book] }
                let same = old.map { $0.key == s.key && $0.box == box?.id && (!held || Date().timeIntervalSince($0.at) < 180) } ?? false
                let said = tongue.dictated(t)          // nothing for "scratch that"
                if said == nil, !same { throw Trouble("I can only take back what I wrote last, where I wrote it") }
                var page = same ? old!.sheet : Dictation.Sheet(foreign: tongue != .en)
                let change = try page.hear(said ?? "scratch that", before: s.before(80), many: box?.kind != .field)
                await MainActor.run { self.written[book] = nil }          // if it breaks off in the middle, nobody knows what stands there
                if !change.back.isEmpty { try s.retract(change.back) }
                if !change.put.isEmpty { try s.type(change.put) }
                let done = page
                await MainActor.run { if self.sheet == mine { self.written[book] = (s.key, box?.id, done, Date()) }; if held { self.put("Written") } }
            } catch is Halt {} catch { await MainActor.run { self.tell("\(error)".capital + ".", bad: true, aloud: self.wrong(book)) } }
        }
    }

    /// This dictation cannot go on, and nothing more of it is written. A newer one can, and nobody talks into it. Gives whether it was the newest.
    private func wrong(_ b: Int) -> Bool {
        if b == 0 { return true }                       // each time the key is held is a new one
        spoiled.insert(b)
        guard b == book else { return false }
        dictating = false; return true
    }
    @ObservationIgnored private var spoiled: Set<Int> = []
    @ObservationIgnored private var written: [Int: (key: Int, box: Int?, sheet: Dictation.Sheet, at: Date)] = [:]          // by dictation. 0 is the one with the key

    // MARK: the key for dictation. Hold it, speak, let go. No call, and no brain, unless something is selected and the words say how to change it.

    private func penDown() {
        guard !locked, !open, !opening, !busy, job == nil, !pen else { return }
        guard prefs.ready else { return show("home") }
        voice.hush(); pen = true; penAt = Date()
        let desktop = desktop
        aiming = Task.detached { desktop.current()?.key }
        marked = Task.detached { () -> (key: Int, text: String)? in
            guard let s = desktop.current(), !Pilot.needsYes(Step(["do": "type", "text": ""]), s), let t = s.selection else { return nil }
            return (s.key, t)
        }
        call()
    }
    private func penUp() {
        guard pen, !penDone else { return }
        penDone = true; ears.finishCapture()
        if Date().timeIntervalSince(penAt) < 0.3 { hangUp(); return put("Hold \(penName), speak, then let go") }
        let mine = round
        Task {
            while self.opening && mine == self.round { try? await Task.sleep(for: .milliseconds(50)) }
            guard mine == self.round, self.open else { return }
            await self.ears.flush()
            try? await Task.sleep(for: .milliseconds(380)); guard mine == self.round, self.open else { return }          // the last word may still be on its way
            for _ in 0..<20 where Date().timeIntervalSince(self.changedAt) < 0.25 { try? await Task.sleep(for: .milliseconds(40)) }
            guard mine == self.round, self.open else { return }
            let t = self.heardAge == self.ears.age ? Words.mend(self.heard) : "", was = self.marked, again = self.canUndo, aim = self.aiming
            self.hangUp()
            guard !Words.clean(t).isEmpty else { return self.put("I heard nothing") }
            if again, Dictation.isUndo(t) { return self.begin("undo that", quick: false) }
            if let m = await was?.value, Rewrite.isOrder(t, m.text) {
                guard self.job == nil, !self.busy, !self.open, !self.opening else { return }          // something else began meanwhile
                if Rewrite.isAway(t) { return self.put("Press Delete for that. It is still selected") }
                return self.begin(t, quick: false, marked: m.text)
            }
            self.rewrote = .distantPast; self.aiming = aim; self.write(t, held: true)          // into the window where it was said
        }
    }
    /// A text was changed with the key not long ago, and nothing was done since.
    private var canUndo: Bool { Date().timeIntervalSince(rewrote) < 300 }
    @ObservationIgnored private var pen = false
    @ObservationIgnored private var penDone = false
    @ObservationIgnored private var penAt = Date.distantPast
    @ObservationIgnored private var rewrote = Date.distantPast
    @ObservationIgnored private var marked: Task<(key: Int, text: String)?, Never>?          // what was selected when the key went down
    private(set) var penName = ""                               // empty: every one of these keys is taken

    // MARK: a job

    /// `marked`: the goal says how to change this selected text.
    private func begin(_ goal: String, quick: Bool, of: Int? = nil, after: Watch? = nil, fix: Slips.Fix? = nil, more: Bool = false, marked: String? = nil, alone: Bool = false) {
        unasked = alone
        let direct = !alone && of == nil && after == nil && fix == nil && marked == nil
        if marked == nil, !(direct && pilot.continuesPlan(goal)), let o = helpers.asked(goal) {
            pilot.forgetPlan()
            chain = of; return help(o, goal)
        }
        rewrote = marked == nil && !quick ? .distantPast : marked == nil ? rewrote : Date()
        let more = more || of != nil && of == chain; chain = of; doing = goal; mending = fix
        voice.hush(); pilot.arm(); halting = false; trying = quick; streamed = ""
        let place = ears.place, pen = writer
        trial = quick ? (goal, place, nil, false) : nil
        if !quick { undoable = false; phase = .working; since = Date(); line = goal; sub = ""; yours = true; took = ""; failed = false }
        let past = talk, app = NSWorkspace.shared.frontmostApplication?.localizedName ?? ""
        job = Task {
            await pen?.value                                // what was dictated before is written first
            let o = await Task.detached { [pilot] () async -> Pilot.Outcome? in
                if let after { return await pilot.follow(after, talk: past, armed: true) }
                return await pilot.run(goal, talk: past, quick: quick, armed: true, more: more, fix: fix, marked: marked, direct: direct)
            }.value
            brains.done()
            await withCheckedContinuation { c in DispatchQueue.main.async { c.resume() } }          // everything it told on the way has arrived by now
            let shown = trial?.shown == true
            job = nil; trying = false; trial = nil; renewIfStale()
            guard let o else {                              // not a short command after all; the pause decides
                if halting { halting = false; rested(); overlay.clear(); put(open ? ui("Stopped") : ""); finishPush() } else if shown || busy { begin(goal, quick: false, fix: fix) }
                return
            }
            if quick { asked = goal }
            finish(goal, o, app, quick && !shown && o.status != .stopped ? place : nil)
        }
    }

    /// For the helpers. They work beside everything else, so nothing waits for them.
    private func help(_ o: Helpers.Order, _ goal: String) {
        voice.hush(); trying = false; trial = nil; failed = false; undoable = false; rested()
        guard Helpers.points(o) else { return helped(goal, helpers.obey(o, searches: prefs.brain.searches)) }
        put(ui("One moment"))
        let desktop = desktop
        Task {                                              // "these three laptops": what is in front goes along, unless it is private
            let window = await Task.detached { () -> String? in
                guard let s = desktop.current()?.twin(), (try? s.read()) != nil else { return nil }
                return "\(s.title) in \(s.app)\n\(s.text.flat)"
            }.value
            guard let window else { return tell("I can't read the window in front, so I don't know what you mean. Name it, and I'll have a helper look.", bad: true) }
            helped(goal, helpers.obey(o, window: window, searches: prefs.brain.searches))
        }
    }
    private func helped(_ goal: String, _ r: Helpers.Reply) {
        var say = r.say, out: String?
        switch r.deed {
        case .none: break
        case .read: out = r.helper.map { Helpers.spoken($0.answer) }
        case .copy: if let h = r.helper { copy(h) }
        case .save: if let h = r.helper { do { say = "I saved it in Downloads as \(try keep(h).lastPathComponent)." } catch { say = "\(error)".capital + "." } }
        case .show: show("helpers")
        }
        // What a helper found is from the web. It is read out, and not passed on to the brain that writes steps.
        talk += ["user: \(goal)", "assistant: \(say)"]; talk = talk.suffix(12)
        history.insert(Record(goal: goal, say: say, status: .answer, steps: [], ms: 0, usedModel: false, app: ""), at: 0)
        if history.count > 500 { history.removeLast(history.count - 500) }
        store.save("history", history)
        put(say)
        if let out { voice.say(out, voice: prefs.voice, tongue, speed: prefs.voiceSpeed) } else { speak(say) }          // asked for out loud, so it is said also when the voice is off
        if !speaking { finishPush() }
    }
    func stopReading() { voice.hush() }
    func read(_ h: Helper) { voice.hush(); voice.say(Helpers.spoken(h.answer), voice: prefs.voice, tongue, speed: prefs.voiceSpeed) }
    func copy(_ h: Helper) { NSPasteboard.general.clearContents(); NSPasteboard.general.setString(h.answer, forType: .string) }
    @discardableResult func keep(_ h: Helper) throws -> URL { try Helpers.save(h, in: FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Downloads")) }
    /// From the window: says there what became of it.
    func save(_ h: Helper) { do { let at = try keep(h); NSWorkspace.shared.activateFileViewerSelecting([at]) } catch { tell("\(error)".capital + ".", bad: true, aloud: false) } }
    func stop(_ h: Helper) { helpers.stop([h.id]) }
    func again(_ h: Helper) { let r = helpers.obey(.again(h.id)); put(r.say) }
    func remove(_ h: Helper) { helpers.remove(h.id) }

    /// A short command that takes a while, such as looking down a long page: it gets the Stop button, and what is said from here on stands by itself.
    private func promote(_ goal: String, _ place: CMTime, _ began: Date) {
        trial?.shown = true; asked = goal; undoable = false; phase = .working; since = began; took = ""; failed = false
        if yours || line.isEmpty { line = goal; sub = ""; yours = true }
        trying = false; after(place)                        // from here on, what is said waits its turn
    }
    /// What was said up to there has been dealt with. The rest is heard now, before anybody closes the microphone.
    private func after(_ place: CMTime) { heard = ""; tried = ""; let rest = ears.cut(place, tell: false); if !rest.isEmpty { hear(rest) } }
    private func rested() { if phase == .working || phase == .holding { phase = open ? .listening : .asleep } }

    /// `place`: what was said after it, while the job ran, is still to come.
    private func finish(_ goal: String, _ o: Pilot.Outcome, _ app: String, _ place: CMTime?) {
        rested()
        took = o.status == .ask || o.ms < 50 ? "" : String(format: "%.1f s", Double(o.ms) / 1000)
        let words = o.say.isEmpty ? o.status == .stopped ? "Stopped" : o.steps.last ?? "Done" : o.say
        failed = o.status == .error
        line = words; sub = ""; yours = false; shownAt = Date(); undoable = o.undo && o.status != .stopped; undoAt = Date(); streamed = ""
        let kept = o.kept ?? words                        // what was read from the clipboard or a document is shown, and not written down
        talk += ["user: \(goal)", "assistant: \(kept)"]; talk = talk.suffix(12)
        history.insert(Record(goal: goal, say: kept, status: o.status, steps: o.steps, ms: o.ms, usedModel: o.usedModel, app: app), at: 0)
        if history.count > 500 { history.removeLast(history.count - 500) }
        store.save("history", history)
        overlay.rest()
        if o.aloud || o.voice != nil { speak(o.voice ?? o.say, by: o.usedModel ? tongue : .en) }
        let left = Turns.left(waiting, o.status, chain: chain, corrected: instead); waiting = left.waits; late += left.lost
        past = (goal, o, mending, Date())
        if let m = fixing, instead, let i = waiting.firstIndex(where: { $0.goal == m.goal }) { waiting[i].fix = Slips.fix(goal, steps: o.steps, granted: o.granted, over: isOver(o), exact: m.exact, before: mending) }
        fixing = nil; instead = false
        if let place { after(place) }                       // last, so that a "stop" in it has the last word
        if woken { endAfter = o.status != .ask }            // it asked something back, and nobody holds a key. With the answer done, the microphone closes after all
        if waiting.isEmpty { if !speaking { finishPush() }; if open { names() } } else { next() }
    }
    /// The key was let go, and everything said has been dealt with: the microphone closes.
    private func finishPush() {
        func free() -> Bool { endAfter && !settling && job == nil && !busy && !speaking && turn == nil }
        if free(), !heard.isEmpty { commit() }
        if free() { let l = !yours && line == ui("Listening") ? "" : line, t = took, u = undoable; hangUp(keep: true); undoable = u; line = l; took = t; shownAt = Date() }
    }
    /// An answer is spoken to its end before the next thing begins.
    private func next() {
        guard !waiting.isEmpty, job == nil, !speaking, !pen else { return }          // a question of a job must not hear what is dictated with the key
        guard let i = turn else { return finishPush() }
        let resume = !waiting[i].alone && waiting[i].after == nil && waiting[i].fix == nil && pilot.continuesPlan(waiting[i].goal)
        if !resume, waiting[i].of == nil, let r = services.routine(for: waiting[i].goal) { let due = waiting[i].alone; waiting.replaceSubrange(i...i, with: steps(of: r, due: due)); return next() }
        let n = waiting.remove(at: i)
        begin(n.goal, quick: false, of: n.of, after: n.after, fix: n.fix, more: n.fix?.isOne == true, alone: n.alone)
    }
    /// The one whose turn it is. What is due by itself waits until nobody dictates or speaks.
    private var turn: Int? { Turns.next(waiting, writing: dictating || !heard.isEmpty) }
    @ObservationIgnored private var unasked = false              // the job that runs began by itself, so what is dictated meanwhile still goes where it was said
    private func steps(of r: Routine, due: Bool = false) -> [Next] { runs += 1; return r.goals.map { Next(goal: $0, of: runs, due: due) } }

    func awayFromKeyboard() {
        // Locking an idle Mac pauses the checks. It does not withdraw an
        // earlier request for a follow-up when the owner is back.
        if job != nil || speaking || dictating || phase == .holding { interrupt(cancelActions: false) }
    }

    func stop() { interrupt(cancelActions: true) }

    private func interrupt(cancelActions: Bool) {
        for w in watches where (cancelActions ? w.canAct : w.presses) { remove(w) }
        for n in waiting { n.after?.drop() }
        late += Turns.lost(waiting); waiting = []; beginning.clear(); pilot.forgetOpenedApp(); instead = false; fixing = nil; chain = nil; dictating = false; written = [:]; book += 1; sheet += 1; heard = ""; tried = ""; aiming = nil; if open { ears.cut() }
        if pen { hangUp() }
        halting = job != nil; voice.hush(); pilot.stopRolling(); pilot.halt(); pilot.dropChoice()
        if phase == .holding { reply(false) }
        if job == nil { overlay.clear(); put(open ? ui("Stopped") : "") } else { line = ui("Stopping"); yours = false }
    }

    func register(_ w: Watch) {
        // The worker emits its event asynchronously. Stop can run before
        // delivery even after the worker has checked the available space.
        if w.cancelled || (w.canAct && (halting || pilot.halted || locked)) { w.drop(); return }
        for o in watches where o.same(as: w) { remove(o) }
        watches.append(w)
    }

    private func on(_ e: Pilot.Event) {
        switch e {
        case .began: if trial?.began == nil { trial?.began = Date() }
        case .thinking: if phase == .working { sub = guest.map { "Thinking, for \($0)" } ?? "Thinking" }
        case .step(let what, let ok, _): if ok { line = what; sub = guest.map { "For \($0)" } ?? ""; yours = false; shownAt = Date(); took = "" }
        case .touch(let r, let amber): overlay.touch(r, amber: amber)
        case .mark(let r, let name): overlay.mark(r, name)
        case .unmark: overlay.unmark()
        case .numbers(let all): overlay.numbers(all)
        case .grid(let cells): overlay.grid(cells)
        case .said(let s):
            guard phase == .working, !halting, guest == nil, fixing == nil else { return }
            streamed += (streamed.isEmpty ? "" : " ") + s; line = streamed; sub = ""; yours = false; shownAt = Date(); speak(s, by: tongue)
        case .watch(let w): register(w)
        case .drop(let w): remove(w)
        case .unwatch: for w in watches { w.drop() }; watches = []; waiting.removeAll { $0.after != nil }
        case .released: overlay.release()
        case .hold, .repair: break
        }
    }

    // MARK: asking

    @ObservationIgnored private var admission: UUID?
    private func ask(_ step: String, caption: String? = nil, admissionPrompt: Bool = false) async -> Bool {
        if halting { return false }
        // An approval takes ownership of the next press even when a quick
        // selection asks before it would have been promoted on the timer.
        if trying { trial?.shown = true; trying = false }
        if endAfter { settling = false }
        let german = tongue == .de
        let body = german ? caption ?? step : step
        let what = guest.map { german ? "Für \($0): \(body)" : "For \($0): \(body)" } ?? body
        let more = german ? " Auf dem Bildschirm steht noch mehr." : " There is more on the screen."
        questionID = UUID(); wants = step
        if admissionPrompt { admission = questionID }
        AccessibilityNotification.Announcement((german ? "TerpPilot fragt: " : "TerpPilot asks: ") + (what.count > 300 ? what.cut(300) + more : what)).post()
        phase = .holding; question = what; line = ui("Should I do this?"); sub = answerHint; yours = false
        heard = ""; ears.cut(question: true)            // a yes from before the question does not count
        NSSound(named: "Pop")?.play()
        if open && !quiet && prefs.speaks && !NSWorkspace.shared.isVoiceOverEnabled {
            let spoken = what.count > 240 ? what.flat.cut(200) + more : what.flat + "."
            speak(spoken + (german ? " Soll ich das tun?" : " Should I?"), by: german ? .de : .en)
        }
        // Start the click-entry delay only once setup (including cold NSSound init) has finished and the prompt is ready to render.
        askedAt = .now
        return await withCheckedContinuation { answer = $0 }
    }
    /// The view or menu that started the click owns the answer, even if
    /// the next prompt has exactly the same words. Keep the entry delay too.
    func click(_ yes: Bool, asked: UUID) {
        guard phase == .holding, asked == questionID else { return }
        if !yes || askedAt.duration(to: .now) > .milliseconds(600) { reply(yes) }
    }
    func reply(_ yes: Bool) {
        guard let a = answer else { return }
        // A delayed timer tick must not leave a stale prompt open to a click or a spoken yes.
        let accepted = yes && !approvalExpired
        answerPress = nil; ears.answered(); heard = ""; tried = ""
        answer = nil; question = ""; phase = .working; line = accepted ? "On it" : "Leaving it"; sub = ""
        voice.hush(); a.resume(returning: accepted)
    }

    // MARK: other programs

    /// Opens or closes the way in, as the switch in Settings says.
    private func openGate() {
        gate?.stop(); gate = nil
        if let pending = admission {
            admission = nil
            if phase == .holding, pending == questionID { reply(false) }
        }
        guard prefs.outside else { return }
        let g = OutsideServer(folder: store.folder, house: house())
        if let no = g.start() { tell(no, bad: true, aloud: false); Task { self.prefs.outside = false } } else { gate = g }
    }
    private func house() -> Reception.House {
        let desktop = desktop, book = Reception.Book(store)
        return Reception.House(
            windows: { desktop.windows() },
            look: { n, find in
                guard AXIsProcessTrusted() else { throw Trouble("the user has not allowed TerpPilot to read windows yet") }
                guard let s = try n.map({ try desktop.peek($0) }) ?? desktop.current()?.twin() else { throw Trouble("no window is open in front") }
                return try Reception.shown(s, find: find)
            },
            admit: { [weak self] who in await self?.admit(who) },
            run: { [weak self] goal, who in await self?.visit(goal, who.name) },
            halt: { [weak self] in await self?.endGuest() },
            waits: { [weak self] in await self?.asksForGuest() },
            shut: { [weak self] in guard let self else { return "TerpPilot is closing" }; return await self.away() },
            tell: { [weak self] what in await self?.passing(what) },
            log: { book.add($0) })
    }
    private func away() -> String? { locked ? "the Mac is locked" : !prefs.ready ? "the user has not set TerpPilot up yet" : nil }
    private func asksForGuest() -> String? { guest != nil && phase == .holding ? question : nil }
    /// Nobody is talking, nothing runs and nothing waits.
    private var idle: Bool { (phase == .asleep || phase == .listening) && job == nil && guest == nil && answer == nil && !trying && !opening && !dictating && !speaking && !settling && waiting.isEmpty && heard.isEmpty && !locked }
    private func passing(_ what: String) { if idle { put(what) } }
    /// May this program come in? Asked once, until TerpPilot is quit. Nothing: the user is busy.
    private func admit(_ who: Caller) async -> Bool? {
        guard idle, prefs.outside else { return nil }
        halting = false
        let file = who.path.isEmpty ? "" : " Its file is \(who.path.cut(200))."
        let allowed = await ask("Let “\(who.name)” read your windows and work in them, until TerpPilot is quit.\(file)", admissionPrompt: true)
        let yes = allowed && admission == questionID && prefs.outside
        admission = nil
        rested(); instead = false; put(yes ? "\(who.name) may use this Mac" : open ? ui("Listening") : "")
        return yes
    }
    /// A goal of another program. It gets nothing of what the user said, is not read out, and is not among the user's own requests.
    private func visit(_ goal: String, _ who: String) async -> Pilot.Outcome? {
        guard idle else { return nil }
        guest = who; chain = nil; pilot.arm(); halting = false; undoable = false; streamed = ""
        phase = .working; since = Date(); line = goal; sub = "For \(who)"; yours = false; took = ""; failed = false
        let pen = writer
        return await withCheckedContinuation { (c: CheckedContinuation<Pilot.Outcome?, Never>) in
            job = Task {
                await pen?.value
                let o = await Task.detached { [pilot] in await pilot.run(goal, armed: true, guest: true) }.value
                brains.done()
                await withCheckedContinuation { d in DispatchQueue.main.async { d.resume() } }          // everything it told on the way has arrived by now
                job = nil; guest = nil; renewIfStale(); rested(); overlay.rest()
                if let o {
                    line = o.status == .stopped ? "Stopped" : o.say.isEmpty ? o.steps.last ?? "Done" : o.say
                    sub = "For \(who)"; yours = false; shownAt = Date(); failed = o.status == .error
                    undoable = o.undo && o.status != .stopped; undoAt = Date()
                }
                instead = false
                if !waiting.isEmpty { next() } else { finishPush() }
                c.resume(returning: o)
            }
        }
    }
    func shutGate() { gate?.stop(); gate = nil }
    /// Only ever ends what another program asked for.
    private func endGuest() {
        guard guest != nil, !halting else { return }
        halting = true; pilot.halt()
        if phase == .holding { reply(false) }
        line = ui("Stopping"); sub = guest.map { "For \($0)" } ?? ""; yours = false
    }
    /// What Claude Code has to be told, once.
    var gateLine: String { "claude mcp add terppilot -- \(Outside.quoted(Bundle.main.executablePath ?? "/Applications/TerpPilot.app/Contents/MacOS/TerpPilot")) --mcp" }
    var gateBook: URL { Reception.Book(store).file }

    // MARK: waiting for something in a window

    private func lookOut() {
        looking = true; lookedAt = Date()
        let all = watches.filter { $0.isDue() }
        if all.isEmpty { looking = false; return }
        Task {
            let news = await Task.detached { all.map { ($0.id, $0.look()) } }.value
            looking = false
            for (id, n) in news where watches.contains(where: { $0.id == id }) {
                switch n {
                case .nothing: break
                case .happened(let t):
                    let w = watches.first { $0.id == id }
                    watches.removeAll { $0.id == id }; NSSound(named: "Glass")?.play(); announce(t)
                    guard let w, !w.cancelled, let goal = w.goal else { break }
                    if locked { late.append("I did not do this, because the Mac was locked: \(goal.cut(80))") } else { waiting.append(Next(goal: goal, after: w)) }          // after what is still to be done
                case .lost(let t): watches.removeAll { $0.id == id }; announce(t + ".")
                }
            }
        }
    }
    func remove(_ w: Watch) { w.drop(); watches.removeAll { $0.id == w.id } }
    func undo() { guard !busy, job == nil else { return }; undoable = false; begin("undo that", quick: false) }

    // MARK: telling

    private func put(_ l: String, _ s: String = "") { line = l; sub = s; yours = false; took = ""; shownAt = Date() }
    private func tell(_ text: String, bad: Bool = false, aloud: Bool = true) { failed = bad; put(text); if aloud { speak(text) } }
    /// Terp's own lines are English, and an English voice reads them. What a brain wrote is in the language of the user.
    private func speak(_ t: String, by who: Tongue = .en) { if prefs.speaks && !quiet { voice.say(t, voice: prefs.voice, who, speed: prefs.voiceSpeed) } }
    func sample(_ id: String, speed: Double? = nil) { voice.hush(); voice.say(tongue.sample, voice: id, tongue, speed: speed ?? prefs.voiceSpeed) }

    /// Every other second: is there something they want to tell or do by themselves?
    private func askKnacks() {
        guard !askingKnacks, prefs.ready, Date().timeIntervalSince(askedKnacks) > 2 else { return }
        askingKnacks = true; askedKnacks = Date()
        Task {
            let all = await Task.detached { [services] in services.dueKnacks() }.value, shown = await Task.detached { [store] in AgendaKnack.shown(store) }.value
            askingKnacks = false
            if plans != shown { plans = shown }
            for d in all {
                switch d {
                case .say(let t): announce(t)
                case .ring(let t): for k in 0..<3 { DispatchQueue.main.asyncAfter(deadline: .now() + Double(k) * 1.1) { NSSound(named: "Glass")?.play() } }; announce(t)
                case .run(let goal): if locked { late.append("I did not do this, because the Mac was locked: \(goal.cut(80))") } else { waiting.append(Next(goal: goal, due: true)) }          // after what is still to be done
                }
            }
        }
    }
    @ObservationIgnored private var askingKnacks = false
    @ObservationIgnored private var askedKnacks = Date.distantPast
    @ObservationIgnored private var late: [String] = []
    private func ring(_ a: Alarm) {
        for k in 0..<3 { DispatchQueue.main.asyncAfter(deadline: .now() + Double(k) * 1.1) { NSSound(named: "Glass")?.play() } }
        let what = a.what.isEmpty ? "Your timer is done" : a.what.hasPrefix("to ") ? "Time \(a.what)" : "Time for \(a.what)"          // "Time to call mom"
        announce(what)
    }
    /// The user is in the middle of a sentence. Speaking now would wipe it away.
    private var talking: Bool { pen || !heard.isEmpty }
    private func announce(_ what: String) { if busy || speaking || locked || talking { late.append(what) } else { put(what); speak(what) } }          // after the question, or the job

    // MARK: from the window

    func forget(_ note: String) { services.remove(note: note) }
    func look(at s: Shut) { services.remove(shut: s) }
    /// Gives what is wrong with it, if anything is.
    func neverLook(at name: String) -> String? { do { try services.shut(name); return nil } catch { return "\(error)".capital + "." } }
    func remove(_ r: Routine) { services.remove(routine: r.id) }
    func remove(_ a: Alarm) { services.remove(alarm: a.id) }
    func remove(_ p: Planned) {
        do { try AgendaKnack.cancel(p.id, store) } catch { tell("\(error)".capital + ".", bad: true, aloud: false) }
        plans = AgendaKnack.shown(store)
    }
    func keep(_ r: Routine) { services.put(r) }
    func run(_ r: Routine) { guard !busy, job == nil else { return }; if waiting.isEmpty { voice.hush(); put(r.name.capital) }; waiting += steps(of: r); next() }          // after what is still to be done
    /// The files are changed already. This is what the app still has of it.
    private func forgot(_ since: Date?) {
        history = store.load("history", []); talk = []; written = [:]; stale = true; renewIfStale()
        helpers.forget(since: since)
    }
    /// One of them. What a brain still remembers of it goes, too.
    func remove(_ r: Record) { history.removeAll { $0.id == r.id }; store.save("history", history); talk = []; stale = true; renewIfStale() }
    func save(_ r: Record) {
        do { NSWorkspace.shared.activateFileViewerSelecting([try r.save(in: FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Downloads"))]) } catch { tell("\(error)".capital + ".", bad: true, aloud: false) }
    }
    func clearHistory() { history = []; talk = []; brains.reset(); store.save("history", history) }
    func renew() { brains.reset() }
    /// TerpPilot ends, and whatever it started with it.
    func quit() { helpers.close(); brains.reset() }
    func test() async -> String? {
        let server = prefs.serverAddress + prefs.serverModel
        do {
            let sees = try await brains.test()
            if let sees, prefs.brain == .server, server == prefs.serverAddress + prefs.serverModel, prefs.serverSees != sees { prefs.serverSees = sees }          // tried, not guessed
            return nil
        } catch { return (error as? Down)?.description ?? "That did not work." }
    }

    #if DEBUG
    /// For pictures of every state, without a microphone or a job.
    /// Listens without a microphone: `demoHear` brings the words instead. From there on everything is real.
    func demo() { prefs.ready = true; prefs.speaks = false; open = true; phase = .listening; ticker = Timer.scheduledTimer(withTimeInterval: 0.05, repeats: true) { [weak self] _ in MainActor.assumeIsolated { self?.tick() } } }
    func demoHear(_ t: String) { ears.levels.pretend(); hear(t) }
    func demoTalkDown(at time: Double) { keyDown(at: time) }
    func demoTalkUp(at time: Double) { keyUp(at: time) }
    var hasTalkPressForTest: Bool { isDown || pushing || settling || endAfter }
    func agePromptForTest() { askedAt = askedAt.advanced(by: .seconds(-181)) }
    func pretendAsk(_ q: String, caption: String? = nil) async -> Bool { await ask(q, caption: caption) }
    func pretend(_ p: Phase, open o: Bool = true, _ l: String, sub s: String = "", yours y: Bool = false, took t: String = "", question q: String = "", history h: [Record]? = nil, routines r: [Routine]? = nil, notes n: [String]? = nil, privates v: [Shut]? = nil, alarms a: [Alarm]? = nil, undo: Bool = false, watches w: [Watch] = [], plans p2: [Planned]? = nil) {
        ticker?.invalidate(); open = o; if y { ears.levels.pretend() }; phase = p; line = l; sub = s; yours = y; took = t; question = q; since = Date(); undoable = undo; watches = w
        if let h { history = h }; if let r { routines = r }; if let n { notes = n }; if let v { privates = v }; if let a { alarms = a }; if let p2 { plans = p2 }
    }
    #endif
}

/// The brains the settings ask for, kept warm between jobs.
final class Brains: @unchecked Sendable {
    private let lock = NSLock()
    private var prefs = Preferences(), plans: Brain?, thinks: Brain?, webs: Brain?

    func use(_ p: Preferences) {
        let old = lock.withLock { change(p) }
        old.forEach { $0.close() }
    }
    private func change(_ p: Preferences) -> [Brain] {
        let same = p.brain == prefs.brain && p.chatgptModel == prefs.chatgptModel && p.claudeModel == prefs.claudeModel && p.thinkerModel == prefs.thinkerModel && p.geminiModel == prefs.geminiModel && p.geminiThinker == prefs.geminiThinker && p.serverAddress == prefs.serverAddress && p.serverModel == prefs.serverModel && p.serverSees == prefs.serverSees && p.serverThinks == prefs.serverThinks
        prefs = p
        return same ? [] : drop()
    }
    private func drop() -> [Brain] { count += 1; let all = [plans, thinks, webs].compactMap { $0 }; plans = nil; thinks = nil; webs = nil; return all }
    func reset() { lock.withLock { drop() }.forEach { $0.close() } }
    /// The job is over. Antigravity would keep what was said, so that conversation ends now and is deleted; the others keep nothing.
    func done() { lock.withLock { [plans, thinks, webs].compactMap { $0 as? AntigravityBrain } }.forEach { $0.fresh() } }
    private var count = 0

    private func make(_ p: Preferences, _ thinking: Bool, web: Bool, rules own: String? = nil) throws -> Brain {
        let rules = own ?? (thinking ? Prompts.thinker : Prompts.planner), once = own != nil
        if let no = p.brain.missing { throw Down(no) }
        switch p.brain {
        case .apple: return AppleBrain(plans: !thinking)
        case .chatgpt: return CodexBrain(model: p.chatgptModel.isEmpty ? nil : p.chatgptModel, rules: rules, web: web)
        case .claude: return ClaudeBrain(model: thinking ? p.thinkerModel : p.claudeModel, rules: rules, web: web, once: once)
        case .antigravity: return AntigravityBrain(model: thinking ? p.geminiThinker : p.geminiModel, rules: rules, web: web, once: once)
        case .anthropic:
            let key = Keychain.get("anthropic")
            guard !key.isEmpty else { throw Down("Add your Anthropic key in Settings first.") }
            return WebBrain(maker: .anthropic, address: "https://api.anthropic.com", key: key, model: thinking ? p.thinkerModel : p.claudeModel, rules: rules, web: web)
        case .server:
            guard !p.serverModel.isEmpty else { throw Down("Name the model in Settings first.") }
            return WebBrain(maker: .openai, address: p.serverAddress, key: Keychain.get(Keychain.server(p.serverAddress)), model: p.serverModel, rules: rules, sees: p.serverSees, steps: !thinking, thinks: thinking || p.serverThinks)
        }
    }
    /// Made outside of the lock: the Keychain may ask the user something first.
    private func get(_ slot: ReferenceWritableKeyPath<Brains, Brain?>, _ thinking: Bool, web: Bool) throws -> Brain {
        while true {
            let (have, p, n) = lock.withLock { (self[keyPath: slot], prefs, count) }
            if let have { return have }
            let made = try make(p, thinking, web: web)
            let got = lock.withLock { () -> Brain? in
                if count != n { return nil }                 // the settings changed meanwhile
                if self[keyPath: slot] == nil { self[keyPath: slot] = made }
                return self[keyPath: slot]
            }
            if let got { return got }
        }
    }
    func planner() async throws -> Brain { try get(\.plans, false, web: false) }
    /// One of its own for a helper, so that it and the user's next request never wait for each other. `who`: the assistant they named.
    func helper(_ who: String?, web may: Bool) throws -> Helpers.Mind {
        var p = lock.withLock { prefs }
        switch who {
        case "claude": if p.brain != .anthropic { p.brain = .claude }
        case "chatgpt": p.brain = .chatgpt
        case "gemini": p.brain = .antigravity
        default: break
        }
        let web = may && p.brain.searches
        return Helpers.Mind(try make(p, true, web: web, rules: Helpers.rules(web: web)), web: web)
    }
    func thinker(web: Bool) async throws -> Brain { try get(web ? \.webs : \.thinks, true, web: web) }
    /// The first answer takes longest, so what can be done before is done when a call opens.
    @discardableResult func warm() -> Task<Void, Never> { Task.detached { [self] in try? await planner().warm() } }
    /// Whoever writes the steps, if they are the user's own machine and ready.
    var near: Brain? { lock.withLock { plans.flatMap { $0.near ? $0 : nil } } }
    /// Does it answer? And for a server of the user's own: can it see? Nothing if that is not in question.
    func test() async throws -> Bool? {
        var p = lock.withLock { prefs }
        p.serverSees = true
        let b = try make(p, true, web: false)          // one of its own, so that a running job is not disturbed
        defer { b.close() }
        let from = Date(), late = Task { try await Task.sleep(for: .seconds(60)); b.close() }
        defer { late.cancel() }
        let a: String
        do { a = try await b.ask("Reply with the word ready only.", picture: nil) { _ in } } catch { if Date().timeIntervalSince(from) > 59 { throw Down("It did not answer within a minute.") }; throw error }
        if a.isEmpty { throw Down("It answered with nothing.") }
        guard p.brain == .server, let red = Eyes.plain(red: 0.9, green: 0.05, blue: 0.05) else { return nil }
        b.fresh()
        let c = try? await b.ask("What colour is this picture? Answer with one word.", picture: red) { _ in }
        return c?.lowercased().contains("red") ?? false
    }
}
