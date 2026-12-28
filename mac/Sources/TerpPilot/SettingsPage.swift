import AppKit
import AVFoundation
import ServiceManagement
import SwiftUI
import TerpCore

private struct Line<Right: View>: View {
    var title: String, about = ""
    @ViewBuilder var right: Right
    var body: some View {
        HStack(alignment: .center, spacing: 18) {
            VStack(alignment: .leading, spacing: 3) {
                Text(title).font(.system(size: 15, weight: .medium))
                if !about.isEmpty { Text(about).font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true) }
            }
            Spacer(minLength: 12)
            right
        }
    }
}

private struct LanguagePicker: View {
    @Binding var selection: Tongue

    var body: some View {
        Picker(ui("Language", "Langue"), selection: $selection) {
            ForEach(Tongue.allCases, id: \.self) { Text($0.name).tag($0) }
        }
        .labelsHidden().fixedSize()
        .help(ui("Language for speaking and replies", "Langue de la conversation et des réponses"))
    }
}

struct SettingsPage: View {
    private var shortcutHelp: String {
        guard terp.shortcutTaken else { return ui("Works in every app. Tap to talk, or hold it while you speak.", "Fonctionne dans toutes les applications. Appuyez pour parler, ou maintenez la touche pendant que vous parlez.") }
        if let active = terp.shortcut { return ui("The selected shortcut is unavailable. \(active) still works.", "Le raccourci sélectionné est indisponible. \(active) fonctionne toujours.") }
        return ui("The selected shortcut is unavailable. Click the microphone to talk, or choose a different shortcut.", "Le raccourci sélectionné est indisponible. Cliquez sur le micro pour parler, ou choisissez un autre raccourci.")
    }
    private var unknownPen: Int? {
        guard let n = terp.prefs.penShortcut, !Shortcut.pens.indices.contains(n) else { return nil }
        return n
    }
    private var dictationHelp: String {
        let key = terp.penName
        if unknownPen != nil {
            return ui("Choose a new shortcut for dictation.", "Choisissez un nouveau raccourci pour la dictée.") + (key.isEmpty ? ui(" The saved choice is unavailable.", " Le choix enregistré est indisponible.") : ui(" \(key) still works.", " \(key) fonctionne toujours."))
        }
        if terp.penTaken {
            if !key.isEmpty { return ui("The selected shortcut is unavailable. \(key) still works.", "Le raccourci sélectionné est indisponible. \(key) fonctionne toujours.") }
            let why = terp.prefs.penShortcut == nil ? ui("No shortcut is available.", "Aucun raccourci n’est disponible.") : ui("The selected shortcut is unavailable.", "Le raccourci sélectionné est indisponible.")
            return ui("\(why) Choose another key, retry, or say “start dictation” in a call.", "\(why) Choisissez une autre touche, réessayez ou dites “start dictation” pendant un appel.")
        }
        if terp.prefs.penShortcut == nil, key != Shortcut.pens.first?.name {
            return ui("Hold \(key) until Dictating appears, speak, then let go. Retry after freeing ⌃⌥D to use it again.", "Maintenez \(key) jusqu’à ce que « Dictée en cours » apparaisse, parlez, puis relâchez. Réessayez après avoir libéré ⌃⌥D pour l’utiliser à nouveau.")
        }
        return ui("Hold \(key) until Dictating appears, speak, then let go. Select text first to change it, for example “shorter”.", "Maintenez \(key) jusqu’à ce que « Dictée en cours » apparaisse, parlez, puis relâchez. Sélectionnez d’abord du texte pour le modifier, par exemple “shorter”.")
    }
    private var spoken: String {
        let t = terp.prefs.language
        if deaf { return ui("macOS cannot turn spoken \(t.english) into text on this Mac. You can still type it.", "macOS ne peut pas transcrire la parole en \(t.name) sur ce Mac. Vous pouvez toujours saisir le texte.") }
        if t == .en || terp.prefs.buttonApprovals { return ui("What you speak with Terp, and what it answers in.", "La langue dans laquelle vous parlez à Terp, et dans laquelle il répond.") }
        return ui("You can say yes or no and give short commands in \(t.english).", "Vous pouvez dire « oui » ou « non » et donner de courtes commandes en français.")
    }
    @Bindable var terp: Assistant
    @State private var login = SMAppService.mainApp.status == .enabled
    @State private var voices: [AVSpeechSynthesisVoice] = []
    @State private var live = LiveReadiness()
    @State private var deaf = false                 // this Mac cannot hear the chosen language
    var body: some View {
        Page(title: ui("Settings", "Réglages")) {
            Button(ui("Run setup again", "Relancer la configuration")) {
                terp.restartSetup()
            }.buttonStyle(Pill()).disabled(!terp.canRestartSetup)
                .help(ui("Finish active calls, tasks and watches first. Your history stays in place.", "Terminez d’abord les appels, tâches et surveillances en cours. Votre historique est conservé."))
        } content: {
            Heading(text: ui("Brain", "Cerveau")).padding(.top, -26)
            BrainPicker(terp: terp)
            Heading(text: ui("Talking", "Parole"))
            Block { CallChoice(terp: terp, live: $live) }
            Block {
                Line(title: ui("Shortcut", "Raccourci"), about: shortcutHelp) {
                    Button(ui("Retry", "Réessayer")) { terp.retryShortcut() }.accessibilityLabel(ui("Retry selected shortcut", "Réessayer le raccourci sélectionné"))
                    Picker(ui("Shortcut", "Raccourci"), selection: $terp.prefs.shortcut) {
                        if !Shortcut.choices.indices.contains(terp.prefs.shortcut) {
                            Text(ui("Unavailable", "Indisponible")).tag(terp.prefs.shortcut).disabled(true)
                        }
                        ForEach(Shortcut.choices.indices, id: \.self) { Text(Shortcut.choices[$0].name).tag($0) }
                    }.labelsHidden().fixedSize()
                }
                Line(title: ui("Language", "Langue"), about: spoken) {
                    LanguagePicker(selection: $terp.prefs.language)
                }
                Line(title: ui("Dictation", "Dictée"), about: dictationHelp) {
                    if unknownPen == nil {
                        Button(ui("Retry", "Réessayer")) { terp.retryDictation() }.accessibilityLabel(ui("Retry dictation shortcut", "Réessayer le raccourci de dictée"))
                    }
                    Picker(ui("Dictation shortcut", "Raccourci de dictée"), selection: $terp.prefs.penShortcut) {
                        if let unknownPen { Text(ui("Unavailable", "Indisponible")).tag(Optional(unknownPen)).disabled(true) }
                        Text(ui("Automatic", "Automatique")).tag(Int?.none)
                        ForEach(Shortcut.pens.indices, id: \.self) { Text(Shortcut.pens[$0].name).tag(Optional($0)) }
                    }.labelsHidden().fixedSize()
                }
                Line(title: ui("Dictation vocabulary", "Vocabulaire de dictée"), about: ui("Opt-in names and words for \(terp.prefs.language.english). Improves on-device recognition and fixes spellings in dictated text without changing commands or approvals.", "Ajoutez des noms et des mots pour la dictée. Les corrections ne modifient ni les commandes ni les approbations.")) {
                    Toggle(ui("Dictation vocabulary", "Vocabulaire de dictée"), isOn: $terp.prefs.vocabulary.enabled).labelsHidden().toggleStyle(Switch())
                }
                if terp.prefs.vocabulary.enabled {
                    DictationVocabularyEditor(terp: terp)
                }
                Line(title: ui("Start with a phrase", "Démarrage par phrase"), about: ui("Say “\(Wake.phrase), open YouTube”, without a key. The microphone is then open all the time, and the bar and the menu bar show it. It is closed while the screen is locked and while the Mac sleeps, and Terp does not listen while it speaks. Voices become text on this Mac only. What does not follow the phrase is forgotten within seconds, never saved and never sent. Anybody near your Mac can say it, and it takes some battery.", "Dites « \(Wake.phrase), ouvre YouTube », sans toucher au clavier. Le micro reste alors ouvert en permanence, et la barre comme la barre des menus l’indiquent. Il est fermé lorsque l’écran est verrouillé et lorsque le Mac est en veille, et Terp n’écoute pas pendant qu’il parle. Les voix ne deviennent du texte que sur ce Mac. Ce qui ne suit pas la phrase est oublié en quelques secondes, jamais enregistré ni envoyé. Toute personne proche de votre Mac peut la prononcer, et cela consomme un peu de batterie.")) {
                    Toggle(ui("Start with a phrase", "Démarrage par phrase"), isOn: Binding(get: { terp.prefs.wake }, set: { on in terp.prefs.wake = on; if on, !terp.permits.mic { terp.permits.askMic() } })).labelsHidden().toggleStyle(Switch())
                }
                Line(title: ui("Require a click to approve", "Exiger un clic pour approuver"), about: ui("A video or someone nearby can say “yes” when the microphone is on. Turn this on to approve only with the Yes button or menu item. You can still say “no” or “stop”.", "Une vidéo ou une personne à proximité peut dire « oui » lorsque le micro est ouvert. Activez cette option pour n’approuver qu’avec le bouton Oui ou l’élément de menu. Vous pouvez toujours dire « non » ou « stop ».")) {
                    Toggle(ui("Require a click to approve", "Exiger un clic pour approuver"), isOn: $terp.prefs.buttonApprovals).labelsHidden().toggleStyle(Switch())
                }
                Line(title: ui("Answer out loud", "Répondre à voix haute"), about: ui("The speaker button on the bar does the same.", "Le bouton haut-parleur de la barre fait la même chose.")) { Toggle(ui("Answer out loud", "Répondre à voix haute"), isOn: $terp.prefs.speaks).labelsHidden().toggleStyle(Switch()) }
                if terp.prefs.speaks {
                    Line(title: ui("Mac voice", "Voix du Mac"), about: voices.isEmpty ? ui("This Mac has no \(terp.prefs.language.english) voice yet. They are free in System Settings, Accessibility, Spoken Content.", "Ce Mac n’a pas encore de voix en \(terp.prefs.language.name). Elles sont gratuites dans Réglages Système, Accessibilité, Contenu énoncé.") : ui("Previews use this Mac. This voice also handles approvals and takes over if the reply server is unavailable.", "Les aperçus utilisent ce Mac. Cette voix gère aussi les approbations et prend le relais si le serveur de réponses est indisponible.")) {
                        Picker(ui("Voice", "Voix"), selection: Binding(get: { Voice.best(terp.prefs.voice, terp.prefs.language)?.identifier ?? "" }, set: { terp.prefs.voice = $0; terp.sample($0) })) {
                            ForEach(voices, id: \.identifier) { Text($0.name).tag($0.identifier) }
                        }.labelsHidden().fixedSize()
                    }
                    Line(title: ui("Voice speed", "Vitesse de la voix"), about: ui("Or say “speak faster”, “speak 20 percent slower”, or “set voice speed to 1.5”.", "Vous pouvez aussi dire “speak faster”, “speak 20 percent slower” ou “set voice speed to 1.5”.")) {
                        Picker(ui("Voice speed", "Vitesse de la voix"), selection: Binding(
                            get: { terp.prefs.voiceSpeed },
                            set: { terp.prefs.voiceSpeed = $0; terp.sample(terp.prefs.voice, speed: $0) }
                        )) {
                            ForEach(Set(Voice.speeds + [terp.prefs.voiceSpeed]).sorted(), id: \.self) { Text(Voice.speedLabel($0)).tag($0) }
                        }.labelsHidden().fixedSize()
                    }
                }
            }
            Heading(text: ui("Hearing", "Écoute"))
            SpeechServerSettings(terp: terp)
            Heading(text: ui("Spoken replies", "Réponses vocales"))
            Block {
                VStack(alignment: .leading, spacing: 10) {
                    Text(ui("Your Mac speaks by default. If enabled, this server can receive the text of replies, reminders and anything you ask Terp to read aloud, including words from your windows. Reading a helper’s answer aloud can send it here even with “Answer out loud” off. Your Mac speaks approval prompts and their results locally.", "Votre Mac parle par défaut. S’il est activé, ce serveur peut recevoir le texte des réponses, des rappels et de tout ce que vous demandez à Terp de lire à voix haute, y compris des mots issus de vos fenêtres. La lecture à voix haute de la réponse d’un assistant peut l’envoyer ici même si « Répondre à voix haute » est désactivé. Votre Mac énonce localement les demandes d’approbation et leurs résultats."))
                        .font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
                    HStack {
                        Text(ui("Reply server address", "Adresse du serveur de réponses")).font(.system(size: 13.5)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading).accessibilityHidden(true)
                        Box(text: $terp.prefs.speechServer.ttsAddress, hint: "https://example.com/v1").accessibilityLabel(ui("Reply server address", "Adresse du serveur de réponses"))
                    }
                    // Only the address field survives an edit. A draft key or an old voice list belongs to one destination.
                    if terp.prefs.speechServer.ttsAddress != SpeechServer.grok {
                        ReplyServerSettings(terp: terp, address: terp.prefs.speechServer.ttsAddress).id(terp.prefs.speechServer.ttsAddress)
                    }
                }
            }
            Heading(text: ui("On screen", "À l’écran"))
            Block {
                Line(title: ui("Show what Terp presses", "Afficher les clics de Terp"), about: ui("A pointer of its own glides to each control. Your mouse stays where it is.", "Un pointeur distinct se déplace jusqu’à chaque contrôle. Votre souris ne bouge pas.")) { Toggle(ui("Show what Terp presses", "Afficher les clics de Terp"), isOn: $terp.prefs.pointer).labelsHidden().toggleStyle(Switch()) }
                Line(title: ui("Keep the bar on screen", "Garder la barre à l’écran"), about: ui("Otherwise it shows up when you talk.", "Sinon, elle apparaît lorsque vous parlez.")) { Toggle(ui("Keep the bar on screen", "Garder la barre à l’écran"), isOn: $terp.prefs.bar).labelsHidden().toggleStyle(Switch()) }
                Line(title: ui("Place of the bar", "Emplacement de la barre"), about: terp.prefs.spot == nil ? ui("Drag the bar anywhere on the screen. It stays there.", "Faites glisser la barre où vous voulez sur l’écran. Elle y reste.") : ui("Where you dragged it.", "Là où vous l’avez fait glisser.")) { if terp.prefs.spot != nil { Button(ui("Put it back", "La remettre en place")) { terp.prefs.spot = nil }.buttonStyle(Pill()) } }
                Line(title: ui("Show in recordings", "Afficher dans les enregistrements"), about: ui("Off asks macOS to leave the bar and the pointer out of screen shares and recordings. Newer versions of macOS may show them all the same, so try it before you rely on it.", "Désactivé, macOS est invité à exclure la barre et le pointeur des partages d’écran et des enregistrements. Les versions récentes de macOS peuvent les afficher malgré tout ; essayez avant de vous y fier.")) { Toggle(ui("Show in recordings", "Afficher dans les enregistrements"), isOn: $terp.prefs.recorded).labelsHidden().toggleStyle(Switch()) }
                Line(title: ui("Open at login", "Ouvrir à la connexion")) {
                    Toggle(ui("Open at login", "Ouvrir à la connexion"), isOn: Binding(get: { login }, set: { on in try? on ? SMAppService.mainApp.register() : SMAppService.mainApp.unregister(); login = SMAppService.mainApp.status == .enabled; if on, SMAppService.mainApp.status == .requiresApproval { SMAppService.openSystemSettingsLoginItems() } })).labelsHidden().toggleStyle(Switch())
                }
            }
            Heading(text: ui("What Terp may do", "Ce que Terp peut faire"))
            Permissions(terp: terp, all: true)
            DoctorView(terp: terp)
            Heading(text: terp.prefs.language == .de ? "Lokale Anleitungen" : ui("Local skills", "Compétences locales"))
            GuideSettings(terp: terp)
            Heading(text: terp.prefs.language == .de ? "MCP-Tools" : ui("MCP tools", "Outils MCP"))
            MCPSettings(terp: terp)
            Heading(text: ui("Never look at", "À ne jamais regarder"))
            Privates(terp: terp)
            Heading(text: ui("Other agents", "Autres agents"))
            Agents(terp: terp)
            Text(ui("Terp asks before it sends, posts, deletes, buys or allows something, and before it types into a terminal. That is decided by its code, not by a model, and it can't be turned off.", "Terp demande avant d’envoyer, de publier, de supprimer, d’acheter ou d’autoriser quoi que ce soit, et avant de saisir dans un terminal. C’est décidé par son code, pas par un modèle, et cela ne peut pas être désactivé."))
                .font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(3).padding(.top, 14).padding(.horizontal, 2)
        }
        .task(id: terp.prefs.language) {
            let t = terp.prefs.language
            voices = Voice.all(t); deaf = false
            let none = await Ears.locale(t) == nil
            if t == terp.prefs.language { deaf = none }
        }
        .onAppear { terp.permits.look(); login = SMAppService.mainApp.status == .enabled }
    }
}

private struct GuideSettings: View {
    @Bindable var terp: Assistant
    private var german: Bool { terp.prefs.language == .de }
    private var status: String {
        switch terp.guides {
        case .off: return german ? "Aus" : ui("Off", "Désactivé")
        case .loading: return german ? "Wird geladen…" : ui("Loading…", "Chargement…")
        case .empty: return german ? "Keine Anleitungen gefunden" : ui("No guides found", "Aucun guide trouvé")
        case .ready(let count): return german ? "\(count) geladen" : ui("\(count) loaded", "\(count) chargés")
        }
    }
    private var sharing: String {
        guard terp.prefs.brain.supportsLocalTools else {
            return german
                ? "Apple Intelligence kann lokale Anleitungen weder suchen noch lesen. Wähle ein anderes Modell und lade die Anleitungen erneut. Deine Dateien bleiben erhalten."
                : ui("Apple Intelligence can’t search or read local guides. Choose another brain and load the guides to use them. Your files stay in place.", "Apple Intelligence ne peut ni rechercher ni lire les guides locaux. Choisissez un autre cerveau et chargez les guides pour les utiliser. Vos fichiers restent en place.")
        }
        guard let destination = terp.prefs.skillDestination else {
            return german ? "Prüfe den Modellnamen unter „Brain“. Nutze bei einem Server den vollständigen Hostnamen, localhost oder eine IP-Adresse."
                : ui("Check the model name under Brain. For a server, use a full host name, localhost or an IP address.", "Vérifiez le nom du modèle sous « Cerveau ». Pour un serveur, utilisez un nom d’hôte complet, localhost ou une adresse IP.")
        }
        return german
            ? "Laden erstellt eine lokale Liste für diese Sitzung. Vor jeder Übermittlung an \(destination) musst du klicken. Eine Suche teilt nur die passenden Namen, das Lesen teilt Name und Inhalt der Anleitung."
            : ui("Load builds a local list for this session. Each transfer to \(destination) requires your click. A search shares matching names only. Reading shares the guide’s name and contents.", "Le chargement crée une liste locale pour cette session. Chaque transfert vers \(destination) nécessite votre clic. Une recherche ne partage que les noms correspondants. La lecture partage le nom et le contenu du guide.")
    }
    var body: some View {
        Block {
            Line(title: status, about: sharing) {
                HStack(spacing: 8) {
                    if terp.guides != .off {
                        Button(german ? "Ausschalten" : ui("Disable", "Désactiver")) { terp.disableSkills() }.buttonStyle(Pill(tall: 30))
                    }
                    if case .loading = terp.guides {
                        ProgressView().controlSize(.small)
                    } else {
                        Button(terp.guides == .off ? (german ? "Laden" : ui("Load", "Charger")) : (german ? "Neu laden" : ui("Reload", "Recharger"))) {
                            terp.reloadSkills()
                        }.buttonStyle(Pill(tall: 30)).disabled(!terp.canLoadSkills)
                    }
                }
            }
            VStack(alignment: .leading, spacing: 6) {
                Text(german ? "Lege hier pro Unterordner eine SKILL.md ab. Laden ist nur außerhalb eines Anrufs möglich, wenn Terp nichts ausführt."
                     : ui("Put one SKILL.md in each subfolder here. Load when Terp is idle and the call has ended.", "Placez un fichier SKILL.md dans chaque sous-dossier ici. Chargez lorsque Terp est inactif et que l’appel est terminé."))
                    .font(.system(size: 13)).foregroundStyle(Look.dim).fixedSize(horizontal: false, vertical: true)
                Text(terp.skillsFolder.path).font(.system(size: 12.5, design: .monospaced)).textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
            }
        }
    }
}

/// Local stdio MCP servers that Terp itself can call while working.
struct MCPSettings: View {
    @Bindable var terp: Assistant
    private var german: Bool { terp.prefs.language == .de }
    private var guidance: String? {
        switch terp.mcpFile {
        case .unread, .missing:
            return german
                ? "Lege hier eine mcp.json mit vertrauenswürdigen lokalen Servern und erlaubten Tools an. Keine Schlüssel oder Passwörter eintragen. Erst „Neu laden“ liest die Datei. Es startet kein Programm."
                : ui("Create mcp.json here with trusted local servers and the tools you allow. Leave out keys and passwords. Reload reads the file without starting any programs.", "Créez ici un fichier mcp.json avec des serveurs locaux de confiance et les outils que vous autorisez. N’y mettez ni clés ni mots de passe. Recharger lit le fichier sans lancer de programme.")
        case .invalid:
            return german ? "Die Datei konnte nicht geladen werden. Prüfe den vollständigen Programmpfad und die Tool-Liste. Alle Server sind aus."
                : ui("Couldn’t load the file. Check the absolute program path and tool list. All servers are off.", "Impossible de charger le fichier. Vérifiez le chemin absolu du programme et la liste d’outils. Tous les serveurs sont désactivés.")
        case .loaded:
            if terp.mcpSession.servers.isEmpty { return german ? "Keine Server eingetragen." : ui("No servers listed.", "Aucun serveur indiqué.") }
            guard terp.prefs.brain.supportsLocalTools else { return nil }
            if !terp.canStartMCP { return german ? "Beende den Anruf und warte, bis Terp fertig ist, bevor du einen Server startest." : ui("End the call and wait for Terp to finish before starting a server.", "Terminez l’appel et attendez que Terp ait fini avant de démarrer un serveur.") }
            return german ? "Server stoppen beim Wechsel zu Apple Intelligence, beim Sperren, im Ruhezustand, beim Neuladen oder Beenden. Terp fragt vor jedem Tool-Aufruf."
                : ui("Servers stop when you switch to Apple Intelligence, lock, sleep, reload or quit. Terp asks before each tool call.", "Les serveurs s’arrêtent lorsque vous passez à Apple Intelligence, verrouillez, mettez en veille, rechargez ou quittez. Terp demande confirmation avant chaque appel d’outil.")
        }
    }

    private func status(_ server: MCPServerConfig) -> String {
        guard server.enabled else { return german ? "Aus" : ui("Off", "Désactivé") }
        let value = terp.mcpStatus[server.name] ?? "Starting…"
        switch value {
        case "Starting…": return german ? "Startet…" : ui("Starting…", "Démarrage…")
        case "No matching tools": return german ? "Keine passenden Tools" : ui("No matching tools", "Aucun outil correspondant")
        case "Stopped", "Off": return german ? "Gestoppt" : ui("Stopped", "Arrêté")
        case "Could not connect": return german ? "Verbindung fehlgeschlagen" : ui("Could not connect", "Connexion impossible")
        default:
            if let count = Int(value.prefix(while: \.isNumber)), value == "\(count) tools ready" {
                return german ? "\(count) Tools bereit" : ui("\(count) tools ready", "\(count) outils prêts")
            }
            return german ? "Nicht verfügbar" : ui("Unavailable", "Indisponible")
        }
    }

    var body: some View {
        let session = terp.mcpSession
        Block {
            if !terp.prefs.brain.supportsLocalTools {
                Text(german
                     ? "Apple Intelligence kann keine MCP-Tools aufrufen. Wähle ein anderes Modell, um einen Server zu starten. Die Konfiguration bleibt erhalten."
                     : ui("Apple Intelligence can’t call MCP tools. Choose another brain to start a server. Your configuration stays saved.", "Apple Intelligence ne peut pas appeler d’outils MCP. Choisissez un autre cerveau pour démarrer un serveur. Votre configuration reste enregistrée."))
                    .font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
            }
            ForEach(session.servers) { s in
                Line(title: s.name, about: status(s)) {
                    if s.enabled {
                        Button(german ? "Stoppen" : ui("Stop", "Arrêter")) { terp.stopMCP(s, from: session.revision) }.buttonStyle(Pill(tall: 30))
                    } else {
                        Button(german ? "Prüfen…" : ui("Review…", "Vérifier…")) { terp.reviewMCP(s, from: session.revision) }
                            .buttonStyle(Pill(tall: 30)).disabled(!terp.canStartMCP)
                    }
                }
            }.id(session.revision)
            VStack(alignment: .leading, spacing: 9) {
                if let guidance {
                    Text(guidance).font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
                }
                Text(terp.mcpConfigURL.path).font(.system(size: 12.5, design: .monospaced)).textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
                HStack(spacing: 8) {
                    Button(german ? "Neu laden" : ui("Reload", "Recharger")) { terp.reloadMCP() }.buttonStyle(Pill())
                    if terp.mcpFile == .loaded || terp.mcpFile == .invalid {
                        Button(german ? "Im Finder zeigen" : ui("Show in Finder", "Afficher dans le Finder")) {
                            NSWorkspace.shared.activateFileViewerSelecting([terp.mcpConfigURL])
                        }.buttonStyle(Pill())
                    }
                }
            }
        }
    }

    /// Display literal JSON, not a shell command or an abbreviated preview.
    static func details(_ server: MCPServerConfig) -> String? {
        let allowed = server.tools.filter { server.allowWrite || server.readOnly.contains($0) }
        let fields: [String: Any] = ["name": server.name, "command": server.command, "args": server.args, "tools": allowed]
        guard !allowed.isEmpty, let data = try? JSONSerialization.data(withJSONObject: fields, options: [.prettyPrinted, .sortedKeys, .withoutEscapingSlashes]) else { return nil }
        return String(decoding: data, as: UTF8.self)
    }

    static func confirmation(_ server: MCPServerConfig, german: Bool) -> NSAlert? {
        guard let details = details(server) else { return nil }
        let alert = NSAlert()
        alert.alertStyle = .warning
        alert.messageText = german ? "„\(server.name)“ für diese Sitzung starten?" : ui("Start “\(server.name)” for this session?", "Démarrer « \(server.name) » pour cette session ?")
        alert.informativeText = german
            ? "Dieses Programm läuft sofort mit deinen Benutzerrechten. Starte es nur, wenn du dem Programm und allen Argumenten vertraust. Die Liste begrenzt nur Terps Aufrufe. Das Modell erhält die Tool-Beschreibungen, Eingabeschemata und Ergebnisse. Jeder Aufruf braucht deine Bestätigung per Klick."
            : ui("This program runs immediately with your user permissions. Only start it if you trust the program and all arguments. The tool list limits only what Terp can request. The model receives tool descriptions, input schemas and results. Every call needs your click.", "Ce programme s’exécute immédiatement avec vos droits d’utilisateur. Ne le démarrez que si vous faites confiance au programme et à tous ses arguments. La liste d’outils limite uniquement ce que Terp peut demander. Le modèle reçoit les descriptions d’outils, les schémas d’entrée et les résultats. Chaque appel nécessite votre clic.")
        let scroll = NSTextView.scrollableTextView()
        scroll.frame = NSRect(x: 0, y: 0, width: 460, height: 200)
        guard let text = scroll.documentView as? NSTextView else { return nil }
        text.isRichText = false; text.isEditable = false
        text.font = .monospacedSystemFont(ofSize: 12.5, weight: .regular)
        text.string = details
        alert.accessoryView = scroll
        alert.addButton(withTitle: german ? "Abbrechen" : ui("Cancel", "Annuler")).keyEquivalent = "\r"
        alert.addButton(withTitle: german ? "Server starten" : ui("Start server", "Démarrer le serveur")).keyEquivalent = ""
        return alert
    }
}

/// Claude Code, Codex and the like may ask Terp for something. Off until the user switches it on, here and nowhere else.
struct Agents: View {
    @Bindable var terp: Assistant
    @State private var copied = false
    private let about = ui("Programs such as Claude Code and Codex can then read your windows and give Terp goals to work on. You let each one in, the bar shows what it does, and Terp asks you, not them, before anything that needs a yes. What they read, most of them send to their own model. Windows you keep private stay private.", "Des programmes comme Claude Code et Codex peuvent alors lire vos fenêtres et confier des objectifs à Terp. Vous autorisez chacun d’eux, la barre montre ce qu’il fait, et Terp vous demande à vous, pas à eux, avant tout ce qui exige un oui. Ce qu’ils lisent, la plupart l’envoient à leur propre modèle. Les fenêtres que vous gardez privées restent privées.")
    var body: some View {
        Block {
            Line(title: ui("Let other agents use this Mac", "Autoriser d’autres agents à utiliser ce Mac"), about: about) { Toggle(ui("Let other agents use this Mac", "Autoriser d’autres agents à utiliser ce Mac"), isOn: $terp.prefs.outside).labelsHidden().toggleStyle(Switch()) }
            if terp.prefs.outside {
                VStack(alignment: .leading, spacing: 9) {
                    Text(ui("For Claude Code, paste this into a terminal once. Other programs that speak MCP start the same command.", "Pour Claude Code, collez ceci une fois dans un terminal. Les autres programmes qui parlent MCP lancent la même commande.")).font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
                    HStack(spacing: 8) {
                        Text(terp.gateLine).font(.system(size: 12.5, design: .monospaced)).textSelection(.enabled).fixedSize(horizontal: false, vertical: true)
                        Spacer(minLength: 8)
                        Button(copied ? ui("Copied", "Copié") : ui("Copy", "Copier")) { NSPasteboard.general.clearContents(); copied = NSPasteboard.general.setString(terp.gateLine, forType: .string) }.buttonStyle(Pill())
                    }
                }
            }
            if FileManager.default.fileExists(atPath: terp.gateBook.path) {
                Line(title: ui("What they asked for", "Ce qu’ils ont demandé"), about: ui("Who, what and when. What was on the screen is not in it.", "Qui, quoi et quand. Ce qui était à l’écran n’y figure pas.")) { Button(ui("Show", "Afficher")) { _ = NSWorkspace.shared.open(terp.gateBook) }.buttonStyle(Pill()) }
            }
        }
    }
}

/// Optional local or LAN OpenAI-compatible speech recognition server (Whisper, Parakeet, etc.), with automatic Apple fallback.
struct SpeechServerSettings: View {
    @Bindable var terp: Assistant
    @State private var key = ""
    @State private var finding = false
    @State private var testing = false
    @State private var pending: Task<Void, Never>?
    @State private var models: [String] = []
    @State private var note: (ok: Bool, text: String)?

    private var keyName: String { Keychain.speechServer(terp.prefs.speechServer.address) }

    private var secret: Binding<String> {
        let slot = keyName
        return Binding(get: { key }, set: { value in
            guard slot == keyName else { return }
            invalidate()
            guard Keychain.set(slot, value.trimmingCharacters(in: .whitespacesAndNewlines)) else {
                note = (false, ui("The key could not be saved. The previous key is still in use.", "La clé n’a pas pu être enregistrée. La clé précédente reste utilisée."))
                return
            }
            key = value
            terp.applySpeechServer()
        })
    }

    private func invalidate() {
        pending?.cancel(); pending = nil
        finding = false; testing = false; models = []; note = nil
    }

    var body: some View {
        Block {
            Line(
                title: ui("Echo cancellation", "Annulation de l’écho"),
                about: ui("Uses macOS voice processing during calls to filter out music and speaker audio. Slightly lowers other audio while listening. Applies on your next call.", "Utilise le traitement vocal de macOS pour filtrer la musique et le son des haut-parleurs pendant les appels. Le volume des autres sons baisse légèrement pendant l’écoute. La modification prendra effet au prochain appel.")
            ) {
                Toggle(ui("Echo cancellation", "Annulation de l’écho"), isOn: $terp.prefs.voiceProcessing).labelsHidden().toggleStyle(Switch())
            }
            Line(
                title: ui("Use your own speech server", "Utiliser votre propre serveur de reconnaissance vocale"),
                about: ui("Apple transcribes speech on this Mac by default. Turn this on to send audio to an OpenAI-compatible speech server. Apple handles spoken approvals on this Mac.", "Apple transcrit la parole sur ce Mac par défaut. Activez cette option pour envoyer l’audio à un serveur de reconnaissance vocale compatible OpenAI. Apple gère les approbations vocales sur ce Mac.")
            ) {
                Toggle(ui("Use your own speech server", "Utiliser votre propre serveur de reconnaissance vocale"), isOn: $terp.prefs.speechServer.enabled).labelsHidden().toggleStyle(Switch())
            }
            if terp.prefs.speechServer.enabled {
                VStack(alignment: .leading, spacing: 10) {
                    field(ui("Address", "Adresse"), $terp.prefs.speechServer.address, "http://127.0.0.1:8000/v1")
                    HStack(spacing: 8) {
                        field(ui("Model", "Modèle"), $terp.prefs.speechServer.model, ui("whisper-1 or parakeet", "whisper-1 ou parakeet"))
                        Button(finding ? ui("Looking", "Recherche") : ui("Find", "Rechercher"), action: discover).buttonStyle(Pill()).disabled(finding || testing)
                        Button(testing ? ui("Trying", "Essai") : ui("Try", "Tester"), action: testServer).buttonStyle(Pill()).disabled(testing || finding)
                    }
                    if !models.isEmpty {
                        HStack(spacing: 6) {
                            Text(ui("Found", "Trouvés")).font(.system(size: 13)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading)
                            Menu(terp.prefs.speechServer.model.isEmpty ? models[0] : terp.prefs.speechServer.model) {
                                ForEach(models, id: \.self) { m in Button(m) { terp.prefs.speechServer.model = m } }
                            }.menuStyle(.button).buttonStyle(Pill()).fixedSize()
                            Spacer(minLength: 0)
                        }
                    }
                    HStack {
                        Text(ui("Key, if it needs one", "Clé, si nécessaire")).font(.system(size: 13.5)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading).accessibilityHidden(true)
                        Box(text: secret, hint: ui("Optional", "Facultatif"), secret: true).accessibilityLabel(ui("Speech server key", "Clé du serveur vocal"))
                    }
                    if let note {
                        Text(note.text).font(.system(size: 13)).foregroundStyle(note.ok ? Look.lime : Look.red).fixedSize(horizontal: false, vertical: true)
                    }
                    Text(ui("Use HTTPS to protect your audio. A key requires HTTPS unless the server runs on this Mac. Changing transcription settings switches the rest of this call to Apple. The new server starts on your next call.", "Utilisez HTTPS pour protéger votre audio. Une clé exige HTTPS, sauf si le serveur s’exécute sur ce Mac. Modifier les réglages de transcription fait basculer le reste de cet appel vers Apple. Le nouveau serveur démarre au prochain appel."))
                        .font(.system(size: 12.5)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
                }
                .padding(.top, 2)
            }
        }
        .onAppear { key = Keychain.get(keyName) }
        .onChange(of: terp.prefs.speechServer.address) { _, _ in invalidate(); key = Keychain.get(keyName) }
        .onChange(of: terp.prefs.speechServer.enabled) { _, on in
            if on { terp.prefs.liveVoice = false }
            invalidate()
        }
        .onDisappear { invalidate() }
    }

    private func field(_ t: String, _ v: Binding<String>, _ hint: String) -> some View {
        HStack {
            Text(t).font(.system(size: 13.5)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading).accessibilityHidden(true)
            Box(text: v, hint: hint).accessibilityLabel(t)
        }
    }

    private func discover() {
        finding = true; note = nil; models = []
        let address = terp.prefs.speechServer.address
        let apiKey = Keychain.get(Keychain.speechServer(address))
        pending = Task {
            let result: Result<[String], Error>
            do {
                try Task.checkCancellation()
                result = .success(try await SpeechServer.discoverModels(address: address, apiKey: apiKey))
            } catch { result = .failure(error) }
            guard !Task.isCancelled, terp.prefs.speechServer.address == address else { return }
            finding = false; pending = nil
            switch result {
            case .success(let found):
                models = found
                if terp.prefs.speechServer.model.isEmpty, let first = found.first {
                    terp.prefs.speechServer.model = first
                }
                note = (true, found.isEmpty ? ui("Connected. Enter the model name if your server needs one.", "Connexion établie. Saisissez le nom du modèle si votre serveur en a besoin.") : ui("Found \(found.count) model\(found.count == 1 ? "" : "s").", "\(found.count) modèle\(found.count == 1 ? "" : "s") trouvé\(found.count == 1 ? "" : "s")."))
            case .failure(let error):
                note = (false, (error as? Down)?.description ?? ui("The speech server could not be reached.", "Impossible de joindre le serveur vocal."))
            }
        }
    }

    private func testServer() {
        testing = true; note = nil
        let cfg = terp.prefs.speechServer.transcription
        let apiKey = Keychain.get(Keychain.speechServer(cfg.address))
        pending = Task {
            let result: (ok: Bool, text: String)
            do {
                try Task.checkCancellation()
                let ms = try await SpeechServer.test(config: cfg, apiKey: apiKey)
                result = (true, ui("It works (\(ms) ms).", "Ça fonctionne (\(ms) ms)."))
            } catch {
                result = (false, (error as? Down)?.description ?? ui("The speech server could not be reached.", "Impossible de joindre le serveur vocal."))
            }
            guard !Task.isCancelled else { return }
            testing = false; pending = nil
            if cfg == terp.prefs.speechServer.transcription { note = result }
        }
    }

}

private struct ReplyServerSettings: View {
    @Bindable var terp: Assistant
    let address: String
    @State private var key = ""
    @State private var saved: Bool?
    @State private var voices: [String] = []
    @State private var pending: Task<Void, Never>?
    @State private var note: String?

    private var current: Bool { address == terp.prefs.speechServer.ttsAddress }
    private var enabled: Bool { current && terp.prefs.speechServer.ttsEnabled }
    private var destination: URL? { try? SpeechServer.validatedVoiceURL(address) }
    private var slot: String { Keychain.speechVoice(address.trimmingCharacters(in: .whitespacesAndNewlines)) }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if destination != nil {
                HStack {
                    label(ui("Reply server key", "Clé du serveur de réponses"))
                    Box(text: $key, hint: saved == true ? (terp.pendingKey(slot) == nil ? ui("Saved in your Keychain", "Enregistrée dans votre Trousseau") : ui("Ready to save", "Prête à être enregistrée")) : ui("Optional, separate from hearing", "Facultative, distincte de l'écoute"), secret: true)
                        .accessibilityLabel(ui("Reply server key", "Clé du serveur de réponses"))
                    Button(saved == true && key.isEmpty ? ui("Remove", "Supprimer") : ui("Save", "Enregistrer"), action: saveKey)
                        .buttonStyle(Pill()).disabled(saved == nil || (key.isEmpty && saved != true))
                }
                if address != SpeechServer.grok { HStack {
                    label(ui("Voice model", "Modèle de voix"))
                    Box(text: $terp.prefs.speechServer.ttsModel, hint: ui("Optional, e.g. tts-1", "Facultatif, par ex. tts-1")).accessibilityLabel(ui("Voice model", "Modèle de voix"))
                } }
                HStack {
                    label(ui("Server voice", "Voix du serveur"))
                    Box(text: $terp.prefs.speechServer.ttsVoice, hint: ui("Default is alloy", "Par défaut : alloy")).accessibilityLabel(ui("Server voice", "Voix du serveur"))
                    if enabled && address != SpeechServer.grok {
                        Button(pending == nil ? ui("Find voices", "Trouver des voix") : ui("Looking", "Recherche…"), action: discover)
                            .buttonStyle(Pill()).disabled(pending != nil || !key.isEmpty || saved == nil)
                        if !voices.isEmpty {
                            Menu(ui("Choose", "Choisir")) {
                                ForEach(voices, id: \.self) { name in
                                    Button(name) {
                                        guard enabled, voices.contains(name) else { return }
                                        terp.prefs.speechServer.ttsVoice = name
                                    }
                                }
                            }.menuStyle(.button).buttonStyle(Pill()).fixedSize()
                        }
                    }
                }
            }
            if let note { Text(note).font(.system(size: 13)).foregroundStyle(Look.dim).fixedSize(horizontal: false, vertical: true) }
            Line(title: ui("Use this server for spoken replies", "Utiliser ce serveur pour les réponses parlées"), about: destination?.absoluteString ?? ui("Enter an HTTPS address or a server on this Mac. Changing the address turns this off.", "Saisissez une adresse HTTPS ou un serveur sur ce Mac. Changer l'adresse désactive cette option.")) {
                Toggle(ui("Use this server for spoken replies", "Utiliser ce serveur pour les réponses parlées"), isOn: Binding(get: { enabled }, set: { on in
                    guard current, !on || (destination != nil && key.isEmpty && saved != nil) else { return }
                    invalidate()
                    if on { terp.prefs.liveVoice = false }
                    terp.prefs.speechServer.ttsEnabled = on
                })).labelsHidden().toggleStyle(Switch()).disabled(!enabled && (destination == nil || !key.isEmpty || saved == nil || (address == SpeechServer.grok && saved != true)))
            }
        }
        .task {
            guard destination != nil else { return }
            try? await Task.sleep(for: .milliseconds(200))
            guard current, !Task.isCancelled else { return }
            let name = slot
            if let staged = terp.pendingKey(name) { saved = !staged.isEmpty; return }
            let haveKey = await Task.detached { !Keychain.get(name).isEmpty }.value
            guard current, !Task.isCancelled else { return }
            saved = haveKey
        }
        .onChange(of: key) { invalidate() }
        .onDisappear { invalidate() }
    }

    private func label(_ title: String) -> some View {
        Text(title).font(.system(size: 13.5)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading).accessibilityHidden(true)
    }

    private func invalidate() {
        pending?.cancel(); pending = nil; voices = []; note = nil
    }

    private func saveKey() {
        guard current, destination != nil, saved != nil else { return }
        invalidate()
        let value = key.trimmingCharacters(in: .whitespacesAndNewlines)
        guard key.isEmpty || !value.isEmpty, value.rangeOfCharacter(from: .controlCharacters) == nil else {
            note = ui("Check the reply server key.", "Vérifiez la clé du serveur de réponses.")
            return
        }
        if terp.setupOriginal != nil {
            terp.stageKey(slot, value)
            key = ""; saved = !value.isEmpty
            if value.isEmpty { terp.prefs.speechServer.ttsEnabled = false }
            return
        }
        guard Keychain.set(slot, value) else {
            note = ui("The Keychain could not be changed. The previous key is still in use.", "Le Trousseau n'a pas pu être modifié. L'ancienne clé reste utilisée.")
            return
        }
        key = ""; saved = !value.isEmpty
        if address == SpeechServer.grok && value.isEmpty { terp.prefs.speechServer.ttsEnabled = false }
        terp.applySpeechServer()
    }

    private func discover() {
        guard enabled, destination != nil, key.isEmpty, pending == nil else { return }
        invalidate()
        let name = slot
        pending = Task {
            defer { if !Task.isCancelled { pending = nil } }
            let apiKey = await Task.detached { Keychain.get(name) }.value
            guard enabled, !Task.isCancelled else { return }
            do {
                let found = try await SpeechServer.discoverVoices(address: address, apiKey: apiKey)
                guard enabled, !Task.isCancelled else { return }
                voices = found
                if found.isEmpty { note = ui("No voices listed. Enter the voice name manually.", "Aucune voix répertoriée. Saisissez le nom de la voix manuellement.") }
            } catch {
                guard enabled, !Task.isCancelled else { return }
                note = ui("Could not list voices. Check the reply server address and key, or enter a voice name manually.", "Impossible de lister les voix. Vérifiez l'adresse et la clé du serveur de réponses, ou saisissez un nom de voix manuellement.")
            }
        }
    }
}

/// Opt-in per-language words for on-device recognition hints and dictation-only spelling fixes.
struct DictationVocabularyEditor: View {
    var terp: Assistant
    @State private var term = ""
    @State private var spoken = ""
    @State private var wrong: String?

    private var language: Tongue { terp.prefs.language }
    private var entries: [DictationVocabulary.Entry] { terp.prefs.vocabulary.entries(for: language) }

    private func add() {
        guard !term.trimmingCharacters(in: .whitespaces).isEmpty else { return }
        wrong = terp.addVocabulary(term: term, spoken: spoken)
        if wrong == nil { term = ""; spoken = "" }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 10) {
            if !entries.isEmpty {
                HStack {
                    Text("\(language.english) list (\(entries.count))")
                        .font(.system(size: 13, weight: .medium)).foregroundStyle(Look.dim)
                    Spacer()
                    Button("Clear") { terp.clearVocabulary(); wrong = nil }
                        .buttonStyle(Pill(tall: 26))
                        .accessibilityLabel("Clear \(language.english) dictation vocabulary")
                }
                ForEach(entries) { entry in
                    Line(title: entry.term,
                         about: entry.spoken.isEmpty
                            ? "Recognition hint only"
                            : "Replaces “\(entry.spoken)” in dictated text") {
                        Button("Remove") { terp.removeVocabulary(entry.id) }
                            .buttonStyle(Pill(tall: 28))
                            .accessibilityLabel("Remove \(entry.term)")
                    }
                }
            }
            HStack(spacing: 8) {
                Box(text: $term, hint: "Word or name (e.g. BigQuery)")
                    .accessibilityLabel("Vocabulary word or name")
                    .onSubmit(add)
                Box(text: $spoken, hint: "Heard as, optional (e.g. big query)")
                    .accessibilityLabel("Optional misheard phrase to replace")
                    .onSubmit(add)
                Button("Add", action: add)
                    .buttonStyle(Pill())
                    .disabled(term.trimmingCharacters(in: .whitespaces).isEmpty)
            }
            Text(wrong ?? "Saved per language and used on this Mac only. Leave “Heard as” blank to add a recognition hint without rewriting text.")
                .font(.system(size: 13))
                .foregroundStyle(wrong == nil ? Look.dim : Look.red)
                .lineSpacing(2)
                .fixedSize(horizontal: false, vertical: true)
            if language == .en || language == .de {
                Text(language == .de
                     ? "Außerhalb der Diktatfunktion kannst du „Lerne das Wort …“, „Wenn ich … sage, meine ich …“, „Vergiss das Wort …“ oder „Zeige meine eigenen Wörter“ sagen oder tippen."
                     : "Outside dictation, say or type “Remember the word …”, “When I say …, I mean …”, “Forget the word …” or “Show my custom words”.")
                    .font(.system(size: 13)).foregroundStyle(Look.dim)
                    .fixedSize(horizontal: false, vertical: true)
            }
        }
        .onChange(of: language) { term = ""; spoken = ""; wrong = nil }
    }
}

/// Apps and sites that Terp stays out of.
struct Privates: View {
    var terp: Assistant
    @State private var name = ""
    @State private var wrong: String?
    private func add() { guard !name.trimmingCharacters(in: .whitespaces).isEmpty else { return }; wrong = terp.neverLook(at: name); if wrong == nil { name = "" } }
    var body: some View {
        Block {
            ForEach(terp.privates) { s in
                Line(title: s.name, about: s.bundle != nil ? ui("The app", "L'application") + (s.bundle!.hasPrefix("com.apple.") ? "" : ui(" and its site", " et son site")) : s.name.contains(".") ? ui("This site", "Ce site") : ui("Every window and page with this in its name", "Toute fenêtre et toute page dont le nom contient ceci")) {
                    Button(ui("Allow again", "Autoriser à nouveau")) { terp.look(at: s) }.buttonStyle(Pill(tall: 30)).accessibilityLabel(ui("Look at \(s.name) again", "Regarder \(s.name) à nouveau"))
                }
            }
            VStack(alignment: .leading, spacing: 9) {
                HStack(spacing: 8) {
                    Box(text: $name, hint: ui("An app, a site or a name", "Une app, un site ou un nom")).accessibilityLabel(ui("An app, a site or a name to stay out of", "Une app, un site ou un nom à éviter")).onSubmit(add)
                    Button(ui("Add", "Ajouter"), action: add).buttonStyle(Pill()).disabled(name.trimmingCharacters(in: .whitespaces).isEmpty)
                }
                Text(wrong ?? ui("Or say “never look at Chase”. Terp then reads, pictures and presses nothing there. Password managers are always left alone, also their pages in a browser.", "Ou dites « ne regarde jamais Chase ». Terp ne lit rien, ne capture rien et ne clique nulle part à cet endroit. Les gestionnaires de mots de passe sont toujours laissés tranquilles, y compris leurs pages dans un navigateur.")).font(.system(size: 13)).foregroundStyle(wrong == nil ? Look.dim : Look.red).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
            }
        }
    }
}

struct HandsRecovery: View {
    let recovery: HandsPane.Recovery
    var body: some View {
        if let app = recovery.app {
            HStack(spacing: 12) {
                VStack(alignment: .leading, spacing: 4) {
                    if let hint = recovery.hint { Text(hint).lineSpacing(2).fixedSize(horizontal: false, vertical: true) }
                    Text(verbatim: ui("Running: \(app.path)", "En cours : \(app.path)")).lineLimit(1).truncationMode(.middle).textSelection(.enabled).help(app.path)
                }
                .font(.system(size: 12.5)).foregroundStyle(Look.dim)
                Spacer(minLength: 8)
                Button(ui("Show app", "Afficher l'app")) { NSWorkspace.shared.activateFileViewerSelecting([app]) }.buttonStyle(Pill(tall: 28)).help(ui("Show this copy in Finder", "Afficher cette copie dans le Finder"))
            }
        }
    }
}

struct Permissions: View {
    @Bindable var terp: Assistant
    var all = false
    private var handsHelp: String {
        terp.permits.recovery.install ?? HandsPane.help(terp.permits.appName, bundled: terp.permits.isAppBundle,
                                                       terp.permits.reach, language: InterfaceLanguage.shared.language)
    }
    var body: some View {
        Block {
            VStack(alignment: .leading, spacing: 10) {
                row(HandsPane.title(language: InterfaceLanguage.shared.language), handsHelp, terp.permits.reach == .all,
                    label: terp.permits.handsLabel) { terp.permits.askHands() }
                HandsRecovery(recovery: terp.permits.recovery)
            }
            let capture = terp.prefs.wake ? ui("Open while you talk to Terp, and to wait for “\(Wake.phrase)”. The wake phrase stays on this Mac.", "Ouvert pendant que vous parlez à Terp, et pour attendre « \(Wake.phrase) ». La phrase de réveil reste sur ce Mac.") : ui("Open only while you talk to Terp.", "Ouvert uniquement pendant que vous parlez à Terp.")
            let recognition = terp.prefs.liveVoice ? ui("Clicking the mic sends call audio to OpenAI. The shortcut uses Apple on this Mac.", "Cliquer sur le micro envoie l'audio de l'appel à OpenAI. Le raccourci utilise Apple sur ce Mac.") : ui("Apple transcribes locally unless you choose a speech server.", "Apple transcrit localement, sauf si vous choisissez un serveur vocal.")
            row(ui("Microphone", "Microphone"), capture + " " + recognition, terp.permits.mic) { terp.permits.askMic() }
            if all {
                let help = ui(Doctor.captureHelp, "Facultatif pour les commandes courantes. Permet les captures d’écran et la lecture locale du texte affiché dans les fenêtres, même si le partage des captures est désactivé.")
                let fix = ui(Doctor.captureFix, "Dans Réglages Système → Confidentialité et sécurité → Enregistrement de l’écran et de l’audio du système, activez TerpPilot, puis quittez et rouvrez l’app")
                row(ui("Screen Recording", "Enregistrement de l’écran"), help + (terp.permits.picture ? "" : " " + fix + "."),
                    terp.permits.picture) { terp.permits.askPicture() }
                let sharing = terp.prefs.windowInput.sharing(pictures: terp.prefs.pictures, language: InterfaceLanguage.shared.language)
                Line(title: ui("Pictures of windows", "Captures de fenêtres"), about: sharing + ".") {
                    Toggle(ui("Pictures of windows", "Captures de fenêtres"), isOn: $terp.prefs.pictures).labelsHidden().toggleStyle(Switch())
                }
            } else {
                // Explain optional access during setup. Opening the pane here
                // must never reset or request a grant on the user's behalf.
                let help = ui("Optional for ordinary controls. Lets Terp read text drawn on screen. Picture sharing is a separate setting.",
                              "Facultatif pour les commandes courantes. Permet à Terp de lire le texte dessiné à l’écran. Le partage d’images se règle séparément.")
                let restart = ui(" Reopen TerpPilot after granting access.", " Relancez TerpPilot après avoir accordé l’accès.")
                row(ui("Screen Recording", "Enregistrement de l’écran"), help + (terp.permits.picture ? "" : restart),
                    terp.permits.picture, label: ui("Open Settings", "Ouvrir Réglages")) { Permits.open("ScreenCapture") }
            }
        }
    }
    private func row(_ t: String, _ about: String, _ on: Bool, label: String = ui("Allow", "Autoriser"), _ ask: @escaping () -> Void) -> some View {
        Line(title: t, about: about) {
            if on { Label(ui("Allowed", "Autorisé"), systemImage: "checkmark").font(.system(size: 13.5, weight: .medium)).foregroundStyle(Look.lime).frame(height: 34) } else { Button(label, action: ask).buttonStyle(Pill(kind: .main)) }
        }
    }
}

/// Keep a list attached to the address that answered, including when Find
/// fills in /v1 and SwiftUI reports that change on the next update.
struct ServerModels {
    let address: String, model: String, names: [String]

    static func current(_ asked: Preferences, _ now: Preferences) -> Bool {
        now.brain == .server && asked.brain == .server &&
            now.serverAddress == asked.serverAddress && now.serverModel == asked.serverModel
    }

    init(_ found: (address: String, names: [String]), for asked: Preferences) throws {
        // The key is already scoped to the origin. Discovery cannot move it.
        guard Keychain.server(found.address) == Keychain.server(asked.serverAddress) else {
            throw Down(ui("The server address changed. Check the address and try again.", "L'adresse du serveur a changé. Vérifiez l'adresse et réessayez."))
        }
        let base = try WebBrain.serverBase(asked.serverAddress)
        address = found.address == base ? asked.serverAddress : found.address
        names = found.names
        model = names.contains(asked.serverModel) ? asked.serverModel : (names.first ?? asked.serverModel)
    }

    func at(_ address: String) -> Self? { address == self.address ? self : nil }
}

/// A retry can see a different external account, even for the same provider.
/// The previous check's model names must expire with its sign-in result.
struct AccountStatus {
    let check: DoctorMac.AccountCheck
    var signed: Doctor.Sign?
    private(set) var gemini: [(id: String, title: String)] = []

    init(_ check: DoctorMac.AccountCheck) { self.check = check }

    var offersModels: Bool { check.provider == .antigravity && signed == .yes }

    mutating func receive(_ models: [(id: String, title: String)], from source: DoctorMac.AccountCheck) {
        guard source == check, offersModels else { return }
        gemini = models
    }
}

private func setupStatus(_ provider: DoctorMac.AccountCheck.Provider, _ status: Doctor.Sign) -> String {
    switch (provider, status) {
    case (.chatgpt, .yes): ui("ChatGPT is connected.", "ChatGPT est connecté.")
    case (.chatgpt, .no): ui("Choose Sign in and continue with your ChatGPT account in the browser.", "Choisissez Se connecter et poursuivez avec votre compte ChatGPT dans le navigateur.")
    case (.chatgpt, .key): ui("API billing detected. Sign in with your ChatGPT plan to avoid API charges.", "Facturation API détectée. Connectez-vous avec votre abonnement ChatGPT pour éviter les frais d'API.")
    case (.chatgpt, _): ui("Couldn’t verify ChatGPT. Sign in or check again after updating the app.", "Impossible de vérifier ChatGPT. Connectez-vous ou vérifiez à nouveau après avoir mis à jour l'app.")
    case (.claude, .no): ui("Choose Sign in to connect your Claude plan. You may need to confirm it in your browser even if the Claude app is open.", "Choisissez Se connecter pour associer votre abonnement Claude. Vous devrez peut-être confirmer dans votre navigateur, même si l'app Claude est ouverte.")
    case (.claude, .yes): ui("Claude is connected.", "Claude est connecté.")
    default: provider.message(status)
    }
}

struct BrainPicker: View {
    @Bindable var terp: Assistant
    var short = false
    var connected: ((BrainKind?) -> Void)? = nil
    @State private var refreshed = 0
    @State private var offered: ServerModels?
    @State private var key = ""
    @State private var saved = false
    @State private var testing = false
    @State private var result: (Bool, String)?
    @State private var account: AccountStatus?
    @State private var accountTask: Task<Void, Never>?
    private var signed: Doctor.Sign? { account?.signed }
    private var slot: String { terp.prefs.brain == .anthropic ? "anthropic" : Keychain.server(terp.prefs.serverAddress) }
    private var kinds: [BrainKind] { BrainKind.allCases }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            if !short { choices }
            if let check = currentCheck { accountRow(check) }
            if short {
                setup.id(refreshed)
                if signed == .yes && currentCheck != nil {
                    testModel
                    Text(ui("Optional. Sends a short test request without your screen or audio.", "Facultatif. Envoie une courte requête de test sans votre écran ni votre audio."))
                        .font(.system(size: 13)).foregroundStyle(Look.dim)
                }
            } else { details }
        }
        .onChange(of: saved) { _, hasKey in
            if short && [.server, .anthropic].contains(terp.prefs.brain) { connected?(hasKey ? terp.prefs.brain : nil) }
        }
        .onChange(of: terp.prefs.serverAddress) { old, new in
            if Keychain.server(old) != Keychain.server(new) { key = ""; saved = false; connected?(nil) }
            offered = offered?.at(new)
            if offered == nil { result = nil }
        }
        .onChange(of: terp.prefs.serverModel) { _, new in if offered?.model != new { result = nil } }
        .onChange(of: terp.prefs.brain) {
            offered = nil; key = ""; result = nil
            if account?.check.provider != terp.prefs.brain.account { checkAccount() }
        }
        .onChange(of: terp.prefs.claudeModel) { result = nil }
        .onChange(of: terp.prefs.chatgptModel) { result = nil }
        .onReceive(NotificationCenter.default.publisher(for: NSApplication.didBecomeActiveNotification)) { _ in
            if short && accountTask == nil && terp.prefs.brain.account != nil { checkAccount() }
        }
        .onAppear { checkAccount() }
        .onDisappear { cancelAccountCheck() }
        // Not at every letter, and not while the window waits for it: the Keychain can take its time.
        .task(id: [terp.prefs.brain.id, slot]) {
            guard [.anthropic, .server].contains(terp.prefs.brain) else { return }
            saved = false; let s = slot
            try? await Task.sleep(for: .milliseconds(200)); if Task.isCancelled { return }
            if let staged = terp.pendingKey(s) { saved = !staged.isEmpty; return }
            let have = await Task.detached { !Keychain.get(s).isEmpty }.value
            if !Task.isCancelled && s == slot && terp.pendingKey(s) == nil { saved = have }
        }
    }

    @ViewBuilder private var setup: some View {
        let kind = terp.prefs.brain
        if let reason = kind.missing {
            Text(reason).fixedSize(horizontal: false, vertical: true)
            HStack {
                switch kind {
                case .chatgpt: Link(ui("Get ChatGPT for Mac", "Obtenir ChatGPT pour Mac"), destination: URL(string: "https://openai.com/chatgpt/desktop/")!)
                case .claude: Link(ui("Get Claude", "Obtenir Claude"), destination: URL(string: "https://claude.com/download")!)
                case .antigravity: Link(ui("Get Antigravity", "Obtenir Antigravity"), destination: URL(string: "https://antigravity.google/")!)
                default: EmptyView()
                }
                Button(ui("Check again", "Vérifier à nouveau")) { checkAccount() }.buttonStyle(Pill())
            }
        } else {
            if kind == .claude {
                Block {
                    role(ui("Everyday tasks", "Tâches quotidiennes"), $terp.prefs.claudeModel)
                    role(ui("Hard questions", "Questions difficiles"), $terp.prefs.thinkerModel)
                }
                Button(ui("Use Sonnet for steps and Opus for questions", "Utiliser Sonnet pour les étapes et Opus pour les questions")) {
                    terp.prefs.claudeModel = "claude-sonnet-5-6"
                    terp.prefs.thinkerModel = "claude-opus-5-6"
                }.buttonStyle(Pill())
            } else if kind == .chatgpt {
                Text(terp.prefs.chatgptModel.isEmpty ? ui("Model chosen by ChatGPT", "Modèle choisi par ChatGPT") : terp.prefs.chatgptModel)
                DisclosureGroup(ui("Choose a specific model", "Choisir un modèle précis")) {
                    field(ui("Model", "Modèle"), $terp.prefs.chatgptModel, ui("Automatic", "Automatique"))
                }
            } else if kind == .antigravity && signed == .yes {
                pick(ui("Everyday tasks", "Tâches quotidiennes"), $terp.prefs.geminiModel, ui("Automatic", "Automatique"))
                pick(ui("Hard questions", "Questions difficiles"), $terp.prefs.geminiThinker, ui("Automatic", "Automatique"))
            } else if kind == .anthropic {
                details
            } else if kind == .server {
                Text(ui("Save your key, then choose Find to see available models. Cloud providers may charge per request.", "Enregistrez votre clé, puis lancez la recherche pour voir les modèles disponibles. Les fournisseurs cloud peuvent facturer chaque requête."))
                secret(apiProviders.values.contains(terp.prefs.serverAddress) ? ui("API key", "Clé API") : ui("Optional API key", "Clé API facultative"))
                mine
            }
        }
    }

    private func role(_ title: String, _ value: Binding<String>) -> some View {
        HStack {
            Text(title)
            Spacer()
            Picker(title, selection: value) {
                let options = ["claude-sonnet-5-6", "claude-opus-5-6"]
                ForEach(options, id: \.self) { id in Text(modelName(id)).tag(id) }
                if !options.contains(value.wrappedValue) {
                    Text(modelName(value.wrappedValue)).tag(value.wrappedValue)
                }
            }.labelsHidden().frame(width: 180)
        }
    }

    private var choices: some View { Block { ForEach(kinds) { k in choice(k) } } }

    private func choice(_ k: BrainKind) -> some View {
        let on = terp.prefs.brain == k, no = k.missing
        return Button {
            guard terp.prefs.brain != k else { return }
            terp.prefs.brain = k
            checkAccount()      // invalidate immediately, even if SwiftUI combines two changes
        } label: {
            HStack(alignment: .top, spacing: 13) {
                ZStack { Circle().strokeBorder(on ? Look.lime : Look.off, lineWidth: 1.5); if on { Circle().fill(Look.lime).padding(4.5) } }.frame(width: 18, height: 18).padding(.top, 1)
                VStack(alignment: .leading, spacing: 3) {
                    HStack(spacing: 8) { Text(k.title).font(.system(size: 15, weight: .medium)); if k.staysHere { Label(ui("Private", "Privé"), systemImage: "lock.fill").font(.system(size: 11.5, weight: .medium)).foregroundStyle(Look.lime) } }
                    Text(no ?? k.about).font(.system(size: 13)).foregroundStyle(Look.dim).lineSpacing(2).fixedSize(horizontal: false, vertical: true)
                }
                Spacer(minLength: 0)
            }.contentShape(.rect)
        }
        .buttonStyle(.plain).disabled(no != nil).opacity(no == nil ? 1 : 0.5).accessibilityAddTraits(on ? .isSelected : [])
    }

    private var currentCheck: DoctorMac.AccountCheck? {
        guard let request = account?.check, request.provider == terp.prefs.brain.account else { return nil }
        return request
    }

    private func cancelAccountCheck() {
        accountTask?.cancel(); accountTask = nil
        account = nil
    }

    private func checkAccount(signIn: Bool = false) {
        cancelAccountCheck()
        refreshed += 1
        connected?(nil)
        let k = terp.prefs.brain
        guard k.missing == nil else { return }
        guard let provider = k.account else { connected?(k == .apple || saved ? k : nil); return }
        let check = DoctorMac.AccountCheck(provider, signIn: signIn)
        account = AccountStatus(check); result = nil
        accountTask = Task { @MainActor in
            let answer = await check.read(current: { currentCheck })
            guard let answer, !Task.isCancelled, currentCheck == check else { return }
            account?.signed = answer
            if answer == .yes { connected?(k) }
            accountTask = nil
            if check.signing { terp.renew() }
            if account?.offersModels == true {
                let models = await AntigravityBrain.models()
                guard !Task.isCancelled, currentCheck == check else { return }
                account?.receive(models, from: check)
            }
        }
    }

    private func accountRow(_ check: DoctorMac.AccountCheck) -> some View {
        let provider = check.provider
        return HStack(spacing: 10) {
            VStack(alignment: .leading, spacing: 3) {
                if let signed {
                    Text(setupStatus(provider, signed)).foregroundStyle(signed == .yes ? Look.lime : Look.ink)
                } else {
                    Text(check.signing ? ui("Finish signing in to \(provider.name) in your browser.", "Terminez la connexion à \(provider.name) dans votre navigateur.") : ui("Checking \(provider.name) sign-in…", "Vérification de la connexion à \(provider.name)…"))
                }
            }.font(.system(size: 13.5)).foregroundStyle(Look.dim).fixedSize(horizontal: false, vertical: true)
            Spacer(minLength: 0)
            if let signed {
                Button(ui("Check again", "Vérifier à nouveau")) {
                    if check == currentCheck { checkAccount() }
                }.buttonStyle(Pill()).disabled(testing)
                if signed != .yes, provider == .chatgpt || provider.login != nil {
                    Button(ui("Sign in", "Se connecter")) {
                        if check == currentCheck { checkAccount(signIn: true) }
                    }.buttonStyle(Pill(kind: .main)).disabled(testing)
                }
            }
        }
    }
    /// A model from the list the plan offers, or by name while there is no list.
    @ViewBuilder private func pick(_ t: String, _ v: Binding<String>, _ hint: String) -> some View {
        if let check = currentCheck, let gemini = account?.gemini, !gemini.isEmpty {
            HStack {
                Text(t).font(.system(size: 13.5)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading).accessibilityHidden(true)
                Menu(gemini.first { $0.id == v.wrappedValue }?.title ?? v.wrappedValue) {
                    ForEach(gemini, id: \.id) { m in
                        Button(m.title) { if check == currentCheck { v.wrappedValue = m.id } }
                    }
                }.menuStyle(.button).buttonStyle(Pill()).fixedSize().accessibilityLabel(t)
                Spacer(minLength: 0)
            }
        } else { field(t, v, hint) }
    }

    @ViewBuilder private var details: some View {
        let k = terp.prefs.brain
        VStack(alignment: .leading, spacing: 10) {
            switch k {
            case .apple: EmptyView()
            case .chatgpt: field(ui("Model", "Modèle"), $terp.prefs.chatgptModel, ui("Best available", "Meilleur disponible"))
            case .claude, .anthropic:
                if k == .anthropic { secret(ui("Key", "Clé")) }
                field(ui("Model for steps", "Modèle pour les étapes"), $terp.prefs.claudeModel, "claude-sonnet-5-6"); field(ui("Model for hard questions", "Modèle pour les questions difficiles"), $terp.prefs.thinkerModel, "claude-opus-5-6")
            case .antigravity: pick(ui("Model for steps", "Modèle pour les étapes"), $terp.prefs.geminiModel, "gemini-4-hydrogen-low"); pick(ui("Model for hard questions", "Modèle pour les questions difficiles"), $terp.prefs.geminiThinker, "gemini-4-neon-medium")
            case .server:
                field(ui("Address", "Adresse"), $terp.prefs.serverAddress, "http://127.0.0.1:11434/v1"); HStack(spacing: 8) { field(ui("Model", "Modèle"), $terp.prefs.serverModel, ui("Name of the model", "Nom du modèle")); find }; secret(ui("Key, if it needs one", "Clé, si nécessaire"))
                Toggle(ui("It can look at pictures", "Il peut analyser des images"), isOn: $terp.prefs.serverSees).font(.system(size: 13.5))
                Toggle(ui("Let it think before each step (slower, and better for some small models)", "Le laisser réfléchir avant chaque étape (plus lent, et meilleur pour certains petits modèles)"), isOn: $terp.prefs.serverThinks).font(.system(size: 13.5))
            }
            testModel
        }.padding(.top, 2)
    }

    private var testModel: some View {
        let k = terp.prefs.brain
        return HStack(spacing: 12) {
                Button(testing ? ui("Trying…", "Essai…") : k == .claude ? ui("Test everyday model", "Tester le modèle du quotidien") : ui("Test model", "Tester le modèle")) {
                    let asked = terp.prefs, check = currentCheck
                    testing = true; result = nil
                    Task {
                        defer { testing = false }
                        guard !Task.isCancelled, check == currentCheck, k == terp.prefs.brain, asked.sameBrain(as: terp.prefs) else { return }
                        let no = await terp.test()
                        guard !Task.isCancelled, check == currentCheck, k == terp.prefs.brain, asked.claudeModel == terp.prefs.claudeModel, asked.chatgptModel == terp.prefs.chatgptModel,
                              k != .server || ServerModels.current(asked, terp.prefs) else { return }
                        let success: String
                        if k == .server {
                            success = terp.prefs.serverSees
                                ? ui("Text and pictures work.", "Le texte et les images fonctionnent.")
                                : ui("Text works. This model doesn't accept pictures.", "Le texte fonctionne. Ce modèle n’accepte pas les images.")
                        } else {
                            success = k == .claude ? ui("The steps model answered.", "Le modèle des étapes a répondu.") : ui("It works.", "Ça fonctionne.")
                        }
                        result = (no == nil, no ?? success)
                    }
                }.buttonStyle(Pill()).disabled(testing || ((k == .claude || k == .chatgpt) && (signed == nil || signed == .key || signed == .no)))
                if let result { Text(result.1).font(.system(size: 13.5)).foregroundStyle(result.0 ? Look.lime : Look.red).fixedSize(horizontal: false, vertical: true) }
        }
    }
    /// The same on the welcome screen, in one row.
    private var mine: some View {
        VStack(alignment: .leading, spacing: 8) {
            HStack(spacing: 8) { Box(text: $terp.prefs.serverAddress, hint: "http://127.0.0.1:11434/v1").frame(width: 215).accessibilityLabel(ui("Address", "Adresse")); Box(text: $terp.prefs.serverModel, hint: ui("Name of the model", "Nom du modèle")).accessibilityLabel(ui("Model", "Modèle")); find }
            if let result { Text(result.1).font(.system(size: 13)).foregroundStyle(result.0 ? Look.lime : Look.red).fixedSize(horizontal: false, vertical: true) }
        }
    }
    /// Asks the server what it has. One model is filled in, several can be picked from.
    @ViewBuilder private var find: some View {
        if let list = offered?.at(terp.prefs.serverAddress), list.names.count > 1 {
            Menu(ui("Choose", "Choisir")) {
                ForEach(list.names, id: \.self) { n in
                    Button(n) {
                        guard terp.prefs.brain == .server, terp.prefs.serverAddress == list.address else { return }
                        result = nil; terp.prefs.serverModel = n
                    }
                }
                Divider()
                Button(ui("Look again", "Relancer la recherche")) { offered = nil; result = nil }
            }.menuStyle(.button).buttonStyle(Pill()).fixedSize()
        } else {
            Button(testing ? ui("Looking", "Recherche…") : ui("Find models", "Trouver des modèles")) {
                testing = true; result = nil
                let asked = terp.prefs, revision = terp.setupRevision
                Task {
                    defer { testing = false }
                    do {
                        guard revision == terp.setupRevision else { return }
                        let name = Keychain.server(asked.serverAddress)
                        let found = try await WebBrain.models(address: asked.serverAddress, key: terp.pendingKey(name) ?? Keychain.get(name))
                        guard !Task.isCancelled, revision == terp.setupRevision, ServerModels.current(asked, terp.prefs) else { return }
                        let list = try ServerModels(found, for: asked), names = list.names
                        var updated = terp.prefs
                        updated.serverAddress = list.address; updated.serverModel = list.model
                        offered = list; terp.prefs = updated
                        result = names.isEmpty ? (false, ui("The server answers but has no model yet.", "Le serveur répond mais n’a encore aucun modèle.")) : (true, names.count == 1 ? ui("Found it.", "Trouvé.") : ui("Found \(names.count) models.", "\(names.count) modèles trouvés."))
                    } catch {
                        guard !Task.isCancelled, ServerModels.current(asked, terp.prefs) else { return }
                        result = (false, (error as? Down)?.description ?? ui("That did not work.", "Ça n’a pas fonctionné."))
                    }
                }
            }.buttonStyle(Pill()).disabled(testing)
        }
    }
    private func field(_ t: String, _ v: Binding<String>, _ hint: String) -> some View { HStack { Text(t).font(.system(size: 13.5)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading).accessibilityHidden(true); Box(text: v, hint: hint).accessibilityLabel(t) } }
    private func secret(_ t: String) -> some View {
        HStack {
            Text(t).font(.system(size: 13.5)).foregroundStyle(Look.dim).frame(width: 170, alignment: .leading).accessibilityHidden(true)
            Box(text: $key, hint: saved ? (terp.pendingKey(slot) == nil ? ui("Saved in your Keychain", "Enregistrée dans votre trousseau") : ui("Ready to save", "Prête à enregistrer")) : ui("Paste it here", "Collez-la ici"), secret: true).accessibilityLabel(t)
            Button(saved && key.isEmpty ? ui("Remove", "Supprimer") : ui("Save", "Enregistrer")) {
                let k = key.trimmingCharacters(in: .whitespacesAndNewlines)
                if k.isEmpty && !key.isEmpty { key = ""; return }
                if terp.setupOriginal != nil {
                    terp.stageKey(slot, k)
                    saved = !k.isEmpty; key = ""; result = nil
                    return
                }
                let s = slot            // macOS may ask about the old entry first, and the window goes on meanwhile
                Task {
                    let done = await Task.detached { Keychain.set(s, k) }.value
                    if done { if s == slot { saved = !k.isEmpty; key = "" }; terp.renew() } else { result = (false, ui("macOS did not let me change the Keychain.", "macOS n’a pas permis de modifier le trousseau.")) }
                }
            }.buttonStyle(Pill()).disabled(key.isEmpty && !saved)
        }
    }
}

// MARK: the first start

private struct CallChoice: View {
    @Bindable var terp: Assistant
    @Binding var live: LiveReadiness
    private var planner: String { terp.prefs.brain.rawValue }
    private var grok: Bool { terp.prefs.speechServer.ttsAddress == SpeechServer.grok }
    private var selection: String {
        if terp.prefs.liveVoice { return "live" }
        if grok { return "grok" }
        return "mac"
    }

    private func choose(_ id: String) {
        live.reset()
        terp.prefs.liveVoice = id == "live"
        terp.prefs.speechServer.ttsEnabled = false
        terp.prefs.speechServer.enabled = false
        if grok || id == "grok" {
            terp.prefs.speechServer.ttsAddress = id == "grok" ? SpeechServer.grok : ""
            terp.prefs.speechServer.ttsVoice = id == "grok" ? "eve" : ""
            terp.prefs.speechServer.ttsModel = ""
        }
        if id != "mac" { terp.prefs.speaks = true }
        if id == "live" { live.check(for: planner) }
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Picker(ui("Voice", "Voix"), selection: Binding(get: { selection }, set: choose)) {
                Text(ui("Mac", "Mac")).tag("mac")
                Text(ui("ChatGPT live", "ChatGPT en direct")).tag("live")
                Text(ui("Grok replies", "Réponses Grok")).tag("grok")
            }.pickerStyle(.segmented)
            if terp.prefs.liveVoice {
                Text(ui("Click the mic to send call audio and spoken replies to OpenAI through ChatGPT for Mac. The keyboard shortcut uses Mac speech recognition, including when you hold it to talk. Your chosen model handles tasks. Live voice requires a supported ChatGPT plan.", "Cliquez sur le micro pour envoyer l’audio des appels et les réponses parlées à OpenAI via ChatGPT pour Mac. Le raccourci clavier utilise la reconnaissance vocale du Mac, y compris quand vous le maintenez enfoncé pour parler. Le modèle choisi gère les tâches. La voix en direct requiert un forfait ChatGPT compatible."))
                if let reason = BrainKind.chatgpt.missing {
                    Text(reason)
                    Link(ui("Get ChatGPT for Mac", "Obtenir ChatGPT pour Mac"), destination: URL(string: "https://openai.com/chatgpt/desktop/")!)
                } else if let status = live.status {
                    Text(status == .yes ? ui("ChatGPT sign-in confirmed.", "Connexion à ChatGPT confirmée.") : setupStatus(.chatgpt, status))
                } else {
                    Text(live.request?.signing == true ? ui("Finish signing in through your browser.", "Terminez la connexion dans votre navigateur.") : ui("Checking ChatGPT sign-in…", "Vérification de la connexion à ChatGPT…"))
                }
                if let passed = live.passed {
                    Text(passed ? ui("ChatGPT accepted the live connection. The microphone stayed off.", "ChatGPT a accepté la connexion en direct. Le micro est resté désactivé.") :
                            ui("Couldn’t start live voice. Update ChatGPT and check your plan, or choose Mac.", "Impossible de démarrer la voix en direct. Mettez ChatGPT à jour et vérifiez votre forfait, ou choisissez Mac."))
                }
                HStack {
                    if live.status == .yes {
                        Button(live.probe == nil ? ui("Test voice connection", "Tester la connexion vocale") : ui("Testing…", "Test…")) { testVoice() }
                            .buttonStyle(Pill(kind: .main)).disabled(live.probe != nil)
                    } else if live.status != nil && BrainKind.chatgpt.missing == nil {
                        Button(ui("Sign in to ChatGPT", "Se connecter à ChatGPT")) { live.check(for: planner, signIn: true) }.buttonStyle(Pill(kind: .main))
                    }
                    Button(ui("Check again", "Vérifier à nouveau")) { live.check(for: planner) }.buttonStyle(Pill())
                }
                if live.status == .yes { Text(ui("Testing opens a brief voice session with your microphone off. Plan limits may apply.", "Le test ouvre une brève session vocale avec votre micro désactivé. Des limites de forfait peuvent s’appliquer.")).foregroundStyle(Look.dim) }
            } else if grok {
                Text(ui("Mac listens. Grok reads reply text aloud using a separately billed API key. Save the key and turn on spoken replies below.", "Le Mac écoute. Grok lit le texte des réponses à voix haute avec une clé API facturée séparément. Enregistrez la clé et activez les réponses parlées ci-dessous."))
                ReplyServerSettings(terp: terp, address: SpeechServer.grok)
            } else {
                Text(terp.prefs.speechServer.enabled || terp.prefs.speechServer.ttsEnabled ? ui("Custom speech servers are configured below.", "Des serveurs vocaux personnalisés sont configurés ci-dessous.") : ui("Your Mac handles speech. No extra account needed.", "Votre Mac gère la parole. Aucun compte supplémentaire n’est nécessaire."))
            }
        }.font(.system(size: 14)).fixedSize(horizontal: false, vertical: true)
        .onAppear { if terp.prefs.liveVoice { live.check(for: planner) } }
        .onChange(of: planner) { if terp.prefs.liveVoice { live.check(for: planner) } }
        .onChange(of: terp.prefs.liveVoice) {
            if !terp.prefs.liveVoice { live.reset() }
            else if live.request == nil { live.check(for: planner) }
        }
        // A completed check travels to the setup summary. No work does.
        .onDisappear { if !live.ready(for: planner) { live.reset() } }
        .task(id: live.request) { [active = live.request] in
            guard let active, let result = await active.read(current: { live.request }),
                  !Task.isCancelled, terp.prefs.liveVoice else { return }
            live.receive(result, from: active)
        }
    }

    private func testVoice() {
        guard terp.prefs.liveVoice else { return }
        let selected = planner
        let call = LiveMicrophone()
        guard let attempt = live.beginProbe(for: selected, close: call.close) else { return }
        Task { @MainActor in
            guard live.probe == attempt, !Task.isCancelled, terp.prefs.liveVoice, selected == planner else {
                live.finish(attempt, connected: false)
                return
            }
            do {
                try await call.verify()
                live.finish(attempt, connected: !Task.isCancelled && terp.prefs.liveVoice && selected == planner)
            } catch {
                live.finish(attempt, connected: false)
            }
        }
    }
}

private let apiProviders = [
    "Grok": SpeechServer.grok, "DeepSeek": "https://api.deepseek.com/v1",
    "OpenAI": "https://api.openai.com/v1", "OpenRouter": "https://openrouter.ai/api/v1",
    "Gemini": "https://generativelanguage.googleapis.com/v1beta/openai",
    "Mistral": "https://api.mistral.ai/v1"
]

struct Welcome: View {
    @Bindable var terp: Assistant
    @State var step = 0
    @State private var confirmed: BrainKind?
    @State private var live = LiveReadiness()
    private var voiceReady: Bool {
        if terp.prefs.liveVoice { return live.ready(for: kind.rawValue) && terp.permits.mic }
        return terp.prefs.speechServer.ttsAddress != SpeechServer.grok || terp.prefs.speechServer.ttsEnabled
    }
    @Environment(\.accessibilityReduceMotion) private var reduceMotion
    @Environment(\.scenePhase) private var scene

    private var kind: BrainKind { terp.prefs.brain }
    private var available: Bool {
        guard kind.missing == nil else { return false }
        if kind == .anthropic || (kind == .server && apiProviders.values.contains(terp.prefs.serverAddress)) {
            guard confirmed == kind else { return false }
        }
        if kind == .server {
            return !terp.prefs.serverModel.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty &&
                !terp.prefs.serverAddress.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
        }
        return kind.account == nil || confirmed == kind
    }

    private func go(_ next: Int) {
        if next == 1 { confirmed = nil }
        if next < 3 { live.reset() }
        withAnimation(reduceMotion ? nil : Look.ease) { step = next }
    }

    var body: some View {
        VStack(spacing: 20) {
            HStack {
                Label("TerpPilot", systemImage: "waveform").font(.system(size: 15, weight: .semibold))
                Spacer()
                if step == 0 { LanguagePicker(selection: $terp.prefs.language) }
                if terp.setupOriginal != nil {
                    Button(ui("Cancel", "Annuler")) { live.reset(); terp.cancelSetup() }.buttonStyle(Pill()).keyboardShortcut(.cancelAction)
                }
                HStack(spacing: 5) {
                    ForEach(0..<4) { n in
                        Capsule().fill(n <= step ? Look.lime : Look.off).frame(width: 25, height: 4)
                    }
                }.accessibilityElement().accessibilityLabel(ui("Step \(step + 1) of 4", "Étape \(step + 1) sur 4"))
            }
            ScrollView {
                VStack(alignment: .leading, spacing: 22) {
                    switch step {
                    case 0:
                        title(ui("What do you already use?", "Qu’utilisez-vous déjà ?"), ui("Choose your apps. We’ll check your accounts and guide you through sign-in.", "Choisissez vos applis. Nous vérifierons vos comptes et vous guiderons pour la connexion."))
                        Block {
                            plan(.claude, "ChatGPT + Claude", ui("ChatGPT live voice, Sonnet for steps and Opus for hard questions.", "Voix ChatGPT en direct, Sonnet pour les étapes et Opus pour les questions difficiles."), live: true)
                            plan(.claude, "Claude", ui("Sonnet for everyday tasks, Opus for harder questions.", "Sonnet pour les tâches du quotidien, Opus pour les questions plus difficiles."))
                            plan(.chatgpt, "ChatGPT", ui("Use your ChatGPT plan for tasks and questions.", "Utilisez votre forfait ChatGPT pour les tâches et les questions."))
                            plan(.apple, "Apple Intelligence", ui("Simple tasks on this Mac. No account needed.", "Tâches simples sur ce Mac. Aucun compte nécessaire."))
                            plan(.antigravity, "Gemini", ui("Connect your Google plan through Antigravity.", "Connectez votre forfait Google via Antigravity."))
                            Menu(ui("Use an API key", "Utiliser une clé API")) {
                                Button("Claude") { terp.prefs.liveVoice = false; terp.prefs.brain = .anthropic; go(1) }
                                ForEach(apiProviders.keys.sorted(), id: \.self) { name in
                                    Button(name) {
                                        terp.prefs.brain = .server
                                        terp.prefs.liveVoice = false
                                        if let address = apiProviders[name], address != terp.prefs.serverAddress {
                                            terp.prefs.serverAddress = address
                                            let original = terp.setupOriginal
                                            terp.prefs.serverModel = original?.serverAddress == address ? original?.serverModel ?? "" : ""
                                            terp.prefs.serverSees = original?.serverAddress == address && original?.serverSees == true
                                        }
                                        go(1)
                                    }
                                }
                            }
                            plan(.server, ui("My own model", "Mon propre modèle"), ui("Connect Ollama, LM Studio or a compatible server.", "Connectez Ollama, LM Studio ou un serveur compatible."))
                        }
                    case 1:
                        title(kind.account == nil ? kind.title : ui("Connect \(kind.title)", "Connecter \(kind.title)"), kind.about)
                        BrainPicker(terp: terp, short: true, connected: { confirmed = $0 })
                    case 2:
                        title(ui("How do you want to talk?", "Comment voulez-vous discuter ?"), ui("You can always type. Allow the microphone to speak and Accessibility to control apps.", "Vous pouvez toujours écrire au clavier. Autorisez le micro pour parler et le contrôle des apps pour agir dans vos fenêtres."))
                        Block {
                            CallChoice(terp: terp, live: $live)
                            Line(title: ui("Speak replies", "Réponses parlées"), about: ui("You can always read the answer.", "Vous pouvez toujours lire la réponse.")) {
                                Toggle(ui("Speak replies", "Réponses parlées"), isOn: $terp.prefs.speaks).labelsHidden().toggleStyle(Switch())
                            }
                        }
                        Permissions(terp: terp)
                    default:
                        title(ui("Your setup", "Votre configuration"), ui("Change any of these choices later in Settings.", "Vous pourrez modifier ces choix plus tard dans Réglages."))
                        Block {
                            summary(ui("Planning", "Planification"), kind == .server ? (apiProviders.first { $0.value == terp.prefs.serverAddress }?.key ?? kind.title) : kind.title)
                            if kind == .claude {
                                summary(ui("Steps", "Étapes"), modelName(terp.prefs.claudeModel))
                                summary(ui("Hard questions", "Questions difficiles"), modelName(terp.prefs.thinkerModel))
                            }
                            if kind == .server { summary(ui("Model", "Modèle"), terp.prefs.serverModel) }
                            summary(ui("Input", "Entrée"), terp.permits.mic ? (terp.prefs.liveVoice ? ui("ChatGPT live or typing", "ChatGPT en direct ou clavier") : ui("Voice or typing", "Voix ou clavier")) : ui("Typing", "Clavier"))
                            summary(ui("Replies", "Réponses"), terp.prefs.speaks ? ui("Spoken and written", "Parlées et écrites") : ui("Written", "Écrites"))
                            summary(ui("App control", "Contrôle des applis"), HandsPane.summary(terp.permits.reach))
                            ForEach(terp.setupRemovals, id: \.self) { slot in
                                summary(ui("Remove key", "Supprimer la clé"), slot == Keychain.speechVoice(SpeechServer.grok) ? ui("Grok replies", "Réponses Grok") : slot)
                            }
                        }
                        if terp.permits.mic, let key = terp.shortcut {
                            HStack { Key(text: key); Text(ui("Try saying “Open Calculator”.", "Essayez de dire « Open Calculator ».")) }
                        } else if terp.permits.mic {
                            Button(ui("Retry voice shortcut", "Réessayer le raccourci vocal")) { terp.retryShortcut() }.buttonStyle(Pill())
                            Text(ui("Click the microphone or type on Home.", "Cliquez sur le micro ou tapez sur Accueil."))
                        } else {
                            Text(ui("Try typing “Open Calculator” on Home.", "Essayez de taper « Open Calculator » sur Accueil."))
                        }
                    }
                }.frame(maxWidth: .infinity, alignment: .leading).padding(4)
            }.scrollBounceBehavior(.basedOnSize).id(step)
            if let error = terp.setupError, step == 3 {
                Text(error).font(.system(size: 13)).foregroundStyle(Look.red)
            }
            if step > 0 {
                HStack(spacing: 12) {
                    Button(ui("Back", "Retour")) { go(step - 1) }.buttonStyle(Pill(tall: 42))
                    Spacer()
                    if step == 1 && !available {
                        Text(kind.account == nil ? ui("Check your model settings.", "Vérifiez les réglages de votre modèle.") : ui("Confirm sign-in to continue.", "Confirmez la connexion pour continuer."))
                            .font(.system(size: 13)).foregroundStyle(Look.dim)
                    }
                    if step >= 2 && !voiceReady {
                        if step == 3 { Button(ui("Review voice", "Vérifier la voix")) { go(2) }.buttonStyle(Pill()) }
                        else if terp.prefs.liveVoice && !live.ready(for: kind.rawValue) {
                            Text(live.status == .yes ? ui("Test the voice connection or choose Mac.", "Testez la connexion vocale ou choisissez Mac.") : ui("Check ChatGPT sign-in or choose Mac.", "Vérifiez la connexion à ChatGPT ou choisissez Mac.")).foregroundStyle(Look.dim)
                        }
                        else { Text(terp.prefs.liveVoice && !terp.permits.mic ? ui("Allow the mic or choose Mac.", "Autorisez le micro ou choisissez Mac.") : ui("Finish voice setup or choose Mac.", "Terminez la configuration vocale ou choisissez Mac.")).foregroundStyle(Look.dim) }
                    } else if step > 1 && !available {
                        Button(ui("Review account", "Vérifier le compte")) { go(1) }.buttonStyle(Pill(kind: .main, tall: 42))
                    } else {
                        Button(step == 3 ? ui("Open TerpPilot", "Ouvrir TerpPilot") : step == 2 && !terp.permits.enough ? ui("Continue with limited access", "Continuer avec un accès limité") : ui("Continue", "Continuer")) {
                            guard available, step < 2 || voiceReady else { return }
                            if step == 3 { terp.completeSetup() } else { go(step + 1) }
                        }.buttonStyle(Pill(kind: .main, tall: 42)).disabled(!available)
                    }
                }
            }
        }.frame(width: 580).padding(.top, 44).padding(.bottom, 30)
        .frame(maxWidth: .infinity, maxHeight: .infinity)
        .onChange(of: scene) { if scene == .active { terp.permits.look() } }
        .onChange(of: kind) { if step == 3 { live.reset() } }
        .onChange(of: terp.prefs.liveVoice) { if step == 3 { live.reset() } }
        .onChange(of: step) { if step >= 2 { terp.permits.look() } }
    }

    private func plan(_ k: BrainKind, _ name: String, _ hint: String, live: Bool = false) -> some View {
        Button {
            terp.prefs.liveVoice = live
            if live {
                terp.prefs.speaks = true
                terp.prefs.speechServer.ttsEnabled = false
                terp.prefs.speechServer.enabled = false
                terp.prefs.claudeModel = "claude-sonnet-5-6"
                terp.prefs.thinkerModel = "claude-opus-5-6"
            }
            if k == .server && apiProviders.values.contains(terp.prefs.serverAddress) {
                terp.prefs.serverAddress = "http://127.0.0.1:11434/v1"; terp.prefs.serverModel = ""
            }
            terp.prefs.brain = k
            go(1)
        } label: {
            HStack(spacing: 16) {
                VStack(alignment: .leading, spacing: 4) {
                    Text(name).font(.system(size: 16, weight: .semibold))
                    Text(hint).font(.system(size: 13.5)).foregroundStyle(Look.dim)
                }
                Spacer()
                Image(systemName: "chevron.right").foregroundStyle(Look.lime).accessibilityHidden(true)
            }.contentShape(.rect)
        }.buttonStyle(.plain)
    }

    private func title(_ text: String, _ subtitle: String) -> some View {
        VStack(alignment: .leading, spacing: 9) {
            Text(text).font(.wide(30)).accessibilityAddTraits(.isHeader)
            Text(subtitle).font(.system(size: 15)).foregroundStyle(Look.dim).lineSpacing(3)
                .fixedSize(horizontal: false, vertical: true)
        }
    }

    private func summary(_ label: String, _ value: String) -> some View {
        HStack {
            Text(label).foregroundStyle(Look.dim)
            Spacer()
            Text(value).multilineTextAlignment(.trailing)
        }.font(.system(size: 14))
    }
}

private func modelName(_ id: String) -> String {
    switch id {
    case "claude-sonnet-5-6": "Sonnet 5.6"
    case "claude-opus-5-6": "Opus 5.6"
    case "": ui("Automatic", "Automatique")
    default: id
    }
}
