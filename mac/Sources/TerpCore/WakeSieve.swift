import AVFoundation
import Accelerate

/// `WakeGate` for the sound of the microphone. What it holds back is in memory only, for three seconds at most.
public final class WakeSieve: @unchecked Sendable {
    private let lock = NSLock()
    private var gate = WakeGate<AVAudioPCMBuffer>()
    public init() {}
    public var voice: Bool { lock.withLock { gate.voice } }
    public func call() { lock.withLock { gate.call() } }
    public func rest() { lock.withLock { gate.rest() } }

    /// The engine may use a buffer again as soon as its tap returns, and these are held for seconds.
    static func own(_ b: AVAudioPCMBuffer) -> AVAudioPCMBuffer? {
        guard let c = AVAudioPCMBuffer(pcmFormat: b.format, frameCapacity: max(1, b.frameLength)) else { return nil }
        c.frameLength = b.frameLength
        let from = UnsafeMutableAudioBufferListPointer(UnsafeMutablePointer(mutating: b.audioBufferList)), to = UnsafeMutableAudioBufferListPointer(c.mutableAudioBufferList)
        for i in 0..<min(from.count, to.count) {
            if let x = from[i].mData, let y = to[i].mData { memcpy(y, x, Int(min(from[i].mDataByteSize, to[i].mDataByteSize))) }
        }
        return c
    }
    func take(_ b: AVAudioPCMBuffer) -> (through: [AVAudioPCMBuffer], over: Bool) {
        let n = Int(b.frameLength)
        guard n > 0, let c = b.floatChannelData else { return ([b], false) }            // cannot be measured, so it is not held back
        var level: Float = 0
        for i in 0..<(b.format.isInterleaved ? 1 : Int(b.format.channelCount)) { level = max(level, vDSP.rootMeanSquare(UnsafeBufferPointer(start: c[i], count: n))) }
        let seconds = Double(n) / b.format.sampleRate
        return lock.withLock { gate.take(b, level: level, seconds: seconds) }
    }
}
