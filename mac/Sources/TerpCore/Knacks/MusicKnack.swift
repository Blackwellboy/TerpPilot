import Foundation

enum MusicApp: String, CaseIterable, Sendable {
    case music = "Music", spotify = "Spotify"
    var bundle: String { self == .music ? "com.apple.Music" : "com.spotify.client" }
    init?(named n: String) {
        let n = n.lowercased()
        if n.contains("spotify") { self = .spotify } else if ["music", "apple music", "the music app", "music app", "itunes"].contains(n) { self = .music } else { return nil }
    }
}

/// What the knack does outside of itself. The tests have one made of plain values.
struct MusicBox {
    var running: (MusicApp) -> Bool
    var installed: (MusicApp) -> Bool
    /// An address in that app, or without one only the app, behind the others.
    var open: (MusicApp, String?) throws -> Void
    var script: (MusicApp, String, [String]) throws -> String
    var wait: (Double) -> Void
}

/// Music by name, and what is playing, in Apple's Music and in Spotify.
///
/// Music plays what is in the user's library. Anything else, and everything in Spotify, can only be looked up: neither lets another app start a song it has found.
struct MusicKnack: Knack {
    let acts: Set<String> = ["music"]
    let guide = """
    {"do":"music","act":"play","what":"calm piano","on":"spotify"}  music by name in the Music or Spotify app. on (music, spotify), kind (playlist, album, song, artist) and by (the artist) only if they say so. Not for videos or what is on a page. If it only opened a search, nothing plays yet: say so
    {"do":"music","act":"now"}  which song plays. Others: "like", "unlike", "pause", "resume", "next", "previous", "shuffle" (to: on, off), "repeat" (to: all, one, off), "volume" (to: 0-100, up, down) of that app alone, not of the Mac
    """

    // MARK: the words

    private static let first: Set<String> = ["play", "put", "throw", "start", "listen", "blast", "shuffle", "turn", "set", "change", "make", "what", "what's", "whats", "which", "who", "who's", "like", "love", "favorite", "favourite", "heart", "unlike",
                                             "add", "remove", "pause", "stop", "resume", "unpause", "continue", "next", "skip", "previous", "last", "go", "spotify", "spotify's", "apple", "music", "enable", "disable", "repeat", "loop", "tell"]
    private static let app = "(?:the )?(spotify|apple music|music app)(?: app)?"
    private static let on = "(?: (?:on|in|with|using|from) \(app))"
    /// The words that `plain` takes away as politeness can say that a page is meant.
    private static let here = Rule(#"\b(?:page|screen|site|website|tab|browser|safari|chrome|here|there|video|movie|show|game|room|radio|tv)\b"#)

    private static let nows = Rule(#"(?:tell me )?(?:(?:what|which) (?:song|track|tune|music|album)(?: is|'s)? (?:this|that|it|playing|this from|on|this called)|(?:what's|whats|what is) (?:(?:this|that|the|the current) (?:song|track|tune|music|album)(?: called| playing)?|playing|(?:the )?(?:name|title) of (?:this|that|the) (?:song|track|tune)|(?:this|the) (?:song|track)'s name)|who (?:sings|is singing) (?:this|that)(?: song| track)?|who (?:made|plays) (?:this|that) (?:song|track)|(?:who's|who is) (?:singing(?: this)?|(?:this|that) (?:song |track )?by|the (?:artist|singer)))\#(on)?"#)
    private static let likes = Rule("(?:like|love|heart|favou?rite) (?:this|that|the|the current) (?:song|track|tune)\(on)?|add (?:this|that|the|the current) (?:song|track) to (?:my )?(?:favou?rites|liked songs|favou?rite songs)\(on)?")
    private static let unlikes = Rule("unlike (?:this|that|the) (?:song|track|tune)\(on)?|(?:remove|take) (?:this|that|the) (?:song|track) (?:from|out of) (?:my )?(?:favou?rites|liked songs|favou?rite songs)\(on)?")
    private static let shuffles = Rule("(?:turn |put |set )?(?:the )?shuffle(?: mode| play)? (?:to )?(on|off)\(on)?|turn (on|off) (?:the )?shuffle(?: mode)?\(on)?|(enable|disable) shuffle(?: mode)?\(on)?")
    private static let repeats = Rule("(?:turn |put |set )?(?:the )?repeat(?: mode)? (?:to )?(on|off|all|one)\(on)?|turn (on|off) (?:the )?repeat(?: mode)?\(on)?|(?:repeat|loop) (?:this|that|the|the current) (song|track|playlist|album)\(on)?")
    private static let tail = "(?: (?:a (?:little|bit)(?: more)?|a little bit(?: more)?|more|some more))?"
    private static let theApp = "(?:the )?(spotify|apple music|music app)(?: app)?(?:'s)?"
    private static let level = Rule("(?:(?:set|turn|put|change) )?\(theApp) volume (?:up |down )?(?:to |at )?([a-z0-9 ]+?)(?: percent)?|(?:set|turn|put|change) \(theApp) (?:up |down )?(?:to |at )([a-z0-9 ]+?)(?: percent)?|(?:set|turn|put|change) (?:the )?volume (?:of|on|in|for) \(theApp) (?:up |down )?(?:to |at )([a-z0-9 ]+?)(?: percent)?")
    private static let louder = Rule("turn \(theApp)(?: volume)? (up|down)\(tail)|turn (up|down) (?:the volume (?:of|on|in) )?\(theApp)(?: volume)?\(tail)|turn (?:the )?volume (up|down) (?:on|in) \(theApp)\(tail)|make \(theApp) (louder|quieter)|\(theApp) volume (up|down)")
    private static let goes = Rule("(pause|stop|resume|unpause|continue|play) \(app)|(pause|stop|resume|unpause|continue|play)(?: the| my| this)? (?:music|song|track) (?:on|in) \(app)|(?:play |go to )?(?:the )?(next|skip|previous|last)(?: the| this| to the next)?(?: (?:song|track))? (?:on|in) \(app)")

    private static let list = Rule("(?:play|put on|start|start playing|(shuffle))(?: me)? (?:(my|our)|the|a) (.+?) playlist\(on)?|(?:play|put on|start|start playing|(shuffle))(?: me)? (?:(my|our)|the) playlist (?:called |named )?(.+?)\(on)?")
    private static let all = Rule("(?:shuffle|play)(?: all)?(?: of)? my (?:whole |entire )?(?:music library|library|songs)\(on)?|shuffle my music\(on)?")
    private static let ask = Rule("(?:play|put on)\(on) (.+)|(?:play|put on|throw on|start playing|listen to|blast)(?: me| us)? (.+?)\(on)?|(?:put|throw) (some .+?) on\(on)?")

    private static let some = Rule(#"^(?:some|something|a little|a bit of|a little bit of)(?: (?:good|nice|more|random))*(?: (?=\w)|$)"#)
    private static let kind = "(?:music|songs?|tunes?|beats|tracks?|playlists?|mix(?:tape)?|soundtrack|albums?|instrumentals?)"
    private static let genre = "(?:jazz|lo ?fi|hip ?hop|rap|r (?:and |n )?b|rnb|edm|techno|trance|reggae(?:ton)?|dubstep|drum and bass|phonk|synthwave|chillhop|classical|bossa nova|k ?pop|j ?pop|blues|funk|disco|afrobeats?|ambient|(?:classic|punk|indie|soft|hard|yacht) rock|(?:smooth|cool) jazz|(?:death|heavy|black) metal|(?:deep|tech) house|christmas|mozart|bach|beethoven|chopin)"
    private static let sure = Rule("(?:an? |the )?(?:(?:[\\w']+ ){0,3}(?:\(genre)|\(kind))(?: \(kind))?|(?:\(genre)|\(kind))(?: \(kind))? (?:for|by|from|to) .+|(?:song|track|album|artist) .+|.+ by (?!accident|myself|yourself|ear|itself|heart|the ).+|.+ by the .+)")
    private static let sort = Rule("(?:[\\w']+ ){0,2}\(genre)(?: \(kind))?")
    private static let game = Rule(#"\b(?:games?|golf|tennis|football|soccer|basketball|baseball|catch|tag|chess|checkers|poker|cards|solitaire|sudoku|tetris|minecraft|fortnite|roblox|valorant|overwatch|league|counter ?strike|mario|zelda|pokemon|fifa|call of duty|warzone|apex|elden ring|gta|sims|wordle|snake|pong)\b"#)
    /// Something else is meant: what is on the screen, a file, a game, or there is more to do. The brain sees more, so those are for it.
    private static let not = Rule(#"\b(?:it|this|that|these|those|them|one|ones|first|second|third|last|next|previous|latest|newest|recordings?|videos?|clips?|movies?|film|episode|series|show|trailer|podcast|audiobook|stream|message|voicemail|sounds?|with me|against|role|dumb|dead|along|back|again|louder|quieter|quietly|softly|loudly|shuffle|repeat|speed|pause|resume|else|another|different|new|some of|funny|"# +
        #"files?|folders?|downloads?|desktop|usb|mp3s?|slides?|slideshow|ads?|watch|tv|radio|station|netflix|hulu|twitch|discord|soundcloud|spotify|apple music|youtube|amazon|tidal|deezer|i|me|you|he|she|we|they|my|your|his|her|our|their|then|when|while|until|after|before|if|because|but|every|tonight|tomorrow|minutes?|hours?|timer|not|don't|stop|or)\b"#)
    /// With the app's name in it most of those can be a title. Not these.
    private static let pointed = Rule(#"(?:it|this|that|these|those|them|him|her|something|anything|everything|one|another|another one|some)|(?:this|that|these|those) (?:song|track|playlist|album|video|one|artist|podcast|episode).*|(?:the|my|your|a|an|another|some other) (?:\w+ )?(?:first|second|third|fourth|last|next|previous|latest|newest|one|song|track|video|other one|same|different)\b.*|.*\b(?:spotify|apple music|youtube|then|video|game)\b.*"#)
    private static let further = Rule(#"\band (?:then |also |please )*(?:turn|open|close|go|click|set|dim|lower|raise|mute|tell|show|search|find|write|type|send|start|stop|pause|play|put|make|skip|scroll|switch|lock|remind|shuffle|wake|shut|read|add|call|look|let|give|take)\b"#)
    private static let loose = Rule(#"\b(?:and|on|in|at|from|of|through|with|to|by)\b"#)
    private static let anything = Rule("(?:a |some )?(?:random |good |nice )*\(kind)")
    private static let ordinal = Rule(#"(?:this|that|first|second|third|fourth|fifth|last|next|previous|other|same|new|youtube|video|current|whole|entire|\d+)(?: .+)?"#)

    private static let rnb = Rule(#"\b(?:r (?:n )?b|rnb)\b"#)

    private static let elsewhere = Rule(#"\b(?:that|which|from|on the|youtube|then)\b"#)
    private static let musical = Rule("\\b\(kind)\\b")
    private static let theMusic = Rule("the \(kind)")
    private static let more = Rule(#"\band\b"#)
    private static let said = Rule("\\b\(kind)$|^by ")
    private static let byWhom = Rule("(?:(?:a |the )?(?:music|songs?|tracks?|tunes|stuff|something|anything) )?(?:by|from) (.+)")
    private static let called = Rule("(?:the )?(song|track|album|artist) (?:called |named )?(.+?)(?: by (.+))?")
    private static let record = Rule("(?:(?:the|a|an) )?(.+?) (playlist|album)(?: by (.+))?")
    private static let songBy = Rule("(.+) by (.+)")
    private static let onlyKind = Rule(kind)

    /// "Play the song at seven": when, and not which.
    private static let hour = Rule(#"^(?:at|in) (?:\d+|an?|half an|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|noon|midnight)\b(?: (?:o'?clock|am|pm|a m|p m|hours?|minutes?|seconds?|thirty|tonight|tomorrow))*$"#)
    // Use the same pairs as Reflexes.unquotePlayer. Apostrophes within a
    // word are excluded by songQuotes, so “Don't Stand by Me” stays intact.
    private static let titlePairs: Set<String> = ["\"\"", "''", "“”", "‘’", "„“", "‚‘", "«»", "‹›", "「」", "『』", "｢｣", "《》", "〈〉", "〝〞", "〝〟", "＂＂", "``"]
    func asked(_ said: String, _ text: String) -> [String: String]? {
        guard let lead = said.split(separator: " ").first, Self.first.contains(String(lead)), said.count < 120 else { return nil }
        let command = Reflexes.unquotePlayer(text)
        // Parse the surrounding grammar with each quoted name as one word.
        // Neither “by” nor “on Spotify” inside that word is metadata.
        let marks = Reflexes.songQuotes.all(command)
        guard marks.count.isMultiple(of: 2) else { return nil }
        var masked = command, names = [String: String]()
        for i in stride(from: marks.count, to: 0, by: -2) {
            let left = marks[i - 2], right = marks[i - 1]
            guard let a = left[0], let b = right[0], Self.titlePairs.contains(a + b) else { return nil }
            let name = String(command[left.range.upperBound..<right.range.lowerBound]).flat
            let token = "quotedname\(i)"
            guard !name.isEmpty, !said.contains(token) else { return nil }
            names[token] = name
            masked.replaceSubrange(left.range.lowerBound..<right.range.upperBound, with: token)
        }
        let request = masked == text ? said : Reflexes.plain(masked)
        if Self.here.all(Words.joined(masked)).count > Self.here.all(request).count { return nil }
        let quoted = !names.isEmpty
        let found = quoted ? (Self.wish(request, quoted: true) ?? Self.simple(Reflexes.plain(command))) : (Self.simple(request) ?? Self.wish(request))
        guard let s = found, !Self.hour.has(s["what"] ?? "") else { return nil }
        if s["what"] == nil, s["act"] == "play" || s["act"] == "resume", quoted { return nil }
        var out = s
        for k in ["what", "by"] {
            guard let w = s[k], !w.isEmpty else { continue }
            if let name = names[w] {
                if k == "what", s["on"] == nil, Words.joined(name) == "music" { return nil }
                out[k] = name
            } else {
                guard !names.keys.contains(where: { w.contains($0) }) else { return nil }
                out[k] = Self.rnb.replace(Words.original(w, in: text), "R&B")
            }
        }
        out["do"] = "music"
        return out
    }

    private static func place(_ m: Rule.Match) -> [String: String] {
        for g in m.groups.dropFirst() { if let g, ["spotify", "apple music", "music app"].contains(g) { return ["on": g == "spotify" ? "spotify" : "music"] } }
        return [:]
    }
    /// What the match caught apart from the app.
    private static func rest(_ m: Rule.Match) -> [String] { m.groups.dropFirst().compactMap { $0 }.filter { !["spotify", "apple music", "music app"].contains($0) } }
    private static func step(_ m: Rule.Match, _ act: String, _ to: String? = nil) -> [String: String] {
        var s = place(m); s["act"] = act; s["to"] = to
        return s
    }

    /// Everything but looking for music.
    private static func simple(_ t: String) -> [String: String]? {
        if let m = nows.full(t) { return step(m, "now") }
        if let m = likes.full(t) { return step(m, "like") }
        if let m = unlikes.full(t) { return step(m, "unlike") }
        if let m = shuffles.full(t) { return step(m, "shuffle", ["off", "disable"].contains(rest(m).first ?? "") ? "off" : "on") }
        if let m = repeats.full(t) { return step(m, "repeat", ["on": "all", "all": "all", "one": "one", "song": "one", "track": "one", "playlist": "all", "album": "all", "off": "off"][rest(m).first ?? ""] ?? "all") }
        if let m = louder.full(t) { return step(m, "volume", ["down", "quieter"].contains(rest(m).first ?? "") ? "down" : "up") }
        if let m = level.full(t), let l = rest(m).first { return Reflexes.number(l).map { step(m, "volume", String($0)) } }
        if let m = goes.full(t), let w = rest(m).first {
            return step(m, ["pause": "pause", "stop": "pause", "next": "next", "skip": "next", "previous": "previous", "last": "previous"][w] ?? "resume")
        }
        return nil
    }

    /// What they want to hear. Nothing unless it is certain that this is about music.
    static func wish(_ t: String, quoted: Bool = false) -> [String: String]? {
        let t = t.hasSuffix(" in the background") ? String(t.dropLast(18)) : t
        guard t.split(separator: " ").count <= 14, !further.has(t) else { return nil }
        if let m = all.full(t) { var s = step(m, "play"); s["kind"] = "all"; return s }
        if let m = list.full(t) {
            let name = m[3] ?? m[7] ?? ""
            guard !name.isEmpty, name.split(separator: " ").count <= 6, ordinal.full(name) == nil, pointed.full(name) == nil, !elsewhere.has(name) else { return nil }
            var s = step(m, "play"); s["what"] = name; s["kind"] = "playlist"
            if m[2] ?? m[6] != nil { s["mine"] = "yes" }
            if t.hasPrefix("shuffle") { s["shuffle"] = "yes" }
            return s
        }
        guard let m = ask.full(t), var what = m[2] ?? m[3] ?? m[5] else { return nil }
        var s = ["act": "play"]
        if let player = m[1] ?? m[4] ?? m[6] { s["on"] = player == "spotify" ? "spotify" : "music" }
        let named = s["on"] != nil, last = what.split(separator: " ").last.map(String.init) ?? ""
        if !quoted, ["the", "a", "an", "some", "by", "and", "my", "to", "of", "um", "uh", "for", "called"].contains(last) { return nil }        // the rest is still to come
        if !quoted, anything.full(what) != nil { return what == "music" && !named ? nil : s }          // "play music" is the key on the keyboard: whatever was on goes on
        let rough = quoted ? nil : some.find(what), bare = rough.map { String(what[$0.range.upperBound...]) } ?? what
        if bare.isEmpty { return nil }
        if named {
            if !quoted, pointed.full(what) != nil || game.has(what) && !musical.has(what) { return nil }
        } else if !quoted {
            let free = rough != nil && !loose.has(bare) && t.hasPrefix("play")          // "put on some coffee" is about something else, "play some coffee" is not
            guard !not.has(what), !game.has(what) || musical.has(what), theMusic.full(what) == nil, sure.full(what) != nil || sure.full(bare) != nil || free else { return nil }
            if more.has(bare), sort.start(bare) != nil, sort.full(bare) == nil { return nil }           // "some jazz and ...": more than a name
        }
        let calm = rough != nil && what.hasPrefix("something") && !said.has(bare)
        what = bare + (calm ? " music" : "")
        if !quoted, let m = byWhom.full(what), let who = m[1] { s["what"] = who; s["kind"] = "artist"; return s }
        if let m = called.full(what), let name = m[2], !name.hasPrefix("by ") {
            if Reflexes.number(name) != nil, m[3] == nil { return nil }          // "track 3" is one of a list on the screen
            s["what"] = name; s["kind"] = m[1] == "track" ? "song" : m[1]; s["by"] = m[3]; return s
        }
        if let m = record.full(what), let name = m[1] { s["what"] = name; s["kind"] = m[2]; s["by"] = m[3]; return s }
        if let m = songBy.full(what), let name = m[1], let who = m[2] { s["what"] = name; s["by"] = who; if onlyKind.full(name) != nil { s["what"] = who; s["by"] = nil; s["kind"] = "artist" }; return s }
        if rough != nil || sort.full(what) != nil { s["kind"] = "some" }
        s["what"] = what
        return s
    }

    // MARK: what is asked first, and told

    static func address(_ app: MusicApp, _ words: String, region: String = Locale.current.region?.identifier ?? "US") -> String {
        var ok = CharacterSet.alphanumerics; ok.formIntersection(CharacterSet(charactersIn: Unicode.Scalar(0)...Unicode.Scalar(127)))
        let q = words.addingPercentEncoding(withAllowedCharacters: ok) ?? ""
        let land = region.count == 2 ? region.lowercased() : "us"
        return app == .spotify ? "spotify:search:" + q : "music://music.apple.com/\(land)/search?term=" + q
    }
    private static func words(_ step: Step) -> (what: String, by: String) { (String((step.string("what") ?? "").flat.prefix(120)), String((step.string("by") ?? "").flat.prefix(80))) }

    /// A search tells Apple or Spotify what is searched for.
    func question(_ step: Step, spoken: String) -> String? {
        let w = Self.words(step), all = (w.what + " " + w.by).flat
        guard (step.string("act") ?? "play") == "play", !all.isEmpty else { return nil }
        let new = Set(Words.clean(all)).subtracting(Words.clean(spoken))
        let url = "https://music.apple.com/search?term=" + (all.addingPercentEncoding(withAllowedCharacters: .alphanumerics) ?? "")
        guard new.count > 4 || !Gate.carries(url, spoken: spoken).isEmpty else { return nil }
        return "Look for “\(all)” in \(MusicApp(named: step.string("on") ?? "")?.rawValue ?? "Music or Spotify")"
    }

    func told(_ step: Step) -> String {
        let w = Self.words(step), to = step.string("to") ?? "", place = MusicApp(named: step.string("on") ?? "").map { " in \($0.rawValue)" } ?? ""
        switch step.string("act") ?? "play" {
        case "now": return "Looked up the song"
        case "like": return "Liked the song"
        case "unlike": return "Took the like back"
        case "volume": return "Music volume \(to)" + place
        case "shuffle", "repeat": return "\((step.string("act") ?? "").capital) \(to)" + place
        case "pause": return "Paused" + place
        case "resume": return "Played on" + place
        case "next", "previous": return "\((step.string("act") ?? "").capital) song" + place
        default: return w.what.isEmpty ? "Played music" + place : "Looked for “\(w.what.cut(48))”" + place
        }
    }

    /// Why a script broke off. What it printed is for no one to hear.
    static func why(_ err: String, _ app: MusicApp) -> String {
        if err.contains("-1743") { return "macOS did not let me. Allow TerpPilot to control \(app.rawValue) in System Settings, Privacy & Security, Automation" }
        if err.contains("-1712") { return "\(app.rawValue) did not answer in time" }
        return "\(app.rawValue) did not take that"
    }

    // MARK: the library

    struct Track: Equatable { var place: Int, id: String, name: String, artist: String, album: String, genre: String, disc: Int, number: Int }
    struct Library { var lists: [(id: String, name: String)] = [], tracks: [Track] = [] }
    enum Pick: Equatable { case list(String, String), song(Track), album([Track]), artist(String, [Track]), genre(String, [Track]) }
    static let mix = "Terp Mix"

    /// The columns that the script gives. Nothing if they don't fit together, for instance because the library changed in between.
    static func library(_ out: String) -> Library? {
        let c = out.trimmingCharacters(in: .newlines).components(separatedBy: "\u{1D}")
        guard c.count == 10 else { return nil }
        func column(_ x: String) -> [String] { x.isEmpty ? [] : x.components(separatedBy: "\u{1E}").map { $0 == "missing value" ? "" : $0 } }
        let ids = column(c[1]), names = column(c[2]), t: [[String]] = c[3...].map { column($0) }, many = t[0].count
        guard ids.count == names.count, t.allSatisfy({ $0.count == many }) else { return nil }
        var lists: [(id: String, name: String)] = [], tracks: [Track] = []
        for (id, name) in zip(ids, names) where id != c[0] && name != mix && !name.isEmpty { lists.append((id: id, name: name)) }
        for i in 0..<many { tracks.append(Track(place: i + 1, id: t[0][i], name: t[1][i], artist: t[2][i], album: t[3][i], genre: t[4][i], disc: Int(t[5][i]) ?? 0, number: Int(t[6][i]) ?? 0)) }
        return Library(lists: lists, tracks: tracks)
    }

    private static let spellings: [(Rule, String)] = [(#"\br (?:n )?b\b|\brnb\b"#, "r and b"), (#"\blo fi\b"#, "lofi"), (#"\b([kj]) pop\b"#, "$1pop"), (#"\bhiphop\b"#, "hip hop")].map { (Rule($0.0), $0.1) }
    /// A name as it sounds: without accents, signs and "the".
    static func key(_ name: String) -> String {
        var s = "", gap = false
        for u in name.folding(options: [.caseInsensitive, .diacriticInsensitive, .widthInsensitive], locale: nil).lowercased().unicodeScalars {
            if u == "'" || u == "’" || u == "." { continue }
            if u == "&" || u == "+" { s += s.isEmpty ? "and" : " and"; gap = true; continue }
            if CharacterSet.alphanumerics.contains(u) { if gap, !s.isEmpty { s += " " }; gap = false; s.unicodeScalars.append(u) } else { gap = true }
        }
        if s.hasPrefix("the ") { s.removeFirst(4) }
        if s.contains("pop") || s.contains("fi") || s.contains("hiph") || s.contains("b") && s.contains("r") { for (r, w) in spellings { s = r.replace(s, w) } }
        return s
    }
    private static let extra = Rule(#"\s*(?:[(\[].*|\s-\s.*)$"#), trailing = Rule(" (?:music|songs?|tunes?|tracks?|beats)$")
    private static func holds(_ name: String, _ q: String) -> Bool { !q.isEmpty && (" " + name + " ").contains(" " + q + " ") }
    private static func near(_ name: String, _ q: String) -> Bool { min(name.count, q.count) > 4 && abs(name.count - q.count) < 4 && name.first == q.first && alike(name, q) >= 0.86 }

    /// What of the library was meant, the surest first.
    static func pick(_ what: String, kind: String, by: String, in lib: Library) -> Pick? {
        let whole = key(what), q = trailing.replace(whole, ""), who = key(by)
        guard !q.isEmpty else { return nil }
        var seen: [String: String] = [:]
        func k(_ s: String) -> String { if let v = seen[s] { return v }; let v = key(s); seen[s] = v; return v }          // artists and albums come again and again

        func list(_ loose: Bool) -> Pick? {
            let n = lib.lists.map { (l: $0, k: k($0.name)) }
            let ways: Set<String> = [q + " playlist", q + " mix", q + " music", q + " songs"]
            var hit = n.first { $0.k == whole || $0.k == q }
            if hit == nil { hit = n.first { ways.contains($0.k) } }
            if hit == nil, loose { hit = n.filter { holds($0.k, q) }.min { $0.k.count < $1.k.count } }
            if hit == nil, loose { hit = n.first { near($0.k, q) } }
            return hit.map { Pick.list($0.l.id, $0.l.name) }
        }
        func artist(_ q: String, _ loose: Bool) -> [Track] {
            let same = lib.tracks.filter { k($0.artist) == q }
            if !same.isEmpty || !loose { return same.isEmpty ? [] : lib.tracks.filter { holds(k($0.artist), q) } }          // with those that others sing along
            let part = lib.tracks.filter { holds(k($0.artist), q) }
            return part.isEmpty ? lib.tracks.filter { near(k($0.artist), q) } : part
        }
        func singer(_ loose: Bool) -> Pick? { let t = artist(q, loose); return t.first.map { .artist(k($0.artist) == q || t.count == 1 ? $0.artist : what, t) } }
        let own = who.isEmpty ? lib.tracks : artist(who, true)
        func best(_ loose: Bool, _ name: (Track) -> String) -> Track? {
            if let t = own.first(where: { k(name($0)) == whole }) { return t }
            if let t = own.first(where: { k(extra.replace(name($0), "")) == whole }) { return t }
            if !loose { return nil }
            if let t = own.first(where: { holds(k(name($0)), whole) }) { return t }
            return own.first { near(k(name($0)), whole) }
        }
        func song(_ loose: Bool) -> Pick? {
            best(loose) { $0.name }.map { Pick.song($0) }
        }
        func album(_ loose: Bool) -> Pick? {
            guard let h = best(loose, { $0.album }) else { return nil }
            let all: [Track] = own.filter { $0.album == h.album }
            return .album(all.sorted { (a: Track, b: Track) -> Bool in a.disc != b.disc ? a.disc < b.disc : a.number != b.number ? a.number < b.number : a.place < b.place })
        }
        func sort(_ loose: Bool) -> Pick? {
            let t = lib.tracks.filter { let g = k($0.genre); return g == q || loose && holds(g, q) }
            return t.isEmpty ? nil : .genre(what, t)
        }
        func firstOf(_ ways: [() -> Pick?]) -> Pick? { for w in ways { if let p = w() { return p } }; return nil }
        switch kind {
        case "playlist": return list(true)
        case "artist": return singer(true)
        case "song": return song(true)
        case "album": return album(true)
        case "some": return firstOf([{ list(false) }, { sort(true) }, { singer(false) }, { list(true) }, { singer(true) }])
        default:
            if !who.isEmpty { return song(true) ?? album(true) }
            return firstOf([{ list(false) }, { singer(false) }, { sort(false) }, { song(false) }, { album(false) }, { singer(true) }, { sort(true) }, { list(true) }, { album(true) }, { song(true) }])
        }
    }

    // MARK: doing it

    struct Now: Equatable { var state: String, name = "", artist = "", album = ""; var plays: Bool { state == "playing" } }
    static func now(_ out: String) -> Now {
        let p = out.trimmingCharacters(in: .newlines).components(separatedBy: "\u{1F}").map { $0 == "missing value" ? "" : $0.flat.cut(100) }
        return Now(state: p[0], name: p.count > 1 ? p[1] : "", artist: p.count > 2 ? p[2] : "", album: p.count > 3 ? p[3] : "")
    }

    func serve(_ step: Step, _ m: Moment) throws -> String {
        if m.practice { throw Trouble("music is not available here") }
        #if canImport(AppKit)
        return try serve(step, m, MusicMac.box(m.stopped))
        #else
        throw Trouble("that only works on a Mac")
        #endif
    }

    func serve(_ step: Step, _ m: Moment, _ box: MusicBox) throws -> String {
        let act = step.string("act") ?? "play", named = try step.string("on").flatMap { (n: String) throws -> MusicApp? in
            if n.flat.isEmpty { return nil }
            guard let a = MusicApp(named: n.flat) else { throw Trouble("I only know Music and Spotify") }
            return a
        }
        if let a = named, m.isPrivate(a.rawValue) { throw Trouble("you keep \(a.rawValue) private") }
        let open = MusicApp.allCases.filter { box.running($0) && !m.isPrivate($0.rawValue) }
        func state(_ a: MusicApp) throws -> Now { try m.check(); return Self.now(try box.script(a, MusicScripts.now(a), [])) }

        // The one that is named, else the one that plays, else the one that runs.
        var app = named ?? (open.count == 1 ? open[0] : .music), at: Now?
        if named == nil, open.count > 1 {
            for a in open { let n = try state(a); if n.plays { app = a; at = n; break }; if at == nil || at?.state == "stopped", n.state == "paused" { app = a; at = n } }
        }
        if act == "play" { return try play(step, app, named: named != nil, m, box, state) }

        let runs = open.contains(app)
        if act == "now" || act == "like" || act == "unlike" {
            let n = try at ?? (runs ? state(app) : Now(state: "off"))
            if !n.plays, named == nil, m.screen?.isBrowser == true { throw Pass() }           // more likely the song of the page
            if act == "now" { return Self.says(n, app, named: named != nil) }
            guard n.state == "playing" || n.state == "paused" else { throw Trouble("no song is on in \(named?.rawValue ?? "Music or Spotify")") }
            if app == .spotify { throw Trouble("Spotify lets no other app like a song. Press the plus beside its name in Spotify") }
            let on = act == "like", song = n.name.isEmpty ? "The song" : n.name
            if n.name.isEmpty { throw Trouble("Music does not tell other apps which song this is. That happens with songs that are not in your library") }
            let r = try change(app, "like", on ? "on" : "off", m, box)
            guard r.is == (on ? "true" : "false") else { throw Trouble("Music did not take it") }
            if r.was == r.is { return "\(song) \(on ? "was a favorite already" : "was no favorite")." }
            m.keep {
                guard Self.now(try box.script(app, MusicScripts.now(app), [])).name == n.name else { throw Trouble("another song is on by now") }
                _ = try box.script(app, MusicScripts.control(app), ["like", on ? "off" : "on"])
            }
            return on ? "\(song) is a favorite now." : "\(song) is no favorite any more."
        }
        guard runs || act == "resume" else { throw Trouble("\(named?.rawValue ?? "neither Music nor Spotify") is not open".replacingOccurrences(of: "neither Music nor Spotify is not", with: "neither Music nor Spotify is")) }
        let to = (step.string("to") ?? "").lowercased()
        switch act {
        case "resume": return try goOn(app, m, box, state)
        case "pause":
            guard try state(app).plays else { return "\(app.rawValue) is not playing." }
            _ = try box.script(app, MusicScripts.control(app), ["pause", ""])
            guard try until(m, box, { try !state(app).plays }) else { throw Trouble("\(app.rawValue) did not stop") }
            m.keep { _ = try box.script(app, MusicScripts.control(app), ["play", ""]) }
            return "Paused \(app.rawValue)."
        case "next", "previous":
            let old = try state(app)
            _ = try box.script(app, MusicScripts.control(app), [act, ""])
            var n = old
            _ = try until(m, box) { n = try state(app); return n.name != old.name }
            return n.name.isEmpty || n.name == old.name ? "" : Self.says(n, app, named: false)
        case "volume":
            var want = Int(to)
            if want == nil {
                guard ["up", "down"].contains(to) else { throw Trouble("I don't know how loud") }
                guard let now = Int(try change(app, "volume", "get", m, box).is) else { throw Trouble("\(app.rawValue) does not say how loud it is") }
                want = now + (to == "up" ? 15 : -15)
            }
            let aim = min(100, max(0, want ?? 50)), r = try change(app, "volume", String(aim), m, box)
            guard let got = Int(r.is), abs(got - aim) <= 2 else { throw Trouble("\(app.rawValue) did not change its volume") }       // Spotify is often one off
            if r.was != r.is { m.keep { _ = try box.script(app, MusicScripts.control(app), ["volume", r.was]) } }
            return "\(app.rawValue) is at \(aim) percent."
        case "shuffle", "repeat":
            guard ["on", "off"].contains(to) || act == "repeat" && ["one", "all"].contains(to) else { throw Trouble("I don't know if on or off is meant") }
            if app == .spotify, to == "one" { throw Trouble("Spotify lets other apps repeat the list, but not one song. Press its repeat button twice for that") }
            let value = act == "repeat" && to == "on" ? "all" : to, r = try change(app, act, value, m, box)
            guard r.is == (act == "repeat" ? value : value == "on" ? "true" : "false") else { throw Trouble("\(app.rawValue) did not change \(act)") }
            if r.was != r.is { m.keep { _ = try box.script(app, MusicScripts.control(app), [act, act == "repeat" ? r.was : r.was == "true" ? "on" : "off"]) } }
            return value == "one" ? "\(app.rawValue) repeats this song." : "\(act.capital) is \(value == "off" ? "off" : "on") in \(app.rawValue)."
        default: throw Trouble("I don't know how to do \(act.cut(40).json) with music")
        }
    }

    static func says(_ n: Now, _ app: MusicApp, named: Bool) -> String {
        switch n.state {
        case "off": return named ? "\(app.rawValue) is not open." : "Neither Music nor Spotify is playing anything."
        case "playing", "paused":
            if n.name.isEmpty { return "\(app.rawValue) is \(n.plays ? "playing" : "paused"), but it does not tell other apps which song it is." }
            let song = n.name + (n.artist.isEmpty ? "" : " by \(n.artist)")
            return n.plays ? "This is \(song)" + (n.album.isEmpty || Self.key(n.album) == Self.key(n.name) ? "." : ", from \(n.album).") : "Nothing is playing. \(app.rawValue) is paused at \(song)."
        default: return "\(app.rawValue) is not playing anything."
        }
    }

    private func change(_ app: MusicApp, _ act: String, _ to: String, _ m: Moment, _ box: MusicBox) throws -> (was: String, is: String) {
        try m.check()
        let p = try box.script(app, MusicScripts.control(app), [act, to]).trimmingCharacters(in: .newlines).components(separatedBy: "\u{1F}")
        guard p.count == 2 else { throw Trouble("\(app.rawValue) is not open") }
        return (p[0], p[1])
    }
    private func until(_ m: Moment, _ box: MusicBox, tries: Int = 12, _ test: () throws -> Bool) throws -> Bool {
        for _ in 0..<tries { try m.check(); if try test() { return true }; box.wait(0.25) }
        return false
    }
    private func wake(_ app: MusicApp, _ m: Moment, _ box: MusicBox) throws {
        if box.running(app) { return }
        guard box.installed(app) else { throw Trouble("\(app.rawValue) is not on this Mac") }
        try box.open(app, nil)
        guard try until(m, box, tries: 40, { box.running(app) }) else { throw Trouble("\(app.rawValue) did not start") }
        box.wait(1.5)           // it is there before it listens
    }
    /// What was on goes on.
    private func goOn(_ app: MusicApp, _ m: Moment, _ box: MusicBox, _ state: (MusicApp) throws -> Now) throws -> String {
        if m.isPrivate(app.rawValue) { throw Trouble("you keep \(app.rawValue) private") }
        try wake(app, m, box)
        if try state(app).plays { return "\(app.rawValue) is playing already." }
        _ = try box.script(app, MusicScripts.control(app), ["play", ""])
        var n = Now(state: "")
        guard try until(m, box, { n = try state(app); return n.plays }) else { throw Trouble("\(app.rawValue) has nothing to go on with. Say what you want to hear") }
        m.keep { _ = try box.script(app, MusicScripts.control(app), ["pause", ""]) }
        return n.name.isEmpty ? "\(app.rawValue) is playing." : Self.says(n, app, named: false)
    }

    private func look(_ app: MusicApp, _ words: String, _ m: Moment, _ box: MusicBox) throws {
        guard box.installed(app) else { throw Trouble("\(app.rawValue) is not on this Mac") }
        try m.check()
        try box.open(app, Self.address(app, words))
    }

    private func play(_ step: Step, _ app: MusicApp, named: Bool, _ m: Moment, _ box: MusicBox, _ state: (MusicApp) throws -> Now) throws -> String {
        let (what, by) = Self.words(step), kind = step.string("kind") ?? "", mine = step.bool("mine") || step.string("mine") == "yes"
        let title = what + (by.isEmpty ? "" : " by \(by)"), words = (what + " " + by).flat
        if app == .spotify {
            if kind == "all" { throw Trouble("Spotify lets no other app start your library. Press play in it") }
            if what.isEmpty { return try goOn(app, m, box, state) }
            try look(app, words + (kind == "playlist" ? " playlist" : ""), m, box)
            return "I opened the search for \(title) in Spotify. It lets no other app start what it finds, so press play on the one you want."
        }
        if m.isPrivate(app.rawValue) { throw Trouble("you keep Music private") }
        try wake(app, m, box)
        if what.isEmpty, kind != "all" {
            if try state(app).plays { return "Music is playing already." }
            if try state(app).state == "paused" { return try goOn(app, m, box, state) }
        }
        try m.check()
        guard let lib = Self.library(try box.script(.music, MusicScripts.library, [])) else { throw Trouble("your library in Music could not be read. Try it once more") }
        let any = what.isEmpty
        guard let hit = any ? (lib.tracks.isEmpty ? nil : .genre("your library", lib.tracks)) : Self.pick(what, kind: kind, by: by, in: lib) else {
            if any { throw Trouble("your library in Music is empty") }
            if kind == "playlist", mine { throw Trouble("there is no playlist called \(what) in Music") }
            try look(.music, words, m, box)
            return "\(title.capital) is not in your library, so I opened the search for it in Music. Press play on the one you want."
        }

        var shuffled: String?
        if step.bool("shuffle") || step.string("shuffle") == "yes", case .list = hit {
            let r = try change(.music, "shuffle", "on", m, box)
            if r.was == "false" { shuffled = "off" }
        }
        var args: [String], songs: [Track] = [], line: String
        func several(_ t: [Track]) -> [String] { songs = t; return ["mix", m.store.load("music", Kept()).mix ?? "none"] + t.flatMap { [String($0.place), $0.id] } }
        switch hit {
        case .list(let id, let name): args = ["list", id]; line = "Playing your playlist \(name.flat.cut(60))."
        case .song(let t): songs = [t]; args = ["track", t.id]; line = "Playing \(t.name.flat.cut(80))" + (t.artist.isEmpty ? "." : " by \(t.artist.flat.cut(60)).")
        case .album(let t): args = several(Array(t.prefix(60))); line = "Playing the album \((t.first?.album ?? what).flat.cut(80))."
        case .artist(let who, let t): args = several(Array(t.shuffled().prefix(40))); line = "Playing \(who.flat.cut(60)) from your library."
        case .genre(let g, let t): args = several(Array(t.shuffled().prefix(40))); line = any ? "Playing songs from your library." : "Playing \(g) from your library."
        }
        try m.check()
        let before = try state(.music), others: Bool = try box.running(.spotify) && !m.isPrivate("Spotify") && state(.spotify).plays
        let made = try box.script(.music, MusicScripts.play, args).flat
        if args[0] == "mix", !made.isEmpty { m.store.save("music", Kept(mix: made)) }
        m.keep {
            _ = try box.script(.music, MusicScripts.control(.music), ["pause", ""])
            if let shuffled { _ = try box.script(.music, MusicScripts.control(.music), ["shuffle", shuffled]) }
            if others, box.running(.spotify) { _ = try box.script(.spotify, MusicScripts.control(.spotify), ["play", ""]) }
        }
        // What was on before still shows for a moment, so a song counts once it is one of these. For a playlist nobody knows them.
        let names = Set(songs.map(\.name.flat).map { $0.cut(100) })
        var n = Now(state: "")
        let right = try until(m, box) { n = try state(.music); return n.plays && (names.isEmpty ? n.name != before.name || !before.plays : names.contains(n.name)) }
        guard right || n.plays && (n.name.isEmpty || names.isEmpty) else { throw Trouble(n.plays ? "Music went on with something else" : "Music found it but does not play it") }
        if others { _ = try? box.script(.spotify, MusicScripts.control(.spotify), ["pause", ""]) }           // two songs at once are none
        return line
    }

    /// Only the ID of the list that it made itself.
    struct Kept: Codable { var mix: String? }
}
