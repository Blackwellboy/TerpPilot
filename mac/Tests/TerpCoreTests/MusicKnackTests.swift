import Foundation
import Testing
@testable import TerpCore

/// Music and Spotify of plain values. It answers the scripts as the real ones do.
private final class Jukebox {
    var states: [MusicApp: String], songs: [MusicApp: [String]] = [:], values: [String: String] = ["volume": "50", "shuffle": "false", "repeat": "off", "like": "false"]
    var library = "", did: [String] = [], here: Set<MusicApp> = [.music, .spotify], names: [String: [String]] = [:], stubborn = false
    init(_ s: [MusicApp: String]) { states = s }
    var box: MusicBox {
        MusicBox(running: { [self] in states[$0] != nil }, installed: { [self] in here.contains($0) },
                 open: { [self] a, u in did.append("open \(a.rawValue) \(u ?? "")"); if states[a] == nil { states[a] = "stopped" } },
                 script: { [self] a, s, args in try answer(a, s, args) }, wait: { _ in })
    }
    func answer(_ a: MusicApp, _ s: String, _ args: [String]) throws -> String {
        guard let state = states[a] else { return "off\n" }
        if s == MusicScripts.now(a) { return ([state] + (state == "stopped" ? [] : songs[a] ?? [])).joined(separator: "\u{1F}") + "\n" }
        if s == MusicScripts.library { return library + "\n" }
        did.append("\(a.rawValue) " + args.joined(separator: " "))
        if s == MusicScripts.play { if !stubborn { states[a] = "playing"; songs[a] = names[args[0] == "mix" ? args[3] : args[1]] ?? ["Unknown", "", ""] }; return args[0] == "mix" ? "MIX\n" : args[1] + "\n" }
        switch args[0] {
        case "play": if songs[a] != nil { states[a] = "playing" }; return "\n"
        case "pause": states[a] = "paused"; return "\n"
        case "next": songs[a] = ["Next One", "Somebody", "Album"]; return "\n"
        default:
            let was = values[args[0]] ?? ""
            if args[1] != "get", !stubborn { values[args[0]] = ["on": "true", "off": args[0] == "repeat" ? "off" : "false"][args[1]] ?? args[1] }
            return was + "\u{1F}" + (values[args[0]] ?? "") + "\n"
        }
    }
    func fill(_ lists: [(String, String)], _ tracks: [[String]]) {
        let rows = [["LIB", "Library"]] + lists.map { [$0.0, $0.1] }
        func col(_ r: [[String]], _ i: Int) -> String { r.map { $0[i] }.joined(separator: "\u{1E}") }
        library = (["LIB", col(rows, 0), col(rows, 1)] + (0..<7).map { col(tracks, $0) }).joined(separator: "\u{1D}")
        for t in tracks { names[t[0]] = [t[1], t[2], t[3]] }
    }
}
private let shelf = [["A1", "Shake It Off", "Taylor Swift", "1989", "Pop", "1", "6"], ["A2", "Blank Space", "Taylor Swift", "1989", "Pop", "1", "2"], ["B1", "So What", "Miles Davis", "Kind of Blue", "Jazz", "1", "1"],
                     ["C1", "Halo (Live)", "Beyoncé", "I Am…", "R&B/Soul", "1", "1"], ["D1", "Exile (feat. Bon Iver)", "Taylor Swift & Bon Iver", "folklore", "Alternative", "1", "4"], ["E1", "Hey Jude", "The Beatles", "1", "Rock", "1", "1"]]
private func filled(_ s: [MusicApp: String] = [.music: "stopped"]) -> Jukebox { let j = Jukebox(s); j.fill([("P1", "Gym Mix 💪"), ("P2", "Dinner"), ("P3", "Terp Mix")], shelf); return j }
private func heard(_ t: String) -> [String: String]? { MusicKnack().asked(Reflexes.plain(t), t) }
private func trouble(_ f: () throws -> Void) -> String { do { try f(); return "" } catch { return "\(error)" } }

@Suite struct MusicKnackTests {
    private func run(_ s: [String: String], _ j: Jukebox, _ m: Moment? = nil) throws -> String { try MusicKnack().serve(Step(s), m ?? Moment(store: temporary(), practice: false), j.box) }

    @Test func aQuotedTitleCannotTurnIntoGenericPlayback() {
        for title in [#""A Song""#, "“Some Music”", "«A Track»", "„A Song“", "`Some Music`"] {
            for goal in ["Play \(title)", "Play \(title) on Spotify", "Play \(title) on “Spotify”"] {
                if let step = heard(goal) {
                    #expect(step["act"] == "play" && step["what"]?.isEmpty == false)
                }
            }
        }
        for goal in ["Resume “Spotify”", "Resume 'Spotify'", "Unpause «Spotify»", "Continue 「Spotify」"] {
            #expect(heard(goal) == ["do": "music", "act": "resume", "on": "spotify"])
        }
        #expect(heard("Play a song on “Spotify”") == heard("Play a song on Spotify"))
        #expect(heard("Play a song on “Spotify”")?["on"] == "spotify")
        #expect(heard("Play “Spotify”")?["act"] != "resume")
        #expect(heard("Resume «Spotify”") == nil)
        #expect(heard("Play some music")?["act"] == "play")
        #expect(heard("Play “Silver River” on Spotify")?["what"] == "Silver River")
    }

    @Test func quotedTitlesStayTitles() {
        #expect(heard("Play “Video Games” on Spotify")?["what"] == "Video Games")
        #expect(heard("Play “Next Song” on Spotify")?["act"] == "play")
        #expect(heard("Play “Some Music” on Spotify")?["what"] == "Some Music")
        #expect(heard("Play “By the Way” on Spotify")?["what"] == "By the Way")
        #expect(heard("Play “Stand by Me” on Spotify")?["what"] == "Stand by Me")
        #expect(heard("Play “Stand by Me” on Spotify")?["by"] == nil)
        #expect(heard("Play “Stand by Me” by Ben on Spotify")?["by"] == "Ben")
    }

    @Test func onlyAnExplicitPlayerOutsideTheTitleCanChooseTheApp() {
        for title in ["Spotify", "Apple Music", "A Song on Apple Music", "A Song on Spotify"] {
            let request = "Play “\(title)”"
            let expected = ["do": "music", "act": "play", "what": title]
            #expect(heard(request) == expected)
            #expect(reflex(request) == .step(expected))
        }
        #expect(heard("Play “Spotify” on “Apple Music”") == ["do":"music", "act":"play", "what":"Spotify", "on":"music"])
        #expect(heard("Play “Apple Music” on Spotify") == ["do":"music", "act":"play", "what":"Apple Music", "on":"spotify"])
        #expect(heard("Play “A Song on Spotify” by “Ben” on Apple Music") == ["do":"music", "act":"play", "what":"A Song on Spotify", "by":"Ben", "on":"music"])
    }

    @Test func pairedTitlesKeepTheirSpellingAndInternalArtistWords() {
        for pair in ["\"\"", "''", "“”", "‘’", "„“", "‚‘", "«»", "‹›", "「」", "『』", "｢｣", "《》", "〈〉", "〝〞", "〝〟", "＂＂", "``"] {
            let title = "Stand by Me"
            let request = "Play \(pair.prefix(1))\(title)\(pair.suffix(1)) on Spotify"
            #expect(heard(request) == ["do":"music", "act":"play", "what":title, "on":"spotify"])
        }
        for title in ["Don’t Stand by Me", "Don't Stand by Me", "Stand by Me", "By the Way"] {
            #expect(heard("Play “\(title)” on Spotify") == ["do":"music", "act":"play", "what":title, "on":"spotify"])
        }
        for request in ["Play “Stand by Me» on Spotify", "Play «Stand by Me”", "Play `Stand by Me", "Play “” on Spotify",
                        "Play “A Song” on «Apple Music”", "Resume «Spotify”"] {
            #expect(heard(request) == nil)
        }
    }

    @Test(arguments: [("What song is this?", "now", ""), ("what's playing right now", "now", ""), ("who sings this", "now", ""), ("what's the name of this song", "now", ""), ("What's playing on Spotify?", "now", ""),
                      ("shuffle on", "shuffle", "on"), ("turn off shuffle", "shuffle", "off"), ("turn shuffle on on Spotify", "shuffle", "on"), ("repeat this song", "repeat", "one"), ("turn repeat off", "repeat", "off"),
                      ("Like this song", "like", ""), ("add this song to my favorites", "like", ""), ("unlike this song", "unlike", ""),
                      ("Set Spotify volume to 40", "volume", "40"), ("set the volume of Spotify to forty percent", "volume", "40"), ("turn Spotify down a bit", "volume", "down"), ("turn up Spotify", "volume", "up"), ("Spotify volume up", "volume", "up"), ("turn Apple Music to 30%", "volume", "30"),
                      ("pause Spotify", "pause", ""), ("next song on Spotify", "next", ""), ("play Spotify", "resume", "")])
    func commands(_ t: String, _ act: String, _ to: String) {
        let s = heard(t)
        #expect(s?["act"] == act && (s?["to"] ?? "") == to, "\(t): \(s ?? [:])")
        #expect((s?["on"] == "spotify") == t.lowercased().contains("spotify"))
    }

    @Test(arguments: [("play some jazz", "jazz", "some", "", ""), ("Play Taylor Swift on Spotify", "Taylor Swift", "", "", "spotify"), ("play my gym playlist", "gym", "playlist", "", ""), ("play my playlist called road trip", "road trip", "playlist", "", ""),
                      ("shuffle my gym playlist on Spotify", "gym", "playlist", "", "spotify"), ("Could you play Halo by Beyoncé, please?", "Halo", "", "Beyoncé", ""), ("play songs by Simon and Garfunkel", "Simon and Garfunkel", "artist", "", ""),
                      ("play something by Queen", "Queen", "artist", "", ""), ("play the album 1989 by Taylor Swift", "1989", "album", "Taylor Swift", ""), ("play the song Hey Jude", "Hey Jude", "song", "", ""), ("play some R&B", "R&B", "some", "", ""),
                      ("put on some lofi beats", "lofi beats", "some", "", ""), ("play something calm", "calm music", "some", "", ""), ("play Hotel California in Apple Music", "Hotel California", "", "", "music"), ("on second thought", "", "-", "", ""),
                      ("play I will always love you on Spotify", "I will always love you", "", "", "spotify"), ("listen to Taylor Swift songs", "Taylor Swift songs", "", "", ""), ("play some music", "", "", "", ""), ("shuffle my library", "", "all", "", "")])
    func wishes(_ t: String, _ what: String, _ kind: String, _ by: String, _ on: String) {
        let s = heard(t)
        if kind == "-" { #expect(s == nil); return }
        #expect(s?["act"] == "play" && (s?["what"] ?? "") == what && (s?["kind"] ?? "") == kind && (s?["by"] ?? "") == by && (s?["on"] ?? "") == on, "\(t): \(s ?? [:])")
    }

    @Test(arguments: ["play the second video", "play this game", "play it", "play the video", "play", "play music", "play the music", "pause", "pause the music", "next song", "skip this song", "turn the music down", "turn it up", "volume 40", "set the volume to 40",
                      "play the first song", "play the next one on Spotify", "play it on Spotify", "play this on Spotify", "play some", "play the", "play some games", "play chess", "play minecraft music videos", "play the trailer", "play a movie", "play this playlist", "play the first playlist",
                      "play some jazz and dim the screen", "play jazz on Spotify and turn it up", "play some jazz then open mail", "play some music on this page", "what song is playing on this page", "play cats on YouTube", "play some cat videos",
                      "open Spotify", "quit Spotify", "open Music", "what is this", "who is this", "who made this", "like this post", "like this", "I like this song", "love this", "put on some coffee", "put the window left", "set a timer for ten minutes",
                      "turn on dark mode", "start the recording", "start Spotify and then play some jazz", "play track 3", "play with me", "what's playing at the cinema tonight", "repeat that", "repeat after me", "listen to me", "play by yourself", "play this by ear", "add this song to my gym playlist",
                      "play it again", "stop", "stop it", "shuffle the cards", "turn off the lights", "play bohemian rhapsody", "search for jazz", "set Spotify volume to loud", "play the radio", "play the last episode of the daily"])
    func notMine(_ t: String) { #expect(heard(t) == nil, "\(t): \(heard(t) ?? [:])") }

    @Test func wholeSentence() {
        #expect(Reflexes.parts("play songs by Earth, Wind and Fire").count == 1)
        #expect(reflex("turn the music down") == .step(["do": "pc", "act": "quieter"]))
        #expect(reflex("play some jazz") == .step(["do": "music", "act": "play", "what": "jazz", "kind": "some"]))
    }

    @Test func words() {
        #expect(MusicKnack.address(.spotify, "Beyoncé & Jay/Z") == "spotify:search:Beyonc%C3%A9%20%26%20Jay%2FZ")
        #expect(MusicKnack.address(.music, "a b", region: "DE") == "music://music.apple.com/de/search?term=a%20b")
        #expect(MusicKnack.address(.music, "x", region: "001") == "music://music.apple.com/us/search?term=x")
        #expect(MusicKnack.key("The Beatles") == "beatles"); #expect(MusicKnack.key("R&B/Soul") == "r and b soul"); #expect(MusicKnack.key("rnb") == "r and b"); #expect(MusicKnack.key("Guns N’ Roses") == "guns n roses"); #expect(MusicKnack.key("Lo-Fi") == "lofi"); #expect(MusicKnack.key("K-Pop") == "kpop")
        #expect(MusicKnack.why("execution error: Not authorized to send Apple events to Music. (-1743)", .music).contains("Automation"))
    }

    @Test func scriptsLookFirst() {
        for a in MusicApp.allCases { for s in [MusicScripts.now(a), MusicScripts.control(a)] {
            let look = s.range(of: "is not running"), tell = s.range(of: "tell application id \"\(a.bundle)\"")
            #expect(look != nil && tell != nil && look!.lowerBound < tell!.lowerBound)
        } }
    }

    @Test func picks() throws {
        let lib = try #require(MusicKnack.library(filled().library))
        #expect(lib.lists.map(\.name) == ["Gym Mix 💪", "Dinner"]); #expect(lib.tracks.count == 6)
        func pick(_ w: String, _ k: String = "", _ by: String = "") -> MusicKnack.Pick? { MusicKnack.pick(w, kind: k, by: by, in: lib) }
        #expect(pick("gym", "playlist") == .list("P1", "Gym Mix 💪")); #expect(pick("reading", "playlist") == nil)
        if case .artist(let n, let t)? = pick("taylor swift") { #expect(n == "Taylor Swift" && t.count == 3) } else { Issue.record("no artist") }
        if case .genre(_, let t)? = pick("jazz music", "some") { #expect(t.map(\.id) == ["B1"]) } else { Issue.record("no genre") }
        if case .genre(_, let t)? = pick("R&B", "some") { #expect(t.map(\.id) == ["C1"]) } else { Issue.record("no r&b") }
        if case .album(let t)? = pick("1989", "album", "Taylor Swift") { #expect(t.map(\.id) == ["A2", "A1"]) } else { Issue.record("no album") }
        if case .song(let t)? = pick("halo", "", "beyonce") { #expect(t.id == "C1") } else { Issue.record("no song") }
        if case .song(let t)? = pick("Exile", "song") { #expect(t.id == "D1") } else { Issue.record("no exile") }
        #expect(pick("Halo", "", "Queen") == nil); #expect(pick("Metallica") == nil); #expect(pick("polka", "some") == nil)
        #expect(MusicKnack.library("off") == nil)
        #expect(MusicKnack.library((["LIB", "LIB", "Library"] + Array(repeating: "", count: 7)).joined(separator: "\u{1D}"))?.tracks.isEmpty == true)
    }

    @Test func thisSong() throws {
        let none = Jukebox([:])
        #expect(try run(["act": "now"], none) == "Neither Music nor Spotify is playing anything."); #expect(none.did.isEmpty)
        let page = Fake([]); page.isBrowser = true
        #expect(throws: Pass.self) { try run(["act": "now"], none, Moment(screen: page, store: temporary(), practice: false)) }
        let two = Jukebox([.music: "paused", .spotify: "playing"]); two.songs = [.music: ["Old", "A", "B"], .spotify: ["So What", "Miles Davis", "Kind of Blue"]]
        #expect(try run(["act": "now"], two) == "This is So What by Miles Davis, from Kind of Blue.")
        #expect(try run(["act": "now", "on": "music"], two).contains("paused at Old by A"))
        let mute = Jukebox([.music: "playing"])
        #expect(try run(["act": "now"], mute).contains("does not tell"))
        #expect(trouble { _ = try run(["act": "now", "on": "spotify"], two, Moment(store: temporary(), practice: false, isPrivate: { $0 == "Spotify" })) }.contains("private"))
    }

    @Test func plays() throws {
        let j = filled([.music: "stopped", .spotify: "playing"]), store = temporary(); j.songs[.spotify] = ["X", "Y", "Z"]
        var back: [() throws -> Void] = []
        let m = Moment(store: store, practice: false, keep: { back.append($0) })
        #expect(try run(["act": "play", "what": "jazz", "kind": "some", "on": "music"], j, m) == "Playing jazz from your library.")
        #expect(j.did == ["Music mix none 3 B1", "Spotify pause "])
        try back.last?(); #expect(j.states[.music] == "paused" && j.states[.spotify] == "playing")
        _ = try run(["act": "play", "what": "Hey Jude", "kind": "song", "on": "music"], j, m); #expect(j.did.contains("Music track E1"))
        _ = try run(["act": "play", "what": "1989", "kind": "album", "on": "music"], j, m); #expect(j.did.contains("Music mix MIX 2 A2 1 A1"))
        #expect(try run(["act": "play", "what": "gym", "kind": "playlist", "shuffle": "yes", "on": "music"], j, m).contains("Gym Mix"))
        #expect(j.did.contains("Music list P1") && j.values["shuffle"] == "true")
    }

    @Test func honest() throws {
        let j = filled()
        #expect(try run(["act": "play", "what": "Metallica"], j).contains("is not in your library, so I opened the search")); #expect(j.did.last?.contains("search?term=Metallica") == true)
        #expect(trouble { _ = try run(["act": "play", "what": "reading", "kind": "playlist", "mine": "yes"], j) }.contains("no playlist called reading"))
        #expect(try run(["act": "play", "what": "Taylor Swift", "on": "spotify"], j).contains("press play")); #expect(j.did.last == "open Spotify spotify:search:Taylor%20Swift")
        j.here = [.music]; #expect(trouble { _ = try run(["act": "play", "what": "a", "on": "spotify"], j) }.contains("not on this Mac"))
        j.states = [.music: "stopped"]; j.stubborn = true; #expect(trouble { _ = try run(["act": "play", "what": "jazz"], j) }.contains("does not play it"))
        #expect(trouble { _ = try run(["act": "play", "what": "a", "on": "youtube"], j) }.contains("only know"))
        #expect(trouble { _ = try MusicKnack().serve(Step(["act": "now"]), Moment(store: temporary())) }.contains("not available"))
    }

    @Test func switches() throws {
        let j = Jukebox([.music: "playing"]); j.songs[.music] = ["Song", "A", "B"]
        var back: [() throws -> Void] = []
        let m = Moment(store: temporary(), practice: false, keep: { back.append($0) })
        #expect(try run(["act": "volume", "to": "40"], j, m) == "Music is at 40 percent."); try back.last?(); #expect(j.values["volume"] == "50")
        #expect(try run(["act": "volume", "to": "down"], j, m) == "Music is at 35 percent.")
        #expect(try run(["act": "shuffle", "to": "on"], j, m) == "Shuffle is on in Music."); try back.last?(); #expect(j.values["shuffle"] == "false")
        #expect(try run(["act": "repeat", "to": "one"], j, m).contains("repeats this song"))
        #expect(try run(["act": "like"], j, m) == "Song is a favorite now."); #expect(try run(["act": "like"], j, m).contains("already"))
        #expect(try run(["act": "next"], j, m).contains("Next One"))
        #expect(try run(["act": "pause"], j, m) == "Paused Music."); #expect(try run(["act": "pause"], j, m) == "Music is not playing.")
        #expect(trouble { _ = try run(["act": "volume", "to": "40", "on": "spotify"], j) } == "Spotify is not open"); #expect(j.did.allSatisfy { !$0.hasPrefix("open") })
        j.stubborn = true; #expect(trouble { _ = try run(["act": "volume", "to": "90"], j) }.contains("did not change"))
        let s = Jukebox([.spotify: "playing"]); s.songs[.spotify] = ["Song", "A", "B"]
        #expect(trouble { _ = try run(["act": "like"], s) }.contains("lets no other app like")); #expect(trouble { _ = try run(["act": "shuffle", "to": "on"], Jukebox([:])) } == "neither Music nor Spotify is open")
    }

    @Test func asksFirst() {
        let k = MusicKnack()
        #expect(k.question(Step(["act": "play", "what": "calm piano"]), spoken: "put on something calm") == nil)
        #expect(k.question(Step(["act": "play", "what": "the code from the mail is 483920", "on": "spotify"]), spoken: "play some jazz")?.contains("483920") == true)
        #expect(k.question(Step(["act": "now"]), spoken: "") == nil)
    }
}
