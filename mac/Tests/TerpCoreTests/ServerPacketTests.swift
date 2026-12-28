import AVFoundation
import Testing
@testable import TerpCore

@Suite struct ServerPacketTests {
    /// Keep marked samples around each boundary. A matching duration alone
    /// cannot catch an input skipped and replaced by the previous tail.
    @Test(arguments: [AVAudioCommonFormat.pcmFormatFloat32, .pcmFormatInt16, .pcmFormatInt32])
    func oversizedTapPreservesItsTail(_ type: AVAudioCommonFormat) throws {
        for rate in [44_100, 48_000] {
            for (channels, packed) in [(1, false), (2, false), (2, true)] {
                let f = try #require(AVAudioFormat(commonFormat: type, sampleRate: Double(rate),
                                                   channels: AVAudioChannelCount(channels), interleaved: packed))
                let frames = 32_768
                func read(_ sizes: [Int]) throws -> [Float] {
                    var converter: AVAudioConverter?, single: AVAudioConverter?
                    var offset = 0, index = 0, result = [Float]()
                    while offset < frames {
                        let n = min(sizes[index % sizes.count], frames - offset)
                        let b = try #require(AVAudioPCMBuffer(pcmFormat: f, frameCapacity: AVAudioFrameCount(n)))
                        b.frameLength = AVAudioFrameCount(n)
                        for ch in 0..<channels {
                            let plane = packed ? 0 : ch
                            let floats = b.floatChannelData?[plane]
                            let shorts = b.int16ChannelData?[plane]
                            let longs = b.int32ChannelData?[plane]
                            for j in 0..<n {
                                let at = packed ? j * channels + ch : j
                                let sample = ch == 0 ? Float(((offset + j) * 177) % 401 - 200) / 256 : 0.125
                                floats?[at] = sample
                                shorts?[at] = Int16(sample * 32_768)
                                longs?[at] = Int32(sample * 2_147_483_648)
                            }
                        }
                        result += try #require(Ears.resampleForServer(b, converter: &converter, single: &single))
                        offset += n
                        index += 1
                    }
                    return result
                }
                let reference = try read([4096])
                #expect(abs(reference.count - frames * 16_000 / rate) <= 1)
                #expect(reference.contains { abs($0) > 0.01 })
                for sizes in [[4097], [4098], [8193], [4800, 64], [1, 4096], [rate / 10]] {
                    let tap = try read(sizes)
                    #expect(tap.count == reference.count)
                    let largest = zip(tap, reference).reduce(Float.zero) { max($0, abs($1.0 - $1.1)) }
                    #expect(largest < 0.0001)
                }
            }
        }
    }
}
