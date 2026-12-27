import Testing
import TerpCore

@Test func frenchInterfaceUsesOnlyKnownStatusLines() {
    #expect(GermanText.localize("Listening", language: .fr) == "À l’écoute")
    #expect(GermanText.localize("I heard nothing", language: .fr) == "Je n’ai rien entendu")
    #expect(GermanText.localize("Listening", language: .en) == "Listening")
    #expect(GermanText.localize("Listening", language: .de) == "Ich höre zu")
    #expect(GermanText.localize("Listening to someone", language: .fr) == "Listening to someone")
}
