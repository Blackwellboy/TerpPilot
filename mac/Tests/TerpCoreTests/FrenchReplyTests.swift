import Testing
@testable import TerpCore

@Test func frenchReplyForAppleFailures() {
    let examples: [(Pilot.Status, String, String)] = [
        (.ask, "I am not sure what you mean by “Ouvre la météo”. Can you say it another way?", "Je n’ai pas compris « Ouvre la météo ». Pouvez-vous reformuler ?"),
        (.ask, "I am not sure what you mean by “Ouvre”. Can you say it another way?", "Que voulez-vous ouvrir ?"),
        (.error, "That is too much for the model on this Mac. Choose another brain in Settings for bigger jobs.", "Le modèle de ce Mac a atteint sa limite. Essayez un autre modèle dans les réglages."),
        (.fail, "That did not go as planned, so I stopped. Please check the window.", "L’action ne s’est pas déroulée comme prévu. Je me suis arrêté. Vérifiez la fenêtre.")
    ]
    for (status, text, expected) in examples {
        var o = Pilot.Outcome(status: status, say: text, steps: [], ms: 0, usedModel: true, aloud: true)
        #expect(o.localizedReply(.en).say == text)
        let fr = o.localizedReply(.fr)
        #expect(fr.say == expected)
        #expect(fr.resultSpeech(redirected: false) == expected)
        #expect(fr.resultSpeech(redirected: true) == nil)
        #expect(fr.localSpeechOnly)
        o.aloud = false
        #expect(o.localizedReply(.fr).resultSpeech(redirected: false) == nil)
        o.status = .answer
        #expect(o.localizedReply(.fr).say == text)
    }
}
