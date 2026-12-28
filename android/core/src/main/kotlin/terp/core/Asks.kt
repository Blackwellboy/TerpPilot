package terp.core

/**
 * Does the user only ask about what is in front? Then it is read, answered and left alone.
 * Only the user's own words decide, never the screen and never a brain. In doubt it is an order, as ever.
 */
internal object Asks {
    private val quiet = setOf("look", "see", "wait", "mark", "answer", "think", "ask", "fail")

    /** All a brain may write if everything the user [said] only asks. Null for any other request: there the usual rules hold. */
    fun steps(said: List<String>): Set<String>? =
        if (said.isEmpty() || !said.all(::only)) null else if (said.any(::whole)) quiet + "scroll" else quiet

    fun rule(steps: Set<String>) = "\nThis goal only asks. Use nothing but " + steps.joinToString() + "."
    val REFUSED_LINE = Line(Line.Key.ASKS_REFUSED)
    val NO_ANSWER_LINE = Line(Line.Key.ASKS_NO_ANSWER)
    const val REFUSED = "This goal only asks, so nothing was pressed or changed. Answer from the screen or use fail."
    const val NO_ANSWER = "I could not answer that from this screen. I did not press anything."

    fun only(goal: String): Boolean {
        val said = quoted.replace(goal.flat.lowercase().replace('’', '\''), " x ").replace("tl;dr", "tldr")
        if (said.length > 320) return false
        val all = words(said)
        return short.any { it.matches(all) } || languages.any { it.asks(said) }
    }

    /** The page beyond the edge of the screen. */
    fun whole(goal: String): Boolean = words(goal.lowercase()).let { entire.containsMatchIn(it) || everywhere.containsMatchIn(it) }

    // Quoted words are data. They are neither a question nor an order.
    private val quoted = Regex("""["“”„«][^"“”„«»]*["“”»]""")
    private val stops = Regex("""(?<=[?？؟])|[!;:、，；。！।…¿¡()"]|,(?!\d)|\.(?!\d)|\s[-–—]\s""")
    // “What happens, if” is one question. So is “was passiert, wenn”.
    private val tied = Regex(""",(?= (?:if|when|wenn|falls|ob|si|se|quand|lorsque|cuando|quando) )""")
    // Without its accent “está” is “this”, “è” is “and”, and “sí” is “if”.
    private val accents = mapOf("é" to "eh", "è" to "eh", "está" to "estah", "están" to "estahn", "sí" to "sih", "sì" to "sih")
    private val accented = Regex("""(?<![\p{L}'])(?:${accents.keys.joinToString("|")})(?![\p{L}'])""")
    private val apart = Regex("""[^\p{L}\p{N}']+""")
    private val thanks = shape("(?: (?:please|thanks|thank you|bitte|danke|por favor|gracias|s'il te plaît|s'il vous plaît|stp|svp|merci|" +
        "obrigad[oa]|per favore|grazie|terp|terppilot))+$")

    private fun words(text: String) = apart.replace(Gate.plain(accented.replace(text) { accents.getValue(it.value) }), " ").trim()
    private fun flat(pattern: String) = Gate.plain(pattern.lines().joinToString("") { it.trimStart() })
    private fun shape(pattern: String) = Regex(flat(pattern))

    /** How one language asks. All patterns stand for whole words, without accents. */
    private class Speech(
        joins: String,
        /** What may stand in front, “can you tell me” too. */
        hello: String,
        /** How a question begins. [marked]: only with a question mark. */
        ask: String, marked: String = "x",
        /** Verbs that want words. [away]: for somebody else, somewhere else or later. */
        read: String, away: String,
        /** What is in front. [page] says so without a doubt. */
        here: String, page: String,
        /** The phone or another app knows this. */
        far: String,
        /** What happens if you press it? */
        maybe: String,
        /** A thing without a verb, or “don't touch anything”. */
        thing: String,
        /** No question, wherever it stands. */
        order: String,
    ) {
        private val joins = Regex(joins)
        private val hello = Regex("^(?:(?:" + flat(hello).replace("{ask}", flat(ask)).replace("{read}", flat(read)) + ")(?![^ ]) ?)+")
        private val ask = start(ask)
        private val marked = start(marked)
        private val read = start(read)
        private val maybe = start(maybe)
        private val away = inside(away)
        private val here = inside(here)
        private val page = inside(page)
        private val far = inside("$far|$shops")
        private val thing = shape(thing)
        private val order = inside(order)

        private fun start(pattern: String) = Regex("^(?:" + flat(pattern) + ")(?![^ ])")
        private fun inside(pattern: String) = Regex("(?<![^ ])(?:" + flat(pattern) + ")(?:(?![^ ])|(?<= ))")

        /** Every part must be a question. One order makes it an order. */
        fun asks(said: String): Boolean {
            var found = false
            for (sentence in tied.replace(said, "").split(stops)) for (part in sentence.split(joins)) {
                val s = thanks.replace(hello.replace(words(part), ""), "")
                if (s.isEmpty() || part.isBlank()) continue
                // “If I press” is no order. What comes after it may be one.
                val rest = maybe.replace(s, "x")
                val sure = rest != s
                if (order.containsMatchIn(rest)) return false
                if (thing.matches(s)) {
                    if (far.containsMatchIn(s)) return false
                    continue
                }
                if (!sure && !ask.containsMatchIn(s)) {
                    if (!read.containsMatchIn(s) && !(sentence.endsWith("?") && marked.containsMatchIn(s)) || away.containsMatchIn(s)) return false
                }
                if (sure || page.containsMatchIn(s)) found = true
                else if (far.containsMatchIn(s)) return false
                else if (here.containsMatchIn(s)) found = true
                else if (!found) return false
            }
            return found
        }
    }

    private const val shops = "amazon|ebay|google|youtube|spotify|wikipedia|reddit|tiktok|instagram|facebook|whatsapp|internet|online"

    private val english = Speech(
        joins = " (?:and then|and also|and|then|but|plus|also) ",
        hello = """hey|hi|hello|ok|okay|terp|terppilot|terp pilot|so|and|well|um|uh|please|just|now|quickly|sorry|actually|excuse me|thanks|thank you|
            (?:a )?(?:quick )?question|i wonder|i was wondering|do you know|any idea|(?:i want|i'd like|i would like|i need) to know|
            let me know(?= (?:what|how|who|why|where|which) )|tell (?:me|us)(?= (?:{ask})(?![^ ]))(?! when (?:it|this|that|the) )|
            (?:can|could|would|will) you(?: (?:please|just|quickly|maybe|kindly|also|perhaps))*(?= (?:{read})(?![^ ]))|
            (?:i want|i need|i'd like|i would like) you to(?= (?:{read})(?![^ ]))""",
        ask = """what(?:'?s|'re)?|which|who(?:'?s|se|m)?|where(?:'?s)?|why(?:'?s)?|how(?:'?s)?|about|whether|if|
            when(?:'s| is| does| did| was| will| are| has| do| were)|
            when (?:it|this|that|the [a-z]+) (?:leaves?|departs?|arrives?|starts?|begins?|ends?|opens?|closes?|expires?|was|were)|
            is|isn't|are|aren't|was|wasn't|were|does|doesn't|did|didn't|has|hasn't|have (?:they|he|she|i|we)|
            do (?:i|we|they|you (?:see|think|understand|recogni[sz]e)|
            (?:these|those|any of (?:these|those|them)) (?:have|contain|include|cost|need|work|fit|look|mean|match|ship|require))|
            (?:can|could|will|would|should|must|may|might) (?:this|that|it|these|those|the)|should (?:i|we)|
            can you (?:see(?! if| whether| to)|understand|make out)|any(?:thing|body|one)?""",
        marked = """(?:this|that|these|those) [^ ]+ [^ ]+|it's""",
        read = """read|summari[sz]e|sum (?:up|this|that|it|these|the)|recap|translate|explain|describe|interpret|count|compare|
            tell (?:me|us)|show (?:me|us) where (?:the|this|that|it|on)|
            give (?:me|us) (?:an? |the )?(?:[a-z]+ ){0,3}(?:summary|gist|overview|translation|recap|meaning|explanation|main points?|key points?|short version|highlights)|
            (?:an? |the )?(?:(?:short|quick|brief) )*(?:summary|gist|short version|tldr|translation)""",
        away = """to (?!(?:me|us|bottom|(?:the )?(?:very )?(?:end|bottom)|$ENGLISH_NAMES)(?![^ ]))|into (?!(?:$ENGLISH_NAMES)(?![^ ]))|
            in (?:an?|my|the|his|her|our) (?:new )?(?:notes?|e ?mail|mail|message|reply|document|doc|calendar|chat|file|box|(?:caption )?field|comments?)|
            for (?!me|us|an? |kids|children|beginners)|with|using|via|through|by|later|tomorrow|tonight|every|once|as soon as|
            at (?:[0-9]+|noon|midnight)|in [a-z0-9]+ (?:seconds?|minutes?|hours?)|when|before|after|as (?:an?|my)""",
        here = """this|these|those|that's|that$|
            (?:is|are|was|were|does|did|do|has|have|can|will|would|could|should|of|about|in|on|say|says|said|with|for|like|mean|means|what|if|whether|
            who|when|where|why|read|translate|explain|describe|summari[sz]e|up|out|me|compare|count) that|
            it(?:'s)?(?! (?:[^ ]+ )?(?:to (?!(?:me|us|the end|$ENGLISH_NAMES)(?![^ ]))|that(?![^ ])))|
            they (?:cost|say|mean|want|ship|deliver|charge|offer|accept)|
            what'?s here|how (?:much|many) (?!is an? )(?:[^ ]+ )*here|
            (?:is|are|say|says|said|written|wrote|shown|see|seen|mean|means|price|cost|costs|total|text|name|sent|meant|offered|listed|on|happening|left|missing|wrong|new) here""",
        page = """(?:the|this|that|my|these|those) (?:(?:whole|entire|full|complete|current|rest of the|rest of this) )*
            (?:screen|page|web ?page|article|headlines?|caption|pop ?up|dialog(?:ue)?|error message|picture|image|chart|graph|diagram|recipe|receipt|invoice|warning|form|terms)|
            (?:the|this|that|first|second|third|last|next) (?:paragraph|sentence|line|section)|
            (?:this|that|these|those) (?:[a-z]+ )?(?:site|website|window|title|errors?|warning|photos?|screenshot|table|chart|graph|diagram|text|messages?|
            e ?mails?|mail|chat|conversation|thread|posts?|comments?|document|pdf|form|list|menu|video|reviews?|recipe|story|letter|note|invoice|bill|receipt|
            ticket|link|setting|option|app|products?|items?|offer|price|word|contract|terms|code|number)|
            on (?:the |my |this )?screen|(?:the|this|that|an?|any|these|those) (?:[a-z']+ ){0,4}(?:buttons?|icons?|toggle|checkbox|search (?:bar|field|box)|text (?:box|field))|
            where does it say|(?:this|that|it|these) (?:say|says|mean|means)|written here|am i looking at|do you see(?: here)?$|
            ^(?:(?:short|quick|brief) )*(?:summary|tldr|gist)$|^(?:summari[sz]e|sum up)$""",
        far = """weather|forecast|rain[a-z]*|snow[a-z]*|sunny|outside|temperature|degrees|umbrella|loud|bright|battery|is (?:it|this) charging|plugged|connected|muted|alarm|timer|
            reminders?|volume|brightness|wi ?fi|bluetooth|storage|time is it|rings?|go off|what (?:day|date|month|year) is (?:it|today|tomorrow)|what'?s the date|today's date|traffic|directions|
            near(?:by|est)?|closest|around here|how (?:far|late)|it takes?|take to get|is it (?:[a-z]*day|late|early|dark|hot|cold|warm|far|open|closed|busy)|where(?: is|'s) (?:it|that)|
            my (?:calendar|schedule|messages?|e ?mails?|mails?|inbox|notes?|photos?|appointments?|meetings?|contacts|flights?|orders?|parcels?|packages?|accounts?|balance|steps|location|phone)|
            notifications?|(?:this|that) (?:week|weekend|month|year|morning|afternoon|evening|phone|device|city|town|country|area)|song|tune|sound|noise|news|
            (?:else|any)where|somewhere else|other (?:shops?|stores?|sites?)""",
        maybe = """(?:what|which page|which screen) (?:happens|(?:will|would|might|could) happen|comes(?: up| next)?|opens)
            (?: if| when| once| after) (?:i|you|we|one|someone|somebody|they|people) (?:[a-z']+ ){0,3}?$ENGLISH_PRESS|what if i (?:[a-z]+ )?$ENGLISH_PRESS|
            what does (?:pressing|tapping|clicking|hitting|accepting|choosing|selecting) .+ (?:do|mean|change|cost)|
            (?:is|would|will) it (?:be )?(?:safe|dangerous|risky|smart|wise) (?:if i|to) $ENGLISH_PRESS|
            (?:should|must|do) (?:i|we) (?:have to |need to |really )?(?:press|tap|click|hit|accept|agree|confirm|allow|sign|submit|select|choose)""",
        thing = """(?:this|that|these|those) [a-z]+|(?:don't|dont|do not|without|never)
            (?: press| touch| tapp?| click| open| send| do| change?| answer| scroll| move?)(?:ing)? (?:on )?(?:anything|it|this|that|a thing)""",
        order = """^(?:how|what) about|^how come you|^why (?:not|(?:don't|aren't|haven't|won't|can't|didn't) (?:you|we))|^what if (?:you|we)|^how would you like|
            ^if (?:you|we|i|so|not|possible)|^if [a-z' ]*(?:changes|comes|arrives|rings|stops|drops|goes|gets|replies|answers|calls|writes|moves|appears|happens)|
            (?:can|could|will|would|should|must) you(?! (?:see|understand|make out|say|think|answer|reply|choose|recommend|suggest))|
            you (?:please|to)|any chance|(?:possible|okay|ok|alright|fine) (?:to|for you|if you|that you)|
            (?:before|after|once|until|while|as soon as) (?:you|i|we|he|she|they)|when i (?:get|am|arrive|come|wake)|
            (?:can|could|would|will) (?:this|that|it|these|those|the [a-z]+) (?:please )?be (?:sent|turned|switched|deleted|removed|closed|opened|shared|forwarded|copied|saved|muted|paused|stopped)|
            on (?:the |a |my )?map|in maps|
            (?<!$ENGLISH_BEFORE )(?:send|press|tap|click|delete|buy|pay|write|type|add|put|remove|copy|paste|save|forward|turn|switch|install|download|upload|accept|decline|confirm|cancel|scroll|go|remind|google|book) (?!(?:buttons?|link|icon|key|field|option|tab|menu|status|number|code|do|does|mean|is)(?![^ ]))[^ ]+|
            (?<!$ENGLISH_BEFORE )(?:open|close) (?!(?:buttons?|on|at|in|until|till|to|today|tomorrow|now|right|yet|still|for|from|or|all|every|[a-z]+day|do|does|mean)(?![^ ]))[^ ]+|
            (?<!$ENGLISH_BEFORE )(?:reply|answer|call|text|message|e ?mail|share|post|play|start|stop|set|search|check|show|find) (?:it|this|that|them|him|her|me|back|yes|no)""",
    )
    private const val ENGLISH_NAMES = "plain|simple|english|spanish|french|german|italian|portuguese|dutch|polish|swedish|danish|norwegian|turkish|russian|ukrainian|" +
        "japanese|korean|chinese|mandarin|arabic|hindi|indonesian|vietnamese|greek|hebrew|romanian|hungarian|czech|finnish|thai"
    private const val ENGLISH_PRESS = "(?:press|tap|click|hit|push|touch|choose|select|pick|accept|agree|confirm|send|delete|remove|sign|submit|order|buy|pay|cancel|" +
        "decline|reject|unsubscribe|subscribe|install|uninstall|open|close|log out|sign out|turn (?:this|it|that) (?:on|off)|switch|enable|disable|allow|block|" +
        "report|leave|archive|swipe|hold|scroll|go back|say (?:yes|no))[a-z]*"
    private const val ENGLISH_BEFORE = "(?:^| )(?:i|we|you|they|he|she|who|which|what|to|not|don't|doesn't|didn't|can't|won't|can|could|will|would|should|must|may|might|" +
        "or|the|a|an|my|your|his|her|our|their|of|for|with|about|from|press|tap|click|hit|pressing|tapping|clicking|says|called|named|x|never|always|people|is|are|was|" +
        "(?:does|did|do|will|would|can|could|should) (?:[a-z']{1,20}|(?:this|that|the) (?:[a-z]{1,20} )?(?:button|link|icon|switch|app|page|site)))"

    private val german = Speech(
        joins = " (?:und dann|und danach|und|dann|danach|aber|außerdem|anschließend) ",
        hello = """hey|hi|hallo|ok|okay|terp|terppilot|also|und|bitte|mal|jetzt|sag mal|sagen sie mal|entschuldigung|danke|(?:eine )?(?:kurze )?frage|
            weißt du|wissen sie|ich (?:will|möchte|würde gerne?) (?:nur )?wissen|mich interessiert|
            (?:kannst|könntest|würdest|können|könnten|würden) (?:du|sie)(?: (?:bitte|mal|kurz|eben|vielleicht))* (?:mir|uns)(?: (?:bitte|mal|kurz|eben|vielleicht|schnell))*
            (?: sagen| verraten| erklären| vorlesen| erzählen| übersetzen| zusammenfassen)|
            (?:sag|sage|sagen sie|verrat|verrate) (?:mir|uns)(?: (?:bitte|mal|kurz|doch|schnell))*(?= (?:{ask})(?![^ ]))""",
        ask = """was|wer|wen|wem|wessen|wie|wieviel|wann|wo|woher|wohin|warum|wieso|weshalb|welche[rsnm]?|worum|wovon|wofür|wozu|womit|worüber|woran|ob|
            (?:um|für|mit|von|an|zu|ab|bis|seit|auf|in|aus|über|nach) (?:was|wen|wem|wann|welche[rsnm]?|wie viele?|wieviele?)|
            ist|sind|war|waren|gibt es|gibt's|gibts|steht|stehen|hat|kostet|kosten|bedeutet|heißt|braucht|brauche ich|muss ich|soll ich|sollte ich|
            lohnt|enthält|gehört|stimmt|fährt|kommt|verstehst du|siehst du|geht es (?:hier|da|in)""",
        marked = """(?:das|dies|diese[rs]? [^ ]+)(?: hier| da)? (?:ist|sind|war|gilt|gelten|kostet|heißt|bedeutet|geht|gehört|stimmt|kommt|hat|haben|funktioniert|enthält)""",
        read = """fasse?|fassen sie|lies|lese|lesen sie|übersetze?|übersetzen sie|erkläre?|erklären sie|beschreibe?|beschreiben sie|
            gib mir (?:eine )?(?:kurze )?(?:zusammenfassung|übersetzung)|(?:eine )?(?:kurze )?zusammenfassung|
            (?:kannst|könntest|würdest|können|könnten|würden) (?:du|sie)(?=.* (?:$GERMAN_READ)(?![^ ]))|
            (?:das|dies|diese[sn]?|den|die) (?:[^ ]+ ){0,4}(?:$GERMAN_READ)(?=$| auf | ins | in )""",
        away = """an (?!dieser )|für (?!mich|uns|eine?n? |kinder|anfänger|laien)|mit (?!einfachen|eigenen|wenigen|anderen)|per|später|morgen|nachher|heute abend|sobald|wenn|
            um [0-9]+|in [^ ]+ (?:minuten?|stunden?)|als (?:notiz|nachricht|mail|erinnerung|entwurf)|
            in (?:die|eine[rnm]?|meine[rnm]?|den|einen|meinen|das|ein|mein) (?:[^ ]+ )?(?:notiz[^ ]*|mail|email|nachricht|antwort|kalender|feld|textfeld|dokument|chat)|
            ins (?!deutsch|[^ ]+isch)""",
        here = """hier(?:von|mit|zu|für|in|drin)?|da (?:drauf|oben|unten|drin|los)|davon|damit|dafür|dazu|darin|drin|dies|diese[rsnm]?|das$|
            das(?= (?:hier|da|bitte|denn|eigentlich|ungefähr|auf|genau|insgesamt|alles|noch|nochmal|schon|jetzt|wirklich|mal|kurz|für|in|ins|mit|bei|von|vom|aus|an|ab|weg|nicht|so|
            zusammen|vor|bedeutet|heißt|kostet|ist|sagt|heißen|bedeuten|kosten|soll|eine?|$GERMAN_READ)(?![^ ]))|
            (?:ist|war|wird|kostet|hat|enthält) das(?= [^ ]+$)|das(?= [^ ]+en$)|
            (?:sagt|bedeutet|heißt) es|(?:kostet|fährt|startet|landet|beginnt|endet|schließt|öffnet) (?:er|sie|es)|
            kommt (?:er|sie|es) an|geht (?:er|sie|es) (?:los|ab|weiter)|worum geht(?: es|'s|s)(?=$| hier| da| in dies[^ ]*)|ist es (?:noch|kostenlos|gratis|offen|umsonst|sicher)""",
        page = """(?:de[rnms]|die|das|diese[rsnm]?|mein(?:e[mnrs]?)?) (?:(?:ganze|gesamte|komplette|aktuelle)[rnsm]? )?
            (?:bildschirm|webseite|seite|artikels?|absatz|satz|überschrift|bild|fehlermeldung|meldung)|
            diese[rsnm]? (?:[^ ]+ )?(?:text(?:es)?|nachricht(?:en)?|mail|email|beitrag|post|kommentare?|dokument|pdf|liste|app|foto|video|chat|tabelle|formular|rechnung|rezept|angebot|produkt|preis|vertrag|warnung|fenster|website|wort)|
            (?:im|am|vom|beim|zum) (?:ganzen )?(?:bildschirm|artikel|text|bild|display)|den (?:ganzen )?text|
            (?:der|die|das|den|dem|diese[rsnm]?|einen?) (?:[^ ]+ ){0,3}[^ ]*(?:button|knopf|schaltfläche|symbol|icon|suchfeld|suchleiste|textfeld)|
            (?:steht|stehen) (?:hier|da|drin|dort)|(?:hier|da) (?:steht|stehen|geschrieben)|siehst du$|sehe ich (?:hier|da)""",
        far = """wetter[^ ]*|regen[^ ]*|regnet|schneit|schnee|temperatur|grad|draußen|wie (?:kalt|warm|heiß)|akku[^ ]*|batterie[^ ]*|ladestand|wecker|alarm|timer|erinnerung[^ ]*|
            lautstärke|helligkeit|wlan|wifi|bluetooth|speicher(?:platz)?|spät|uhrzeit|wie ?viel uhr|welcher tag|welches datum|wochentag|verkehr|stau|nähe|umgebung|wie weit|
            wie lange (?:dauert|brauche)|mein(?:e[rnsm]?)? (?:kalender|termine?|nachrichten|mails?|notizen|fotos|kontakte|flug|bestellung(?:en)?|paket|konto[^ ]*|einkaufsliste|handy)|
            benachrichtigungen|diese[rsnm]? (?:woche|wochenende|monat|jahr|handy|telefon|gerät)|lied|song|stumm""",
        maybe = """was (?:passiert|geschieht|macht (?:es|er|das)|würde passieren|wird passieren|kommt)(?: dann)? (?:wenn|falls|sobald) (?:ich|du|man|wir|sie|jemand) (?:[^ ]+ )*?[^ ]*?
            (?:drück|tipp|klick|wähl|bestätig|akzeptier|stimm|send|schick|lösch|kauf|bestell|öffne|schließ|lehn|nehm|unterschreib|kündig|installier|zahl|brech|wisch)[^ ]*|
            (?:soll|sollte|muss) ich (?:[^ ]+ )*(?:drücken|tippen|klicken|akzeptieren|zustimmen|bestätigen|annehmen|auswählen|unterschreiben)""",
        thing = """diese[rsnm]? [^ ]+|ohne (?:et|irgend|irgendet)?was .+|nichts [^ ]+|(?:drück|drücke|tipp|tippe|klick|klicke|fass|mach|öffne|ändere) nichts(?: an)?""",
        order = """wie (?:wäre|wär|wär's|wärs)|was (?:hältst|halten) (?:du|sie) (?:davon|von)|was ist mit|(?:warum|wieso|weshalb) (?:nicht|[^ ]+ (?:du|wir) (?:[^ ]+ )*nicht)|
            (?:kannst|könntest|würdest|willst|magst|können|könnten|würden|wollen) (?:du|sie)(?!.* (?:$GERMAN_READ)(?![^ ]))|^(?:wenn|falls|ob) du|bescheid|(?:wenn|sobald) (?:[^ ]+ )?(?:fertig|da) ist|
            (?<!$GERMAN_BEFORE )(?:schicke?|sende|antworte|schreibe?|drücke?|tippe?|öffne|lösche?|kaufe?|bestelle?|zahle?|bezahle?|rufe?|teile?|speichere?|leite|spiele?|starte|
            stelle?|mache?|gehe?|scrolle?|kopiere?|suche?|zeige?|füge?|bestätige|akzeptiere?) [^ ]+""",
    )
    private const val GERMAN_READ = "zusammenfassen|übersetzen|vorlesen|lesen|erklären|erläutern|beschreiben"
    private const val GERMAN_BEFORE = "(?:^| )(?:ich|du|er|sie|man|wir|wer|wie|was|wann|wo|warum|wieso|wenn|falls|ob|auf|der|die|den|dem|eine|zu|x|nicht)"

    private val spanish = Speech(
        joins = " (?:y luego|y después|y también|y|e|luego|pero|después) ",
        hello = """hey|hola|oye|ok|okay|vale|terp|terppilot|bueno|y|pues|sih|por favor|ahora|perdona|perdón|gracias|una pregunta|sabes|sabe usted|
            (?:quiero|quisiera|querría|necesito|me gustaría) saber|
            (?:me )?(?:puedes|podrías|puede|podría)(?: por favor)?(?= (?:(?:decirme|decirnos|decir) (?:{ask})|{read})(?![^ ]))|
            (?:dime|dinos|dígame|decirme|decirnos|decir|me dices|cuéntame)(?= (?:{ask})(?![^ ]))""",
        ask = """(?:(?:de|a|por|para|en|con|desde|hasta|sobre) )?(?:qué(?! (?:esto|eso|no|lo|la) )|quién|quiénes|cuál|cuáles|cuándo|cuánto|cuánta|cuántos|cuántas|dónde)|cómo|si|es|son|era|hay|tiene|tienen|
            cuesta|cuestan|dice|significa|funciona|vale la pena|contiene|queda|quedan|existe|estahn?|
            esta (?:esto|abiert[oa]|cerrad[oa]|disponible|incluid[oa]|gratis|agotad[oa]|bien|mal)|pone (?:aquí|algo|ahí)""",
        marked = "debo|debería|tengo que|hay que|(?:est[aeo]|es[aeo]|est[oa]s|es[oa]s) [^ ]+ [^ ]+",
        read = """(?:lee|lea|resume|resuma|traduce|traduzca|explica|explique|describe|describa|leer|resumir|traducir|explicar|describir)(?:me)?(?:l[oa])?|
            (?:haz|hazme|hacerme|dame|darme) una? (?:breve |pequeño )?(?:resumen|traducción)|(?:un )?(?:breve )?resumen|
            me (?:l[oa] )?(?:lees|traduces|resumes|explicas|describes)|me l[oa] (?:puedes|podrías|puede) (?:leer|traducir|resumir|explicar)""",
        away = """al? (?!(?:mí|nosotros|$SPANISH_NAMES)(?![^ ]))|para (?!mí|nosotros|una? |niños|principiantes)|con (?!otras|palabras|tus|pocas)|
            en (?:una?|mi|mis|el|la) (?:[^ ]+ )?(?:notas?|mensaje|correo|email|respuesta|calendario|documento|chat|campo)|por (?:correo|whatsapp|mensaje)|
            mañana|más tarde|esta noche|cuando|dentro de|en [^ ]+ (?:minutos?|horas?)|como (?:nota|mensaje|recordatorio)""",
        here = """esto|eso|aquello|aquí|acá|ahí$|(?<!(?:^| )(?:donde|como|cuando|quien|que|no|ya|hora) )esta(?= [^ ]+)|este|estos|estas|ese|esa|esos|esas|
            (?:lee|lea|resume|resuma|traduce|traduzca|explica|explique|describe|leer|resumir|traducir|explicar|describir)(?:me)?l[oa]|me l[oa] [^ ]+|
            ^(?:cuánto (?:cuesta|vale|sale|es)|qué (?:pone|dice|significa|precio tiene)|de qué (?:va|trata|habla)|
            (?:cuándo|a qué hora) (?:sale|llega|empieza|termina|acaba|abre|cierra|caduca|vence)|quién lo (?:escribió|ha escrito|envía|mandó|envió))$""",
        page = """(?:la|esta|mi|el|este|del|al) (?:pantalla|página(?! (?:web )?de )|artículo|párrafo|frase|titular|imagen)|en pantalla|(?:el|este|del) texto|
            (?:este|esta|estos|estas|ese|esa) (?:mensajes?|correos?|mail|email|chat|conversación|publicación|comentarios?|documento|pdf|foto|v[ií]deo|lista|app|aplicación|factura|receta|
            oferta|producto|precio|contrato|aviso|error|ventana|palabra|web|sitio|tabla|formulario|reseñas?)|
            (?:el|este|ese|un|del|al|algún|qué) (?:[^ ]+ )?(?:botón|icono|campo)|(?:pone|dice|escrito|veo|ves) (?:aquí|ahí|acá)|(?:dice|significa|pone) (?:esto|eso)|
            aquí (?:pone|dice)|(?:esto|eso) (?:dice|significa|pone)""",
        far = """tiempo (?:hace|hará|va)|el tiempo|hace (?:frío|calor|sol)|clima|llov[^ ]+|llueve|lluvia|nieva|temperatura|grados|paraguas|batería|alarma|temporizador|recordatorios?|
            volumen|brillo|wifi|wi fi|bluetooth|almacenamiento|qué hora es|qué día|qué fecha|tráfico|cerca|cercan[oa]|por aquí|distancia|cuánto (?:se )?tarda|
            mis? (?:calendario|agenda|mensajes?|correos?|notas?|fotos?|citas?|contactos?|vuelos?|pedidos?|paquetes?|cuentas?|saldo|teléfono|móvil)|notificaciones|
            est[ea] (?:semana|noche|tarde|mañana|mes|año|fin de semana|móvil|teléfono)|canción|noticias""",
        maybe = """qué (?:pasa|pasaría|pasará|ocurre|sucede) (?:si|cuando) (?:[^ ]+ )*?
            (?:puls|toc|presion|apriet|apret|acept|env[ií]|mand|confirm|elij|elig|elimin|borr|cancel|compr|pag|firm|rechaz|abr|cierr|cerr|doy|das|dar)[^ ]*""",
        thing = "(?:este|esta|estos|estas|ese|esa) [^ ]+|(?:no|sin) (?:toques|tocar|pulses|pulsar|abras|abrir|hagas|hacer|envíes|enviar|cambies|cambiar) nada",
        order = """qué tal|qué te parece|^y si|por qué no (?:(?:me|lo|la|le|nos|se) )*[^ ]+(?:as|es|amos|emos)|(?<!(?:^| )me l[oa] )(?:puedes|podrías)|quieres|vas a|puede usted|podría usted|
            si (?:[^ ]+ )?(?:cambia|llega|responde|contesta|termina)|cuando (?:[^ ]+ )?(?:llegue|termine|acabe|esté|haya|cambie|salga|suene|conteste|responda|sea|venga|abra)|
            (?:$SPANISH_DO|di)(?:me|se|le)?(?:l[oa]s?|le)|(?<!(?:^| )(?:yo|él|ella|quien|que|cual|cuando|donde|como|cuanto|si|se|no|lo|la|le|hora|el|un|una|este|esta|ese|esa|de|a|al|me|te|nos|x) )(?:$SPANISH_DO) [^ ]+""",
    )
    private const val SPANISH_NAMES = "español|castellano|inglés|francés|alemán|italiano|portugués|catalán|gallego|euskera|chino|japonés|coreano|árabe|ruso|polaco|holandés|" +
        "neerlandés|turco|ucraniano|sueco|griego|rumano"
    private const val SPANISH_DO = "envía|manda|pulsa|toca|aprieta|abre|cierra|borra|elimina|compra|paga|pide|llama|escribe|responde|contesta|guarda|comparte|reenvía|pon|quita|" +
        "activa|desactiva|enciende|apaga|sube|baja|busca|copia|pega|añade|descarga|instala|acepta|rechaza|confirma|cancela|haz"

    private val french = Speech(
        joins = " (?:et puis|et ensuite|et après|et|puis|ensuite|mais) ",
        hello = """hey|salut|bonjour|ok|okay|terp|terppilot|alors|et|bon|euh|oui|s'il te plaît|s'il vous plaît|stp|svp|maintenant|excuse moi|excusez moi|pardon|merci|une question|
            tu sais|sais tu|savez vous|je (?:veux|voudrais|aimerais) savoir|
            (?:est ce que )?(?:tu peux|vous pouvez|tu pourrais|vous pourriez|peux tu|pouvez vous|pourrais tu|pourriez vous)(?= (?:(?:me |nous )?dire (?:{ask})|{read})(?![^ ]))|
            (?:dis|dites) (?:moi|nous)(?= (?:{ask})(?![^ ]))(?! quand )|tu me dis(?= (?:{ask})(?![^ ]))|(?:me |nous )?dire(?= (?:{ask})(?![^ ]))""",
        ask = """(?:(?:à|de|en|par|pour|avec|sur|dans|depuis|jusqu'à) )?(?:quoi|qui|quel|quelle|quels|quelles|quand|combien|où)|d'où|qu'[^ ]+|comment|pourquoi|lequel|laquelle|lesquel(?:le)?s|
            que (?:dit|disent|veut|signifie|vois|voit|fait|se passe|contient|sont|est|raconte|demande|propose)|est ce|(?:il )?y a|si|s'il|ce (?:que|qui|qu'[^ ]+)|
            (?:ça|c'est|il|elle|ils|elles|(?:ce|cet|cette|ces) [^ ]+) (?:[^ ]+ ){0,4}(?:quoi|combien|quand|où|qui|comment|quelle heure)|
            (?:est|sont|était|part|arrive|coûte|contient|a|ont|peut) (?:t )?(?:il|elle|ils|elles|on)""",
        marked = "c'est|ça|il|elle|cet|cette|ces|ce|je dois|tu (?:vois|crois|penses|comprends)",
        read = """lis|lisez|résume|résumez|traduis|traduisez|explique|expliquez|décris|décrivez|(?:fais|donne|faites|donnez)(?: moi)? une? (?:petit |court |bref )?(?:résumé|traduction)|
            (?:un )?(?:petit |court |bref )?résumé|(?:(?:me|nous|le|la|les) )*(?:[ml]')?(?:lire|résumer|traduire|expliquer|décrire)|me faire un (?:petit |court )?résumé|
            tu (?:(?:me|le|la|les) )+(?:lis|traduis|résumes|expliques)""",
        away = """(?<!(?:^| )(?:il|elle|on|ça|qui|y) )à (?!voix|haute|moi)|aux?|pour (?!moi|nous|une? |les )|avec (?!des mots|tes mots)|par|via|dans (?:une?|mes|mon|le|la) (?:[^ ]+ )?(?:notes?|message|mail|réponse|document|agenda|calendrier|champ)|
            demain|ce soir|plus tard|quand|dans [^ ]+ (?:minutes?|heures?)|comme (?:note|message)|[^ ]*vidéo|musique|chanson|podcast|playlist""",
        here = """ça|ceci|cela|ici|cet|cette|ces|celui ci|celle ci|(?<!est )ce(?! (?:que|qui|qu'[^ ]+|soir|matin|mois|week)(?![^ ]))|que c'est|c'est quoi$|combien c'est|
            c'est (?:[^ ]+ )?(?:combien|quand|où|qui|gratuit|payant|quelle heure|écrit)|
            (?:il|elle) (?:part|arrive|commence|finit|ferme|ouvre|coûte|vaut)|(?:part|arrive|commence|finit|ferme|ouvre|coûte) (?:t )?(?:il|elle)|
            (?:lis|lisez|résume|résumez|traduis|traduisez|explique|expliquez)(?: moi)? (?:le|la|les)(?=$| moi| en )|(?:le|la|les) (?:lire|résumer|traduire|expliquer|lis|traduis|résumes)|l'expliquer""",
        page = """l'écran|l'article|l'image|l'icône|cet (?:écran|article)|(?:la|ma) page|(?:le|du|au) (?:texte|message d'erreur)|
            cette (?:page|image|phrase|icône|appli|application|photo|vidéo|liste|offre|facture|recette|conversation|publication|fenêtre|erreur|annonce)|
            ce (?:texte|message|mail|mot|document|pdf|site|titre|paragraphe|commentaire|produit|prix|contrat|tableau|formulaire|post)|ces (?:avis|commentaires|messages|conditions)|
            (?:le|ce|un|du|au|quel) (?:[^ ]+ )?bouton|(?:écrit|marqué|affiché)(?: ici| là| quoi| dessus)|(?:dit|dire|signifie) (?:ça|ceci|cela|quoi)|ça (?:dit|veut dire|signifie|parle)|
            tu vois(?: quoi)?$""",
        far = """temps (?:fait|fera|qu'il fait)|météo|pleut|pleuvoir|pleuvra|pluie|neige|température|degrés|dehors|parapluie|batterie|réveil|alarme|minuteur|rappels?|volume|luminosité|wifi|wi fi|bluetooth|
            stockage|quelle heure (?:est|il est)|quel jour|quelle date|circulation|trafic|bouchons|près|proche|proximité|combien de (?:temps|kilomètres)|
            (?:mon|ma|mes) (?:agenda|calendrier|messages?|mails?|notes?|photos?|rendez vous|contacts|vol|commandes?|colis|compte|solde|téléphone)|notifications|
            cette (?:semaine|année|nuit|après midi)|ce téléphone|chanson|musique|actualités""",
        maybe = """(?:qu'est ce qui (?:se passe|arrive|va se passer)|que se passe t il|que se passerait il|il se passe quoi|ça fait quoi|qu'est ce que ça fait|qu'arrive t il|que va t il se passer)
            (?: si| quand| lorsque) (?:[^ ]+ )*?[^ ]*?(?:appu[iy]|cliqu|touch|valid|accept|envoi|envoy|confirm|chois|supprim|refus|sign|pai|pay|achèt|achet|command|ouvr|ferm)[^ ]*""",
        thing = """(?:cet?|cette|ces) [^ ]+|sans (?:rien )?[^ ]+(?: (?:à )?rien)?|(?:ne )?(?:touche|appuie|clique|ouvre|fais|change) (?:à |sur )?rien""",
        order = """^si (?:tu|vous|on)|ça te dit|pourquoi (?:tu|vous|ne pas|pas|on)|(?:peux|pourrais|veux|vas) tu|tu (?:peux|pourrais|veux|vas|dirais|devrais)|(?:pouvez|pourriez|voulez) vous|
            vous (?:pouvez|pourriez|voulez)|(?:quand|dès que|lorsque|si) (?:[^ ]+ )?(?:sera |est )?(?:fini|prêt|terminé|répond|change|sonne|appelle)|
            (?<!(?:^| )(?:je|j'|tu|il|elle|on|ça|cela|qui|quand|si|se|que|ne|le|la|les|un|une|ce|cet|cette|ces|de|du|ou|comment|combien|heure|pourquoi|bouton|x) )
            (?:(?:ouvre|ferme)(?! (?:à|quand|aujourd'hui|demain|le [^ ]+di)(?![^ ]))|envoie|envoies|envoyez|appuie|appuyez|clique|cliquez|ouvrez|supprime|efface|achète|paie|paye|commande|appelle|écris|réponds|répondez|enregistre|partage|transfère|mets|mettez|
            ajoute|enlève|active|désactive|allume|éteins|cherche|copie|colle|télécharge|installe|accepte|refuse|confirme|annule|lance|joue|va|rappelle) [^ ]+""",
    )

    private val portuguese = Speech(
        joins = " (?:e depois|e então|e aí|e também|e|depois|mas|então) ",
        hello = """hey|oi|olá|ei|ok|okay|terp|terppilot|então|bom|e|por favor|agora|desculpa|desculpe|obrigad[oa]|uma pergunta|(?:você )?sabe|sabes|(?:eu )?(?:quero|queria|gostaria de|preciso) saber|
            (?:(?:você|vc|tu) )?(?:me )?(?:pode|poderia|podes|podias|consegue|consegues)(?: por favor)?(?= (?:(?:me )?(?:dizer|falar|contar)(?: me)? (?:{ask})|{read})(?![^ ]))|
            (?:me )?(?:dizer|falar|contar)(?: me)?(?= (?:{ask})(?![^ ]))|
            (?:me (?:diz|diga|fala|fale|conta)|(?:diz|diga|fala|fale)(?: me| pra mim| para mim)?)(?= (?:{ask})(?![^ ]))""",
        ask = """(?:(?:de|a|por|para|pra|em|com|desde|até|do|no|sobre) )?(?:o que|quem|qual|quais|quando|quanto|quanta|quantos|quantas|onde)|aonde|como|cadê|porque|por que|pra que|para que|
            (?:a )?que (?:horas|dia|botão|página|app|aplicativo|tipo|preço|língua|idioma|significa|diz)|se|eh|são|tem|há|existe|custa|custam|vale a pena|funciona|contém|estah|estão""",
        marked = "isso|isto|devo|tenho que|preciso|(?:est|ess)[ea]s? [^ ]+ [^ ]+",
        read = """(?:me )?(?:lê|leia|ler|resume|resuma|resumir|traduz|traduza|traduzir|explica|explique|explicar|descreve|descreva|descrever)(?: me| pra mim| para mim)?|
            (?:faz|faça|me faz|me dá|dá me)(?: uma?)? (?:breve |pequeno )?(?:resumo|tradução)|(?:um )?(?:breve )?resumo""",
        away = """(?:pro|pra|para|ao|aos) (?!(?:mim|nós|a gente|uma?|crianças|(?:o )?(?:$PORTUGUESE_NAMES))(?![^ ]))|com (?!outras|palavras|suas|poucas)|por (?:email|whatsapp|mensagem)|
            em (?:uma?|meu|minha) (?:[^ ]+ )?(?:nota|mensagem|email|resposta|documento)|n[oa] (?:calendário|agenda|resposta|conversa|nota|documento|campo)|
            amanhã|mais tarde|hoje à noite|quando|daqui a|em [^ ]+ (?:minutos?|horas?)|como (?:nota|mensagem|lembrete)""",
        here = """isto|isso|aquilo|aqui|aí$|nisso|nisto|disso|disto|(?<!(?:^| )(?:onde|como|quem|não|já|que|hora|horas) )esta(?= [^ ]+)|este|estes|estas|esse|essa|esses|essas|[dn](?:est|ess)[ea]s?|
            (?:lê|leia|resume|resuma|traduz|traduza|explica|explique) [oa](?=$| pra | em | para )|
            ^(?:quanto (?:custa|eh|fica|sai)|o que (?:diz|significa|eh|estah escrito)|(?:quando|que horas|a que horas) (?:sai|chega|começa|termina|acaba|abre|fecha|parte)|
            do que (?:se trata|fala)|quem escreveu)$""",
        page = """(?:a|na|da|minha|[dn]?(?:est|ess)a) (?:tela|página(?! d[eao] )|imagem|frase|manchete)|(?:o|no|do|[dn]?(?:est|ess)e) (?:ecrã|artigo|texto|parágrafo)|
            (?:est|ess|nest|ness|dest|dess)[ea]s? (?:mensage[mn]s?|e ?mail|conversa|publicação|post|comentários?|documento|pdf|foto|vídeo|lista|app|aplicativo|fatura|conta|receita|oferta|produto|preço|contrato|
            aviso|erro|janela|palavra|site|tabela|formulário)|(?:o|um|no|do|que|est[ea]|ess[ea]) (?:[^ ]+ )?(?:botão|ícone)|(?:diz|escrito|aparece) (?:aqui|aí)|
            (?:isso|isto) (?:diz|significa|quer dizer)|(?:significa|quer dizer|diz) (?:isso|isto)|aqui diz""",
        far = """tempo (?:esta|estah|vai|faz)|previsão|clima|chov[^ ]+|chuva|temperatura|graus|frio|calor|guarda chuva|bateria|alarme|despertador|temporizador|timer|lembretes?|volume|brilho|wifi|wi fi|bluetooth|
            armazenamento|que horas são|que dia|que data|trânsito|perto|próxim[oa]|por aqui|distância|quanto tempo (?:leva|demora)|
            (?:meu|minha|meus|minhas) (?:calendário|agenda|mensage[mn]s?|e ?mails?|notas?|fotos?|compromissos|contatos|contactos|voo|pedidos?|encomendas?|pacote|conta|saldo|celular|telefone|telemóvel)|
            notificações|(?:est|ess|nest|ness)[ea] (?:semana|mês|ano|noite|tarde|manhã|fim de semana|celular|telefone|telemóvel)|música|notícias""",
        maybe = """o que (?:acontece|aconteceria|vai acontecer|rola) (?:se|quando) (?:[^ ]+ )*?
            (?:apert|toc|cliqu|clic|aceit|envi|mand|confirm|escolh|exclu|apag|cancel|compr|pag|assin|recus|abr|fech|pression|carreg)[^ ]*""",
        thing = """(?:est|ess)[ea]s? [^ ]+|(?:não|sem) (?:toque|tocar|toca|aperte|apertar|aperta|abra|abrir|mexa|mexer|mexe|faça|fazer|mude|mudar|envie|enviar) (?:em )?nada""",
        order = """que tal|o que (?:você )?acha de|por que (?:(?:você|vc|tu) )?não (?!(?:funciona|consigo|carrega|posso|aparece|dá)(?![^ ]))|^se (?:você|vc|tu|a gente|der|puder)|
            (?:você|vc|tu) (?:pode|poderia|vai|quer|consegue|podes|vais)|(?:quando|se) (?:[^ ]+ )?(?:chegar|terminar|acabar|estiver|mudar|responder|sair|tocar|ficar)|
            (?<!(?:^| )(?:eu|ele|ela|você|se|que|quem|quando|horas|onde|como|não|o|a|os|as|um|uma|este|esta|esse|essa|de|da|do|x) )
            (?:envia|envie|manda|mande|aperta|aperte|toca|toque|clica|clique|abre|abra|fecha|feche|apaga|apague|exclui|exclua|compra|compre|paga|pague|liga|ligue|escreve|escreva|responde|responda|salva|salve|
            compartilha|compartilhe|encaminha|encaminhe|coloca|coloque|põe|ponha|tira|tire|ativa|ative|desativa|procura|busca|copia|copie|cola|cole|adiciona|baixa|baixe|instala|aceita|aceite|recusa|confirma|cancela|vai|avisa) [^ ]+""",
    )
    private const val PORTUGUESE_NAMES = "português|inglês|espanhol|francês|alemão|italiano|chinês|japonês|coreano|árabe|russo|polonês|polaco|holandês|turco|ucraniano|sueco|grego|romeno"

    private val italian = Speech(
        joins = " (?:e poi|e dopo|e anche|e|ed|poi|ma) ",
        hello = """hey|ehi|ciao|ok|okay|terp|terppilot|allora|e|sih|senti|scusa|scusami|scusi|per favore|per piacere|adesso|ora|grazie|una domanda|sai|(?:voglio|vorrei) sapere|
            (?:mi )?(?:puoi|potresti|può|potrebbe|riesci a|sai)(?: per favore)?(?= (?:(?:dirmi|dirci|dire) (?:{ask})|{read})(?![^ ]))|
            (?:dimmi|dicci|dirmi|dirci|dire|mi dici|mi dica|mi sai dire)(?= (?:{ask})(?![^ ]))(?! quando )""",
        ask = """(?:(?:di|a|da|in|con|su|per|fino a) )?(?:cosa|che|che cosa|chi|quale|quali|quando|quanto|quanta|quanti|quante|dove)|qual|come|perché|dov'è|cos'è|com'è|quant'è|cos'ha|c'è|ci sono|se|eh|sono|
            costa|costano|contiene|funziona|vale la pena|significa|ha|hanno""",
        marked = "devo|(?:quest[oaie]|quell[oaie]|quest'[^ ]+) [^ ]+",
        read = """(?:leggi|legga|legger|traduci|traduca|tradur|tradurr|riassumi|riassuma|riassumer|spiega|spieghi|spiegar|descrivi|descriver)(?:e|mi|l[oa]|mel[oa])?|
            (?:fammi|fai|farmi|dammi) una? (?:breve |piccolo )?(?:riassunto|traduzione)|(?:un )?(?:breve )?riassunto|(?:mi|me l[oa]) (?:leggi|traduci|riassumi|spieghi|descrivi)|
            me l[oa] (?:puoi|potresti|sai) (?:leggere|tradurre|riassumere|spiegare)""",
        away = """all?[oa]? (?!(?:me|noi|voce)(?![^ ]))|per (?!me|noi|una? |bambini|principianti)|con (?!parole|altre|poche)|via|in (?:una?|mia|mio) (?:[^ ]+ )?(?:nota|messaggio|mail|email|risposta|documento)|
            (?:nel|nella|nelle) (?:calendario|agenda|risposta|chat|note|documento|campo)|domani|più tardi|stasera|quando|tra [^ ]+ (?:minut[oi]|or[ae])|come (?:nota|messaggio|promemoria)""",
        here = """questo|questa|questi|queste|quest'[^ ]+|quello|quella|quelli|quelle|ciò|qui|qua|lì$|
            (?:leggi|legga|legger|traduci|tradur|riassumi|riassumer|spiega|spiegar|descrivi|descriver)(?:me)?l[oa]|me l[oa] [^ ]+|cos'è$|
            ^(?:quanto (?:costa|viene|fa|eh|vale)|quant'è|(?:cosa|che cosa|che) (?:dice|significa|vuol dire|c'è scritto|eh)|
            (?:quando|a che ora) (?:parte|arriva|inizia|finisce|comincia|apre|chiude|scade)|di (?:cosa|che) (?:parla|si tratta)|chi l'ha (?:scritto|mandato|inviato))$""",
        page = """(?:lo|sullo|questo) schermo|(?:la|questa) schermata|(?:la|questa|nella|sulla|della) (?:pagina(?! (?:web )?d)|frase)|(?:l'|quest'|nell'|dell'|sull')(?:articolo|immagine|icona|app|offerta|errore|email)|
            (?:il|questo|nel|del) (?:testo|paragrafo)|quest[oaie] (?:messaggi?o?|mail|chat|conversazione|post|comment[oi]|documento|pdf|foto|video|lista|applicazione|fattura|ricetta|prodotto|prezzo|
            contratto|avviso|finestra|parola|sito|tabella|modulo|recension[ei])|(?:il|questo|un|del|quale) (?:[^ ]+ )?(?:pulsante|bottone|tasto)|(?:dice|scritto|vedi|vedo) (?:qui|qua|lì)|
            qui c'è scritto|(?:questo|questa) (?:dice|significa|vuol dire)|(?:dice|significa|vuol dire) quest[oa]""",
        far = """tempo (?:fa|farà)|che tempo|meteo|piov[^ ]+|pioggia|neve|nevica|temperatura|gradi|freddo|caldo|ombrello|batteria|sveglia|allarme|timer|promemoria|volume|luminosità|wifi|wi fi|bluetooth|memoria|
            archiviazione|che or[ae] (?:sono|eh|fa)|che giorno|che data|traffico|vicin[oa]|qui intorno|da queste parti|quanto dista|quanto ci (?:vuole|mette)|
            (?:mi[oa]|miei|mie) (?:calendario|agenda|messaggi|mail|email|note|foto|appuntament[oi]|contatti|volo|ordin[ei]|pacco|conto|saldo|telefono|cellulare)|notifiche|
            quest[ao] (?:settimana|mese|sera|notte|mattina|pomeriggio|weekend|telefono|cellulare)|quest'anno|stasera|canzone|notizie""",
        maybe = """(?:cosa|che cosa|che) (?:succede|succederebbe|succederà|capita) (?:se|quando) (?:[^ ]+ )*?
            (?:prem|clicc|tocc|accett|invi|mand|conferm|scelg|elimin|cancell|annull|compr|pag|firm|rifiut|apr|chiud|schiacc|selezion)[^ ]*""",
        thing = "quest[oaie] [^ ]+|(?:non|senza) (?:toccare|premere|aprire|fare|cambiare|inviare) (?:niente|nulla)",
        order = """(?:che|cosa) ne (?:dici|pensi) (?:di|se)|^se (?:tu|puoi|potessi|riesci|possiamo)|perché non (?!(?:funziona|riesco|posso|va|si|carica|appare)(?![^ ]))|(?<!(?:^| )me l[oa] )(?:puoi|potresti)|vuoi|riesci|
            quando (?:hai|ha|avrà|sarà|eh) (?:finito|pronto|arrivato)|appena|se (?:[^ ]+ )?(?:cambia|risponde|suona)|(?:$ITALIAN_DO)(?:mi|gli|me|glie)?(?:l[oaie]|ne)|
            (?<!(?:^| )(?:io|tu|lui|lei|chi|che|cosa|quando|ora|dove|come|se|si|non|lo|la|il|un|una|questa|di|a|mi|quanto|x) )(?:$ITALIAN_DO) [^ ]+""",
    )
    private const val ITALIAN_DO = "invia|manda|premi|tocca|clicca|apri|chiudi|cancella|elimina|compra|acquista|paga|chiama|scrivi|rispondi|salva|condividi|inoltra|metti|togli|attiva|disattiva|" +
        "accendi|spegni|cerca|copia|incolla|aggiungi|scarica|installa|accetta|rifiuta|conferma|annulla|fai|vai|avvisa|prenota|ordina"

    private val languages = listOf(english, german, spanish, french, portuguese, italian)

    // The other languages of the short commands: whole sentences only, so nothing can hide in them.
    private val short = listOf(
        // Dutch, Polish
        """(?:(?:kun|kan|zou) (?:je|u) (?:me |mij )?(?:even )?(?:zeggen|vertellen) |(?:zeg|vertel) (?:me |mij )?|weet je )?(?:wat (?:staat (?:hier|daar|er hier|er op (?:het|mijn|dit) scherm|er op deze pagina)|
            hier staat|er op (?:het|mijn) scherm staat|(?:is|betekent|kost) (?:dit|dat|het)|(?:dit|dat|het) (?:is|betekent|kost)|zie je hier|doet deze knop|
            gebeurt er als ik (?:op )?(?:[^ ]+ ){1,3}(?:druk|tik|klik))|hoeveel (?:kost (?:dit|dat|het)|(?:dit|dat|het) kost)|waar gaat (?:dit|deze pagina|dit artikel|dit bericht) over|
            wie heeft dit (?:geschreven|gestuurd)|(?:wanneer|hoe laat) vertrekt (?:het|hij|deze))(?: hier| alsjeblieft)?|
            (?:(?:kun|kan|wil|zou) (?:je|u) )?$DUTCH (?:even |kort |voor me |eens )*(?:(?:in|naar) het [^ ]+ )?(?:samenvatten|vertalen|voorlezen|uitleggen)(?: alsjeblieft)?|
            vat $DUTCH (?:even |kort )*samen|vertaal $DUTCH(?: (?:in|naar) het [^ ]+)?|lees $DUTCH (?:even )?voor|leg $DUTCH (?:even )?uit|geef (?:me )?een (?:korte )?samenvatting(?: van $DUTCH)?""",
        """(?:(?:czy )?(?:możesz|mógłbyś|mogłabyś|może pan|może pani) (?:mi )?powiedzieć |powiedz (?:mi )?|proszę )?(?:co (?:tu|tutaj|tam) (?:jest napisane|pisze|widać)|co jest (?:tu|tutaj) napisane|
            co to(?: jest| znaczy)?|co (?:jest|widać) na (?:tym |moim )?ekranie|ile to kosztuje|o czym (?:to jest|jest ta strona|jest ten (?:tekst|artykuł))|kto to napisał|
            (?:kiedy|o której) (?:to )?odjeżdża|co robi ten przycisk|co się stanie (?:jeśli|jak|gdy|kiedy) (?:nacisnę|kliknę|wcisnę) [^ ]+(?: [^ ]+)?)|
            (?:streść|podsumuj|przetłumacz|przeczytaj|wyjaśnij|(?:czy )?(?:możesz|mógłbyś|mogłabyś) (?:mi )?(?:streścić|podsumować|przetłumaczyć|przeczytać|wyjaśnić)) (?:mi )?(?:krótko )?
            (?:to|tę (?:całą )?stronę|całą stronę|(?:ten )?(?:cały )?(?:tekst|artykuł)|tę wiadomość)(?: na (?:polski|angielski|niemiecki|ukraiński))?(?: proszę)?""",
        // Swedish, Danish, Norwegian
        """(?:(?:kan|kunde|skulle) du (?:kunna )?(?:berätta|säga)(?: för)?(?: mig)? |säg (?:mig )?|berätta (?:för mig )?)?(?:vad (?:står det (?:här|där|på (?:skärmen|sidan|den här sidan))|det står (?:här|på skärmen)|
            (?:är|betyder|kostar) (?:det här|detta|det|den)|(?:det här|detta|det|den) (?:är|betyder|kostar)|handlar (?:det här|(?:den här )?(?:sidan|artikeln|texten)) om|finns på skärmen|gör den här knappen|
            händer om jag (?:trycker|klickar) på [^ ]+(?: [^ ]+)?)|hur mycket (?:kostar (?:det här|det|den)|(?:det här|det|den) kostar)|vem har skrivit det här|när (?:går|avgår) (?:det|den))|
            (?:(?:kan|kunde) du )?(?:sammanfatta|översätta?|läsa?(?: upp)?|förklara) (?:det här|detta|(?:hela )?(?:den här )?(?:sidan|texten|artikeln)|det här meddelandet)(?: kort| högt| för mig)*(?: till (?:svenska|engelska|tyska))?(?: tack)?""",
        """(?:(?:kan|kunne|vil) du (?:lige )?(?:fortælle|sige)(?: mig)? |(?:sig|fortæl) (?:mig )?(?:lige )?)?(?:hvad (?:står der (?:her|på (?:skærmen|siden|den her side))|der står (?:her|på skærmen)|
            (?:er|betyder|koster) (?:det her|dette|det|den)|(?:det her|dette|det|den) (?:er|betyder|koster)|handler (?:det her|siden|artiklen|teksten|den her (?:side|artikel)) om|gør den her knap|
            sker der hvis jeg (?:trykker|klikker) på [^ ]+(?: [^ ]+)?)|hvor meget (?:koster (?:det her|det|den)|(?:det her|det|den) koster)|hvem har skrevet det her|hvornår (?:kører|går|afgår) (?:det|den))|
            (?:(?:kan|vil) du (?:lige )?)?(?:opsummere?|oversæt(?:te)?|læse?|forklare?) (?:det her|dette|hele siden|siden|den her side|denne side|(?:hele )?(?:teksten|artiklen)|den her besked)(?: op| højt| kort| for mig)*(?: til (?:dansk|engelsk|tysk))?""",
        """(?:(?:kan|kunne) du (?:fortelle|si)(?: meg)? |(?:si|fortell) (?:meg )?)?(?:hva (?:står (?:det )?(?:her|på (?:skjermen|siden|denne siden))|det står (?:her|på skjermen)|(?:er|betyr|koster) (?:dette|det her|det|den)|
            (?:dette|det her|det|den) (?:er|betyr|koster)|handler (?:dette|siden|denne siden|(?:denne )?artikkelen|teksten) om|gjør denne knappen|skjer (?:hvis|om|når) jeg (?:trykker|klikker) på [^ ]+(?: [^ ]+)?)|
            hvor mye (?:koster (?:dette|det|den)|(?:dette|det|den) koster)|hvem har skrevet dette|når går (?:det|den))|
            (?:(?:kan|kunne) du )?(?:oppsummere?|oversette?|lese?|forklare?) (?:dette|det her|hele siden|siden|denne siden|(?:hele )?(?:teksten|artikkelen)|denne meldingen)(?: opp| høyt| kort| for meg)*(?: til (?:norsk|engelsk|tysk))?""",
        // Turkish, Russian, Ukrainian
        """(?:burada|ekranda|bu sayfada) (?:ne(?:ler)? (?:yazıyor|var|diyor)|ne yazdığını (?:söyle|söyler misin|okur musun))|bu (?:ne|nedir|ne demek|ne anlama geliyor|ne kadar|kaç para|kaç lira)|
            bunun (?:anlamı|fiyatı) (?:ne|nedir|ne kadar)|bu (?:sayfa|yazı|makale|metin) ne (?:hakkında|anlatıyor|diyor)|bunu kim (?:yazmış|yazdı)|(?:bu )?(?:ne zaman|saat kaçta) kalkıyor|bu (?:düğme|buton) ne (?:yapar|yapıyor|işe yarar)|
            [^ ]+(?: [^ ]+){0,2} (?:basarsam|tıklarsam|dokunursam) ne olur|
            (?:bana )?(?:bunu|burayı|(?:tüm |bütün )?(?:bu )?(?:sayfayı|metni|yazıyı|makaleyi|mesajı)) (?:bana )?(?:kısaca )?(?:(?:türkçeye|ingilizceye|almancaya) )?
            (?:özetle|özetler misin|özetleyebilir misin|çevir|çevirir misin|çevirebilir misin|oku|okur musun|okuyabilir misin|açıkla|açıklar mısın|açıklayabilir misin)(?: lütfen)?""",
        """(?:(?:ты )?(?:можешь|можете) (?:мне )?(?:сказать|рассказать) |(?:скажи|скажите|подскажи|подскажите)(?: мне)?(?: пожалуйста)? )?(?:что (?:здесь|тут|там) (?:написано|говорится)|что написано (?:здесь|тут|на экране|на этой странице)|
            что на (?:экране|этой странице)|что это(?: такое| значит| означает)?|что (?:значит|означает) это|сколько (?:это|он|она|оно) стоит|сколько стоит (?:это|он|она)|о ч[её]м (?:это|эта страница|этот текст|эта статья)|
            кто это (?:написал|прислал)|когда (?:он|она|оно|это) (?:отправляется|отходит|уходит|отъезжает|начинается|заканчивается)|что делает эта кнопка|
            что (?:будет|произойд[её]т|случится) если (?:я )?(?:нажать|нажму) (?:на )?[^ ]+(?: [^ ]+)?)(?: пожалуйста)?|
            (?:(?:ты )?(?:можешь|можете) (?:мне )?)?(?:кратко |вслух )?(?:перескажи|перескажите|пересказать|подытожь|подытожить|переведи|переведите|перевести|прочитай|прочитайте|прочитать|прочти|объясни|объясните|объяснить)(?: мне)?(?: вслух| кратко)?
            (?: это(?: сообщение| письмо)?| (?:всю )?(?:эту )?(?:страницу|статью)| (?:весь )?(?:этот )?текст)(?: вслух| кратко)?(?: на (?:русский|английский|немецкий))?(?: пожалуйста)?""",
        """(?:(?:ти )?(?:можеш|можете) (?:мені )?сказати |(?:скажи|скажіть|підкажи|підкажіть)(?: мені)?(?: будь ласка)? )?(?:що (?:тут|там) (?:написано|пише)|що написано (?:тут|на екрані|на цій сторінці)|що на (?:екрані|цій сторінці)|
            що це(?: таке| означає| значить)?|скільки (?:це|він|вона|воно) коштує|скільки коштує (?:це|він|вона)|про що (?:це|ця сторінка|цей текст|ця стаття)|хто це (?:написав|надіслав)|
            коли (?:він|вона|воно|це) (?:відправляється|відходить|від'їжджає|починається|закінчується)|що робить ця кнопка|що (?:буде|станеться) якщо (?:я )?(?:натиснути|натисну) (?:на )?[^ ]+(?: [^ ]+)?)(?: будь ласка)?|
            (?:(?:ти )?(?:можеш|можете) (?:мені )?)?(?:коротко |вголос )?(?:перекажи|перекажіть|переказати|підсумуй|підсумуйте|підсумувати|переклади|перекладіть|перекласти|прочитай|прочитайте|прочитати|поясни|поясніть|пояснити)(?: мені)?(?: вголос| коротко)?
            (?: це(?: повідомлення)?| (?:всю )?(?:цю )?(?:сторінку|статтю)| (?:весь )?(?:цей )?текст| цей лист)(?: вголос| коротко)?(?: на (?:українську|англійську)| українською| англійською)?(?: будь ласка)?""",
        // Japanese, Korean, Chinese
        """(?:ここ|これ|画面|この画面|このページ)(?:に|には|は)?(?:何|なん)(?:が|て|と|って)?書(?:いてある|いてあります|かれている|かれています)(?:の|か|んですか|か教えて|か教えてください)?|
            これ(?:は|って)?(?:何|なに|なん|どういう意味|いくら)(?:ですか|でしょうか|なの)?|(?:これ|それ)は?(?:何時|いつ)に?出(?:る|ます)(?:の|か)?|この(?:ボタン|ページ|記事)は?何(?:ですか|をする(?:の|んですか)?|について(?:ですか)?)|
            [^ ]{1,12}を?押(?:したら|すと)どうな(?:る|ります)(?:の|か)?|
            (?:これ|この(?:ページ|記事|文章|メール|メッセージ|画面)|ページ|記事)(?:全体|全部|全文)?を?(?:(?:日本語|英語)に)?(?:要約し|翻訳し|訳し|説明し|読み上げ|読ん)[てで](?:ください|くれる|くれますか|もらえますか)?""",
        """(?:여기에?|화면에|이 화면에|이 페이지에) ?(?:뭐라고|뭐가|뭐) ?(?:써 ?있어|쓰여 ?있어|적혀 ?있어|나와 ?있어|있어)요?|(?:이거|이게|이건) ?(?:뭐야|뭐예요|뭐에요|뭔가요|무슨 ?(?:뜻|말|내용)이(?:야|에요)|얼마(?:야|예요|에요|인가요)?|누가 (?:썼어|보냈어)요?)|
            (?:이거|이걸|이것|이 ?(?:페이지|글|기사|문서|메일|메시지|화면))(?: 전체)?[을를]? ?(?:전부 |다 |좀 |짧게 |간단히 )*(?:(?:한국어|영어)로 )?(?:요약해|번역해|설명해|읽어) ?(?:줘|주세요|줄래|줄 수 있어)요?|
            [^ ]{1,12} 누르면 어떻게 (?:돼|되나요|돼요)|이 버튼은? 뭐(?:야|예요|하는 거야)|(?:몇 ?시에|언제) (?:출발해|떠나)요?""",
        """[请請]?(?:你)?(?:能|可以|能不能)?(?:帮我|幫我)?(?:告诉我|告訴我|看看)?(?:这里|這裡|這裏|这儿|屏幕上|螢幕上|这个页面|這個頁面|这页|這頁)上?(?:写|寫|说|說|显示|顯示|讲|講)(?:的是|了|着|著)?(?:什么|什麼|啥)[吗呢啊呀]?|
            [这這][个個]?(?:是(?:什么|什麼|啥)(?:意思)?|(?:什么|什麼|啥)意思|多少[钱錢]|怎么[卖賣])[吗呢啊呀]?|(?:这篇文章|這篇文章|这个页面|這個頁面|这段话|這段話)(?:主要)?[讲講说說](?:了|的是)?(?:什么|什麼)|
            [请請]?(?:你)?(?:能|可以|能不能)?(?:帮我|幫我|给我|給我)?(?:总结|總結|概括|翻译|翻譯|读|讀|念|解释|解釋)(?:一下)?(?:整[个個]?)?(?:这个|這個|[这這][页頁]|(?:这个|這個)?(?:页面|頁面)|[这這]篇文章|这段话|這段話|[这這]条消息)(?:吗)?|
            把(?:这个|這個|这段话|這段話|[这這]篇文章|这个页面|這個頁面)(?:翻译|翻譯)成(?:中文|英文|英语|英語)|如果我?(?:按|点|點|点击|點擊)(?:下|了)?[^ ]{1,8}[会會](?:怎么样|怎麼樣|怎样|怎樣|发生什么|發生什麼)|
            (?:这个|這個|它)(?:按钮|按鈕)?(?:几点|幾點|什么时候|什麼時候)(?:出发|出發|发车|發車|开|開)|[这這][个個]按[钮鈕]是(?:做什么|做什麼|干什么|幹什麼)的""",
        // Arabic, Hindi, Indonesian, Vietnamese
        """(?:(?:هل )?(?:يمكنك|تقدر|ممكن) (?:أن )?(?:تخبرني|تقول لي) |قل لي |أخبرني )?(?:ماذا (?:مكتوب|يوجد|كتب) (?:هنا|على الشاشة)|ما المكتوب هنا|ما هذا|ما هذه|ما (?:معنى|سعر) هذا|ماذا يعني هذا|ماذا يقول هذا|
            كم (?:سعر|ثمن) هذا|كم يكلف(?: هذا)?|بكم هذا|عن ماذا (?:تتحدث|تتكلم) هذه الصفحة|من كتب هذا|متى (?:يغادر|تغادر|ينطلق)|ماذا يفعل هذا الزر|ماذا (?:يحدث|سيحدث) (?:إذا|لو) (?:ضغطت|نقرت) (?:على )?[^ ]+(?: [^ ]+)?)|
            (?:هل )?(?:(?:يمكنك|ممكن) (?:أن )?)?(?:لخص|لخصي|تلخص|تلخيص|ترجم|ترجمي|تترجم|ترجمة|اقرأ|اقرئي|تقرأ|قراءة|اشرح|اشرحي|تشرح|شرح) (?:لي )?
            (?:هذا|هذه|كل الصفحة|(?:هذه )?الصفحة(?: كاملة| كلها)?|(?:هذا )?(?:المقال|النص)(?: كاملا| كله)?|هذه الرسالة)(?: إلى (?:العربية|الإنجليزية)| بصوت عال)?(?: من فضلك)?""",
        """(?:(?:क्या (?:आप|तुम) )?(?:मुझे )?(?:बता सकते (?:हैं|हो)|बताओ|बताइए)(?: कि)? )?(?:(?:यहाँ|यहां|स्क्रीन पर|इस पेज पर) क्या (?:लिखा है|है|दिख रहा है)|(?:यह|ये) क्या है|इसका (?:क्या मतलब|मतलब क्या) है|
            (?:यह|ये) कितने (?:का|की) है|इसकी कीमत (?:क्या|कितनी) है|(?:यह|ये) किस बारे में है|(?:यह|ये) किसने (?:लिखा|भेजा)(?: है)?|(?:यह|ये) कब (?:निकलती|निकलता|छूटती) है|(?:यह|ये) बटन क्या करता है|
            (?:अगर )?(?:मैं )?[^ ]+(?: बटन)? (?:दबाने से|दबाऊँ तो|दबाऊं तो) क्या होगा)|
            (?:इसे|इसको|इस पेज को|पूरे पेज को|इस (?:लेख|मैसेज|संदेश) को) (?:(?:हिंदी|हिन्दी|अंग्रेज़ी) में |ज़ोर से |संक्षेप में )?(?:पढ़ो|पढ़कर सुनाओ|पढ़कर सुनाइए|पढ़िए|समझाओ|समझाइए|अनुवाद करो|अनुवाद कीजिए|ट्रांसलेट करो)|
            (?:इसका|इस पेज का|पूरे पेज का|इस लेख का) (?:(?:हिंदी|हिन्दी|अंग्रेज़ी) में )?(?:सारांश|अनुवाद|मतलब) (?:बताओ|बताइए|दो|दीजिए|करो|कीजिए)""",
        """(?:(?:bisa|bisakah|tolong|coba)(?: kamu| anda)? )?(?:(?:beri ?tahu|kasih tahu|bilang)(?: aku| saya)? )?(?:apa (?:yang (?:tertulis|ada) di (?:sini|layar|layar ini|halaman ini)|isi (?:halaman|pesan|layar) ini|ini|arti(?:nya)? ini|maksud(?:nya)? ini)|
            ini (?:apa|apaan|artinya apa|maksudnya apa|tentang apa|intinya apa|berapa(?: harganya)?|harganya berapa)|berapa harga(?:nya| ini)|halaman ini tentang apa|siapa yang (?:menulis|tulis) ini|(?:jam berapa|kapan) (?:ini )?berangkat(?:nya)?|tombol ini untuk apa|
            apa yang terjadi (?:kalau|jika) (?:saya |aku )?(?:tekan|menekan|pencet|klik) [^ ]+(?: [^ ]+)?)|
            (?:(?:bisa|bisakah|tolong|coba)(?: kamu| anda)? )?(?:ringkas|ringkaskan|rangkum|rangkumkan|terjemahkan|bacakan|jelaskan) (?:ini|(?:seluruh )?(?:halaman|artikel|teks|pesan) ini)(?: ke (?:dalam )?(?:bahasa )?(?:indonesia|inggris))?(?: dong| ya| untuk saya)?""",
        """(?:(?:bạn )?(?:có thể )?(?:nói )?cho (?:tôi|mình) biết )?(?:(?:ở )?(?:đây|trên màn hình|màn hình|trang này) (?:viết|ghi|nói|có|hiện) (?:cái )?gì|cái này (?:là (?:cái )?gì|(?:có )?nghĩa là gì|bao nhiêu(?: tiền)?|giá bao nhiêu|để làm gì)|
            (?:trang|bài) này nói về (?:cái )?gì|đây là (?:cái )?gì|ai viết cái này|(?:mấy giờ|khi nào) (?:nó )?(?:khởi hành|chạy)|nút này để làm gì|(?:điều|chuyện) gì (?:sẽ )?xảy ra nếu (?:tôi )?(?:bấm|nhấn)(?: vào)? [^ ]+(?: [^ ]+)?)(?: vậy| thế)?|
            (?:bạn )?(?:có thể )?(?:hãy )?(?:tóm tắt|dịch|đọc|giải thích)(?: giúp (?:tôi|mình)| cho (?:tôi|mình))? (?:cái này|(?:toàn bộ |cả )?(?:trang|bài|bài viết|đoạn|tin nhắn|văn bản) này)(?: (?:sang|ra) tiếng (?:việt|anh))?(?: được không| đi| giúp (?:tôi|mình)| cho (?:tôi|mình))?""",
    ).map(::shape)
    private const val DUTCH = "(?:dit|dat|het|(?:deze|de) (?:hele )?(?:pagina|tekst|mail)|(?:dit|het) (?:hele )?(?:artikel|bericht))"

    private val entire = shape("""(?<![^ ])(?:(?:whole|entire|full|complete) (?:web ?)?(?:page|article|text|story|thread|chat|conversation|document|list|thing|e ?mail|mail|message|post|menu|site|recipe)|
        all of (?:this|it|that)|everything (?:on|in) (?:this|the) (?:page|article|site|list|chat)|to the (?:very )?(?:end|bottom)|top to bottom|start to finish|beginning to end|
        all the (?:comments|messages|reviews|replies|results|prices)|rest of (?:it|this|the (?:page|article|text))|
        (?:ganze|gesamte|komplette|vollständige)[rnsm]? (?:webseite|seite|artikel|text|beitrag|chat|verlauf|unterhaltung|liste|dokument|mail|nachricht|geschichte|rezept)|alles auf (?:der|dieser) seite|
        (?:seite|artikel|text) (?:ganz|komplett|vollständig)|bis (?:zum|ans) (?:ende|schluss)|von (?:oben|anfang) bis (?:unten|ende)|rest (?:der seite|des artikels|vom artikel)|
        tod[oa] (?:el|la|este|esta) (?:artículo|texto|página|conversación|lista|hilo)|(?:artículo|texto|página|conversación|lista) (?:enter[oa]|complet[oa])|hasta (?:el final|abajo del todo)|de principio a fin|de arriba abajo|resto (?:de la página|del artículo)|
        (?:toute|tout) (?:l'|la |le |cet |cette |ce )(?:page|article|texte|message|conversation|liste|fil|discussion)|(?:page|article|texte|conversation|liste|message) (?:enti[eè]re?|compl[eè]te?|en entier)|
        jusqu'(?:à la fin|au bout|en bas)|du début à la fin|de haut en bas|reste de (?:la page|l'article)|
        (?:página|artigo|texto|conversa|lista|matéria|notícia) (?:tod[oa]|inteir[oa]|complet[oa])|tod[oa] (?:o|a|est[ea]|ess[ea]) (?:página|artigo|texto|conversa|lista)|até o (?:fim|final)|até ao fim|do (?:começo|início) ao fim|resto d[oa] (?:página|artigo|texto)|
        tutt[oa] (?:il|la|l'|questo |questa |quest')? ?(?:articolo|testo|pagina|conversazione|lista)|(?:articolo|testo|pagina|conversazione|lista) (?:inter[oa]|complet[oa]|per intero)|fino (?:alla fine|in fondo)|dall'inizio alla fine|resto (?:della pagina|dell'articolo)
        )(?![^ ])""")
    private val everywhere = shape("""(?:hele|hela) (?:den här )?(?:pagina|artikel|tekst|bericht|sidan|texten|siden|teksten)|całą|cały|(?:tüm|bütün) (?:bu )?(?:sayfa|metn|yazı|makale)|всю |весь |全体|全部|全文|전체|전부|整[个個]?(?:这|這|页|頁|篇)|
        كل الصفحة|كاملة|كلها|كاملا|كله|पूरे पेज|seluruh |toàn bộ |cả (?:trang|bài)""")
}
