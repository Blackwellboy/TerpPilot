import Foundation
import Testing
@testable import TerpCore

@Suite struct MCPGateTests {
    private func question(_ args: [String: Any]) -> String? {
        Gate.mcpQuestion(server: "notes", tool: "capture", args: args)
    }

    @Test func onlyExplicitObjectsRequestDefaults() {
        #expect(Step(["do": "mcp"]).mcpArguments == nil)
        for bad in [NSNull(), "{}", 1, ["item"], ["value": Double.nan]] as [Any] {
            #expect(Step(["do": "mcp", "args": bad]).mcpArguments == nil)
        }
        #expect(Step.parse(#"{"do":"mcp","args":{}}"#)?.mcpArguments?.isEmpty == true)
        #expect(question([:])?.contains("{}") == true)
    }

    @Test func noHiddenArgumentsOrAmbiguousToolNames() throws {
        for name in [".notes", "-find", "two names", "name\n", "\u{212A}", "work\u{200B}"] {
            #expect(!MCPServerConfig.validName(name))
            let item = MCPToolInfo(server: "work", name: name, description: "", signature: "", readOnly: true)
            #expect(item.promptLine.isEmpty)
            #expect(Gate.mcpQuestion(server: name, tool: "add", args: [:]) == nil)
            #expect(Gate.mcpQuestion(server: "work", tool: name, args: [:]) == nil)
        }
        let body = String(repeating: "a", count: 320)
        let q = try #require(question(["body": body, "to": "Alice"]))
        for text in [q, GermanText.question(q)] {
            #expect(text.contains(body))
            #expect(text.contains(#""to":"Alice""#))
        }
        #expect(question(["body": body + body, "to": "Alice"]) == nil)
        #expect(question(["body": body + body, "to": "Brian"]) == nil)
        let a = try #require(Gate.mcpQuestion(server: "work.notes", tool: "add", args: [:]))
        let b = try #require(Gate.mcpQuestion(server: "work", tool: "notes.add", args: [:]))
        #expect(a != b)
        for name in ["", "mail\n", "work mail", "mail:copy", "mail\u{202E}", String(repeating: "x", count: 65)] {
            #expect(Gate.mcpQuestion(server: name, tool: "add", args: [:]) == nil)
            #expect(Gate.mcpQuestion(server: "work", tool: name, args: [:]) == nil)
        }
    }

    @Test func invisibleOrUnrenderableNestedContentIsRefused() {
        for c in ["\n", "\t", "\0", "\u{2028}", "\u{202E}", "\u{200B}", "\u{FE0F}", "\u{00A0}"] {
            #expect(question(["items": [["to": "Al\(c)ice"]]]) == nil)
            #expect(question(["items": [["t\(c)o": "Alice"]]]) == nil)
        }
        #expect(question(["amount": Double.infinity]) == nil)
        #expect(question(["data": Data([1])]) == nil)
        var value: Any = "ok"
        for _ in 0..<10 { value = [value] }
        #expect(question(["items": value]) == nil)
    }

    @Test func theSourceAloneRequiresAClick() async throws {
        let q = try #require(question(["text": "Ja  yes", "tag": "München", "notify": false]))
        let repeated = Slips.again(q, [q])
        let accepted = await GermanText.ask(q, source: .mcp, original: repeated, language: .de) { original in
            #expect(original == repeated)
            #expect(GermanText.approvalRequiresClick)
            let caption = GermanText.approvalCaption ?? ""
            #expect(caption.contains("Korrektur") && caption.contains("Server") && caption.contains("Modell"))
            #expect(caption.contains(#"Ja\u0020\u0020yes"#) && caption.contains("München"))
            #expect(caption.contains(#""notify":false"#))
            let nested = await GermanText.ask(q, source: .literal, original: q, language: .en) { _ in
                #expect(!GermanText.approvalRequiresClick)
                return false
            }
            #expect(!nested && GermanText.approvalRequiresClick)
            return false
        }
        #expect(!accepted && !GermanText.approvalRequiresClick)
    }
}
