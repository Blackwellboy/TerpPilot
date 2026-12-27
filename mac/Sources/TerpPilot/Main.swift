import SwiftUI
import TerpCore

@MainActor @Observable final class Nav {
    enum Place: String, CaseIterable, Identifiable {
        case home, history, helpers, routines, memory, say, settings
        var id: String { rawValue }
        var icon: String { switch self { case .home: "waveform"; case .history: "clock"; case .helpers: "person.2"; case .routines: "repeat"; case .memory: "bookmark"; case .say: "text.bubble"; case .settings: "gearshape" } }
        var name: String { self == .say ? "Examples" : rawValue.capital }
    }
    var at = Place.home
    var text = ""                       // in the box on the home page
}

struct MainView: View {
    var terp: Assistant
    @Bindable var nav: Nav
    var body: some View {
        Group {
            if terp.prefs.ready {
                HStack(spacing: 0) {
                    side
                    Rectangle().fill(Look.hair.opacity(0.6)).frame(width: 1).ignoresSafeArea()
                    ZStack {
                        switch nav.at {
                        case .home: Home(terp: terp, nav: nav)
                        case .history: HistoryPage(terp: terp)
                        case .helpers: HelpersPage(terp: terp)
                        case .routines: RoutinesPage(terp: terp)
                        case .memory: MemoryPage(terp: terp)
                        case .say: SayPage(nav: nav)
                        case .settings: SettingsPage(terp: terp)
                        }
                    }
                    .frame(maxWidth: .infinity, maxHeight: .infinity)
                }
            } else { Welcome(terp: terp) }
        }
        .frame(minWidth: 860, minHeight: 620)
        .background(Look.deep).ignoresSafeArea()
        .foregroundStyle(Look.ink).tint(Look.lime).preferredColorScheme(.dark)
    }

    private var side: some View {
        VStack(alignment: .leading, spacing: 3) {
            HStack(spacing: 9) { Mark(mood: terp.open ? terp.mood : .on, levels: terp.open ? terp.levels : nil, size: 22); Text("TerpPilot").font(.wide(14)) }.padding(.leading, 9).padding(.bottom, 20).padding(.top, 50)
            ForEach(Array(Nav.Place.allCases.enumerated()), id: \.element) { i, p in
                SideButton(place: p, on: nav.at == p) { nav.at = p }.keyboardShortcut(KeyEquivalent(Character("\(i + 1)")), modifiers: .command)
            }
            Spacer()
            VStack(alignment: .leading, spacing: 8) {
                if let shortcut = terp.shortcut {
                    Key(text: shortcut)
                    Text("Tap to talk, or hold it while you speak.").font(.system(size: 12)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
                } else {
                    Text("Talk shortcut unavailable").font(.system(size: 12)).foregroundStyle(Look.dim)
                    Button("Retry shortcut") { terp.retryShortcut() }
                }
            }.padding(.horizontal, 10).padding(.bottom, 18)
        }
        .padding(.horizontal, 12).frame(width: 192).background(Look.solid)
    }
}

private struct SideButton: View {
    var place: Nav.Place, on: Bool, go: () -> Void
    @State private var over = false
    var body: some View {
        Button(action: go) {
            HStack(spacing: 10) {
                Image(systemName: place.icon).font(.system(size: 13, weight: .medium)).frame(width: 18).foregroundStyle(on ? Look.lime : Look.dim)
                Text(place.name).font(.system(size: 14, weight: on ? .semibold : .regular)).foregroundStyle(on ? Look.ink : Look.ink.opacity(0.78))
                Spacer(minLength: 0)
            }
            .padding(.horizontal, 9).frame(height: 34).background(on ? Look.soft : over ? Look.softer : .clear, in: .rect(cornerRadius: 10)).contentShape(.rect)
        }
        .buttonStyle(.plain).onHover { over = $0 }.accessibilityLabel(place.name).accessibilityAddTraits(on ? .isSelected : [])
    }
}

// MARK: home

struct Home: View {
    var terp: Assistant
    @Bindable var nav: Nav
    @State private var recall = Recall()
    @FocusState private var writing: Bool

    private var head: String { terp.line.isEmpty ? terp.ui(terp.muted ? "Muted" : terp.open ? "Listening" : "What should I do?") : terp.line }
    private var under: String {
        if !nav.text.isEmpty, let hint = terp.draftHint { return hint }
        if !terp.sub.isEmpty { return terp.sub }
        if terp.phase == .holding { return terp.answerHint }
        if terp.phase == .working { return terp.ui("Working") }
        if !terp.took.isEmpty { return terp.took }
        if terp.yours { return terp.ui("Go on, or pause and I start") }
        if terp.muted { return terp.ui("Terp hears nothing until you unmute it") }
        if terp.open { return terp.ui("Say it in your own words") }
        let german = terp.prefs.language == .de
        guard let shortcut = terp.shortcut else { return german ? "Klicke auf das Mikrofon oder schreibe hier." : "Click the microphone to talk, or type here" }
        return german ? "Drücke in einer App \(shortcut) und sprich, oder schreibe hier." : "Press \(shortcut) in any app and talk, or type it here"
    }

    var body: some View {
        VStack(spacing: 0) {
            if !terp.permits.enough { Missing(terp: terp).padding(.top, 44).padding(.horizontal, 36) }
            Spacer(minLength: 20)
            VStack(spacing: 10) {
                Text(head).font(head.count > 130 ? .system(size: 18, weight: .medium) : .wide(head.count > 60 ? 22 : head.count > 26 ? 27 : 34)).multilineTextAlignment(.center).lineLimit(head.count > 130 ? 8 : 3).textSelection(.enabled).truncationMode(terp.yours ? .head : .tail).lineSpacing(3)
                    .contentTransition(.opacity).animation(.easeOut(duration: 0.15), value: head)
                HStack(spacing: 10) {
                    Text(under).font(.system(size: 15)).foregroundStyle(Look.dim).lineLimit(2).multilineTextAlignment(.center).fixedSize(horizontal: false, vertical: true).help(under)
                    if terp.undoable && !terp.busy { Button("Undo") { terp.undo() }.buttonStyle(Pill(tall: 26)) }
                }.frame(minHeight: 26)
            }
            .frame(maxWidth: 600, minHeight: 96, alignment: .bottom).padding(.horizontal, 30)
            .accessibilityElement(children: .contain).accessibilityAddTraits(.updatesFrequently)

            Field(levels: terp.levels, mood: terp.mood, speaking: terp.speaking).frame(maxWidth: .infinity).frame(minHeight: 120, idealHeight: 210, maxHeight: 230).padding(.top, -24)

            if terp.phase == .holding { HoldCard(terp: terp).frame(maxWidth: 560).padding(.horizontal, 30) } else { entry.frame(maxWidth: 560).padding(.horizontal, 30) }
            Group { if terp.alarms.isEmpty && terp.watches.isEmpty && terp.plans.isEmpty { Tries(terp: terp) { nav.at = .say } } else { Alarms(terp: terp) } }.frame(maxWidth: 560).padding(.horizontal, 30).padding(.top, 20).opacity(terp.busy ? 0 : 1).disabled(terp.busy).accessibilityHidden(terp.busy)
            Spacer(minLength: 26)
        }
        .animation(Look.ease, value: terp.phase)
        .onAppear { if !nav.text.isEmpty { writing = true } }
    }

    private var entry: some View {
        HStack(spacing: 8) {
            TextField(terp.ui("Tell Terp what to do"), text: $nav.text).textFieldStyle(.plain).font(.system(size: 16)).focused($writing).onSubmit(send).padding(.leading, 20)
                .onKeyPress(.upArrow) { put(recall.up(Recall.past(terp.history), now: nav.text)) }.onKeyPress(.downArrow) { put(recall.down(Recall.past(terp.history), now: nav.text)) }
                .accessibilityHint("Arrow up brings back what you asked before")
            if terp.phase == .working || terp.speaking { Button("Stop") { terp.stop() }.buttonStyle(Pill(tall: 40)) }
            else if !nav.text.trimmingCharacters(in: .whitespaces).isEmpty { Button(action: send) { Image(systemName: "arrow.up").font(.system(size: 16, weight: .bold)).foregroundStyle(Look.onLime).frame(width: 40, height: 40).background(Look.lime, in: .circle) }.buttonStyle(.plain).accessibilityLabel("Send") }
            else {
                Button { terp.toggle() } label: {
                    Image(systemName: terp.open ? "stop.fill" : "mic.fill").font(.system(size: terp.open ? 13 : 16, weight: .semibold)).foregroundStyle(terp.open ? Look.ink : Look.onLime)
                        .frame(width: 40, height: 40).background(terp.open ? AnyShapeStyle(.white.opacity(0.14)) : AnyShapeStyle(Look.lime), in: .circle).contentTransition(.symbolEffect(.replace))
                }.buttonStyle(.plain).help(terp.open ? "Stop listening" : "Talk").accessibilityLabel(terp.open ? "Stop listening" : "Talk")
            }
        }
        .padding(7).background(Look.softer, in: .capsule).overlay(Capsule().strokeBorder(writing ? .white.opacity(0.24) : Look.hair)).animation(.easeOut(duration: 0.12), value: writing)
    }
    private func send() {
        terp.sendDraft(nav.text) { nav.text = ""; recall = Recall() }
    }
    private func put(_ t: String?) -> KeyPress.Result { if let t { nav.text = t }; return .handled }
}

private struct HoldCard: View {
    var terp: Assistant
    var body: some View {
        let asked = terp.questionID
        VStack(alignment: .leading, spacing: 14) {
            Asked(text: terp.question, tall: 190, language: terp.prefs.language)
            HStack(spacing: 8) {
                Button { terp.click(false, asked: asked) } label: { Text(terp.prefs.language == .de ? "Nein, lassen" : "No, leave it") }.buttonStyle(Pill(tall: 42, wide: true)).keyboardShortcut(.cancelAction)
                Button { terp.click(true, asked: asked) } label: { Text(terp.prefs.language == .de ? "Ja, ausführen" : "Yes, do it") }.buttonStyle(Pill(kind: .amber, tall: 42, wide: true))
            }
        }
        .id(asked)
        .padding(16).background(Look.softer, in: .rect(cornerRadius: 22)).overlay(RoundedRectangle(cornerRadius: 22).strokeBorder(Look.amber, lineWidth: 1.5))
    }
}

/// Things to say, for the first days.
private struct Tries: View {
    var terp: Assistant, more: () -> Void
    private let all = ["Open Calculator", "Search YouTube for lofi", "Turn the volume to 30", "Safari left, Notes right", "Show numbers", "Tell me when this is done"]
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text("Try saying").font(.system(size: 13, weight: .medium)).foregroundStyle(Look.dim).accessibilityAddTraits(.isHeader)
                Spacer()
                Button("More examples", action: more).buttonStyle(.plain).font(.system(size: 13, weight: .medium)).foregroundStyle(Look.dim)
            }.padding(.horizontal, 20)
            LazyVGrid(columns: [GridItem(.flexible(), spacing: 4), GridItem(.flexible(), spacing: 4)], spacing: 0) { ForEach(all, id: \.self) { t in TryRow(text: t) { terp.request(t) } } }.padding(.horizontal, 8)
        }
    }
    private struct TryRow: View {
        var text: String, go: () -> Void
        @State private var over = false
        var body: some View {
            Button(action: go) { Text(text).font(.system(size: 14.5)).foregroundStyle(over ? Look.lime : Look.ink.opacity(0.88)).frame(maxWidth: .infinity, alignment: .leading).padding(.horizontal, 12).frame(height: 32).background(over ? Look.softer : .clear, in: .rect(cornerRadius: 9)).contentShape(.rect) }
                .buttonStyle(.plain).onHover { over = $0 }
        }
    }
}

/// What is waited for, and what comes at its time. A long list scrolls.
private struct Alarms: View {
    var terp: Assistant
    @State private var needs: CGFloat = 0
    var body: some View {
        ScrollView {
            Block {
                ForEach(terp.watches) { w in
                    row("eye", "Waiting for \(w.what)", cancel: "Stop waiting for \(w.what)") { terp.remove(w) } time: { EmptyView() }
                }
                ForEach(terp.alarms) { a in
                    let name: String = (a.what.isEmpty ? "Timer" : a.what.hasPrefix("to ") ? String(a.what.dropFirst(3)) : a.what).capital
                    row("timer", name, cancel: a.what.isEmpty ? "Cancel timer" : "Cancel timer for \(a.what)") { terp.remove(a) } time: {
                        Text(timerInterval: Date()...max(Date(), a.at), countsDown: true).font(.system(size: 15).monospacedDigit()).foregroundStyle(Look.dim)
                    }
                }
                ForEach(terp.plans) { p in
                    row(p.icon, p.title, cancel: "Cancel \(p.title), \(p.when)") { terp.remove(p) } time: {
                        Text(p.when).font(.system(size: 13.5)).foregroundStyle(Look.dim).multilineTextAlignment(.trailing).lineLimit(2).frame(maxWidth: 210, alignment: .trailing)
                    }
                }
            }
            .onGeometryChange(for: CGFloat.self) { $0.size.height } action: { needs = $0 }
        }
        .frame(height: min(190, max(52, needs))).scrollBounceBehavior(.basedOnSize)
    }
    private func row<Time: View>(_ icon: String, _ name: String, cancel: String, _ end: @escaping () -> Void, @ViewBuilder time: () -> Time) -> some View {
        HStack(spacing: 12) {
            Image(systemName: icon).foregroundStyle(Look.lime).frame(width: 20).accessibilityHidden(true)
            Text(name).font(.system(size: 15, weight: .medium)).lineLimit(2).help(name)
            Spacer(minLength: 8)
            time()
            Button(action: end) { Image(systemName: "xmark") }.buttonStyle(RoundIcon(size: 26)).help("Cancel").accessibilityLabel(cancel)
        }
    }
}

private struct Missing: View {
    var terp: Assistant
    var body: some View {
        let permits = terp.permits
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 14) {
                Image(systemName: "hand.raised.fill").foregroundStyle(Look.amber).font(.system(size: 17))
                VStack(alignment: .leading, spacing: 2) {
                    Text(permits.hands ? "Terp can't hear you yet" : "Terp can't see your windows yet").font(.system(size: 14, weight: .semibold))
                    Text(permits.hands ? "Allow the microphone, or just type." : permits.recovery.install ?? HandsPane.turnOn(permits.appName, bundled: permits.isAppBundle))
                        .font(.system(size: 13)).foregroundStyle(Look.dim).fixedSize(horizontal: false, vertical: true)
                }
                Spacer()
                Button(permits.hands ? "Allow" : permits.handsLabel) { permits.hands ? permits.askMic() : permits.askHands() }.buttonStyle(Pill(kind: .amber))
            }
            if !permits.hands { HandsRecovery(recovery: permits.recovery) }
        }
        .padding(14).background(Look.softer, in: .rect(cornerRadius: 16)).overlay(RoundedRectangle(cornerRadius: 16).strokeBorder(Look.amber.opacity(0.4)))
    }
}

// MARK: history

struct HistoryPage: View {
    var terp: Assistant
    @State private var find = ""
    @State private var open: Set<UUID> = []
    @State private var sure = false
    private var days: [(String, [Record])] {
        let c = Calendar.current
        var out: [(String, [Record])] = []
        for r in terp.history where r.has(find) {
            let d = c.isDateInToday(r.at) ? "Today" : c.isDateInYesterday(r.at) ? "Yesterday" : c.isDate(r.at, equalTo: Date(), toGranularity: .year) ? r.at.formatted(.dateTime.weekday(.wide).day().month(.wide)) : r.at.formatted(.dateTime.day().month(.wide).year())
            if out.last?.0 == d { out[out.count - 1].1.append(r) } else { out.append((d, [r])) }
        }
        return out
    }
    private func toggle(_ id: UUID) { withAnimation(Look.ease) { if open.remove(id) == nil { open.insert(id) } } }
    var body: some View {
        Page(title: "History") {
            if !terp.history.isEmpty { SearchBox(text: $find, name: "Search the history") }
        } content: {
            if terp.history.isEmpty { Empty(title: "Nothing asked yet", hint: (terp.shortcut.map { "Press \($0)" } ?? "Use Talk in the menu bar") + " and tell Terp to open something. What you ask, what it did and how long it took shows up here.") }
            else if days.isEmpty { Empty(title: "Nothing with “\(find)”", hint: "Try fewer or shorter words.") }
            ForEach(days, id: \.0) { day, rows in
                Heading(text: day).padding(.top, day == days.first?.0 ? -26 : 0)
                Block {
                    ForEach(rows) { r in
                        HistoryRow(r: r, open: open.contains(r.id), toggle: { toggle(r.id) }, again: { terp.request(r.goal) }, save: { terp.save(r) }, remove: { withAnimation(Look.ease) { terp.remove(r) } })
                    }
                }
            }
            if !terp.history.isEmpty && find.isEmpty {
                Button("Clear history") { sure = true }.buttonStyle(Pill()).padding(.top, 24)
                    .confirmationDialog("Clear all of the history?", isPresented: $sure) { Button("Clear history", role: .destructive) { terp.clearHistory() } } message: { Text("This cannot be undone.") }
            }
        }
    }
}

private struct HistoryRow: View {
    var r: Record, open: Bool, toggle: () -> Void, again: () -> Void, save: () -> Void, remove: () -> Void
    @State private var sure = false
    private var tone: Color { switch r.status { case .done, .answer, .ask: Look.dim; case .stopped, .declined: Look.off; default: Look.red } }
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            Button(action: toggle) {
                HStack(alignment: .firstTextBaseline, spacing: 14) {
                    Text(r.at.formatted(date: .omitted, time: .shortened)).modifier(Small()).frame(width: 64, alignment: .leading)
                    VStack(alignment: .leading, spacing: 3) {
                        Text(r.goal).font(.system(size: 15, weight: .medium)).lineLimit(open ? nil : 1)
                        Text(r.say).font(.system(size: 14)).foregroundStyle(tone).lineLimit(open ? nil : 1).lineSpacing(2)
                    }
                    Spacer(minLength: 8)
                    HStack(spacing: 5) {
                        if !r.usedModel { Image(systemName: "bolt.fill").font(.system(size: 9)).foregroundStyle(Look.lime).help("Handled without a model").accessibilityLabel("Handled without a model") }
                        Text(r.durationLabel).modifier(Small())
                    }
                }.contentShape(.rect)
            }.buttonStyle(.plain).accessibilityValue(r.ended + (open ? ", expanded" : ", collapsed"))
            if open {
                VStack(alignment: .leading, spacing: 5) {
                    if let detail = r.timingDetail {
                        Text(detail).font(.system(size: 13).monospacedDigit()).foregroundStyle(Look.dim).fixedSize(horizontal: false, vertical: true)
                            .help("Total time includes waiting for approval. Model calls include failed attempts.")
                    }
                    ForEach(Array(r.steps.enumerated()), id: \.offset) { i, s in HStack(alignment: .firstTextBaseline, spacing: 9) { Text("\(i + 1)").modifier(Small()).frame(width: 16, alignment: .trailing); Text(s).font(.system(size: 13.5)).foregroundStyle(Look.ink.opacity(0.85)) } }
                    HStack(spacing: 8) {
                        Button("Do it again", action: again).buttonStyle(Pill(tall: 30))
                        Button("Save as text", action: save).buttonStyle(Pill(tall: 30))
                        Spacer(minLength: 8)
                        Button("Delete") { sure = true }.buttonStyle(Pill(tall: 30)).accessibilityLabel("Delete this entry")
                            .confirmationDialog("Delete this entry?", isPresented: $sure) { Button("Delete", role: .destructive, action: remove) } message: { Text("This cannot be undone.") }
                    }.padding(.top, 6)
                }.padding(.leading, 78).transition(.opacity)
            }
        }
    }
}

// MARK: what you can say

/// Examples for everything. A press puts one in the box on the home page, where it can be changed first.
struct SayPage: View {
    var nav: Nav
    @State private var find = ""
    var body: some View {
        let groups: [Sayings.Group] = Sayings.with(find)
        Page(title: "What you can say") { SearchBox(text: $find, name: "Search the examples") } content: {
            Text("Say these in your own words. Press one to put it in the text box and change it.").font(.system(size: 14)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
            Label("Done by the app itself, without a model", systemImage: "bolt.fill").font(.system(size: 13)).foregroundStyle(Look.dim).padding(.top, 6)
            if groups.isEmpty { Empty(title: "No example with “\(find)”", hint: "Terp may still know it. Just say it.").padding(.top, 16) }
            ForEach(groups) { g in
                Heading(text: g.title)
                Block { ForEach(g.all) { s in SayRow(s: s) { nav.text = s.text; nav.at = .home } } }
            }
        }
    }
}

private struct SayRow: View {
    var s: Saying, go: () -> Void
    @State private var over = false
    var body: some View {
        Button(action: go) {
            HStack(spacing: 12) {
                Text(s.text).font(.system(size: 15)).foregroundStyle(over ? Look.lime : Look.ink).multilineTextAlignment(.leading).fixedSize(horizontal: false, vertical: true)
                Spacer(minLength: 8)
                if s.free { Image(systemName: "bolt.fill").font(.system(size: 9)).foregroundStyle(Look.lime) }
            }.contentShape(.rect)
        }
        .buttonStyle(.plain).onHover { over = $0 }.accessibilityLabel(s.text).accessibilityValue(s.free ? "Needs no model" : "Needs a model").accessibilityHint("Puts it in the text box")
    }
}

// MARK: helpers

struct HelpersPage: View {
    var terp: Assistant
    @State private var open: Set<UUID> = []
    private func toggle(_ id: UUID) { withAnimation(Look.ease) { if open.remove(id) == nil { open.insert(id) } } }
    var body: some View {
        Page(title: "Helpers") {
            if terp.helped.isEmpty { Empty(title: "Somebody to look it up", hint: "Say “have an agent compare the three best standing desks” and go on with your work. Terp tells you when the answer is ready. Helpers only search and write: they can’t open, change or send anything on this Mac.") }
            else {
                Block { ForEach(terp.helped) { h in HelperRow(terp: terp, h: h, open: open.contains(h.id)) { toggle(h.id) } } }
                Text(terp.prefs.brain.searches ? "Up to three work at once, with the brain you chose, and count against its plan. Answers are kept on this Mac." : "The brain you chose can’t search the web, so helpers answer from what it knows. Answers are kept on this Mac.")
                    .font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(2).padding(.top, 14).padding(.leading, 2)
            }
        }
    }
}

private struct HelperRow: View {
    var terp: Assistant, h: Helper, open: Bool, toggle: () -> Void
    private var under: String {
        switch h.state {
        case .waiting: return "Waiting for a place"
        case .working: return "Working"
        case .done: return h.web ? "Ready" : "Ready, written without the web"
        case .failed: return h.trouble
        case .stopped: return "Stopped"
        case .cut: return "Cut off when TerpPilot closed"
        }
    }
    private var tone: Color {
        switch h.state {
        case .working, .done: return Look.lime
        case .failed: return Look.red
        default: return Look.off
        }
    }
    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            HStack(spacing: 12) {
                Button(action: toggle) {
                    HStack(spacing: 12) {
                        VStack(alignment: .leading, spacing: 3) {
                            Text(h.title.capital).font(.system(size: 15, weight: .medium)).lineLimit(open ? nil : 1)
                            Text(under).font(.system(size: 13.5)).foregroundStyle(tone).lineLimit(open ? nil : 1)
                        }
                        Spacer(minLength: 8)
                    }.contentShape(.rect)
                }.buttonStyle(.plain).accessibilityValue(open ? "Expanded" : "Collapsed")
                if h.active { Button("Stop") { terp.stop(h) }.buttonStyle(Pill(tall: 30)).accessibilityLabel("Stop the \(h.title)") }
                else if h.readable { Button("Copy") { terp.copy(h) }.buttonStyle(Pill(tall: 30)).accessibilityLabel("Copy the \(h.title)") }
                else { Button("Try again") { terp.again(h) }.buttonStyle(Pill(tall: 30)).accessibilityLabel("Try the \(h.title) again") }
            }
            if open { more.transition(.opacity) }
        }
    }
    private var more: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text("You asked: \(h.task)").font(.system(size: 13.5)).foregroundStyle(Look.dim).textSelection(.enabled)
            ForEach(Array(h.notes.enumerated()), id: \.offset) { _, n in Text("And: \(n)").font(.system(size: 13.5)).foregroundStyle(Look.dim) }
            if !h.answer.isEmpty { Text(verbatim: h.answer).font(.system(size: 14.5)).lineSpacing(3).textSelection(.enabled) }          // as it is: nothing in it can be clicked
            if !h.active {
                HStack(spacing: 8) {
                    if h.readable {
                        if terp.speaking { Button("Stop reading") { terp.stopReading() }.buttonStyle(Pill(tall: 30)) } else { Button("Read aloud") { terp.read(h) }.buttonStyle(Pill(tall: 30)) }
                        Button("Save as text") { terp.save(h) }.buttonStyle(Pill(tall: 30))
                    }
                    Spacer(minLength: 8)
                    Button("Remove") { terp.remove(h) }.buttonStyle(Pill(tall: 30)).accessibilityLabel("Remove the \(h.title)")
                }
            }
        }
    }
}

// MARK: routines

struct RoutinesPage: View {
    var terp: Assistant
    @State private var editing: Routine?
    var body: some View {
        Page(title: "Routines") { Button("New routine") { editing = Routine(name: "", goals: [""]) }.buttonStyle(Pill(kind: terp.routines.isEmpty ? .main : .quiet)) } content: {
            if terp.routines.isEmpty { Empty(title: "One phrase, several things", hint: "Say “when I say stream mode, open OBS, mute the sound and turn on dark mode”. From then on, “stream mode” does all of it. Or make one here.") }
            else {
                Block {
                    ForEach(terp.routines) { r in
                        HStack(alignment: .center, spacing: 12) {
                            VStack(alignment: .leading, spacing: 3) {
                                Text("“\(r.name.capital)”").font(.system(size: 15, weight: .medium))
                                Text(r.goals.joined(separator: ", then ")).font(.system(size: 14)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
                            }
                            Spacer(minLength: 10)
                            Button { editing = r } label: { Image(systemName: "pencil") }.buttonStyle(RoundIcon()).help("Change").accessibilityLabel("Change \(r.name)")
                            Button("Run") { terp.run(r) }.buttonStyle(Pill()).disabled(terp.busy).accessibilityLabel("Run \(r.name)")
                        }
                    }
                }
            }
        }
        .sheet(item: $editing) { r in RoutineSheet(r: r, exists: terp.routines.contains { $0.id == r.id }, taken: Set(terp.routines.filter { $0.id != r.id }.map(\.name))) { terp.keep($0) } remove: { terp.remove(r) } }
    }
}

private struct RoutineSheet: View {
    @State var r: Routine
    private struct Goal: Identifiable { let id = UUID(); var text: String }
    @State private var goals: [Goal] = []
    var exists: Bool, taken: Set<String>, save: (Routine) -> Void, remove: () -> Void
    @Environment(\.dismiss) private var dismiss
    /// Some words mean something else already, and two routines cannot share a name.
    private var clash: String? {
        let n = Words.clean(r.name).joined(separator: " ")
        return taken.contains(n) ? "There is a routine with that name." : !n.isEmpty && (Words.isStop(n) || Words.verdict(n) != nil || Words.mode(n) != nil || Words.voiceSpeed(n, current: 1) != nil) ? "Those words mean something else already." : nil
    }
    private var good: Bool { clash == nil && !Words.clean(r.name).isEmpty && goals.contains { !$0.text.trimmingCharacters(in: .whitespaces).isEmpty } }
    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            Text(exists ? "Change routine" : "New routine").font(.wide(19))
            VStack(alignment: .leading, spacing: 7) { Text("When I say").font(.system(size: 13)).foregroundStyle(Look.dim); Box(text: $r.name, hint: "stream mode").accessibilityLabel("When I say"); if let clash { Text(clash).font(.system(size: 13)).foregroundStyle(Look.red) } }
            VStack(alignment: .leading, spacing: 7) {
                Text("Do this, in order").font(.system(size: 13)).foregroundStyle(Look.dim)
                ForEach($goals) { $g in
                    let i = goals.firstIndex { $0.id == g.id } ?? 0
                    HStack(spacing: 6) {
                        Box(text: $g.text, hint: ["open OBS", "mute the sound", "turn on dark mode"][i % 3]).accessibilityLabel("Step \(i + 1)")
                        if goals.count > 1 { Button { goals.removeAll { $0.id == g.id } } label: { Image(systemName: "minus") }.buttonStyle(RoundIcon(size: 28)).accessibilityLabel("Remove step \(i + 1)") }
                    }
                }
                if goals.count < 12 { Button { goals.append(Goal(text: "")) } label: { Label("Add a step", systemImage: "plus") }.buttonStyle(Pill(tall: 30)) }
            }
            HStack {
                if exists { Button("Delete routine") { remove(); dismiss() }.buttonStyle(Pill()) }
                Spacer()
                Button("Cancel") { dismiss() }.buttonStyle(Pill()).keyboardShortcut(.cancelAction)
                Button("Save") { r.name = Words.clean(r.name).joined(separator: " "); r.goals = goals.map { $0.text.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }; save(r); dismiss() }.buttonStyle(Pill(kind: .main)).keyboardShortcut(.defaultAction).disabled(!good)
            }
        }
        .onAppear { if goals.isEmpty { goals = r.goals.map { Goal(text: $0) } } }
        .padding(24).frame(width: 440).background(Look.solid).foregroundStyle(Look.ink).preferredColorScheme(.dark)
    }
}

struct Box: View {
    @Binding var text: String
    var hint: String, secret = false
    @FocusState private var on: Bool
    var body: some View {
        Group { if secret { SecureField(hint, text: $text) } else { TextField(hint, text: $text) } }.textFieldStyle(.plain).font(.system(size: 14)).focused($on)
            .padding(.horizontal, 12).frame(height: 34).background(Look.softer, in: .rect(cornerRadius: 10)).overlay(RoundedRectangle(cornerRadius: 10).strokeBorder(on ? .white.opacity(0.28) : Look.hair))
    }
}

// MARK: memory

struct MemoryPage: View {
    var terp: Assistant
    var body: some View {
        Page(title: "Memory") {
            if terp.notes.isEmpty { Empty(title: "Nothing remembered yet", hint: "Say “remember that my mom's birthday is on the 4th of May”. Terp uses these notes for every request, and you can remove any of them here.") }
            else {
                Block { ForEach(terp.notes, id: \.self) { n in HStack(spacing: 12) { Text(n).font(.system(size: 15)).lineSpacing(3).textSelection(.enabled); Spacer(minLength: 10); Button("Forget") { terp.forget(n) }.buttonStyle(Pill(tall: 30)).accessibilityLabel("Forget: \(n)") } } }
                Text("Kept on this Mac. With each longer request they also go to the brain you chose.").font(.system(size: 13)).foregroundStyle(Look.dim).padding(.top, 14).padding(.leading, 2)
            }
        }
    }
}
