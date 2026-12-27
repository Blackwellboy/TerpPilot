import Foundation

/// A ChatGPT sign-in permits a voice test. Only the current test can
/// confirm live voice, including when setup returns to the same provider.
@MainActor public struct LiveReadiness {
    private var planner: String?
    private var closeProbe: (@MainActor () -> Void)?
    public private(set) var request: DoctorMac.AccountCheck?
    public private(set) var status: Doctor.Sign?
    public private(set) var probe: UUID?
    public private(set) var passed: Bool?

    public init() {}

    public func ready(for planner: String) -> Bool {
        self.planner == planner && passed == true
    }

    public mutating func reset() {
        let close = closeProbe
        self = Self()
        close?()
    }

    public mutating func check(for planner: String, signIn: Bool = false) {
        reset()
        self.planner = planner
        request = .init(.chatgpt, signIn: signIn)
    }

    public mutating func receive(_ status: Doctor.Sign, from request: DoctorMac.AccountCheck) {
        guard self.request == request, self.status == nil else { return }
        self.status = status
    }

    public mutating func beginProbe(for planner: String, close: @escaping @MainActor () -> Void) -> UUID? {
        guard self.planner == planner, status == .yes, probe == nil else { return nil }
        passed = nil
        probe = UUID()
        closeProbe = close
        return probe
    }

    public mutating func finish(_ attempt: UUID, connected: Bool) {
        guard probe == attempt else { return }
        let close = closeProbe
        closeProbe = nil
        probe = nil
        passed = connected
        close?()
    }
}
