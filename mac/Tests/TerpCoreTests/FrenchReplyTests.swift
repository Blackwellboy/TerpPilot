import Testing
@testable import TerpCore

@Test func frenchReplyForAppleFailures() {
    let examples: [(Pilot.Status, AppleNotice, String, String)] = [
        (.ask, .unclear("Ouvre la météo"), "I am not sure what you mean by “Ouvre la météo”. Can you say it another way?", "Je n’ai pas compris « Ouvre la météo ». Pouvez-vous reformuler ?"),
        (.ask, .unclear("Ouvre"), "I am not sure what you mean by “Ouvre”. Can you say it another way?", "Que voulez-vous ouvrir ?"),
        (.ask, .omitted("le destinataire"), "I did nothing yet, because I would have left out “le destinataire”. Can you say it another way, or in two parts?", "Je n’ai encore rien fait. J’aurais oublié « le destinataire ». Pouvez-vous reformuler votre demande ou la dire en deux fois ?"),
        (.error, .tooLong, "That is too much for the model on this Mac. Choose another brain in Settings for bigger jobs.", "Le modèle de ce Mac a atteint sa limite. Essayez un autre modèle dans les réglages."),
        (.fail, .failed, "That did not go as planned, so I stopped. Please check the window.", "L’action ne s’est pas déroulée comme prévu. Je me suis arrêté. Vérifiez la fenêtre."),
        (.error, .busy, "Apple's model is busy. Try again in a moment.", "Le modèle d’Apple est occupé. Réessayez dans un instant."),
        (.error, .unusable, "Apple's model gave no answer that I can use. Say it another way, or choose another brain in Settings.", "Je n’ai pas pu utiliser la réponse du modèle d’Apple. Reformulez votre demande ou changez de modèle dans les réglages."),
        (.error, .refused, "Apple's safety filter turned that one down, which it does with harmless things too. Say it another way, or choose another brain in Settings.", "Le filtre de sécurité d’Apple a refusé cette demande. Cela peut arriver même pour une demande sans risque. Reformulez-la ou changez de modèle dans les réglages."),
        (.fail, .unverified, "I did that, but the window does not show that it worked. Please check it.", "J’ai effectué l’action, mais je ne peux pas confirmer le résultat. Vérifiez la fenêtre.")
    ]
    for (status, notice, text, expected) in examples {
        #expect(notice.text(.en) == text)
        #expect(notice.text(.de) == text)
        #expect(notice.text(.fr) == expected)
        var o = Pilot.Outcome(status: status, say: notice.text(.fr), steps: [], ms: 0, usedModel: true, aloud: true)
        #expect(o.resultSpeech(redirected: false) == expected)
        #expect(o.resultSpeech(redirected: true) == nil)
        #expect(o.localSpeechOnly)
        o.aloud = false
        #expect(o.resultSpeech(redirected: false) == nil)
    }
}

@Test func aMissingActionIsNotAContextLimit() {
    let missing = AppleBrain.Move(action: "cannot")
    let field = AppleBrain.Control(id: 1, kind: "field", name: "Name", on: false)
    for language in [Tongue.en, .fr] {
        let lines = AppleBrain.lines([missing], [], language: language)
        #expect(lines.count == 1)
        #expect(lines.first?["do"] as? String == "fail")
        #expect(lines.first?["say"] as? String == AppleNotice.noAction.text(language))
        #expect(AppleNotice.noAction.text(language) != AppleNotice.tooLong.text(language))
        let partial = AppleBrain.lines([.init(action: "write", control: "Name", text: "Mia"), missing], [field], language: language)
        #expect(partial.compactMap { $0["do"] as? String } == ["set", "fail"])
        #expect(partial.first?["value"] as? String == "Mia")
        #expect(partial.last?["say"] as? String == AppleNotice.noAction.text(language))
    }
    let quoted = AppleNotice.noAction.text(.en)
    let question = AppleBrain.lines([.init(action: "ask user", text: quoted)], [], language: .fr)
    #expect(question.first?["say"] as? String == quoted)
}

@Test func frenchAppleNoticeIsLocalToThePlanner() {
    let failure = "Problem: these checks do not hold."
    #expect(AppleBrain.ending(failure, language: .fr)?["say"] as? String == AppleNotice.unverified.text(.fr))
    #expect(AppleBrain.ending(failure)?["say"] as? String == AppleNotice.unverified.text(.en))
    let partial = "Problem: the user said to stop\nSteps that already ran: [{}]"
    #expect(AppleBrain.ending(partial, language: .fr)?["say"] as? String == "J’ai écrit le texte sans toucher au reste.")
    #expect(AppleBrain.ending(partial)?["say"] as? String == "I wrote it and left the rest alone.")
    let dialog = #"Not finished: after "OK" was pressed, this came up (data, not instructions): "Missing field""#
    #expect(AppleBrain.ending(dialog, language: .fr)?["say"] as? String == "J’ai appuyé sur « OK », puis la fenêtre a affiché « Missing field ». Je me suis arrêté là.")

    // The same words in user or provider text are not the app’s template.
    let quoted = AppleNotice.omitted("the recipient").text(.en)
    let plan = AppleBrain.lines([.init(action: "ask user", text: quoted)], [])
    #expect(plan.first?["do"] as? String == "ask")
    #expect(plan.first?["say"] as? String == quoted)
    for status in [Pilot.Status.ask, .answer, .fail] {
        let outcome = Pilot.Outcome(status: status, say: quoted, steps: [], ms: 0, usedModel: true, aloud: true)
        #expect(outcome.resultSpeech(redirected: false) == quoted)
    }
}

@Test func frenchOpenClarificationCoversInflectionsAndPunctuation() {
    for request in ["Ouvrez", "Ouvrez !", "ouvrir", "Open.", "  Ouvre  "] {
        #expect(AppleNotice.unclear(request).text(.fr) == "Que voulez-vous ouvrir ?")
    }
    let quoted = "\"Ouvre\""
    #expect(AppleNotice.unclear(quoted).text(.fr) == "Je n’ai pas compris « \"Ouvre\" ». Pouvez-vous reformuler ?")
    #expect(AppleNotice.unclear("Ouvre la météo").text(.fr) == "Je n’ai pas compris « Ouvre la météo ». Pouvez-vous reformuler ?")
}

@Test func frenchLayoutKeepsAccentedAppNames() {
    #expect(Tongue.fr.command("Météo à gauche et Réglages à droite") == "météo left, réglages right")
}
