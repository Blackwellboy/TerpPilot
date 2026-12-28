import Foundation
import Testing
@testable import TerpCore

@Suite struct DictationVocabularyCommands {
    @Test func vocabularyNeverCreatesARoutineOrANote() {
        #expect(DictationVocabulary.command("Please remember the word Canary", for: .en) == .save(term: "Canary", spoken: ""))
        #expect(DictationVocabulary.command("Please, when I say cue app, I mean QueryApp", for: .en) == .save(term: "QueryApp", spoken: "cue app"))
        #expect(DictationVocabulary.command("Bitte, lerne das Wort Bodensee", for: .de) == .save(term: "Bodensee", spoken: ""))
        #expect(DictationVocabulary.command("Remember the word That’ll Do Farm", for: .en) == .save(term: "That’ll Do Farm", spoken: ""))
        #expect(Reflexes.kept(Slips.settled(Words.mend("When I say that, I mean tomorrow"))) == nil)
        #expect(Reflexes.kept("When I say morning, open Notes")?.act == "routine")
        #expect(Reflexes.kept("Please remember that I like tea")?.act == "remember")
        #expect(DictationVocabulary.command("Type remember the word Canary", for: .en) == nil)
    }

    @Test func withdrawnVocabularyNeverPersists() throws {
        for text in ["Remember the word Canary, scrap this.", "Remember the word Canary, scrap that.",
                     "Remember the word Alpha Beta Gamma Delta Epsilon Zeta Eta, stop now."] {
            var v = DictationVocabulary(enabled: true)
            let c = try #require(DictationVocabulary.command(text, for: .en))
            _ = v.manage(c, for: .en, direct: true)
            #expect(v.entries(for: .en).isEmpty)
        }
    }

    @Test func noChangeFromAQuestionOrATrailingWithdrawal() {
        for (language, goal, cancel) in [(Tongue.en, "Remember the word Bob", ", never mind, thanks."),
                                         (.de, "Lerne das Wort Bob", ", doch nicht, danke.")] {
            #expect(DictationVocabulary.command(goal + "？", for: language) == .invalid)
            #expect(DictationVocabulary.command(goal + cancel, for: language) == .withdrawn)
            #expect(DictationVocabulary.command(goal, for: language) == .save(term: "Bob", spoken: ""))
        }
    }

    @Test func personalSpokenFormSurvivesBuiltInNameCorrection() throws {
        var vocab = DictationVocabulary()
        vocab.enabled = true
        try vocab.add(term: "ProjectX", spoken: "x code", for: .en)
        try vocab.add(term: "yes", spoken: "ProjectX", for: .en)
        let raw = "Check x code and excali draw."
        let words = vocab.mendingNames(raw, for: .en)
        #expect(words == "Check x code and Excalidraw.")
        #expect(vocab.mendingNames(raw, for: .de) == "Check Xcode and Excalidraw.")
        #expect(vocab.mendingNames("ProjectX", for: .en) == "ProjectX")
        var sheet = Dictation.Sheet(language: .en, vocabulary: vocab)
        let change = try sheet.hear(words, before: "")
        #expect(change.put == "Check ProjectX and Excalidraw.")
        #expect(Tongue.en.verdict("ProjectX", to: "Send") == nil)
    }
    @Test func aGermanExplanationDoesNotTeachAPronoun() {
        for text in ["Wenn ich es sage, meine ich es ernst.", "Wenn ich ES sage, meine ich morgen."] {
            #expect(DictationVocabulary.command(text, for: .de) == nil)
        }
        #expect(DictationVocabulary.command("Im Wörterbuch, ersetze es durch Espresso", for: .de)
            == .save(term: "Espresso", spoken: "es"))
    }

    @Test func managementRequiresOptInAndDirectInput() {
        var vocabulary = DictationVocabulary()
        let save = DictationVocabulary.Command.save(term: "Canary", spoken: "")
        _ = vocabulary.manage(save, for: .en, direct: true)
        #expect(vocabulary == DictationVocabulary())
        #expect(vocabulary.manage(.list, for: .en, direct: true) != .settings)
        vocabulary.enabled = true
        _ = vocabulary.manage(save, for: .en, direct: false)
        #expect(vocabulary.entries(for: .en).isEmpty)
        #expect(vocabulary.manage(.list, for: .en, direct: false) != .settings)
        _ = vocabulary.manage(save, for: .en, direct: true)
        #expect(vocabulary.hints(for: .en) == ["Canary"])
        #expect(vocabulary.hints(for: .de).isEmpty)
        #expect(vocabulary.manage(.list, for: .en, direct: true) == .settings)
        vocabulary.enabled = false
        _ = vocabulary.manage(.forget("Canary"), for: .en, direct: true)
        #expect(vocabulary.entries(for: .en).count == 1)
    }

    @Test func commandsUseTheExistingLanguageListAndKeepTermsOffTheReply() throws {
        var vocabulary = DictationVocabulary(enabled: true)
        let en = try #require(DictationVocabulary.command("When I say big query, I mean BigQuery.", for: .en))
        let de = try #require(DictationVocabulary.command("Wenn ich Längenfeld sage, meine ich Burglengenfeld", for: .de))
        let reply = vocabulary.manage(en, for: .en, direct: true)
        #expect(reply == .notice("Saved to dictation vocabulary."))
        _ = vocabulary.manage(de, for: .de, direct: true)
        #expect(vocabulary.hints(for: .de) == ["Burglengenfeld"])
        #expect(vocabulary.apply("big query in Längenfeld", for: .en) == "BigQuery in Längenfeld")
        #expect(vocabulary.apply("big query in Längenfeld", for: .de) == "big query in Burglengenfeld")
        let update = try #require(DictationVocabulary.command("In my vocabulary, replace big query with QueryApp", for: .en))
        _ = vocabulary.manage(update, for: .en, direct: true)
        #expect(vocabulary.hints(for: .en) == ["QueryApp"])
        let forget = try #require(DictationVocabulary.command("Vergiss das Wort Längenfeld", for: .de))
        _ = vocabulary.manage(forget, for: .de, direct: true)
        #expect(vocabulary.entries(for: .de).isEmpty)
        #expect(vocabulary.entries(for: .en).count == 1)
        try vocabulary.add(term: "QueryApp", spoken: "cue app", for: .en)
        _ = vocabulary.manage(.forget("QueryApp"), for: .en, direct: true)
        #expect(vocabulary.entries(for: .en).count == 2)
    }

    @Test func noActivationFromEditsControlsOrWithdrawals() throws {
        #expect(DictationVocabulary.command("Show my custom words", for: .en) == .list)
        #expect(DictationVocabulary.command("Welche eigenen Wörter kennst du?", for: .de) == .list)
        #expect(DictationVocabulary.command("Remember the word Alice", for: .de) == nil)
        #expect(DictationVocabulary.command("Lerne das Wort Alice", for: .en) == nil)
        #expect(DictationVocabulary.command("Remember the word Alice", for: .fr) == nil)
        for text in ["Replace Alice with Bob", "Remove the word Alice", "Ersetze Alice durch Bob",
                     "When I say that, I mean tomorrow", "Wenn ich das sage, meine ich morgen",
                     "Alice bedeutet Bob", "Type remember the word Alice", "never mind", "scrap that", "yes", "stop"] {
            #expect(DictationVocabulary.command(text, for: .en) == nil)
            #expect(DictationVocabulary.command(text, for: .de) == nil)
        }
        var vocabulary = DictationVocabulary(enabled: true)
        try vocabulary.add(term: "Alice", for: .en)
        let before = vocabulary
        for text in ["Remember the word Bob, never mind.", "Forget the word Alice, cancel that",
                     "When I say A, I mean B, stop", "Remember the word yes", "Remember the word scrap that",
                     "In my vocabulary, replace yes with Alice", "Remember the word Bob?"] {
            let command = try #require(DictationVocabulary.command(text, for: .en))
            _ = vocabulary.manage(command, for: .en, direct: true)
            #expect(vocabulary == before)
        }
        #expect(DictationVocabulary.command("Lerne das Wort Alice, doch nicht!", for: .de) == .withdrawn)
    }
}

@Suite struct DictationVocabularyModel {
    @Test func optInByDefaultAndDisabledProducesNoHintsOrReplacements() throws {
        var vocab = DictationVocabulary()
        #expect(!vocab.enabled)
        #expect(vocab.hints(for: .en).isEmpty && vocab.replacements(for: .en).isEmpty)
        try vocab.add(term: "Healio", spoken: "heelio", for: .en)
        try vocab.add(term: "BigQuery", for: .en)
        // Still disabled: entries are stored, but nothing is active until opted in.
        #expect(vocab.entries(for: .en).count == 2)
        #expect(vocab.hints(for: .en).isEmpty && vocab.replacements(for: .en).isEmpty)
        #expect(vocab.apply("Check heelio now.", for: .en) == "Check heelio now.")

        vocab.enabled = true
        #expect(vocab.hints(for: .en) == ["Healio", "BigQuery"])
        #expect(vocab.replacements(for: .en).count == 1)
        #expect(vocab.apply("Check heelio now.", for: .en) == "Check Healio now.")
    }

    @Test func codableRoundTripAndValidation() throws {
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "  BigQuery  ", spoken: "  big   query ", for: .en)
        try vocab.add(term: "München", for: .de)
        let data = try JSONEncoder().encode(vocab)
        let json = try #require(try JSONSerialization.jsonObject(with: data) as? [String: Any])
        let lists = try #require(json["lists"] as? [String: Any])
        #expect(Set(lists.keys) == ["en", "de"])

        let decoded = try JSONDecoder().decode(DictationVocabulary.self, from: data)
        #expect(decoded == vocab)
        #expect(decoded.hints(for: .en) == ["BigQuery"])
        #expect(decoded.hints(for: .de) == ["München"])

        // Unknown language keys and invalid control-character entries are ignored safely.
        let malformed = Data(#"{"enabled":true,"lists":{"xx":[{"id":"00000000-0000-0000-0000-000000000001","term":"Skip","spoken":""}],"en":[{"id":"00000000-0000-0000-0000-000000000002","term":"Bad\nLine","spoken":""},{"id":"00000000-0000-0000-0000-000000000003","term":"Playwright","spoken":"play wright"}]}}"#.utf8)
        let cleaned = try JSONDecoder().decode(DictationVocabulary.self, from: malformed)
        #expect(cleaned.hints(for: .en) == ["Playwright"])
        #expect(cleaned.lists.keys.count == 1)

        #expect(throws: Trouble.self) { try vocab.add(term: "   ", for: .en) }
        #expect(throws: Trouble.self) { try vocab.add(term: "Line1\nLine2", for: .en) }
        #expect(throws: Trouble.self) { try vocab.add(term: String(repeating: "a", count: DictationVocabulary.maxLength + 1), for: .en) }
        #expect(throws: Trouble.self) { try vocab.add(term: "Valid", spoken: "bad\u{0007}word", for: .en) }
        #expect(throws: Trouble.self) { try vocab.add(term: "Bad\u{F700}Key", for: .en) }
    }

    @Test func malformedRowsDoNotEraseOtherWordsOrLanguages() throws {
        let json = Data("""
        {"enabled":true,"lists":{
          "en":[{"id":"00000000-0000-0000-0000-000000000001","term":"BigQuery","spoken":"big query"}],
          "de":[{"id":"bad","term":"Skip","spoken":""},null,{"term":"Incomplete"},
                {"id":"00000000-0000-0000-0000-000000000002","term":"München","spoken":""}],
          "fr":"broken"
        }}
        """.utf8)
        let vocab = try JSONDecoder().decode(DictationVocabulary.self, from: json)
        #expect(vocab.apply("big query", for: .en) == "BigQuery")
        #expect(vocab.hints(for: .de) == ["München"])
        #expect(vocab.entries(for: .fr).isEmpty)
        #expect(try JSONDecoder().decode(DictationVocabulary.self, from: JSONEncoder().encode(vocab)) == vocab)
    }

    @Test func hintOnlyDuplicatesIgnoreCaseInEitherOrder() throws {
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "Healio", spoken: "heelio", for: .en)
        try vocab.add(term: "healio", for: .en)
        #expect(vocab.entries(for: .en).map(\.term) == ["Healio"])
        try vocab.add(term: "bigquery", for: .en)
        try vocab.add(term: "BigQuery", spoken: "big query", for: .en)
        #expect(vocab.entries(for: .en).count == 2)
        #expect(vocab.apply("big query", for: .en) == "BigQuery")
        try vocab.add(term: "Projects", for: .en)
        try vocab.add(term: "PROJECTS", spoken: "big query", for: .en)
        #expect(vocab.entries(for: .en).map(\.term) == ["Healio", "PROJECTS"])

        let saved = DictationVocabulary(enabled: true, lists: [.en: [
            .init(term: "healio"), .init(term: "Healio", spoken: "heelio"),
            .init(term: "HEALIO"), .init(term: "Healio", spoken: "heal eo")
        ]])
        #expect(saved.entries(for: .en).map(\.spoken) == ["heelio", "heal eo"])
    }

    @Test func deduplicationAndUpgradingHintOnlyEntries() throws {
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "Healio", for: .en)
        try vocab.add(term: "healio", for: .en)
        #expect(vocab.entries(for: .en).count == 1 && vocab.hints(for: .en) == ["healio"])

        // Adding a spoken form for the exact same term upgrades the hint-only entry instead of duplicating it.
        try vocab.add(term: "healio", spoken: "heelio", for: .en)
        #expect(vocab.entries(for: .en).count == 1 && vocab.entries(for: .en)[0].spoken == "heelio")

        // Updating the same spoken form replaces its target cleanly.
        try vocab.add(term: "Healio", spoken: "Heelio", for: .en)
        #expect(vocab.entries(for: .en).count == 1 && vocab.entries(for: .en)[0].term == "Healio")

        // Multiple mishearings can target the same word while emitting the hint once; hint-only duplicate is ignored.
        try vocab.add(term: "Healio", spoken: "heal eo", for: .en)
        try vocab.add(term: "Healio", for: .en)
        #expect(vocab.entries(for: .en).count == 2 && vocab.hints(for: .en) == ["Healio"])
        #expect(vocab.apply("heelio and heal eo", for: .en) == "Healio and Healio")

        // Identical term and spoken form is stored as hint-only (no-op replacement omitted).
        try vocab.add(term: "Antigravity", spoken: "Antigravity", for: .en)
        #expect(vocab.entries(for: .en).last?.spoken == "")
        // Different casing IS kept as a replacement.
        try vocab.add(term: "BigQuery", spoken: "bigquery", for: .en)
        #expect(vocab.apply("Run bigquery.", for: .en) == "Run BigQuery.")
    }

    @Test func clearingOneLanguageLeavesOthersIntact() throws {
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "Healio", spoken: "heelio", for: .en)
        try vocab.add(term: "DGX Spark", for: .en)
        try vocab.add(term: "GmbH", spoken: "g m b h", for: .de)

        vocab.clear(for: .en)
        #expect(vocab.entries(for: .en).isEmpty && vocab.hints(for: .en).isEmpty)
        #expect(vocab.apply("heelio", for: .en) == "heelio")
        #expect(vocab.hints(for: .de) == ["GmbH"])
        #expect(vocab.apply("g m b h", for: .de) == "GmbH")

        vocab.clearAll()
        #expect(vocab.lists.isEmpty && vocab.hints(for: .de).isEmpty)
    }

    @Test func fullLanguageCapCompilesAndRejectsOverflow() throws {
        var vocab = DictationVocabulary(enabled: true)
        for i in 1...DictationVocabulary.maxEntriesPerLanguage {
            try vocab.add(term: "Term\(i)", spoken: "spoken\(i)", for: .en)
        }
        #expect(vocab.entries(for: .en).count == DictationVocabulary.maxEntriesPerLanguage)
        #expect(throws: Trouble.self) {
            try vocab.add(term: "Overflow", spoken: "overflow", for: .en)
        }
        #expect(vocab.apply("Check spoken1 and spoken100.", for: .en) == "Check Term1 and Term100.")
    }
}

@Suite struct DictationVocabularyHints {
    @Test func localFallbackChecksBothCaptureAndCurrentMode() async throws {
        let ears = Ears()
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "Healio", for: .en)
        try vocab.add(term: "München", for: .de)
        ears.setVocabulary(vocab)
        ears.pretendCall()
        ears.trackDictation { 1 }
        #expect(ears.localContext(capturedWhileDictating: false).hints.isEmpty)
        #expect(ears.localContext(capturedWhileDictating: true).hints == ["Healio"])
        ears.cut(question: true)
        #expect(ears.localContext(capturedWhileDictating: true).hints.isEmpty)
        ears.answered()
        ears.tongue = .de
        let context = ears.localContext(capturedWhileDictating: true)
        #expect(context.language == .en && context.hints.isEmpty)
        await ears.stop()
    }

    @Test func commandsAndApprovalsKeepWindowHintsOnly() async throws {
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "Yestech", for: .en)
        let ears = Ears(), applied = Locked(wrappedValue: [[String]]())
        ears.setVocabulary(vocab)
        ears.pretendCall()
        let publish = try #require(ears.requestHints())
        publish(["Notes"])
        #expect(ears.recognitionHints == ["Notes"])
        _ = ears.pretendHintSink(initial: ["Notes"]) { applied.wrappedValue.append($0) }
        ears.trackDictation { 1 }
        await ears.setVocabulary(vocab)?.value
        #expect(applied.wrappedValue.last == ["Notes", "Yestech"])
        ears.cut(question: true)
        await ears.setVocabulary(vocab)?.value
        #expect(applied.wrappedValue.last == ["Notes"])
        try vocab.add(term: "NoCo", for: .en)
        await ears.setVocabulary(vocab)?.value
        #expect(ears.recognitionHints == ["Notes"])
        ears.answered()
        await ears.setVocabulary(vocab)?.value
        #expect(applied.wrappedValue.last == ["Notes", "Yestech", "NoCo"])
        ears.trackDictation(nil)
        await ears.setVocabulary(vocab)?.value
        #expect(applied.wrappedValue.last == ["Notes"])
        await ears.stop()
    }

    @Test func hintsApplyOnlyToTheSelectedLanguageAndUpdateWhenClearedOrSwitched() async throws {
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "Healio", spoken: "heelio", for: .en)
        try vocab.add(term: "BigQuery", for: .en)
        try vocab.add(term: "München", for: .de)

        let ears = Ears()
        let applied = Locked(wrappedValue: [[String]]())
        ears.tongue = .en
        ears.setVocabulary(vocab)
        ears.trackDictation { 1 }
        ears.pretendCall()
        #expect(ears.recognitionHints == ["Healio", "BigQuery"])

        let sink = ears.pretendHintSink(initial: ears.recognitionHints) { applied.wrappedValue.append($0) }
        await sink?.value
        #expect(applied.wrappedValue.isEmpty)

        // Window hints merge cleanly without duplicating personal words.
        let publish = try #require(ears.requestHints())
        publish(["Daily", "healio"])
        #expect(ears.recognitionHints == ["Daily", "healio", "BigQuery"])

        // Switching away mid-call clears English hints immediately without injecting German hints into an English session.
        ears.tongue = .de
        #expect(ears.recognitionHints == ["Daily", "healio"])

        // Switching back to the active session's language restores English hints.
        ears.tongue = .en
        #expect(ears.recognitionHints == ["Daily", "healio", "BigQuery"])

        // Clearing the English list removes custom hints while preserving current window hints.
        vocab.enabled = false
        let disabled = ears.setVocabulary(vocab)
        await disabled?.value
        #expect(ears.recognitionHints == ["Daily", "healio"])
        #expect(applied.wrappedValue.last == ["Daily", "healio"])

        // Re-enabling restores them, then clearing removes them permanently.
        vocab.enabled = true
        let reenabled = ears.setVocabulary(vocab)
        await reenabled?.value
        #expect(ears.recognitionHints == ["Daily", "healio", "BigQuery"])

        vocab.clear(for: .en)
        let cleared = ears.setVocabulary(vocab)
        await cleared?.value
        #expect(ears.recognitionHints == ["Daily", "healio"])
        #expect(applied.wrappedValue.last == ["Daily", "healio"])

        // Revoking window hints then leaves no hints at all.
        let revoked = ears.revokeHints()
        await revoked?.value
        #expect(ears.recognitionHints.isEmpty)
        #expect(applied.wrappedValue.last == [])
        await ears.stop()
    }

    @Test func disablingOrClearingVocabularyFailsCallIfRecognizerCannotClear() async throws {
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "Healio", for: .en)

        let ears = Ears()
        ears.tongue = .en
        ears.setVocabulary(vocab)
        ears.trackDictation { 1 }
        ears.pretendCall()
        _ = ears.pretendHintSink(initial: ["Healio"]) { names in
            if names.isEmpty { throw Down("Cannot clear hints") }
        }
        vocab.clear(for: .en)
        let update = try #require(ears.setVocabulary(vocab))
        await update.value
        #expect(ears.requestHints() == nil)
        await ears.stop()
    }

    @Test func switchingLanguageBetweenCallsUsesOnlyTheNewLanguageHints() async throws {
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "Playwright", for: .en)
        try vocab.add(term: "Werkstatt", for: .de)

        let ears = Ears()
        ears.tongue = .en
        ears.setVocabulary(vocab)
        ears.trackDictation { 1 }
        ears.pretendCall()
        #expect(ears.recognitionHints == ["Playwright"])
        await ears.stop()
        #expect(ears.recognitionHints.isEmpty)

        ears.tongue = .de
        ears.pretendCall()
        #expect(ears.recognitionHints == ["Werkstatt"])
        await ears.stop()

        ears.tongue = .es
        ears.pretendCall()
        #expect(ears.recognitionHints.isEmpty)
        await ears.stop()
    }

    @Test func muteHidesVocabularyHintsAndUnmuteRestoresThem() async throws {
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "Antigravity", for: .en)

        let ears = Ears()
        ears.tongue = .en
        ears.setVocabulary(vocab)
        ears.trackDictation { 1 }
        ears.pretendCall()
        #expect(ears.recognitionHints == ["Antigravity"])

        SpeechHints.setMuted(true, on: ears) { Issue.record("Reloaded while muted") }
        #expect(ears.muted && ears.recognitionHints.isEmpty)

        SpeechHints.setMuted(false, on: ears) {
            ears.requestHints()?(["Notes"])
        }
        #expect(!ears.muted && ears.recognitionHints == ["Notes", "Antigravity"])

        // Revoking window hints still restores personal vocabulary hints and treats failure as mandatory.
        _ = ears.pretendHintSink(initial: ["Notes", "Antigravity"]) { names in
            if names == ["Antigravity"] { throw Down("Could not clear window hints") }
        }
        let clear = try #require(ears.revokeHints())
        await clear.value
        #expect(ears.requestHints() == nil)
        await ears.stop()
    }

    @Test func wakeListenerNeverReceivesDictationVocabulary() throws {
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "Healio", for: .en)

        let wake = Ears(sieve: WakeSieve())
        wake.trackDictation { 1 }
        wake.setVocabulary(vocab)
        wake.pretendCall()
        #expect(wake.recognitionHints.isEmpty)
    }
}

@Suite struct DictationVocabularyReplacements {
    @Test func explicitBreaksCannotBeSwallowedByPhrases() throws {
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "BigQuery", spoken: "big query", for: .en)
        for words in ["big new line query", "big new paragraph query"] {
            var sheet = Dictation.Sheet(language: .en, vocabulary: vocab)
            let change = try sheet.hear(words, before: "")
            #expect(change.put == Dictation.written(words))
            #expect(change.put.contains("\n"))
        }
        #expect(vocab.apply("big   query and big\tquery", for: .en) == "BigQuery and BigQuery")
    }

    @Test(arguments: [false, true])
    func scratchUsesOriginalSheetAfterEditingOrClearingVocabulary(clear: Bool) throws {
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "Healio", spoken: "heelio", for: .en)
        var sheet = Dictation.Sheet(language: .en, vocabulary: vocab)
        _ = try sheet.hear("First.", before: "")
        let last = try sheet.hear("Check heelio.", before: sheet.typed)
        #expect(last.put == " Check Healio.")
        if clear { vocab.clear(for: .en) }
        else { try vocab.add(term: "Helio", spoken: "heelio", for: .en) }
        var undo = Dictation.Sheet.continuing(sheet, language: .en, vocabulary: vocab, retracting: true)
        let undone = try undo.hear("scratch that", before: sheet.typed)
        #expect(undone.back == last.put && undone.put.isEmpty && undo.typed == "First.")
        var fresh = Dictation.Sheet.continuing(sheet, language: .en, vocabulary: vocab, retracting: false)
        let next = try fresh.hear("Check heelio.", before: sheet.typed)
        #expect(next.back.isEmpty && next.put == (clear ? " Check heelio." : " Check Helio."))
    }

    @Test func realWorldNamesBoundariesOrderAndSinglePass() throws {
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "Healio", spoken: "heelio", for: .en)
        try vocab.add(term: "BigQuery", spoken: "big query", for: .en)
        try vocab.add(term: "Playwright", spoken: "play wright", for: .en)
        try vocab.add(term: "Antigravity", spoken: "anti gravity", for: .en)
        try vocab.add(term: "Omarchy", spoken: "o marky", for: .en)
        try vocab.add(term: "DGX Spark", spoken: "dgx spark", for: .en)

        var sheet = Dictation.Sheet(language: .en, vocabulary: vocab)
        let first = try sheet.hear("Check heelio, big query, and play wright on dgx spark.", before: "")
        #expect(first.put == "Check Healio, BigQuery, and Playwright on DGX Spark.")

        // Whole-word boundaries: punctuation and possessives match, substrings inside other words do not.
        var boundaries = Dictation.Sheet(language: .en, vocabulary: vocab)
        let second = try boundaries.hear("Heelio's wheelio and anti gravity on o marky.", before: "")
        #expect(second.put == "Healio's wheelio and Antigravity on Omarchy.")

        // Single-pass prevents cascading / cyclic double replacement and handles regex metacharacters literally.
        var tricky = DictationVocabulary(enabled: true)
        try tricky.add(term: "Playwright", spoken: "play wright", for: .en)
        try tricky.add(term: "PLAY", spoken: "play", for: .en)
        try tricky.add(term: "bar", spoken: "foo", for: .en)
        try tricky.add(term: "baz", spoken: "bar", for: .en)
        try tricky.add(term: "C++ $1", spoken: "c plus plus", for: .en)
        #expect(tricky.apply("play wright and foo and c plus plus", for: .en) == "Playwright and bar and C++ $1")
    }

    @Test func wordBoundariesCoverConnectorPunctuationAndCombiningMarks() throws {
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "Private", spoken: "_private", for: .en)
        try vocab.add(term: "Café", spoken: "cafe", for: .en)
        #expect(vocab.apply("keep _private here", for: .en) == "keep Private here")
        #expect(vocab.apply("keep bar_private here", for: .en) == "keep bar_private here")
        #expect(vocab.apply("a cafe\u{301} au lait", for: .en) == "a cafe\u{301} au lait")
        #expect(vocab.apply("a cafe au lait", for: .en) == "a Café au lait")
        #expect(vocab.apply("❤️cafe", for: .en) == "❤️Café")
    }

    @Test func replacementsAreScopedByLanguageAndStopWhenCleared() throws {
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "Healio", spoken: "heelio", for: .en)
        try vocab.add(term: "München", spoken: "munchen", for: .de)
        try vocab.add(term: "Healio", spoken: "海利奥", for: .zh)

        var enSheet = Dictation.Sheet(language: .en, vocabulary: vocab)
        #expect(try enSheet.hear("Visit heelio and munchen.", before: "").put == "Visit Healio and munchen.")

        var deSheet = Dictation.Sheet(language: .de, vocabulary: vocab)
        #expect(try deSheet.hear("Hallo heelio in munchen und MÜNCHEN.", before: "").put == "Hallo heelio in München und MÜNCHEN.")

        try vocab.add(term: "München", spoken: "münchen", for: .de)
        var deUnicode = Dictation.Sheet(language: .de, vocabulary: vocab)
        #expect(try deUnicode.hear("Hallo MÜNCHEN.", before: "").put == "Hallo München.")

        var zhSheet = Dictation.Sheet(language: .zh, vocabulary: vocab)
        #expect(try zhSheet.hear("我用海利奥工作", before: "").put == "我用Healio工作")

        // Clearing English stops English replacements immediately while German still works.
        vocab.clear(for: .en)
        var cleared = Dictation.Sheet(language: .en, vocabulary: vocab)
        #expect(try cleared.hear("Visit heelio.", before: "").put == "Visit heelio.")
        var stillDe = Dictation.Sheet(language: .de, vocabulary: vocab)
        #expect(try stillDe.hear("In munchen.", before: "").put == "In München.")
    }

    @Test func latinReplacementsWorkInsideContinuousCJKText() throws {
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "Google", spoken: "google", for: .zh)
        try vocab.add(term: "5G", spoken: "5g", for: .zh)

        #expect(vocab.apply("我用google搜索5g网络", for: .zh) == "我用Google搜索5G网络")
        #expect(vocab.apply("googlex and 5gx", for: .zh) == "googlex and 5gx")
    }

    @Test func preservesCapitalizationMidSentenceAndSupportsDictationRetraction() throws {
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "InDesign", spoken: "in design", for: .en)
        try vocab.add(term: "Healio", spoken: "heelio", for: .en)
        try vocab.add(term: "BigQuery", spoken: "big query", for: .en)

        // "in" is in Dictation.starts, so mid-sentence lowercase would normally lowercase it — custom term stays exact.
        var mid = Dictation.Sheet(language: .en, vocabulary: vocab)
        #expect(try mid.hear("In design.", before: "I use").put == " InDesign.")

        // Multi-phrase correction and retraction work cleanly across vocabulary terms.
        var retract = Dictation.Sheet(language: .en, vocabulary: vocab)
        let p1 = try retract.hear("Let's check heelio on Tuesday.", before: "")
        #expect(p1.put == "Let's check Healio on Tuesday.")
        let p2 = try retract.hear("No, make that Thursday.", before: p1.put)
        #expect(p2 == .init(back: "uesday.", put: "hursday."))
        #expect(retract.typed == "Let's check Healio on Thursday.")

        // Inline self-correction followed by vocabulary replacement.
        var inline = Dictation.Sheet(language: .en, vocabulary: vocab)
        #expect(try inline.hear("Let's meet on Tuesday, no, make that Friday, at heelio.", before: "").put == "Let's meet on Friday at Healio.")
    }

    @Test func replacementsNeverAlterCommandsApprovalsOrDictationControls() async throws {
        var vocab = DictationVocabulary(enabled: true)
        try vocab.add(term: "Yestech", spoken: "yes", for: .en)
        try vocab.add(term: "Nocorp", spoken: "no", for: .en)
        try vocab.add(term: "StopCorp", spoken: "stop", for: .en)
        try vocab.add(term: "DoneCo", spoken: "done", for: .en)
        try vocab.add(term: "ScratchInc", spoken: "scratch that", for: .en)
        try vocab.add(term: "SaveApp", spoken: "click save", for: .en)

        // Approvals, stops, dictation-end commands, and rewrite orders operate on raw speech and stay untouched.
        #expect(Tongue.en.verdict("yes") == true)
        #expect(Tongue.en.verdict("no") == false)
        #expect(Tongue.en.isStop("stop"))
        #expect(Words.endsDictation(Tongue.en.command("done")))
        #expect(Words.isScratch("scratch that"))
        #expect(Rewrite.isOrder("Shorter.", "Hi Sam, can we meet on Thursday at 4:30 pm?"))

        // Pilot commands are completely unaffected by dictation vocabulary.
        let s = Fake([Row(id: 1, kind: .button, label: "Save")]), d = Desk(s)
        let (p, _) = pilot(d, [])
        let outcome = await p.run("click save")
        #expect(outcome?.status == .done && s.did == ["press Save"])

        // Inside Dictation.Sheet, "scratch that" still retracts instead of being rewritten to "ScratchInc".
        var sheet = Dictation.Sheet(language: .en, vocabulary: vocab)
        let typed = try sheet.hear("yes and stop.", before: "")
        #expect(typed.put == "Yestech and StopCorp.")
        let undone = try sheet.hear("scratch that", before: typed.put)
        #expect(undone == .init(back: "Yestech and StopCorp.", put: ""))
    }
}
