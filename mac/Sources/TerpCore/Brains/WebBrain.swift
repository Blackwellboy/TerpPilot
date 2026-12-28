import Foundation

/// A brain that is reached over HTTP: Anthropic with a key, or anything that speaks OpenAI's chat protocol, on this Mac or elsewhere.
public final class WebBrain: Brain, @unchecked Sendable {
    public enum Maker: String, Codable, Sendable { case anthropic, openai }
    public let name: String, room: Int, sees: Bool
    private let address: String
    private let lock = NSLock()
    private var talk: [[String: Any]] = [], age = 0, job: Task<String, Error>?          // behind the lock. age: which conversation this is
    private let maker: Maker, key: String, rules: String, web: Bool
    /// It writes steps, which have to come quickly. `thinks`: the user wants it to think before them all the same.
    private let steps: Bool, thinks: Bool
    public let near: Bool
    private var unsupported = Set<String>()                 // behind the lock, only after a successful retry

    public init(maker: Maker, address: String, key: String, model: String, rules: String, room: Int = 48_000, sees: Bool = true, web: Bool = false, steps: Bool = false, thinks: Bool = true) {
        near = maker == .openai && key.isEmpty && Self.isHome(address); self.steps = steps; self.thinks = thinks
        self.maker = maker; self.key = key; name = model; self.rules = rules; self.room = room; self.sees = sees; self.web = web && maker == .anthropic
        self.address = address
    }
    /// Tailscale MagicDNS names, with or without the final DNS dot.
    private static func tailnet(_ host: String) -> Bool {
        let h = host.lowercased()
        return h.hasSuffix(".ts.net") || h.hasSuffix(".ts.net.")
    }
    /// This Mac, or a machine in the same private network.
    static func isHome(_ address: String) -> Bool {
        guard let h = URL(string: address)?.host?.lowercased() else { return false }
        if !h.contains("."), !h.contains(":") || h == "::1" { return true }
        if [".local", ".lan", ".home.arpa", ".internal"].contains(where: h.hasSuffix) || tailnet(h) { return true }
        return isPrivate(h)
    }
    /// An address that only exists inside a network.
    static func isPrivate(_ ip: String) -> Bool {
        if ip.contains(":") { let a = ip.lowercased(); return a == "::1" || ["fc", "fd", "fe8", "fe9", "fea", "feb"].contains(where: a.hasPrefix) }
        let n = ip.split(separator: ".", omittingEmptySubsequences: false).map { Int($0) ?? -1 }
        guard n.count == 4, n.allSatisfy({ (0...255).contains($0) }) else { return false }
        return n[0] == 127 || n[0] == 10 || n[0] == 169 && n[1] == 254 || n[0] == 192 && n[1] == 168 || n[0] == 172 && (16...31).contains(n[1]) || n[0] == 100 && (64...127).contains(n[1])
    }
    /// The addresses a name stands for in this network. None if nobody knows it.
    static func stands(for host: String) -> [String] {
        var all: UnsafeMutablePointer<addrinfo>?, only = addrinfo(); only.ai_socktype = SOCK_STREAM
        guard getaddrinfo(host, nil, &only, &all) == 0, let first = all else { return [] }
        defer { freeaddrinfo(first) }
        return sequence(first: first, next: { $0.pointee.ai_next }).compactMap { p in
            var name = [CChar](repeating: 0, count: Int(NI_MAXHOST))
            guard getnameinfo(p.pointee.ai_addr, p.pointee.ai_addrlen, &name, socklen_t(name.count), nil, 0, NI_NUMERICHOST) == 0 else { return nil }
            return String(decoding: name.prefix { $0 != 0 }.map { UInt8(bitPattern: $0) }, as: UTF8.self)
        }
    }
    /// A name such as bigbox.local says "at home", but the network decides where it leads.
    /// A machine at home may have a public IPv6 address as well, so that one counts only when there is no other.
    static func leadsAway(_ found: [String]) -> Bool {
        let four = found.filter { !$0.contains(":") }
        return four.isEmpty ? !found.isEmpty && !found.contains(where: isPrivate) : !four.allSatisfy(isPrivate)
    }
    static func why(_ e: URLError, _ who: String, _ model: String) -> String {
        switch e.code {
        case .cannotFindHost, .dnsLookupFailed:
            if tailnet(who) {
                "This Mac can't find \(who). Open Tailscale, connect this Mac to your tailnet, and check that MagicDNS is on. Keep the HTTPS URL and your model's API path."
            } else {
                "This Mac can't find a machine called \(who). A name from your ssh settings does not count here; use its IP address."
            }
        case .appTransportSecurityRequiresSecureConnection:
            if tailnet(who) {
                "App Transport Security blocked HTTP to \(who) in TerpPilot. The Tailscale tunnel can be connected and still hit this rule. Enter the HTTPS URL from Tailscale Serve, keeping your model’s API path."
            } else {
                "App Transport Security blocked HTTP to \(who) in TerpPilot. Use the server’s HTTPS address."
            }
        case .notConnectedToInternet: isHome("https://" + who) ? String(localized: "Check the server's network connection and TerpPilot under Privacy & Security, Local Network.") : String(localized: "This Mac couldn't reach the model service. Check the internet connection.")
        case .cannotConnectToHost: who == "api.anthropic.com" ? String(localized: "This Mac couldn't reach Anthropic. Check the internet connection and try again.") : String(localized: "The connection failed. Check that the server is running and that Address and port are correct in Settings under Brain.")
        case .secureConnectionFailed, .serverCertificateUntrusted, .serverCertificateHasBadDate, .serverCertificateHasUnknownRoot, .serverCertificateNotYetValid: String(localized: "The secure connection failed. Check the server certificate and the date and time on this Mac.")
        case .timedOut: "\(model) took too long to answer."
        case .networkConnectionLost: "The connection to \(who) broke off. Ask me once more."
        default: String(localized: "This Mac couldn't connect to the model service. Check the network and the selected brain in Settings.")
        }
    }
    /// Discovery and chat may extend only the path. Never substitute another
    /// host on a DNS failure, even when the chat has no key.
    private static func keyRefusal(_ host: String) -> String {
        let reason = "I will not send your key to \(host) without https."
        return tailnet(host)
            ? reason + " Enter the HTTPS URL from Tailscale Serve, keeping your model’s API path."
            : reason
    }

    private static func server(_ address: String) throws -> URLComponents {
        guard var base = URLComponents(string: address), let scheme = base.scheme?.lowercased(),
              ["http", "https"].contains(scheme), base.host?.isEmpty == false,
              base.user == nil, base.password == nil else { throw Down("That is not a working address for a model.") }
        base.scheme = scheme
        if base.percentEncodedPath.hasSuffix("/"), !base.percentEncodedPath.hasSuffix("//") {
            base.percentEncodedPath.removeLast()
        }
        return base
    }

    /// The base that chat would use, before any discovery. A slash inside a
    /// query or a repeated separator in a custom API path must survive.
    public static func serverBase(_ address: String) throws -> String {
        guard let at = try server(address).string else { throw Down("That is not a working address for a model.") }
        return at
    }

    private static func endpoint(_ base: URLComponents, _ path: String) throws -> URL {
        var target = base
        if target.percentEncodedPath.hasSuffix("/") { target.percentEncodedPath.removeLast() }
        target.percentEncodedPath += path
        guard let url = target.url else { throw Down("That is not a working address for a model.") }
        return url
    }

    /// The models an OpenAI-style server offers, and the address that worked.
    public static func models(address: String, key: String) async throws -> (address: String, names: [String]) {
        let probe = try await probeModels(address: address, key: key)
        switch probe {
        case .listed(let address, let names): return (address, names)
        case .needsKey(let host, _): throw Down("\(host) wants a key.")
        }
    }

    /// A challenge on the second route is not evidence for the configured
    /// address. Keep that distinction for Doctor without exposing the key.
    public enum ModelProbe: Sendable {
        case listed(address: String, names: [String])
        case needsKey(host: String, viaFallback: Bool)
    }

    public static func probeModels(address: String, key: String) async throws -> ModelProbe {
        var base = try server(address)
        let mayTryV1 = base.percentEncodedPath.isEmpty && base.query == nil && base.fragment == nil
        while true {
            let url = try endpoint(base, "/models")
            guard let at = base.string, let h = url.host else { throw Down("That is not a working address for a model.") }
            var r = URLRequest(url: url, timeoutInterval: 8)
            if !key.isEmpty, url.scheme != "https", !["127.0.0.1", "localhost", "::1"].contains(h) { throw Down(Self.keyRefusal(h)) }
            if !key.isEmpty { r.setValue("Bearer " + key, forHTTPHeaderField: "Authorization") }
            do {
                let (d, a) = try await URLSession.shared.data(for: r, delegate: Stay())
                let code = (a as? HTTPURLResponse)?.statusCode ?? 0
                let names = code == 200 ? try listed(d) : nil
                if mayTryV1, base.percentEncodedPath.isEmpty, code == 404 || (code == 200 && names == nil) {
                    base.percentEncodedPath = "/v1"
                    continue
                }
                if code == 401 || code == 403 {
                    return .needsKey(host: h, viaFallback: mayTryV1 && base.percentEncodedPath == "/v1")
                }
                guard let names else { throw Down("\(h) answered, but gave no list of models (\(code)).") }
                return .listed(address: at, names: names)
            } catch let e as URLError {
                throw Down(e.code == .timedOut ? "\(h) did not answer. Is it running, and is the name right?" : why(e, h, "It"))
            }
        }
    }

    /// Keep the valid ids from a model list, including a mixed list with legacy rows that have no text id.
    private static func listed(_ data: Data) throws -> [String]? {
        guard let o = try? JSONSerialization.jsonObject(with: data) as? [String: Any] else { return nil }
        // An explicit API error is not a missing route. Don't echo its body
        // or silently try another path with the same credentials.
        if let error = o["error"], !(error is NSNull) {
            throw Down("The server reported an error instead of a list of models.")
        }
        guard let rows = o["data"] as? [Any] else { return nil }
        let names = rows.compactMap { ($0 as? [String: Any])?["id"] as? String }
            .filter { !$0.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty }
        return rows.isEmpty || !names.isEmpty ? names : nil
    }

    /// A failed request tells us nothing about this model's image support.
    /// Only a definite answer should change a previously working setting.
    public static func checkVision(_ ask: () async throws -> String) async throws -> Bool {
        let reply: String
        do { reply = try await ask() }
        catch let error as Down where error.unsupportedImages {
            try Task.checkCancellation()
            return false
        }
        try Task.checkCancellation()
        let answer = reply.trimmingCharacters(in: .whitespacesAndNewlines).lowercased()
        switch answer {
        case "red", "red.": return true
        case "text-only", "text only", "text-only.", "text only.": return false
        default: throw Down(String(localized: "The answer didn't confirm picture support."))
        }
    }

    private var host: String { URL(string: address)?.host ?? address }
    private var local: Bool { ["127.0.0.1", "localhost", "::1"].contains(host) }

    /// `most`: how many words it may write, for what nobody reads.
    func request(_ text: String, _ picture: Data?, most: Int? = nil) throws -> URLRequest {
        try prepared(text, picture, most: most).request
    }

    private struct Query {
        let request: URLRequest
        let options: Set<String>
    }

    private func prepared(_ text: String, _ picture: Data?, most: Int? = nil) throws -> Query {
        let (talk, omit) = lock.withLock { (self.talk, unsupported) }
        let url = try Self.endpoint(Self.server(address), maker == .anthropic ? "/v1/messages" : "/chat/completions")
        guard let h = url.host else { throw Down("That is not a working address for a model.") }
        // What is in the windows goes in the clear only to this Mac and to the user's own network. A key goes to no other machine at all like that.
        if url.scheme != "https" && !Self.isHome(address) { throw Down("I will not send what is in your windows to \(h) without https.") }
        if url.scheme != "https", !local, Self.leadsAway(Self.stands(for: h)) { throw Down("In this network, \(h) leads to a machine outside of it, so I will not send what is in your windows there without https.") }
        if url.scheme != "https" && !local && !key.isEmpty { throw Down(Self.keyRefusal(h)) }
        var r = URLRequest(url: url, timeoutInterval: 180)
        r.httpMethod = "POST"
        r.setValue("application/json", forHTTPHeaderField: "Content-Type")
        var content: Any = text, body: [String: Any]
        if maker == .anthropic {
            r.setValue(key, forHTTPHeaderField: "x-api-key")
            r.setValue("2023-06-01", forHTTPHeaderField: "anthropic-version")
            var parts: [[String: Any]] = [["type": "text", "text": text]]
            if let picture { parts.insert(["type": "image", "source": ["type": "base64", "media_type": "image/jpeg", "data": picture.base64EncodedString()]], at: 0) }
            content = parts
            // The rules are long and the same all day, so they are kept for an hour. What was said in this conversation is kept for the usual five minutes.
            body = ["model": name, "max_tokens": 16000, "stream": true, "output_config": ["effort": "low"], "cache_control": ["type": "ephemeral"],
                    "system": [["type": "text", "text": rules, "cache_control": ["type": "ephemeral", "ttl": "1h"]]], "messages": talk + [["role": "user", "content": content]]]
            if web { body["tools"] = [["type": "web_search_20260318", "name": "web_search", "max_uses": 2]] }
        } else {
            if !key.isEmpty { r.setValue("Bearer " + key, forHTTPHeaderField: "Authorization") }
            if let picture, sees { content = [["type": "image_url", "image_url": ["url": "data:image/jpeg;base64," + picture.base64EncodedString()]], ["type": "text", "text": text]] }
            body = ["model": name, "stream": most == nil, "messages": [["role": "system", "content": rules]] + (most == nil ? talk : []) + [["role": "user", "content": content]]]
            if let most { body["max_tokens"] = most }
            if near && steps {
                body["temperature"] = 0.3
                if most == nil { body["stream_options"] = ["include_usage": true] }          // tells whether it read all of it
            }
            if steps && !thinks {
                body["reasoning_effort"] = "none"
                if Self.isHome(address) { body["chat_template_kwargs"] = ["enable_thinking": false] }          // for vLLM and SGLang on this Mac or the home network
            }
        }
        for option in omit { body.removeValue(forKey: option) }
        r.httpBody = try JSONSerialization.data(withJSONObject: body, options: .sortedKeys)          // the same bytes for the same question
        return Query(request: r, options: Self.optionalFields.intersection(body.keys))
    }

    private static let optionalFields: Set<String> = ["reasoning_effort", "chat_template_kwargs", "temperature", "stream_options"]
    // Keep the rejection and the field together. An invalid key or image followed by
    // an echo of the request is not evidence that any of its options was rejected.
    private static let rejected = Rule(#"^(?:unsupported|unknown|unrecognized|unexpected|invalid|extra)\s+(?:(?:request |keyword )?(?:field|argument|parameter|option|value|input)s?(?: supplied)?(?: for)?[: ]+)?['"“\x60]?([a-z_][a-z_0-9.]*[a-z_0-9])['"”\x60]?(?=\.?$|:(?:\s|$)| (?:is|was|does not support|not supported|for this model|with this model)\b)"#)
    private static let unsupportedField = Rule(#"^(?:(?:parameter|field|option) )?['"“\x60]?([a-z_][a-z_0-9.]*)['"”\x60]?:? (?:is |was |are )?(?:unsupported|unknown|invalid|not supported|does not support|not allowed|not permitted|unexpected)\b"#)
    private static let modelRejection = Rule(#"(?:(?:this|the) )?model(?: ['"\x60][a-z0-9_./:-]+['"\x60])? does not support (?:the )?(?:(?:parameter|field|argument|option)[: ]+)?['"“\x60]?([a-z_][a-z_0-9.]*[a-z_0-9])['"”\x60]?\.?"#)
    private static let rejectedValue = Rule(#"(?:invalid|unsupported) value:\s*(['"])([a-z0-9_-]+)\1\.?(?:\s+supported values are:\s*(\1[a-z0-9_-]+\1(?:(?:,\s*(?:(?:and|or)\s+)?|\s+(?:and|or)\s+)\1[a-z0-9_-]+\1)*)\.?)?"#, .caseInsensitive)

    // Only this documented child maps to its parent. Never truncate arbitrary paths.
    private static func option(_ name: String) -> String? {
        if name == "enable_thinking" || name == "chat_template_kwargs.enable_thinking" { return "chat_template_kwargs" }
        return optionalFields.contains(name) ? name : nil
    }

    // Fold only the envelope keys. Leave quoted values intact and never descend
    // into echoed input. Two spellings of a key make the verdict ambiguous.
    private static func errorFields(_ object: [String: Any]) -> [String: Any]? {
        var fields = [String: Any]()
        for (key, value) in object {
            let name = key.lowercased()
            guard ["error", "detail", "code", "type", "param", "message", "loc"].contains(name) else { continue }
            guard fields[name] == nil else { return nil }
            fields[name] = value
        }
        // Null is an absent diagnosis. Check for duplicate keys first, even
        // if one spelling has a null value.
        return fields.filter { !($0.value is NSNull) }
    }

    private static func rejectedOptions(_ why: String, sent: [String: Any]) -> Set<String> {
        var message = why, parameter: String?
        if let object = try? JSONSerialization.jsonObject(with: Data(why.utf8)) as? [String: Any] {
            guard let root = errorFields(object) else { return [] }
            let parameterCodes = ["unsupported_parameter", "unsupported_value", "unknown_parameter", "invalid_value"]
            let validation = ["", "400", "422", "invalid_request_error", "invalid_request", "badrequesterror",
                              "bad_request", "bad_request_error", "validation_error", "invalid_parameter"]
            func tag(_ value: Any?) -> String {
                guard let value else { return "" }
                return (value as? String)?.lowercased() ?? (value as? NSNumber)?.stringValue ?? "<invalid>"
            }
            var error = root
            if let nested = root["error"] as? [String: Any] {
                // A nested error cannot override an outer auth failure or a second diagnosis.
                guard let fields = errorFields(nested), root["param"] == nil, root["message"] == nil,
                      root["detail"] == nil, validation.contains(tag(root["code"])),
                      validation.contains(tag(root["type"])) || tag(root["type"]) == "error" else { return [] }
                error = fields
            }
            let code = tag(error["code"]), type = tag(error["type"])
            guard [code, type].allSatisfy({ validation.contains($0) || parameterCodes.contains($0) }) else { return [] }
            if let raw = error["param"] {
                guard let name = raw as? String, let field = option(name.lowercased()) else { return [] }
                parameter = field
            }
            if let details = root["detail"] as? [Any] {
                guard root["error"] == nil, parameter == nil, let errors = details as? [[String: Any]] else { return [] }
                // Pydantic puts the offending parameter in loc, not necessarily in
                // msg. Never inspect input, which may contain the whole conversation.
                var fields = Set<String>()
                for detail in errors {
                    guard let error = errorFields(detail),
                          let loc = (error["loc"] as? [String])?.map({ $0.lowercased() }), loc.first == "body",
                          loc.count == 2 || loc == ["body", "chat_template_kwargs", "enable_thinking"],
                          let field = option(loc.dropFirst().joined(separator: ".")),
                          let type = (error["type"] as? String)?.lowercased(),
                          ["literal_error", "enum", "extra_forbidden", "value_error.const", "value_error.extra", "type_error.enum"].contains(type)
                    else { return [] }
                    fields.insert(field)
                }
                return fields
            }
            // A code and parameter may be the entire diagnosis. Keep missing
            // text absent instead of boxing an optional String in Any.
            let reasons = ["message", "detail", "error"].compactMap { error[$0] }
            guard reasons.count <= 1 else { return [] }
            if let reason = reasons.first {
                guard let text = reason as? String else { return [] }
                message = text
            } else {
                message = ""
            }
            // Some servers name only the rejected value in the message. Bind it
            // to the explicit option and this attempt's exact, case-sensitive value.
            if let match = rejectedValue.full(message), let quote = match[1], let value = match[2] {
                guard let parameter, code == "invalid_value" || code == "unsupported_value",
                      sent[parameter] as? String == value, match[3]?.contains(quote + value + quote) != true else { return [] }
                return [parameter]
            }
            if let parameter, parameterCodes.contains(code),
               message.isEmpty || message.lowercased() == code.replacingOccurrences(of: "_", with: " ") {
                return [parameter]
            }
        }
        message = message.lowercased()
        guard let name = modelRejection.full(message)?[1] ?? rejected.find(message)?[1] ?? unsupportedField.find(message)?[1],
              let field = option(name), parameter == nil || parameter == field else { return [] }
        return [field]
    }

    /// Every retry strictly reduces the remaining options, even when a server
    /// reports only one at a time. Allow a blank rejection only on the first try.
    private static func fallback(_ query: Query, _ status: Int, _ detail: String, first: Bool) throws -> Query? {
        guard status == 400 || status == 422, !query.options.isEmpty,
              let data = query.request.httpBody else { return nil }
        let why = detail.trimmingCharacters(in: .whitespacesAndNewlines)
        guard var body = try JSONSerialization.jsonObject(with: data) as? [String: Any] else { return nil }
        let remove = first && why.isEmpty ? query.options : rejectedOptions(why, sent: body)
        guard !remove.isEmpty, remove.isSubset(of: query.options) else { return nil }
        for field in remove { body.removeValue(forKey: field) }
        var copy = query.request
        copy.httpBody = try JSONSerialization.data(withJSONObject: body, options: .sortedKeys)
        return Query(request: copy, options: query.options.subtracting(remove))
    }

    private func learned(_ original: Query, _ accepted: Query) {
        if original.options != accepted.options {
            lock.withLock { unsupported.formUnion(original.options.subtracting(accepted.options)) }
        }
    }

    // MARK: before the question

    /// Some models write their thoughts first and mark only where those end. Whether this is one is known after its first answer; until then nothing in it counts before it is complete.
    enum Habit { case plain, thinks }
    @Locked private static var habits: [String: Habit] = [:]
    private func habit(_ query: Query) -> String { "\(address) \(name) \(query.options.intersection(["reasoning_effort", "chat_template_kwargs"]).sorted())" }
    /// The answer without the thoughts before it, if there are any.
    static func bare(_ all: String) -> String { all.range(of: "</think>", options: .backwards).map { String(all[$0.upperBound...]) } ?? all }

    /// Something nobody waits for. Gives what it wrote, or nothing.
    private func aside(_ text: String, _ most: Int) async -> (String, String)? {
        guard let original = try? prepared(text, nil, most: most) else { return nil }
        var query = original
        for attempt in 0...original.options.count {
            guard !Task.isCancelled, let (d, a) = try? await URLSession.shared.data(for: query.request, delegate: Stay()), let code = (a as? HTTPURLResponse)?.statusCode else { return nil }
            if code != 200 {
                guard let retry = try? Self.fallback(query, code, String(decoding: d.prefix(2000), as: UTF8.self), first: attempt == 0) else { return nil }
                query = retry
                continue
            }
            guard !Task.isCancelled, let o = try? JSONSerialization.jsonObject(with: d) as? [String: Any], let c = (o["choices"] as? [[String: Any]])?.first,
                  let answer = (c["message"] as? [String: Any])?["content"] as? String else { return nil }
            if !answer.allSatisfy(\.isWhitespace) { learned(original, query) }
            return (answer, habit(query))
        }
        return nil
    }
    private var warmed = Date.distantPast, reading: Task<Void, Never>?, read = ""          // behind the lock
    /// The model is loaded and has read its rules when the first question comes.
    public func warm() async throws {
        guard near, lock.withLock({ let old = Date().timeIntervalSince(warmed) > 120; if old { warmed = Date() }; return old }) else { return }
        guard let (answer, key) = await aside("Reply with the word ready only.", 300) else { return }
        if answer.contains("</think>") { Self.habits[key] = .thinks }
        else if !answer.contains("<think>"), answer.count < 40, answer.lowercased().contains("ready"), Self.habits[key] == nil { Self.habits[key] = .plain }
    }
    /// Servers keep what they have read. Some use it again only if the next question goes on exactly where the last one ended, so the window is a message of its own.
    public func ahead(_ window: String) {
        guard near else { return }
        lock.withLock {
            guard job == nil, window != read || reading == nil else { return }
            reading?.cancel(); read = window
            reading = Task { _ = await self.aside(window, 1); self.lock.withLock { if self.read == window { self.reading = nil } } }
        }
    }
    public var opening: String? { lock.withLock { read.isEmpty ? nil : read } }
    public func start(_ window: String) {
        lock.withLock { age += 1; read = read == window ? read : ""; talk = [["role": "user", "content": window], ["role": "assistant", "content": #"{"do":"ask","say":"What should I do?"}"#]] }
    }
    /// If it is reading just now what this conversation begins with, it is quicker to let it finish. Never for long.
    private func readOn(_ window: String?) async {
        let (r, t) = lock.withLock { let x = (reading, read); reading = nil; return x }
        guard let r else { return }
        if window != t { return r.cancel() }
        let late = Task { try await Task.sleep(for: .seconds(4)); r.cancel() }
        await withTaskCancellationHandler { await r.value } onCancel: { r.cancel() }
        late.cancel()
    }

    enum Bit: Equatable { case text(String), refused(String), failed(String), nothing }
    /// One line of the event stream, from either maker.
    static func read(_ line: String, _ maker: Maker) -> Bit { object(line).map { read($0, maker) } ?? .nothing }
    /// Some servers put an error, or all of the answer, on a line of its own without the mark.
    static func object(_ line: String) -> [String: Any]? {
        let t = line.hasPrefix("data:") ? line.dropFirst(5) : line.hasPrefix("error:") ? line.dropFirst(6) : line.hasPrefix("{") ? line[...] : ""
        return t.isEmpty ? nil : try? JSONSerialization.jsonObject(with: Data(t.utf8)) as? [String: Any]
    }
    static func read(_ o: [String: Any], _ maker: Maker) -> Bit {
        if let e = o["error"] as? [String: Any] {
            let fields = ["type", "code", "message"].compactMap { e[$0] as? String }
            return .failed(fields.isEmpty ? "unknown" : fields.joined(separator: "\n"))
        }
        if let e = o["error"] as? String { return .failed(e) }
        if maker == .anthropic {
            let d = o["delta"] as? [String: Any]
            if d?["type"] as? String == "text_delta" { return .text(d?["text"] as? String ?? "") }
            if d?["stop_reason"] as? String == "refusal" { return .refused("refusal") }
            return .nothing
        }
        guard let c = (o["choices"] as? [[String: Any]])?.first else { return .nothing }
        let d = (c["delta"] ?? c["message"]) as? [String: Any]
        if let no = d?["refusal"] as? String, !no.isEmpty { return .refused(no) }
        if c["finish_reason"] as? String == "content_filter" { return .refused("content filter") }
        return (d?["content"] as? String).map { .text($0) } ?? .nothing
    }

    /// What a server says beside the words: thoughts in a field of their own, how much it read, and why it ended.
    static func beside(_ o: [String: Any]) -> (thought: String, read: Int?, end: String?) {
        let c = (o["choices"] as? [[String: Any]])?.first, d = c?["delta"] as? [String: Any]
        return ((d?["reasoning_content"] ?? d?["reasoning"]) as? String ?? "", (o["usage"] as? [String: Any])?["prompt_tokens"] as? Int, c?["finish_reason"] as? String)
    }
    /// Small models can get stuck and say the same thing for ever. Is that what the end of this looks like?
    static func circles(_ text: String) -> Bool {
        let t = Array(text.utf8.suffix(2400))
        return (3...200).contains { n in
            let need = max(8 * n, 240)
            guard t.count >= need, (t.count - need + n..<t.count).reversed().allSatisfy({ t[$0] == t[$0 - n] }) else { return false }
            return Set(t.suffix(n).filter { $0 >= 128 || (48...57).contains($0) || (65...90).contains($0) || (97...122).contains($0) }).count > 1
        }
    }
    private static let ending = Rule(#"^[ \t]*\{"do": ?"(?:done|answer|ask|fail|look)".*\}[ \t]*$"#, .anchorsMatchLines)
    /// Up to its first ending it is a good answer: nothing runs after that.
    static func upToEnding(_ all: String) -> String? {
        guard let e = ending.find(all)?[0], let r = all.range(of: e) else { return nil }
        return String(all[..<r.upperBound])
    }
    // A local model sometimes sends the same final line over and over.
    // Only recover a complete, finite reply, never a prefix of thoughts or
    // a stream cut off mid-action. The normal plan reader still verifies it.
    static func repeatedEnding(_ text: String) -> String? {
        let lines = text.split(whereSeparator: { $0.isNewline }).map(String.init)
        guard lines.count >= 3, let last = lines.last, Step.parse(last)?.act == "done",
              let firstEnd = lines.firstIndex(where: { $0.utf8.elementsEqual(last.utf8) }),
              firstEnd > 0, firstEnd < lines.count - 1,
              lines[firstEnd...].allSatisfy({ $0.utf8.elementsEqual(last.utf8) }) else { return nil }
        for line in lines[..<firstEnd] {
            guard let step = Step.parse(line), step.act == "set", let id = step.id, id > 0,
                  step.raw["value"] is String else { return nil }
        }
        return lines[...firstEnd].joined(separator: "\n")
    }
    /// Some servers silently drop the beginning of what is too long for them, and with it every rule. No language has nine characters to a token.
    static func dropped(_ tokens: Int?, of characters: Int) -> Bool { tokens.map { $0 > 0 && $0 < characters / 9 } ?? false }
    /// HTTP failures and errors embedded in an otherwise successful stream use the same safe copy.
    static func failure(_ maker: Maker, _ why: String, status: Int? = nil) -> Down {
        let source: Down.Service = maker == .anthropic ? .anthropic : .server
        if let status, (300..<400).contains(status) { return Down(String(localized: "The server redirected the request. Check the trusted address in Settings under Brain.")) }
        if status == 401 || why.contains("authentication_error") { return Down(String(localized: "\(source.rawValue) rejected authentication. Check the key in Settings under Brain.")) }
        if maker == .openai, status == 400 || status == 422,
           let object = try? JSONSerialization.jsonObject(with: Data(why.utf8)) as? [String: Any],
           let error = object["error"] as? [String: Any], error["code"] as? String == "unsupported_image_input" {
            return Down(String(localized: "This model doesn't accept pictures."), unsupportedImages: true)
        }
        if let hint = Down.recovery(why, from: source, status: status) { return hint }
        if Down.unavailableModel.has(why) {
            return Down(maker == .anthropic ? String(localized: "Anthropic couldn't use the selected model. Check both model names in Settings under Brain.") : String(localized: "The server couldn't use the selected model. Use Find models in Settings under Brain."))
        }
        if status == 403 { return Down(String(localized: "\(source.rawValue) denied access. Check whether the key can use the selected model.")) }
        if maker == .openai, status == 404 { return Down(String(localized: "The server couldn't find the endpoint or model. Check Address and use Find models in Settings under Brain.")) }
        if let status { return Down(String(localized: "\(source.rawValue) rejected the request (HTTP \(status)). Check the configuration in Settings under Brain.")) }
        return Down(String(localized: "\(source.rawValue) reported an error while answering. Test the connection in Settings under Brain."))
    }

    /// Seconds until it is worth asking again, or nothing. Only for what goes by.
    static func again(_ code: Int, _ after: String?, near: Bool) -> Double? {
        guard [408, 429, 502, 503, 504, 529].contains(code) || code == 500 && !near else { return nil }
        let s = after.flatMap(Double.init) ?? 1
        return s <= 5 ? max(s, 0.5) : nil
    }

    private func stream(_ original: Query) async throws -> (URLSession.AsyncBytes, Query) {
        var query = original
        while true {
            try Task.checkCancellation()
            var (bytes, answer) = try await Self.reach(query.request)
            if let h = answer as? HTTPURLResponse, let wait = Self.again(h.statusCode, h.value(forHTTPHeaderField: "retry-after"), near: near) {
                try await Task.sleep(for: .seconds(wait)); (bytes, answer) = try await Self.reach(query.request)
            }
            let code = (answer as? HTTPURLResponse)?.statusCode ?? 0
            if code == 200 { return (bytes, query) }
            var why = ""
            for try await l in bytes.lines { why += l; if why.count > 2000 { break } }
            guard let retry = try Self.fallback(query, code, why, first: query.options == original.options) else {
                throw Self.failure(maker, why, status: code)
            }
            query = retry
        }
    }

    public func ask(_ text: String, picture: Data?, onText: @escaping @Sendable (String) -> Void) async throws -> String {
        let original = try prepared(text, picture), maker = maker, who = host, model = name
        let (mine, first, sent) = lock.withLock { (age, talk.first?["content"] as? String, rules.count + text.count + talk.reduce(0) { $0 + (($1["content"] as? String)?.count ?? 0) }) }
        let job = Task { () throws -> String in
            var all = "", hidden = Hidden(), wrote = "", looked = 0, tokens: Int?, end: String?, closed = false
            let from = Date()
            await readOn(first)
            try Task.checkCancellation()
            do {
                let (bytes, query) = try await stream(original)
                let habit = self.habit(query)
                // A keyed planner never inherits trust from a warm-up or an earlier plain answer.
                // Some servers put only a closing tag after a tentative step.
                let planner = maker == .openai && steps
                let unmarked = near && Self.habits[habit] == .plain
                let plain = planner && unmarked
                var held = (planner || near) && !unmarked
                let stuck = Down("\(model) got stuck repeating itself. Ask me once more. If it happens often, use a larger model.")
                var repeating: Int?, tail: Task<Void, Never>?, signaled = false, clean = true
                defer { tail?.cancel() }
                var delivered = 0
                func give(_ t: String) {
                    all += t
                    if planner && t.contains("{") { held = true }
                    if !held { onText(t); delivered = all.utf8.count }
                }
                for try await l in Whole(bytes: bytes) {
                    if l.hasPrefix("data:"), l.dropFirst(5).trimmingCharacters(in: .whitespaces) == "[DONE]" { signaled = true; break }          // not every server hangs up then
                    guard let o = Self.object(l) else {
                        if l.hasPrefix("data:") || l.hasPrefix("error:") || l.hasPrefix("{") { clean = false }
                        continue
                    }
                    if maker == .anthropic { if o["type"] as? String == "message_stop" { closed = true } }
                    else { let b = Self.beside(o); wrote += b.thought; tokens = b.read ?? tokens; end = b.end ?? end }
                    let bit = Self.read(o, maker)
                    if case .text(let t) = bit { wrote += t }
                    if near {
                        let count = wrote.utf8.count
                        if let limit = repeating {
                            if count > limit { throw stuck }
                        } else if count - looked > 300 {
                            looked = count
                            if Self.circles(wrote) {
                                guard plain, delivered == 0, count <= 32_768, wrote.contains("\"done\"") else { throw stuck }
                                // Allow a short tail to carry the end signal or
                                // expose a late refusal or reasoning marker.
                                repeating = count + 2048
                                let request = bytes.task
                                tail = Task {
                                    do { try await Task.sleep(for: .seconds(3)) } catch { return }
                                    request.cancel()
                                }
                            }
                        }
                        if Date().timeIntervalSince(from) > 300 { throw Down("\(model) took too long to answer.") }
                    }
                    switch bit {
                    case .text(let t): let shown = hidden.add(t); if !shown.isEmpty { give(shown) }
                    case .refused: throw Down("\(model) turned that one down.")
                    case .failed(let why): throw Self.failure(maker, why)
                    case .nothing: break
                    }
                }
                if maker == .anthropic, !closed { throw URLError(.networkConnectionLost) }          // half an answer is none
                if query.options.contains("stream_options"), Self.dropped(tokens, of: sent) { throw Down("\(model) only read a part of what I sent. Give it a longer context, 32,000 tokens or more.") }
                let rest = hidden.rest(); if !rest.isEmpty { give(rest) }
                var answer = near || planner ? Self.bare(all) : all
                if repeating != nil {
                    guard clean, end == "stop" || (end == nil && signaled),
                          wrote.utf8.elementsEqual(all.utf8), answer.utf8.elementsEqual(all.utf8),
                          let plan = Self.repeatedEnding(answer) else { throw stuck }
                    answer = plan
                }
                if answer.allSatisfy(\.isWhitespace) { throw Down("\(model) gave no answer" + (end == "length" ? " before it ran out of room." : ".")) }
                try Task.checkCancellation()
                learned(original, query)
                if near {
                    if all.contains("</think>") { Self.habits[habit] = .thinks }
                    else if Self.habits[habit] == nil { Self.habits[habit] = .plain }
                }
                if held { onText(answer == all ? String(decoding: all.utf8.dropFirst(delivered), as: UTF8.self) : answer) }
                return answer
            } catch let e as URLError where e.code != .cancelled {
                throw Down(Self.why(e, who, model))
            }
        }
        lock.withLock { self.job = job }
        defer { lock.withLock { if self.job == job { self.job = nil } } }          // a newer question may be on its way
        let all = try await withTaskCancellationHandler { try await job.value } onCancel: { job.cancel() }
        lock.withLock { if age == mine { talk += [["role": "user", "content": text], ["role": "assistant", "content": all.isEmpty ? "(nothing)" : all]] } }
        return all
    }
    /// A line kept open since the last question may be dead by now, which shows only when it is used. Nothing has come back then, so it is asked once more.
    private static func reach(_ r: URLRequest) async throws -> (URLSession.AsyncBytes, URLResponse) {
        do { return try await URLSession.shared.bytes(for: r, delegate: Stay()) }
        catch let e as URLError where e.code == .networkConnectionLost { return try await URLSession.shared.bytes(for: r, delegate: Stay()) }
    }
    /// A question, and the key with it, goes to the address that was entered and nowhere else.
    final class Stay: NSObject, URLSessionTaskDelegate {
        func urlSession(_ s: URLSession, task: URLSessionTask, willPerformHTTPRedirection r: HTTPURLResponse, newRequest n: URLRequest) async -> URLRequest? { nil }
    }
    public func stop() { lock.withLock { job }?.cancel() }
    public func fresh() { lock.withLock { talk = []; age += 1 } }
    public func close() { stop(); lock.withLock { reading }?.cancel() }
}

/// Lines that end only where the protocol ends them. `lines` also cuts at characters like U+2028, which may stand in the middle of an answer.
struct Whole<S: AsyncSequence>: AsyncSequence where S.Element == UInt8 {
    typealias Element = String
    let bytes: S
    struct Iterator: AsyncIteratorProtocol {
        var from: S.AsyncIterator
        mutating func next() async throws -> String? {
            var line: [UInt8] = []
            while let b = try await from.next() {
                if b == 10 { return String(decoding: line.last == 13 ? line.dropLast() : line[...], as: UTF8.self) }
                line.append(b)
            }
            return line.isEmpty ? nil : String(decoding: line, as: UTF8.self)
        }
    }
    func makeAsyncIterator() -> Iterator { Iterator(from: bytes.makeAsyncIterator()) }
}

/// Some local models write their thoughts between <think> marks. Those are not the answer.
struct Hidden {
    private var inside = false, held = ""
    /// Nothing more is coming: what looked like the start of a mark was just text.
    mutating func rest() -> String { defer { held = "" }; return inside ? "" : held }
    mutating func add(_ t: String) -> String {
        held += t
        var out = ""
        while true {
            let mark = inside ? "</think>" : "<think>"
            if let r = held.range(of: mark) {
                if !inside { out += held[..<r.lowerBound] }
                held = String(held[r.upperBound...]); inside.toggle()
                continue
            }
            let keep = (1..<mark.count).reversed().first { held.hasSuffix(String(mark.prefix($0))) } ?? 0      // the mark may be cut in two
            if !inside { out += held.dropLast(keep) }
            held = String(held.suffix(keep))
            return out
        }
    }
}
