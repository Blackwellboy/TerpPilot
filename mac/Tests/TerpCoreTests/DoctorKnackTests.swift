import Foundation
import Testing
@testable import TerpCore

private func looked(_ change: (inout Doctor.Facts) -> Void = { _ in }) -> [Doctor.Check] { var f = Doctor.Facts(); f.brain = "On this Mac"; change(&f); return Doctor.checks(f) }
private func row(_ name: String, _ all: [Doctor.Check]) -> Doctor.Check? { all.first { $0.name == name } }

@Suite struct DoctorsWords {
    @Test(arguments: ["Is everything working?", "is everything okay", "Is everything set up correctly?", "What's wrong with you?", "what’s wrong with you", "Hey Terp, what is wrong with you?", "What's wrong with Terp?", "is something wrong with you", "Are you working properly?", "why aren't you working",
                      "check yourself", "run a self check", "run a health check on yourself", "do you have all the permissions you need", "is TerpPilot working?"])
    func his(_ t: String) { #expect(Knacks.asked(t) == ["do": "doctor"]) }
    @Test(arguments: ["what's wrong", "what's wrong with this", "what's wrong with my mac", "what's wrong with this page", "is everything working on this page", "is everything okay on the website", "check everything", "check all", "check it", "is the printer working", "are you there", "are you working on it",
                      "what is wrong with you people", "is everything working in the spreadsheet", "run diagnostics", "open doctor", "is everyone okay", "is everything okay with mom", "test", "why don't you work on the report", "what's wrong with", "are you working tomorrow", "write is everything working"])
    func notHis(_ t: String) { #expect(DoctorKnack().asked(Reflexes.plain(t), t) == nil) }
    @Test func practiceTouchesNothing() { #expect(throws: Trouble.self) { try DoctorKnack().serve(Step(["do": "doctor"]), Moment(store: temporary())) } }
    @Test func waits() async throws {
        await calm()
        #expect(try Doctor.wait(5) { [Doctor.Check("a", true)] }.count == 1)
        #expect(throws: Trouble.self) { try Doctor.wait(0.1) { try? await Task.sleep(nanoseconds: 3_000_000_000); return [] } }
        #expect(throws: Halt.self) { try Doctor.wait(5, stopped: { throw Halt() }) { try? await Task.sleep(nanoseconds: 3_000_000_000); return [] } }
    }
}

@Suite struct SetupAccounts {
    typealias Check = DoctorMac.AccountCheck

    @Test @MainActor func onlyAnExplicitSignInCanStartTheBrowser() async {
        var starts = 0, checks = 0
        for provider in [Check.Provider.chatgpt, .claude, .antigravity] {
            for status in [Doctor.Sign.no, .key, .unknown, .yes, .notNeeded] {
                let attempt = Check(provider)
                let answer = await attempt.read(current: { attempt }, status: { checks += 1; return status },
                                                signIn: { starts += 1; return .yes })
                #expect(answer == (status == .notNeeded ? .unknown : status))
            }
        }
        #expect(starts == 0 && checks == 15)
        for provider in [Check.Provider.chatgpt, .claude, .antigravity] {
            let attempt = Check(provider, signIn: true)
            let answer = await attempt.read(current: { attempt }, status: { checks += 1; return .no },
                                            signIn: { starts += 1; return .yes })
            #expect(answer == .yes)
        }
        #expect(starts == 3 && checks == 15)
    }

    @Test @MainActor func codexBrowserReturnStillNeedsPlanEvidence() async {
        for failed in [Doctor.Sign.key, .unknown, .no, .notNeeded] {
            let request = Check(.chatgpt, signIn: true)
            var current = request
            let answer = await request.read(current: { current }, status: { .yes }, signIn: { failed })
            #expect(answer == (failed == .notNeeded ? .unknown : failed))
            let stale = await request.read(current: { current }, status: { .yes }, signIn: {
                current = Check(.claude)
                return .yes
            })
            #expect(stale == nil)
        }
    }

    @Test func recoveryNamesTheAccountAndDistinguishesUncertainty() {
        for provider in [Check.Provider.chatgpt, .claude, .antigravity] {
            let unknown = provider.message(.unknown), key = provider.message(.key)
            #expect(unknown.contains(provider.name) && unknown.contains("verify") && !unknown.contains("signed out"))
            #expect(key.contains(provider.name) && key.contains("charges"))
            #expect(provider.message(.no).contains("signed out"))
        }
        #expect(Check.Provider.chatgpt.message(.key).contains("codex login in Terminal"))
        #expect(Check.Provider.chatgpt.message(.unknown).contains("codex login status"))
        #expect(Check.Provider.claude.message(.no).contains("Claude app"))
    }

    @Test @MainActor func returningToTheSameProviderRejectsLateChecksAndSignIns() async {
        let pending = Check(.claude, signIn: true), replacement = Check(.claude)
        var started = false
        let skipped = await pending.read(current: { replacement }, status: { .no }, signIn: { started = true; return .yes })
        #expect(skipped == nil && !started)
        for signing in [false, true] {
            let first = Check(.claude, signIn: signing), retry = Check(.claude)
            var current = first
            func switchAway() async -> Doctor.Sign {
                current = Check(.chatgpt)
                await Task.yield()
                current = retry
                return .no
            }
            let stale = await first.read(current: { current }, status: switchAway, signIn: switchAway)
            #expect(stale == nil)
            let latest = await retry.read(current: { current }, status: { .yes }, signIn: { .no })
            #expect(latest == .yes)
        }
    }

    @Test @MainActor func aCancelledCheckCannotReportAnAccount() async {
        let task = Task { @MainActor in
            let check = Check(.chatgpt)
            return await check.read(current: { check }, status: {
                withUnsafeCurrentTask { $0?.cancel() }
                return .yes
            }, signIn: { .no })
        }
        let result = await task.value
        #expect(result == nil)
    }
}

@Suite struct DoctorsFindings {
    @Test func allWell() {
        let all = looked()
        #expect(all.allSatisfy { $0.ok && $0.fix.isEmpty }); #expect(Doctor.code(all) == 0); #expect(Doctor.spoken(all) == "I checked, and everything I need is here.")
    }
    @Test func aDeviceIsNotAnAudioTest() throws {
        let mic = "Microphone"
        let muted = looked { $0.input = .init(way: .bluetooth, muted: true, gain: 0.7) }
        let m = try #require(row(mic, muted))
        #expect(!m.ok && m.seen.contains("Bluetooth") && m.fix.contains("Unmute"))
        #expect(row("Microphone allowed", muted)?.ok == true)
        #expect(row("Speech recognition", muted)?.ok == true)
        #expect(Doctor.spoken(muted).contains("Unmute"))
        #expect(Doctor.verdict(muted).contains("microphone"))
        #expect(Doctor.code(muted) == 0)        // typing still works
        let zero = looked { $0.input = .init(way: .usb, muted: nil, gain: 0) }
        #expect(row(mic, zero)?.ok == false)
        #expect(row(mic, zero)?.fix.contains("Input volume") == true)
        let tiny = looked { $0.input = .init(way: .builtIn, muted: false, gain: 0.001) }
        #expect(row(mic, tiny)?.ok == true)    // never round a positive setting down to zero
        let unknown = looked { $0.input = .init(way: .made, muted: nil, gain: nil) }
        let u = try #require(row(mic, unknown))
        #expect(u.ok && u.seen.contains("virtual or aggregate") && u.seen.contains("Audio not tested"))
        #expect(u.seen.contains("Input level"))
        let denied = looked { $0.mic = .no }
        #expect(row("Microphone allowed", denied)?.fix.contains("Privacy & Security") == true)
        #expect(Doctor.spoken(denied).contains("Privacy & Security"))
        #expect(row(mic, looked { $0.microphone = false })?.fix.contains("Connect") == true)
    }
    @Test func speechChecksTheSelectedLanguage() throws {
        let english = Locale(identifier: "en_US"), german = Locale(identifier: "de_DE")
        let speech = "Speech recognition"
        let missing = looked { $0.recognition(.de, available: true, locale: german, installed: [english]) }
        let note = try #require(row(speech, missing))
        #expect(!note.ok && !note.needed && note.seen.contains("German") && note.fix.contains("Talk"))
        #expect(row("German voice", missing) != nil)
        #expect(row("English voice", missing) == nil)
        let ready = looked { $0.recognition(.de, available: true, locale: german, installed: [Locale(identifier: "de-DE")]) }
        #expect(row(speech, ready)?.ok == true)
        let unsupported = looked { $0.recognition(.de, available: true, locale: nil, installed: [english]) }
        #expect(row(speech, unsupported)?.fix.contains("another language") == true)
        let wrong = looked { $0.recognition(.de, available: true, locale: english, installed: [english]) }
        #expect(row(speech, wrong)?.ok == false)
        let unavailable = looked { $0.recognition(.de, available: false, locale: nil, installed: []) }
        #expect(row(speech, unavailable)?.fix.contains("still type") == true)
        #expect(row("Microphone", unavailable)?.ok == true)
    }
    @Test func aSpeechServerIsNeverProbedOrNamed() throws {
        let service = SpeechServerConfig(enabled: true, address: "https://private-device.invalid/v1", model: "private-model")
        let german = Locale(identifier: "de_DE"), fallback = "Apple model for fallback and spoken approvals"
        let all = looked {
            $0.mic = .unknown
            $0.recognition(.de, available: true, locale: german, installed: [Locale(identifier: "en_US")], server: service)
        }
        let remote = try #require(row("Speech server", all)), local = try #require(row(fallback, all))
        #expect(!remote.ok && !remote.needed && remote.seen.contains("Not contacted"))
        #expect(!local.ok && !local.needed && local.seen.contains("German"))
        #expect(local.fix.contains("turn off") && !local.fix.contains("automatically"))
        #expect(row("Speech recognition", all) == nil)
        #expect(row("Microphone allowed", all)?.ok == false)
        #expect(Doctor.code(all) == 0 && Doctor.verdict(all).contains("not tested"))
        for text in [Doctor.json(all), Doctor.text(all), Doctor.spoken(all), Doctor.report(all, facts: [], names: [], secrets: [])] {
            #expect(!text.contains("private-device") && !text.contains("private-model"))
        }
        for available in [true, false] {
            let noApple = looked { $0.recognition(.de, available: available, locale: nil, installed: [], server: service) }
            #expect(row(fallback, noApple)?.ok == false && Doctor.code(noApple) == 0)
        }
        let installed = looked {
            $0.mic = .no
            $0.recognition(.de, available: true, locale: german, installed: [german], server: service)
        }
        #expect(row(fallback, installed)?.ok == true && row("Speech server", installed)?.ok == false)
        #expect(Doctor.code(installed) == 1)
    }
    @Test func disabledOrBlankSpeechServerUsesApple() {
        for service in [SpeechServerConfig(), SpeechServerConfig(enabled: true, address: " \t ")] {
            let all = looked {
                $0.mic = .unknown
                $0.recognition(.de, available: true, locale: Locale(identifier: "de_DE"), installed: [], server: service)
            }
            #expect(row("Speech server", all) == nil)
            #expect(row("Speech recognition", all)?.fix.contains("microphone access") == true)
        }
    }
    @Test func everyFaultHasAFix() {
        let all = looked { f in
            f.major = 15; f.silicon = false; f.place = "/Volumes/TerpPilot/TerpPilot.app"; f.readOnly = true; f.signature = .none; f.hands = .no; f.mic = .unasked; f.microphone = false; f.pictures = true; f.picture = .no
            f.automation = [("Finder", .no)]; f.model = false; f.signed = .no; f.shortcut = false; f.voice = false; f.free = 1000; f.writable = false
        }
        #expect(all.allSatisfy { !$0.fix.isEmpty || $0.ok }); #expect(all.filter(\.ok).map(\.name) == ["Brain, On this Mac"]); #expect(Doctor.code(all) == 1)
    }
    @Test(arguments: [("/private/var/folders/ab/T/AppTranslocation/1234/d/TerpPilot.app", true, false, true), ("/Volumes/TerpPilot/TerpPilot.app", true, false, true), ("/Volumes/Big/TerpPilot.app", false, false, false), ("/Users/me/Downloads/TerpPilot.app", false, false, false),
                      ("/Users/me/x/.build/debug", false, false, false), ("/Applications/TerpPilot.app", false, true, true), ("/Users/me/Applications/TerpPilot.app", false, true, true)])
    func places(_ path: String, _ readOnly: Bool, _ ok: Bool, _ needed: Bool) {
        let c = row("Where it is", looked { $0.place = path; $0.readOnly = readOnly })
        #expect(c?.ok == ok); #expect(c?.needed == needed); #expect(c?.seen.contains("/") == false)
    }
    @Test func fromATerminalItDoesNotGuess() {
        let all = looked { $0.hands = .unknown; $0.mic = .unknown; $0.shortcut = nil }
        for n in ["Accessibility", "Microphone allowed", "Shortcut", "Dictation shortcut"] { #expect(row(n, all)?.ok == false); #expect(row(n, all)?.needed == false) }
        #expect(row("Accessibility", all)?.fix == Doctor.elsewhere)
        let pen = row("Dictation shortcut", all)
        #expect(pen?.seen.isEmpty == false && pen?.fix.isEmpty == false)
        #expect(!TalkShortcut.pens.contains { pen?.seen.contains($0.name) == true })
        #expect(pen?.seen != row("Dictation shortcut", looked { $0.dictation(preferred: nil, active: nil) })?.seen)
        #expect(Doctor.code(all) == 0)
    }
    @Test func talkCanRegisterWithoutDictation() throws {
        for preferred in [nil, 0, -1] as [Int?] {
            let all = looked { $0.dictation(preferred: preferred, active: nil) }
            let talk = try #require(row("Shortcut", all))
            let pen = try #require(row("Dictation shortcut", all))
            #expect(talk.ok && talk.seen.contains("⌃⌥L"))
            #expect(pen.mark == "NOTE" && !pen.needed && !pen.seen.isEmpty && !pen.fix.isEmpty)
            #expect(row("Accessibility", all)?.ok == true && Doctor.code(all) == 0)
            #expect(Doctor.spoken(all).lowercased().contains("dictation"))
            #expect(Doctor.report(all, facts: [], names: [], secrets: []).contains("NOTE  Dictation shortcut"))
        }
    }
    @Test func automaticDictationFallbackDoesNotHideSelectedAppAccess() throws {
        let binding = HotKeyBinding<Int> { _ in true }
        let bound = binding.selectPen(nil) { i in binding.select(i) { i == 1 ? i : nil } }
        let all = looked {
            $0.accessibility(.some)
            $0.dictation(preferred: nil, active: bound?.index)
        }
        let pen = try #require(row("Dictation shortcut", all))
        #expect(pen.mark == "NOTE" && pen.seen.contains("⌃⌥E"))
        #expect(row("Shortcut", all)?.ok == true && Doctor.code(all) == 0)
        let spoken = Doctor.spoken(all), report = Doctor.report(all, facts: [], names: [], secrets: [])
        #expect(spoken.contains("Control Option E") && spoken.contains("Choose Apps"))
        #expect(report.contains("⌃⌥E") && report.contains("selected apps"))
    }
    @Test func failedDictationSwitchReportsTheRetainedKeyUntilRetry() throws {
        let binding = HotKeyBinding<Int> { _ in true }
        func choose(_ preferred: Int, free: Int) -> [Doctor.Check] {
            let bound = binding.selectPen(preferred) { i in binding.select(i, refresh: true) { i == free ? i : nil } }
            return looked { $0.dictation(preferred: preferred, active: bound?.index) }
        }
        let healthy = choose(1, free: 1)
        let chosen = try #require(row("Dictation shortcut", healthy))
        #expect(Doctor.spoken(healthy).contains("Control Option E registered"))
        #expect(!Doctor.verdict(healthy).contains("Check the dictation shortcut"))
        #expect(chosen.ok && chosen.seen.contains("⌃⌥E"))
        let failed = choose(0, free: 1)
        let held = try #require(row("Dictation shortcut", failed))
        #expect(held.mark == "NOTE" && held.seen.contains("⌃⌥E") && !held.fix.isEmpty)
        #expect(Doctor.code(failed) == 0 && Doctor.spoken(failed).contains("Control Option E"))
        #expect(Doctor.report(failed, facts: [], names: [], secrets: []).contains("⌃⌥E"))
        let retried = choose(0, free: 0)
        let restored = try #require(row("Dictation shortcut", retried))
        #expect(restored.ok && restored.seen.contains("⌃⌥D") && !restored.seen.contains("⌃⌥E"))
        #expect(!Doctor.spoken(retried).contains("Control Option E"))
        #expect(Doctor.spoken(retried).contains("Control Option D registered"))
    }
    @Test func selectedAppsAreAChoiceAndTheShortcutStillWorks() throws {
        let limited = Trust.reach(any: true, all: false)
        let all = looked { $0.accessibility(limited); $0.dictation(preferred: nil, active: 0) }
        let pen = try #require(row("Dictation shortcut", all))
        #expect(pen.ok && pen.seen.contains("⌃⌥D") && pen.fix.isEmpty)
        let access = try #require(row("Accessibility", all))
        #expect(access.mark == "NOTE" && !access.ok && !access.needed)
        #expect(access.fix.contains("dictation") && access.fix.contains("Choose Apps"))
        #expect(!access.fix.contains("Override System Protections"))
        #expect(row("Shortcut", all)?.ok == true && Doctor.code(all) == 0)
        #expect(Doctor.verdict(all).contains("selected apps"))
        #expect(Doctor.spoken(all).contains("Control Option D registered"))
        #expect(Doctor.spoken(all).contains("selected apps") && Doctor.spoken(all).contains("Choose Apps"))
        let report = Doctor.report(all, facts: [], names: [], secrets: [])
        #expect(report.contains("NOTE  Accessibility: access is limited to selected apps"))
        let busy = looked { $0.accessibility(limited); $0.shortcut = false }
        #expect(Doctor.code(busy) == 1 && Doctor.spoken(busy).contains("Shortcut"))
    }
    @Test(arguments: [true, false], [true, false])
    func dictationNotesStayVisibleTogether(limited: Bool, missingInput: Bool) {
        let locale = Locale(identifier: "en_US")
        for enabled in [true, false] {
            let server = SpeechServerConfig(enabled: enabled, address: "https://private-device.invalid/v1")
            let all = looked {
                $0.accessibility(limited ? .some : .all)
                $0.microphone = !missingInput
                $0.recognition(.en, available: true, locale: locale, installed: [locale], server: server)
            }
            let heading = Doctor.verdict(all), spoken = Doctor.spoken(all)
            #expect(Doctor.code(all) == 0)
            #expect(heading.contains("selected apps") == limited)
            #expect(spoken.contains("Choose Apps") == limited)
            #expect(heading.contains("Speech server not tested") == enabled)
            #expect(spoken.contains("didn't test the speech server") == enabled)
            #expect(heading.contains("microphone") == missingInput)
            #expect(spoken.contains("Connect a microphone") == missingInput)
            #expect(!spoken.contains("private-device") && !heading.contains("private-device"))
        }
    }
    @Test func requiredFixComesBeforeCombinedDictationNotes() {
        let all = looked {
            $0.accessibility(.some)
            $0.serverSpeech = true
            $0.microphone = false
            $0.mic = .no
        }
        #expect(Doctor.code(all) == 1 && Doctor.verdict(all) == "Not right yet: 1")
        let spoken = Doctor.spoken(all)
        #expect(spoken.contains("Microphone allowed") && spoken.contains("Privacy & Security"))
        #expect(!spoken.contains("Choose Apps") && !spoken.contains("speech server"))
    }
    @Test func aPermissionChangeClearsTheSelectedAppsNote() {
        for reach in [Trust.reach(any: true, all: true), Trust.reach(any: true, all: nil)] {
            let full = looked { $0.accessibility(.some); $0.accessibility(reach) }
            #expect(row("Accessibility", full)?.mark == "PASS")
            #expect(Doctor.code(full) == 0 && !Doctor.verdict(full).contains("selected apps"))
        }
        let denied = looked { $0.accessibility(.some); $0.accessibility(Trust.reach(any: false, all: false)) }
        #expect(row("Accessibility", denied)?.bad == true && Doctor.code(denied) == 1)
        #expect(row("Accessibility", denied)?.fix.contains("Show app") == true)
    }
    @Test func signingIn() {
        #expect(Doctor.code(looked { $0.signed = .no }) == 2); #expect(Doctor.code(looked { $0.signed = .key }) == 2); #expect(Doctor.code(looked { $0.signed = .unknown }) == 0)
        #expect(Doctor.code(looked { $0.signed = .no; $0.hands = .no }) == 1)
        let gone = looked { $0.trouble = "Needs the Codex app."; $0.signed = .no }
        #expect(row("Signed in", gone) == nil); #expect(Doctor.code(gone) == 1)
    }
    @Test func aPlanMustBeIdentified() {
        #expect(DoctorMac.codexStatus("Logged in using ChatGPT") == .yes)
        #expect(DoctorMac.codexStatus("Not logged in") == .no)
        #expect(DoctorMac.codexStatus("Logged in using an API key") == .key)
        #expect(DoctorMac.codexStatus("Logged in using another account") == .unknown)
        #expect(DoctorMac.codexStatus("Login failed. Try ChatGPT.") == .unknown)
        let claude = looked { $0.brain = "Claude Code"; $0.signed = .key; $0.untried = true }
        #expect(row("Signed in", claude)?.fix.contains("Claude plan") == true)
        #expect(row("Brain, Claude Code", claude)?.seen.contains("Try steps model") == true)
        let chat = looked { $0.brain = "ChatGPT"; $0.signed = .key }
        #expect(row("Signed in", chat)?.fix.contains("codex login") == true)
    }
    @Test(arguments: ["", " \t \n", "\u{00A0}"])
    func missingStepsIsALocalFailure(_ steps: String) async throws {
        var f = Doctor.Facts(); f.brain = "Claude Code"
        await DoctorMac.claude(&f, steps: steps, questions: "available") {
            Issue.record("A blank steps model should not launch an account check")
            return .yes
        }
        let all = Doctor.checks(f), brain = try #require(row("Brain, Claude Code", all))
        #expect(!brain.ok && brain.needed && brain.seen.contains("Model for steps"))
        #expect(!f.untried && row("Signed in", all) == nil)
        #expect(Doctor.code(all) == 1)
        #expect(!Doctor.text(all).contains("Try steps model"))
    }
    @Test func validStepsAndUnknownLoginStaySeparate() async throws {
        for status in [Doctor.Sign.yes, .unknown, .no, .key] {
            var f = Doctor.Facts(); f.brain = "Claude Code"
            await DoctorMac.claude(&f, steps: "  available\n", questions: "") { status }
            let all = Doctor.checks(f), brain = try #require(row("Brain, Claude Code", all))
            let login = try #require(row(status == .unknown ? "Claude Code account check" : "Signed in", all))
            #expect(f.trouble == nil && f.untried)
            #expect(brain.ok == (status == .yes))
            #expect(login.ok == (status == .yes))
            #expect(brain.seen.contains("model not asked"))
            if status == .unknown {
                #expect(row("Signed in", all) == nil)
                #expect(login.seen.contains("could not verify"))
                #expect(!login.fix.contains("Press Sign in"))
                #expect(Doctor.code(all) == 1 && !Doctor.fine(all))
            } else {
                #expect(Doctor.code(all) == (status == .yes ? 0 : 2))
            }
        }
    }
    @Test(arguments: [false, true]) func antigravityUsesWordsEvenWithPicturesOn(_ pictures: Bool) throws {
        let checks = looked {
            $0.brain = "Gemini, through Antigravity"; $0.windowInput = .antigravity
            $0.picture = .no; $0.pictures = pictures
        }
        let access = try #require(row("Screen Recording", checks))
        #expect(access.mark == "NOTE" && Doctor.code(checks) == 0)
        #expect(access.seen.contains("reading drawn text") && access.seen.contains("text only") && access.seen.contains("Google"))
        #expect(access.fix.contains("Screen & System Audio Recording") && !access.fix.contains("Pictures"))
        #expect(row("Pictures of windows", checks) == nil)
    }
    @Test func screenAccessAndImageSharingAreSeparate() throws {
        let name = "Screen Recording"
        let local = try #require(row(name, looked()))
        #expect(local.ok && local.seen.contains("on this Mac") && !local.seen.contains("send pictures"))
        let text = looked { $0.picture = .no; $0.pictures = true; $0.windowInput = .textServer }
        #expect(row(name, text)?.mark == "NOTE" && Doctor.code(text) == 0)
        let off = looked { $0.picture = .no; $0.windowInput = .images }
        #expect(row(name, off)?.seen.contains("Pictures off") == true && Doctor.code(off) == 0)
        let on = looked { $0.picture = .no; $0.pictures = true; $0.windowInput = .images }
        #expect(row(name, on)?.bad == true && Doctor.code(on) == 1)
        let allowed = try #require(row(name, looked { $0.pictures = true; $0.windowInput = .images }))
        #expect(allowed.ok && allowed.seen.contains("send pictures"))
        let terminal = looked { $0.picture = .unknown; $0.pictures = true; $0.windowInput = .images }
        #expect(row(name, terminal)?.fix == Doctor.elsewhere && Doctor.code(terminal) == 0)
    }
    @Test(arguments: [false, true])
    func missingSpeechModelCompetesOnlyWithRequiredScreenAccess(_ pictures: Bool) {
        let all = looked {
            $0.picture = .no; $0.pictures = pictures; $0.windowInput = .images
            $0.speech = true; $0.mic = .yes; $0.microphone = true; $0.model = false
        }
        let spoken = Doctor.spoken(all)
        #expect(Doctor.text(all).contains(Doctor.captureFix))
        if pictures {
            #expect(Doctor.code(all) == 1 && spoken.hasPrefix("One thing is not right. Screen Recording:"))
        } else {
            #expect(Doctor.code(all) == 0 && spoken.contains("Speech recognition:"))
            #expect(spoken.contains("Talk online to request the Apple speech model") && !spoken.contains("Screen Recording"))
        }
    }
    @Test func optionalScreenAdviceYieldsOnlyToActionableNotes() {
        let voice = looked { $0.picture = .no; $0.automation = [("Finder", .unknown)]; $0.voice = false }
        #expect(Doctor.spoken(voice).contains("English voice:"))
        let screen = looked { $0.picture = .no }
        #expect(Doctor.spoken(screen).contains("Screen & System Audio Recording"))
        let terminal = looked { $0.picture = .unknown }
        #expect(Doctor.spoken(terminal).contains("macOS answers for the program"))
        #expect(!Doctor.spoken(terminal).contains("Screen & System Audio Recording"))
    }
    @Test func accessibilityAndLocationAgreeForTemporaryCopies() throws {
        for path in ["/var/folders/x/T/AppTranslocation/1234/d/Renamed.app", "/Volumes/Installer/Renamed.app"] {
            let checks = looked { $0.place = path; $0.readOnly = true; $0.hands = .no }
            let location = try #require(row("Where it is", checks))
            let permission = try #require(row("Accessibility", checks))
            #expect(!location.ok && !permission.ok && location.fix == permission.fix)
            #expect(permission.fix.contains("Applications") && !permission.fix.contains("Show app"))
            #expect(!Doctor.json(checks).contains("Renamed.app"))
        }
    }
    @Test func permissionAdviceDoesNotPublishThePath() throws {
        let place = "/Users/private/Other/TerpPilot.app"
        let app = looked { $0.hands = .no; $0.place = place }
        let advice = try #require(row("Accessibility", app))
        #expect(advice.fix.contains("Show app") && advice.fix.contains("Quit and reopen"))
        #expect(!Doctor.text(app).contains(place) && !Doctor.json(app).contains("private"))
        let source = looked { $0.hands = .no; $0.place = "/build/debug" }
        let terminal = try #require(row("Accessibility", source))
        #expect(terminal.fix.contains("terminal") && !terminal.fix.contains("Show app"))
    }
    @Test func told() throws {
        let all = looked { $0.hands = .no; $0.model = false }
        let t = Doctor.text(all)
        #expect(t.contains("    FIX   Accessibility: not allowed\n          System Settings")); #expect(t.contains("    NOTE  Speech recognition")); #expect(t.hasSuffix("Not right yet: 1"))
        let o = try #require(JSONSerialization.jsonObject(with: Data(Doctor.json(all).utf8)) as? [String: Any]), rows = try #require(o["checks"] as? [[String: Any]])
        #expect(o["ok"] as? Bool == false); #expect(rows.count == all.count); #expect(Set(rows[0].keys) == ["name", "ok", "needed", "seen", "fix"])
        #expect(Doctor.spoken(all).hasPrefix("One thing is not right. Accessibility: "))
        #expect(Doctor.spoken(looked { $0.model = false }).hasPrefix("Everything I need is here. One thing"))
    }
}

@Suite struct DoctorsReport {
    @Test func sameVersionCanIdentifyDifferentMacBuilds() {
        let base = ["CFBundleShortVersionString": "0.1.1", "CFBundleVersion": "2"]
        let plain = "TerpPilot for Mac 0.1.1 (2)"
        #expect(Doctor.buildDescription([:]) == "TerpPilot for Mac from a build folder")
        #expect(Doctor.buildDescription(base) == plain)
        for revision in ["123456abcdef", "abcde2345610", "123456abcdef-modified"] {
            var info = base
            info["TerpPilotRevision"] = revision
            let line = Doctor.buildDescription(info)
            #expect(line == plain + " · " + revision)
            #expect(Doctor.report([], facts: [line], names: [], secrets: []).hasPrefix(line))
        }
        for unexpected in ["private/branch", "123456abcdef /Users/me", "abc", "123456abcdef\nprivate"] {
            var info = base
            info["TerpPilotRevision"] = unexpected
            #expect(Doctor.buildDescription(info) == plain)
        }
    }

    private func clean(_ t: String) -> String { Doctor.clean(t, names: ["adal", "Ada Lovelace", "Ada’s MacBook Pro", "Adas-MacBook-Pro.local"], secrets: ["hunter2hunter2"]) }
    @Test(arguments: ["/Users/adal/My Secret Plans/tax.pdf", "at ~/Documents/Divorce Papers is", "file:///Users/other/Secret Thing/x", "/Volumes/Secret Disk", "https://secret.example.com/v1?key=abc", "http://me:secret@127.0.0.1:8080/v1", "Bearer secretsecretsecret", "sk-ant-secret0123456789", "token: secret",
                      "api_key=secret", "password = secret", "secret@example.com", "secret-box.local", "ollama at secret.ts.net", "ghp_secret0123456789abcdef", "eyJsecretsecret.abc.def", "\"/private/var/secret/a\"", "ssh://secret/x"])
    func gone(_ t: String) { let c = clean(t).lowercased(); #expect(!["secret", "divorce", "plans", "disk", "thing", "tax"].contains { c.contains($0) }, "\(c)") }
    @Test func who() {
        #expect(clean("Hello Ada, from ADAL on Ada's MacBook Pro") == "Hello <name>, from <name> on <name>")
        #expect(clean("Lovelace") == "<name>"); #expect(!clean("x hunter2hunter2 y").contains("hunter2"))
        #expect(clean("nothing at 192.168.1.20, port 1234") == "nothing at <address>, port 1234")
        #expect(clean("fe80::1c2b:3d4e:5f60:7182 and fd00::5") == "<address> and <address>")
        #expect(clean("id 123e4567-e89b-12d3-a456-426614174000") == "id <key>")
        #expect(clean("0123456789abcdef0123456789abcdef") == "<key>")
    }
    @Test(arguments: ["TerpPilot 0.1.0", "macOS 26.1, Build 25B78", "Chip: Apple M5 Ultra", "Screens: 2560 x 1440 at 2x", "http://127.0.0.1:11434/v1", "Your own local model, qwen3-coder-30b-a3b-instruct-q4", "claude-opus-5-6", "for this Mac only, so after each new build macOS wants its permissions again", "Adapter", "50 GB free", "⌃⌥L", "and/or 24/7"])
    func stays(_ t: String) { #expect(clean(t) == t) }
    @Test func whole() {
        let r = Doctor.report(looked { $0.trouble = "Ada, http://10.0.0.5:1234/v1 did not answer" }, facts: ["TerpPilot 0.1.0"], names: ["Ada Lovelace"], secrets: [])
        #expect(r.hasPrefix("TerpPilot 0.1.0\nNot right yet: 1\nPASS  macOS: 26.0\n")); #expect(r.contains("FIX   Brain, On this Mac: <name>, http://<address> did not answer")); #expect(!r.contains("10.0.0.5"))
    }
}
