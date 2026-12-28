import Foundation

/// A value that several threads look at.
@propertyWrapper public final class Locked<T>: @unchecked Sendable {
    private let lock = NSLock()
    private var value: T
    public init(wrappedValue: T) { value = wrappedValue }
    public var wrappedValue: T { get { lock.withLock { value } } set { lock.withLock { value = newValue } } }
}

/// Whoever writes the steps and does the thinking. It only returns text: it has no tools and cannot act.
public protocol Brain: AnyObject {
    var name: String { get }
    /// How many characters of window fit in one question.
    var room: Int { get }
    var sees: Bool { get }
    /// One question in this conversation. `onText` gets the answer as it is being written.
    func ask(_ text: String, picture: Data?, onText: @escaping @Sendable (String) -> Void) async throws -> String
    /// Ends the answer that is being written, at once.
    func stop()
    /// Forget the conversation so far. The rules stay.
    func fresh()
    /// Get ready before the first question.
    func warm() async throws
    /// A model on the user's own machine or in their own network, which nobody else listens to.
    var near: Bool { get }
    /// Read this window already: a conversation may begin with it soon. Nothing is answered.
    func ahead(_ window: String)
    /// The window it read last in that way.
    var opening: String? { get }
    /// The conversation begins with this window, and the goal comes next. After `fresh`.
    func start(_ window: String)
    func close()
}

public extension Brain {
    func warm() async throws {}
    var near: Bool { false }
    func ahead(_ window: String) {}
    var opening: String? { nil }
    func start(_ window: String) {}
    func close() { stop() }
}

/// The model cannot be used right now, or turned the request down. The text is for the user.
public struct Down: Error, CustomStringConvertible, LocalizedError {
    public let description: String
    let unsupportedImages: Bool
    public init(_ why: String) { self.init(why, unsupportedImages: false) }
    init(_ why: String, unsupportedImages: Bool) {
        description = why
        self.unsupportedImages = unsupportedImages
    }
    public var errorDescription: String? { description }

    /// Error bodies and CLI output can contain prompts, account details and links.
    /// Only fixed service names and recovery instructions belong in History.
    enum Service: String { case codex = "ChatGPT via Codex", claude = "Claude Code", anthropic = "Anthropic", server = "The model server" }
    static func recovery(_ why: String, from service: Service, status: Int? = nil) -> Down? {
        let name = service.rawValue
        if Rule(#"context[ _-]?(?:window|length)[ _-]?exceeded|maximum context length|prompt is too long|input is too long|exceeds? the context window"#, .caseInsensitive).has(why) {
            return Down(String(localized: "\(name) couldn't fit the request in its context window. Try a shorter request or select a smaller section of text."))
        }
        if Rule(#"insufficient_quota|usage[ _-]?limit|quota exceeded|you(?:'ve| have) hit (?:your |the )?limit|out of credits|credit balance (?:is )?too low"#, .caseInsensitive).has(why) {
            return Down(String(localized: "\(name) reported a usage limit. Check usage for the selected account before trying again."))
        }
        if status == 429 || Rule(#"\b429\b|rate[ _-]?limit|too[ _-]?many[ _-]?requests"#, .caseInsensitive).has(why) {
            return Down(String(localized: "\(name) is limiting requests. Wait a moment before trying again."))
        }
        if status == 529 || status == 503 || Rule(#"overloaded_error|service unavailable|\b529\b"#, .caseInsensitive).has(why) {
            return Down(String(localized: "\(name) is temporarily unavailable. Try again later."))
        }
        if Rule(#"\b(?:ECONNREFUSED|ECONNRESET|ENOTFOUND|ETIMEDOUT)\b|connection (?:refused|timed out|reset)|network (?:error|is unreachable)|error sending request for url"#, .caseInsensitive).has(why) {
            return Down(String(localized: "\(name) reported a connection problem. Check the network, then test the connection in Settings under Brain."))
        }
        return nil
    }

    /// A rejected model needs a settings change. Never echo the provider's account details.
    static let unavailableModel = Rule(#"\b(?:unknown|invalid|unsupported|unavailable|no such) model\b|model(?:_not_found|\b[^\n]{0,150}(?:not (?:supported|available|found|allowed)|does not exist|doesn't exist|no longer available|do not have access|may not exist))|(?:no access|don't have access|do not have access) to (?:this |the )?model"#, .caseInsensitive)
}
