import Foundation

/// What needs a yes first. Decided by the words on the control, in code, never by a model.
public enum Gate {
    // Whatever is typed into a terminal can run as a command, so each piece of typing there needs a yes, not only Return.
    private static let shellApp = Rule(#"^(?:com\.apple\.Terminal|com\.googlecode\.iterm2|dev\.warp\..*|com\.mitchellh\.ghostty|net\.kovidgoyal\.kitty|org\.alacritty|io\.alacritty|com\.github\.wez\.wezterm|co\.zeit\.hyper|org\.tabby|com\.apple\.ScriptEditor2|com\.apple\.Automator|com\.raphaelamorim\.rio|com\.termius.*|dev\.commandline\.waveterm|com\.cmuxterm\.app|com\.panic\.prompt.*|com\.secretgeometry\.Cathode)$"#, .caseInsensitive)
    // These have a terminal inside. Without knowing where the cursor is, it may be there.
    private static let editor = Rule(#"^(?:com\.microsoft\.VSCode.*|com\.todesktop\..*|com\.exafunction\.windsurf|dev\.zed\..*|com\.jetbrains\..*|com\.vscodium|com\.apple\.dt\.Xcode|com\.panic\.Nova|com\.google\.(?:antigravity.*|android\.studio.*)|com\.sublimetext\..*|org\.gnu\.Emacs|org\.vim\.MacVim|(?:com|org)\.rstudio\..*|org\.jupyter\..*)$"#, .caseInsensitive)
    private static let shellBox = Rule(#"\bterminal\b|\bzsh\b|\bbash\b|\bshell\b|command prompt|\bconsole\b"#, .caseInsensitive)

    // On a button these count wherever they stand, and those in `first` only as its first word: "Post" sends something, "Like Priya's post" does not.
    private static let strong = Rule(#"\b(delete|remove|erase|discard|clear all|uninstall|send|publish|pay|buy|purchase|checkout|check out|place order|withdraw|sell|sign out|log out|shut ?down|overwrite|replace all|authorize|approve|deactivate|unsubscribe|unfriend|wipe|factory reset|go live|place (?:the |your |my )?order|order now|cancel (?:my |your |the )?(?:subscription|membership|plan|order|account|booking)|close (?:my |your |the )?account|don['’]t save|revert|to (?:the )?(?:trash|bin))\b"#, .caseInsensitive)
    private static let first = Rule(#"^\W*(?:(?:yes|ok|okay|confirm|and|permanently|now)\W+)*(empty|reset|submit|post|repost|share|reply|transfer|trade|restart|install|allow|always allow|grant|merge|push|deploy|run|trash|bin|replace|confirm|accept|agree|tweet|swap|bid|donate|subscribe|move to trash|force quit|quit|call|dial|book|block(?! ?quote)|leave|forget|invite|disconnect|sign(?! ?(?:in|up)\b)|order(?! by| history| status| details))\b"#, .caseInsensitive)
    // What costs money, lets somebody in, shows something to everybody, or cannot be brought back, in the longer words that buttons use for it.
    private static let grown = Rule(#"\b(?:"# + [
        // money
        #"(?:start|begin|try|claim|get) (?:my |your |the |a )?(?:[\w-]+ ){0,2}trial|(?:renew|upgrade) (?:now|today|plan|(?:my |your )?(?:plan|subscription|membership|account)|to\b)|top ?up(?: now)?|add (?:funds|money|credits?)|(?:pre-?|re)order now|pre-?order|book now|(?:complete|make|submit|authori[sz]e) (?:my |your |the |a )?(?:payment|purchase|order|booking|reservation|transfer)|place (?:my |your |the |a |an )?(?:order|bid|bet|trade)|use this (?:card|address)"#,
        // who gets in, and what protects
        #"revoke|unblock|trust this|(?:turn (?:on|off)|enable|disable|change|create|generate|regenerate|reset|set up|new) (?:[\w-]+ ){0,4}?(?:password|passcode|passkeys?|2fa|two[- ](?:factor|step)|verification|firewall|protection|filevault|gatekeeper|access tokens?|tokens?|(?:api|access|secret|ssh) keys?|remote (?:login|management|access|desktop)|screen sharing|developer mode)|(?:continue|sign ?(?:in|up)|log ?in|register) with (?:google|apple|facebook|microsoft|github|x|twitter|discord|amazon|linkedin|slack|sso|(?:a )?passkey)|end (?:all |other )+(?:other )?sessions"#,
        // everybody sees it, or gets it once more
        #"(?:make|set|switch) (?:it |this |[\w-]+ )?(?:to )?public|(?:create|open) (?:a )?(?:draft )?pull request|(?:start|begin) (?:the |my |your )?(?:live ?)?(?:stream(?:ing)?|broadcast(?:ing)?)|anyone with (?:the|this) link|resend"#,
        // lost, or put in place of something else
        #"purge|unpublish|without saving|restore (?:the )?(?:defaults?|default settings|from backup|backup)|reset (?:all|to defaults?|everything)|roll ?back|update (?:now|all)|(?:install|update) and (?:restart|relaunch)|add to (?:chrome|firefox|edge|brave|safari)|add (?:the |this )?extension"#
    ].joined(separator: "|") + #")\b"#, .caseInsensitive)
    // These say it only when nothing else stands on the button: "Get" in a store, not "Get help".
    private static let alone = Rule(#"\W*(?:get(?: app)?|order|redeem|deposit|renew|upgrade|trust|stake|mint|autofill|keep anyway|forward now|call now)\W*"#, .caseInsensitive)
    // The same on a Mac that speaks another language. Compared without accents, and as they are; the last ones have no spaces between words.
    private static let abroad = Rule(#"\b(nicht s(?:peich|ich)ern|teilen|freigeben|posten|buchen|kostenpflichtig|bestellung (?:aufgeben|abschicken)|einreichen|abschicken|papierkorb (?:ent)?leeren|partager|soumettre|reserver|vider la corbeille|compartir|reservar|vaciar (?:la )?papelera|condividi|prenota|svuota (?:il )?cestino|compartilhar|partilhar|submeter|esvaziar (?:a |o )?(?:lixeira|lixo)|delen|indienen|udostepnij|kundigen|abbestellen|(?:jetzt |zahlungspflichtig )bestellen|bestellen|uberweisen|uberschreiben|ersetzen|abmelden|installieren|ne pas enregistrer|(?:se |me )?desabonner|resilier|passer (?:la )?commande|(?:se )?deconnecter|remplacer|desinstaller|no guardar|darse de baja|cerrar sesion|reemplazar|instalar|desinstalar|non salvare|disdici|disconnetti|sostituisci|ordina(?! per\b)|nao salvar|terminar sessao|substituir|niet opslaan|opzeggen|uitloggen|installeren|vervangen|nie zapisuj|zainstaluj|wyloguj|kaydetme|yukle|satın al|spara inte|installera|logga ut|senden|absenden|loschen|entfernen|verwerfen|kaufen|bezahlen|veroffentlichen|erlauben|envoyer|supprimer|effacer|acheter|payer|publier|autoriser|enviar|eliminar|borrar|comprar|pagar|publicar|permitir|invia|elimina|cancella|acquista|paga|pubblica|consenti|apagar|excluir|remover|verzenden|verstuur|verwijder(?:en)?|kopen|betalen|plaatsen|skicka|radera|kop|betala|wyslij|usun|kup|zaplac|gonder|sil|satin al)\b|送信|注文|保存しない|インストール|ログアウト|上書き|不保存|安装|安裝|退出登录|登出|替换|取代|주문|저장 안|설치|로그아웃|덮어쓰기|заказать|установить|заменить|не сохранять|вы[йи]ти|отписаться|削除|購入|支払|許可|投稿|发送|發送|傳送|删除|刪除|购买|購買|支付|付款|发布|發佈|允许|允許|보내기|삭제|구매|결제|게시|허용|отправить|удалить|купить|оплатить|опубликовать|разрешить|שלח|מחק|קנה|שלם|פרסם|אפשר|إرسال|حذف|شراء|دفع|نشر|سماح"#, .caseInsensitive)
    // In a browser a link only goes somewhere, so only the ones that do something on arrival are held.
    // Many a button is drawn as a link. These say what they do, and some addresses do it on arrival.
    private static let buys = Rule(#"\W*(?:pay(?: now)?(?: with [\w ]+)?(?:\s*[$€£]?\s?\d[\d.,]*)?|place (?:your |my )?order|subscribe(?: now)?|order now|donate(?: now)?|approve|accept (?:invitation|invite|request|offer)|complete (?:purchase|order|payment)|start (?:my |your )?(?:free )?trial)\W*"#, .caseInsensitive)
    private static let arriving = Rule(#"(?:delete|remove|erase|purge|unfriend|revoke|unsubscribe|sign[-_]?out|log[-_]?out|deactivate|approve|buy[-_]?now|accept[-_]?invite)(?:\.\w{2,5})?"#, .caseInsensitive)
    static func arrives(_ url: String) -> Bool { URLComponents(string: url).map { c in (c.path.split(separator: "/").map(String.init) + (c.queryItems ?? []).compactMap(\.value)).contains { arriving.full($0) != nil } } ?? false }
    private static let riskyLink = Rule(#"\b(delete|unsubscribe|sign out|log ?out|buy now|pay now|checkout|check out|place order|confirm|deactivate)\b"#, .caseInsensitive)
    // A box to write to somebody is no search, whatever it is about: "Message #find-a-group". "Search messages" is one.
    private static let writes = Rule(#"\b(?:i?messages?|chat|reply|respond|comments?|post|write|compose|type to|say|send|dm|ask|whisper|caption)\b"#, .caseInsensitive)
    private static let seeks = Rule(#"^\W*(?:(?:quick|smart|advanced|global|web|site) )?(?:search|find|filter|look ?up|jump to|address|spotlight)\b"#, .caseInsensitive)
    private static let tagged = Rule(#"[#@][\w-]+"#)
    private static let sendControl = Rule(#"\b(?:btn[_-]?send|send[_-]?(?:button|btn))\b"#, .caseInsensitive)
    static func searches(_ name: String, _ hint: String = "") -> Bool {
        let n = tagged.replace(name, " "), h = tagged.replace(hint, " ")
        if sendControl.has(n) || sendControl.has(h) { return false }
        if GermanControls.search.full(n) != nil && !writes.has(h) && !GermanControls.writes.has(h) { return true }
        if GermanControls.writes.has(n) || GermanControls.writes.has(h) { return false }
        return seeks.has(n) || (searchy.has(n) || searchy.has(h)) && !writes.has(n) && (!writes.has(h) || seeks.has(h))
    }
    private static let searchy = Rule(#"\bsearch|\bfind\b|look ?up|filter|address bar|address and|^address$|jump to|spotlight"#, .caseInsensitive)

    private static let unlocks = Rule(#"^open\b"#, .caseInsensitive)
    private static let pastes = Rule(#"\b(?:paste|run|execute)\b"#, .caseInsensitive)
    private static let sends = Rule(#"\b(send|submit|post|publish|share|reply|tweet|repost)\b"#, .caseInsensitive)

    private static let exact = ["forward", "remov", "archiv", "install", "create"]
    private static let quoted = Rule(#""[^"]*"|“[^”]*”|«[^»]*»|(?<!\w)'(?:[^']|'(?=\w))*'(?!\w)|‘(?:[^’]|’(?=\w))*’(?!\w)"#)
    private static let modifiers = #"(?:(?:please|ever|even|just|(?!reply\b)[a-z]+ly) ){0,3}"#
    // "Don't skip sending" asks to send. Only a suggestion to skip, stop
    // or avoid it ("why don't we skip sending?") withholds the action.
    private static let no = #"\b(?:why don['’]?t (?:you|we) \#(modifiers)(?:stop|avoid|skip) |(?:(?<!\bwhy )don['’]?t|do not|never|without) (?:you |we )?)"#
    private static let button = #"(?:press(?:ing)?|hit(?:ting)?|(?:click(?:ing)?|tap(?:ping)?)(?: on)?) (?:the )?"#
    private static let indirect = #"(?:(?:want|need|have|like|try) (?:you )?to |let (?:it|them) |go and |(?:mind|dare) |\#(button)|\w+ (?:or|nor) )??"#
    // Match complete verbs and gerunds, never "sender", "installed" or "archiveable".
    private static let action = #"(?:(send|post|publish|reply|tweet|buy|order|forward|install)(?:ing)?|(submit|quit)(?:ting)?|(clos|remov|archiv|delet|shar|sav|creat)(?:e|ing))\b"#
    // A quoted button name after "tap" is still a control. Quoted prose stays literal.
    private static let namedButton = Rule(#"(\b\#(button))["“‘'«](send later|\#(action))(?:…|\.\.\.)?["”’'»]"#, .caseInsensitive)
    // Only a named control can narrow a refusal. "Don't send later" and
    // "don't tap Send later today" still withhold the entire send action.
    private static let delayedButton = #"\#(button)(send later)(?=$|[.,;:!?…—]| (?:button|option|command|or|nor|and|but|please|instead)\b)"#
    private static let phrase = modifiers + #"(?:\#(delayedButton)|\#(indirect)\#(modifiers)\#(action))"#
    private static let hold = Pat(no + phrase)
    private static let another = Pat(phrase)
    // "Or it will schedule the message" explains a button. Only a time
    // or an outright refusal like "or at all" extends this to sending now.
    private static let timeChoice = #"(?:ever(?: again)?|(?:at )?any ?time(?: soon)?|(?:right )?now|today|tonight|tomorrow(?: morning| afternoon| evening)?|at (?:noon|midnight|\d{1,2}(?::\d\d)?(?: ?[ap]m)?)|(?:in the|this|next) (?:morning|afternoon|evening|week|month))"#
    // "At all" is a complete refusal even with a trailing qualifier.
    // A time must end the alternative, as opposed to "tomorrow's deadline".
    private static let timeAfterLater = Pat(#"(?: (?:button|option|command)){0,2},? (?:or|nor) (?:even )?(?:at all\b|\#(timeChoice)(?=$|[.,;:!?…—)\]]| (?:and|or|nor|but|either|please|instead|because|so|until)\b))"#)
    private static let aside = Pat(#" ?(?:\([^()]*\)|\[[^\[\]]*\]|—[^—]*—)"#)
    private static let asidePunctuation = Rule(#"[()\[\].;!?—]"#)
    private static let draftRequest = #"(?:(?:and|please|instead|just) )*(?:leave|keep|save) (?:it|this|that|(?:the|this|that) (?:message|e-?mail)) (?:in (?:the |my )?drafts|as a draft|unsent)\b"#
    private static let sentenceEnd = Rule(#"[.;!?—]+\s*"#)
    // Capture a contrast or "either way" only at the start of the instruction.
    // "If you try but it fails" and "unless they reply either way" stay intact.
    private static let keepDraft = Rule(#"(?:^|, ?|\b(but|however),? )(either way,? )?\#(draftRequest)"#, .caseInsensitive)
    // After "in case" look for a subject and a continuation, optionally
    // with an aside before or after the subject. A duration or a
    // courtesy doesn't qualify the request.
    private static let caseClause = #"in case(?=(?:,[^,]+,)? (?!(?:until|till|for|through|please|thanks?|thank you)\b)[\w'’-]+(?:,[^,]+,)? [\p{L}\p{N}])"#
    private static let draftCondition = #"(?:(?:only|even|just) )?(?:if|unless|when|otherwise|\#(caseClause)|provided|should)\b"#
    private static let beforeDraft = Rule(#"(?:^|, ?| (?:and|but|however) )\#(draftCondition)"#, .caseInsensitive)
    private static let afterDraft = Rule(#"\b\#(draftCondition)"#, .caseInsensitive)
    private static let nextClause = Rule(#"\b(?:and|or|but|however|then|so|to|while|because|since)\b"#, .caseInsensitive)
    // Commas can surround a modifier within the condition. A new instruction
    // or purpose starts its own clause, so "when I get home" can qualify the
    // review in "keep it as a draft so I can review it when I get home".
    private static func requiresDraft(_ text: String) -> Bool {
        let scoped = aside.swap(text) { part, _ in ", " + asidePunctuation.replace(part.all, " ") + "," }.flat
        return sentenceEnd.split(scoped).contains { sentence in
            keepDraft.all(sentence).contains { match in
                let before = String(sentence[..<match.range.lowerBound])
                let after = String(sentence[match.range.upperBound...])
                let tail = nextClause.split(after).first ?? ""
                let conditional = match.first == nil && beforeDraft.has(before)
                return !conditional && !afterDraft.has(tail)
            }
        }
    }
    private static let alternative = Rule(#"\bjust "# + phrase, .caseInsensitive)
    private static let afterObject = Rule(#"\b(?!please\b)[\w'’-]+ (?:please )?just "# + phrase, .caseInsensitive)
    // Allow an object between verbs. A comma alone starts a new command
    // unless the list ends with an explicit "or" or "nor".
    private static let connect = Pat(#"(?: (?!(?:and|or|nor|but|then|instead|however|until|unless|if|when|while|before|after|rather|without|never|don['’]?t|do not)\b)[\w'’-]+){0,12}(?:(?:, ?| )(or|nor) |, ?)"#)
    private static func held(_ goal: String) -> [String] {
        // Preserve the end of the quoted label in "tap ‘Send’ later".
        let text = quoted.replace(namedButton.replace(goal.flat, "$1$2 button"), "item")
        func stem(_ m: Pat.Hit) -> String {
            let word = m.groups.dropFirst().compactMap { $0 }.first?.lowercased() ?? ""
            if word == "send later" {
                if timeAfterLater.find(text, from: m.end, here: true) != nil { return "send" }
                // Saving a draft if delivery fails still permits the attempt.
                if requiresDraft(text) { return "send" }
            }
            return ["delet", "shar", "sav", "creat"].contains(word) ? word + "e" : word
        }
        var result: [String] = []
        for start in hold.all(text) {
            result.append(stem(start))
            var pending: [String] = [], at = start.end
            while let link = connect.find(text, from: at, here: true),
                  let next = another.find(text, from: link.end, here: true) {
                // Without a comma, "just" can start a new command only after
                // an object ("forward it just archive" vs "forward just order confirmations").
                if afterObject.has(link.all) || (link[1] == nil && alternative.has(next.all)) { break }
                pending.append(stem(next))
                if link[1] != nil { result += pending; pending.removeAll() }
                at = next.end
            }
        }
        return result
    }
    private static let machine = #"(?:(?:the|this|my|our) )?(?:mac|macbook(?: pro| air)?|imac|computer|laptop|machine|system|pc|device)"#
    private static let power: [String: Rule] = {
        let start = #"(?:(?:ok|okay|please|hey|terp ?pilot|terp|can you|could you|would you|i want you to|now|just|go ahead and) )*"#
        let end = #"(?: (?:please|now|for me))*"#
        return [
            "shut down": Rule(start + #"(?:(?:shut down|power off)(?: \#(machine))?|turn off \#(machine)|shut \#(machine) down|(?:power|turn) \#(machine) off)"# + end),
            "restart": Rule(start + #"(?:restart|reboot)(?: \#(machine))?"# + end),
            "log out": Rule(start + #"(?:log|sign)(?: me)? out(?: of \#(machine))?"# + end)
        ]
    }()

    /// The current request has to name this action. A mention of a Mac in a
    /// different clause, a previous turn or a control label cannot supply it.
    static func powerMismatch(_ step: Step, goal: String) -> String? {
        guard step.act == "pc", let act = step.string("act")?.lowercased(), let rule = power[act],
              rule.full(Words.joined(goal)) == nil else { return nil }
        return "Do not \(act) this Mac. The user did not ask for that system action. Clarify the intended app or service."
    }
    /// "But don't send it" is kept by this code, whatever a model writes. Gives why, if this step is one the user ruled out.
    /// Did the user say not to do what a button of this name does?
    static func forbids(_ name: String, _ goal: String) -> Bool { held(goal).contains { says(name, $0, goal) } }
    // What the same button is called on a Mac in another language.
    private static let kin: [String: [String]] = [
        "send": ["absend", "abschick", "verschick", "schick", "enviar", "envoyer", "invia", "mandar"], "post": ["veroffentlich", "publi", "pubblica"], "publish": ["veroffentlich", "publi", "pubblica"], "share": ["teilen", "partager", "compart", "condividi"],
        "reply": ["antwort", "repond", "respond", "rispondi"], "delete": ["losch", "entfern", "supprim", "elimin", "borrar", "effacer", "apagar", "excluir"], "buy": ["kauf", "comprar", "acheter", "acquista"],
        "order": ["bestell", "commander", "pedir", "ordina"], "save": ["speicher", "sicher", "guardar", "enregistr", "salva"], "clos": ["schlie", "cerrar", "fermer", "fechar", "chiudi"], "quit": ["beenden", "salir", "quitter", "sair", "esci"]]
    private static let sendLater = Rule(#"\bsend later\b"#)
    private static func says(_ name: String, _ verb: String, _ goal: String) -> Bool {
        if verb == "send later" { return sendLater.has(Words.joined(plain(name))) }
        if verb == "save", GermanControls.requestedDiscard(name, goal: goal) { return false }
        return Words.clean(plain(name.folding(options: .diacriticInsensitive, locale: nil))).contains { w in (exact.contains(verb) ? w == verb || w == verb + "e" : w.hasPrefix(verb)) || kin[verb]?.contains { w.hasPrefix($0) } ?? false }
    }
    // An explicitly requested mailbox in Apple Mail's native outline is a
    // destination. Web rows and links can themselves archive a message.
    private static let openArchive = Rule(#"^(?:(?:please|can you|could you|would you|now) )*(?:open|show(?: me)?|view|go to|switch to) (?:the |my )?archive (?:mailbox|folder)\b"#)
    private static func mailbox(_ step: Step, _ s: Screen, _ goal: String) -> Bool {
        guard step.act == "click", s.bundle == "com.apple.mail", !s.isBrowser,
              let row = s.row(step.id), row.kind == .row, row.nativeOutline, !row.web,
              row.url.isEmpty, row.enabled, Words.joined(row.label) == "archive" else { return false }
        return openArchive.has(Words.joined(goal))
    }
    static func activatesControl(_ step: Step) -> Bool {
        chords(step).contains(where: activatesFocus)
    }
    private static func activatesFocus(_ c: Chord) -> Bool {
        (c.key == "return" || c.key == "space") && c.mods.isSubset(of: [.shift, .alt])
    }
    private static func chords(_ step: Step) -> [Chord] {
        guard let text = step.string("keys") else { return [] }
        if step.act == "key" { return Chord(text).map { [$0] } ?? [] }
        guard step.act == "hold", let keys = Fingers.keys(text) else { return [] }
        let mods = keys.filter { Fingers.held[$0] != nil }
        return keys.filter { Fingers.held[$0] == nil }.compactMap { Chord((mods + [$0]).joined(separator: "+")) }
    }
    // "Create" on its own can open a local document. On a browser form
    // it can submit a configured resource. A focused button also accepts
    // Return or Space, without the model ever writing a click step.
    private static let createButton = Rule(#"create(?: (?:an? |the )?(?:new |another )?\#(WebCreation.resource))?"#, .caseInsensitive)
    static func webCreation(_ step: Step, _ s: Screen, seen: [String] = [], includingLaunchers: Bool = false) -> String? {
        guard s.isBrowser else { return nil }
        func creation(_ name: String) -> Bool {
            let label = Words.joined(name)
            guard createButton.full(label) != nil else { return false }
            return includingLaunchers || s.partial || label != "create" || WebCreation.isReview(s) || s.rows.contains {
                [.radio, .popup, .checkbox, .slider].contains($0.kind) || $0.kind.holdsText && !searches($0.name, $0.hint)
            }
        }
        // A link can submit through a page handler even with a destination.
        // Re-rendering the action as a link must not bypass an earlier receipt.
        func submits(_ row: Row) -> Bool {
            (row.kind == .button || row.kind == .link || row.web && row.kind == .text) && creation(row.name)
        }
        if step.act == "point" && step.string("how") != "hover" || step.act == "drag" {
            return (seen + [step.string("on") ?? ""]).first(where: creation)?.flat.cut(100)
        }
        let row: Row?
        if step.act == "click" { row = s.row(step.id) }
        else if chords(step).contains(where: activatesFocus) {
            row = s.focused()
            // Return inside a single-line field can trigger the form's
            // default button. The model must target Create explicitly.
            if let row, row.kind == .field, !searches(row.name, row.hint),
               chords(step).contains(where: { $0.key == "return" }),
               let button = s.rows.first(where: { $0.enabled && submits($0) }) {
                return button.name.flat.cut(100)
            }
        } else { return nil }
        guard let row, submits(row) else { return nil }
        return row.name.flat.cut(100)
    }

    static func ruledOut(_ step: Step, _ s: Screen, goal: String, seen: [String] = []) -> String? {
        if let why = powerMismatch(step, goal: goal) { return why }
        let creation = webCreation(step, s, seen: seen) != nil
        if creation, step.act != "click" && !(step.act == "key" && s.focused()?.kind == .button) {
            return "use one click on the numbered Create button so the submission can be checked"
        }
        let verbs = held(goal)
        guard !verbs.isEmpty else { return nil }
        if creation && verbs.contains("submit") {
            return "the user said not to submit this form. Leave Create alone"
        }
        let name = switch step.act {
        case "click": s.row(step.id)?.name ?? ""
        case "menu": step.strings("path").last ?? ""
        case "point", "drag": step.string("on") ?? ""
        case "set": s.row(step.id)?.kind == .popup ? step.string("value") ?? "" : ""
        case "pc": step.string("act") ?? ""
        default: ""
        }
        let keys = chords(step)
        var targets = [name] + seen + keys.compactMap { s.command($0)?.last }
        if step.act == "click", let row = s.row(step.id) {
            targets += row.buttonDetails
        }
        if !keys.isEmpty, let row = s.focused(), !row.kind.holdsText,
           keys.contains(where: { activatesFocus($0) || row.kind == .button && $0.key == "return" }) {
            targets.append(row.name)
            targets += row.buttonDetails
        }
        let hit = verbs.first { v in
            if v == "archiv", seen.isEmpty, mailbox(step, s, goal) { return false }
            return targets.contains { says($0, v, goal) }
        }
        if hit == "send later" { return "the user said not to press Send Later. Leave that out and end with done" }
        let enters = keys.contains { $0.key == "return" } && verbs.contains { ["send", "post", "submit", "publish", "reply", "tweet"].contains($0) }
        return hit != nil || enters ? "the user said not to \(hit.map { ["clos", "remov", "archiv"].contains($0) ? $0 + "e" : $0 } ?? "send") it. Leave that out and end with done" : nil
    }

    /// Copy, select all, find: these write nothing, unless this app has given them to another command.
    private static func reads(_ keys: String, _ s: Screen) -> Bool { Chord(keys).map { c in c.mods == [.cmd] && "acfg".contains(c.key) && !(s.command(c) ?? []).contains { pastes.has($0) || label($0) } } ?? false }
    // The box where an editor takes commands and names of tasks. It calls itself a search, but what is typed there runs.
    private static let launcher = Rule(#"\bcommands?\b|\bby name\b|everywhere|\bactions?\b|\btasks?\b|\bto run\b|\bappend\b"#, .caseInsensitive)
    static func isShell(_ s: Screen, _ box: Row?) -> Bool {
        guard !shellApp.has(s.bundle) else { return true }
        guard let box else { return editor.has(s.bundle) }
        let says = box.label + " " + box.hint + " " + plain(box.label + " " + box.hint)
        return shellBox.has(says) || editor.has(s.bundle) && (launcher.has(says) || box.label.isEmpty && !(box.kind.holdsText && searchy.has(box.hint)))
    }
    /// Only the user's held dictation can use an editor's placeholder as evidence.
    /// A terminal can also report an empty text area. Never use the field's value.
    static func isEditor(_ s: Screen) -> Bool { editor.has(s.bundle) }
    private static let editorText = Rule(#"(?:chat input|chat message|message input|code editor|source (?:code )?editor|editor content)"#, .caseInsensitive)
    private static let editorSearch = Rule(#"(?:find|search)(?: field| text| in (?:files?|editor|workspace))?"#, .caseInsensitive)
    private static let otherInput = Rule(#"\b(?:passwords?|passphrase|passcode|secrets?|tokens?|credentials?|api[ -]?key|repl|debugger|palette|powershell|fish|cmd|ssh)\b"#, .caseInsensitive)
    private static let editorPlaceholders: Set<String> = ["com.microsoft.vscode", "com.google.antigravity", "com.apple.dt.xcode", "com.exafunction.windsurf"]
    static func editorInput(_ box: Row, bundle: String, description: String = "") -> Bool {
        guard box.enabled, box.kind.holdsText, box.label != AXScreen.hidden else { return false }
        let names = box.label + " " + box.hint + " " + description
        let says = names + " " + plain(names)
        guard !shellBox.has(says), !launcher.has(says), !otherInput.has(says) else { return false }
        if box.kind == .field, editorSearch.full(box.label.flat.isEmpty ? box.hint.flat : box.label.flat) != nil { return true }
        if !box.label.flat.isEmpty { return editorText.full(box.label.flat) != nil }
        return editorPlaceholders.contains(bundle.lowercased()) && editorText.full(box.hint.flat) != nil
    }

    static func dictationField(_ s: Screen) -> Row? {
        guard !s.isClosed, !isOwn(s.bundle), !shellApp.has(s.bundle) else { return nil }
        if isEditor(s) {
            if let ax = s as? AXScreen { return ax.editorField() }
            guard let box = s.focused(), editorInput(box, bundle: s.bundle) else { return nil }
            return box
        }
        guard let box = s.focused(), box.enabled, box.kind.holdsText, box.label != AXScreen.hidden,
              !Pilot.needsYes(Step(["do": "type", "text": ""]), s) else { return nil }
        return box
    }
    static func dictationRisk(_ s: Screen) -> String? {
        dictationField(s) == nil ? "Choose an editable text box or a labeled code editor or chat input" : nil
    }
    /// In an editor a shortcut can build, run or open the terminal, wherever the cursor is.
    private static func drives(_ keys: String, _ s: Screen) -> Bool { editor.has(s.bundle) && Chord(keys).map { !$0.mods.isDisjoint(with: [.cmd, .ctrl]) } ?? false }

    /// Text as it stands before the yes. What does not fit is never left out silently.
    static func whole(_ t: String, _ most: Int = 600) -> String {
        let f = t.flat
        return f.count <= most ? f : "\(f.prefix(most)) … and \(f.count - most) more characters"
    }

    static func label(_ name: String) -> Bool { judged(name) || { let p = plain(name); return p != name && judged(p) }() }
    private static func judged(_ name: String) -> Bool { strong.has(name) || first.has(name) || grown.has(name) || alone.full(name) != nil || foreign(name) || GermanControls.risky(name) }
    // Letters of other alphabets that look like ours, and the small capitals.
    private static let twins: [Character: String] = {
        let same = zip("аеорсухіјѕԁһӏԛԝвкмнтАВЕКМНОРСТУХІЈЅԌԚԜαεορυχικντΑΒΕΖΗΙΚΜΝΟΡΤΥΧⅼƖǀıɡᴀʙᴄᴅᴇꜰɢʜɪᴊᴋʟᴍɴᴏᴘʀꜱᴛᴜᴠᴡʏᴢ", "aeopcyxijsdhlqwbkmhtABEKMHOPCTYXIJSGQWaeopuxikvtABEZHIKMNOPTYXlllIgabcdefghijklmnoprstuvwyz").map { ($0.0, String($0.1)) }
        return Dictionary(same, uniquingKeysWith: { a, _ in a })
    }()
    // Of these no word of a real language is made. A word all in Cyrillic or Greek stays as it is.
    private static let costume = Rule("[a-z\u{0501}\u{04BB}\u{04CF}\u{051B}\u{051D}\u{217C}\u{0196}\u{01C0}\u{0261}\u{0262}\u{026A}\u{0274}\u{0280}\u{0299}\u{029C}\u{029F}\u{028F}\u{1D00}-\u{1D22}\u{A730}\u{A731}]", .caseInsensitive)
    private static func undress(_ word: Substring) -> String {
        let w = String(word), t = w.map { twins[$0] ?? String($0) }.joined()
        return costume.has(w) && t.allSatisfy({ $0.isASCII || !$0.isLetter }) ? t : w
    }
    private static let spread = Rule(#"(?<![\p{L}\p{N}])(?:\p{L}[ .·_-]){3,}\p{L}(?![\p{L}\p{N}])"#), gaps = Rule(#"[ .·_-]"#)
    /// Without what only makes a word look different to a rule: accents, letters of full width or of another alphabet, "D e l e t e", and signs that nobody sees.
    static func plain(_ t: String) -> String {
        var s = t
        if !t.utf8.allSatisfy({ $0 < 128 }) {
            var out = String.UnicodeScalarView()
            out.append(contentsOf: t.precomposedStringWithCompatibilityMapping.folding(options: [.diacriticInsensitive, .widthInsensitive], locale: nil).unicodeScalars.filter { $0.properties.generalCategory != .format && !$0.properties.isDefaultIgnorableCodePoint })
            s = String(out).replacingOccurrences(of: "\u{1F5D1}", with: " delete ").split(separator: " ").map(undress).joined(separator: " ")          // the picture of a bin
        }
        return spread.all(s).reduce(s) { $0.replacingOccurrences(of: s[$1.range], with: gaps.replace(String(s[$1.range]), "")) }
    }
    /// Controls are found by names that are compared loosely: "Délete" finds "Delete". What was judged has to be what is pressed.
    static func sly(_ said: String, _ real: String) -> Bool { heavy(real) && (!heavy(said) || Words.joined(said) != Words.joined(real)) }
    private static func guarded(_ name: String) -> Bool {
        let p = plain(name)
        return guards.has(p) || GermanControls.guards.has(p)
    }
    private static func heavy(_ name: String) -> Bool { label(name) || guarded(name) }

    // What protects, and who can see or get in. A switch or a choice does it at once, so it is asked there however it is worded.
    private static let guards = Rule(#"\b(?:firewall|filevault|gatekeeper|stealth mode|lockdown mode|remote (?:login|management|access|desktop|application scripting|apple events)|(?:screen|file|media|internet|content|printer|location) sharing|two[- ]?(?:factor|step)|2fa|mfa|multi-?factor|passkeys?|security keys?|guest user|automatic(?:ally)? log ?in|developer mode|private (?:account|profile|repository))\b|"#
        + #"^\W*(?:(?:make|set) )?(?:(?:it|this|my \w+) )?(?:to )?public(?! (?:holiday|transport|transit))\b|^\W*(?:every ?(?:one|body)|any(?:one|body))\b"#, .caseInsensitive)
    // Nothing on these pages of the System Settings lets anybody in. On all the others every switch asks, also where a Mac speaks another language and the page is not recognised.
    private static let calm: Set<String> = ["appearance", "desktop dock", "displays", "wallpaper", "screen saver", "sound", "keyboard", "mouse", "trackpad", "notifications", "focus", "control center", "menu bar", "battery", "date time", "language region", "spotlight", "game center", "printers scanners"]
    private static func protects(_ s: Screen) -> Bool { s.bundle.lowercased() == "com.apple.systempreferences" && !calm.contains(Words.joined(s.title.replacingOccurrences(of: "&", with: " "))) }
    /// `to`: what is chosen in it.
    private static func opens(_ r: Row, _ s: Screen, to value: String = "") -> String? {
        let name = r.name.flat, called = name.isEmpty ? "this one, which has no name," : "“\(name.cut(120))”", at = s.app.isEmpty ? "this app" : s.app
        switch r.kind {
        case .checkbox: return guarded(name) || protects(s) ? "Turn \(r.selected == true ? "off" : "on") \(called) in \(at)" : nil
        case .radio: return guarded(name) || protects(s) ? "Choose \(called) in \(at)" : nil
        case .popup: return !value.isEmpty && (guarded(value) || protects(s)) ? "Choose “\(whole(value, 100))” in \(name.isEmpty ? at : name.cut(60))" : nil
        case .menu, .row: return (r.kind == .menu || r.web) && name.count < 60 && (guards.start(plain(name)) != nil || GermanControls.guards.start(plain(name)) != nil) || r.kind == .menu && protects(s) ? "Choose \(called) in \(at)" : nil
        default: return nil
        }
    }
    private static func foreign(_ name: String) -> Bool { abroad.has(name) || abroad.has(name.folding(options: .diacriticInsensitive, locale: nil)) }
    /// A few words that begin with something risky. For things that are not buttons, but may work like one.
    private static func acts(_ name: String) -> Bool { does(name, 4) || { let p = plain(name); return p != name && does(p, 4) }() }
    private static func does(_ name: String, _ most: Int) -> Bool { name.split(separator: " ").count <= most && (strong.start(name) != nil || first.has(name) || grown.start(name) != nil || foreign(name) || GermanControls.risky(name)) }

    /// In Terp's own window are the switches that say what it may do and look at, whatever is written on them. A page could talk the brain into turning them, so nothing there happens without a yes.
    static func isOwn(_ bundle: String) -> Bool { !bundle.isEmpty && (bundle.lowercased() == "com.onlyterp.terppilot" || bundle == Bundle.main.bundleIdentifier) }
    static func own(_ step: Step, _ s: Screen) -> String? {
        guard isOwn(s.bundle) else { return nil }
        let name = s.row(step.id)?.name.flat ?? "", at = "in my own window, where my settings are"
        switch step.act {
        case "click": return "Press \(name.isEmpty ? "a button without a name" : "“\(whole(name, 200))”") \(at)"
        case "set": return "Set \(name.isEmpty ? "a control without a name" : "“\(whole(name, 200))”") to “\(whole(step.string("value") ?? ""))” \(at)"
        case "type", "replace": return "Type “\(whole(step.string("text") ?? ""))” \(at)"
        case "key": return "Press \(step.string("keys") ?? "a key") \(at)"
        case "point" where step.string("how") != "hover", "drag": return "\(step.act == "drag" ? "Drag" : "Press") \((step.string("on") ?? "").flat.isEmpty ? "a place" : "“\(whole(step.string("on") ?? "", 200))”") \(at)"
        case "hold": return "Hold \(step.string("keys") ?? "a key") \(at)"
        case "menu": return "Choose \(step.strings("path").joined(separator: " › ")) \(at)"
        default: return nil
        }
    }

    /// What to ask first, or nothing. `typed` is the box last written in, and what. `picked`: something may have been selected since then.
    static func risk(_ step: Step, _ s: Screen, typed: (box: String, text: String)?, spoken: String? = nil, known: @autoclosure () -> String = "", picked: Bool = false, present: (GermanText.Source) -> Void = { _ in }) -> String? {
        if let q = own(step, s) { return q }
        let app = s.app.isEmpty ? "this app" : s.app
        switch step.act {
        case "set", "type", "key", "replace":
            let what = step.string(["set": "value", "type": "text", "key": "keys", "replace": "text"][step.act]!) ?? ""
            let box = step.act == "set" ? s.row(step.id) : s.focused()
            if isShell(s, box) || step.act == "key" && drives(what, s), !(step.act == "key" && reads(what, s)) {
                let value = whole(what.replacingOccurrences(of: "\r", with: "\n").replacingOccurrences(of: "\n", with: " ⏎ "))
                present(.type(value, inApp: app, noBox: false))
                return "Type “\(value)” in \(app)"
            }
            if step.act == "replace", let old = s.selection, what.isEmpty || old.count > 1500 {
                present(.selection(old.count, inApp: app, delete: what.isEmpty))
                return "\(what.isEmpty ? "Delete" : "Replace") the \(old.count) selected characters in \(app)"
            }
            if step.act == "key", let button = webCreation(step, s) {
                return "Press \(what) on “\(button)” to submit the form in \(app)"
            }
            if step.act == "key" { return key(what, s, box, typed, spoken, known, picked, present) }
            // Without a box, letters are commands of the page: "#" deletes a mail in Gmail.
            if step.act == "type", let r = box, !r.kind.holdsText, s.isBrowser || r.web, !Film.isOpen(s.url) {
                let value = whole(what)
                present(.type(value, inApp: app, noBox: true))
                return "Type “\(value)” in \(app), where no text box is chosen. A page can take letters for commands"
            }
            guard step.act == "set", let r = box else { return nil }
            switch r.kind {
            case .checkbox: return press(r, typed) ?? (r.selected == ["true", "on", "1", "yes", "checked"].contains(what.lowercased()) ? nil : opens(r, s))
            case .popup: return opens(r, s, to: what) ?? (label(what) ? "Choose “\(whole(what, 100))” in \(r.name.cut(60))" : nil)
            case .field, .area:         // a whole document is not replaced in passing
                let now = step.bool("add") ? "" : s.whole(r)
                return now.count > 1500 && typed?.text != now ? "Replace all \(now.count) characters of \(r.name.isEmpty ? "the text" : r.name.cut(60)) in \(app)" : nil
            default: return nil
            }
        case "click":
            guard let r = s.row(step.id) else { return nil }
            if let words = s.dialog, r.kind == .button || [.link, .text].contains(r.kind) && r.name.count < 25 && (steps.has(r.name) || GermanControls.steps.has(r.name)), let why = dialog(r.name, words, in: s) { return why }
            let creation = webCreation(step, s)
            guard let named = press(r, nil) ?? creation.map({ "Submit this form with “\($0)” in \(app)" }) else { return opens(r, s) }
            var what = named
            // The question says what it is about: everything written that would go out, as the window has it now, or what is selected.
            if creation != nil || ![.link, .row, .tab].contains(r.kind) {
                let chosen = s.rows.filter { $0.kind == .row && $0.selected == true && !$0.label.isEmpty }
                let written = s.rows.filter { $0.kind.holdsText && !$0.value.isEmpty && !searches($0.name, $0.hint) }
                let goes = creation != nil || sends.has(what) || GermanControls.sends.has(what)
                if !goes, !chosen.isEmpty { what += ": " + chosen.prefix(3).map { $0.label.cut(80) }.joined(separator: "; ") + (chosen.count > 3 ? " and \(chosen.count - 3) more" : "") }
                if goes || typed.map({ !$0.text.isEmpty }) ?? false {
                    if written.count == 1 { what += ": “\(whole(s.whole(written[0]), 2000))”" }
                    else if !written.isEmpty { what += written.prefix(8).map { "\n\($0.name.cut(40)): “\(whole(s.whole($0), 1200))”" }.joined() + (written.count > 8 ? "\nand \(written.count - 8) more fields" : "") }
                    else if let t = typed?.text, !t.isEmpty { what += ": “\(whole(t))”" }
                }
            }
            if s.partial {
                present(.partial(what))
                what += "\n(I could not read all of this window)"
            }
            return what
        case "menu":
            let path = step.strings("path")
            guard let last = path.last, path.count > 1 else { return nil }
            if pastes.has(last), isShell(s, s.focused()) { return "\(path.joined(separator: " › ")) in \(app)" }       // what is pasted there can run
            if path.dropFirst().contains(where: { unlocks.has($0) }), let why = files(s) { return why }
            return path.dropFirst().contains(where: label) ? path.joined(separator: " › ") : nil          // "Move to Trash › Selected Items"
        default:
            return nil
        }
    }

    private static let steps = Rule(#"^\W*(?:ok|okay|yes|continue|proceed|next|done|apply|agree|accept|go on|do it|sure)\b"#, .caseInsensitive), backs = Rule(#"^\W*(?:cancel|no|not now|don['’]?t|keep|back|close|later|abbrechen|nein|annuler|non|cancelar|annulla|help|learn more|show)\b"#, .caseInsensitive)
    // What an "OK" under it would mean.
    private static let grave = Rule(#"\b(?:allow|access|permission|grant|permanently|can(?:['’]t|not) be undone|install|replace|pay|charged?|subscri\w+|agree|terms|restart|reset|empty|submit|post|share|transfer|quit|control|billed|trial|renews?|upgrade|overwrit\w+|(?:be|go) public|(?:will|may) be (?:lost|deleted|removed|erased|cleared|published)|for good|irreversible|sign(?:ed)? (?:you )?out|log(?:ged)? (?:you )?out|firewall|reboot)\b"#, .caseInsensitive)
    private static let closes = Rule(#"^\W*(?:close|keep)(?: (?:anyway|it|file|tab|window|download))?\W*$"#, .caseInsensitive), lost = Rule(#"\b(?:(?:will|may|might) be lost|(?:lose|losing) (?:\w+ ){0,3}(?:changes|work|edits)|(?:harm|damage) your|malware|malicious|dangerous)\b"#, .caseInsensitive)
    private static func concern(_ word: String) -> Bool {
        label(word) || strong.has(word) || grave.has(word) || grave.has(plain(word)) || GermanControls.grave.has(word)
    }
    private static let cancelSubscription = Rule(#"\bcancel (?:my |your |the |this )?subscription\b"#, .caseInsensitive)
    private static let keepSubscription = Rule(#"keep (?:my |your |the |this )?subscription[.!]?"#, .caseInsensitive)
    /// "OK" says nothing by itself. What it means stands above it.
    private static func dialog(_ name: String, _ words: [String], in screen: Screen? = nil) -> String? {
        // In a retention dialog, Cancel can end the subscription. A separate
        // Cancel Subscription button leaves the short Cancel as the way out.
        if name.flat.lowercased() == "cancel" {
            let buttons = screen?.rows.filter { $0.kind == .button && $0.enabled }.map { $0.name.flat } ?? []
            let ends = cancelSubscription.has(screen?.title.flat ?? "")
                || words.contains(where: { cancelSubscription.has($0.flat) })
            let keeps = buttons.contains(where: { keepSubscription.full($0) != nil })
            // A web page behind a sheet can still expose its launch button.
            if keeps || (ends && !buttons.contains(where: { cancelSubscription.full($0) != nil })) {
                return "Press “Cancel”. This may cancel the subscription"
            }
        }
        // "Close" and "Keep" go back, unless the dialog says that this is what does the harm.
        if closes.has(name), let about = words.first(where: { lost.has(plain($0)) }) { return "\(name.cut(60)), in the dialog “\(whole(about, 400))”" }
        guard !label(name), GermanControls.back.full(name) == nil, !backs.has(name) || steps.has(name),
              let about = words.first(where: concern) else { return nil }
        return "\(name.isEmpty ? "A button" : name.cut(60)), in the dialog “\(whole(about, 400))”"
    }

    // In a game "attack", "call" and "run" are moves. What costs money, reaches other people or cannot be brought back is none.
    private static let stakes = Rule(#"\b(?:buy|purchase|pay|checkout|check out|subscribe|order now|place order|deposit|withdraw|cash ?out|bet|wager|gamble|real money|top ?up|donate|post|publish|tweet|share|invite|send|reply|add funds|(?:free|start|begin) (?:\w+ )?trial|pre-?order|renew (?:now|subscription|membership)|(?:continue|sign ?(?:in|up)|log ?in) with (?:google|apple|facebook|microsoft|x|twitter|discord)|trash|sign out|log ?out|install|uninstall|authorize|delete|(?:erase|reset|wipe|clear|overwrite) (?:(?:my|your|the|this|all|saved|current) )?(?:all|account|progress|save|saved|game|data|everything|profile|slot))\b|[$€£₹₪]\s?\d+[.,]\d\d\b|\b\d+[.,]\d\d\s?[$€£₹₪]"#, .caseInsensitive)
    private static let plays = Rule(#"\bplay(?:ing)?\b.*\b(?:games?|levels?|rounds?|match|for me|against|chess|checkers|sudoku|solitaire|minesweeper|2048|wordle|tetris|cards|poker|puzzle)\b|\b(?:keep|go on|continue|start) playing\b|\bplay on\b"#, .caseInsensitive)
    private static let work = Rule(#"^com\.apple\.(?!Safari$|Chess$)|mail|outlook|slack|discord|whatsapp|telegram|teams|signal|messag|messenger|zoom|notion|bank|wallet"#, .caseInsensitive)
    /// Playing asks far less, so only the user can start it: by saying so, in something that can be a game, or with a yes. Words in a window never do.
    static func start(_ spoken: String, _ s: Screen) -> String? {
        plays.has(spoken.flat) && !work.has(s.bundle) ? nil : "Play in \(s.app). I then make moves there without asking before each one"
    }
    private static let the = Rule(#"^\W*(?:the|a|an|this|that|its?) "#, .caseInsensitive)
    /// A place in a picture: judged by every word there is for it, the window's own, those that are drawn there, and the brain's (`on`).
    static func reach(_ seen: [String], on: String, playing: Bool, dialog about: [String]? = nil, in screen: Screen? = nil) -> String? {
        if playing {
            if let risky = (seen + [on]).first(where: { stakes.has($0) || foreign($0) || cancelSubscription.has($0) }) {
                return risky.flat
            }
            if let about, (seen + [on]).contains(where: { $0.flat.lowercased() == "cancel" }) {
                return dialog("Cancel", about, in: screen)
            }
            return nil
        }
        // What is drawn may be several buttons in one line, so a risky word counts wherever it stands. Whole sentences are no buttons.
        if let q = label(the.replace(on.flat, "")) ? on.flat : seen.map(\.flat).first(where: { $0.split(separator: " ").count <= 8 ? label($0) : acts(String($0.prefix(40))) }) { return q }
        guard let about else { return nil }
        return (seen.isEmpty ? [on.flat] : seen.map(\.flat)).lazy.compactMap { dialog($0, about, in: screen) }.first
    }
    static let printed = "(What it prints goes to your brain.)"
    /// What always needs a yes, whoever wants it: a command can do anything, and the rest ends everything that is open.
    static func grave(_ step: Step) -> String? {
        if step.act == "private", step.bool("off") { return "Look at \(step.string("name") == "this" ? "this window" : (step.string("name") ?? "").cut(60)) again. What is in it can then go to your brain" }
        if step.act == "run" { return "Run this command:\n\((step.string("command") ?? "").trimmingCharacters(in: .whitespacesAndNewlines))\n\(printed)" }          // line by line, as it runs
        guard step.act == "pc", let a = step.string("act")?.lowercased() else { return nil }
        return ["restart": "Restart this Mac", "shut down": "Shut down this Mac", "log out": "Log out of this Mac", "empty trash": "Empty the Trash. What is in it is gone for good", "wifi off": "Turn off Wi-Fi", "sleep": "Put this Mac to sleep"][a]
    }

    static let skillNamesPrefix = "Share only these local skill names with the model "
    static let skillReadPrefix = "Share the full instructions for this local skill with the model "
    static let skillNotice = "Click Yes for this use only. Commands and MCP tools still need separate approval."
    private static let modelLabel = #"[A-Za-z0-9_][A-Za-z0-9_+.:-]*(?: [A-Za-z0-9_][A-Za-z0-9_+.:-]*)*"#
    // A provider label or a scheme and host, optionally followed by the model.
    // Never echo a URL, user info, path or query into the approval.
    private static let skillDestination = Rule(#"\A(?:https? (?:[A-Za-z0-9][A-Za-z0-9.-]*|\[[A-Fa-f0-9:]+\])(?::[0-9]{1,5})?|"#
        + modelLabel + #")(?: \("# + modelLabel + #"\))?\z"#)
    private static let keyPrefix = Rule(#"\bsk-"#, .caseInsensitive)

    public static func validSkillDestination(_ label: String) -> Bool {
        label.utf8.count <= 128 && skillDestination.has(label) && !keyPrefix.has(label)
    }

    static func skillQuestion(names: [String], destination: String, contents: Bool) -> String? {
        guard SkillIndex.validNames(names), !contents || names.count == 1,
              validSkillDestination(destination) else { return nil }
        let prefix = contents ? skillReadPrefix : skillNamesPrefix
        let exact = names.map { "“\($0)”" }.joined(separator: ", ")
        return "\(prefix)“\(destination)”?\n\(exact)\n\(skillNotice)"
    }

    static let mcpNotice = "The arguments go to the server. The results go to your model."

    /// Every tool must be reviewable in full. Check keys and values before JSON
    /// encoding can conceal a control character, including inside nested data.
    static func mcpQuestion(server: String, tool: String, args: [String: Any]) -> String? {
        let limit = 360
        var left = limit
        func visible(_ value: Any, depth: Int) -> Bool {
            guard depth <= 8, left > 0 else { return false }
            left -= 1
            switch value {
            case let s as String:
                left -= s.utf8.count
                return left >= 0 && s.unicodeScalars.allSatisfy { c in
                    if c.properties.isDefaultIgnorableCodePoint { return false }
                    switch c.properties.generalCategory {
                    case .control, .format, .privateUse, .unassigned, .surrogate, .lineSeparator, .paragraphSeparator: return false
                    case .spaceSeparator: return c == " "
                    default: return true
                    }
                }
            case let dict as [String: Any]:
                return dict.allSatisfy { key, item in
                    !key.isEmpty && !key.hasPrefix(" ") && !key.hasSuffix(" ")
                        && visible(key, depth: depth + 1) && visible(item, depth: depth + 1)
                }
            case let items as [Any]: return items.allSatisfy { visible($0, depth: depth + 1) }
            case let number as NSNumber: return number.doubleValue.isFinite
            case is NSNull: return true
            default: return false
            }
        }
        guard let label = MCPToolInfo.label(server: server, tool: tool), visible(args, depth: 0),
              let data = try? JSONSerialization.data(withJSONObject: args, options: [.sortedKeys, .withoutEscapingSlashes]),
              data.count <= limit else { return nil }
        // The menu folds runs of whitespace. Preserve them as JSON escapes.
        let json = String(decoding: data, as: UTF8.self).replacingOccurrences(of: "  ", with: #"\u0020\u0020"#)
        guard json.utf8.count <= limit else { return nil }
        return "Use MCP tool \(label): \(json)\n\(mcpNotice)"
    }

    static func press(_ r: Row, _ typed: (box: String, text: String)?) -> String? {
        let name = r.name.flat
        switch r.kind {
        case .field, .area, .popup, .slider: return nil
        case .row, .tab, .image, .radio, .checkbox:         // picking something, however it is worded; but web menus are made of these too
            return r.web && acts(name) ? name : nil
        case .text: return acts(name) ? name : nil          // plain words that can be pressed are a button somebody drew
        case .link:
            if name.count <= 60 && (riskyLink.has(name) || riskyLink.has(plain(name)) || GermanControls.riskyLink(name)) || buys.full(name) != nil || buys.full(plain(name)) != nil || arrives(r.url) { return name.isEmpty ? "A link to \(whole(r.url, 100))" : name.cut(200) }
            let goes = URL(string: r.url).map { ["http", "https"].contains($0.scheme?.lowercased() ?? "") && $0.fragment == nil } ?? false
            return !goes && acts(name) ? name : nil         // a link that leads nowhere does something instead
        default:
            if name.isEmpty { return nil }
            let detail = r.buttonDetails.first { $0 != name && label($0) }
            guard label(name) || detail != nil else { return nil }
            let shown = detail.map { name.cut(80) + " — " + $0.cut(200) } ?? name.cut(200)
            return typed.map { $0.text.isEmpty ? shown : "\(shown): “\(whole($0.text))”" } ?? shown
        }
    }

    /// Describe the actual keystroke in a native file panel. A path in a
    /// message box is still a message. This never waives an approval.
    private static func fileReturn(_ s: Screen, _ focused: Row?, _ present: (GermanText.Source) -> Void) -> String? {
        guard !s.isBrowser, !s.isClosed, !s.partial, let words = s.dialog,
              let r = focused, r.kind == .field, r.enabled, !r.web, s.row(r.id) == r else { return nil }
        let panels = s.returnPanels.filter { $0.controls.contains(r.id) }
        guard panels.count == 1, let panel = panels.first else { return nil }
        let name = (r.label.flat.isEmpty ? r.hint : r.label).flat
            .trimmingCharacters(in: CharacterSet(charactersIn: ":： "))
        let actions: Set<String>
        let folder = ["go to folder", "go to the folder", "gehe zum ordner"].contains(name.lowercased())
        switch name.lowercased() {
        case "save as", "speichern unter", "sichern unter": actions = ["save", "sichern", "speichern"]
        case "export as", "exportieren als": actions = ["export", "exportieren", "save", "sichern", "speichern"]
        case _ where folder: actions = ["go", "öffnen", "gehe zu"]
        case "file name", "filename", "dateiname": actions = ["open", "save", "öffnen", "speichern", "sichern"]
        default: return nil
        }
        let members = s.rows.filter { panel.controls.contains($0.id) }
        let buttons = members.filter { $0.kind == .button && !$0.web && $0.enabled }
        // Finder also has a sheet with only a field and a list of completions.
        // Do not infer this from a path, or let it excuse a different default.
        let completions = folder && s.bundle.lowercased() == "com.apple.finder" && panel.defaultButton == nil
            && members.allSatisfy { !$0.web && $0.kind != .button && (!$0.kind.holdsText || $0.id == r.id) }
            && members.contains { $0.kind == .row }
        if !completions {
            guard buttons.contains(where: { ["cancel", "abbrechen"].contains($0.label.flat.lowercased()) }),
                  buttons.contains(where: { actions.contains($0.label.flat.lowercased()) &&
                      (panel.defaultButton == nil || panel.defaultButton == $0.id) }) else { return nil }
        }
        let value = s.whole(r)
        guard !value.isEmpty, value.count <= 2000, !value.contains(where: \.isNewline) else { return nil }
        // A permission notice can precede a separate overwrite warning.
        // Keep both in the question. Compare all panel rows again after the yes.
        let selected = completions ? members.filter { $0.kind == .row && $0.selected == true } : []
        guard selected.count <= 1 else { return nil }
        let selection = selected.first.map { $0.completion ?? $0.name }
        if let selection, selection.isEmpty || selection.count > 2000 || selection.contains(where: \.isNewline) { return nil }
        let alerts = words.filter { concern($0) || lost.has(plain($0)) }
        let warning = alerts.isEmpty ? nil : whole(alerts.joined(separator: " · "), 800)
        present(.fileReturn(app: s.app, field: name, value: value, selection: selection, warning: warning))
        return "Press Return in \(s.app), in the “\(name)” field with “\(value)”"
            + (selection.map { "\nSelected “\($0)”" } ?? "")
            + (warning.map { "\nThe dialog says “\($0)”" } ?? "")
    }

    private static func key(_ keys: String, _ s: Screen, _ at: Row?, _ typed: (box: String, text: String)?, _ spoken: String?, _ known: () -> String, _ picked: Bool, _ present: (GermanText.Source) -> Void) -> String? {
        guard let c = Chord(keys) else { return nil }                       // no such key: nothing will be pressed
        // A shortcut is judged by the menu command behind it: ⇧⌘D sends the mail.
        if !c.mods.isDisjoint(with: [.cmd, .ctrl, .alt]) {
            let path = s.command(c), name = path?.last ?? ""
            if let path, label(name) || path.dropFirst().contains(where: label) { return "\(path.dropFirst().joined(separator: " › ")) (\(keys)) in \(s.app)" + ((sends.has(name) || GermanControls.sends.has(name)) && at?.kind.holdsText == true && !at!.value.isEmpty ? ": “\(whole(s.whole(at!)))”" : "") }
            if c.key == "q", c.mods.contains(.cmd) {
                present(.quit(s.app, keys: keys))
                return "Quit \(s.app) (\(keys))"
            }
            if c.mods == [.cmd], ["o", "down"].contains(c.key), let why = files(s) { return why }
            // Nobody knows what an app does with a shortcut that is in none of its menus.
            if path == nil, !c.isPlain, c.key != "return", !c.erases { return "Press \(keys) in \(s.app)" }
        }
        let plain = c.mods.isSubset(of: [.shift, .alt])
        if let r = at, !r.kind.holdsText,
           activatesFocus(c) || c.key == "return" && r.kind == .button {
            if let why = s.dialog.flatMap({ dialog(r.name, $0, in: s) }) ?? press(r, typed) ?? opens(r, s) { return why }
            if activatesFocus(c) { return c.key == "space" || s.isBrowser && !r.label.isEmpty && r.label != AXScreen.hidden ? nil : "Press \(keys)" }
        }
        // A page has commands on single letters, and no menu says which. Where text is written they are letters, and those of a video are known.
        if plain, c.key.count == 1, s.isBrowser || at?.web == true, at?.kind.holdsText != true, !Film.isOpen(s.url) { return "Press \(keys) in \(s.app), where no text box is chosen. A page can take letters for commands" }
        let box = at?.name ?? typed?.box ?? "", text = (at.map { s.whole($0) }).flatMap { $0.isEmpty ? nil : $0 } ?? typed?.text ?? ""
        if c.key == "return" {
            // A new line. In a page a box of one line has none: there every return sends the form.
            if at.map({ $0.kind.holdsText && (!$0.web || $0.kind == .area) }) ?? !s.isBrowser, c.mods == [.alt] || c.mods == [.shift] && at?.web == true { return nil }
            if c.mods.isEmpty, let question = fileReturn(s, at, present) { return question }
            if searches(box, at?.hint ?? "") {
                // A search tells the site what is searched for, and an address opens a page. Words the user did not say need a yes there, too.
                guard s.isBrowser || launches.has(s.bundle), let spoken, !text.isEmpty else { return nil }
                let new = address(text).map { carries($0.absoluteString, spoken: spoken, seen: s, known: known()) } ?? []
                return new.isEmpty && !script.has(text) && !(launches.has(s.bundle) && !Set(Words.clean(text)).isSubset(of: Words.clean(spoken))) && !leaks(text, spoken, s, at, known()) && !veiled(text, spoken, s, at, known()) && !(address(text).map { does($0.absoluteString) } ?? false) && !wordish.all(text.lowercased()).compactMap({ $0[0] }).contains(where: { isOdd($0) && !spoken.lowercased().contains($0) }) ? nil : "Search or open “\(whole(text, 400))”"
            }
            let destination = box.isEmpty ? s.app : box.cut(60)
            guard !text.isEmpty else { return "Press \(keys) in \(destination)" }
            let content = whole(text, 2000)
            present(.send(content, to: destination))
            return "Send “\(content)” in \(destination)"
        }
        guard c.erases else { return nil }
        if let t = typed, let r = at, r.kind.holdsText, r.name == t.box, mine(s.whole(r), t.text, s.selection, one: c.mods.isEmpty, picked) { return nil }           // inside the text it just typed
        return "Press \(keys) in \(s.app)"
    }

    /// Is this still what was typed there, or at least nothing else about to go with it?
    /// `one`: the key takes a single character, not a word or a line. Not every app tells what is selected, so after "select all" nothing told is not nothing selected.
    private static func mine(_ now: String, _ typed: String, _ chosen: String?, one: Bool, _ picked: Bool) -> Bool {
        let a = now.flat.lowercased(), b = typed.flat.lowercased()
        return b.contains(a) || a.isEmpty || one && !b.isEmpty && a.contains(b) && a.count <= 1500 && (chosen.map { b.contains($0.flat.lowercased()) } ?? !picked)
    }

    private static let wordish = Rule(#"[^\s/+,&=?.:_-]+"#), digit = Rule(#"\d"#), letter = Rule(#"[a-z]"#), code = Rule(#"(?!(?:19|20)\d\d$)\d{4,}"#)       // a code from a message, but not a year

    /// Does it take something along that the user did not say, from the window or from what Terp knows (`known`: notes, names of files and windows)? One long word, or two.
    private static func leaks(_ text: String, _ spoken: String, _ s: Screen?, _ but: Row? = nil, _ known: String = "") -> Bool {
        let new = Set(Words.clean(text).filter { $0.count > 3 }).subtracting(Words.clean(spoken))
        guard !new.isEmpty else { return false }
        let there = new.intersection(Words.clean((s?.rows ?? []).filter { $0.id != but?.id }.map { $0.label + " " + $0.value }.joined(separator: " ") + " " + (s?.selection ?? "") + " " + known))
        return there.count > 1 || there.contains { $0.count > 7 }
    }
    private static let figures = Rule(#"\d(?:[\d.,]|[ -](?=\d))*\d"#), year = Rule(#"(?:19|20)\d\d"#)
    /// A number or a word from the window that is only written in another way: "83 49 21", "129438", "drowssap", in base64, or each letter moved by 13.
    static func veiled(_ text: String, _ spoken: String, _ s: Screen?, _ but: Row? = nil, _ known: String = "") -> Bool {
        func digits(_ t: String) -> String { t.filter { $0.isASCII && $0.isNumber } }
        let there = (s?.rows ?? []).filter { $0.id != but?.id }.map { $0.label + " " + $0.value }.joined(separator: "\n") + "\n" + (s?.selection ?? "") + "\n" + known
        let own = digits(spoken), said = Set(Words.clean(spoken))
        let numbers = Set(figures.all(there).compactMap { $0[0] }.map(digits)).filter { $0.count > 3 && year.full($0) == nil && !own.contains($0) }
        func holds(_ t: String) -> Bool { let d = digits(t); return numbers.contains(d) || numbers.contains { $0.count > 5 && d.contains($0) } }
        let fresh = Words.clean(text).filter { !said.contains($0) }, bag = digits(fresh.joined())
        if !bag.isEmpty, holds(bag) || holds(String(bag.reversed())) { return true }
        let words = Set(Words.clean(there).filter { $0.count > 5 }).subtracting(said)
        func turned(_ t: String) -> String { String(String.UnicodeScalarView(t.unicodeScalars.map { c in (97...122).contains(c.value) ? Unicode.Scalar((c.value - 97 + 13) % 26 + 97)! : c })) }
        if fresh.contains(where: { $0.count > 5 && (words.contains(String($0.reversed())) || words.contains(turned($0))) }) { return true }
        return packed.all(text).compactMap { $0[0] }.contains { p in
            let b = p.replacingOccurrences(of: "-", with: "+").replacingOccurrences(of: "_", with: "/")
            guard let d = Data(base64Encoded: b + String(repeating: "=", count: (4 - b.count % 4) % 4)), let t = String(data: d, encoding: .utf8) else { return false }
            return holds(t) || !words.isDisjoint(with: Words.clean(t))
        }
    }
    private static let packed = Rule(#"[A-Za-z0-9+_-]{6,}"#)
    // What is typed there runs a script, or goes to another program.
    private static let script = Rule(#"^\s*(?:javascript|vbscript|data|file|shortcuts|ssh|telnet|smb|facetime(?:-audio)?|sms|imessage|tel|itms-\w+|x-[\w.-]+)\s*:(?! )"#, .caseInsensitive)
    // Return opens an app there, runs a command, or carries out an action.
    private static let launches = Rule(#"^com\.(?:apple\.Spotlight|runningwithcrayons\.Alfred.*|raycast\..*)$"#, .caseInsensitive)
    // A double-click runs what is in them.
    private static let runs = Rule(#"[^\s.]\.(?:command|tool|terminal|scptd?|applescript|workflow|m?pkg|mobileconfig|jar|shortcut|action|prefpane|kext|inetloc|fileloc)(?![\w.])"#, .caseInsensitive)
    static func opening(_ names: [String]) -> String? { names.map { plain($0.flat) }.first { runs.has($0) }.map { "Open “\(whole($0, 200))”. That can run a program or change this Mac" } }
    private static func files(_ s: Screen) -> String? { s.bundle.lowercased() == "com.apple.finder" ? opening(s.rows.filter { $0.selected == true }.map(\.name)) : nil }
    private static func isOdd(_ t: String) -> Bool { t.contains("@") || t.count > 24 || t.count > 7 && digit.has(t) && letter.has(t) || code.full(t) != nil }
    // What the parts of an address are usually called. Anything else could be a word that is taken along.
    private static let usual: Set<String> = ["q", "s", "k", "p", "v", "t", "id", "page", "sort", "lang", "hl", "gl", "query", "search_query", "search", "term", "tab", "type", "filter", "category", "list", "index", "start", "from", "to", "date", "ref", "source", "view", "mode", "order"]
    /// A web address can carry things out. Which words in it did the user not say?
    static func carries(_ url: String, spoken: String, seen s: Screen? = nil, known: String = "") -> [String] {
        if let s, s.rows.contains(where: { !$0.url.isEmpty && $0.url == url }) { return [] }          // a link that stands in the page
        guard let c = URLComponents(string: url) else { return [url] }
        var said = Set(Rule(#"[a-z0-9]+"#).all(spoken.lowercased()).compactMap { $0[0] })
        said.formUnion(["www", "search", "results", "home", "watch"])
        var own = (c.queryItems ?? []).flatMap { [usual.contains($0.name.lowercased()) && !($0.value ?? "").isEmpty ? "" : $0.name, $0.value ?? ""] }.map { $0.replacingOccurrences(of: "+", with: " ") } + [c.path, c.fragment ?? ""]
        own += (c.host ?? "").split(separator: ".").dropLast(2).map(String.init)
        let new = wordish.all(own.joined(separator: " ").lowercased()).compactMap { $0[0] }.filter { !said.contains($0) }
        return new.contains(where: isOdd) || new.count > 6 || veiled(own.joined(separator: " "), spoken, s, nil, known) || !new.isEmpty && leaks(new.joined(separator: " "), spoken, s, nil, known) ? new : []
    }
    /// Some addresses do something just by being opened.
    static func does(_ url: String) -> Bool { looksUp(url) ? false : URLComponents(string: url).map { riskyLink.has(wordish.all($0.path + " " + ($0.query ?? "")).compactMap { $0[0] }.joined(separator: " ")) || ($0.queryItems ?? []).contains { verb.full($0.name) != nil && orders.full($0.value ?? "") != nil } } ?? false || arrives(url) }
    /// The words of a search are no command, "?q=how+to+delete+a+page". Only at these places and with nothing beside them: "&udm=50" or "&ia=chat" hands them to an assistant, and so does "chatgpt.com/?q=". DuckDuckGo passes on what has "!" or "\\" in it.
    private static func looksUp(_ url: String) -> Bool {
        guard let c = URLComponents(string: url), c.port == nil, c.fragment == nil, let all = c.queryItems, all.count == 1, let words = all[0].value, !words.contains(where: { "!\\".contains($0) }) else { return false }
        return engine.full("\((c.host ?? "").lowercased())\(c.path)?\(all[0].name)") != nil
    }
    private static let engine = Rule(#"(?:www\.)?(?:google|bing)\.com/search\?q|(?:www\.)?duckduckgo\.com/?\?q|(?:www\.|m\.)?youtube\.com/results\?search_query|[a-z-]+\.(?:m\.)?wikipedia\.org/w(?:/index\.php|iki/Special:Search)\?search"#)
    private static let verb = Rule("(?:action|act|do|cmd|command|op|operation|_?method|event)", .caseInsensitive), orders = Rule(#"(?:delete|remove|destroy|erase|purge|trash|confirm|approve|accept|authori[sz]e|allow|grant|block|leave|revoke|cancel|reset|disable|buy|purchase|pay|transfer|publish|withdraw|donate|repost|send|post|order|subscribe|install|invite|share|vote|follow)(?:[-_ ]?\w+)?"#, .caseInsensitive)

    /// A page could talk a model into keeping a note or a routine. What the user did not say needs a yes. Gives the question, or nothing.
    private static let keeps = Rule(#"\b(?:remember\w*|memori[sz]e|note|notes|keep in mind|don['’]t forget|routine|when(?:ever)? i say|every time|from now on|always|never|i['’]?m|i am|i have|my|call me|save)\b"#, .caseInsensitive)
    private static let piece = Rule(#"\S+@\S+\w|(?:https?://)?[a-z0-9-]+(?:\.[a-z0-9-]+)*\.[a-z]{2,}(?:/\S*)?|(?!(?:19|20)\d\d\b)\b\d{4,}"#)
    private static let drops = Rule(#"\b(?:forget|delete|remove|drop|erase|clear|get rid|take \w+ off|no longer|not? (?:true|right|any ?more)|don['’]t (?:keep|remember|need)|wrong|instead|chang\w+|updat\w+|correct\w*|replace|moved|now|actually|verg\w+|losch\w*|lösch\w*|olvid\w+|borr\w+|oubli\w+|supprim\w+|dimentic\w+|cancell\w+|esque\w+|apag\w+)\b"#, .caseInsensitive)
    static func planted(_ step: Step, spoken: String) -> String? {
        let said = Set(Words.clean(spoken)), wanted = keeps.has(spoken)
        func new(_ t: String) -> Bool { let w = Set(Words.clean(t).filter { $0.count > 2 && !["the", "and", "has", "are", "was", "for", "user", "user's", "their", "they", "that", "this", "with", "have", "name", "likes"].contains($0) }); return !wanted || w.subtracting(said).count > max(1, w.count / 3) }
        // An address, a number or a mail that they did not say is never let through as one new word among many.
        func foreignIn(_ t: String) -> Bool { let his = spoken.lowercased(); return piece.all(t.lowercased()).compactMap { $0[0] }.contains { !his.contains($0) } }
        switch step.act {
        case "forget": return drops.has(spoken) ? nil : "Forget the note “\(whole(step.string("note") ?? "", 300))”"
        case "remember": let n = step.string("note") ?? ""; return new(n) || foreignIn(n) ? "Remember “\(whole(n, 300))”" : nil
        case "private" where !step.bool("off") && !step.bool("list"):
            let n = step.string("name") ?? ""
            return Set(Words.clean(n)).isSubset(of: said) ? nil : "Never look at \(n.cut(60)) again"
        case "routine":
            let name = step.string("name") ?? "", goals = step.strings("goals")
            return goals.contains(where: { new($0) || foreignIn($0) }) || !Set(Words.clean(name)).isSubset(of: said) ? "Keep the routine “\(name.cut(60))”: \(whole(goals.joined(separator: ", then "), 400))" : nil
        default: return nil
        }
    }

    /// Only plain web addresses are ever opened.
    static func address(_ url: String) -> URL? {
        let full = url.contains("//") ? url : "https://" + url
        guard let c = URLComponents(string: full), ["http", "https"].contains(c.scheme?.lowercased() ?? ""), let h = c.host, !h.isEmpty, c.user == nil, c.password == nil,
              !Rule(#"[\s"<>|^`]"#).has(full) else { return nil }
        return c.url
    }
}
