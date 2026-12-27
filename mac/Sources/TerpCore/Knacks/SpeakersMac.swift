import AppKit
import AudioToolbox
import CoreAudio

/// The sound devices of this Mac. Nothing is recorded or played here, and no permission is needed.
enum SpeakersMac {
    static let rig = SoundRig(
        list: { (mic: Bool) throws -> [SoundDevice] in try list(mic) },
        use: { (uid: String, mic: Bool) throws -> Void in try use(uid, mic) },
        level: { (uid: String) -> Int? in level(uid) },
        setLevel: { (uid: String, to: Int) -> Bool in setLevel(uid, to) })

    private static let system = AudioObjectID(kAudioObjectSystemObject)
    private static func address(_ s: AudioObjectPropertySelector, _ scope: AudioObjectPropertyScope = kAudioObjectPropertyScopeGlobal) -> AudioObjectPropertyAddress {
        AudioObjectPropertyAddress(mSelector: s, mScope: scope, mElement: kAudioObjectPropertyElementMain)
    }
    private static func side(_ mic: Bool) -> AudioObjectPropertyScope { mic ? kAudioDevicePropertyScopeInput : kAudioDevicePropertyScopeOutput }
    private static func chosen(_ mic: Bool) -> AudioObjectPropertySelector { mic ? kAudioHardwarePropertyDefaultInputDevice : kAudioHardwarePropertyDefaultOutputDevice }

    private static func number(_ of: AudioObjectID, _ a: AudioObjectPropertyAddress) -> UInt32? {
        var a = a, v = UInt32(0), size = UInt32(MemoryLayout<UInt32>.size)
        return AudioObjectGetPropertyData(of, &a, 0, nil, &size, &v) == noErr ? v : nil
    }
    private static func text(_ of: AudioObjectID, _ s: AudioObjectPropertySelector) -> String? {
        var a = address(s), v: Unmanaged<CFString>? = nil, size = UInt32(MemoryLayout<Unmanaged<CFString>?>.size)
        guard AudioObjectGetPropertyData(of, &a, 0, nil, &size, &v) == noErr, let v else { return nil }
        return v.takeRetainedValue() as String
    }
    private static func ids() -> [AudioDeviceID]? {
        var a = address(kAudioHardwarePropertyDevices), size = UInt32(0)
        guard AudioObjectGetPropertyDataSize(system, &a, 0, nil, &size) == noErr else { return nil }
        let room = Int(size) / MemoryLayout<AudioDeviceID>.size
        guard room > 0 else { return [] }
        var out = [AudioDeviceID](repeating: 0, count: room)
        guard AudioObjectGetPropertyData(system, &a, 0, nil, &size, &out) == noErr else { return nil }
        return Array(out.prefix(Int(size) / MemoryLayout<AudioDeviceID>.size))         // one may have gone in between
    }
    private static func device(_ uid: String) -> AudioDeviceID? { (ids() ?? []).first { text($0, kAudioDevicePropertyDeviceUID) == uid } }

    private static func way(_ d: AudioDeviceID) -> SoundDevice.Way {
        let t: UInt32 = number(d, address(kAudioDevicePropertyTransportType)) ?? 0
        if t == kAudioDeviceTransportTypeBuiltIn { return .builtIn }
        if t == kAudioDeviceTransportTypeBluetooth || t == kAudioDeviceTransportTypeBluetoothLE { return .bluetooth }
        if t == kAudioDeviceTransportTypeUSB { return .usb }
        if t == kAudioDeviceTransportTypeHDMI { return .hdmi }
        if t == kAudioDeviceTransportTypeDisplayPort { return .displayPort }
        if t == kAudioDeviceTransportTypeAirPlay { return .airPlay }
        if t == kAudioDeviceTransportTypeAggregate || t == kAudioDeviceTransportTypeVirtual { return .made }
        return .other
    }

    /// What System Settings would offer: it has that side, may be chosen, and is not hidden.
    private static func list(_ mic: Bool) throws -> [SoundDevice] {
        guard let all = ids() else { throw Trouble("macOS does not tell me its sound devices") }
        let now: UInt32 = number(system, address(chosen(mic))) ?? 0
        var out: [SoundDevice] = []
        for d in all {
            var streams = address(kAudioDevicePropertyStreams, side(mic)), size = UInt32(0)
            guard AudioObjectGetPropertyDataSize(d, &streams, 0, nil, &size) == noErr, size > 0 else { continue }
            if number(d, address(kAudioDevicePropertyDeviceCanBeDefaultDevice, side(mic))) == 0 { continue }
            if number(d, address(kAudioDevicePropertyIsHidden)) == 1 { continue }
            guard let uid = text(d, kAudioDevicePropertyDeviceUID), let name = text(d, kAudioObjectPropertyName)?.flat, !name.isEmpty else { continue }
            if name.hasPrefix("CADefaultDeviceAggregate") { continue }          // an audio engine makes this one for itself
            out.append(SoundDevice(uid: uid, name: name, way: way(d), isOn: d == now))
        }
        return out
    }

    private static func use(_ uid: String, _ mic: Bool) throws {
        guard var d = device(uid) else { throw Trouble("it is not connected any more") }
        var a = address(chosen(mic))
        guard AudioObjectSetPropertyData(system, &a, 0, nil, UInt32(MemoryLayout<AudioDeviceID>.size), &d) == noErr else { throw Trouble("macOS did not let me choose that device") }
    }

    /// Only the system's input settings. No recording, device name or persistent identifier.
    static func selectedInput() -> Doctor.Input? {
        guard let d = number(system, address(chosen(true))), d != 0 else { return nil }
        let mute = number(d, address(kAudioDevicePropertyMute, side(true)))
        let input = Doctor.Input(way: way(d), muted: mute.map { $0 != 0 }, gain: gain(d))
        return number(system, address(chosen(true))) == d ? input : nil
    }
    private static func gain(_ d: AudioDeviceID) -> Float32? {
        var v = Float32(0), size = UInt32(MemoryLayout<Float32>.size), a = address(kAudioHardwareServiceDeviceProperty_VirtualMainVolume, side(true))
        guard AudioObjectGetPropertyData(d, &a, 0, nil, &size, &v) == noErr, v.isFinite else { return nil }
        return v
    }
    private static func level(_ uid: String) -> Int? {
        guard let d = device(uid), let v = gain(d) else { return nil }
        return Int((min(1, max(0, v)) * 100).rounded())
    }
    private static func setLevel(_ uid: String, _ to: Int) -> Bool {
        guard let d = device(uid) else { return false }
        var v = Float32(to) / 100, a = address(kAudioHardwareServiceDeviceProperty_VirtualMainVolume, side(true))
        return AudioObjectSetPropertyData(d, &a, 0, nil, UInt32(MemoryLayout<Float32>.size), &v) == noErr
    }
}
