import AppKit
import SwiftUI
import TerpCore

/// The bar, at the bottom of the screen or where the user dragged it. What it is for: to know at a glance that you are heard and what is being done, while your eyes
/// are on something else. Keep the status short and the full approval question scrollable.
struct CapsuleBar: View {
    var terp: Assistant
    var place: (CGRect) -> Void = { _ in }
    @State private var over = false
    @State private var text = ""
    @State private var foreign = false           // the words in the box came from a link. Return alone does not send them: it may have been meant for another app
    @State private var box = false               // the text box is there, also for a moment after typing has ended
    @State private var leaving: Task<Void, Never>?
    @State private var recall = Recall()
    @FocusState private var writing: Bool
    @Environment(\.accessibilityVoiceOverEnabled) private var spokenTo          // nobody hovers with VoiceOver
    @Environment(\.accessibilityReduceMotion) private var still
    #if DEBUG
    static var always = false            // as if the mouse were on it, for tests
    var hovered = always
    #endif

    private var near: Bool {
        #if DEBUG
        over || hovered || spokenTo
        #else
        over || spokenTo
        #endif
    }
    private var asking: Bool { terp.phase == .holding }
    private var tiny: Bool { !near && !terp.typing && !asking && terp.phase == .listening && terp.line.isEmpty && !terp.undoable }
    /// Only there to show that the microphone is open for the phrase.
    private var calm: Bool { terp.awaits && !near && terp.phase == .asleep && terp.line.isEmpty }
    private var words: String { terp.line.isEmpty ? (terp.open ? terp.ui(terp.muted ? "Muted" : "Listening") : terp.awaits ? ui("Say “\(Wake.phrase)”", "Dites « \(Wake.phrase) »") : "Terp") : terp.line }
    private var width: CGFloat { tiny ? 60 : 420 }

    private var top: Bool { terp.prefs.spot?.top ?? false }
    private var side: HorizontalAlignment { switch terp.prefs.spot?.side ?? 0 { case -1: .leading; case 1: .trailing; default: .center } }

    var body: some View {
        pill
                .onGeometryChange(for: CGRect.self) { $0.frame(in: .global) } action: { place($0) }
                .onHover { on in
                    leaving?.cancel()
                    if on { withAnimation(Look.ease) { over = true } } else { leaving = Task { try? await Task.sleep(for: .milliseconds(350)); if !Task.isCancelled { withAnimation(Look.ease) { over = false } } } }
                }
        .padding(.vertical, CapsulePanel.rim.height).padding(.horizontal, CapsulePanel.rim.width)
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: Alignment(horizontal: side, vertical: top ? .top : .bottom))
        .environment(\.colorScheme, .dark).foregroundStyle(Look.ink)
    }

    private var pill: some View {
        let radius: CGFloat = tiny ? 22 : 28
        return BarSize(limit: width, compact: !asking && !terp.typing) {
            VStack(spacing: 0) {
                if near && !asking && !top { tools.padding(.top, 9).transition(still ? .opacity : .opacity.combined(with: .move(edge: .bottom))) }
                row
                if asking { question.transition(.opacity) }
                if near && !asking && top { tools.padding(.bottom, 9).transition(still ? .opacity : .opacity.combined(with: .move(edge: .top))) }          // the row stays under the mouse
            }
        }
        .clipShape(.rect(cornerRadius: radius))
        .background(Look.solid.opacity(0.8), in: .rect(cornerRadius: radius))
        .modifier(Pane(radius: radius))
        .overlay(RoundedRectangle(cornerRadius: radius).strokeBorder(asking ? Look.amber : Look.hair, lineWidth: asking ? 1.5 : 1))
        .shadow(color: .black.opacity(0.35), radius: 18, y: 9)
        .animation(Look.ease, value: tiny).animation(Look.ease, value: asking).animation(Look.ease, value: terp.typing).animation(Look.ease, value: terp.phase).animation(Look.ease, value: words)
        .accessibilityElement(children: .contain).accessibilityLabel("TerpPilot")
        .onChange(of: terp.typing && !asking, initial: true) { _, on in swap(on) }
        .onChange(of: terp.given, initial: true) { _, _ in take() }
    }

    private var row: some View {
        let multiline = !tiny && !box && (words.count > 44 || words.contains("\n") || !terp.sub.isEmpty || terp.failed)
        return HStack(alignment: multiline ? .top : .center, spacing: 12) {
            Mark(mood: terp.mood, levels: terp.levels, speaking: terp.speaking)
                .padding(.top, multiline ? 2 : 0)
            if !tiny {
                if box {
                    VStack(alignment: .leading, spacing: 1) {
                        TextField(terp.ui("Tell Terp what to do"), text: $text).textFieldStyle(.plain).font(.system(size: 15)).focused($writing).onSubmit { if !foreign { send() } }.onExitCommand { leave() }
                            .onKeyPress(.upArrow) { old(up: true) }.onKeyPress(.downArrow) { old(up: false) }
                            .onAppear { writing = true }
                        if let hint = terp.draftHint { Text(hint).font(.system(size: 13)).foregroundStyle(Look.dim).lineLimit(2) }
                    }
                } else {
                    VStack(alignment: .leading, spacing: 2) {
                        Text(words).font(.system(size: 15, weight: terp.yours || terp.busy ? .medium : .regular))
                            // Leave room for the scroll hint and both approval buttons.
                            .lineLimit(asking ? 1 : (terp.failed || near ? 3 : terp.sub.isEmpty ? 2 : 1))
                            .truncationMode(terp.yours || !terp.streamed.isEmpty ? .head : .tail)
                            .foregroundStyle(terp.line.isEmpty ? Look.dim : Look.ink)
                            .fixedSize(horizontal: false, vertical: true)
                        if !terp.sub.isEmpty {
                            Text(terp.sub).font(.system(size: 13)).foregroundStyle(Look.dim)
                                .lineLimit(asking || near ? 2 : 1)
                                .truncationMode(.tail)
                                .fixedSize(horizontal: false, vertical: true)
                        }
                    }
                    .clipped()
                    .accessibilityElement(children: .combine)
                    .accessibilityLabel(Text(verbatim: terp.sub.isEmpty ? words : words + "\n" + terp.sub))
                    .accessibilityAddTraits(.updatesFrequently)
                    Spacer(minLength: 0)
                    if terp.phase == .working { Clock(since: terp.since).padding(.top, multiline ? 4 : 0) } else if !terp.took.isEmpty && !asking { Text(terp.took).modifier(Small()).padding(.top, multiline ? 4 : 0) }
                }
                if terp.undoable && !terp.busy && !terp.typing { Button(ui("Undo", "Annuler")) { terp.undo() }.buttonStyle(Pill()).transition(.opacity) }
                if terp.phase == .working || terp.speaking && !asking || terp.overlay.readout != nil && !terp.typing && !asking { Button(ui("Stop", "Arrêter")) { terp.stop() }.buttonStyle(Pill()) }
                else if terp.typing && !asking { Button(foreign ? ui("Send ⌘↩", "Envoyer ⌘↩") : ui("Send", "Envoyer"), action: send).buttonStyle(Pill(kind: .main)).keyboardShortcut(foreign ? KeyboardShortcut(.return, modifiers: .command) : nil).disabled(text.trimmingCharacters(in: .whitespaces).isEmpty) }
                else if !terp.open && !asking && !calm && terp.phase != .opening { Button(ui("Talk", "Parler")) { terp.call() }.buttonStyle(Pill(kind: .main)) }
            }
        }
        .padding(.vertical, tiny ? 9 : 11)
        .padding(.leading, 16).padding(.trailing, tiny ? 16 : terp.phase == .working || terp.speaking || terp.typing || terp.undoable || !terp.open && !calm ? 10 : 20)
        .frame(minHeight: tiny ? 44 : 56)
    }

    private var tools: some View {
        HStack(spacing: 2) {
            Spacer(minLength: 0)
            Button { withAnimation(Look.ease) { if terp.typing { leave() } else { terp.typing = true } } } label: { Image(systemName: "keyboard") }.buttonStyle(RoundIcon(active: terp.typing)).help(ui("Type instead", "Écrire à la place")).accessibilityLabel(ui("Type instead", "Écrire à la place"))
            Button { terp.show("home") } label: { Image(systemName: "macwindow") }.buttonStyle(RoundIcon()).help(ui("Open TerpPilot", "Ouvrir TerpPilot")).accessibilityLabel(ui("Open TerpPilot", "Ouvrir TerpPilot"))
            Button { terp.prefs.speaks.toggle() } label: { Image(systemName: terp.prefs.speaks ? "speaker.wave.2" : "speaker.slash.fill") }.buttonStyle(RoundIcon(active: !terp.prefs.speaks))
                .help(terp.prefs.speaks ? ui("Stop answering out loud", "Arrêter de répondre à voix haute") : ui("Answer out loud", "Répondre à voix haute")).accessibilityLabel(terp.prefs.speaks ? ui("Stop answering out loud", "Arrêter de répondre à voix haute") : ui("Answer out loud", "Répondre à voix haute"))
            if terp.open {
                Button { terp.mute() } label: { Image(systemName: terp.muted ? "mic.slash.fill" : "mic") }.buttonStyle(RoundIcon(active: terp.muted)).help(terp.muted ? ui("Unmute the microphone", "Réactiver le microphone") : ui("Mute the microphone", "Couper le microphone")).accessibilityLabel(terp.muted ? ui("Unmute", "Réactiver le micro") : ui("Mute", "Couper le micro"))
                Button(ui("End", "Terminer")) { terp.end() }.buttonStyle(Pill()).padding(.leading, 4)
            }
        }
        .padding(.horizontal, 10)
    }

    private var question: some View {
        let asked = terp.questionID
        return VStack(spacing: 10) {
            Asked(text: terp.question, tall: 210, language: terp.prefs.language).padding(.horizontal, 14).padding(.vertical, 12).background(Look.softer, in: .rect(cornerRadius: 14))
            HStack(spacing: 8) {
                Button { terp.click(false, asked: asked) } label: { Text(terp.prefs.language == .de ? "Nein, lassen" : ui("No, leave it", "Non, laissez")) }.buttonStyle(Pill(tall: 42, wide: true))
                Button { terp.click(true, asked: asked) } label: { Text(terp.prefs.language == .de ? "Ja, ausführen" : ui("Yes, do it", "Oui, faites-le")) }.buttonStyle(Pill(kind: .amber, tall: 42, wide: true))
            }
        }
        .id(asked)
        .padding(.horizontal, 14).padding(.bottom, 14).frame(width: 420)
    }

    private func send() {
        terp.sendDraft(text, fromLink: foreign) {
            text = ""; foreign = false; recall = Recall()
            leave()
        }
    }
    /// What was asked before. Words from a link stay as they are, and so does the rule that Return alone does not send them.
    private func old(up: Bool) -> KeyPress.Result {
        guard !foreign else { return .ignored }
        let past = Recall.past(terp.history)
        if let t = up ? recall.up(past, now: text) : recall.down(past, now: text) { text = t }
        return .handled
    }
    private func leave() {
        if foreign { text = ""; foreign = false }
        writing = false; terp.typing = false
    }
    /// What the user is writing is not replaced.
    private func take() {
        guard let t = terp.given else { return }
        terp.given = nil
        if text.isEmpty || foreign { text = t; foreign = true }
    }
    /// First the text box gives up the keyboard, then it goes, whoever closes it. Together, macOS once ended the app over it.
    private func swap(_ on: Bool) {
        if on { box = true; writing = true; return }
        writing = false
        Task { try? await Task.sleep(for: .milliseconds(60)); if !(terp.typing && !asking) { box = false } }
    }
}

/// Measure a compact bar again at its actual width. A single ideal-size
/// pass misses wrapped lines and can clip the toolbar and the subtitle.
private struct BarSize: Layout {
    let limit: CGFloat
    let compact: Bool

    func sizeThatFits(proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) -> CGSize {
        let stack = subviews[0]
        let width = compact ? min(limit, stack.sizeThatFits(.unspecified).width) : limit
        return stack.sizeThatFits(ProposedViewSize(width: width, height: nil))
    }
    func placeSubviews(in bounds: CGRect, proposal: ProposedViewSize, subviews: Subviews, cache: inout ()) {
        subviews[0].place(at: bounds.origin, anchor: .topLeading, proposal: ProposedViewSize(bounds.size))
    }
}

/// The whole question. A long one scrolls and says so: nobody should agree to something that is not shown.
struct Asked: View {
    var text: String, tall: CGFloat, language: Tongue
    @State private var needs: CGFloat = 0
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            ScrollView {
                Text(text).font(.system(size: 16)).lineSpacing(3).textSelection(.enabled).frame(maxWidth: .infinity, alignment: .leading).onGeometryChange(for: CGFloat.self) { $0.size.height } action: { needs = $0 }
            }.frame(height: min(tall, max(20, needs))).scrollBounceBehavior(.basedOnSize)
            if needs > tall { Label(GermanText.localize("Scroll to read all of it", language: language), systemImage: "arrow.down").font(.system(size: 13)).foregroundStyle(Look.amber) }
        }
    }
}

struct Small: ViewModifier { func body(content: Content) -> some View { content.font(.system(size: 13).monospacedDigit()).foregroundStyle(Look.dim).lineLimit(1).fixedSize() } }
struct Clock: View {
    var since: Date
    var body: some View { TimelineView(.periodic(from: since, by: 1)) { t in let s = Int(t.date.timeIntervalSince(since)); Text(s > 1 ? "\(s) s" : "").modifier(Small()) } }
}

/// The window that holds the bar. It never takes the keyboard away from what you are doing, except while you type into it.
@MainActor final class CapsulePanel: NSPanel {
    private let terp: Assistant
    private var pill = CGRect.zero, watch: [Any] = []
    private static let stage = CGSize(width: 520, height: 460)
    /// Around the bar inside the stage, for its shadow.
    static let rim = CGSize(width: 50, height: 26)
    private static var wide: CGFloat { stage.width - 2 * rim.width }
    override var canBecomeKey: Bool { terp.typing }

    init(_ terp: Assistant) {
        self.terp = terp
        super.init(contentRect: CGRect(origin: .zero, size: Self.stage), styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
        level = .statusBar; isOpaque = false; backgroundColor = .clear; hasShadow = false; isReleasedWhenClosed = false; hidesOnDeactivate = false; becomesKeyOnlyIfNeeded = false
        collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary, .ignoresCycle]
        ignoresMouseEvents = true
        let host = NSHostingView(rootView: CapsuleBar(terp: terp) { [weak self] rect in
            guard let self, self.pill != rect else { return }
            self.pill = rect; self.feel()
        })
        host.sizingOptions = []
        contentView = host
        // Another display, or one less: the bar must not stay where no screen is.
        NotificationCenter.default.addObserver(forName: NSApplication.didChangeScreenParametersNotification, object: nil, queue: .main) { [weak self] _ in MainActor.assumeIsolated { self?.place() } }
        observe()
    }
    /// The stage is larger than the bar, so it only takes the mouse where the bar is. Only looked at while the bar is there.
    private func follow(_ on: Bool) {
        guard on == watch.isEmpty else { return }
        if !on { watch.forEach(NSEvent.removeMonitor); watch = []; return }
        let move: (NSEvent) -> Void = { [weak self] _ in self?.feel() }
        if let g = NSEvent.addGlobalMonitorForEvents(matching: [.mouseMoved, .leftMouseDragged], handler: move) { watch.append(g) }
        if let l = NSEvent.addLocalMonitorForEvents(matching: [.mouseMoved, .leftMouseDragged], handler: { move($0); return $0 }) { watch.append(l) }
    }
    private var placed: Spot?
    /// Where the user left it, or else under the middle of the screen the mouse is on.
    private func place() {
        let m = NSEvent.mouseLocation, here = NSScreen.screens.first { $0.frame.contains(m) } ?? NSScreen.main, spot = terp.prefs.spot
        placed = spot
        if let spot, let s = NSScreen.screens.first(where: { Self.name($0) == spot.screen }) ?? here {
            let p = spot.point(in: Self.area(s), wide: Self.wide), w = Self.stage, r = Self.rim
            setFrameOrigin(CGPoint(x: spot.side < 0 ? p.x - r.width : spot.side > 0 ? p.x + r.width - w.width : p.x - w.width / 2, y: spot.top ? p.y + r.height - w.height : p.y - r.height))
        } else if let v = here?.visibleFrame { setFrameOrigin(CGPoint(x: v.midX - Self.stage.width / 2, y: v.minY)) }
    }
    /// All of the screen but the menu bar. Over the Dock is fine if that is where it is put.
    private static func area(_ s: NSScreen) -> CGRect { CGRect(x: s.frame.minX, y: s.frame.minY, width: s.frame.width, height: s.visibleFrame.maxY - s.frame.minY) }
    /// The same after a restart, unlike its number.
    private static func name(_ s: NSScreen) -> String {
        guard let n = s.deviceDescription[NSDeviceDescriptionKey("NSScreenNumber")] as? CGDirectDisplayID, let u = CGDisplayCreateUUIDFromDisplayID(n)?.takeRetainedValue() else { return s.localizedName }
        return CFUUIDCreateString(nil, u) as String
    }

    // MARK: moved by hand

    /// The bar as it is on the screen.
    var bar: CGRect { CGRect(x: frame.minX + pill.minX, y: frame.maxY - pill.maxY, width: pill.width, height: pill.height) }
    var mouse: () -> CGPoint = { NSEvent.mouseLocation }
    private var grab: (mouse: CGPoint, origin: CGPoint, down: NSEvent, kept: Bool)?, moving = false
    /// Any part of the bar moves it. A press that does not move is a click as ever, and in a text there is something to select.
    override func sendEvent(_ e: NSEvent) {
        switch e.type {
        case .leftMouseDown:
            grab = nil; moving = false
            guard let text = written(at: e.locationInWindow) else { grab = (mouse(), frame.origin, e, false); break }
            if text.isEmpty { grab = (mouse(), frame.origin, e, true); return }          // an empty text box would keep the mouse to itself
        case .leftMouseDragged:
            guard let g = grab else { break }
            let m = mouse(), by = CGSize(width: m.x - g.mouse.x, height: m.y - g.mouse.y)
            if !moving {
                if hypot(by.width, by.height) < 5 { if g.kept { return }; break }
                moving = true
                // Let go far away, so that a button under the mouse is not pressed.
                if !g.kept, let off = NSEvent.mouseEvent(with: .leftMouseUp, location: CGPoint(x: -9000, y: -9000), modifierFlags: [], timestamp: e.timestamp, windowNumber: windowNumber, context: nil, eventNumber: e.eventNumber, clickCount: 1, pressure: 0) { super.sendEvent(off) }
            }
            setFrameOrigin(CGPoint(x: g.origin.x + by.width, y: g.origin.y + by.height)); return
        case .leftMouseUp:
            guard let g = grab else { break }
            grab = nil
            if moving { moving = false; drop(); return }
            if g.kept { NSApp.postEvent(e, atStart: true); super.sendEvent(g.down); return }
        default: break
        }
        super.sendEvent(e)
    }
    /// The text under the mouse, if it is one that can be selected.
    private func written(at p: CGPoint) -> String? {
        var v = contentView?.hitTest(p)
        while let w = v { if let t = w as? NSText { return t.string }; if let t = w as? NSTextField { return t.stringValue }; if w is NSScrollView { return "a longer text" }; v = w.superview }
        return nil
    }
    private func drop() {
        let b = bar, c = CGPoint(x: b.midX, y: b.midY)
        func far(_ s: NSScreen) -> CGFloat { hypot(max(s.frame.minX - c.x, 0, c.x - s.frame.maxX), max(s.frame.minY - c.y, 0, c.y - s.frame.maxY)) }
        guard let s = NSScreen.screens.min(by: { far($0) < far($1) }) else { return }
        terp.prefs.spot = Spot(b, in: Self.area(s), screen: Self.name(s))
        place(); contentView?.layoutSubtreeIfNeeded(); feel()
    }

    private func feel() {
        guard isVisible, grab == nil else { return }
        let out = !bar.insetBy(dx: -4, dy: -4).contains(mouse())
        if ignoresMouseEvents != out { ignoresMouseEvents = out }
    }

    private var wanted: Bool { terp.prefs.ready && (terp.prefs.bar || terp.awaits || terp.phase != .asleep || terp.typing || !terp.line.isEmpty || terp.open || terp.speaking || terp.undoable) }
    private func observe() {
        withObservationTracking { _ = (wanted, terp.typing, terp.prefs.recorded, terp.prefs.spot) } onChange: { [weak self] in Task { @MainActor in self?.observe() } }
        settle()
    }
    private var fading = 0
    private func settle() {
        fading += 1                                 // a fade that is still going must not have the last word
        let mine = fading
        sharingType = terp.prefs.recorded ? .readOnly : .none
        follow(wanted)
        if isVisible, !moving, placed != terp.prefs.spot { place() }          // put back in Settings
        if wanted {
            if !isVisible {
                place()
                alphaValue = 0; orderFrontRegardless()
            }
            if alphaValue < 1 || !isVisible { NSAnimationContext.runAnimationGroup { $0.duration = 0.18; animator().alphaValue = 1 } }
            if terp.typing { makeKeyAndOrderFront(nil); feel() } else { if isKeyWindow { makeFirstResponder(nil); orderOut(nil); orderFrontRegardless() }; feel() }
        } else if isVisible {
            NSAnimationContext.runAnimationGroup({ $0.duration = 0.2; animator().alphaValue = 0 }) { MainActor.assumeIsolated { if !self.wanted, mine == self.fading { self.orderOut(nil) } } }
        }
    }
}

/// The glass of the bar. While the screen is locked macOS draws none, so pictures taken then get a plain one.
private struct Pane: ViewModifier {
    let radius: CGFloat
    func body(content: Content) -> some View {
        if Field.Painter.plain { content.background(Look.solid, in: .rect(cornerRadius: radius)) } else { content.glassEffect(.regular.tint(Look.solid.opacity(0.6)), in: .rect(cornerRadius: radius)) }
    }
}
