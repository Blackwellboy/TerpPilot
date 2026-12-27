/// A ChatGPT sign-in permits a voice test. Only the current test can
/// confirm live voice, including when setup returns to the same provider.
public struct LiveReadiness {
    private var planner: String?
    public private(set) var request: DoctorMac.AccountCheck?
    public private(set) var status: Doctor.Sign?
    public private(set) var probe: CodexCall?
    public private(set) var passed: Bool?

    public init() {}

    public func ready(for planner: String) -> Bool {
        self.planner == planner && passed == true
    }

    public mutating func reset() {
        probe?.close()
        self = Self()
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

    public mutating func beginProbe(for planner: String) -> CodexCall? {
        guard self.planner == planner, status == .yes, probe == nil else { return nil }
        passed = nil
        let call = CodexCall()
        probe = call
        return call
    }

    public mutating func finish(_ call: CodexCall, connected: Bool) {
        guard probe === call else { return }
        probe = nil
        passed = connected
    }
}
