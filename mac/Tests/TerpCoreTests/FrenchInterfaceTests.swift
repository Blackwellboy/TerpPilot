import Foundation
import Testing
@testable import TerpCore

@Test func frenchInterfaceUsesOnlyKnownStatusLines() {
    #expect(GermanText.localize("Listening", language: .fr) == "À l’écoute")
    #expect(GermanText.localize("I heard nothing", language: .fr) == "Je n’ai rien entendu")
    #expect(GermanText.localize("Listening", language: .en) == "Listening")
    #expect(GermanText.localize("Listening", language: .de) == "Ich höre zu")
    #expect(GermanText.localize("Listening to someone", language: .fr) == "Listening to someone")
}

@Test func frenchMicrophoneNoticesUseTheVoiceOfTheDisplayedText() {
    let denied = "Allow the microphone in System Settings, Privacy & Security, then try again."
    let notice = GermanText.speechNotice(denied, language: .fr)
    #expect(notice.voice == .fr)
    #expect(notice.text.contains("Confidentialité et sécurité, puis Microphone"))
    #expect(notice.text.contains("Autorisez TerpPilot"))
    for (reason, expected) in [
        ("No microphone found. Plug one in, then try again.", "Aucun micro détecté"),
        ("The microphone could not be opened.", "Impossible d’activer le micro"),
        ("I stopped hearing you. Try again.", "Je ne vous entends plus"),
        ("macOS couldn't prepare the French speech model. Check your internet connection and start Talk again. You can still type.", "relancez « Parler »"),
        ("The speech server failed. Using Apple speech recognition for now.", "reconnaissance vocale d’Apple")
    ] {
        let copy = GermanText.speechNotice(reason, language: .fr)
        #expect(copy.voice == .fr && copy.text.contains(expected))
    }
    for reason in [denied + " The device changed.", "The input is busy.", "Listening"] {
        let fallback = GermanText.speechNotice(reason, language: .fr)
        #expect(fallback.text == reason && fallback.voice == .en)
    }
    for other in Tongue.allCases where other != .fr {
        let unchanged = GermanText.speechNotice(denied, language: other)
        #expect(unchanged.text == denied && unchanged.voice == .en)
    }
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
        let creation = GermanText.approval(action, caption: nil, guest: nil, language: language, prompt: .creation)
        #expect(creation.display == action && creation.announcement.contains(action))
        #expect(creation.spoken == nil)
        for prompt in [GermanText.Prompt.mcp, .skill] {
            let manual = GermanText.approval(action, caption: nil, guest: nil, language: language, prompt: prompt)
            #expect(manual.display == action && manual.spoken == nil)
            #expect(!manual.announcement.contains("xxx") && !manual.announcement.contains("Listening"))
            #expect(manual.announcement.contains(language == .fr ? "Vérifiez" : "prüfen"))
            #expect(manual.announcement.contains(language == .fr ? "Cliquez sur Oui" : "auf „Ja“ klicken"))
        }
    }
}

@Test func frenchPermissionRecoveryPreservesSystemDecisions() {
    let app = URL(fileURLWithPath: "/Applications/Listening.app")
    for pane in [HandsPane.name(26, 0), HandsPane.name(27, 0), HandsPane.name(27, 3)] {
        for reach in [Trust.Reach.none, .some, .all] {
            for asked in [false, true] {
                let en = HandsPane.Recovery(app, named: "Listening", reach: reach, asked: asked, pane: pane)
                let fr = HandsPane.Recovery(app, named: "Listening", reach: reach, asked: asked, pane: pane, language: .fr)
                #expect(fr.app == en.app && fr.prompt == en.prompt)
                #expect((fr.hint == nil) == (en.hint == nil))
                #expect(fr.label == (en.prompt ? "Autoriser" : "Ouvrir Réglages"))
                if let hint = fr.hint { #expect(hint.contains("rouvrez cette copie")) }
            }
        }
        #expect(HandsPane.help("Listening", bundled: true, .some, pane, language: .fr).contains("Listening"))
        #expect(HandsPane.turnOn("Listening", bundled: false, pane, language: .fr).contains("terminal"))
    }
    #expect(HandsPane.title(HandsPane.name(26, 0), language: .fr) == "Accessibilité")
    #expect(HandsPane.turnOn("Listening", bundled: true, HandsPane.name(27, 3), language: .fr).contains("Ajoutez Listening avec +"))
    for path in ["/Volumes/Image/TerpPilot.app", "/private/AppTranslocation/example/d/TerpPilot.app"] {
        let r = HandsPane.Recovery(URL(fileURLWithPath: path), named: "TerpPilot", reach: .none,
                                   asked: false, readOnly: true, language: .fr)
        #expect(r.label == "Ouvrir Applications" && r.install?.contains("copiez") == true)
        #expect(!r.prompt && r.app == nil && r.hint == nil)
    }
}

@Test func frenchPictureHelpDistinguishesLocalRecognitionFromSharing() {
    for input in [Doctor.WindowInput.apple, .antigravity, .textServer, .images] {
        for enabled in [true, false] {
            let text = input.sharing(pictures: enabled, language: .fr)
            #expect(text.contains("texte"))
            #expect(input.sharing(pictures: enabled, language: .de) == input.sharing(pictures: enabled))
            switch input {
            case .apple: #expect(text.contains("sur ce Mac"))
            case .antigravity: #expect(text.contains("Google"))
            case .textServer: #expect(text.contains("serveur") && !text.contains("Google"))
            case .images: #expect(text.contains(enabled ? "envoyer les captures" : "captures sont désactivées"))
            }
        }
    }
}
