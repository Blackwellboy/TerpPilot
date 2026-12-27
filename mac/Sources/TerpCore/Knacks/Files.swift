import Foundation

/// Only the totals of a direct local count. The place is one of the built-in
/// folder names. No path, file name or text supplied by a model travels here.
public struct FolderCount: Equatable, Sendable {
    public let files: Int
    public let folders: Int
    public let place: String
    public init?(files: Int, folders: Int, place: String) {
        guard files >= 0, folders >= 0, FilesKnack.countPlaces.contains(place) else { return nil }
        self.files = files; self.folders = folders; self.place = place
    }
    public var totals: String {
        "\(files) \(files == 1 ? "file" : "files")  ·  \(folders) \(folders == 1 ? "folder" : "folders")"
    }
}

/// The newest screenshot or download, a download that is still coming in, what is selected in the Finder, new folders, and disks.
/// Nothing is ever written over or deleted, and what could start a program is only shown in the Finder.
public struct FilesKnack: Knack {
    /// What touches the Mac. The tests bring their own.
    let own: FilesHand?
    public init() { own = nil }
    init(hand: FilesHand) { own = hand }

    public let acts: Set<String> = ["files"]
    public let guide = """
    {"do":"files","act":"open","which":"download"}   the newest one in Downloads. Or "which":"screenshot" or "recording". With "kind":"pdf|picture|video|sound|zip|spreadsheet|presentation|document" and "when":"today|yesterday|monday" if they say so, "show":true to only select it in the Finder
    {"do":"files","act":"downloading"}  is a download done? {"do":"files","act":"wait"} opens it as soon as it is there
    {"do":"files","act":"zip"}  what is selected in the Finder. Also duplicate, path (copies it), size, trash, and rename with "name":"Budget"
    {"do":"files","act":"folder","name":"Taxes","where":"desktop|downloads|documents|here"}   a new folder. "with":"selected" puts what is selected into it
    {"do":"files","act":"eject","name":""}  a disk
    """

    // MARK: the words

    private static let cue = Rule(#"\b(?:screen ?shots?|screen (?:shots?|grab|capture|recording)|download(?:ed|ing|s)?|zip|compress|duplicate|copy|rename|name|folder|how (?:big|large|heavy|much|many)|count|size|trash|bin|delete|throw|eject|unmount|safely)\b"#)
    private static let folderPlaces = ["desktop", "downloads", "documents"]
    fileprivate static let countPlaces = folderPlaces + ["pictures", "movies", "music", "home"]
    // The polite form and the direct question use the same folder list.
    // Each answer gives the separate file and folder totals, never names.
    private static let countItems = #"(?:files(?: and folders)?|folders(?: and files)?)"#
    private static let counts = Rule("(?:(?:tell me )?how many \(countItems) (?:are(?: there)?|(?:do )?i have)|count (?:the )?\(countItems)) (?:on (?:my |the )?(desktop)|in (?:my |the )?(\(countPlaces.joined(separator: "|")))(?: folder)?)")
    private static let pathSyntax = Rule(#"[/\\:~]|\.\p{L}"#)
    static let countReceipt = "Counted the files"
    static func isCount(_ step: [String: String]?) -> Bool { step?["do"] == "files" && step?["act"] == "count" }
    private static let thing = #"(?:files?|folders?|items?|things?|ones?|documents?|pdfs?|pictures?|photos?|images?|videos?|screenshots?|selection)"#
    private static let these = "(?:(?:this|these|those|that)(?: \(thing))?|the selected \(thing)|the selection|(?:the \(thing) )?(?:that )?i(?:'ve| have)? selected)"
    private static let any = "(?:it|them|\(these))"
    private static let finder = "( (?:in|from) (?:the )?finder)?"
    private static let zips = Rule("(?:zip|compress)(?: up)? \(any)(?: up)?(?: (?:in|into|to|as) (?:an? |one )?(?:single )?(?:zip|zip file|archive))?\(finder)(?: (?:and (?:call|name) (?:it|them)|called|named|as) (.+))?|(?:make|create) an? (?:zip|zip file|archive) (?:of|from|with|out of) \(any)\(finder)(?: (?:and (?:call|name) it|called|named) (.+))?|put \(any) (?:in|into) an? (?:new )?(?:zip|zip file|archive)\(finder)(?: (?:called|named) (.+))?")
    private static let shrinks = Rule(#"^compress (?!.*\b(?:zip|archive)\b).*\b(?:pdfs?|pictures?|photos?|images?|screenshots?)\b"#)
    private static let doubles = Rule("(?:duplicate|make (?:a |another )?(?:copy|duplicate) of) \(any)\(finder)")
    private static let paths = Rule("copy (?:(?:the |its |their )?(?:full |file )*paths?(?: (?:of|to|for|from) \(any))?|(?:this|that|the) (?:file|folder)(?:'?s)? (?:full )?path)\(finder)(?: to (?:the |my )?clipboard)?")
    private static let sizes = Rule("(?:how (?:big|large|heavy) (?:is|are) (?:they|\(any))|what(?:'s| is) the (?:file )?size of \(any)|what size (?:is|are) (?:they|\(any))|how much space (?:does|do) (?:they|\(any)) take(?: up)?)\(finder)")
    private static let trashes = Rule("(?:move|put|throw|send|drag) \(these)\(finder) (?:to|in|into) (?:the )?(?:trash|bin|trash can)|(?:trash|delete|bin) \(these)\(finder)|throw \(these)\(finder) away")
    private static let renames = Rule("rename(?: \(any))?\(finder) (?:to|as) (.+)|change the (?:file )?name of \(any)\(finder) to (.+)")

    private static let latest = "(?:the |my )?(?:very )?(?:latest|last|newest|most recent)", day = "(?:today|this morning|yesterday|last night|(?:on |last )?(?:monday|tuesday|wednesday|thursday|friday|saturday|sunday))"
    private static let look = #"(open(?: up)?|show(?: me)?|pull up|bring up|let me see|look at|reveal|find|where(?:'s| is))"#
    private static let shot = "(screen ?shot|screen (?:grab|capture|recording))"
    private static let type = "(pdf|picture|photo|image|video|movie|song|zip|zip file|spreadsheet|excel file|presentation|document|word document|file|thing)"
    /// Each with the verb first. The other groups are told apart by what they say.
    private static let opens = [
        "\(look) \(latest) \(shot)(?: (?:that )?i (?:took|made))?", "\(look) (?:the|my) \(shot) (?:that )?i(?:'ve| have)?(?: just)? (?:took|taken|made)(?: (\(day)))?", "\(look) (?:the|my) \(shot) from (\(day))",
        "\(look) \(latest) (?:\(type) )?download", "\(look) \(latest) downloaded \(type)", "\(look) \(latest) \(type) (?:(?:in|from) (?:my |the )?downloads(?: folder)?|(?:that )?i(?:'ve| have)? downloaded)",
        "\(look) (?:the|my|that) \(type) (?:that )?i(?:'ve| have)?(?: just)? downloaded(?: (?:just now|(\(day))))?", "\(look) what i(?:'ve| have)?(?: just)? downloaded(?: (\(day)))?", "\(look) (?:the|my) download from (\(day))", "\(look) (yesterday|today)'?s download",
    ].map { Rule($0 + "( in (?:the )?finder)?") }
    private static let landed = Rule(#"open the download that (?:has )?just (?:finished|came in|arrived)"#)
    private static let shots = Rule(shot), types = Rule(type), days = Rule(day), latestOne = Rule("(?:trash|delete) \(latest) (?:\(shot)|(download))|(?:move|put|throw) \(latest) (?:\(shot)|(download)) (?:to|in|into) (?:the )?(?:trash|bin)")

    private static let ready = #"(?:it(?:'s| is| has)?|that(?:'s| is| has)?)(?: (?:there|here|done|finished|ready|complete|completed|in|arrived|landed|finished downloading|done downloading))?"#
    private static let isDone = Rule(#"(?:is|has) (?:the|my|that|this) (?:file )?download (?:already |yet )?(?:done|finished|ready|complete|completed|there|here|through|still (?:running|going))(?: yet)?|(?:are|have) (?:the|my|those|these) downloads (?:all )?(?:done|finished|ready|complete)(?: yet)?|did (?:the|my|that) download (?:finish|complete|work)(?: yet)?|is (?:it|that|the file|that file) (?:done|finished|still) downloading(?: yet)?|how far (?:is|along is) (?:the|my|that) download"#)
    private static let wait = Rule("open (?:the|my|that|this) (?:download|download file|file i'm downloading) (?:when|once|as soon as) \(ready)|(?:when|once|as soon as) (?:the|my|that|this) download(?:'s| is| has)? (?:there|here|done|finished|ready|complete|in),? open (?:it|that)")
    private static let unwait = Rule(#"(?:don't|do not|never mind|stop waiting to|no need to) open(?:ing)? (?:the|my|that) download(?: (?:when|once) .+)?|stop waiting for (?:the|my|that) download"#)

    private static let head = "(?:(?:make|create|add|set up)(?: me)? (?:an? |another )?(?:new |empty )*|new )folder"
    private static let spot = "(?:on|in|inside|to) (?:my |the )?(desktop|downloads|documents)(?: folder)?", called = "(?:called|named|with the name|and (?:call|name) it)", within = "(?: (?:in it|inside|inside it))?"
    private static let gathers = [
        "\(head) (?:with|from|out of|for|containing|of) \(any)\(within)\(finder) \(called) (.+)", "\(head) \(called) (.+?) (?:with|from|containing|for) \(any)\(within)\(finder)", "(?:put|move) \(any)\(finder) (?:in|into) an? (?:new )?folder \(called) (.+)",
    ].map { Rule($0) }
    private static let named1 = Rule("\(head) \(called) (.+?) \(spot)"), named2 = Rule("\(head) \(spot) \(called) (.+)|on (?:my |the )?(desktop) (?:make|create|add) (?:a )?(?:new )?folder \(called) (.+)")
    private static let bareFolder = Rule("(?:make|create|add)(?: me)? (?:an? |another )?(?:new |empty )*folder \(spot)"), hereFolder = Rule("\(head) \(called) (.+?)(?: (?:in )?here| in this folder)?")
    /// "Called notes in my projects folder", "called trips in Notes": the place is one this knack does not know.
    private static let elsewhere = Rule(#"\b(?:in|on|inside|under|into) (?:my|the|this|that|here)\b|\bin (?:notes|mail|gmail|chrome|safari|outlook|reminders|photos|music|bookmarks|dropbox|onedrive|google drive|drive|icloud(?: drive)?)$"#)

    private static let ejects = Rule(#"(?:eject|unmount|safely (?:eject|remove))(?: (?:the|my|this|that|all(?: (?:the|my))?))?(?: (.+?))?"#), everyDisk = Rule(#"\b(?:all|everything)\b"#)
    private static let someDisk = Rule(#"(?:external |usb |thumb |flash |hard |memory )*(?:disks?|drives?|sticks?|cards?|sd cards?|usb|ssd|volumes?|disk images?|images?|installer|dmg|cd|dvd|it|that|this|one)"#)

    /// What is no name but a wish: "rename this to something shorter".
    private static let vague = Rule(#"^(?:something|anything|whatever|what|a (?:better|shorter|good|new|different)|its|the (?:same|title|date|first|name|current)|match|today|the date|be|have)\b|^(?:it|this|that|these|them|the|a|an|my)$|\b(?:the|a|an|to|of|and|or|for|with|my|called)$"#)
    private static let ending = Rule(#" (?:dot|point) ([a-z0-9]{2,4})$"#)
    /// The name as it was heard, with its capitals and its dots, or nothing.
    static func name(_ said: String?, _ text: String) -> String? {
        guard let said, !said.isEmpty, !vague.has(said), !Reflexes.goesOn(text) else { return nil }
        let want = Words.clean(said), all = text.split(whereSeparator: \.isWhitespace).map(String.init)
        guard want.count <= 10 else { return nil }
        var got = said
        outer: for i in all.indices.reversed() {
            for j in stride(from: all.count, to: i, by: -1) where Words.clean(all[i..<j].joined(separator: " ")) == want { got = all[i..<j].joined(separator: " "); break outer }
        }
        got = got.trimmingCharacters(in: CharacterSet(charactersIn: " \"“”‘’',.!?;:"))
        if let m = ending.find(got.lowercased()), let e = m[1], known.contains(e) { got = String(got.dropLast(e.count + 5 + (got.lowercased().hasSuffix("point " + e) ? 2 : 0))) + "." + e }
        return clean(got)
    }
    /// A name that can stand in a folder: no slashes, nothing invisible, not hidden, not endless.
    static func clean(_ raw: String) -> String? {
        var t = visible(raw).replacingOccurrences(of: "/", with: "-").replacingOccurrences(of: ":", with: "-").trimmingCharacters(in: .whitespaces)
        while t.hasPrefix(".") { t.removeFirst() }
        t = t.trimmingCharacters(in: .whitespaces)
        return t.isEmpty || t.utf8.count > 200 ? nil : t
    }
    /// One line without signs that nobody sees: some of them turn "gpj.exe" around.
    static func visible(_ t: String) -> String {
        var out = String.UnicodeScalarView()
        out.append(contentsOf: t.unicodeScalars.map { $0.properties.generalCategory == .control ? " " : $0 }.filter { $0.properties.generalCategory != .format })
        return String(out).flat
    }

    public func asked(_ said: String, _ text: String) -> [String: String]? {
        guard Self.cue.has(said), said.count < 160 else { return nil }
        func step(_ act: String, _ more: [String: String?] = [:]) -> [String: String] { more.reduce(into: ["do": "files", "act": act]) { if let v = $1.value { $0[$1.key] = v } } }
        func far(_ m: Rule.Match) -> String? { m.groups.dropFirst().contains { $0?.hasSuffix("finder") == true && $0?.hasPrefix(" ") == true } ? "yes" : nil }
        func rest(_ m: Rule.Match) -> [String] { m.groups.dropFirst().compactMap { $0 }.filter { !($0.hasPrefix(" ") && $0.hasSuffix("finder")) } }

        // Keep “on this page” and check the original punctuation. Otherwise
        // “/home” and “Downloads/folder” turn into names of standard folders.
        if !Self.pathSyntax.has(text), let m = Self.counts.full(Reflexes.civil(text)) {
            return step("count", ["where": m.first])
        }
        if Self.landed.full(said) != nil { return step("open", ["which": "finished"]) }
        for r in Self.opens {
            guard let m = r.full(said), let verb = m[1] else { continue }
            let other = Array(rest(m).dropFirst())
            let s = other.first { Self.shots.full($0) != nil }, d = other.first { Self.days.full($0) != nil }, t = other.first { Self.types.full($0) != nil }
            let show = far(m) != nil || ["reveal", "find", "where"].contains { verb.hasPrefix($0) }
            return step("open", ["which": s == nil ? "download" : s!.hasSuffix("recording") ? "recording" : "screenshot", "kind": t.flatMap(Self.kind), "when": d.map(Self.date), "show": show ? "yes" : nil])
        }
        if Self.isDone.full(said) != nil { return step("downloading") }
        if Self.wait.full(said) != nil { return step("wait") }
        if Self.unwait.full(said) != nil { return step("wait", ["off": "yes"]) }
        if let m = Self.latestOne.full(said) { let w = m.first ?? ""; return step("trash", ["which": w == "download" ? w : w.hasSuffix("recording") ? "recording" : "screenshot"]) }
        if let m = Self.trashes.full(said) { return step("trash", ["finder": far(m)]) }
        if let m = Self.doubles.full(said) { return step("duplicate", ["finder": far(m)]) }
        if let m = Self.paths.full(said) { return step("path", ["finder": far(m)]) }
        if let m = Self.sizes.full(said) { return step("size", ["finder": far(m)]) }
        // "Compress this PDF" is meant to make it smaller, and the pictures do that.
        if let m = Self.zips.full(said), !Self.shrinks.has(said) {
            guard let n = rest(m).first else { return step("zip", ["finder": far(m)]) }
            return Self.name(n, text).map { step("zip", ["finder": far(m), "name": $0]) }
        }
        if let m = Self.renames.full(said) { return Self.name(rest(m).first, text).map { step("rename", ["finder": far(m), "name": $0]) } }
        for r in Self.gathers { if let m = r.full(said) { return Self.name(rest(m).first, text).map { step("folder", ["with": "selected", "finder": far(m), "name": $0]) } } }
        if let m = Self.named2.full(said) { let g = rest(m); return g.count < 2 ? nil : Self.name(g[1], text).map { step("folder", ["where": g[0], "name": $0]) } }
        if let m = Self.named1.full(said) { let g = rest(m); return g.count < 2 || Self.elsewhere.has(g[0]) ? nil : Self.name(g[0], text).map { step("folder", ["where": g[1], "name": $0]) } }
        if let m = Self.bareFolder.full(said) { return step("folder", ["where": m[1]]) }
        if let m = Self.hereFolder.full(said), let n = m[1] { return Self.elsewhere.has(n) ? nil : Self.name(n, text).map { step("folder", ["where": "here", "name": $0]) } }
        if let m = Self.ejects.full(said) {
            let n = m[1] ?? ""
            if Self.everyDisk.has(said) { return n.isEmpty || n == "everything" || Self.someDisk.full(n) != nil ? step("eject", ["all": "yes"]) : nil }
            if n.isEmpty || Self.someDisk.full(n) != nil { return step("eject") }
            return n.split(separator: " ").count > 4 || Rule(#"\b(?:and|then|from|when|in)\b"#).has(n) ? nil : step("eject", ["name": n])
        }
        return nil
    }

    // MARK: kinds and days

    private static let kinds: [String: Set<String>] = [
        "pdf": ["pdf"], "picture": ["png", "jpg", "jpeg", "heic", "heif", "gif", "tiff", "tif", "webp", "bmp", "avif", "psd"], "video": ["mov", "mp4", "m4v", "webm", "mkv", "avi"],
        "sound": ["mp3", "m4a", "wav", "aiff", "aif", "flac", "ogg", "aac"], "zip": ["zip", "gz", "tgz", "7z", "rar", "tar"], "spreadsheet": ["xlsx", "xls", "csv", "tsv", "numbers", "ods"],
        "presentation": ["pptx", "ppt", "key", "odp"], "document": ["pdf", "docx", "doc", "pages", "txt", "rtf", "rtfd", "md", "odt", "epub"],
    ]
    /// What is plainly something to read, see or hear. Everything else may start a program, so it is only shown.
    private static let harmless = kinds.values.reduce(into: Set<String>()) { $0.formUnion($1) }
    private static let known = harmless.union(["html", "htm", "json", "xml", "svg", "dmg", "pkg", "app", "swift", "js", "css", "ics", "docm", "xlsm", "sh"])
    static func kind(_ w: String) -> String? {
        ["photo": "picture", "image": "picture", "movie": "video", "song": "sound", "zip file": "zip", "excel file": "spreadsheet", "word document": "document", "file": nil, "thing": nil][w] ?? (kinds[w] == nil ? nil : w)
    }
    static func date(_ w: String) -> String {
        ["this morning": "today", "last night": "yesterday"][w] ?? String(w.split(separator: " ").last ?? "")
    }
    /// Did it come on that day? A weekday is the last one of that name, and today counts.
    static func on(_ day: String, _ at: Date, now: Date, _ cal: Calendar = .current) -> Bool {
        if day == "today" { return cal.isDate(at, inSameDayAs: now) }
        if day == "yesterday" { return cal.date(byAdding: .day, value: -1, to: now).map { cal.isDate(at, inSameDayAs: $0) } ?? false }
        guard let n = ["sunday", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday"].firstIndex(of: day) else { return false }
        let back = (cal.component(.weekday, from: now) - 1 - n + 7) % 7
        return cal.date(byAdding: .day, value: -back, to: now).map { cal.isDate(at, inSameDayAs: $0) } ?? false
    }

    // MARK: what is asked first

    // Only the local match above can name a folder to enumerate. The source
    // comes from Pilot, never from a field supplied by a model.
    public func ready(_ step: Step, _ m: Moment, heard: Bool) throws -> Step {
        if step.string("act") == "count", !heard { throw Trouble("only the user can ask for a file count directly") }
        return step
    }
    public func quiet(_ step: Step) -> Bool { step.string("act") == "count" }

    private static let cues: [String: Rule] = [
        "open": #"\b(?:download\w*|screen ?(?:shots?|grabs?|captures?|recordings?)|recordings?|files?|pdfs?|pictures?|photos?|images?|videos?|movies?|songs?|zips?|spreadsheets?|presentations?|documents?)\b"#, "wait": #"\bdownload"#, "zip": #"\b(?:zip|compress|archive)"#, "duplicate": #"\b(?:duplicate|cop(?:y|ies)|again|twice)"#,
        "path": #"\bpaths?\b"#, "rename": #"\b(?:rename|name|call)"#, "folder": #"\bfolders?\b"#, "eject": #"\b(?:eject|unmount|safely)|\b(?:remove|unplug|disconnect|pull)\b.*\b(?:disks?|drives?|sticks?|cards?|usb|ssd)\b"#,
    ].mapValues { Rule($0) }
    private static let gathered = Rule(#"\b(?:with|these|those|them|put|move|select\w*)\b"#), inFinder = Rule(#"\b(?:finder|files?|folders?|select\w*)\b"#)
    /// The Trash always. The rest only when the user's words do not say it, because then a page may have talked a model into it.
    public func question(_ step: Step, spoken: String) -> String? {
        let act = step.string("act") ?? "", hand = own ?? FilesHand.real
        hand?.shown.put([])
        if act == "trash" {
            guard let h = hand else { return nil }
            // Without names there is no question, and without the question `serve` moves nothing.
            guard let all = try? targets(step, h, stopped: { false }), !all.isEmpty else { return nil }
            h.shown.put(all.map(Self.mark))
            return "Move \(all.count == 1 ? "" : "\(all.count) things ")to the Trash" + Self.origin(all, h.home) + ": " + all.map { p in
                let inside = Self.isFolder(p) && !h.package(p) ? (try? FileManager.default.contentsOfDirectory(atPath: p))?.filter { $0 != ".DS_Store" }.count : nil
                return Self.quote(p, 160) + (inside.map { " (a folder with \($0) \($0 == 1 ? "thing" : "things") in it)" } ?? "")
            }.joined(separator: ", ")
        }
        guard let cue = Self.cues[act] else { return nil }
        let said = Words.joined(spoken), name = step.string("name").flatMap(Self.clean) ?? "", foreign = !Set(Words.clean(name)).isSubset(of: Words.clean(spoken))
        // Words that ask for one thing are no yes to more: the selected files as well, all of the disks, or the Finder behind another app.
        let gather = step.string("with") == "selected", more = gather && !Self.gathered.has(said) || step.on("all") && !Self.everyDisk.has(said) || step.on("finder") && !Self.inFinder.has(said)
        guard !cue.has(said) || foreign || more else { return nil }
        // By name where it can be, and then only these: another thing may be selected by the time of the yes.
        var these = "what is selected in the Finder"
        if gather || ["zip", "duplicate", "path", "rename"].contains(act), let h = hand, let all = try? targets(step, h, stopped: { false }) {
            h.shown.put(all.map(Self.mark))
            these = all.map { Self.quote($0, 160) }.joined(separator: ", ") + Self.origin(all, h.home)
        }
        switch act {
        case "open": return "Open the newest \(step.string("kind") ?? "") \(step.string("which") ?? "download")".flat.cut(80)
        case "wait": return step.on("off") ? nil : "Open the download as soon as it is there"
        case "zip": return "Make a zip of \(these)" + (name.isEmpty ? "" : ", called “\(name)”")
        case "duplicate": return "Duplicate \(these)"
        case "path": return "Put the path of \(these) on the clipboard"
        case "rename": return "Rename \(these) to “\(name)”"
        case "folder": return "Make a folder called “\(name.isEmpty ? "untitled folder" : name)”" + (gather ? " and move \(these) into it" : "")
        default: return "Eject " + (step.on("all") ? "all disks" : name.isEmpty ? "the disk" : "“\(name)”")
        }
    }
    private static func origin(_ all: [String], _ home: URL) -> String {
        let from = Set(all.map { ($0 as NSString).deletingLastPathComponent })
        return from.count == 1 ? " from \(from.first == home.path ? "your home folder" : quote(from.first!, 80))" : " from \(from.count) folders"
    }

    public func told(_ step: Step) -> String {
        let n = (step.string("name") ?? "").flat.cut(48)
        switch step.act == "files" ? step.string("act") ?? "" : "" {
        case "open": return step.on("show") ? "Showed the newest \(step.string("which") ?? "download")" : "Opened the newest \(step.string("which") ?? "download")"
        case "downloading": return "Looked at the downloads"
        case "wait": return step.on("off") ? "Stopped waiting for the download" : "Waits for the download"
        case "zip": return "Made a zip"
        case "duplicate": return "Duplicated it"
        case "path": return "Copied the path"
        case "size": return "Looked at the size"
        case "count": return Self.countReceipt
        case "trash": return "Moved it to the Trash"
        case "rename": return "Renamed it to \(n)"
        case "folder": return "Made a folder" + (n.isEmpty ? "" : " called \(n)")
        case "eject": return "Ejected " + (n.isEmpty ? "the disk" : n)
        default: return "Files"
        }
    }

    // MARK: the doing

    private func hand(_ m: Moment) throws -> FilesHand {
        if let own { return own }
        guard !m.practice, let h = FilesHand.real else { throw Trouble("that only works on a Mac") }
        return h
    }

    public func serve(_ step: Step, _ m: Moment) throws -> String {
        let h = try hand(m)
        try m.check()
        switch step.string("act") ?? "" {
        case "open": return try open(step, h, m)
        case "downloading": return try downloading(h, m)
        case "wait": return try later(step, h, m)
        case "count": return try count(step, h, m)
        case "folder": return try folder(step, h, m)
        case "eject": return try eject(step, h, m)
        case "trash":
            let was = h.shown.take(), all = try targets(step, h, stopped: m.stopped, m.isPrivate)
            guard !was.isEmpty else { throw Trouble("I could not show you what it is, so I moved nothing") }
            guard was == all.map(Self.mark) else { throw Trouble("something else is selected by now, so I moved nothing") }
            var gone: [String] = []
            for p in all {
                try m.check()
                do {
                    let there = try h.trash(p)
                    m.keep { try Self.free(p); try h.untrash(there, p); guard Self.exists(p) else { throw Trouble("\(Self.quote(p)) did not come back. It is still in the Trash") } }
                    guard !Self.exists(p) else { throw Trouble("\(Self.quote(p)) is still there") }
                    gone.append(p)
                } catch let e as Halt { throw e } catch {
                    let why = "\(Self.quote(p)) could not be moved to the Trash"
                    if gone.isEmpty { throw Trouble(why) }; throw Unsure("\(gone.count) of \(all.count) went to the Trash, but \(why)")
                }
            }
            return Self.count(gone, "is", "are") + " in the Trash."
        case "size":
            let all = try targets(step, h, stopped: m.stopped, m.isPrivate), late = Date().addingTimeInterval(8)
            var sum: Int64 = 0, whole = true
            for p in all { let w = try Self.weigh(p, until: late, m.check); sum += w.bytes; whole = whole && w.whole }
            return Self.count(all, "is", "are together") + (whole ? " " : " more than ") + Self.size(sum) + (whole ? "." : ". I stopped counting there.")
        case "path":
            let all = try targets(step, h, stopped: m.stopped, m.isPrivate)
            guard h.clip(all.joined(separator: "\n")) else { throw Trouble("the clipboard did not take it") }
            // What was on it may have been a password, so it is not looked at.
            m.keep { throw Trouble("I didn't look at what was on the clipboard before, so I can't put it back") }
            return all.count == 1 ? "The path of \(Self.quote(all[0])) is on the clipboard." : "\(all.count) paths are on the clipboard."
        case "duplicate":
            let all = try targets(step, h, stopped: m.stopped, m.isPrivate)
            try Self.fits(all, 10_000_000_000, m)
            var made: [String] = []
            for p in all {
                try m.check()
                let to = Self.unused(p, " copy", folder: Self.isFolder(p) && !h.package(p))
                try Self.making(to, h, "copy \(Self.quote(p))") { try FileManager.default.copyItem(atPath: p, toPath: to) }
                m.keep { _ = try h.trash(to) }
                made.append(to)
            }
            return all.count == 1 ? "The copy is called \(Self.quote(made[0]))." : "I made copies of \(all.count) things."
        case "zip": return try zip(step, h, m)
        case "rename": return try retitle(step, h, m)
        default: throw Trouble("I don't know how to do \((step.string("act") ?? "").cut(40).json) with files")
        }
    }

    private static func place(_ at: String, _ h: FilesHand) -> URL {
        if at == "home" { return h.home }
        return at == "downloads" ? h.downloads : h.home.appendingPathComponent(at.capitalized)
    }
    private func count(_ step: Step, _ h: FilesHand, _ m: Moment) throws -> String {
        guard let at = step.string("where"), Self.countPlaces.contains(at) else { throw Trouble("say which of your folders to count") }
        let name = at == "desktop" ? "your desktop" : "your \(at) folder", keys: Set<URLResourceKey> = [.isDirectoryKey, .isSymbolicLinkKey]
        let folder = Self.place(at, h).resolvingSymlinksInPath()          // Downloads may be a link to another disk
        var files = 0, folders = 0
        let all = try Self.doing("read \(name)") {
            do { return try FileManager.default.contentsOfDirectory(at: folder, includingPropertiesForKeys: Array(keys), options: .skipsHiddenFiles) } catch CocoaError.fileReadNoSuchFile { throw Trouble("I can't find \(name)") }
        }
        for u in all {
            try m.check()
            let v = try Self.doing("check every item in \(name)") { try h.countValues(u, keys) }
            if v.isSymbolicLink == true { files += 1; continue }
            guard v.isSymbolicLink == false, let directory = v.isDirectory else {
                throw Trouble("I couldn't check every item in \(name)")
            }
            if directory, !h.package(u.path) { folders += 1 } else { files += 1 }
        }
        try m.check()
        step.folderTally?.wrappedValue = FolderCount(files: files, folders: folders, place: at)
        return "There \(files == 1 ? "is" : "are") \(files) \(files == 1 ? "file" : "files") and \(folders) \(folders == 1 ? "folder" : "folders") \(at == "desktop" ? "on" : "in") \(name), hidden ones not counted."
    }

    /// What is meant: the newest of a kind, or what is selected in the Finder. In another app "delete this" is about something else.
    private func targets(_ step: Step, _ h: FilesHand, stopped: @escaping () -> Bool, _ isPrivate: (String) -> Bool = { _ in false }) throws -> [String] {
        let act = step.string("act") ?? "", which = step.string("which") ?? ""
        let all: [String]
        if act == "trash", ["download", "screenshot", "recording"].contains(which) {
            guard let e = try newest(step, h).first else { throw Trouble("I found no \(which)") }
            all = [e.path]
        } else {
            guard step.on("finder") || h.front() == "com.apple.finder" else { throw Pass() }
            guard !isPrivate("Finder") else { throw Trouble("you keep the Finder private") }
            all = try h.selected(stopped)
            guard !all.isEmpty else { throw Trouble("nothing is selected in the Finder") }
            let was = h.shown.take()
            guard was.isEmpty || was == all.map(Self.mark) else { throw Trouble("something else is selected by now, so I did nothing") }
        }
        guard all.allSatisfy(Self.exists) else { throw Trouble("I can't get at what is selected") }
        if ["trash", "rename", "folder"].contains(act), let p = all.first(where: { Self.fixed($0, h.home) }) { throw Trouble("\(Self.quote(p)) has to stay as it is") }
        return all
    }
    /// Disks, the home folder and the folders that macOS made in it.
    static func fixed(_ path: String, _ home: URL) -> Bool {
        let p = (path as NSString).pathComponents, u = (path as NSString).standardizingPath
        if p.count < 3 || p[1] == "System" || p.count == 3 && ["Volumes", "Users"].contains(p[1]) || u == home.path { return true }
        return (u as NSString).deletingLastPathComponent == home.path && ["Desktop", "Documents", "Downloads", "Library", "Movies", "Music", "Pictures", "Public", "Applications"].contains((u as NSString).lastPathComponent)
    }

    // MARK: the newest one

    struct Entry { var path: String, folder: Bool, size: Int64, at: Date, changed: Date; var name: String { (path as NSString).lastPathComponent }; var kind: String { (path as NSString).pathExtension.lowercased() } }
    /// Browsers write into these until all of it is there.
    private static let partial: Set<String> = ["crdownload", "download", "part", "opdownload"]
    static func isPartial(_ name: String) -> Bool { partial.contains((name as NSString).pathExtension.lowercased()) }

    private func list(_ folder: URL, _ h: FilesHand) throws -> [Entry] {
        guard let names = try? FileManager.default.contentsOfDirectory(atPath: folder.path) else {
            throw Trouble("I can't look into \(Self.quote(folder.path)). Allow TerpPilot to see it in System Settings, Privacy & Security, Files & Folders")
        }
        return names.filter { !$0.hasPrefix(".") }.compactMap { n in
            let p = folder.appendingPathComponent(n).path
            guard let a = try? FileManager.default.attributesOfItem(atPath: p) else { return nil }
            let changed = a[.modificationDate] as? Date ?? .distantPast, dir = a[.type] as? FileAttributeType == .typeDirectory
            return Entry(path: p, folder: dir, size: (a[.size] as? NSNumber)?.int64Value ?? 0, at: h.added(p) ?? changed, changed: changed)
        }
    }
    private static let shotName = Rule(#"^(?:screen ?shot|screenshot)\b"#, .caseInsensitive), filmName = Rule(#"^screen recording\b"#, .caseInsensitive)
    /// Newest first, of the kind and the day that were asked for.
    private func newest(_ step: Step, _ h: FilesHand) throws -> [Entry] {
        let which = step.string("which") ?? "download", desktop = h.home.appendingPathComponent("Desktop"), when = step.string("when") ?? ""
        var all: [Entry]
        if which == "screenshot" || which == "recording" {
            // Terp's own go to the desktop, also when macOS puts its own somewhere else.
            let own = h.shots(), places = own == nil || own!.path == desktop.path ? [desktop] : [own!, desktop]
            let film = which == "recording", ends = Self.kinds[film ? "video" : "picture"] ?? []
            let got = places.map { p in Result { try list(p, h) } }
            all = got.flatMap { (try? $0.get()) ?? [] }.filter { ends.contains($0.kind) && !$0.folder && ((film ? Self.filmName : Self.shotName).has($0.name) || h.isShot($0.path)) }
            if all.isEmpty { for g in got { _ = try g.get() } }
        } else {
            // A file of nothing is the place a browser keeps for one that is still coming.
            all = try list(h.downloads, h).filter { !Self.isPartial($0.name) && ($0.folder || $0.size > 0) }
        }
        if let k = step.string("kind").flatMap({ Self.kinds[$0] }) { all = all.filter { k.contains($0.kind) } }
        if !when.isEmpty { let now = h.now(); all = all.filter { Self.on(when, $0.at, now: now) } }
        return all.sorted { $0.at > $1.at }
    }

    private func open(_ step: Step, _ h: FilesHand, _ m: Moment) throws -> String {
        let which = step.string("which") ?? "download", kind = step.string("kind"), when = step.string("when") ?? ""
        guard ["download", "screenshot", "recording", "finished"].contains(which) else { throw Trouble("I can only open the newest download, screenshot or recording") }
        guard kind == nil || Self.kinds[kind!] != nil else { throw Trouble("I don't know files of the kind \(kind!.cut(30).json)") }
        if which == "finished" {
            let w = m.store.load(FilesWait.file, FilesWait())
            if !w.ready.isEmpty { m.store.save(FilesWait.file, FilesWait()); if Self.exists(w.ready) { return try bring(w.ready, false, h) } }
        }
        let all = try newest(step, h)
        guard let first = all.first else {
            let what = kind.map { $0 == "pdf" ? "PDF" : $0 == "sound" ? "sound file" : $0 } ?? (which == "recording" ? "screen recording" : which == "screenshot" ? which : "file")
            throw Trouble("there is no \(what)\(when.isEmpty ? "" : ["today", "yesterday"].contains(when) ? " from \(when)" : " from \(when.capital)")\(which == "download" || which == "finished" ? " in your Downloads folder" : "")")
        }
        try m.check()
        let more = !when.isEmpty && all.count > 1 ? " It is the newest of \(all.count)." : ""
        return try bring(first.path, step.on("show"), h) + more
    }
    private func bring(_ p: String, _ show: Bool, _ h: FilesHand) throws -> String {
        if show { h.reveal(p); return "\(Self.quote(p)) is selected in the Finder." }
        guard Self.opensSafely(p, h) else { h.reveal(p); return "\(Self.quote(p)) is selected in the Finder. It may be a program from the internet, so I leave opening it to you." }
        guard h.open(p) else { h.reveal(p); throw Trouble("no app opened \(Self.quote(p)). It is selected in the Finder") }
        return "Opened \(Self.quote(p))."
    }
    /// Only a plain folder, or a file that is something to read, see or hear, and that is not bound to an app of its own choice.
    static func opensSafely(_ p: String, _ h: FilesHand) -> Bool {
        guard let a = try? FileManager.default.attributesOfItem(atPath: p), let t = a[.type] as? FileAttributeType, !h.odd(p) else { return false }
        let end = (p as NSString).pathExtension.lowercased()
        if t == .typeDirectory { return h.package(p) ? ["pages", "numbers", "key", "rtfd"].contains(end) : end != "app" }
        return t == .typeRegular && harmless.contains(end)
    }

    // MARK: a download that is still coming

    /// The ones that were written to within a day. Older ones broke off long ago.
    private func running(_ h: FilesHand) throws -> [Entry] {
        let now = h.now()
        return try list(h.downloads, h).filter { Self.isPartial($0.name) }.map { e in
            guard e.folder else { return e }
            var e = e, inner = e.changed                                        // Safari's is a folder with the file in it
            for n in (try? FileManager.default.contentsOfDirectory(atPath: e.path)) ?? [] { if let d = try? FileManager.default.attributesOfItem(atPath: e.path + "/" + n)[.modificationDate] as? Date { inner = max(inner, d) } }
            e.changed = inner; return e
        }.filter { now.timeIntervalSince($0.changed) < 86400 }.sorted { $0.at > $1.at }
    }
    /// The name it will have.
    static func final(_ partial: String) -> String { let n = (partial as NSString).deletingPathExtension; return Rule(#"^Unconfirmed \d+$"#).has(n) || n.isEmpty ? "" : n }
    /// Firefox puts letters by chance in front of the ending.
    private static let chance = Rule(#"^(.+)\.[\w-]{6,10}(\.\w+)$"#)

    private func downloading(_ h: FilesHand, _ m: Moment) throws -> String {
        let late = Date().addingTimeInterval(6)
        func now() throws -> [String: Int64] { try running(h).reduce(into: [:]) { $0[$1.path] = try Self.weigh($1.path, until: late, m.check).bytes } }
        let start = try running(h), before = try now()
        func called(_ e: Entry) -> String { let n = Self.final(e.name); return n.isEmpty ? "the download" : "“\(Self.visible(n).cut(60))”" }
        if start.isEmpty {
            let last = try newest(Step([:]), h).first
            guard let e = last else { return "I see no download running, and your Downloads folder is empty." }
            let s = h.now().timeIntervalSince(e.at), big = e.folder ? "" : ", \(Self.size(e.size))"
            return s < 3600 ? "Yes. \(Self.quote(e.path)) came in \(s < 90 ? "just now" : "\(Int(s / 60)) minutes ago")\(big)." : "I see no download running. The newest file in Downloads is \(Self.quote(e.path))."
        }
        var after = before
        for _ in 0..<8 where start.allSatisfy({ after[$0.path] == before[$0.path] }) { try m.check(); Thread.sleep(forTimeInterval: h.pause); after = try now() }
        let gone = start.filter { after[$0.path] == nil }, grown = start.filter { after[$0.path] != nil && after[$0.path] != before[$0.path] }
        if !gone.isEmpty, gone.count == start.count { return "It just finished: \(called(gone[0]))." }
        if let e = grown.first { return "Not yet. \(called(e).capital) is still coming in, \(Self.size(after[e.path] ?? 0)) so far." + (start.count > 1 ? " \(start.count) downloads are open." : "") }
        return "No. \(called(start[0]).capital) is not finished, and it does not grow. It has \(Self.size(before[start[0].path] ?? 0)) so far. It may be paused."
    }

    private func later(_ step: Step, _ h: FilesHand, _ m: Moment) throws -> String {
        let was = m.store.load(FilesWait.file, FilesWait())
        if step.on("off") {
            guard was.on else { throw Trouble("I am not waiting for a download") }
            m.store.save(FilesWait.file, FilesWait()); m.keep { m.store.save(FilesWait.file, was) }
            return "Okay, I won't open it."
        }
        let all = try running(h)
        guard let e = all.first else {
            if let n = try newest(Step([:]), h).first, h.now().timeIntervalSince(n.at) < 120 { return "It is there already. " + (try bring(n.path, false, h)) }
            throw Trouble("I see no download running in your Downloads folder")
        }
        let w = FilesWait(on: true, part: e.name, others: all.dropFirst().map(\.name), since: h.now(), gone: nil, ready: "")
        guard m.store.save(FilesWait.file, w) else { throw Trouble("that could not be saved on this Mac. Is the disk full?") }
        m.keep { m.store.save(FilesWait.file, was) }
        let n = Self.visible(Self.final(e.name)).cut(60)
        return "I'll open \(n.isEmpty ? "it" : "“\(n)”") as soon as it is there."
    }
    public func facts(_ m: Moment) -> String {
        let w = m.store.load(FilesWait.file, FilesWait())
        return w.on && w.ready.isEmpty ? "Waiting to open the download \(Self.final(w.part).cut(80).json)." : ""
    }
    public func due(_ m: Moment) -> [Due] {
        var w = m.store.load(FilesWait.file, FilesWait())
        guard w.on, w.ready.isEmpty, let h = try? hand(m), let all = try? list(h.downloads, h) else { return [] }
        let was = w, out = Self.next(&w, all, now: h.now())
        if w != was { m.store.save(FilesWait.file, w) }
        return out.map { [$0] } ?? []
    }
    /// One look at the folder: has what was waited for come?
    static func next(_ w: inout FilesWait, _ all: [Entry], now: Date) -> Due? {
        let n = visible(final(w.part)).cut(60), called = n.isEmpty ? "The download" : "The download “\(n)”"
        if all.contains(where: { $0.name == w.part }) {
            guard now.timeIntervalSince(w.since) > 12 * 3600 else { w.gone = nil; return nil }
            w = FilesWait(); return .say("\(called) is still not finished after twelve hours, so I stopped waiting for it.")
        }
        let whole = all.filter { !isPartial($0.name) && ($0.folder || $0.size > 0) }, name = final(w.part)
        let names = [name, chance.replace(name, "$1$2")]
        // Its own name, or else the one file that is new. Two new ones could be anything.
        let new = whole.filter { max($0.at, $0.changed) >= w.since }
        if let e = whole.first(where: { names.contains($0.name) }) ?? (new.count == 1 ? new[0] : nil) { w.ready = e.path; w.gone = nil; return .run("open the download that just finished") }
        // Chrome gives it its name only when it knows it.
        let known = Set(w.others), other = all.filter { isPartial($0.name) && !known.contains($0.name) && $0.at >= w.since.addingTimeInterval(-60) }
        if other.count == 1, final(w.part).isEmpty { w.part = other[0].name; w.gone = nil; return nil }
        guard let gone = w.gone else { w.gone = now; return nil }
        guard now.timeIntervalSince(gone) > 8 else { return nil }
        w = FilesWait()
        return .say(new.isEmpty ? "\(called) stopped before it was finished, so I opened nothing." : "\(called) is over, but I can't tell which of the new files it is, so I opened nothing.")
    }

    // MARK: changing files

    private func zip(_ step: Step, _ h: FilesHand, _ m: Moment) throws -> String {
        let all = try targets(step, h, stopped: m.stopped, m.isPrivate), parent = try Self.parent(all)
        try Self.fits(all, 2_000_000_000, m)
        let said = step.string("name").flatMap(Self.clean).map { $0.lowercased().hasSuffix(".zip") ? String($0.dropLast(4)) : $0 }
        let to = Self.unused(parent + "/" + (said ?? (all.count == 1 ? Self.stem((all[0] as NSString).lastPathComponent, folder: Self.isFolder(all[0]) && !h.package(all[0])).0 : "Archive")) + ".zip", "")
        // Written aside first. A half one never stands where the whole one should.
        let aside = FileManager.default.temporaryDirectory.appendingPathComponent("terp-zip-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: aside, withIntermediateDirectories: true)
        defer { try? FileManager.default.removeItem(at: aside) }
        let draft = aside.appendingPathComponent("a.zip").path
        try h.zip(all, draft, m.stopped)
        try m.check()
        guard let n = (try? FileManager.default.attributesOfItem(atPath: draft))?[.size] as? NSNumber, n.intValue > 0 else { throw Trouble("the zip did not come out") }
        try Self.making(to, h, "save the zip there") { try FileManager.default.moveItem(atPath: draft, toPath: to) }
        m.keep { _ = try h.trash(to) }
        return "\(Self.quote(to)) is there, \(Self.size(n.int64Value))."
    }

    private func retitle(_ step: Step, _ h: FilesHand, _ m: Moment) throws -> String {
        guard let wish = step.string("name").flatMap(Self.clean) else { throw Trouble("I need a name for it") }
        let all = try targets(step, h, stopped: m.stopped, m.isPrivate)
        guard all.count == 1 else { throw Trouble("\(all.count) things are selected. I rename one at a time") }
        let from = all[0], old = (from as NSString).lastPathComponent, name = try Self.renamed(old, wish, folder: Self.isFolder(from) && !h.package(from)), to = (from as NSString).deletingLastPathComponent + "/" + name
        guard name != old else { return "It is called that already." }
        try Self.move(from, to)
        m.keep { try Self.move(to, from) }
        return "“\(Self.visible(old).cut(60))” is now called “\(name.cut(80))”."
    }
    /// The new name with the old ending: what kind of file it is does not change.
    static func renamed(_ old: String, _ wish: String, folder: Bool) throws -> String {
        let end = stem(old, folder: folder).1, new = (wish as NSString).pathExtension.lowercased()
        if folder || !end.isEmpty && wish.lowercased().hasSuffix("." + end.lowercased()) { return wish }
        if !new.isEmpty, known.contains(new) { throw Trouble(end.isEmpty ? "that would make it look like another kind of file" : "that would change it from \(end) to \(new), and I only change the name") }
        return end.isEmpty ? wish : wish + "." + end
    }
    static func stem(_ name: String, folder: Bool) -> (String, String) {
        if folder { return (name, "") }
        for two in [".tar.gz", ".tar.bz2", ".tar.xz"] where name.lowercased().hasSuffix(two) && name.count > two.count { return (String(name.dropLast(two.count)), String(name.suffix(two.count - 1))) }
        let e = (name as NSString).pathExtension
        return e.isEmpty || e.contains(" ") ? (name, "") : ((name as NSString).deletingPathExtension, e)
    }

    private func folder(_ step: Step, _ h: FilesHand, _ m: Moment) throws -> String {
        let said = step.string("name") ?? "", at = step.string("where") ?? "here", gather = step.string("with") == "selected"
        guard said.isEmpty || Self.clean(said) != nil else { throw Trouble("a folder can't have that name") }
        let all = gather ? try targets(step, h, stopped: m.stopped, m.isPrivate) : [], parent: String, place: String
        if gather { parent = try Self.parent(all); place = "" }
        else if Self.folderPlaces.contains(at) { parent = Self.place(at, h).path; place = at == "desktop" ? " on your desktop" : " in your \(at.capitalized)" }
        else {
            guard at == "here" else { throw Trouble("I make folders on the desktop, in Downloads, in Documents, or in the Finder window in front") }
            guard step.on("finder") || h.front() == "com.apple.finder" else { throw Pass() }
            guard !m.isPrivate("Finder") else { throw Trouble("you keep the Finder private") }
            parent = try h.place(m.stopped); place = " in \(Self.quote(parent))"
        }
        guard Self.isFolder(parent) else { throw Trouble("I can't find the place for it") }
        var to = parent + "/" + (Self.clean(said) ?? "untitled folder")
        if said.isEmpty { to = Self.unused(to, "", folder: true) }
        guard !Self.exists(to) else { throw Trouble("there is already something called \(Self.quote(to)) there") }
        try Self.doing("make a folder there") { try FileManager.default.createDirectory(atPath: to, withIntermediateDirectories: false) }
        let made = to, box = FilesShown()
        m.keep {
            for (a, b) in Swift.zip(box.all, box.all.map { made + "/" + ($0 as NSString).lastPathComponent }).reversed() { try Self.move(b, a) }
            // By now the user may have put something of their own in it.
            guard (try? FileManager.default.contentsOfDirectory(atPath: made))?.allSatisfy({ $0 == ".DS_Store" }) == true else { throw Trouble("there is something in \(Self.quote(made)) by now, so I left it") }
            _ = try h.trash(made)
        }
        for p in all {
            try m.check()
            do { try Self.move(p, made + "/" + (p as NSString).lastPathComponent); box.put(box.all + [p]) } catch { throw Unsure("\(box.all.count) of \(all.count) things are in the new folder, but \(Self.quote(p)) could not be moved") }
        }
        return gather ? "\(all.count == 1 ? Self.quote(all[0]) + " is" : "\(all.count) things are") in a new folder called \(Self.quote(made))." : "There is a new folder called \(Self.quote(made))\(place)."
    }

    // MARK: disks

    /// The disks that are meant. Several without a name are the user's choice.
    static func disks(_ name: String, all: Bool, of have: [(name: String, path: String)]) throws -> [(name: String, path: String)] {
        guard !have.isEmpty else { throw Trouble("I see no disk that can be ejected") }
        let names = have.map { "“\(visible($0.name).cut(40))”" }.joined(separator: ", ")
        if all { return have }
        if name.isEmpty { guard have.count == 1 else { throw Trouble("there are \(have.count) disks: \(names). Say eject and the name") }; return have }
        let want = Words.joined(name), bare = Rule(#" (?:disk|drive|volume|stick|card|usb|image)$"#).replace(want, "")
        let hit = have.filter { [want, bare].contains(Words.joined($0.name)) }, near = hit.isEmpty && bare.count > 2 ? have.filter { alike(Words.joined($0.name), bare) > 0.8 } : hit
        guard near.count == 1 else { throw Trouble(near.isEmpty ? "I see no disk called \(name.cut(40).json). There is \(names)" : "\(near.count) disks have that name") }
        return near
    }
    private func eject(_ step: Step, _ h: FilesHand, _ m: Moment) throws -> String {
        let hits = try Self.disks((step.string("name") ?? "").flat, all: step.on("all"), of: h.disks())
        for (i, d) in hits.enumerated() {
            try m.check()
            // A disk with two parts goes with the first of them.
            if i > 0, !h.disks().contains(where: { $0.path == d.path }) { continue }
            do { try h.eject(d.path) } catch { throw Trouble("“\(Self.visible(d.name).cut(40))” could not be ejected. Something may still use it. Leave it plugged in") }
            guard !h.disks().contains(where: { $0.path == d.path }) else { throw Trouble("“\(Self.visible(d.name).cut(40))” is still there. Leave it plugged in") }
        }
        // "Undo" must not reach behind it to something older.
        m.keep { throw Trouble("an ejected disk has to be plugged in or opened again") }
        return hits.count == 1 ? "“\(Self.visible(hits[0].name).cut(40))” is ejected." : "\(hits.count) disks are ejected."
    }

    // MARK: small things

    static func exists(_ p: String) -> Bool { (try? FileManager.default.attributesOfItem(atPath: p)) != nil }          // also a link that leads nowhere
    static func isFolder(_ p: String) -> Bool { var d = ObjCBool(false); return FileManager.default.fileExists(atPath: p, isDirectory: &d) && d.boolValue }
    static func free(_ p: String) throws { if exists(p) { throw Trouble("there is something else called \(quote(p)) by now") } }
    static func quote(_ path: String, _ most: Int = 60) -> String { "“\(visible((path as NSString).lastPathComponent).cut(most))”" }
    private static func count(_ all: [String], _ one: String, _ many: String) -> String { all.count == 1 ? "\(quote(all[0])) \(one)" : "\(all.count) things \(many)" }
    private static func parent(_ all: [String]) throws -> String {
        let from = Set(all.map { ($0 as NSString).deletingLastPathComponent })
        guard from.count == 1, let p = from.first else { throw Trouble("they are in different folders") }
        return p
    }
    /// A name that nothing has yet: "Budget copy.pdf", "Budget copy 2.pdf".
    static func unused(_ path: String, _ add: String, folder: Bool = false) -> String {
        let dir = (path as NSString).deletingLastPathComponent, (s, e) = stem((path as NSString).lastPathComponent, folder: folder)
        for n in 1..<1000 { let p = dir + "/" + s + add + (n == 1 ? "" : " \(n)") + (e.isEmpty ? "" : "." + e); if !exists(p) { return p } }
        return dir + "/" + s + add + " " + UUID().uuidString + (e.isEmpty ? "" : "." + e)
    }
    /// Never onto something else. "budget" to "Budget" is the same file under both names, so it is asked by its number.
    static func move(_ from: String, _ to: String) throws {
        func id(_ p: String) -> [Int]? { (try? FileManager.default.attributesOfItem(atPath: p)).flatMap { a in (a[.systemFileNumber] as? NSNumber).map { [$0.intValue, (a[.systemNumber] as? NSNumber)?.intValue ?? 0] } } }
        if from != to, from.lowercased() == to.lowercased(), let a = id(from), a == id(to) {
            guard rename(from, to) == 0 else { throw Trouble("macOS did not let me change that name") }
            return
        }
        try free(to)
        try doing("move \(quote(from))") { try FileManager.default.moveItem(atPath: from, toPath: to) }
        guard exists(to), !exists(from) else { throw Trouble("\(quote(from)) did not move") }
    }
    static func doing<T>(_ what: String, _ f: () throws -> T) throws -> T {
        do { return try f() } catch let e as Trouble { throw e } catch let e as Halt { throw e } catch {
            let no = [257, 513].contains((error as NSError).code)
            throw Trouble("macOS did not let me \(what)" + (no ? ". If it should, look at TerpPilot in System Settings, Privacy & Security, Files & Folders" : ""))
        }
    }
    /// The path and the number of the file. Another file may have its name by the time of the yes.
    static func mark(_ p: String) -> String { p + "\0\(((try? FileManager.default.attributesOfItem(atPath: p))?[.systemFileNumber] as? NSNumber)?.intValue ?? 0)" }
    /// A half one, because the disk is full for instance, does not stay there as if it were whole. 516: the name was taken just now, so it is somebody else's.
    static func making(_ to: String, _ h: FilesHand, _ what: String, _ f: () throws -> Void) throws {
        do { try f() } catch {
            if (error as NSError).code != 516, exists(to) { _ = try? h.trash(to) }
            let _: Void = try doing(what) { throw error }
        }
    }
    static func weigh(_ path: String, until: Date, _ check: () throws -> Void) throws -> (bytes: Int64, whole: Bool) {
        let a = try? FileManager.default.attributesOfItem(atPath: path)
        guard a?[.type] as? FileAttributeType == .typeDirectory else { return ((a?[.size] as? NSNumber)?.int64Value ?? 0, a != nil) }
        guard let all = FileManager.default.enumerator(at: URL(fileURLWithPath: path), includingPropertiesForKeys: [.fileSizeKey]) else { return (0, false) }
        var sum: Int64 = 0, n = 0
        while let u = all.nextObject() as? URL {
            n += 1
            if n % 200 == 0 { try check(); if Date() > until { return (sum, false) } }
            sum += Int64((try? u.resourceValues(forKeys: [.fileSizeKey]))?.fileSize ?? 0)
        }
        return (sum, true)
    }
    private static func fits(_ all: [String], _ most: Int64, _ m: Moment) throws {
        let late = Date().addingTimeInterval(8)
        var sum: Int64 = 0
        for p in all { let w = try weigh(p, until: late, m.check); sum += w.bytes; if !w.whole { throw Trouble("that is too much for me. The Finder can do it") } }
        if sum > most { throw Trouble("that is \(size(sum)), which takes too long this way. The Finder can do it") }
    }
    /// As the Finder counts, and as it is said.
    static func size(_ n: Int64) -> String {
        if n < 1000 { return "\(n) \(n == 1 ? "byte" : "bytes")" }
        var v = Double(n), i = -1
        while v >= 999.5, i < 3 { v /= 1000; i += 1 }
        let t = v < 9.95 ? String(format: "%.1f", v).replacingOccurrences(of: ".0", with: "") : String(Int(v.rounded()))
        return t + " " + ["kilobyte", "megabyte", "gigabyte", "terabyte"][i] + (t == "1" ? "" : "s")
    }
}

private extension Step {
    /// The words of the user give "yes", a brain writes true.
    func on(_ k: String) -> Bool { bool(k) || ["yes", "true"].contains(string(k) ?? "") }
}

/// The download that is opened when it is there.
struct FilesWait: Codable, Equatable {
    static let file = "download"
    var on = false, part = "", others: [String] = [], since = Date(timeIntervalSince1970: 0), gone: Date?, ready = ""
}

/// What the question named. Only that goes to the Trash, whatever is selected by the time of the yes.
final class FilesShown: @unchecked Sendable {
    private let lock = NSLock(); private var paths: [String] = []
    func put(_ p: [String]) { lock.withLock { paths = p } }
    func take() -> [String] { lock.withLock { defer { paths = [] }; return paths } }
    var all: [String] { lock.withLock { paths } }
}

/// Everything here that needs the Mac itself.
struct FilesHand: @unchecked Sendable {
    var home: URL, downloads: URL
    var now: () -> Date = { Date() }
    var pause = 0.4
    /// The bundle of the app in front.
    var front: () -> String
    var selected: (_ stopped: @escaping () -> Bool) throws -> [String]
    /// The folder of the Finder window in front.
    var place: (_ stopped: @escaping () -> Bool) throws -> String
    var open: (String) -> Bool
    var reveal: (String) -> Void
    /// A folder that a person takes for one file.
    var package: (String) -> Bool
    /// An alias, or a file that brings its own app to open it with.
    var odd: (String) -> Bool
    /// When it came into its folder.
    var added: (String) -> Date?
    var shots: () -> URL?
    var isShot: (String) -> Bool
    /// Gives where it is now.
    var trash: (String) throws -> String
    var untrash: (_ from: String, _ to: String) throws -> Void
    var clip: (String) -> Bool
    var disks: () -> [(name: String, path: String)]
    var eject: (String) throws -> Void
    var zip: (_ all: [String], _ to: String, _ stopped: @escaping () -> Bool) throws -> Void
    var countValues: (URL, Set<URLResourceKey>) throws -> URLResourceValues = { try $0.resourceValues(forKeys: $1) }
    let shown = FilesShown()

    static var real: FilesHand? {
        #if canImport(AppKit)
        FilesMac.hand
        #else
        nil
        #endif
    }
}
