import AVFoundation
import TerpCore

/// One engine per call. System voice processing cancels the speaker signal.
/// Closing a call destroys its input tap and all queued sound together.
@MainActor final class LiveMicrophone {
    let call = CodexCall()
    private let engine = AVAudioEngine()
    private let player = AVAudioPlayerNode()
    private let format = AVAudioFormat(standardFormatWithSampleRate: 24_000, channels: 1)!
    private var reader: Task<Void, Never>?
    private var tapped = false
    private var playback = LiveVoice.Playback()
    var sounding: (Bool) -> Void = { _ in }

    func connect(_ event: @escaping @MainActor @Sendable (CodexCall.Event) -> Void) {
        reader = Task { [call] in
            do { try await call.run(event) }
            catch { if !Task.isCancelled { event(.ended) } }
        }
    }

    func start() throws {
        guard AVCaptureDevice.authorizationStatus(for: .audio) == .authorized else {
            throw Down("Allow the microphone in System Settings.")
        }
        let input = engine.inputNode
        try input.setVoiceProcessingEnabled(true)
        engine.attach(player)
        engine.connect(player, to: engine.mainMixerNode, format: format)
        let source = input.outputFormat(forBus: 0)
        guard source.sampleRate > 0, source.channelCount > 0,
              let pcm = AVAudioFormat(commonFormat: .pcmFormatInt16, sampleRate: 24_000, channels: 1, interleaved: false),
              let converter = AVAudioConverter(from: source, to: pcm) else { throw Down("Check your microphone.") }
        input.installTap(onBus: 0, bufferSize: 2048, format: source) { [call] samples, _ in
            guard samples.format == source else { return call.close() }
            let capacity = Double(samples.frameLength) * 24000 / source.sampleRate + 64
            guard capacity <= 48_000, let out = AVAudioPCMBuffer(pcmFormat: pcm, frameCapacity: AVAudioFrameCount(capacity)) else { return call.close() }
            var supplied = false
            let status = converter.convert(to: out, error: nil) { _, state in
                if supplied { state.pointee = .noDataNow; return nil }
                supplied = true; state.pointee = .haveData; return samples
            }
            guard status != .error, let data = out.int16ChannelData?[0] else { return call.close() }
            call.feed(Data(bytes: data, count: Int(out.frameLength) * 2))
        }
        tapped = true
        try engine.start()
        player.play()
    }

    func say(_ text: String) -> Bool {
        guard playback.request(at: Date()) else { cancelPlayback(); return false }
        call.say(text)
        return true
    }

    @discardableResult func interruptReply() -> Bool {
        guard playback.active(at: Date()) else { return false }
        cancelPlayback()
        return true
    }

    func cancelPlayback() {
        playback.cancel()
        call.cancelSpeech()
        if player.engine != nil { player.stop() }
        sounding(false)
    }

    func play(_ data: Data, item: String?) {
        let count = data.count / 2
        if count > 24_000 * 30 - playback.queued { return call.close() }
        guard engine.isRunning, playback.enqueue(count, item: item, at: Date()) else { return }
        guard let b = AVAudioPCMBuffer(pcmFormat: format, frameCapacity: AVAudioFrameCount(count)),
              let dest = b.floatChannelData?[0] else { return call.close() }
        data.withUnsafeBytes { bytes in
            for i in 0..<count {
                dest[i] = Float(Int16(littleEndian: bytes.loadUnaligned(fromByteOffset: i * 2, as: Int16.self))) / 32768
            }
        }
        b.frameLength = AVAudioFrameCount(count)
        if playback.queued == count { sounding(true) }
        player.scheduleBuffer(b, completionCallbackType: .dataPlayedBack) { [weak self] _ in
            Task { @MainActor in
                guard let self, !self.playback.cancelled else { return }
                self.playback.played(count, item: item)
                if self.playback.queued == 0 { self.sounding(false) }
            }
        }
    }

    func close() {
        reader?.cancel(); reader = nil
        call.close()
        if tapped { engine.inputNode.removeTap(onBus: 0); tapped = false }
        cancelPlayback()
        engine.stop()
    }
}
