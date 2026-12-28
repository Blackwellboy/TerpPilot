import Foundation
import Network
import Testing
@testable import TerpCore

private let stubModels = #"{"object":"list","data":[{"id":"local-model-a"},{"id":"local-model-b"}]}"#

/// A local HTTP stub for model discovery. It records each request and answers from the test's closure.
private final class ModelServer: @unchecked Sendable {
    struct Request: Sendable {
        let method: String, path: String, authorization: String?
    }
    struct Response: Sendable {
        let status: Int, type: String, body: String, location: String?
        init(_ status: Int, _ body: String, type: String = "application/json", location: String? = nil) {
            self.status = status; self.type = type; self.body = body; self.location = location
        }
    }

    private let listener: NWListener, lock = NSLock()
    private var recorded: [Request] = []
    private let answer: @Sendable (Request) -> Response
    var requests: [Request] { lock.withLock { recorded } }

    init(_ answer: @escaping @Sendable (Request) -> Response) {
        let parameters = NWParameters.tcp
        parameters.requiredInterfaceType = .loopback
        listener = try! NWListener(using: parameters, on: .any)
        self.answer = answer
    }

    func start() async -> String {
        listener.newConnectionHandler = { [self] connection in
            connection.start(queue: .global())
            read(connection, Data())
        }
        await withCheckedContinuation { ready in
            listener.stateUpdateHandler = { if case .ready = $0 { ready.resume() } }
            listener.start(queue: .global())
        }
        return "http://127.0.0.1:\(listener.port!.rawValue)"
    }

    func stop() { listener.cancel() }

    private func read(_ connection: NWConnection, _ already: Data) {
        connection.receive(minimumIncompleteLength: 1, maximumLength: 1 << 20) { [self] data, _, complete, error in
            let all = already + (data ?? Data())
            if let end = all.range(of: Data("\r\n\r\n".utf8)) {
                let lines = String(decoding: all[..<end.lowerBound], as: UTF8.self).split(separator: "\r\n")
                let length = lines.first { $0.lowercased().hasPrefix("content-length:") }
                    .flatMap { Int($0.dropFirst("content-length:".count).trimmingCharacters(in: .whitespaces)) } ?? 0
                if all.count - end.upperBound < length {
                    if !complete, error == nil { read(connection, all) }
                    return
                }
                let first = lines.first?.split(separator: " ") ?? []
                let request = Request(
                    method: first.first.map(String.init) ?? "",
                    path: first.dropFirst().first.map(String.init) ?? "",
                    authorization: lines.first { $0.lowercased().hasPrefix("authorization:") }
                        .map { $0.dropFirst("authorization:".count).trimmingCharacters(in: .whitespaces) }
                )
                lock.withLock { recorded.append(request) }
                return reply(connection, answer(request))
            }
            if !complete, error == nil { read(connection, all) }
        }
    }

    private func reply(_ connection: NWConnection, _ response: Response) {
        let body = Data(response.body.utf8)
        let redirect = response.location.map { "Location: \($0)\r\n" } ?? ""
        let head = "HTTP/1.1 \(response.status) Stub\r\nContent-Type: \(response.type)\r\n\(redirect)Content-Length: \(body.count)\r\nConnection: close\r\n\r\n"
        connection.send(content: Data(head.utf8) + body, completion: .contentProcessed { _ in
            connection.send(content: nil, contentContext: .finalMessage, isComplete: true, completion: .contentProcessed { _ in connection.cancel() })
        })
    }
}

@Suite struct ModelDiscovery {
    @Test(arguments: [#"{"error":{"message":"private fixture"}}"#,
                      #"{"error":{"message":"private fixture"},"data":[{"id":"m"}]}"#])
    func aModelErrorDoesNotSelectTheFallbackOrEchoDetails(_ body: String) async throws {
        let server = ModelServer { .init(200, $0.path == "/models" ? body : stubModels) }
        let address = await server.start()
        defer { server.stop() }
        do {
            _ = try await WebBrain.models(address: address, key: "")
            Issue.record("Accepted an explicit server error")
        } catch let error as Down {
            #expect(!error.description.contains("private fixture"))
        }
        #expect(server.requests.map(\.path) == ["/models"])
    }

    @Test func onlyDefiniteImageResultsChangeTheSetting() async throws {
        let yes = try await WebBrain.checkVision { " Red.\n" }
        let no = try await WebBrain.checkVision { "text-only" }
        #expect(yes && !no)
        let unsupported = WebBrain.failure(.openai, #"{"error":{"code":"unsupported_image_input"}}"#, status: 400)
        let accepts = try await WebBrain.checkVision { throw unsupported }
        #expect(!accepts)
        for reply in ["not red", "credentials required", "Blue", ""] {
            await #expect(throws: Down.self) { try await WebBrain.checkVision { reply } }
        }
        for code in [307, 400, 401, 403, 422, 503] {
            let failure = WebBrain.failure(.openai, "bad picture", status: code)
            await #expect(throws: Down.self) { try await WebBrain.checkVision { throw failure } }
        }
    }

    @Test func aNullErrorStillAllowsAValidList() async throws {
        let server = ModelServer { _ in .init(200, #"{"error":null,"data":[{"id":"m"}]}"#) }
        let address = await server.start()
        defer { server.stop() }
        let found = try await WebBrain.models(address: address, key: "")
        #expect(found.address == address && found.names == ["m"])
    }

    @Test func pathlessAddressFindsModelsUnderV1() async throws {
        let server = ModelServer { request in
            switch request.path {
            case "/models": .init(404, #"{"error":"not found"}"#)
            case "/v1/models": .init(200, stubModels)
            default: .init(404, #"{"error":"unexpected route"}"#)
            }
        }
        let address = await server.start()
        defer { server.stop() }
        let found = try await WebBrain.models(address: address, key: "")
        #expect(found.address == address + "/v1")
        #expect(found.names == ["local-model-a", "local-model-b"])
        #expect(server.requests.map(\.path) == ["/models", "/v1/models"])
    }

    @Test func trailingSlashOnPathlessAddressIsFine() async throws {
        let server = ModelServer { request in
            request.path == "/v1/models" ? .init(200, stubModels) : .init(404, "not found", type: "text/plain")
        }
        let address = await server.start()
        defer { server.stop() }
        let found = try await WebBrain.models(address: address + "/", key: "")
        #expect(found.address == address + "/v1")
        #expect(found.names == ["local-model-a", "local-model-b"])
        #expect(server.requests.map(\.path) == ["/models", "/v1/models"])
    }

    @Test func successfulReplyThatIsNotAModelListAlsoTriesV1() async throws {
        let replies: [ModelServer.Response] = [
            .init(200, "<!doctype html><title>Not an API</title>", type: "text/html"),
            .init(200, #"{"status":"ready"}"#),
            .init(200, #"{"data":[{"name":"missing-id"}]}"#),
            .init(200, #"{"data":[{"id":""},{"id":" \t\n"}]}"#)
        ]
        for reply in replies {
            let server = ModelServer { request in
                request.path == "/models" ? reply : .init(200, stubModels)
            }
            let address = await server.start()
            defer { server.stop() }
            let found = try await WebBrain.models(address: address, key: "")
            #expect(found.address == address + "/v1")
            #expect(found.names == ["local-model-a", "local-model-b"])
            #expect(server.requests.map(\.path) == ["/models", "/v1/models"])
        }
    }

    @Test func aWorkingPathlessAddressIsNotChanged() async throws {
        let server = ModelServer { request in
            request.path == "/models" ? .init(200, stubModels) : .init(500, #"{"error":"unexpected"}"#)
        }
        let address = await server.start()
        defer { server.stop() }
        let found = try await WebBrain.models(address: address, key: "")
        #expect(found.address == address)
        #expect(found.names == ["local-model-a", "local-model-b"])
        #expect(server.requests.map(\.path) == ["/models"])
    }

    @Test func anEmptyModelListIsStillAValidReply() async throws {
        let server = ModelServer { request in
            request.path == "/models" ? .init(200, #"{"object":"list","data":[]}"#) : .init(500, #"{"error":"unexpected"}"#)
        }
        let address = await server.start()
        defer { server.stop() }
        let found = try await WebBrain.models(address: address, key: "")
        #expect(found.address == address)
        #expect(found.names.isEmpty)
        #expect(server.requests.map(\.path) == ["/models"])
    }

    @Test func validIdsInMixedRowsAreStillReturned() async throws {
        let mixed = #"{"object":"list","data":[{"id":" "},{"id":"local-model-a"},{"name":"legacy-without-id"},null,{"id":"local-model-b"}]}"#
        let server = ModelServer { request in
            request.path.hasSuffix("/models") ? .init(200, mixed) : .init(500, #"{"error":"unexpected"}"#)
        }
        let address = await server.start()
        defer { server.stop() }
        for asked in [address, address + "/api"] {
            let found = try await WebBrain.models(address: asked, key: "")
            #expect(found.address == asked)
            #expect(found.names == ["local-model-a", "local-model-b"])
        }
        #expect(server.requests.map(\.path) == ["/models", "/api/models"])
    }

    @Test func fallbackKeepsTheSameLocalCredential() async throws {
        let server = ModelServer { request in
            request.path == "/v1/models" ? .init(200, stubModels) : .init(404, "not found", type: "text/plain")
        }
        let address = await server.start()
        defer { server.stop() }
        let found = try await WebBrain.models(address: address, key: "test-token")
        #expect(found.address == address + "/v1")
        #expect(server.requests.map(\.authorization) == ["Bearer test-token", "Bearer test-token"])
        #expect(server.requests.map(\.method) == ["GET", "GET"])
        let model = try #require(found.names.first)
        let chat = WebBrain(maker: .openai, address: found.address, key: "test-token", model: model, rules: "")
        let ask = try chat.request("hello", nil)
        #expect(ask.url?.absoluteString == address + "/v1/chat/completions")
        #expect(ask.value(forHTTPHeaderField: "Authorization") == "Bearer test-token")
        #expect(ask.httpMethod == "POST")
        let data = try #require(ask.httpBody)
        let body = try JSONSerialization.jsonObject(with: data) as? [String: Any]
        #expect(body?["model"] as? String == "local-model-a")
    }

    @Test func endpointIsAppendedToThePathOnly() async throws {
        let server = ModelServer { _ in .init(200, stubModels) }
        let address = await server.start()
        defer { server.stop() }
        for (suffix, path) in [("/tenant%2Fapi/?route=local/", "/tenant%2Fapi"), ("/api//?route=local/", "/api/")] {
            let found = try await WebBrain.models(address: address + suffix, key: "")
            let base = try WebBrain.serverBase(address + suffix)
            #expect(found.address == base)
            let chat = WebBrain(maker: .openai, address: found.address, key: "", model: "m", rules: "")
            let ask = try chat.request("hello", nil)
            #expect(ask.url?.absoluteString == address + path + "/chat/completions?route=local/")
            #expect(server.requests.last?.path == path + "/models?route=local/")
        }
    }

    @Test func queriesAndFragmentsAreNotPlainOrigins() async throws {
        for suffix in ["?route=local/", "#section"] {
            let server = ModelServer { _ in .init(404, "missing") }
            let address = await server.start()
            defer { server.stop() }
            do {
                _ = try await WebBrain.models(address: address + suffix, key: "")
                Issue.record("Expected no fallback for \(suffix)")
            } catch let error as Down {
                #expect(error.description.contains("404"))
            }
            #expect(server.requests.count == 1)
        }
    }

    @Test func explicitPathWithAnUnusableListFailsWithoutChangingTheAddress() async throws {
        let server = ModelServer { _ in .init(200, #"{"data":[{"id":"   "}]}"#) }
        let address = await server.start()
        defer { server.stop() }
        do {
            _ = try await WebBrain.models(address: address + "/tenant", key: "")
            Issue.record("A blank model name is not a successful discovery")
        } catch let error as Down {
            #expect(error.description.contains("200"))
        }
        #expect(server.requests.map(\.path) == ["/tenant/models"])
    }

    @Test func aPathBearingOrAlreadyVersionedAddressIsNotChanged() async throws {
        for suffix in ["/custom", "/v1"] {
            let server = ModelServer { request in
                request.path == suffix + "/v1/models" ? .init(200, stubModels) : .init(404, #"{"error":"not found"}"#)
            }
            let base = await server.start()
            defer { server.stop() }
            do {
                _ = try await WebBrain.models(address: base + suffix, key: "")
                Issue.record("Expected \(suffix) not to be rewritten")
            } catch let error as Down {
                #expect(error.description.contains("404"), "\(suffix)")
            } catch {
                Issue.record("Unexpected error for \(suffix): \(error)")
            }
            #expect(server.requests.map(\.path) == [suffix + "/models"], "\(suffix)")
        }
    }

    @Test func otherFailuresAreNotRetriedUnderV1() async throws {
        for status in [400, 401, 403, 429, 500] {
            let server = ModelServer { request in
                request.path == "/models" ? .init(status, #"{"error":"stub failure"}"#) : .init(200, stubModels)
            }
            let address = await server.start()
            defer { server.stop() }
            do {
                _ = try await WebBrain.models(address: address, key: "")
                Issue.record("Expected HTTP \(status) to fail")
            } catch let error as Down {
                if status == 401 || status == 403 {
                    #expect(error.description.contains("wants a key"), "\(status)")
                } else {
                    #expect(error.description.contains("\(status)"), "\(status)")
                }
            } catch {
                Issue.record("Unexpected error for \(status): \(error)")
            }
            #expect(server.requests.map(\.path) == ["/models"], "\(status)")
        }
    }

    @Test(arguments: [401, 403])
    func aKeyChallengeUnderV1IdentifiesWhichBaseWasConfigured(_ status: Int) async throws {
        let server = ModelServer { request in
            request.path == "/models" ? .init(404, "missing") : .init(status, "denied")
        }
        let root = await server.start()
        defer { server.stop() }
        for (base, fallback) in [(root + "/", true), (root + "/v1/", false)] {
            let probe = try await WebBrain.probeModels(address: base, key: "")
            guard case .needsKey(let host, let viaFallback) = probe else {
                Issue.record("An authorization error is not a model list")
                continue
            }
            #expect(host == "127.0.0.1")
            #expect(viaFallback == fallback)
        }
        #expect(server.requests.map(\.path) == ["/models", "/v1/models", "/v1/models"])
        #expect(server.requests.allSatisfy { $0.authorization == nil })
    }

    @Test func fallbackFailuresAreReportedAndNotRetried() async throws {
        for status in [401, 403, 429, 500] {
            let server = ModelServer { request in
                request.path == "/models" ? .init(404, #"{"error":"not found"}"#) : .init(status, #"{"error":"stub failure"}"#)
            }
            let address = await server.start()
            defer { server.stop() }
            do {
                _ = try await WebBrain.models(address: address, key: "")
                Issue.record("Expected fallback HTTP \(status) to fail")
            } catch let error as Down {
                if status == 401 || status == 403 {
                    #expect(error.description.contains("wants a key"), "\(status)")
                } else {
                    #expect(error.description.contains("\(status)"), "\(status)")
                }
            } catch {
                Issue.record("Unexpected error for \(status): \(error)")
            }
            #expect(server.requests.map(\.path) == ["/models", "/v1/models"], "\(status)")
        }
    }

    @Test func redirectIsNeitherFollowedNorUsedAsFallback() async throws {
        let server = ModelServer { request in
            request.path == "/models" ? .init(302, "", type: "text/plain", location: "/v1/models") : .init(200, stubModels)
        }
        let address = await server.start()
        defer { server.stop() }
        do {
            _ = try await WebBrain.models(address: address, key: "")
            Issue.record("Expected redirect not to be followed")
        } catch let error as Down {
            #expect(error.description.contains("302"))
        }
        #expect(server.requests.map(\.path) == ["/models"])
    }

    @Test func plaintextHTTPWithKeyIsStillRefusedForOtherHosts() async {
        do {
            _ = try await WebBrain.models(address: "http://example.invalid", key: "test-token")
            Issue.record("Expected plaintext key sending to be refused")
        } catch let error as Down {
            #expect(error.description.contains("without https"))
        } catch {
            Issue.record("Unexpected error: \(error)")
        }
    }

    @Test func aRedirectCannotMoveDiscoveryOrChatToAnotherOrigin() async throws {
        let other = ModelServer { _ in .init(200, stubModels) }
        let destination = await other.start()
        defer { other.stop() }
        let server = ModelServer { request in
            request.path == "/models" ? .init(404, "missing") : .init(307, "", location: destination + "/other")
        }
        let address = await server.start()
        defer { server.stop() }
        do {
            _ = try await WebBrain.models(address: address, key: "test-token")
            Issue.record("Discovery followed a redirect")
        } catch let error as Down {
            #expect(error.description.contains("307"))
        }
        for key in ["", "test-token"] {
            let brain = WebBrain(maker: .openai, address: address + "/v1", key: key, model: "m", rules: "")
            do {
                _ = try await brain.ask("hello", picture: nil, onText: { _ in })
                Issue.record("Chat followed a redirect")
            } catch is Down {}
        }
        #expect(server.requests.map(\.path) == ["/models", "/v1/models", "/v1/chat/completions", "/v1/chat/completions"])
        #expect(other.requests.isEmpty)
    }

    @Test func failedFallbackIsNotKeptAsTheWorkingAddress() async throws {
        for reply in [ModelServer.Response(404, "not found", type: "text/plain"), .init(200, "<html>still not an API</html>", type: "text/html"), .init(200, #"{"data":[{"id":" "}]}"#)] {
            let server = ModelServer { _ in reply }
            let address = await server.start()
            defer { server.stop() }
            do {
                _ = try await WebBrain.models(address: address, key: "")
                Issue.record("Expected the failed fallback not to be accepted")
            } catch let error as Down {
                #expect(error.description.contains("\(reply.status)"), "\(reply.status)")
                #expect(!error.description.contains("Does the address end in /v1?"), "\(reply.status)")
            } catch {
                Issue.record("Unexpected error: \(error)")
            }
            #expect(server.requests.map(\.path) == ["/models", "/v1/models"], "\(reply.status)")
        }
    }

    @Test func fallbackIsTriedOnlyOnce() async throws {
        let server = ModelServer { request in
            request.path == "/v1/v1/models" ? .init(200, stubModels) : .init(404, #"{"error":"not found"}"#)
        }
        let address = await server.start()
        defer { server.stop() }
        do {
            _ = try await WebBrain.models(address: address, key: "")
            Issue.record("Expected only one fallback attempt")
        } catch let error as Down {
            #expect(error.description.contains("404"))
        }
        #expect(server.requests.map(\.path) == ["/models", "/v1/models"])
    }
}
