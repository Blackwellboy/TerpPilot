import Foundation

/// Additional German shortcuts for reflexes and offline knacks.
///
/// Kept outside `TongueTable.de.does` so the shared per-language table stays aligned across tongues
/// while giving German speakers instant local handling for macOS, browser, media, lists, weather and quick questions.
enum GermanCommands {
    private static let tidyQuote = Rule(#"[„“”«»]"#)
    private static let stripPunct = Rule(#"[^\p{L}\p{N}' ]+"#)
    private static let politeHead = Rule(
        #"^\s*(?:(?:hey|hi|hallo|ok|okay|terp ?pilot|terp|bitte|mal|kurz|eben|jetzt|also|und|dann|danke|kannst du(?: mir)?|k[oö]nntest du(?: mir)?|k[oö]nnen sie(?: mir)?|w[uü]rdest du(?: mir)?|magst du(?: mir)?|darfst du(?: mir)?|sag mir(?: mal| bitte)?|ich m[oö]chte(?: gerne?)?|ich will)\b[\s,.:!?]*)+"#,
        .caseInsensitive
    )
    private static let politeTail = Rule(
        #"(?:[\s,.:!?]+\b(?:bitte|danke|mal|kurz|eben|jetzt|gerade|heute|f[uü]r mich|terp ?pilot|terp|ok|okay)\b)*[\s.!?]*$"#,
        .caseInsensitive
    )
    private static let politeWeatherTail = Rule(
        #"(?:[\s,.:!?]+\b(?:bitte|danke|mal|kurz|eben|f[uü]r mich|terp ?pilot|terp|ok|okay)\b)*[\s.!?]*$"#,
        .caseInsensitive
    )
    private static let negative = Rule(#"\b(?:nicht|nichts|kein|keine|keinen|keinem|keiner|nie|niemals|weder|ohne|stopp?|halt|abbrechen|vergiss)\b"#)

    /// Fold diacritics and `ß -> ss` uniformly so all pattern tables stay pure ASCII.
    static func fold(_ text: String) -> String {
        text.folding(options: [.caseInsensitive, .diacriticInsensitive, .widthInsensitive], locale: nil)
            .lowercased()
            .replacingOccurrences(of: "ß", with: "ss")
            .replacingOccurrences(of: "’", with: "'")
    }

    /// Specific German reflexes that must beat generic `open {x}` in `TongueTable.de`.
    static func priorityCommand(_ raw: String) -> String? {
        let core = stripPolite(tidyQuote.replace(raw.trimmingCharacters(in: .whitespacesAndNewlines).replacingOccurrences(of: "’", with: "'"), "\""))
        let plain = plainWords(core)
        if chromeNewTab.full(plain) != nil { return "open a new Chrome tab" }
        return nil
    }

    static func plainWords(_ text: String) -> String {
        stripPunct.replace(fold(text), " ").split(separator: " ").joined(separator: " ")
    }

    static func command(_ raw: String) -> String? {
        let trimmed = raw.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !trimmed.isEmpty, trimmed.count <= 220 else { return nil }
        if GermanStart.fragment(trimmed) { return nil }

        let normalized = tidyQuote.replace(trimmed.replacingOccurrences(of: "’", with: "'"), "\"")
        let core = stripPolite(normalized)
        guard !core.isEmpty else { return nil }
        let plain = plainWords(core)
        guard !plain.isEmpty else { return nil }

        if let hit = specialWithNegation(core, plain) { return hit }
        if negative.has(plain) { return nil }

        if let hit = reflex(core, plain) { return hit }
        if let hit = quick(core, plain) { return hit }
        return weather(core, plain)
            ?? health(plain)
            ?? speakers(core, plain)
            ?? lists(core, plain)
            ?? calendar(plain)
            ?? agenda(plain)
            ?? music(core, plain)
    }

    private static func stripPolite(_ text: String) -> String {
        var s = politeHead.replace(text, "")
        let keepTime = Rule(#"\b(?:wetter|kalender|termine|termin|tag|datum|heute|morgen|gestern|jetzt|gerade|uhrzeit)\b"#, .caseInsensitive).has(s)
        s = (keepTime ? politeWeatherTail : politeTail).replace(s, "")
        return s.trimmingCharacters(in: CharacterSet(charactersIn: " .!?"))
    }

    private static func orig(_ sub: String, in source: String) -> String {
        Words.original(sub, in: source).trimmingCharacters(in: CharacterSet(charactersIn: " .,!?;:\"„“”"))
    }

    /// Preserve internal commas/punctuation from `source` (e.g., list items "Milch, Eier und Brot").
    private static func origSpan(_ sub: String, in source: String) -> String {
        let want = Words.clean(sub)
        guard !want.isEmpty else { return orig(sub, in: source) }
        let words = source.split(whereSeparator: \.isWhitespace)
        guard words.count >= want.count else { return orig(sub, in: source) }
        for i in (0...(words.count - want.count)).reversed() where Words.clean(words[i..<(i + want.count)].joined(separator: " ")) == want {
            return String(source[words[i].startIndex..<words[i + want.count - 1].endIndex])
                .trimmingCharacters(in: CharacterSet(charactersIn: " .,!?;:\"„“”"))
        }
        return orig(sub, in: source)
    }

    private static func stripArticle(_ s: String) -> String {
        Rule(#"^(?:der|die|das|den|dem|ein|eine|einen|einem|mein|meine|meinen|meinem|dieses|diese|diesen|diesem) "#).replace(s, "")
    }

    private static func germanNum(_ word: String) -> Int? {
        let clean = plainWords(word)
        if let v = Int(clean) { return v }
        let extra = ["ein": 1, "eine": 1, "einen": 1, "einem": 1, "einer": 1, "dreissig": 30]
        if let v = extra[clean] { return v }
        for (k, v) in TongueTable.de.numbers where plainWords(k) == clean { return v }
        return nil
    }

    // MARK: - Explicit privacy / forget forms containing negation words

    private static let neverLook = Rule(#"^(?:schau|schaue|guck|gucke|sieh|siehste) (?:nie|niemals) (?:in|auf|nach) (.+?)(?: rein)?$|^bleib(?:e)? aus (.+?) raus$"#)
    private static let forgetTown = Rule(#"^vergiss (?:meinen |den )?(?:wohnort|ort|meine stadt)$"#)
    private static let notPrivate = Rule(#"^(.+?) ist nicht (?:mehr )?privat$"#)
    private static let lightOff = Rule(#"^(?:hellmodus|light mode) (?:aus|ausschalten|deaktivieren)$"#)
    private static let darkOff = Rule(#"^(?:dunkelmodus|dark mode) (?:aus|ausschalten|deaktivieren)$"#)

    private static func specialWithNegation(_ core: String, _ plain: String) -> String? {
        if let m = neverLook.full(plain), let rawTarget = m[1] ?? m[2] {
            let cleanTarget = stripArticle(rawTarget)
            guard !cleanTarget.isEmpty, cleanTarget.split(separator: " ").count <= 4 else { return nil }
            return "never look at \(orig(cleanTarget, in: core))"
        }
        if forgetTown.full(plain) != nil { return "forget my town" }
        if let m = notPrivate.full(plain), let rawTarget = m[1] {
            let cleanTarget = stripArticle(rawTarget)
            guard !cleanTarget.isEmpty, cleanTarget.split(separator: " ").count <= 4 else { return nil }
            return "\(orig(cleanTarget, in: core)) is not private"
        }
        if lightOff.full(plain) != nil { return "dark mode" }
        if darkOff.full(plain) != nil { return "light mode" }
        return nil
    }

    // MARK: - Reflexes (window layout, modes, video, read aloud, voice speed, Chrome tab, seek, mark, memory)

    private static let leftSide = "(?:links|die linke seite|die linke halfte|linke seite|linke halfte)"
    private static let rightSide = "(?:rechts|die rechte seite|die rechte halfte|rechte seite|rechte halfte)"
    private static let arrangePair = Rule("^(?:mach|mache|leg|lege|stell|stelle|setz|setze|schieb|schiebe|verschieb|verschiebe|zeig|zeige) (.+?) (?:nach |auf )?\(leftSide) und (.+?) (?:nach |auf )?\(rightSide)$")
    private static let arrangeRightFirst = Rule("^(?:mach|mache|leg|lege|stell|stelle|setz|setze|schieb|schiebe|verschieb|verschiebe|zeig|zeige) (.+?) (?:nach |auf )?\(rightSide) und (.+?) (?:nach |auf )?\(leftSide)$")
    private static let arrangeBeside = Rule("^(?:(?:mach|mache|leg|lege|stell|stelle|zeig|zeige|offne) )?(.+?) und (.+?) nebeneinander$")
    private static let arrangeOne = Rule("^(?:mach|mache|schieb|schiebe|verschieb|verschiebe|leg|lege|stell|stelle|setz|setze) (.+?) (?:nach |auf )?(\(leftSide)|\(rightSide))$")

    private static let darkOn = Rule(#"^(?:(?:dunkelmodus|dark mode)(?: (?:an|ein|einschalten|aktivieren))?|(?:schalt|schalte|mach|mache|stell|stelle|aktiviere) (?:den )?(?:dunkelmodus|dark mode)(?: an| ein)?)$"#)
    private static let lightOn = Rule(#"^(?:(?:hellmodus|light mode)(?: (?:an|ein|einschalten|aktivieren))?|(?:schalt|schalte|mach|mache|stell|stelle|aktiviere) (?:den )?(?:hellmodus|light mode)(?: an| ein)?)$"#)

    private static let skipAd = Rule(#"^(?:(?:uberspring|uberspringe) (?:die )?(?:werbung|anzeige)|(?:werbung|anzeige) uberspringen)$"#)
    private static let filmBy = Rule(#"^(?:spul|spule|spring|springe|geh|gehe) (\d+|\w+) (sekunde|sekunden|minute|minuten) (vor|vorwarts|zuruck|ruckwarts)$|^(\d+|\w+) (sekunde|sekunden|minute|minuten) (vorspulen|vorwarts|zuruckspulen|ruckwarts)$|^(vorspulen|zuruckspulen) (\d+|\w+) (sekunde|sekunden|minute|minuten)$"#)
    private static let filmFast = Rule(#"^(vorspulen|zuruckspulen)$"#)
    private static let filmRestart = Rule(#"^(?:(?:spiel|spiele|fang|fange) (?:das video )?von vorne(?: an)?|(?:das )?video neu starten|von vorne(?: anfangen)?)$"#)

    private static let readAloud = Rule(#"^(?:lies|lese) (?:mir )?(?:das|dies|die auswahl|den markierten text|was ich markiert habe) vor$"#)
    private static let voiceFaster = Rule(#"^(?:sprich|red|rede|lies) (?:etwas |ein bisschen |viel )?schneller$"#)
    private static let voiceSlower = Rule(#"^(?:sprich|red|rede|lies) (?:etwas |ein bisschen |viel )?langsamer$"#)
    private static let voiceNormal = Rule(#"^(?:(?:sprich|red|rede) (?:wieder )?normal|normale (?:geschwindigkeit|sprechgeschwindigkeit))$"#)

    private static let chromeNewTab = Rule(#"^(?:(?:offne|mach|mache) (?:einen )?)?(?:neuen|neuer) (?:google )?chrome tab$|^(?:offne|mach|mache) (?:einen )?neuen tab (?:in|im|auf) (?:google )?chrome$"#)
    private static let nextMatch = Rule(#"^(?:nachster|nachstes) (?:treffer|ergebnis)|weitersuchen$"#)
    private static let seekOnPage = Rule(#"^(?:such|suche|find|finde) (?:auf (?:der|dieser) seite |in (?:dieser|der) seite )?(?:nach )?(.+?) auf (?:der|dieser) seite$|^(?:such|suche|find|finde) auf (?:der|dieser) seite (?:nach )?(.+)$"#)
    private static let markWhere = Rule(#"^zeig(?:e)? (?:mir )?wo (.+?) ist$|^(?:markier|markiere) (.+)$"#)

    private static let rememberThat = Rule(#"^(?:merk|merke) dir[,]? dass (.+)$"#)
    private static let isPrivateWin = Rule(#"^(?:dieses|das) fenster ist privat$"#)
    private static let isPrivateApp = Rule(#"^(?:diese|die) app ist privat$"#)
    private static let whatPrivate = Rule(#"^was (?:ist|haltst du|bleibt) privat$"#)

    private static func reflex(_ core: String, _ plain: String) -> String? {
        if let m = arrangePair.full(plain), let a = m[1], let b = m[2] {
            return "put \(winName(a, core)) on the left and \(winName(b, core)) on the right"
        }
        if let m = arrangeRightFirst.full(plain), let a = m[1], let b = m[2] {
            return "put \(winName(a, core)) on the right and \(winName(b, core)) on the left"
        }
        if let m = arrangeBeside.full(plain), let a = m[1], let b = m[2] {
            return "put \(winName(a, core)) and \(winName(b, core)) side by side"
        }
        if let m = arrangeOne.full(plain), let a = m[1], let side = m[2] {
            let dir = side.contains("links") || side.contains("linke") ? "left" : "right"
            return "put \(winName(a, core)) on the \(dir) half"
        }
        if darkOn.full(plain) != nil { return "dark mode" }
        if lightOn.full(plain) != nil { return "light mode" }
        if skipAd.full(plain) != nil { return "skip the ad" }
        if filmRestart.full(plain) != nil { return "start it over" }
        if let m = filmFast.full(plain), let dir = m[1] {
            return dir == "vorspulen" ? "fast forward" : "rewind"
        }
        if let m = filmBy.full(plain) {
            let rawNum = m[1] ?? m[4] ?? m[8], rawUnit = m[2] ?? m[5] ?? m[9], rawDir = m[3] ?? m[6] ?? m[7]
            if let num = rawNum.flatMap(germanNum), let unit = rawUnit, let dir = rawDir {
                let enUnit = unit.hasPrefix("min") ? "minutes" : "seconds"
                return dir.hasPrefix("vor") ? "skip ahead \(num) \(enUnit)" : "rewind \(num) \(enUnit)"
            }
        }
        if readAloud.full(plain) != nil { return "read this aloud" }
        if voiceFaster.full(plain) != nil { return "speak faster" }
        if voiceSlower.full(plain) != nil { return "speak slower" }
        if voiceNormal.full(plain) != nil { return "speak normally" }
        if chromeNewTab.full(plain) != nil { return "open a new Chrome tab" }
        if nextMatch.full(plain) != nil { return "next match" }
        if let m = seekOnPage.full(plain), let target = m[1] ?? m[2] {
            let words = orig(target, in: core)
            if !words.isEmpty { return "find \(words) on this page" }
        }
        if let m = markWhere.full(plain) {
            if let target = m[1] { return "where is \(orig(stripArticle(target), in: core))" }
            if let target = m[2] { return "mark \(orig(stripArticle(target), in: core))" }
        }
        if !core.contains("?"), let m = rememberThat.full(plain), let note = m[1], !note.trimmingCharacters(in: .whitespaces).isEmpty {
            return "remember that \(orig(note, in: core))"
        }
        if isPrivateWin.full(plain) != nil { return "this window is private" }
        if isPrivateApp.full(plain) != nil { return "this app is private" }
        if whatPrivate.full(plain) != nil { return "what is private" }
        return nil
    }

    private static func winName(_ raw: String, _ core: String) -> String {
        let s = stripArticle(raw)
        if ["dieses fenster", "das fenster", "fenster"].contains(s) || ["dieses fenster", "das fenster"].contains(raw) { return "this window" }
        return orig(s, in: core)
    }

    // MARK: - QuickKnack (clock, date, calendar week, countdown, coin/dice/random, arithmetic, units, spelling)

    private static let deWeekdays: [String: String] = [
        "montag": "monday", "dienstag": "tuesday", "mittwoch": "wednesday", "donnerstag": "thursday",
        "freitag": "friday", "samstag": "saturday", "sonnabend": "saturday", "sonntag": "sunday",
    ]
    private static let deMonths: [String: String] = [
        "januar": "january", "februar": "february", "marz": "march", "april": "april",
        "mai": "may", "juni": "june", "juli": "july", "august": "august",
        "september": "september", "oktober": "october", "november": "november", "dezember": "december",
    ]
    private static let deFeasts: [String: String] = [
        "weihnachten": "christmas", "heiligabend": "christmas eve", "heilig abend": "christmas eve",
        "silvester": "new year's eve", "neujahr": "new year's day", "valentinstag": "valentine's day",
        "halloween": "halloween",
    ]

    private static let qTimeHere = Rule(#"^(?:wie spat|wieviel uhr|wie viel uhr) (?:ist es|haben wir)(?: (?:gerade|jetzt|aktuell))?$|^was ist die uhrzeit$|^wie ist die uhrzeit$"#)
    private static let qTimeThere = Rule(#"^(?:wie spat|wieviel uhr|wie viel uhr) (?:ist es|haben wir)(?: (?:gerade|jetzt|aktuell))? in (.+)$|^was ist die uhrzeit in (.+)$"#)
    private static let qDate = Rule(#"^(?:welcher tag ist|was fur ein tag ist|welches datum (?:ist|haben wir)|wie ist das datum)(?: (heute|morgen|gestern))?$|^welcher wochentag ist(?: (heute|morgen|gestern))?$|^was war gestern fur ein tag$"#)
    private static let qDayOn = Rule(#"^welches datum (?:hat|ist)(?: am| der| nachsten| kommenden)? (montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonnabend|sonntag)$"#)
    private static let qWeek = Rule(#"^welche (?:kalenderwoche|woche)(?: (?:ist|haben wir))?(?: (?:gerade|aktuell|jetzt|heute))?$|^welche kw haben wir$"#)
    private static let qYear = Rule(#"^welches jahr (?:ist|haben wir)(?: (?:gerade|aktuell|jetzt))?$"#)
    private static let qMonth = Rule(#"^welcher monat (?:ist|haben wir)(?: (?:gerade|aktuell|jetzt))?$"#)
    private static let qCountdown = Rule(#"^wie viele (?:tage|wochen) (?:sind es )?(?:noch )?bis (?:zu |zum |zur )?(.+)$|^wie lange (?:ist es |dauert es )?(?:noch )?bis (?:zu |zum |zur )?(.+)$"#)
    private static let qCoin = Rule(#"^(?:wirf|werfe) (?:mir )?(?:eine|ne) munze$|^wirf munze$|^kopf oder zahl$"#)
    private static let qDice = Rule(#"^wurf(?:el|ele|eln|le)(?: mal)?(?: (ein|eine|einen|\d+|\w+) )?(?:(\d{1,3}) ?seitigen )?(?:wurfel)$|^wurfle$"#)
    private static let qRandom = Rule(#"^(?:(?:nenn|nenne|gib|sag|sage) (?:mir )?(?:eine )?)?(?:zufallszahl|zufallige zahl) zwischen (.+?) und (.+)$"#)
    private static let qSpell = Rule(#"^(?:buchstabier|buchstabiere) (?:mir )?(?:das wort )?(\p{L}{2,30})$|^wie schreibt man (\p{L}{2,30})$"#)
    private static let qCalcCore = Rule(#"^(?:was ist|was sind|wie viel ist|wieviel ist|wie viel sind|wieviel sind|rechne|berechne)(?: denn)? (.+?)(?: um)?$"#, .caseInsensitive)

    private static func quick(_ core: String, _ plain: String) -> String? {
        if qTimeHere.full(plain) != nil { return "what time is it" }
        if let m = qTimeThere.full(plain), let place = m[1] ?? m[2] {
            let cleanPlace = stripArticle(place)
            if cleanPlace.split(separator: " ").count <= 4 { return "what time is it in \(orig(cleanPlace, in: core))" }
        }
        if plain == "was war gestern fur ein tag" { return "what day was yesterday" }
        if let m = qDate.full(plain) {
            switch m[1] ?? m[2] {
            case "morgen": return "what's tomorrow's date"
            case "gestern": return "what day was yesterday"
            default: return plain.contains("datum") ? "what's the date" : "what day is it today"
            }
        }
        if let m = qDayOn.full(plain), let wd = m[1].flatMap({ deWeekdays[$0] }) { return "what's the date on \(wd)" }
        if qWeek.full(plain) != nil { return "what week is it" }
        if qYear.full(plain) != nil { return "what year is it" }
        if qMonth.full(plain) != nil { return "what month is it" }
        if let m = qCountdown.full(plain), let rawTarget = m[1] ?? m[2], let enTarget = translateDateTarget(rawTarget) {
            return plain.contains("wochen") ? "how many weeks until \(enTarget)" : "how many days until \(enTarget)"
        }
        if qCoin.full(plain) != nil { return "flip a coin" }
        if plain == "wurfle" || plain == "wurfele" { return "roll a die" }
        if let m = qDice.full(plain) {
            let n = m[1].flatMap(germanNum) ?? 1
            if let sides = m[2], n == 1 { return "roll a \(sides) sided die" }
            return n == 1 ? "roll a die" : "roll \(n) dice"
        }
        if let m = qRandom.full(plain), let rawA = m[1], let rawB = m[2], let a = germanNum(rawA), let b = germanNum(rawB) {
            return "pick a random number between \(a) and \(b)"
        }
        if let m = qSpell.full(plain), let word = m[1] ?? m[2] {
            return "spell \(orig(word, in: core))"
        }
        // Keep signs and punctuation from `core` for arithmetic & unit conversions.
        let foldedCore = fold(core)
        let expr = qCalcCore.full(foldedCore)?[1] ?? foldedCore
        if let conv = translateUnits(expr) { return conv }
        if let sum = translateSum(expr) { return sum }
        return nil
    }

    private static func translateDateTarget(_ raw: String) -> String? {
        let clean = stripArticle(raw)
        if let feast = deFeasts[clean] { return feast }
        if let wd = deWeekdays[clean] { return wd }
        let words = clean.split(separator: " ").map(String.init)
        if words.count >= 2, let day = Int(words[0].replacingOccurrences(of: "ten", with: "")), (1...31).contains(day), let month = deMonths[words[1]] {
            if words.count == 2 { return "\(month) \(day)" }
            if words.count == 3, let y = Int(words[2]), (1900...2999).contains(y) { return "\(month) \(day) \(y)" }
        }
        return nil
    }

    private static let deUnits: [String: String] = [
        "mg": "mg", "milligramm": "milligrams", "g": "g", "gramm": "grams",
        "kg": "kg", "kilo": "kilos", "kilogramm": "kilograms",
        "t": "metric ton", "tonne": "metric ton", "tonnen": "metric tons",
        "unze": "ounce", "unzen": "ounces", "pfund": "pounds",
        "mm": "mm", "millimeter": "millimeters", "cm": "cm", "zentimeter": "centimeters",
        "m": "meter", "meter": "meters", "metern": "meters", "km": "km", "kilometer": "kilometers", "kilometern": "kilometers",
        "zoll": "inches", "inch": "inches", "fuss": "feet", "meile": "mile", "meilen": "miles",
        "ml": "ml", "milliliter": "milliliters", "l": "liter", "liter": "liters",
        "gallone": "gallon", "gallonen": "gallons",
        "kmh": "kmh", "mph": "mph", "knoten": "knots",
        "sekunde": "second", "sekunden": "seconds", "minute": "minute", "minuten": "minutes",
        "stunde": "hour", "stunden": "hours", "tag": "day", "tage": "days", "tagen": "days", "woche": "week", "wochen": "weeks",
        "quadratmeter": "square meters", "hektar": "hectares",
        "celsius": "celsius", "grad celsius": "degrees celsius", "grad": "degrees", "c": "c",
        "fahrenheit": "fahrenheit", "grad fahrenheit": "degrees fahrenheit", "f": "f", "kelvin": "kelvin",
    ]
    private static let unitPattern = Rule(#"^([-−]?\s*(?:\d+(?:[.,]\d+)?|\p{L}+))\s*(grad celsius|grad fahrenheit|\p{L}+)\s+(?:in|zu|auf)\s+(grad celsius|grad fahrenheit|\p{L}+)$"#)
    private static let howManyUnit = Rule(#"^wie viele (\p{L}+) (?:sind(?: in)?|hat|passen in|stecken in) (\d+(?:[.,]\d+)?|\p{L}+) (\p{L}+)$"#)

    private static func translateUnits(_ expr: String) -> String? {
        let norm = expr.replacingOccurrences(of: "°c", with: " grad celsius")
            .replacingOccurrences(of: "°f", with: " grad fahrenheit")
            .replacingOccurrences(of: "°", with: " grad ")
            .replacingOccurrences(of: "km/h", with: " kmh ")
            .flat
        if let m = unitPattern.full(norm), let rawNum = m[1], let u1 = m[2].flatMap({ deUnits[$0] }), let u2 = m[3].flatMap({ deUnits[$0] }) {
            if let numStr = normalizeCalcNumber(rawNum) { return "convert \(numStr) \(u1) to \(u2)" }
        }
        if let m = howManyUnit.full(norm), let uTo = m[1].flatMap({ deUnits[$0] }),
           let quantity = m[2].flatMap(normalizeCalcNumber), let uFrom = m[3].flatMap({ deUnits[$0] }) {
            return "how many \(uTo) in \(quantity) \(uFrom)"
        }
        return nil
    }

    private static let calcToken = Rule(#"^[\d.,+\-−*/÷×x%\s()]+$"#)
    private static func translateSum(_ expr: String) -> String? {
        let hasOperator = expr.contains(where: { "+-−*/÷×%".contains($0) }) ||
            Rule(#"\b(?:plus|minus|mal|geteilt durch|durch|prozent|halfte von|quadratwurzel aus|wurzel aus|zum quadrat|hoch)\b"#).has(expr)
        guard hasOperator, !expr.hasSuffix("halfte von") else { return nil }
        var s = " " + expr + " "
        s = s.replacingOccurrences(of: " quadratwurzel aus ", with: " square root of ")
            .replacingOccurrences(of: " wurzel aus ", with: " square root of ")
            .replacingOccurrences(of: " die square root of ", with: " the square root of ")
            .replacingOccurrences(of: " prozent von ", with: " percent of ")
            .replacingOccurrences(of: " prozent ", with: " percent ")
            .replacingOccurrences(of: "% von ", with: " percent of ")
            .replacingOccurrences(of: "%", with: " percent ")
            .replacingOccurrences(of: " geteilt durch ", with: " divided by ")
            .replacingOccurrences(of: " durch ", with: " divided by ")
            .replacingOccurrences(of: " mal ", with: " times ")
            .replacingOccurrences(of: " zum quadrat", with: " squared")
            .replacingOccurrences(of: " hoch ", with: " to the power of ")
            .replacingOccurrences(of: " die halfte von ", with: " half of ")
            .replacingOccurrences(of: " halfte von ", with: " half of ")
        s = Rule(#"(?<=\d),(?=\d)"#).replace(s, ".")
        s = s.split(separator: " ").map { w -> String in
            let str = String(w)
            return germanNum(str).map(String.init) ?? str
        }.joined(separator: " ")
        let allowed = Rule(#"^(?:the|square|root|of|percent|divided|by|times|plus|minus|squared|to|power|half|[\d.+\-−*/÷×()]+|\s)+$"#)
        guard allowed.full(s) != nil || calcToken.full(s) != nil else { return nil }
        return "what is \(s)"
    }

    private static func normalizeCalcNumber(_ raw: String) -> String? {
        let t = Rule(#"(?<=\d),(?=\d)"#).replace(raw.trimmingCharacters(in: .whitespaces), ".")
        if t.hasPrefix("-") || t.hasPrefix("−") {
            let rest = t.dropFirst().trimmingCharacters(in: .whitespaces)
            return Double(rest) != nil ? "minus \(rest)" : nil
        }
        if Double(t) != nil { return t }
        return germanNum(t).map(String.init)
    }

    // MARK: - WeatherKnack

    private static let deWeatherHomeSet = Rule(#"^(?:ich wohne (?:jetzt )?in|mein wohnort ist|meine stadt ist) (.+)$"#)
    private static let deWeatherHomeWhich = Rule(#"^(?:wo wohne ich|was ist mein wohnort|welcher ort ist gespeichert)$"#)
    private static let deTimeSuffix = "(?:heute (?:abend|nachmittag|morgen|fruh|nacht)|morgen (?:fruh|morgen|vormittag|nachmittag|abend|nacht)|(?:dieses |nachstes |am )?wochenende|(?:diese|nachste) woche|(?:am |diesen |nachsten )?(?:montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonnabend|sonntag)(?: (?:fruh|morgen|vormittag|nachmittag|abend))?|jetzt|gerade|heute|morgen)"

    private static func extractTimeAndPlace(from rest: String, core: String) -> (day: String?, town: String?) {
        var working = rest.trimmingCharacters(in: .whitespaces)
        var town: String?
        if let inMatch = Rule(#"^(.*?)\s*\bin (.+)$"#).full(working) {
            let before = (inMatch[1] ?? "").trimmingCharacters(in: .whitespaces)
            let candidate = (inMatch[2] ?? "").trimmingCharacters(in: .whitespaces)
            if let trailingTime = Rule("^(.+?) (\(deTimeSuffix))$").full(candidate), let t = trailingTime[1], let d = trailingTime[2] {
                town = orig(t, in: core)
                working = (before + " " + d).trimmingCharacters(in: .whitespaces)
            } else {
                town = orig(candidate, in: core)
                working = before
            }
        }
        var dayEn: String?
        if let dm = Rule("(?:^|\\s)(\(deTimeSuffix))(?:\\s|$)").find(working), let d = dm[1] {
            dayEn = translateWeatherDay(d)
        }
        return (dayEn, town)
    }

    private static func translateWeatherDay(_ de: String) -> String {
        let p = de.flat
        if ["jetzt", "gerade"].contains(p) { return "now" }
        if p == "heute" { return "today" }
        if p == "heute abend" || p == "heute nacht" { return "tonight" }
        if p == "heute nachmittag" { return "this afternoon" }
        if p == "heute morgen" || p == "heute fruh" { return "this morning" }
        if p == "morgen" { return "tomorrow" }
        if p == "morgen fruh" || p == "morgen morgen" { return "tomorrow morning" }
        if p == "morgen nachmittag" { return "tomorrow afternoon" }
        if p == "morgen abend" { return "tomorrow evening" }
        if p.contains("nachstes wochenende") { return "next weekend" }
        if p.contains("wochenende") { return "this weekend" }
        if p.contains("nachste woche") { return "next week" }
        if p.contains("diese woche") { return "this week" }
        let prefix = p.contains("nachsten") ? "next " : ""
        let part = p.contains("abend") ? " evening" : p.contains("nachmittag") ? " afternoon" : (p.contains("fruh") || p.contains("morgen")) ? " morning" : ""
        for (g, en) in deWeekdays where p.contains(g) { return prefix + en + part }
        return "today"
    }

    private static let wHint = Rule(#"\b(?:wetter|wetterbericht|wettervorhersage|regne|regnet|regen|schnei|schneit|schnee|regenschirm|schirm|jacke|regenjacke|winterjacke|mantel|warm|kalt|temperatur|windig|sonne|sonnenaufgang|sonnenuntergang|wohnort|wohne)\b"#)

    private static func weather(_ core: String, _ plain: String) -> String? {
        guard wHint.has(plain), plain.count < 140 else { return nil }
        if let m = deWeatherHomeSet.full(plain), let rawPlace = m[1] {
            return "I live in \(orig(rawPlace, in: core))"
        }
        if deWeatherHomeWhich.full(plain) != nil { return "where do I live" }

        if let m = Rule(#"^wann geht die sonne(?: (.+?))? (auf|unter)$|^wann ist (?:der )?(sonnenaufgang|sonnenuntergang)(?: (.+))?$"#).full(plain) {
            let up = m[2] == "auf" || m[3] == "sonnenaufgang"
            let (day, town) = extractTimeAndPlace(from: (m[1] ?? m[4] ?? ""), core: core)
            return "when is \(up ? "sunrise" : "sunset")" + (day.map { " \($0)" } ?? "") + (town.map { " in \($0)" } ?? "")
        }
        if let m = Rule(#"^(?:brauche|brauch|soll) ich(?: (.+?))? (?:einen )?(?:regenschirm|schirm)(?: mitnehmen)?$"#).full(plain) {
            let (day, town) = extractTimeAndPlace(from: m[1] ?? "", core: core)
            return "do I need an umbrella" + (day.map { " \($0)" } ?? "") + (town.map { " in \($0)" } ?? "")
        }
        if let m = Rule(#"^(?:brauche|brauch|soll) ich(?: (.+?))? (?:eine )?(?:jacke|regenjacke|winterjacke|mantel)(?: anziehen)?$"#).full(plain) {
            let (day, town) = extractTimeAndPlace(from: m[1] ?? "", core: core)
            return "do I need a coat" + (day.map { " \($0)" } ?? "") + (town.map { " in \($0)" } ?? "")
        }
        if let m = Rule(#"^(?:regnet|wird) es(?: (.+?))?(?: regnen)?$|^gibt es(?: (.+?))? regen$"#).full(plain), plain.contains("regn") || plain.contains("regen") {
            let (day, town) = extractTimeAndPlace(from: m[1] ?? m[2] ?? "", core: core)
            return "will it rain \(day ?? "today")" + (town.map { " in \($0)" } ?? "")
        }
        if let m = Rule(#"^(?:schneit|wird) es(?: (.+?))?(?: schneien)?$|^gibt es(?: (.+?))? schnee$"#).full(plain), plain.contains("schne") {
            let (day, town) = extractTimeAndPlace(from: m[1] ?? m[2] ?? "", core: core)
            return "will it snow \(day ?? "today")" + (town.map { " in \($0)" } ?? "")
        }
        if let m = Rule(#"^(?:wie )?(warm|kalt|windig|temperatur)(?: ist| wird)?(?: es)?(?: (.+))?$|^wie (?:ist|wird) die temperatur(?: (.+))?$"#).full(plain) {
            let kind = m[1] ?? "temperatur"
            let (day, town) = extractTimeAndPlace(from: m[2] ?? m[3] ?? "", core: core)
            let base = kind == "windig" ? "how windy is it" : "how warm is it"
            return base + (day.map { " \($0)" } ?? (town != nil ? " today" : " outside")) + (town.map { " in \($0)" } ?? "")
        }
        if let m = Rule(#"^(?:wie (?:ist|wird) das wetter|was sagt das wetter|wetter(?:bericht|vorhersage)?)(?: (.+))?$"#).full(plain) {
            let (day, town) = extractTimeAndPlace(from: m[1] ?? "", core: core)
            return "what is the weather" + (day.map { " \($0)" } ?? "") + (town.map { " in \($0)" } ?? "")
        }
        return nil
    }

    // MARK: - HealthKnack

    private static let hHint = Rule(#"\b(?:akku|akkustand|batterie|batteriestand|akkuzustand|batteriezustand|speicher|speicherplatz|festplatte|ram|arbeitsspeicher|cpu|prozessor|auslastung|langsam|wlan|wi ?fi|ip|internet|macos|mac|lauft|ton|musik|krach|gerausche|sound|audio)\b"#)
    private static let hRules: [(Rule, String)] = [
        (#"^(?:wie voll ist (?:mein|der|die) (?:akku|batterie)|akkustand|batteriestand|wie viel akku habe ich noch)$"#, "what is my battery level"),
        (#"^wie lange halt (?:mein|der) akku(?: noch)?$|^wie lange reicht der akku(?: noch)?$"#, "how long will my battery last"),
        (#"^ladt (?:mein|der) (?:mac|akku)$"#, "is my mac charging"),
        (#"^(?:wie gut ist (?:mein|der) akku|akkuzustand|batteriezustand)$"#, "what is my battery health"),
        (#"^(?:wie viel|wieviel) (?:freier? )?(?:speicherplatz|speicher|platz) (?:habe|hab) ich(?: noch)?$|^wie voll ist (?:meine|die) festplatte$"#, "how much disk space do i have left"),
        (#"^(?:wie viel|wieviel) (?:freier? )?(?:ram|arbeitsspeicher) (?:ist(?: noch)? frei|habe ich(?: noch)? frei)$"#, "how much free memory do i have"),
        (#"^welche app (?:braucht|frisst|verbraucht|nimmt) am meisten (?:ram|arbeitsspeicher)$|^welche app (?:braucht|frisst|verbraucht) so viel (?:ram|arbeitsspeicher)$"#, "which app is using the most memory"),
        (#"^wie hoch ist die (?:cpu|prozessor)[- ]?auslastung$"#, "what is my cpu usage"),
        (#"^welche app (?:braucht|frisst|verbraucht|nimmt) am meisten (?:cpu|prozessor|leistung)$|^welche app (?:braucht|frisst|verbraucht) so viel (?:cpu|prozessor)$"#, "which app is using the most cpu"),
        (#"^warum ist (?:mein|der) mac so langsam$|^was macht (?:meinen|den) mac so langsam$"#, "why is my mac so slow"),
        (#"^(?:mit welchem wlan bin ich verbunden|in welchem wlan bin ich|wie heisst (?:mein|das) wlan)$"#, "which wifi am i on"),
        (#"^was ist meine (?:lokale )?(?:ip|ip adresse)$|^welche ip(?: adresse)? habe ich$"#, "what is my ip address"),
        (#"^(?:habe|hab) ich internet$|^funktioniert (?:mein|das) internet$|^ist das internet (?:down|weg)$"#, "is my internet working"),
        (#"^welche macos[- ]?version (?:habe ich|lauft hier)$|^welche version von macos habe ich$"#, "what macos version do i have"),
        (#"^welchen mac habe ich$|^was fur ein mac ist das$"#, "what mac model do i have"),
        (#"^wie lange lauft (?:mein|der) mac schon$|^wann wurde (?:mein|der) mac zuletzt neu gestartet$"#, "how long has my mac been on"),
        (#"^welche app (?:macht|spielt)(?: gerade| hier)? (?:den )?(?:ton|musik|krach|gerausche|sound|audio)$|^woher kommt (?:der )?(?:ton|krach|sound)$"#, "which app is making sound"),
    ].map { (Rule($0.0), $0.1) }

    private static func health(_ plain: String) -> String? {
        guard hHint.has(plain), plain.count < 110 else { return nil }
        return hRules.first { $0.0.full(plain) != nil }?.1
    }

    // MARK: - SpeakersKnack

    private static let sHint = Rule(#"\b(?:ton|sound|audio|lautsprecher|audiogerate|ausgabegerate|kopfhorer|airpods|mikrofon|mikrofone|mikro|ausgabe|eingang)\b"#)
    private static let sOutList = Rule(#"^(?:welche (?:lautsprecher|audiogerate|ausgabegerate) gibt es|wo kommt (?:der|mein) (?:ton|sound) raus|welches audiogerat (?:benutze|nutze) ich)$"#)
    private static let sMicList = Rule(#"^(?:welche mikrofone gibt es|welches mikrofon (?:benutze|nutze) ich)$"#)
    private static let sMicGain = Rule(#"^(?:stell|stelle|setz|setze) (?:das )?mikrofon(?: auf)? (\d+|\w+)(?: prozent)?$|^mikrofon (?:auf )?(\d+|\w+)(?: prozent)?$"#)
    private static let sMicLoud = Rule(#"^mikrofon (lauter|leiser)$|^mach das mikrofon (lauter|leiser)$"#)
    private static let sMicSwitch = Rule(#"^(?:wechsel|wechsle|schalt|schalte|stell|stelle) (?:das )?mikrofon auf (.+)$|^benutze (.+?) als mikrofon$"#)
    private static let sOutSwitch = Rule(#"^(?:(?:wechsel|wechsle|schalt|schalte|stell|stelle|mach|mache|gib|leite) (?:den )?(?:ton|sound|audio)|ton|sound) (?:uber|auf) (.+)$|^(?:benutze|verwende|nimm) (?:die |meine )?(kopfhorer|lautsprecher|airpods(?: pro| max)?)$"#)

    private static func speakers(_ core: String, _ plain: String) -> String? {
        guard sHint.has(plain), plain.count < 110 else { return nil }
        if sOutList.full(plain) != nil { return "what audio devices do i have" }
        if sMicList.full(plain) != nil { return "what microphones do i have" }
        if let m = sMicGain.full(plain), let n = (m[1] ?? m[2]).flatMap(germanNum) {
            return "set the microphone volume to \(n) percent"
        }
        if let m = sMicLoud.full(plain), let dir = m[1] ?? m[2] {
            return dir == "lauter" ? "turn the microphone up" : "turn the microphone down"
        }
        if let m = sMicSwitch.full(plain), let raw = m[1] ?? m[2] {
            let target = stripArticle(raw)
            return "switch the microphone to \(orig(target, in: core))"
        }
        if let m = sOutSwitch.full(plain), let raw = m[1] ?? m[2] {
            let target = stripArticle(raw)
            let mapped = target == "kopfhorer" ? "headphones"
                : target == "lautsprecher" ? "speakers"
                : orig(target, in: core)
            return "switch the sound to \(mapped)"
        }
        return nil
    }

    // MARK: - ListsKnack

    private static let lHint = Rule(#"\b(?:liste|listen|einkaufsliste|todo ?liste|aufgabenliste)\b|\w+liste\b"#)
    private static let lWhich = Rule(#"^welche listen habe ich$|^was fur listen habe ich$"#)
    private static let lRead = Rule(#"^(?:was steht auf |lies (?:mir )?|zeig (?:mir )?)(?:meiner |der |meine |die )?(.+)$"#)
    private static let lAdd = Rule(#"^(?:setz|setze|schreib|schreibe|fug|fuge|pack|packe) (.+?) auf (?:meine |die )?(.+?)(?: drauf| hinzu)?$"#)
    private static let lRemove = Rule(#"^(?:streich|streiche|entfern|entferne|nimm|losch|losche) (.+?) von (?:meiner |der )?(.+?)(?: weg| runter)?$"#)

    private static func mapListName(_ raw: String, _ core: String) -> String? {
        let p = raw.trimmingCharacters(in: .whitespaces)
        if ["einkaufsliste", "einkauf liste", "einkaufs liste"].contains(p) { return "my shopping list" }
        if ["todo liste", "to do liste", "aufgabenliste", "aufgaben liste"].contains(p) { return "my to-do list" }
        if p.hasSuffix(" liste") {
            let name = String(p.dropLast(6)).trimmingCharacters(in: .whitespaces)
            guard !name.isEmpty, name.split(separator: " ").count <= 3 else { return nil }
            return "my \(orig(name, in: core)) list"
        }
        if p.hasSuffix("liste") && p.count > 5 {
            let name = String(p.dropLast(5)).trimmingCharacters(in: .whitespaces)
            guard !name.isEmpty else { return nil }
            return "my \(orig(name, in: core)) list"
        }
        return nil
    }

    private static func lists(_ core: String, _ plain: String) -> String? {
        guard lHint.has(plain), plain.count < 200 else { return nil }
        if lWhich.full(plain) != nil { return "what lists do i have" }
        func splitUnd(_ s: String) -> String {
            let masked = Rule(#"\bsalz und pfeffer\b"#, .caseInsensitive).replace(s, "Salz \u{1} Pfeffer")
            return Rule(#"\s+und\s+"#, .caseInsensitive).replace(masked, " and ").replacingOccurrences(of: "\u{1}", with: "und")
        }
        if let m = lAdd.full(plain), let itemsRaw = m[1], let listRaw = m[2], let targetList = mapListName(listRaw, core) {
            return "add \(splitUnd(origSpan(itemsRaw, in: core))) to \(targetList)"
        }
        if let m = lRemove.full(plain), let itemsRaw = m[1], let listRaw = m[2], let targetList = mapListName(listRaw, core) {
            return "remove \(splitUnd(origSpan(itemsRaw, in: core))) from \(targetList)"
        }
        if let m = lRead.full(plain), let listRaw = m[1] {
            let trimmed = listRaw.hasSuffix(" vor") ? String(listRaw.dropLast(4)).trimmingCharacters(in: .whitespaces) : listRaw
            if let targetList = mapListName(trimmed, core) { return "what is on \(targetList)" }
        }
        return nil
    }

    // MARK: - CalendarKnack

    private static let cDay = Rule(#"^wie sieht mein tag(?: heute)? aus$|^was steht heute an$"#)
    private static let cNext = Rule(#"^(?:was|wann) ist mein(?:e)? nachste[rs]? (?:termin|meeting|verabredung)$|^was kommt als nachstes im kalender$"#)
    private static let cRead = Rule(#"^(?:was steht|welche termine(?: und meetings)? (?:habe|hab) ich|hab ich termine) (heute|morgen|diese woche|nachste woche|(?:am )?wochenende)(?: im kalender)?$"#)
    private static let cReadCal = Rule(#"^(?:was steht|termine)(?: (heute|morgen|diese woche|nachste woche|(?:am )?wochenende))? im kalender$"#)
    private static let cFree = Rule(#"^bin ich (heute|morgen|montag|dienstag|mittwoch|donnerstag|freitag|samstag|sonntag)(?: (vormittag|nachmittag|abend))? frei$"#)

    private static func mapCalWhen(_ de: String) -> String {
        switch de {
        case "heute": return "today"
        case "morgen": return "tomorrow"
        case "diese woche": return "this week"
        case "nachste woche": return "next week"
        case "am wochenende", "wochenende": return "this weekend"
        default:
            for (g, en) in deWeekdays where de.contains(g) { return en }
            return "today"
        }
    }

    private static func calendar(_ plain: String) -> String? {
        guard plain.count < 110 else { return nil }
        if cDay.full(plain) != nil { return "how does my day look" }
        if cNext.full(plain) != nil { return "what is my next meeting" }
        if let m = cRead.full(plain) ?? cReadCal.full(plain) {
            return "what is on my calendar \(mapCalWhen(m[1] ?? "heute"))"
        }
        if let m = cFree.full(plain), let day = m[1] {
            let part = m[2].map { p in p == "vormittag" ? " morning" : p == "nachmittag" ? " afternoon" : " evening" } ?? ""
            return "am i free \(mapCalWhen(day))\(part)"
        }
        return nil
    }

    // MARK: - AgendaKnack

    private static let aHint = Rule(#"\b(?:timer|wecker|erinnerung|erinnerungen|schlummern|snooze)\b"#)
    private static let aTimerLeft = Rule(#"^wie lange lauft (?:der|mein) timer(?: noch)?$|^wie viel zeit ist(?: noch)? auf dem timer$"#)
    private static let aTimers = Rule(#"^welche timer (?:laufen|habe ich)(?: noch)?$"#)
    private static let aAlarms = Rule(#"^welche (wecker|erinnerungen) habe ich$|^welche (wecker|erinnerungen) sind gestellt$"#)
    private static let aCancelAll = Rule(#"^(?:losch|losche|stornier|storniere) alle (wecker|erinnerungen)$"#)
    private static let aCancelOne = Rule(#"^(?:losch|losche|stornier|storniere) den wecker$"#)
    private static let aSnooze = Rule(#"^schlummern$"#)

    private static func agenda(_ plain: String) -> String? {
        guard aHint.has(plain), plain.count < 100 else { return nil }
        if aTimerLeft.full(plain) != nil { return "how long is left on my timer" }
        if aTimers.full(plain) != nil { return "what timers do i have" }
        if let m = aAlarms.full(plain), let kind = m[1] ?? m[2] {
            return kind == "wecker" ? "what alarms do i have" : "what reminders do i have"
        }
        if let m = aCancelAll.full(plain), let kind = m[1] {
            return kind == "wecker" ? "cancel all alarms" : "cancel all reminders"
        }
        if aCancelOne.full(plain) != nil { return "cancel the alarm" }
        if aSnooze.full(plain) != nil { return "snooze" }
        return nil
    }

    // MARK: - MusicKnack

    private static let mNow = Rule(#"^(?:welches lied|welcher song|was) lauft(?: gerade)?$|^wie heisst das lied$"#)
    private static let mPlaySong = Rule(#"^(?:spiel|spiele) (?:mir )?(?:ein lied|etwas musik|musik)$"#)
    private static let mPlayBy = Rule(#"^(?:spiel|spiele) (?:mir )?(?:etwas )?(?:musik|lieder|songs) von (.+)$"#)

    private static func music(_ core: String, _ plain: String) -> String? {
        if mNow.full(plain) != nil { return "what song is playing" }
        if mPlaySong.full(plain) != nil { return "play a song" }
        if let m = mPlayBy.full(plain), let artist = m[1] {
            let cleanArtist = orig(artist, in: core)
            if !cleanArtist.isEmpty, !cleanArtist.lowercased().contains("minute") {
                return "play music by \(cleanArtist)"
            }
        }
        return nil
    }
}
