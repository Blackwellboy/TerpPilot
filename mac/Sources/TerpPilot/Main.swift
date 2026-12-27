import SwiftUI
import TerpCore

@MainActor @Observable final class Nav {
    enum Place: String, CaseIterable, Identifiable {
        case home, history, helpers, routines, memory, say, settings
        var id: String { rawValue }
        var icon: String { switch self { case .home: "waveform"; case .history: "clock"; case .helpers: "person.2"; case .routines: "repeat"; case .memory: "bookmark"; case .say: "text.bubble"; case .settings: "gearshape" } }
        var name: String {
            let french: String = switch self {
            case .home: "Accueil"
            case .history: "Historique"
            case .helpers: "Assistants"
            case .routines: "Routines"
            case .memory: "Mémoire"
            case .say: "Exemples"
            case .settings: "Réglages"
            }
            return interfaceText(self == .say ? "Examples" : rawValue.capital, french)
        }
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
                    Text(interfaceText("Tap to talk, or hold it while you speak.", "Appuyez pour parler ou maintenez les touches pendant que vous parlez.")).font(.system(size: 12)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
                } else {
                    Text(interfaceText("Talk shortcut unavailable", "Raccourci vocal indisponible")).font(.system(size: 12)).foregroundStyle(Look.dim)
                    Button(interfaceText("Retry shortcut", "Réessayer")) { terp.retryShortcut() }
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
        guard let shortcut = terp.shortcut else { return german ? "Klicke auf das Mikrofon oder schreibe hier." : interfaceText("Click the microphone to talk, or type here", "Cliquez sur le micro pour parler ou écrivez ici.") }
        return german ? "Drücke in einer App \(shortcut) und sprich, oder schreibe hier." : interfaceText("Press \(shortcut) in any app and talk, or type it here", "Appuyez sur \(shortcut) dans une app et parlez, ou écrivez ici.")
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
                    if terp.undoable && !terp.busy { Button(interfaceText("Undo", "Annuler")) { terp.undo() }.buttonStyle(Pill(tall: 26)) }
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
                .accessibilityHint(interfaceText("Arrow up brings back what you asked before", "Flèche vers le haut : rappeler votre dernière demande"))
            if terp.phase == .working || terp.speaking { Button(interfaceText("Stop", "Arrêter")) { terp.stop() }.buttonStyle(Pill(tall: 40)) }
            else if !nav.text.trimmingCharacters(in: .whitespaces).isEmpty { Button(action: send) { Image(systemName: "arrow.up").font(.system(size: 16, weight: .bold)).foregroundStyle(Look.onLime).frame(width: 40, height: 40).background(Look.lime, in: .circle) }.buttonStyle(.plain).accessibilityLabel(interfaceText("Send", "Envoyer")) }
            else {
                Button { terp.toggle() } label: {
                    Image(systemName: terp.open ? "stop.fill" : "mic.fill").font(.system(size: terp.open ? 13 : 16, weight: .semibold)).foregroundStyle(terp.open ? Look.ink : Look.onLime)
                        .frame(width: 40, height: 40).background(terp.open ? AnyShapeStyle(.white.opacity(0.14)) : AnyShapeStyle(Look.lime), in: .circle).contentTransition(.symbolEffect(.replace))
                }.buttonStyle(.plain).help(terp.open ? interfaceText("Stop listening", "Arrêter l’écoute") : interfaceText("Talk", "Parler")).accessibilityLabel(terp.open ? interfaceText("Stop listening", "Arrêter l’écoute") : interfaceText("Talk", "Parler"))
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
                Button { terp.click(false, asked: asked) } label: { Text(terp.prefs.language == .de ? "Nein, lassen" : interfaceText("No, leave it", "Non, annuler")) }.buttonStyle(Pill(tall: 42, wide: true)).keyboardShortcut(.cancelAction)
                Button { terp.click(true, asked: asked) } label: { Text(terp.prefs.language == .de ? "Ja, ausführen" : interfaceText("Yes, do it", "Oui, confirmer")) }.buttonStyle(Pill(kind: .amber, tall: 42, wide: true))
            }
        }
        .id(asked)
        .padding(16).background(Look.softer, in: .rect(cornerRadius: 22)).overlay(RoundedRectangle(cornerRadius: 22).strokeBorder(Look.amber, lineWidth: 1.5))
    }
}

/// Things to say, for the first days.
private struct Tries: View {
    var terp: Assistant, more: () -> Void
    private let all: [(command: String, french: String)] = [
        ("Open Calculator", "Ouvre Calculette"),
        ("Search YouTube for lofi", "Cherche « lofi » sur YouTube"),
        ("Turn the volume to 30", "Mets le volume à 30"),
        ("Safari left, Notes right", "Safari à gauche, Notes à droite"),
        ("Show numbers", "Affiche les numéros"),
        ("Tell me when this is done", "Préviens-moi quand ce sera fini")
    ]
    var body: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack {
                Text(interfaceText("Try saying", "Essayez de dire")).font(.system(size: 13, weight: .medium)).foregroundStyle(Look.dim).accessibilityAddTraits(.isHeader)
                Spacer()
                Button(interfaceText("More examples", "Autres exemples"), action: more).buttonStyle(.plain).font(.system(size: 13, weight: .medium)).foregroundStyle(Look.dim)
            }.padding(.horizontal, 20)
            LazyVGrid(columns: [GridItem(.flexible(), spacing: 4), GridItem(.flexible(), spacing: 4)], spacing: 0) {
                ForEach(all.indices, id: \.self) { i in
                    let item = all[i]
                    TryRow(text: interfaceText(item.command, item.french)) { terp.request(item.command) }
                }
            }.padding(.horizontal, 8)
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
                    row("eye", interfaceText("Waiting for \(w.what)", "En attente : \(w.what)"), cancel: interfaceText("Stop waiting for \(w.what)", "Ne plus attendre : \(w.what)")) { terp.remove(w) } time: { EmptyView() }
                }
                ForEach(terp.alarms) { a in
                    let name: String = (a.what.isEmpty ? interfaceText("Timer", "Minuteur") : a.what.hasPrefix("to ") ? String(a.what.dropFirst(3)) : a.what).capital
                    row("timer", name, cancel: a.what.isEmpty ? interfaceText("Cancel timer", "Annuler le minuteur") : interfaceText("Cancel timer for \(a.what)", "Annuler le minuteur : \(a.what)")) { terp.remove(a) } time: {
                        Text(timerInterval: Date()...max(Date(), a.at), countsDown: true).font(.system(size: 15).monospacedDigit()).foregroundStyle(Look.dim)
                    }
                }
                ForEach(terp.plans) { p in
                    row(p.icon, p.title, cancel: interfaceText("Cancel \(p.title), \(p.when)", "Annuler \(p.title), \(p.when)")) { terp.remove(p) } time: {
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
            Button(action: end) { Image(systemName: "xmark") }.buttonStyle(RoundIcon(size: 26)).help(interfaceText("Cancel", "Annuler")).accessibilityLabel(cancel)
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
                    Text(permits.hands ? interfaceText("Terp can't hear you yet", "Terp ne vous entend pas encore") : interfaceText("Terp can't see your windows yet", "Terp ne voit pas encore vos fenêtres")).font(.system(size: 14, weight: .semibold))
                    Text(permits.hands ? interfaceText("Allow the microphone, or just type.", "Autorisez l’accès au micro ou écrivez votre demande.") : permits.recovery.install ?? HandsPane.turnOn(permits.appName, bundled: permits.isAppBundle))
                        .font(.system(size: 13)).foregroundStyle(Look.dim).fixedSize(horizontal: false, vertical: true)
                }
                Spacer()
                Button(permits.hands ? interfaceText("Allow", "Autoriser") : permits.handsLabel) { permits.hands ? permits.askMic() : permits.askHands() }.buttonStyle(Pill(kind: .amber))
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
            let d = c.isDateInToday(r.at) ? interfaceText("Today", "Aujourd’hui") : c.isDateInYesterday(r.at) ? interfaceText("Yesterday", "Hier") : c.isDate(r.at, equalTo: Date(), toGranularity: .year) ? r.at.formatted(.dateTime.weekday(.wide).day().month(.wide)) : r.at.formatted(.dateTime.day().month(.wide).year())
            if out.last?.0 == d { out[out.count - 1].1.append(r) } else { out.append((d, [r])) }
        }
        return out
    }
    private func toggle(_ id: UUID) { withAnimation(Look.ease) { if open.remove(id) == nil { open.insert(id) } } }
    var body: some View {
        Page(title: interfaceText("History", "Historique")) {
            if !terp.history.isEmpty { SearchBox(text: $find, name: interfaceText("Search the history", "Rechercher dans l’historique")) }
        } content: {
            if terp.history.isEmpty { Empty(title: interfaceText("Nothing asked yet", "Aucune demande pour le moment"), hint: (terp.shortcut.map { interfaceText("Press \($0)", "Appuyez sur \($0)") } ?? interfaceText("Use Talk in the menu bar", "Choisissez « Parler » dans la barre des menus")) + interfaceText(" and tell Terp to open something. What you ask, what it did and how long it took shows up here.", " et demandez à Terp d’ouvrir une app. Vous retrouverez ici votre demande, les actions réalisées et leur durée.")) }
            else if days.isEmpty { Empty(title: interfaceText("Nothing with “\(find)”", "Aucun résultat pour « \(find) »"), hint: interfaceText("Try fewer or shorter words.", "Essayez des mots plus courts ou moins nombreux.")) }
            ForEach(days, id: \.0) { day, rows in
                Heading(text: day).padding(.top, day == days.first?.0 ? -26 : 0)
                Block {
                    ForEach(rows) { r in
                        HistoryRow(r: r, open: open.contains(r.id), toggle: { toggle(r.id) }, again: { terp.request(r.goal) }, save: { terp.save(r) }, remove: { withAnimation(Look.ease) { terp.remove(r) } })
                    }
                }
            }
            if !terp.history.isEmpty && find.isEmpty {
                Button(interfaceText("Clear history", "Effacer l’historique")) { sure = true }.buttonStyle(Pill()).padding(.top, 24)
                    .confirmationDialog(interfaceText("Clear all of the history?", "Effacer tout l’historique ?"), isPresented: $sure) { Button(interfaceText("Clear history", "Effacer l’historique"), role: .destructive) { terp.clearHistory() } } message: { Text(interfaceText("This cannot be undone.", "Cette action est irréversible.")) }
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
                        if !r.usedModel { Image(systemName: "bolt.fill").font(.system(size: 9)).foregroundStyle(Look.lime).help(interfaceText("Handled without a model", "Sans modèle")).accessibilityLabel(interfaceText("Handled without a model", "Sans modèle")) }
                        Text(r.durationLabel).modifier(Small())
                    }
                }.contentShape(.rect)
            }.buttonStyle(.plain).accessibilityValue(r.ended + (open ? interfaceText(", expanded", ", déplié") : interfaceText(", collapsed", ", replié")))
            if open {
                VStack(alignment: .leading, spacing: 5) {
                    if let detail = r.timingDetail {
                        Text(detail).font(.system(size: 13).monospacedDigit()).foregroundStyle(Look.dim).fixedSize(horizontal: false, vertical: true)
                            .help(interfaceText("Total time includes waiting for approval. Model calls include failed attempts.", "La durée totale inclut l’attente de votre accord. Les appels au modèle incluent les tentatives échouées."))
                    }
                    ForEach(Array(r.steps.enumerated()), id: \.offset) { i, s in HStack(alignment: .firstTextBaseline, spacing: 9) { Text("\(i + 1)").modifier(Small()).frame(width: 16, alignment: .trailing); Text(s).font(.system(size: 13.5)).foregroundStyle(Look.ink.opacity(0.85)) } }
                    HStack(spacing: 8) {
                        Button(interfaceText("Do it again", "Relancer"), action: again).buttonStyle(Pill(tall: 30))
                        Button(interfaceText("Save as text", "Enregistrer en texte"), action: save).buttonStyle(Pill(tall: 30))
                        Spacer(minLength: 8)
                        Button(interfaceText("Delete", "Supprimer")) { sure = true }.buttonStyle(Pill(tall: 30)).accessibilityLabel(interfaceText("Delete this entry", "Supprimer cette entrée"))
                            .confirmationDialog(interfaceText("Delete this entry?", "Supprimer cette entrée ?"), isPresented: $sure) { Button(interfaceText("Delete", "Supprimer"), role: .destructive, action: remove) } message: { Text(interfaceText("This cannot be undone.", "Cette action est irréversible.")) }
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
        Page(title: interfaceText("What you can say", "Exemples de commandes")) { SearchBox(text: $find, name: interfaceText("Search the examples", "Rechercher un exemple")) } content: {
            Text(interfaceText("Say these in your own words. Press one to put it in the text box and change it.", "Utilisez vos propres mots. Cliquez sur un exemple pour le modifier dans le champ de saisie.")).font(.system(size: 14)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
            Label(interfaceText("Done by the app itself, without a model", "Exécuté par l’app, sans modèle"), systemImage: "bolt.fill").font(.system(size: 13)).foregroundStyle(Look.dim).padding(.top, 6)
            if groups.isEmpty { Empty(title: interfaceText("No example with “\(find)”", "Aucun exemple pour « \(find) »"), hint: interfaceText("Terp may still know it. Just say it.", "Terp peut quand même comprendre. Essayez de le dire.")).padding(.top, 16) }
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
        .buttonStyle(.plain).onHover { over = $0 }.accessibilityLabel(s.text).accessibilityValue(s.free ? interfaceText("Needs no model", "Sans modèle") : interfaceText("Needs a model", "Modèle requis")).accessibilityHint(interfaceText("Puts it in the text box", "Insère le texte dans le champ de saisie"))
    }
}

// MARK: helpers

struct HelpersPage: View {
    var terp: Assistant
    @State private var open: Set<UUID> = []
    private func toggle(_ id: UUID) { withAnimation(Look.ease) { if open.remove(id) == nil { open.insert(id) } } }
    var body: some View {
        Page(title: interfaceText("Helpers", "Assistants")) {
            if terp.helped.isEmpty { Empty(title: interfaceText("Somebody to look it up", "Confiez une recherche à un assistant"), hint: interfaceText("Say “have an agent compare the three best standing desks” and go on with your work. Terp tells you when the answer is ready. Helpers only search and write: they can’t open, change or send anything on this Mac.", "Dites « Demande à un agent de comparer les trois meilleurs bureaux assis-debout ». Terp vous préviendra dès que la réponse sera prête. Les assistants peuvent seulement chercher et rédiger. Ils ne peuvent rien ouvrir, modifier ni envoyer sur ce Mac.")) }
            else {
                Block { ForEach(terp.helped) { h in HelperRow(terp: terp, h: h, open: open.contains(h.id)) { toggle(h.id) } } }
                Text(terp.prefs.brain.searches ? interfaceText("Up to three work at once, with the brain you chose, and count against its plan. Answers are kept on this Mac.", "Jusqu’à trois assistants travaillent en parallèle avec le modèle choisi. Leur utilisation compte dans votre forfait. Les réponses restent sur ce Mac.") : interfaceText("The brain you chose can’t search the web, so helpers answer from what it knows. Answers are kept on this Mac.", "Le modèle choisi ne peut pas chercher sur le Web. Les assistants répondent à partir de ses connaissances. Les réponses restent sur ce Mac."))
                    .font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(2).padding(.top, 14).padding(.leading, 2)
            }
        }
    }
}

private struct HelperRow: View {
    var terp: Assistant, h: Helper, open: Bool, toggle: () -> Void
    private var under: String {
        switch h.state {
        case .waiting: return interfaceText("Waiting for a place", "En attente d’une place")
        case .working: return interfaceText("Working", "En cours")
        case .done: return h.web ? interfaceText("Ready", "Terminé") : interfaceText("Ready, written without the web", "Réponse prête, sans recherche sur le Web")
        case .failed: return h.trouble
        case .stopped: return interfaceText("Stopped", "Arrêté")
        case .cut: return interfaceText("Cut off when TerpPilot closed", "Interrompu à la fermeture de TerpPilot")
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
                }.buttonStyle(.plain).accessibilityValue(open ? interfaceText("Expanded", "Déplié") : interfaceText("Collapsed", "Replié"))
                if h.active { Button(interfaceText("Stop", "Arrêter")) { terp.stop(h) }.buttonStyle(Pill(tall: 30)).accessibilityLabel(interfaceText("Stop the \(h.title)", "Arrêter : \(h.title)")) }
                else if h.readable { Button(interfaceText("Copy", "Copier")) { terp.copy(h) }.buttonStyle(Pill(tall: 30)).accessibilityLabel(interfaceText("Copy the \(h.title)", "Copier : \(h.title)")) }
                else { Button(interfaceText("Try again", "Réessayer")) { terp.again(h) }.buttonStyle(Pill(tall: 30)).accessibilityLabel(interfaceText("Try the \(h.title) again", "Relancer : \(h.title)")) }
            }
            if open { more.transition(.opacity) }
        }
    }
    private var more: some View {
        VStack(alignment: .leading, spacing: 10) {
            Text(interfaceText("You asked: \(h.task)", "Votre demande : \(h.task)")).font(.system(size: 13.5)).foregroundStyle(Look.dim).textSelection(.enabled)
            ForEach(Array(h.notes.enumerated()), id: \.offset) { _, n in Text(interfaceText("And: \(n)", "Et : \(n)")).font(.system(size: 13.5)).foregroundStyle(Look.dim) }
            if !h.answer.isEmpty { Text(verbatim: h.answer).font(.system(size: 14.5)).lineSpacing(3).textSelection(.enabled) }          // as it is: nothing in it can be clicked
            if !h.active {
                HStack(spacing: 8) {
                    if h.readable {
                        if terp.speaking { Button(interfaceText("Stop reading", "Arrêter la lecture")) { terp.stopReading() }.buttonStyle(Pill(tall: 30)) } else { Button(interfaceText("Read aloud", "Lire à voix haute")) { terp.read(h) }.buttonStyle(Pill(tall: 30)) }
                        Button(interfaceText("Save as text", "Enregistrer en texte")) { terp.save(h) }.buttonStyle(Pill(tall: 30))
                    }
                    Spacer(minLength: 8)
                    Button(interfaceText("Remove", "Retirer")) { terp.remove(h) }.buttonStyle(Pill(tall: 30)).accessibilityLabel(interfaceText("Remove the \(h.title)", "Retirer : \(h.title)"))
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
        Page(title: interfaceText("Routines", "Routines")) { Button(interfaceText("New routine", "Nouvelle routine")) { editing = Routine(name: "", goals: [""]) }.buttonStyle(Pill(kind: terp.routines.isEmpty ? .main : .quiet)) } content: {
            if terp.routines.isEmpty { Empty(title: interfaceText("One phrase, several things", "Une phrase pour plusieurs actions"), hint: interfaceText("Say “when I say stream mode, open OBS, mute the sound and turn on dark mode”. From then on, “stream mode” does all of it. Or make one here.", "Dites « Quand je dis mode streaming, ouvre OBS, coupe le son et active le mode sombre ». Ensuite, dites « mode streaming » pour tout lancer. Vous pouvez aussi créer une routine ici.")) }
            else {
                Block {
                    ForEach(terp.routines) { r in
                        HStack(alignment: .center, spacing: 12) {
                            VStack(alignment: .leading, spacing: 3) {
                                Text("“\(r.name.capital)”").font(.system(size: 15, weight: .medium))
                                Text(r.goals.joined(separator: interfaceText(", then ", ", puis "))).font(.system(size: 14)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
                            }
                            Spacer(minLength: 10)
                            Button { editing = r } label: { Image(systemName: "pencil") }.buttonStyle(RoundIcon()).help(interfaceText("Change", "Modifier")).accessibilityLabel(interfaceText("Change \(r.name)", "Modifier \(r.name)"))
                            Button(interfaceText("Run", "Lancer")) { terp.run(r) }.buttonStyle(Pill()).disabled(terp.busy).accessibilityLabel(interfaceText("Run \(r.name)", "Lancer \(r.name)"))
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
        return taken.contains(n) ? interfaceText("There is a routine with that name.", "Une routine porte déjà ce nom.") : !n.isEmpty && (Words.isStop(n) || Words.verdict(n) != nil || Words.mode(n) != nil || Words.voiceSpeed(n, current: 1) != nil) ? interfaceText("Those words mean something else already.", "Ces mots servent déjà à une autre commande.") : nil
    }
    private var good: Bool { clash == nil && !Words.clean(r.name).isEmpty && goals.contains { !$0.text.trimmingCharacters(in: .whitespaces).isEmpty } }
    var body: some View {
        VStack(alignment: .leading, spacing: 18) {
            Text(exists ? interfaceText("Change routine", "Modifier la routine") : interfaceText("New routine", "Nouvelle routine")).font(.wide(19))
            VStack(alignment: .leading, spacing: 7) { Text(interfaceText("When I say", "Quand je dis")).font(.system(size: 13)).foregroundStyle(Look.dim); Box(text: $r.name, hint: interfaceText("stream mode", "mode streaming")).accessibilityLabel(interfaceText("When I say", "Quand je dis")); if let clash { Text(clash).font(.system(size: 13)).foregroundStyle(Look.red) } }
            VStack(alignment: .leading, spacing: 7) {
                Text(interfaceText("Do this, in order", "Actions à effectuer dans cet ordre")).font(.system(size: 13)).foregroundStyle(Look.dim)
                ForEach($goals) { $g in
                    let i = goals.firstIndex { $0.id == g.id } ?? 0
                    HStack(spacing: 6) {
                        Box(text: $g.text, hint: [interfaceText("open OBS", "ouvre OBS"), interfaceText("mute the sound", "coupe le son"), interfaceText("turn on dark mode", "active le mode sombre")][i % 3]).accessibilityLabel(interfaceText("Step \(i + 1)", "Étape \(i + 1)"))
                        if goals.count > 1 { Button { goals.removeAll { $0.id == g.id } } label: { Image(systemName: "minus") }.buttonStyle(RoundIcon(size: 28)).accessibilityLabel(interfaceText("Remove step \(i + 1)", "Supprimer l’étape \(i + 1)")) }
                    }
                }
                if goals.count < 12 { Button { goals.append(Goal(text: "")) } label: { Label(interfaceText("Add a step", "Ajouter une étape"), systemImage: "plus") }.buttonStyle(Pill(tall: 30)) }
            }
            HStack {
                if exists { Button(interfaceText("Delete routine", "Supprimer la routine")) { remove(); dismiss() }.buttonStyle(Pill()) }
                Spacer()
                Button(interfaceText("Cancel", "Annuler")) { dismiss() }.buttonStyle(Pill()).keyboardShortcut(.cancelAction)
                Button(interfaceText("Save", "Enregistrer")) { r.name = Words.clean(r.name).joined(separator: " "); r.goals = goals.map { $0.text.trimmingCharacters(in: .whitespaces) }.filter { !$0.isEmpty }; save(r); dismiss() }.buttonStyle(Pill(kind: .main)).keyboardShortcut(.defaultAction).disabled(!good)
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
        Page(title: interfaceText("Memory", "Mémoire")) {
            if terp.notes.isEmpty { Empty(title: interfaceText("Nothing remembered yet", "Aucune note pour le moment"), hint: interfaceText("Say “remember that my mom's birthday is on the 4th of May”. Terp uses these notes for every request, and you can remove any of them here.", "Dites « Retiens que l’anniversaire de ma mère est le 4 mai ». Terp utilise ces notes à chaque demande. Vous pouvez les supprimer ici.")) }
            else {
                Block { ForEach(terp.notes, id: \.self) { n in HStack(spacing: 12) { Text(n).font(.system(size: 15)).lineSpacing(3).textSelection(.enabled); Spacer(minLength: 10); Button(interfaceText("Forget", "Oublier")) { terp.forget(n) }.buttonStyle(Pill(tall: 30)).accessibilityLabel(interfaceText("Forget: \(n)", "Oublier : \(n)")) } } }
                Text(interfaceText("Kept on this Mac. With each longer request they also go to the brain you chose.", "Ces notes restent sur ce Mac. À chaque demande longue, elles sont aussi envoyées au modèle choisi.")).font(.system(size: 13)).foregroundStyle(Look.dim).padding(.top, 14).padding(.leading, 2)
            }
        }
    }
}
