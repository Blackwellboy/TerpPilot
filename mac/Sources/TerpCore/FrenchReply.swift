import Foundation

/// Only the local Apple planner creates these messages. A model may ask the
/// same question verbatim, so keep its words out of the localization path.
enum AppleNotice: Sendable {
    case unclear(String), omitted(String)
    case noAction, tooLong, failed, busy, unusable, refused, unverified

    func text(_ language: Tongue) -> String {
        let french = language == .fr
        switch self {
        case .unclear(let request):
            let verb = request.trimmingCharacters(in: .whitespacesAndNewlines.union(CharacterSet(charactersIn: ".!?,;:…"))).lowercased()
            if french && ["ouvre", "ouvrez", "ouvrir", "open"].contains(verb) { return "Que voulez-vous ouvrir ?" }
            return french ? "Je n’ai pas compris « \(request) ». Pouvez-vous reformuler ?"
                : "I am not sure what you mean by “\(request)”. Can you say it another way?"
        case .omitted(let part):
            return french ? "Je n’ai encore rien fait. J’aurais oublié « \(part) ». Pouvez-vous reformuler votre demande ou la dire en deux fois ?"
                : "I did nothing yet, because I would have left out “\(part)”. Can you say it another way, or in two parts?"
        case .noAction:
            return french ? "Je n’ai pas trouvé comment faire dans cette fenêtre. Ouvrez l’application concernée ou précisez le bouton ou le champ à utiliser."
                : "I couldn’t find a way to do that in this window. Open the relevant app or name the button or field to use."
        case .tooLong:
            return french ? "Le modèle de ce Mac a atteint sa limite. Essayez un autre modèle dans les réglages."
                : "That is too much for the model on this Mac. Choose another brain in Settings for bigger jobs."
        case .failed:
            return french ? "L’action ne s’est pas déroulée comme prévu. Je me suis arrêté. Vérifiez la fenêtre."
                : "That did not go as planned, so I stopped. Please check the window."
        case .busy:
            return french ? "Le modèle d’Apple est occupé. Réessayez dans un instant."
                : "Apple's model is busy. Try again in a moment."
        case .unusable:
            return french ? "Je n’ai pas pu utiliser la réponse du modèle d’Apple. Reformulez votre demande ou changez de modèle dans les réglages."
                : "Apple's model gave no answer that I can use. Say it another way, or choose another brain in Settings."
        case .refused:
            return french ? "Le filtre de sécurité d’Apple a refusé cette demande. Cela peut arriver même pour une demande sans risque. Reformulez-la ou changez de modèle dans les réglages."
                : "Apple's safety filter turned that one down, which it does with harmless things too. Say it another way, or choose another brain in Settings."
        case .unverified:
            return french ? "J’ai effectué l’action, mais je ne peux pas confirmer le résultat. Vérifiez la fenêtre."
                : "I did that, but the window does not show that it worked. Please check it."
        }
    }
}
