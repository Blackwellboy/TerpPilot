import Testing
@testable import TerpCore

@Suite struct GermanLocalizationTests {
    @Test func englishPassthrough() {
        #expect(GermanText.localize("Listening", language: .en) == "Listening")
        #expect(GermanText.localize("Listening", language: .de) == "Ich höre zu")
        #expect(GermanText.localize("Pressed Senden", language: .de) == "Pressed Senden")
        for t in Tongue.allCases where t != .de {
            #expect(GermanText.question("Quit Mail (cmd+q)", language: t) == "Quit Mail (cmd+q)")
            #expect(GermanText.caption("Shut down this Mac", source: .generated, repeated: true, language: t) == nil)
        }
    }

    private func preview(_ step: Step, _ s: Fake) -> (original: String?, shown: String?) {
        var source: GermanText.Source = .literal
        let raw = Gate.risk(step, s, typed: nil, present: { source = $0 })
        return (raw, raw.flatMap { GermanText.caption($0, source: source, repeated: false, language: .de) })
    }

    @Test func messageAndDestinationCanBothContainClosingQuotes() {
        let step = Step(["do": "key", "keys": "return"])
        let field = "Meet at “Central” in Berlin"
        for (label, value, destination) in [
            ("", field, field),
            ("Inbox “Support” in Berlin", "Zeile 1\nZeile $1 “x” in y", "Inbox “Support” in Berlin")
        ] {
            let s = Fake([Row(id: 1, kind: .field, label: label, value: value)])
            s.at = 1
            let result = preview(step, s)
            #expect(result.original == "Send “\(value.flat)” in \(destination)")
            #expect(result.shown == "Senden in \(destination): “\(value.flat)”")
        }
    }

    @Test func approvalQuestionsPreserveLiterals() {
        let s = Fake([])
        s.app = "Mail"
        #expect(preview(Step(["do": "key", "keys": "cmd+q"]), s).shown == "Mail beenden (cmd+q)")
        s.bundle = "com.apple.Terminal"
        s.app = "Terminal “local” in Berlin"
        let result = preview(Step(["do": "type", "text": "A $2 \\ $1"]), s)
        #expect(result.shown == "Tippen in Terminal “local” in Berlin: “A $2 \\ $1”")
        #expect(GermanText.question("Send “a” in b") == "Send “a” in b")
        #expect(GermanText.question("Löschen: Rechnung") == "Löschen: Rechnung")
        let command = "printf 'Hallo $1'\necho \"$HOME\"\n\(Gate.printed)"
        let raw = "Run this command:\n\(command)\n\(Gate.printed)"
        #expect(GermanText.question(raw) == "Diesen Befehl ausführen:\n\(command)\n(Die Ausgabe geht an dein Modell.)")
        #expect(GermanText.question(raw + "\n") == raw + "\n")
    }

    @Test func untrustedLabelsAndUnseenContent() {
        let label = "Shut down this Mac"
        #expect(GermanText.caption(label, source: .literal, repeated: false, language: .de) == nil)
        #expect(GermanText.caption(label, source: .generated, repeated: false, language: .de) == "Diesen Mac ausschalten")
        let text = "Senden: “Hallo”\n(I could not read all of this window)"
        #expect(GermanText.caption(text, source: .literal, repeated: false, language: .de) == nil)
        let s = Fake([Row(id: 1, kind: .button, label: "Senden"), Row(id: 2, kind: .field, label: "Text", value: "Hallo")])
        s.partial = true
        let result = preview(Step(["do": "click", "id": 1]), s)
        #expect(result.original == text)
        #expect(result.shown == "Senden: “Hallo”\n(Ich konnte nicht das ganze Fenster lesen)")
    }

    @Test func aRepeatStillAsksInFullAndDenialWins() async {
        let original = "Quit Mail (cmd+q)"
        var seen = [String]()
        let yes = await GermanText.ask(original, source: .quit("Mail", keys: "cmd+q"), original: Slips.again(original, [original]), language: .de) { question in
            seen.append(question)
            #expect(GermanText.approvalCaption == "Das wurde vor deiner Korrektur schon einmal ausgeführt. Mail beenden (cmd+q)")
            let other = await GermanText.ask("Delete", source: .literal, original: "Delete", language: .en) { text in
                #expect(GermanText.approvalCaption == nil)
                return text == "Delete"
            }
            #expect(other)
            #expect(GermanText.approvalCaption?.hasSuffix("Mail beenden (cmd+q)") == true)
            return false
        }
        #expect(!yes)
        #expect(seen == [Slips.again(original, [original])])
        #expect(GermanText.approvalCaption == nil)
    }
}
