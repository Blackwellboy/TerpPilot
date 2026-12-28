import Foundation

/// A match can finish while its owner is away. Keep only the reference to
/// the latest report. Removing it from History also withdraws the reply.
public struct ChessReport {
    static let ready = "Chess report ready. Say “I'm back” or open History."
    private var pending: (id: UUID, count: Int?)?
    public init() {}
    public static func history(_ now: String, later: String?) -> String {
        guard let later else { return now }
        return now == ready || now == later ? later : now + " " + later
    }
    public mutating func remember(_ id: UUID, deferred: String? = nil) {
        pending = (id, deferred?.count)
    }
    public mutating func cancel() { pending = nil }
    /// A scheduled task, correction or routine cannot speak a private result.
    public mutating func take(_ turn: Turn, from history: [Record], tongue: Tongue) -> String? {
        guard !turn.alone, turn.of == nil, turn.fix == nil else { return nil }
        return take(turn.goal, from: history, tongue: tongue)
    }
    public mutating func take(_ command: String, from history: [Record], tongue: Tongue = .en) -> String? {
        guard let report = pending, ["i'm back", "im back", "i am back", "we're back", "we are back",
               "i've returned", "i have returned", "what was the chess result", "what was the chess score",
               "tell me the chess result", "tell me the chess score"].contains(Words.joined(tongue.command(command))) else { return nil }
        pending = nil
        guard let saved = history.first(where: { $0.id == report.id })?.say else { return nil }
        // History keeps both parts. Speak just the deferred suffix once.
        guard let count = report.count else { return saved }
        return saved.count < count ? nil : String(saved.suffix(count))
    }
}

/// Only the owner's request can name a whole match. A timer, a puzzle or a
/// request for a single move must keep its own stopping point.
enum ChessMatch {
    private static let name = Rule(#"\b(?:chess|lichess)\b"#, .caseInsensitive)
    private static let play = Rule(#"\b(?:play(?: out)?|finish|win|continue|keep playing|start)\b.{0,80}\b(?:chess|match|game|lichess)\b|\b(?:keep playing|continue playing|play on)\b"#, .caseInsensitive)
    // An actual count can limit play. Looking "for good moves" is strategy.
    private static let number = #"(?:one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|thirteen|fourteen|fifteen|sixteen|seventeen|eighteen|nineteen|twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety|hundred|thousand|first|second|third|fourth|fifth|sixth|seventh|eighth|ninth|tenth|eleventh|twelfth|thirteenth|fourteenth|fifteenth|sixteenth|seventeenth|eighteenth|nineteenth|twentieth|thirtieth|fortieth|fiftieth|sixtieth|seventieth|eightieth|ninetieth|hundredth|\d+(?:st|nd|rd|th)?)"#
    private static let count = #"(?:(?:(?:\#(number)[- ](?:and )?){1,5}"# +
        #"|(?:a |the )?(?:single|next|first|last|few|several|couple(?: of)?|dozen) )(?:(?!(?:moves?|turns?)\b)[\w-]+ ){0,2}(?:moves?|turns?)\b"# +
        #"|(?:a |another |just )(?:(?:more|additional|chess|opening|best|good|full|half|legal|quick) )?(?:moves?|turns?)\b)"#
    // Planning several moves ahead is different from asking to play one move in advance.
    private static let strategy = Rule(#"\b(?:think(?:ing)?|look(?:ing)?|plan(?:ning)?|compar(?:e|ing)|consider(?:ing)?|evaluat(?:e|ing)|weigh(?:ing)?|examin(?:e|ing)|calculat(?:e|ing)|assess(?:ing)?|visualiz(?:e|ing)|check(?:ing)?|explor(?:e|ing)|anticipat(?:e|ing)) (?:(?!(?:make|play|do|take|stop|finish|only|until|then|after|and|but|limit|moves?|turns?)\b)[\w-]+ ){0,4}?\#(count)"#, .caseInsensitive)
    private static let endpoint = #"(?:the |your |my )?(?:(?:move|turn) (?:number )?#?\#(number)\b|\#(count))"#
    private static let numberedEnd = Rule(#"\b(?:until|through|up to|(?:or|but) (?:at|on|before|after)|or(?= (?:move|turn) )|only (?:on|at|after|before)|stop|pause|quit|halt|end|finish (?:at|on|before|after))\b(?:[\s,]+[\w'-]+){0,7}? +\#(endpoint)"#, .caseInsensitive)
    // Duration can follow an opponent or a time control. Remove only
    // an opening choice, keeping other constraints in the same clause.
    private static let openingAdvice = Rule(#"\b((?:plan|strategy)|(?:use|using|try|choose|employ|prefer|go with|opt for)(?: (?!(?:and|then|but|just|only|chess|computer|against|finish|stop|pause|final|moves?|turns?)\b)[\w'’-]+){1,6}) for (?:the |your |my )?opening\b"#, .caseInsensitive)
    private static let openingStyle = Rule(#"\b(?:and|but) play (?:the |your )?opening (?:aggressively|defensively|carefully|solidly|quickly|slowly|safely|conservatively|boldly)\b(?! (?:just|only)\b)"#, .caseInsensitive)
    private static let part = Rule(#"\b(?:(?:until|till|through|for|play|do|finish|just|only) (?:just |only )?(?:an? |the |this |my )?(?:opening|first (?:part|half|phase))|take over|finish the rest|play the rest|let me (?:play(?! (?:the )?next (?:chess )?(?:game|match)\b)|continue|finish)|(?:final|last) (?:chess )?(?:move|turn))\b|(?:^|[.,;!?]\s*)(?:please )?(?:stop|pause|halt|quit)\b"#, .caseInsensitive)
    // A handoff when the match is over still requires a verified result.
    private static let giveBack = #"(?:leave (?:the )?(?:rest|remainder|game|match|remaining moves?)(?: of (?:the |this )?(?:game|match))? (?:for|to) me|(?:hand|give|pass|turn) (?:it|the game|control)(?: back| over)? to me|give (?:it|control) back|(?:i(?:['’]ll| will)|let me) take it from here)"#
    private static let afterGame = Rule(#"\b(?:stop|pause|halt|quit|\#(giveBack)|hand (?:it|control) back) (?:when|once|after|at|on) "# +
        #"(?:(?:the |this |our )?(?:chess )?(?:match|game)(?: ends| finishes|['’]s over| is over)?|it(?: ends| finishes|['’]s over| is over)|checkmate|stalemate|(?:you|we|i) (?:win|lose|draw)(?: or (?:win|lose|draw))?)"# +
        #"(?=$|[.!?](?! (?:or|sooner|earlier|instead|if|unless|before|except|otherwise|but)\b)|,? (?:and|but|then)\b(?! [^.!?;]*\b(?:or|sooner|earlier|instead|if|unless|before|except|otherwise|when|once)\b))"#, .caseInsensitive)
    private static let wholeGame = Rule(#"\b(?:play(?: out)?|finish|win|continue(?: playing)?|keep playing|start) (?:(?:a|the|this|my|our|current|new|whole|full|entire|online|game|match|of|on) )*(?:(?:chess|lichess)(?: (?:game|match))?|game|match)(?: for me)?[,.]? (?:and |then |and then )(?:please )?(?:stop|pause|halt|quit|hand (?:it|control) back)(?: there)?[.!]?$"#, .caseInsensitive)
    // "On your fifth move develop a knight" gives advice within the game.
    private static let adviceAt = Rule(#"(?:\b(?:and|but|then)|[,;]) +on \#(endpoint),? (?=(?:castle|develop|promote|capture|move|trade|sacrifice|exchange|check|play|push|use|try)\b)"#, .caseInsensitive)
    private static let onMove = Rule(#"\bon (?:the |my |your )?(?:\#(number)[- ]){1,5}(?:move|turn)\b"#, .caseInsensitive)
    // A duration ending at a phase is a limit. Tactics at that phase
    // ("trade queens at the start of the middlegame") are not a handoff.
    private static let phaseLimit = Rule(#"\b(?:(?:through|as far as|(?:stop|halt|pause|quit|end) (?:at|before|after)) (?:(?:(?:you|we|i|it) )?(?:reach|get to|come to|are at|arrive at) )?|to )(?:the |this )?(?:very )?(?:(?:start|beginning|middle) of\b|end of\b(?! (?:the |this |my |our )?(?:chess )?(?:game|match)(?=$|[.!?,;:]| (?:and|but|then|please|for me|as|against|with|on|in)\b)))"#, .caseInsensitive)
    // Rule out conditional tasks before removing tactical advice. In
    // “until you spot mate in two” the tactic is the stopping condition.
    private static let gameEnd = #"(?:(?:(?:you|we|i|it) )?(?:reach|get to|come to|are at|arrive at) )?"# +
        #"(?:the (?:very )?end(?: of (?:the |this |our |my )?(?:chess )?(?:game|match))?"# +
        #"|(?:the |this |our |my )?(?:chess )?(?:game|match)(?:['’]s over| is over| ends| finishes| has ended| has finished| is (?:finished|complete|completed|done))"# +
        #"|it(?:['’]s over| is over| ends| finishes| has ended| has finished| is (?:finished|complete|completed|done))"# +
        #"|(?:i|we|you) (?:win|lose|draw)(?: or (?:win|lose|draw))?|checkmate|stalemate)"# +
        #"(?=$|[.!?,;:]| (?:and|but|then|please|for me|as|against|with|on|in)\b)"#
    private static let ownerStop = #"i (?:say |tell you to |ask you to |tell you |hit |press )?["“‘']?(?:stop|quit|pause|enough)\b"#
    private static let earlyEnd = Rule(#"\b(?:until|till) (?!(?:\#(ownerStop)|\#(gameEnd)))"#, .caseInsensitive)
    // “Take a turn” is a limit unless the whole request explicitly
    // repeats it for each reply in this match.
    private static let whenTurn = #"(?:(?:whenever|(?:each|every) time) (?:(?:the|my|your|our) opponent moves|it(?:['’]s| is) (?:my|your|our) turn))"#
    private static let playTurn = #"(?:take a turn|make a move)"#
    private static let recurringTurn = Rule(#"(?:(?:can|could|would) you )?(?:please )?((?:finish|win|continue(?: playing)?|keep playing|play(?: out)?) "# +
        #"(?:(?:me|this|the|my|a|our|current|full|whole|entire|online|new) )*(?:chess|lichess|game)(?: of chess| game)?(?: for me)?(?: as (?:white|black))?)"# +
        #"(?:[.!?,;:] (?:and )?| and )(?:please )?(?:\#(playTurn) \#(whenTurn)|\#(whenTurn),? \#(playTurn))"# +
        #"( (?:until|till) (?:\#(ownerStop)|\#(gameEnd)))?[.!?]?"#, .caseInsensitive)
    // Scope a condition to its own action, e.g. “castle only if it is safe”.
    // Keep all conditions attached to the game or to a handoff.
    private static let tacticCondition = Rule(#"\b((?:castle|trade|capture|exchange|sacrifice|defend|protect|(?:keep|move|take|use|choose) (?:(?:the|a|my|your|our|their) )?(?:(?:white|black) )?(?:king|queen|rook|bishop|knight|pawns?|[a-h][1-8])\b|(?:use|choose|try|prefer|go with|opt for) (?:the )?(?:sicilian|london|french|spanish|italian|caro-kann|ruy lopez|(?:king|queen)['’]s (?:gambit|indian|pawn)|gambit)\b|move (?:your |my |our |the )?(?:pieces|a piece) (?:towards?|to|into|away from|out of) (?:the )?(?:cent(?:er|re)|kingside|queenside|[a-h][1-8])\b)"# +
        #"(?: (?!(?:and|or|but|then|play|finish|continue|stop|halt|quit|end|control|over|only|until|till|unless)\b)[\w'’-]+){0,5}?)"# +
        #" (?:only (?:if|while)|unless|until|till|as long as|provided that) "# +
        #"(?=(?:white|black|(?:your|the|my|their|our) (?:king|queen|rook|bishop|knight|pawns?|opponent)"# +
        #"|(?:it |that )(?:is |looks |seems )?(?:safe|legal|sound)"# +
        #"|(?:you|we|i) (?:can |could |may )?(?:castle|trade|develop|defend|attack|promote|capture|exchange|sacrifice))\b)"#, .caseInsensitive)
    private static let restrictMoves = Rule(#"\b(?:(?:don['’]t|do not|never|not to) (?:make (?:a |any )?moves?|move|play|continue)|(?:avoid|stop) (?:making moves|playing|moving)) (?:unless|until|till|if|when|while|before)\b"#, .caseInsensitive)
    private static let condition = Rule(#"\b(?:as long as(?! it takes\b)|unless"# +
        #"|(?:stop|pause|quit|halt|hand (?:it|control) back) (?:if|unless|before|as soon as)|only (?:while|if)"# +
        #"|(?:but|and|then) only (?:(?:keep )?playing |play |continue )?(?:while|if)|provided (?:that|you)"# +
        #"|(?:don['’]t|do not|never|not to|without) (?:finish(?:ing)?|complet(?:e|ing)|keep (?:on )?playing"# +
        #"|(?:play|continue|go)(?: all the way)? (?:through|until|till|to|past|beyond)))\b"#, .caseInsensitive)
    private static let handBack = Rule(#"\b\#(giveBack)\b|\b(?:and|then|but) (?:please |just )?(?:stop|pause|halt|quit)\b|\b(?:i(?:['’]ll| will) (?:then )?(?:take over|play|finish|continue)(?! (?:the )?next (?:chess )?(?:game|match)\b)|hand (?:it|control) back)\b"#, .caseInsensitive)
    private static let tactic = Rule(#"\b(?:castle|promote|capture|develop|sacrifice|exchange|trade|(?:pawn|knight|bishop|rook|queen|king)s?|[a-h][1-8])(?: (?!(?:and|then|but|stop|pause|until|only)\b)[\w-]+){0,4} only (?:on|at|before|after) \#(endpoint)"#, .caseInsensitive)
    private static let notALimit = Rule(#"\b(?:don['’]t|do not|never) stop (?:after|on|at) (?:just |only )?\#(endpoint)"#, .caseInsensitive)
    private static let mateAdvice = Rule(#"\b(?:look(?: out)? for|watch(?: out)? for|avoid|prevent|defend against|check for|seek|consider|spot|notice|recognize|ignore)(?: (?:a|the|any|possible|their|an? opponent['’]s|your opponent['’]s)){0,3} (?:check)?mate[ -]in[ -]\#(number)\b(?: moves?\b)?"#, .caseInsensitive)
    private static let short = Rule(#"\b\#(count)|\b(?:check)?mate[ -]in[ -]\#(number)\b|\b(?:puzzles?|lessons?|practice|hint|how (?:do|can|should) I|show me how|teach|analyse|analyze|explain|seconds?|minutes?|hours?)\b"#, .caseInsensitive)
    private static let wantsWin = Rule(#"(?:^(?:(?:please|(?:can|could|would|will) you|i want you to) )*win\b(?! or lose\b)|\b(?:until|till) (?:you |i |we )?(?:win|(?:have )?won)\b(?! or )|\b(?:and|then) (?:play to )?(?:either )?win\b(?! or lose\b)|\b(?:win or (?:draw|tie)|(?:draw|tie) or win)\b)"#, .caseInsensitive)
    private static let side = Rule(#"(?:^playing as (?=(?:white|black),? (?:please )?(?:play|finish|continue|win)\b)|\b(?:you(?:['’]re| are| play)(?: playing)?(?: as)?|(?:chess|lichess|game|match|play|win|resign|tie|draw(?: by (?:stalemate|repetition|agreement|insufficient material))?)(?: for me)?(?: playing)? as) )(white|black)\b"#, .caseInsensitive)
    private static let laterGame = Rule(#"\b(?:when (?:the |this )?(?:chess )?(?:game|match) (?:starts|begins) again|next time|(?:in |for |on |during |when )?(?:the |a |our )?(?:rematch|next (?:chess )?(?:game|match)))\b[^.!?;]*"#, .caseInsensitive)
    private static let hypothetical = Rule(#"\b(?:if|whether|unless|when(?! (?:the |this )?(?:chess )?(?:game|match) (?:starts|begins)\b)|whenever|suppose|assuming|in case) [^,.;!?]*"#, .caseInsensitive)
    private static let alternateSides = Rule(#"\b(?:white|black) or (?:as )?(?:white|black)\b"#, .caseInsensitive)
    private static let speaker = Rule(#"(?:\bi(?:['’]m| am| play)(?: playing)?(?: as)?|(?:^|[,;] )playing as) (white|black)\b"#, .caseInsensitive)
    // Only an affirmative choice about this game can relax a requested win.
    // Only the game, side and opponent qualify an instruction about our result.
    // An opponent can itself be trained to play to win or resign.
    private static let opponentWord = #"(?!(?:to|and|then|for|until|till|as|if|or|don['’]t|not|never|who|that|trained|programmed|trying|wants?)\b)[\w'’-]+"#
    private static let opponentIntro = #"(?:against|versus|vs\.?) "#
    private static let outcomeLead = #"^(?:(?:please|now|can you|could you|would you|will you|i want you to) )*"# +
        #"(?:(?:play(?: out)?|finish|continue(?: playing)?|keep playing) "# +
        #"(?:(?:a|the|my|this|our|whole|full|entire|online|current|new|game|match|of|on|chess|lichess) ){0,9}"# +
        #"(?:(?:for me|with me|(?:playing )?as (?:white|black)) ){0,2}"# +
        #"(?:\#(opponentIntro)(?:\#(opponentWord) ){1,5})?"# +
        #"(?:(?:for me|with me|(?:playing )?as (?:white|black)) ){0,2}"# +
        #"(?:(?:and (?:then )?|then )(?:play to )?|(?:until|till) (?:we |you |i )?|to ))?(?:either )?"#
    private static let moveDescription = #"(?:the |your |our )?(?:best|winning|last|final) moves?"#
    private static let recap = #"(?:explain|show me|describe) \#(moveDescription)"#
    private static let coaching = Rule(#"\b(?:as (?:a |my |our )?(?:chess )?(?:coach|teacher|tutor)|coach (?:me|us))\b"#, .caseInsensitive)
    // Only a separate preference can qualify how to play. Keep any
    // restrictions on permission, time, moves or acceptable outcomes.
    private static let preference = Rule(#"(?:[.!?;,] (?:and |but )?| (?:and|but) )(?:please )?(?:don['’]t|do not|never|try not to) "# +
        #"(?:coach (?:me|us)|play (?:(?:the|this) (?:chess )?(?:game|match) )?(?:too |so )?(?:aggressively|defensively|quickly|slowly|conservatively))[.!?]?$"#, .caseInsensitive)
    private static let noPlay = Rule(#"\b(?:don['’]t|do not|never|not to) (?:(?:want|ask|need) (?:you |us )?to )?(?:play(?: out)?|start|finish|continue|keep playing)(?=$|[.,;!?]| (?:a |the |this |my |our |full |whole |game |match |of )*(?:chess|lichess|game|match|playing)\b)"#, .caseInsensitive)
    private static let openingMove = #"(?:open|start|begin)(?: the game)? with (?:[kqrbn]?[a-h][1-8]|[a-h][1-8][- ]?[a-h][1-8])"#
    private static let openWith = Rule(#"(?:[.!?;,] (?:and then |then |and )?| (?:and then |then |and ))(?:please )?\#(openingMove)[.!?]?$"#, .caseInsensitive)
    private static let earlier = Rule(#"\b(?:before then|(?:earlier|sooner) (?:if|when|once|than)|or (?:after|before|by|if|when|once|as soon as|whenever)|whichever (?:comes |happens |is )?(?:first|earlier|sooner))\b"#, .caseInsensitive)
    // Check return limits before reducing a pair of game outcomes. The
    // first limit can be earlier in the sentence than "or until we win".
    private static let returnLimit = Rule(#"\b(?:or (?:until|till)|while (?:i(?:['’]m| am)|we(?:['’]re| are)) (?:away|out|gone|absent|not (?:here|around|back))"# +
        #"|(?:when|once|before|by the time|as soon as|if|or) (?:(?:i|we) (?:return|(?:get|come) back)|(?:i(?:['’]m| am)|we(?:['’]re| are)) back)"# +
        #"|(?:by|on|upon|before) (?:my|our) return)\b"#, .caseInsensitive)
    private static let reportLead = #"(?:^|[.!?;,] (?:and )?| (?:and|then) )(?:then )?(?:please )?"#
    private static let suggestMove = #"(?:\#(recap)|(?:recommend|suggest|find|tell me) \#(moveDescription))"#
    private static let executeMove = #"(?:play(?:ing)?|mak(?:e|ing)|do(?:ing)?|execut(?:e|ing)) (?:it|that|those|them|(?:the|this|your) moves?)\b(?! safe\b)"#
    private static let carryOut = Rule(#"\b\#(executeMove)"#, .caseInsensitive)
    private static let eachTurn = #"(?:(?:on|at|for) )?(?:each|every) (?:single )?(?:turn|move)"#
    private static let negative = #"(?:don['’]t|do not|never|not to|without|avoid)(?: (?:ever|actually|just|only))?"#
    private static let moveOrder = Rule(#"\b(?:(?:^|(?<=[.!?;,] )|(?<=and )|(?<=then ))(\#(eachTurn)),? )?(\#(negative) )?"# +
        #"(?:(\#(suggestMove))|(\#(openingMove))|\#(executeMove))\b(?:,? (\#(eachTurn))\b)?"#, .caseInsensitive)
    // Decide consent on the owner's original words, before joining move and report clauses.
    private static let permission = Rule(#"\b(?:ask(?:ing)? (?:me|us|first|before|for|(?:on )?(?:each|every) (?:move|turn))|without (?:first )?asking|check(?:ing)? with (?:me|us)|"# +
        #"approv(?:e|al|ing)|permission|consent|confirmation|confirm(?:ing)? (?:with|before|each|every|the move)|(?:i|we) (?:confirm|agree|say (?:yes|ok(?:ay)?|go|so))|"# +
        #"(?:(?:my|our) (?:ok(?:ay)?|say[ -]so)|(?:my|our|the) go[ -]ahead|(?:me|us) to confirm))\b"#, .caseInsensitive)
    private static let moveRequest = Rule(#"\b(?:play(?:ing)?|moves?|moving|turns?|execut(?:e|ing)|continue|start|finish|win|castle)\b"#, .caseInsensitive)
    private static let moveContext = Rule(#"\b(?:moves?|pieces?|turns?|board|match|game|castle|play (?:it|that)|play(?:ing)?(?=$|[.!?,;]))\b"#, .caseInsensitive)
    private static func chessContext(_ line: String, _ s: Screen?) -> Bool {
        return name.has(line) || s?.bundle == "com.apple.Chess" || name.has(s?.host ?? "") || name.has(s?.title ?? "")
    }
    // Only this complete, affirmative command waives a per-move pause.
    // The ordinary approval for starting a game still applies.
    private static let uninterrupted = Rule(#"(?:(?:please|can you|would you|could you|i want you to) )*(?:play(?: out)?|finish|win|continue(?: playing)?|keep playing) "# +
        #"(?:(?:a|the|this|my|our|current|full|whole|entire|new|game|match|of|on) )*(?:chess|lichess)(?: game| match)?(?: for me)?,? without asking(?: me)?(?: first)?[.!?]*"#, .caseInsensitive)
    private static let advice = Rule(#"(?:^|[.!?;,] (?:(?:and then|then|and|but) )?| (?:and then|then|and|but) )(?:please )?"# +
        #"(?:(?:show|give|tell) me|(?:recommend|suggest|propose)(?: to me)?|what(?:['’]s| is)) (?:(?:the|your|our) )?best (?:chess )?move(?=$|[.!?,;]| (?:but|and|now|before|first)\b)"#, .caseInsensitive)
    private static let consentOnly = Rule(#"(?:(?:yes|ok|okay|sure|go ahead)[ ,]+)?(?:please )?(?:yes|ok|okay|sure|go ahead|i approve|(?:go ahead and )?(?:play|make|do) (?:it|that|that move|the move))(?:,? (?:please|now))?[.!?]*"#, .caseInsensitive)
    static func suggestion(_ goal: String) -> Bool { advice.has(goal.flat) }
    static func acceptsSuggestion(_ goal: String) -> Bool { consentOnly.full(goal.flat) != nil }
    static func isBoard(_ s: Screen) -> Bool { chessContext("", s) }
    // No Steps parser here. A streamed instruction, a second object, duplicate
    // keys, or any prose in the reply invalidates the entire suggestion.
    private static let proposal = Rule(#"\s*\{\s*"do"\s*:\s*"answer"\s*,\s*"say"\s*:\s*"([a-h][1-8])([a-h][1-8])"\s*\}\s*"#)
    static func proposedMove(_ reply: String) -> String? {
        guard reply.utf8.count <= 256, let match = proposal.full(reply),
              let from = match[1], let to = match[2], from != to else { return nil }
        return "\(from) to \(to)"
    }
    static func requiresApproval(_ goal: String, in s: Screen?) -> Bool {
        let line = goal.flat
        return permission.has(line) && uninterrupted.full(line) == nil && moveRequest.has(line) && chessContext(line, s) && (name.has(line) || moveContext.has(line))
    }
    // A negated "only" rejects a coaching-only role. A time clause after
    // "once" says when to move, not how many times.
    private static let adviceOnly = Rule(#"\b(?:don['’]t|do not|never|not to) (?:just|only) (?:\#(suggestMove)|(?:make|play) moves)\b"#, .caseInsensitive)
    private static let moveLimit = Rule(#"\b(?:(?:just|only) \#(suggestMove)|\#(executeMove) (?:just |only )?once(?! (?:you(?:['’](?:ve|re))? |it(?:['’]s| is) (?:your|our) turn\b))"# +
        #"|\#(negative) (?:(?:make|play) (?:a |any )?moves?|move(?=$|[.,;!?])|play for me))\b"#, .caseInsensitive)
    private static let detachedJoiners = Rule(#"(?:[.!?;,]| (?:and|then|but|please|[.!?;,]))+$"#, .caseInsensitive)
    private static let fullMatch = Rule(#"\b(?:full|whole|entire) (?:chess )?(?:game|match)\b"#, .caseInsensitive)

    // Pair “play it” with the most recent suggestion or named opening.
    // Negation and repetition apply to that action, not the entire request.
    // Keep the surrounding text for the independent stop and permission checks.
    private static func moveInstructions(_ line: String) -> (text: String, limited: Bool) {
        let actions = moveOrder.all(line)
        var suggestion: Int?, omit = Set<Int>()
        func repeated(_ action: Rule.Match) -> Bool { action[1] != nil || action[5] != nil }
        for (i, action) in actions.enumerated() {
            let denied = action[2] != nil
            if action[3] != nil {
                suggestion = i
                if denied || repeated(action) { omit.insert(i) }
            } else if action[4] != nil {
                if !denied { suggestion = nil }
            } else if denied {
                // “Don't play it” on its own never grants permission to play.
                guard let suggestion, actions[suggestion][2] == nil, fullMatch.has(line) else { return (line, true) }
                omit.insert(i)
            } else if let prior = suggestion {
                if actions[prior][2] == nil && !repeated(actions[prior]) && !repeated(action) { return (line, true) }
                omit.insert(prior)
                omit.insert(i)
                suggestion = nil
            }
        }
        guard !omit.isEmpty else { return (line, false) }
        var text = "", start = line.startIndex
        for i in omit.sorted() {
            let range = actions[i].range
            text.append(contentsOf: line[start..<range.lowerBound])
            start = range.upperBound
        }
        text.append(contentsOf: line[start...])
        return (text.flat, false)
    }
    private static let reportVerb = #"(?:tell me|show me|let me know|report) "#
    private static let who = #"(?:who (?:has )?won|(?:the )?(?:final )?winner)"#
    private static let points = #"(?:the )?(?:final )?score"#
    private static let onReturn = #"(?:(?:when|once|as soon as) (?:(?:i|we) (?:return|(?:get|come) back)|(?:i(?:['’]m| am)|we(?:['’]re| are)) back)|(?:on|upon) (?:my|our) return)"#
    // Leave the next separator intact. It may introduce another report,
    // advice, or a limit on play, each with its own timing.
    private static let report = Rule(#"\#(reportLead)(?:(\#(reportVerb)(?:\#(who)(?:,? and \#(points))?|\#(points)(?:,? and \#(who))?|(?:the )?(?:final )?result)|who (?:has )?won)|(\#(recap)))"# +
        #"(?: now|,? (\#(onReturn)))?(?:[.!?]?$|(?=[.!?;,] | (?:and|then|but) ))"#, .caseInsensitive)
    private static let repeatedUntil = Rule(#"\b((?:until|till) (i|we|you) (?:win|lose|draw)),? or (?:until|till) \2 (win|lose|draw)(?=$|[.!?;]|,? (?:whichever|and|then)\b)"#, .caseInsensitive)
    private static let resultOrder = Rule(#"\b((?:until|till|when|once|after) (?:i|we|you) (?:win|lose|draw) or (?:win|lose|draw)),? whichever (?:comes |happens |is )?(?:first|earlier|sooner)[.!?]?$"#, .caseInsensitive)

    struct Reports {
        struct Parts {
            var winner = false, score = false, result = false, recap = false
            var isEmpty: Bool { !winner && !score && !result && !recap }

            fileprivate mutating func include(_ clause: Rule.Match) {
                if let what = clause[1] {
                    if what.contains("winner") || what.contains("who") { winner = true }
                    if what.contains("score") { score = true }
                    if what.contains("result") { result = true }
                } else { recap = true }
            }
        }
        var now = Parts(), later = Parts()
    }
    private struct Request {
        var command: String
        var reports = Reports()
        var singleMove = false
    }
    private static func analyze(_ goal: String) -> Request {
        let original = goal.flat.lowercased()
        let playable = adviceOnly.replace(original, " ").flat
        let (line, limited) = moveInstructions(playable)
        var request = Request(command: report.replace(line, ""), singleMove: limited || moveLimit.has(playable))
        for clause in report.all(line) {
            if clause[2] != nil && request.singleMove { continue }
            if clause[3] != nil {
                request.reports.later.include(clause)
            } else {
                request.reports.now.include(clause)
            }
        }
        while let clause = preference.find(request.command) ?? openWith.find(request.command) {
            request.command.removeSubrange(clause.range)
        }
        if line != original { request.command = detachedJoiners.replace(request.command.flat, "") }
        let paired = repeatedUntil.replace(request.command, "$1 or $3")
        request.command = resultOrder.replace(paired, "$1")
        return request
    }
    private static let nextApp = Rule(#"(.+?)[.!?;,]? (?:and )?then (?:please )?(?:open|launch) (.+?)\.?"#)
    private static let appName = Rule(#"[\p{L}][\p{L}\d-]*(?: [\p{L}\d-]+){0,4}"#)
    private static let qualified = Rule(#"["“”‘’]|[']|\b(?:only|if|unless|except|otherwise|instead|before|when|once|as soon as|the (?:very |exact )?(?:moment|second|instant)|not|never|provided)\b"#)
    private static let extra = Rule(#"\b(?:at|in|after|then|but|and|or|until|with|tomorrow|tonight|later|wait|open|play|start|chess|game|move|rematch|launch|send|delete|click|close|it|that)\b"#)

    /// The next app comes from a direct request, never the model's remaining steps.
    typealias Handoff = (game: String, app: String)
    static func afterReport(_ goal: String, in screen: Screen?) -> Handoff? {
        guard goal.utf8.count <= 1200, let split = nextApp.full(goal.flat.lowercased()),
              let game = split[1], let app = split[2], let last = report.all(game).last,
              last.range.upperBound == game.endIndex, last[1] != nil, requested(game, in: screen) else { return nil }
        let parts = reports(game)
        guard !parts.now.isEmpty, parts.later.isEmpty else { return nil }
        if qualified.has(goal.lowercased()) || extra.has(app) || app.count > 64 || appName.full(app) == nil {
            return (game, "")
        }
        return (game, app)
    }

    static func reports(_ goal: String) -> Reports { analyze(goal).reports }
    static func wantsScore(_ goal: String) -> Bool {
        let r = reports(goal)
        return r.now.score || r.later.score
    }
    static func reportOnReturnRequested(_ goal: String) -> Bool { !reports(goal).later.isEmpty }
    static func missingWinner(_ goal: String, _ line: String, beforeOpeningApp: Bool = false) -> Bool {
        let r = reports(goal)
        let needsOutcome = r.now.winner || r.later.winner || beforeOpeningApp && r.now.result
        return needsOutcome && ["game over", "checkmate"].contains(resultKey(line))
    }
    // Timing attached directly to a tactic never erases a separate stop.
    private static let tacticTiming = Rule(#"\b(castle|(?:develop|move|trade|exchange|sacrifice|advance|push|promote|capture) (?:(?:the|my|your|our|their|a) )?(?:white |black )?(?:pieces?|knights?|bishops?|pawns?|queens?|rooks?|king)) (?:earlier|sooner) (?:if|when|once)\b"#, .caseInsensitive)
    static func wantsRecap(_ goal: String) -> Bool {
        let r = reports(goal)
        return r.now.recap || r.later.recap
    }
    static func stopAfterGame(_ goal: String) -> Bool {
        afterGame.has(analyze(goal).command)
    }
    private static let resultTail = #"(?: (?:a |this |the |my |our )?(?:(?:chess |lichess )?(?:game|match)|chess|lichess))?(?: (?:for me|with me|(?:playing )?as (?:white|black))){0,2}[.!?]?$"#
    private static let winGoal = Rule(outcomeLead + #"win\b(?! or lose\b)"#, .caseInsensitive)
    // Keep a draw condition on either side of a trailing opponent name.
    // Match before flattening commas so the name cannot absorb another clause.
    private static let suffixWord = #"(?!(?:only|by|through|via|but|unless|except|no|without|when|decline|reject|avoid)\b)\#(opponentWord)"#
    private static let drawOpponent = Rule(#" \#(opponentIntro)\#(suffixWord)(?: \#(suffixWord)){0,4}(?=(?: (?:only )?(?:by|through|via) [\w -]+)?[.!?]?$)"#, .caseInsensitive)
    private static let winOrDraw = Rule(outcomeLead + #"(?:win or (?:(?:accept|take|settle for) )?(?:a )?(?:draw|tie)(?: (?:only )?(?:by|through|via) ([\w -]+?))?|(?:draw|tie) or win)"# + resultTail, .caseInsensitive)
    private static let resignAllowed = Rule(outcomeLead + #"win or resign"# + resultTail, .caseInsensitive)
    private static let drawAllowed = Rule(#"(?:^|[.!?;] )(?:either )?(?:a )?(?:win or (?:a )?(?:draw|tie)|(?:draw|tie) or (?:a )?win) (?:is|are) (?:fine|okay|ok|acceptable)(?: (?:with|for) (?:me|us))?[.!]?$"#, .caseInsensitive)
    private static let eitherResult = Rule(#"^(?:please |now )?win or (?:draw|tie)[.!]?$"#, .caseInsensitive)
    private static let drawn = Rule(#"^(?:stalemate|game drawn|draw by .+|½[-–]½|1/2[-–]1/2)$"#)
    private static let opposing = Rule(#"\b(?:against|versus|vs\.?|(?:play|playing|chess|lichess|game|match|as white|as black) with) (?:me|us)\b"#, .caseInsensitive)
    private static let won = Rule(#"^(?:you (?:have )?(?:won|win)|(?:your )?opponent (?:has )?(?:lost|loses|resigned|resigns|timed out|ran out of time))\b"#)
    private static let colour = Rule(#"^(white|black) (?:has )?(won|wins?|lost|loses|resigned|resigns|timed out|ran out of time)\b"#)

    private static func assignedSide(_ request: String) -> String? {
        // Discard a choice of sides without erasing a separate assignment.
        let assignment = alternateSides.replace(hypothetical.replace(laterGame.replace(request, " "), " "), " ")
        var sides = Set(side.all(assignment).compactMap { $0[1] })
        if !opposing.has(request) {
            sides.formUnion(speaker.all(assignment).compactMap { $0[1] })
        }
        return sides.count == 1 ? sides.first : nil
    }

    private static func consistent(_ status: String, with score: String) -> Bool {
        if status != "game over" && drawn.has(status) != (score == "1/2-1/2") { return false }
        guard let side = colour.find(status), let player = side[1], let action = side[2] else { return true }
        let whiteWon = (player == "white") == action.hasPrefix("w")
        return score == (whiteWon ? "1-0" : "0-1")
    }

    // A score can prove the winner, never how the game ended. Read the
    // original status before resultKey strips a header like "Checkmate!".
    enum Ending: String {
        case checkmate, stalemate, unknown

        init(line: String) {
            let key = resultKey(line)
            guard ChessMatch.result.full(line) != nil else { self = .unknown; return }
            if key == "stalemate" || key == "draw by stalemate" { self = .stalemate }
            else if key == "checkmate" || line.lowercased().hasPrefix("checkmate") || mateSuffix.full(line) != nil { self = .checkmate }
            else { self = .unknown }
        }
    }
    private static let untilEnd = Rule(#"\b(?:until|till) \#(gameEnd)"#, .caseInsensitive)
    static func missingEnding(_ goal: String, shown: Ending) -> Ending? {
        let command = analyze(goal).command
        for limit in untilEnd.all(command) + afterGame.all(command) {
            if let last = limit[0]?.split(separator: " ").last,
               let required = Ending(rawValue: String(last)), required != shown { return required }
        }
        return nil
    }

    /// A single verified game is enough to play. An explicit win request
    /// also needs a winner we can tie to the requested side.
    static func winShown(_ goal: String, _ line: String, score: String? = nil, side: String? = nil, ending: Ending? = nil) -> Bool {
        guard missingEnding(goal, shown: ending ?? Ending(line: line)) == nil else { return false }
        let status = resultKey(line)
        if let score, !consistent(status, with: score) { return false }
        // A verified score can supply a missing winner. It never supersedes
        // a specific result such as “You lost” or “Black resigned”.
        let result = status == "game over" || status == "checkmate" ? score ?? status : status
        let request = analyze(goal).command
        if won.has(result) {
            guard let score, let us = assignedSide(request) ?? side else { return true }
            return score == (us == "white" ? "1-0" : "0-1")
        }
        let choice = request.replacingOccurrences(of: ",", with: " ").flat
        let draw = winOrDraw.find(drawOpponent.replace(request, "").replacingOccurrences(of: ",", with: " ").flat)
        let mayResign = resignAllowed.has(choice)
        if mayResign && ["you resigned", "you have resigned", "you resign"].contains(result) { return true }
        if draw != nil || drawAllowed.has(request) {
            if drawn.has(result) {
                guard let reason = draw?[1] else { return true }
                return result == "draw by " + reason || (result == "stalemate" && reason == result)
            }
        } else if !mayResign && !winGoal.has(choice) && !wantsWin.has(request) { return true }
        guard let us = assignedSide(request) ?? side else { return false }
        if result == (us == "white" ? "1-0" : "0-1") { return true }
        guard let match = colour.find(result), let player = match[1], let action = match[2] else { return false }
        if mayResign && action.hasPrefix("resign") { return true }
        return (us == player) == action.hasPrefix("w")
    }

    static func requested(_ goal: String, in s: Screen?) -> Bool {
        guard !requiresApproval(goal, in: s) else { return false }
        // A result request has its own timing. Only remove complete report
        // clauses so that a move limit or a handoff still blocks autoplay.
        let repeated = recurringTurn.full(report.replace(goal.flat, "").flat)
        let request = analyze(repeated.map { ($0[1] ?? "") + ($0[2] ?? "") } ?? goal), line = request.command
        guard !request.singleMove, !returnLimit.has(line), !noPlay.has(line), !coaching.has(line) else { return false }
        let instruction = notALimit.replace(line, " ")
        let command = tacticTiming.replace(instruction, "$1")
        // Keep the stop verb available for a second limit in the same sentence.
        let handoff = afterGame.replace(wholeGame.replace(command, " "), " ")
        // Remove analysis before looking for a limit. A stopping clause
        // takes priority over advice about what to do on a certain move.
        let execute = carryOut.has(command)
        let limit = execute ? handoff : strategy.replace(handoff, " ")
        let limits = tacticCondition.replace(command, "$1 ")
        guard play.has(line) || eitherResult.has(line), !restrictMoves.has(command), !earlier.has(command), !condition.has(limits), !earlyEnd.has(limits),
              !handBack.has(handoff), !phaseLimit.has(handoff),
              !part.has(openingStyle.replace(openingAdvice.replace(limit, "$1"), " ")) else { return false }
        // Strip only an independent instruction with its own action. The
        // words "stop on your fifth move" are still an explicit limit.
        var scope = command
        if !execute {
            for advice in [strategy, tactic, adviceAt, mateAdvice] {
                scope = advice.replace(scope, " ")
            }
        }
        guard !numberedEnd.has(scope), !short.has(execute ? scope : onMove.replace(scope, " ")) else { return false }
        return chessContext(line, s)
    }

    // Match a whole status line. A move list, a puzzle countdown, a Draw
    // button and the model's own description are not evidence of a result.
    private static let result = Rule(#"(?:(?:white|black|you|your opponent|opponent) (?:has |have )?(?:wins?|won|lost|loses|resigned|resigns|ran out of time|timed out)(?: (?:by|on) (?:checkmate|time|timeout|resignation|forfeit|abandonment))?|(?:checkmate|game over)(?:[.!:, -]+(?:white|black|you) (?:wins?|won))?|game over: ?checkmate|stalemate|game drawn|draw by (?:agreement|repetition|stalemate|insufficient material|the fifty[- ]move rule))[.!]?"#, .caseInsensitive)
    private static let opponent = Rule(#"(?:waiting for (?:your |the )?opponent(?:['’]s move)?|opponent['’]s (?:move|turn)|(?:your )?opponent is thinking)[.…!]*"#, .caseInsensitive)
    private static let ours = Rule(#"(?:playing (?:as )?(?:white|black)[.!] )?(?:(?:it(?:['’]s| is) )?your (?:move|turn)|you (?:are )?to move)(?:[.!:] (?:click|select) a piece)?[.!]?"#, .caseInsensitive)

    private static let moveNumber = Rule(#"move [0-9]{1,4}"#, .caseInsensitive)
    // A numbered algebraic history can advance between captures of "Your
    // turn". Treat it as progress only, never as the location of a result.
    private static let san = #"(?:O-O(?:-O)?|[KQRBN]?[a-h]?[1-8]?x?[a-h][1-8](?:=[QRBN])?)[+#]?[!?]{0,2}"#
    private static let pair = Rule(#"(\d{1,4})\.(\.\.)? *(\#(san))(?: +(\#(san)))?"#)
    private static let score = Rule(#"(?:(?:final )?score: ?)?(1[–-]0|0[–-]1|½[–-]½|1/2[–-]1/2)[.!]?"#, .caseInsensitive)

    private static let colourTurn = Rule(#"(white|black) to move[.!]?"#, .caseInsensitive)
    struct Board {
        /// The position of a status on the window, independent of a window drag.
        /// AX sometimes exposes no frame. Then use the same AX text row only.
        private struct Slot {
            let x: Int?, y: Int?, row: Int?
            let left: Int?, right: Int?
            let bounds: CGRect, window: CGRect
            init(_ frame: CGRect, _ sight: Sight, _ id: Int? = nil) {
                bounds = frame
                window = sight.frame
                row = id
                if !frame.isEmpty, !sight.frame.isEmpty {
                    let p = sight.spot(CGPoint(x: frame.midX, y: frame.midY))
                    x = p.0; y = p.1
                    left = sight.spot(CGPoint(x: frame.minX, y: frame.midY)).0
                    right = sight.spot(CGPoint(x: frame.maxX, y: frame.midY)).0
                } else { x = nil; y = nil; left = nil; right = nil }
            }
            func near(_ b: Slot) -> Bool {
                if let x, let y, let bx = b.x, let by = b.y {
                    return abs(x - bx) <= 140 && abs(y - by) <= 75
                }
                return row != nil && row == b.row
            }
            // The same printed line read by OCR and Accessibility. The much
            // larger status area used by near() can contain several lines.
            func sameLine(_ b: Slot) -> Bool {
                guard (row == nil) != (b.row == nil), let x, let y, let bx = b.x, let by = b.y else { return false }
                return abs(x - bx) <= 8 && abs(y - by) <= 6
            }
            // A result with no move list needs a closer match than a line
            // somewhere in the status area.
            func replaces(_ b: Slot) -> Bool {
                if let x, let y, let bx = b.x, let by = b.y {
                    // Same line, but the new words may be wider. Match the
                    // original alignment, never just the old status area.
                    guard abs(y - by) <= 6, abs(x - bx) <= 140 else { return false }
                    if abs(x - bx) <= 8 { return true }
                    guard let left, let right, let bl = b.left, let br = b.right else { return false }
                    return abs(left - bl) <= 8 || abs(right - br) <= 8
                }
                return row != nil && row == b.row
            }
            func sameColumn(_ b: Slot) -> Bool {
                if let x, let other = b.x { return abs(x - other) <= 145 }
                return near(b)
            }
            // A result may replace the turn after the window was dragged.
            // Only its window-relative position survives that change.
            func projected(in frame: CGRect) -> CGRect {
                guard !bounds.isEmpty, !window.isEmpty else { return .zero }
                if frame == window { return bounds }
                let sx = frame.width / window.width, sy = frame.height / window.height
                return CGRect(x: frame.minX + (bounds.minX - window.minX) * sx,
                              y: frame.minY + (bounds.minY - window.minY) * sy,
                              width: bounds.width * sx, height: bounds.height * sy)
            }
            func containsPrintedLine(_ line: Slot) -> Bool {
                row != nil && line.row == nil && !line.bounds.isEmpty &&
                bounds.contains(line.bounds) && sameColumn(line)
            }
        }

        private var turns: [(slot: Slot, ours: Bool?, colour: String?)] = []
        private var player: String?
        private var historyColumn: Slot?
        // A detached move list never owns the turn or its result. Keep the
        // original grid orientation and the whole score across rereads.
        private struct AdjacentTable {
            let a1: CGRect, h8: CGRect, index: CGRect
            let window: CGSize
            let grid: Slot, score: Slot
            // This geometry and these headings come from one reading. A
            // retained turn can outlive several changes to the move list.
            let clearHeadings: [Slot]
            let moves: [Int: String]

            func continues(_ old: AdjacentTable) -> Bool {
                guard moves.count <= old.moves.count + 2,
                      old.moves.allSatisfy({ moves[$0.key] == $0.value }) else { return false }
                if a1 == old.a1 && h8 == old.h8 && index == old.index { return true }
                // Allow a resized window only if both corners and the score
                // stay within half a square of their projected positions.
                // Merely dragging the window can round a fractional origin.
                let tolerance: CGFloat = window == old.window ? 0.001 : abs(h8.midX - a1.midX) / 14
                func aligned(_ new: CGRect, _ before: CGRect) -> Bool {
                    (window != old.window || new.size == before.size) &&
                    abs(new.midX - before.midX * window.width / old.window.width) <= tolerance &&
                    abs(new.midY - before.midY * window.height / old.window.height) <= tolerance
                }
                return aligned(a1, old.a1) && aligned(h8, old.h8) && aligned(index, old.index)
            }
        }
        private var adjacent: AdjacentTable?
        var hasAdjacentTable: Bool { adjacent != nil }
        // A layout change can put an earlier game's entire panel in the
        // trusted column. Keep just its last move and the last live move.
        // Compare the final SAN token so "3...a6" and "3.Bb5 a6" agree.
        private struct LastMove: Equatable {
            let ply: Int
            let san: String
            init?(_ record: (ply: Int, text: String, slot: Slot)) {
                guard let pair = ChessMatch.pair.full(record.text), let last = pair[4] ?? pair[3] else { return nil }
                ply = record.ply
                san = last
            }
        }
        private struct OutsideMove {
            let move: LastMove, slot: Slot
            func stillVisible(_ fresh: OutsideMove?) -> Bool {
                fresh?.move == move && fresh?.slot.sameColumn(slot) == true
            }
        }
        private var liveMove: LastMove?, otherMove: OutsideMove?
        private static let otherPanel = Rule(#"(?:(?:previous|last|other|past) (?:game|match)|(?:(?:game|move) )?history|analysis|game review|replay)(?: *[:.?!…：–—-]+)?"#, .caseInsensitive)
        private var otherHeadings: [Slot] = []
        // A heading can precede its moves by many rows. A collapsed section
        // well below visible rows doesn't own them. Once the rows disappear,
        // only a heading clearly outside the old columns can be ruled out.
        private static let gutter: CGFloat = 12
        private func markedAsHistory(_ slot: Slot, visible: Bool = true, previouslyClear: [Slot] = []) -> Bool {
            otherHeadings.contains { heading in
                guard heading.x != nil, slot.x != nil else { return true }
                // The live score already excluded this exact collapsed heading
                // row by row. Its enclosing rectangle can also contain blank
                // space after White's last move. New or moved headings must
                // still clear the entire former column.
                if previouslyClear.contains(where: {
                    $0.row == heading.row && $0.window.size == heading.window.size &&
                    $0.projected(in: heading.window) == heading.bounds
                }) { return false }
                let row = slot.projected(in: heading.window)
                // A heading can be inset slightly from the moves beneath
                // it. Never scale that allowance with the window width.
                let gap: CGFloat = heading.bounds.minY <= row.maxY ? Self.gutter : 0
                return heading.bounds.minX <= row.maxX + gap && heading.bounds.maxX >= row.minX - gap &&
                    (!visible || heading.bounds.minY <= row.maxY + heading.window.height * 0.075)
            }
        }
        private var advancedAlone = false
        private(set) var confirmAtAnchor = false
        private var needsHistory = false
        var hasBoundHistory: Bool { liveMove != nil }

        // Bind a local history once seen. A separate move list remains
        // useful on boards with no history in their own status column.
        mutating func rememberHistory(_ observed: Board) {
            needsHistory = observed.needsHistory
            guard !observed.lostTurn else { return }
            handoff = observed.handoff
            if historyColumn == nil { historyColumn = observed.historyColumn }
            adjacent = observed.adjacent
            liveMove = observed.liveMove
            otherMove = observed.otherMove
            advancedAlone = observed.advancedAlone
        }

        // Discard the entire reading, including any apparent winner. An
        // ordinary lost turn alone is also how a genuine game ends.
        private init(displacedFrom prior: Board) {
            player = prior.player
            historyColumn = prior.historyColumn
            adjacent = prior.adjacent
            liveMove = prior.liveMove
            otherMove = prior.otherMove
            needsHistory = prior.hasBoundHistory
            lostTurn = true
        }
        private typealias Counter = (number: Int, slot: Slot)
        private var numbers: [Counter] = []
        // The turn label, the counter and our move need not appear together.
        // Remember our move separately from liveMove, which can already be
        // the opponent's reply by the time both halves are readable.
        private struct Handoff {
            let counter: Counter
            var lead: LastMove?
            // Only the previous and current numbered pairs can straddle this handoff.
            var observed: [Int: String] = [:]
        }
        private var handoff: Handoff?
        private var awaitingReply = false
        // One new ply follows the last observation directly. For a jump,
        // require the bound move and every intervening ply in this column.
        private func continues(_ old: LastMove, through lead: LastMove, previous: LastMove?) -> Bool {
            guard lead.ply > old.ply else { return lead == old }
            guard let bridge = movesByPly(in: old.ply...lead.ply),
                  bridge[old.ply] == nil || bridge[old.ply] == old.san else { return false }
            if lead.ply == old.ply + 1 { return true }
            // The intervening White move may have occupied the previous read.
            if let previous, previous.ply == old.ply + 1, lead.ply == previous.ply + 1 { return true }
            return bridge.count == lead.ply - old.ply + 1
        }
        private mutating func hold(_ counter: Counter, tracking prior: Board?) {
            if let held = prior?.handoff, held.counter.number == counter.number {
                guard counter.slot.near(held.counter.slot) else { lostTurn = true; return }
                handoff = held
            } else {
                handoff = Handoff(counter: counter)
            }
            // Learn the lead only when it is itself the latest live move.
            // Neither an earlier pair nor a full reply can supply it.
            guard historyColumn != nil, let player,
                  let lead = latest.flatMap(LastMove.init), !markedAsHistory(counter.slot),
                  prior.map({ follows($0) }) ?? true else { return }
            let last = 2 * counter.number
            guard last > 0 else { return }
            // A jump needs the preceding pair to establish continuity. Once
            // our move for this number is pinned, both halves of the
            // current pair still matter. The reply is checked separately.
            let ours = player == "white" ? last - 1 : last
            let established = handoff?.lead?.ply == ours || (prior?.liveMove == nil && lead.ply == ours)
            let first = established ? last - 1 : max(1, last - 3)
            guard let visible = movesByPly(in: first...last) else { lostTurn = true; return }
            for (ply, san) in visible {
                if let known = handoff?.observed[ply], known != san { lostTurn = true; return }
                handoff?.observed[ply] = san
            }
            // After Black moves, the counter may already name White's next turn.
            guard player == "white" && lead.ply == last - 1 ||
                  player == "black" && (lead.ply == last || lead.ply == last - 2) else { return }
            // A still-visible opponent label can outlast an old Black move
            // and its successor. Losing the label cannot move the pin.
            if let pinned = handoff?.lead {
                guard lead.ply > pinned.ply, other && !us, move != nil else { return }
            }
            if let old = handoff?.lead ?? prior?.liveMove,
               !continues(old, through: lead, previous: prior?.liveMove) {
                lostTurn = true
                return
            }
            handoff?.lead = lead
        }
        // Black's reply can complete a numbered pair without changing its
        // counter. Require both plies in the already bound live history.
        private func showsReply(to prior: Board) -> Bool {
            guard let player, ["white", "black"].contains(player), let old = prior.handoff?.lead, let current = liveMove,
                  current.ply == old.ply + 1, current.ply.isMultiple(of: 2) == (player == "white"),
                  follows(prior), let pair = movesByPly(in: old.ply...current.ply) else { return false }
            return pair[old.ply] == old.san && pair[current.ply] == current.san
        }

        private var records: [(ply: Int, text: String, slot: Slot)] = []
        private func latestOutside(_ column: Slot) -> OutsideMove? {
            guard let row = records.filter({ !$0.slot.sameColumn(column) }).max(by: { $0.ply < $1.ply }),
                  let move = LastMove(row) else { return nil }
            return OutsideMove(move: move, slot: row.slot)
        }
        private var mates: [(ply: Int, notation: String, slot: Slot, grouped: Bool)] = []

        // A move already on this board is not a fresh finish.
        var recordedPly: Int {
            max(records.map(\.ply).max() ?? 0, 2 * (move?.number ?? 1) - 2)
        }

        private static let winner = Rule(#"(white|black|you) (?:(?:has|have) )?(?:won|wins?)(?: by checkmate)?"#)
        private static func mateScore(_ ply: Int) -> String { ply.isMultiple(of: 2) ? "0-1" : "1-0" }
        func matingMove(_ result: String, replacing prior: Board, after ply: Int, pending first: Board? = nil) -> String? {
            let key = resultKey(result)
            guard let mate = mates.first, mate.ply > ply,
                  (mate.ply + 1) / 2 >= (move?.number ?? 0),
                  prior.active.contains(where: { $0.near(mate.slot) }),
                  endings[key]?.allSatisfy({ $0.near(mate.slot) }) == true,
                  resultScores(for: key, replacing: prior).allSatisfy({ $0.value == Self.mateScore(mate.ply) }),
                  key == "checkmate" || Self.winner.full(key)?[1] == (mate.ply.isMultiple(of: 2) ? "black" : "white") else { return nil }
            // OCR is read first. A single printed pair inside a grouped AX
            // score supplies its own location, never an estimated bottom row.
            if mates.count > 1 {
                let duplicate = mates[1]
                guard mates.count == 2, mate.notation == duplicate.notation,
                      mate.slot.sameLine(duplicate.slot) ||
                      (!mate.grouped && duplicate.grouped && duplicate.slot.containsPrintedLine(mate.slot)) else { return nil }
            }
            // Compare both halves of the last pair, including a conflicting
            // AX reading whose midpoint is far above the printed line.
            let latestHere = records.filter {
                $0.ply >= mate.ply && ($0.slot.near(mate.slot) || $0.slot.containsPrintedLine(mate.slot))
            }
            guard latestHere.count == mates.count, agreesOnPair(endingAt: mate.ply),
                  latestHere.allSatisfy({ $0.ply == mate.ply }) else { return nil }
            if let first, first.mates.first?.slot.near(mate.slot) != true { return nil }
            return mate.notation
        }
        private var latest: (ply: Int, text: String, slot: Slot)? {
            guard let last = records.max(by: { $0.ply < $1.ply }), agreesOnPair(endingAt: last.ply),
                  records.allSatisfy({ $0.ply != last.ply || $0.slot.near(last.slot)
                       || $0.slot.containsPrintedLine(last.slot) || last.slot.containsPrintedLine($0.slot) }) else { return nil }
            return last
        }
        // A move list or a stale AX value alongside a newer label doesn't
        // establish a current move. Comparing that frame with itself must be inert.
        private var move: Counter? {
            guard let first = numbers.first,
                  numbers.allSatisfy({ $0.number == first.number && $0.slot.near(first.slot) }) else { return nil }
            return first
        }
        private var active: [Slot] {
            if !turns.isEmpty { return turns.map { $0.slot } }
            if let move { return [move.slot] }
            return []
        }
        private var endings: [String: [Slot]] = [:]
        private var methods: [String: Ending] = [:]
        private var scores: [(value: String, slot: Slot)] = []
        private(set) var results: [String] = []
        private var us: Bool { turns.contains { $0.ours == true } }
        private var other: Bool { turns.contains { $0.ours == false } }
        private var colours: Set<String> { Set(turns.compactMap { $0.colour }) }
        var needsSide: Bool { !colours.isEmpty && !us && !other }
        var waiting: Bool { other && !us || needsSide || colours.count > 1 || awaitingReply }
        var canSuggest: Bool { us && !other && !waiting && results.isEmpty && !lostTurn }
        // A side answer applies to just the position we asked about. Store
        // parsed turn and move evidence only, never a screenshot.
        var canAskSide: Bool {
            needsSide && colours.count == 1 && follows(self) && localResults(replacing: self).isEmpty
        }
        func answers(_ prior: Board) -> Bool {
            prior.canAskSide && !needsSide && player != nil && colours == prior.colours &&
            (prior.adjacent.map { adjacent?.continues($0) == true } ?? true) &&
            follows(prior) && move?.number == prior.move?.number && latest.flatMap(LastMove.init) == prior.latest.flatMap(LastMove.init) &&
            recordedPly == prior.recordedPly && notation == prior.notation &&
            localResults(replacing: prior).isEmpty
        }
        // A final move can prove progress, but advice needs the whole position.
        // Keep only numbered SAN. An unreadable row leaves a hole, even at the end.
        private var history: [(slot: Slot, pairs: [Rule.Match])] = []
        private static let numbered = Rule(#"^[0-9]{1,4}\..+"#)
        // A single AX label can hold the whole score. Check the entire line
        // before its final move can count as progress or identify a mate.
        private static func historyPly(_ rows: [Rule.Match]) -> Int? {
            var last: Int?
            for row in rows {
                guard let number = row[1].flatMap({ Int($0) }), (1...256).contains(number),
                      row[2] == nil || row[4] == nil else { return nil }
                let first = 2 * number - (row[2] == nil ? 1 : 0)
                if let last, first != last + 1 { return nil }
                last = first + (row[4] == nil ? 0 : 1)
            }
            return last
        }

        // Compare the plies that were actually read. OCR may show a pair
        // where AX exposes only Black's reply, or the entire move list.
        // A disagreement on an older move invalidates advice. It needn't
        // obscure an agreed current move and its connection to the prior turn.
        private func agreesOnPair(endingAt ply: Int) -> Bool {
            let first = ply.isMultiple(of: 2) ? ply - 1 : ply
            return movesByPly(in: first...ply) != nil
        }
        private func movesByPly(in range: ClosedRange<Int> = 1...512) -> [Int: String]? {
            var moves: [Int: String] = [:]
            for line in history {
                for row in line.pairs {
                    guard let number = row[1].flatMap({ Int($0) }), (1...256).contains(number),
                          row[2] == nil || row[4] == nil else { return nil }
                    var ply = 2 * number - (row[2] == nil ? 1 : 0)
                    for case let move? in [row[3], row[4]] {
                        if range.contains(ply) {
                            if let duplicate = moves[ply], duplicate != move { return nil }
                            moves[ply] = move
                        }
                        ply += 1
                    }
                }
            }
            return moves
        }

        var notation: [String] {
            guard historyColumn != nil || adjacent != nil, history.allSatisfy({ !$0.pairs.isEmpty }),
                  let moves = movesByPly() else { return [] }
            // Deduplicate agreeing OCR and AX readings. Never fill a gap with
            // guesses, truncate to a prefix or use a disconnected second game.
            guard let last = moves.keys.max(), moves.count == last, last >= recordedPly else { return [] }
            let side = moves.count.isMultiple(of: 2) ? "white" : "black"
            if !colours.isEmpty && colours != [side] { return [] }
            if us, let player, player != side { return [] }
            var turns: [String] = []
            for ply in stride(from: 1, through: moves.count, by: 2) {
                guard let white = moves[ply] else { return [] }
                turns.append("\((ply + 1) / 2).\(white)" + (moves[ply + 1].map { " " + $0 } ?? ""))
            }
            return turns
        }
        var hasStatus: Bool { !active.isEmpty }
        var hasTurn: Bool { !turns.isEmpty }
        private(set) var lostTurn = false

        func follows(_ prior: Board) -> Bool {
            guard hasStatus, !lostTurn else { return false }
            // A move counter may be separate from the first turn indicator.
            // Once a turn is known, a second board cannot inherit it.
            if !prior.hasTurn { return true }
            return prior.turns.contains { anchor in active.allSatisfy { $0.near(anchor.slot) } }
        }

        func localResults(replacing prior: Board) -> [String] {
            results.filter { candidate($0, replacing: prior) }
        }

        func localScores(replacing prior: Board) -> Set<String> {
            Set(scores.compactMap { score in
                !markedAsHistory(score.slot) && prior.active.contains(where: { $0.near(score.slot) }) ? score.value : nil
            })
        }

        private func besideResult(_ slot: Slot, key: String, replacing prior: Board) -> Bool {
            guard !markedAsHistory(slot), prior.active.contains(where: { $0.near(slot) }) else { return false }
            if endings[key]?.contains(where: { $0.near(slot) }) == true { return true }
            // A separate heading counts only when it supplies the method.
            return endingSource(for: key, replacing: prior)?.positions.contains { $0.near(slot) } == true
        }

        // A score can challenge an outcome only where it could establish
        // one. Check it against the label from its own reading first.
        private func resultScores(for key: String, replacing prior: Board) -> [(value: String, slot: Slot)] {
            scores.filter { score in
                besideResult(score.slot, key: key, replacing: prior) &&
                    !prior.scores.contains { $0.value == score.value && $0.slot.near(score.slot) }
            }
        }

        // AX may expose one number and two move buttons rather than a
        // single text row. Buttons can show progress, never a result.
        private static let moveCell = Rule(ChessMatch.san)
        private static let indexCell = Rule(#"([1-9]\d{0,3})(\.|\.\.\.)?"#)
        private mutating func readTable(_ rows: [Row], _ sight: Sight, groups: inout [ClosedRange<Int>]) {
            let cells = rows.map { row in
                row.kind == .text || row.kind == .button ? (row.label.isEmpty ? row.value : row.label).flat : ""
            }
            var table: [(ply: Int, text: String, slot: Slot)] = []
            var end: Int?, number = 0
            for i in cells.indices {
                guard let marker = Self.indexCell.full(cells[i]), let n = marker[1].flatMap({ Int($0) }) else { continue }
                let moves = cells.dropFirst(i + 1).prefix(3).prefix { Self.moveCell.full($0) != nil }
                let black = marker[2] == "..."
                guard (1...2).contains(moves.count), !black || moves.count == 1 else { continue }
                groups.append(i...(i + moves.count))
                // A second game's list can be nearby. Only join full rows
                // and split rows that belong to the same run of controls.
                if end == nil, let last = cells.indices.prefix(i).last(where: {
                    rows[$0].kind == .text && ChessMatch.pair.full(cells[$0]) != nil
                }), last != i - 1 { return }
                let sameRow = black && n == number && table.last?.ply == 2 * n - 1
                if let end, end != i || (n != number + 1 && !sameRow) { return }
                if marker[2] != nil || end != nil {
                    let ply = 2 * n - (black || moves.count == 2 ? 0 : 1)
                    let row = rows[i]
                    let dot = marker[2] ?? "."
                    table.append((ply, String(n) + dot + moves.joined(separator: " "), Slot(row.frame, sight, row.id)))
                }
                number = n
                end = i + 1 + moves.count
            }
            records += table
            for entry in table { history.append((entry.slot, pair.all(entry.text))) }
        }

        // When AX omits every frame, the boundary is useful only within
        // that same AX list. A complete run of move buttons can precede
        // a separate replay made up of printed rows. Never use this to
        // dismiss a heading over a located score, a result or a second run.
        private func leadingMoves(_ rows: [Row], _ groups: [ClosedRange<Int>]) -> Int? {
            guard turns.count == 1, numbers.isEmpty, scores.isEmpty, results.isEmpty,
                  otherHeadings.isEmpty, groups.count == records.count, groups.count == history.count,
                  groups.first?.lowerBound == 0, let last = groups.last?.upperBound,
                  last + 2 < rows.count, rows.allSatisfy({ $0.frame.isEmpty && $0.value.isEmpty }),
                  rows[last + 1].kind == .button, Self.otherPanel.full(rows[last + 1].name.flat) != nil,
                  rows.dropFirst(last + 2).allSatisfy({ $0.kind == .text && pair.full($0.label.flat) != nil }),
                  groups.allSatisfy({ group in
                      rows[group.lowerBound].kind == .text && group.dropFirst().allSatisfy { rows[$0].kind == .button }
                  }) else { return nil }
            return last + 1
        }

        // AX order alone cannot associate a sidebar with this board. Require
        // all 64 named buttons in a single, visible grid, in either orientation.
        private static let square = Rule(#"(?:square )?([a-h][1-8])"#, .caseInsensitive)
        private func adjacentTable(_ sight: Sight, _ rows: [Row], _ groups: [ClosedRange<Int>], at turn: CGRect) -> AdjacentTable? {
            guard let first = groups.first, let last = groups.last,
                  !turn.isEmpty, sight.frame.contains(turn),
                  let moves = movesByPly(), !moves.isEmpty, moves.count == recordedPly,
                  groups.reduce(0, { $0 + $1.count - 1 }) == moves.count,
                  records[groups.count - 1].ply == moves.count else { return nil }
            let table = first.lowerBound...last.upperBound
            var squares: [String: CGRect] = [:]
            for i in rows.indices where !table.contains(i) && rows[i].kind == .button {
                guard let name = Self.square.full(rows[i].name.flat)?[1]?.lowercased() else { continue }
                guard squares[name] == nil, sight.frame.contains(rows[i].frame) else { return nil }
                squares[name] = rows[i].frame
            }
            guard squares.count == 64, let a = squares["a1"], let h = squares["h8"] else { return nil }
            let dx = (h.midX - a.midX) / 7, dy = (h.midY - a.midY) / 7
            let unit = abs(dx)
            guard unit >= 8, dx * dy < 0, abs(unit - abs(dy)) <= unit / 10 else { return nil }
            for (file, letter) in "abcdefgh".enumerated() {
                for rank in 1...8 {
                    guard let f = squares["\(letter)\(rank)"],
                          abs(f.width - unit) <= unit / 4, abs(f.height - unit) <= unit / 4,
                          abs(f.midX - a.midX - CGFloat(file) * dx) <= unit / 10,
                          abs(f.midY - a.midY - CGFloat(rank - 1) * dy) <= unit / 10 else { return nil }
                }
            }
            let grid = a.union(h), index = rows[first.lowerBound].frame
            guard (grid.minX...grid.maxX).contains(turn.midX),
                  !markedAsHistory(Slot(grid, sight)),
                  grid.insetBy(dx: 0, dy: -2 * unit).intersects(turn) else { return nil }
            var bounds = CGRect.null
            for group in groups {
                let marker = rows[group.lowerBound].frame
                guard abs(marker.midX - index.midX) <= unit / 4,
                      bounds.isNull || (marker.midY > bounds.maxY && marker.minY - bounds.maxY <= unit) else { return nil }
                var right = marker.minX
                var row = marker
                for i in group {
                    let f = rows[i].frame
                    guard !f.isEmpty, sight.frame.contains(f), f.midX > right, f.minX - right <= unit,
                          abs(f.midY - marker.midY) <= marker.height / 2 else { return nil }
                    row = row.union(f)
                    right = f.maxX
                }
                // The last row can lack Black's reply. The blank space to
                // its right belongs to neither that row nor its heading.
                guard !markedAsHistory(Slot(row, sight)) else { return nil }
                bounds = bounds.union(row)
            }
            guard !grid.intersects(bounds), grid.insetBy(dx: -2 * unit, dy: 0).intersects(bounds),
                  history.dropFirst(groups.count).allSatisfy({ line in
                      line.slot.row == nil && !line.pairs.isEmpty && bounds.intersects(line.slot.bounds)
                  }) else { return nil }
            func relative(_ r: CGRect) -> CGRect { r.offsetBy(dx: -sight.frame.minX, dy: -sight.frame.minY) }
            return AdjacentTable(a1: relative(a), h8: relative(h), index: relative(index), window: sight.frame.size,
                                 grid: Slot(grid, sight), score: Slot(bounds, sight),
                                 clearHeadings: otherHeadings, moves: moves)
        }

        init(_ sight: Sight, _ rows: [Row], tracking prior: Board? = nil, goal: String? = nil, side: String? = nil) {
            player = prior?.player ?? goal.flatMap { assignedSide(analyze($0).command) } ?? side
            var groups: [ClosedRange<Int>] = []
            readTable(rows, sight, groups: &groups)
            let splitCount = records.count
            for line in sight.lines {
                read(line.text, at: Slot(line.at, sight))
            }
            let end = prior?.historyColumn == nil && prior?.adjacent == nil ? leadingMoves(rows, groups) : nil
            for row in rows.prefix(end ?? rows.count) {
                if row.kind == .text {
                    let slot = Slot(row.frame, sight, row.id)
                    read(row.label, at: slot); read(row.value, at: slot)
                } else if row.kind == .button && Self.otherPanel.full(row.name.flat) != nil {
                    otherHeadings.append(Slot(row.frame, sight, row.id))
                }
            }
            let anchors = prior.flatMap { $0.hasTurn ? $0.active : nil } ?? active
            historyColumn = prior?.historyColumn
            var competingButtons = false
            if let anchor = historyColumn ?? anchors.first, !otherHeadings.isEmpty {
                let markedButtons = groups.contains { group in
                    Slot(rows[group.lowerBound].frame, sight).sameColumn(anchor) &&
                    group.contains { markedAsHistory(Slot(rows[$0].frame, sight)) }
                }
                if markedAsHistory(anchor) || markedButtons {
                    self = Board(displacedFrom: prior ?? self)
                    return
                }
            }
            if historyColumn == nil, let anchor = anchors.first {
                let separate = hasTurn && groups.contains(where: {
                   let marker = Slot(rows[$0.lowerBound].frame, sight)
                   return marker.x != nil && !marker.sameColumn(anchor)
                })
                // An independent printed score under the turn takes priority.
                // Never split one run of AX buttons across the two columns,
                // or let a new score replace a previously bound side table.
                let local = records.dropFirst(separate ? splitCount : 0)
                let cleared = !hasTurn && groups.isEmpty && history.isEmpty && (prior?.adjacent.map {
                    !markedAsHistory($0.grid, visible: false) &&
                    !markedAsHistory($0.score, visible: false, previouslyClear: $0.clearHeadings)
                } ?? true)
                if prior?.adjacent == nil, anchors.allSatisfy({ $0.near(anchor) }),
                   local.contains(where: { $0.slot.sameColumn(anchor) }),
                   !separate || records.prefix(splitCount).allSatisfy({ !$0.slot.sameColumn(anchor) }) {
                    historyColumn = anchor
                    competingButtons = separate
                } else if !cleared, prior?.adjacent != nil || separate {
                    let turn = turns.first?.slot.bounds ?? anchor.projected(in: sight.frame)
                    guard splitCount == groups.count, !(us && other), active.allSatisfy({ $0.near(anchor) }),
                          let panel = adjacentTable(sight, rows, groups, at: turn),
                          prior?.adjacent.map({ panel.continues($0) }) ?? true,
                          let current = latest.flatMap(LastMove.init) else {
                        self = Board(displacedFrom: prior ?? self)
                        return
                    }
                    adjacent = panel
                    liveMove = current
                }
            }
            if let historyColumn {
                let distant = latestOutside(historyColumn)
                records.removeAll { !$0.slot.sameColumn(historyColumn) }
                history.removeAll { !$0.slot.sameColumn(historyColumn) }
                let current = latest.flatMap(LastMove.init)
                if history.contains(where: { markedAsHistory($0.slot) }) || competingButtons && (current == nil || notation.isEmpty) {
                    self = Board(displacedFrom: prior ?? self)
                    return
                }
                if let prior {
                    // A new board can have a turn but no moves. After a
                    // displacement, even a bare winner needs the history back.
                    let missing = prior.hasBoundHistory && hasTurn && results.isEmpty
                    // With both move lists gone a result could be from either
                    // panel. Accept a label directly replacing the turn only if
                    // the live game advanced after the distant list disappeared.
                    // It must still be there on the next independent reading.
                    let detached = prior.otherMove != nil && distant == nil && !results.isEmpty
                    confirmAtAnchor = detached && current == nil && !prior.needsHistory && prior.advancedAlone &&
                        !hasTurn && scores.isEmpty && endings.count == 1 &&
                        endings.values.joined().allSatisfy { $0.replaces(historyColumn) }
                    if (prior.needsHistory || missing || (detached && !confirmAtAnchor)) && current == nil {
                        self = Board(displacedFrom: prior)
                        return
                    }
                    // Matching opening moves can be visible in both games.
                    // A remembered sidebar row isn't proof it is still there.
                    let slid = prior.otherMove.map { current == $0.move && !$0.stillVisible(distant) } ?? false
                    if let old = prior.liveMove, let current {
                        let reset = current.ply < old.ply || current.ply == old.ply && current != old
                        let jump = current.ply > old.ply + 2
                        advancedAlone = distant == nil && hasTurn && !jump && (current.ply > old.ply || prior.advancedAlone)
                        guard let bound = movesByPly(in: old.ply...old.ply) else {
                            self = Board(displacedFrom: prior)
                            return
                        }
                        let overlap = bound[old.ply]
                        let contradicted = overlap != nil && overlap != old.san
                        let reflow = slid && current != old &&
                            (jump || overlap != old.san)
                        if reset || contradicted || reflow || prior.needsHistory && jump {
                            self = Board(displacedFrom: prior)
                            return
                        }
                    } else if slid {
                        self = Board(displacedFrom: prior)
                        return
                    }
                }
                liveMove = current ?? prior?.liveMove
                otherMove = distant ?? prior?.otherMove
            } else if adjacent == nil {
                // The old panel may be visible before our first move. Don't
                // let that row become the lead if it slides under the turn.
                if other && !us && move != nil || prior?.handoff != nil, let anchor = anchors.first {
                    otherMove = latestOutside(anchor) ?? prior?.otherMove
                }
                // An unbound sidebar cannot advance a stationary live board.
                if !otherHeadings.isEmpty {
                    records = records.filter { !markedAsHistory($0.slot) }
                    history = history.filter { !markedAsHistory($0.slot) }
                }
            }
            // Use the original turn position for both ownership and stale
            // labels over a result. A second board may show the opposite turn.
            if let prior, prior.hasTurn {
                let sawTurn = hasTurn
                turns.removeAll { turn in !prior.turns.contains { turn.slot.near($0.slot) } }
                // Only a counter already present in the same place can keep
                // a counter-only view. Never use one to excuse a displaced turn.
                if !hasTurn {
                    guard prior.adjacent == nil, !sawTurn, let move, let old = prior.handoff?.counter ?? prior.move,
                          move.slot.near(old.slot) else { lostTurn = true; return }
                    if let held = prior.handoff {
                        // Losing the label is not a handoff. A frozen counter
                        // cannot release another input or renew the idle clock.
                        if move.number == held.counter.number {
                            hold(move, tracking: prior)
                            awaitingReply = !showsReply(to: prior)
                        } else if move.number != held.counter.number + 1 || !follows(prior) || markedAsHistory(move.slot) {
                            lostTurn = true
                        }
                    }
                    return
                }
            }
            if other && !us, let counter = move ?? prior?.handoff?.counter {
                hold(counter, tracking: prior)
            }
        }

        private mutating func read(_ raw: String, at slot: Slot) {
            guard !raw.isEmpty else { return }
            // Keep the small status limit. Only numbered histories get more
            // room, and an oversized one invalidates advice instead of being cut.
            if raw.utf8.count > 8192 {
                if Self.numbered.has(String(raw.prefix(16)).flat) { history.append((slot, [])) }
                return
            }
            let line = raw.flat
            guard raw.utf8.count <= 160 || Self.numbered.has(line) else { return }
            if Self.otherPanel.full(line) != nil { otherHeadings.append(slot) }
            if opponent.full(line) != nil { turns.append((slot, false, nil)) }
            if ours.full(line) != nil { turns.append((slot, true, nil)) }
            if let colour = colourTurn.full(line)?[1]?.lowercased() {
                turns.append((slot, player.map { $0 == colour }, colour))
            }
            if moveNumber.full(line) != nil, let n = Int(line.dropFirst(5)) {
                numbers.append((n, slot))
            }
            if line.first?.isNumber == true {
                let rows = pair.all(line)
                if let last = rows.last, let ply = Self.historyPly(rows),
                   rows.compactMap({ $0[0] }).joined(separator: " ") == line,
                   !line.dropLast().contains("#") {
                    history.append((slot, rows))
                    let notation = (last[0] ?? line).replacingOccurrences(of: ". ", with: ".")
                    records.append((ply, notation, slot))
                    // Quote only a numbered line of text, never a guess assembled from buttons.
                    if notation.hasSuffix("#"), let san = last[4] ?? last[3] {
                        let dots = ply.isMultiple(of: 2) ? "..." : "."
                        mates.append((ply, "\((ply + 1) / 2)\(dots)\(san)", slot, rows.count > 1))
                    }
                } else if Self.numbered.has(line) && Self.indexCell.full(line) == nil {
                    history.append((slot, []))
                }
            }
            if let value = score.full(line)?[1] {
                let numeric = value.replacingOccurrences(of: "–", with: "-").replacingOccurrences(of: "½", with: "1/2")
                scores.append((numeric, slot))
            } else if result.full(line) != nil {
                let key = resultKey(line)
                // Keep the first wording to quote. AX may also read the
                // "Checkmate." that OCR missed before the same winner.
                let method = Ending(line: line)
                if method != .unknown { methods[key] = method }
                if endings[key] == nil { results.append(line) }
                endings[key, default: []].append(slot)
            }
        }

        // A mere gutter match can make a result doubtful. To dismiss a
        // companion as a replay, require a label directly above it and a
        // distinct winner in the original turn's place.
        private func separateReplay(_ header: Slot, from winners: [Slot], at turn: Slot) -> Bool {
            let box = header.bounds
            guard turn.x != nil, header.x != nil, otherHeadings.contains(where: {
                $0.x != nil && $0.bounds.maxY <= box.minY &&
                $0.bounds.minX < box.maxX && $0.bounds.maxX > box.minX
            }) else { return false }
            return winners.allSatisfy {
                $0.replaces(turn) && ($0.bounds.maxX + Self.gutter < box.minX || box.maxX + Self.gutter < $0.bounds.minX)
            }
        }

        func candidate(_ line: String, replacing prior: Board, pending first: Board? = nil) -> Bool {
            // A result in a chat or on a second board cannot end this game.
            let key = resultKey(line)
            // A panel can move into the old turn area as the board clears.
            // Check the actual winner and any companion heading in this read.
            guard let positions = endings[key] else { return false }
            if endings.count > 1 {
                // Keep the specific outcome when a nearby header agrees.
                guard key != "game over" else { return false }
                let specific = endings.keys.filter { $0 != "game over" && $0 != "checkmate" }
                if !specific.isEmpty {
                    guard specific.count == 1, specific.first == key,
                          endings["checkmate"] == nil || Self.winner.full(key) != nil else { return false }
                }
            }
            guard prior.active.contains(where: { here in
                endings.allSatisfy { label, lines in
                    lines.allSatisfy { slot in
                        if !markedAsHistory(slot) { return slot.near(here) }
                        return prior.hasTurn && label == "game over" && Self.winner.full(key) != nil &&
                            separateReplay(slot, from: positions, at: here)
                    }
                }
            }) else { return false }
            guard let first else { return true }
            // The two lines can straddle the old turn. Compare the winner
            // with the previous winner, not with a separate "Game over" line.
            guard let before = first.endings[key], first.candidate(line, replacing: prior) else { return false }
            return positions.allSatisfy { end in before.allSatisfy { end.near($0) } }
        }

        func confirms(_ line: String, replacing prior: Board, pending first: Board? = nil) -> Bool {
            !hasTurn && candidate(line, replacing: prior, pending: first)
        }

        private func endingSource(for key: String, replacing prior: Board) -> (method: Ending, positions: [Slot])? {
            let source = methods[key] == nil ? "checkmate" : key
            guard let method = methods[source], let positions = endings[source] else { return nil }
            // A stale header can be read alone in one capture and attached
            // to the winner in another. Check either spelling at that spot.
            for old in [source, method.rawValue].compactMap({ prior.endings[$0] }) {
                if old.contains(where: { slot in positions.contains { $0.near(slot) } }) { return nil }
            }
            return (method, positions)
        }

        // A turn may still be fading. Keep evidence to compare on the next
        // reading, but never report it until that turn has gone.
        func candidateEnding(_ line: String, replacing prior: Board) -> Ending {
            let key = resultKey(line)
            guard candidate(line, replacing: prior), let source = endingSource(for: key, replacing: prior) else { return .unknown }
            let local = Set(resultScores(for: key, replacing: prior).map(\.value))
            guard local.count <= 1, local.allSatisfy({ consistent(key, with: $0) }) else { return .unknown }
            return source.method
        }

        // A header can stay put while the winner appears, disappears or
        // moves onto the same line. Keep only facts common to every reading.
        func sharedResult(_ held: String, ending: Ending, replacing prior: Board, pending first: Board, middle: Board? = nil,
                          requirePosition: Bool = false) -> (line: String, ending: Ending, current: String)? {
            guard let now = localResults(replacing: prior).first else { return nil }
            let b = resultKey(now), numbers = resultScores(for: b, replacing: prior)
            let finish = endingSource(for: b, replacing: prior)?.positions ?? []
            var matched = ending != .unknown && candidateEnding(now, replacing: prior) == ending
            var same = resultKey(held) == b
            var scoresSeen = Set(numbers.map(\.value))
            if requirePosition {
                // A later cropped move list cannot erase a disagreement
                // between the first two readings of a fading turn.
                var seen: [Int: String] = [:]
                var table: AdjacentTable?
                for reading in [first, middle, self].compactMap({ $0 }) {
                    guard reading.recordedPly == recordedPly, let moves = reading.movesByPly() else { return nil }
                    for (ply, move) in moves {
                        if let old = seen[ply], old != move { return nil }
                        seen[ply] = move
                    }
                    if let current = reading.adjacent {
                        if let table, !current.continues(table) { return nil }
                        table = current
                    }
                }
            }
            // A fading turn can require a third look. The reduced quote
            // omits one-off winners, but they still rule out a contrary one.
            for previous in [first, middle].compactMap({ $0 }) {
                guard let before = previous.localResults(replacing: prior).first else { return nil }
                let a = resultKey(before)
                if a == b {
                    guard candidate(now, replacing: prior, pending: previous) else { return nil }
                } else {
                    guard a == "checkmate" || b == "checkmate" else { return nil }
                    same = false
                }
                // Contradictory scores invalidate even two matching
                // "Game over" banners. Keep evidence from the middle read.
                let previousNumbers = previous.resultScores(for: a, replacing: prior)
                scoresSeen.formUnion(previousNumbers.map(\.value))
                guard scoresSeen.count <= 1 else { return nil }
                for score in numbers + previousNumbers {
                    if besideResult(score.slot, key: b, replacing: prior), !consistent(b, with: score.value) { return nil }
                    if previous.besideResult(score.slot, key: a, replacing: prior), !consistent(a, with: score.value) { return nil }
                }
                let start = previous.endingSource(for: a, replacing: prior)?.positions ?? []
                matched = matched && previous.candidateEnding(before, replacing: prior) == ending &&
                    finish.allSatisfy { end in start.allSatisfy { end.near($0) } }
            }
            if !same {
                // Only the method was seen twice. Never promote a winner
                // seen once, even if a stale turn calls for a third look.
                guard matched && ending == .checkmate else { return nil }
                return ("Checkmate", .checkmate, now)
            }
            if !matched, Ending(line: held) == .checkmate, b != "checkmate" {
                return (winnerText(held) ?? now, .unknown, now)
            }
            return (held, matched ? ending : .unknown, now)
        }

        func confirmedEnding(_ line: String, replacing prior: Board, pending first: Board? = nil) -> Ending? {
            guard !hasTurn else { return nil }
            if let first {
                guard first.candidate(line, replacing: prior) else { return nil }
                return sharedResult(line, ending: first.candidateEnding(line, replacing: prior),
                                    replacing: prior, pending: first)?.ending
            }
            return candidate(line, replacing: prior) ? candidateEnding(line, replacing: prior) : nil
        }

        // A number is never a game-ending signal. It must appear with the
        // result in the live status area and agree with any identified side.
        func finalScore(_ result: String, replacing prior: Board, pending first: Board? = nil) -> String? {
            let key = resultKey(result)
            guard candidate(result, replacing: prior) else { return nil }
            let here = resultScores(for: key, replacing: prior)
            guard let found = here.first,
                  here.allSatisfy({ $0.value == found.value && $0.slot.near(found.slot) }),
                  mates.allSatisfy({ !besideResult($0.slot, key: key, replacing: prior) || Self.mateScore($0.ply) == found.value }) else { return nil }
            if let first {
                // Check each number against its own label. The same score
                // can accompany "Checkmate" and then "Checkmate. White won".
                guard let before = first.localResults(replacing: prior).first,
                      sharedResult(before, ending: first.candidateEnding(before, replacing: prior),
                                   replacing: prior, pending: first) != nil,
                      first.finalScore(before, replacing: prior) == found.value,
                      first.resultScores(for: resultKey(before), replacing: prior).contains(where: {
                          $0.value == found.value && besideResult($0.slot, key: key, replacing: prior) && $0.slot.near(found.slot)
                      }) else { return nil }
            }
            return consistent(key, with: found.value) ? found.value : nil
        }

        /// OCR and AX can straddle a move during the highlight. A contradiction
        /// at the live status cannot authorize input or prove a new position.
        func conflictingStatus(from prior: Board) -> Bool {
            if us && other && turns.contains(where: { ours in
                ours.ours == true && turns.contains { $0.ours == false && $0.slot.near(ours.slot) }
            }) { return true }
            // A distant move list can also make move nil. Compare only the
            // readings where the planner actually saw the move counter.
            guard let old = prior.move, let first = numbers.first(where: { $0.slot.near(old.slot) }) else { return false }
            return numbers.contains { $0.number != first.number && $0.slot.near(old.slot) }
        }

        /// A pending move is tied to the position shown to the planner.
        /// A grouped score can grow or be corrected while moving down the
        /// same column. That can invalidate the plan without proving that
        /// our last input worked or that a new game completed.
        func changedHistory(from prior: Board) -> Bool {
            if let counter = move, let old = prior.move,
               counter.slot.sameColumn(old.slot), counter.number != old.number, follows(prior) {
                return true
            }
            guard let old = prior.latest else { return latest != nil }
            // A missing or different score column cannot confirm the highlighted position.
            guard let current = latest, current.slot.sameColumn(old.slot) else { return true }
            if current.ply != old.ply { return true }
            guard let before = prior.movesByPly(), let after = movesByPly() else { return true }
            return before.contains { ply, san in
                if let observed = after[ply] { return san != observed }
                return false
            }
        }

        func advanced(from prior: Board) -> Bool {
            if awaitingReply { return false }
            if colours.count == 1, prior.colours.count == 1, colours != prior.colours, follows(prior) { return true }
            // Compare counters to one another, even if the turn is displayed
            // elsewhere. A lone counter must not take over a missing turn.
            if let move, let old = prior.move, move.slot.near(old.slot),
               move.number > old.number, follows(prior) { return true }
            if let current = latest, let old = prior.latest, current.ply > old.ply,
               current.slot.near(old.slot) || records.contains(where: {
                   current.ply - old.ply <= 2 && LastMove($0) == LastMove(old) && $0.slot.near(old.slot)
               }) { return true }
            return waiting && prior.us && !prior.other &&
                turns.contains { here in prior.turns.contains { here.slot.near($0.slot) } }
        }
    }
}

// A second capture may supply different capitalization or final punctuation.
// Keep the actual visible wording for the owner, and compare only the identity.
private let resultHeader = Rule(#"(?:game over|checkmate)[.!:, -]+(checkmate|(?:white|black|you) (?:wins?|won))[.!]?"#, .caseInsensitive)
private let mateSuffix = Rule(#"((?:white|black|you|your opponent|opponent) (?:has |have )?(?:wins?|won|lost|loses)) (?:by|on) checkmate[.!]?"#, .caseInsensitive)
private func winnerText(_ line: String) -> String? {
    resultHeader.full(line)?[1] ?? mateSuffix.full(line)?[1]
}
private func resultKey(_ line: String) -> String {
    (winnerText(line) ?? line).lowercased().trimmingCharacters(in: CharacterSet(charactersIn: ".!"))
}

/// An hour without a move that changed the game ends an unattended session.
/// Long games that still progress can continue. A timeout proves no result.
struct GameProgress {
    private var last: Duration
    private var seen: Set<String>
    private var missed = 0
    init(at now: Duration, initial: [String]) {
        last = now
        seen = Set(initial.map(resultKey))
    }
    func idle(at now: Duration) -> Bool { now - last >= .seconds(3600) }
    mutating func observed(_ results: [String], moved: Bool, at now: Duration) -> String? {
        if moved { last = now; missed = 0 }
        let fresh = results.first { !seen.contains(resultKey($0)) }
        seen.formUnion(results.map(resultKey))
        return fresh
    }
    mutating func mayRetryEnding() -> Bool {
        missed += 1
        return missed <= 3
    }
}
