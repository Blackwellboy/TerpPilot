import Foundation

/// German controls can appear even when the speaker uses another language.
/// Adapted from Christian Schröder's German support in #83.
enum GermanControls {
    /// Risky anywhere on a button label.
    private static let strong = Rule(#"\b(?:loschen|losche|entleeren|leeren|deinstallieren|abschicken|verschicken|zurucksetzen|formatieren|nicht sichern|ohne (?:zu )?(?:sichern|speichern)|anderungen verwerfen|in den papierkorb|kostenpflichtig|zahlungspflichtig|zur kasse|kauf abschließen|kauf abschliessen|gebot abgeben|geld senden|konto schließen|konto schliessen|abo (?:beenden|abschließen|abschliessen|starten)|(?:gratis|kostenlos) testen|probe(?:monat|abo|zeitraum) starten|nochmals? senden|erneut senden|alle zulassen|zulassen|gestatten|zugriff erlauben|passwort (?:andern|zurucksetzen)|(?:weiter|anmelden|fortfahren|registrieren) mit (?:google|apple|facebook|microsoft|github|amazon|linkedin)|mit (?:google|apple|facebook|microsoft|github|amazon|linkedin) (?:anmelden|fortfahren|registrieren)|jetzt aktualisieren|alle aktualisieren|(?:installieren|aktualisieren) und neu ?starten)\b"#, .caseInsensitive)
    /// Risky at the end of a button label (German verb-final phrasing such as "Beitrag teilen", not "3 Antworten von Ada").
    private static let last = Rule(#"^(?!\W*\d+ \w+\W*$)(?:.*\b)?(?:teilen|freigeben|buchen|posten|bestatigen|zustimmen|akzeptieren|annehmen|genehmigen|autorisieren|sperren|blockieren|blockierung aufheben|spenden|abonnieren|ubertragen|neu ?starten|neustart|herunterfahren|ausschalten|einladen|anrufen|beenden|sofort beenden|trennen|verlassen|abbuchen|einzahlen|auszahlen|weiterleiten|antworten|kommentieren|widerrufen|verkaufen|tauschen|verlangern|einlosen|aufladen|reservieren|ausfuhren|vertrauen|zuruckziehen|stornieren|deaktivieren|unterschreiben)\W*$"#, .caseInsensitive)
    /// Risky only when standing alone on a button.
    private static let alone = Rule(#"\W*(?:laden|antwort senden|bestellung|upgrade|zahlen|jetzt zahlen)\W*"#, .caseInsensitive)
    static func risky(_ name: String) -> Bool { let p = Gate.plain(name); return strong.has(p) || last.has(p) || alone.full(p) != nil }
    /// Links that trigger side effects on navigation.
    private static let link = Rule(#"\b(?:loschen|abbestellen|abmelden|ausloggen|jetzt kaufen|kaufen|jetzt bezahlen|bezahlen|zur kasse|bestellen|kundigen|bestatigen|stornieren|deaktivieren|annehmen)\b"#, .caseInsensitive)
    static func riskyLink(_ name: String) -> Bool { link.has(Gate.plain(name)) }

    static let writes = Rule(#"\b(?:nachricht(?:en)?|antwort\w*|kommentar\w*|kommentier\w*|schreib\w*|verfass\w*|beitrag|senden|frag\w*|bildunterschrift)\b"#, .caseInsensitive)
    // Only explicit search controls. A message about search is still a message.
    static let search = Rule(#"\W*(?:suche|suchen|suchfeld|suchleiste|schnellsuche|intelligentes suchfeld|adress- und suchleiste|nachrichten durchsuchen|spotlight-suche)\W*"#, .caseInsensitive)
    static let sends = Rule(#"\b(?:senden|absenden|abschicken|verschicken|posten|veröffentlichen|teilen|antworten|weiterleiten|kommentieren)\b"#, .caseInsensitive)
    static let guards = Rule(#"\b(?:bildschirmfreigabe|dateifreigabe|medienfreigabe|internetfreigabe|druckerfreigabe|entfernte (?:anmeldung|verwaltung|apple[- ]events)|bildschirmfernzugriff|(?:zwei|2)[- ]?(?:faktor|stufen)\w*|gastbenutzer|blockierungsmodus|entwicklermodus|tarnmodus|automatisch anmelden|automatische anmeldung|privates (?:konto|profil))\b|^\W*(?:offentlich|jeder(?:mann)?|alle|jeder mit (?:dem |diesem )?link)\W*$"#, .caseInsensitive)
    static let steps = Rule(#"^\W*(?:ja|weiter|fortfahren|fertig|anwenden|zustimmen|einverstanden|sichern|trotzdem)\b"#, .caseInsensitive)
    static let back = Rule(#"\W*(?:zurück|später|nicht jetzt|hilfe|mehr erfahren)\W*"#, .caseInsensitive)
    static let grave = Rule(#"\b(?:zugriff|erlaub\w*|berechtigung\w*|endgültig|unwiderruflich|dauerhaft|(?:nicht|kann nicht) (?:rückgängig|widerrufen)\w*|gelöscht|installier\w*|ersetz\w*|überschrieben|überschreiben|bezahl\w*|kostenpflichtig\w*|berechnet|abgebucht|abonn\w*|nutzungsbedingungen|neu ?start\w*|zurückgesetzt|zurücksetzen|veröffentlicht|gesendet|übertragen|verloren|abgemeldet|verlängert|beendet|entfernt|firewall)\b"#, .caseInsensitive)

    // A negative instruction against Save still rules out Sichern even
    // when the user explicitly names the separate discard button.
    private static let discard = Rule(#"(?:bitte )?(?:klick(?:e)?|druck(?:e)?|wahl(?:e)?)(?: auf)?(?: (?:den button|die taste|die schaltflache))? (nicht (?:sichern|speichern))(?: bitte)?(?: don't save it)?"#)
    static func requestedDiscard(_ name: String, goal: String) -> Bool {
        let label = Words.joined(name)
        guard label == "nicht sichern" || label == "nicht speichern" else { return false }
        return discard.full(Words.joined(goal))?[1] == label
    }

    // Use the final menu item. A shortcut includes the chord and app name
    // after it. Neither the app nor any message body is an action.
    private static let shortcut = Rule(#" \([\w+⌘⇧⌥⌃-]+\) in .+$"#)
    static func action(_ heading: String) -> String? {
        let label = shortcut.replace(heading, "").components(separatedBy: " › ").last ?? ""
        switch Words.joined(label) {
        case "senden", "absenden", "abschicken", "verschicken", "jetzt senden",
             "nachricht senden", "nachricht abschicken", "e mail senden", "email senden": return "send"
        case "loschen", "endgultig loschen", "entfernen", "datei loschen", "nachricht loschen": return "delete"
        default: return nil
        }
    }
}
