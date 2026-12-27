import Darwin
import Foundation
import Testing
@testable import TerpCore

// Foundation can spell the resolved system directory as /var/... again.
// Use its physical path only for creating the test sandbox. The guide index
// must still refuse any link in the supplied path, including the root.
func guideTestParent() throws -> URL {
    let temp = FileManager.default.temporaryDirectory
    guard let path = Darwin.realpath(temp.path, nil) else {
        throw NSError(domain: NSPOSIXErrorDomain, code: Int(errno))
    }
    defer { free(path) }
    let parent = URL(fileURLWithFileSystemRepresentation: path, isDirectory: true, relativeTo: nil)
    #expect(parent.path == String(cString: path))
    return parent
}

@Suite struct LocalIndexTests {
    private func workspace() throws -> URL {
        let parent = try guideTestParent()
        let root = parent.appendingPathComponent("local-guides-\(UUID().uuidString)", isDirectory: true)
        try FileManager.default.createDirectory(at: root, withIntermediateDirectories: true)
        return root
    }

    @discardableResult
    private func write(_ root: URL, _ folder: String, _ text: String) throws -> URL {
        let path = root.appendingPathComponent(folder, isDirectory: true)
        try FileManager.default.createDirectory(at: path, withIntermediateDirectories: true)
        let file = path.appendingPathComponent("SKILL.md")
        try Data(text.utf8).write(to: file)
        return file
    }

    @Test func onlyDirectRegularFilesInsideTheSuppliedRoot() throws {
        let fm = FileManager.default, sandbox = try workspace()
        defer { try? fm.removeItem(at: sandbox) }
        let root = sandbox.appendingPathComponent("Skills", isDirectory: true)
        let outside = try write(sandbox, "elsewhere", "Private fixture")
        try write(root, "calendar", "Check dates.")
        try write(root, ".hidden", "Hidden.")
        try write(root, "nested/deeper", "Nested.")
        try Data("Not a guide folder.".utf8).write(to: root.appendingPathComponent("SKILL.md"))
        try fm.createSymbolicLink(at: root.appendingPathComponent("linked"), withDestinationURL: outside.deletingLastPathComponent())
        let other = root.appendingPathComponent("another", isDirectory: true)
        try fm.createDirectory(at: other, withIntermediateDirectories: true)
        try fm.createSymbolicLink(at: other.appendingPathComponent("SKILL.md"), withDestinationURL: outside)
        let hard = root.appendingPathComponent("hard", isDirectory: true)
        try fm.createDirectory(at: hard, withIntermediateDirectories: true)
        try fm.linkItem(at: outside, to: hard.appendingPathComponent("SKILL.md"))
        let alias = sandbox.appendingPathComponent("alias")
        try fm.createSymbolicLink(at: alias, withDestinationURL: root)
        #expect(SkillIndex(directory: alias).count == 0)
        #expect(SkillIndex(directories: []).count == 0)
        let index = SkillIndex(directory: root)
        #expect(index.count == 1)
        #expect(try index.read(name: "CALENDAR").body == "Check dates.")
        #expect(throws: Trouble.self) { _ = try index.read(name: "../elsewhere") }
    }

    @Test func ambiguousAndInvisibleNamesStayOutOfTheIndex() throws {
        let root = try workspace()
        defer { try? FileManager.default.removeItem(at: root) }
        let second = root.appendingPathComponent("other", isDirectory: true)
        try write(root, "first", "---\nname: Dates\n---\nCheck.")
        try write(second, "second", "---\nname: DATES\n---\nDifferent.")
        try write(root, "third", "---\nname: dates\n---\nMore.")
        try write(root, "invisible", "---\nname: cal\u{200B}endar\n---\nHidden.")
        try write(root, "direction", "---\nname: cal\u{202E}endar\n---\nHidden.")
        try write(root, "long", "---\nname: " + String(repeating: "a", count: 81) + "\n---\nToo long.")
        try write(root, "weather", "Check forecasts.")
        let index = SkillIndex(directories: [root, second])
        #expect(index.count == 1)
        #expect(throws: Trouble.self) { _ = try index.read(name: "dates") }
        #expect(index.search("weather", limit: -1).isEmpty)
        #expect(index.relevant(for: "skills", limit: -1).isEmpty)
    }

    @Test func completeUTF8BodyOrAnExplicitRefusal() throws {
        let root = try workspace()
        defer { try? FileManager.default.removeItem(at: root) }
        let full = String(repeating: "é", count: SkillIndex.maxBodyBytes / 2)
        try write(root, "full", "---\nname: full\n---\n" + full)
        try write(root, "over", full + "x")
        try write(root, "huge", String(repeating: "x", count: SkillIndex.maxFileBytes + 1))
        let invalid = try write(root, "invalid", "Initial")
        try Data([0xff]).write(to: invalid)
        let index = SkillIndex(directory: root)
        #expect(index.count == 2)
        #expect(try index.read(name: "full").body == full)
        #expect(throws: Trouble.self) { _ = try index.read(name: "over") }
        #expect(throws: Trouble.self) { _ = try index.read(name: "huge") }
    }

    @Test func discoveryAndApprovalUseTheSameVisibleNames() throws {
        let root = try workspace()
        defer { try? FileManager.default.removeItem(at: root) }
        let destination = "Local model"
        let allowed = ["calendar--review", "calendar", "Cafe\u{301} 2"]
        let invalid = ["bad\u{3164}name", "bad\u{202E}name", "bad\u{200B}name", ".hidden", "bad.", "bad  name", "a/b"]
        for (i, name) in (allowed + invalid).enumerated() {
            try write(root, "entry-\(i)", "---\nname: \(name)\n---\nPRIVATE_BODY")
        }
        let index = SkillIndex(directory: root)
        #expect(index.count == allowed.count)
        let names = index.search("calendar").map(\.name)
        #expect(names == ["calendar", "calendar--review"])
        let prompt = try #require(Gate.skillQuestion(names: names, destination: destination, contents: false))
        #expect(prompt.contains("“calendar”, “calendar--review”") && !prompt.contains("PRIVATE_BODY"))
        for name in allowed {
            #expect(Gate.skillQuestion(names: [name], destination: destination, contents: true) != nil)
        }
        for name in invalid {
            #expect(Gate.skillQuestion(names: ["calendar", name], destination: destination, contents: false) == nil)
        }
    }

    @Test func exactShortNamesDoNotBroadenFuzzySearch() throws {
        let root = try workspace()
        defer { try? FileManager.default.removeItem(at: root) }
        try write(root, "short", "---\nname: QA\n---\nCheck.")
        try write(root, "long", "---\nname: QA tools\ndescription: QA\n---\nDifferent.")
        try write(root, "stopword", "---\nname: The\n---\nCheck.")
        let index = SkillIndex(directory: root)
        #expect(index.search(" qa ").map(\.name) == ["QA"])
        #expect(index.relevant(for: "QA").map(\.name) == ["QA"])
        #expect(index.search("the").map(\.name) == ["The"])
        #expect(index.search("Q").isEmpty && index.search("Q A").isEmpty && index.search("QA", limit: 0).isEmpty)
        #expect(try index.read(name: "qa").name == "QA")
    }

    @Test func namesOnlyRequiresEverySnapshotButNoUsableBody() throws {
        let root = try workspace()
        defer { try? FileManager.default.removeItem(at: root) }
        let metadata = "---\ndescription: forecast PRIVATE_METADATA\n---\n"
        try write(root, "empty", metadata)
        try write(root, "normal", metadata + "PRIVATE_BODY")
        let over = try write(root, "oversized", metadata + String(repeating: "x", count: SkillIndex.maxBodyBytes + 1))
        let index: any SkillHost = SkillIndex(directory: root)
        let names = index.search("forecast", limit: 3).map(\.name)
        #expect(names == ["empty", "normal", "oversized"])
        try index.verify(names: names)
        let prompt = try #require(Gate.skillQuestion(names: names, destination: "Local model", contents: false))
        #expect(!prompt.contains("PRIVATE_") && !prompt.contains(root.path))
        #expect(throws: Trouble.self) { _ = try index.read(name: "empty") }
        #expect(throws: Trouble.self) { _ = try index.read(name: "oversized") }
        #expect(try index.read(name: "normal").body == "PRIVATE_BODY")
        for invalid in [[], ["Normal"], ["normal", "unknown"], ["normal", "normal"]] {
            #expect(throws: Trouble.self) { try index.verify(names: invalid) }
        }
        try Data((metadata + "changed").utf8).write(to: over)
        #expect(throws: Trouble.self) { try index.verify(names: names) }
        try index.verify(names: ["normal"])
    }

    @Test func recheckBytesAndDirectoryLinksAtDisclosure() throws {
        let fm = FileManager.default, sandbox = try workspace()
        defer { try? fm.removeItem(at: sandbox) }
        let root = sandbox.appendingPathComponent("Skills", isDirectory: true)
        let file = try write(root, "dates", "Before")
        let index = SkillIndex(directory: root)
        let entry = try #require(index.search("dates").first)
        #expect(try index.read(name: entry.name).hash == entry.hash)
        try Data("After!".utf8).write(to: file)
        #expect(throws: Trouble.self) { _ = try index.read(name: entry.name) }
        #expect(try SkillIndex(directory: root).read(name: "dates").body == "After!")
        try Data("Before".utf8).write(to: file)
        let moved = sandbox.appendingPathComponent("moved", isDirectory: true)
        try fm.moveItem(at: root, to: moved)
        try fm.createSymbolicLink(at: root, withDestinationURL: moved)
        #expect(throws: Trouble.self) { _ = try index.read(name: entry.name) }
        #expect(throws: Trouble.self) { try index.verify(names: [entry.name]) }
    }

    @Test func cancellationDoesNotPublishOrReadAGuide() async throws {
        let root = try workspace()
        defer { try? FileManager.default.removeItem(at: root) }
        try write(root, "weather", "Check forecasts.")
        let index = SkillIndex(directory: root)
        #expect(index.count == 1)
        let cancelled = await Task.detached {
            withUnsafeCurrentTask { $0?.cancel() }
            guard SkillIndex(directory: root).count == 0, index.search("weather").isEmpty else { return false }
            do { try index.verify(names: ["weather"]); return false }
            catch is CancellationError {}
            catch { return false }
            do { _ = try index.read(name: "weather"); return false }
            catch is CancellationError { return true }
            catch { return false }
        }.value
        #expect(cancelled)
    }
}
