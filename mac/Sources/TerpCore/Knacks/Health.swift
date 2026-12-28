import Foundation

/// How this Mac is doing: processor, memory, battery, disk, network, printer. It reads, and says what it found.
///
/// Two things it changes, each after a yes: it lets one paused printer go on, and it asks one app to quit.
struct HealthKnack: Knack {
    var tools: any HealthTools = HealthHere()
    /// What the last question named. Only that is done, so a yes can never fall on something that came up meanwhile.
    private let offer = HealthOffer()

    let acts: Set<String> = ["health"]
    let guide = #"{"do":"health","what":"slow"}   how this Mac is doing. "what": slow (why it is slow), cpu, memory, battery, battery health, disk, uptime, ip, wifi, internet, printer (finds what is wrong), version, model, sound (which app plays sound), or quit (the app that slows it down; "of":"memory" for the one with the most memory). It asks the user itself"#

    // MARK: the words

    private static let mac = "(?:my|the|this|our) (?:mac|mac ?book(?: (?:air|pro|neo))?|mac ?mini|mac studio|i ?mac|computer|laptop|machine|pc|system)"
    private static let what = "(?:what's|what is|whats|(?:tell|give) me|check)", which = "(?:what|which|what's|whats|which one's)"
    private static let app = "(?:(?:app|apps|application|applications|program|programs|process|processes|one|thing|things)(?:'s)? )?"
    private static let battery = "(?:my|the|this) (?:(?:mac|mac ?book|laptop|computer)(?:'s)? )?battery"
    private static let ram = "(?:memory|ram)", chip = "(?:cpu|c p u|processor|processing power)", wifi = "(?:wi ?-?fi|wireless)"
    private static let drive = "(?:my|the|this) (?:(?:mac|mac ?book|laptop|computer)(?:'s)? )?(?:(?:hard|internal|startup|start up) )?(?:disk|drive|ssd|storage)"
    private static let slow = "(?:(?:so|very|really|super|running|being|all of a sudden|suddenly|acting) )*(?:slow|slowly|sluggish|laggy|lagging|freezing|hanging)"
    private static let eats = "(?:using|eating|taking|hogging|uses|eats|takes|hogs|use|eat|take|hog)(?: up)?(?: (?:all|most|so much|that much|the most|too much|a lot|up))*(?: of)?(?: (?:my|the))?"
    private static let not = "(?:isn't|is not|doesn't|does not|won't|will not|can't|cannot|don't|not)"
    private static let still = "(?: (?:any ?more|at all|again|today|properly|right|suddenly|all of a sudden|all the time))*"
    private static let printer = "(?:my|the|our) (?:((?!(?:is|isn't|won't|why|in|on|for|to)\\b)[\\w-]+(?: [\\w-]+)?) )?printer"
    private static let ill = "(?:offline|off line|broken|stuck|paused|down|dead|jammed|\(not) (?:print|printing|work|working|respond|responding|connect|connecting))"
    private static let network = "(?:internet|network|connection|internet connection|network connection|\(wifi)(?: connection)?)"
    private static let system = "(?:mac ?o ?s|os|o s|operating system)"

    /// What is asked for, and every way to ask for it.
    private struct Topic {
        let rule: Rule, step: [String: String]
        init(_ what: String, _ all: [String], of: String? = nil) { rule = Rule(all.joined(separator: "|")); step = ["do": "health", "what": what].merging(of.map { ["of": $0] } ?? [:]) { a, _ in a } }
    }
    private static let table: [Topic] = [
        Topic("slow", [
            "why(?:'s| is| does| has)? \(mac) (?:(?:is|been|gotten|got|getting|run|running|feel|be|being) )*\(slow)\(still)", "why(?:'s| is) everything \(slow)\(still)",
            "\(mac)(?:'s)? (?:(?:is|has|been|gotten|got|getting|runs|running|feels) )*\(slow)\(still)", "what(?:'s| is) (?:slowing (?:down )?\(mac)(?: down)?|making \(mac) \(slow)|wrong with \(mac))",
            "what(?:'s| is) slowing \(mac) down", "speed (?:up \(mac)|\(mac) up)", "make \(mac) (?:faster|run faster)", "how(?:'s| is) \(mac) (?:doing|running)",
        ]),
        Topic("cpu", [
            "\(which) (?:is )?\(app)(?:is |are )?\(eats) \(chip)(?: on \(mac))?", "\(what) \(Self.the) \(chip)(?: (?:usage|load|use|at|doing))?", "how (?:busy|high|loaded) is \(Self.the) \(chip)(?: (?:usage|load))?",
            "how much (?:of )?(?:\(Self.the) )?\(chip) (?:is (?:being )?(?:used|in use|free)|am i using|is \(mac) using)", "\(which) (?:is )?\(app)(?:is )?(?:draining|killing|eating(?: up)?) \(battery)",
            "\(which) (?:is )?\(app)(?:is )?making \(mac) (?:so )?(?:hot|warm|loud)", "why(?:'s| is) \(mac) (?:so |getting (?:so )?)?(?:hot|warm|loud|noisy)", "why(?:'s| is| are) (?:the|my) fans? (?:so |running so |spinning so )?(?:loud|fast|noisy|on|running|spinning)",
        ]),
        Topic("memory", [
            "\(which) (?:is )?\(app)(?:is |are )?\(eats) \(ram)(?: on \(mac))?", "\(what) \(Self.the) \(ram) (?:usage|use|load|pressure)", "how full is \(Self.the) \(ram)", "is \(Self.the) \(ram) (?:almost |nearly )?full", "why(?:'s| is) \(Self.the) \(ram) (?:so |almost |always )?full",
            "how much (?:free )?\(ram) (?:(?:do i have|have i got|am i using|does \(mac) have|is \(mac) using)(?: (?:left|free|available|in use|remaining))*|is(?: (?:being|left|free|used|available|in use|remaining))+)", "(?:am i|is \(mac)) (?:running )?(?:low on|out of) \(ram)",
        ]),
        Topic("battery", [
            "how (?:full|charged|low|high) is \(battery)", "how much (?:battery|charge|power|juice) (?:(?:do i|does \(mac)) (?:still )?have(?: left| remaining)?|have i got(?: left)?|is there(?: left)?|is (?:left|remaining))(?: (?:in|on) \(battery))?", "how much (?:battery|charge) (?:is )?left",
            "\(what) \(battery)(?: (?:level|percentage|percent|status|charge|at|on))?", "how(?:'s| is) \(battery)(?: doing| looking)?", "is \(battery) (?:almost |nearly |still )?(?:full|low|empty|charging|charged|dying)", "is \(mac) (?:charging|plugged in|charged)", "\(battery) (?:level|percentage|status)",
            "how long (?:will|does|can|is) \(battery) (?:still )?(?:(?:going to |gonna )?(?:last|hold|be good for)|good for|have left)", "how long (?:will|can|does) \(mac) last on (?:battery|this charge)", "how long (?:until|till|before) \(battery) (?:dies|runs out|is (?:empty|dead|full|charged))", "how long (?:until|till|before) \(mac) (?:dies|is (?:fully )?charged)",
            "how much battery (?:life|time) (?:(?:do i have|have i got|is there|does \(mac) have)(?: (?:left|remaining))?|is (?:left|remaining))", "how much time (?:do i have|is) left on \(battery)", "when (?:will|is) \(battery) (?:(?:going to |gonna )?(?:die|run out)|be (?:full|empty|charged)|full|empty|charged)",
        ]),
        Topic("battery health", [
            "how (?:healthy|good|old|worn(?: out)?|worn down) is \(battery)", "(?:\(what)|how's|how is) \(battery)(?:'s)? (?:health|condition)", "(?:how's|how is|\(what)) the (?:health|condition) of \(battery)",
            "do i need a new battery", "is \(battery) (?:still )?(?:healthy|ok|okay|good|worn out)", "how many (?:charge |charging |battery )?cycles (?:does|has) \(battery) (?:have|had|got)", "\(what) \(battery) cycle count",
        ]),
        Topic("disk", [
            "how much (?:(?:free|disk|storage|drive|hard drive|hard disk|ssd) )*(?:space|storage) (?:(?:(?:do i have|do i still have|have i got|is there|does \(mac) have)(?: (?:left|free|available|remaining))*|(?:is )?(?:still )?(?:left|free|available|remaining))(?: on (?:\(mac)|\(drive)))?|(?:is )?on (?:\(mac)|\(drive)))", "how much room (?:is|do i have|is there)(?: (?:left|free))? on (?:\(mac)|\(drive))",
            "how full is (?:\(drive)|\(mac))", "is (?:\(drive)|\(mac)) (?:almost |nearly |getting )?full", "(?:am i|is \(mac)) (?:running |almost )?(?:out of|low on) (?:disk |storage |hard drive )?(?:space|storage)", "\(what) (?:my|the) (?:(?:free|available|remaining) )?(?:disk|storage|drive) (?:space|usage)",
        ]),
        Topic("uptime", [
            "how long (?:has|have) \(mac) been (?:on|up|running|turned on|awake|up and running|switched on)", "when did (?:i|\(mac)) last (?:restart|reboot|start|start up|turn on|boot)(?: \(mac))?", "when was \(mac) last (?:restarted|rebooted|started|turned on|booted|switched on)",
            "when was the last time (?:i|\(mac)) (?:restarted|rebooted|was restarted|was rebooted)(?: \(mac))?", "\(what) (?:\(mac)(?:'s)?|my|the) uptime", "\(what) the uptime of \(mac)",
        ]),
        Topic("ip", ["(?:\(what)|\(what) me) (?:my|\(mac)'s|\(mac)) (?:(?:local|current|internal|private|network) )*(?:ip|i p)(?: address)?", "\(what) the (?:local )?(?:ip|i p)(?: address)? of \(mac)", "(?:what|which) (?:ip|i p)(?: address)? (?:do i have|does \(mac) have|am i on)"]),
        Topic("wifi", [
            "(?:which|what|what's|whats) \(wifi)(?: network)? (?:(?:am i|are we|is \(mac)|i'm) )?(?:on|using|connected to|connected|in)", "(?:which|what) network (?:am i|are we|is \(mac)) (?:on|using|connected to|in)",
            "\(what) the name of (?:my|the|this|our) \(wifi)(?: network)?", "\(what) (?:my|the|this|our) \(wifi)(?: network|(?: network)?(?:'s)? (?:name|called))", "(?:am i|is \(mac)) (?:on|connected to) (?:the |my |a )?\(wifi)", "is (?:my|the) \(wifi) (?:turned |switched )?(?:on|connected)",
        ]),
        Topic("internet", [
            "is (?:my|the|our) \(network) (?:working|down|up|ok|okay|out|broken|fine|dead|connected)\(still)", "is there (?:any |an )?internet(?: connection)?", "am i (?:online|offline|connected to the internet|connected|on the internet)", "(?:do|does) (?:i|we|\(mac)) have (?:an? )?internet(?: (?:connection|access))?",
            "(?:why(?:'s| is)? )?(?:my|the|our) \(network)(?:'s| is|)? (?:down|out|dead|broken|gone|\(not) (?:work|working|connect|connecting))\(still)", "why (?:isn't|is|doesn't|won't) (?:my|the|our) \(network) (?:not )?(?:work|working|connect|connecting|down)\(still)",
            "(?:i have|i've got|there's|there is|we have|why do i have|why is there) no internet(?: connection)?", "(?:check|test|fix) (?:my|the|our) \(network)", "i (?:can't|cannot) (?:get online|connect to the internet)", "what(?:'s| is) wrong with (?:my|the|our) \(network)",
        ]),
        Topic("printer", [
            "(?:why(?:'s| is)? )?\(printer)(?:'s| is| says it's| says it is| keeps being)? (?:(?:always|still|suddenly|all|again|gone) )*\(ill)\(still)", "why (?:isn't|won't|doesn't|does|can't|is) \(printer) (?:not )?(?:print|printing|work|working|respond|responding|connect|connecting)\(still)",
            "(?:is|check|fix|repair|troubleshoot) \(printer)(?: (?:online|offline|working|paused|ok|okay|connected))?", "what(?:'s| is) wrong with \(printer)", "i (?:can't|cannot|don't seem to be able to) print(?: anything)?\(still)", "nothing (?:prints|is printing|gets printed)\(still)",
            "(?:resume|unpause|un pause|restart) \(printer)", "(?:turn|bring|put) \(printer) back (?:on|online)", "resume (?:my|the) print(?:er|ing)? queue",
        ]),
        Topic("version", [
            "(?:what|which) (?:version (?:of|is) )?(?:my )?\(system)(?: version)? (?:do i have|am i (?:on|running|using)|do i (?:run|use)|is this|is \(mac) (?:on|running|using)|does \(mac) (?:have|run|use)|is (?:installed|running)(?: on \(mac))?)", "what version is my \(system)",
            "\(what) (?:my|the|this) \(system)(?: version)?", "\(what) (?:my |the )?version of (?:my )?\(system)", "what version of \(system)",
        ]),
        Topic("model", [
            "(?:what|which) (?:(?:kind|model|type|sort) (?:of )?)?(?:mac|mac ?book|computer|laptop)(?: model)? (?:do i have|is this|am i (?:on|using))", "(?:what|which) model is \(mac)", "(?:what|which) (?:chip|processor|cpu) (?:do i have|is this|does \(mac) have|is in \(mac))",
        ]),
        Topic("sound", [
            "(?:what|who)(?:'s| is| makes| plays) (?:(?:making|playing|causing) )?(?:all )?(?:that|the|this) (?:noise|sound|racket)", "where(?:'s| is) (?:all )?(?:that|the|this) (?:noise|sound|music|audio) coming from", "where does (?:that|the|this) (?:noise|sound|music) come from",
            "(?:which|what) (?:app|program)(?:'s| is)? (?:making|playing|plays|makes) (?:(?:that|the|this|a|all the|any) )?(?:noise|sound|sounds|music|audio)", "is (?:any|some) ?(?:app|program|thing) (?:making|playing) (?:a |any )?(?:noise|sound|music|audio)",
        ]),
        Topic("quit", ["\(ends) \(hog)(?:\(eats)) \(ram)"], of: "memory"),
        Topic("quit", ["\(ends) \(hog)(?:slowing (?:down )?(?:\(mac)|it|everything|things)(?: down)?|making (?:\(mac)|it|everything) \(slow)|\(eats) \(chip))"]),
    ]
    private static let the = "(?:my|the|this mac's|my mac's)"
    private static let ends = "(?:quit|close|stop|end|exit|shut down)", hog = "(?:the|whatever|whichever|that|what)(?: (?:app|application|program|process|one|thing))?(?:'s| is| that's| that is| which is| that| it is that's)? ?"

    // Most phrases have none of these, and then nothing else is looked at.
    private static let hints = ["mac", "comput", "laptop", "machine", " pc", "system", "everything", "memory", " ram", "cpu", "c p u", "processor", "battery", "charge", "cycles", "power left", "space", "storage", "disk", "drive", "ssd", " ip", " i p", "wifi", "wi fi", "wi-fi", "wireless", "slowing", "sluggish", "making it", "network", "internet", "connect", "online", "offline",
                                "print", " os", " o s", "uptime", "noise", "sound", "music", "audio", "racket", " fan", "reboot", "restart", "juice", "power", "chip"]
    /// `Reflexes.plain` takes away where on the screen it is, and "how much space is left on this page" is about the page.
    private static let page = Rule(#"\b(?:page|tab|site|website|document|browser|chrome|safari|on here|over there|up there|right there)\b"#, .caseInsensitive)

    func asked(_ said: String, _ text: String) -> [String: String]? {
        guard said.count > 9, said.count < 100, Self.hints.contains(where: { said.contains($0) }), !Self.page.has(text) else { return nil }
        for t in Self.table {
            guard let m = t.rule.full(said) else { continue }
            let step = t.step
            if step["what"] == "printer", let name = m.first { return step.merging(["name": name]) { a, _ in a } }
            return step
        }
        return nil
    }

    func told(_ step: Step) -> String {
        switch step.string("what") ?? "" {
        case "quit": "Quit the app that slows this Mac down"
        case "slow": "Looked at what slows this Mac down"
        case "ip": "Looked up the IP address"
        case "wifi": "Looked at the Wi-Fi"
        case "cpu": "Looked at the processor"
        case "version", "model": "Looked up what this Mac is"
        case "uptime": "Looked up the last start"
        case "sound": "Looked at what plays sound"
        default: "Checked the \((step.string("what") ?? "Mac").cut(20))"
        }
    }

    // MARK: asking first

    func question(_ step: Step, spoken: String) -> String? {
        offer.set(nil)
        switch step.string("what") {
        case "quit":
            guard let (app, why) = try? hog(memory: step.string("of") == "memory", { false }) else { return nil }          // then `serve` tells why there is nothing to quit
            offer.set(.quit(app))
            return "Quit \(app.name). It \(why)"
        case "printer":
            guard let p = try? paused(step.string("name"), { false }) else { return nil }
            offer.set(.resume(p))
            return "Let the printer \(p.name) go on. It is paused" + (p.jobs == 0 ? "" : p.jobs == 1 ? ", and 1 document that waits will be printed" : ", and \(p.jobs) documents that wait will be printed")
        default: return nil
        }
    }

    // MARK: doing it

    func serve(_ step: Step, _ m: Moment) throws -> String {
        guard !(m.practice && tools.real) else { throw Trouble("looking at this Mac is not available here") }
        let agreed = offer.take()
        try m.check()
        switch step.string("what") ?? "" {
        case "cpu": return try cpu(m)
        case "memory": return try memory(m)
        case "slow": return try slowness(m)
        case "battery":
            guard let b = HealthReads.battery(try print("/usr/bin/pmset", ["-g", "batt"], m.stopped)) else {
                return m.tongue == .de ? "Dieser Mac hat keinen sichtbaren Akku." : "This Mac has no battery that I can see."
            }
            return Self.charge(b, tongue: m.tongue)
        case "battery health": return Self.wear(try print("/usr/sbin/system_profiler", ["SPPowerDataType"], m.stopped, 12), tongue: m.tongue)
        case "disk":
            guard let d = HealthReads.disk(try print("/bin/df", ["-kP", "/System/Volumes/Data"], m.stopped)) else { throw Trouble("macOS did not say how full the disk is") }
            return Self.space(d.all, d.free, tools.room(), tongue: m.tongue)
        case "uptime":
            guard let at = HealthReads.booted(HealthReads.sysctl(try print("/usr/sbin/sysctl", ["kern.boottime"], m.stopped))["kern.boottime"]) else { throw Trouble("macOS did not say when it was started") }
            return Self.since(at, Date(), tongue: m.tongue)
        case "version": return try Self.version(print("/usr/bin/sw_vers", [], m.stopped), tongue: m.tongue)
        case "model": return try Self.model(print("/usr/sbin/system_profiler", ["SPHardwareDataType"], m.stopped, 12), tongue: m.tongue)
        case "ip": return try address(m.stopped, tongue: m.tongue)
        case "wifi": return try network(m.stopped, tongue: m.tongue)
        case "internet": return try internet(m.stopped, tongue: m.tongue)
        case "sound": return try noise(m)
        case "printer":
            if case .resume(let p)? = agreed { return try resume(p, m) }
            return try printer(step.string("name"), m.stopped)
        case "quit":
            guard case .quit(let app)? = agreed else {
                _ = try hog(memory: step.string("of") == "memory", m.stopped)          // says why there is none
                throw Trouble("I only quit an app that you said yes to. Ask me once more")
            }
            return try quit(app, m)
        case let other: throw Trouble("I can't check \(other.cut(40).json)")
        }
    }

    private func print(_ path: String, _ args: [String], _ stopped: () -> Bool, _ seconds: Double = 5) throws -> String { try tools.run(path, args, seconds: seconds, stopped: stopped).text }

    // MARK: processor and memory

    private struct State { var loads: [HealthReads.Load], cores: Double, ram: Double?, used: Double?, tight: Int, booted: Date?
        var cpu: Double { min(100, loads.reduce(0) { $0 + $1.cpu } / cores) } }
    private func state(_ stopped: () -> Bool) throws -> State {
        let all = HealthReads.procs(try print("/bin/ps", ["-Awwxo", "pid=,pcpu=,rss=,comm="], stopped)).filter { !$0.path.hasSuffix("/ps") && $0.path != "ps" }
        guard !all.isEmpty else { throw Trouble("macOS did not say what is running") }
        let s = HealthReads.sysctl(try print("/usr/sbin/sysctl", ["hw.logicalcpu", "hw.memsize", "kern.memorystatus_vm_pressure_level", "kern.boottime"], stopped))
        let used = HealthReads.used(try print("/usr/bin/vm_stat", [], stopped))
        guard let cores = s["hw.logicalcpu"].flatMap(Double.init), cores > 0 else { throw Trouble("macOS did not say how many cores there are") }
        return State(loads: HealthReads.loads(all), cores: cores, ram: s["hw.memsize"].flatMap(Double.init), used: used, tight: s["kern.memorystatus_vm_pressure_level"].flatMap { Int($0) } ?? 1, booted: HealthReads.booted(s["kern.boottime"]))
    }

    private static let work: [(Rule, String)] = [
        (#"mds|mds_stores|mdworker.*|corespotlightd|spotlightknowledged.*"#, "Spotlight, which indexes your files. That ends by itself"), (#"backupd.*"#, "Time Machine, which makes a backup. That ends by itself"),
        (#"photoanalysisd|photolibraryd|mediaanalysisd.*"#, "Photos, which looks through your pictures. That ends by itself"), (#"softwareupdated|installd|system_installd|mobileassetd|com\.apple\.MobileSoftwareUpdate.*"#, "a macOS update, which is being prepared. That ends by itself"),
        (#"XProtect.*|xprotectd|syspolicyd"#, "macOS's own virus scanner. That ends by itself"), (#"cloudd|bird|fileproviderd"#, "iCloud, which syncs files. That ends by itself"),
        ("kernel_task", "macOS itself, which often does that to keep the Mac cool"), ("WindowServer", "the part of macOS that draws the screen"),
    ].map { (Rule($0.0, .caseInsensitive), $0.1) }
    /// How to call it, and what is known about it.
    private func called(_ l: HealthReads.Load, _ m: Moment) -> String {
        if m.isPrivate(l.name) { return "an app that you keep private" }
        if l.name == HealthReads.pages { return "web pages, most likely in Safari" }
        return l.name
    }
    static func known(_ name: String) -> String? { work.first { $0.0.full(name) != nil }?.1 }
    static func size(_ bytes: Double) -> String {
        let gb = bytes / 1_000_000_000
        return gb >= 10 ? "\(Int(gb.rounded())) GB" : gb >= 1 ? String(format: "%.1f GB", gb) : "\(Int((bytes / 1_000_000).rounded())) MB"
    }
    /// Memory is counted in the old way: 16 GB are 16 times 1024³.
    static func ram(_ bytes: Double) -> String {
        let gb = bytes / 1_073_741_824
        return gb == gb.rounded() || gb >= 20 ? "\(Int(gb.rounded())) GB" : gb >= 1 ? String(format: "%.1f GB", gb) : "\(Int((bytes / 1_048_576).rounded())) MB"
    }
    static func listed(_ all: [String], tongue: Tongue = .en) -> String {
        all.count > 1 ? all.dropLast().joined(separator: ", ") + (tongue == .de ? " und " : " and ") + all.last! : all.first ?? ""
    }

    private func cpu(_ m: Moment) throws -> String {
        let s = try state(m.stopped), top = s.loads.filter { $0.cpu / s.cores >= 1 }.prefix(3), de = m.tongue == .de
        if de {
            guard let first = top.first else { return "Der Prozessor hat kaum etwas zu tun und liegt bei \(Int(s.cpu.rounded())) Prozent." }
            let rest = top.dropFirst().map { "\(called($0, m)) mit \(Int(($0.cpu / s.cores).rounded())) Prozent" }
            return "Der Prozessor liegt bei \(Int(s.cpu.rounded())) Prozent. Am meisten braucht \(called(first, m)) mit \(Int((first.cpu / s.cores).rounded())) Prozent" + (rest.isEmpty ? "" : ", danach \(Self.listed(rest, tongue: .de))") + "."
        }
        guard let first = top.first else { return "The processor has almost nothing to do: it is at \(Int(s.cpu.rounded())) percent." }
        let rest = top.dropFirst().map { "\(called($0, m)) with \(Int(($0.cpu / s.cores).rounded()))" }
        let more = Self.known(first.name).map { " It is \($0)." } ?? ""
        return "The processor is at \(Int(s.cpu.rounded())) percent. \(called(first, m).capital) takes the most, \(Int((first.cpu / s.cores).rounded()))" + (rest.isEmpty ? "" : ", then \(Self.listed(rest))") + "." + more
    }
    private func memory(_ m: Moment) throws -> String {
        let de = m.tongue == .de
        let s = try state(m.stopped), top = s.loads.sorted { $0.kb > $1.kb }.prefix(3).map { "\(called($0, m)) mit etwa \(Self.ram($0.kb * 1024))" }
        let topEn = s.loads.sorted { $0.kb > $1.kb }.prefix(3).map { "\(called($0, m)) with about \(Self.ram($0.kb * 1024))" }
        guard let ram = s.ram, let used = s.used else { throw Trouble("macOS did not say how much memory is in use") }
        if de {
            let how = s.tight >= 4 ? " Der Speicher ist sehr knapp, am besten etwas schließen." : s.tight >= 2 ? " Das wird langsam knapp." : ""
            return "Es sind \(Self.ram(used)) von \(Self.ram(ram)) Arbeitsspeicher belegt.\(how) Am meisten braucht \(Self.listed(top, tongue: .de))."
        }
        let how = s.tight >= 4 ? " It is very short of memory, so close something." : s.tight >= 2 ? " That is getting tight." : ""
        return "\(Self.ram(used)) of \(Self.ram(ram)) of memory are in use.\(how) The most is taken by \(Self.listed(topEn))."
    }

    private func slowness(_ m: Moment) throws -> String {
        let s = try state(m.stopped)
        if m.tongue == .de {
            var out: [String] = []
            if let top = s.loads.first, s.cpu >= 70 {
                let much = Int((top.cpu / s.cores).rounded())
                out.append("\(called(top, m)) braucht \(much) Prozent des Prozessors")
            }
            if s.tight >= 2, let big = s.loads.max(by: { $0.kb < $1.kb }) {
                out.append("Der Arbeitsspeicher ist \(s.tight >= 4 ? "voll" : "fast voll"), am meisten belegt \(called(big, m)) mit etwa \(Self.ram(big.kb * 1024))")
            }
            if let d = HealthReads.disk(try print("/bin/df", ["-kP", "/System/Volumes/Data"], m.stopped)), case let free = max(d.free, tools.room() ?? 0), free < 5e9 || free < d.all * 0.03 {
                out.append("Auf der Festplatte sind nur noch \(Self.size(free)) frei")
            }
            if tools.hot() { out.append("Der Mac ist warm, daher drosselt macOS ihn etwas") }
            if Self.saves(try print("/usr/bin/pmset", ["-g"], m.stopped)) { out.append("Der Stromsparmodus ist eingeschaltet") }
            if !out.isEmpty { return out.prefix(3).joined(separator: ". ") + "." }
            return "Gerade bremst nichts sichtbar: Der Prozessor liegt bei \(Int(s.cpu.rounded())) Prozent, und Speicher sowie Festplatte haben genug Platz."
        }
        var out: [String] = []
        if let top = s.loads.first, s.cpu >= 70 {
            let much = Int((top.cpu / s.cores).rounded()), name = called(top, m).capital
            if much < 25 { out.append("The processor is at \(Int(s.cpu.rounded())) percent, and that is many programs at once. Even the busiest, \(called(top, m)), takes only \(much)") }
            else if let what = Self.known(top.name) { out.append("\(name) takes \(much) percent of the processor. It is \(what)") }
            else { out.append("\(name) takes \(much) percent of the processor" + (top.app != nil && !mine(top) ? ". You can say “quit the app that is slowing it down”" : "")) }
        }
        if s.tight >= 2, let big = s.loads.max(by: { $0.kb < $1.kb }) { out.append("The memory is \(s.tight >= 4 ? "full" : "almost full"), and \(called(big, m)) has the most, about \(Self.ram(big.kb * 1024)). Closing what you don't need helps") }
        if let d = HealthReads.disk(try print("/bin/df", ["-kP", "/System/Volumes/Data"], m.stopped)), case let free = max(d.free, tools.room() ?? 0), free < 5e9 || free < d.all * 0.03 { out.append("Only \(Self.size(free)) are free on the disk, and macOS needs room to work") }
        if tools.hot() { out.append("The Mac is hot, so macOS holds it back until it has cooled down") }
        if Self.saves(try print("/usr/bin/pmset", ["-g"], m.stopped)) { out.append("Low Power Mode is on, which makes it slower. It is in System Settings, Battery") }
        if out.count < 2, let at = s.booted, Date().timeIntervalSince(at) >= 14 * 86400 { out.append("It was not restarted for \(Int(Date().timeIntervalSince(at) / 86400)) days, and a restart often helps") }
        if !out.isEmpty { return out.prefix(3).joined(separator: ". ") + "." }
        return "Nothing holds this Mac back right now: the processor is at \(Int(s.cpu.rounded())) percent, and there is enough memory and disk space." + (s.loads.first.map { " The busiest is \(called($0, m)) with \(Int(($0.cpu / s.cores).rounded())) percent." } ?? "") + " Ask me again while it is slow."
    }
    private static let saver = Rule(#"\n\s*lowpowermode\s+1\b"#)
    static func saves(_ text: String) -> Bool { saver.has("\n" + text) }

    // MARK: quitting the busiest app

    private func mine(_ l: HealthReads.Load) -> Bool { tools.apps().contains { $0.pid == tools.me && Self.isOne($0, l) } }
    /// The same app. Safari's program lies in another place than its icon, so the name of the bundle counts, too.
    static func isOne(_ a: HealthApp, _ l: HealthReads.Load) -> Bool {
        guard let app = l.app else { return false }
        return a.path == app || app.hasPrefix("/System/") && a.path.split(separator: "/").last == app.split(separator: "/").last
    }
    /// The app to quit and why, or the reason that there is none.
    private func hog(memory: Bool, _ stopped: () -> Bool) throws -> (HealthApp, String) {
        guard !(tools.real && Self.away) else { throw Trouble("that only works on a Mac") }
        let s = try state(stopped), byMemory = memory || s.tight >= 2 && s.cpu < 70
        let all = byMemory ? s.loads.sorted { $0.kb > $1.kb } : s.loads
        guard let top = all.first else { throw Trouble("macOS did not say what is running") }
        let much = Int((top.cpu / s.cores).rounded()), has = byMemory ? "has about \(Self.ram(top.kb * 1024)) of memory" : "takes \(much) percent of the processor"
        // More than half of one core, or it is not what slows anything down.
        guard byMemory || top.cpu >= 50 else { throw Trouble("no app is slowing this Mac down right now. The busiest is \(top.name) with only \(much) percent") }
        if top.name == HealthReads.pages { throw Trouble("it is a web page that \(has). Close the tabs you don't need") }
        if let what = Self.known(top.name) { throw Trouble("it is \(top.name) that \(has), and that is \(what)") }
        guard let a = tools.apps().first(where: { Self.isOne($0, top) }) else { throw Trouble("it is \(top.name) that \(has). That is no app with a window, so I leave it alone") }
        guard a.pid != tools.me else { throw Trouble("it is me: TerpPilot \(has)") }
        guard !["/System/Library/CoreServices/Finder.app"].contains(a.path) else { throw Trouble("it is the Finder that \(has), and the Finder stays open") }
        return (a, has)
    }
    #if canImport(AppKit)
    private static let away = false
    #else
    private static let away = true
    #endif
    private func quit(_ app: HealthApp, _ m: Moment) throws -> String {
        let name = app.name
        guard try tools.quit(app, stopped: m.stopped) else { throw Trouble("\(name) is still open. It may be asking about unsaved work") }
        let tools = tools
        m.keep { if try tools.run("/usr/bin/open", ["-a", app.path], seconds: 8, stopped: { false }).code != 0 { throw Trouble("\(name) could not be opened again") } }
        return "\(name) is closed."
    }

    // MARK: battery, disk, the Mac

    /// Roughly, as one says it.
    static func lasting(_ minutes: Int, tongue: Tongue = .en) -> String {
        if tongue == .de {
            func some(_ n: Int, _ one: String, _ more: String) -> String { "\(n) \(n == 1 ? one : more)" }
            if minutes < 60 { return some(max(1, minutes), "Minute", "Minuten") }
            if minutes >= 2880 { return some(minutes / 1440, "Tag", "Tagen") }
            return some(minutes / 60, "Stunde", "Stunden") + (minutes % 60 == 0 ? "" : " und " + some(minutes % 60, "Minute", "Minuten"))
        }
        func some(_ n: Int, _ one: String) -> String { "\(n) \(one)\(n == 1 ? "" : "s")" }
        if minutes < 60 { return some(max(1, minutes), "minute") }
        if minutes >= 2880 { return some(minutes / 1440, "day") }
        return some(minutes / 60, "hour") + (minutes % 60 == 0 ? "" : " " + some(minutes % 60, "minute"))
    }
    static func charge(_ b: HealthReads.Battery, tongue: Tongue = .en) -> String {
        if tongue == .de {
            let at = "Der Akku ist bei \(b.percent) Prozent"
            switch b.state {
            case "discharging": return at + ". " + (b.minutes.map { "Das reicht noch etwa \(lasting($0, tongue: .de))." } ?? "Die Restlaufzeit steht noch nicht fest.")
            case "charging", "finishing charge": return at + " und lädt" + (b.minutes.map { ". Voll in etwa \(lasting($0, tongue: .de))." } ?? ".")
            case "charged": return at + " und hängt am Ladegerät."
            default: return at + (b.plugged ? ". Das Ladegerät ist angeschlossen, der Akku lädt aber gerade nicht." : ".")
            }
        }
        let at = "The battery is at \(b.percent) percent"
        switch b.state {
        case "discharging": return at + ". " + (b.minutes.map { "At this pace it lasts about \(lasting($0)) more." } ?? "macOS has not worked out yet how long it lasts. Ask me again in a few minutes.")
        case "charging", "finishing charge": return at + " and charging" + (b.minutes.map { ". It is full in about \(lasting($0))." } ?? ".")
        case "charged": return at + ", and the charger is connected."
        default: return at + (b.plugged ? ". The charger is connected, but the battery is not charging right now. macOS often waits, to protect it." : ".")
        }
    }
    static func wear(_ text: String, tongue: Tongue = .en) -> String {
        let de = tongue == .de
        guard let cycles = HealthReads.profile(text, "Cycle Count") else {
            if de { return text.contains("Power:") && !text.contains("Battery Information") ? "Dieser Mac hat keinen sichtbaren Akku." : "Den Akkuzustand konnte ich nicht lesen. Er steht in den Systemeinstellungen unter Batterie." }
            return text.contains("Power:") && !text.contains("Battery Information") ? "This Mac has no battery that I can see." : "macOS did not tell me how the battery is. It is in System Settings, Battery."
        }
        let state = HealthReads.profile(text, "Condition"), most = HealthReads.profile(text, "Maximum Capacity")
        if de {
            let cap = most.map { "Der Akku hat noch \($0.replacingOccurrences(of: "%", with: " Prozent")) seiner ursprünglichen Kapazität" } ?? "Die genaue Restkapazität wird nicht gemeldet"
            let cond = state.map { $0 == "Normal" ? " Der Zustand ist normal." : " macOS meldet: \($0)." } ?? ""
            return "\(cap), nach \(cycles) Ladezyklen.\(cond)"
        }
        return (most.map { "The battery still holds \($0.replacingOccurrences(of: "%", with: " percent")) of what it held when it was new" } ?? "macOS does not say how much the battery still holds") + ", after \(cycles) charge cycle\(cycles == "1" ? "" : "s")."
            + (state.map { $0 == "Normal" ? " macOS calls its condition normal." : " macOS says: \($0)." } ?? "")
    }
    static func space(_ all: Double, _ free: Double, _ room: Double?, tongue: Tongue = .en) -> String {
        let spare = (room ?? 0) - free, low = max(free, room ?? 0)
        if tongue == .de {
            return "Es sind \(size(free)) von \(size(all)) frei." + (spare > 5e9 ? " macOS kann bei Bedarf noch \(size(spare)) freigeben." : "") + (low < 10e9 || low < all * 0.05 ? " Das wird knapp." : "")
        }
        return "\(size(free)) of \(size(all)) are free on this Mac." + (spare > 5e9 ? " macOS can clear \(size(spare)) more by itself when it needs the room." : "") + (low < 10e9 || low < all * 0.05 ? " That is little, so it is time to clean up." : "")
    }
    static func since(_ at: Date, _ now: Date, _ zone: TimeZone = .current, tongue: Tongue = .en) -> String {
        let gone = now.timeIntervalSince(at)
        if tongue == .de {
            let f = DateFormatter(); f.locale = Locale(identifier: "de_DE"); f.timeZone = zone
            f.dateFormat = gone < 6 * 86400 ? "EEEE 'um' HH:mm 'Uhr'" : "d. MMMM"
            return "Dieser Mac läuft seit \(lasting(Int(gone / 60), tongue: .de)), gestartet am \(f.string(from: at))." + (gone >= 14 * 86400 ? " Ein Neustart tut ihm gelegentlich gut." : "")
        }
        let f = DateFormatter(); f.locale = Locale(identifier: "en_US_POSIX"); f.timeZone = zone
        f.dateFormat = gone < 6 * 86400 ? "EEEE 'at' HH:mm" : "d MMMM"
        return "This Mac was last started \(lasting(Int(gone / 60))) ago, on \(f.string(from: at))." + (gone >= 14 * 86400 ? " A restart now and then does it good." : "")
    }
    static func version(_ text: String, tongue: Tongue = .en) throws -> String {
        var all: [String: String] = [:]
        for l in text.split(separator: "\n") { let p = l.split(separator: ":", maxSplits: 1).map { $0.trimmingCharacters(in: .whitespaces) }; if p.count == 2 { all[p[0]] = p[1] } }
        guard let v = all["ProductVersion"] else { throw Trouble("macOS did not say its version") }
        let name = ["26": "Tahoe "][v.split(separator: ".").first.map(String.init) ?? ""] ?? ""
        if tongue == .de { return "Hier läuft macOS \(name)\(v)" + (all["BuildVersion"].map { ", Build \($0)." } ?? ".") }
        return "This is macOS \(name)\(v)" + (all["BuildVersion"].map { ", build \($0)." } ?? ".")
    }
    static func model(_ text: String, tongue: Tongue = .en) throws -> String {
        guard let name = HealthReads.profile(text, "Model Name") else { throw Trouble("macOS did not say which Mac this is") }
        let chip = HealthReads.profile(text, "Chip") ?? HealthReads.profile(text, "Processor Name"), ram = HealthReads.profile(text, "Memory")
        if tongue == .de {
            return "Das ist ein \(name)" + (chip.map { " mit dem Chip \($0)" } ?? "") + (ram.map { " und \($0) Arbeitsspeicher" } ?? "") + "."
        }
        return "This is a \(name)" + (chip.map { " with the \($0) chip" } ?? "") + (ram.map { "\(chip == nil ? " with" : " and") \($0) of memory" } ?? "") + "."
    }

    // MARK: the network

    private func ports(_ stopped: () -> Bool) throws -> [String: String] { HealthReads.ports(try print("/usr/sbin/networksetup", ["-listallhardwareports"], stopped)) }
    private func address(_ stopped: () -> Bool, tongue: Tongue = .en) throws -> String {
        let cards = HealthReads.cards(try print("/sbin/ifconfig", [], stopped)), ports = try ports(stopped), way = HealthReads.way(try print("/sbin/route", ["-n", "get", "default"], stopped))
        let mine = cards.filter { $0.up && $0.address != nil && ports[$0.name] != nil }.sorted { $0.name == way && $1.name != way }
        if tongue == .de {
            guard let first = mine.first, let a = first.address else { return "Dieser Mac hat gerade keine IP-Adresse, weil keine Netzwerkverbindung besteht." }
            let vpn = way.map { $0.hasPrefix("utun") || $0.hasPrefix("ppp") || $0.hasPrefix("ipsec") } ?? false
            return "Im lokalen Netzwerk hat dieser Mac die IP \(a) über \(ports[first.name] ?? first.name)." + (vpn ? " Ein VPN ist aktiv." : "")
        }
        guard let first = mine.first, let a = first.address else { return "This Mac has no IP address right now, because it is not connected to a network." }
        let vpn = way.map { $0.hasPrefix("utun") || $0.hasPrefix("ppp") || $0.hasPrefix("ipsec") } ?? false
        return "In your own network this Mac is \(a), over \(ports[first.name] ?? first.name)." + (vpn ? " A VPN is on, so websites see another address." : " Websites see the address of your router instead.")
    }
    private func network(_ stopped: () -> Bool, tongue: Tongue = .en) throws -> String {
        let de = tongue == .de
        guard let d = try ports(stopped).first(where: { HealthReads.isWifi($0.value) })?.key else { return de ? "Dieser Mac hat kein WLAN." : "This Mac has no Wi-Fi." }
        if try print("/usr/sbin/networksetup", ["-getairportpower", d], stopped).contains("): Off") { return de ? "WLAN ist ausgeschaltet." : "Wi-Fi is off." }
        guard let card = HealthReads.cards(try print("/sbin/ifconfig", [d], stopped)).first, card.up, card.address != nil else { return de ? "WLAN ist an, aber der Mac ist nicht verbunden." : "Wi-Fi is on, but this Mac is not connected to a network." }
        if case .known(let name) = HealthReads.network(try print("/usr/sbin/ipconfig", ["getsummary", d], stopped)) {
            return de ? "Dieser Mac ist mit dem WLAN „\(name.cut(60))“ verbunden." : "This Mac is on the Wi-Fi “\(name.cut(60))”."
        }
        return de ? "Der Mac ist mit einem WLAN verbunden, macOS gibt den Namen ohne Standortfreigabe aber nicht heraus." : "This Mac is connected to a Wi-Fi, but macOS only tells its name to apps that may know your location, and I don't ask for that. The Wi-Fi symbol in the menu bar shows it."
    }
    private func internet(_ stopped: () -> Bool, tongue: Tongue = .en) throws -> String {
        let de = tongue == .de
        guard HealthReads.way(try print("/sbin/route", ["-n", "get", "default"], stopped)) != nil else {
            if let d = try ports(stopped).first(where: { HealthReads.isWifi($0.value) })?.key, try print("/usr/sbin/networksetup", ["-getairportpower", d], stopped).contains("): Off") {
                return de ? "Nein, keine Verbindung. WLAN ist ausgeschaltet." : "No, this Mac is not connected to any network. Wi-Fi is off."
            }
            return de ? "Nein, dieser Mac ist nicht mit einem Netzwerk verbunden." : "No, this Mac is not connected to any network. Choose one in the Wi-Fi menu, or plug in a cable."
        }
        let r = try tools.run("/usr/bin/curl", ["-q", "-s", "-m", "6", "-w", "\n%{http_code} %{time_total}", "http://captive.apple.com/hotspot-detect.html"], seconds: 8, stopped: stopped)
        switch HealthReads.reach(r.code, r.text) {
        case .works(let t):
            if de { return "Ja, das Internet funktioniert." + (t.map { $0 > 2 ? " Es ist allerdings langsam." : "" } ?? "") }
            return "Yes, the internet works." + (t.map { $0 > 2 ? " But it is slow: Apple's server took \(String(format: "%.0f", $0)) seconds to answer." : "" } ?? "")
        case .door: return de ? "Dieses Netzwerk verlangt zuerst eine Anmeldung im Browser." : "This network wants something from you first, such as a sign-in. Open any page in the browser, and it should show."
        case .names:
            let there = try tools.run("/sbin/ping", ["-c", "1", "-t", "2", "1.1.1.1"], seconds: 4, stopped: stopped).code == 0
            if de { return there ? "Nur halb: Das Internet ist erreichbar, aber DNS-Namen werden nicht aufgelöst." : "Nein, es besteht keine Verbindung ins Internet." }
            return there ? "Only half: the internet can be reached, but the names of websites are not found. That is the DNS server. Restarting the router often helps." : "No, this Mac is connected to a network, but the internet can't be reached from it. Restarting the router often helps."
        case .none: return de ? "Nein, dieser Mac ist im Netzwerk, erreicht aber kein Internet." : "No, this Mac is connected to a network, but the internet can't be reached from it. Restarting the router often helps."
        }
    }

    // MARK: sound

    private func noise(_ m: Moment) throws -> String {
        let de = m.tongue == .de
        guard let on = tools.sounding() else { throw Trouble("macOS does not say which app plays sound") }
        let procs = HealthReads.procs(try print("/bin/ps", ["-Awwxo", "pid=,pcpu=,rss=,comm="], m.stopped)).filter { on.contains($0.pid) && $0.pid != tools.me }
        let names = HealthReads.loads(procs).map { called($0, m) }
        guard !names.isEmpty else { return de ? "Gerade gibt keine App Ton aus." : "No app plays sound right now. If it is a hum from the Mac itself, that is the fan. Ask me what uses the processor." }
        if de { return names.count == 1 ? "Gerade spielt \(names[0]) Ton ab." : "Ton geben gerade aus: \(Self.listed(Array(names.sorted().prefix(4)), tongue: .de))." }
        return names.count == 1 ? "It is \(names[0]) that has its sound on." : "These have their sound on: \(Self.listed(Array(names.sorted().prefix(4))))."
    }

    // MARK: the printer

    private static let alerts: [(String, String)] = [
        ("offline", "can't be reached. Check that it is switched on and in the same network as this Mac"), ("media-empty", "is out of paper"), ("media-needed", "wants paper"), ("media-jam", "has a paper jam"), ("door-open", "has an open door"), ("cover-open", "has an open cover"), ("toner-empty", "is out of toner"), ("marker-supply-empty", "is out of ink"),
        ("output-area-full", "has a full output tray"), ("connecting-to-device", "does not answer yet. Check that it is switched on"), ("timed-out", "did not answer. Check that it is switched on"), ("shutdown", "is switched off"), ("toner-low", "is low on toner"), ("marker-supply-low", "is low on ink"),
    ]
    private func printers(_ stopped: () -> Bool) throws -> [HealthReads.Printer] {
        guard !(tools.real && Self.away) else { throw Trouble("that only works on a Mac") }
        let text = try print("/usr/bin/lpstat", ["-l", "-p"], stopped), all = HealthReads.printers(text, jobs: try print("/usr/bin/lpstat", ["-o"], stopped))
        // Not understood is not the same as none.
        guard !all.isEmpty || text.flat.isEmpty || text.contains("No destinations") else { throw Trouble("macOS did not say which printers there are") }
        return all
    }
    /// The ones that fit the name. "My office printer" is all of them if none is called that.
    static func fitting(_ name: String?, _ all: [HealthReads.Printer]) -> [HealthReads.Printer] {
        let want = Set(Words.clean(name ?? "")); if want.isEmpty { return all }
        let hit = all.filter { want.isSubset(of: Words.clean($0.name + " " + $0.queue.replacingOccurrences(of: "_", with: " "))) }
        return hit.isEmpty ? all : hit
    }
    /// The one printer that is paused. With two of them it is not clear which one is meant.
    private func paused(_ name: String?, _ stopped: () -> Bool) throws -> HealthReads.Printer? {
        let off = Self.fitting(name, try printers(stopped)).filter { $0.paused && !$0.queue.hasPrefix("-") }
        return off.count == 1 ? off[0] : nil
    }
    private func printer(_ name: String?, _ stopped: () -> Bool) throws -> String {
        let every = try printers(stopped), fit = Self.fitting(name, every)
        guard !fit.isEmpty else { return "No printer is set up on this Mac. You can add one in System Settings, Printers & Scanners." }
        let off = fit.filter(\.paused)
        if off.count > 1 { return "\(off.count) printers are paused: \(Self.listed(off.map(\.name))). Say “resume the printer” with the name of the one you want." }
        if let p = off.first { return "\(p.name) is paused. Say “resume the printer”, and I ask once more and let it go on." }
        let ill = fit.compactMap { p in Self.alerts.first { a in p.alerts.contains { $0.contains(a.0) } }.map { "\(p.name) \($0.1)" } }
        if !ill.isEmpty { return ill.prefix(3).joined(separator: ". ") + "." }
        let usual = HealthReads.usual(try print("/usr/bin/lpstat", ["-d"], stopped)), p = fit.first { $0.queue == usual } ?? fit[0]
        let waits = p.jobs == 0 ? "nothing waits to be printed" : p.jobs == 1 ? "1 document waits" : "\(p.jobs) documents wait"
        return "As far as this Mac knows, \(p.name) is \(p.busy ? "printing" : "ready"), and \(waits). If nothing comes out, check that it is switched on and in the same network, and switch it off and on again."
    }
    private func resume(_ p: HealthReads.Printer, _ m: Moment) throws -> String {
        guard let now = try printers(m.stopped).first(where: { $0.queue == p.queue }) else { throw Trouble("\(p.name) is not set up on this Mac any more") }
        guard now.paused else { return "\(p.name) goes on already." }
        let r = try tools.run("/usr/sbin/cupsenable", [p.queue], seconds: 6, stopped: m.stopped)
        guard r.code == 0 else { throw Trouble("macOS did not let me do that. Open System Settings, Printers & Scanners, choose \(p.name), open its queue and press Resume") }
        guard try printers(m.stopped).first(where: { $0.queue == p.queue })?.paused == false else { throw Trouble("\(p.name) is still paused. It may not be reachable: check that it is switched on") }
        let tools = tools
        m.keep { if try tools.run("/usr/sbin/cupsdisable", [p.queue], seconds: 6, stopped: { false }).code != 0 { throw Trouble("\(p.name) could not be paused again") } }
        return "\(p.name) goes on" + (now.jobs == 0 ? "." : now.jobs == 1 ? ", and 1 document is on its way." : ", and \(now.jobs) documents are on their way.")
    }
}

/// What a question named, until it is answered.
final class HealthOffer: @unchecked Sendable {
    enum What { case quit(HealthApp), resume(HealthReads.Printer) }
    private let lock = NSLock(); private var what: What?
    func set(_ w: What?) { lock.withLock { what = w } }
    func take() -> What? { lock.withLock { defer { what = nil }; return what } }
}
