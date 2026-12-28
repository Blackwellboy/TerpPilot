import AVFoundation
import Accelerate
import Speech

/// How loud each part of the sound is right now, for everything on screen that moves with a voice.
public final class Levels: @unchecked Sendable {
    public static let count = 24
    private let lock = NSLock()
    private var bands = [Float](repeating: 0, count: count), loud: Float = 0
    struct Pause {
        private var floor: Float = 0.008
        private var voice = Date.distantPast
        mutating func take(_ level: Float, at now: Date) {
            if level < floor * 2 { floor = min(0.03, max(0.003, floor * 0.97 + level * 0.03)) }
            else { floor = min(0.03, floor * 0.998 + level * 0.002) }
            if level > max(0.015, floor * 2.5) { voice = now }
        }
        func quiet(at now: Date) -> TimeInterval { max(0, now.timeIntervalSince(voice)) }
    }
    private var pause = Pause()
    public var quietFor: TimeInterval { lock.withLock { pause.quiet(at: Date()) } }
    public enum AnswerTiming { case wait, submit, useButtons }
    /// The recognizer can still be behind the speaker after it reports “yes”.
    /// Never let a much later gap in background sound approve an old yes.
    public static func answerTiming(_ verdict: Bool?, unchanged: TimeInterval, quiet: TimeInterval) -> AnswerTiming {
        if verdict == true {
            if unchanged > 4 { return .useButtons }
            return unchanged > 0.85 && quiet >= 0.65 ? .submit : .wait
        }
        return unchanged > (verdict == false ? 0.35 : 1.2) ? .submit : .wait
    }
    public static func settledAnswer(_ verdict: Bool?, unchanged: TimeInterval, quiet: TimeInterval) -> Bool {
        answerTiming(verdict, unchanged: unchanged, quiet: quiet) == .submit
    }
    public init() {}
    public var now: [Float] { lock.withLock { bands } }
    public var loudness: Float { lock.withLock { loud } }
    #if DEBUG
    public func pretend() {
        lock.withLock {
            bands = (0..<Self.count).map { i -> Float in
                let x = Float(i)
                let wave: Float = abs(sin(x * 0.9 + 0.6))
                return 0.2 + 0.5 * wave * (1 - x / 34)
            }
            loud = 0.6
        }
    }
    #endif
    public func rest() { lock.withLock { bands = bands.map { _ in 0 }; loud = 0; pause = Pause() } }

    private let setup = vDSP.FFT(log2n: 10, radix: .radix2, ofType: DSPSplitComplex.self)!
    private let window = vDSP.window(ofType: Float.self, usingSequence: .hanningDenormalized, count: 1024, isHalfWindow: false)

    func take(_ samples: UnsafeBufferPointer<Float>, rate: Double, tracking: Bool = false) -> Float {
        // A short first buffer can start dictation without enough samples for the meter.
        guard samples.count >= 256 || (tracking && !samples.isEmpty) else { return 0 }
        let level = vDSP.rootMeanSquare(samples)
        guard samples.count >= 256 else { lock.withLock { pause.take(level, at: Date()) }; return level }
        var x = [Float](repeating: 0, count: 1024)
        let n = min(1024, samples.count)
        for i in 0..<n { x[i] = samples[samples.count - n + i] }
        x = vDSP.multiply(x, window)
        var re = [Float](repeating: 0, count: 512), im = re, power = re
        re.withUnsafeMutableBufferPointer { r in im.withUnsafeMutableBufferPointer { i in
            var s = DSPSplitComplex(realp: r.baseAddress!, imagp: i.baseAddress!)
            x.withUnsafeBytes { vDSP.convert(interleavedComplexVector: Array($0.bindMemory(to: DSPComplex.self)), toSplitComplexVector: &s) }
            setup.forward(input: s, output: &s)
            vDSP.squareMagnitudes(s, result: &power)
        } }
        var out = [Float](repeating: 0, count: Self.count)
        let low = 90.0, high = min(6500, rate * 0.47)
        for b in 0..<Self.count {                       // equal steps for the ear, not for the numbers
            let f0 = low * pow(high / low, Double(b) / Double(Self.count)), f1 = low * pow(high / low, Double(b + 1) / Double(Self.count))
            let i0 = min(510, max(1, Int(f0 / rate * 1024))), i1 = min(511, max(i0 + 1, Int(f1 / rate * 1024)))
            let db = 10 * log10(power[i0..<i1].reduce(0, +) / Float(i1 - i0) + 1e-9) - 12
            out[b] = min(1, max(0, (db + 34) / 52))
        }
        lock.withLock {
            loud = level
            for b in 0..<Self.count { bands[b] += (out[b] - bands[b]) * (out[b] > bands[b] ? 0.65 : 0.22) }
            pause.take(level, at: Date())
        }
        return level
    }
}

/// Uses Apple on this Mac unless the user has selected a speech server.
public final class Ears: @unchecked Sendable {
    public let levels = Levels()
    /// Everything heard since the last `cut`, again and again while it grows.
    /// The number tells which `cut` it came after: what was on its way before the last one does not count any more.
    public var heard: @Sendable (String, Int) -> Void = { _, _ in }
    /// A position in one recognizer stream. Restarting the analyzer resets
    /// its timestamps even if the listening call itself stays open.
    public struct CapturePoint: Sendable {
        fileprivate let stream: UUID
        fileprivate let time: CMTime
    }
    private var stream = UUID()
    public var capturePoint: CapturePoint {
        lock.withLock { CapturePoint(stream: stream, time: max(clock, told)) }
    }

    /// Apple can revise a result without changing either end of its audio range.
    /// Each delivered revision has its own identity, even if the words change back.
    public final class Receipt: Sendable {
        public let text: String, age: Int, place: CMTime, isFinal: Bool
        private final class Utterance: Sendable {}
        private let utterance: Utterance
        private let onset: CapturePoint?, first: CapturePoint?
        fileprivate init(_ text: String, _ age: Int, _ place: CMTime, final: Bool, start: CMTime? = nil, previous: Receipt? = nil,
                         standalone: CapturePoint? = nil, beginning: CapturePoint? = nil) {
            self.text = text; self.age = age; self.place = place; self.isFinal = final
            onset = standalone
            // A withdrawal is itself a revision. Only later, non-overlapping
            // audio can start fresh without a cut, even if the empty callback
            // is superseded before it reaches the main actor.
            if let previous, previous.age == age {
                let fresh = previous.text.isEmpty && !text.isEmpty && start.map { $0 >= previous.place } == true
                utterance = fresh ? Utterance() : previous.utterance
                first = fresh ? standalone : previous.first ?? standalone
            } else {
                utterance = Utterance()
                first = beginning ?? standalone
            }
        }

        /// Preview on a copy, outside the audio lock. English corrections can
        /// reach back into a previous phrase even without saying "scratch that".
        fileprivate func edits(_ tongue: Tongue, previous: Dictation.Sheet?, many: Bool, writing: Bool) -> Bool {
            let words = previous?.vocabulary.mendingNames(text, for: tongue) ?? Words.mend(text)
            if tongue.isStop(words) || Words.endsDictation(tongue.command(words)) { return false }
            guard !writing, let said = tongue.dictated(words), !Words.isScratch(said) else { return true }
            guard var page = previous, page.language == tongue else { return false }
            return (try? page.hear(said, before: nil, many: many).back.isEmpty) != true
        }
        /// Use identity (===) to claim a particular revision. This is only for
        /// keeping an interruption attached to the speech that caused it.
        public func revises(_ earlier: Receipt) -> Bool { utterance === earlier.utterance }

        /// Recognition can finish after the job that heard these words.
        /// Only a server's standalone last segment can interrupt on its own.
        public func predates(_ boundary: CapturePoint, latestOnly: Bool = false) -> Bool {
            guard let point = latestOnly ? onset : first, point.stream == boundary.stream else { return false }
            return point.time < boundary.time
        }

        /// A new job may accept a standalone Stop even when Apple replaced
        /// the prior hypothesis without first withdrawing it. A later delivery
        /// alone says nothing about when those words were spoken.
        public func spokenAfter(_ boundary: CapturePoint, replacing prior: Receipt) -> Bool {
            guard let onset, let old = prior.onset, age == prior.age,
                  onset.stream == boundary.stream, old.stream == onset.stream else { return false }
            return onset.time >= boundary.time && onset.time >= prior.place
        }
    }
    private var pending: Receipt?
    private var partial = false
    public var latest: Receipt? { lock.withLock { pending } }
    #if DEBUG
    /// For the microphone-free demo, through the same handoff as real speech.
    public func pretend(_ text: String, range: CMTimeRange? = nil) -> Receipt {
        lock.withLock {
            if let range { told = max(told, range.end) }
            let receipt = Receipt(text, cuts, range?.end ?? told, final: true, start: range?.start, previous: pending,
                                  standalone: range.flatMap { point(for: $0) })
            pending = receipt
            return receipt
        }
    }

    /// A listening call in the microphone-free rehearsal. No tap or recognizer.
    public func pretendCall(at position: CMTime = .zero, reading: Task<Void, Never>? = nil, warming: Bool = false) {
        lock.withLock {
            guard !live else { return }
            closeLocked()
            sessionTongue = _tongue
            live = true; failed = false; accepting = true; answering = false
            self.warming = warming
            stream = UUID()
            clock = position; told = .zero; from = .zero; hard = .zero
            reader = reading; partial = false
            kept.removeAll(); seen.removeAll(); telling = Telling()
        }
    }

    /// Exercise the normal conversion and pre-roll path without starting Apple speech.
    func pretendAnalyzer(_ format: AVAudioFormat, session: UInt64) -> AsyncStream<AnalyzerInput> {
        let (stream, put) = AsyncStream<AnalyzerInput>.makeStream(bufferingPolicy: .bufferingNewest(1))
        _ = install(format, put, session: session, analyzer: nil, reader: nil)
        return stream
    }
    var lastObservation: Observation? { lock.withLock { observing } }
    var recognitionHints: [String] { lock.withLock { combinedHintsLocked() } }
    func pretendHintSink(initial: [String], apply: @escaping @Sendable ([String]) async throws -> Void) -> Task<Void, Never>? {
        lock.withLock {
            attachHintsLocked(initial: initial, apply: apply)
            return hintUpdate
        }
    }
    #endif

    public typealias Place = (window: Int, field: Dictation.Focus?)
    public struct Observation: Sendable, Equatable {
        public let place: Task<Place?, Never>
        public var value: Int? { get async { await place.value?.window } }
    }

    /// Deliver server utterances in capture order, on the same actor that consumes
    /// them. The final word, for example “stop”, can be a command on its own.
    public struct ServerPhrase: Sendable {
        public let text: String
        public let latest: String
        public let window: Task<Int?, Never>?
        public let onset: Observation?

        init(text: String, latest: String, window: Task<Int?, Never>?, onset: Observation? = nil) {
            self.text = text; self.latest = latest; self.window = window; self.onset = onset
        }

        /// A final dictation segment is about to be written, with no further
        /// settling pass. During ordinary speech “para” may still continue.
        public func stops(_ tongue: Tongue, dictating: Bool) -> Bool {
            let control = dictating ? Words.mend(latest) : latest
            return tongue.isStop(control) && (dictating || !tongue.isOpen(control))
        }

        /// Use only built-in name repair for controls, never personal replacements.
        public func endsDictation(_ tongue: Tongue) -> Bool {
            Words.endsDictation(tongue.command(Words.mend(latest)))
        }
    }
    public var serverHeard: (@MainActor @Sendable (ServerPhrase, Int) -> Void)?
    public var age: Int { lock.withLock { cuts } }
    public var broke: @MainActor @Sendable (String) -> Void = { _ in }
    /// Notices carry the same generation as the transcript so stale failures stay silent.
    public var onServerNotice: @Sendable (String, Int) -> Void = { _, _ in }

    /// The address and its key must change together. Editing either during a server call
    /// revokes that destination immediately. A new destination waits for the next call.
    @discardableResult public func configureSpeechServer(_ config: SpeechServerConfig, key: String) -> Bool {
        let input = config.transcription
        return lock.withLock {
            guard input != speechServer || key != speechServerKey else { return false }
            speechServer = input; speechServerKey = key
            serverBuffer.markHealthy()
            guard batching else { return false }
            remoteAllowed = false
            invalidateBatch()
            return true
        }
    }

    private let lock = NSLock(), converting = NSLock()
    private static let readyLock = NSLock()
    private static var readyLocales: [Tongue: Locale] = [:]
    private var engine: AVAudioEngine?, analyzer: SpeechAnalyzer?, feed: AsyncStream<AnalyzerInput>.Continuation?, reader: Task<Void, Never>?
    // Conversion always precedes lock when both are needed. Key-up closes
    // admission immediately. A drain then waits for any admitted tap buffer.
    private var warming = false, preRoll: [(audio: AVAudioPCMBuffer, age: Int, sight: Sight?)] = []
    private var warmTask: Task<Void, Never>?, sessionID: UInt64 = 0
    private var live = false, failed = false
    private var pendingRestarts = 0
    private var inputRoute: UInt64 = 0
    private var restartInput: (@Sendable (UInt64) async -> Void)?
    private func current(_ id: UInt64) -> Bool { lock.withLock { id == sessionID && !failed } }
    private func listening(_ id: UInt64) -> Bool { lock.withLock { id == sessionID && !failed && accepting } }

    private func failed(_ reason: String, during id: UInt64) {
        lock.withLock { failLocked(reason, during: id) }
    }

    private func failLocked(_ reason: String, during id: UInt64) {
        guard sessionID == id, !failed else { return }
        failed = true; borrowed = nil; accepting = false; answerKey = false; warming = false; restartInput = nil; clearingVocabulary = nil
        preRoll.removeAll(); invalidateBatch()
        Task { @MainActor [weak self] in
            guard let self, self.lock.withLock({ self.sessionID == id && self.failed }) else { return }
            self.broke(reason)
        }
    }
    private static let serverFormat = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: Double(SpeechServer.sampleRate), channels: 1, interleaved: false)!
    private var converter: AVAudioConverter?, single: AVAudioConverter?, serverConverter: AVAudioConverter?, serverSingle: AVAudioConverter?, format: AVAudioFormat?
    private struct Piece { let raw: String, text: String, start: CMTime, end: CMTime }          // as it was heard, and what of it was not dealt with yet
    private var kept: [Piece] = [], seen: [Piece] = [], from = CMTime.zero, hard = CMTime.zero, clock = CMTime.zero, told = CMTime.zero, _muted = false, cuts = 0, telling = Telling()
    private var line: Task<Void, Never>?, watch: NSObjectProtocol?
    private var hints: [String] = [], vocabulary = DictationVocabulary(), hintRequest: UUID?, hintUpdate: Task<Void, Never>?
    private var hintSink: (@Sendable ([String]) async throws -> Void)?
    private var clearingVocabulary: UUID?
    private var speechServer = SpeechServerConfig(), speechServerKey = ""
    private var batching = false, remoteAllowed = false, accepting = true
    private var delivered: [(end: CMTime, text: String, onset: Observation?)] = []
    private var dictationWindow: (@Sendable (Double) -> Place?)?
    private var trackingID: UInt64 = 0
    private struct Sight {
        let id: UInt64
        let window: Observation?
    }
    private struct Span {
        let start: CMTime
        var end: CMTime
        let window: Observation?
    }
    private var spans: [Span] = []
    private var observing: Observation?
    private var previousLevel: Float = 0
    private var lookups: [ContinuousClock.Instant] = []
    private var inFlight = 0
    private var chosen = false
    private var appleWindow: Observation?
    private var atStart: Observation?
    private struct Utterance: Sendable { let samples: [Float], window: Observation?, end: CMTime, language: Tongue }
    private static let batchStep = CMTime(value: 1, timescale: 1)
    private var answering = false, answerKey = false
    private var serverQueue: [Utterance] = []
    private var serverTask: Task<Void, Never>?
    private let serverBuffer = ServerSpeechBuffer(tailPadSeconds: 0.25)
    private var _voiceProcessing = false
    /// Enables macOS voice processing (echo cancellation) on future call sessions when no wake sieve is active.
    public var voiceProcessing: Bool { get { lock.withLock { _voiceProcessing } } set { lock.withLock { _voiceProcessing = newValue } } }
    public var muted: Bool {
        get { lock.withLock { _muted } }
        set {
            lock.withLock {
                guard _muted != newValue else { return }
                let before = combinedHintsLocked()
                _muted = newValue
                if newValue {
                    answerKey = false; preRoll.removeAll()
                    if batching { invalidateBatch(keepingNoiseFloor: true) }
                    else { forgetWindowLocked() }
                }
                refreshVocabularyLocked(from: before)
            }
            if newValue { levels.rest() }
        }
    }
    private var transcribingLocked: Bool { serverTask != nil || serverBuffer.hasSpeech }
    public var transcribing: Bool { lock.withLock { transcribingLocked } }

    /// A live wake call may already have a correction on its way to the main actor.
    private var pendingSpeechLocked: Bool {
        !_muted && (pending?.text.isEmpty == false || transcribingLocked || (clearingVocabulary != nil && !preRoll.isEmpty))
    }
    public var pendingSpeech: Bool { lock.withLock { pendingSpeechLocked } }

    /// With a sieve these ears only wait for the phrase: the model gets sound while somebody speaks, and nothing in between.
    private let sieve: WakeSieve?

    typealias Recognize = @Sendable ([Float], SpeechServerConfig, String) async throws -> String
    typealias RecognizeWithLanguage = @Sendable ([Float], SpeechServerConfig, String, Tongue) async throws -> String
    typealias Local = @Sendable ([Float]) async throws -> String
    private let recognizeWithLanguage: RecognizeWithLanguage
    private let localOverride: Local?

    public convenience init(sieve: WakeSieve? = nil) {
        self.init(sieve: sieve, recognizeWithLanguage: { try await SpeechServer.transcribe(samples: $0, config: $1, apiKey: $2, language: $3) })
    }

    convenience init(sieve: WakeSieve? = nil, recognize: @escaping Recognize, local: Local? = nil) {
        self.init(sieve: sieve, recognizeWithLanguage: { samples, config, key, _ in try await recognize(samples, config, key) }, local: local)
    }

    init(sieve: WakeSieve? = nil, recognizeWithLanguage: @escaping RecognizeWithLanguage, local: Local? = nil) {
        self.sieve = sieve
        self.recognizeWithLanguage = recognizeWithLanguage
        self.localOverride = local
    }

    private func local(_ utterance: Utterance) async throws -> String {
        if let localOverride { return try await localOverride(utterance.samples) }
        let context = localContext(capturedWhileDictating: utterance.window != nil)
        return try await Self.recognizeOnMac(utterance.samples, tongue: context.language, hints: context.hints)
    }

    // A queued command can reach local fallback after dictation starts.
    func localContext(capturedWhileDictating: Bool) -> (language: Tongue, hints: [String]) {
        lock.withLock { (sessionTongue, capturedWhileDictating ? personalHintsLocked() : []) }
    }

    private var _tongue = Tongue.en, sessionTongue = Tongue.en
    /// Counts from the next time the microphone opens.
    public var tongue: Tongue {
        get { lock.withLock { _tongue } }
        set {
            lock.withLock {
                guard _tongue != newValue else { return }
                let before = combinedHintsLocked()
                _tongue = newValue
                refreshVocabularyLocked(from: before)
            }
        }
    }

    /// Nothing if macOS cannot hear that language here. Never another language instead.
    public static func locale(_ t: Tongue = .en) async -> Locale? {
        if let cached = readyLock.withLock({ readyLocales[t] }) { return cached }
        let usual = Locale(identifier: t.region)
        let mine = Locale.current.language.languageCode?.identifier == t.rawValue ? Locale.current : usual
        for want in [mine, usual] {
            if let l = await SpeechTranscriber.supportedLocale(equivalentTo: want), t.fits(l.identifier) { return l }
        }
        return nil
    }

    /// App startup must not prompt for the mic or start downloading a language.
    public static func warmInstalled(_ tongue: Tongue) async {
        guard AVCaptureDevice.authorizationStatus(for: .audio) == .authorized,
              SpeechTranscriber.isAvailable, let l = await locale(tongue) else { return }
        let t = SpeechTranscriber(locale: l, transcriptionOptions: [], reportingOptions: [], attributeOptions: [])
        guard await AssetInventory.status(forModules: [t]) == .installed else { return }
        readyLock.withLock { readyLocales[tongue] = l }
    }

    /// Makes sure the speech model is on this Mac. macOS downloads it once.
    public static func prepare(_ tongue: Tongue = .en) async throws {
        try Task.checkCancellation()
        if readyLock.withLock({ readyLocales[tongue] != nil }) { return }
        guard SpeechTranscriber.isAvailable else { throw Down("This Mac cannot turn speech into text by itself. You can still type.") }
        let l = try await prepareModel(tongue, locale: await locale(tongue)) { language in
            let t = SpeechTranscriber(locale: language, transcriptionOptions: [], reportingOptions: [], attributeOptions: [])
            let request = try await AssetInventory.assetInstallationRequest(supporting: [t])
            if let request {
                try Task.checkCancellation()
                try await request.downloadAndInstall()
            }
        }
        readyLock.withLock { readyLocales[tongue] = l }
    }

    /// Talk has not opened the microphone yet. Only a successful install can populate the locale cache.
    static func prepareModel(_ tongue: Tongue, locale: Locale?, install: (Locale) async throws -> Void) async throws -> Locale {
        try Task.checkCancellation()
        guard let locale else { throw Down("macOS cannot turn spoken \(tongue.english) into text on this Mac. You can still type, or choose another language in Settings.") }
        do {
            try await install(locale)
        } catch {
            if Task.isCancelled || SpeechServer.isCancellation(error) || (error as? CocoaError)?.code == .userCancelled {
                throw CancellationError()
            }
            throw Down("macOS couldn't prepare the \(tongue.english) speech model. Check your internet connection and start Talk again. You can still type.")
        }
        try Task.checkCancellation()
        return locale
    }

    private func listen(for sid: UInt64) async throws -> AVAudioFormat {
        guard let tongue = lock.withLock({ sid == sessionID && !failed ? sessionTongue : nil }) else { throw CancellationError() }
        try await Self.prepare(tongue)
        guard current(sid), !Task.isCancelled else { throw CancellationError() }
        guard let l = await Self.locale(tongue) else { throw Down("\(tongue.english) speech is not available on this Mac.") }
        let t = SpeechTranscriber(locale: l, transcriptionOptions: [], reportingOptions: [.volatileResults, .fastResults], attributeOptions: [])
        let a = SpeechAnalyzer(modules: [t], options: .init(priority: sieve == nil ? .userInitiated : .utility, modelRetention: .processLifetime))
        guard let f = await SpeechAnalyzer.bestAvailableAudioFormat(compatibleWith: [t]) else { throw Down("The speech model did not load.") }
        guard let initial = lock.withLock({ sid == sessionID && !failed ? combinedHintsLocked() : nil }) else { throw CancellationError() }
        try? await a.setContext(Self.context(initial))
        do {
            try await a.prepareToAnalyze(in: f)
        } catch {
            await a.cancelAndFinishNow()
            throw error
        }
        let (stream, put) = AsyncStream<AnalyzerInput>.makeStream()
        let aborted = lock.withLock { () -> Bool in
            guard sessionID == sid, !failed else { return true }
            self.stream = UUID()
            kept = []; seen = []; from = .zero; hard = .zero; clock = .zero; told = .zero; telling = Telling(); partial = false
            return false
        }
        if aborted {
            put.finish()
            await a.cancelAndFinishNow()
            throw CancellationError()
        }
        let readTask = Task { [weak self] in
            do {
                for try await r in t.results {
                    guard !Task.isCancelled else { return }
                    self?.got(String(r.text.characters), r.range, r.isFinal, session: sid)
                }
            } catch is CancellationError {} catch {
                if !Task.isCancelled { self?.failed("I stopped hearing you. Try again.", during: sid) }
            }
        }
        do {
            try await a.start(inputSequence: stream)
        } catch {
            put.finish()
            readTask.cancel()
            await a.cancelAndFinishNow()
            throw error
        }
        guard install(f, put, session: sid, analyzer: a, reader: readTask, initial: initial) else {
            put.finish(); readTask.cancel()
            await a.cancelAndFinishNow()
            throw CancellationError()
        }
        return f
    }

    // A tap either queued its own copy or uses the live stream. Never
    // let it overtake an earlier buffer during the hand-off.
    private func install(_ f: AVAudioFormat, _ put: AsyncStream<AnalyzerInput>.Continuation, session sid: UInt64,
                         analyzer a: SpeechAnalyzer?, reader readTask: Task<Void, Never>?, initial: [String] = []) -> Bool {
        converting.withLock {
            guard let batch = lock.withLock({ () -> [(audio: AVAudioPCMBuffer, age: Int, sight: Sight?)]? in
                guard sessionID == sid, !failed else { return nil }
                let queued = preRoll
                preRoll.removeAll()
                analyzer = a; feed = put; reader = readTask; format = f; warming = false
                if let a {
                    attachHintsLocked(initial: initial) { names in try await a.setContext(Self.context(names)) }
                }
                return queued
            }) else { return false }
            for sample in batch {
                guard current(sid) else { break }
                deliver(sample.audio, format: f, to: put, session: sid, age: sample.age, owned: true, sight: sample.sight)
            }
            return true
        }
    }

    // With the lock held, before keeping this final result. Previously
    // finalized text belongs to the same sentence, never to a new Stop.
    private func point(for range: CMTimeRange) -> CapturePoint? {
        guard kept.isEmpty, range.start.isNumeric, range.end.isNumeric, range.end > range.start else { return nil }
        return CapturePoint(stream: stream, time: range.start)
    }

    func got(_ raw: String, _ range: CMTimeRange, _ final: Bool, session: UInt64? = nil) {
        let new: (String, Int)? = lock.withLock {
            if let session, session != sessionID || failed || _muted { return nil }
            // Don't apply ordinary transcription tolerance to an answer.
            // Even a partial must begin at or after the current question's cut.
            if answering {
                guard range.start.isNumeric, range.start >= from else {
                    // Apple can move the start of a revision back over the cut.
                    // Never submit the old hypothesis in place of that revision.
                    // Unrelated audio ending before this answer is harmless.
                    if pending != nil, !range.end.isNumeric || range.end > (kept.first?.start ?? seen.last?.start ?? from) {
                        pending = nil; kept.removeAll(); partial = false; telling = Telling()
                    }
                    return nil
                }
            } else if range.start < hard - CMTime(value: 1, timescale: 40) { return nil }
            guard let text = left(raw, range.start, range.end, final) else { return nil }
            partial = !final
            told = max(told, range.end)
            let piece = Piece(raw: raw, text: text, start: range.start, end: range.end)
            seen.append(piece); if seen.count > 400 { seen.removeFirst(200) }
            let onset = point(for: range)
            let now = assembled(adding: piece)
            if final, !kept.isEmpty || !Words.clean(text).isEmpty { kept.append(piece) }
            guard let words = telling.hear(now) else { return nil }
            if words.isEmpty {
                // A withdrawn hypothesis owns no future words. Audio for its
                // replacement may already have reached the analyzer.
                chosen = false
                appleWindow = nil
                observing = nil
                previousLevel = 0
            } else if !batching, !answering, dictationWindow != nil, !chosen {
                chosen = true
                appleWindow = windowLocked(for: range)
            }
            if final && chosen { spans.removeAll(); observing = nil }
            pending = Receipt(words, cuts, told, final: final, start: range.start, previous: pending, standalone: onset)
            return (words, cuts)
        }
        if let (all, age) = new { heard(all, age) }
    }

    /// Apple can omit the leading space on a fresh utterance. Only infer a
    /// break across a pause between Latin letters. Preserve contiguous pieces,
    /// punctuation and scripts that don't normally separate words with spaces.
    private func assembled(adding next: Piece? = nil) -> String {
        func latin(_ c: Character?) -> Bool {
            guard let c, c.isLetter, let first = c.unicodeScalars.first else { return false }
            return first.value <= 0x024F || (0x1E00...0x1EFF).contains(first.value)
        }
        var result = "", previous: Piece?
        func append(_ p: Piece) {
            if let last = previous, (p.start - last.end).seconds >= 0.25,
               latin(last.text.last), latin(p.text.first) { result += " " }
            result += p.text
            previous = p
        }
        for piece in kept { append(piece) }
        if let next { append(next) }
        return result.flat
    }

    /// What of this piece was not dealt with yet. It may have begun before that, so that old words are in it.
    private func left(_ raw: String, _ start: CMTime, _ end: CMTime, _ final: Bool) -> String? {
        Self.rest(raw, start.seconds, end.seconds, from: from.seconds, final: final, old: seen.last { $0.end <= from + CMTime(value: 1, timescale: 40) && abs(($0.start - start).seconds) < 0.3 }?.raw)
    }
    /// `old`: how the same piece read when it was dealt with. "Next song" that is heard once more, a little longer, is not a second command.
    static func rest(_ text: String, _ start: Double, _ end: Double, from: Double, final: Bool, old: String?) -> String? {
        let slack = 0.025
        if end <= from + slack { return nil }
        if from - start <= slack { return text }
        guard final else { return nil }                     // what is still open will be cut in two
        if let old {
            let a = Words.clean(old), all = text.split(whereSeparator: \.isWhitespace).map(String.init)
            var had: [String] = [], i = 0
            while i < all.count, had.count < a.count || Words.clean(all[i]).isEmpty { had += Words.clean(all[i]); i += 1 }          // "… Undo." is one word in two pieces
            if !a.isEmpty, had == a { return i < all.count ? " " + all[i...].joined(separator: " ") : nil }
        }
        return from - start > end - from ? nil : text
    }

    /// Up to where the words told so far go.
    public var place: CMTime { lock.withLock { told } }
    /// Consume exactly the words that settled. A correction already waiting for
    /// the main actor must survive the old callback, including its audio.
    public func accept(_ receipt: Receipt) -> Bool {
        cut(receipt.place, question: false, tell: true, expecting: receipt) != nil
    }
    /// A released dictation can have one last revision waiting for the main
    /// actor. Choose the text and its audio boundary in the same critical section.
    public func finish(_ receipt: Receipt) -> String? {
        consume(receipt, finishing: true)?.text
    }

    /// The recognizer can revise the last words during release. Keep their
    /// identity, finality and destination together across the handoff.
    public struct Phrase: Sendable {
        public let receipt: Receipt
        public let target: Observation?
        /// The next valid receipt age, captured under the same lock as the
        /// cut. Apple advances it on consume. A server positional cut does not.
        let nextAge: Int
        public var text: String { receipt.text }
        public var isFinal: Bool { receipt.isFinal }
    }

    /// Consume the words and the matching destination together. Only a
    /// stopped non-approval stream can hand back a later revision at End.
    public func consume(_ receipt: Receipt, finishing: Bool = false) -> Phrase? {
        cut(receipt.place, question: false, tell: true, expecting: receipt, finishing: finishing)?.taken
    }

    /// An interim "yes" can still become "yes, cancel that". Only the final
    /// transcript that owns the last audio can authorize, even at key-up.
    /// Stop and refusals can use the ordinary receipt path.
    public func consumeApproval(_ receipt: Receipt) -> Phrase? {
        cut(receipt.place, question: false, tell: true, expecting: receipt, finalOnly: true, approving: true)?.taken
    }

    /// A pause can settle an append, never a retraction. Keep the audio and
    /// original window until Apple delivers the revision, even for identical text.
    public func consumeDictation(_ receipt: Receipt, tongue: Tongue, unchanged: TimeInterval,
                                 previous: Dictation.Sheet? = nil, many: Bool = true, writing: Bool = false,
                                 finishing: Bool = false) -> Phrase? {
        // At End the reader has drained. A later revision may substitute for
        // this receipt only if the replacement itself is final.
        if finishing {
            return cut(receipt.place, question: false, tell: true, expecting: receipt, finishing: true, finalOnly: true)?.taken
        }
        // consume checks identity under lock. A different revision must make
        // its own decision even when it covers exactly the same audio.
        guard !receipt.isFinal, receipt.edits(tongue, previous: previous, many: many, writing: writing) else {
            return consume(receipt)
        }
        // The recognizer can lag soft speech. Forcing a boundary at the
        // provisional end would turn a prefix into a deletion command.
        if unchanged > 10 {
            lock.withLock {
                guard pending === receipt, !_muted, accepting, !failed else { return }
                failLocked("I couldn't finish hearing that. Please try again.", during: sessionID)
            }
        }
        return nil
    }

    /// What was heard so far has been dealt with. From here on, only what comes next counts. With a `place`, only up to there: what was said after it stays, and is told again.
    /// `question`: nothing that began before now may count.
    /// Gives what is left. `tell`: also through `heard`.
    @discardableResult public func cut(_ place: CMTime? = nil, question: Bool = false, tell: Bool = true) -> String {
        cut(place, question: question, tell: tell, expecting: nil)?.rest ?? ""
    }
    private func cut(_ boundary: CMTime?, question: Bool, tell: Bool, expecting receipt: Receipt?, finishing: Bool = false, finalOnly: Bool = false, answered: Bool = false, approving: Bool = false) -> (rest: String, taken: Phrase?)? {
        var taken: (receipt: Receipt, target: Observation?)?
        guard let (a, at, more, age) = lock.withLock({ () -> (SpeechAnalyzer?, CMTime, String, Int)? in
            var place = boundary
            if let receipt {
                guard let current = pending, current.age == cuts, receipt.age == cuts, !_muted, !current.text.isEmpty else { return nil }
                // A correction never stands in for an approval. During a live
                // call the replacement must also wait for its own quiet interval.
                guard current === receipt || (finishing && !accepting && !answering) else { return nil }
                guard !finalOnly || current.isFinal else { return nil }
                if approving {
                    guard answering, pendingRestarts == 0, !transcribingLocked else { return nil }
                    // The batch clock advances at voiced onset. After draining,
                    // a gap means even a short discarded tail interrupted "yes".
                    if batching, clock != current.place {
                        pending = nil; delivered.removeAll()
                        return nil
                    }
                }
                place = current.place
                // A held key can combine several server utterances. There
                // is no single proven field for an edit spanning them.
                let target = batching ? (delivered.count == 1 ? delivered.first?.onset : nil) : appleWindow
                taken = (current, target)
            }
            if batching, let place, !question {
                // A quick job owns only what it heard when it began. Keep the next
                // utterance whether it is buffered, queued, in flight or already back.
                delivered.removeAll { $0.end <= place }
                let rest = delivered.map(\.text).joined(separator: " ")
                pending = serverReceipt(rest)
                return (nil, .zero, rest, cuts)
            }
            // What was told may end a little after the sound that was counted.
            let now = max(clock, told); from = max(from, min(place ?? now, now)); preRoll.removeAll(); invalidateBatch(keepingNoiseFloor: true)
            kept = place == nil ? [] : kept.compactMap { p in left(p.raw, p.start, p.end, true).map { Piece(raw: p.raw, text: $0, start: p.start, end: p.end) } }
            if let i = seen.lastIndex(where: { $0.end <= from }), i > 0 { seen.removeFirst(i) }
            if question || answered {
                let before = combinedHintsLocked()
                hard = from; answering = question; answerKey = false
                refreshVocabularyLocked(from: before)
            }
            let rest = telling.cut(assembled())
            pending = rest.isEmpty ? nil : Receipt(rest, cuts, told, final: true)   // kept only contains final pieces
            return (analyzer, min(from, clock), rest, cuts)
        }) else { return nil }
        if tell, !more.isEmpty { heard(more, age) }
        if let a, at > .zero { Task { try? await a.finalize(through: at) } }
        return (more, taken.map { Phrase(receipt: $0.receipt, target: $0.target, nextAge: age) })
    }

    /// Only the owner of the question can resume remote recognition. Ordinary
    /// cuts (for example after speaking the prompt) must keep the answer local.
    public func answered() {
        // A button can win while an Apple result is still waiting for the
        // main actor. Don't carry that answer into the next command.
        _ = cut(nil, question: false, tell: false, expecting: nil, answered: true)
    }

    /// Finish any buffer already converting before borrowing an idle call.
    /// An ordinary cut can keep a revised tail. A hold owns only new speech.
    public func beginHold(checking: Bool = false) -> Bool {
        let boundary = converting.withLock {
            lock.withLock { () -> (SpeechAnalyzer?, CMTime)? in
                guard live, accepting, !failed, pendingRestarts == 0, !_muted, !answering, !answerKey, !pendingSpeechLocked else { return nil }
                separateInputLocked()
                // No samples can reach either recognizer during the target check.
                if checking { borrowed = sessionID; accepting = false }
                return (analyzer, clock)
            }
        }
        guard let (a, at) = boundary else { return false }
        if let a, at > .zero { Task { try? await a.finalize(through: at) } }
        return true
    }

    /// Separate audio at a hold or an input discontinuity without changing answer mode.
    private func separateInputLocked() {
        hard = max(clock, told); from = hard; partial = false
        invalidateBatch()
        kept.removeAll(); seen.removeAll(); preRoll.removeAll(); telling = Telling()
    }

    /// Closing admission does not cancel a tap that has already entered.
    /// Only a held press that borrowed a live, idle call may resume it.
    private var borrowed: UInt64?
    public func finishCapture(continuingCall: Bool = false) {
        lock.withLock {
            borrowed = continuingCall && live && accepting && !answering ? sessionID : nil
            accepting = false; answerKey = false
            if borrowed != nil, pendingRestarts > 0 { failLocked(Self.lostMic, during: sessionID) }
        }
    }

    @discardableResult public func resumeCall() -> Bool {
        lock.withLock {
            guard borrowed == sessionID, live, !failed, !_muted, !answering else { return false }
            borrowed = nil
            separateInputLocked()
            accepting = true
            return true
        }
    }

    /// Until release, an answer press might still be a tap to end the call.
    /// Track blocked presses too, so tapping while the prompt speaks still works.
    public enum AnswerPress: Equatable {
        case listening, blocked
        public enum Release: Equatable { case hangUp, submit, ignore }

        public func release(after duration: TimeInterval) -> Release {
            if duration <= 0.4 { return .hangUp }
            return self == .listening ? .submit : .ignore
        }
    }

    /// A wake-initiated call also ends after the answer, but it keeps
    /// listening. Only push-to-talk needs a second hold.
    public var needsAnswerHold: Bool { lock.withLock { !accepting } }

    public func pressForAnswer(when ready: Bool) -> AnswerPress {
        ready && holdForAnswer() ? .listening : .blocked
    }

    /// A second, deliberate key press can answer the current question only.
    /// This never reopens the ordinary command or server upload path.
    public func holdForAnswer() -> Bool {
        lock.withLock {
            guard answering, !accepting, !answerKey, !_muted, !failed else { return false }
            answerKey = true
            _ = restartInputLocked(sessionID)
            return true
        }
    }

    /// For observations only. Production consumers use consume to pair
    /// the target with the exact revision accepted under the lock.
    public var speechWindow: Observation? { lock.withLock { appleWindow } }

    private func forgetWindowLocked() {
        trackingID &+= 1
        appleWindow = nil; chosen = false
        spans.removeAll(); observing = nil; previousLevel = 0
    }

    // Only Apple can decide which sound was speech. Keep short observations
    // at capture time, including soft sound below the pause meter's threshold.
    // Ignore digital silence and refresh after a gap or a sharp level change.
    private func observeLocked(_ level: Float, id: UInt64) -> Sight? {
        guard id == trackingID, !chosen || partial, let window = dictationWindow else { return nil }
        defer { previousLevel = level }
        guard level > 0 else { observing = nil; return Sight(id: id, window: nil) }
        let now = ContinuousClock.now
        let edge = previousLevel > level * 4 || level > previousLevel * 4
        if !edge, let observing, let last = lookups.last, last.duration(to: now) < .milliseconds(250) {
            return Sight(id: id, window: observing)
        }
        // Bound both the rate and outstanding AX reads, even if an app hangs.
        // A missed observation leaves a gap. Never extend an old target over it.
        lookups.removeAll { $0.duration(to: now) >= .seconds(1) }
        guard lookups.count < 6, inFlight < 2 else { observing = nil; return nil }
        lookups.append(now); inFlight += 1
        let start = ProcessInfo.processInfo.systemUptime
        observing = Observation(place: Task.detached(priority: .userInitiated) { [weak self] () -> Place? in
            defer { if let self { self.lock.withLock { self.inFlight -= 1 } } }
            guard now.duration(to: .now) < .milliseconds(100) else { return nil }
            return window(start)
        })
        return Sight(id: id, window: observing)
    }

    // Match the analyzer's actual converted frames, not tap sample counts or
    // callback time. Skip only contiguous digital silence inside this result.
    private func windowLocked(for range: CMTimeRange) -> Observation? {
        var onset = range.start
        for span in spans where span.end > onset {
            guard span.start <= onset, onset < range.end else { return nil }
            if let window = span.window { return window }
            onset = span.end
        }
        return nil
    }

    /// A server utterance carries its own lookup, independent of Apple's stream.
    public func trackDictation(_ window: (@Sendable () -> Int?)?) {
        guard let window else { return trackField(nil) }
        trackField { _ in window().map { ($0, nil) } }
    }

    public func trackField(_ window: (@Sendable (Double) -> Place?)?) {
        lock.withLock {
            let before = combinedHintsLocked()
            forgetWindowLocked()
            dictationWindow = window
            refreshVocabularyLocked(from: before)
        }
    }

    /// A recognizer can stop responding. Do not turn an unfinished fragment
    /// into a command or keep the key held forever waiting for its last word.
    static func bounded(_ limit: Duration, operation: @escaping @Sendable () async -> Bool) async -> Bool {
        let (answers, result) = AsyncStream<Bool>.makeStream()
        let work = Task { result.yield(await operation()); result.finish() }
        let deadline = Task {
            do { try await Task.sleep(for: limit) } catch { return }
            result.yield(false); result.finish()
        }
        defer { work.cancel(); deadline.cancel(); result.finish() }
        for await value in answers { return value }
        return false
    }

    @discardableResult public func flush(endStream: Bool = false) async -> Bool {
        let (sid, server) = lock.withLock { (sessionID, batching) }
        let done = await Self.bounded(.seconds(server ? 30 : 10)) { [weak self] in
            guard let self else { return false }
            return await self.drain(sid, endStream: endStream)
        }
        if !done { failed("I couldn't finish hearing that. Please try again.", during: sid) }
        return done && current(sid)
    }

    private func drain(_ sid: UInt64, endStream: Bool) async -> Bool {
        let warm = lock.withLock { sessionID == sid ? warmTask : nil }
        await warm?.value
        while let clearing = lock.withLock({ sessionID == sid && !failed && clearingVocabulary != nil ? hintUpdate : nil }) {
            await clearing.value
        }
        guard !Task.isCancelled, current(sid) else { return false }
        // Finish admission before taking this barrier. A conversion that
        // began just before key-up gets to publish its last buffer first.
        let (task, a, p, r, f, at, closing, replacing) = converting.withLock {
            lock.withLock { () -> (Task<Void, Never>?, SpeechAnalyzer?, AsyncStream<AnalyzerInput>.Continuation?, Task<Void, Never>?, AVAudioFormat?, CMTime, Bool, Bool) in
                guard sessionID == sid, !failed else { return (nil, nil, nil, nil, nil, .zero, false, false) }
                if batching {
                    if !_muted, let tail = serverBuffer.flush() { enqueue(tail) }
                    if !_muted { atStart = nil }
                    return (serverTask, nil, nil, nil, nil, .zero, false, false)
                }
                // A borrowed dictation ends its own Apple stream too. Silence
                // and finalize(through:) do not mean the reader has delivered
                // all revisions. Keep the tap closed until we have a new feed.
                let replace = !endStream && borrowed == sid && live && !answering && clock > .zero && reader != nil
                let close = (endStream || replace) && !accepting && !answerKey
                let cont = feed
                if close { feed = nil }
                return (nil, analyzer, cont, close ? reader : nil, format, clock, close, replace)
            }
        }
        await task?.value
        guard !Task.isCancelled, current(sid) else { return false }
        do {
            if closing {
                p?.finish()
                if at > .zero, let r {
                    try await a?.finalizeAndFinishThroughEndOfInput()
                    await r.value
                    guard !Task.isCancelled, !r.isCancelled, lock.withLock({
                        sessionID == sid && !failed && !_muted && !accepting && !answerKey
                            && (!replacing || borrowed == sid) && (!partial || pending == nil)
                    }) else { return false }
                    // listen resets the stream clock but leaves the last receipt
                    // available for finish(_:) to claim exactly once.
                    if replacing, a != nil { _ = try await listen(for: sid) }
                }
            } else if let a, let p, let f, at > .zero {
                // On a continuing call push the last sound through the
                // recognizer without closing the stream or recording more.
                let chunk: AVAudioFrameCount = 1024
                for _ in 0..<max(1, Int(f.sampleRate * 0.6 / Double(chunk))) {
                    guard let silence = AVAudioPCMBuffer(pcmFormat: f, frameCapacity: chunk) else { return false }
                    silence.frameLength = chunk
                    for channel in UnsafeMutableAudioBufferListPointer(silence.mutableAudioBufferList) {
                        if let data = channel.mData { memset(data, 0, Int(channel.mDataByteSize)) }
                    }
                    let sent = lock.withLock {
                        guard sid == sessionID, !failed, !accepting, !answerKey else { return false }
                        clock = clock + CMTime(value: CMTimeValue(chunk), timescale: CMTimeScale(f.sampleRate))
                        p.yield(AnalyzerInput(buffer: silence))
                        return true
                    }
                    if !sent { return false }
                }
                try await a.finalize(through: at)
            }
        } catch { return false }
        return current(sid) && !Task.isCancelled
    }

    /// App names can also turn up in the installed-app list. Rows assembled
    /// from editable cells can contain field values rather than labels.
    public static func localHints(routines: [String], rows: [Row], apps: [String], closed: Closed) -> [String] {
        let labels = rows.filter { !$0.kind.holdsText && $0.kind != .text && !$0.nameParts.contains { $0.field != nil } }
            .map { $0.label.flat }.filter { (3...40).contains($0.count) && $0.split(separator: " ").count <= 4 }
        var seen = Set<String>(), names = [String]()
        for name in routines + Array(labels.prefix(80)) + apps where seen.insert(name.lowercased()).inserted {
            guard closed.cover(app: name, bundle: "", title: "", url: name, browser: false) == nil else { continue }
            names.append(name)
            if names.count == 160 { break }
        }
        return names
    }

    /// Reserve the read before leaving the main actor. An old window may answer
    /// after a new one, even after another microphone session has started.
    public func requestHints() -> (@Sendable ([String]) -> Void)? {
        lock.withLock {
            guard live, !failed, !_muted, !batching, sieve == nil else { return nil }
            let request = UUID()
            hintRequest = request
            return { [weak self] names in
                guard let self else { return }
                self.lock.withLock {
                    guard self.hintRequest == request, !self.failed, !self._muted, !Task.isCancelled else { return }
                    self.hintRequest = nil
                    self.hints = names
                    self.applyHintsLocked()
                }
            }
        }
    }

    /// Opt-in dictation vocabulary. Only words for the selected language reach
    /// on-device recognition, and never on a wake-phrase listener.
    @discardableResult public func setVocabulary(_ next: DictationVocabulary) -> Task<Void, Never>? {
        lock.withLock {
            guard sieve == nil, vocabulary != next else { return hintUpdate }
            let before = combinedHintsLocked()
            vocabulary = next
            refreshVocabularyLocked(from: before)
            return hintUpdate
        }
    }

    private static func mergeHints(_ primary: [String], _ extra: [String]) -> [String] {
        guard !extra.isEmpty else { return primary }
        var seen = Set(primary.map { $0.lowercased() }), out = primary
        for word in extra where seen.insert(word.lowercased()).inserted {
            out.append(word)
        }
        return out
    }

    private func personalHintsLocked() -> [String] {
        guard sieve == nil, live, !_muted, !answering, dictationWindow != nil, _tongue == sessionTongue else { return [] }
        return vocabulary.hints(for: sessionTongue)
    }

    private func combinedHintsLocked() -> [String] {
        Self.mergeHints(hints, personalHintsLocked())
    }

    private func refreshVocabularyLocked(from before: [String]) {
        guard live, !failed, !batching, sieve == nil else { return }
        let after = combinedHintsLocked()
        guard before != after else { return }
        let removing = !Set(before).isSubset(of: Set(after))
        applyHintsLocked(mandatory: removing, bufferAudio: removing)
    }

    /// Keep the call open, but retire the old window and any lookup still
    /// reading it. Restore the built-in words after an in-flight setContext.
    @discardableResult public func revokeHints() -> Task<Void, Never>? {
        lock.withLock {
            guard sieve == nil else { return nil }
            hintRequest = nil
            if !hints.isEmpty {
                hints = []
                applyHintsLocked(mandatory: true)
            }
            return hintUpdate
        }
    }

    /// A screen read can finish between setContext and installing the analyzer.
    private func attachHintsLocked(initial: [String], apply: @escaping @Sendable ([String]) async throws -> Void) {
        hintSink = apply
        let current = combinedHintsLocked()
        if initial != current {
            let removing = !Set(initial).isSubset(of: Set(current))
            applyHintsLocked(mandatory: removing, bufferAudio: removing)
        }
    }

    private func applyHintsLocked(mandatory: Bool = false, bufferAudio: Bool = false) {
        guard let apply = hintSink else { return }
        let previous = hintUpdate, sid = sessionID, names = combinedHintsLocked()
        let clearing = bufferAudio ? UUID() : nil
        if let clearing { clearingVocabulary = clearing }
        hintUpdate = Task { [weak self] in
            await previous?.value
            guard let self, (mandatory || !Task.isCancelled), self.lock.withLock({
                self.sessionID == sid && !self.failed && (mandatory || self.combinedHintsLocked() == names)
            }) else { return }
            do {
                try await apply(names)
                if let clearing { self.resumeAfterClear(clearing, session: sid) }
            } catch {
                // Adding names is optional. Clearing them is mandatory, even
                // with a newer read already queued behind this one.
                if mandatory {
                    self.failed("I couldn't clear the previous speech hints. Please start a new call.", during: sid)
                }
            }
        }
    }

    // Keep the beginning of a command or answer while Apple removes the
    // previous dictation context. Only the latest clear can release it.
    private func resumeAfterClear(_ clearing: UUID, session sid: UInt64) {
        lock.withLock {
            guard sessionID == sid, clearingVocabulary == clearing else { return }
            clearingVocabulary = nil
            // During warmup install() owns the unconverted pre-roll. Once
            // installed, deliver() queues only converted, owned buffers.
            guard !warming else { return }
            defer { preRoll.removeAll() }
            guard !failed, !_muted, let feed else { return }
            for sample in preRoll where sample.age == cuts {
                sendLocked(sample.audio, to: feed, sight: sample.sight)
            }
        }
    }

    private static func context(_ names: [String]) -> AnalysisContext {
        let c = AnalysisContext()
        c.contextualStrings[.general] = ["Terp", "TerpPilot", "Safari", "Finder", "Xcode", "Excalidraw", "GitHub", "YouTube", "Codex", "Claude"] + names
        return c
    }

    /// Caller owns converting. Always check the generation again after a
    /// conversion, since a mute, question or replacement call can race it.
    private func deliver(_ b: AVAudioPCMBuffer, format f: AVAudioFormat, to put: AsyncStream<AnalyzerInput>.Continuation,
                         session sid: UInt64, age: Int, owned: Bool, sight: Sight?) {
        let out: AVAudioPCMBuffer?
        if b.format != f { out = fit(b, f) }
        else { out = owned ? b : WakeSieve.own(b) }
        guard let out else {
            failed("I couldn't read the microphone. Try again.", during: sid)
            return
        }
        guard out.frameLength > 0 else { return }
        lock.withLock {
            guard sid == sessionID, !failed, !_muted, age == cuts else { return }
            if clearingVocabulary != nil {
                guard preRoll.count < 300 else {
                    return failLocked("Speech took too long to update. Please try again.", during: sid)
                }
                preRoll.append((out, age, sight))
                return
            }
            sendLocked(out, to: put, sight: sight)
        }
    }

    private func sendLocked(_ out: AVAudioPCMBuffer, to put: AsyncStream<AnalyzerInput>.Continuation, sight: Sight?) {
        let start = clock
        clock = clock + CMTime(value: CMTimeValue(out.frameLength), timescale: CMTimeScale(out.format.sampleRate))
        if let sight, sight.id == trackingID, !chosen || partial {
            if let last = spans.last, last.end == start, last.window == sight.window {
                spans[spans.count - 1].end = clock
            } else {
                if spans.count == 96 { spans.removeFirst() }
                spans.append(Span(start: start, end: clock, window: sight.window))
            }
        }
        put.yield(AnalyzerInput(buffer: out))
    }

    private func meter(_ b: AVAudioPCMBuffer, tracking: Bool) -> Float {
        // De-interleave multi-channel interleaved buffers before computing loudness or tracking pauses.
        if b.format.isInterleaved, b.format.channelCount > 1, let mono = Self.extractMonoFloats(b) {
            return mono.withUnsafeBufferPointer { levels.take($0, rate: b.format.sampleRate, tracking: tracking) }
        }
        guard let c = b.floatChannelData else { return 0 }
        return levels.take(UnsafeBufferPointer(start: c[0], count: Int(b.frameLength)), rate: b.format.sampleRate, tracking: tracking)
    }

    private func take(_ b: AVAudioPCMBuffer, session sid: UInt64, route: UInt64? = nil) {
        let (quiet, batch, age, isWarming, appleReady, tracking) = lock.withLock {
            let stale = route.map { $0 != inputRoute } ?? false
            let track = !batching && !answering && dictationWindow != nil && (!chosen || partial)
            return (stale || sid != sessionID || failed || _muted || !(accepting || answerKey), batching, cuts, warming,
                    format.flatMap { f in feed.map { (f, $0) } }, track ? trackingID : nil)
        }
        guard !quiet else { return }
        // Measure once at admission, before pre-roll or the first transcript.
        let level = meter(b, tracking: tracking != nil)
        let sight = tracking.flatMap { id in lock.withLock { observeLocked(level, id: id) } }
        if batch {
            if let resampled = Self.resampleForServer(b, converter: &serverConverter, single: &serverSingle) {
                capture(resampled, age: age, admitted: sid)
            }
        } else if let (f, put) = appleReady {
            deliver(b, format: f, to: put, session: sid, age: age, owned: sieve != nil, sight: sight)
        } else if isWarming {
            let copy = WakeSieve.own(b)
            let overflow = lock.withLock {
                guard sessionID == sid, age == cuts, !_muted, warming, !failed else { return false }
                guard let copy, preRoll.count < 300 else { return true }
                preRoll.append((copy, age, sight))
                return false
            }
            if overflow { failed("Speech took too long to start. I couldn't keep the whole phrase. Please try again.", during: sid) }
        }
    }

    func sift(_ b: AVAudioPCMBuffer, session sid: UInt64, route: UInt64) {
        converting.withLock {
            guard let sieve else { return take(b, session: sid, route: route) }
            guard acceptsInput(session: sid, route: route) else { return }
            guard !muted else { return sieve.rest() }
            guard let mine = WakeSieve.own(b) else { return }
            let (through, over) = sieve.take(mine)
            for part in through { take(part, session: sid, route: route) }
            guard over else { return }
            let (a, at) = lock.withLock { (analyzer, clock) }
            Task { try? await a?.finalize(through: at) }
        }
    }

    /// Converts an input buffer to anti-aliased 16 kHz mono Float32 samples for speech server uploads.
    static func resampleForServer(_ b: AVAudioPCMBuffer, converter: inout AVAudioConverter?, single: inout AVAudioConverter?) -> [Float]? {
        if b.format == serverFormat { return extractMonoFloats(b) }
        // Large taps can leave AVAudioConverter holding enough output to
        // skip its next input callback. Feed bounded slices to the same
        // converter, preserving both interleaved and planar PCM layouts.
        let limit = 4096, count = Int(b.frameLength)
        guard count > limit else { return serverPacket(b, converter: &converter, single: &single) }
        guard let part = AVAudioPCMBuffer(pcmFormat: b.format, frameCapacity: AVAudioFrameCount(limit)) else { return nil }
        let bytes = Int(b.format.streamDescription.pointee.mBytesPerFrame)
        let source = UnsafeMutableAudioBufferListPointer(b.mutableAudioBufferList)
        var samples = [Float]()
        for start in stride(from: 0, to: count, by: limit) {
            let n = min(limit, count - start)
            part.frameLength = AVAudioFrameCount(n)
            let target = UnsafeMutableAudioBufferListPointer(part.mutableAudioBufferList)
            guard bytes > 0, source.count == target.count else { return nil }
            for i in source.indices {
                guard let to = target[i].mData, let from = source[i].mData,
                      (start + n) * bytes <= Int(source[i].mDataByteSize),
                      n * bytes <= Int(target[i].mDataByteSize) else { return nil }
                to.copyMemory(from: from.advanced(by: start * bytes), byteCount: n * bytes)
            }
            guard let chunk = serverPacket(part, converter: &converter, single: &single) else { return nil }
            samples += chunk
        }
        return samples
    }
    private static func serverPacket(_ b: AVAudioPCMBuffer, converter: inout AVAudioConverter?, single: inout AVAudioConverter?) -> [Float]? {
        if let converted = fitBuffer(b, to: serverFormat, converter: &converter, single: &single) {
            // A short tail may not yield a whole sample yet. It has been
            // accepted and must not also be emitted by the linear fallback.
            if converted.frameLength == 0 { return [] }
            if let ch = converted.floatChannelData?[0] {
                return Array(UnsafeBufferPointer(start: ch, count: Int(converted.frameLength)))
            }
        }
        return extractMonoFloats(b).map { SpeechServer.resampleTo16k($0, from: b.format.sampleRate) }
    }

    private static func extractMonoFloats(_ b: AVAudioPCMBuffer) -> [Float]? {
        let n = Int(b.frameLength)
        guard n > 0, let from = b.floatChannelData else { return nil }
        let step = b.format.isInterleaved ? Int(b.format.channelCount) : 1
        var out = [Float](repeating: 0, count: n)
        for i in 0..<n { out[i] = from[0][i * step] }
        return out
    }

    /// One FIFO for a whole call, including the 20-second local retry period.
    /// No live Apple stream competes with a replay of the same utterance.
    func beginBatch(session: UInt64? = nil) -> Bool {
        lock.withLock {
            if let session, session != sessionID || !accepting || failed { return false }
            invalidateBatch()
            // A live call already took its language at open. A standalone
            // batch starts here and must use one language through key-up.
            if !live { sessionTongue = _tongue }
            batching = sieve == nil && speechServer.enabled && !speechServer.address.trimmingCharacters(in: .whitespaces).isEmpty
            remoteAllowed = batching
            return batching
        }
    }

    /// Caller holds lock. A stale completion cannot touch a newer queue, cooldown or transcript.
    private func invalidateBatch(keepingNoiseFloor: Bool = false) {
        cuts += 1
        forgetWindowLocked()
        pending = nil
        serverTask?.cancel(); serverTask = nil
        delivered.removeAll(); atStart = nil; serverQueue.removeAll(); serverBuffer.reset(keepingNoiseFloor: keepingNoiseFloor)
    }

    func capture(_ samples: [Float], age: Int, admitted: UInt64? = nil) {
        lock.withLock {
            guard (admitted.map { $0 == sessionID } ?? (accepting || answerKey)), batching, !_muted, !failed, age == cuts else { return }
            // A tap packet can straddle both speech and silence. Limit each
            // RMS decision to 10 ms so a brief sound cannot fill the packet
            // or bridge the pause before a separate "stop".
            let frame = SpeechServer.sampleRate / 100
            for i in stride(from: 0, to: samples.count, by: frame) {
                guard age == cuts else { return } // enqueue overflow retired this batch
                let began = !serverBuffer.hasSpeech
                let utterance = serverBuffer.append(Array(samples[i..<min(i + frame, samples.count)]))
                if began, serverBuffer.hasSpeech || utterance != nil {
                    // Reserve the positional cut at the first voiced frame.
                    clock = max(clock, told) + Self.batchStep
                    let start = ProcessInfo.processInfo.systemUptime
                    atStart = dictationWindow.map { window in Observation(place: Task.detached { window(start) }) }
                }
                if let utterance { enqueue(utterance) }
                if !serverBuffer.hasSpeech { atStart = nil }
            }
        }
    }

    /// Caller holds lock. Publish the worker before a flush, stop or another utterance can see it.
    private func enqueue(_ samples: [Float]) {
        guard serverQueue.count < 4 else {
            invalidateBatch()
            let age = cuts
            Task { [weak self] in self?.onServerNotice("Too much speech was waiting. Please repeat the request.", age) }
            return
        }
        serverQueue.append(Utterance(samples: samples, window: atStart, end: clock, language: sessionTongue))
        atStart = nil
        guard serverTask == nil else { return }
        let age = cuts
        serverTask = Task<Void, Never> { [weak self] in
            guard let self else { return }
            await self.drainSpeechServer(age: age)
        }
    }

    private func drainSpeechServer(age: Int) async {
        while !Task.isCancelled {
            let next: (Utterance, SpeechServerConfig?, String)? = lock.withLock {
                guard cuts == age else { return nil }
                guard !serverQueue.isEmpty else { serverTask = nil; return nil }
                let remote = remoteAllowed && !answering && !serverBuffer.inCooldown()
                return (serverQueue.removeFirst(), remote ? speechServer : nil, remote ? speechServerKey : "")
            }
            guard let (utterance, config, key) = next else { return }
            let samples = utterance.samples
            do {
                let text: String
                if let config {
                    do {
                        try Task.checkCancellation()
                        text = try await recognizeWithLanguage(samples, config, key, utterance.language)
                    } catch {
                        // A cancelled server request must free its worker,
                        // without starting local transcription or a cooldown.
                        if SpeechServer.isCancellation(error) { throw error }
                        guard lock.withLock({
                            guard age == cuts, !Task.isCancelled else { return false }
                            serverBuffer.markFailed()
                            return true
                        }) else { return }
                        onServerNotice("The speech server failed. Using Apple speech recognition for now.", age)
                        try Task.checkCancellation()
                        text = try await local(utterance)
                    }
                } else {
                    try Task.checkCancellation()
                    text = try await local(utterance)
                }
                let clean = text.flat
                guard !Words.clean(clean).isEmpty else {
                    // An undecodable follow-up withdraws an earlier yes. Keep
                    // refusals and the FIFO of later, independently spoken words.
                    if let prior = latest, prior.age == age, utterance.language.verdict(Words.mend(prior.text)) == true {
                        lock.withLock {
                            guard answering, age == cuts, pending === prior else { return }
                            pending = nil; delivered.removeAll()
                        }
                    }
                    continue
                }
                await publish(clean, window: utterance.window, end: utterance.end, age: age)
            } catch {
                // A partial command must not run when its remaining words were lost.
                let failed: Int? = lock.withLock {
                    guard cuts == age, !Task.isCancelled else { return nil }
                    invalidateBatch()
                    return cuts
                }
                if let failed, !SpeechServer.isCancellation(error) { onServerNotice("Apple could not transcribe that speech. Please repeat the request.", failed) }
                return
            }
        }
    }

    /// With the lock held, including after a positional cut kept only the tail.
    private func serverReceipt(_ text: String) -> Receipt? {
        guard let first = delivered.first, let last = delivered.last else { return nil }
        return Receipt(text, cuts, told, final: true,
                       standalone: CapturePoint(stream: stream, time: last.end - Self.batchStep),
                       beginning: CapturePoint(stream: stream, time: first.end - Self.batchStep))
    }

    @MainActor private func publish(_ text: String, window: Observation?, end: CMTime, age: Int) {
        let phrase: ServerPhrase? = lock.withLock {
            guard age == cuts, !Task.isCancelled else { return nil }
            told = end
            delivered.append((told, text, window))
            let all = delivered.map(\.text).joined(separator: " ")
            pending = serverReceipt(all)
            return ServerPhrase(text: all, latest: text, window: window.map { lookup in Task { await lookup.value } }, onset: window)
        }
        guard let phrase else { return }
        if let serverHeard { serverHeard(phrase, age) }
        else { heard(phrase.text, age) }
    }

    /// A finite local transcription has its own analyzer. It never installs a microphone tap,
    /// changes the streaming reader, or reports the previous call's audio to the next one.
    private static func recognizeOnMac(_ samples: [Float], tongue: Tongue, hints: [String] = []) async throws -> String {
        try await prepare(tongue)
        try Task.checkCancellation()
        let unavailable = Down("Apple speech recognition is unavailable.")
        guard let language = await locale(tongue), !samples.isEmpty,
              let src = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: Double(SpeechServer.sampleRate), channels: 1, interleaved: false),
              let input = AVAudioPCMBuffer(pcmFormat: src, frameCapacity: AVAudioFrameCount(samples.count)),
              let channels = input.floatChannelData else { throw unavailable }
        samples.withUnsafeBufferPointer { p in
            if let base = p.baseAddress { channels[0].update(from: base, count: samples.count) }
        }
        input.frameLength = input.frameCapacity
        let t = SpeechTranscriber(locale: language, transcriptionOptions: [], reportingOptions: [], attributeOptions: [])
        let a = SpeechAnalyzer(modules: [t], options: .init(priority: .userInitiated, modelRetention: .processLifetime))
        guard let f = await SpeechAnalyzer.bestAvailableAudioFormat(compatibleWith: [t]) else { throw unavailable }
        if !hints.isEmpty { try? await a.setContext(Self.context(hints)) }
        var converter: AVAudioConverter?, single: AVAudioConverter?
        let converted: AVAudioPCMBuffer? = src == f ? input : fitBuffer(input, to: f, converter: &converter, single: &single)
        guard let out = converted, out.frameLength > 0 else { throw unavailable }
        try Task.checkCancellation()
        let (stream, put) = AsyncStream<AnalyzerInput>.makeStream()
        put.yield(AnalyzerInput(buffer: out)); put.finish()
        let results = Task<String, Error> {
            var text = ""
            for try await r in t.results where r.isFinal { text += String(r.text.characters) }
            return text
        }
        do {
            try await a.start(inputSequence: stream)
            try await a.finalizeAndFinishThroughEndOfInput()
            return try await results.value
        } catch {
            results.cancel(); await a.cancelAndFinishNow()
            throw error
        }
    }

    /// In the speech model's format. Multi-channel layouts (such as CoreAudio DiscreteInOrder aggregates) can silently convert to all-zero mono in AVAudioConverter, so extract mono first whenever targeting 1 channel.
    private func fit(_ b: AVAudioPCMBuffer, _ f: AVAudioFormat) -> AVAudioPCMBuffer? {
        Self.fitBuffer(b, to: f, converter: &converter, single: &single)
    }
    static func fitBuffer(_ b: AVAudioPCMBuffer, to f: AVAudioFormat, converter: inout AVAudioConverter?, single: inout AVAudioConverter?) -> AVAudioPCMBuffer? {
        if f.channelCount == 1, b.format.channelCount > 1, let mono = Self.firstChannel(b) {          // whole numbers instead of Float32 go the ordinary way
            if mono.format == f { return mono }
            if single?.inputFormat != mono.format { single = AVAudioConverter(from: mono.format, to: f); single?.primeMethod = .none }
            return single.flatMap { Self.convert(mono, $0, f) }
        }
        if converter?.inputFormat != b.format { converter = AVAudioConverter(from: b.format, to: f); converter?.primeMethod = .none }
        return converter.flatMap { Self.convert(b, $0, f) }
    }
    static func convert(_ b: AVAudioPCMBuffer, _ c: AVAudioConverter, _ f: AVAudioFormat) -> AVAudioPCMBuffer? {
        guard let made = AVAudioPCMBuffer(pcmFormat: f, frameCapacity: AVAudioFrameCount(Double(b.frameLength) * f.sampleRate / b.format.sampleRate) + 32) else { return nil }
        var given = false, error: NSError?
        let s = c.convert(to: made, error: &error) { _, s in if given { s.pointee = .noDataNow; return nil }; given = true; s.pointee = .haveData; return b }
        return s == .error || error != nil ? nil : made
    }
    /// Channel 0 of a buffer, as mono Float32 at the same rate.
    static func firstChannel(_ b: AVAudioPCMBuffer) -> AVAudioPCMBuffer? {
        guard let from = b.floatChannelData, let mono = AVAudioFormat(commonFormat: .pcmFormatFloat32, sampleRate: b.format.sampleRate, channels: 1, interleaved: false),
              let out = AVAudioPCMBuffer(pcmFormat: mono, frameCapacity: max(1, b.frameLength)), let to = out.floatChannelData else { return nil }
        let step = b.format.isInterleaved ? Int(b.format.channelCount) : 1
        for i in 0..<Int(b.frameLength) { to[0][i] = from[0][i * step] }
        out.frameLength = b.frameLength
        return out
    }

    // Assign the identity and enqueue the operation under the same lock.
    // A cancelled open must never become the owner of a later microphone.
    private func queueLocked<T: Sendable>(_ f: @escaping @Sendable () async -> T) -> Task<T, Never> {
        let before = line, t = Task { await before?.value; return await f() }
        line = Task { _ = await t.value }
        return t
    }

    /// `before`: other ears that have to close first.
    public func open(after before: Task<Void, Never>? = nil, hints initial: [String] = [],
                     answering question: Bool = false) -> Task<Result<Void, Error>, Never> {
        lock.withLock {
            closeLocked()
            // A wake phrase may open the microphone for an existing question.
            // Set this before a single frame can reach the speech server.
            answering = question
            hints = initial
            sessionTongue = _tongue
            let sid = sessionID
            live = true; failed = false; accepting = true
            return queueLocked {
                await before?.value
                await self.end()
                do {
                    try await self.start(sid)
                    return .success(())
                } catch {
                    self.lock.withLock { if self.sessionID == sid { self.closeLocked() } }
                    await self.end()
                    return .failure(error)
                }
            }
        }
    }

    private func closeLocked() {
        sessionID &+= 1
        hintRequest = nil; hints = []; hintSink = nil
        hintUpdate?.cancel(); hintUpdate = nil; clearingVocabulary = nil
        pendingRestarts = 0; restartInput = nil
        live = false; borrowed = nil; accepting = false; answerKey = false; answering = false
        warming = false; preRoll.removeAll(); batching = false; invalidateBatch()
    }

    /// Only the automatic end of a wake call waits for speech. Check and
    /// invalidate under one lock so a new receipt cannot slip between them.
    public func closeWakeIfIdle() -> Task<Void, Never>? {
        lock.withLock {
            guard !pendingSpeechLocked else { return nil }
            closeLocked()
            return queueLocked { await self.end() }
        }
    }
    @discardableResult public func close() -> Task<Void, Never> {
        lock.withLock {
            closeLocked()
            return queueLocked { await self.end() }
        }
    }
    public func stop() async { await close().value }

    private func start(_ sid: UInt64) async throws {
        guard listening(sid) else { throw CancellationError() }
        if AVCaptureDevice.authorizationStatus(for: .audio) != .authorized {
            guard await AVCaptureDevice.requestAccess(for: .audio) else { throw Down("Allow the microphone in System Settings, Privacy & Security, then try again.") }
        }
        guard listening(sid) else { throw CancellationError() }
        let batch = beginBatch(session: sid)
        if !batch {
            // Install language assets before opening the microphone. A wake
            // listener must also have a working analyzer before receiving audio.
            try await Self.prepare(tongue)
            guard listening(sid) else { throw CancellationError() }
            if sieve != nil { _ = try await listen(for: sid) }
        }
        guard lock.withLock({
            guard sessionID == sid, accepting, !failed else { return false }
            warming = !batch && sieve == nil
            return true
        }) else { throw CancellationError() }
        let e = AVAudioEngine()
        engine = e
        try tap(e, session: sid, route: lock.withLock { inputRoute })
        watch = NotificationCenter.default.addObserver(forName: .AVAudioEngineConfigurationChange, object: e, queue: nil) { [weak self] _ in
            self?.again(e, session: sid)
        }
        if !batch && sieve == nil {
            lock.withLock {
                guard sessionID == sid, !failed else { return }
                warmTask = Task { [weak self] in
                    guard let self else { return }
                    do { _ = try await self.listen(for: sid) }
                    catch {
                        guard self.current(sid) else { return }
                        let language = self.tongue
                        Self.readyLock.withLock { Self.readyLocales[language] = nil }
                        self.failed((error as? Down)?.description ?? "I stopped hearing you. Try again.", during: sid)
                    }
                }
            }
        }
    }
    private static let lostMic = "The microphone went away. Press the key to try again."

    /// A borrowed call cannot reopen a stale tap. Decide under the same lock
    /// as resumeCall, including the interval before a queued restart runs.
    @discardableResult
    func inputChanged(session sid: UInt64, restart: @escaping @Sendable (UInt64) async -> Void) -> Task<Void, Never>? {
        lock.withLock {
            guard sessionID == sid, live, !failed else { return nil }
            if borrowed == sid {
                failLocked(Self.lostMic, during: sid)
                return nil
            }
            // A lost tap is not a quiet pause after "yes". Retire both the
            // receipt and any callbacks for audio admitted on the old route.
            if answering, accepting || answerKey { separateInputLocked() }
            restartInput = restart
            return restartInputLocked(sid)
        }
    }

    // A change between key-up and a question invalidates the old tap now,
    // but only a deliberate answer hold can start its replacement.
    private func restartInputLocked(_ sid: UInt64) -> Task<Void, Never>? {
        guard let restart = restartInput else { return nil }
        inputRoute &+= 1
        let route = inputRoute
        guard accepting || answerKey else { return nil }
        pendingRestarts += 1
        return queueLocked {
            if self.acceptsInput(session: sid, route: route) { await restart(route) }
            self.lock.withLock {
                guard self.sessionID == sid else { return }
                self.pendingRestarts -= 1
                if self.inputRoute == route, self.accepting || self.answerKey { self.restartInput = nil }
            }
        }
    }

    func acceptsInput(session sid: UInt64, route: UInt64) -> Bool {
        lock.withLock { sessionID == sid && inputRoute == route && live && !failed && (accepting || answerKey) }
    }

    private func again(_ e: AVAudioEngine, session sid: UInt64) {
        inputChanged(session: sid) { [weak self, weak e] route in
            guard let self, let e, self.engine === e else { return }
            // Do not miss the start of a short answer after a deferred change.
            let first = self.lock.withLock { self.answerKey ? 0.0 : 0.1 }
            for wait in [first, 0.4, 1.0] {
                if wait > 0 { try? await Task.sleep(for: .seconds(wait)) }
                guard self.acceptsInput(session: sid, route: route) else { return }
                e.inputNode.removeTap(onBus: 0); e.stop()
                self.converting.withLock { self.converter = nil; self.single = nil; self.serverConverter = nil; self.serverSingle = nil }
                do { try self.tap(e, session: sid, route: route); return }
                catch is CancellationError { return }
                catch { continue }
            }
            self.lock.withLock {
                guard self.inputRoute == route, self.accepting || self.answerKey else { return }
                self.failLocked(Self.lostMic, during: sid)
            }
        }
    }
    private func tap(_ e: AVAudioEngine, session sid: UInt64, route: UInt64) throws {
        let i = e.inputNode
        if sieve == nil {
            let wantVP = lock.withLock { _voiceProcessing }
            if i.isVoiceProcessingEnabled != wantVP {
                do {
                    try i.setVoiceProcessingEnabled(wantVP)
                    if wantVP {
                        i.voiceProcessingOtherAudioDuckingConfiguration = AVAudioVoiceProcessingOtherAudioDuckingConfiguration(
                            enableAdvancedDucking: false,
                            duckingLevel: .min
                        )
                    }
                } catch {
                    // Virtual or unsupported microphones may reject voice processing; fall back cleanly.
                }
            }
        }
        let f = i.outputFormat(forBus: 0)
        guard f.sampleRate > 0, f.channelCount > 0 else { throw Down("No microphone found. Plug one in, then try again.") }
        i.installTap(onBus: 0, bufferSize: sieve == nil ? 1024 : 4096, format: nil) { [weak self] b, _ in
            self?.sift(b, session: sid, route: route)
        }
        e.prepare()
        guard acceptsInput(session: sid, route: route) else { i.removeTap(onBus: 0); throw CancellationError() }
        do { try e.start() } catch { i.removeTap(onBus: 0); throw Down("The microphone could not be opened.") }
        guard acceptsInput(session: sid, route: route) else { i.removeTap(onBus: 0); e.stop(); throw CancellationError() }
    }

    /// The same path with a recording instead of the microphone, at real speed. For tests.
    public func play(_ file: URL, silence: Double = 1.5) async throws {
        let sid = lock.withLock { sessionID }
        _ = try await listen(for: sid)
        let f = try AVAudioFile(forReading: file), size: AVAudioFrameCount = 1024
        while f.framePosition < f.length {
            guard let b = AVAudioPCMBuffer(pcmFormat: f.processingFormat, frameCapacity: size) else { return }
            try f.read(into: b, frameCount: size)
            converting.withLock { take(b, session: sid) }
            try await Task.sleep(for: .seconds(Double(b.frameLength) / f.processingFormat.sampleRate))
        }
        for _ in 0..<Int(silence * f.processingFormat.sampleRate / Double(size)) {
            guard let b = AVAudioPCMBuffer(pcmFormat: f.processingFormat, frameCapacity: size) else { return }
            b.frameLength = size
            converting.withLock { take(b, session: sid) }
            try await Task.sleep(for: .seconds(Double(size) / f.processingFormat.sampleRate))
        }
    }

    private func end() async {
        if let watch { NotificationCenter.default.removeObserver(watch) }
        watch = nil
        engine?.inputNode.removeTap(onBus: 0); engine?.stop(); engine = nil
        let (a, p, r, w) = lock.withLock { () -> (SpeechAnalyzer?, AsyncStream<AnalyzerInput>.Continuation?, Task<Void, Never>?, Task<Void, Never>?) in
            // closeLocked owns answer mode. Teardown may be for an older
            // listener while a new question is already waiting for input.
            format = nil
            warming = false; preRoll = []
            batching = false; invalidateBatch()
            let x = (analyzer, feed, reader, warmTask)
            analyzer = nil; feed = nil; reader = nil; warmTask = nil; kept = []; seen = []
            return x
        }
        w?.cancel()
        p?.finish()
        r?.cancel()
        await a?.cancelAndFinishNow()
        converting.withLock { converter = nil; single = nil; serverConverter = nil; serverSingle = nil }
        levels.rest()
    }
}
