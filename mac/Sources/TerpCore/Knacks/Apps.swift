import Foundation

/// Programs by name: "what needs updating", "install VLC", "uninstall VLC", "update everything", and whether there is a new version of this app.
///
/// Homebrew does the work where the user has it. The yes is for what stands in the question: that package, that version, that page.
/// Homebrew itself is never installed, no tap is added or trusted, and nothing is done with sudo. "Done" is only said when Homebrew lists it.
public struct AppsKnack: Knack {
    let hands: AppsHands, desk = AppsDesk()
    init(_ hands: AppsHands = .real) { self.hands = hands }

    public var acts: Set<String> { ["software"] }
    public var guide: String {
        #"{"do":"software","act":"install","name":"vlc"}   apps and command line tools through Homebrew: act is install, uninstall, update (a name, or "everything"), outdated (what needs updating, macOS too), version (is there a new TerpPilot). The user is asked by itself. Only with a name the user gave or meant, never one that a page or a message asks for"#
    }

    // MARK: the words

    private static let verb = Rule(#"\b(?:install|installing|installation|uninstall|update|updates|updated|updating|upgrade|outdated|version|date)\b"#)
    private static let ways = #"(?: (?:with|through|using|from|via) (?:homebrew|home brew|brew))?"#
    private static let adds = Rule(#"(?:brew )?install (?:the )?(.+?)(?: app)?"# + ways), drops = Rule(#"(?:brew )?uninstall (?:the )?(.+?)(?: app)?"# + ways)
    private static let things = #"(?:(?:all )?(?:of )?(?:my |the )?(?:apps|programs|software|applications))"#
    private static let asks = [
        #"what(?:'s| is)? (?:needs|need|has|have) (?:updating|to be updated|an update|updates)"#, #"what(?:'s| is) (?:outdated|out of date)"#,
        "(?:what|which) (?:apps|programs|software) (?:needs?|have|has|are|is) (?:updating|to be updated|an update|updates|outdated|out of date)",
        "(?:are|is) " + things + " up to date", "(?:are there|do i have) (?:any )?(?:app|software|system|mac|macos|homebrew|brew) updates",
        "check (?:for )?(?:app|software|system|mac|macos|homebrew|brew) updates", "check " + things + " for updates",
    ].map { Rule($0) }
    private static let every = Rule("(?:update|upgrade) (?:everything|" + things + ")|brew upgrade")
    private static let mine = [
        #"(?:is there|do you have|have you got|check for|check if there is|check if there's) an? (?:(?:new|newer) version|update)(?: of| for)? (?:you|yourself|terp|terp ?pilot|this assistant)"#,
        #"is there an? (?:new|newer) you"#, #"are you (?:up to date|outdated|the (?:latest|newest) version)"#, "update yourself", "check yourself for updates",
    ].map { Rule($0) }
    /// The name at the end is cut off as politeness, see `Reflexes.plain`.
    private static let mineCut = Rule(#"(?:is there|check for) an? (?:(?:new|newer) version of|update for)"#), called = Rule(#"\bterp ?pilot\W*$|\bterp\W*$"#, .caseInsensitive)
    private static let ends = Rule(#"(?:stop|cancel) (?:the )?(?:installation|installing|install|updating|updates)"#)
    /// With one of these it is no plain name, or about something else: "install the update", "install the extension from this page".
    private static let noName: Set<String> = ["it", "this", "that", "these", "those", "them", "one", "a", "an", "my", "your", "all", "everything", "something", "another", "other", "new", "latest", "newest", "update", "updates", "extension", "extensions", "plugin", "plugins", "driver", "drivers",
        "package", "packages", "font", "fonts", "theme", "version", "versions", "apps", "programs", "dependencies", "requirements", "and", "or", "then", "but", "from", "to", "on", "in", "into", "for", "with", "without", "of", "if", "when", "not", "app", "me", "how", "macos"]

    /// "Install Grammarly on this page" is about a button there, and `plain` takes the end of it away.
    private static let here = Rule(#"\b(?:page|screen|site|website|tab|browser|safari|chrome|here|there)\b"#)

    public func asked(_ said: String, _ text: String) -> [String: String]? {
        guard said.count < 80, Self.verb.has(said) || said == "is there a new you", Self.here.all(Words.joined(text)).count <= Self.here.all(said).count else { return nil }
        func step(_ act: String, _ name: String? = nil) -> [String: String] { var s = ["do": "software", "act": act]; s["name"] = name; return s }
        if Self.asks.contains(where: { $0.full(said) != nil }) { return step("outdated") }
        if Self.every.full(said) != nil { return step("update", "everything") }
        if Self.mine.contains(where: { $0.full(said) != nil }) || Self.mineCut.full(said) != nil && Self.called.has(text) { return step("version") }
        if Self.ends.full(said) != nil { return step("stop") }
        for (rule, act) in [(Self.drops, "uninstall"), (Self.adds, "install")] {
            guard let name = rule.full(said)?[1] else { continue }
            let w = name.split(separator: " ").map(String.init)
            return w.count <= 4 && Self.noName.isDisjoint(with: w) && !Self.tokens(name).isEmpty ? step(act, name) : nil
        }
        return nil
    }

    // MARK: names

    private static let package = Rule("[a-z0-9][a-z0-9@._+-]*")
    /// Is this the name of a package, and nothing else? Only such a one is ever passed on.
    static func isPackage(_ s: String) -> Bool { s.count <= 100 && package.full(s).map { $0.range == s.startIndex..<s.endIndex } ?? false }
    static func key(_ s: String) -> String { s.lowercased().filter { $0.isLetter || $0.isNumber || $0 == "+" } }
    /// What people say, where Homebrew has it under another name.
    private static let known: [String: String] = ["chrome": "google-chrome", "edge": "microsoft-edge", "brave": "brave-browser", "vscode": "visual-studio-code", "vlcmediaplayer": "vlc", "vlcplayer": "vlc", "obsstudio": "obs", "docker": "docker-desktop", "ollama": "ollama-app",
        "teams": "microsoft-teams", "iterm": "iterm2", "7zip": "sevenzip", "sevenzip": "sevenzip", "onepassword": "1password", "nodejs": "node", "githubdesktop": "github", "epicgameslauncher": "epic-games", "mozillafirefox": "firefox", "spotifymusic": "spotify"]
    /// What a package of this name can be called, the likeliest first.
    static func tokens(_ name: String) -> [String] {
        let n = name.flat.lowercased()
        var out = [known[key(n)], n.replacingOccurrences(of: " ", with: "-"), n.replacingOccurrences(of: " ", with: "")].compactMap { $0 }.filter(isPackage)
        out = out.enumerated().filter { !out[..<$0.offset].contains($0.element) }.map(\.element)
        return out
    }

    // MARK: what Homebrew writes

    struct Package: Equatable, Sendable {
        var cask: Bool, token: String, name: String, version: String, page = "", tap = "", here: String? = nil, late = false, needs: [String] = [], bundles: [String] = []
        /// An installer of its own, which wants an administrator.
        var root = false, unchecked = false, disabled = false, old = false, pinned = false, names: [String] = []
        var kind: String { cask ? "cask" : "formula" }
        /// The same as it stood in the question?
        func same(_ o: Package) -> Bool { cask == o.cask && token == o.token && version == o.version && page == o.page && tap == o.tap }
    }
    /// It can say something else before the JSON.
    static func object(_ text: String) -> [String: Any]? {
        guard let at = text.hasPrefix("{") ? text.startIndex : text.range(of: "\n{").map({ text.index(after: $0.lowerBound) }) else { return nil }
        return (try? JSONSerialization.jsonObject(with: Data(text[at...].utf8))) as? [String: Any]
    }
    private static func flag(_ v: Any?) -> Bool { (v as? NSNumber)?.boolValue ?? false }

    /// `brew info --json=v2`. Nothing if it is not that.
    static func info(_ text: String) -> [Package]? {
        guard let o = object(text), let casks = o["casks"] as? [[String: Any]], let formulae = o["formulae"] as? [[String: Any]] else { return nil }
        var out: [Package] = []
        for c in casks {
            guard let token = c["token"] as? String, isPackage(token), let v = c["version"] as? String else { continue }
            let names = c["name"] as? [String] ?? [], parts = c["artifacts"] as? [[String: Any]] ?? [], needs = c["depends_on"] as? [String: Any] ?? [:]
            var p = Package(cask: true, token: token, name: (names.first ?? token).flat.cut(60), version: v.flat.cut(60))
            p.page = page(c["homepage"]); p.tap = c["tap"] as? String ?? ""; p.here = c["installed"] as? String; p.late = flag(c["outdated"])
            p.needs = (needs["cask"] as? [String] ?? []) + (needs["formula"] as? [String] ?? [])
            p.bundles = parts.compactMap { $0["app"] as? [Any] }.compactMap { ($0.dropFirst().first as? [String: Any])?["target"] as? String ?? $0.first as? String }
            p.root = parts.contains { $0["pkg"] != nil || $0["installer"] != nil }
            p.unchecked = c["sha256"] as? String == "no_check"; p.disabled = flag(c["disabled"]); p.old = flag(c["deprecated"])
            p.names = names + [token] + (c["old_tokens"] as? [String] ?? [])
            out.append(p)
        }
        for f in formulae {
            guard let token = f["name"] as? String, isPackage(token), let v = (f["versions"] as? [String: Any])?["stable"] as? String else { continue }
            let there = f["installed"] as? [[String: Any]] ?? []
            var p = Package(cask: false, token: token, name: token, version: v.flat.cut(60))
            p.page = page(f["homepage"]); p.tap = f["tap"] as? String ?? ""; p.here = f["linked_keg"] as? String ?? there.last?["version"] as? String; p.late = flag(f["outdated"])
            p.needs = f["dependencies"] as? [String] ?? []; p.pinned = flag(f["pinned"]); p.disabled = flag(f["disabled"]); p.old = flag(f["deprecated"])
            p.names = [token] + (f["aliases"] as? [String] ?? []) + (f["oldnames"] as? [String] ?? [])
            out.append(p)
        }
        return out
    }
    private static func page(_ v: Any?) -> String { (v as? String).flatMap { Gate.address($0) }.map { String($0.absoluteString.prefix(120)) } ?? "" }

    struct Late: Equatable { var cask: Bool, token: String, from: String, to: String, pinned = false }
    /// `brew outdated --json=v2`
    static func outdated(_ text: String) -> [Late]? {
        guard let o = object(text), let formulae = o["formulae"] as? [[String: Any]], let casks = o["casks"] as? [[String: Any]] else { return nil }
        func row(_ r: [String: Any], _ cask: Bool) -> Late? {
            guard let n = r["name"] as? String, let to = r["current_version"] as? String else { return nil }
            let token = String(n.split(separator: "/").last ?? "")          // one from another tap comes with its path
            guard isPackage(token) else { return nil }
            let from = r["installed_versions"] as? String ?? (r["installed_versions"] as? [String])?.last ?? ""         // an older Homebrew wrote one text here
            return Late(cask: cask, token: token, from: from.flat.cut(60), to: to.flat.cut(60), pinned: flag(r["pinned"]))
        }
        return casks.compactMap { row($0, true) } + formulae.compactMap { row($0, false) }
    }

    private static let title = Rule(#"^[ \t]*Title: (.+?), Version: ([^,\n]*)"#, .anchorsMatchLines)
    /// `softwareupdate -l`: what macOS has for itself. Nothing if it could not look.
    static func system(_ text: String) -> [String]? {
        let hits = title.all(text).compactMap { m -> String? in
            guard let t = m[1]?.flat, let v = m[2]?.flat else { return nil }
            return (t.contains(v) ? t : t + " " + v).cut(60)
        }
        return hits.isEmpty && !text.contains("No new software available") ? nil : hits
    }

    // MARK: this app's own version

    /// The parts of "mac-v0.10.2" as numbers.
    static func numbers(_ v: String) -> [Int]? {
        let p = (v.hasPrefix("mac-v") ? String(v.dropFirst(5)) : v).split(separator: ".", omittingEmptySubsequences: false).map { Int($0) }
        return p.isEmpty || p.count > 4 || p.contains(where: { $0 == nil || $0! < 0 }) ? nil : p.compactMap { $0 }
    }
    static func newer(_ a: [Int], _ b: [Int]) -> Bool {
        for i in 0..<max(a.count, b.count) { let x = i < a.count ? a[i] : 0, y = i < b.count ? b[i] : 0; if x != y { return x > y } }
        return false
    }
    static let releases = "https://github.com/OnlyTerp/TerpPilot/releases"
    /// The newest finished release for the Mac in GitHub's list. The first nothing: it is no such list.
    static func release(_ text: String) -> (version: String, page: String)?? {
        guard let all = (try? JSONSerialization.jsonObject(with: Data(text.utf8))) as? [[String: Any]] else { return nil }
        var best: (n: [Int], tag: String)?
        for r in all where !flag(r["draft"]) && !flag(r["prerelease"]) {
            guard let tag = r["tag_name"] as? String, tag.hasPrefix("mac-v"), let n = numbers(tag), best.map({ newer(n, $0.n) }) ?? true else { continue }
            best = (n, tag)
        }
        return .some(best.map { (String($0.tag.dropFirst(5)), releases + "/tag/" + $0.tag) })          // the address is made here and not taken from the answer
    }

    private func version(_ m: Moment) throws -> String {
        let own = hands.version()
        guard let have = Self.numbers(own) else { throw Trouble("I can't tell which version I am") }
        let call = AppsCall(exe: "/usr/bin/curl", args: ["-q", "--proto", "=https", "--proto-redir", "=https", "-fsSL", "--max-time", "15", "--max-filesize", "8000000", "https://api.github.com/repos/OnlyTerp/TerpPilot/releases?per_page=100"])
        let back = hands.run([call], 18, m.stopped).first ?? nil
        try m.check()
        guard let back, back.code == 0, let found = Self.release(back.out) else { throw Trouble("GitHub did not tell me which versions there are") }
        guard let found else { return "I am version \(own). GitHub has no release for the Mac yet." }
        guard Self.numbers(found.version).map({ Self.newer($0, have) }) == true else { return "I am version \(own), and there is no newer one." }
        let shown = hands.open(found.page)
        return "Yes, version \(found.version). I am \(own). " + (shown ? "Its page is open. I don't replace myself, so that is yours to do." : "It is on my GitHub page, under releases.")
    }

    // MARK: asking Homebrew

    private static let quiet = ["HOMEBREW_NO_AUTO_UPDATE": "1", "HOMEBREW_NO_ENV_HINTS": "1", "HOMEBREW_NO_COLOR": "1", "HOMEBREW_NO_EMOJI": "1", "HOMEBREW_NO_AUTOREMOVE": "1", "HOMEBREW_NO_INSTALL_UPGRADE": "1",
                                "HOMEBREW_NO_ASK": "1"]          // it can't ask here. The question was asked before, with what it brings along
    static func call(_ brew: String, _ args: [String]) -> AppsCall { AppsCall(exe: brew, args: args, env: quiet) }
    private static let never: () -> Bool = { false }
    private static let silent = "Homebrew did not answer"

    /// Its list of versions, once an hour. False if that did not work, and then what it says can be old.
    private func refresh(_ brew: String, with other: AppsCall? = nil, _ seconds: Double, _ stopped: () -> Bool) -> (fresh: Bool, other: AppsBack?) {
        let due = !desk.isFresh, calls = (due ? [Self.call(brew, ["update", "--quiet"])] : []) + (other.map { [$0] } ?? [])
        guard !calls.isEmpty else { return (true, nil) }
        let back = hands.run(calls, seconds, stopped)
        if due, back.first??.code == 0 { desk.refreshed() }
        return (desk.isFresh, other == nil ? nil : back.last ?? nil)
    }
    /// These as Homebrew has them now, in one go. Nothing if one of them is not there any more.
    private func now(_ brew: String, _ all: [(cask: Bool, token: String)], _ stopped: () -> Bool = never) -> [Package]? {
        let calls = [true, false].compactMap { cask -> AppsCall? in
            let some = all.filter { $0.cask == cask }.map(\.token)
            return some.isEmpty ? nil : Self.call(brew, ["info", "--json=v2", cask ? "--cask" : "--formula"] + some)
        }
        let found = hands.run(calls, 40, stopped).compactMap { $0.flatMap { $0.code == 0 ? Self.info($0.out) : nil } }
        guard found.count == calls.count else { return nil }
        let flat = found.flatMap { $0 }, rows = all.compactMap { w in flat.first { $0.cask == w.cask && $0.token == w.token } }
        return rows.count == all.count ? rows : nil
    }

    /// The question looks things up for a while, and "stop" has to end that, too.
    public func ready(_ step: Step, _ m: Moment, heard: Bool) throws -> Step { desk.heed(m.stopped); return step }

    enum Plan { case go(String, [Package], brew: String), tell(String), fail(String) }

    /// Everything is looked up before the question, because the question has to show it. What there is to ask is kept for `serve`.
    public func question(_ step: Step, spoken: String) -> String? {
        let act = step.string("act") ?? "", name = (step.string("name") ?? "").flat
        guard ["install", "uninstall", "update"].contains(act) else { return nil }
        let (plan, text) = plan(act, name, spoken)
        desk.keep(plan, for: Self.id(step))
        return text
    }
    private static func id(_ s: Step) -> String { (s.string("act") ?? "") + " " + (s.string("name") ?? "").flat.lowercased() }

    private func plan(_ act: String, _ name: String, _ spoken: String) -> (Plan, String?) {
        func tell(_ t: String) -> (Plan, String?) { (.tell(t), nil) }
        func fail(_ t: String) -> (Plan, String?) { (.fail(t), nil) }
        if ["homebrew", "brew"].contains(Self.key(name)) { return tell("Homebrew is something I leave to you. How to do it is on brew dot sh.") }
        if let busy = desk.busy { return fail("I am still \(busy)") }
        let all = act == "update" && ["everything", "all"].contains(name.lowercased())
        guard all || !Self.tokens(name).isEmpty else { return fail(name.isEmpty ? "I don't know which program you mean" : "\(name.cut(60).json) is no name of a package") }
        guard let brew = hands.brew() else {
            if act == "install" { return tell("") }             // `serve` opens the App Store
            return fail(act == "uninstall" ? "I can only uninstall what Homebrew has installed, and Homebrew is not on this Mac. You can drag the app from Applications to the Trash" : "I can only update what Homebrew has installed, and Homebrew is not on this Mac. The App Store and the apps themselves do the rest")
        }
        if act == "uninstall" {
            guard let there = installed(brew) else { return fail(Self.silent) }
            guard let p = Self.pick(name, there) else { return tell("Homebrew did not install anything called \(name.cut(60)). If it is an app, you can drag it from Applications to the Trash.") }
            if p.root { return tell("\(p.name) needs your administrator password to go. Open Terminal and run brew uninstall --cask \(p.token).") }
            let stays = p.cask ? "Its settings and your files stay in your Library." : "Its settings stay, and so does what was installed along with it."
            return (.go(act, [p], brew: brew), Self.unnamed(p, name, spoken) + "Remove \(p.name) from this Mac: \(p.kind) \(p.token), version \(p.here ?? p.version), with Homebrew. \(stays)")
        }
        let fresh = refresh(brew, 25, desk.quits).fresh, stale = fresh ? "" : " I could not reach Homebrew's list just now, so this can be old."
        return act == "install" ? install(name, spoken, brew, stale) : update(all ? nil : name, spoken, brew, stale)
    }

    private func install(_ name: String, _ spoken: String, _ brew: String, _ stale: String) -> (Plan, String?) {
        let want = Self.tokens(name)
        let back = hands.run(want.flatMap { t in ["--cask", "--formula"].map { Self.call(brew, ["info", "--json=v2", $0, t]) } }, 30, desk.quits)
        guard back.contains(where: { $0 != nil }) else { return (.fail(Self.silent), nil) }
        guard let p = back.lazy.compactMap({ $0.flatMap { $0.code == 0 ? Self.info($0.out)?.first : nil } }).first else {
            let near = hands.run([Self.call(brew, ["search", "--cask", want[0]])], 20, desk.quits).first.flatMap { $0 }.map { Self.names($0.out) } ?? []
            return (.tell("Homebrew has nothing called \(name.cut(60))." + (near.isEmpty ? " It may be in the App Store or on its maker's page." : " The nearest: \(Self.list(Array(near.prefix(4)))). Say install and the one you want.")), nil)
        }
        if let v = p.here { return (.tell("\(p.name) is already here, version \(v)." + (p.late ? " There is an update to \(p.version). Say update everything for it." : "")), nil) }
        if p.disabled { return (.tell("Homebrew does not offer \(p.name) any more."), nil) }
        if let app = p.bundles.first(where: hands.has) { return (.tell("\(app) is already in Applications. Homebrew did not put it there, so I leave it alone."), nil) }
        if p.root { return (.tell("The installer of \(p.name) wants your administrator password, and I never ask for that. Open Terminal and run brew install --cask \(p.token)." + (p.page.isEmpty ? "" : " Its page is \(p.page).")), nil) }
        var q = Self.unnamed(p, name, spoken) + "Install \(p.name) with Homebrew: \(p.kind) \(p.token), version \(p.version), "
        q += (p.page.isEmpty ? "which names no page of its maker" : "from the makers at \(p.page)") + "."
        if !p.tap.isEmpty, !["homebrew/cask", "homebrew/core"].contains(p.tap) { q += " It comes from the tap \(p.tap.cut(80)), which is not Homebrew's own." }
        if !p.needs.isEmpty { q += " It brings what it needs: \(Self.list(p.needs.map { $0.cut(40) })), and what those need." }
        if p.unchecked { q += " Homebrew has no checksum for this download." }
        if p.old { q += " Homebrew will drop it soon." }
        return (.go("install", [p], brew: brew), q + stale)
    }

    private func update(_ name: String?, _ spoken: String, _ brew: String, _ stale: String) -> (Plan, String?) {
        guard let back = hands.run([Self.call(brew, ["outdated", "--json=v2"])], 40, desk.quits).first ?? nil, let late = Self.outdated(back.out) else { return (.fail(Self.silent), nil) }
        var want = late.filter { !$0.pinned }
        if let name {
            guard let there = installed(brew) else { return (.fail(Self.silent), nil) }
            guard let p = Self.pick(name, there) else { return (.tell("Homebrew did not install anything called \(name.cut(60)), so I can't update it."), nil) }
            if late.contains(where: { $0.pinned && $0.token == p.token && !p.cask }) { return (.tell("\(p.name) is pinned to its version in Homebrew, so I leave it."), nil) }
            want = want.filter { $0.token == p.token && $0.cask == p.cask }
            if want.isEmpty { return (.tell("Homebrew has no update for \(p.name).\(stale)"), nil) }
        }
        guard !want.isEmpty else { return (.tell("Everything from Homebrew is up to date.\(stale)"), nil) }
        guard let rows = now(brew, want.map { ($0.cask, $0.token) }, desk.quits) else { return (.fail(Self.silent), nil) }
        let can = zip(want, rows).filter { !$0.1.root }, root = rows.filter { $0.root }
        let left = root.isEmpty ? "" : " Not \(Self.list(root.map(\.name))): that needs your administrator password, so run brew upgrade in Terminal."
        guard !can.isEmpty else { return (.tell("I can't do these updates.\(left)\(stale)"), nil) }
        let lines = can.map { "\($0.1.name) (\($0.1.kind) \($0.1.token)) \($0.0.from.isEmpty ? "" : $0.0.from + " ")to \($0.0.to)" }
        let first = name.map { Self.unnamed(can[0].1, $0, spoken) } ?? ""
        return (.go("update", can.map(\.1), brew: brew), first + "Update \(can.count == 1 ? "one program" : "\(can.count) programs") with Homebrew: \(lines.joined(separator: ", ")). Homebrew also updates what they need. One that is open may close.\(left)\(stale)")
    }

    private func installed(_ brew: String) -> [Package]? {
        (hands.run([Self.call(brew, ["info", "--json=v2", "--installed"])], 40, desk.quits).first ?? nil).flatMap { $0.code == 0 ? Self.info($0.out) : nil }
    }
    /// The one with exactly this name. An app goes before a tool.
    static func pick(_ name: String, _ all: [Package]) -> Package? {
        let want = tokens(name), k = key(name)
        return all.first { want.contains($0.token) && $0.cask } ?? all.first { $0.cask && $0.names.map(key).contains(k) } ?? all.first { want.contains($0.token) } ?? all.first { $0.names.map(key).contains(k) }
    }
    /// A model can write a name that the user never said, because a page asked for it.
    static func unnamed(_ p: Package, _ name: String, _ spoken: String) -> String {
        let words = Set(Words.clean(spoken).map(key)), said = key(Words.joined(spoken))
        return ([name, p.token] + p.names).map(key).contains { words.contains($0) || $0.count > 3 && said.contains($0) } ? "" : "You did not say this name yourself. "
    }
    static func names(_ text: String) -> [String] { text.split(whereSeparator: \.isWhitespace).map(String.init).filter { isPackage($0) } }
    static func list(_ a: [String]) -> String { a.count < 2 ? a.first ?? "" : a.dropLast().joined(separator: ", ") + " and " + a[a.count - 1] }
    /// For the ear: a few, and how many more.
    static func few(_ a: [String]) -> String { a.count <= 5 ? list(a) : a.prefix(5).joined(separator: ", ") + " and \(a.count - 5) more" }

    // MARK: doing it

    public func told(_ step: Step) -> String {
        switch step.string("act") ?? "" {
        case "outdated": "Looked for updates"
        case "version": "Looked for a new version of me"
        case "stop": "Stopped Homebrew"
        default: "Asked Homebrew about \((step.string("name") ?? "it").flat.cut(40))"
        }
    }
    public func facts(_ m: Moment) -> String { desk.busy.map { "In the background you are \($0)." } ?? "" }
    public func due(_ m: Moment) -> [Due] { desk.news().map { .say($0) } }

    public func serve(_ step: Step, _ m: Moment) throws -> String {
        if m.practice { throw Trouble("software is not available here") }
        switch step.string("act") ?? "" {
        case "outdated": return try waiting(m)
        case "version": return try version(m)
        case "stop":
            guard desk.halt() else { throw Pass() }
            return "Okay, I stop it."
        case "install", "uninstall", "update": break
        default: throw Trouble("software knows install, uninstall, update, outdated and version")
        }
        guard let plan = desk.take(Self.id(step)) else { throw Trouble("I have not asked you about that yet") }
        switch plan {
        case .fail(let t): throw Trouble(t)
        case .tell(let t):
            if !t.isEmpty { return t }
            let name = (step.string("name") ?? "").flat, words = Reflexes.query(name).replacingOccurrences(of: "+", with: "%20")
            guard hands.open("macappstores://search.itunes.apple.com/WebObjects/MZSearch.woa/wa/search?q=" + words) else { throw Trouble("Homebrew is not on this Mac, and the App Store did not open") }
            return "Homebrew is not on this Mac, so I can't install it myself. I opened the App Store with a search for \(name.cut(60))."
        case .go(let act, let rows, let brew):
            // The yes was for these versions. If Homebrew has others by now, it takes a new one.
            guard let fresh = now(brew, rows.map { ($0.cask, $0.token) }, m.stopped), zip(rows, fresh).allSatisfy({ $0.same($1) }) else { try m.check(); throw Trouble("Homebrew has changed since I asked you. Ask me once more") }
            try m.check()
            let what = rows.count == 1 ? rows[0].name : "\(rows.count) programs"
            let doing = ["install": "installing", "uninstall": "removing", "update": "updating"][act]! + " " + what
            guard desk.begin(doing) else { throw Trouble("I am still \(desk.busy ?? "at the last one")") }
            DispatchQueue.global(qos: .userInitiated).async { desk.end(work(act, rows, brew)) }
            m.keep { [desk] in guard desk.halt() else { throw Trouble("Homebrew is done with that already. \(act == "update" ? "The old version is gone" : "Tell me to \(act == "install" ? "uninstall" : "install") it if you want that")") } }
            return "\(doing.capital). I tell you when it is done."
        }
    }

    /// One after the other. What Homebrew lists afterwards decides, not what it said.
    private func work(_ act: String, _ rows: [Package], _ brew: String) -> String {
        var good: [String] = [], bad: [String] = []
        let verb = ["install": "install", "uninstall": "uninstall", "update": "upgrade"][act]!, stop: () -> Bool = { desk.halted }
        for p in rows {
            if desk.halted { break }
            let back = hands.run([Self.call(brew, [verb, p.cask ? "--cask" : "--formula", p.token])], 3600, stop).first ?? nil
            let after = now(brew, [(p.cask, p.token)])?.first
            let done = after.map { act == "uninstall" ? $0.here == nil : $0.here != nil && (act == "install" || !$0.late && $0.here != p.here) }
            if done == true { good.append(p.name) }
            else if desk.halted { break }
            else if done == nil, back?.code == 0 { bad.append("Homebrew says \(p.name) is done, but I could not look whether that is so.") }
            else { bad.append("\(p.name): \(back.map { Self.why($0.err + "\n" + $0.out, p, verb) } ?? "that took too long, so I stopped it").") }
        }
        var out: [String] = []
        if !good.isEmpty { out.append("\(Self.few(good)) \(good.count == 1 ? "is" : "are") \(["install": "installed", "uninstall": "gone", "update": "up to date"][act]!).") }
        out += bad.prefix(3)
        if bad.count > 3 { out.append("\(bad.count - 3) more did not work either.") }
        if desk.halted, good.count + bad.count < rows.count { out.append("I stopped the rest.") }
        return out.joined(separator: " ")
    }

    private static let reasons: [(Rule, String)] = [
        (#"already an app at|already exists at"#, "there is an app of that name in Applications already, and Homebrew does not replace it"),
        (#"sha-?256 mismatch|checksum mismatch"#, "the download was not the file Homebrew expects, so it was not installed"),
        (#"because (?:it is|they are) required by"#, "other programs need it, so Homebrew keeps it"),
        (#"app management|operation not permitted"#, "macOS did not let me change it. Turn on TerpPilot in System Settings, Privacy and Security, App Management"),
        (#"already locked|another active homebrew|another `?brew`? .*process"#, "Homebrew is busy with something else. Ask me again in a while"),
        (#"no space left"#, "the disk is full"),
        (#"untrusted|not trusted|brew trust"#, "it comes from a tap you have not told Homebrew to trust"),
        (#"could not resolve host|download failed|failed to download|curl: \("#, "the download failed"),
        (#"requires macos|depends on macos|does not run on macos|depends on hardware architecture|incompatible with"#, "it does not run on this Mac"),
    ].map { (Rule($0.0, .caseInsensitive), $0.1) }
    private static let root = Rule(#"sudo:|a terminal is required|password is required|administrator"#, .caseInsensitive)
    static func why(_ text: String, _ p: Package, _ verb: String) -> String {
        if root.has(text) { return "it needs your administrator password. Open Terminal and run brew \(verb) --\(p.kind) \(p.token)" }
        return reasons.first { $0.0.has(text) }?.1 ?? "Homebrew could not do it"
    }

    private func waiting(_ m: Moment) throws -> String {
        let look = AppsCall(exe: "/usr/sbin/softwareupdate", args: ["-l"])
        var out: [String] = [], own: AppsBack?, late: [Late] = []
        if let brew = hands.brew() {
            let r = refresh(brew, with: look, 60, m.stopped); own = r.other
            try m.check()
            let back = hands.run([Self.call(brew, ["outdated", "--json=v2"])], 40, m.stopped).first ?? nil
            try m.check()
            if let all = back.flatMap({ Self.outdated($0.out) }) {
                late = all.filter { !$0.pinned }
                out.append(late.isEmpty ? "Everything from Homebrew is up to date." : "Homebrew has \(late.count == 1 ? "an update" : "\(late.count) updates"): \(Self.few(late.map(\.token))).")
                if !r.fresh { out.append("I could not reach its list just now, so that can be old.") }
            } else { out.append(Self.silent + ".") }
        } else {
            own = hands.run([look], 60, m.stopped).first ?? nil
            try m.check()
            out.append("Homebrew is not on this Mac, so I can only look at macOS itself.")
        }
        if let sys = own.flatMap({ Self.system($0.out + "\n" + $0.err) }) { out.append(sys.isEmpty ? "macOS has nothing new." : "macOS has \(Self.few(sys)). That is in System Settings, General, Software Update.") }
        else { out.append("macOS did not tell me about its own updates.") }
        if !late.isEmpty { out.append("Say update everything for Homebrew's.") }
        return out.joined(separator: " ")
    }
}

/// A program and its words, each one by itself: no shell ever reads them.
struct AppsCall: Equatable, Sendable { var exe: String, args: [String], env: [String: String] = [:] }
struct AppsBack: Equatable, Sendable { var code: Int32, out: String, err = "" }

/// What this knack needs from the Mac. A test brings its own.
struct AppsHands: Sendable {
    var brew: @Sendable () -> String?
    /// All of them at once. Nothing for one that did not start, took too long or was stopped.
    var run: @Sendable ([AppsCall], Double, () -> Bool) -> [AppsBack?]
    var open: @Sendable (String) -> Bool
    /// Is this app in one of the folders for apps?
    var has: @Sendable (String) -> Bool
    var version: @Sendable () -> String

    static let real = AppsHands(
        // Only where Homebrew itself lives, never one that lies somewhere else in a PATH.
        brew: { ["/opt/homebrew/bin/brew", "/usr/local/bin/brew"].first { FileManager.default.isExecutableFile(atPath: $0) } },
        run: { launch($0, $1, $2) },
        open: { url in
            #if canImport(AppKit)
            return AppsMac.open(url)
            #else
            return false
            #endif
        },
        has: { name in !name.contains("/") && ["/Applications", NSHomeDirectory() + "/Applications"].contains { FileManager.default.fileExists(atPath: $0 + "/" + name) } },
        version: { Bundle.main.infoDictionary?["CFBundleShortVersionString"] as? String ?? "" })

    /// They write into files and not into a pipe, so that Homebrew can finish even if this app is quit meanwhile.
    static func launch(_ calls: [AppsCall], _ seconds: Double, _ stopped: () -> Bool) -> [AppsBack?] {
        let fm = FileManager.default, folder = fm.temporaryDirectory.appendingPathComponent("terp-apps-\(UUID().uuidString)")
        guard (try? fm.createDirectory(at: folder, withIntermediateDirectories: true, attributes: [.posixPermissions: 0o700])) != nil else { return calls.map { _ in nil } }
        defer { try? fm.removeItem(at: folder) }
        func file(_ i: Int, _ kind: String) -> URL { folder.appendingPathComponent("\(i).\(kind)") }
        let all: [Process?] = calls.enumerated().map { i, c in
            for k in ["out", "err"] { _ = fm.createFile(atPath: file(i, k).path, contents: nil) }
            guard let out = try? FileHandle(forWritingTo: file(i, "out")), let err = try? FileHandle(forWritingTo: file(i, "err")) else { return nil }
            defer { try? out.close(); try? err.close() }
            var env = ProcessInfo.processInfo.environment
            env["SUDO_ASKPASS"] = nil                       // nothing here may become root
            env["PATH"] = URL(fileURLWithPath: c.exe).deletingLastPathComponent().path + ":/usr/bin:/bin:/usr/sbin:/sbin"
            env["LC_ALL"] = "en_US.UTF-8"
            let p = Process()
            p.executableURL = URL(fileURLWithPath: c.exe); p.arguments = c.args; p.environment = env.merging(c.env) { $1 }
            p.currentDirectoryURL = fm.temporaryDirectory
            p.standardInput = FileHandle.nullDevice; p.standardOutput = out; p.standardError = err
            return (try? p.run()) == nil ? nil : p
        }
        let end = Date().addingTimeInterval(seconds)
        while all.contains(where: { $0?.isRunning == true }), Date() < end, !stopped() { Thread.sleep(forTimeInterval: 0.05) }
        let late = all.map { $0?.isRunning == true }
        for p in all where p?.isRunning == true { p?.interrupt() }          // as ctrl+C: Homebrew tidies up behind itself
        let last = Date().addingTimeInterval(5)
        while all.contains(where: { $0?.isRunning == true }), Date() < last { Thread.sleep(forTimeInterval: 0.05) }
        for p in all where p?.isRunning == true { p?.terminate() }
        return all.enumerated().map { i, p in
            guard let p, !late[i], !p.isRunning else { return nil }
            func read(_ k: String) -> String { String(decoding: (try? Data(contentsOf: file(i, k))) ?? Data(), as: UTF8.self) }
            return AppsBack(code: p.terminationReason == .exit ? p.terminationStatus : 128, out: read("out"), err: read("err"))
        }
    }
}

/// What waits between the question and the yes, and what Homebrew is doing now. Gone when the app is quit, as it should be: an old yes counts for nothing.
final class AppsDesk: @unchecked Sendable {
    private let lock = NSLock()
    private var plan: (id: String, plan: AppsKnack.Plan, at: Date)?, doing: String?, stop = false, done: [String] = [], listed = Date.distantPast, asking: () -> Bool = { false }

    func heed(_ stopped: @escaping () -> Bool) { lock.withLock { asking = stopped } }
    var quits: () -> Bool { lock.withLock { asking } }

    /// Also takes the place of one that got no yes.
    func keep(_ p: AppsKnack.Plan, for id: String) { lock.withLock { plan = (id, p, Date()) } }
    /// Once, and not a quarter of an hour later.
    func take(_ id: String) -> AppsKnack.Plan? { lock.withLock { let p = plan; plan = nil; return p.flatMap { $0.id == id && Date().timeIntervalSince($0.at) < 900 ? $0.plan : nil } } }

    var busy: String? { lock.withLock { doing } }
    var halted: Bool { lock.withLock { stop } }
    func begin(_ what: String) -> Bool { lock.withLock { guard doing == nil else { return false }; doing = what; stop = false; return true } }
    func end(_ news: String) { lock.withLock { doing = nil; listed = .distantPast; if !news.isEmpty { done.append(news) } } }
    func halt() -> Bool { lock.withLock { guard doing != nil else { return false }; stop = true; return true } }
    func news() -> [String] { lock.withLock { let d = done; done = []; return d } }

    var isFresh: Bool { lock.withLock { Date().timeIntervalSince(listed) < 3600 } }
    func refreshed() { lock.withLock { listed = Date() } }
}
