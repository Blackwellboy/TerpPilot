import Foundation

/// What Terp keeps about the user, where any of it goes, and how it goes away again. In words for people: docs/PRIVACY.md.
struct PrivacyKnack: Knack {
    let acts: Set<String> = ["privacy"]
    let guide = """
    {"do":"privacy","act":"have"}   what TerpPilot keeps about the user, or "act":"where" for what leaves this Mac. "act":"forget","for":"10 minutes" (or "today", "last") takes that out of the history. "wipe" deletes everything it keeps about them
    """

    // MARK: how it is said

    private static let yours = "(?:on|about|of|from) (?:me|us)"
    private static let some = Rule(#"\b(?:forget|delete|erase|wipe|clear|remove|leaves?|go|goes|send|have|know|keep|kept|store|stored|saved?)\b"#)
    private static let all = Rule("(?:delete|erase|wipe|forget|clear|remove) (?:(?:everything|all|all of it|all (?:of )?the (?:data|stuff)|anything|whatever)(?: that)? (?:you(?:'ve| have| ever)? ?(?:know|got|saved|kept|stored|remember|collected|recorded)?(?: \(yours))|about me)|(?:all )?(?:of )?(?:your|the) (?:whole |entire )?(?:memory|logs?|data|history) \(yours))")
    private static let done = #"(?:i|we|you)(?: have|'ve)? (?:just )?(?:said|did|heard|asked|talked about)(?: and did)?"#
    private static let span = Rule("forget (?:about )?(?:(?:everything|all|what|whatever|anything)(?: that)? (?:\(done) )?(?:(?:in|from|for|during|of|since) )?)?(?:(?:the )?(?:last|past) (.{2,24})|(today))")
    private static let last = Rule("forget (?:about )?(?:what (?:i|we|you)(?: have|'ve)? just (?:said|did|heard|asked|told you|asked you|talked about)|(?:the )?last thing (?:that )?(?:i|we) (?:said|did|asked|asked you|told you)|(?:the|my) last (?:request|question))")
    private static let have = Rule("(?:tell me |show me )?what(?: all)? (?:do|did|have) you (?:have|know|got|keep|kept|store|stored|save|saved|written down)(?: (?:stored|saved|written down))? \(yours)|what data (?:do|have) you (?:have|got|keep|store) \(yours)")
    private static let mac = "(?:this|my|the) (?:mac|computer|macbook|machine)"
    private static let `where` = Rule("what(?: data)? (?:leaves|goes out of|gets sent from|do you send (?:out of|off|from)) \(mac)|does (?:anything|any data|my data) leave \(mac)|where does my (?:data|voice) go|what data do you send(?: out)?|what do you send out")
    private static let length = Rule(#"(?:(.+?) )?(minute|hour|day|week)s?"#)

    private static let units: [String: Double] = ["minute": 60, "hour": 3600, "day": 86400, "week": 604_800]
    /// "10 minutes", "half an hour", "hour": in seconds.
    static func seconds(_ words: String) -> Double? {
        guard let m = length.full(words), let unit = units[m[2] ?? ""] else { return nil }
        let n = m[1] ?? "one", few: [String: Double] = ["a": 1, "an": 1, "half an": 0.5, "couple of": 2, "couple": 2, "few": 5]
        guard let many = few[n] ?? Double(n) ?? Reflexes.number(n).map(Double.init), many > 0, many <= 1000 else { return nil }
        return many * unit
    }
    func asked(_ said: String, _ text: String) -> [String: String]? {
        guard said.count < 90, Self.some.has(said) else { return nil }
        if Self.all.full(said) != nil { return ["do": "privacy", "act": "wipe"] }
        if Self.last.full(said) != nil { return ["do": "privacy", "act": "forget", "for": "last"] }
        if let m = Self.span.full(said), let what = m.first, what == "today" || Self.seconds(what) != nil { return ["do": "privacy", "act": "forget", "for": what] }
        if Self.have.full(said) != nil { return ["do": "privacy", "act": "have"] }
        return Self.where.full(said) != nil ? ["do": "privacy", "act": "where"] : nil
    }

    // MARK: what is asked first

    /// Whether the user said it themselves. A brain can't claim that.
    func ready(_ step: Step, _ m: Moment, heard: Bool) throws -> Step { var raw = step.raw; raw["heard"] = heard ? "yes" : nil; return Step(raw) }
    func question(_ step: Step, spoken: String) -> String? {
        switch step.string("act") ?? "" {
        case "wipe": Self.warning
        case "forget" where step.string("heard") != "yes": "Take \(Self.named(step.string("for") ?? "")) out of the history. It can't be undone"
        default: nil
        }
    }
    static let warning = "Delete everything I keep about you on this Mac: the history, what helpers found, what I was told to remember, lists, notes, snippets, timers, alarms, plans, routines, window layouts, your town, the warning before meetings, which shortcuts run unasked, where sorted downloads were, the log of other programs, MCP server settings and warnings about unconfirmed Create requests. Check those requests on the site before trying again. It can't be undone. Your other settings, custom dictation words, local skill files, the list of what is private and the keys in the Keychain stay, and so do your own files, calendar, Notes and Reminders"
    private static func named(_ what: String) -> String { what == "last" ? "the last request" : what == "today" ? "today" : "the last \(what.flat.cut(30))" }

    func told(_ step: Step) -> String {
        switch step.string("act") ?? "" {
        case "wipe": "Deleted what I kept"
        case "forget": "Took something out of the history"
        case "have": "Looked at what I keep"
        default: "Told what leaves this Mac"
        }
    }

    // MARK: doing it

    func serve(_ step: Step, _ m: Moment) throws -> String {
        try m.check()
        switch step.string("act") ?? "" {
        case "have": return Self.kept(m.store)
        case "where": return Self.disclosure(m.store)
        case "forget": return try Self.forget((step.string("for") ?? "").lowercased().flat, m)
        case "wipe": return try Self.wipe(m)
        default: throw Trouble("it is have, where, forget or wipe")
        }
    }

    static func forget(_ what: String, _ m: Moment, now: Date = Date()) throws -> String {
        let all = m.store.load("history", [Record]())
        var gone: Set<UUID> = [], scope = Helpers.Removal.linked([])
        if what == "last" {
            // "Forget that" twice takes two away. The first "forget" is not what the second one means.
            for r in all {
                gone.insert(r.id)
                if own(r) { continue }
                // Only legacy records need the old timestamp window.
                scope = r.startedHelpers.map(Helpers.Removal.linked) ?? .since(r.at.addingTimeInterval(-2))
                break
            }
        } else {
            guard let from = what == "today" ? Calendar.current.startOfDay(for: now) : seconds(what).map({ now.addingTimeInterval(-$0) }) else { throw Trouble("say how far back, such as the last ten minutes") }
            scope = .since(from); gone = Set(all.filter { $0.at >= from.addingTimeInterval(-1) }.map(\.id))          // the file knows whole seconds only
        }
        try m.erase(scope) {
            let left = all.filter { !gone.contains($0.id) }
            guard m.store.save("history", left), m.store.load("history", [Record]()).count == left.count else { throw Trouble("the history could not be changed on this Mac. Is the disk full?") }
        }
        let n = all.filter { gone.contains($0.id) && !own($0) }.count
        let tail = " Notes, lists and timers from then are still there."
        if what == "last" { return n == 0 ? "The history is empty already." : "I forgot it." + tail }
        return n == 0 ? "There is nothing in the history from \(named(what))." : "I forgot \(n == 1 ? "one request" : "\(n) requests") from \(named(what)), and what helpers found for them." + tail
    }
    private static func own(_ r: Record) -> Bool { PrivacyKnack().asked(Reflexes.plain(r.goal), r.goal)?["act"] == "forget" }

    private static let stays: Set<String> = ["settings.json", "private.json"]
    /// Every file of Terp's own that is not a setting, so that one a later version adds is not missed.
    static func files(_ s: Store) throws -> [URL] {
        try FileManager.default.contentsOfDirectory(at: s.folder, includingPropertiesForKeys: nil).filter { ($0.pathExtension == "json" || $0.lastPathComponent == "agents.txt") && !stays.contains($0.lastPathComponent) }
    }
    static func wipe(_ m: Moment) throws -> String {
        try m.erase(.all) {
            for f in try files(m.store) { try? FileManager.default.removeItem(at: f) }
            let left = try files(m.store).map(\.lastPathComponent)
            guard left.isEmpty else { throw Trouble("these files could not be deleted: \(left.joined(separator: ", "))") }
        }
        return "It is all deleted. Only this request is in the history now. Your settings, the list of what is private and your keys are as they were."
    }

    // MARK: telling

    private static let things: [(file: String, key: String?, one: String, many: String)] = [
        ("history", nil, "request in the history", "requests in the history"), ("memory", nil, "thing to remember", "things to remember"), ("helpers", nil, "answer of a helper", "answers of helpers"),
        ("lists", "lists", "list", "lists"), ("pins", "pins", "note", "notes"), ("snippets", nil, "snippet", "snippets"), ("timers", nil, "timer", "timers"), ("agenda", "plans", "alarm or plan", "alarms and plans"),
        ("routines", nil, "routine", "routines"), ("layouts", "layouts", "window layout", "window layouts"), ("private", nil, "app or site to stay out of", "apps and sites to stay out of"),
    ]
    static func kept(_ s: Store) -> String {
        let have = things.compactMap { t -> String? in
            guard let d = try? Data(contentsOf: s.folder.appendingPathComponent(t.file + ".json")), let raw = try? JSONSerialization.jsonObject(with: d) else { return nil }
            let book = raw as? [String: Any], list: Any? = t.key == nil ? raw : book?[t.key ?? ""]
            let n = (list as? [Any])?.count ?? 0
            return n == 0 ? nil : "\(n) \(n == 1 ? t.one : t.many)"
        } + ((s.load("weather", WeatherKnack.Kept()).home).isEmpty ? [] : ["your town"])
        let where_ = " It is all on this Mac, in the folder TerpPilot in Application Support."
        return have.isEmpty ? "Only your settings." + where_ : "I keep " + (have.count == 1 ? have[0] : have.dropLast().joined(separator: ", ") + " and " + have[have.count - 1]) + "." + where_ + " To get rid of it, say “delete everything you have on me”."
    }

    /// What of the settings says where things go. The rest of that file is not looked at.
    struct Setup: Codable {
        var brain = "apple", serverAddress = "http://127.0.0.1:11434/v1", pictures = false, serverSees = false
        var speechServer: SpeechServerConfig? = nil
        var liveVoice: Bool? = nil
        var speaks: Bool? = nil  // Older settings default to speaking.
    }
    static func disclosure(_ store: Store) -> String {
        // A partial view of Preferences must never quarantine or rewrite the settings file.
        let file = store.folder.appendingPathComponent("settings.json")
        guard let data = try? Data(contentsOf: file),
              let setup = try? JSONDecoder().decode(Setup.self, from: data) else {
            return "I couldn't read the saved settings. Check your planner and voice choices in Settings."
        }
        return leaves(setup)
    }
    private static func spokenReplies(_ s: Setup) -> String {
        guard let server = s.speechServer, server.ttsEnabled else { return "" }
        let address = server.effectiveTTSAddress
        guard let url = try? SpeechServer.validatedVoiceURL(address) else {
            return " The reply server address isn't valid, so this Mac speaks my replies."
        }
        // This answer can itself be read aloud. Never quote the URL, the
        // voice or the model name, which can contain private information.
        let local = SpeechServer.loopback(url, raw: address)
        let name = url.host.map { " at \($0)" } ?? ""
        let destination = "the reply server\(name)" + (local ? " on this Mac" : "")
        if s.speaks == false {
            return " Automatic spoken replies are off. If you ask me to read a helper's answer aloud, I can still send its text to \(destination). That can include text from your windows."
        }
        return " To speak, I can send the text of replies, reminders and anything you ask me to read aloud to \(destination). This can include text from your windows. Approval prompts stay on this Mac."
    }
    static func leaves(_ s: Setup) -> String {
        let to = ["chatgpt": "OpenAI", "claude": "Anthropic", "anthropic": "Anthropic", "antigravity": "Google"][s.brain]
        let url = URL(string: s.serverAddress)
        let host = url?.host ?? "", here = url.map { SpeechServer.loopback($0, raw: s.serverAddress) } ?? false
        let speech: String
        if let server = s.speechServer, server.enabled {
            if let base = try? SpeechServer.validatedBaseURL(server.address, resolveHost: false), let name = base.host {
                speech = "You chose a speech server at \(name). It can receive your voice during calls, even for short commands. Listening for Hey Terp and for your answers to approval prompts stays on this Mac. "
            } else { speech = "The speech server address isn't valid. Check recognition in Settings. " }
        } else if LiveVoice.useLive(enabled: s.liveVoice == true, shortcut: false, dictating: false,
                                    customSpeech: s.speechServer?.ttsEnabled == true) {
            let output = s.speaks == false ? "Automatic spoken replies are off." : "OpenAI can also receive reply text to read aloud, including words from your windows."
            speech = "When a ChatGPT live mic call connects, OpenAI receives call audio. \(output) The Talk shortcut uses Apple recognition on this Mac. "
        } else { speech = "Apple turns your voice into text on this Mac. " }
        let brain: String
        let replies = spokenReplies(s)
        if s.brain == "apple" || s.brain == "server" && here {
            brain = replies.isEmpty && s.liveVoice != true ? "For planning, your requests and the text in your windows stay here on this Mac." : "I plan actions on this Mac."
        } else {
            let images = s.pictures && s.brain != "antigravity" && (s.brain != "server" || s.serverSees)
            let ahead = s.brain == "server" && WebBrain.isHome(s.serverAddress)
                ? " A server on your network without a key can receive the front window's text and selection as soon as listening starts." : ""
            brain = "For longer requests I send what you ask, the text of the window in front, the titles of the others, and your notes and timers\(images ? ", and pictures of windows when they are needed" : "") to \(to ?? (host.isEmpty ? "the server you chose" : "your server, \(host)"))." + ahead
        }
        return speech + brain + replies + " Helper tasks and attached window text go to your planner or the assistants you name, such as Claude, ChatGPT or Gemini. Comparing answers can share excerpts with the first named helper that answered. Weather uses Open-Meteo. Software checks use Homebrew and GitHub. My makers get nothing."
    }
}

extension PrivacyKnack.Setup {
    // As in Preferences, an unreadable field must not hide unrelated destinations.
    init(from decoder: Decoder) throws {
        self.init()
        let c = try decoder.container(keyedBy: CodingKeys.self)
        if let value = try? c.decode(String.self, forKey: .brain) { brain = value }
        if let value = try? c.decode(String.self, forKey: .serverAddress) { serverAddress = value }
        if let value = try? c.decode(Bool.self, forKey: .pictures) { pictures = value }
        if let value = try? c.decode(Bool.self, forKey: .serverSees) { serverSees = value }
        speechServer = try? c.decode(SpeechServerConfig.self, forKey: .speechServer)
        liveVoice = try? c.decode(Bool.self, forKey: .liveVoice)
        speaks = try? c.decode(Bool.self, forKey: .speaks)
    }
}
