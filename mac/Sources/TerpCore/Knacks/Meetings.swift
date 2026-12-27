import Foundation

/// One button or menu command of a call, as macOS lists it. `on`: pressed in, or ticked. Nothing if it does not say so.
struct CallButton: Equatable, Sendable {
    var id: Int, label: String, on: Bool? = nil, enabled = true, menu = false
}

/// A program, or a window of a browser, that may have a call in it. The real one is in MeetingsMac.swift. It only lists and presses, and decides nothing.
protocol CallPlace: AnyObject {
    var app: String { get }
    /// Is it the window in front?
    var front: Bool { get }
    /// Throws if it did not answer. No buttons means that there really are none.
    func look() throws -> [CallButton]
    func press(_ b: CallButton) throws
}

/// The user's video calls: "mute me", "camera off", "raise my hand" and "leave the call", whatever window is in front.
///
/// A button counts only when its whole name is one of those below. "Mute all" and "Mute Anna's microphone" are other buttons.
/// Only the call is muted, so Terp still hears "unmute me". "Mute" alone is the sound of the Mac, and not for here.
struct MeetingsKnack: Knack {
    let acts: Set<String> = ["meeting"]
    let guide = #"{"do":"meeting","act":"mute"}  the user in their video call (Zoom, Teams, Meet, Slack, Discord, FaceTime, Webex), whatever window is in front. act: mute, unmute, camera off, camera on, raise hand, lower hand, muted (are they?), seen (is the camera on?), leave. "app":"Zoom" only if they named it. If it fails, tell them why and do not press such a button yourself"#

    // MARK: the words

    private static let thecall = "(?:video ?)?(?:call|meeting|huddle|voice chat|voice channel)"
    private static let app = "(?:google |microsoft |cisco )?(zoom|teams|meet|discord|slack|face ?time|webex)"
    private static let within = "(?: (?:in|on|for|from) (?:my |the )?\(app)(?: \(thecall))?| (?:in|on|for) (?:the|this|my) \(thecall))?"
    private static let mic = "(?:mic|microphone)", lens = "(?:(?:my |the )?(?:camera|cam|webcam)|my video)"
    private static let asks: [(Rule, String)] = [
        ("mute (?:me|myself)|(?:put|set) (?:me|myself) on mute", "mute"),
        ("unmute (?:me|myself)|take me off mute", "unmute"),
        ("mute (?:my |the )?\(mic)|(?:turn|switch) (?:off my \(mic)|my \(mic) off)|\(mic) off", "mute"),
        ("unmute (?:my |the )?\(mic)|(?:turn|switch) (?:on my \(mic)|my \(mic) (?:back )?on)|\(mic) on", "unmute"),
        ("(?:turn |switch )?\(lens) off|(?:turn off|switch off|stop) \(lens)", "camera off"),
        ("(?:turn |switch )?\(lens) (?:back )?on|(?:turn on|switch on|start) \(lens)", "camera on"),
        ("(?:raise|put up) my hand|put my hand up", "raise hand"),
        ("(?:lower|put down|take down) my hand|(?:put|take) my hand down", "lower hand"),
        ("am i (?:muted|unmuted|on mute)|(?:is )?my \(mic) (?:muted|on|off)|can (?:they|everyone|everybody|anyone|anybody) hear me", "muted"),
        ("is \(lens) (?:on|off)|am i on camera|can (?:they|everyone|everybody|anyone|anybody) see me", "seen"),
    ].map { (Rule("(?:\($0.0))\(within)"), $0.1) }
    /// "Quit Zoom" closes the program, and "hang up" alone ends the talk with Terp. Both are not for here.
    private static let leaving = Rule("(?:leave|exit|quit|get out of|get me out of|drop out of) (?:(?:the|this|my) )?(?:\(app) )?\(thecall)|hang up (?:(?:the|this|my) )?\(app) \(thecall)|leave (zoom)")
    private static let hints = ["mute", "mic", "cam", "video", "hand", "leave", "exit", "quit", "out of", "hang up", "hear me", "see me"]

    func asked(_ said: String, _ text: String) -> [String: String]? {
        guard said.count <= 80, Self.hints.contains(where: said.contains) else { return nil }
        for (rule, act) in Self.asks + [(Self.leaving, "leave")] {
            guard let m = rule.full(said) else { continue }
            var step = ["do": "meeting", "act": act]
            if let a = m.first.flatMap(Meetings.named) { step["app"] = a }
            return step
        }
        return nil
    }

    // MARK: what it asks first

    private static let opens = #"(?=.*\b(?:on|start|enable|activate|open)\b).*"#
    /// What lets others hear or see the user needs their own words, or their yes. So does leaving.
    private static let own: [String: (Rule, String)] = [
        "unmute": (Rule(#"\bunmute|\boff mute|"# + opens + #"\b(?:mic|microphone)\b"#, .caseInsensitive), "Turn your microphone on in the call"),
        "camera on": (Rule(opens + #"\b(?:camera|cam|webcam|my video)\b"#, .caseInsensitive), "Turn your camera on in the call"),
        "leave": (Rule(#"\b(?:leave|exit|quit|(?:get|me|us|drop|hop) out of)(?: (?:the|this|that|my|our|current|video|google|microsoft|cisco|zoom|teams|meet|discord|slack|face ?time|webex))* (?:(?:video)?call|meeting|huddle|voice (?:chat|channel)|zoom|teams|meet|discord|slack|face ?time|webex)\b|\bhang up\b"#, .caseInsensitive), "Leave the call"),
    ]
    /// "Is my microphone on?" is no wish to have it on, and "when they are all here" is not now.
    private static let not = Rule(#"\b(?:not|never|dont|without|if|whether|when|once|after|until|how|why|what|which)\b|n't\b|\b(?:is|are|was) (?:my|the|it)\b|\b(?:am|do|did|have|should|must) i\b"#, .caseInsensitive)

    func question(_ step: Step, spoken: String) -> String? {
        guard let (rule, what) = Self.own[Meetings.act(step)] else { return nil }
        let said = spoken.replacingOccurrences(of: "’", with: "'").flat
        if rule.has(said), !Self.not.has(said) { return nil }
        return what.replacingOccurrences(of: "the call", with: Meetings.named(step.string("app") ?? "").map { "the \($0) call" } ?? "the call")
    }

    func told(_ step: Step) -> String {
        ["mute": "Muted you in the call", "unmute": "Unmuted you in the call", "camera off": "Camera off", "camera on": "Camera on", "raise hand": "Raised your hand", "lower hand": "Lowered your hand", "leave": "Left the call"][Meetings.act(step)] ?? "Looked at the call"
    }

    func serve(_ step: Step, _ m: Moment) throws -> String {
        let act = Meetings.act(step), raw = step.string("app") ?? "", app = Meetings.named(raw) ?? ""
        guard Meetings.does[act] != nil else { throw Trouble("there is no \(act.json) for a call. There is \(Meetings.does.keys.sorted().joined(separator: ", "))") }
        guard raw.isEmpty || !app.isEmpty else { throw Trouble("I do not know the buttons of calls in \(raw.cut(40))") }
        if !app.isEmpty, m.isPrivate(app) { throw Trouble("\(app) is private, so I stay out of it") }
        if m.practice { throw Trouble("calls are not available here") }
        #if canImport(AppKit)
        return try Meetings.run(act, app, try MeetingsMac.places(app, m), m)
        #else
        throw Trouble("that only works on a Mac")
        #endif
    }
}

/// What the buttons mean, and what is done with them. All of it can be tested without a call.
enum Meetings {
    enum Part: Sendable { case mic, cam, hand, stay, leave, end, join }

    /// What the buttons are called, without accents, in English, German, Spanish, French, Portuguese and Italian. True: pressing it switches that thing off, so it is on now.
    private static let names: [(Part, Bool?, Rule)] = {
        let mic = "(?:mic|microphone|mikrofon|(?:el |le |o |il )?(?:micro|microfono|microfone|audio|son|som))"
        let cam = "(?:camera|cam|video|kamera|(?:la |el |a |o |il )?(?:camara|camera|video|videocamera|fotocamera))"
        let all: [(Part, Bool?, String)] = [
            (.mic, true, "mute(?: (?:my )?\(mic)| me)?|turn off (?:my )?\(mic)|turn (?:my )?\(mic) off|stumm(?:schalten)?|\(mic) (?:deaktivieren|ausschalten|stummschalten)|(?:desactivar|silenciar|desactiver|couper|desativar|disattiva) \(mic)|silenciar"),
            (.mic, false, "unmute(?: (?:my )?\(mic)| me)?|turn on (?:my )?\(mic)|turn (?:my )?\(mic) on|stummschaltung aufheben|\(mic) (?:aktivieren|einschalten)|(?:activar|reactivar|activer|reactiver|retablir|ativar|reativar|attiva|riattiva) \(mic)"),
            (.cam, true, "turn off (?:my )?\(cam)|turn (?:my )?\(cam) off|stop (?:my )?video|\(cam) (?:deaktivieren|ausschalten|beenden|stoppen)|(?:desactivar|detener|desactiver|arreter|desativar|parar|interromper|disattiva|interrompi) \(cam)"),
            (.cam, false, "turn on (?:my )?\(cam)|turn (?:my )?\(cam) on|start (?:my )?video|\(cam) (?:aktivieren|einschalten|starten)|(?:activar|iniciar|activer|demarrer|ativar|attiva|avvia) \(cam)"),
            (.hand, true, "lower (?:your |my )?hand|hand senken|bajar la mano|baisser la main|(?:abaixar|baixar) a mao|abbassa la mano"),
            (.hand, false, "raise (?:your |my )?hand|hand heben|(?:levantar|alzar) la mano|lever la main|levantar a mao|alza la mano"),
            (.stay, nil, "just leave(?: the)? (?:call|meeting)|nur (?:den anruf|die besprechung) verlassen"),          // beside "end it for everyone"
            (.leave, nil, "leave(?: (?:the )?(?:call|meeting|huddle))?|disconnect|hang up|(?:(?:den )?anruf |(?:die )?besprechung |(?:das )?meeting )?verlassen|auflegen|verbindung trennen"
                + "|salir(?: de la (?:llamada|reunion))?|(?:abandonar|dejar) la (?:llamada|reunion)|colgar|desconectar|quitter(?: l.appel| la reunion)?|raccrocher|se deconnecter"
                + "|sair(?: da (?:chamada|reuniao|ligacao))?|desligar|(?:abbandona|esci)(?: (?:la |dalla )?(?:chiamata|riunione))?|disconnetti"),
            // What the host of a Zoom meeting has instead of Leave. It is never pressed, except in FaceTime, where it only ends the user's own part.
            (.end, nil, "end|beenden|finalizar|terminer|encerrar|termina|end (?:the )?(?:call|meeting)(?: for (?:all|everyone))?|(?:meeting|besprechung|anruf)(?: fur alle)? beenden|(?:finalizar|terminar) (?:la )?(?:llamada|reunion)(?: para todos)?"
                + "|(?:terminer|mettre fin a) (?:l.appel|la reunion)(?: pour tous)?|encerrar (?:a )?(?:chamada|reuniao)(?: para todos)?|termina (?:la )?(?:chiamata|riunione)(?: per tutti)?"),
            (.join, nil, "join(?: now| meeting| call)?|ask to join|jetzt teilnehmen|teilnahme anfragen|unirse ahora|solicitar unirme|participer|participar agora|partecipa"),
        ]
        return all.map { ($0.0, $0.1, Rule($0.2)) }
    }()
    private static let micAlone = Rule("mic|microphone|mikrofon|micro|microfono|microfone|audio"), camAlone = Rule("camera|cam|video|kamera|camara|videocamera|fotocamera")
    /// The shortcut and the like behind many names: "Mute mic (⌘⇧M)", "Mute, currently unmuted".
    private static let behind = Rule(#"\s*[(\[][^()\[\]]*[)\]]\s*$|,? *\bcurrently .*$|,? *\b(?:alt|ctrl|strg|shift|maj|umschalt|cmd|command|option)\b ?\+.*$|\s*[⌃⌥⇧⌘].*$|[\s.,…\u200e]+$"#)
    private static let currently = Rule(#"\bcurrently (un)?muted\b"#, .caseInsensitive)

    static func flat(_ label: String) -> String {
        var t = label.folding(options: [.caseInsensitive, .diacriticInsensitive, .widthInsensitive], locale: nil).lowercased().replacingOccurrences(of: "’", with: "'").flat
        while true { let cut = behind.replace(t, ""); if cut == t { return t }; t = cut }
    }

    /// In these, "Mute" may keep its name and only be pressed in or ticked. Without that sign nobody can tell which it is.
    static let steady: Set<String> = ["Discord", "FaceTime"]

    /// Which button this is, and whether that thing is on now: "Turn off microphone" is the microphone, and it is on. Nothing for every other button.
    static func meant(_ b: CallButton, _ app: String) -> (part: Part, on: Bool?)? {
        guard b.label.count < 100 else { return nil }
        let name = flat(b.label)
        for (part, on, rule) in names where rule.full(name) != nil {
            if part == .mic, let m = currently.find(b.label) { return (part, m[1] != nil) }
            if part == .mic && on == true || part == .hand && on == false {
                if b.on == true { return (part, on.map { !$0 }) }
                if b.on == nil, steady.contains(app), name == "mute" || part == .hand { return (part, nil) }
            }
            return (part, on)
        }
        // A switch that is only called "Microphone". In a menu that is a headline, or one of several to choose from.
        guard !b.menu, let on = b.on else { return nil }
        return micAlone.full(name) != nil ? (.mic, on) : camAlone.full(name) != nil ? (.cam, on) : nil
    }

    // MARK: where calls are

    static let programs: [String: String] = ["us.zoom.xos": "Zoom", "com.microsoft.teams2": "Teams", "com.microsoft.teams": "Teams", "com.hnc.Discord": "Discord", "com.hnc.DiscordPTB": "Discord", "com.hnc.DiscordCanary": "Discord",
                                             "com.tinyspeck.slackmacgap": "Slack", "com.apple.FaceTime": "FaceTime", "Cisco-Systems.Spark": "Webex", "com.cisco.webexmeetingsapp": "Webex", "com.webex.meetingmanager": "Webex"]
    /// Those with commands for a call in the menu bar.
    static let menus: Set<String> = ["Zoom", "FaceTime", "Webex", "Teams"]
    private static let sites: [(String, Rule)] = [
        ("Meet", Rule(#"https?://meet\.google\.com/\w.*"#)), ("Teams", Rule(#"https?://teams\.(?:microsoft|live|cloud)\.\w.*"#)), ("Zoom", Rule(#"https?://(?:[\w-]+\.)*zoom\.us/(?:wc|j)/.*"#)),
        ("Discord", Rule(#"https?://(?:\w+\.)?discord\.com/.*"#)), ("Slack", Rule(#"https?://app\.slack\.com/.*"#)), ("Webex", Rule(#"https?://(?:[\w-]+\.)*webex\.com/.*"#)), ("FaceTime", Rule(#"https?://facetime\.apple\.com/.*"#)),
    ]
    static func site(_ url: String) -> String? { sites.first { $0.1.full(url) != nil }?.0 }
    private static let titles = Rule(#"\b(?:Meet|Microsoft Teams|Zoom|Discord|Slack|Webex|FaceTime)\b"#)
    /// Could a call be in this window? Asked while the browser does not tell the address yet.
    static func titled(_ title: String) -> Bool { titles.has(title) }

    static func named(_ t: String) -> String? {
        let w = Words.joined(t).split(separator: " ").joined()
        return ["Zoom", "Teams", "Meet", "Discord", "Slack", "FaceTime", "Webex"].first { let n = $0.lowercased(); return w == n || ["google" + n, "microsoft" + n, "cisco" + n].contains(w) }
    }
    static func act(_ step: Step) -> String {
        let a = Words.joined((step.string("act") ?? "").replacingOccurrences(of: "_", with: " "))
        return ["video off": "camera off", "video on": "camera on"][a] ?? a
    }

    // MARK: one call

    /// What is wanted of which part. Nothing: only to be told.
    static let does: [String: (part: Part, on: Bool?)] = ["mute": (.mic, false), "unmute": (.mic, true), "camera off": (.cam, false), "camera on": (.cam, true), "raise hand": (.hand, true), "lower hand": (.hand, false),
                                                          "muted": (.mic, nil), "seen": (.cam, nil), "leave": (.leave, nil)]
    private static let phrases = ["mute": "mute me", "unmute": "unmute me", "raise hand": "raise my hand", "lower hand": "lower my hand", "muted": "am I muted", "seen": "is my camera on", "leave": "leave the call"]
    private static func thing(_ p: Part) -> String { p == .mic ? "microphone" : p == .cam ? "camera" : "hand" }
    private static func state(_ p: Part, _ on: Bool) -> String { p == .mic ? on ? "on" : "muted" : p == .cam ? on ? "on" : "off" : on ? "up" : "down" }

    final class Call {
        struct Seen { let button: CallButton, on: Bool? }
        let place: any CallPlace
        private(set) var parts: [Part: [Seen]] = [:], at = Date.distantPast
        var app: String { place.app }
        init(_ p: any CallPlace) { place = p }

        func look() throws {
            parts = [:]
            for b in try place.look() where b.enabled {
                guard let (part, on) = Meetings.meant(b, app) else { continue }
                // Both only end the user's own part there.
                parts[part == .end && app == "FaceTime" ? .leave : part, default: []].append(Seen(button: b, on: on))
            }
            at = Date()
        }
        /// Zoom takes its buttons away while the mouse is somewhere else. Its Meeting menu is only there during one.
        var joined: Bool { parts[.mic] != nil && (parts[.leave] != nil || parts[.end] != nil || app == "Zoom" && parts[.mic]!.contains { $0.button.menu }) }
        var lobby: Bool { parts[.join] != nil && (parts[.mic] != nil || parts[.cam] != nil) }

        private static let own = Rule(#"\bmy\b|\bme\b|\bmic\b|currently|[+⌘]|call|meeting|huddle"#, .caseInsensitive)
        /// The one button for this. A host's list of people has a "Mute" for each of them, so several are fine only where all are the user's own:
        /// Teams shows its buttons a second time in a small window when another one is in front.
        func one(_ part: Part) throws -> Seen? {
            let all = parts[part] ?? [], menu = all.filter { $0.button.menu && $0.on != nil }, window = all.filter { !$0.button.menu }
            var rows = !menu.isEmpty ? menu : !window.isEmpty ? window : all
            let mine = rows.filter { Self.own.has($0.button.label) }
            if !mine.isEmpty { rows = mine }
            if rows.count > 1, !["Discord", "Slack", "Teams"].contains(app) || Set(rows.map(\.on)).count > 1 {
                throw Trouble("\(app) shows \(rows.count) buttons called \(rows[0].button.label.cut(40).json), and I cannot tell which one is yours, so I pressed nothing")
            }
            return rows.first
        }
        func known(_ part: Part) throws -> (Seen, Bool) {
            guard let r = try one(part) else { throw Trouble("I see no \(Meetings.thing(part)) button in \(app), so I pressed nothing. Some calls hide their buttons until the mouse is over them") }
            guard let on = r.on else { throw Trouble("\(app) does not tell me whether your \(Meetings.thing(part)) is \(Meetings.state(part, true)), so I pressed nothing") }
            return (r, on)
        }
    }

    /// `pause`: between two looks, while something is waited for.
    static func run(_ act: String, _ app: String, _ places: [any CallPlace], _ m: Moment, pause: Double = 0.08) throws -> String {
        guard let (part, on) = does[act] else { throw Trouble("there is no \(act.json) for a call") }
        var calls: [Call] = [], silent: String?
        for p in places where app.isEmpty || p.app == app {
            try m.check()
            let c = Call(p)
            do { try c.look() } catch let h as Halt { throw h } catch { silent = p.app; continue }
            if c.joined || c.lobby { calls.append(c) }
        }
        let apps = calls.map(\.app).reduce(into: [String]()) { if !$0.contains($1) { $0.append($1) } }
        if apps.count > 1 { throw Trouble("you are in \(calls.count) calls, in \(apps.dropLast().joined(separator: ", ")) and \(apps.last!). Say which one, for example: \(phrases[act] ?? act) in \(apps[0])") }
        if calls.count > 1 {
            calls = calls.filter(\.place.front)
            if calls.count != 1 { throw Trouble("you are in more than one \(apps[0]) call. Bring the one you mean to the front and say it again") }
        }
        guard let call = calls.first else {
            if let silent { throw Trouble("\(silent) did not answer, so I changed nothing. Try it again") }
            throw Trouble("I see no \(app.isEmpty ? "" : app + " ")call, so I changed nothing. If it is in a browser, bring its tab to the front")
        }
        if act == "leave" { return try leave(call, m, pause) }

        let name = thing(part)
        guard let on else { return "Your \(name) is \(state(part, try call.known(part).1)) in \(call.app)." }
        if try !flip(call, part, on, m, pause) {
            m.keep { throw Trouble("that was so before you asked, so I leave it") }
            return "Your \(name) is \(state(part, on)) already in \(call.app)."
        }
        // "Undo" may switch it off again, but never on: that word is too easily about something else.
        if on { m.keep { _ = try flip(call, part, false, m, pause) } } else { m.keep { throw Trouble("I leave your \(name) as it is. Say it if you want it \(state(part, true))") } }
        switch act {
        case "mute": return "You are muted in \(call.app)."
        case "unmute": return "You are unmuted in \(call.app)."
        default: return "Your \(name) is \(state(part, on)) in \(call.app)."
        }
    }

    /// Pressed once, whatever comes of it, and only when the button says what it is just before. False: it was like that already.
    private static func flip(_ call: Call, _ part: Part, _ on: Bool, _ m: Moment, _ pause: Double) throws -> Bool {
        if Date().timeIntervalSince(call.at) > 0.4 { try call.look() }
        let (row, was) = try call.known(part)
        if was == on { return false }
        try m.check()
        do { try call.place.press(row.button) } catch is Unsure {}              // what the button says next tells
        let turned = try wait(m, pause, 2.5) { (try? call.look()) != nil && (try? call.known(part).1) == on }
        guard turned else { throw Unsure("I pressed \(row.button.label.cut(40).json), but \(call.app) does not show that your \(thing(part)) is \(state(part, on)). Look at the call before you go on") }
        return true
    }

    private static func leave(_ call: Call, _ m: Moment, _ pause: Double) throws -> String {
        guard call.joined else { throw Trouble("you have not joined that \(call.app) call yet") }
        if Date().timeIntervalSince(call.at) > 0.4 { try call.look() }
        guard let row = call.parts[.leave]?.first else {
            if call.parts[.end] != nil { throw Trouble("you are the host of that \(call.app) meeting, and its button may end it for everybody, so I pressed nothing. Press End yourself and choose") }
            throw Trouble("I see no button for leaving in \(call.app), so I pressed nothing. Move the mouse over the call and say it again")
        }
        let ids = Set(call.parts.values.joined().map(\.button.id)), labels = Set(call.parts.values.joined().map(\.button.label))
        try m.check()
        do { try call.place.press(row.button) } catch is Unsure {}
        // Some ask once more, and a host is asked whether to end it as well. Only a button that leaves is pressed then, and only once.
        var sure = false, clear = 0
        let left = try wait(m, pause, 5) {
            guard (try? call.look()) != nil else { return false }
            if !call.joined { clear += 1; return clear > 1 }                    // twice, because a window may be empty for a moment
            clear = 0
            func fresh(_ p: Part) -> Call.Seen? { call.parts[p]?.first { !ids.contains($0.button.id) || !labels.contains($0.button.label) } }
            if !sure, let again = fresh(.stay) ?? fresh(.leave) { sure = true; do { try call.place.press(again.button) } catch is Unsure {} }
            return false
        }
        guard left else { throw Unsure("I pressed \(row.button.label.cut(40).json) in \(call.app), but the call is still there. It may be asking you something") }
        m.keep { throw Trouble("I can't bring you back into a call. Join it again yourself") }
        return "You left the \(call.app) call."
    }

    private static func wait(_ m: Moment, _ pause: Double, _ most: Double, _ done: () throws -> Bool) throws -> Bool {
        let end = Date().addingTimeInterval(most * min(1, pause / 0.08))
        repeat {
            try m.check()
            if try done() { return true }
            Thread.sleep(forTimeInterval: pause)
        } while Date() < end
        return false
    }
}
