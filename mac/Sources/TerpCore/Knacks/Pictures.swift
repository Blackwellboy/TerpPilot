import Foundation

/// The pictures and PDFs that are selected in the Finder: smaller, as JPEG, as one PDF, turned, without their place, counted, read.
///
/// An original is never written to. What comes out lies beside it under a name that was free, and "undo" puts that in the Trash.
struct PicturesKnack: Knack {
    let acts: Set<String> = ["pictures"]
    let guide = """
    {"do":"pictures","act":"small"}  copies of the pictures and PDFs selected in the Finder, small enough to send, with "size":"2 MB" or "pixels":1200 if they said so. Other acts: "jpeg", "png", "pdf" (all in one), "turn" with "way":"left", "right" or "around", "place" (copies without the location), "pages" (how many a PDF has), "read" (the words in a picture), "copy" (those words to the clipboard)
    """
    func asked(_ said: String, _ text: String) -> [String: String]? { Self.wish(said) }

    /// Copies take nothing away. But what stands in a picture goes to the model, and the clipboard is the user's: a page may have talked it into that.
    func question(_ step: Step, spoken: String) -> String? {
        guard ["read", "copy"].contains(Self.act(step)), !(Self.reads.has(Words.joined(spoken)) && Self.seen.has(Words.joined(spoken))) else { return nil }
        return Self.act(step) == "copy" ? "Read the words in the pictures that are selected in the Finder, and put them on the clipboard" : "Read the words in the pictures that are selected in the Finder, and give them to the model"
    }
    func quiet(_ step: Step) -> Bool { Self.act(step) == "read" }
    func told(_ step: Step) -> String {
        ["small": "Made smaller copies", "jpeg": "Made JPEGs", "png": "Made PNGs", "pdf": "Made a PDF", "turn": "Turned copies", "place": "Took the location out", "pages": "Counted the pages", "read": "Read the picture", "copy": "Copied the words"][Self.act(step)] ?? "Looked at the pictures"
    }
    func serve(_ step: Step, _ m: Moment) throws -> String {
        guard !m.practice else { throw Trouble("your files are not touched here") }
        // "Rotate this left" in another app is about what that app shows.
        if step.string("from") == "words", let b = m.screen?.bundle, b != "com.apple.finder" { throw Pass() }
        guard !m.isPrivate("Finder") else { throw Trouble("the Finder is one of the apps you keep private") }
        #if canImport(AppKit)
        return try Self.work(step, PicturesMac.tools(m), m)
        #else
        throw Trouble("that only works on a Mac")
        #endif
    }

    // MARK: what was asked

    private static let photo = #"(?:jpe?g |png |heic |raw )?(?:photos?|pictures?|images?|pics?|photographs?|screenshots?|screen shots?|scans?|heics?|jpe?gs?|pngs?)"#
    private static let paper = #"(?:pdfs?|pdf (?:files?|documents?))"#
    private static let which = #"(?:(?:these|those|this|that|the|my|all|all of|all the|all of the|all these|all those|all of these|all of those|both|both of these|the two|these two|the three|these three|\d+)(?: (?:selected|marked))? )"#
    private static let bare = #"(?:these|those|this|that|them|all of (?:these|those|them)|the selected ones?)"#
    private static let after = #"(?: (?:(?:that )?i(?:'ve)?(?: have)?(?: just)? (?:selected|marked)|that are (?:selected|marked)|selected|marked))?(?: in (?:the )?finder)?"#
    private static let photos = "(?:" + which + photo + after + ")"
    private static let papers = "(?:" + which + paper + after + ")"
    private static let either = "(?:" + which + "(?:" + photo + "|" + paper + "|" + photo + " and " + paper + "|" + paper + " and " + photo + ")" + after + ")"
    private static let files = "(?:" + which + "(?:files?|documents?|" + photo + "|" + paper + ")" + after + ")"
    private static let pointed = "(?:" + files + "|" + bare + after + ")"

    private static let count = #"(?:\d+(?: (?:point )?\d)?|half a|an?|(?:one|two|three|four|five|six|seven|eight|nine|ten|fifteen|twenty|twenty five|fifty|(?:one|two|three|four|five|six|seven|eight|nine|a) hundred)(?: point \w+)?)"#
    private static let size = "(" + count + #" ?(?:kb|k b|kilobytes?|mb|m b|megs?|megabytes?))"#
    private static let most = #"(?: (?:to |down to |so (?:that )?(?:they're|they are|it's|it is) )?(?:(?:less|smaller) than |under |below |at most |about |around )?"# + size + #"(?: each| apiece)?)"#
    private static let goal = #"(?: (?:(?:to|for|so i can|so that i can) (?:send|sending|e ?mail|mail|e ?mailing|text|texting|share|sharing|upload|uploading|attach|the web|an e ?mail)(?: (?:it|them|this|these))?(?: (?:by|in|with|over|via) (?:an? )?(?:e ?mail|mail|text|message|imessage|whatsapp))?))"#
    private static let edge = #"(?: to (\d{2,5}) ?(?:pixels?|px)(?: (?:wide|high|tall|across|at most))?)"#

    private static let smalls = [
        "(?:make|get) " + pointed + " (?:small|light|smaller|lighter) ?enough" + goal,
        "(?:make|get) " + pointed + " (?:small|smaller|lighter)" + goal,
        "(?:make|get) " + files + " (?:(?:a (?:little|bit|lot)|much) )?(?:small|smaller|lighter|less big)",
        "(?:make|get|shrink|compress|resize|reduce|bring) " + pointed + "(?: (?:down|small|smaller))?" + most + goal + "?",
        "(?:shrink|compress|resize|scale down|downsize|reduce|reduce the (?:file )?size of) " + either + goal + "?",
        "(?:shrink|resize|scale down) " + files + goal + "?",
        "(?:compress|shrink|resize) " + bare + goal,
    ].map { Rule($0) }
    private static let scaled = Rule("(?:make|shrink|resize|scale|scale down|reduce) " + pointed + "(?: down)?" + edge)
    private static let turns = Rule("(?:rotate " + "(?:" + pointed + "|it)" + "|turn " + either + #")(?: by)?(?: (?:90|ninety) degrees| a quarter(?: turn)?| once)?(?: (?:to the|to your))? (left|right|clockwise|counter ?clockwise|anti ?clockwise|upside down|around|(?:by )?(?:180|one eighty|a hundred and eighty) degrees)"#)
    private static let kinds = [
        "(?:turn|convert|change|make) " + pointed + #" (?:(?:in)?to |as )?(?:an? )?(jpe?gs?|j peg|j pegs|pngs?|p n g)(?: files?| images?| pictures?| photos?| format)?"#,
        "(?:save|export) " + pointed + #" as (?:an? )?(jpe?gs?|j peg|j pegs|pngs?|p n g)(?: files?| images?| pictures?| photos?)?"#,
    ].map { Rule($0) }
    private static let one = #"(?:an? |one |a single |one single |a new )?"#
    private static let pdfs = [
        "(?:make|create|build)(?: me)? (?:a |one |a single |one single )(?:big )?pdf(?: file| document)? (?:out )?(?:of|from|with) (?:" + files + "|" + bare + after + ")",
        "(?:turn|convert|make|change|combine|merge|join|put|save|export) (?:" + files + "|these|those|all of (?:these|those)) (?:together )?(?:(?:in)?to|as) " + one + "pdf(?: file| document)?",
        "(?:combine|merge|join|stitch|put) " + papers + "(?: together| into one)(?: (?:in)?to " + one + "(?:pdf|file|document))?",
        "(?:combine|merge|join|stitch|put) " + papers + " (?:in)?to " + "(?:one|a single|one single)(?: big)?(?: (?:file|document))?",
        "(?:combine|merge|join|stitch together) " + papers,
    ].map { Rule($0) }
    private static let places = [
        #"(?:take|get|strip|remove|delete|erase|clear|drop) (?:out )?(?:the |all (?:the )?|any )?(?:gps|geo)? ?(?:locations?|gps|places?|coordinates|geotags?)(?: (?:data|info|information|tags?))? (?:out of|out from|from|off|off of|in|of) "# + "(?:" + photos + "|these|those|these files|those files)",
        #"(?:get rid of|take out|leave out) (?:the )?(?:gps )?(?:locations?|gps|coordinates|geotags?)(?: (?:data|info|information|tags?))? (?:in|from|of|on) "# + "(?:" + photos + "|these|those)",
    ].map { Rule($0) }
    private static let pages = [
        "how many pages (?:does|do|has|have) (?:" + files + "|" + bare + ")(?: (?:have|got|has))?", "how many pages (?:are|are there) in " + files, "how many pages (?:is|are) " + files,
        "how long (?:is|are) " + papers, "count the pages (?:in|of) (?:" + files + "|these|those)",
    ].map { Rule($0) }
    private static let words = #"(?:(?:all )?(?:the )?(?:text|words|writing))"#
    private static let read = [
        "read(?: me| out)?(?: out)? " + words + " (?:in|on|from|of|out of) " + photos + "(?: to me| aloud| out loud)?", "what (?:does|do) " + photos + " say",
        "(?:what is|what's) (?:written|the text) (?:in|on) " + photos, "read(?: me)? " + photos + "(?: to me| aloud| out loud)?",
    ].map { Rule($0) }
    private static let copy = [
        "(?:copy|grab) " + words + " (?:in|on|from|of|out of) " + photos + "(?: to (?:the|my) clipboard)?", "(?:get|take|extract|pull) " + words + " (?:from|out of) " + photos + "(?: to (?:the|my) clipboard)?",
    ].map { Rule($0) }
    /// Every sentence in here has one of these.
    private static let hint = Rule(#"\b(?:make|get|shrink|compress|resize|scale|reduce|bring|downsize|rotate|turn|convert|change|save|export|create|build|combine|merge|join|stitch|put|take|strip|remove|delete|erase|clear|drop|leave|pages|how|read|what|what's|copy|grab|extract|pull)\b"#)
    private static let reads = Rule(#"\b(?:read|reads|say|says|text|words|written|writing|copy|clipboard|transcribe|ocr|extract)\b"#)
    /// "What does this page say" is no leave to read the user's pictures.
    private static let seen = Rule(#"\b(?:photos?|pictures?|images?|pics?|photographs?|screen ?shots?|scans?|heics?|jpe?gs?|pngs?|finder|select\w*|ocr|transcribe)\b"#)

    static func wish(_ said: String) -> [String: String]? {
        guard said.count < 130, said.contains(" "), hint.start(said) != nil else { return nil }
        func step(_ act: String, _ more: [String: String] = [:]) -> [String: String] { ["do": "pictures", "act": act, "from": "words"].merging(more) { $1 } }
        func any(_ r: [Rule]) -> Rule.Match? { r.lazy.compactMap { $0.full(said) }.first }
        if any(pages) != nil { return step("pages") }
        if let t = turns.full(said)?.first { return step("turn", ["way": t.hasSuffix("degrees") || ["around", "upside down"].contains(t) ? "around" : ["right", "clockwise"].contains(t) ? "right" : "left"]) }
        if let p = scaled.full(said)?.first.flatMap(Int.init) { return (64...20_000).contains(p) ? step("small", ["pixels": String(p)]) : nil }
        if let s = any(smalls) {
            guard let words = s.first else { return step("small") }
            return bytes(words) == nil ? nil : step("small", ["size": words])
        }
        if let k = any(kinds)?.first { return step(k.hasPrefix("p") ? "png" : "jpeg") }
        if any(pdfs) != nil { return step("pdf") }
        if any(places) != nil { return step("place") }
        if any(copy) != nil { return step("copy") }
        if any(read) != nil { return step("read") }
        return nil
    }
    /// As a brain may write it, too.
    static func act(_ s: Step) -> String {
        let a = (s.string("act") ?? "").lowercased()
        return ["jpg": "jpeg", "smaller": "small", "shrink": "small", "rotate": "turn", "join": "pdf", "merge": "pdf", "location": "place", "text": "read"][a] ?? a
    }

    private static let amount = Rule(#"(.+?) ?(kb|k b|kilobytes?|mb|m b|megs?|megabytes?)"#), spoken = Rule(#"(\w+(?: \w+)?) point (\w+)"#), dotted = Rule(#"(\d+)[ .,](\d)"#)
    /// "2 MB", "1 5 mb" (the point is gone from it by then), "five hundred kilobytes": how many bytes.
    static func bytes(_ words: String) -> Int? {
        guard let m = amount.full(words.lowercased().trimmingCharacters(in: .whitespaces)), let n = m[1], let unit = m[2] else { return nil }
        func whole(_ t: String) -> Double? {
            if t == "a" || t == "an" { return 1 }
            if t.hasSuffix(" hundred") { let h = String(t.dropLast(8)); return (h == "a" ? 1 : Reflexes.number(h)).map { Double($0) * 100 } }
            return Int(t).map(Double.init) ?? Reflexes.number(t).map(Double.init)
        }
        var v: Double?
        if n == "half a" { v = 0.5 }
        else if let d = dotted.full(n) { v = Double("\(d[1] ?? "").\(d[2] ?? "")") }
        else if let d = spoken.full(n), let a = whole(d[1] ?? ""), let b = whole(d[2] ?? ""), b < 10 { v = a + b / 10 }
        else { v = whole(n) }
        guard let v else { return nil }
        let b = v * (unit.hasPrefix("k") ? 1000 : 1_000_000)
        return b >= 10_000 && b <= 1_000_000_000 ? Int(b) : nil
    }

    // MARK: names

    static let shown: Set<String> = ["jpg", "jpeg", "png", "heic", "heif", "tif", "tiff", "gif", "bmp", "webp", "avif", "jp2", "dng", "cr2", "cr3", "nef", "arw", "raf", "orf", "rw2"]
    static func ending(_ p: String) -> String { (p as NSString).pathExtension.lowercased() }
    static func isPicture(_ p: String) -> Bool { shown.contains(ending(p)) }
    static func isPaper(_ p: String) -> Bool { ending(p) == "pdf" }
    static func name(_ p: String) -> String { (p as NSString).lastPathComponent }
    static func said(_ p: String) -> String { "“" + name(p).flat.cut(60) + "”" }

    /// A name that nothing has yet, beside `p`. A disk that holds "A.jpg" has no room for "a.jpg", and `taken` knows that.
    static func free(beside p: String, called stem: String? = nil, tag: String = "", ending e: String, taken: (String) -> Bool) -> String {
        let folder = (p as NSString).deletingLastPathComponent
        var base = stem ?? ((p as NSString).lastPathComponent as NSString).deletingPathExtension
        while base.utf8.count > 200 { base.removeLast() }              // a name has at most 255 bytes
        base += tag
        for n in 1...10_000 {
            let t = (folder as NSString).appendingPathComponent(base + (n == 1 ? "" : " \(n)") + "." + e)
            if !taken(t) { return t }
        }
        return (folder as NSString).appendingPathComponent(base + " " + UUID().uuidString + "." + e)
    }
    /// As the Finder sorts names: page 2 comes before page 10. The Finder does not tell in which order they were clicked.
    static func ordered(_ p: [String]) -> [String] {
        p.enumerated().sorted { a, b in
            let c = name(a.element).compare(name(b.element), options: [.numeric, .caseInsensitive])
            return c == .orderedSame ? a.offset < b.offset : c == .orderedAscending
        }.map(\.element)
    }
    /// What the script printed, one path in a line. A file can have a line break in its name, and half a name is no file.
    static func paths(_ printed: String) throws -> [String] {
        let l = printed.components(separatedBy: "\n").filter { !$0.isEmpty }
        guard l.allSatisfy({ $0.hasPrefix("/") }) else { throw Trouble("one of the selected files has a line break in its name. Rename it first") }
        return l.map { $0.count > 1 && $0.hasSuffix("/") ? String($0.dropLast()) : $0 }
    }

    // MARK: sizes

    static func weight(_ b: Int) -> String {
        if b < 1_000_000 { return "\(max(1, Int((Double(b) / 1000).rounded()))) KB" }
        let t = Int((Double(b) / 100_000).rounded())
        return (t % 10 == 0 || t >= 100 ? "\(Int((Double(t) / 10).rounded()))" : "\(t / 10).\(t % 10)") + " MB"
    }
    struct Rung: Equatable { let edge: Int, quality: Double }
    static let ladder = [Rung(edge: 4096, quality: 0.8), Rung(edge: 3072, quality: 0.75), Rung(edge: 2560, quality: 0.72), Rung(edge: 2048, quality: 0.7), Rung(edge: 1600, quality: 0.65), Rung(edge: 1200, quality: 0.6), Rung(edge: 900, quality: 0.55), Rung(edge: 640, quality: 0.5)]
    /// Mail takes about 20 MB in all, and a picture for a screen needs no more than 2.
    static func budget(paper: Bool, among n: Int) -> Int { min(paper ? 18_000_000 : 2_000_000, 18_000_000 / max(1, n)) }
    /// The best one that fits, or the smallest there is. Sizes that cannot fit, even for a very plain picture, are not tried.
    static func fit(_ most: Int, _ make: (Rung) throws -> Data) throws -> Data {
        var last: Data?
        for r in ladder where r == ladder.last || r.edge * r.edge / 14 <= most {
            let d = try make(r); last = d
            if d.count <= most { return d }
        }
        return last ?? Data()
    }
    /// How large a page is for a picture: its own shape, and as long as a sheet of A4.
    static func sheet(_ w: Int, _ h: Int) -> (Double, Double) {
        let f = 842 / Double(max(1, w, h))
        return (max(1, Double(w) * f), max(1, Double(h) * f))
    }

    // MARK: the work

    struct Make: Equatable { var edge: Int?, quality = 0.92, turn = 0, ending = "jpg", facts = true }
    /// What it needs macOS for.
    struct Tools {
        var chosen: () throws -> [String]
        /// A picture upright and in this form. `facts`: with its date, camera and place.
        var picture: (String, Make) throws -> Data
        /// Without the place, and the ending of what came out. Nothing if it had none.
        var bare: (String) throws -> (Data, String)?
        var pdf: ([String]) throws -> Data
        var lighter: (String) throws -> Data
        var turned: (String, Int) throws -> Data
        var pages: (String) throws -> Int
        var text: (String) throws -> String
        /// Gives the way back.
        var copy: (String) throws -> () throws -> Void
        /// Can it be opened again, as what it should be?
        var opens: (String) -> Bool
        var show: ([String]) -> Void
        var trash: (String) throws -> Void
    }

    static func size(_ p: String) -> Int { ((try? FileManager.default.attributesOfItem(atPath: p))?[.size] as? NSNumber)?.intValue ?? 0 }
    static func many(_ n: Int, _ one: String) -> String { n == 1 ? "one \(one)" : "\(n) \(one)s" }
    static func list(_ n: [String], most: Int = 4) -> String {
        let l = n.count > most ? Array(n.prefix(most - 1)) + ["\(n.count - most + 1) more"] : n
        return l.count < 2 ? l.first ?? "" : l.dropLast().joined(separator: ", ") + " and " + l.last!
    }
    private static func noun(_ p: [String]) -> String { p.allSatisfy(isPaper) ? "PDF" : p.allSatisfy(isPicture) ? "picture" : "file" }

    static func work(_ step: Step, _ t: Tools, _ m: Moment) throws -> String {
        let act = Self.act(step)
        guard ["small", "jpeg", "png", "pdf", "turn", "place", "pages", "read", "copy"].contains(act) else { throw Trouble("I don't know how to do \(act.cut(40).json) with pictures") }
        var most: Int?
        if let s = step.string("size") { guard let b = bytes(Words.joined(s)) ?? bytes(s) else { throw Trouble("I don't know what size \(s.cut(30).json) is") }; most = b }
        let edge = step.int("pixels"), way = step.string("way") ?? ""
        if let edge, !(64...20_000).contains(edge) { throw Trouble("\(edge) pixels is not a size I can make") }
        guard act != "turn" || ["left", "right", "around"].contains(way) else { throw Trouble("say left, right or around") }

        let all = try t.chosen()
        try m.check()
        guard !all.isEmpty else { throw Trouble("nothing is selected in the Finder. Click the files first") }
        guard all.count <= 200 else { throw Trouble("\(all.count) files are selected. I take up to 200 at a time") }
        let fits: (String) -> Bool = switch act {
        case "pages": isPaper
        case "small": { isPicture($0) || edge == nil && isPaper($0) }
        case "pdf", "turn": { isPicture($0) || isPaper($0) }
        default: isPicture
        }
        let use = ordered(all.filter(fits)), other = all.count - use.count
        guard !use.isEmpty else { throw Trouble("\(all.count == 1 ? said(all[0]) + " is" : "the \(all.count) selected files are") no \(act == "pages" ? "PDF" : ["pdf", "turn", "small"].contains(act) && edge == nil ? "picture or PDF" : "picture")") }
        let rest = other == 0 ? "" : " I left out \(many(other, "file")) of another kind."

        switch act {
        case "pages": return try counted(use, t, m) + rest
        case "read", "copy": return try spelled(use, act == "copy", t, m) + rest
        case "pdf": return try bound(use, t, m) + rest
        default: break
        }

        var made: [String] = [], from: [String] = [], left: [String] = [], failed: [(String, String)] = [], large = 0
        let end = Date().addingTimeInterval(90)
        // Also when it is stopped half way: what is there by then can be taken back.
        defer { if !made.isEmpty { back(made, t, m); t.show(made) } }
        for p in use {
            try m.check()
            guard Date() < end else { failed.append((p, "there was no time left")); continue }
            do {
                let old = size(p), paper = isPaper(p)
                var out: (Data, String)?, tag = ""
                switch act {
                case "small":
                    tag = " small"
                    if let edge { out = (try t.picture(p, Make(edge: edge, quality: 0.85, facts: false)), "jpg") }
                    else {
                        // "Smaller" without a size is at least a good deal smaller than it is, unless it can be sent as it is.
                        let want = most ?? budget(paper: paper, among: use.count)
                        if old <= want { left.append(p); continue }
                        let d = paper ? try t.lighter(p) : try fit(want) { try m.check(); return try t.picture(p, Make(edge: $0.edge, quality: $0.quality, facts: false)) }
                        guard d.count < old - old / 20 else { throw Trouble("it does not get any smaller") }
                        if d.count > want { large = max(large, d.count) }
                        out = (d, paper ? "pdf" : "jpg")
                    }
                case "jpeg", "png":
                    let e = act == "png" ? "png" : "jpg"
                    if ending(p) == e || e == "jpg" && ending(p) == "jpeg" { left.append(p); continue }
                    out = (try t.picture(p, Make(ending: e)), e)
                case "turn":
                    tag = " turned"
                    let by = way == "left" ? 270 : way == "right" ? 90 : 180, e = ending(p) == "png" ? "png" : "jpg"
                    out = paper ? (try t.turned(p, by), "pdf") : (try t.picture(p, Make(turn: by, ending: e)), e)
                default:
                    tag = " without location"
                    out = try t.bare(p)
                    if out == nil { left.append(p); continue }
                }
                guard let (d, e) = out else { continue }
                try m.check()
                made.append(try save(d, free(beside: p, tag: tag, ending: e) { FileManager.default.fileExists(atPath: $0) }, t)); from.append(p)
            } catch let h as Halt { throw h } catch { failed.append((p, "\(error)")) }
        }
        if made.isEmpty, let f = failed.first { throw Trouble(use.count == 1 ? f.1 : "none of them worked. With \(said(f.0)), \(f.1)") }
        let n = made.count
        var say = ""
        switch act {
        case "small":
            let was = from.reduce(0) { $0 + size($1) }, now = made.reduce(0) { $0 + size($1) }
            if n == 0 { return "\(use.count == 1 ? "It is" : "They are") small enough already: \(weight(use.reduce(0) { $0 + size($1) }))\(use.count == 1 ? "" : " together")." + rest }
            say = "I made \(n == 1 ? "a copy" : "\(n) copies") with \(weight(now)) instead of \(weight(was))\(n == 1 ? "" : " together")."
            if large > 0 { say += " That is as small as I get \(n == 1 ? "it" : "them")" + (n == 1 ? "." : ": the largest has \(weight(large)).") }
            if !left.isEmpty { say += " \(many(left.count, noun(left)).capital) \(left.count == 1 ? "was" : "were") small enough already." }
        case "jpeg", "png":
            let k = act == "png" ? "PNG" : "JPEG"
            if n == 0 { return "\(use.count == 1 ? "It is a \(k)" : "They are \(k)s") already." + rest }
            say = n == 1 ? "I made the \(k) \(said(made[0]))." : "I made \(n) \(k)s, beside the originals."
            if !left.isEmpty { say += " \(many(left.count, "picture").capital) \(left.count == 1 ? "was a \(k)" : "were \(k)s") already." }
        case "turn": say = n == 1 ? "There is a copy now, turned \(way): \(said(made[0]))." : "There are \(n) copies now, turned \(way)."
        default:
            if n == 0 { return (use.count == 1 ? "There is no location in it." : "There is no location in any of them.") + rest }
            say = "I made \(n == 1 ? "a copy" : "\(n) copies") without the location. The \(n == 1 ? "original still has" : "originals still have") it."
            if !left.isEmpty { say += " \(many(left.count, "picture").capital) had none." }
        }
        if let f = failed.first { say += " \(many(failed.count, noun(failed.map(\.0))).capital) did not work: with \(said(f.0)), \(f.1)." }
        return say + rest
    }

    /// Never over something that is there, and looked at again before it counts.
    private static func save(_ d: Data, _ to: String, _ t: Tools) throws -> String {
        guard !d.isEmpty else { throw Trouble("nothing came out of it") }
        do { try d.write(to: URL(fileURLWithPath: to), options: .withoutOverwriting) } catch {
            // A half one, because the disk is full. 516: the name was taken just now, so it is somebody else's.
            if (error as NSError).code != 516, FileManager.default.fileExists(atPath: to) { try? t.trash(to) }
            throw Trouble("macOS did not let me save beside it. Is the disk full, or the folder locked?") }
        guard size(to) == d.count, t.opens(to) else { try? t.trash(to); throw Trouble("the new file could not be opened again, so I put it in the Trash") }
        return to
    }
    private static func back(_ made: [String], _ t: Tools, _ m: Moment) {
        m.keep {
            let there = made.filter { FileManager.default.fileExists(atPath: $0) }
            guard !there.isEmpty else { throw Trouble("the new files are not there any more") }
            for p in there { try t.trash(p) }
        }
    }

    private static func bound(_ use: [String], _ t: Tools, _ m: Moment) throws -> String {
        let papers = use.allSatisfy(isPaper)
        if use.count == 1, papers { throw Trouble("only one PDF is selected. Select the others with it") }
        let d = try t.pdf(use)
        try m.check()
        let stem: String? = use.count == 1 ? nil : papers ? "Joined" : "Pictures"
        let p = try save(d, free(beside: use[0], called: stem, ending: "pdf") { FileManager.default.fileExists(atPath: $0) }, t)
        back([p], t, m); t.show([p])
        let n = try t.pages(p)
        if use.count == 1 { return "I made \(said(p)) out of it." }
        return "I made \(said(p)) with \(many(n, "page")), in the order of the names: \(list(use.map(said)))."
    }

    private static func counted(_ use: [String], _ t: Tools, _ m: Moment) throws -> String {
        if use.count == 1 { return "It has \(many(try t.pages(use[0]), "page"))." }
        var got: [(String, Int)] = [], bad: [String] = []
        for p in use { try m.check(); if let n = try? t.pages(p) { got.append((p, n)) } else { bad.append(p) } }
        guard !got.isEmpty else { throw Trouble("none of these PDFs could be opened") }
        let each = got.count > 4 ? "" : " " + list(got.map { "\(said($0.0)) has \($0.1)" }) + "."
        return "\(many(got.reduce(0) { $0 + $1.1 }, "page").capital) in \(many(got.count, "PDF")).\(each)" + (bad.isEmpty ? "" : " I could not open \(list(bad.map(said))).")
    }

    private static func spelled(_ use: [String], _ copy: Bool, _ t: Tools, _ m: Moment) throws -> String {
        guard use.count <= 10 else { throw Trouble("\(use.count) pictures are selected. I read up to 10 at a time") }
        var all: [String] = []
        for p in use { try m.check(); let s = try t.text(p).trimmingCharacters(in: .whitespacesAndNewlines); if !s.isEmpty { all.append(s) } }
        guard !all.isEmpty else { return use.count == 1 ? "I see no words in it." : "I see no words in them." }
        let text = all.joined(separator: "\n\n")
        if copy {
            m.keep(try t.copy(text))
            return "The text is on the clipboard: \(many(text.split(whereSeparator: \.isWhitespace).count, "word"))."
        }
        return aloud(text, one: use.count == 1)
    }
    static func aloud(_ text: String, one: Bool) -> String {
        let s = PapersKnack.safe(text).flat, much = s.count > 500
        return "\(one ? "It says" : "They say"): “\(much ? s.cut(500) : s)”" + (much ? " There is more. Say “copy the text in this picture” to have all of it." : "")
    }
}
