import Testing
@testable import TerpCore

@Test func frenchInterfaceUsesOnlyKnownStatusLines() {
    #expect(GermanText.localize("Listening", language: .fr) == "À l’écoute")
    #expect(GermanText.localize("I heard nothing", language: .fr) == "Je n’ai rien entendu")
    #expect(GermanText.localize("Listening", language: .en) == "Listening")
    #expect(GermanText.localize("Listening", language: .de) == "Ich höre zu")
    #expect(GermanText.localize("Listening to someone", language: .fr) == "Listening to someone")
}

@Test func frenchHomeExamplesUseLocalCommands() {
    for (phrase, command) in [("Ouvre Calculette.", "open Calculator"),
                              ("Cherche « lofi » sur YouTube", "search youtube for lofi"),
                              ("Mets le volume à 30", "volume to 30"),
                              ("Affiche les numéros", "show numbers"),
                              ("Préviens-moi quand ce sera fini.", "tell me when this is done")] {
        #expect(Tongue.fr.parts(phrase) == [command])
    }
    let split = "Safari à gauche, Notes à droite"
    let layout = Tongue.fr.command(split)
    #expect(Reflexes.arrange(Reflexes.plain(layout)) == [.init(name: "safari", way: "left half"), .init(name: "notes", way: "right half")])
    #expect(Tongue.fr.command("Notes a droite et Safari a gauche") == "notes right, safari left")
    for text in ["Écris " + split, "Ne mets pas " + split, "Safari à gauche, Notes à gauche", "Safari à droite, Safari à gauche"] {
        #expect(Tongue.fr.command(text) == text)
    }
    for question in [split + " ?", split + "?", split + "？", "Notes à droite et Safari à gauche ?"] {
        #expect(Tongue.fr.command(question) == question)
        #expect(!Tongue.fr.parts(question).contains { $0.contains(" left") || $0.contains(" right") })
    }
    #expect(Tongue.en.command(split) == split)
}

@Test func frenchPromptsUseCommandsTheRecognizerAccepts() {
    #expect(GermanText.answerHint(language: .fr) == "Dites « oui » ou « non »")
    #expect(GermanText.answerHint(language: .fr, holding: "F6") == "Maintenez F6 appuyé. Dites « oui » ou « non »")
    #expect(Tongue.fr.verdict("oui") == true)
    #expect(Tongue.fr.verdict("non") == false)
    #expect(GermanText.localize("Say “done” to end", language: .fr) == "Dites « terminé » pour finir")
    #expect(Words.endsDictation(Tongue.fr.command("terminé")))
    #expect(!Words.endsDictation(Tongue.fr.command("Le travail est terminé")))
}

@Test func frenchApprovalLeavesTheActionAndGuestVerbatim() async {
    let original = "Listening"
    let approved = await GermanText.ask(original, source: .literal, original: original, language: .fr) { action in
        let card = GermanText.approval(action, caption: GermanText.approvalCaption, guest: "Muted", language: .fr, prompt: .standard)
        #expect(action == original)
        #expect(card.display == "Pour Muted : Listening")
        #expect(card.announcement == "TerpPilot demande : Pour Muted : Listening")
        #expect(card.spoken == "Pour Muted : Listening. Dois-je le faire ?")
        #expect(card.voice == .fr)
        return false
    }
    #expect(!approved)
    let click = GermanText.approval(original, caption: nil, guest: nil, language: .fr, prompt: .click)
    #expect(click.spoken == "Listening. Cliquez sur Oui pour confirmer.")
}

@Test func germanApprovalKeepsItsOwnCaptionAndVoice() {
    let caption = "Senden in Mail: “Listening”"
    let card = GermanText.approval("Send “Listening” in Mail", caption: caption, guest: "Ada", language: .de, prompt: .standard)
    #expect(card.display == "Für Ada: " + caption)
    #expect(card.announcement == "TerpPilot fragt: Für Ada: " + caption)
    #expect(card.spoken == "Für Ada: " + caption + ". Soll ich das tun?")
    #expect(card.voice == .de)
    #expect(GermanText.answerHint(language: .de, holding: "F6") == "F6 gedrückt halten. Sag „Ja“ oder „Nein“")
    #expect(GermanText.localize("Finish dictating before sending.", language: .de) == "Erst das Diktat beenden, dann senden.")
    let plain = GermanText.approval("Listening", caption: caption, guest: nil, language: .en, prompt: .standard)
    #expect(plain.voice == .en && plain.display == "Listening" && plain.spoken == "Listening. Should I?")
}

@Test func longAndManualApprovalsKeepTheirWarnings() {
    let action = String(repeating: "x", count: 320) + "\nListening"
    for language in [Tongue.fr, .de] {
        let card = GermanText.approval(action, caption: nil, guest: nil, language: language, prompt: .standard)
        let more = language == .fr ? "La suite est à l’écran." : "Auf dem Bildschirm steht noch mehr."
        #expect(card.display == action)
        #expect(card.announcement.contains(more) && card.spoken?.contains(more) == true)
        for prompt in [GermanText.Prompt.mcp, .skill] {
            let manual = GermanText.approval(action, caption: nil, guest: nil, language: language, prompt: prompt)
            #expect(manual.display == action && manual.spoken == nil)
            #expect(!manual.announcement.contains("xxx") && !manual.announcement.contains("Listening"))
            #expect(manual.announcement.contains(language == .fr ? "Vérifiez" : "prüfen"))
            #expect(manual.announcement.contains(language == .fr ? "Cliquez sur Oui" : "auf „Ja“ klicken"))
        }
    }
}
