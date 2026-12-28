import AppKit
import ApplicationServices
import CoreMedia
import SwiftUI
import TerpCore

extension BrainKind {
    /// AppleBrain's fixed schema cannot request tools or guides and consume their results.
    /// This is independent of other agents asking TerpPilot to do something.
    var supportsLocalTools: Bool { self != .apple }
}

/// A file describes candidates only. Even a reload of identical entries
/// invalidates every button and confirmation from the previous list.
struct MCPSession {
    private(set) var revision = UUID()
    private(set) var servers: [MCPServerConfig]

    init(_ configs: [MCPServerConfig] = []) {
        servers = configs.map { var server = $0; server.enabled = false; return server }
    }

    mutating func retire() { self = MCPSession(servers) }

    mutating func change(_ server: MCPServerConfig, from revision: UUID, enabled: Bool) -> Bool {
        guard self.revision == revision, server.enabled != enabled,
              let i = servers.firstIndex(of: server) else { return false }
        servers[i].enabled = enabled
        self.revision = UUID()
        return true
    }
}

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
    private var macSpeaking = false
    private var liveSpeaking = false
    var speaking: Bool { macSpeaking || liveSpeaking }
    private(set) var muted = false
    private(set) var quiet = false
    private(set) var dictating = false {
        didSet {
            if dictating {
                ears.trackField { [desktop] start in
                    guard let pid = NSWorkspace.shared.frontmostApplication?.processIdentifier, pid != getpid(),
                          let number = desktop.frontNumber(pid), let s = desktop.current(), !s.isClosed else { return nil }
                    let field = Dictation.Focus(s, at: start)
                    guard NSWorkspace.shared.frontmostApplication?.processIdentifier == pid,
                          desktop.frontNumber(pid) == number else { return nil }
                    return (s.key, field)
                }
            }
            else { ears.trackField(nil) }
        }
    }
    private(set) var failed = false
    typealias Next = Turn
    private(set) var waiting: [Next] = []
    private var replyOwner: Next.Reply { Next.Reply(voice.replyID, enabled: prefs.speaks && !quiet) }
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
    enum Guides: Equatable { case off, loading(UUID), empty, ready(Int) }
    private(set) var guides = Guides.off
    private(set) var mcpSession = MCPSession()
    enum MCPFile { case unread, missing, invalid, loaded }
    private(set) var mcpFile = MCPFile.unread
    private(set) var mcpStatus: [String: String] = [:]
    var prefs: Preferences {
        didSet {
            guard prefs != oldValue else { return }
            // A setup draft changes labels immediately. Cancel restores them
            // through this same setter without changing the live speech engine.
            if prefs.language != oldValue.language { InterfaceLanguage.shared.language = prefs.language }
            guard setupOriginal == nil else { return }
            if oldValue.brain.supportsLocalTools && !prefs.brain.supportsLocalTools { retireMCP() }
            if !prefs.sameBrain(as: oldValue) || !prefs.ready { disableSkills() }
            let saved = settingsStore.save("settings", prefs)
            applied(oldValue)
            if !saved {
                tell(ui("Settings changed for this session only. Check the saved file and reopen TerpPilot.",
                        "Les réglages ont changé pour cette session seulement. Vérifiez le fichier et rouvrez TerpPilot."), bad: true, aloud: false)
            }
        }
    }
    private(set) var shortcut: String?             // the one macOS actually registered
    var shortcutTaken: Bool { !Shortcut.choices.indices.contains(prefs.shortcut) || shortcut != Shortcut.choices[prefs.shortcut].name }
    let permits = Permits(), overlay = Overlay()
    var levels: Levels { ears.levels }
    private var tongue: Tongue { prefs.language }
    /// Only fixed interface copy. Keep transcripts, model answers and the user's labels as they are.
    func ui(_ phrase: String) -> String { GermanText.localize(phrase, language: tongue) }
    func ui(_ phrase: String, _ french: String) -> String { tongue == .fr ? french : ui(phrase) }
    /// Open the main window, on this page.
    var show: (String) -> Void = { _ in }

    var live: Bool { phase != .asleep && phase != .opening && open }
    var busy: Bool { phase == .working || phase == .holding }
    private(set) var open = false                                // the microphone is on
    private(set) var awaits = false                              // it is on, but only for "Hey Terp"
    var mood: Mark.Mood { phase == .holding ? .ask : phase == .working ? .working : failed ? .broken : open && !muted ? .on : .off }
    private(set) var penShortcutIndex: Int?
    var penTaken: Bool {
        if let wanted = prefs.penShortcut {
            return !Shortcut.pens.indices.contains(wanted) || penShortcutIndex != wanted
        }
        return penName.isEmpty
    }
    func retryShortcut() {
        // Reclaim the same key on Retry or after returning to this session.
        // Keep the release for a genuine push-to-talk or approval press.
        guard !locked, !isDown else { pendingRetry = true; return }
        pendingRetry = false
        let refreshHint = phase == .holding && sub == answerHint
        shortcut = key.use(prefs.shortcut, refresh: true)
        if refreshHint { sub = answerHint }
    }
    func retryDictation() {
        guard !locked, !pen, !penPress.down else { pendingPenRetry = true; return }
        pendingPenRetry = false
        if let bound = penKey.usePen(prefs.penShortcut, refresh: true) {
            penShortcutIndex = bound.index
            penName = bound.name
        } else {
            penShortcutIndex = nil
            penName = ""
        }
    }

    private func clearPen() {
        penCheck?.cancel(); penCheck = nil
        penPress.discard()
        pen = false; penDone = false; penOpenedMic = false; marked = nil; checkingPen = nil
        if pendingPenRetry && !locked { retryDictation() }
    }

    private func suspendKey(_ reason: TalkKeyState.Interruption) {
        talkKey.suspend(reason)
        penPress.suspend(reason)
        key.discardEvents()
        penKey.discardEvents()
        // A writer may still be waiting after its microphone has closed.
        sheet += 1; written = [:]
        waker.close()
        awayFromKeyboard()
        hangUp()
    }

    private func resumeKey(_ reason: TalkKeyState.Interruption) {
        let talkBack = talkKey.resume(reason)
        let penBack = penPress.resume(reason)
        guard talkBack || penBack else { return }
        key.discardEvents()
        penKey.discardEvents()
        if talkBack { retryShortcut() }
        if penBack { retryDictation() }
    }

    // MARK: parts

    @ObservationIgnored let store: Store
    @ObservationIgnored private let settingsStore: Store
    @ObservationIgnored let services: MacServices
    @ObservationIgnored private var skillScan: Task<Void, Never>?
    @ObservationIgnored private var skillQuestion: UUID?
    @ObservationIgnored private let mcpHub = MCPHub()
    private var mcpDialog: NSAlert?
    @ObservationIgnored private var mcpQuestion: UUID?
    @ObservationIgnored private let ears = Ears()
    @ObservationIgnored private let voice = Voice()
    @ObservationIgnored private var spokenText = ""                // what Terp is saying, so its echo is not taken for a command
    @ObservationIgnored private let waker = Waker()
    @ObservationIgnored private var talkKey = TalkKeyState()
    @ObservationIgnored private var penPress = TalkKeyState()
    @ObservationIgnored private var pendingPenRetry = false
    @ObservationIgnored private var woken = false                // this call began with the phrase
    @ObservationIgnored private var jobVoice: UUID?
    // Only the final receipt can outlive a live call closed for approval.
    @ObservationIgnored private var approvalVoice: UUID?
    @ObservationIgnored private let desktop: MacDesktop
    @ObservationIgnored private let pilot: Pilot
    @ObservationIgnored private let key = Shortcut()
    @ObservationIgnored private let penKey = Shortcut(2)
    @ObservationIgnored private let helpers: Helpers
    @ObservationIgnored private var brains = Brains()
    @ObservationIgnored private var talk: [String] = [] { didSet { if talk.isEmpty { past = nil; discardCount(); pilot.forgetPlan() } } }
    @ObservationIgnored private var asked = ""                   // the last request the user gave. Only that one is corrected by "no, make that four"
    @ObservationIgnored private var doing = ""                   // what the job now is about
    @ObservationIgnored private var fixing: Slips.Merged?        // what the job is stopped for
    @ObservationIgnored private var past: (goal: String, out: Pilot.Outcome, fix: Slips.Fix?, at: Date, speech: UUID?)?
    @ObservationIgnored private var mending: Slips.Fix?          // what the job now was told about the one before
    @ObservationIgnored private var beginning = Words.Beginning()
    // A longer request must settle before it can interrupt. Its owner stays
    // the same through withdrawals and revisions, even if another job starts.
    private struct PendingStop {
        let origin: Ears.Receipt
        let job: Task<Void, Never>?
        var stale = false
        var playback: String?
    }
    @ObservationIgnored private var pendingStop: PendingStop?
    // A provisional Stop halts work immediately. Keep Apple's whole utterance
    // until the pause: cutting at "Cancel" would turn its object into a command.
    @ObservationIgnored private var stoppedPrefix: (words: Ears.Receipt, scrolling: Bool)?
    @ObservationIgnored private var receipt: Ears.Receipt? {
        didSet {
            if receipt?.age != stoppedPrefix?.words.age { stoppedPrefix = nil }
            if let pendingStop, receipt?.revises(pendingStop.origin) != true { self.pendingStop = nil }
        }
    }
    private var heard: String { receipt?.text ?? "" }
    @ObservationIgnored private var changedAt = Date()
    @ObservationIgnored private var tried = ""
    @ObservationIgnored private var deaf = Date.distantPast
    @ObservationIgnored private var answer: CheckedContinuation<Bool, Never>?
    @ObservationIgnored private var jobBegan: Ears.CapturePoint?
    // A job drains before the next one starts. Keep this through job = nil
    // until finish has recorded the result, even if the user switches back.
    @ObservationIgnored private var jobBrainChanged = false
    @ObservationIgnored private var job: Task<Void, Never>? {
        didSet {
            jobBegan = job == nil ? nil : ears.capturePoint
            if job != nil { approvalVoice = nil; jobBrainChanged = false }
        }
    }
    @ObservationIgnored private var ticker: Timer?
    @ObservationIgnored private var pendingRetry = false
    @ObservationIgnored private var pushing = false
    @ObservationIgnored private var answerPress: Ears.AnswerPress?
    private var buttonRequired = false
    var answerHint: String {
        if buttonRequired { return ui("Click Yes to approve") }
        guard open, !muted else { return ui("Use the buttons to answer") }
        if endAfter, ears.needsAnswerHold {
            guard let shortcut else { return ui("Use the buttons to answer") }
            return GermanText.answerHint(language: tongue, holding: shortcut)
        }
        return GermanText.answerHint(language: tongue)
    }
    @ObservationIgnored private var escaped = Date.distantPast
    private var isDown: Bool { talkKey.down }
    @ObservationIgnored private var opening = false
    @ObservationIgnored private var lastWord = Date()
    @ObservationIgnored private var shownAt = Date()
    @ObservationIgnored private var endAfter = false
    @ObservationIgnored private var settling = false             // the key was let go just now, and the last word may still be on its way
    @ObservationIgnored private var endingDictation: Int?         // only the end-of-call drain may take this round's final words
    @ObservationIgnored private var aiming: (onset: Ears.Observation, canEdit: Bool)?   // destination and finality of this phrase
    @ObservationIgnored private var round = 0                    // which opening of the microphone this is
    @ObservationIgnored private var trying = false               // a short command runs while the sentence may still go on
    @ObservationIgnored private var trial: (goal: String, place: CMTime, began: Date?, shown: Bool)?          // that command. Once it is known and takes longer, it is shown like any other job
    @ObservationIgnored private var undoAt = Date()
    @ObservationIgnored private var chain: Int?                  // the run of a routine that the job now belongs to
    @ObservationIgnored private var runs = 0
    @ObservationIgnored private var book = 0                     // which dictation this is. "Scratch that" is only for this one
    @ObservationIgnored private var writePermit = Locked(wrappedValue: true)
    @ObservationIgnored private var sheet = 0 {                 // Stop ends pending writes. Done does not.
        didSet {
            writePermit.wrappedValue = false
            writePermit = Locked(wrappedValue: true)
        }
    }
    @ObservationIgnored private var halting = false
    private let overlayEpoch = Locked(wrappedValue: UInt64(0))
    @ObservationIgnored private var instead = false              // the no came with something else to do
    @ObservationIgnored private var askedAt = ContinuousClock.now
    private var approvalExpired: Bool { askedAt.duration(to: .now) >= .seconds(180) }
    @ObservationIgnored private var wants = ""                   // the question without "For Claude: " in front, to compare a yes with
    @ObservationIgnored private var writer: (task: Task<Void, Never>, sheet: Int, id: UUID)?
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
        let settings = store.editor()
        settingsStore = settings
        let services = MacServices(store: store), desktop = MacDesktop(only: only, closed: services.closed), brains = brains
        self.services = services; self.desktop = desktop
        prefs = settings.load("settings", Preferences()); history = store.load("history", [])
        alarms = services.alarms; notes = services.notes; routines = services.routines; privates = services.closed.all
        services.app = { [weak desktop] in desktop?.named($0) }
        pilot = Pilot(desktop: desktop, services: services, planner: { try await brains.planner() }, thinker: { try await brains.thinker(web: $0) })
        helpers = Helpers(store: store) { try brains.helper($0, web: $1) }
        InterfaceLanguage.shared.language = prefs.language
        brains.use(prefs); speakIn(prefs.language); ears.setVocabulary(prefs.vocabulary)
        helped = helpers.all
        helpers.changed = { [weak self] _ in Task { @MainActor in if let self { self.helped = self.helpers.all } } }
        helpers.completed = { [weak self, voice = self.voice] completion in
            let captured = voice.replyID
            Task { @MainActor in self?.announce(completion.words, from: captured, helper: completion) }
        }
        services.stopped = { [weak pilot] in pilot?.halted ?? true }
        services.keep = { [weak pilot] in pilot?.keep($0) }
        services.erased = { [weak self, weak pilot] scope in
            if scope == .all { pilot?.dropPast() }
            DispatchQueue.main.async { MainActor.assumeIsolated { self?.forgot(scope) } }          // before the job counts as over, and is written down
        }
        services.changed = { [weak self] in Task { @MainActor in self?.refresh() } }
        // Preserve FIFO for job events. A queued outline belongs to the Space where it was emitted.
        pilot.emit = { [weak self, overlayEpoch] e in
            let epoch = overlayEpoch.wrappedValue
            DispatchQueue.main.async { MainActor.assumeIsolated { self?.on(e, epoch: epoch) } }
        }
        pilot.mcp = mcpHub
        mcpHub.onChange = { [weak self] in
            Task { @MainActor in
                guard let self else { return }
                self.mcpStatus = self.mcpHub.status()
            }
        }
        pilot.approve = { [weak self] what in
            await self?.approveAction(what) ?? false
        }
        pilot.creationJournal = CreationJournal(store: store)
        pilot.reviewCreation = { [weak self] question in await self?.reviewEarlierCreation(question) ?? false }
        pilot.room = { [weak self] w in await MainActor.run { self.map { $0.watches.count < 12 || $0.watches.contains { $0.same(as: w) } } ?? false } }
        ears.heard = { [weak self, weak ears = self.ears] text, age in
            guard let current = ears?.latest, current.age == age, current.text == text else { return }
            Task { @MainActor in self?.hear(current) }
        }
        ears.serverHeard = { [weak self] phrase, age in self?.receive(phrase, age: age) }
        ears.broke = { [weak self] why in self?.hangUp(); self?.speechFailure(why) }
        ears.onServerNotice = { [weak self] note, age in
            Task { @MainActor in
                guard let self, self.ears.age == age else { return }
                self.beginning.discardBefore(age)
                if self.receipt?.age != age { self.receipt = nil; self.tried = "" }
                if self.phase == .holding { self.sub = self.ui("I couldn't hear that. Use the buttons to answer."); return }
                self.put(GermanText.speechNotice(note, language: self.tongue).text)
            }
        }
        ears.voiceProcessing = prefs.voiceProcessing
        applySpeechServer()
        voice.changed = { [weak self] on in self?.sounding(on) }
        voice.queuedText = { [weak self] words in
            guard let self else { return }
            spokenText = String((spokenText + " " + words).suffix(4000))
        }
        waker.changed = { [weak self] on in self?.awaits = on }
        waker.news = { [weak self] e in self?.wake(e) }
        key.down = { [weak self] time in self?.keyDown(at: time) }
        key.up = { [weak self] time in self?.keyUp(at: time) }
        penKey.down = { [weak self] time in self?.penDown(at: time) }
        penKey.up = { [weak self] time in self?.penUp(at: time) }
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
        workspace.addObserver(forName: NSWorkspace.didActivateApplicationNotification, object: nil, queue: .main) { [weak self] _ in
            MainActor.assumeIsolated {
                if self?.hintFocus != nil { self?.names() }
                if let p = self?.pilot { p.forgetPlan(); Task.detached { p.lookAgain() } }
            }
        }
        workspace.addObserver(forName: NSWorkspace.activeSpaceDidChangeNotification, object: nil, queue: .main) { [weak self] _ in
            MainActor.assumeIsolated {
                guard let self else { return }
                self.overlayEpoch.wrappedValue &+= 1
                self.overlay.clear()
                self.pilot.forgetPlan(); self.pilot.dropChoice()
            }
        }
        NotificationCenter.default.addObserver(forName: NSApplication.didBecomeActiveNotification, object: nil, queue: .main) { [weak self] _ in MainActor.assumeIsolated { self?.permits.look(); self?.listenForEscape() } }
        retryShortcut(); retryDictation()
        pilot.sight = { [weak self] s in
            let (keep, language) = await MainActor.run { (self?.prefs.pictures == true, self?.tongue ?? .en) }
            return await Camera.of(s, keep: keep, language: language, hidden: { self?.desktop.hidden() ?? [] }, closed: self?.services.closed)
        }
        openGate()
        if CGPreflightScreenCaptureAccess() { Task.detached(priority: .utility) { [language = tongue] in Eyes.warm(language: language) } }
        warmSpeech()
        // Escape twice ends everything, in whichever app the mouse is being moved. The Escape that Terp presses in a game does not count.
        let twice: (NSEvent) -> Void = { [weak self] e in
            guard e.keyCode == 53, !e.isARepeat, e.cgEvent?.getIntegerValueField(.eventSourceUserData) != Fingers.mark else { return }
            MainActor.assumeIsolated { self?.escape(at: Date()) }
        }
        self.twice = twice; listenForEscape()
        NSEvent.addLocalMonitorForEvents(matching: .keyDown) { twice($0); return $0 }          // in Terp's own windows
    }

    private var canStop: Bool {
        liveMic != nil || overlay.readout != nil || job != nil || pilot.rolling || speaking || pen || dictating || writer?.sheet == sheet || phase == .holding || mcpDialog != nil ||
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
        if (liveMic != nil || approvalVoice != nil) && (prefs.liveVoice != old.liveVoice || prefs.speaks != old.speaks || !prefs.sameBrain(as: old)
            || prefs.speechServer.enabled || prefs.speechServer.ttsEnabled) { hangUp() }
        // A pending prompt can become stricter, never looser. A yes may
        // already be waiting for a pause when the switch changes.
        if phase == .holding, prefs.buttonApprovals, !old.buttonApprovals {
            buttonRequired = true; sub = answerHint
        }
        // What was said to one brain is not passed on to another.
        if job != nil, !prefs.sameBrain(as: old) { jobBrainChanged = true }
        if prefs.brain != old.brain || prefs.serverAddress != old.serverAddress { talk = [] }
        if old.speaks && !prefs.speaks { stopReading() }          // also in the middle of a sentence
        if prefs.shortcut != old.shortcut { retryShortcut() }
        if prefs.penShortcut != old.penShortcut { retryDictation() }
        if prefs.language != old.language || prefs.speechServer != old.speechServer { warmSpeech() }
        if prefs.voiceProcessing != old.voiceProcessing { ears.voiceProcessing = prefs.voiceProcessing }
        if prefs.speechServer != old.speechServer { applySpeechServer() }
        overlay.pointer = prefs.pointer; overlay.recorded = prefs.recorded; DiagramWindow.shared.recorded = prefs.recorded
        brains.use(prefs)
        if prefs.outside != old.outside { openGate() }
        if prefs.vocabulary != old.vocabulary { ears.setVocabulary(prefs.vocabulary) }
        if prefs.language != old.language {
            // A delayed click or transcript must not answer a question asked in another language.
            if phase == .holding { reply(false) }
            hangUp(); speakIn(prefs.language)
        }
    }
    private func warmSpeech() {
        guard prefs.ready, !prefs.speechServer.enabled else { return }
        let language = prefs.language
        Task.detached(priority: .utility) { await Ears.warmInstalled(language) }
    }
    private func speakIn(_ t: Tongue) { ears.tongue = t; waker.tongue = t; pilot.tongue = t; services.tongue = t; Task.detached(priority: .utility) { t.warm() } }
    func applySpeechServer() {
        discardHints()
        let config = prefs.speechServer
        let key = config.enabled ? Keychain.get(Keychain.speechServer(config.address)) : ""
        let voiceReady = config.ttsEnabled && (try? SpeechServer.validatedVoiceURL(config.effectiveTTSAddress)) != nil
        let ttsKey = voiceReady ? Keychain.get(Keychain.speechVoice(config.effectiveTTSAddress)) : ""
        if ears.configureSpeechServer(config.transcription, key: key) {
            beginning.clear(); pilot.forgetOpenedApp()
            receipt = nil; tried = ""
            put(ui("Using Apple for the rest of this call. Please repeat any unfinished request.", "Apple est utilisé pour le reste de cet appel. Veuillez répéter toute demande inachevée."))
        }
        voice.configureSpeechServer(config, key: ttsKey)
    }
    var skillsFolder: URL { store.folder.appendingPathComponent("Skills", isDirectory: true) }
    var canLoadSkills: Bool { prefs.ready && idle && !open && !pilot.rolling && prefs.skillDestination != nil }

    func disableSkills() {
        skillScan?.cancel(); skillScan = nil
        pilot.configureSkills(nil, destination: "")
        guides = .off
        if skillQuestion == questionID { reply(false) }
    }

    func reloadSkills() {
        disableSkills()
        guard canLoadSkills, NSApp.isActive, NSApp.keyWindow != nil,
              NSApp.currentEvent?.cgEvent?.getIntegerValueField(.eventSourceUserData) != Fingers.mark,
              let destination = prefs.skillDestination else { return }
        let token = UUID(), folder = skillsFolder
        guides = .loading(token)
        skillScan = Task.detached(priority: .utility) { [weak self] in
            guard !Task.isCancelled else { return }
            let index = SkillIndex(directory: folder)
            guard !Task.isCancelled else { return }
            await self?.attachSkills(index, destination: destination, token: token)
        }
    }

    private func attachSkills(_ index: SkillIndex, destination: String, token: UUID) {
        guard guides == .loading(token) else { return }
        skillScan = nil
        guard canLoadSkills, prefs.skillDestination == destination else { guides = .off; return }
        guard index.count > 0 else { guides = .empty; return }
        pilot.configureSkills(index, destination: destination)
        guides = .ready(index.count)
    }
    private func refresh() {
        if routines != services.routines { discardHints() }
        alarms = services.alarms; notes = services.notes; routines = services.routines
        guard privates != services.closed.all else { return }
        discardHints()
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
        guard !pen, talkKey.press(at: time) else { return }
        pushing = !open && !opening
        if open, endAfter, ears.needsAnswerHold, phase == .holding {
            answerPress = ears.pressForAnswer(when: !settling && !speaking && Date() >= deaf)
            if answerPress == .listening { sub = ui("Listening for your answer…") }
            return
        }
        if open || opening { end() } else { call() }
    }

    /// By the user. What was dictated up to here still counts.
    func end() { endCall { [self] in said($0, spoken: true) } }

    private func endCall(_ submit: @escaping (String) -> Void) {
        if liveMic != nil { return hangUp() }
        if pen { return penUp(at: ProcessInfo.processInfo.systemUptime) }
        guard endingDictation != round else { return }
        // Only an explicit end of dictation drains text. Stop, mute, screen
        // lock and cancelling an approval must still discard pending audio.
        ears.finishCapture()
        guard open, dictating, !busy, !settling, !muted, !locked, !speaking, Date() >= deaf else { return hangUp() }
        // Use the destination at the recognized speech onset, even during
        // warmup. A window selected just before End is never a fallback.
        let mine = round, page = sheet, session = book, age = ears.age
        endingDictation = mine
        settling = true
        Task {
            defer { if endingDictation == mine { endingDictation = nil } }
            guard mine == round else { return }
            guard page == sheet, session == book, dictating, !muted, !locked, ears.age == age else { return hangUp() }
            guard await ears.flush(endStream: true), mine == round else { return }
            defer { hangUp() }
            // Server phrases already consumed by receive() have no receipt.
            // Apple may have finished before its last callback reached MainActor.
            guard page == sheet, session == book, dictating, !busy, !muted, !locked, !speaking, Date() >= deaf,
                  let latest = ears.latest, latest.age == age,
                  let phrase = ears.consumeDictation(latest, tongue: tongue, unchanged: 0, finishing: true) else { return }
            receipt = nil; tried = ""; aiming = phrase.target.map { ($0, phrase.isFinal) }
            submit(phrase.text)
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
        if liveMic != nil { return hangUp() }
        ears.finishCapture()
        endAfter = true
        if !answering, phase == .holding {
            // A quick selection can ask before this first press ends. Its
            // remaining speech must not become the answer to that question.
            receipt = nil; tried = ""; ears.cut(question: true)
            sub = answerHint
            return
        }
        settling = true
        let mine = round, prompt = questionID
        Task {
            // The microphone may still be opening, and the last word may still be on its way.
            while self.opening && mine == self.round { try? await Task.sleep(for: .milliseconds(50)) }
            guard mine == self.round, self.open, prompt == self.questionID else { return }
            guard await self.ears.flush() else { return }
            try? await Task.sleep(for: .milliseconds(380)); guard mine == self.round, self.open else { return }
            for _ in 0..<20 where Date().timeIntervalSince(self.changedAt) < 0.25 { try? await Task.sleep(for: .milliseconds(40)) }
            while self.trying && self.phase != .holding && mine == self.round && prompt == self.questionID { try? await Task.sleep(for: .milliseconds(40)) }
            guard mine == self.round, self.open, prompt == self.questionID else { return }
            self.settling = false
            if !self.speaking { self.commit(finishing: true) }          // also while something runs: then it waits its turn. An answer that is spoken would wipe it away
            self.finishPush()          // the numbers and the ring on the screen stay
        }
    }

    func toggle() { open || opening ? end() : call() }

    @ObservationIgnored private var liveMic: LiveMicrophone?

    private func liveCall() {
        guard permits.mic else { permits.askMic(); return }
        guard !busy, waiting.isEmpty, !pen, !dictating, !speaking, phase != .holding else { discardTalkPress(); return }
        endAfter = false; woken = false; settling = false; failed = false; typing = false
        voice.wakeReplies.clear()
        let mic = LiveMicrophone(), before = waker.close()
        liveMic = mic
        mic.sounding = { [weak self, weak mic] on in
            guard let self, let mic, self.liveMic === mic else { return }
            self.liveSpeaking = on
        }
        opening = true; phase = .opening; round += 1
        let mine = round
        put(ui("Connecting to ChatGPT…", "Connexion à ChatGPT…"))
        Task { [weak self, weak mic] in
            await before?.value
            guard let self, let mic, self.liveMic === mic, self.round == mine, !self.locked else { return }
            mic.connect { [weak self, weak mic] event in
                guard let self, let mic, self.liveMic === mic, self.round == mine, !self.locked else { return }
                switch event {
                case .ready:
                    guard self.opening, !self.busy else { return self.hangUp() }
                    do { try mic.start() } catch {
                        self.hangUp()
                        self.tell(ui("Check your microphone and try again.", "Vérifiez votre microphone et réessayez."), bad: true, aloud: false)
                        return
                    }
                    self.opening = false; self.open = true; self.phase = .listening
                    self.lastWord = Date(); self.put(ui("Listening"), ui("ChatGPT live voice", "Voix en direct de ChatGPT"))
                case .words(let text):
                    guard self.open, !self.muted, self.phase != .holding else { return }
                    switch LiveVoice.hearing(text, tongue: self.tongue, rolling: self.pilot.rolling, speaking: self.speaking) {
                    case .stop: self.stop()
                    case .ignore: break
                    case .request:
                        guard !self.halting else { return }
                        self.said(text, spoken: true)
                    }
                case .ended:
                    self.hangUp()
                    self.tell(ui("ChatGPT voice disconnected. Check your plan and update ChatGPT, or choose Mac voice in Settings.", "La voix ChatGPT s'est déconnectée. Vérifiez votre abonnement et mettez ChatGPT à jour, ou choisissez la voix Mac dans les Réglages."), bad: true, aloud: false)
                }
            }
        }
    }

    func call(allowLive: Bool = true) {
        guard !locked, !open, !opening, checkingPen == nil else { return }
        cancelMCPStart()
        guard prefs.ready else { discardTalkPress(); return show("home") }
        if allowLive && LiveVoice.useLive(enabled: prefs.liveVoice, shortcut: isDown, dictating: pen || dictating,
                                          customSpeech: prefs.speechServer.enabled || prefs.speechServer.ttsEnabled) { return liveCall() }
        opening = true; endAfter = false; woken = false; settling = false; failed = false; typing = false
        voice.wakeReplies.clear()
        // The first recognition context is built while the call is opening.
        if pen { dictating = true }
        round += 1
        let mine = round, start = ears.open(after: waker.close(), answering: phase == .holding)
        if phase == .asleep { phase = .opening; put(ui("One moment", "Un instant")) }
        Task {
            let got = await start.value
            guard mine == round else { return }             // ended or opened again meanwhile
            do {
                try got.get()
                open = true; receipt = nil; tried = ""; lastWord = Date()
                if phase == .opening { phase = .listening }
                if !busy { put(pen ? ui("Dictating") : ui("Listening"), pen ? ui("Let go to write it") : "") }
                NSSound(named: "Tink")?.play()
                names(); if !pen { Task { await brains.warm().value; if mine == round { readAhead() } } }
            } catch {
                discardTalkPress()
                let released = penDone || endAfter
                if pen { dictating = false }
                clearPen(); endAfter = false; settling = false
                if phase == .opening { phase = .asleep }
                if released && error is CancellationError { put(ui("Hold the key until Dictating appears, then speak and release.")) }
                else { speechFailure((error as? Down)?.description ?? "The microphone could not be opened.") }
            }
            opening = false
            permits.look()
        }
    }

    @ObservationIgnored private var hintRead: Task<Void, Never>?
    @ObservationIgnored private var hintFocus: (@Sendable () -> Bool)?
    private func cancelHintRead() {
        hintRead?.cancel(); hintRead = nil; hintFocus = nil
    }
    private func discardHints() {
        cancelHintRead()
        ears.revokeHints()
    }

    /// A different tab or document need not activate a different application.
    private func checkHintFocus() {
        guard let check = hintFocus, hintRead == nil else { return }
        hintRead = Task.detached { [weak self] in
            let valid = check()
            await MainActor.run {
                guard !Task.isCancelled, let self else { return }
                self.hintRead = nil
                if !valid { self.names() }
            }
        }
    }

    /// Local recognition only. A label belongs to the window in which it was read.
    private func names() {
        discardHints()
        guard open, !locked, !muted, let publish = ears.requestHints() else { return }
        // Retry on the next focus check if the new window isn't ready yet.
        // Stop, mute and hang-up remove this check along with the hints.
        hintFocus = { false }
        guard let front = NSWorkspace.shared.frontmostApplication, !front.isHidden, !front.isTerminated, let app = front.localizedName,
              let bundle = front.bundleIdentifier, !bundle.isEmpty, !MacDesktop.offLimits(bundle),
              front.processIdentifier != getpid() else { return }
        let desktop = desktop, pid = front.processIdentifier, own = routines.map(\.name), closed = services.closed, rules = privates
        hintRead = Task.detached { [weak self] in
            let access = Trust.covers(bundle)
            let number = access ? desktop.frontNumber(pid) : nil
            let same: @Sendable () -> Bool = {
                guard !Task.isCancelled, closed.all == rules, let now = NSWorkspace.shared.frontmostApplication,
                      !now.isHidden, !now.isTerminated, now.processIdentifier == pid, now.bundleIdentifier == bundle,
                      now.localizedName == app, Trust.covers(bundle) == access else { return false }
                return !access || desktop.frontNumber(pid) == number
            }
            let finderWindows: (@Sendable () -> Int?)?
            if access, number == nil, bundle == "com.apple.finder" {
                // frontNumber alone cannot distinguish a desktop from a failed
                // lookup or a hidden window. Ask only for the count, off-main.
                finderWindows = {
                    guard same() else { return nil }
                    let finder = AXUIElementCreateApplication(pid)
                    var count: CFIndex = 0
                    guard AXUIElementSetMessagingTimeout(finder, 0.35) == .success,
                          AXUIElementGetAttributeValueCount(finder, kAXWindowsAttribute as CFString, &count) == .success,
                          same() else { return nil }
                    return count
                }
            } else { finderWindows = nil }
            let hints = SpeechHints.read(app: app, bundle: bundle, routines: own, closed: closed,
                                         trusted: { Trust.covers(bundle) }, finderWindows: finderWindows,
                                         window: { number != nil && same() ? desktop.current()?.twin() : nil },
                                         apps: { desktop.names() })
            await MainActor.run {
                guard !Task.isCancelled, let self else { return }
                self.hintRead = nil
                guard let hints, same() else { return }
                let current = hints.current
                self.hintFocus = { current() && same() }
                publish(hints.names)
            }
        }
    }

    /// `keep`: the numbers on the screen, for the next time the key is held down.
    func hangUp(keep: Bool = false, closing: Task<Void, Never>? = nil) {
        discardHints()
        beginning.clear()
        if woken || liveMic != nil || approvalVoice == voice.replyID {
            // A result still being computed must not start speaking in a later call.
            voice.stopReplies()
        }
        approvalVoice = nil
        // Automatic end of a push-to-talk or wake-word turn keeps the offer.
        // An explicit hang-up still clears it.
        if !keep { discardCount() }
        pilot.forgetOpenedApp(keepPlan: keep)
        if let mic = liveMic { liveMic = nil; liveSpeaking = false; mic.close() }
        else if open || opening { waker.before = closing ?? ears.close() }
        woken = false
        if !keep, job != nil { sheet += 1 }                 // what should be written after this job is not any more: nobody knows where the cursor is then
        discardTalkPress()
        round += 1; clearPen(); open = false; opening = false; dictating = false; muted = false; ears.muted = false; endAfter = false; settling = false; receipt = nil; aiming = nil
        if phase == .holding { sub = answerHint }
        if !busy { phase = .asleep; put("") }
        pilot.stopRolling(); if !keep { pilot.dropChoice() }
    }
    func mute() {
        if pen || liveMic != nil { return hangUp() }
        cancelHintRead(); discardCount(); beginning.clear(); pilot.forgetOpenedApp()
        muted.toggle(); receipt = nil; tried = ""; aiming = nil
        SpeechHints.setMuted(muted, on: ears, reload: names)
        put(ui(muted ? "Muted" : "Listening"))
    }

    // MARK: "Hey Terp"

    private func wake(_ e: WakeTurn.Event) {
        switch e {
        case .none, .forget: break
        case .woke(let t): if !busy { failed = false; took = ""; line = t.isEmpty ? ui("Yes?", "Oui ?") : t; sub = ""; yours = !t.isEmpty; shownAt = Date() }
        case .waits: NSSound(named: "Tink")?.play()
        case .gaveUp: if !busy, !speaking { put("") }          // not what is being read out
        case .request(let t): obey(Words.mend(t))
        }
    }
    /// The words count as if they were typed, so they are never a yes. Then the microphone opens for "stop" and for answers, and closes when the job is over.
    private func obey(_ t: String) {
        if tongue.isStop(t) { return stop() }
        let known = tongue.command(t)
        if phase == .holding { call(allowLive: false); endAfter = true; woken = true; return put(line, answerHint) }
        if Words.isGoodbye(known) || tongue.verdict(t) != nil { return busy ? () : put("") }
        if Words.mode(known) == .dictate {
            call(allowLive: false)
            let mine = round
            Task { while self.opening && mine == self.round { try? await Task.sleep(for: .milliseconds(50)) }; if mine == self.round, self.open { self.request(t) } }
            return
        }
        request(t)
        guard job != nil || !waiting.isEmpty else { return }
        call(allowLive: false); endAfter = true; woken = true
    }

    // MARK: hearing

    private func receive(_ phrase: Ears.ServerPhrase, age: Int) {
        guard open, !muted, let current = ears.latest, current.age == age, current.text == phrase.text else { return }
        if phrase.stops(tongue, dictating: dictating || pen) {
            if interruptible, let jobBegan, current.predates(jobBegan, latestOnly: true) {
                if ears.accept(current) { receipt = nil }
            } else { stop() }
            return
        }
        if pen || phase == .holding { hear(current); return }
        if dictating || phrase.onset != nil {
            // Final utterances are separate dictation units. In particular,
            // “done” never becomes the last word of the preceding sentence.
            guard ears.accept(current) else { return }
            receipt = nil; tried = ""; aiming = nil
            guard dictating, !speaking, Date() >= deaf else { return }
            lastWord = Date()
            if phrase.endsDictation(tongue) {
                dictating = false
                return tell(ui("Dictation is off"), aloud: false)
            }
            guard let target = phrase.onset else {
                return tell(ui("I couldn't check the dictation window. Please repeat that.", "Je n'ai pas pu vérifier la fenêtre de dictée. Veuillez répéter."), bad: true, aloud: false)
            }
            let words = prefs.vocabulary.mendingNames(phrase.latest, for: tongue)
            guard !Words.clean(words).isEmpty else { return }
            aiming = (target, true)   // server utterances are final
            write(words)
            return
        }
        hear(current)
    }


    private var interruptible: Bool { !pen && !dictating && phase != .holding && (busy || trying || pilot.rolling) }
    private var possibleEcho: String? { speaking || Date() < deaf ? spokenText : nil }

    private var ownsStop: Bool {
        guard let pendingStop else { return false }
        return interruptible && !pendingStop.stale && pendingStop.job == job
    }

    /// “Can you stop” can still become “Can you stop the timer?”. Only the
    /// original job can receive that correction through the ordinary queue.
    private var awaitingStop: Bool {
        // Audio kept through a playback cut may interrupt, never issue a command.
        pendingStop != nil && (!ownsStop || pendingStop?.playback != nil || tongue.isStopRequest(heard))
    }

    private func stopSettled(at now: Date, quiet: TimeInterval) -> Bool {
        let unchanged = now.timeIntervalSince(changedAt)
        return !ears.transcribing && unchanged >= 0.75 && (quiet >= 0.65 || unchanged >= 4)
    }

    private func settleStop(at now: Date, quiet: TimeInterval) {
        // A newer revision may still be waiting to reach hear(). Neither a
        // missing callback nor an empty hypothesis releases the original job.
        guard awaitingStop, open, !muted, !locked, !pen, !dictating, phase != .holding,
              let receipt, !receipt.text.isEmpty, receipt === ears.latest else { return }
        guard stopSettled(at: now, quiet: quiet) else { return }
        var cancel = ownsStop && tongue.isStopRequest(receipt.text, hearing: possibleEcho)
        if let playback = pendingStop?.playback {
            cancel = cancel && tongue.isStopRequest(receipt.text, hearing: playback)
        }
        guard takeHeard(finishing: false)?.receipt === receipt else { return }
        if cancel { stop() }
    }

    private func hear(_ current: Ears.Receipt, scrolling: Bool? = nil) {
        guard open, !muted, current === ears.latest else { return }
        beginning.discardBefore(current.age)
        // Even an empty hypothesis can come back as different words. Keep it
        // with the interruption before considering playback or another Stop.
        if let stoppedPrefix {
            if current.revises(stoppedPrefix.words) {
                remember(current)
                return
            }
            self.stoppedPrefix = nil
        }
        let text = current.text
        if let pendingStop, current.revises(pendingStop.origin), !ownsStop {
            guard interruptible, let jobBegan, !tongue.isOpen(text), tongue.isStop(text),
                  current.spokenAfter(jobBegan, replacing: pendingStop.origin) else {
                remember(current)
                return
            }
            // Fall through to the ordinary immediate Stop path, including
            // stoppedPrefix. A repeated final must not stop the next job.
            receipt = nil
        } else if interruptible, let jobBegan, current.predates(jobBegan), tongue.isStopRequest(text) {
            // The first transcript itself can be late. Keep its revisions
            // together, but never give this job ownership of the old speech.
            remember(current)
            pendingStop = PendingStop(origin: current, job: nil, stale: true)
            tried = ""
            return
        }
        if interruptible, !tongue.isStop(text), tongue.isStopRequest(text, hearing: possibleEcho) {
            remember(current)
            if pendingStop == nil { pendingStop = PendingStop(origin: current, job: job) }
            tried = ""
            return
        }
        if speaking || Date() < deaf {              // it may be hearing itself. Only "stop" gets through
            if pen { return }                      // a partial "stop" can still become dictated prose
            if tongue.isOpen(text) {                // "para": the end of it, or the beginning of what the voice itself is saying?
                Task { try? await Task.sleep(for: .milliseconds(400)); if self.speaking, self.ears.accept(current) { self.stop() } }
            } else if tongue.isStop(text), ears.accept(current) { stop() }
            return
        }
        if heard.isEmpty { readAhead() }
        guard remember(current) else { return }
        // Only the settled words at release can stop a held dictation.
        if pen { return }
        // "Stop" never waits for a pause.
        let rolling = scrolling ?? pilot.rolling
        if !tongue.isOpen(text), tongue.isStop(text), busy || trying || rolling {
            // Approval answers and dictation must never become fresh commands.
            if phase == .holding || dictating {
                if ears.accept(current) { stop() }
            } else if current === ears.latest {
                stoppedPrefix = (current, rolling)
                interrupt(cancelActions: true, keepingSpeech: true)
            }
        } else if !tongue.isOpen(text), rolling, tongue.isEnough(text), ears.accept(current) { stop() }
    }

    /// A final result can move the end of the same words. Refresh the
    /// receipt without restarting the pause or interrupting a second time.
    @discardableResult private func remember(_ current: Ears.Receipt) -> Bool {
        if let receipt, current.revises(receipt), current.text == receipt.text {
            self.receipt = current
            return false
        }
        receipt = current; changedAt = Date(); lastWord = Date()
        if phase == .listening { line = current.text; sub = ""; yours = true; took = ""; shownAt = Date() }
        return true
    }

    /// Most requests are about the window in front. A model on the user's own machine reads it while they speak: when the microphone opens, and again with the first word, because it may be another window by then.
    private func readAhead() {
        guard phase == .listening, job == nil, !dictating, waiting.isEmpty, let b = brains.near else { return }
        Task.detached { [pilot] in pilot.readAhead(b) }
    }

    /// Both playback cuts can fall inside the settling interval. Only
    /// preserve a current, distinct interruption of the same running job.
    private func cutPlayback() {
        if open, !muted, !locked, ownsStop, let receipt, receipt === ears.latest,
           tongue.isStopRequest(receipt.text, hearing: spokenText) {
            // A revision can arrive after the short echo window has expired.
            if pendingStop?.playback == nil { pendingStop?.playback = spokenText }
            return
        }
        receipt = nil
        ears.cut()
    }

    private func sounding(_ on: Bool) {
        macSpeaking = on
        if on { spokenText = "" }
        if on, liveMic?.interruptReply() == true { jobVoice = nil }
        guard !on, !pen else { return }
        deaf = Date().addingTimeInterval(0.35); lastWord = Date(); cutPlayback()
        let mine = round, age = ears.age
        Task {
            try? await Task.sleep(for: .milliseconds(360))
            guard !self.speaking, !self.pen, mine == self.round, self.ears.age == age else { return }
            self.cutPlayback(); self.finishPush()
        }
    }

    private func tick() {
        if pendingStop != nil { settleStop(at: Date(), quiet: ears.levels.quietFor) }
        waker.look(want: prefs.wake && prefs.ready && permits.mic && !locked && !open && !opening && !pen, hush: speaking || Date() < deaf)
        if waker.called { shownAt = Date() }
        for a in services.due() { ring(a) }
        askKnacks()
        if prefs.ready, !watches.isEmpty, !looking, !locked, Date().timeIntervalSince(lookedAt) > 0.25 { lookOut() }
        if undoable, Date().timeIntervalSince(undoAt) > 9 { undoable = false }
        if !halting, let t = trial, let b = t.began, !t.shown, phase == .listening, Date().timeIntervalSince(b) > 0.3 { promote(t.goal, t.place, b) }
        if turn != nil, job == nil, !busy, !speaking { next() }
        if phase == .holding, approvalExpired { reply(false) }          // an old question is not answered by accident
        if !busy, !speaking, !locked, !talking, !late.isEmpty {
            let notices = late
            late = []
            showNotices(notices)
        }
        if endingDictation != round, !awaitingStop, !heard.isEmpty, open, !muted, !speaking, !ears.transcribing, receipt === ears.latest {
            let still = Date().timeIntervalSince(changedAt)
            // A no counts at once. After a yes there may still come a "wait".
            if phase == .holding, isDown {}                 // a tap or the tail of the original press cannot answer
            else if phase == .holding {
                let v = Slips.hangs(heard) ? nil : tongue.verdict(heard, to: wants)
                switch Levels.answerTiming(v, unchanged: still, quiet: ears.levels.quietFor) {
                case .wait: break
                case .submit: commit()
                case .useButtons:
                    // An interim yes cannot be consumed. Still show the
                    // fallback while the recognizer can correct those words.
                    if receipt?.isFinal == false || takeHeard(finishing: false) != nil {
                        sub = ui("I couldn't hear that. Use the buttons to answer.")
                    }
                }
            }
            else if pen {}                                  // it is written when the key is let go
            else if stoppedPrefix != nil {
                // Never preview a cancellation while its target is still arriving.
                if still > tongue.settles(heard), ears.levels.quietFor >= 0.65 || still >= 4 {
                    commit()
                }
            }
            else if trying {}                               // the short command decides first, or it would be done twice
            else if !dictating, !pilot.onGrid(heard), tongue.speechContinues(quietFor: ears.levels.quietFor, unchangedFor: still, text: heard, beginning: beginning, partial: receipt?.isFinal == false) {}
            else if !(woken && endAfter), !busy, !dictating, tried != heard, still > 0.32, pilot.chooses(heard) || !pilot.mayChoose(heard) && (Reflexes.shaped(tongue.command(heard)) || services.routine(for: heard) != nil) {
                tried = heard; early(heard)
            } else if still > (dictating ? 0.9 : pilot.onGrid(heard) ? 0.75 : tongue.settles(heard)) { commit() }
        }
        // A wake follow-up may have settled, been withdrawn, or timed out.
        if woken, open, !voice.wakeReplies.isEmpty, job == nil, !busy, !speaking, !locked, !dictating, Date() >= deaf {
            voice.speakHeld(call: round, listening: wakeInput, enabled: prefs.speaks && !quiet,
                            voice: prefs.voice, speed: prefs.voiceSpeed)
        }
        if woken, endAfter, open { finishPush() }
        // What was said or done stays for a moment, then only the mark is left.
        if phase == .listening, heard.isEmpty, !line.isEmpty, !speaking, Date().timeIntervalSince(shownAt) > max(2.6, 1.2 + Double(line.count) * 0.055), line != ui("Muted", "Micro coupé") { put("") }
        if phase == .asleep, !line.isEmpty, !speaking, Date().timeIntervalSince(shownAt) > max(4, 1.4 + Double(line.count) * 0.06) { put(""); failed = false }
        // A microphone nobody talks to is closed again.
        if open, !busy, !speaking, !pilot.rolling, Date().timeIntervalSince(lastWord) > 180 { hangUp() }
        if Date().timeIntervalSince(looked) > 1.5 { looked = Date(); permits.look(); listenForEscape(); checkHintFocus() }
    }

    private func takeHeard(finishing: Bool) -> Ears.Phrase? {
        guard let settled = receipt else { return nil }
        let phrase: Ears.Phrase?
        if phase == .holding, tongue.verdict(settled.text, to: wants) == true {
            // Releasing Talk drains capture, but a second final may still be
            // on its way. Leave consent to the normal quiet/age check after
            // the drain. Stop and refusals do not have to wait.
            guard !settling, !finishing else { return nil }
            phrase = ears.consumeApproval(settled)
        } else if dictating && !pen {
            let old = written[book]
            let previous = old?.sheet.vocabulary == prefs.vocabulary ? old?.sheet : nil
            phrase = ears.consumeDictation(settled, tongue: tongue, unchanged: Date().timeIntervalSince(changedAt),
                                           previous: previous, many: old?.many ?? true, writing: writer != nil,
                                           finishing: finishing)
        } else {
            phrase = ears.consume(settled, finishing: finishing)
        }
        guard let phrase else { return nil }
        if dictating && !pen { aiming = job == nil || unasked ? phrase.target.map { ($0, phrase.isFinal) } : nil }
        receipt = nil; tried = ""
        return phrase
    }
    private func commit(finishing: Bool = false) {
        guard !awaitingStop else { return }
        // The approval's shorter “no” delay and a key release must not cut
        // “Can you stop the timer?” in half. The normal tick can try again.
        if phase == .holding, !tongue.isStop(heard), tongue.isStopRequest(heard),
           !stopSettled(at: Date(), quiet: ears.levels.quietFor) { return }
        let stopped = stoppedPrefix, expected = receipt
        // Turns.left discards the queue when a stopped job returns. Leave
        // this receipt for the next tick, except when closing the microphone.
        if stopped != nil, halting, job != nil, !Words.isGoodbye(tongue.command(heard)) { return }
        guard let phrase = takeHeard(finishing: finishing) else { return }
        let consumed = phrase.receipt, t = consumed.text
        // Release can substitute unseen words. They cannot become an
        // interruption or start a fresh job after the previous one finished.
        if consumed !== expected, !dictating, !tongue.isStop(t), tongue.isStopRequest(t) { return }
        if let stopped, consumed.revises(stopped.words) {
            // “Stop scrolling” already ended that scroll. Neither submit a
            // new request nor interrupt anything that has started since.
            if stopped.scrolling, tongue.isEnough(t) { return }
            // An unanchored revision, another Stop or a stray answer to the
            // interrupted task cannot authorize a new action.
            let prefix = Words.clean(stopped.words.text), whole = Words.clean(t)
            guard open, !muted, !locked, phase != .holding, !tongue.isStop(t),
                  !prefix.isEmpty, whole.starts(with: prefix), whole.count > prefix.count else { return }
            let tail = whole.dropFirst(prefix.count).joined(separator: " ")
            guard tongue.verdict(tail) == nil, !tongue.isStopRequest(tail) else { return }
        }
        said(t, spoken: true, phrase: phrase)
    }

    /// A finished short command does not have to wait for the pause after it.
    private func early(_ t: String) {
        let accepted = ContinuousClock.now
        guard job == nil, !beginning.waiting(), pilot.onGrid(t) || tongue.stump(t) == nil else { return }
        // A translated example can mean something different from its first verb.
        // Let the normal commit path check dictation and approvals before resolving it.
        if tongue.needsClarification(t) || Sayings.resolve(t, language: tongue) != t { return }
        // Wait through the pause in “Remember the word …, never mind”.
        if DictationVocabulary.command(t, for: tongue) != nil { return }
        if Reflexes.wantsCountOnScreen(t) { return }
        if pilot.continuesPlan(t) { return }       // "keep going … down" may still become a scroll
        if services.routine(for: t) != nil || Words.mode(tongue.command(t)) != nil || Words.voiceSpeed(tongue.command(t), current: prefs.voiceSpeed) != nil { return commit() }
        if helpers.asked(t) != nil { return }                       // no short command. The pause decides when it is all said
        begin(Slips.settled(t), quick: true, accepted: accepted)
    }

    /// From a link or another program. A text is only shown in the box: the user reads it and sends it, or not.
    func enter(_ door: Door, from browser: Bool) {
        guard prefs.ready else { return show("home") }
        guard phase != .holding else { return }               // nothing comes between a question and its answer
        switch door {
        case .ask(let t): typing = true; if !t.isEmpty { given = t }
        // A page could open the microphone and then talk to it through the speakers.
        case .listen:
            if browser { tell(ui("A link wanted me to listen. ", "Un lien m'a demandé d'écouter. ") + (shortcut.map { ui("Press \($0)", "Appuyez sur \($0)") } ?? ui("Click the microphone in TerpPilot", "Cliquez sur le microphone dans TerpPilot")) + ui(" if you want to talk", " si vous voulez parler"), aloud: false) }
            else { call(allowLive: false) }
        }
    }

    // A typed request has no speech target. Keep the draft in its own
    // text field until it can be submitted, including while the key is
    // being checked and after release while the recognizer finishes.
    var draftHint: String? {
        guard pen || dictating else { return nil }
        return ui("Finish dictating before sending.")
    }

    func sendDraft(_ text: String, fromLink: Bool = false, clear: () -> Void) {
        let clean = Words.mend(text)
        guard !Words.clean(clean).isEmpty, !locked else { return }
        guard prefs.ready else { return show("home") }
        if !fromLink, tongue.isStop(clean) { clear(); stop(); return }
        if !fromLink, phase == .holding, !pen, !dictating, tongue.isStopRequest(clean) { clear(); said(clean); return }
        guard phase != .holding, !pen else { return }
        if dictating {
            guard !fromLink, endingDictation == nil, Words.endsDictation(tongue.command(clean)) else { return }
        }
        clear()
        if fromLink { discardCount(); request(text) } else { said(text) }
    }

    /// From a button: always a new request. It never answers an open question, and is never written down as dictation.
    func request(_ t: String) { guard phase != .holding, !dictating, !pen else { return }; beginning.clear(); said(t, direct: false) }

    // Only the immediate owner follow-up can use a local count. Changes of
    // conversation revoke the offer even while a disk read is still running.
    @ObservationIgnored private var pendingCount: (value: FolderCount, until: ContinuousClock.Instant)?
    @ObservationIgnored private var countVersion = 0
    private func discardCount() {
        countVersion &+= 1
        pendingCount = nil
        overlay.hideCount()
    }

    private func offerCount(_ count: FolderCount, version: Int, now: ContinuousClock.Instant = .now) {
        guard version == countVersion, !locked, !muted, !pen, !dictating, !halting, !instead,
              guest == nil, waiting.isEmpty, mcpDialog == nil else { return }
        pendingCount = (count, now.advanced(by: .seconds(45)))
    }

    private func showLastCount() {
        let offer = pendingCount
        discardCount()
        guard !locked, !pen, !muted, !dictating, !busy, job == nil, !halting,
              guest == nil, waiting.isEmpty, mcpDialog == nil else { return }
        voice.hush()
        pilot.forgetOpenedApp()
        asked = ""; past = nil
        guard let offer, ContinuousClock.now < offer.until else {
            put(ui("Ask me to count a folder first.", "Demandez-moi d'abord de compter un dossier."))
            return
        }
        let shown = overlay.showCount(offer.value, barAtTop: prefs.spot?.top == true)
        put(shown ? ui("Showing the count", "Affichage du nombre") : ui("I couldn't show the count on this display.", "Je n'ai pas pu afficher le nombre sur cet écran."))
    }

    @ObservationIgnored private var chessReport = ChessReport()

    private func returned(_ turn: Next) -> String? {
        guard !locked, !pen, !busy, job == nil, guest == nil else { return nil }
        return chessReport.take(turn, from: history, tongue: tongue)
    }

    /// Something was said or typed.
    func said(_ raw: String, spoken: Bool = false, phrase: Ears.Phrase? = nil, direct: Bool = true) {
        let accepted = ContinuousClock.now
        // A name correction must never turn an uncertain answer into consent.
        var t = phase == .holding ? raw : Words.mend(raw)
        guard !Words.clean(t).isEmpty else { return }          // a breath is sometimes written down as "."
        guard prefs.ready else { return show("home") }
        lastWord = Date()
        let known = tongue.command(t)                          // the English for it, if it is a short command in the user's language
        if tongue.isStop(t) { return stop() }
        if liveMic?.interruptReply() == true { jobVoice = nil }
        if phase == .holding {
            beginning.clear()
            // “Can you stop” declines this action. It is never a correction
            // or a new goal to launch as soon as the declined job finishes.
            if tongue.isStopRequest(t) { return reply(false) }
            if Reflexes.conflictingSearch(t) { return reply(false) }
            let yes = tongue.verdict(t, to: wants), own = job != nil && guest == nil          // a question for another program is not about what the user asked for
            if yes != true, own, let m = Slips.merged(t, into: doing) { asked = m.goal; fixing = m; instead = true; waiting = [Next(goal: m.goal, accepted: accepted, reply: replyOwner)] + waiting.filter(\.alone); return reply(false) }          // "make that four": a no, and what is meant
            guard let yes else { return put(line, answerHint) }
            if !yes, !tongue.onlyAnswer(t) { instead = true; asked = t; waiting = [Next(goal: t, accepted: accepted, reply: replyOwner)] + waiting.filter(\.alone) }        // "no, send it to Ada instead"
            return reply(yes)
        }
        if dictating {
            if Words.endsDictation(known) { dictating = false; return tell(ui("Dictation is off"), aloud: false) }
            return write(prefs.vocabulary.mendingNames(raw, for: tongue))
        }
        if tongue.needsClarification(t) { return tell("Pouvez-vous préciser la commande ?", by: .fr) }
        // Only settleStop can authorize a longer spoken interruption. A
        // replacement picked up at key release has not had its own pause.
        if interruptible, tongue.isStopRequest(t) {
            if !spoken { stop() }
            return
        }
        if Words.isGoodbye(known) && open { voice.hush(); hangUp(); return }
        func useDictationShortcut() {
            hangUp()
            return tell(ui("Use the dictation shortcut to dictate on this Mac.", "Utilisez le raccourci de dictée pour dicter sur ce Mac."), aloud: false)
        }
        if Words.mode(known, live: liveMic != nil) == .dictationShortcut { return useDictationShortcut() }
        if Words.mode(known) != nil { beginning.clear() }
        if let speed = Words.voiceSpeed(known, current: prefs.voiceSpeed) {
            discardCount(); beginning.clear(); pilot.forgetOpenedApp()
            prefs.voiceSpeed = speed
            return tell(ui("Okay, voice speed is now \(String(format: "%.2f", speed))x.", "D'accord, la vitesse de la voix est maintenant de \(String(format: "%.2f", speed))x."))
        }
        if guest != nil, job != nil { endGuest() }          // the user comes first
        if Slips.isDropped(t) { discardCount(); beginning.clear(); if !busy, job == nil { put(ui("Okay", "D'accord")) }; return }          // "open Notes, no, never mind"
        // Only the complete original command may edit vocabulary. An approval,
        // dictation, continuation, linked draft or Live request cannot teach it.
        if !beginning.waiting(), let command = DictationVocabulary.command(raw, for: tongue) {
            discardCount(); pilot.forgetOpenedApp()
            var next = prefs.vocabulary
            let display = next.manage(command, for: tongue, direct: direct && liveMic == nil && !pen)
            if next != prefs.vocabulary { prefs.vocabulary = next }
            // No TTS, chat history, or model request, even on a validation error.
            switch display {
            case .settings: return show("settings")
            case .notice(let message): return put(message)
            }
        }
        t = Slips.settled(t)                                // "open Notes, no, Mail"
        if corrected(t, accepted: accepted) { discardCount(); return }
        if !pilot.onGrid(t) {
            guard let whole = beginning.take(t, listening: spoken && open && (!endAfter || woken), tongue: tongue, phrase: phrase) else {
                if !busy { put(t, ui("Listening…")) }
                return
            }
            t = whole
        } else { beginning.clear() }
        t = Sayings.resolve(t, language: tongue)
        if Reflexes.wantsCountOnScreen(t),
           pendingCount.map({ ContinuousClock.now < $0.until }) == true || services.routine(for: t) == nil {
            showLastCount()
            finishPush()
            return
        }
        discardCount()
        if let result = returned(Next(goal: t)) {
            voice.hush()
            return tell(result)
        }
        // A correction, paused request or translated example can introduce a mode here.
        let mode = Words.mode(tongue.command(t), live: liveMic != nil)
        if mode != nil { pilot.forgetOpenedApp() }
        switch mode {
        case .hush: quiet = true; stopReading(); return tell(ui("Quiet mode is on", "Le mode silencieux est activé"), aloud: false)
        case .loud: quiet = false; return tell(ui("I can talk again", "Je peux de nouveau parler"), by: noticeVoice)
        case .dictationShortcut: return useDictationShortcut()
        case .dictate where endAfter || isDown && pushing: return tell(ui("Tap the key instead of holding it, then say “dictation”", "Appuyez sur la touche au lieu de la maintenir, puis dites « dictée »"), aloud: false)          // the microphone is only open while the key is held
        case .dictate: dictating = true; book += 1; aiming = nil; written = written.filter { $0.key > book - 4 }; spoiled = spoiled.filter { $0 > book - 20 }; put(ui("Dictating"), ui("Say “done” to end")); return
        case nil: break
        }
        asked = t
        if busy || job != nil || !waiting.isEmpty { waiting.append(Next(goal: t, accepted: accepted, reply: replyOwner)); sub = ui("Next: \(t.cut(44))", "Suivant : \(t.cut(44))"); return }
        if !pilot.continuesPlan(t), let r = services.routine(for: t) { asked = ""; return run(r, accepted: accepted) }
        begin(t, quick: false, accepted: accepted)
    }

    /// "No wait, make that four". What waits is changed where it stands, what runs is stopped, and what is done is done anew, by somebody who knows what is there already.
    private func corrected(_ t: String, accepted: ContinuousClock.Instant) -> Bool {
        if job != nil, Slips.isOnlyCue(t) { sub = ui("Say what should change", "Dites ce qu'il faut changer"); return true }
        if let n = waiting.lastIndex(where: { $0.of == nil && !$0.alone && $0.goal == asked }) {          // behind it may stand what was waited for
            guard let m = Slips.merged(t, into: asked) else { return false }
            waiting[n].goal = m.goal; asked = m.goal; if fixing != nil { fixing = m } else if !m.exact { waiting[n].fix = Slips.Fix.unclear }
            sub = ui("Next: \(m.goal.cut(44))", "Suivant : \(m.goal.cut(44))"); return true
        }
        if job != nil, guest == nil {
            guard doing == asked, !halting else { return false }
            guard let m = Slips.merged(t, into: doing) else { return false }
            asked = m.goal; fixing = m; instead = true; waiting.insert(Next(goal: m.goal, accepted: accepted, reply: replyOwner), at: 0)
            voice.hush(); pilot.halt(); line = m.goal; sub = ui("Changing it", "Modification en cours"); yours = true
            return true
        }
        guard let p = past, p.goal == asked, p.out.status != .ask, Date().timeIntervalSince(p.at) < 45, let m = Slips.merged(t, into: p.goal) else { return false }
        voice.wakeReplies.withdraw(p.speech)
        asked = m.goal
        let fix = Slips.fix(p.goal, steps: p.out.steps, granted: p.out.granted, over: isOver(p.out), exact: m.exact, before: p.fix)
        if job != nil { waiting.insert(Next(goal: m.goal, fix: fix, accepted: accepted, reply: replyOwner), at: 0); sub = ui("Next: \(m.goal.cut(44))", "Suivant : \(m.goal.cut(44))") } else { begin(m.goal, quick: false, fix: fix, accepted: accepted) }          // another program's goal is just being stopped
        return true
    }

    private func isOver(_ o: Pilot.Outcome) -> Bool { ![.stopped, .declined, .error, .fail].contains(o.status) }

    /// Keep the tail until it finishes, even after Stop revokes its sheet.
    /// A newer write must wait for it, but only the newest can clear the queue.
    @discardableResult private func enqueueWrite(_ perform: @escaping @Sendable (Locked<Bool>) async -> Void) -> Task<Void, Never> {
        let before = writer?.task, work = job, permit = writePermit, id = UUID()
        let task = Task {
            defer { if writer?.id == id { writer = nil } }
            await before?.value; await work?.value
            guard permit.wrappedValue, !locked else { return }
            await Task.detached { await perform(permit) }.value
        }
        writer = (task, sheet, id)
        return task
    }

    /// Held dictation has a book of its own and is bound to the original field.
    private func write(_ t: String, heldIn: Dictation.Target? = nil, release: Ears.Phrase? = nil) {
        let held = heldIn != nil, call = round, captured = voice.replyID
        let desktop = desktop, tongue = tongue, vocab = prefs.vocabulary, mine = sheet, book = held ? 0 : self.book
        let onset = held ? release?.target : aiming?.onset
        let canEdit = held ? release?.isFinal == true : aiming?.canEdit == true
        aiming = nil
        if job == nil { pilot.arm() }                       // from here on, "stop" is for this
        enqueueWrite { permit in
            // Use the language captured when dictation began, off the main actor.
            @Sendable func ui(_ original: String, _ french: String) -> String { tongue == .fr ? french : original }
            let place = await onset?.place.value
            let target = heldIn?.window ?? place?.window
            guard await MainActor.run(body: { self.sheet == mine && !self.locked && !self.spoiled.contains(book) }) else { return }
            guard let s = desktop.current(), target == s.key, heldIn?.matches(s) != false else {
                return await MainActor.run {
                    guard self.sheet == mine, !self.locked, !held || call == self.round else { return }
                    self.tell(self.ui("I couldn't confirm the original window. I didn't write anything.", "Je n'ai pas pu confirmer la fenêtre d'origine. Je n'ai rien écrit."), bad: true, aloud: false)
                }
            }
            // In a terminal, typed words can run. Dictation stays out of there.
            let step = Step(["do": "type", "text": t])
            if held ? Pilot.dictationBlocked(s) : Pilot.needsYes(step, s) {
                return await MainActor.run {
                    guard self.sheet == mine, !self.locked, !held || call == self.round else { return }
                    self.tell(ui("I don't dictate there. Click into a text box first.", "Je ne dicte pas ici. Cliquez d'abord dans une zone de texte."), aloud: self.wrong(book) && captured == self.voice.replyID)
                }
            }
            do {
                let box = s.focused(), old = await MainActor.run { self.written[book] }
                let same = old.map { $0.key == s.key && $0.box == box?.id && (!held || Date().timeIntervalSince($0.at) < 180) } ?? false
                let said = tongue.dictated(t)          // nothing for "scratch that"
                if said == nil, !same { throw Trouble(ui("I can only take back what I wrote last, where I wrote it", "Je ne peux annuler que ce que j'ai écrit en dernier, à l'endroit où je l'ai écrit.")) }
                var page = Dictation.Sheet.continuing(same ? old?.sheet : nil, language: tongue,
                                                      vocabulary: vocab, retracting: said == nil)
                let many = box?.kind != .field
                let change = try page.hear(said ?? "scratch that", before: s.before(80), many: many)
                // Recheck the actual change after queued writes and a fresh
                // field read. A provisional append must never erase text.
                let destination: Dictation.Target?
                if !change.back.isEmpty {
                    guard canEdit else { throw Trouble(ui("I couldn't finish hearing that. Please try again", "Je n'ai pas pu finir d'écouter. Veuillez réessayer.")) }
                    guard same, place?.window == s.key, let original = old?.target,
                          original.canRetract(from: place?.field, in: s),
                          heldIn?.canRetract(from: place?.field, in: s) != false else {
                        throw Trouble(ui("I can only take back what I wrote last, where I wrote it", "Je ne peux annuler que ce que j'ai écrit en dernier, à l'endroit où je l'ai écrit."))
                    }
                    destination = original
                } else if let heldIn {
                    destination = heldIn
                } else {
                    // Pin the original write too. A window-only append is
                    // still allowed but cannot grant a future retraction.
                    let field = Dictation.Target(s)
                    destination = field?.allowsRewrite == true && field?.focus != nil ? field : nil
                }
                let insertion = destination?.forWrite(held: held, retracting: !change.back.isEmpty)
                try insertion?.validateInsertion(change.put)
                guard await MainActor.run(body: {
                    guard self.sheet == mine, !self.locked, !self.spoiled.contains(book) else { return false }
                    self.written[book] = nil
                    return true
                }) else { return }
                let out: Screen
                if let ax = s as? AXScreen { out = try ax.writer(for: insertion, permit: permit) }
                else if held { throw Trouble(ui("I couldn't confirm the original text box", "Je n'ai pas pu confirmer la zone de texte d'origine.")) }
                else { out = s }
                guard permit.wrappedValue else { return }
                if !change.back.isEmpty { try out.retract(change.back) }
                guard permit.wrappedValue else { return }
                if !change.put.isEmpty { try out.type(change.put) }
                let done = page
                await MainActor.run {
                    guard self.sheet == mine, !self.locked else { return }
                    self.written[book] = (s.key, box?.id, destination, done, many, Date())
                    if held, self.round == call { self.put(ui("Written", "Écrit")) }
                }
            } catch is Halt {} catch {
                await MainActor.run {
                    guard self.sheet == mine, !self.locked, !held || call == self.round else { return }
                    self.tell("\(error)".capital + ".", bad: true, aloud: self.wrong(book) && captured == self.voice.replyID, by: .en)
                }
            }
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
    @ObservationIgnored private var written: [Int: (key: Int, box: Int?, target: Dictation.Target?, sheet: Dictation.Sheet, many: Bool, at: Date)] = [:]          // by dictation. 0 is the one with the key

    // MARK: the key for dictation. Hold it, speak, let go. No call, and no brain, unless something is selected and the words say how to change it.

    private typealias PenSource = (target: Dictation.Target, text: String?)
    private func penDown(at time: Double) {
        guard let token = preparePen(at: time) else { return }
        guard let front = NSWorkspace.shared.frontmostApplication, front.processIdentifier != getpid(),
              let bundle = front.bundleIdentifier, !bundle.isEmpty else {
            return cancelCheck(ui("Click in a text box and try dictating again.", "Cliquez dans une zone de texte et réessayez de dicter."))
        }
        guard Trust.covers(bundle) else { return blockedPen() }
        let desktop = desktop, pid = front.processIdentifier, page = sheet
        guard let number = desktop.frontNumber(pid) else {
            return cancelCheck(ui("Click in a text box and try dictating again.", "Cliquez dans une zone de texte et réessayez de dicter."))
        }
        // A key release cancels the reservation even if Accessibility is
        // still resolving the window. Do not begin a selection read after it.
        let check = Task.detached(priority: .userInitiated) { () -> (safe: Bool, source: PenSource?) in
            desktop.dictationSource(pid, number, bundle: bundle, at: time)
        }
        penCheck = check
        Task {
            let found = await check.value
            guard self.checkingPen == token else { return }
            self.penCheck = nil
            guard Trust.covers(bundle) else { return self.blockedPen() }
            guard found.safe, self.sheet == page, desktop.frontNumber(pid) == number else {
                return self.cancelCheck(self.ui("Click in a text box and try dictating again.", "Cliquez dans une zone de texte et réessayez de dicter."))
            }
            self.startPen(token, found.source)
        }
    }

    private func preparePen(at time: Double) -> UUID? {
        guard liveMic == nil, !locked, !pen, !isDown, !opening, !busy, job == nil, !muted, !dictating, !settling, !endAfter else { return nil }
        if open {
            guard phase == .listening, !woken, !speaking, !wakeInput, heard.isEmpty, waiting.isEmpty else { return nil }
        }
        guard prefs.ready else { show("home"); return nil }
        guard penPress.press(at: time) else { return nil }
        if open {
            guard ears.beginHold(checking: true) else { penPress.discard(); return nil }
            beginning.clear(); receipt = nil; tried = ""
        } else {
            waker.close()
        }
        let token = UUID()
        discardCount()
        checkingPen = token
        voice.hush(); pen = true; penDone = false; penOpenedMic = !open
        put(ui("One moment", "Un instant"))
        return token
    }

    private func cancelCheck(_ message: String) {
        if penOpenedMic { clearPen() } else { finishPen(opened: false) }
        if !busy { put(message) }
    }

    private func blockedPen() {
        permits.look()
        cancelCheck(permits.recovery.install ?? HandsPane.blockedDictation(
            permits.reach, app: permits.appName, bundled: permits.isAppBundle))
    }

    private func startPen(_ token: UUID, _ source: PenSource?) {
        guard checkingPen == token, pen, penPress.down else { return }
        guard !locked, !busy, job == nil, !muted, !dictating, !opening, open != penOpenedMic else {
            return cancelCheck(ui("Another task started. I didn't write anything.", "Une autre tâche a démarré. Je n'ai rien écrit."))
        }
        // A recent rewrite is reversible even after clicking out of a text field.
        // No other utterance can write without the original target.
        guard source != nil || canUndo else { return cancelCheck(ui("Click in a text box and try dictating again.", "Cliquez dans une zone de texte et réessayez de dicter.")) }
        checkingPen = nil; marked = source
        if open {
            guard ears.resumeCall() else { return hangUp() }
            dictating = true
            put(ui("Dictating"), ui("Let go to write it"))
            NSSound(named: "Tink")?.play()
        } else {
            call()
        }
    }
    private func finishPen(opened: Bool) {
        if opened { return hangUp() }
        clearPen(); dictating = false; aiming = nil; receipt = nil; tried = ""
        ears.resumeCall()
        if !busy { put("") }
    }

    private func penUp(at time: Double) {
        guard pen, !penDone, let held = penPress.release(at: time) else { return }
        let opened = penOpenedMic
        if checkingPen != nil {
            return cancelCheck(ui("Hold the key until Dictating appears, then speak and release."))
        }
        penDone = true
        ears.finishCapture(continuingCall: !opened)
        if held < 0.3 {
            finishPen(opened: opened)
            return put(ui("Hold \(penName.isEmpty ? "the dictation key" : penName), speak, then let go", "Maintenez \(penName.isEmpty ? "la touche de dictée" : penName), parlez, puis relâchez"))
        }
        let mine = round, page = sheet, early = opening
        Task {
            while self.opening && mine == self.round { try? await Task.sleep(for: .milliseconds(50)) }
            guard mine == self.round, self.open, self.pen else { return }
            guard await self.ears.flush(endStream: opened), mine == self.round, self.open, self.pen else { return }
            let accepted = ContinuousClock.now
            let source = self.marked
            guard mine == self.round, self.open, self.pen, self.penDone, !self.locked else { return }
            guard page == self.sheet, !self.muted else { return self.finishPen(opened: opened) }
            // The reader may have finished before MainActor ran the last
            // callback. Only this press owns the stopped capture's receipt.
            let release = self.ears.latest.flatMap { self.ears.consumeDictation($0, tongue: self.tongue, unchanged: 0, finishing: true) }
            let t = Words.mend(release?.text ?? "")
            if self.tongue.isStop(t) { return self.stop() }
            let again = self.canUndo
            self.finishPen(opened: opened)
            guard !Words.clean(t).isEmpty else {
                return self.put(early ? self.ui("Hold the key until Dictating appears, then speak and release.") : self.ui("I heard nothing"))
            }
            guard self.job == nil, !self.busy else { return self.put(self.ui("Another task started. I didn't write anything.", "Une autre tâche a démarré. Je n'ai rien écrit.")) }
            if again, Dictation.isUndo(t) { return self.begin("undo that", quick: false, accepted: accepted) }
            guard let source else { return self.put(self.ui("Click in a text box and try dictating again.", "Cliquez dans une zone de texte et réessayez de dicter.")) }
            if let text = source.text, Rewrite.isOrder(t, text) {
                if Rewrite.isAway(t) { return self.put(ui("Press Delete for that. It is still selected", "Appuyez sur Suppr pour cela. Le texte est toujours sélectionné")) }
                return self.begin(t, quick: false, marked: text, markedTarget: source.target, accepted: accepted)
            }
            self.rewrote = .distantPast
            let words = self.prefs.vocabulary.mendingNames(release?.text ?? "", for: self.tongue)
            self.write(words, heldIn: source.target, release: release)
        }
    }
    /// A text was changed with the key not long ago, and nothing was done since.
    private var canUndo: Bool { Date().timeIntervalSince(rewrote) < 300 }
    private var pen = false
    @ObservationIgnored private var penDone = false
    @ObservationIgnored private var penOpenedMic = false
    @ObservationIgnored private var rewrote = Date.distantPast
    @ObservationIgnored private var checkingPen: UUID?
    @ObservationIgnored private var penCheck: Task<(safe: Bool, source: PenSource?), Never>?
    @ObservationIgnored private var marked: PenSource?
    private(set) var penName = ""                               // empty: every one of these keys is taken

    // MARK: a job

    /// `marked`: the goal says how to change this selected text.
    private func begin(_ goal: String, quick: Bool, of: Int? = nil, after: Watch? = nil, fix: Slips.Fix? = nil, more: Bool = false, marked: String? = nil, markedTarget: Dictation.Target? = nil, alone: Bool = false, accepted: ContinuousClock.Instant = .now, reply: Next.Reply? = nil) {
        cancelMCPStart()
        liveMic?.interruptReply()
        let owner = reply ?? replyOwner
        jobVoice = owner.token(current: voice.replyID)
        unasked = alone
        if !quick { discardCount(); rewrote = .distantPast }
        let countStart = countVersion
        let direct = !alone && of == nil && after == nil && fix == nil && marked == nil
        let privateSearch = marked == nil && Reflexes.conflictingSearch(goal)
        let sensitiveNote = marked == nil && Reflexes.sensitiveMemory(goal)
        if !privateSearch, !sensitiveNote, marked == nil, !(direct && pilot.continuesPlan(goal)), let o = helpers.asked(goal) {
            pilot.forgetPlan()
            chain = of; return help(o, goal, from: owner)
        }
        let more = more || of != nil && of == chain; chain = of; doing = goal; mending = fix
        voice.hush(); pilot.arm(); halting = false; trying = quick; streamed = ""
        let preview = quick ? receipt : nil, pen = writer?.task
        let place = preview?.place ?? ears.place
        trial = quick ? (goal, place, nil, false) : nil
        if !quick { undoable = false; phase = .working; since = Date(); line = goal; sub = ""; yours = true; took = ""; failed = false }
        let app = NSWorkspace.shared.frontmostApplication?.localizedName ?? ""
        job = Task {
            await pen?.value                                // what was dictated before is written first
            // No model has been asked yet. Settings may have cleared the
            // conversation while dictation was finishing.
            let past = talk
            jobBrainChanged = false
            brains.beginJob()
            let o = await Task.detached { [pilot, ears] () async -> Pilot.Outcome? in
                // A correction can arrive while we wait for the previous
                // dictation. A preview must leave that transcript untouched.
                if let preview, preview !== ears.latest { return nil }
                if let after { return await pilot.follow(after, talk: past, armed: true) }
                return await pilot.run(goal, talk: past, quick: quick, armed: true, more: more, fix: fix, marked: marked, markedTarget: markedTarget, direct: direct)
            }.value
            brains.done()
            await withCheckedContinuation { c in DispatchQueue.main.async { c.resume() } }          // everything it told on the way has arrived by now
            let shown = trial?.shown == true
            job = nil; trying = false; trial = nil; renewIfStale()
            guard let o else {                              // not a short command after all; the pause decides
                if halting { halting = false; rested(); overlay.clear(); put(open ? ui("Stopped", "Arrêté") : ""); finishPush() } else if shown || busy { begin(goal, quick: false, fix: fix, accepted: accepted, reply: owner) }
                return
            }
            if quick { discardCount(); asked = goal }
            if direct, !quick, !more, o.status == .done, let count = o.folderCount {
                offerCount(count, version: countStart)
            }
            // A failed rewrite must never turn the previous job into a spoken undo.
            rewrote = marked != nil && !halting && o.status == .done && o.undo ? Date() : .distantPast
            // The next model call includes recent talk. Keep the private query out of it.
            let recorded = sensitiveNote ? ui("Private note") : privateSearch ? ui("Private search") : goal
            finish(recorded, o, app, quick && !shown && !halting && o.status != .stopped ? place : nil, accepted: accepted)
        }
    }

    /// For the helpers. They work beside everything else, so nothing waits for them.
    private func help(_ o: Helpers.Order, _ goal: String, from captured: Next.Reply) {
        voice.hush(); trying = false; trial = nil; failed = false; undoable = false; rested()
        guard Helpers.points(o) else { return helped(goal, helpers.obey(o, searches: prefs.brain.searches), from: captured) }
        put(ui("One moment", "Un instant"))
        let desktop = desktop
        Task {                                              // "these three laptops": what is in front goes along, unless it is private
            let window = await Task.detached { () -> String? in
                guard let s = desktop.current()?.twin(), (try? s.read()) != nil else { return nil }
                return "\(s.title) in \(s.app)\n\(s.text.flat)"
            }.value
            guard let window else { return tell(ui("I can't read the window in front, so I don't know what you mean. Name it, and I'll have a helper look.", "Je n'arrive pas à lire la fenêtre au premier plan, je ne sais donc pas ce que vous voulez dire. Nommez-la et je demanderai à un assistant d'y jeter un œil."), bad: true, aloud: captured.token(current: voice.replyID) != nil) }
            helped(goal, helpers.obey(o, window: window, searches: prefs.brain.searches), from: captured)
        }
    }
    private func helped(_ goal: String, _ r: Helpers.Reply, from captured: Next.Reply) {
        var say = r.say, out: String?, language = Tongue.en
        switch r.deed {
        case .none: break
        case .read: out = r.helper.map { Helpers.spoken($0.answer, language: tongue) }
        case .copy: if let h = r.helper { copy(h) }
        case .save:
            if let h = r.helper {
                do {
                    say = try Helpers.saveReply(language: tongue) { try keep(h) }
                    language = noticeVoice
                } catch { say = "\(error)".capital + "." }
            }
        case .show: show("helpers")
        }
        // What a helper found is from the web. It is read out, and not passed on to the brain that writes steps.
        talk += ["user: \(goal)", "assistant: \(say)"]; talk = talk.suffix(12)
        history.insert(Record(goal: goal, say: say, status: .answer, steps: [], ms: 0, usedModel: false, app: "", startedHelper: r.startedHelper), at: 0)
        if history.count > 500 { history.removeLast(history.count - 500) }
        store.save("history", history)
        put(say)
        if captured.token(current: voice.replyID, explicit: out != nil) != nil {
            if let out { voice.say(out, voice: prefs.voice, tongue, speed: prefs.voiceSpeed) } else { speak(say, by: language) }          // explicitly requested even when the voice is off
        }
        if !speaking { finishPush() }
    }
    func stopReading() { approvalVoice = nil; liveMic?.interruptReply(); voice.stopReplies() }
    func read(_ h: Helper) { voice.hush(); voice.say(Helpers.spoken(h.answer, language: tongue), voice: prefs.voice, tongue, speed: prefs.voiceSpeed) }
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
    private func after(_ place: CMTime) {
        receipt = nil; tried = ""; ears.cut(place, tell: false)
        if let current = ears.latest { hear(current) }
    }
    private func rested() { if phase == .working || phase == .holding { phase = open ? .listening : .asleep } }

    /// `place`: what was said after it, while the job ran, is still to come.
    private func finish(_ goal: String, _ o: Pilot.Outcome, _ app: String, _ place: CMTime?, accepted: ContinuousClock.Instant) {
        rested()
        let timing = Record.Timing(o, since: accepted)
        took = o.status == .ask || timing.elapsedMS < 50 ? "" : String(format: "%.1f s", Double(timing.elapsedMS) / 1000)
        let words = o.say.isEmpty ? o.status == .stopped ? ui("Stopped", "Arrêté") : o.steps.last ?? ui("Done", "Terminé") : o.say
        failed = o.status == .error
        line = words; sub = ""; yours = false; shownAt = Date(); undoable = o.undo && o.status != .stopped; undoAt = Date(); streamed = ""
        let kept = o.kept ?? words                        // what was read from the clipboard or a document is shown, and not written down
        if !jobBrainChanged { talk += ["user: \(goal)", "assistant: \(kept)"]; talk = talk.suffix(12) }
        // Keep local action, failure and Stop receipts visible.
        if jobBrainChanged && o.usedModel && o.status == .answer {
            put(ui("Model changed. Skipped the previous reply.", "Modèle modifié. Réponse précédente ignorée."))
        }
        let saved = o.kept ?? ChessReport.history(words, later: o.onReturn)
        let record = Record(goal: goal, say: saved, status: o.status, steps: o.historySteps, ms: o.ms, usedModel: o.usedModel, app: app, timing: timing)
        history.insert(record, at: 0)
        if let later = o.onReturn, o.kept == nil { chessReport.remember(record.id, deferred: later) }
        if history.count > 500 { history.removeLast(history.count - 500) }
        store.save("history", history)
        overlay.rest()
        let speech = jobBrainChanged && o.usedModel ? nil : speakReceipt(o.resultSpeech(redirected: instead), by: o.usedModel && !instead ? tongue : .en, localOnly: o.localSpeechOnly)
        let left = Turns.left(waiting, o.status, chain: chain, corrected: instead); waiting = left.waits
        late += left.lost.map { Voice.Notice(text: $0, language: .en, reply: prefs.speaks && !quiet ? jobVoice : nil) }
        if !jobBrainChanged { past = (goal, o, mending, Date(), speech) }
        if let m = fixing, instead, let i = waiting.firstIndex(where: { $0.goal == m.goal }) { waiting[i].fix = Slips.fix(goal, steps: o.steps, granted: o.granted, over: isOver(o), exact: m.exact, before: mending) }
        fixing = nil; instead = false
        if let place { after(place) }                       // last, so that a "stop" in it has the last word
        if woken { endAfter = o.status != .ask }            // it asked something back, and nobody holds a key. With the answer done, the microphone closes after all
        if waiting.isEmpty { if !speaking { finishPush() }; if open { names() } } else { next() }
    }
    /// A released key ends capture. A wake job ending does not end the
    /// speaker's sentence. Leave live receipts to hear() and the normal tick.
    private func finishPush() {
        func free() -> Bool { endAfter && !settling && job == nil && !busy && !speaking && turn == nil }
        guard free() else { return }
        var closing: Task<Void, Never>?
        if woken {
            guard voice.wakeReplies.isEmpty, Date() >= deaf, !beginning.waiting(), let task = ears.closeWakeIfIdle() else { return }
            closing = task
        } else if !heard.isEmpty {
            commit(finishing: true)
            guard free() else { return }
        }
        let l = !yours && line == ui("Listening") ? "" : line, t = took, u = undoable
        hangUp(keep: true, closing: closing)
        undoable = u; line = l; took = t; shownAt = Date()
    }
    /// An answer is spoken to its end before the next thing begins.
    private func next() {
        guard !waiting.isEmpty, job == nil, !speaking, !pen else { return }          // a question of a job must not hear what is dictated with the key
        guard let i = turn else { return finishPush() }
        // The owner may have returned while we were still playing.
        if let result = returned(waiting[i]) {
            let n = waiting.remove(at: i)
            tell(result, aloud: n.reply.token(current: voice.replyID) != nil)
            if waiting.isEmpty && !speaking { finishPush() }
            return
        }
        let resume = !waiting[i].alone && waiting[i].after == nil && waiting[i].fix == nil && pilot.continuesPlan(waiting[i].goal)
        if !resume, waiting[i].of == nil, let r = services.routine(for: waiting[i].goal) {
            let expanded = steps(of: r, from: waiting[i])
            waiting.replaceSubrange(i...i, with: expanded)
            return next()
        }
        let n = waiting.remove(at: i)
        begin(n.goal, quick: false, of: n.of, after: n.after, fix: n.fix, more: n.fix?.isOne == true, alone: n.alone, accepted: n.accepted ?? .now, reply: n.reply)
    }
    /// The one whose turn it is. What is due by itself waits until nobody dictates or speaks.
    private var turn: Int? { Turns.next(waiting, writing: dictating || talking) }
    @ObservationIgnored private var unasked = false              // the job that runs began by itself, so what is dictated meanwhile still goes where it was said
    private func steps(of r: Routine, from request: Next) -> [Next] {
        runs += 1
        return request.expanded(r.goals, run: runs)
    }

    func awayFromKeyboard() {
        disableSkills()
        retireMCP()
        // Locking an idle Mac pauses the checks. It does not withdraw an
        // earlier request for a follow-up when the owner is back.
        if job != nil || speaking || dictating || phase == .holding { interrupt(cancelActions: false) }
    }

    func stop() {
        if liveMic != nil { hangUp() }
        chessReport.cancel(); interrupt(cancelActions: true)
    }

    private func interrupt(cancelActions: Bool, keepingSpeech: Bool = false) {
        discardHints()
        pendingStop = nil
        discardCount()
        cancelMCPStart()
        for w in watches where (cancelActions ? w.canAct : w.presses) { remove(w) }
        for n in waiting { n.after?.drop() }
        for lost in Turns.lost(waiting) { late.append(.init(text: lost, language: .en, reply: nil)) }
        waiting = []; beginning.clear(); pilot.forgetOpenedApp(); instead = false; fixing = nil; chain = nil; dictating = false; written = [:]; book += 1; sheet += 1; tried = ""; aiming = nil
        if !keepingSpeech { receipt = nil; if open { ears.cut() } }
        if pen { hangUp() }
        overlayEpoch.wrappedValue &+= 1
        overlay.clear()
        halting = job != nil; stopReading(); pilot.stopRolling(); pilot.halt(); pilot.dropChoice()
        if phase == .holding { reply(false) }
        if job == nil { put(open ? ui("Stopped", "Arrêté") : "") } else { line = ui("Stopping", "Arrêt en cours"); yours = false }
    }

    func register(_ w: Watch) {
        // The worker emits its event asynchronously. Stop can run before
        // delivery even after the worker has checked the available space.
        if w.cancelled || (w.canAct && (halting || pilot.halted || locked)) { w.drop(); return }
        for o in watches where o.same(as: w) { remove(o) }
        watches.append(w)
    }

    private func on(_ e: Pilot.Event, epoch: UInt64) {
        if halting || epoch != overlayEpoch.wrappedValue {
            switch e {
            case .touch, .mark, .numbers, .grid, .unmark: return
            default: break
            }
        }
        switch e {
        case .began: if trial?.began == nil { trial?.began = Date() }
        case .thinking: if phase == .working { sub = guest.map { ui("Thinking, for \($0)", "Réflexion, pour \($0)") } ?? ui("Thinking", "Réflexion") }
        case .step(let what, let ok, _): if ok { line = what; sub = guest.map { ui("For \($0)", "Pour \($0)") } ?? ""; yours = false; shownAt = Date(); took = "" }
        case .touch(let r, let amber): overlay.touch(r, amber: amber)
        case .mark(let r, let name): overlay.mark(r, name)
        case .unmark: overlay.unmark()
        case .numbers(let all): overlay.numbers(all)
        case .grid(let cells): overlay.grid(cells)
        case .said(let s):
            guard phase == .working, !halting, !jobBrainChanged, guest == nil, fixing == nil else { return }
            streamed += (streamed.isEmpty ? "" : " ") + s; line = streamed; sub = ""; yours = false; shownAt = Date(); speakResult(s, by: tongue)
        case .watch(let w): register(w)
        case .drop(let w): remove(w)
        case .unwatch: for w in watches { w.drop() }; watches = []; waiting.removeAll { $0.after != nil }
        case .released: overlay.release()
        case .hold, .repair: break
        }
    }

    // MARK: asking

    @ObservationIgnored private var admission: UUID?
    @ObservationIgnored private var creationQuestion: UUID?

    private func reviewEarlierCreation(_ review: CreationJournal.Review) async -> Bool {
        let list: (String, String)
        switch review.resource {
        case .compute: list = ("instances and servers", "Instanzen und Server")
        case .cluster: list = ("clusters", "Cluster")
        case .database: list = ("databases", "Datenbanken")
        case .deployment: list = ("deployments", "Bereitstellungen")
        case nil: list = ("resources", "Ressourcen")
        }
        return await ask("An earlier Create on \(review.site) is unconfirmed. Have you checked the list of \(list.0)? Click Yes to clear the warning. This won't submit a new request.",
                         caption: "Eine frühere Erstellung auf \(review.site) ist unbestätigt. Haben Sie die Liste für \(list.1) geprüft? Mit Ja schließen Sie die Warnung. Es wird kein neuer Auftrag gesendet.",
                         reviewingCreation: true)
    }
    private func approveAction(_ what: String) async -> Bool {
        let skill = GermanText.approvalIsSkill
        if skill { guard case .ready = guides else { return false } }
        return await ask(what, caption: GermanText.approvalCaption, requiresClick: GermanText.approvalRequiresClick, skill: skill)
    }

    private func ask(_ step: String, caption: String? = nil, admissionPrompt: Bool = false,
                     requiresClick: Bool = false, skill: Bool = false, reviewingCreation: Bool = false) async -> Bool {
        if halting { return false }
        discardCount()
        let manual = requiresClick || skill || reviewingCreation
        if manual && (locked || guest != nil || !reviewingCreation && !prefs.brain.supportsLocalTools) { return false }
        cancelMCPStart()
        // An approval takes ownership of the next press even when a quick
        // selection asks before it would have been promoted on the timer.
        if trying { trial?.shown = true; trying = false }
        if endAfter { settling = false }
        let wasLive = liveMic != nil
        if wasLive {
            // Retire playback, streams and queued replies with the old call.
            // Never renew a job that was already silenced before the question.
            let keepReceipt = job != nil && guest == nil && jobVoice == voice.replyID && open && !muted && prefs.speaks && !quiet && !locked
            hangUp(keep: true)
            if keepReceipt { approvalVoice = voice.replyID }
        }
        questionID = UUID(); wants = step; buttonRequired = manual || prefs.buttonApprovals || wasLive
        creationQuestion = reviewingCreation ? questionID : nil
        mcpQuestion = manual && !skill && !reviewingCreation ? questionID : nil
        skillQuestion = skill ? questionID : nil
        if admissionPrompt { admission = questionID }
        let prompt: GermanText.Prompt = reviewingCreation ? .creation : skill ? .skill : manual ? .mcp : buttonRequired ? .click : .standard
        let copy = GermanText.approval(step, caption: caption, guest: guest, language: tongue, prompt: prompt)
        AccessibilityNotification.Announcement(copy.announcement).post()
        phase = .holding; question = copy.display; line = ui("Should I do this?"); sub = answerHint; yours = false
        receipt = nil; ears.cut(question: true)            // a yes from before the question does not count
        NSSound(named: "Pop")?.play()
        if let spoken = copy.spoken, open && !quiet && prefs.speaks && !NSWorkspace.shared.isVoiceOverEnabled {
            voice.sayLocal(spoken, voice: prefs.voice, copy.voice, speed: prefs.voiceSpeed)
        }
        // Start the click-entry delay only once setup (including cold NSSound init) has finished and the prompt is ready to render.
        askedAt = .now
        return await withCheckedContinuation { answer = $0 }
    }
    /// The view or menu that started the click owns the answer, even if
    /// the next prompt has exactly the same words. Keep the entry delay too.
    func click(_ yes: Bool, asked: UUID) { reply(yes, clicked: asked) }
    func reply(_ yes: Bool, clicked: UUID? = nil) {
        guard let a = answer else { return }
        if yes, mcpQuestion == questionID || skillQuestion == questionID || creationQuestion == questionID, !approvalExpired {
            guard !locked, clicked == questionID, NSApp.currentEvent?.cgEvent?.getIntegerValueField(.eventSourceUserData) != Fingers.mark else { return }
        }
        if let clicked {
            guard phase == .holding, clicked == questionID, !yes || askedAt.duration(to: .now) > .milliseconds(600) else { return }
        } else if yes, buttonRequired, !approvalExpired {
            // All transcripts, including delayed ones, arrive without a click.
            sub = answerHint
            return
        }
        // A delayed timer tick must not leave a stale prompt open to a click or a spoken yes.
        let accepted = yes && !approvalExpired
        answerPress = nil; ears.answered(); receipt = nil; tried = ""
        mcpQuestion = nil; skillQuestion = nil; creationQuestion = nil; answer = nil; question = ""; phase = .working; line = accepted ? ui("On it", "Je m'en occupe") : ui("Leaving it", "Je laisse tomber"); sub = ""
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
    private var idle: Bool { (phase == .asleep || phase == .listening) && job == nil && guest == nil && answer == nil && !trying && !opening && !pen && !dictating && !speaking && !settling && waiting.isEmpty && !talking && !locked && mcpDialog == nil }
    private func passing(_ what: String) { if idle { put(what) } }
    /// May this program come in? Asked once, until TerpPilot is quit. Nothing: the user is busy.
    private func admit(_ who: Caller) async -> Bool? {
        guard idle, prefs.outside else { return nil }
        halting = false
        let file = who.path.isEmpty ? "" : ui(" Its file is \(who.path.cut(200)).", " Son fichier est \(who.path.cut(200)).")
        let allowed = await ask(ui("Let “\(who.name)” read your windows and work in them, until TerpPilot is quit.\(file)", "Autoriser « \(who.name) » à lire vos fenêtres et à y travailler jusqu'à la fermeture de TerpPilot.\(file)"), admissionPrompt: true)
        let yes = allowed && admission == questionID && prefs.outside
        admission = nil
        rested(); instead = false; put(yes ? ui("\(who.name) may use this Mac", "\(who.name) peut utiliser ce Mac") : open ? ui("Listening") : "")
        return yes
    }
    /// A goal of another program. It gets nothing of what the user said, is not read out, and is not among the user's own requests.
    private func visit(_ goal: String, _ who: String) async -> Pilot.Outcome? {
        guard idle else { return nil }
        discardCount()
        guest = who; chain = nil; pilot.arm(); halting = false; undoable = false; streamed = ""
        phase = .working; since = Date(); line = goal; sub = ui("For \(who)", "Pour \(who)"); yours = false; took = ""; failed = false
        let pen = writer?.task
        return await withCheckedContinuation { (c: CheckedContinuation<Pilot.Outcome?, Never>) in
            job = Task {
                await pen?.value
                let o = await Task.detached { [pilot] in await pilot.run(goal, armed: true, guest: true) }.value
                brains.done()
                await withCheckedContinuation { d in DispatchQueue.main.async { d.resume() } }          // everything it told on the way has arrived by now
                job = nil; guest = nil; renewIfStale(); rested(); overlay.rest()
                if let o {
                    line = o.status == .stopped ? ui("Stopped", "Arrêté") : o.say.isEmpty ? o.steps.last ?? ui("Done", "Terminé") : o.say
                    sub = ui("For \(who)", "Pour \(who)"); yours = false; shownAt = Date(); failed = o.status == .error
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
        line = ui("Stopping", "Arrêt en cours"); sub = guest.map { ui("For \($0)", "Pour \($0)") } ?? ""; yours = false
    }
    /// What Claude Code has to be told, once.
    var gateLine: String { "claude mcp add terppilot -- \(Outside.quoted(Bundle.main.executablePath ?? "/Applications/TerpPilot.app/Contents/MacOS/TerpPilot")) --mcp" }
    var gateBook: URL { Reception.Book(store).file }

    // MARK: waiting for something in a window

    /// The trigger has fired. Time spent behind another task or dictation
    /// counts from here, not from when the watch or schedule was created.
    func enqueueDue(_ goal: String, after watch: Watch? = nil) {
        guard !locked else {
            announce(ui("I did not do this, because the Mac was locked: \(goal.cut(80))", "Je n'ai pas fait cela, car le Mac était verrouillé : \(goal.cut(80))"), from: voice.replyID, by: noticeVoice)
            return
        }
        waiting.append(Next(goal: goal, after: watch, due: watch == nil, accepted: .now, reply: replyOwner))
    }

    private func lookOut() {
        looking = true; lookedAt = Date()
        let all = watches.filter { $0.isDue() }
        if all.isEmpty { looking = false; return }
        let captured = voice.replyID
        Task {
            let news = await Task.detached { all.map { ($0.id, $0.look()) } }.value
            looking = false
            for (id, n) in news where watches.contains(where: { $0.id == id }) {
                switch n {
                case .nothing: break
                case .happened(let t):
                    let w = watches.first { $0.id == id }
                    watches.removeAll { $0.id == id }; NSSound(named: "Glass")?.play(); announce(t, from: captured)
                    guard let w, !w.cancelled, let goal = w.goal else { break }
                    enqueueDue(goal, after: w)
                case .lost(let t): watches.removeAll { $0.id == id }; announce(t + ".", from: captured)
                }
            }
        }
    }
    func remove(_ w: Watch) { w.drop(); watches.removeAll { $0.id == w.id } }
    func undo() { guard !busy, job == nil else { return }; undoable = false; begin("undo that", quick: false) }

    // MARK: telling

    private func put(_ l: String, _ s: String = "") { line = l; sub = s; yours = false; took = ""; shownAt = Date() }
    private var noticeVoice: Tongue { tongue == .fr ? .fr : .en }
    private func speechFailure(_ reason: String) {
        let notice = GermanText.speechNotice(reason, language: tongue)
        tell(notice.text, bad: true, by: notice.voice)
    }
    private func tell(_ text: String, bad: Bool = false, aloud: Bool = true, by language: Tongue? = nil) {
        failed = bad; put(text)
        if aloud { speak(text, by: language ?? noticeVoice) }
    }
    private func speakReceipt(_ text: String?, by who: Tongue, localOnly: Bool) -> UUID? {
        defer { approvalVoice = nil }
        guard let text else { return nil }
        guard let owner = approvalVoice else { return speakResult(text, by: who, localOnly: localOnly) }
        guard !open, !opening, !halting, !locked, prefs.speaks, !quiet else { return nil }
        return voice.result(text, from: owner, voice: prefs.voice, who, speed: prefs.voiceSpeed,
                            wakeCall: nil, listening: false, localOnly: true)
    }
    /// Preserve the spoken result without masking a second request with our echo.
    /// Approval prompts never go through this queue.
    private func speakResult(_ text: String, by who: Tongue, localOnly: Bool = false) -> UUID? {
        guard !text.isEmpty, !halting, !locked, prefs.speaks, !quiet else { return nil }
        if let mic = liveMic, !localOnly, jobVoice == voice.replyID, open, !muted, !woken {
            let owner = voice.replyID
            if mic.say(text, unheard: { [weak self, weak mic] in
                guard let self, let mic, self.liveMic === mic, self.jobVoice == owner, self.voice.replyID == owner,
                      self.open, !self.muted, !self.quiet, !self.locked, !self.halting, self.prefs.speaks else { return }
                self.sub = ui("Mac voice. End the call and click the mic to restart ChatGPT voice.", "Voix Mac. Terminez l'appel et cliquez sur le micro pour relancer la voix ChatGPT.")
                _ = self.voice.result(text, from: owner, voice: self.prefs.voice, who, speed: self.prefs.voiceSpeed,
                                      wakeCall: nil, listening: false, localOnly: true)
            }) { return nil }
            sub = ui("Mac voice. End the call and click the mic to restart ChatGPT voice.", "Voix Mac. Terminez l'appel et cliquez sur le micro pour relancer la voix ChatGPT.")
            return voice.result(text, from: jobVoice, voice: prefs.voice, who, speed: prefs.voiceSpeed,
                                wakeCall: nil, listening: false, localOnly: true)
        }
        return voice.result(text, from: jobVoice, voice: prefs.voice, who, speed: prefs.voiceSpeed,
                            wakeCall: woken ? round : nil, listening: woken && wakeInput, localOnly: localOnly)
    }
    /// Terp's own lines are English, and an English voice reads them. What a brain wrote is in the language of the user.
    private func speak(_ t: String, by who: Tongue = .en) { if prefs.speaks && !quiet { voice.say(t, voice: prefs.voice, who, speed: prefs.voiceSpeed) } }
    func sample(_ id: String, speed: Double? = nil) { voice.preview(tongue.sample, voice: id, tongue, speed: speed ?? prefs.voiceSpeed) }

    /// Every other second: is there something they want to tell or do by themselves?
    private func askKnacks() {
        guard !askingKnacks, prefs.ready, Date().timeIntervalSince(askedKnacks) > 2 else { return }
        askingKnacks = true; askedKnacks = Date()
        let captured = voice.replyID
        Task {
            let all = await Task.detached { [services] in services.dueKnacks() }.value, shown = await Task.detached { [store] in AgendaKnack.shown(store) }.value
            askingKnacks = false
            if plans != shown { plans = shown }
            for d in all {
                switch d {
                case .say(let t): announce(t, from: captured)
                case .ring(let t): for k in 0..<3 { DispatchQueue.main.asyncAfter(deadline: .now() + Double(k) * 1.1) { NSSound(named: "Glass")?.play() } }; announce(t, from: captured)
                case .run(let goal): enqueueDue(goal)
                }
            }
        }
    }
    @ObservationIgnored private var askingKnacks = false
    @ObservationIgnored private var askedKnacks = Date.distantPast
    @ObservationIgnored private var late: [Voice.Notice] = []
    private func ring(_ a: Alarm) {
        for k in 0..<3 { DispatchQueue.main.asyncAfter(deadline: .now() + Double(k) * 1.1) { NSSound(named: "Glass")?.play() } }
        let what = a.what.isEmpty ? ui("Your timer is done", "Votre minuteur est terminé") : a.what.hasPrefix("to ") ? ui("Time \(a.what)", "C'est le moment : \(a.what)") : ui("Time for \(a.what)", "C'est l'heure : \(a.what)")          // "Time to call mom"
        announce(what, from: voice.replyID, by: noticeVoice)
    }
    private var wakeInput: Bool { ears.pendingSpeech || beginning.waiting() }
    /// Leave a wake follow-up and its pending reply ahead of unrelated announcements.
    private var talking: Bool { pen || !heard.isEmpty || woken && (wakeInput || !voice.wakeReplies.isEmpty) }
    private func announce(_ what: String, from captured: UUID, by language: Tongue = .en, helper: Helpers.Completion? = nil) {
        if let helper, !helpers.isCurrent(helper) { return }
        let notice = Voice.Notice(text: what, language: language, reply: prefs.speaks && !quiet ? captured : nil, helper: helper)
        if busy || speaking || locked || talking { late.append(notice) }
        else { showNotices([notice]) }
    }
    private func showNotices(_ pending: [Voice.Notice]) {
        let notices = pending.filter { $0.helper.map(helpers.isCurrent) ?? true }
        guard !notices.isEmpty else { return }
        put(notices.map(\.text).joined(separator: ". "))
        if prefs.speaks && !quiet { voice.sayNotices(notices, voice: prefs.voice, speed: prefs.voiceSpeed) }
    }

    // MARK: from the window

    func forget(_ note: String) {
        if !services.remove(note: note) {
            tell(ui("I couldn't remove that note. Try again.", "Je n’ai pas pu supprimer cette note. Réessayez."), bad: true, aloud: false)
        }
    }
    func look(at s: Shut) { services.remove(shut: s) }
    /// Gives what is wrong with it, if anything is.
    func neverLook(at name: String) -> String? { do { try services.shut(name); return nil } catch { return "\(error)".capital + "." } }
    func addVocabulary(term: String, spoken: String) -> String? {
        var next = prefs.vocabulary
        do { try next.add(term: term, spoken: spoken, for: prefs.language); prefs.vocabulary = next; return nil }
        catch { return "\(error)".capital + "." }
    }
    func removeVocabulary(_ id: UUID) {
        var next = prefs.vocabulary
        next.remove(id: id, for: prefs.language)
        prefs.vocabulary = next
    }
    func clearVocabulary() {
        var next = prefs.vocabulary
        next.clear(for: prefs.language)
        prefs.vocabulary = next
    }
    func remove(_ r: Routine) { services.remove(routine: r.id) }
    func remove(_ a: Alarm) { services.remove(alarm: a.id) }
    func remove(_ p: Planned) {
        do { try AgendaKnack.cancel(p.id, store) } catch { tell("\(error)".capital + ".", bad: true, aloud: false) }
        plans = AgendaKnack.shown(store)
    }
    func keep(_ r: Routine) { services.put(r) }
    func run(_ r: Routine, accepted: ContinuousClock.Instant = .now) {
        guard !busy, job == nil else { return }
        if waiting.isEmpty { voice.hush(); put(r.name.capital) }
        waiting += steps(of: r, from: Next(goal: r.name, accepted: accepted, reply: replyOwner))
        next()
    }
    /// The files are changed already. This is what the app still has of it.
    private func forgot(_ scope: Helpers.Removal) {
        history = store.load("history", []); talk = []; written = [:]; stale = true; renewIfStale()
        helpers.forget(scope)
        late.removeAll { $0.helper.map { !helpers.isCurrent($0) } ?? false }
    }
    /// One of them. What a brain still remembers of it goes, too.
    func remove(_ r: Record) { history.removeAll { $0.id == r.id }; store.save("history", history); talk = []; stale = true; renewIfStale() }
    func save(_ r: Record) {
        do { NSWorkspace.shared.activateFileViewerSelecting([try r.save(in: FileManager.default.homeDirectoryForCurrentUser.appendingPathComponent("Downloads"))]) } catch { tell("\(error)".capital + ".", bad: true, aloud: false) }
    }
    func clearHistory() { history = []; talk = []; brains.reset(); store.save("history", history) }
    func renew() { disableSkills(); brains.reset() }
    /// TerpPilot ends, and whatever it started with it.
    func quit() { disableSkills(); cancelMCPStart(); mcpHub.closeAll(); helpers.close(); brains.reset() }

    // MARK: local tools

    var mcpConfigURL: URL { store.folder.appendingPathComponent("mcp.json") }
    private(set) var setupOriginal: Preferences?
    private(set) var setupRevision = UUID()
    private var pendingKeys: [String: String] = [:]
    private(set) var setupError: String?

    func pendingKey(_ slot: String) -> String? { pendingKeys[slot] }
    var setupRemovals: [String] { pendingKeys.filter { $0.value.isEmpty }.keys.sorted() }
    func stageKey(_ slot: String, _ key: String) {
        guard setupOriginal != nil else { return }
        pendingKeys[slot] = key
        setupRevision = UUID()
    }
    private var freeForSettings: Bool { prefs.ready && idle && !open && !pilot.rolling && writer?.sheet != sheet }
    var canRestartSetup: Bool { freeForSettings && watches.isEmpty && !looking }
    var canStartMCP: Bool { prefs.brain.supportsLocalTools && freeForSettings }

    func restartSetup() {
        guard canRestartSetup, setupOriginal == nil else { return }
        setupRevision = UUID()
        setupOriginal = prefs
        prefs.ready = false
    }

    func cancelSetup() {
        guard let original = setupOriginal else { return }
        prefs = original
        setupOriginal = nil
        setupRevision = UUID()
        pendingKeys.removeAll()
        setupError = nil
    }

    func completeSetup(keys: SetupKeys = Keychain.setup) {
        setupRevision = UUID()
        guard let original = setupOriginal else { prefs.ready = true; return }
        var chosen = prefs
        var slots: [String] = []
        if chosen.brain == .server { slots.append(Keychain.server(chosen.serverAddress)) }
        if chosen.brain == .anthropic { slots.append("anthropic") }
        let voiceSlot = Keychain.speechVoice(chosen.speechServer.effectiveTTSAddress)
        // Removing a reply key also disables its provider. Keep explicit deletions
        // shown on the confirmation page even when that provider is now off.
        let removals = setupRemovals
        slots.removeAll { removals.contains($0) }
        slots.append(contentsOf: removals)
        // Write the selected voice credential last. A failed model change must
        // never activate a draft speech destination, even briefly.
        if chosen.speechServer.ttsEnabled && !removals.contains(voiceSlot) { slots.append(voiceSlot) }
        let refreshVoice = chosen.speechServer.ttsEnabled && pendingKeys[voiceSlot] != nil && original.speechServer == chosen.speechServer
        let changes = slots.compactMap { slot in pendingKeys[slot].map { (slot, $0) } }
        do {
            try keys.commit(changes)
        } catch SetupKeys.Failure.incomplete {
            setupError = ui("Some keys could not be restored. Cancel only restores settings. Check your model and reply keys in Keychain.", "Certaines clés n'ont pas pu être restaurées. Annuler ne restaure que les réglages. Vérifiez vos clés de modèle et de réponse dans le Trousseau.")
            return
        } catch SetupKeys.Failure.changed {
            setupError = ui("A saved key changed during setup. Check your keys before trying again.", "Une clé enregistrée a changé pendant la configuration. Vérifiez vos clés avant de réessayer.")
            return
        } catch {
            setupError = ui("Could not confirm the key changes. Check Keychain access and try again.", "Impossible de confirmer les modifications de clés. Vérifiez l'accès au Trousseau et réessayez.")
            return
        }
        if changes.contains(where: { !$0.0.hasPrefix("speech-voice ") }) { renew() }
        // Compare against the pre-wizard settings and apply side effects only once.
        cancelSetup()
        chosen.ready = true
        prefs = chosen
        if refreshVoice { applySpeechServer() }
    }

    private func cancelMCPStart() {
        guard let dialog = mcpDialog else { return }
        mcpDialog = nil
        if NSApp.modalWindow === dialog.window { NSApp.abortModal() }
    }

    private func retireMCP() {
        cancelMCPStart()
        mcpHub.update([])
        mcpSession.retire()
        mcpStatus = [:]
        if mcpQuestion == questionID { reply(false) }
    }

    func reloadMCP() {
        retireMCP()                 // even a failed reload revokes the previous session
        mcpSession = MCPSession()
        guard !locked, NSApp.isActive else { mcpFile = .unread; return }
        do {
            mcpSession = MCPSession(try MCPServerConfig.load(from: mcpConfigURL))
            mcpFile = .loaded
        } catch {
            mcpFile = FileManager.default.fileExists(atPath: mcpConfigURL.path) ? .invalid : .missing
        }
    }

    func stopMCP(_ server: MCPServerConfig, from revision: UUID) {
        guard mcpSession.change(server, from: revision, enabled: false) else { return }
        cancelMCPStart()
        mcpHub.update(mcpSession.servers)
        mcpStatus = mcpHub.status()
        if mcpQuestion == questionID { reply(false) }
    }

    /// The assistant cannot approve its own startup through a task, a
    /// transcript or a queued click. Nothing is re-read after the review.
    func reviewMCP(_ server: MCPServerConfig, from revision: UUID) {
        guard canStartMCP, NSApp.isActive, NSApp.keyWindow != nil, mcpDialog == nil,
              NSApp.currentEvent?.cgEvent?.getIntegerValueField(.eventSourceUserData) != Fingers.mark,
              revision == mcpSession.revision, !server.enabled, mcpSession.servers.contains(server),
              let dialog = MCPSettings.confirmation(server, german: tongue == .de) else { return }
        discardCount()
        mcpDialog = dialog
        let center = NotificationCenter.default
        let observer = center.addObserver(forName: NSApplication.didResignActiveNotification, object: NSApp, queue: .main) { [weak self] _ in
            MainActor.assumeIsolated { self?.cancelMCPStart() }
        }
        let since = ContinuousClock.now
        let response = dialog.runModal()
        center.removeObserver(observer)
        guard mcpDialog === dialog else { return }
        mcpDialog = nil
        guard response == .alertSecondButtonReturn, NSApp.isActive, canStartMCP,
              since.duration(to: .now) > .milliseconds(600), since.duration(to: .now) < .seconds(180),
              NSApp.currentEvent?.cgEvent?.getIntegerValueField(.eventSourceUserData) != Fingers.mark,
              mcpSession.change(server, from: revision, enabled: true) else { return }
        mcpHub.update(mcpSession.servers)
        mcpStatus = mcpHub.status()
    }

    func test() async -> String? {
        let revision = setupRevision, asked = prefs
        let key = pendingKeys[asked.brain == .anthropic ? "anthropic" : Keychain.server(asked.serverAddress)]
        do {
            let sees = try await brains.test(asked, key: key)
            guard !Task.isCancelled, revision == setupRevision, asked.sameBrain(as: prefs) else {
                return ui("Settings changed. Test again.", "Les réglages ont changé. Relancez le test.")
            }
            if let sees, asked.brain == .server, prefs.serverSees != sees { prefs.serverSees = sees }
            return nil
        } catch { return (error as? Down)?.description ?? ui("That did not work.", "Cela n'a pas fonctionné.") }
    }

    #if DEBUG
    /// For pictures of every state, without a microphone or a job.
    /// Listens without a microphone: `demoHear` brings the words instead. From there on everything is real.
    func demo() { prefs.ready = true; prefs.speaks = false; open = true; phase = .listening; ticker = Timer.scheduledTimer(withTimeInterval: 0.05, repeats: true) { [weak self] _ in MainActor.assumeIsolated { self?.tick() } } }
    func demoHear(_ t: String, scrolling: Bool? = nil) { ears.levels.pretend(); hear(ears.pretend(t), scrolling: scrolling) }
    func demoSettleStop(after delay: TimeInterval, quiet: TimeInterval = 1) {
        settleStop(at: changedAt.addingTimeInterval(delay), quiet: quiet)
    }
    func demoJob(_ task: Task<Void, Never>?) { job = task; halting = false }
    var demoVoice: Voice { voice }
    func demoLiveJob() {
        pretend(.working, open: true, "")
        demoJob(Task {})
        jobVoice = replyOwner.token(current: voice.replyID)
        liveMic = LiveMicrophone() // Never connect or start capture.
        liveSpeaking = true
    }
    func demoLiveReceipt(_ text: String) {
        on(.said("late stream"), epoch: overlayEpoch.wrappedValue)
        job = nil
        _ = speakReceipt(text, by: .en, localOnly: false)
    }
    func demoPlayback(_ text: String) { macSpeaking = !text.isEmpty; spokenText = text }
    func demoHear(_ t: String, from start: Int64, to end: Int64, deliver: Bool = true) {
        let range = CMTimeRange(start: CMTime(value: start, timescale: 1000), end: CMTime(value: end, timescale: 1000))
        let current = ears.pretend(t, range: range)
        if deliver { hear(current) }
    }
    func demoDeliver() { if let current = ears.latest { hear(current) } }
    var demoSpeechAge: Int { ears.age }
    func demoPause() { changedAt = Date().addingTimeInterval(-2); tick() }
    func demoAfterClose() async { await waker.before?.value }
    func demoCommit(finishing: Bool = false) { commit(finishing: finishing) }
    func demoTalkDown(at time: Double) { keyDown(at: time) }
    func demoTalkUp(at time: Double) { keyUp(at: time) }
    /// Exercise a release in --try without opening a microphone or targeting a real window.
    func demoDictation(from: Double, to: Double? = nil, hearing: [String] = []) async {
        await waker.before?.value    // a previous close advances the age of the transcript
        guard !pen, !open, !opening, penPress.press(at: from) else { return }
        pen = true; penOpenedMic = true
        guard let to else { opening = true; phase = .opening; return }
        open = true; phase = .listening; dictating = true
        for words in hearing { demoHear(words) }
        penUp(at: to)
    }
    func demoNext() { next() }
    func demoRewritten(_ undo: @escaping () throws -> Void) {
        pilot.dropPast(); pilot.keep(undo); rewrote = Date()
    }
    func demoCount(_ value: FolderCount, age: Double = 0) {
        offerCount(value, version: countVersion, now: ContinuousClock.now.advanced(by: .seconds(-age)))
    }
    var canStopForTest: Bool { canStop }
    func demoWriter(_ perform: @escaping @Sendable (Locked<Bool>) async -> Void) -> Task<Void, Never> {
        enqueueWrite(perform)
    }
    func demoListening(reading: Task<Void, Never>? = nil) async {
        await waker.before?.value
        pretend(.listening, open: true, "")
        ears.pretendCall(at: reading == nil ? .zero : CMTime(value: 1, timescale: 16_000), reading: reading)
    }
    @discardableResult func demoPenDown(at time: Double, pending: Bool = false) -> UUID? {
        guard open, let token = preparePen(at: time) else { return nil }
        if !pending { startPen(token, nil) }
        return token
    }
    func demoResolvePen(_ token: UUID?) {
        if let token { startPen(token, nil) }
    }
    func demoSpeechEnded() { sounding(false) }
    func demoPlaybackTail() { deaf = .distantPast; cutPlayback() }
    func demoBuffer(_ text: String) { _ = ears.pretend(text) }
    /// Exercise the actual end-of-call drain without looking up or typing in any window.
    func demoEndCall(_ submit: @escaping (String) -> Void) {
        endCall(submit)
    }
    var demoBuffered: String? { ears.latest?.text }
    func demoPenUp(at time: Double) { penUp(at: time) }
    var hasTalkPressForTest: Bool { isDown || pushing || settling || endAfter }
    func agePromptForTest(by seconds: Int = 181) { askedAt = askedAt.advanced(by: .seconds(-seconds)) }
    func pretendAsk(_ q: String, caption: String? = nil, mcp: Bool = false, skill: Bool = false) async -> Bool {
        await ask(q, caption: caption, requiresClick: mcp || skill, skill: skill)
    }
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
    // Foreground jobs are serial. A job owns its snapshot of recent talk
    // until done(), even while a client is being built outside the lock.
    private enum Job { case idle, active, retired }
    private var job = Job.idle
    func beginJob() { lock.withLock { job = .active } }

    func use(_ p: Preferences) {
        let old = lock.withLock { change(p) }
        old.forEach { $0.close() }
    }
    private func change(_ p: Preferences) -> [Brain] {
        let same = p.sameBrain(as: prefs) && (p.brain != .apple || p.language == prefs.language)
        if job == .active, p.brain != prefs.brain || p.serverAddress != prefs.serverAddress { job = .retired }
        prefs = p
        return same ? [] : drop()
    }
    private func drop() -> [Brain] { count += 1; let all = [plans, thinks, webs].compactMap { $0 }; plans = nil; thinks = nil; webs = nil; return all }
    func reset() { lock.withLock { drop() }.forEach { $0.close() } }
    /// The job is over. Antigravity would keep what was said, so that conversation ends now and is deleted; the others keep nothing.
    func done() {
        let finished = lock.withLock {
            job = .idle
            return [plans, thinks, webs].compactMap { $0 as? AntigravityBrain }
        }
        finished.forEach { $0.fresh() }
    }
    private var count = 0

    private func make(_ p: Preferences, _ thinking: Bool, web: Bool, rules own: String? = nil, checking: Bool = false, testKey: String? = nil) throws -> Brain {
        let rules = own ?? (thinking ? Prompts.thinker : Prompts.planner), once = own != nil
        if let no = p.brain.missing { throw Down(no) }
        switch p.brain {
        case .apple: return AppleBrain(plans: !thinking, language: p.language)
        case .chatgpt: return CodexBrain(model: p.chatgptModel.isEmpty ? nil : p.chatgptModel, rules: rules, web: web)
        case .claude:
            let role: ClaudeBrain.Role = checking ? .check : (thinking ? .questions : .steps)
            return ClaudeBrain(model: role.model(steps: p.claudeModel, questions: p.thinkerModel), rules: rules, web: web, once: once, checking: checking)
        case .antigravity: return AntigravityBrain(model: thinking ? p.geminiThinker : p.geminiModel, rules: rules, web: web, once: once)
        case .anthropic:
            let key = testKey ?? Keychain.get("anthropic")
            guard !key.isEmpty else { throw Down(ui("Add your Anthropic key in Settings first.", "Ajoutez d'abord votre clé Anthropic dans les Réglages.")) }
            return WebBrain(maker: .anthropic, address: "https://api.anthropic.com", key: key, model: thinking ? p.thinkerModel : p.claudeModel, rules: rules, web: web)
        case .server:
            guard !p.serverModel.isEmpty else { throw Down(ui("Name the model in Settings first.", "Indiquez d'abord le nom du modèle dans les Réglages.")) }
            return WebBrain(maker: .openai, address: p.serverAddress, key: testKey ?? Keychain.get(Keychain.server(p.serverAddress)), model: p.serverModel, rules: rules, sees: p.serverSees, steps: !thinking, thinks: thinking || p.serverThinks)
        }
    }
    /// Made outside of the lock: the Keychain may ask the user something first.
    private func get(_ slot: ReferenceWritableKeyPath<Brains, Brain?>, _ thinking: Bool, web: Bool) throws -> Brain {
        while true {
            let (have, p, n) = try lock.withLock {
                guard job != .retired else {
                    throw Down(ui("The model changed. I kept the previous request out of the new conversation.",
                                  "Le modèle a changé. Je n’ai pas transmis la demande précédente à la nouvelle conversation."))
                }
                return (self[keyPath: slot], prefs, count)
            }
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
    func test(_ asked: Preferences, key: String?) async throws -> Bool? {
        var p = asked
        p.serverSees = true
        let b = try make(p, true, web: false, checking: true, testKey: key)
        defer { b.close() }
        let from = Date(), late = Task { try await Task.sleep(for: .seconds(60)); b.close() }
        defer { late.cancel() }
        let a: String
        do { a = try await b.ask("Reply with the word ready only.", picture: nil) { _ in } } catch { if Date().timeIntervalSince(from) > 59 { throw Down(ui("It did not answer within a minute.", "Il n'a pas répondu dans la minute.")) }; throw error }
        if a.isEmpty { throw Down(ui("It answered with nothing.", "Il n'a rien répondu.")) }
        guard p.brain == .server else { return nil }
        guard let red = Eyes.plain(red: 0.9, green: 0.05, blue: 0.05) else {
            throw Down(ui("Text works. I couldn't make the test picture.", "Le texte fonctionne. Impossible de créer l’image de test."))
        }
        b.fresh()
        do {
            return try await WebBrain.checkVision {
                try await b.ask("What colour is this picture? Answer with one word. If you can't receive pictures, reply text-only.", picture: red) { _ in }
            }
        } catch let error as Down {
            throw Down(ui("Text works. Picture test failed. ", "Le texte fonctionne. Échec du test d’image. ") + error.description)
        }
    }
}
