import AppKit
import CoreAudio

/// The few things about this Mac's health that no small program tells.
enum HealthMac {
    static func apps() -> [HealthApp] {
        var out: [HealthApp] = []
        for a in NSWorkspace.shared.runningApplications where a.activationPolicy == .regular {
            guard let path = a.bundleURL?.path else { continue }
            out.append(HealthApp(pid: Int(a.processIdentifier), name: a.localizedName ?? "", path: path))
        }
        return out
    }

    static func quit(_ app: HealthApp, stopped: () -> Bool) throws -> Bool {
        // The number may belong to somebody else by now.
        guard let a = NSRunningApplication(processIdentifier: pid_t(app.pid)), a.bundleURL?.path == app.path else { throw Trouble("\(app.name) is not open any more") }
        _ = a.terminate()
        let end = Date().addingTimeInterval(5)
        while !a.isTerminated, Date() < end {
            if stopped() { throw Halt() }
            Thread.sleep(forTimeInterval: 0.05)
        }
        return a.isTerminated
    }

    static func room() -> Double? {
        let url = URL(fileURLWithPath: "/")
        guard let v = try? url.resourceValues(forKeys: [.volumeAvailableCapacityForImportantUsageKey]), let n = v.volumeAvailableCapacityForImportantUsage, n > 0 else { return nil }
        return Double(n)
    }

    static func hot() -> Bool {
        let t = ProcessInfo.processInfo.thermalState
        return t == .serious || t == .critical
    }

    static func sounding() -> [Int]? {
        var a = AudioObjectPropertyAddress(mSelector: kAudioHardwarePropertyProcessObjectList, mScope: kAudioObjectPropertyScopeGlobal, mElement: kAudioObjectPropertyElementMain)
        var size = UInt32(0)
        let system = AudioObjectID(kAudioObjectSystemObject)
        guard AudioObjectGetPropertyDataSize(system, &a, 0, nil, &size) == noErr else { return nil }
        var all = [AudioObjectID](repeating: 0, count: Int(size) / MemoryLayout<AudioObjectID>.size)
        guard AudioObjectGetPropertyData(system, &a, 0, nil, &size, &all) == noErr else { return nil }
        let on = all.filter { number($0, kAudioProcessPropertyIsRunningOutput) == 1 }
        return on.compactMap { number($0, kAudioProcessPropertyPID).map { Int($0) } }
    }
    private static func number(_ of: AudioObjectID, _ what: AudioObjectPropertySelector) -> UInt32? {
        var a = AudioObjectPropertyAddress(mSelector: what, mScope: kAudioObjectPropertyScopeGlobal, mElement: kAudioObjectPropertyElementMain)
        var v = UInt32(0), size = UInt32(4)
        return AudioObjectGetPropertyData(of, &a, 0, nil, &size, &v) == noErr ? v : nil
    }
}
