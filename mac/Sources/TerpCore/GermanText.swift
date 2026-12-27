import Foundation

/// Display copy for TerpPilot's own status lines and approval templates.
/// The question used to check a spoken answer is always the original.
public enum GermanText {
    private static let exact: [String: String] = [
        "One moment": "Einen Moment",
        "Listening": "Ich höre zu",
        "Muted": "Stumm",
        "Stopped": "Gestoppt",
        "Stopping": "Ich halte an",
        "Dictation is off": "Diktat ist aus",
        "Hold the key until Dictating appears, then speak and release.": "Halte die Taste, bis „Diktat läuft“ erscheint. Sprich und lass dann los.",
        "I heard nothing": "Ich habe nichts gehört",
        "Click in a text box and try dictating again.": "Klicke in ein Textfeld und diktiere noch einmal.",
        "Another task started. I didn't write anything.": "Eine andere Aufgabe hat begonnen. Ich habe nichts geschrieben.",
        "I couldn't confirm the original window. I didn't write anything.": "Ich konnte das ursprüngliche Fenster nicht bestätigen. Ich habe nichts geschrieben.",
        "Dictating": "Diktat läuft",
        "Say “done” to end": "Sag „fertig“ zum Beenden",
        "Finish dictating before sending.": "Erst das Diktat beenden, dann senden.",
        "Working": "Ich arbeite",
        "Listening…": "Ich höre zu …",
        "What should I do?": "Was soll ich tun?",
        "Should I do this?": "Soll ich das tun?",
        "Listening for your answer…": "Ich warte auf deine Antwort …",
        "Use the buttons to answer": "Antworte mit den Schaltflächen",
        "Click Yes to approve": "Zum Bestätigen auf „Ja“ klicken",
        "TerpPilot asks: ": "TerpPilot fragt: ",
        " Should I?": " Soll ich das tun?",
        " There is more on the screen.": " Auf dem Bildschirm steht noch mehr.",
        "Review the local guide request on screen.": "Freigabe der lokalen Anleitung auf dem Bildschirm prüfen.",
        "Review the MCP tool on screen.": "MCP-Tool auf dem Bildschirm prüfen.",
        "I couldn't hear that. Use the buttons to answer.": "Ich habe dich nicht verstanden. Antworte mit den Schaltflächen.",
        "Let go to write it": "Zum Schreiben loslassen",
        "Scroll to read all of it": "Scrolle, um alles zu lesen",
        "Go on, or pause and I start": "Sprich weiter. Bei einer Pause lege ich los.",
        "Terp hears nothing until you unmute it": "Terp hört nichts, bis du das Mikrofon wieder einschaltest.",
        "Say it in your own words": "Sag es in deinen eigenen Worten",
        "Tell Terp what to do": "Sag Terp, was zu tun ist",
    ]

    private static let french: [String: String] = [
        "One moment": "Un instant",
        "Listening": "À l’écoute",
        "Muted": "Micro coupé",
        "Stopped": "Arrêté",
        "Stopping": "Arrêt en cours",
        "Dictation is off": "Dictée désactivée",
        "Hold the key until Dictating appears, then speak and release.": "Maintenez la touche jusqu’à l’affichage de « Dictée en cours », parlez, puis relâchez-la.",
        "I heard nothing": "Je n’ai rien entendu",
        "Click in a text box and try dictating again.": "Cliquez dans un champ de texte et réessayez de dicter.",
        "Another task started. I didn't write anything.": "Une autre tâche a démarré. Je n’ai rien écrit.",
        "I couldn't confirm the original window. I didn't write anything.": "Je n’ai pas pu vérifier la fenêtre d’origine. Je n’ai rien écrit.",
        "Dictating": "Dictée en cours",
        "Say “done” to end": "Dites « terminé » pour finir",
        "Finish dictating before sending.": "Terminez la dictée avant d’envoyer.",
        "Working": "En cours",
        "Listening…": "À l’écoute…",
        "What should I do?": "Que dois-je faire ?",
        "Should I do this?": "Confirmez-vous cette action ?",
        "Listening for your answer…": "J’attends votre réponse…",
        "Use the buttons to answer": "Utilisez les boutons pour répondre",
        "Click Yes to approve": "Cliquez sur Oui pour confirmer",
        "TerpPilot asks: ": "TerpPilot demande : ",
        " Should I?": " Dois-je le faire ?",
        " There is more on the screen.": " La suite est à l’écran.",
        "Review the local guide request on screen.": "Vérifiez la demande de guide local à l’écran.",
        "Review the MCP tool on screen.": "Vérifiez l’outil MCP à l’écran.",
        "I couldn't hear that. Use the buttons to answer.": "Je n’ai pas compris. Utilisez les boutons pour répondre.",
        "Let go to write it": "Relâchez pour insérer le texte",
        "Scroll to read all of it": "Faites défiler pour tout lire",
        "Go on, or pause and I start": "Continuez ou faites une pause pour lancer l’action",
        "Terp hears nothing until you unmute it": "Réactivez le micro pour que Terp vous entende",
        "Say it in your own words": "Utilisez vos propres mots",
        "Tell Terp what to do": "Indiquez à Terp ce qu’il doit faire",
    ]

    // Only the fixed microphone and recognition notices emitted by Ears.
    private static let frenchSpeech: [String: String] = [
        "Allow the microphone in System Settings, Privacy & Security, then try again.": "Dans Réglages Système, ouvrez Confidentialité et sécurité, puis Microphone. Autorisez TerpPilot à utiliser le micro et réessayez.",
        "No microphone found. Plug one in, then try again.": "Aucun micro détecté. Branchez-en un et réessayez.",
        "The microphone could not be opened.": "Impossible d’activer le micro.",
        "I couldn't read the microphone. Try again.": "Impossible de capter le son du micro. Réessayez.",
        "I stopped hearing you. Try again.": "Je ne vous entends plus. Réessayez.",
        "I couldn't finish hearing that. Please try again.": "Je n’ai pas entendu la fin de votre demande. Réessayez.",
        "Speech took too long to start. I couldn't keep the whole phrase. Please try again.": "La reconnaissance vocale a mis trop de temps à démarrer. Je n’ai pas pu garder toute la phrase. Réessayez.",
        "I couldn't clear the previous window's speech hints. Please start a new call.": "Impossible d’effacer les suggestions de reconnaissance vocale de la fenêtre précédente. Relancez l’appel.",
        "This Mac cannot turn speech into text by itself. You can still type.": "Ce Mac ne peut pas transcrire votre voix en local. Vous pouvez toujours écrire au clavier.",
        "macOS cannot turn spoken French into text on this Mac. You can still type, or choose another language in Settings.": "Sur ce Mac, macOS ne peut pas transcrire le français. Vous pouvez écrire au clavier ou choisir une autre langue dans les réglages.",
        "macOS couldn't prepare the French speech model. Check your internet connection and start Talk again. You can still type.": "macOS n’a pas pu préparer la reconnaissance vocale en français. Vérifiez votre connexion Internet et relancez « Parler ». Vous pouvez toujours écrire au clavier.",
        "French speech is not available on this Mac.": "La reconnaissance vocale en français n’est pas disponible sur ce Mac.",
        "The speech model did not load.": "Le modèle de reconnaissance vocale n’a pas pu se charger.",
        "Apple speech recognition is unavailable.": "La reconnaissance vocale d’Apple n’est pas disponible.",
        "Too much speech was waiting. Please repeat the request.": "Trop de paroles étaient en attente de transcription. Répétez votre demande.",
        "The speech server failed. Using Apple speech recognition for now.": "Le serveur de transcription ne répond plus. J’utilise la reconnaissance vocale d’Apple pour le moment.",
        "Apple could not transcribe that speech. Please repeat the request.": "Apple n’a pas pu transcrire vos paroles. Répétez votre demande.",
    ]

    public static func speechNotice(_ text: String, language: Tongue) -> (text: String, voice: Tongue) {
        guard language == .fr, let translated = frenchSpeech[text] else { return (text, .en) }
        return (translated, .fr)
    }

    /// The caller supplies a fixed UI string. Never pass a transcript or a model reply here.
    public static func localize(_ text: String, language: Tongue) -> String {
        if language == .fr { return french[text] ?? text }
        return language == .de ? exact[text] ?? text : text
    }

    public static func answerHint(language: Tongue, holding shortcut: String? = nil) -> String {
        let choice = language == .fr ? "Dites « oui » ou « non »" : language.choice
        guard let shortcut else { return choice }
        switch language {
        case .de: return "\(shortcut) gedrückt halten. \(choice)"
        case .fr: return "Maintenez \(shortcut) appuyé. \(choice)"
        default: return "Hold \(shortcut). \(choice)"
        }
    }

    public enum Prompt { case standard, click, skill, mcp, creation }

    /// Presentation only. Never look up the action, guest name or tool arguments
    /// as UI strings. Manual tools announce only an instruction to read the card.
    public static func approval(_ action: String, caption: String?, guest: String?, language: Tongue, prompt: Prompt)
        -> (display: String, announcement: String, spoken: String?, voice: Tongue) {
        func ui(_ fixed: String) -> String { localize(fixed, language: language) }
        let body = language == .de ? caption ?? action : action
        let display = guest.map { name in
            switch language {
            case .de: return "Für \(name): \(body)"
            case .fr: return "Pour \(name) : \(body)"
            default: return "For \(name): \(body)"
            }
        } ?? body
        let voice: Tongue = language == .de || language == .fr ? language : .en
        let more = ui(" There is more on the screen.")
        let guidance = prompt == .standard ? "" : " " + ui("Click Yes to approve") + "."
        let announcement: String, spoken: String?
        switch prompt {
        case .creation: announcement = display; spoken = nil
        case .skill: announcement = ui("Review the local guide request on screen."); spoken = nil
        case .mcp: announcement = ui("Review the MCP tool on screen."); spoken = nil
        case .standard, .click:
            announcement = display.count > 300 ? display.cut(300) + more : display
            let words = display.count > 240 ? display.flat.cut(200) + more : display.flat + "."
            spoken = words + (prompt == .standard ? ui(" Should I?") : guidance)
        }
        return (display, ui("TerpPilot asks: ") + announcement + guidance, spoken, voice)
    }

    // Only the app may choose a template. Never infer where a message ends by
    // looking for a quotation mark in a window title or in user-supplied text.
    enum Source: Sendable {
        case literal, generated, mcp, skill
        case send(String, to: String)
        case fileReturn(app: String, field: String, value: String, selection: String?, warning: String?)
        case type(String, inApp: String, noBox: Bool)
        case selection(Int, inApp: String, delete: Bool)
        case quit(String, keys: String)
        case partial(String)
        case open(String, carrying: String?)

        var requiresClick: Bool {
            switch self {
            case .mcp, .skill: return true
            default: return false
            }
        }

        func render(_ text: String) -> String {
            switch self {
            case .literal: return text
            case .generated, .mcp, .skill: return GermanText.question(text)
            case .send(let message, let target): return "Senden in \(target): “\(message)”"
            case .fileReturn(let app, let field, let value, let selection, let warning):
                return "In \(app) im Feld „\(field)“ mit „\(value)“ die Eingabetaste drücken"
                    + (selection.map { "\nAusgewählt ist „\($0)“" } ?? "")
                    + (warning.map { "\nIm Dialog steht „\($0)“" } ?? "")
            case .type(let value, let app, let noBox):
                return "Tippen in \(app): “\(value)”" + (noBox ? ". Dort ist kein Textfeld gewählt. Eine Seite kann Buchstaben als Befehle auffassen" : "")
            case .selection(let count, let app, let delete):
                return "Die \(count) markierten Zeichen in \(app) \(delete ? "löschen" : "ersetzen")"
            case .quit(let app, let keys): return "\(app) beenden (\(keys))"
            case .partial(let action): return action + "\n(Ich konnte nicht das ganze Fenster lesen)"
            case .open(let target, let data):
                if let data { return "\(target) öffnen, mit “\(data)” in der Adresse" }
                return "Öffnen: \(target)"
            }
        }
    }

    /// Only Gate's fixed questions use this. Their variable parts each
    /// occupy the entire space between a fixed prefix and a fixed suffix.
    static func question(_ text: String, language: Tongue = .de) -> String {
        guard language == .de else { return text }
        switch text {
        case "Restart this Mac": return "Diesen Mac neu starten"
        case "Shut down this Mac": return "Diesen Mac ausschalten"
        case "Log out of this Mac": return "Von diesem Mac abmelden"
        case "Empty the Trash. What is in it is gone for good": return "Den Papierkorb leeren. Der Inhalt ist dann endgültig weg"
        case "Turn off Wi-Fi": return "WLAN ausschalten"
        case "Put this Mac to sleep": return "Diesen Mac in den Ruhezustand versetzen"
        default: break
        }
        let run = "Run this command:\n", prints = "\n\(Gate.printed)"
        if text.hasPrefix(run), text.hasSuffix(prints) {
            return "Diesen Befehl ausführen:\n\(text.dropFirst(run.count).dropLast(prints.count))\n(Die Ausgabe geht an dein Modell.)"
        }
        let play = "Play in ", moves = ". I then make moves there without asking before each one"
        if text.hasPrefix(play), text.hasSuffix(moves) {
            return "In \(text.dropFirst(play.count).dropLast(moves.count)) spielen. Ich mache die Züge dann, ohne jedes Mal zu fragen"
        }
        let read = text.hasPrefix(Gate.skillReadPrefix)
        if read || text.hasPrefix(Gate.skillNamesPrefix) {
            let lines = text.components(separatedBy: "\n")
            guard lines.count == 3, lines[2] == Gate.skillNotice, lines[0].hasSuffix("”?") else { return text }
            let prefix = read ? Gate.skillReadPrefix : Gate.skillNamesPrefix
            let model = lines[0].dropFirst(prefix.count + 1).dropLast(2)
            let names = lines[1].replacingOccurrences(of: "“", with: "„").replacingOccurrences(of: "”", with: "“")
            let scope = read ? "die vollständigen Anweisungen für diesen lokalen Skill" : "nur diese lokalen Skill-Namen"
            return "Darf das Modell „\(model)“ \(scope) erhalten?\n\(names)\nKlicke auf Ja, um dies einmal zu erlauben. Befehle und MCP-Tools brauchen weiterhin eine eigene Freigabe."
        }
        let mcp = "Use MCP tool ", notice = "\n\(Gate.mcpNotice)"
        if text.hasPrefix(mcp), text.hasSuffix(notice) {
            let call = text.dropFirst(mcp.count).dropLast(notice.count)
            return "MCP-Tool ausführen: \(call)\nDie Argumente gehen an den Server. Die Ergebnisse gehen an dein Modell."
        }
        return text
    }

    /// A concurrent approval has its own presentation. The existing approval
    /// callback, authorization and repeat checks all see the canonical wording.
    @TaskLocal private static var current: String?
    public static var approvalCaption: String? { current }
    @TaskLocal private static var activeSource: Source?
    public static var approvalRequiresClick: Bool { activeSource?.requiresClick == true }
    public static var approvalIsSkill: Bool {
        if case .skill? = activeSource { return true }
        return false
    }

    static func ask(_ text: String, source: Source, original: String, language: Tongue,
                    approve: (String) async -> Bool) async -> Bool {
        let shown = caption(text, source: source, repeated: original != text, language: language)
        return await $current.withValue(shown) {
            await $activeSource.withValue(source) { await approve(original) }
        }
    }

    /// Preserve text, names, the warning when the window was incomplete, and the
    /// extra warning for a repeated action. Apply the latter only from the ledger.
    static func caption(_ text: String, source: Source, repeated: Bool, language: Tongue) -> String? {
        guard language == .de else { return nil }
        let translated = source.render(text)
        if repeated { return "Das wurde vor deiner Korrektur schon einmal ausgeführt. " + translated }
        return translated == text ? nil : translated
    }
}
