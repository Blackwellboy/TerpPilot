import Foundation

extension Sayings {
    // Keep localized examples tied to their source, not to row positions.
    static let french: [String: String] = [
        "Apps and windows": "Applications et fenêtres",
        "Open Calculator": "Ouvre Calculette",
        "Safari left, Notes right": "Safari à gauche, Notes à droite",
        "Put this window in the top left corner": "Place cette fenêtre en haut à gauche",
        "Full screen": "Passe en plein écran",
        "Save this layout as my streaming setup": "Enregistre cette disposition sous le nom de ma configuration de streaming",
        "Put up my streaming setup": "Rétablis ma configuration de streaming",
        "Quit Music": "Ferme l’application Musique",
        "In the window in front": "Fenêtre active",
        "Press Save": "Clique sur Enregistrer",
        "Show numbers": "Affiche les numéros",
        "Show the grid": "Affiche la grille",
        "Where is the search field?": "Où est le champ de recherche ?",
        "How do I export this?": "Comment exporter ça ?",
        "Scroll down until you see the refund policy": "Descends jusqu’à la politique de remboursement",
        "What changed since I last looked?": "Quels changements y a-t-il depuis la dernière fois ?",
        "What does this page say about returns?": "Que dit cette page sur les retours ?",
        "Add an order for Ada, two brass gears, high priority": "Ajoute une commande pour Ada, deux engrenages en laiton, priorité haute",
        "Web and video": "Web et vidéo",
        "Search YouTube for lofi": "Sur YouTube, cherche lofi",
        "New tab": "Ouvre un nouvel onglet",
        "Go to the tab with the invoice": "Va dans l’onglet avec la facture",
        "Reopen the closed tab": "Rouvre l’onglet fermé",
        "Reject all cookies": "Refuse tous les cookies",
        "Zoom in": "Fais un zoom avant",
        "Copy the link of this page": "Copie le lien de cette page",
        "Skip ahead 30 seconds": "Avance de 30 secondes",
        "Jump to 2:30": "Place la vidéo à deux minutes trente",
        "Skip the ad": "Passe la publicité",
        "Timers and alarms": "Minuteurs et alarmes",
        "Set a timer for ten minutes": "Lance un minuteur de dix minutes",
        "Remind me in ten minutes to call mom": "Rappelle-moi dans dix minutes d’appeler maman",
        "Wake me at half past six": "Réveille-moi à six heures et demie",
        "Remind me every Monday at 6 pm to go to the gym": "Rappelle-moi tous les lundis à 18 heures d’aller à la salle de sport",
        "Every weekday at nine, open my calendar": "Tous les jours de semaine à neuf heures, ouvre mon calendrier",
        "What alarms do I have?": "Quelles sont mes alarmes ?",
        "How long is left on the timer?": "Combien de temps reste sur le minuteur ?",
        "Waiting for something": "Suivi d’une tâche",
        "Tell me when this is done": "Préviens-moi quand ce sera fini",
        "As soon as it says Uploaded, open Calculator": "Dès que tu vois le mot Terminé, ouvre Calculette",
        "Open the download when it is there": "Ouvre le fichier dès que le téléchargement est terminé",
        "Calendar, lists and notes": "Calendrier, listes et notes",
        "What does my day look like?": "Qu’est-ce que j’ai de prévu aujourd’hui ?",
        "When is my next meeting?": "Quand est ma prochaine réunion ?",
        "Add milk and eggs to my shopping list": "Ajoute du lait et des œufs à ma liste de courses",
        "What's on my shopping list?": "Lis ma liste de courses",
        "Put in Reminders: pay rent on the first": "Ajoute dans Rappels : payer le loyer le premier",
        "What's overdue in Reminders?": "Quels rappels sont en retard ?",
        "Make a note in Notes called ideas that says buy a boat": "Ajoute une note intitulée Projet avec le texte bateau bleu",
        "Music and sound": "Musique et son",
        "Turn the volume to 30": "Règle le volume à trente pour cent",
        "Pause": "Pause",
        "Next song": "Morceau suivant",
        "What song is this?": "Quel est ce morceau ?",
        "Like this song": "Ajoute ce morceau à mes favoris",
        "Play sound through the TV": "Fais sortir le son sur la télé",
        "Use my AirPods as the microphone": "Utilise mes AirPods comme micro",
        "Calls": "Appels",
        "Mute my microphone": "Coupe mon micro",
        "Turn off my camera": "Désactive ma caméra",
        "Raise my hand": "Lève la main",
        "Leave the call": "Je veux quitter cet appel",
        "Files and papers": "Fichiers et documents",
        "Open my latest screenshot": "Ouvre ma dernière capture d’écran",
        "Show the PDF I downloaded yesterday": "Affiche le PDF que j’ai téléchargé hier",
        "Zip the selected files and call it Trip Photos": "Crée une archive ZIP des fichiers sélectionnés appelée Voyage",
        "Clean up my downloads": "Fais le tri dans mes téléchargements",
        "What is eating my space": "Quels éléments prennent le plus de place sur mon disque ?",
        "Make these small enough to send": "Réduis la taille de ces fichiers pour que je puisse les envoyer",
        "Make a PDF out of these pictures": "Crée un PDF à partir de ces images",
        "What does my lease say about pets?": "Que dit mon bail sur les animaux de compagnie ?",
        "Writing": "Rédaction",
        "Start dictation": "Démarre la dictée",
        "Check this before I send it": "Vérifie ce texte avant que je l’envoie",
        "How many words did I write": "Combien de mots ai-je écrits ?",
        "Read it back to me": "Relis-moi le texte",
        "Save this as a snippet called my address": "Enregistre ce texte comme extrait sous le nom de mon adresse",
        "Type my address": "Insère mon adresse",
        "What's on my clipboard?": "Lis le contenu du presse-papiers",
        "Make this friendlier": "Reformule ce texte sur un ton plus chaleureux",
        "Your Mac": "Mon Mac",
        "What needs updating?": "Quelles mises à jour sont disponibles ?",
        "Install VLC": "Installe VLC",
        "Why is my Mac slow?": "Pourquoi mon Mac est-il lent ?",
        "How much battery do I have left": "Combien de batterie me reste-t-il ?",
        "Dark mode": "Active le mode sombre",
        "Take a screenshot": "Fais une capture d’écran",
        "Run my shortcut Morning Lights": "Lance mon raccourci Lumière du matin",
        "How big is my music folder?": "Quelle est la taille de mon dossier Musique ?",
        "Quick answers": "Réponses rapides",
        "What's the weather?": "Quel temps fait-il ?",
        "Do I need an umbrella tomorrow?": "Est-ce que j’aurai besoin d’un parapluie demain ?",
        "What time is it in Tokyo?": "Quelle heure est-il à Tokyo ?",
        "Have an agent compare the three best standing desks": "Demande à un agent de comparer les trois meilleurs bureaux assis-debout",
        "Draw me a flowchart of how a refund works": "Dessine un schéma des étapes d’un remboursement",
        "Terp itself": "Commandes de Terp",
        "Stop": "Arrête",
        "Undo that": "Annule la dernière action",
        "What did you just do?": "Qu’est-ce que tu viens de faire ?",
        "Say that again": "Répète ce que tu viens de dire",
        "Is everything working?": "Est-ce que tout fonctionne ?",
        "Quiet mode": "Active le mode silencieux",
        "When I say stream mode, open Calculator and mute the sound": "Quand je dis mode streaming, ouvre Calculette et coupe le son",
        "Remember that my mom's birthday is on the 4th of May": "Retiens que l’anniversaire de ma mère est le 4 mai",
        "Never look at Chase": "Ne regarde jamais mon application Musique",
        "What's private?": "Quels éléments sont privés ?",
        "What leaves this Mac?": "Quelles données quittent ce Mac ?",
        "Forget the last ten minutes": "Oublie les dix dernières minutes",
    ]

    // Preserve user-visible names, labels and note text inside the command grammar.
    private static let targets: [String: String] = [
        "Never look at Chase": "Never look at Music",
        "Save this layout as my streaming setup": "Save this layout as ma configuration de streaming",
        "Put up my streaming setup": "Restore the ma configuration de streaming layout",
        "Press Save": "Press Enregistrer",
        "Scroll down until you see the refund policy": "Scroll down until you see politique de remboursement",
        "Go to the tab with the invoice": "Go to the tab with facture",
        "Remind me in ten minutes to call mom": "Remind me in ten minutes to appeler maman",
        "Remind me every Monday at 6 pm to go to the gym": "Remind me every Monday at 6 pm to aller à la salle de sport",
        "As soon as it says Uploaded, open Calculator": "As soon as it says Terminé, open Calculator",
        "Add an order for Ada, two brass gears, high priority": "Add an order for Ada, deux engrenages en laiton, priorité haute",
        "Add milk and eggs to my shopping list": "Add lait and œufs to my shopping list",
        "Put in Reminders: pay rent on the first": "Put in Reminders: payer le loyer le premier",
        "Make a note in Notes called ideas that says buy a boat": "Make a note in Notes called Projet that says bateau bleu",
        "Zip the selected files and call it Trip Photos": "Zip the selected files and call it Voyage",
        "Save this as a snippet called my address": "Save this as a snippet called mon adresse",
        "Type my address": "Type the snippet called mon adresse",
        "Run my shortcut Morning Lights": "Run my shortcut Lumière du matin",
        "Have an agent compare the three best standing desks": "Have an agent compare les trois meilleurs bureaux assis-debout",
        "Draw me a flowchart of how a refund works": "Draw me a flowchart of les étapes d’un remboursement",
        "When I say stream mode, open Calculator and mute the sound": "When I say mode streaming, open Calculator and mute the sound",
        "Remember that my mom's birthday is on the 4th of May": "Remember that l’anniversaire de ma mère est le 4 mai",
    ]

    // A recognizer may supply a sentence ending or a different apostrophe.
    private static func wording(_ text: String) -> String {
        var line = text.trimmingCharacters(in: .whitespacesAndNewlines).replacingOccurrences(of: "’", with: "'")
        if line.last == "." || line.last == "?" { line.removeLast() }
        return line.trimmingCharacters(in: .whitespaces)
    }

    // Allow spoken word breaks, but keep signs and numeric separators. In
    // particular, neither 2,30 nor 2-30 is the video timestamp 2:30.
    private static let speechGap = Rule(#"(?<=\p{L})['-](?=\p{L})|,(?=\s)|!$"#)
    private static func key(_ line: String) -> String {
        let folded = line.folding(options: [.diacriticInsensitive, .caseInsensitive], locale: Locale(identifier: "fr_FR"))
        return speechGap.replace(folded, " ").flat
    }

    private struct Alias {
        let command: String
        let question: Bool
        let literal: String?
    }

    private static let aliases: [String: Alias] = {
        var result: [String: Alias] = [:]
        func register(_ phrase: String, for item: Saying) {
            guard let label = french[item.text] else { return }
            let line = wording(phrase)
            let target = targets[item.text]
            result[key(line)] = Alias(command: target ?? (item.free ? item.text : label),
                                      question: label.hasSuffix("?"),
                                      literal: target != nil || !item.free ? line : nil)
        }
        for item in groups.flatMap(\.all) {
            guard let phrase = french[item.text] else { continue }
            register(phrase, for: item)
        }
        let variants: [String: [String]] = [
            "Safari left, Notes right": ["Safari à gauche note à droite"],
            "Search YouTube for lofi": ["Cherche lofi sur YouTube", "Cherche lo fi sur YouTube", "Recherche lo fi sur YouTube", "Sur YouTube cherche lo fi", "Recherche lofi sur YouTube"],
            "Skip ahead 30 seconds": ["Avance de trente secondes"],
            "Jump to 2:30": ["Place la vidéo à 2 minutes 30", "Place la vidéo à 2:30", "Place la vidéo à deux minutes 30"],
            "Set a timer for ten minutes": ["Lance un minuteur de 10 minutes"],
            "Remind me in ten minutes to call mom": ["Rappelle-moi dans 10 minutes d’appeler maman"],
            "Wake me at half past six": ["Réveille-moi à 6h30", "Réveille-moi à 6 h 30"],
            "Remind me every Monday at 6 pm to go to the gym": ["Rappelle-moi tous les lundis à 18h d’aller à la salle de sport"],
            "Every weekday at nine, open my calendar": ["Tous les jours de semaine à 9h ouvre mon calendrier"],
            "Put in Reminders: pay rent on the first": ["Ajoute dans rappel payer le loyer le premier"],
            "Turn the volume to 30": ["Mets le volume à 30", "Mets le volume à trente", "Règle le volume à 30 %", "Règle le volume à 30%", "Règle le volume à 30 pour cent"],
            "Make these small enough to send": ["Réduit la taille de ces fichiers pour que je puisse les envoyer"],
            "Make a PDF out of these pictures": ["Créer un PDF à partir de ces images"],
            "How many words did I write": ["Combien de mots ai-je écrit"],
            "Type my address": ["Tape mon adresse"],
            "Do I need an umbrella tomorrow?": ["Est-ce que j’aurais besoin d’un parapluie demain"],
            "What leaves this Mac?": ["Quelles données quitte ce Mac"],
            "Forget the last ten minutes": ["Oublie les 10 dernières minutes"],
            "What changed since I last looked?": ["Quel changement y a-t-il depuis la dernière fois"],
            "Zip the selected files and call it Trip Photos": ["Créer une archive zip des fichiers sélectionnés appelés Voyage", "Créer une archive zip des fichiers sélectionnés appelée Voyage"],
            "What's on my clipboard?": ["Lis le contenu du presse-papier"],
        ]
        for item in groups.flatMap(\.all) {
            for spoken in variants[item.text] ?? [] { register(spoken, for: item) }
        }
        return result
    }()

    // Only a complete request, never dictation, approvals, or a substring of a longer command.
    public static func resolve(_ text: String, language: Tongue) -> String {
        guard language == .fr, text.count < 200 else { return text }
        let line = wording(text)
        guard let match = aliases[key(line)],
              match.question || !text.contains("?") && !text.contains("？") else { return text }
        // An edited example is the user's own request. Never replace its
        // names or text with the catalogue defaults on a loose match.
        // Recognition often capitalizes only the first word. Preserve edits
        // to the actual spelling, accents and punctuation of literal text.
        func matches(_ example: String) -> Bool {
            line == example || line == example.lowercased() ||
                line == example.prefix(1) + example.dropFirst().lowercased()
        }
        if let literal = match.literal, !matches(literal) {
            // Speech can omit the example's punctuation (Rappelle-moi →
            // Rappelle moi). Don't discard punctuation added by the user.
            let spoken = literal.replacingOccurrences(of: "-", with: " ").replacingOccurrences(of: ", ", with: " ")
            guard matches(spoken) else { return text }
        }
        return match.command
    }
}
