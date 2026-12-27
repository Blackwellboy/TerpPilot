import Foundation

/// What is done around a page: turning down cookies, closing what lies over it, its size, its tabs, its address.
///
/// Consent notices are told from their words alone, so it is the same on every site. A button is only pressed when all of its words are known:
/// "Reject all" is a no, and "Reject and subscribe" is something else.
struct BrowsingKnack: Knack {
    let acts: Set<String> = ["browse"]
    let guide = """
    {"do":"browse","act":"no cookies"}         turns down the cookie notice of the page in front. It never accepts. Also "close popup", "zoom in", "zoom out", "zoom reset", "count tabs", "reopen tab", "private window", "copy address" and "bookmark"
    {"do":"browse","act":"tab","text":"invoice"}  the one open tab with these words in its title
    """

    // MARK: the words that ask for it

    private static let hint = Rule(#"cookie|pop ?up|overlay|modal|dialog|newsletter|banner|zoom|bigger|larger|smaller|\btabs?\b|private|incognito|\blink\b|\burl\b|address|bookmark|favou?rites"#)
    private static let which = #"(?: (?:the|this|that|these|those|their|your|any))?(?: (?:annoying|stupid|damn))?"#
    private static let box = #"(?:banner|notice|popup|pop up|message|wall|window|thing|dialog|request)"#
    // "No" at the beginning is taken for politeness elsewhere, so this one is matched against the words as they came.
    private static let noCookies = Rule(#"(?:(?:hey|ok|okay|terp|terp ?pilot|please|and|oh|so|um|uh) )*no cookies?(?: \#(box))?(?: (?:please|thanks|thank you|for me|(?:on|for) (?:this|the) (?:page|site|website)))*"#)
    // "Clear the cookies" is about what the browser has stored, so those verbs count only for the notice itself.
    private static let refuse = Rule(#"(?:reject|decline|refuse|deny|turn down|say no to|opt out of|don't accept|do not accept|don't allow)(?: all)?(?: of)?\#(which)(?: (?:optional|tracking|unnecessary|other))?(?: all)? cookies?(?: \#(box))?|(?:accept |allow |use )?only (?:the )?(?:necessary|essential|required) cookies|(?:accept |allow |use )?(?:the )?(?:necessary|essential|required) cookies only|(?:get rid of|close|dismiss|clear|remove|hide)\#(which) cookies? \#(box)"#)
    private static let popup = Rule(#"(?:get rid of|close|dismiss|exit|hide|clear)(?: out of)?\#(which) (?:popup|pop up|overlay|modal|dialog|dialogue|newsletter(?: popup| pop up| thing| \#(box))?|banner)(?: window| box)?"#)
    private static let page = #"(?:the |this |that )?(?:web ?)?(?:page|site|website|tab|article)"#
    private static let some = #"(?: (?:a (?:little|bit)(?: more)?|a little bit(?: more)?|some more|more|again|one more time))?"#
    private static let zooms: [(Rule, String)] = [
        (Rule(#"zoom (?:(?:the|this) page )?in\#(some)(?: on \#(page))?|make \#(page)\#(some) (?:bigger|larger)"#), "zoom in"),
        (Rule(#"zoom (?:(?:the|this) page )?out\#(some)(?: of \#(page))?|make \#(page)\#(some) smaller"#), "zoom out"),
        (Rule(#"(?:reset|undo) (?:the )?(?:page )?zoom(?: level)?|zoom (?:back )?to (?:normal|the normal size|actual size|(?:100|a hundred|one hundred)(?: percent)?)|(?:normal|default) zoom|zoom reset"#), "zoom reset")]
    private static let toTab = Rule(#"(?:(?:go|switch|get|jump|take me|bring me)(?: back)?(?: over)? to|open|show(?: me)?|find(?: me)?|bring up|pull up|where is|where's) (?:the|that|my) (?:other )?tab (?:with|about|for|where it says|that has|that says|that mentions|containing|called|named|that's about|that is about) (?:(?:the|my|a|an|some|that|his|her) )?(.+)"#)
    private static let joinedUp = Rule(#"\b(?:and|then|but)\b"#)
    private static let half: Set<String> = ["the", "a", "an", "my", "to", "on", "of", "in", "for", "at", "with", "um", "uh", "it", "this", "that"]
    private static let plainly: [(Rule, String)] = [
        (Rule(#"how many(?: browser)? tabs (?:(?:do|have) i (?:have|got)(?: open)?|are (?:there|open|there open)|(?:do i have|i have) open|are open)(?: (?:here|in this window|in this browser))?|count (?:my|the)(?: open)? tabs"#), "count tabs"),
        (Rule(#"(?:re ?open|open|restore|bring back|get back)(?: up)? (?:the|that|my)(?: last| recently| just)? closed tab(?: again)?|re ?open (?:the|that|my)(?: last)? tab|bring (?:the|that|my) closed tab back|(?:re ?open|bring back|restore) the tab i (?:just )?closed|undo (?:the )?close tab"#), "reopen tab"),
        (Rule(#"(?:(?:open|start|launch|give me|get me|make)(?: up)?(?: me)? )?(?:(?:a|an|another) )?(?:new )?(?:private|incognito|in ?private)(?: browsing| browser)? (?:window|tab|mode)|(?:go|start) (?:incognito|private browsing)"#), "private window"),
        (Rule(#"copy (?:the |this )?(?:link|url|address|web address) (?:of|to|for|from) (?:the |this )(?:current )?(?:web ?)?(?:page|site|website|tab|article|video)|copy (?:the |this )(?:(?:current|page|page's|site|site's|tab's) )?(?:url|web address)|copy (?:the |this )(?:page|page's|site|site's|tab's) (?:link|address)"#), "copy address"),
        (Rule(#"(?:bookmark|favou?rite) (?:this|it|that|the page)(?: (?:web ?)?(?:page|site|website|tab|article))?|(?:add|save) (?:this|it|that|the page)(?: (?:web ?)?(?:page|site|website|tab|article))? (?:to|as|in) (?:a |my |the )?(?:bookmarks?|favou?rites?)"#), "bookmark")]

    func asked(_ said: String, _ text: String) -> [String: String]? {
        // "No cookies" is only "cookies" in `said`.
        guard Self.hint.has(said), said.count < 90 else { return nil }
        func go(_ act: String) -> [String: String] { ["do": "browse", "act": act] }
        if Self.refuse.full(said) != nil || said.hasPrefix("cookie") && Self.noCookies.full(Words.joined(text)) != nil { return go("no cookies") }
        if Self.popup.full(said) != nil { return go("close popup") }
        if let z = Self.zooms.first(where: { $0.0.full(said) != nil }) { return go(z.1) }
        if let p = Self.plainly.first(where: { $0.0.full(said) != nil }) { return go(p.1) }
        if let want = Self.toTab.full(said)?[1] {
            let w = want.split(separator: " ").map(String.init)
            guard !Self.joinedUp.has(want), w.count <= 6, let last = w.last, !Self.half.contains(last) else { return nil }
            return go("tab").merging(["text": want]) { $1 }
        }
        return nil
    }

    func told(_ step: Step) -> String {
        switch step.string("act") ?? "" {
        case "no cookies": "Turned down the cookies"
        case "close popup": "Closed what was in the way"
        case "zoom in": "Zoomed in"
        case "zoom out": "Zoomed out"
        case "zoom reset": "Back to the normal size"
        case "tab": "Went to the tab with “\((step.string("text") ?? "").flat.cut(40))”"
        case "count tabs": "Counted the tabs"
        case "reopen tab": "Reopened the closed tab"
        case "private window": "Opened a private window"
        case "copy address": "Copied the address of the page"
        case "bookmark": "Bookmarking the page"
        default: "Browser"
        }
    }

    // MARK: doing it

    func serve(_ step: Step, _ m: Moment) throws -> String {
        let act = step.string("act") ?? ""
        guard let s = m.screen else { throw Pass() }
        if act.hasPrefix("zoom") { return try Self.zoom(act, s, m) }           // many an app has these commands, not only a browser
        guard s.isBrowser else { throw Pass() }                                 // the brain can open one
        switch act {
        case "no cookies": return try Self.decline(s, m)
        case "close popup": return try Self.close(s, m)
        case "tab": return try Self.go(to: step.string("text") ?? "", s, m)
        case "count tabs":
            try s.read(); if s.partial { try s.readAll() }
            let n = s.tabs.count
            // Safari hides the tab bar when there is only one.
            return n == 0 ? "I see no tab bar here, so it is probably just this one." : n == 1 ? "Just this one tab." : "I count \(n) tabs in this window."
        case "reopen tab":
            try s.read()
            let before = s.tabs.count, title = s.title
            let name = try Self.choose(Self.reopens, "shift+cmd+t", s, m)
            let back = try Self.wait(1.5, s, m) { s.tabs.count > before || s.title != title }
            return back ? "It is open again: \(s.title.flat.cut(60))." : "I chose \(name), but I see no tab that came back."
        case "private window":
            let name = try Self.choose(Self.privately, Self.privateKey[s.bundle], s, m)
            return "I chose \(name)."
        case "bookmark":
            let name = try Self.choose(Self.bookmarks, "cmd+d", s, m)
            return "I chose \(name). The name and the folder are up to you."
        case "copy address": return try Self.copy(s, m)
        default: throw Trouble("there is no browser step \(act.cut(40).json)")
        }
    }

    /// Looks again and again until it is so. A page that is just changing may not answer for a moment.
    private static func wait(_ seconds: Double, _ s: Screen, _ m: Moment, _ test: () throws -> Bool) throws -> Bool {
        let end = Date().addingTimeInterval(m.practice ? min(seconds, 0.05) : seconds)
        while true {
            try m.check()
            do { try s.read(); if try test() { return true } } catch let h as Halt { throw h } catch { if Date() >= end { throw error } }
            if Date() >= end { return false }
            Thread.sleep(forTimeInterval: m.practice ? 0.01 : 0.1)
        }
    }

    // MARK: menu commands

    static let reopens = Rule(#"re ?open (?:last )?closed tab|undo close tab"#)
    static let privately = Rule(#"new (?:private|incognito|in ?private)(?: browsing)? window"#)
    static let bookmarks = Rule(#"bookmark (?:this|current) (?:tab|page)|add bookmark|add this (?:page|tab) to favou?rites|favou?rite this (?:tab|page)"#)
    private static let sizes: [String: (Rule, String)] = ["zoom in": (Rule("zoom in"), "cmd+="), "zoom out": (Rule("zoom out"), "cmd+-"), "zoom reset": (Rule("actual size|reset zoom|zoom reset"), "cmd+0")]
    // The same keys mean "reopen the closed window" in Firefox, so only where it is known.
    private static let privateKey = ["com.apple.Safari": "shift+cmd+n", "com.google.Chrome": "shift+cmd+n", "com.brave.Browser": "shift+cmd+n", "com.microsoft.edgemac": "shift+cmd+n", "org.chromium.Chromium": "shift+cmd+n", "org.mozilla.firefox": "shift+cmd+p"]

    /// The menu command of that name, or its shortcut where the menu speaks another language. Gives what it is called.
    @discardableResult private static func choose(_ names: Rule, _ keys: String?, _ s: Screen, _ m: Moment) throws -> String {
        try m.check()
        // Pages are named in some menus, too. Those stand deeper or beside the real one, and then there are two.
        let hits = s.menuCommands().filter { $0.count == 2 && names.full(Words.joined($0[1])) != nil }
        if hits.count == 1 {
            guard Gate.risk(Step(["do": "menu", "path": hits[0]]), s, typed: nil) == nil else { throw Pass() }
            try s.menu(hits[0]); return "“\(hits[0][1])”"
        }
        guard hits.isEmpty, let keys, Gate.risk(Step(["do": "key", "keys": keys]), s, typed: nil) == nil else { throw Pass() }          // the brain's step asks the user
        try s.key(keys)
        return "“\(Chord(keys).flatMap { s.command($0) }?.last ?? keys)”"
    }

    private static func zoom(_ act: String, _ s: Screen, _ m: Moment) throws -> String {
        guard let (names, keys) = sizes[act] else { throw Trouble("zoom goes in, out, or back to normal") }
        try choose(names, s.isBrowser ? keys : nil, s, m)
        if let other = ["zoom in": "zoom out", "zoom out": "zoom in"][act], let (back, backKeys) = sizes[other] {
            m.keep { try choose(back, s.isBrowser ? backKeys : nil, s, m) }
        }
        return ""
    }

    // MARK: tabs

    private static let extra = Rule(#"\s+[-–—] (?:(?:high )?memory usage|audio (?:playing|muted)|inactive tab)\b.*$"#, .caseInsensitive)
    /// The tabs whose title has all of these words. Those with the words side by side come first.
    static func tabs(_ want: String, _ all: [Row]) -> [Row] {
        let w = Words.clean(want)
        guard !w.isEmpty else { return [] }
        let named = all.map { ($0, Words.clean(extra.replace($0.label, ""))) }
        let phrase = " " + w.joined(separator: " ") + " ", exact = named.filter { (" " + $0.1.joined(separator: " ") + " ").contains(phrase) }
        if !exact.isEmpty { return exact.map(\.0) }
        func same(_ a: String, _ b: String) -> Bool { a == b || a.count > 3 && b == a + "s" || b.count > 3 && a == b + "s" }
        return named.filter { n in w.allSatisfy { x in n.1.contains { same($0, x) } } }.map(\.0)
    }
    private static func go(to want: String, _ s: Screen, _ m: Moment) throws -> String {
        try s.read(); if s.partial { try s.readAll() }
        let hits = tabs(want, s.tabs), title = { (r: Row) in extra.replace(r.label.flat, "").cut(50) }
        guard let hit = hits.first else { throw Pass() }                        // "the invoice" may be called "Rechnung", and a brain sees that
        guard hits.count == 1 else { throw Trouble("\(hits.count) tabs fit that: " + hits.prefix(3).map { title($0) }.joined(separator: "; ") + (hits.count > 3 ? " and more" : "")) }
        if hit.selected == true { return "You are on it already." }
        let was = s.tabs.first { $0.selected == true }
        guard Gate.risk(Step(["do": "click", "id": hit.id]), s, typed: nil) == nil else { throw Pass() }
        try m.check(); try s.press(hit)
        guard try wait(1.5, s, m, { s.row(hit.id)?.selected == true || s.title.contains(title(hit)) }) else { throw Trouble("the tab \(title(hit).json) did not come up") }
        if let was { m.keep { try s.read(); guard let r = s.row(was.id) else { throw Trouble("the tab from before is gone") }; try s.press(r) } }
        return ""
    }

    // MARK: the address

    private static func copy(_ s: Screen, _ m: Moment) throws -> String {
        try s.read()
        guard let u = address(s.url) else { throw Trouble("this page has no address that can be copied") }
        guard !m.practice else { throw Trouble("the clipboard is not touched here") }
        #if canImport(AppKit)
        guard let back = BrowsingMac.copy(u) else { throw Trouble("the clipboard did not take it") }
        m.keep(back)
        return "Copied the link to \(Shut.site(u))."
        #else
        throw Trouble("that only works on a Mac")
        #endif
    }
    static func address(_ url: String) -> String? {
        guard let c = URLComponents(string: url), ["http", "https"].contains(c.scheme?.lowercased() ?? ""), c.host?.isEmpty == false else { return nil }
        return url
    }

    // MARK: what a button of a notice does

    enum Does { case no, more, yes, close }

    // All of these are compared without accents and signs, and with the whole label.
    private static let needed = #"(?:(?:strictly|technically|absolutely) )?(?:necessary|essential|required|needed)"#
    private static let benoetigt = #"(?:(?:technisch|unbedingt|absolut) )?(?:notwendigen?|erforderlichen?|essenziellen?|essentiellen?)"#
    private static let no = Rule([
        #"(?:i )?(?:reject|decline|refuse|deny|disagree)(?: to)?(?: them)?(?: all| everything| any)?(?: the)?(?: (?:optional|additional|non essential|nonessential|unnecessary|non necessary|tracking|other|analytics|marketing|advertising))?(?: cookies| tracking| purposes)?(?: and (?:close|continue))?"#,
        #"(?:continue|proceed|browse) without (?:accepting|agreeing|consent|consenting|cookies|tracking)(?: cookies)?"#,
        #"(?:(?:use|accept|allow|keep|continue with|proceed with) )?only (?:the )?\#(needed)(?: cookies)?"#,
        #"(?:(?:use|accept|allow|keep) )?(?:the )?\#(needed)(?: cookies)? only"#, #"(?:use|accept|allow|keep) (?:the )?\#(needed)(?: cookies)?"#,
        #"(?:i )?(?:do not|don't) (?:accept|allow|agree|consent)(?: to)?(?: all| any)?(?: the)?(?: cookies)?"#, "no", "no thanks|no thank you", "opt out(?: of)?(?: all)?(?: cookies)?",
        // German
        #"(?:(?:alle|alles|optionale|zusatzliche|nicht (?:notwendige|erforderliche|essenzielle)) )?(?:cookies )?ablehnen(?: und (?:schlie(?:ss|ß)en|fortfahren))?"#, #"(?:ich )?lehne(?: alle| alles)?(?: cookies)? ab"#,
        #"nur (?:die )?\#(benoetigt)(?: cookies| technologien)?(?: (?:akzeptieren|zulassen|verwenden|erlauben|nutzen|annehmen))?"#, #"(?:(?:weiter|fortfahren) )?ohne (?:einwilligung|zustimmung|zustimmen|cookies|akzeptieren)(?: (?:fortfahren|weiter))?"#,
        "(?:weiter|fortfahren) ohne zu akzeptieren", "nicht (?:akzeptieren|zustimmen|einwilligen)", "nein|nein danke",
        // French
        #"(?:je )?(?:tout |tous )?refuse[rz]?(?: tout| tous)?(?: les)?(?: cookies)?(?: optionnels| non essentiels| non necessaires)?(?: et (?:fermer|continuer))?"#, "continuer sans (?:accepter|consentir|consentement|cookies)", "interdire tous les cookies|ne pas accepter|je n'accepte pas|non|non merci",
        #"(?:(?:accepter|autoriser|utiliser) )?(?:uniquement|seulement) (?:les )?(?:cookies )?(?:strictement )?(?:necessaires|essentiels|obligatoires)"#, #"(?:(?:accepter|autoriser|utiliser) )?(?:les )?(?:cookies )?(?:strictement )?(?:necessaires|essentiels) (?:uniquement|seulement)"#,
        // Spanish
        #"(?:rechazar|rechazo|denegar|rehusar|no acept(?:ar|o))(?: todo| todas| todos)?(?: las)?(?: cookies)?(?: opcionales| no esenciales| no necesarias)?(?: y (?:cerrar|continuar))?"#, "continuar sin (?:aceptar|cookies|consentir)", "no gracias",
        #"(?:(?:aceptar|usar|permitir|utilizar) )?(?:solo|solamente|unicamente) (?:las )?(?:cookies )?(?:estrictamente )?(?:necesarias|esenciales|tecnicas|obligatorias)(?: cookies)?"#,
        // Italian, Dutch, Portuguese, Polish, Swedish, Danish, Norwegian
        #"rifiuta(?: tutt[oi])?(?: i)?(?: cookie)?|continua senza accettare|nega(?: tutti)?|(?:(?:accetta|usa|consenti) )?solo (?:i )?(?:cookie )?(?:necessari|tecnici|essenziali)"#,
        #"(?:alles |alle )?(?:cookies )?(?:weigeren|afwijzen)|weiger(?: alles| alle)?(?: cookies)?|alleen (?:noodzakelijke|functionele)(?: cookies)?(?: (?:toestaan|accepteren|gebruiken))?|doorgaan zonder (?:te )?accepteren"#,
        #"(?:rejeitar|recusar)(?: tudo| todos)?(?: os)?(?: cookies)?|(?:apenas|somente) (?:os )?(?:cookies )?(?:necessarios|essenciais)"#, #"odrzuc(?: wszystk\w+)?(?: pliki cookie)?"#, #"(?:avvisa|neka|afvis|avvis)(?: alla| alle| allt)?(?: cookies| kakor)?|(?:endast|bara|kun) n.dvendiga?(?: cookies| kakor)?"#
    ].joined(separator: "|"))
    private static let more = Rule([
        #"(?:(?:view|open|show|see|change|edit|adjust|set|manage|customi[sz]e|review) )?(?:(?:my|your|the|all|more) )?(?:(?:cookies?|privacy|consent|advanced|tracking) )*(?:settings|preferences|options|choices|purposes)"#,
        #"(?:manage|customi[sz]e|personali[sz]e|configure|choose)(?: (?:my|your|the))?(?: cookies)?|let me choose|show details|more (?:choices|information and options)"#,
        #"(?:(?:cookies?|datenschutz|privatsphare|individuelle|erweiterte|weitere|mehr|ihre|meine) )*(?:cookie ?|datenschutz|privatsphare)?(?:einstellungen|optionen)(?: (?:verwalten|anpassen|andern|anzeigen|offnen|vornehmen))?|(?:individuell )?anpassen|konfigurieren|auswahl anpassen|details (?:an)?zeigen|cookies (?:verwalten|anpassen)|mehr"#,
        #"personnaliser(?: (?:mes|les|vos))?(?: (?:choix|cookies|preferences))?|(?:parametrer|gerer|configurer|modifier)(?: (?:mes|les|vos|des))?(?: (?:cookies|choix|preferences|parametres|options))?|(?:voir|afficher) (?:les )?(?:preferences|parametres|options|finalites|details)|(?:parametres|preferences|reglages)(?: (?:des|de))?(?: cookies)?|plus d'options"#,
        #"(?:configurar|personalizar|gestionar|administrar|ajustar)(?: (?:las|mis|tus|sus))?(?: (?:cookies|preferencias|opciones|ajustes|configuracion))?|(?:ver|mostrar) (?:las )?(?:preferencias|opciones|detalles|finalidades)|(?:configuracion|preferencias|ajustes)(?: de)?(?: las)?(?: cookies| privacidad)?|mas opciones"#,
        #"personalizza|(?:gestisci|mostra)(?: le| i)? (?:preferenze|opzioni|cookie|dettagli)|impostazioni(?: dei)?(?: cookie)?|(?:cookie ?)?(?:instellingen|voorkeuren)(?: (?:aanpassen|beheren|wijzigen))?|(?:gerir|gerenciar)(?: (?:os|as))?(?: (?:cookies|preferencias|opcoes))?|(?:definicoes|configuracoes)(?: de)?(?: cookies)?"#
    ].joined(separator: "|"))
    // These are never pressed. They only show that there is a notice, so their beginning is enough.
    private static let yes = Rule(#"(?:(?:yes|ja|oui|si)\b ?)?(?:i |ich |j')?(?:accept|allow|agree|consent|got it|ok|okay|understand|understood|enable all|save|confirm)\b|(?:alle |alles |allen )?(?:cookies )?(?:akzeptiere|zulassen|erlauben|annehmen|zustimmen|einverstanden|stimme|verstanden|auswahl|speichern)|(?:tout |tous |j')?(?:accepter|accepte|autoriser|enregistrer|d'accord)\b|(?:aceptar|acepto|permitir|guardar|entendido|accett|consenti|salva|accepteren|akkoord|opslaan|aceitar|akceptuj|zapisz|godkann|tillat|tillad|accepter)"#)
    private static let shut = Rule(#"(?:close|dismiss|x|schlie(?:ss|ß)en|fermer|cerrar|chiudi|sluiten|fechar|zamknij|stang|luk)(?: (?:(?:this|the|diese[ns]?|das|den|la|le|el|il|cette) )?(?:banner|notice|dialog|dialogue|dialogfeld|popup|pop up|modal|window|fenster|fenetre|ventana|message|overlay|ad))?"#)
    private static let later = Rule(#"no thanks|no thank you|not (?:now|today|interested)|i'm not interested|maybe later|remind me later|skip for now|continue reading|nein danke|(?:jetzt )?nicht(?: jetzt)?|(?:vielleicht )?spater|non merci|(?:pas maintenant|plus tard)|no gracias|ahora no|mas tarde|quizas mas tarde|no grazie|non ora|nee bedankt"#)
    private static let crosses: Set<String> = ["×", "✕", "✖", "✗", "╳", "⨯", "x", "X"]

    static func does(_ label: String) -> Does? {
        let l = Words.joined(label)
        guard label.count <= 80, !l.isEmpty else { return crosses.contains(label.flat) ? .close : nil }
        return no.full(l) != nil ? .no : more.full(l) != nil ? .more : closes(label) == 0 ? .close : yes.start(l) != nil ? .yes : nil
    }
    /// How plainly it closes something: 0 is a cross or "Close", 1 a "No thanks", and nothing for all the rest.
    static func closes(_ label: String) -> Int? {
        if crosses.contains(label.flat) { return 0 }
        let l = Words.joined(label)
        return shut.full(l) != nil ? 0 : later.full(l) != nil ? 1 : nil
    }

    // MARK: finding the notice

    // Words about cookies as a notice has them. A recipe for cookies has none of these.
    private static let about = Rule([
        #"\b(?:use|uses|using|stores?|accept|our|optional|tracking|and partners?|about|of) (?:\w+ )?cookies\b"#, #"\bcookies? (?:policy|notice|settings|preferences|consent|choices|declaration|and (?:data|similar|other)|und (?:daten|ahnliche|andere)|sowie|et (?:des )?(?:donnees|autres|technologies)|y (?:datos|otras|tecnologias)|pour|para|zu|to|help|on this)\b"#,
        #"\b(?:verwende[nt]|nutz(?:en|t)|setz(?:en|t)|utilis(?:e|ons|ent)|utiliza(?:mos|n)?|usamos|usa|usiamo|utilizziamo|gebruik(?:en|t)?|uzywamy|anvander|bruger|bruker)\b.{0,60}\bcookies?\b"#, #"\bcookies?\b.{0,40}\b(?:verwendet|einwilligung|zustimmung|consentement|consentimiento|consenso)\b"#,
        #"\bcookie ?(?:einstellungen|richtlinie|hinweis\w*)|(?:gestion|politique|politica|configuracion|uso) (?:des|de|dei) (?:las )?cookies?\b"#, #"\b(?:we (?:value|respect|care about)|wir (?:respektieren|schatzen)|respect(?:ons)?(?: de)?|valoramos|respetamos|nous respectons)(?: \w+)? (?:privacy|privatsphare|vie privee|privacidad)\b"#,
        #"\byour (?:privacy (?:choices|settings|preferences|is important)|cookie)|\bprivacy preference cent|\b(?:gdpr|dsgvo|rgpd)\b|\btracking technolog"#, #"before you continue to (?:google|youtube)|bevor sie (?:zu|mit) (?:google|youtube)|avant d'acceder a (?:google|youtube)|antes de (?:ir a|continuar en) (?:google|youtube)"#
    ].joined(separator: "|"))

    struct Notice { var no: [Row] = [], more: [Row] = [], yes = false, close: [Row] = [] }

    /// Leads to another page, as the link to the cookie policy does. Such a link turns nothing down.
    private static func leaves(_ r: Row, _ s: Screen) -> Bool {
        guard r.kind == .link, !r.url.isEmpty, ["http", "https"].contains(URL(string: r.url)?.scheme?.lowercased() ?? "") else { return false }
        func bare(_ u: String) -> String { String(u.prefix { $0 != "#" }) }
        return bare(r.url) != bare(s.url)
    }
    private static func usable(_ r: Row, _ s: Screen) -> Bool { r.web && r.enabled && (r.kind == .button || r.kind == .link) && !leaves(r, s) }

    /// The buttons of the consent notice, by what they do. Nothing if there is none.
    static func notice(_ s: Screen) -> Notice? {
        let rows = s.rows, does = Dictionary(uniqueKeysWithValues: rows.indices.compactMap { i in usable(rows[i], s) ? Self.does(rows[i].label).map { (i, $0) } : nil })
        var best: Notice?
        for i in does.keys.sorted() where does[i] == .no || does[i] == .yes {
            let near = max(0, i - 14)..<min(rows.count, i + 15)
            let words = near.filter { rows[$0].kind != .link && !rows[$0].kind.holdsText }.map { Words.joined(rows[$0].label + " " + rows[$0].value) }
            // The sentence may be cut in pieces by the links in it.
            guard about.has(words.joined(separator: " ")) else { continue }
            var n = Notice()
            for j in near.sorted(by: { abs($0 - i) < abs($1 - i) }) {
                switch does[j] { case .no: n.no.append(rows[j]); case .more: n.more.append(rows[j]); case .yes: n.yes = true; case .close: n.close.append(rows[j]); case nil: break }
            }
            func worth(_ n: Notice) -> Int { (n.no.isEmpty ? 0 : 4) + (n.more.isEmpty ? 0 : 2) + (n.yes ? 1 : 0) }
            if best.map({ worth(n) > worth($0) }) ?? true { best = n }
        }
        return best
    }

    private static let all = Rule(#"\b(?:all|everything|alle|alles|tout|tous|todo|todas|todos|tutt[oi]|tudo|alla|wszystk\w+)\b"#)
    /// The same button can be there twice, as a link with a button in it. Two in two places are two.
    private static func one(_ rows: [Row]) throws -> Row? {
        // In the settings each partner may have a "Reject" of its own.
        let wide = rows.filter { all.has(Words.joined($0.label)) }, some = wide.isEmpty ? rows : wide
        guard let first = some.first else { return nil }
        let twins = some.dropFirst().filter { Words.joined($0.label) == Words.joined(first.label) && !$0.frame.intersects(first.frame) }
        guard twins.isEmpty else { throw Trouble("I see \(twins.count + 1) buttons called \(first.name.cut(40).json) and can't tell which one you mean") }
        return first
    }

    // MARK: pressing it

    /// The gate's word on this press. It also holds "Allow only necessary cookies", and "Reject all" in a dialog that speaks of agreeing:
    /// that is the no itself, which the user asked for. Everything else that needs a yes is not pressed here.
    static func allowed(_ r: Row, _ s: Screen) -> Bool {
        guard Gate.risk(Step(["do": "click", "id": r.id]), s, typed: nil) != nil else { return true }
        guard !Gate.arrives(r.url), let d = does(r.label) ?? closes(r.label).map({ _ in Does.close }) else { return false }
        return d == .no || (d == .more || d == .close) && Gate.press(r, nil) == nil
    }
    private static func press(_ r: Row, _ s: Screen, _ m: Moment) throws {
        guard allowed(r, s) else { throw Trouble("\(r.name.cut(60).json) does something that needs your yes, so I left it") }
        try m.check(); try s.press(r)
    }

    private static func decline(_ s: Screen, _ m: Moment) throws -> String {
        try s.read()
        var found = notice(s)
        if found?.no.isEmpty ?? true, s.partial { try s.readAll(); found = notice(s) }
        guard let n = found else { throw Trouble("I see no cookie notice on this page") }
        if let no = try one(n.no) { return try turnDown(no, s, m) }
        guard let more = n.more.first else { throw Trouble("this cookie notice has no button to reject that I can see. I accepted nothing") }

        // The no is one step further in. Only one step: after that it is the user's.
        let before = Set(s.rows.map(\.id))
        try press(more, s, m)
        func inside() -> [Row] { let new = s.rows.filter { !before.contains($0.id) && usable($0, s) && does($0.label) == .no }; return new.isEmpty ? notice(s)?.no ?? [] : new }
        if try wait(3, s, m, { !inside().isEmpty }) {
            if !m.practice { Thread.sleep(forTimeInterval: 0.25); try s.read() }           // it may still be sliding in
            if let no = try one(inside()) { _ = try turnDown(no, s, m); return "There was no button to reject at first, so I opened the settings and pressed \(no.name.cut(40)) there." }
        }
        guard s.rows.contains(where: { !before.contains($0.id) }) else { throw Trouble("this cookie notice has no button to reject, and its settings did not open. I accepted nothing") }
        return "This notice has no button to reject. I opened its settings, so you can switch off what you don't want. I accepted nothing."
    }
    private static func turnDown(_ no: Row, _ s: Screen, _ m: Moment) throws -> String {
        try press(no, s, m)
        guard try wait(2.5, s, m, { !s.rows.contains { $0.id == no.id && $0.label == no.label } && notice(s)?.no.isEmpty ?? true }) else { throw Trouble("I pressed \(no.name.cut(40).json), but the cookie notice is still there") }
        return "Cookies turned down with \(no.name.cut(40))."
    }

    private static func close(_ s: Screen, _ m: Moment) throws -> String {
        try s.read()
        // Over a cookie notice, a no is better than a cross: nobody knows what a site takes the cross for.
        if let n = notice(s), let no = try one(n.no) { return try turnDown(no, s, m) }
        let found = s.rows.indices.filter { usable(s.rows[$0], s) }.compactMap { i in closes(s.rows[i].label).map { (at: i, rank: $0) } }
        guard let best = found.map(\.rank).min() else { throw Pass() }
        let hits = found.filter { $0.rank == best }.map(\.at)
        guard let at = hits.first else { throw Pass() }
        let r = s.rows[at], others = hits.dropFirst().filter { !s.rows[$0].frame.intersects(r.frame) }
        guard others.isEmpty else { throw Trouble("I see \(others.count + 1) buttons that close something. Say show numbers and pick one") }
        let near = s.rows[max(0, at - 14)..<min(s.rows.count, at + 15)]
        if let b = near.first(where: { $0.web && $0.kind.holdsText && !$0.value.isEmpty && !Gate.searches($0.name, $0.hint) }) { throw Trouble("something is written in \(b.name.isEmpty ? "it" : b.name.cut(40).json), so I left it open") }
        try press(r, s, m)
        guard try wait(2, s, m, { !s.rows.contains { $0.id == r.id } }) else { throw Trouble("I pressed \(r.name.cut(40).json), but it is still there") }
        return ""
    }
}
