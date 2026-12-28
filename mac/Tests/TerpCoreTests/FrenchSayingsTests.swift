import Testing
@testable import TerpCore

@Suite struct FrenchSayingsTests {
    @Test func aSpokenShortcutCannotOpenASimilarlyNamedAppOrButton() async {
        let screen = Fake([Row(id: 1, kind: .button, label: "Raccourci Lumière du matin")])
        let desktop = Desk(screen)
        desktop.apps.insert("raccourci lumiere du matin")
        let (p, brain) = pilot(desktop, [])
        p.tongue = .fr
        let goal = "Lance mon raccourci Lumière du matin"
        for text in ["Lance mon raccourci", goal, "Lance mon raccourci Lumière-du-matin"] {
            #expect(Tongue.fr.command(text) == text)
            let early = await p.run(text, quick: true)
            #expect(early == nil)
        }
        #expect(screen.did.isEmpty && desktop.did.isEmpty && brain.asked.isEmpty)
        #expect(Sayings.resolve(goal, language: .fr) == "Run my shortcut Lumière du matin")
        #expect(Tongue.fr.command("Lance Safari") == "open Safari")
    }

    @Test(arguments: [
        "Règle le volume à -30 %", "Mets le volume à −30", "Mets le volume à +30",
        "Lance un minuteur de -10 minutes", "Réveille-moi à -6h30",
        "Place la vidéo à 2,30", "Place la vidéo à 2.30", "Place la vidéo à 2-30",
        "Retiens que l’anniversaire de ma mère est le 4-mai",
        "Retiens que l’anniversaire de ma mère est le 4. mai",
        "Retiens que l’anniversaire de ma mère est le 14 mai",
        "Rappelle-moi tous les lundis à -18h d’aller à la salle de sport"
    ])
    func aDifferentNumberOrDateIsNotAnExample(_ request: String) {
        #expect(Sayings.resolve(request, language: .fr) == request)
    }

    @Test(arguments: [
        "Ajoute une note intitulée Projet avec le texte bateau-bleu",
        "Ajoute une note intitulée Projet avec le texte BATEAU BLEU",
        "Ajoute une note intitulée Projet avec le texte bateau, bleu",
        "Ajoute une note intitulée Projet avec le texte bateau bleu!",
        "Crée une archive ZIP des fichiers sélectionnés appelée Voyagé",
        "Lance mon raccourci Lumière-du-matin", "Lance mon raccourci Lumiere du matin",
        "Insère mon-adresse", "Tape mon adresse personnelle",
        "Quand je dis mode-streaming, ouvre Calculette et coupe le son",
        "'Installe VLC'", "N’installe pas VLC", "Installe VLC ?", "Écris Installe VLC"
    ])
    func editsAndQuotedTextStayVerbatim(_ request: String) {
        #expect(Sayings.resolve(request, language: .fr) == request)
    }

    @Test func ordinarySpokenAndTypedFormsStillResolve() {
        for (request, command) in [
            ("  REGLE le volume a 30 % ! ", "Turn the volume to 30"),
            ("Réveille moi à 6 h 30.", "Wake me at half past six"),
            ("Place la vidéo à 2:30.", "Jump to 2:30"),
            ("Sur YouTube cherche lo fi", "Search YouTube for lofi"),
            ("lance mon raccourci lumière du matin.", "Run my shortcut Lumière du matin"),
            ("Lance mon raccourci lumière du matin.", "Run my shortcut Lumière du matin"),
            ("Rappelle-moi dans 10 minutes d'appeler maman.", "Remind me in ten minutes to appeler maman"),
            ("Rappelle moi dans 10 minutes d'appeler maman.", "Remind me in ten minutes to appeler maman"),
            ("Quand je dis mode streaming ouvre Calculette et coupe le son", "When I say mode streaming, open Calculator and mute the sound"),
            ("Retiens que l'anniversaire de ma mère est le 4 mai.", "Remember that l’anniversaire de ma mère est le 4 mai")
        ] {
            #expect(Sayings.resolve(request, language: .fr) == command)
            #expect(Sayings.resolve(request, language: .en) == request)
        }
    }

    @Test func orderExamplePreservesLocalizedContents() {
        let request = "Ajoute une commande pour Ada, deux engrenages en laiton, priorité haute"
        let command = "Add an order for Ada, deux engrenages en laiton, priorité haute"
        #expect(Sayings.resolve(request, language: .fr) == command)
        #expect(Sayings.resolve("Ajoute une commande pour Ada deux engrenages en laiton priorité haute", language: .fr) == command)
        #expect(Sayings.resolve(request, language: .en) == request)
    }
}
