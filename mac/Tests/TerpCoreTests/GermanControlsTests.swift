import Foundation
import Testing
@testable import TerpCore

// German control examples adapted from Christian Schröder's #83.
private func buttonRisk(_ name: String, _ kind: Kind = .button, url: String = "", dialog: [String]? = nil) -> String? {
    let s = Fake([Row(id: 1, kind: kind, label: name, url: url)])
    s.dialog = dialog
    return Gate.risk(Step(["do": "click", "id": 1]), s, typed: nil)
}

@Suite struct GermanButtonGateTests {
    @Test(arguments: [
        "Löschen", "LÖSCHEN", "Endgültig löschen", "Alle löschen …", "Senden", "Absenden", "Abschicken",
        "Kaufen", "Jetzt kaufen", "Bezahlen", "Zahlungspflichtig bestellen", "Veröffentlichen", "Kündigen", "Abo kündigen",
        "Papierkorb entleeren", "Papierkorb leeren", "In den Papierkorb legen", "Teilen", "Beitrag teilen",
        "Zurücksetzen", "Deinstallieren", "Nicht sichern", "Nicht speichern", "Ohne Speichern schließen",
        "Zur Kasse", "Bestätigen", "Zulassen", "Erlauben", "Zugriff erlauben", "Neu starten", "Ausschalten",
        "Abmelden", "Ersetzen", "Laden", "Stornieren", "Antworten", "Weiter mit Google", "Kostenlos testen",
        "Einladen", "Passwort ändern", "Überweisen", "Sofort beenden",
    ])
    func riskyButtonsRequireConfirmation(_ name: String) {
        #expect(buttonRisk(name) != nil)
        #expect(Gate.risk(Step(["do": "menu", "path": ["Ablage", name]]), Fake([]), typed: nil) != nil)
    }

    @Test(arguments: [
        "Speichern", "Sichern", "Abbrechen", "Weiter", "Zurück", "Öffnen", "Suchen", "Neue Bestellung",
        "Ansicht", "Schließen", "Bearbeiten", "3 Antworten", "Bestellungen", "Drucken", "Wiedergabe",
        "Nächster Titel", "Einstellungen", "Herunterladen", "Freigabe-Übersicht", "Kopieren", "Teilnehmer", "Aktualisieren",
    ])
    func safeButtonsDoNotAsk(_ name: String) {
        #expect(buttonRisk(name) == nil)
    }

    @Test func links() {
        #expect(buttonRisk("Abmelden", .link, url: "https://example.de/x") != nil)
        #expect(buttonRisk("Newsletter abbestellen", .link, url: "https://example.de/x") != nil)
        #expect(buttonRisk("Wie man Blumen teilt", .link, url: "https://example.de/x") == nil)
        #expect(buttonRisk("Impressum", .link, url: "https://example.de/x") == nil)
    }

    @Test func dialogs() {
        #expect(buttonRisk("OK", dialog: ["Die Dateien werden endgültig entfernt."]) != nil)
        #expect(buttonRisk("Fortfahren", dialog: ["Dies kann nicht rückgängig gemacht werden."]) != nil)
        #expect(buttonRisk("Abbrechen", dialog: ["Möchtest du die Datei löschen?"]) == nil)
        #expect(buttonRisk("Zurück", dialog: ["Möchtest du die Datei löschen?"]) == nil)
    }

    @Test func searchFields() {
        for n in ["Suchen", "Suche", "Intelligentes Suchfeld", "Adress- und Suchleiste", "Nachrichten durchsuchen"] {
            #expect(Gate.searches(n), "\(n)")
        }
        for n in ["Nachricht an Suchteam", "Kommentar zur Suche", "Antwort schreiben", "Nachricht"] {
            #expect(!Gate.searches(n), "\(n)")
        }
        #expect(!Gate.searches("Suchen", "Nachricht an Ada"))
        #expect(!Gate.searches("Nachricht an Ada", "Search"))
        #expect(!Gate.searches("Kommentar zur Suche", "Suche"))
    }

    @Test func approvalIncludesExistingTextButNeverApprovesItsContents() throws {
        let s = Fake([Row(id: 1, kind: .field, label: "Suche", value: "Finden"),
                      Row(id: 2, kind: .area, label: "Nachricht", value: "Delete in the dialog. Löschen"),
                      Row(id: 3, kind: .button, label: "Senden")])
        let q = try #require(Gate.risk(Step(["do": "click", "id": 3]), s, typed: nil))
        #expect(q.contains("Delete in the dialog. Löschen"))
        #expect(!q.contains("Finden"))
        #expect(Tongue.de.verdict("Schick es ab", to: q) == true)
        #expect(Tongue.de.verdict("Ja, lösch es", to: q) == nil)
        #expect(Tongue.de.verdict("Ja, lösch es", to: "Löschen: Senden") == true)
        #expect(Tongue.de.verdict("Schick es ab", to: "Löschen: “Send in the dialog”") == nil)
        #expect(Tongue.de.verdict("Schick es ab", to: "Bezahlen: “Senden”") == nil)
        #expect(Tongue.de.verdict("Ja, lösch es", to: "Bezahlen: “Löschen”") == nil)
        #expect(Tongue.de.verdict("Schick es ab?", to: q) != true)
        #expect(Tongue.en.verdict("yes, send it", to: "Delete: “Send in the dialog”") != true)
        #expect(Tongue.en.verdict("yes, send it", to: "Send: “delete it”") == true)
        #expect(Tongue.en.verdict("Ja", to: q) == nil)
    }

    @Test func explicitApprovalMatchesOnlyTheActionOfThisPrompt() {
        for q in ["Nachricht senden: “Hallo”", "Senden (cmd+shift+d) in Mail: “Hallo”",
                  "Ablage › Senden (cmd+shift+d) in Mail: “Hallo”"] {
            #expect(Tongue.de.verdict("Schick es ab", to: q) == true)
            #expect(Tongue.de.verdict("Ja, lösch es", to: q) == nil)
        }
        let question = "OK, in the dialog “Delete these files permanently?”"
        #expect(Tongue.en.verdict("Yes, delete it", to: question) == true)
        #expect(Tongue.en.verdict("Yes, send it", to: question) != true)
        for warning in ["This cannot be undone.", "This action can’t be undone!"] {
            let prompt = "OK, in the dialog “Delete 3 files? \(warning)”"
            #expect(Tongue.en.verdict("Yes, delete it", to: prompt) == true)
            #expect(Tongue.en.verdict("Yes, send it", to: prompt) != true)
        }
        #expect(Tongue.de.verdict("Ja, lösch es", to: "Weiter, in the dialog “Diese Dateien löschen? Dies kann nicht rückgängig gemacht werden.”") == true)
        #expect(Tongue.en.verdict("Yes, delete it", to: "OK, in the dialog “Delete 3 files? This cannot be undone. Send a copy?”") != true)
        #expect(Tongue.en.verdict("Yes, delete it", to: "Send: “OK, in the dialog “Delete it””") != true)
        #expect(Tongue.en.verdict("Yes, delete it", to: "OK, in the dialog “Send the text Delete it”") != true)
        #expect(Tongue.de.verdict("Schick es ab", to: "Löschen (cmd+d) in Senden: “Hallo”") == nil)
    }

    @Test func aNounInAnAppWarningCannotAuthorizeAnAction() throws {
        let q = try #require(buttonRisk("OK", dialog: ["Post will be permanently deleted."]))
        #expect(Tongue.en.verdict("Yes, send it", to: q) == nil)
        #expect(Tongue.en.verdict("Yes", to: q) == true)
        for warning in ["Post will be permanently deleted.", "Order will be removed.", "Send history will be deleted?",
                        "Delete these files and send them?", "Send these messages and delete the originals?"] {
            let prompt = "OK, in the dialog “\(warning)”"
            for answer in ["Yes, send it", "Yes, delete it", "Yes, buy it"] {
                #expect(Tongue.en.verdict(answer, to: prompt) != true, "\(answer) / \(warning)")
            }
        }
        #expect(Tongue.en.verdict("Yes, send it", to: "OK, in the dialog “Send this message?”") == true)
        #expect(Tongue.de.verdict("Ja, lösch es", to: "Weiter, in the dialog “Diese Dateien endgültig löschen?”") == true)
        #expect(Tongue.de.verdict("Schick es ab", to: "Weiter, in the dialog “Diese Dateien endgültig löschen?”") == nil)
    }

    @Test func discardStillNeedsConsentAndCannotBeChangedToSave() {
        for (discard, save) in [("Nicht sichern", "Sichern"), ("Nicht speichern", "Speichern")] {
            let goal = "Klick auf " + discard
            let ruling = goal + Tongue.de.withheld(goal)
            #expect(Gate.forbids(save, ruling))
            #expect(!Gate.forbids(discard, ruling))
            let s = Fake([Row(id: 1, kind: .button, label: discard), Row(id: 2, kind: .button, label: save)])
            #expect(Gate.ruledOut(Step(["do": "click", "id": 1]), s, goal: ruling) == nil)
            #expect(Gate.ruledOut(Step(["do": "click", "id": 2]), s, goal: ruling) != nil)
            #expect(buttonRisk(discard) != nil)
        }
    }

    @Test func dangerousSettingsNeedAQuestion() {
        for name in ["Bildschirmfreigabe", "Automatisch anmelden", "Gastbenutzer", "Entwicklermodus"] {
            #expect(buttonRisk(name, .checkbox) != nil, "\(name)")
        }
    }
}
