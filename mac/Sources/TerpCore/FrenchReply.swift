extension Pilot.Outcome {
    public func localizedReply(_ language: Tongue) -> Self {
        guard language == .fr, status == .ask || status == .error || status == .fail else { return self }
        // Match only the app's own failure templates, never translate arbitrary model output.
        let reply: String
        switch say {
        case "That is too much for the model on this Mac. Choose another brain in Settings for bigger jobs.":
            reply = "Le modèle de ce Mac a atteint sa limite. Essayez un autre modèle dans les réglages."
        case "That did not go as planned, so I stopped. Please check the window.":
            reply = "L’action ne s’est pas déroulée comme prévu. Je me suis arrêté. Vérifiez la fenêtre."
        case "Apple's model is busy. Try again in a moment.":
            reply = "Le modèle d’Apple est occupé. Réessayez dans un instant."
        case "Apple's model gave no answer that I can use. Say it another way, or choose another brain in Settings.":
            reply = "Je n’ai pas pu utiliser la réponse du modèle d’Apple. Reformulez votre demande ou changez de modèle dans les réglages."
        case "Apple's safety filter turned that one down, which it does with harmless things too. Say it another way, or choose another brain in Settings.":
            reply = "Le filtre de sécurité d’Apple a refusé cette demande. Cela peut arriver même pour une demande sans risque. Reformulez-la ou changez de modèle dans les réglages."
        case "I did that, but the window does not show that it worked. Please check it.":
            reply = "J’ai effectué l’action, mais je ne peux pas confirmer le résultat. Vérifiez la fenêtre."
        default:
            guard status == .ask else { return self }
            let start = "I am not sure what you mean by “", end = "”. Can you say it another way?"
            if say.hasPrefix(start), say.hasSuffix(end) {
                let request = String(say.dropFirst(start.count).dropLast(end.count))
                reply = ["ouvre", "open"].contains(request.lowercased()) ? "Que voulez-vous ouvrir ?" : "Je n’ai pas compris « \(request) ». Pouvez-vous reformuler ?"
            } else if say.hasPrefix("I did nothing yet, because I would have left out “"), say.hasSuffix("”. Can you say it another way, or in two parts?") {
                reply = "Je n’ai encore rien fait. Je risque d’oublier une partie de votre demande. Pouvez-vous la reformuler ou la dire en deux fois ?"
            } else { return self }
        }
        var result = self
        result.say = reply
        if voice == say { result.voice = reply }
        return result
    }
}
