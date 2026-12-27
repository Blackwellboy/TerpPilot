import Foundation
import Testing
@testable import TerpCore

/// A Mac made of what the real tools print.
final class HealthFake: HealthTools, @unchecked Sendable {
    let real = false, me = 900
    var says: [String: String] = [:], codes: [String: Int] = [:], ran: [String] = [], open: [HealthApp] = [], quitted: [String] = [], stays = false, free: Double?, warm = false, loud: [Int]? = []
    var onRun: (HealthFake, String) -> Void = { _, _ in }
    func run(_ path: String, _ args: [String], seconds: Double, stopped: () -> Bool) throws -> (code: Int, text: String) {
        let line = ([path.split(separator: "/").last.map(String.init) ?? ""] + args).joined(separator: " ")
        ran.append(line); onRun(self, line)
        let key = says.keys.filter { line.hasPrefix($0) }.max { $0.count < $1.count }
        return (key.flatMap { codes[$0] } ?? 0, key.flatMap { says[$0] } ?? "")
    }
    func apps() -> [HealthApp] { open }
    func quit(_ app: HealthApp, stopped: () -> Bool) throws -> Bool { quitted.append(app.name); return !stays }
    func room() -> Double? { free }
    func hot() -> Bool { warm }
    func sounding() -> [Int]? { loud }
}

private let healthPs = """
    1   0.5  21504 /sbin/launchd
  410  12.3 310288 /System/Library/PrivateFrameworks/SkyLight.framework/Resources/WindowServer
  611 402.8 812400 /Applications/Google Chrome.app/Contents/MacOS/Google Chrome
  640 200.1 1520144 /Applications/Google Chrome.app/Contents/Frameworks/Google Chrome Framework.framework/Versions/143.0.7499.41/Helpers/Google Chrome Helper (Renderer).app/Contents/MacOS/Google Chrome Helper (Renderer)
  702   3.0 204800 /System/Volumes/Preboot/Cryptexes/App/System/Applications/Safari.app/Contents/MacOS/Safari
  711   9.0 404800 /System/Volumes/Preboot/Cryptexes/OS/System/Library/Frameworks/WebKit.framework/Versions/A/XPCServices/com.apple.WebKit.WebContent.xpc/Contents/MacOS/com.apple.WebKit.WebContent
  900   0.4  90000 /Applications/TerpPilot.app/Contents/MacOS/TerpPilot
  950   1.0   2000 /bin/ps
"""
private let healthSysctl = """
hw.logicalcpu: 8
hw.memsize: 17179869184
kern.memorystatus_vm_pressure_level: 1
kern.boottime: { sec = 1764842400, usec = 482913 } Thu Dec  4 11:00:00 2025
"""
private let healthVm = """
Mach Virtual Memory Statistics: (page size of 16384 bytes)
Pages free:                                5633.
Pages active:                            263170.
Pages inactive:                          259311.
Pages speculative:                         2980.
Pages throttled:                              0.
Pages wired down:                        131072.
Pages purgeable:                          10000.
"Translation faults":                1184862201.
Pages copy-on-write:                   61243122.
File-backed pages:                       170611.
Anonymous pages:                         403216.
Pages stored in compressor:              806512.
Pages occupied by compressor:            131072.
Swapins:                                 123456.
"""
private let healthDf = """
Filesystem   1024-blocks      Used Available Capacity  Mounted on
/dev/disk3s5   482797652 391063224  60943280    87%    /System/Volumes/Data
"""
private let healthPorts = """

Hardware Port: Ethernet Adapter (en4)
Device: en4
Ethernet Address: 1a:2b:3c:4d:5e:6f

Hardware Port: Wi-Fi
Device: en0
Ethernet Address: a1:b2:c3:d4:e5:f6

Hardware Port: Thunderbolt Bridge
Device: bridge0
Ethernet Address: 36:f1:c2:00:11:22

VLAN Configurations
===================
"""
private let healthIf = """
lo0: flags=8049<UP,LOOPBACK,RUNNING,MULTICAST> mtu 16384
\toptions=1203<RXCSUM,TXCSUM,TXSTATUS,SW_TIMESTAMP>
\tinet 127.0.0.1 netmask 0xff000000
\tinet6 ::1 prefixlen 128
en4: flags=8863<UP,BROADCAST,SMART,RUNNING,SIMPLEX,MULTICAST> mtu 1500
\tether 1a:2b:3c:4d:5e:6f
\tmedia: none
\tstatus: inactive
en0: flags=8863<UP,BROADCAST,SMART,RUNNING,SIMPLEX,MULTICAST> mtu 1500
\toptions=6460<TSO4,TSO6,CHANNEL_IO,PARTIAL_CSUM,ZEROINVERT_CSUM>
\tether a1:b2:c3:d4:e5:f6
\tinet6 fe80::10c5:93ff:fe1a:1%en0 prefixlen 64 secured scopeid 0xb
\tinet 192.168.1.23 netmask 0xffffff00 broadcast 192.168.1.255
\tnd6 options=201<PERFORMNUD,DAD>
\tmedia: autoselect
\tstatus: active
utun4: flags=8051<UP,POINTOPOINT,RUNNING,MULTICAST> mtu 1380
\tinet 10.8.0.2 --> 10.8.0.2 netmask 0xffffff00
"""
private let healthRoute = """
   route to: default
destination: default
       mask: default
    gateway: 192.168.1.1
  interface: en0
      flags: <UP,GATEWAY,DONE,STATIC,PRCLONING,GLOBAL>
"""
private let healthLp = """
printer HP_LaserJet_Pro disabled since Thu Dec  4 10:11:12 2025 -
\tPaused
\tForm mounted:
\tContent types: any
\tPrinter types: unknown
\tDescription: HP LaserJet Pro
\tAlerts: paused
\tLocation: Office
\tConnection: direct
printer EPSON_ET_2850 is idle.  enabled since Fri Dec  5 09:00:00 2025
\tForm mounted:
\tDescription: EPSON ET-2850 Series
\tAlerts: offline-report
\tLocation:
"""
private let healthJobs = """
HP_LaserJet_Pro-41      ada             34816   Thu Dec  4 10:11:12 2025
HP_LaserJet_Pro-42      ada              1024   Thu Dec  4 10:12:00 2025
"""
private func healthMac() -> HealthFake {
    let f = HealthFake()
    f.says = ["ps": healthPs, "sysctl": healthSysctl, "vm_stat": healthVm, "df": healthDf, "networksetup -listallhardwareports": healthPorts, "networksetup -getairportpower": "Wi-Fi Power (en0): On\n", "ifconfig": healthIf, "ifconfig en0": "en0: " + healthIf.components(separatedBy: "\nen0: ")[1],
              "route": healthRoute, "lpstat -l -p": healthLp, "lpstat -o": healthJobs, "lpstat -d": "system default destination: EPSON_ET_2850\n", "curl": "<HTML><HEAD><TITLE>Success</TITLE></HEAD><BODY>Success</BODY></HTML>\n\n200 0.084213"]
    f.open = [HealthApp(pid: 611, name: "Google Chrome", path: "/Applications/Google Chrome.app"), HealthApp(pid: 702, name: "Safari", path: "/Applications/Safari.app"), HealthApp(pid: 900, name: "TerpPilot", path: "/Applications/TerpPilot.app")]
    return f
}
private func healthSay(_ f: HealthFake, _ what: String, keep: @escaping (@escaping () throws -> Void) -> Void = { _ in }, hidden: String? = nil) throws -> String {
    try HealthKnack(tools: f).serve(Step(["do": "health", "what": what]), Moment(store: temporary(), isPrivate: { $0 == hidden }, keep: keep))
}
private func healthAsked(_ t: String) -> [String: String]? { HealthKnack().asked(Reflexes.plain(t), t) }

@Suite struct HealthWords {
    @Test(arguments: [
        ("Why is my Mac slow?", "slow"), ("why is my MacBook Pro so slow today", "slow"), ("My Mac is really slow.", "slow"), ("what's slowing down my Mac", "slow"), ("speed up my computer", "slow"), ("why is everything so slow", "slow"),
        ("What's using my CPU?", "cpu"), ("what is using up all my CPU", "cpu"), ("which app is using the most CPU", "cpu"), ("what's draining my battery", "cpu"), ("why is my Mac so hot", "cpu"), ("why is the fan so loud", "cpu"),
        ("What's using my memory?", "memory"), ("which app takes the most memory", "memory"), ("how much RAM is free", "memory"), ("what's eating my ram", "memory"), ("how much memory do I have left", "memory"),
        ("How full is my battery?", "battery"), ("how much battery do I have left", "battery"), ("How long will the battery last?", "battery"), ("what's my battery at", "battery"), ("hey terp, is my Mac charging", "battery"), ("how much battery is left", "battery"),
        ("how healthy is my battery", "battery health"), ("what's my battery health", "battery health"), ("do I need a new battery", "battery health"),
        ("How much disk space is left?", "disk"), ("how much space do I have left", "disk"), ("how much storage is left on my Mac", "disk"), ("is my disk full", "disk"), ("how much free space do I have", "disk"), ("am I running out of space", "disk"),
        ("How long has my Mac been on?", "uptime"), ("when did I last restart my Mac", "uptime"), ("what's my Mac's uptime", "uptime"),
        ("What's my IP address?", "ip"), ("tell me my IP", "ip"), ("Which Wi-Fi am I on?", "wifi"), ("what wifi network am I on", "wifi"), ("what network am I connected to", "wifi"), ("is my wifi on", "wifi"), ("what's the name of my wi-fi", "wifi"),
        ("Is my internet working?", "internet"), ("how much space is there left on my Mac", "disk"), ("how much disk space do I have", "disk"), ("how much memory is my mac using", "memory"), ("how much memory does my mac have", "memory"), ("is the internet down", "internet"), ("am I online", "internet"), ("why is my internet not working", "internet"), ("why isn't the wifi working", "internet"), ("my internet is down", "internet"), ("the wifi doesn't work", "internet"),
        ("My printer is offline.", "printer"), ("why is my printer offline", "printer"), ("why won't my printer print", "printer"), ("I can't print", "printer"), ("resume my printer", "printer"), ("fix my printer", "printer"),
        ("What macOS do I have?", "version"), ("which version of macOS am I on", "version"), ("what's my macOS version", "version"), ("What Mac do I have?", "model"), ("what chip is in my Mac", "model"),
        ("What makes that noise?", "sound"), ("what's making that noise", "sound"), ("where is that sound coming from", "sound"), ("which app is playing music", "sound"),
        ("Quit the app that is slowing it down.", "quit"), ("quit the app that's slowing down my Mac", "quit"), ("close whatever is using the most CPU", "quit"), ("quit the app that's using the most memory", "quit"),
    ]) func understood(_ t: String, _ what: String) { #expect(healthAsked(t)?["what"] == what, "\(t)") }

    @Test(arguments: [
        "open battery settings", "click battery", "battery", "open activity monitor", "search for mac battery", "how much space is left on this page", "how full is my phone's battery", "what's my wifi password", "turn off wifi", "turn the wifi on", "wifi off",
        "print this", "print", "add a printer", "open the printer settings", "write a note that my mac is slow", "write that my printer is offline", "tell Ada my internet is down", "is my order here", "what's this", "what's that", "what's playing", "scroll down slowly", "make it faster", "slow down",
        "why is it so slow", "restart my mac", "restart the computer", "shut down the computer", "close it", "quit chrome", "quit the app", "close the window", "tell me when my battery is full", "remind me to charge my battery", "how much memory did my grandma have", "how do I free up disk space",
        "how much storage does iCloud give me", "how much space does the sofa need", "why is my mac slow and what can I do about it", "is my mac slow compared to the new one", "what mac should i buy", "what macos came after sonoma", "how long is the battery warranty", "mute the sound", "the sound is too loud", "turn the sound off",
        "quit the app that is slowing it down and open mail", "what is the best battery", "my printer", "which wifi router is good", "is the internet archive down", "why is my ex offline", "is my mom online", "how long has my mac been out of support", "what is a cpu", "how much space", "how much space is", "how much memory is", "how much battery is", "how much disk space", "what's my wifi", "how long has my mac been", "is my internet", "why is my mac", "what version is my", "how full is my",
    ]) func left(_ t: String) { #expect(healthAsked(t) == nil, "\(t)") }

    @Test func details() {
        #expect(healthAsked("quit the app that's eating all my memory")?["of"] == "memory")
        #expect(healthAsked("my office printer is offline")?["name"] == "office")
        #expect(healthAsked("my printer is offline")?["name"] == nil)
    }
    @Test func knownToAll() {
        #expect(Knacks.asked("How full is my battery?")?["do"] == "health")
        #expect(HealthKnack().guide.contains(#""do":"health""#))
        #expect(HealthKnack().told(Step(["do": "health", "what": "battery"])) == "Checked the battery")
    }
}

@Suite struct HealthParsers {
    @Test func programs() {
        let all = HealthReads.procs(healthPs)
        #expect(all.count == 8)
        #expect(all[3].path.hasSuffix("Google Chrome Helper (Renderer)"))
        let l = HealthReads.loads(all)
        #expect(l[0].name == "Google Chrome" && l[0].app == "/Applications/Google Chrome.app" && abs(l[0].cpu - 602.9) < 0.01 && l[0].kb == 2332544)
        #expect(HealthReads.owner("/usr/libexec/backupd").name == "backupd" && HealthReads.owner("/usr/libexec/backupd").app == nil)
        #expect(HealthReads.owner("(zsh)").name == "(zsh)")
        #expect(HealthReads.procs("  PID %CPU RSS COMM\nps: illegal option\n").isEmpty)
    }
    @Test func memory() {
        #expect(HealthReads.used(healthVm) == 10_737_418_240.0)
        #expect(HealthReads.used("vm_stat: failed") == nil)
        #expect(HealthReads.sysctl(healthSysctl)["hw.memsize"] == "17179869184")
        #expect(HealthReads.booted(HealthReads.sysctl(healthSysctl)["kern.boottime"]) == Date(timeIntervalSince1970: 1764842400))
        #expect(HealthReads.sysctl("sysctl: unknown oid 'hw.nothing'\nhw.logicalcpu: 8")["hw.logicalcpu"] == "8")
    }
    @Test func battery() {
        func b(_ s: String, _ from: String = "Battery Power") -> HealthReads.Battery? { HealthReads.battery("Now drawing from '\(from)'\n -InternalBattery-0 (id=21889123)\t\(s) present: true\n") }
        #expect(b("85%; discharging; 4:32 remaining") == .init(percent: 85, state: "discharging", minutes: 272, plugged: false))
        #expect(b("99%; discharging; (no estimate)") == .init(percent: 99, state: "discharging", minutes: nil, plugged: false))
        #expect(b("60%; charging; 1:05 remaining", "AC Power") == .init(percent: 60, state: "charging", minutes: 65, plugged: true))
        #expect(b("100%; charged; 0:00 remaining", "AC Power") == .init(percent: 100, state: "charged", minutes: nil, plugged: true))
        #expect(b("80%; AC attached; not charging", "AC Power") == .init(percent: 80, state: "AC attached", minutes: nil, plugged: true))
        #expect(HealthReads.battery("Now drawing from 'AC Power'\n") == nil)
        #expect(HealthReads.battery("Now drawing from 'AC Power'\n -Back-UPS ES 700G FW:871.O4 .D USB FW:O4 (id=3997696)\t100%; charging present: true\n") == nil)
    }
    @Test func disk() {
        let d = HealthReads.disk(healthDf)
        #expect(d?.all == 482797652 * 1024 && d?.free == 60943280 * 1024)
        #expect(HealthReads.disk("df: /System/Volumes/Data: No such file or directory") == nil)
    }
    @Test func network() {
        let c = HealthReads.cards(healthIf)
        #expect(c.map(\.name) == ["lo0", "en4", "en0", "utun4"])
        #expect(c[0].address == nil && !c[1].up && c[2] == .init(name: "en0", up: true, address: "192.168.1.23"))
        #expect(HealthReads.ports(healthPorts) == ["en4": "Ethernet Adapter (en4)", "en0": "Wi-Fi", "bridge0": "Thunderbolt Bridge"])
        #expect(HealthReads.way(healthRoute) == "en0")
        #expect(HealthReads.way("route: writing to routing socket: not in table\n") == nil)
        #expect(HealthReads.network("<dictionary> {\n  BSSID : <redacted>\n  InterfaceType : WiFi\n  SSID : <redacted>\n  Security : WPA2_PSK\n}") == .hidden)
        #expect(HealthReads.network("<dictionary> {\n  BSSID : a:b\n  SSID : Ada: home 5G\n}") == .known("Ada: home 5G"))
        #expect(HealthReads.reach(0, "<HTML>Success</HTML>\n200 0.08") == .works(0.08))
        #expect(HealthReads.reach(0, "<html>Welcome to the hotel</html>\n200 0.08") == .door)
        #expect(HealthReads.reach(0, "\n302 0.08") == .door)
        #expect(HealthReads.reach(6, "\n000 0.0") == .names)
        #expect(HealthReads.reach(28, "\n000 6.0") == .none)
    }
    @Test func printers() {
        let p = HealthReads.printers(healthLp, jobs: healthJobs)
        #expect(p == [.init(queue: "HP_LaserJet_Pro", name: "HP LaserJet Pro", paused: true, busy: false, alerts: ["paused"], jobs: 2), .init(queue: "EPSON_ET_2850", name: "EPSON ET-2850 Series", paused: false, busy: false, alerts: ["offline-report"], jobs: 0)])
        #expect(HealthReads.printers("lpstat: No destinations added.\n", jobs: "").isEmpty)
        #expect(HealthReads.printers("printer A now printing A-7.  enabled since Fri\n\tSending data to printer.\n", jobs: "A-7 ada 1 Fri\n")[0] == .init(queue: "A", name: "A", paused: false, busy: true, alerts: [], jobs: 1))
        #expect(HealthReads.usual("system default destination: EPSON_ET_2850\n") == "EPSON_ET_2850")
        #expect(HealthReads.usual("no system default destination\n") == nil)
    }
    @Test func texts() throws {
        #expect(HealthKnack.charge(.init(percent: 85, state: "discharging", minutes: 272, plugged: false)) == "The battery is at 85 percent. At this pace it lasts about 4 hours 32 minutes more.")
        #expect(HealthKnack.charge(.init(percent: 80, state: "AC attached", minutes: nil, plugged: true)).contains("not charging"))
        #expect(HealthKnack.wear("Battery Information:\n      Health Information:\n          Cycle Count: 212\n          Condition: Normal\n          Maximum Capacity: 89%\n") == "The battery still holds 89 percent of what it held when it was new, after 212 charge cycles. macOS calls its condition normal.")
        #expect(HealthKnack.wear("Power:\n    System Power Settings:\n") == "This Mac has no battery that I can see.")
        #expect(HealthKnack.space(494e9, 62.4e9, 82e9) == "62 GB of 494 GB are free on this Mac. macOS can clear 20 GB more by itself when it needs the room.")
        #expect(HealthKnack.space(494e9, 4.2e9, nil) == "4.2 GB of 494 GB are free on this Mac. That is little, so it is time to clean up.")
        #expect(HealthKnack.since(Date(timeIntervalSince1970: 1764842400), Date(timeIntervalSince1970: 1764842400 + 3 * 86400 + 60), TimeZone(identifier: "UTC")!) == "This Mac was last started 3 days ago, on Thursday at 10:00.")
        #expect(try HealthKnack.version("ProductName:\t\tmacOS\nProductVersion:\t\t26.1\nBuildVersion:\t\t25B78\n") == "This is macOS Tahoe 26.1, build 25B78.")
        #expect(throws: Trouble.self) { try HealthKnack.version("") }
        #expect(try HealthKnack.model("Hardware:\n\n    Hardware Overview:\n\n      Model Name: MacBook Pro\n      Chip: Apple M3 Pro\n      Memory: 18 GB\n      Serial Number (system): XYZ\n") == "This is a MacBook Pro with the Apple M3 Pro chip and 18 GB of memory.")
        #expect(HealthKnack.saves("System-wide power settings:\nCurrently in use:\n lowpowermode         1\n") && !HealthKnack.saves(" lowpowermode         0\n"))
    }
}

@Suite struct HealthDoing {
    @Test func reading() throws {
        let f = healthMac()
        #expect(try healthSay(f, "cpu") == "The processor is at 79 percent. Google Chrome takes the most, 75, then WindowServer with 2 and web pages, most likely in Safari with 1.")
        #expect(try healthSay(f, "cpu", hidden: "Google Chrome").hasPrefix("The processor is at 79 percent. An app that you keep private takes the most"))
        #expect(try healthSay(f, "memory").hasPrefix("10 GB of 16 GB of memory are in use. The most is taken by Google Chrome with about 2.2 GB, "))
        #expect(try healthSay(f, "ip") == "In your own network this Mac is 192.168.1.23, over Wi-Fi. Websites see the address of your router instead.")
        #expect(try healthSay(f, "wifi").contains("I don't ask for that"))
        #expect(try healthSay(f, "internet") == "Yes, the internet works.")
        #expect(try healthSay(f, "battery") == "This Mac has no battery that I can see.")
        #expect(f.quitted.isEmpty && !f.ran.contains { $0.hasPrefix("cups") })
        #expect(throws: Trouble.self) { try healthSay(f, "rm") }
    }
    @Test func slowness() throws {
        let f = healthMac()
        #expect(try healthSay(f, "slow").hasPrefix("Google Chrome takes 75 percent of the processor. You can say"))
        f.says["ps"] = "  1 700.0 1000 /System/Library/Frameworks/CoreServices.framework/Frameworks/Metadata.framework/Versions/A/Support/mds_stores"
        #expect(try healthSay(f, "slow").contains("Spotlight"))
        f.says["ps"] = "  1 10.0 1000 /usr/libexec/logd"; f.says["sysctl"] = healthSysctl.replacingOccurrences(of: "1764842400", with: "\(Int(Date().timeIntervalSince1970) - 3600)")
        #expect(try healthSay(f, "slow").hasPrefix("Nothing holds this Mac back right now"))
        f.warm = true
        #expect(try healthSay(f, "slow").contains("hot"))
    }
    @Test func offline() throws {
        let f = healthMac()
        f.says["curl"] = "\n000 0.0"; f.codes["curl"] = 6
        #expect(try healthSay(f, "internet").contains("DNS"))
        f.says["ping"] = ""; f.codes["ping"] = 2
        #expect(try healthSay(f, "internet").hasPrefix("No, "))
        f.says["route"] = "route: writing to routing socket: not in table"; f.says["networksetup -getairportpower"] = "Wi-Fi Power (en0): Off\n"
        #expect(try healthSay(f, "internet").hasSuffix("Wi-Fi is off."))
        #expect(try healthSay(f, "wifi") == "Wi-Fi is off.")
    }
    @Test func noise() throws {
        let f = healthMac()
        f.loud = [640, 900]; #expect(try healthSay(f, "sound") == "It is Google Chrome that has its sound on.")
        f.loud = [900]; #expect(try healthSay(f, "sound").hasPrefix("No app plays sound"))
        f.loud = nil; #expect(throws: Trouble.self) { try healthSay(f, "sound") }
    }
    @Test func quitsOnlyWhatWasNamed() throws {
        let f = healthMac(), k = HealthKnack(tools: f), s = Step(["do": "health", "what": "quit"]), m = Moment(store: temporary())
        #expect(throws: Trouble.self) { try k.serve(s, m) }
        #expect(f.quitted.isEmpty)
        #expect(k.question(s, spoken: "") == "Quit Google Chrome. It takes 75 percent of the processor")
        // Something else is busy by the time of the yes.
        f.says["ps"] = "  702 700.0 1000 /System/Volumes/Preboot/Cryptexes/App/System/Applications/Safari.app/Contents/MacOS/Safari"
        #expect(try k.serve(s, m) == "Google Chrome is closed.")
        #expect(f.quitted == ["Google Chrome"])
        #expect(throws: Trouble.self) { try k.serve(s, m) }
        #expect(f.quitted.count == 1)
        #expect(k.question(s, spoken: "") == "Quit Safari. It takes 88 percent of the processor")
        f.stays = true
        #expect(throws: Trouble.self) { try k.serve(s, m) }
    }
    @Test(arguments: ["  900 700.0 10 /Applications/TerpPilot.app/Contents/MacOS/TerpPilot", "  1 700.0 10 /usr/libexec/backupd", "  5 700.0 10 /opt/homebrew/bin/node", "  611 20.0 10 /Applications/Google Chrome.app/Contents/MacOS/Google Chrome", ""])
    func neverQuits(_ ps: String) {
        let f = healthMac(); f.says["ps"] = ps
        let k = HealthKnack(tools: f), s = Step(["do": "health", "what": "quit"])
        #expect(k.question(s, spoken: "") == nil)
        #expect(throws: Trouble.self) { try k.serve(s, Moment(store: temporary())) }
        #expect(f.quitted.isEmpty)
    }
    @Test func printer() throws {
        let f = healthMac(), k = HealthKnack(tools: f), s = Step(["do": "health", "what": "printer"])
        var back: [() throws -> Void] = []
        let m = Moment(store: temporary(), keep: { back.append($0) })
        #expect(k.question(s, spoken: "") == "Let the printer HP LaserJet Pro go on. It is paused, and 2 documents that wait will be printed")
        #expect(!f.ran.contains { $0.hasPrefix("cupsenable") })
        f.onRun = { f, l in if l == "cupsenable HP_LaserJet_Pro" { f.says["lpstat -l -p"] = healthLp.replacingOccurrences(of: "disabled since", with: "is idle.  enabled since") } }
        #expect(try k.serve(s, m) == "HP LaserJet Pro goes on, and 2 documents are on their way.")
        #expect(back.count == 1); try back[0](); #expect(f.ran.last == "cupsdisable HP_LaserJet_Pro")
        #expect(k.question(s, spoken: "") == nil)
        #expect(try k.serve(s, m) == "EPSON ET-2850 Series can't be reached. Check that it is switched on and in the same network as this Mac.")
    }
    @Test func printerThatStaysPaused() throws {
        let f = healthMac(), k = HealthKnack(tools: f), s = Step(["do": "health", "what": "printer"]), m = Moment(store: temporary())
        #expect(try k.serve(s, m).contains("is paused"))                       // nobody was asked, so nothing is changed
        #expect(!f.ran.contains { $0.hasPrefix("cupsenable") })
        _ = k.question(s, spoken: ""); #expect(throws: Trouble.self) { try k.serve(s, m) }
        #expect(k.question(Step(["do": "health", "what": "printer", "name": "epson"]), spoken: "") == nil)
        f.says["lpstat -l -p"] = "lpstat: No destinations added.\n"
        #expect(try k.serve(s, m).hasPrefix("No printer is set up"))
        f.says["lpstat -l -p"] = "lpstat: Scheduler is not running.\n"; #expect(throws: Trouble.self) { try k.serve(s, m) }
    }
    @Test func declined() async {
        let f = healthMac(), k = HealthKnack(tools: f)
        #expect(k.question(Step(["do": "health", "what": "quit"]), spoken: "") != nil)
        // The no ended it. The next question of any kind lets go of what was named.
        #expect(k.question(Step(["do": "health", "what": "cpu"]), spoken: "") == nil)
        #expect(throws: Trouble.self) { try k.serve(Step(["do": "health", "what": "quit"]), Moment(store: temporary())) }
        #expect(f.quitted.isEmpty)
    }
    @Test func practiceTouchesNothing() { #expect(throws: Trouble.self) { try HealthKnack().serve(Step(["do": "health", "what": "cpu"]), Moment(store: temporary())) } }
    @Test func helper() async throws {
        await calm()
        let r = try HealthHere.start("/bin/echo", ["a b"], seconds: 5, stopped: { false })
        #expect(r.code == 0 && r.text == "a b\n")
        // More than a pipe holds.
        #expect(try HealthHere.start("/usr/bin/seq", ["1", "60000"], seconds: 20, stopped: { false }).text.count > 300_000)
        #expect(throws: Trouble.self) { try HealthHere.start("/bin/sleep", ["20"], seconds: 0.2, stopped: { false }) }
        #expect(throws: Halt.self) { try HealthHere.start("/bin/sleep", ["20"], seconds: 9, stopped: { true }) }
        #expect(throws: Trouble.self) { try HealthHere.start("/usr/bin/there-is-none", [], seconds: 1, stopped: { false }) }
    }
}
