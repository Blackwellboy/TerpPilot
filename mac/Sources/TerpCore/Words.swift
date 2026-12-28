import Foundation

/// What counts as a spoken yes, no or stop. Decided here, never by a model.
public enum Words {
    static let filler: Set<String> = ["uh", "um", "er", "please", "terp", "terppilot", "pilot", "hey", "oh", "well", "man", "bro", "thanks", "thank", "you", "just", "so", "and"]
    static let yes: Set<String> = ["yes", "yeah", "yep", "yup", "sure", "absolutely", "definitely", "confirm", "confirmed", "approved", "do it", "go ahead", "go for it", "send it",
                                   "delete it", "yes do it", "of course", "affirmative", "ok do it", "okay do it", "ok yes", "okay yes"]
    static let afterYes: Set<String> = ["yes", "yeah", "yep", "do", "it", "go", "ahead", "for", "that", "that's", "thats", "fine", "right", "correct", "i'm", "im", "sure", "delete",
                                        "send", "remove", "them", "this", "one", "now", "ok", "okay"]
    static let against: Set<String> = ["no", "nope", "nah", "not", "don't", "dont", "stop", "cancel", "never", "wait", "hold", "actually", "but", "leave", "skip", "forget", "abort",
                                       "undo", "instead"]

    private static let notWord = Rule(#"[^\p{L}\p{N}\p{M}' ]+"#)

    public static func clean(_ text: String) -> [String] {
        notWord.replace(text.folding(options: [.caseInsensitive, .diacriticInsensitive, .widthInsensitive], locale: nil).lowercased().replacingOccurrences(of: "’", with: "'"), " ").split(separator: " ").map(String.init)
    }

    static func joined(_ text: String) -> String { clean(text).joined(separator: " ") }

    /// Keep explicit identifiers intact through fuzzy matching. The groups
    /// distinguish 2.2 from 22, and text comparison preserves leading zeros.
    static func numbersMatch(_ request: String, _ candidate: String) -> Bool {
        guard request.contains(where: \.isNumber) else { return true }
        func groups(_ text: String) -> [Substring] {
            text.folding(options: .widthInsensitive, locale: nil).split { !$0.isNumber }
        }
        return groups(request) == groups(candidate)
    }

    /// For app and control names, stripping marks can merge different
    /// letters (for example, Cyrillic й and и). Keep normal command folding
    /// for names that already reduce to ASCII, including Latin accents.
    static func targetName(_ text: String) -> String {
        let folded = joined(text)
        guard !folded.utf8.allSatisfy({ $0 < 128 }) else { return folded }
        let name = text.folding(options: [.caseInsensitive, .widthInsensitive], locale: nil)
            .lowercased().replacingOccurrences(of: "’", with: "'")
        return notWord.replace(name, " ").split(separator: " ").joined(separator: " ")
    }

    /// These words as they were written before `clean`, with their accents.
    static func original(_ words: String, in text: String) -> String {
        let want = clean(words), all = text.split(whereSeparator: \.isWhitespace).map { $0.trimmingCharacters(in: .punctuationCharacters) }.filter { !$0.isEmpty }
        guard !want.isEmpty, all.count >= want.count else { return words }
        for i in (0...(all.count - want.count)).reversed() where clean(all[i..<(i + want.count)].joined(separator: " ")) == want { return all[i..<(i + want.count)].joined(separator: " ") }
        return words
    }

    // Names that listeners get wrong in the same few ways, mended before anything else looks at the words.
    private static let names: [(Rule, String)] = [
        (#"\b(?:terp|turp|turb|terb|tarp|turk) ?pilot\b"#, "TerpPilot"), (#"\bhey,? (?:turp|tarp|derp|turf|terb|turk)\b"#, "Hey Terp"),
        (#"\b(?:ex)?cal(?:i|a)?[ -]?draw\b"#, "Excalidraw"), (#"\bo ?b ?s\b"#, "OBS"), (#"\bx ?code\b"#, "Xcode"),
    ].map { (Rule($0.0, .caseInsensitive), $0.1) }

    public static func mend(_ text: String) -> String {
        mendNames(text).trimmingCharacters(in: .whitespacesAndNewlines)
    }
    static func mendNames(_ text: String) -> String {
        names.reduce(text) { $1.0.replace($0, $1.1) }
    }

    // MARK: stop, yes, no

    private static let stop = Rule(#"(?:(?:oh|no|wait|okay|ok|hey|terp|terp ?pilot|please|just|whoa|yo) )*(?:stop|cancel|abort|never ?mind|forget it|hold on|stop (?:it|that|everything|right there|now)|cancel (?:it|that|everything)|forget (?:about )?(?:it|that))(?: (?:please|terp ?pilot|terp|now|it|that))*"#)
    public static func isStop(_ text: String) -> Bool {
        let said = joined(text)
        return (said.hasPrefix("and ") && joined(repeatedAnd.replace(text, "")) == "and stop") || stop.full(said) != nil
    }
    /// Clear requests to stop, without matching a negation or a sentence that only mentions stopping.
    private static let stopLead = #"(?:(?:oh|no|wait|okay|ok|hey|terp(?: ?pilot)?|please|just|whoa|yo) )*"#
    private static let stopRequest = Rule(
        #"^"# + stopLead + #"(?:"# +
        #"(?:that(?:'?s| is| was) )?(?:the )?wrong (?:window|one|thing|app|tab|screen|field|button|page|file|item|place) (?:and |just |please |so )*stop"# +
        #"|(?:i (?:said|told you|asked you)(?: to)?|i (?:wanted|needed|want|need) you to|i(?:'?ve| have) told you to|did(?:n'?t i| i not) (?:tell|told|ask|asked) you to|(?:can|could|would|will) you|you can)(?: (?:please|just|now))* stop"# +
        #")"# +
        #"(?: (?:it|that|this|please|now|right now|right away|at once|immediately|for now|already|thanks|thank you|terp(?: ?pilot)?))*$"#,
        .caseInsensitive
    )
    private static let stopStatement = Rule(
        #"^"# + stopLead + #"(?:that(?:'?ll| will) do(?: (?:please|thanks|thank you|terp(?: ?pilot)?))*|scrap (?:that|this|it)(?: (?:please|now|already|for now|thanks|thank you|terp(?: ?pilot)?))*)$"#,
        .caseInsensitive
    )
    // Keep apostrophes within contractions such as “that’ll” and “didn't”.
    // Joining the words first would lose the distinction between a request and a quotation.
    private static let quotedStop = Rule(#"["“”„‟«»‹›「」『』＂`]|(?<!\p{L})['‘’]|['‘’](?!\p{L})"#)
    /// A stop or a clear request to stop while a job is running. `spoken` is Terp's own speech, so its echo does not interrupt it.
    public static func isStopRequest(_ text: String, hearing spoken: String? = nil) -> Bool {
        if isStop(text) { return true }
        let said = joined(text)
        guard !quotedStop.has(text),
              stopRequest.full(said) != nil || (!text.contains("?") && !text.contains("？") && stopStatement.full(said) != nil) else { return false }
        if let spoken, !spoken.isEmpty, joined(spoken).contains(said) { return false }
        return true
    }

    private static let enough = Rule(#"(?:(?:ok|okay|alright|all right|yeah|yep|terp ?pilot|terp|right|perfect|nice|cool|and|just|you can|please) )*(?:stop (?:the )?scroll(?:ing)?|stop there|(?:right )?there|that's (?:good|enough|fine|it|perfect)|enough|hold it|hold up|pause|pause it|pause (?:the )?scroll(?:ing)?|wait|good|quit scrolling|don't scroll)(?: (?:please|now|there|terp ?pilot|terp|for now|thanks|thank you))*"#)
    /// While a page scrolls by itself, more words end it.
    public static func isEnough(_ text: String) -> Bool { enough.full(joined(text)) != nil || isStop(text) }

    private static let doubts = Rule(#"^(?:(?:wait|uh|um|oh|hey) )*(?:are |is |will |did |do )?(?:you|it|that) (?:really )?(?:sure|right|correct)\b"#)
    private static let deeds: [Set<String>] = [["send", "post", "share", "publish", "submit", "reply"], ["delete", "remove", "erase", "trash", "discard", "clear", "empty"], ["buy", "pay", "order", "purchase"]]
    // A noun can look like a verb: "Post will be permanently deleted".
    // An explicit reply to a generic OK must match a whole, unambiguous
    // confirmation, never an arbitrary word from an app's dialog.
    private static let confirmation = Rule(#"(?:ok|okay|yes|continue|proceed|confirm|ja|weiter|fortfahren), in the dialog “(?:"# +
        #"(?:permanently )?(delete|remove|erase|discard)(?: (?:(?:this|the|these|all|all the|selected|\d+) )?(?:files?|documents?|items?|photos?|messages?|drafts?|posts?|changes?))?(?: permanently)?|"# +
        #"(send)(?: (?:(?:the|this|these|selected) )?(?:messages?|emails?|repl(?:y|ies)|invitations?))?(?: now)?|"# +
        #"(?:(?:diese |die )?(?:datei|dateien|nachricht|nachrichten) )?(?:endgültig )?(löschen)|(senden))\?"# +
        #"(?: (?:this (?:action )?(?:cannot|can['’]t) be undone|dies kann nicht rückgängig gemacht werden)[.!]?)?”"#, .caseInsensitive)
    /// "Send it" is no yes to a question about deleting.
    static func fits(_ said: [String], _ question: String, german: Bool = false) -> Bool {
        // A draft can contain the words “in the dialog” too. Never widen
        // the action to include that draft or a quoted window description.
        let heading = confirmation.full(question)?.first ?? String(question.prefix { $0 != ":" && $0 != "“" && !$0.isNewline })
        let action = german ? GermanControls.action(heading) : nil
        let about = Set(clean(action ?? heading))
        return deeds.allSatisfy { $0.isDisjoint(with: said) || !$0.isDisjoint(with: about) }
    }
    // Check the original text before folding strips question and quotation marks.
    // Keep the same question marks as the desktop approval corpus, including
    // the Greek question mark, interrobangs, emoji and vertical forms.
    static let questionMark = Rule(#"[?¿\x{037E}՞؟፧᥅‽⁇⁈⁉❓❔⳺⳻⸘⸮⹔꘏꛷︖﹖？𑅃𞥟🙹🙺🙻🯄]"#)
    private static let quotedAnswer = Rule(#"^\s*["'“”‘’„«»‹›「『＂]|["'“”‘’„«»‹›」』＂][\s.!]*$|…|\.{2,}"#)
    static func unclearAnswer(_ text: String) -> Bool { questionMark.has(text) || quotedAnswer.has(text) }
    /// True for a clear yes to this question, false for a clear no, nil for anything else.
    public static func verdict(_ text: String, to question: String? = nil) -> Bool? {
        if questionMark.has(text) || doubts.has(joined(text)) { return nil }              // "you sure?" is a question back
        let said = clean(text).filter { !filler.contains($0) }
        if said.isEmpty { return nil }
        if said.count > 8 { return ["no", "nope", "nah", "don't", "dont", "stop", "cancel"].contains(said[0]) ? false : nil }          // "no, send it to ... instead"
        if !against.isDisjoint(with: said) { return false }
        if quotedAnswer.has(text) { return nil }
        for n in [3, 2, 1] where said.count >= n {
            if yes.contains(said.prefix(n).joined(separator: " ")), Set(said.dropFirst(n)).isSubset(of: afterYes) { return question.map { fits(said, $0) } ?? true ? true : nil }
        }
        return nil
    }

    /// Nothing in it but an answer. "No, delete the lamp order instead" is an answer and a new request.
    public static func onlyAnswer(_ text: String) -> Bool { Set(clean(text)).isSubset(of: filler.union(against).union(afterYes).union(["alone", "be", "yet", "later", "today", "all", "really", "want", "to", "i", "mind", "is", "wrong", "good"])) }

    // MARK: ways of listening

    public enum Mode: Sendable { case hush, loud, dictate, dictationShortcut }
    private static let lead = #"(?:(?:okay|ok|alright|all right|hey|yo|bro|dude|man|actually|now|and|so|please|well|terp|terp ?pilot|hang on|can you|could you|just|i need you to|i want you to|for now|oh|wait) )*"#
    private static let hush = Rule("^" + lead + #"(?:(?:be|stay|keep) (?:quiet|silent)|(?:stop|quit|no more) talking|shut up|hush|quiet mode|silent mode|don't (?:talk|say anything)|mute yourself|talk less)\b(?! about)(?! off)"#)
    private static let loud = Rule("^" + lead + #"(?:(?:you can|start) (?:talk|speak|talking|speaking)(?: again)?|unmute yourself|talk to me(?: again)?|quiet mode off|(?:turn off|end|stop|leave) (?:quiet|silent) mode|you can unmute)\b"#)
    private static let dictate = Rule("^" + lead + #"(?:type (?:everything|what|whatever) i say|(?:start|take|begin) (?:a )?dictat\w+|dictation(?: mode)?\b(?! (?:mode )?off)|write down everything i say|let me dictate|i'm (?:gonna|going to) dictate)\b"#)
    private static let done = Rule(#"(?:(?:okay|ok|alright|and|now|yeah|terp|terp ?pilot) )*(?:(?:i'm |we're |that's it |all )?done(?: (?:dictating|typing|with that))?|(?:stop|end|finish) (?:dictating|dictation|typing)|dictation off|that's (?:it|all))"#)

    public static func mode(_ text: String, live: Bool = false) -> Mode? {
        let said = joined(text)
        if dictate.has(said) { return live ? .dictationShortcut : .dictate }
        return loud.has(said) ? .loud : hush.has(said) ? .hush : nil
    }
    public static func endsDictation(_ text: String) -> Bool { done.full(joined(text)) != nil }

    private static let scratch = Rule(#"(?:(?:um|uh|no|wait|okay|oh|actually) )*(?:scratch|delete|erase|undo|remove|forget) (?:that|the last (?:one|bit|part|sentence|line)|that last (?:one|bit|part|sentence|line))"#)
    /// "Scratch that": what was dictated last should go.
    public static func isScratch(_ text: String) -> Bool { scratch.full(joined(text)) != nil }

    private static let goodbye = Rule(#"(?:(?:okay|ok|alright|all right|cool|great|perfect|thank you|thanks|thank|you|terp ?pilot|terp|well|now|so|that's (?:it|all)(?: for (?:now|today))?|we're done|i'm done|please|just|and|you can|can you|you may|go ahead and|bye|goodbye) )*(?:turn (?:yourself|your self) off|turn off yourself|shut (?:yourself|your self) (?:off|down)|hang up|end (?:the|this) call|stop listening|go to sleep|sign off|(?:good ?bye|bye bye|bye|see you later|see you|talk to you later|good night)(?: terp ?pilot| terp)?)(?: (?:now|please|terp ?pilot|terp|thanks|thank you|bro|man))*"#)
    /// Done, and the microphone should close. "Turn it off" is about something else.
    public static func isGoodbye(_ text: String) -> Bool { goodbye.full(joined(text)) != nil }

    // MARK: when is a sentence over

    private static let half = Rule(#"(?:\.\.+|…)\W*$|\b(?:and|or|but|so|because|then|to|the|a|an|some|of|with|for|like|um|uh)\W*$"#, .caseInsensitive)
    /// A bare conjunction at the end is still waiting for the rest. Closed or quoted words are finished.
    private static let unfinishedEnd = Rule(#"(?:^|\s)(?:and|to)(?:\s*[,;:]|\s*(?:\.\.+|…))?\s*$"#, .caseInsensitive)
    private static let literalEnd = Rule(#"(?:(?:click|press|tap|hit|select|choose)(?: on)?(?: the)?|(?:type|write|enter|spell)(?: the word)?) (?:and|to)"#)
    private static let endsTo = Rule(#"\bto\W*$"#, .caseInsensitive)
    private static let whWord = Rule(#"\b(?:what|who|whom|whose|where|which|when|why|how)\b"#, .caseInsensitive)
    private static let infinitiveAtEnd = Rule(#"\b(?:want|need|have|has|had|going|supposed|ought|used|able|about|plan|plans|planned|planning|hope|hopes|hoping|try|tries|trying|like|love|hate|prefer|ready|expected|expect|expects|expecting|mean|meant|choose|chose|decide|decided|ask|asked|tell|told|know|learn|remember|forget|wish|wished|would|should|could|can|will|may|might|must|use|do)\s+to\W*$"#, .caseInsensitive)
    private static let objectInfinitiveAtEnd = Rule(#"\b(?:want|need|expect|ask|tell)(?: (?:you|me|him|her|us|them))?\s+to\W*$"#, .caseInsensitive)
    // A prohibition can be the request or a constraint on viewing. Never
    // promote the contents of a reminder, message or quotation to a command.
    private static let viewAction = #"(?:please )?(?:open|view|preview|show(?: me)?) (?:(?:the|my|our|this|that) )?(?:(?:most recent|last|latest|newest|recent|previous|next|first|original|current|new|updated|revised|saved|unsent|unread|selected|open|final) ){0,2}(?:draft|message|email|letter|note|document|report)"#
    private static let joinGap = #"[\s,\p{Pd};:….]"#
    // Compare the same phrases as limitsViewing, allowing punctuation
    // supplied by speech recognition ("Please, open the draft and …").
    private static let spokenView = viewAction.replacingOccurrences(of: " ", with: joinGap + "+")
    private static let viewPrefix = #"(?:"# + spokenView + joinGap + #"+(?:(?:and|then|but)"# + joinGap + #"+)*)?"#
    private static let optionalPlease = #"(?:please"# + joinGap + #"+)?"#
    private static let untilTold = Rule(
        #"^"# + viewPrefix + optionalPlease + #"(?:don['’]?t|do not|never) "# +
        #"(?:(?!(?:and|then|but|or)\b)[\w'’]+ )+until i (?:tell|ask) you to[ ,;:….!?]*$"#, .caseInsensitive)
    private static let whInfinitive = Rule(#"(?:(?:which|what|whose)(?:\s+\w+)?|(?:who|whom|where|when|why|how)(?:\s+not)?)\s+to\W*"#, .caseInsensitive)
    private static let refusesToEnd = Rule(#"\b(?:not|never|cannot|don['’]t|doesn['’]t|didn['’]t|isn['’]t|aren['’]t|wasn['’]t|weren['’]t|haven['’]t|hasn['’]t|hadn['’]t|won['’]t|wouldn['’]t|can['’]t|couldn['’]t|shouldn['’]t|mustn['’]t|needn['’]t)\b[^.!?;:]*\b(?:want|wanted|need|needed|mean|meant|intend|intended|plan|planned|expect|expected|hope|hoped|like|liked|love|loved|have|has|had|going|supposed|able|ready|used|use|ought)\s+to\W*$"#, .caseInsensitive)
    private static let asksFrom = Rule(#"^\W*(?:what|who|whom|whose|where|which|when|why|how)\b"#, .caseInsensitive)
    // “The newsletters I subscribed to” already names the object of “to”.
    // Require a noun phrase before the subject, and an object with transfer
    // verbs: “the folder I saved it to” is complete, “the file I sent to” isn't.
    private static let relativeTo = Rule(
        #"(?:show|find|list|open|read|display|tell|give|bring up|pull up|go to|take me to)(?: me| us)? "# +
        #"(?:(?!(?:me|us|and|or|then|but|to)\b)[\w'-]+ ){1,8}"# +
        #"(?:i|you|we|they|he|she|it|this)(?:'(?:ve|re|m|s|d)| (?:have|has|had|am|is|are|was|were))?(?: been(?: just| recently| last)?|(?: just| recently| last)(?: been)?)? "# +
        #"(?:subscrib(?:e[sd]?|ing)|repl(?:y|ies|ied|ying)|(?:respond|listen|talk)(?:s|ed|ing)?|spoke|spoken|speaking|went|been|"# +
        #"(?:belong|link|point)(?:s|ed)?|(?:wrote|written|sent|saved|moved|copied|forwarded) (?:it|them|this|that)) to"#
    )
    /// A dangling "to" can also be a finished question or a refused infinitive.
    private static func unfinished(_ text: String) -> Bool {
        guard unfinishedEnd.has(text) else { return false }
        let command = Reflexes.civil(text)
        guard literalEnd.full(command) == nil else { return false }
        if endsTo.has(text) {
            if refusesToEnd.has(text) || untilTold.has(text.flat) { return false }
            if infinitiveAtEnd.has(text) || objectInfinitiveAtEnd.has(text) { return true }
            if let question = whWord.find(text) {
                // “Which button to” needs a verb. “Who you spoke to” already has one.
                return whInfinitive.full(String(text[question.range.lowerBound...])) != nil
            }
            if relativeTo.full(command) != nil { return false }
        }
        return true
    }
    private static let closing = Rule(#"\b(?:close|quit|exit|shut down) .+"#, .caseInsensitive)
    private static let wish = Rule(#"^\W*i(?:'d like| want| need| would like)\b"#, .caseInsensitive)
    private static let telling = Rule(#"^\W*(?:(?:so|well|okay|ok|and|hey|um|also|but)\W+)*(?:i|i'm|i've|i'll|we|we're|we've|my|our|there's|there|it|it's|he|she|they|this|that|the|actually|basically)\b"#, .caseInsensitive)

    /// How many seconds of quiet mean that this is all. After half a sentence more is likely to come.
    public static func settles(_ text: String) -> Double {
        if half.has(text) || stump(text) != nil || Slips.hangs(text) { return 1.8 }
        if closing.has(text) { return 1.4 }
        if text.contains("?") || wish.has(text) { return 0.7 }
        return telling.has(text) ? 1.4 : 0.75
    }

    private static let begun = Rule(#"(?:(?:hey|ok|okay|please|terp|and|then|now|so|can you|could you|will you|would you|i want you to|i want to|let's) )*(open(?: up)?|launch|go(?: (?:back )?to)?|click(?: on)?|press|tap(?: on)?|hit|select|choose|pick|switch(?: (?:over )?to)?|type(?: in)?|write|search(?: for)?|look for|find|show me|tell me|turn(?: (?:on|off|up|down))?|set|put|add|delete|remove|move|drag|scroll to|bring up|close the|open the|go to the|click the|click on the|press the)(?: (?:the|a|an|my))?"#)
    /// Only how a request begins: "can you", "I want you", "no, I", "how about". Whoever stops there is looking for the word, and has asked for nothing yet.
    private static let leadIn = Rule(
        #"^\W*(?:(?:um+|uh+|okay|ok|so|and|then|well|hey|hi|please|now|also|but|actually|yeah|yes|no|or|terp ?pilot|terp)\W+)*(?:(?:can|could|would|will|should|do|did|are|have) you|(?:can|could|should) (?:we|i)|you (?:can|could|should)|i(?: would|['’]d)?(?: (?:really |just )?(?:want|need|like|think|was))?(?: you)?|maybe(?: (?:you|we|i))?(?: (?:can|could|should))?|if (?:you|we|i)(?: (?:can|could|would))?|(?:how|what) about|what if|let['’]?s|let me|(?:is|are) there)(?: (?:please|just|maybe|also|really|to|go ahead and))*\W*$"#,
        .caseInsensitive
    )
    private static let tiny: Set<String> = ["hi", "no", "ok", "up", "go", "on", "in", "so", "do", "yo", "ya", "me", "we", "it", "ai", "tv", "pc", "hm", "x"]
    private static let hums = Rule(#"(?:(?:u+h*m+|u+h+|h+m+|e+r+m*|a+h+)(?: |$))+"#)
    // Speech can deliver a vendor on its own before the name of the app.
    // Keep this narrow. A complete name like “Music” should still open at once.
    private static let opening = Rule(#"(?:open(?: up)?|launch) (?:(?:my|the) )?(microsoft|mi|micro|my)"#)
    private static func launchFragment(_ text: String) -> String? {
        // Use the launcher's lead-ins and courtesies, but keep destinations
        // such as “in Safari” and literal dictation out of the match.
        opening.full(Reflexes.civil(text))?[1]
    }
    static func incompleteLaunch(_ text: String) -> Bool { launchFragment(text) != nil }
    // Use the same boundaries as the complete shortcuts. "Write play a" is dictation.
    private enum Missing { case down, music, song, artist, duration, appName(String) }
    private static func missing(_ t: String) -> Missing? {
        if t.contains("open ") || t.contains("launch "), let fragment = launchFragment(t) { return .appName(fragment) }
        if t.hasSuffix("shut it"), Pilot.quitsOpenedApp(t + " down") { return .down }
        if t.hasSuffix(" me"), Reflexes.wantsSong(t + " a song") { return .music }
        if t.hasSuffix(" a"), Reflexes.wantsSong(t + " song") { return .song }
        if t.hasSuffix(" by"), Reflexes.wantsSong(String(t.dropLast(3))) { return .artist }
        if t.contains("timer "), Reflexes.awaitingDuration(t), verdict(t) != false { return .duration }
        return nil
    }

    /// Only part of a request: "Open", "Click on", "Can you", "I want you to", or a longer phrase left hanging on "and"/"to". Gives what to ask back. A scrap of a word, such as "Sc", is one too.
    public static func stump(_ text: String) -> String? {
        let w = clean(text), t = w.joined(separator: " ")
        if let m = begun.full(t), let v = m[1] { return v.capital + " what?" }
        if let part = missing(t) {
            if case .appName = part { return "Which app should I open?" }
            return "Go on?"
        }
        if leadIn.full(text) != nil { return "Go on?" }
        if half.has(text), w.count < 3, w.allSatisfy({ ["and", "or", "but", "so", "because", "then", "to", "the", "a", "an", "some", "of", "with", "for", "like", "um", "uh"].contains($0) }) { return "Say that again?" }
        if unfinished(text) { return "Go on?" }
        if hums.full(t) != nil { return "Say that again?" }
        if w.count == 1, t.count < 3, !tiny.contains(t), Int(t) == nil, t.allSatisfy({ $0.isASCII }) { return "I only caught “\(text.flat)”. Say it again?" }
        return nil
    }
    private static let anew = Rule(#"^(?:(?:please|terp|no|okay|ok|hey|can you|could you|will you|would you) )*(?:open|launch|go|click|press|tap|hit|select|choose|pick|switch|type|write|(?:send|forward|reply|share|save|copy|email|message|text|call|invite|attach|upload|download)(?= )|search|look|find|show|tell|turn|set|put|add|delete|remove|move|drag|scroll|bring|close|quit|play|pause|stop|cancel|never ?mind|forget|what|who|where|when|why|how|yes|no|mute|read|undo|remind|remember)\b"#)
    private static let restartsLeadIn = Rule(#"^(?:(?:please|terp ?pilot|terp|okay|ok|hey|actually|wait) )*(?:stop|cancel|never ?mind|forget|no|nope|nah|don'?t|do not|yes|(?:can|could|would|will|should) (?:you|we|i)|i(?:'d| would)? (?:want|need|like)|(?:how|what) about|what if|let's|let me)\b"#)
    private static func openEnding(_ text: String) -> Bool { unfinished(text) && stump(text) == "Go on?" }
    private static let asksForDetails = Rule(#"^(?:(?:please|also|then|just) )*(?:(?:tell|show) (?:me|us)|let (?:me|us) know|check|find out) (?:if|whether|when|where|what|which|who|why|how)\b"#)
    private static let questionSubject = Rule(#"^\w+ (?:i|we|you|he|she|it|they|my|our|your|his|her|its|their|the|this|that|these|those)\b"#)
    // A question can have a few words before the inverted subject, as
    // in “what on earth is that?” or “which of the files did you mean?”.
    private static let inverted = Rule(#"^\w+ (?:the (?:[\w'-]+ ){1,3}|on earth )(?:is|are|was|were|do|does|did|will|would|can|could|should|has|have|had) (?:i|we|you|he|she|it|they|this|that|these|those)\b"#)
    // Without a comma, require a completed introductory clause. A modal
    // buried in the object of an indirect question can be part of a title.
    private static let whenRequest = Rule(
        #"^when (?:you(?:(?:'re| are) (?:ready|free|available|done|back)| (?:have|get|find) (?:a (?:moment|minute|chance|sec(?:ond)?)|(?:some )?time)| (?:finish|can|get back)|(?:'ve| have) finished)"# +
        #"|(?:the|your|my|this|that|our) (?:[\w'-]+ ){1,4}(?:starts|ends|loads|finishes|opens|closes|is (?:ready|done|over)))"# +
        #" (?:please )?(?:can|could|would|will) you \w"#)
    private static let separatedRequest = Rule(#"^when\b[^,;.!?]+[,;]\s*(?:please )?(?:can|could|will|would) you \w"#, .caseInsensitive)
    private static let clipboardCommand = Rule(#"(?:copy|cut|paste)[.!?]?"#, .caseInsensitive)
    // “Open the draft and … don't send it” is one request. Only carry a
    // complete viewing request into a prohibition the action gate enforces.
    private static let viewing = Rule(viewAction + " and")
    private static let limit = Rule(#"(?:and"# + joinGap + #"+)*"# + optionalPlease + #"(?:don['’]?t|do not) (\w+) (?:it|this|that)(?: (?:yet|now|(?:until|before) ([\w'’ ]+)))?(?:[.,!…]|\.{3})?"#, .caseInsensitive)
    private static func limitsViewing(_ text: String, after first: String) -> Bool {
        guard viewing.full(first) != nil, let m = limit.full(text.flat), let verb = m[1],
              Gate.forbids(verb, text), !Gate.forbids(first, text) else { return false }
        guard let timing = m[2] else { return true }
        let tail = clean(timing)
        return against.isDisjoint(with: tail) && !tail.contains { ["and", "then", "or", "nevermind"].contains($0) }
    }
    private static func startsOver(_ rest: String, after first: String, repeated: Bool = false) -> Bool {
        if limitsViewing(rest, after: first) { return false }
        let text = repeated ? connector.replace(rest, "") : rest
        let words = joined(text)
        if isStop(text) || isGoodbye(text) || restartsLeadIn.start(words) != nil || leadIn.full(text) != nil { return true }
        if asksFrom.start(words) != nil {
            // “Tell me who … and when their shift ends”, but “When does it end?” starts anew.
            return inverted.has(words) || whenRequest.has(words) || separatedRequest.has(text)
                || !(first.hasSuffix(" and") && wantsWords(first) && questionSubject.has(words))
        }
        // A negative inside “tell me if I'm not free” is about the calendar.
        return verdict(text) != nil && !asksForDetails.has(words)
    }
    /// Keep the last “and” with its punctuation. Never eat a quoted word.
    private static let repeatedAnd = Rule(#"^\s*(?:and"# + joinGap + #"+)+(?=and\b)"#, .caseInsensitive)
    private static let connector = Rule(#"^\W*(?:and|to)\W+"#, .caseInsensitive)
    private static func once(_ begun: String, _ rest: String, duration: Bool = false) -> String? {
        let trim = begun.trimmingCharacters(in: CharacterSet(charactersIn: " .,;:…!?"))
        let first = joined(begun)
        guard let word = first.split(separator: " ").last.map(String.init),
              duration || first.hasSuffix(" and") || first.hasSuffix(" to") else { return nil }
        let next = first.hasSuffix(" and") ? repeatedAnd.replace(rest, "") : rest
        let cleanRest = joined(next)
        if cleanRest == word { return trim }
        guard cleanRest.hasPrefix(word + " ") else { return nil }
        if duration {
            guard Reflexes.startsDuration(String(cleanRest.dropFirst(word.count + 1))) else { return rest }
        } else if startsOver(next, after: first, repeated: true) { return rest }
        // Keep punctuation inside the new segment for separatedRequest.
        return String(trim.dropLast(word.count)) + next.flat
    }
    /// "Open", a pause, "the browser": one request. "I want you to", a pause, "open Excel": one request too. What begins anew stands by itself.
    public static func whole(_ begun: String, _ rest: String) -> String {
        let trim = begun.trimmingCharacters(in: CharacterSet(charactersIn: " .,…!?"))
        let first = joined(begun), cleanRest = joined(rest)
        if let part = missing(first) {
            // Keep the whole tail, including any condition or different destination.
            let word = cleanRest.split(separator: " ").first
            var namedTitle = false
            switch part {
            case .appName(let prefix):
                // A correction may repeat the vendor or the whole command. Never
                // guess an app from “mi”, or append a new command to an old one.
                guard let name = trim.range(of: prefix, options: [.caseInsensitive, .backwards]),
                      name.upperBound == trim.endIndex || " ,.…!?".contains(trim[name.upperBound]) else { return rest }
                if Reflexes.withoutTrailingCourtesy(cleanRest) == prefix { return begun }
                // Drop a trailing courtesy before joining “Microsoft, please” and “Word”.
                let start = String(trim[..<name.upperBound])
                if prefix == "my" {
                    guard anew.start(cleanRest) == nil, !startsOver(rest, after: first), stump(rest) == nil else { return rest }
                    return start + " " + rest.flat
                }
                // Preserve corrections such as “no, Word” and any destination.
                // Only a trailing courtesy is optional for the app-name check.
                let app = Reflexes.withoutTrailingCourtesy(cleanRest)
                if MacDesktop.isMicrosoftApp(app) {
                    return String(trim[..<name.lowerBound]) + rest.flat
                }
                guard prefix == "microsoft", MacDesktop.isMicrosoftApp("microsoft " + app) else { return rest }
                return start + " " + rest.flat
            case .down: guard word == "down" else { return rest }
            case .song: guard word == "song" || word == "track" else { return rest }
            case .duration:
                // “Ten minute timer for pasta” is already a request, not just a duration.
                if Reflexes.clock(Reflexes.plain(rest)) != nil { return rest }
                if let joined = once(begun, rest, duration: true) { return joined }
                guard Reflexes.startsDuration(cleanRest) else { return rest }
            case .music:
                let subject = cleanRest.split(separator: " ").prefix(2).joined(separator: " ")
                if subject == "a" || Reflexes.wantsSong(first + " " + subject) { break }
                let music = MusicKnack(), request = trim + " " + rest.flat
                guard let song = music.asked(Reflexes.plain(request), request), song["act"] == "play",
                      music.asked(Reflexes.plain(rest), rest) == nil else { return rest }
                // A named artist or service can disambiguate a question-shaped
                // title. A standalone music command above always takes priority.
                namedTitle = explicitTitle(song, in: rest)
                fallthrough       // a title, like an artist, must not take over a new command
            case .artist:
                // “Recommend some jazz” can look like a title when prefixed with “play me”.
                let tail = Reflexes.civil(rest)
                guard !cleanRest.isEmpty, restartsLeadIn.start(cleanRest) == nil, advice.start(tail) == nil,
                      namedTitle || (anew.start(cleanRest) == nil && asks.start(tail) == nil),
                      verdict(rest) == nil, !isGoodbye(rest), !Pilot.quitsOpenedApp(rest),
                      !Reflexes.wantsSong(rest), !Reflexes.shaped(rest) else { return rest }
            }
            return trim + " " + rest.flat
        }
        if leadIn.full(begun) != nil {
            // A recognizer can repeat some or all of the last segment when restarted.
            if cleanRest == first || cleanRest.hasPrefix(first + " ") { return rest }
            if let joined = once(begun, rest) { return joined }
            if cleanRest == "to", first.hasSuffix("want you") || first.hasSuffix("need you") { return trim + " to" }
            if missing(first + " " + cleanRest) != nil { return trim + " " + rest.flat }
            guard !startsOver(rest, after: first), stump(rest) == nil || openEnding(rest) else { return rest }
            if first == "i want you" || first == "i need you", Rule(#"^(?:open|launch|go|scroll|play|set|start)\b"#).has(cleanRest) {
                return trim + " to " + rest.flat
            }
            // "No, I" followed by a self-contained verb ("scroll down") is a fresh start, not "No, I scroll down".
            if Rule(#"^\W*no\b"#, .caseInsensitive).start(begun) != nil && anew.start(cleanRest) != nil { return rest }
            return trim + " " + rest.flat
        }
        if openEnding(begun) {
            if cleanRest == first || cleanRest.hasPrefix(first + " ") { return rest }
            if let joined = once(begun, rest) { return joined }
            guard !startsOver(rest, after: first) else { return rest }
            return trim + " " + rest.flat
        }
        // “Open” can acquire its object before the rest of the request arrives.
        guard let verb = Self.begun.full(first)?[1], anew.start(cleanRest) == nil,
              stump(rest) == nil || (openEnding(rest) && !startsOver(rest, after: first)) else { return rest }
        // “Copy” can name a button after “Click”. After “Type” keep it a command unless quoted.
        if ["type", "type in", "write"].contains(verb), first.hasSuffix(verb),
           clipboardCommand.full(rest.flat) != nil { return rest }
        return trim + " " + rest.flat
    }

    /// A partial command belongs to one conversation. While it is held an early
    /// reflex must not consume the second half before it can be joined.
    public struct Beginning {
        private var piece: (text: String, at: Date, tongue: Tongue, nextAge: Int?)?

        public init() {}
        public mutating func clear() { piece = nil }
        /// A delayed notice must not discard a newer beginning, or a retry
        /// that recovered the audio without breaking the recognition stream.
        public mutating func discardBefore(_ age: Int) {
            if let expected = piece?.nextAge, expected < age { clear() }
        }
        public func waiting(at now: Date = Date()) -> Bool {
            guard let piece else { return false }
            return (0..<12).contains(now.timeIntervalSince(piece.at))
        }

        /// Preview a split request without consuming it while the recognizer is still revising the tail.
        func needsPause(_ text: String, partial: Bool) -> Bool {
            let start = waiting() && piece?.tongue == .en ? piece?.text : nil
            let all = start.map { Words.whole($0, text) } ?? text
            // “Play” can be a button or the start of “play me a song”.
            // Wait for quiet while speech continues, but never keep a finished
            // Play command as a fragment for the next request.
            if partial, !Words.isStop(text), Reflexes.mayLaunchApp(all) { return true }
            let command = Words.joined(all)
            return Pilot.quitsOpenedApp(all) || Reflexes.wantsSong(all) || Words.missing(command) != nil
                || Reflexes.wantsSong(command + " a song")
        }

        /// A nil result leaves the mic listening. Speaking a question here
        /// would mask the continuation and discard audio while the voice talks.
        public mutating func take(_ text: String, listening: Bool, tongue: Tongue = .en,
                                  phrase: Ears.Phrase? = nil, at now: Date = Date()) -> String? {
            let age = phrase?.receipt.age
            if let expected = piece?.nextAge, let age, age < expected { return nil }
            let start = waiting(at: now) && piece?.tongue == tongue && piece?.nextAge == age ? piece?.text : nil
            clear()
            if tongue != .en {
                guard !tongue.isStop(text), tongue.verdict(text) == nil, !Words.isGoodbye(tongue.command(text)) else { return text }
                let all = start.map { tongue.whole($0, text) } ?? text
                guard tongue.stump(all) != nil else { return all }
                piece = (all, now, tongue, phrase?.nextAge)
                return listening ? nil : all
            }
            if Words.isStop(text) || Words.isGoodbye(text) { return text }
            let restriction = start.map { Words.limitsViewing(text, after: Words.joined($0)) } ?? false
            if !restriction, Words.leadIn.full(text) == nil, Words.verdict(text) != nil, Words.onlyAnswer(text) { return text }
            let all = start.map { Words.whole($0, text) } ?? text
            guard Words.stump(all) != nil else { return all }
            piece = (all, now, tongue, phrase?.nextAge)
            let command = Words.joined(all)
            if listening, Words.leadIn.full(all) != nil || Words.begun.full(command) != nil || Words.missing(command) != nil || Words.openEnding(all) { return nil }
            return all
        }
    }

    // MARK: does it ask for an answer

    private static let polite = Rule(#"^\W*(?:(?:hey|terp|ok|okay|and|so)\W+)*(?:can|could|would|will) you\b"#, .caseInsensitive)
    // An artist or service alone is not evidence of a title. “How much
    // does Premium cost on Spotify” is still a question without punctuation.
    // In an ambiguous continuation require an actual title in the transcript.
    private static let titleQuestion = Rule(#"^(?:do i|did|is there|are there|what|which|who|where|when|why|how)\b"#)
    private static func explicitTitle(_ song: [String: String], in text: String) -> Bool {
        guard song["by"] != nil || song["on"] != nil, let name = song["what"],
              titleQuestion.start(joined(text)) != nil, !text.flat.hasSuffix("?") else { return false }
        let title = name.split(whereSeparator: \.isWhitespace)
        guard title.count > 1, title.last?.first?.isUppercase == true else { return false }
        return title.dropFirst().allSatisfy { word in
            word.first?.isUppercase == true || ["a", "an", "the", "of", "to", "and", "in", "on", "for"].contains(String(word))
        }
    }
    private static let advice = Rule(#"(?:recommend|suggest|propose)\b"#)
    private static let asks = Rule(#"\b(?:tell (?:me|us)|what|what's|which|who|who's|when|where|why|how|read|explain|summari[sz]e|sum up|short version|tldr|describe|check|is there|are there|do i|did|let me know|find out|look up|count)\b"#, .caseInsensitive)
    /// Is part of the request something to be told, or only something to be done?
    public static func wantsWords(_ text: String) -> Bool { text.contains("?") && !polite.has(text) || asks.has(text) }

    // MARK: voice speed

    // The whole sentence has to be about how Terp talks. "Read page 2" and "text Sam that we talk at 2" are requests like any other.
    private static let speedLead = #"(?:(?:hey|ok|okay|terp|terp ?pilot|please|now|and|so|just|actually|no|yeah|oh|wait|can you|could you|would you|will you|i want you to|i need you to|i'd like you to) )*"#
    private static let speedTail = #"(?: (?:please|terp|terp ?pilot|thanks|thank you|now|again|for me|from now on|bro|man))*"#
    private static let speedTalk = #"(?:(?:speak|talk)(?: (?:to me|out loud|aloud))?|read (?:to me|out loud|aloud))"#
    private static let speedName = #"(?:(?:the|your|my) )?(?:(?:voice|speech|speaking|talking) (?:speed|rate)|speed of your (?:voice|speech))"#
    private static let speedCount = #"\d+(?:\.\d+)?(?: ?(?:x|%|times|percent))?"#
    private static let speedBit = #"(?:(?:just|even|much|way|slightly|somewhat|a tad|a little|a little bit|a bit|a lot) )*"#
    private static let speedNumber = Rule(#"(\d+(?:\.\d+)?) ?(%|percent)?"#)
    private static let speedNoise = Rule(#"\.(?!\d)|[^\p{L}\p{N}'.% ]+"#)

    private static func speedRule(_ core: String) -> Rule { Rule(speedLead + "(?:" + core + ")" + speedTail) }
    /// `more`: "faster" and its kin. `less`: what it is too much of now, as in "you talk too slow". `verb` and `way`: "speed" and "up". `raise`: "raise the voice speed".
    private static func speedTurn(more: String, less: String, verb: String, way: String, raise: String) -> Rule {
        let by = "(?: (?:by )?\(speedCount))?"
        let talks = "\(speedTalk) \(speedBit)(?:\(speedCount) )?(?:\(more))(?: a (?:little|bit|little bit|lot))?\(by)"
        let voice = "make your (?:voice|speech) \(speedBit)(?:\(speedCount) )?(?:\(more))\(by)|\(verb) \(way) (?:your (?:voice|speech|talking)|when you(?:'re)? (?:talk|speak|talking|speaking))\(by)|\(verb) your (?:voice|speech) \(way)\(by)"
        let named = "(?:\(raise)) \(speedName)\(by)|\(speedName) (?:\(way)|\(more))\(by)"
        let wrong = "(?:you're|you are|you) (?:talk|speak|talking|speaking) \(speedBit)too (?:\(less))|(?:don't|do not|stop) (?:talk|speak|talking|speaking) (?:so|too|that) (?:\(less))"
        return speedRule("\(talks)|\(voice)|\(named)|\(wrong)")
    }
    private static let speedFaster = speedTurn(more: "faster|quicker|quickly|more quickly|fast", less: "slow|slowly", verb: "speed", way: "up", raise: "increase|raise|turn up")
    private static let speedSlower = speedTurn(more: "slower|slowly|more slowly|slow", less: "fast|quickly|quick", verb: "slow", way: "down", raise: "decrease|reduce|lower|turn down")
    private static let speedReset = speedRule(#"reset \#(speedName)(?: (?:back )?to (?:normal|default))?|(?:(?:set|change|put|turn) \#(speedName) (?:back )?to|(?:go|change|switch) back to) (?:the |your )?(?:normal|default|regular)(?: (?:voice|speech|speaking|talking) (?:speed|rate))?|\#(speedTalk) (?:normally|normal|(?:at |in )?(?:a |the |your )?(?:normal|default|regular) (?:speed|rate|pace))|(?:normal|default|regular) (?:voice|speech|speaking|talking) (?:speed|rate)"#)
    private static let speedSet = speedRule(#"(?:set|change|put|turn|make) \#(speedName) (?:to |at )?\#(speedCount)(?: speed)?|\#(speedName) (?:to |at )?\#(speedCount)|\#(speedTalk) at (?:\d+(?:\.\d+)? ?(?:x|%|times|percent)(?: (?:the )?(?:normal )?speed)?|(?:[01]\.\d+|2\.0)(?: speed)?|[12] speed)|(?:speak|talk)(?: to me)? \d+(?:\.\d+)? ?(?:x|%|percent)"#)
    private static let speedDouble = speedRule(#"\#(speedTalk) (?:twice as (?:fast|quickly)|(?:at )?(?:double|twice)(?: the)?(?: normal)? speed)"#)
    private static let speedHalf = speedRule(#"\#(speedTalk) (?:half as (?:fast|quickly)|(?:at )?half(?: the)?(?: normal)? speed)"#)

    /// The new speed of Terp's voice, if that is all the sentence asks for: "speak faster", "talk 20% slower", "set voice speed to 1.5".
    public static func voiceSpeed(_ text: String, current: Double) -> Double? {
        let t = speedNoise.replace(text.lowercased().replacingOccurrences(of: "’", with: "'").replacingOccurrences(of: "×", with: "x"), " ").flat
        func clamp(_ v: Double) -> Double { min(2.0, max(0.75, (v * 20).rounded() / 20)) }
        if speedReset.full(t) != nil { return 1.0 }
        if speedDouble.full(t) != nil { return clamp(current * 2) }
        if speedHalf.full(t) != nil { return clamp(current / 2) }
        let faster = speedFaster.full(t) != nil, slower = speedSlower.full(t) != nil, sets = speedSet.full(t) != nil
        guard faster || slower || sets else { return nil }
        guard let m = speedNumber.find(t), let raw = m[1].flatMap(Double.init) else { return clamp(current + (faster ? 0.15 : -0.15)) }
        // "Speak 10 faster" can only mean percent.
        let percent = m[2] != nil || raw >= 5, n = percent ? raw / 100 : raw
        if sets { return (0.25...5).contains(n) ? clamp(n) : nil }
        if percent { return clamp(current * (faster ? 1 + n : 1 - n)) }
        if n > 1 { return clamp(faster ? current * n : current / n) }
        return clamp(current + (n == 0 || n == 1 ? 0.15 : n) * (faster ? 1 : -1))
    }
}
