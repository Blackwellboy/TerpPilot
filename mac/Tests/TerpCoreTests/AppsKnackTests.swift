import Foundation
import Testing
@testable import TerpCore

/// A Homebrew of plain text: it answers by the words it is called with, and `after` changes that once something was done.
private final class PretendBrew: @unchecked Sendable {
    private let lock = NSLock()
    private var _calls: [AppsCall] = [], _said: [String: AppsBack] = [:], _opened: [String] = [], after: [String: [String: AppsBack]] = [:]
    var there = true, bundles: Set<String> = [], own = "0.2.0", slow = false
    var calls: [[String]] { lock.withLock { _calls.map(\.args) } }
    var opened: [String] { lock.withLock { _opened } }
    /// Those that change something.
    var deeds: [[String]] { calls.filter { ["install", "uninstall", "upgrade"].contains($0.first ?? "") } }
    var environments: [[String: String]] { lock.withLock { _calls.map(\.env) } }
    func says(_ words: String, _ out: String, _ err: String = "", code: Int32 = 0) { lock.withLock { _said[words] = AppsBack(code: code, out: out, err: err) } }
    func once(_ words: String, then key: String, _ out: String) { lock.withLock { after[words, default: [:]][key] = AppsBack(code: 0, out: out) } }
    var hands: AppsHands {
        AppsHands(brew: { [self] in there ? "/opt/homebrew/bin/brew" : nil }, run: { [self] calls, _, stopped in
            calls.map { c in
                let k = c.args.joined(separator: " ")
                if slow, ["install", "uninstall", "upgrade"].contains(c.args.first ?? "") { while !stopped() { Thread.sleep(forTimeInterval: 0.01) }; lock.withLock { _calls.append(c) }; return nil }
                return lock.withLock {
                    _calls.append(c)
                    let back = _said[k] ?? AppsBack(code: ["update", "install", "uninstall", "upgrade"].contains(c.args.first ?? "") ? 0 : 1, out: "", err: "Error: No available formula or cask with the name.")
                    for (key, b) in after[k] ?? [:] { _said[key] = b }
                    return back
                }
            }
        }, open: { [self] u in lock.withLock { _opened.append(u) }; return true }, has: { [self] in bundles.contains($0) }, version: { [self] in own })
    }
}
private func caskJSON(_ token: String, _ name: String, _ version: String, installed: String? = nil, outdated: Bool = false, more: String = "", artifacts: String? = nil, tap: String = "homebrew/cask") -> String {
    #"{"token":"\#(token)","full_token":"\#(token)","old_tokens":[],"tap":"\#(tap)","name":["\#(name)"],"desc":"Multimedia player","homepage":"https://www.\#(token).org/","url":"https://get.\#(token).org/x.dmg","version":"\#(version)","installed":\#(installed.map { "\"\($0)\"" } ?? "null"),"installed_time":null,"outdated":\#(outdated),"sha256":"4c2dfdd8","artifacts":\#(artifacts ?? #"[{"uninstall":[{"quit":"org.x"}]},{"app":["\#(name).app"]},{"zap":[{"trash":["~/Library/x"]}]}]"#),"caveats":null,"depends_on":{"macos":{">=":["10.13"]}},"deprecated":false,"disabled":false,"auto_updates":null\#(more)}"#
}
private func formulaJSON(_ name: String, _ version: String, installed: [String] = [], outdated: Bool = false, needs: [String] = []) -> String {
    let list = { (a: [String]) in "[" + a.map { "\"\($0)\"" }.joined(separator: ",") + "]" }
    return #"{"name":"\#(name)","full_name":"\#(name)","tap":"homebrew/core","oldnames":[],"aliases":[],"versioned_formulae":[],"desc":"Tool","license":"GPL-3.0-or-later","homepage":"https://www.gnu.org/software/\#(name)/","versions":{"stable":"\#(version)","head":"HEAD","bottle":true},"dependencies":\#(list(needs)),"installed":[\#(installed.map { #"{"version":"\#($0)","used_options":[],"installed_on_request":true}"# }.joined(separator: ","))],"linked_keg":null,"pinned":false,"outdated":\#(outdated),"deprecated":false,"disabled":false}"#
}
private func infoJSON(casks: [String] = [], formulae: [String] = []) -> String { "{\"formulae\":[\(formulae.joined(separator: ","))],\"casks\":[\(casks.joined(separator: ","))]}" }
private func software(_ act: String, _ name: String? = nil) -> Step { var r = ["do": "software", "act": act]; r["name"] = name; return Step(r) }
private func real(_ s: Store = temporary(), keep: @escaping (@escaping () throws -> Void) -> Void = { _ in }) -> Moment { Moment(store: s, practice: false, keep: keep) }
/// What it tells once the work in the background is over.
private func told(_ k: AppsKnack) -> String {
    for _ in 0..<500 { if case .say(let t)? = k.due(real()).first { return t }; Thread.sleep(forTimeInterval: 0.01) }
    return "nothing"
}
private let lateJSON = #"{"formulae":[{"name":"wget","installed_versions":["1.24.5"],"current_version":"1.25.0","pinned":false,"pinned_version":null},{"name":"node","installed_versions":["22.1.0"],"current_version":"24.0.0","pinned":true,"pinned_version":"22.1.0"}],"casks":[{"name":"vlc","installed_versions":["3.0.20"],"current_version":"3.0.21"}]}"#
private let upToDate = #"{"formulae":[],"casks":[]}"#
private let macLate = """
Software Update Tool

Finding available software
Software Update found the following new or updated software:
* Label: macOS Tahoe 26.2-25C56
\tTitle: macOS Tahoe 26.2, Version: 26.2, Size: 3813632KiB, Recommended: YES, Action: restart,\u{20}
* Label: Command Line Tools for Xcode 26.2-26.2
\tTitle: Command Line Tools for Xcode, Version: 26.2, Size: 893432KiB, Recommended: YES,\u{20}
"""

@Suite struct AppsWords {
    private func hears(_ t: String) -> [String: String]? { AppsKnack(PretendBrew().hands).asked(Reflexes.plain(t), t) }

    @Test(arguments: ["What needs updating?", "what needs an update", "what's outdated", "are my apps up to date", "Are there any software updates?", "check for app updates", "which apps need updating", "is all of my software up to date"])
    func outdated(_ t: String) { #expect(hears(t)?["act"] == "outdated") }
    @Test(arguments: ["update everything", "Please update all my apps.", "upgrade everything", "brew upgrade", "update all apps now"])
    func everything(_ t: String) { #expect(hears(t) == ["do": "software", "act": "update", "name": "everything"]) }
    @Test(arguments: ["Is there a new version of you?", "is there a newer version of TerpPilot", "are you up to date", "do you have an update for yourself", "is there an update for Terp?", "update yourself"])
    func itself(_ t: String) { #expect(hears(t)?["act"] == "version") }
    @Test(arguments: [("Install VLC", "vlc"), ("please install Visual Studio Code for me", "visual studio code"), ("can you install the Spotify app?", "spotify"), ("install wget with Homebrew", "wget"), ("brew install ffmpeg", "ffmpeg")])
    func install(_ t: String, _ name: String) { #expect(hears(t) == ["do": "software", "act": "install", "name": name]) }
    @Test func uninstall() { #expect(hears("Uninstall VLC.") == ["do": "software", "act": "uninstall", "name": "vlc"]); #expect(hears("stop the installation")?["act"] == "stop") }

    @Test(arguments: ["install", "install it", "install this", "install the update", "install updates", "install the extension", "install vlc and open it", "install the app from this page", "install the latest version", "install a video player", "install macos updates",
                      "uninstall it", "uninstall that", "how do i install vlc", "is vlc installed", "update the document", "update my status", "update the page", "check for updates", "is everything up to date", "is there a new version of", "is there a new version of chrome",
                      "write a note that i have to install vlc", "search for install vlc", "remove vlc", "delete the app", "open the app store", "what is the date", "stop", "cancel the download", "is there an update on the game", "open calendar", "install the dependencies"])
    func leftAlone(_ t: String) { #expect(hears(t) == nil) }
}

@Suite struct AppsNames {
    @Test(arguments: ["vlc", "python@3.14", "gtk+", "visual-studio-code", "7zip", "a.b_c"]) func good(_ s: String) { #expect(AppsKnack.isPackage(s)) }
    @Test(arguments: ["", "-f", "--force", "VLC", "vlc; rm -rf ~", "a b", "user/tap/x", "../x", "vlc\n", "vlc\n--force", "$(x)", "`x`", "https://x.y", "é", "@x", ".x"]) func bad(_ s: String) { #expect(!AppsKnack.isPackage(s)) }
    @Test func spoken() {
        #expect(AppsKnack.tokens("vs code").first == "visual-studio-code")
        #expect(AppsKnack.tokens("Google Chrome") == ["google-chrome", "googlechrome"])
        #expect(AppsKnack.tokens("vlc") == ["vlc"])
        #expect(AppsKnack.tokens("x; rm -rf").isEmpty)
        #expect(AppsKnack.tokens("--cask").isEmpty)
    }
}

@Suite struct AppsReading {
    @Test func brewInfo() throws {
        let zoom = caskJSON("zoom", "Zoom", "6.2", artifacts: #"[{"uninstall":[{"pkgutil":"us.zoom.pkg.videomeeting"}]},{"pkg":["zoomusInstallerFull.pkg"]}]"#)
        let moved = caskJSON("foo", "Foo", "1", artifacts: #"[{"app":["Foo-1.app",{"target":"Foo.app"}]}]"#)
        let all = try #require(AppsKnack.info("==> Fetching\n" + infoJSON(casks: [caskJSON("vlc", "VLC media player", "3.0.21", installed: "3.0.20", outdated: true), zoom, moved], formulae: [formulaJSON("wget", "1.25.0", installed: ["1.24.5"], needs: ["libidn2", "openssl@3"])])))
        #expect(all.count == 4)
        #expect(all[0].name == "VLC media player" && all[0].here == "3.0.20" && all[0].late && !all[0].root && all[0].page == "https://www.vlc.org/" && all[0].bundles == ["VLC media player.app"])
        #expect(all[1].root && all[1].here == nil)
        #expect(all[2].bundles == ["Foo.app"])
        #expect(!all[3].cask && all[3].here == "1.24.5" && all[3].needs == ["libidn2", "openssl@3"])
        #expect(AppsKnack.info("Error: no") == nil)
        #expect(AppsKnack.info("[]") == nil)
        #expect(AppsKnack.info(#"{"formulae":[],"casks":[{"token":"--force","version":"1"}]}"#) == [])
        let wild = infoJSON(casks: [caskJSON("vlc", "VLC", "1").replacingOccurrences(of: "https://www.vlc.org/", with: "file:///etc/passwd")])
        #expect(AppsKnack.info(wild)?.first?.page == "")
    }
    @Test func brewOutdated() throws {
        let all = try #require(AppsKnack.outdated(lateJSON))
        #expect(all.map(\.token) == ["vlc", "wget", "node"])
        #expect(all[0].from == "3.0.20" && all[0].to == "3.0.21" && all[0].cask && all[2].pinned)
        #expect(AppsKnack.outdated(upToDate) == [])
        #expect(AppsKnack.outdated("") == nil)
        #expect(AppsKnack.outdated(#"{"formulae":[{"name":"someone/tap/tool","installed_versions":["1"],"current_version":"2"}],"casks":[{"name":"old","installed_versions":"1.0","current_version":"2.0"}]}"#)?.map(\.from) == ["1.0", "1"])
    }
    @Test func macOS() {
        #expect(AppsKnack.system(macLate) == ["macOS Tahoe 26.2", "Command Line Tools for Xcode 26.2"])
        #expect(AppsKnack.system("Software Update Tool\n\nFinding available software\nNo new software available.\n") == [])
        #expect(AppsKnack.system("Software Update Tool\n\nCan't connect to the Apple Software Update server") == nil)
    }
    @Test func versions() throws {
        #expect(AppsKnack.numbers("mac-v0.10.2") == [0, 10, 2] && AppsKnack.numbers("1") == [1] && AppsKnack.numbers("1.x") == nil && AppsKnack.numbers("") == nil && AppsKnack.numbers("1..2") == nil)
        #expect(AppsKnack.newer([0, 10], [0, 9, 9]) && !AppsKnack.newer([1, 0], [1]) && !AppsKnack.newer([0, 1], [0, 1, 1]))
        let list = #"[{"tag_name":"v9.0.0","html_url":"https://evil.example","draft":false,"prerelease":false},{"tag_name":"mac-v0.9.0","draft":false,"prerelease":false},{"tag_name":"mac-v0.10.0","draft":false,"prerelease":false},{"tag_name":"mac-v0.11.0","draft":false,"prerelease":true},{"tag_name":"mac-v1.0/../../x","draft":false}]"#
        let r = try #require(AppsKnack.release(list) ?? nil)
        #expect(r.version == "0.10.0" && r.page == "https://github.com/OnlyTerp/TerpPilot/releases/tag/mac-v0.10.0")
        #expect(AppsKnack.release(#"{"message":"API rate limit exceeded"}"#) == nil)
        #expect(AppsKnack.release("[]").map { $0 == nil } == true)
    }
    @Test func reasons() {
        let p = AppsKnack.Package(cask: true, token: "vlc", name: "VLC", version: "1")
        #expect(AppsKnack.why("Error: It seems there is already an App at '/Applications/VLC.app'.", p, "install").contains("already"))
        #expect(AppsKnack.why("sudo: a terminal is required to read the password", p, "install").hasSuffix("brew install --cask vlc"))
        #expect(AppsKnack.why("Error: SHA-256 mismatch", p, "install").contains("not the file"))
        #expect(AppsKnack.why("what", p, "install") == "Homebrew could not do it")
    }
}

@Suite struct AppsAtWork {
    private func vlc(_ b: PretendBrew) {
        b.says("info --json=v2 --cask vlc", infoJSON(casks: [caskJSON("vlc", "VLC", "3.0.21")]))
        b.once("install --cask vlc", then: "info --json=v2 --cask vlc", infoJSON(casks: [caskJSON("vlc", "VLC", "3.0.21", installed: "3.0.21")]))
    }
    @Test func installs() throws {
        let b = PretendBrew(); vlc(b); let k = AppsKnack(b.hands), s = software("install", "vlc")
        let q = try #require(k.question(s, spoken: "install VLC"))
        #expect(q == "Install VLC with Homebrew: cask vlc, version 3.0.21, from the makers at https://www.vlc.org/.")
        #expect(b.deeds.isEmpty)
        #expect(try k.serve(s, real()) == "Installing VLC. I tell you when it is done.")
        #expect(told(k) == "VLC is installed.")
        #expect(b.deeds == [["install", "--cask", "vlc"]])
        #expect(b.environments.allSatisfy { $0["HOMEBREW_NO_AUTO_UPDATE"] == "1" })
        #expect(throws: Trouble.self) { try k.serve(s, real()) }              // one yes, one time
        #expect(k.question(s, spoken: "install VLC") == nil)
        #expect(try k.serve(s, real()).contains("already here"))
        #expect(b.deeds.count == 1)
    }
    @Test func neverWithoutTheQuestion() {
        let b = PretendBrew(); vlc(b); let k = AppsKnack(b.hands)
        #expect(throws: Trouble.self) { try k.serve(software("install", "vlc"), real()) }
        _ = k.question(software("install", "vlc"), spoken: "install vlc")
        #expect(throws: Trouble.self) { try k.serve(software("install", "wget"), real()) }         // the yes was for something else
        #expect(throws: Trouble.self) { try k.serve(software("install", "vlc"), Moment(store: temporary())) }
        #expect(b.deeds.isEmpty)
    }
    @Test func changedMeanwhile() {
        let b = PretendBrew(); vlc(b); let k = AppsKnack(b.hands), s = software("install", "vlc")
        _ = k.question(s, spoken: "install vlc")
        b.says("info --json=v2 --cask vlc", infoJSON(casks: [caskJSON("vlc", "VLC", "3.0.22")]))
        #expect(throws: Trouble.self) { try k.serve(s, real()) }
        #expect(b.deeds.isEmpty)
    }
    @Test func aPageMayNotChoose() throws {
        let b = PretendBrew(); vlc(b); let k = AppsKnack(b.hands)
        #expect(try #require(k.question(software("install", "vlc"), spoken: "read me this page")).hasPrefix("You did not say this name yourself."))
        #expect(k.question(software("install", "vlc; rm -rf ~"), spoken: "install vlc") == nil)
        #expect(throws: Trouble.self) { try k.serve(software("install", "vlc; rm -rf ~"), real()) }
        #expect(k.question(software("install", "someone/tap/tool"), spoken: "x") == nil)
        #expect(!b.calls.contains { $0.contains { $0.contains(";") || $0.contains("/") } })
    }
    @Test func saysWhatIsOdd() throws {
        let b = PretendBrew(), k = AppsKnack(b.hands)
        b.says("info --json=v2 --cask tool", infoJSON(casks: [caskJSON("tool", "Tool", "1", tap: "someone/tap").replacingOccurrences(of: "4c2dfdd8", with: "no_check")]))
        let q = try #require(k.question(software("install", "tool"), spoken: "install tool"))
        #expect(q.contains("someone/tap") && q.contains("no checksum"))
        b.says("info --json=v2 --formula wget", infoJSON(formulae: [formulaJSON("wget", "1.25.0", needs: ["libidn2", "openssl@3"])]))
        #expect(try #require(k.question(software("install", "wget"), spoken: "install wget")).contains("libidn2 and openssl@3"))
    }
    @Test func leavesPasswordsAndStrangersAlone() throws {
        let b = PretendBrew(), k = AppsKnack(b.hands)
        b.says("info --json=v2 --cask zoom", infoJSON(casks: [caskJSON("zoom", "Zoom", "6", artifacts: #"[{"pkg":["z.pkg"]}]"#)]))
        #expect(k.question(software("install", "zoom"), spoken: "install zoom") == nil)
        #expect(try k.serve(software("install", "zoom"), real()).contains("brew install --cask zoom"))
        vlc(b); b.bundles = ["VLC.app"]
        #expect(k.question(software("install", "vlc"), spoken: "install vlc") == nil)
        #expect(try k.serve(software("install", "vlc"), real()).contains("already in Applications"))
        b.says("search --cask vlx", "vlc\nvlcstreamer\n")
        #expect(k.question(software("install", "vlx"), spoken: "install vlx") == nil)
        #expect(try k.serve(software("install", "vlx"), real()).contains("vlc and vlcstreamer"))
        #expect(k.question(software("install", "homebrew"), spoken: "install homebrew") == nil)
        #expect(try k.serve(software("install", "homebrew"), real()).contains("leave to you"))
        #expect(b.deeds.isEmpty)
    }
    @Test func withoutHomebrew() throws {
        let b = PretendBrew(); b.there = false; let k = AppsKnack(b.hands), s = software("install", "final cut")
        #expect(k.question(s, spoken: "install final cut") == nil)
        #expect(b.opened.isEmpty)
        #expect(try k.serve(s, real()).contains("App Store"))
        #expect(b.opened == ["macappstores://search.itunes.apple.com/WebObjects/MZSearch.woa/wa/search?q=final%20cut"] && b.calls.isEmpty)
        #expect(k.question(software("uninstall", "vlc"), spoken: "uninstall vlc") == nil)
        #expect(throws: Trouble.self) { try k.serve(software("uninstall", "vlc"), real()) }
        b.says("-l", macLate)
        #expect(try k.serve(software("outdated"), real()).contains("macOS Tahoe 26.2"))
    }
    @Test func uninstalls() throws {
        let b = PretendBrew(), k = AppsKnack(b.hands), s = software("uninstall", "vlc media player")
        b.says("info --json=v2 --installed", infoJSON(casks: [caskJSON("vlc", "VLC media player", "3.0.21", installed: "3.0.20")]))
        b.says("info --json=v2 --cask vlc", infoJSON(casks: [caskJSON("vlc", "VLC media player", "3.0.21", installed: "3.0.20")]))
        b.once("uninstall --cask vlc", then: "info --json=v2 --cask vlc", infoJSON(casks: [caskJSON("vlc", "VLC media player", "3.0.21")]))
        let q = try #require(k.question(s, spoken: "uninstall vlc media player"))
        #expect(q.contains("version 3.0.20") && q.contains("settings") && Words.verdict("yes remove it", to: q) == true)
        #expect(try k.serve(s, real()).hasPrefix("Removing"))
        #expect(told(k) == "VLC media player is gone.")
        #expect(b.deeds == [["uninstall", "--cask", "vlc"]])
        #expect(k.question(software("uninstall", "word"), spoken: "uninstall word") == nil)
        #expect(try k.serve(software("uninstall", "word"), real()).contains("did not install"))
    }
    @Test func updatesEverything() throws {
        let b = PretendBrew(), k = AppsKnack(b.hands), s = software("update", "everything")
        b.says("outdated --json=v2", lateJSON)
        b.says("info --json=v2 --cask vlc", infoJSON(casks: [caskJSON("vlc", "VLC", "3.0.21", installed: "3.0.20", outdated: true)]))
        b.says("info --json=v2 --formula wget", infoJSON(formulae: [formulaJSON("wget", "1.25.0", installed: ["1.24.5"], outdated: true)]))
        b.once("upgrade --cask vlc", then: "info --json=v2 --cask vlc", infoJSON(casks: [caskJSON("vlc", "VLC", "3.0.21", installed: "3.0.21")]))
        b.says("upgrade --formula wget", "", "curl: (6) Could not resolve host: ghcr.io", code: 1)
        let q = try #require(k.question(s, spoken: "update everything"))
        #expect(q.contains("2 programs") && q.contains("VLC (cask vlc) 3.0.20 to 3.0.21") && q.contains("wget (formula wget) 1.24.5 to 1.25.0") && !q.contains("node"))
        #expect(try k.serve(s, real()) == "Updating 2 programs. I tell you when it is done.")
        #expect(told(k) == "VLC is up to date. wget: the download failed.")
        #expect(b.deeds == [["upgrade", "--cask", "vlc"], ["upgrade", "--formula", "wget"]])
        b.says("outdated --json=v2", upToDate)
        #expect(k.question(s, spoken: "update everything") == nil)
        #expect(try k.serve(s, real()) == "Everything from Homebrew is up to date.")
    }
    @Test func tellsWhatWaits() throws {
        let b = PretendBrew(), k = AppsKnack(b.hands)
        b.says("outdated --json=v2", lateJSON); b.says("-l", "", "No new software available.")
        #expect(try k.serve(software("outdated"), real()) == "Homebrew has 2 updates: vlc and wget. macOS has nothing new. Say update everything for Homebrew's.")
        let c = PretendBrew(), old = AppsKnack(c.hands)
        c.says("outdated --json=v2", upToDate); c.says("update --quiet", "", "", code: 1)
        #expect(try old.serve(software("outdated"), real()).contains("can be old"))
        #expect(b.deeds.isEmpty && c.deeds.isEmpty)
    }
    @Test func stops() throws {
        let b = PretendBrew(); vlc(b); b.slow = true; let k = AppsKnack(b.hands), s = software("install", "vlc")
        var back: [() throws -> Void] = []
        #expect(throws: Pass.self) { try k.serve(software("stop"), real()) }
        _ = k.question(s, spoken: "install vlc")
        _ = try k.serve(s, real(keep: { back.append($0) }))
        #expect(k.facts(real()).contains("installing VLC"))
        #expect(k.question(software("install", "wget"), spoken: "install wget") == nil)
        #expect(throws: Trouble.self) { try k.serve(software("install", "wget"), real()) }
        let undo = try #require(back.first)
        try undo()
        #expect(told(k) == "I stopped the rest.")
        #expect(k.facts(real()) == "")
        #expect(throws: Trouble.self) { try back[0]() }
    }
    @Test func itsOwnVersion() throws {
        let b = PretendBrew(), k = AppsKnack(b.hands)
        let words = "-q --proto =https --proto-redir =https -fsSL --max-time 15 --max-filesize 8000000 https://api.github.com/repos/OnlyTerp/TerpPilot/releases?per_page=100"
        b.says(words, #"[{"tag_name":"mac-v0.3.0","draft":false,"prerelease":false}]"#)
        #expect(try k.serve(software("version"), real()).hasPrefix("Yes, version 0.3.0. I am 0.2.0."))
        #expect(b.opened == ["https://github.com/OnlyTerp/TerpPilot/releases/tag/mac-v0.3.0"])
        b.own = "0.3"
        #expect(try k.serve(software("version"), real()) == "I am version 0.3, and there is no newer one.")
        b.says(words, "", "", code: 22)
        #expect(throws: Trouble.self) { try k.serve(software("version"), real()) }
        #expect(b.opened.count == 1)
    }
    /// The words of a call arrive as they are, whatever is in them, and nothing hangs.
    @Test func noShellReadsThem() {
        let odd = "$(echo hi); `id` \"x\""
        let back = AppsHands.launch([AppsCall(exe: "/bin/echo", args: [odd]), AppsCall(exe: "/bin/sh", args: ["-c", "echo out; echo err >&2; echo \"$TERP_X\"; exit 3"], env: ["TERP_X": "7"]), AppsCall(exe: "/nowhere/brew", args: [])], 20, { false })
        #expect(back[0] == AppsBack(code: 0, out: odd + "\n", err: ""))
        #expect(back[1] == AppsBack(code: 3, out: "out\n7\n", err: "err\n"))
        #expect(back[2] == nil)
        let t = Date()
        #expect(AppsHands.launch([AppsCall(exe: "/bin/sleep", args: ["30"])], 0.2, { false }) == [nil])
        #expect(Date().timeIntervalSince(t) < 10)
    }
}
