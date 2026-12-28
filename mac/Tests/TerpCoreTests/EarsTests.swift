import AVFoundation
import Foundation
import Speech
import Testing
@testable import TerpCore

@Suite struct SpeechModelPreparation {
    @Test func failureIdentifiesTheLanguageAndAllowsRetry() async throws {
        let locale = Locale(identifier: "fr_FR")
        var ready: Locale?
        do {
            ready = try await Ears.prepareModel(.fr, locale: locale) { _ in
                throw NSError(domain: NSURLErrorDomain, code: NSURLErrorNotConnectedToInternet,
                              userInfo: [NSLocalizedDescriptionKey: "private download details"])
            }
            Issue.record("A failed download was marked ready")
        } catch let error as Down {
            #expect(error.description.contains("French speech model"))
            #expect(error.description.contains("internet") && error.description.contains("Talk"))
            #expect(!error.description.contains("microphone") && !error.description.contains("private download details"))
        }
        #expect(ready == nil)
        var installed: Locale?
        ready = try await Ears.prepareModel(.fr, locale: locale) { installed = $0 }
        #expect(installed == locale && ready == locale)
    }

    @Test func unsupportedLanguageNeverRequestsAnInstall() async throws {
        do {
            _ = try await Ears.prepareModel(.zh, locale: nil) { _ in Issue.record("Unexpected download") }
            Issue.record("An unsupported language was marked ready")
        } catch let error as Down {
            #expect(error.description.contains("Mandarin Chinese") && error.description.contains("another language"))
        }
    }

    @Test(arguments: ["task", "download", "user", "cancelled before returning"])
    func cancellationIsNotAnInstallationFailure(_ cause: String) async throws {
        let preparation = Task {
            try await Ears.prepareModel(.en, locale: Locale(identifier: "en_US")) { _ in
                switch cause {
                case "task": throw CancellationError()
                case "download": throw URLError(.cancelled)
                case "user": throw CocoaError(.userCancelled)
                default: withUnsafeCurrentTask { $0?.cancel() }
                }
            }
        }
        do {
            _ = try await preparation.value
            Issue.record("A cancelled preparation was marked ready")
        } catch is CancellationError {}
    }
}

@Suite struct RecognitionHints {
    @Test func unmuteRebuildsHintsForTheCurrentAppAndRejectsAnOldRead() async throws {
        let ears = Ears()
        ears.pretendCall()
        let first = try #require(ears.requestHints())
        first(["Old window"])
        let delayed = try #require(ears.requestHints())
        _ = ears.pretend("old command")
        SpeechHints.setMuted(true, on: ears) { Issue.record("Reloaded while muted") }
        #expect(ears.muted && ears.requestHints() == nil && ears.recognitionHints.isEmpty)
        #expect(ears.latest == nil)

        SpeechHints.setMuted(false, on: ears) {
            let fresh = SpeechHints.read(app: "Notes", bundle: "test.notes", routines: ["Daily"], closed: Closed(),
                                         trusted: { true }, window: { Fake([Row(id: 1, kind: .button, label: "New label")]) },
                                         apps: { [] })
            if let fresh { ears.requestHints()?(fresh.names) }
        }
        delayed(["Old label"])
        #expect(!ears.muted && ears.recognitionHints == ["Daily", "New label"])
        await ears.stop()
    }

    @Test(arguments: ["window", "unknown", "permission", "exclusion"])
    func onlyAVerifiedEmptyFinderDesktopKeepsLocalVocabulary(_ change: String) throws {
        let closed = Closed([Shut(name: "Vault")]), access = Locked(wrappedValue: true)
        let count = Locked<Int?>(wrappedValue: 0)
        func read(_ bundle: String = "com.apple.finder") -> SpeechHints? {
            SpeechHints.read(app: "Finder", bundle: bundle, routines: ["Daily", "Vault"], closed: closed,
                             trusted: { access.wrappedValue }, finderWindows: { count.wrappedValue },
                             window: { Issue.record("Requested a desktop screen"); return nil },
                             apps: { ["Vault", "Notes", "notes"] })
        }
        let desktop = try #require(read())
        #expect(desktop.names == ["Daily", "Notes"] && desktop.current())
        #expect(read("test.other") == nil)
        switch change {
        case "window": count.wrappedValue = 1
        case "unknown": count.wrappedValue = nil
        case "permission": access.wrappedValue = false
        default: closed.all = [Shut(name: "Finder", bundle: "com.apple.finder")]
        }
        #expect(!desktop.current())
        #expect(read() == nil)
    }

    @Test func finderOpeningAWindowWhileCollectingNamesDiscardsTheSnapshot() {
        let count = Locked<Int?>(wrappedValue: 0)
        let hints = SpeechHints.read(app: "Finder", bundle: "com.apple.finder", routines: ["Daily"], closed: Closed(),
                                     trusted: { true }, finderWindows: { count.wrappedValue },
                                     window: { Issue.record("Requested a window"); return nil },
                                     apps: { count.wrappedValue = 1; return ["Notes"] })
        #expect(hints == nil)
        let unknown = SpeechHints.read(app: "Finder", bundle: "com.apple.finder", routines: ["Daily"], closed: Closed(),
                                       trusted: { true }, window: { nil }, apps: { [] })
        #expect(unknown == nil)
    }

    @Test(arguments: ["ready", "private", "vault", "empty", "window", "title", "trust", "rules", "no access", "already private"])
    func chromiumMustExposeASafePageBeforeReadingAnyControls(_ change: String) {
        let closed = Closed([Shut(name: "private.example")]), bundle = "org.chromium.Chromium"
        let page = Locked(wrappedValue: change == "already private" ? "https://private.example" : "")
        let title = Locked(wrappedValue: "Practice  Page"), key = Locked(wrappedValue: 1)
        let access = Locked(wrappedValue: change != "no access"), reads = Locked(wrappedValue: 0)
        let wake = SpeechHints.Wake()
        var attempts = 0
        func hints() -> SpeechHints? {
            SpeechHints.read(app: "Chromium", bundle: bundle, routines: ["Daily"], closed: closed,
                             trusted: { access.wrappedValue }, window: {
                let s = Fake([Row(id: 1, kind: .button, label: "Continue")])
                s.bundle = bundle; s.isBrowser = true; s.title = title.wrappedValue
                s.key = key.wrappedValue; s.url = page.wrappedValue
                s.onRead = {
                    reads.wrappedValue += 1
                    $0.title = $0.title.flat; $0.url = page.wrappedValue
                }
                return s
            }, apps: { [] }, wake: { _ in
                guard wake.claim() else { return false }
                attempts += 1
                page.wrappedValue = "https://example.org"
                switch change {
                case "private": page.wrappedValue = "https://private.example"
                case "vault": page.wrappedValue = "https://vault.bitwarden.com"
                case "empty": page.wrappedValue = ""
                case "window": key.wrappedValue += 1
                case "title": title.wrappedValue = "Practice Page"
                case "trust": access.wrappedValue = false
                case "rules": closed.all = [Shut(name: "Chromium")]
                default: break
                }
                return true
            })
        }
        let result = hints()
        if change == "ready" {
            #expect(result?.names == ["Daily", "Continue"] && result?.current() == true)
            page.wrappedValue = "https://example.org/next"
            #expect(result?.current() == false)
        } else if change == "no access" {
            #expect(result?.names == ["Daily"])
        } else {
            #expect(result == nil)
            if change == "empty" { #expect(hints() == nil) }
        }
        #expect(reads.wrappedValue == (change == "ready" ? 1 : 0))
        #expect(attempts == (["already private", "no access"].contains(change) ? 0 : 1))
    }

    @Test func missingAccessKeepsFilteredLocalNamesWithoutLookingAtTheWindow() throws {
        let trust = Locked(wrappedValue: false), closed = Closed([Shut(name: "Vault", bundle: "test.vault")])
        func read(_ bundle: String) -> SpeechHints? {
            SpeechHints.read(app: "Practice", bundle: bundle, routines: ["Daily", "Vault"], closed: closed,
                             trusted: { trust.wrappedValue },
                             window: { Issue.record("A window was requested without access"); return nil },
                             apps: { ["Vault", "Notes", "notes"] })
        }
        let local = try #require(read("test.practice"))
        #expect(local.names == ["Daily", "Notes"] && local.current())
        #expect(read("test.vault") == nil)
        #expect(read("com.apple.Passwords") == nil)
        trust.wrappedValue = true
        #expect(!local.current())
    }

    @Test func theNextWindowAndTabGetFreshLabelsDespiteExtraSpaces() throws {
        let title = Locked(wrappedValue: "Practice  Window"), key = Locked(wrappedValue: 1)
        let page = Locked(wrappedValue: "https://example.org/first")
        let closed = Closed([Shut(name: "private.example")])
        func read() -> SpeechHints? {
            SpeechHints.read(app: "Browser", bundle: "test.browser", routines: [], closed: closed, trusted: { true },
                             window: {
                let label = page.wrappedValue.hasSuffix("first") ? "First label" : "Second label"
                let s = Fake([Row(id: 1, kind: .button, label: label)])
                s.bundle = "test.browser"; s.title = title.wrappedValue; s.key = key.wrappedValue
                s.isBrowser = true; s.url = page.wrappedValue
                s.onRead = { $0.title = $0.title.flat }
                return s
            }, apps: { [] })
        }
        let first = try #require(read())
        #expect(first.current() && first.names == ["First label"])
        page.wrappedValue = "https://example.org/second"
        #expect(!first.current())
        let second = try #require(read())
        #expect(second.current() && second.names == ["Second label"])
        key.wrappedValue = 2
        #expect(!second.current())
        let next = try #require(read())
        title.wrappedValue = "Practice Window" // Two raw titles differ even though both flatten alike.
        #expect(!next.current())
        page.wrappedValue = "https://private.example/"
        #expect(read() == nil)
        page.wrappedValue = ""
        #expect(read() == nil)
    }

    @Test func aChangeDuringTheReadCannotPublishOldLabels() {
        let closed = Closed(), s = Fake([Row(id: 1, kind: .button, label: "Old label")])
        let screen = Locked(wrappedValue: s)
        func read() -> SpeechHints? {
            SpeechHints.read(app: s.app, bundle: s.bundle, routines: ["Daily"], closed: closed, trusted: { true },
                             window: { screen.wrappedValue }, apps: { [] })
        }
        s.onRead = { $0.key += 1 }
        #expect(read() == nil)
        s.onRead = { _ in closed.all = [Shut(name: "Notes")] }
        #expect(read() == nil)
        closed.all = []
        s.cover = Shut(name: "Private")
        s.onRead = { _ in Issue.record("Read a private window") }
        #expect(read() == nil)
    }

    @Test func privateAppsAndEditableCellValuesStayOutOfLocalHints() {
        let closed = Closed([Shut(name: "Vault", bundle: "example.vault"), Shut(name: "private.example")])
        var editable = Row(id: 1, kind: .row, label: "Unpublished value")
        editable.nameParts = [.init(field: 2, text: 0)]
        let labels = [editable, Row(id: 2, kind: .field, label: "Private field"),
                      Row(id: 3, kind: .button, label: "Continue"), Row(id: 4, kind: .tab, label: "private.example")]
        let hints = Ears.localHints(routines: ["Daily", "Vault"], rows: labels, apps: ["Vault", "Notes", "notes"], closed: closed)
        #expect(hints == ["Daily", "Continue", "Notes"])
    }

    @Test(arguments: [false, true])
    func aFailedClearRetiresOnlyTheAffectedCall(_ failClear: Bool) async throws {
        let ears = Ears()
        ears.pretendCall()
        let publish = try #require(ears.requestHints())
        publish(["Old window"])
        _ = ears.pretendHintSink(initial: ["Old window"]) { names in
            if failClear && names.isEmpty { throw Down("Could not restore speech context") }
        }
        let clear = try #require(ears.revokeHints())
        await clear.value
        #expect((ears.requestHints() == nil) == failClear)
        await ears.stop()
        ears.pretendCall()
        #expect(ears.requestHints() != nil)
        await ears.stop()
    }

    @Test func revokingTheWindowRestoresBaseHintsAfterAnInFlightUpdate() async throws {
        let ears = Ears(), applied = Locked(wrappedValue: [[String]]())
        let (entered, signal) = AsyncStream<Bool>.makeStream()
        let (paused, resume) = AsyncStream<Void>.makeStream()
        defer { signal.finish(); resume.finish() }
        ears.pretendCall()
        _ = ears.pretendHintSink(initial: []) { labels in
            if labels == ["Old window"] {
                signal.yield(true)
                for await _ in paused {}
            }
            applied.wrappedValue.append(labels)
        }
        let first = try #require(ears.requestHints())
        first(["Old window"])
        let started = await Ears.bounded(.seconds(2)) {
            for await started in entered { return started }
            return false
        }
        try #require(started)
        let queued = try #require(ears.requestHints())
        queued(["No longer allowed"])
        let late = try #require(ears.requestHints())
        let clearing = try #require(ears.revokeHints())
        late(["No longer allowed"])
        #expect(ears.recognitionHints.isEmpty)
        resume.finish()
        await clearing.value
        #expect(applied.wrappedValue == [["Old window"], []])
        let fresh = try #require(ears.requestHints())
        fresh(["Public window"])
        #expect(ears.recognitionHints == ["Public window"])
        await ears.stop()
    }

    @Test(arguments: [true, false])
    func aLateScreenReadCannotFollowTheUserIntoAnotherCall(beforeFreshRead: Bool) async throws {
        let ears = Ears()
        ears.pretendCall()
        let first = try #require(ears.requestHints())
        first(["First window"])
        #expect(ears.recognitionHints == ["First window"])
        let delayed = try #require(ears.requestHints())
        let closing = ears.close()
        #expect(ears.recognitionHints.isEmpty && ears.requestHints() == nil)
        await closing.value

        ears.pretendCall()
        if beforeFreshRead { delayed(["Old button"]) }
        #expect(ears.recognitionHints.isEmpty)
        let fresh = try #require(ears.requestHints())
        fresh(["Second window"])
        if !beforeFreshRead { delayed(["Old button"]) }
        #expect(ears.recognitionHints == ["Second window"])
        await ears.stop()
    }

    @Test func aNewerWindowWinsWhileTheAnalyzerWarmsUp() async throws {
        let ears = Ears(), applied = Locked(wrappedValue: [String]())
        ears.pretendCall(warming: true)
        let initial = ears.recognitionHints
        let old = try #require(ears.requestHints())
        let fresh = try #require(ears.requestHints())
        fresh(["Current window"])
        old(["Previous window"])
        let update = try #require(ears.pretendHintSink(initial: initial) { applied.wrappedValue = $0 })
        await update.value
        #expect(applied.wrappedValue == ["Current window"])

        let cancelled = try #require(ears.requestHints())
        await Task {
            withUnsafeCurrentTask { $0?.cancel() }
            cancelled(["Cancelled read"])
        }.value
        #expect(ears.recognitionHints == ["Current window"])
        await ears.stop()
    }

    @Test func wakeHintsAreReadyBeforeStartupAndRetiredOnClose() async {
        let ears = Ears(sieve: WakeSieve())
        let (wait, gate) = AsyncStream<Void>.makeStream()
        let before = Task { for await _ in wait {} }
        let start = ears.open(after: before, hints: [Wake.phrase])
        ears.revokeHints()
        #expect(ears.recognitionHints == [Wake.phrase] && ears.requestHints() == nil)
        let closing = ears.close()
        gate.finish()
        let result = await start.value
        if case .success = result { Issue.record("A cancelled wake listener started") }
        if case .failure(let error) = result { #expect(error is CancellationError) }
        await closing.value
        #expect(ears.recognitionHints.isEmpty)
    }
}

@Suite struct AppleDictationWindow {
    @Test(arguments: [false, true])
    func aCommandOrAnswerWaitsForDictationHintsToClear(question: Bool) async throws {
        let ears = Ears(), voice = try sound(0.2)
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "Healio", for: .en)
        ears.setVocabulary(vocab)
        ears.trackDictation { 1 }
        ears.pretendCall()
        let stream = ears.pretendAnalyzer(try heard(), session: 1)
        let (paused, gate) = AsyncStream<Void>.makeStream()
        defer { gate.finish() }
        _ = ears.pretendHintSink(initial: ["Healio"]) { names in
            #expect(names.isEmpty)
            for await _ in paused {}
        }
        if question { ears.cut(question: true) }
        else { ears.trackDictation(nil) }
        ears.sift(voice, session: 1, route: 0)
        #expect(ears.pendingSpeech)
        gate.finish()
        let heard = await Ears.bounded(.seconds(2)) {
            for await _ in stream { return true }
            return false
        }
        #expect(heard && !ears.pendingSpeech)
        await ears.stop()
    }

    /// What the analyzer asks for on a Mac. On macOS 27 it ends the program when it is given Float32.
    private func heard() throws -> AVAudioFormat { try #require(AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16_000, channels: 1, interleaved: true)) }
    private func sound(_ level: Float, other: Float = 0) throws -> AVAudioPCMBuffer {
        let format = try #require(AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: 16_000, channels: 2, interleaved: true))
        let b = try #require(AVAudioPCMBuffer(pcmFormat: format, frameCapacity: 1024))
        b.frameLength = 1024
        let c = try #require(b.floatChannelData)
        for i in 0..<1024 {
            c[0][2 * i] = level * sin(Float(i) * 2 * .pi * 440 / 16_000)
            c[0][2 * i + 1] = other
        }
        return b
    }

    @Test(arguments: ["Word", " Word"])
    func heldWordKeepsTheBoundaryAtRelease(_ tail: String) async throws {
        let screen = Fake([Row(id: 1, kind: .area, label: "Draft"), Row(id: 2, kind: .field, label: "Search")])
        screen.at = 1
        let target = try #require(Dictation.Target(screen))
        let ears = Ears()
        ears.pretendCall()
        try #require(ears.beginHold(checking: true))
        try #require(ears.resumeCall())
        ears.got("Open Microsoft", range(0, 650), true)
        ears.finishCapture(continuingCall: true)
        ears.got(tail, range(950, 1350), true)
        let drained = await ears.flush()
        try #require(drained)
        let receipt = try #require(ears.latest)
        let phrase = try #require(ears.consumeDictation(receipt, tongue: .en, unchanged: 0, finishing: true))
        #expect(phrase.isFinal && phrase.text == "Open Microsoft Word")
        #expect(ears.consumeDictation(receipt, tongue: .en, unchanged: 0, finishing: true) == nil)
        var sheet = Dictation.Sheet()
        let change = try sheet.hear(Words.mend(phrase.text), before: "")
        screen.at = 2
        #expect(!target.matches(screen))
        screen.at = 1
        try #require(target.matches(screen))
        try screen.type(change.put)
        #expect(screen.did == ["type Open Microsoft Word"])
        await ears.stop()
    }

    private func range(_ start: Int64, _ end: Int64) -> CMTimeRange {
        CMTimeRange(start: CMTime(value: start, timescale: 1000), end: CMTime(value: end, timescale: 1000))
    }

    @Test func speechBoundariesSurviveACutWithoutSplittingSubwords() throws {
        for (first, last, gap, expected) in [
            ("Microsoft", "Word", 300, "Microsoft Word"),
            ("Micro", "soft", 0, "Microsoft"),
            ("I", "'ll", 300, "I'll"),
            ("你", "好", 300, "你好"),
            ("Hello", ", world", 300, "Hello, world")
        ] {
            let ears = Ears()
            ears.got("Start", range(0, 300), true)
            let place = ears.place
            ears.got(" " + first, range(400, 800), true)
            ears.got(last, range(800 + Int64(gap), 1300 + Int64(gap)), true)
            ears.cut(place)
            #expect(ears.latest?.text == expected)
        }
    }

    @Test func anApplePauseAdvancesTheReceiptWithoutLosingTheBeginning() throws {
        let ears = Ears()
        var beginning = Words.Beginning()
        ears.got("Can you delete", range(0, 600), true)
        let first = try #require(ears.latest)
        let start = try #require(ears.consume(first))
        #expect(ears.age != first.age)
        #expect(beginning.take(start.text, listening: true, phrase: start) == nil)
        ears.got("the draft", range(900, 1400), true)
        let next = try #require(ears.latest)
        beginning.discardBefore(next.age)
        let tail = try #require(ears.consume(next))
        #expect(beginning.take(tail.text, listening: true, phrase: tail) == "Can you delete the draft")
    }

    @Test func aGapAndALateReceiptCannotSpendANewerBeginning() throws {
        let ears = Ears()
        var beginning = Words.Beginning()
        func phrase(_ text: String, _ at: Int64) throws -> Ears.Phrase {
            ears.got(text, range(at, at + 500), true)
            let current = try #require(ears.latest)
            return try #require(ears.consume(current))
        }
        let old = try phrase("Can you delete", 0)
        #expect(beginning.take(old.text, listening: true, phrase: old) == nil)
        ears.cut()
        beginning.discardBefore(ears.age)
        #expect(!beginning.waiting())
        let fresh = try phrase("Click", 900)
        #expect(beginning.take(fresh.text, listening: true, phrase: fresh) == nil)
        beginning.discardBefore(old.receipt.age)
        #expect(!ears.accept(old.receipt))
        #expect(beginning.take(old.text, listening: true, phrase: old) == nil)
        #expect(beginning.waiting())
        let tail = try phrase("Copy", 1800)
        #expect(beginning.take(tail.text, listening: true, phrase: tail) == "Click Copy")
    }

    @Test func interruptionTimestampsUseTheCaptureClock() throws {
        let ears = Ears()
        let input = try sound(0.08)
        ears.pretendCall()
        let stream = ears.pretendAnalyzer(try heard(), session: 1)
        defer { withExtendedLifetime(stream) {} }
        for _ in 0..<11 { ears.sift(input, session: 1, route: 0) }
        ears.got("Can you stop", range(0, 600), false, session: 1)
        let prior = try #require(ears.latest)
        ears.sift(input, session: 1, route: 0)   // 768 ms recorded, only 600 ms transcribed
        let began = ears.capturePoint
        for _ in 0..<8 { ears.sift(input, session: 1, route: 0) }
        ears.got("Stop", range(640, 912), false, session: 1)
        let delayed = try #require(ears.latest)
        #expect(delayed.revises(prior))
        #expect(!delayed.spokenAfter(began, replacing: prior))
        ears.got("No, stop!", range(832, 1216), true, session: 1)
        let fresh = try #require(ears.latest)
        #expect(fresh.revises(prior))
        #expect(fresh.spokenAfter(began, replacing: prior))
        ears.got(" the timer", range(1216, 1280), true, session: 1)
        let continued = try #require(ears.latest)
        #expect(!continued.spokenAfter(began, replacing: prior))
        #expect(!ears.pretend("Stop").spokenAfter(began, replacing: prior))
    }

    @Test func serverInterruptionBelongsToTheFirstVoicedBuffer() async throws {
        let ears = Ears(recognize: { samples, _, _ in samples.first == Float(0.2) ? "Wrong window, stop" : "Stop" })
        ears.pretendCall()
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        try #require(ears.beginBatch())
        let first = ears.capturePoint
        ears.capture([Float](repeating: 0.2, count: 4000), age: ears.age)
        let second = ears.capturePoint      // the next job starts before recognition
        #expect(ears.latest == nil)
        await ears.flush()
        let delayed = try #require(ears.latest)
        #expect(delayed.text == "Wrong window, stop")
        #expect(!delayed.predates(first))
        #expect(delayed.predates(second))
        ears.capture([Float](repeating: 0.3, count: 4000), age: ears.age)
        await ears.flush()
        let combined = try #require(ears.latest)
        #expect(combined.text == "Wrong window, stop Stop")
        #expect(combined.predates(second))
        #expect(!combined.predates(second, latestOnly: true))
        ears.cut(delayed.place)
        let rest = try #require(ears.latest)
        #expect(rest.text == "Stop" && !rest.predates(second))
        await ears.stop()
    }

    @Test func aPartialScratchCanBecomeDictatedProse() async throws {
        let ears = Ears(), front = Locked(wrappedValue: 17)
        ears.pretendCall()
        let stream = ears.pretendAnalyzer(try heard(), session: 1)
        defer { withExtendedLifetime(stream) {} }
        ears.trackDictation { front.wrappedValue }
        let soft = try sound(0.006)
        ears.sift(soft, session: 1, route: 0)
        let onset = await ears.lastObservation?.value
        #expect(onset == 17)
        var page = Dictation.Sheet(language: .zh)
        _ = try page.hear("请保留这句话。", before: "")
        ears.got("删除上一句", range(0, 64), false, session: 1)
        let partial = try #require(ears.latest)
        // The next syllables are already with Apple, below the meter's
        // threshold. Silence must not force the first 64 ms to be final.
        ears.sift(soft, session: 1, route: 0)
        #expect(ears.levels.quietFor > 1 && partial.place == range(0, 64).end)
        #expect(ears.consumeDictation(partial, tongue: .zh, unchanged: 1, previous: page) == nil)
        #expect(ears.latest === partial && ears.age == partial.age)
        front.wrappedValue = 29
        let prose = "删除上一句这个指令是什么意思？"
        ears.got(prose, range(0, 128), true, session: 1)
        let final = try #require(ears.latest)
        #expect(ears.consumeDictation(partial, tongue: .zh, unchanged: 11, previous: page) == nil)
        let phrase = try #require(ears.consumeDictation(final, tongue: .zh, unchanged: 1, previous: page))
        let target = await phrase.target?.value
        #expect(target == 17 && phrase.text == prose && phrase.isFinal)
        let words = try #require(Tongue.zh.dictated(phrase.text))
        let change = try page.hear(words, before: "请保留这句话。")
        #expect(change.back.isEmpty && page.typed == "请保留这句话。" + prose)
        await ears.stop()
    }

    @Test(arguments: ["apple", "apple hold", "server", "server hold"], [1, 2, 0])
    func editsBelongToTheFieldAtSpeechOnset(_ mode: String, _ field: Int) async throws {
        let rows = [Row(id: 1, kind: .field, label: "A"), Row(id: 2, kind: .field, label: "B")]
        let screen = Fake(rows)
        screen.at = 1
        let original = try #require(Dictation.Target(screen))
        screen.at = field == 0 ? nil : field
        let onset = Dictation.Focus(screen)
        #expect((onset == nil) == (field == 0))
        let server = mode.hasPrefix("server"), held = mode.hasSuffix("hold")
        let ears = Ears(recognize: { _, _, _ in "Scratch that." }, local: { _ in "Unexpected." })
        ears.pretendCall()
        if server {
            ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
            try #require(ears.beginBatch())
        }
        let stream = server ? nil : ears.pretendAnalyzer(try heard(), session: 1)
        defer { withExtendedLifetime(stream) {} }
        let published = Locked<Ears.Observation?>(wrappedValue: nil)
        ears.serverHeard = { phrase, _ in published.wrappedValue = phrase.onset }
        ears.trackField { _ in (1, onset) }
        if server {
            ears.capture([Float](repeating: 0.2, count: 4000), age: ears.age)
        } else {
            ears.sift(try sound(0.2), session: 1, route: 0)
            _ = await ears.lastObservation?.value
            ears.got("Scratch that", range(0, 64), false, session: 1)
        }
        // Back to A by the time the final arrives, in the same window.
        screen.at = 1
        if held { ears.finishCapture() }
        if !server { ears.got("Scratch that.", range(0, 64), true, session: 1) }
        if held || server {
            let drained = await ears.flush(endStream: held)
            try #require(drained)
        }
        let receipt = try #require(ears.latest)
        let phrase = try #require(ears.consumeDictation(receipt, tongue: .en, unchanged: 1, finishing: held))
        #expect(phrase.isFinal && Words.isScratch(phrase.text))
        if server { #expect(published.wrappedValue == phrase.target) }
        let observed = await phrase.target?.place.value
        #expect(observed?.window == 1)
        #expect(original.canRetract(from: observed?.field, in: screen) == (field == 1))
        screen.at = 2
        #expect(!original.canRetract(from: observed?.field, in: screen))
        let replacement = Fake(rows)
        replacement.at = 1
        #expect(!original.canRetract(from: observed?.field, in: replacement))
        await ears.stop()
    }

    @Test(arguments: [
        (Tongue.zh, "删除上一句"), (.en, "Delete the last sentence."), (.de, "Lösch das"),
        (.es, "Borra eso"), (.fr, "Efface ça"), (.pt, "Apaga isso"), (.it, "Cancella questo"),
        (.zh, "Scratch that.")
    ])
    func onlyAFinalScratchCanRetractOnce(_ tongue: Tongue, _ text: String) throws {
        var page = Dictation.Sheet(language: tongue)
        _ = try page.hear("First.", before: "")
        let ears = Ears(), span = range(0, 700)
        ears.got(text, span, false)
        let partial = try #require(ears.latest)
        #expect(ears.consumeDictation(partial, tongue: tongue, unchanged: 1, previous: page) == nil)
        ears.got(text, span, true)
        let final = try #require(ears.latest)
        #expect(final !== partial && final.isFinal && final.text == partial.text)
        #expect(ears.consumeDictation(partial, tongue: tongue, unchanged: 1, previous: page) == nil)
        let phrase = try #require(ears.consumeDictation(final, tongue: tongue, unchanged: 1, previous: page))
        #expect(phrase.isFinal)
        let said = tongue.dictated(phrase.text) ?? "scratch that"
        #expect(throws: Trouble.self) { try page.hear(said, before: "Changed.") }
        let change = try page.hear(said, before: "First.")
        #expect(change.back == "First." && change.put.isEmpty)
        #expect(ears.consumeDictation(final, tongue: tongue, unchanged: 1, previous: page) == nil)
    }

    @Test func correctionsWaitButAppendsAndStopStillSettle() throws {
        var page = Dictation.Sheet()
        _ = try page.hear("We meet on Tuesday.", before: "")
        let ears = Ears(), span = range(0, 700)
        ears.got("No, make that Thursday.", span, false)
        let edit = try #require(ears.latest)
        #expect(ears.consumeDictation(edit, tongue: .en, unchanged: 1, previous: page) == nil)
        ears.got(".", span, false)
        #expect(!ears.pendingSpeech && !ears.accept(edit))
        ears.got("Bring your notes.", span, false)
        let append = try #require(ears.latest)
        let words = try #require(ears.consumeDictation(append, tongue: .en, unchanged: 1, previous: page))
        #expect(words.text == "Bring your notes." && !words.isFinal)
        ears.got("停止", range(700, 1100), false)
        let stop = try #require(ears.latest)
        #expect(ears.consumeDictation(stop, tongue: .zh, unchanged: 1, writing: true)?.text == "停止")
    }

    @Test func endingOrTimingOutNeverConfirmsAnEdit() throws {
        let ears = Ears(), span = range(0, 700)
        ears.got("Keep writing", span, false)
        let old = try #require(ears.latest)
        ears.finishCapture()
        ears.got("Scratch that", span, false)
        #expect(ears.consumeDictation(old, tongue: .en, unchanged: 1, finishing: true) == nil)
        ears.got("Scratch that", span, true)
        let phrase = try #require(ears.consumeDictation(old, tongue: .en, unchanged: 1, finishing: true))
        #expect(phrase.text == "Scratch that" && phrase.isFinal)
        let stalled = Ears()
        stalled.got("删除上一句", span, false, session: 0)
        let partial = try #require(stalled.latest)
        #expect(stalled.consumeDictation(partial, tongue: .zh, unchanged: 11) == nil)
        stalled.got("删除上一句", span, true, session: 0)
        #expect(stalled.latest == nil)
    }

    @Test(arguments: [false, true]) func quietWordsAfterClickAndSwitch(warming: Bool) async throws {
        let ears = Ears(), front = Locked(wrappedValue: 17)
        let quiet = try sound(0.006)
        ears.pretendCall(warming: warming)
        var stream = warming ? nil : ears.pretendAnalyzer(try heard(), session: 1)
        defer { withExtendedLifetime(stream) {} }
        ears.trackDictation { front.wrappedValue }
        // Each frame is 64 ms. A loud click isn't part of the spoken range.
        ears.sift(try sound(0.2), session: 1, route: 0)
        let click = await ears.lastObservation?.value
        #expect(click == 17 && ears.speechWindow == nil)
        ears.sift(try sound(0, other: 0.3), session: 1, route: 0)
        #expect(ears.lastObservation == nil)
        front.wrappedValue = 29
        ears.sift(quiet, session: 1, route: 0)
        let onset = try #require(ears.lastObservation)
        let first = await onset.value
        #expect(first == 29 && ears.latest == nil && ears.speechWindow == nil)
        #expect(ears.levels.loudness > 0 && ears.levels.loudness < 0.015)
        front.wrappedValue = 41
        ears.sift(try sound(0.22), session: 1, route: 0)
        ears.finishCapture()
        if warming { stream = ears.pretendAnalyzer(try heard(), session: 1) }
        ears.got(".", range(0, 64), true, session: 1)
        #expect(ears.speechWindow == nil)
        ears.got("First words.", range(128, 256), true, session: 1)
        let drained = await ears.flush(endStream: true)
        #expect(drained && ears.speechWindow == onset)
        let receipt = try #require(ears.latest)
        #expect(ears.finish(receipt) == "First words.")
        #expect(ears.speechWindow == nil)
        await ears.stop()
    }

    @Test(arguments: [false, true]) func withdrawnWordsCannotChooseTheNextDestination(finishing: Bool) async throws {
        let ears = Ears(), front = Locked(wrappedValue: 17)
        let quiet = try sound(0.006)
        ears.pretendCall()
        let stream = ears.pretendAnalyzer(try heard(), session: 1)
        defer { withExtendedLifetime(stream) {} }
        ears.trackDictation { front.wrappedValue }
        ears.sift(quiet, session: 1, route: 0)
        let one = await ears.lastObservation?.value
        ears.got("Yes.", range(0, 64), false, session: 1)
        let old = try #require(ears.latest)
        let initial = await ears.speechWindow?.value
        #expect(one == 17 && initial == 17)

        // The analyzer can be behind the tap. The replacement audio arrives
        // before the first result has even been retracted.
        ears.sift(try sound(0), session: 1, route: 0)
        front.wrappedValue = 29
        ears.sift(quiet, session: 1, route: 0)
        let replacement = await ears.lastObservation?.value
        front.wrappedValue = 41
        ears.got(".", range(0, 64), false, session: 1)
        #expect(ears.speechWindow == nil && !ears.accept(old))
        ears.got("New sentence.", range(128, 192), true, session: 1)
        let current = try #require(ears.latest)
        #expect(!ears.accept(old))
        if finishing { ears.finishCapture() }
        let phrase = try #require(ears.consume(finishing ? old : current, finishing: finishing))
        let destination = await phrase.target?.value
        #expect(replacement == 29 && destination == 29 && phrase.text == "New sentence.")
        #expect(ears.latest == nil && !ears.accept(current))
        await ears.stop()
    }

    @Test func anUnknownWindowStaysUnknownUntilTheCut() async throws {
        let ears = Ears(), front = Locked<Int?>(wrappedValue: nil)
        ears.pretendCall()
        ears.trackDictation { front.wrappedValue }
        let voice = try sound(0.2)
        let stream = ears.pretendAnalyzer(try heard(), session: 1)
        defer { withExtendedLifetime(stream) {} }
        voice.frameLength = 128
        ears.sift(voice, session: 1, route: 0)
        let unknown = try #require(ears.lastObservation)
        let first = await unknown.value
        #expect(first == nil)
        front.wrappedValue = 29
        ears.sift(try sound(0.006), session: 1, route: 0)
        // Finish the second observation before simulating another level
        // change. Two busy lookups deliberately leave a gap in real audio.
        let later = await ears.lastObservation?.value
        #expect(later == 29)
        ears.got("Hello", range(0, 72), false, session: 1)
        ears.sift(voice, session: 1, route: 0)
        ears.got("Hello again.", range(0, 80), true, session: 1)
        #expect(ears.speechWindow == unknown)
        ears.cut()
        ears.sift(try sound(0), session: 1, route: 0)
        ears.got("Old final.", range(0, 80), true, session: 1)
        #expect(ears.speechWindow == nil)
        ears.sift(voice, session: 1, route: 0)
        ears.got("Fresh.", range(80, 152), true, session: 1)
        let next = await ears.speechWindow?.value
        #expect(next == 29)
        await ears.stop()
    }

    @Test func serverSpeechKeepsItsOwnWindow() async throws {
        let ears = Ears(recognize: { _, _, _ in "Server speech." })
        ears.pretendCall()
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        try #require(ears.beginBatch())
        ears.trackDictation { 17 }
        ears.sift(try sound(0.2), session: 1, route: 0)
        #expect(ears.pendingSpeech && ears.speechWindow == nil)
        await ears.stop()
    }

    @Test func missingOnsetCannotBeFilledByLaterAudioOrAFinal() async throws {
        let ears = Ears(), quiet = try sound(0.003)
        ears.pretendCall()
        let stream = ears.pretendAnalyzer(try heard(), session: 1)
        defer { withExtendedLifetime(stream) {} }
        ears.sift(quiet, session: 1, route: 0)
        ears.trackDictation { 17 }
        ears.sift(quiet, session: 1, route: 0)
        #expect(ears.lastObservation != nil)
        ears.got("Missing", range(0, 128), false, session: 1)
        #expect(ears.latest != nil && ears.speechWindow == nil)
        ears.sift(quiet, session: 1, route: 0)
        ears.got("Missing onset.", range(64, 192), true, session: 1)
        #expect(ears.speechWindow == nil && ears.lastObservation == nil)
        await ears.stop()
    }

    @Test func trackingBelongsOnlyToTheCurrentPhraseAndCall() async throws {
        let ears = Ears(), voice = try sound(0.2)
        ears.pretendCall(warming: true)
        ears.trackDictation { 17 }
        ears.sift(voice, session: 1, route: 0)
        let old = try #require(ears.lastObservation)
        ears.trackDictation { 29 }
        #expect(ears.lastObservation == nil)
        ears.sift(voice, session: 1, route: 0)
        let previous = await old.value
        _ = await ears.lastObservation?.value
        let stream = ears.pretendAnalyzer(try heard(), session: 1)
        defer { withExtendedLifetime(stream) {} }
        ears.got("Earlier.", range(0, 64), true, session: 1)
        #expect(ears.speechWindow == nil)
        ears.cut()
        ears.sift(voice, session: 1, route: 0)
        let current = await ears.lastObservation?.value
        #expect(current == 29 && previous == 17)
        ears.muted = true
        ears.sift(voice, session: 1, route: 0)
        #expect(ears.lastObservation == nil)
        ears.muted = false
        ears.sift(voice, session: 1, route: 0)
        #expect(ears.lastObservation != nil)
        _ = await ears.lastObservation?.value
        #expect(ears.beginHold())
        #expect(ears.lastObservation == nil)
        ears.sift(voice, session: 1, route: 0)
        #expect(ears.lastObservation != nil)
        _ = await ears.lastObservation?.value
        ears.trackDictation(nil)
        ears.sift(voice, session: 1, route: 0)
        #expect(ears.lastObservation == nil)
        ears.trackDictation { 41 }
        ears.sift(voice, session: 1, route: 0)
        ears.got("New words.", range(384, 448), true, session: 1)
        #expect(ears.speechWindow != nil)
        let closing = ears.close()
        #expect(ears.speechWindow == nil)
        await closing.value
        ears.pretendCall()
        ears.sift(voice, session: 1, route: 0)
        ears.got("Late words.", range(384, 448), true, session: 1)
        #expect(ears.speechWindow == nil && ears.latest == nil && ears.lastObservation == nil)
        await ears.stop()
    }
}

// A microphone of many channels: channel 0 alone still reaches the speech model.

@Suite struct ManyChannels {
    private func stereo(interleaved: Bool) throws -> AVAudioPCMBuffer {
        let f = try #require(AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: 48_000, channels: 2, interleaved: interleaved))
        let b = try #require(AVAudioPCMBuffer(pcmFormat: f, frameCapacity: 4))
        b.frameLength = 4
        let c = try #require(b.floatChannelData)
        for i in 0..<4 {
            if interleaved { c[0][2 * i] = Float(i + 1); c[0][2 * i + 1] = -9 } else { c[0][i] = Float(i + 1); c[1][i] = -9 }
        }
        return b
    }
    @Test(arguments: [false, true]) func channelZeroAlone(interleaved: Bool) throws {
        let m = try #require(Ears.firstChannel(try stereo(interleaved: interleaved)))
        #expect(m.format.channelCount == 1 && m.format.sampleRate == 48_000 && m.format.commonFormat == .pcmFormatFloat32)
        #expect(m.frameLength == 4)
        let c = try #require(m.floatChannelData)
        #expect((0..<4).map { c[0][$0] } == [1, 2, 3, 4])
    }
    @Test func monoConvertsToTheSpeechFormat() throws {
        let m = try #require(Ears.firstChannel(try stereo(interleaved: false)))
        let to = try #require(AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16_000, channels: 1, interleaved: false))
        let c = try #require(AVAudioConverter(from: m.format, to: to))
        #expect(Ears.convert(m, c, to) != nil)
    }
    @Test func discreteSixChannelPreservesChannelZeroSignal() throws {
        let layout = try #require(AVAudioChannelLayout(layoutTag: kAudioChannelLayoutTag_DiscreteInOrder | 6))
        let f6 = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: 44_100, interleaved: false, channelLayout: layout)
        let b = try #require(AVAudioPCMBuffer(pcmFormat: f6, frameCapacity: 1024))
        b.frameLength = 1024
        let c = try #require(b.floatChannelData)
        for i in 0..<1024 { c[0][i] = 0.5 * sin(Float(i) * 2 * .pi * 440 / 44_100) }
        let to = try #require(AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16_000, channels: 1, interleaved: true))
        var conv: AVAudioConverter?, single: AVAudioConverter?
        let out = try #require(Ears.fitBuffer(b, to: to, converter: &conv, single: &single))
        let p = try #require(out.int16ChannelData)
        var maxAbs: Int32 = 0
        for i in 0..<Int(out.frameLength) { maxAbs = max(maxAbs, abs(Int32(p[0][i]))) }
        #expect(out.frameLength > 300 && maxAbs > 5000)
    }
    @Test func punctuationOnlyIsNotHeard() {
        final class Box: @unchecked Sendable {
            private let lock = NSLock()
            private var items: [String] = []
            func add(_ s: String) { lock.withLock { items.append(s) } }
            var isEmpty: Bool { lock.withLock { items.isEmpty } }
        }
        let e = Ears(), box = Box()
        e.heard = { t, _ in box.add(t) }
        let range = CMTimeRange(start: CMTime(seconds: 0.1, preferredTimescale: 100), end: CMTime(seconds: 0.5, preferredTimescale: 100))
        e.got(".", range, false)
        e.got("...", range, true)
        #expect(box.isEmpty)
    }
    @Test func leadingSilenceDotsDoNotPrefixNextSentence() {
        final class Box: @unchecked Sendable {
            private let lock = NSLock()
            private var items: [String] = []
            func add(_ s: String) { lock.withLock { items.append(s) } }
            var last: String? { lock.withLock { items.last } }
        }
        let e = Ears(), box = Box()
        e.heard = { t, _ in box.add(t) }
        e.got(".", CMTimeRange(start: CMTime(seconds: 0.1, preferredTimescale: 100), end: CMTime(seconds: 0.3, preferredTimescale: 100)), true)
        e.got(".. Can you play the video?", CMTimeRange(start: CMTime(seconds: 0.4, preferredTimescale: 100), end: CMTime(seconds: 1.5, preferredTimescale: 100)), true)
        #expect(box.last == "Can you play the video?")
    }
    @Test func aWithdrawnYesIsToldAsNothing() {
        final class Box: @unchecked Sendable {
            private let lock = NSLock()
            private var items: [String] = []
            func add(_ s: String) { lock.withLock { items.append(s) } }
            var all: [String] { lock.withLock { items } }
        }
        let e = Ears(), box = Box()
        e.heard = { t, _ in box.add(t) }
        let range = CMTimeRange(start: CMTime(seconds: 0.1, preferredTimescale: 100), end: CMTime(seconds: 0.5, preferredTimescale: 100))
        e.got("Yes.", range, false)
        e.got(".", range, false)
        e.got(".", range, true)
        #expect(box.all == ["Yes.", ""])
    }
    @Test func wholeNumbersOfTwoChannelsAreStillConverted() throws {
        let from = try #require(AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 48_000, channels: 2, interleaved: true))
        let b = try #require(AVAudioPCMBuffer(pcmFormat: from, frameCapacity: 1024))
        b.frameLength = 1024
        let to = try #require(AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 16_000, channels: 1, interleaved: true))
        var conv: AVAudioConverter?, single: AVAudioConverter?
        let out = Ears.fitBuffer(b, to: to, converter: &conv, single: &single)
        #expect(out != nil && single == nil)
    }
    @Test func delayedTranscriptCannotEnterTheNextCall() async {
        let ears = Ears()
        let phrase = CMTimeRange(start: .zero, duration: CMTime(value: 1, timescale: 1))
        ears.got("Stop.", phrase, true, session: 0)
        #expect(ears.latest?.text == "Stop.")
        let closing = ears.close()
        ears.got("Yes.", phrase, true, session: 0)
        #expect(ears.latest == nil)
        await closing.value
        let newer = ears.pretend("Leave it alone.")
        ears.got("Delete it.", phrase, true, session: 0)
        #expect(ears.latest === newer)
    }

    @Test func releaseBeforeStartupDoesNotOpenAMicrophone() async {
        let ears = Ears()
        let (wait, gate) = AsyncStream<Void>.makeStream()
        let before = Task { for await _ in wait {} }
        let start = ears.open(after: before)
        ears.finishCapture()
        gate.finish()
        let result = await start.value
        if case .success = result { Issue.record("A released key opened a microphone") }
        if case .failure(let error) = result { #expect(error is CancellationError) }
        ears.resumeCall()
        #expect(ears.needsAnswerHold && ears.latest == nil)
        await ears.stop()
    }

    @Test func releaseUsesTheLastRevisionOnce() async throws {
        let ears = Ears()
        let phrase = CMTimeRange(start: .zero, duration: CMTime(value: 1, timescale: 1))
        ears.got("Test", phrase, false)
        let first = try #require(ears.latest)
        ears.finishCapture()
        ears.got("Test dictation.", phrase, true)
        let done = await ears.flush(endStream: true)
        #expect(done)
        let final = ears.finish(first)
        #expect(final == "Test dictation.")
        #expect(ears.finish(first) == nil)
    }

    private func segment(_ start: Int64, _ end: Int64) -> CMTimeRange {
        CMTimeRange(start: CMTime(value: start, timescale: 1000), end: CMTime(value: end, timescale: 1000))
    }

    @Test(arguments: ["no", "."])
    func anOverlappingRevisionBeforeTheQuestionWithdrawsTheOldYes(_ revision: String) throws {
        let ears = Ears()
        ears.got("open", segment(300, 1000), true)
        ears.cut(question: true)
        ears.got("yes", segment(1001, 1400), false)
        let old = try #require(ears.latest)
        ears.got("open", segment(300, 1000), true) // Disjoint old audio is harmless.
        #expect(ears.latest === old)
        ears.got(revision, segment(999, 1450), true)
        #expect(ears.consumeApproval(old) == nil)
        #expect(ears.finish(old) == nil)

        // A valid correction must settle in its own right, even for the same text.
        ears.got("yes", segment(1000, 1450), true)
        let corrected = try #require(ears.latest)
        #expect(!corrected.revises(old))
        #expect(ears.consumeApproval(old) == nil)
        #expect(ears.consumeApproval(corrected)?.text == "yes")
    }

    @Test(arguments: [Int64(0), 300, 600, 900])
    func withdrawalKeepsOnlyOverlappingStopRevisions(_ start: Int64) throws {
        let ears = Ears(), first = segment(0, 600)
        ears.got("Stop", first, false)
        let stop = try #require(ears.latest)
        ears.got(".", first, false)
        let withdrawn = try #require(ears.latest)
        #expect(withdrawn.text.isEmpty && withdrawn.revises(stop))
        #expect(!ears.accept(stop))
        ears.finishCapture()
        // The main actor has not had a chance to see the withdrawal or the
        // replacement. End must identify the exact revision it consumed.
        ears.got("Open Calculator", segment(start, start + 600), true)
        let final = try #require(ears.latest)
        #expect(final !== stop && final.age == stop.age && !ears.accept(stop))
        let consumed = try #require(ears.consume(stop, finishing: true))
        #expect(consumed.receipt === final)
        #expect(consumed.receipt.revises(stop) == (start < 600))
        #expect(ears.latest == nil && !ears.accept(final))
    }

    @Test func identicalStopRevisionsStayTogetherUntilACut() throws {
        let ears = Ears()
        ears.got("Stop", segment(0, 600), false)
        let original = try #require(ears.latest)
        ears.got("Stop", segment(0, 700), true)
        let revised = try #require(ears.latest)
        #expect(original !== revised && revised.revises(original))
        #expect(!ears.accept(original))
        #expect(ears.accept(revised))
        ears.got("Stop", segment(700, 1300), true)
        let later = try #require(ears.latest)
        #expect(!later.revises(original))
    }

    @Test(arguments: [false, true]) func borrowedReleaseWaitsForTheReader(receivesFinal: Bool) async throws {
        let ears = Ears()
        let phrase = segment(1000, 1850)
        let (release, gate) = AsyncStream<Bool>.makeStream()
        let reader = Task {
            for await _ in release {
                try? await Task.sleep(for: .milliseconds(40))
                if receivesFinal { ears.got("Meet me on Tuesday.", phrase, true) }
            }
        }
        ears.pretendCall(at: CMTime(value: 1, timescale: 1), reading: reader)
        #expect(ears.beginHold())
        ears.got("Meet me on", phrase, false)
        let first = try #require(ears.latest)
        ears.finishCapture(continuingCall: true)
        gate.yield(true); gate.finish()
        let drained = await ears.flush()
        #expect(drained == receivesFinal)
        if receivesFinal {
            #expect(ears.finish(first) == "Meet me on Tuesday.")
            #expect(ears.finish(first) == nil)
            #expect(ears.resumeCall())
            ears.got("Next request.", segment(1900, 2700), true)
            #expect(ears.latest?.text == "Next request.")
        } else {
            #expect(ears.latest == nil)
            #expect(!ears.resumeCall())
        }
        await ears.stop()
    }

    @Test func aBorrowedHoldRejectsSpeechThatBeganBeforeKeyDown() throws {
        let ears = Ears()
        ears.pretendCall(at: CMTime(value: 1, timescale: 1))
        let previous = ears.age
        #expect(ears.beginHold())
        #expect(ears.age == previous + 1)
        ears.got("Stop", segment(800, 1500), false)
        ears.got("Stop!", segment(800, 1500), true)
        ears.got("Too early.", segment(974, 1500), true)
        #expect(ears.latest == nil && !ears.pendingSpeech)
        ears.got("Fresh words.", segment(1000, 1600), true)
        let fresh = try #require(ears.latest)
        ears.finishCapture(continuingCall: true)
        #expect(ears.finish(fresh) == "Fresh words.")
        ears.resumeCall()
        ears.got("Late hold revision.", segment(1100, 2000), true)
        #expect(ears.latest == nil && !ears.needsAnswerHold)
        ears.got("Next request.", segment(1650, 2300), true)
        #expect(ears.latest?.text == "Next request.")
    }

    @Test func aHoldKeepsClockSlackWithoutChangingOrdinaryCuts() {
        let held = Ears(), call = Ears(), at = CMTime(value: 1, timescale: 1)
        held.pretendCall(at: at)
        #expect(held.beginHold())
        held.got("At the tolerance.", segment(975, 1500), true)
        #expect(held.latest?.text == "At the tolerance.")
        call.pretendCall(at: at)
        call.cut()
        call.got("Still part of this request.", segment(800, 1500), true)
        #expect(call.latest?.text == "Still part of this request.")
    }

    @Test func targetChecksPauseAdmissionAndCannotRestartAClosedCall() async {
        let ears = Ears()
        ears.pretendCall()
        #expect(ears.beginHold(checking: true))
        #expect(ears.needsAnswerHold)
        #expect(!ears.beginHold())
        #expect(ears.resumeCall())
        #expect(!ears.needsAnswerHold)
        #expect(!ears.resumeCall())
        #expect(ears.beginHold(checking: true))
        await ears.close().value
        #expect(!ears.resumeCall())
    }

    @Test func aDeviceChangeDuringTheTargetCheckCannotResumeTheOldTap() async {
        let ears = Ears(), firstCall: UInt64 = 1
        let (notices, send) = AsyncStream<String>.makeStream()
        defer { send.finish() }
        ears.broke = { reason in send.yield(reason) }
        ears.pretendCall()
        #expect(ears.beginHold(checking: true))
        let before = ears.age
        let restart = ears.inputChanged(session: firstCall) { _ in Issue.record("Reopened during the target check") }
        #expect(restart == nil)
        #expect(ears.age != before && !ears.resumeCall())
        ears.got("Late transcript.", segment(0, 700), true, session: firstCall)
        #expect(ears.latest == nil && ears.needsAnswerHold)
        let told = await Ears.bounded(.seconds(2)) {
            for await reason in notices { return reason.contains("microphone") }
            return false
        }
        #expect(told)
        await ears.stop()
    }

    @Test func inputLossCannotSettleAnAnswerOrReviveItAfterRestart() async throws {
        let ears = Ears()
        ears.pretendCall()
        ears.cut(question: true)
        ears.got("yes", segment(100, 400), false, session: 1)
        let old = try #require(ears.latest)
        let (wait, gate) = AsyncStream<Void>.makeStream()
        defer { gate.finish() }
        let work = ears.inputChanged(session: 1) { _ in for await _ in wait {} }
        let restart = try #require(work)
        #expect(ears.consumeApproval(old) == nil)
        #expect(ears.finish(old) == nil)
        gate.finish()
        await restart.value
        ears.got("yes", segment(100, 400), true, session: 1)
        #expect(ears.latest == nil)
        ears.got("yes", segment(400, 800), true, session: 1)
        let fresh = try #require(ears.latest)
        #expect(ears.consumeApproval(fresh)?.text == "yes")
        await ears.stop()
    }

    @Test func aQueuedDeviceRestartMustFinishBeforeBorrowingTheCall() async throws {
        let ears = Ears()
        ears.pretendCall()
        let (wait, gate) = AsyncStream<Void>.makeStream()
        defer { gate.finish() }
        let work = ears.inputChanged(session: 1) { _ in for await _ in wait {} }
        let restart = try #require(work)
        #expect(!ears.beginHold(checking: true))
        gate.finish()
        await restart.value
        #expect(ears.beginHold(checking: true))
        #expect(ears.resumeCall())
        await ears.stop()
    }

    @Test func releaseCannotResumeACallWhoseDeviceIsStillChanging() async throws {
        let ears = Ears()
        ears.pretendCall()
        #expect(ears.beginHold(checking: true))
        #expect(ears.resumeCall())
        let (wait, gate) = AsyncStream<Void>.makeStream()
        defer { gate.finish() }
        let work = ears.inputChanged(session: 1) { _ in for await _ in wait {} }
        let restart = try #require(work)
        ears.finishCapture(continuingCall: true)
        gate.finish()
        await restart.value
        #expect(!ears.resumeCall() && ears.needsAnswerHold)
        await ears.stop()
    }

    @Test func aLateDeviceChangeCannotInvalidateANewerTargetCheck() async {
        let ears = Ears()
        ears.pretendCall()
        #expect(ears.beginHold(checking: true))
        await ears.stop()
        ears.pretendCall()
        #expect(ears.beginHold(checking: true))
        let age = ears.age
        let stale = ears.inputChanged(session: 1) { _ in Issue.record("Restarted a retired microphone") }
        #expect(stale == nil && ears.age == age)
        #expect(ears.resumeCall())
        #expect(!ears.needsAnswerHold)
        await ears.stop()
    }

    @Test(arguments: [false, true]) func aChangedInputWaitsForTheAnswerKey(beforeQuestion: Bool) async throws {
        let ears = Ears(recognize: { _, _, _ in Issue.record("Uploaded an approval"); return "yes" }, local: { _ in "no" })
        let format = try #require(AVAudioFormat(standardFormatWithSampleRate: 16000, channels: 1))
        let sound = try #require(AVAudioPCMBuffer(pcmFormat: format, frameCapacity: 4000))
        sound.frameLength = 4000
        let samples = try #require(sound.floatChannelData)
        for i in 0..<4000 { samples[0][i] = 0.2 }
        let (routes, changed) = AsyncStream<UInt64>.makeStream()
        let active = Locked(wrappedValue: UInt64(0))
        defer { changed.finish() }
        ears.pretendCall()
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        ears.finishCapture()
        if !beforeQuestion { ears.cut(question: true) }
        let old = ears.inputChanged(session: 1) { _ in Issue.record("Reopened a superseded route") }
        let latest = ears.inputChanged(session: 1) { route in active.wrappedValue = route; changed.yield(route) }
        #expect(old == nil && latest == nil)
        if beforeQuestion { ears.cut(question: true) }
        let blocked = ears.pressForAnswer(when: false)
        #expect(blocked.release(after: 0.2) == .hangUp && blocked.release(after: 1) == .ignore)
        ears.sift(sound, session: 1, route: 0)
        #expect(!ears.pendingSpeech)
        #expect(ears.pressForAnswer(when: true) == .listening)
        let ready = await Ears.bounded(.seconds(2)) {
            for await route in routes { return ears.acceptsInput(session: 1, route: route) }
            return false
        }
        #expect(ready && ears.needsAnswerHold && !ears.acceptsInput(session: 1, route: 0))
        ears.sift(sound, session: 1, route: 0)
        #expect(!ears.pendingSpeech)
        ears.sift(sound, session: 1, route: active.wrappedValue)
        #expect(ears.pendingSpeech)
        ears.finishCapture()
        await ears.flush()
        #expect(ears.latest?.text == "no")
        ears.answered()
        ears.sift(sound, session: 1, route: active.wrappedValue)
        #expect(!ears.pendingSpeech)
        await ears.stop()
    }

    @Test func aRestartCannotFollowAReleasedAnswerIntoTheNextPress() async throws {
        let ears = Ears()
        ears.pretendCall()
        ears.finishCapture()
        ears.cut(question: true)
        #expect(ears.holdForAnswer())
        let (wait, gate) = AsyncStream<Void>.makeStream()
        defer { gate.finish() }
        let (routes, changed) = AsyncStream<UInt64>.makeStream()
        defer { changed.finish() }
        let work = ears.inputChanged(session: 1) { route in
            changed.yield(route)
            for await _ in wait {}
        }
        let restart = try #require(work)
        let first = Locked(wrappedValue: UInt64(0))
        let started = await Ears.bounded(.seconds(2)) {
            for await route in routes { first.wrappedValue = route; return true }
            return false
        }
        #expect(started && ears.acceptsInput(session: 1, route: first.wrappedValue))
        ears.finishCapture()
        #expect(!ears.acceptsInput(session: 1, route: first.wrappedValue))
        #expect(ears.holdForAnswer())
        #expect(!ears.acceptsInput(session: 1, route: first.wrappedValue))
        gate.finish()
        await restart.value
        let fresh = await Ears.bounded(.seconds(2)) {
            for await route in routes { return route != first.wrappedValue && ears.acceptsInput(session: 1, route: route) }
            return false
        }
        #expect(fresh)
        ears.answered()
        #expect(!ears.holdForAnswer())
        await ears.stop()
    }

    @Test func stopDropsADeferredAnswerRoute() async {
        let ears = Ears()
        ears.pretendCall()
        ears.finishCapture()
        ears.cut(question: true)
        let waiting = ears.inputChanged(session: 1) { _ in Issue.record("Restarted a closed call") }
        #expect(waiting == nil)
        let closed = ears.close()
        #expect(!ears.holdForAnswer())
        await closed.value
        ears.pretendCall()
        ears.finishCapture()
        ears.cut(question: true)
        #expect(ears.holdForAnswer())
        let stale = ears.inputChanged(session: 1) { _ in Issue.record("Restarted a previous session") }
        #expect(stale == nil)
        await ears.stop()
    }

    @Test func aHoldCannotTakeOverPendingSpeechOrAnAnswer() async {
        let ears = Ears()
        #expect(!ears.beginHold())
        ears.pretendCall()
        let pending = ears.pretend("Open Mail.")
        #expect(!ears.beginHold())
        #expect(ears.latest === pending && ears.age == pending.age)
        ears.cut(question: true)
        let question = ears.age
        #expect(!ears.beginHold() && ears.age == question)
        ears.answered()
        ears.muted = true
        #expect(!ears.beginHold())
        ears.muted = false
        #expect(ears.beginHold())
        ears.finishCapture(continuingCall: true)
        #expect(!ears.beginHold())
        await ears.stop()
        #expect(!ears.beginHold())
    }

    @Test func aHoldCannotEraseBufferedServerAudio() async {
        let ears = Ears(recognize: { _, _, _ in "Buffered speech." })
        ears.pretendCall()
        ears.configureSpeechServer(SpeechServerConfig(enabled: true), key: "")
        #expect(ears.beginBatch())
        let age = ears.age
        ears.capture([Float](repeating: 0.2, count: 4000), age: age)
        #expect(!ears.beginHold() && ears.age == age)
        await ears.flush()
        #expect(ears.latest?.text == "Buffered speech." && ears.latest?.isFinal == true)
        await ears.stop()
    }

    @Test func heldCallCannotResumeAfterStop() async {
        let ears = Ears()
        let (wait, gate) = AsyncStream<Void>.makeStream()
        let before = Task { for await _ in wait {} }
        let opening = ears.open(after: before)
        ears.finishCapture(continuingCall: true)
        let closing = ears.close()
        ears.resumeCall()
        #expect(ears.needsAnswerHold)
        gate.finish()
        _ = await opening.value
        await closing.value
        #expect(ears.needsAnswerHold && !ears.pendingSpeech)
    }

    @Test func aLateRecognizerCannotWinTheDeadline() async {
        let (wait, gate) = AsyncStream<Void>.makeStream()
        let timedOut = await Ears.bounded(.milliseconds(20)) {
            for await _ in wait {}
            return true
        }
        gate.finish()
        let ready = await Ears.bounded(.seconds(2)) { true }
        #expect(!timedOut && ready)
    }
    @Test(arguments: [false, true]) func flushCompletesCleanlyAfterFinishCapture(endStream: Bool) async {
        let e = Ears()
        e.finishCapture()
        await e.flush(endStream: endStream)
        #expect(e.place == .zero)
    }
}
