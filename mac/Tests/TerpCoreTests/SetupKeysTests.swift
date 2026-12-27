import Foundation
import Testing
@testable import TerpCore

@Suite struct SetupKeysTests {
    @Test func readDenialIsNotAnAbsentKey() {
        var writes: [String] = []
        let keys = SetupKeys(read: { slot in
            if slot == "voice" { throw SetupKeys.Failure.unavailable }
            return nil
        }) { slot, _, _ in writes.append(slot); return true }
        #expect(throws: SetupKeys.Failure.unavailable) {
            try keys.commit([("model", "new"), ("voice", "")])
        }
        #expect(writes.isEmpty)
    }

    @Test func aLaterFailureRestoresOnlyOurWritesInReverseOrder() throws {
        let original = ["model": Data([255]), "removed": Data(), "unrelated": Data([7])]
        var items = original, writes: [String] = []
        var refuse = true
        let keys = SetupKeys(read: { items[$0] }) { slot, before, after in
            writes.append(slot)
            guard items[slot] == before, !(slot == "voice" && refuse) else { return false }
            items[slot] = after
            return true
        }
        let changes = [("model", "new"), ("absent", ""), ("removed", ""), ("added", "first"), ("voice", "last")]
        #expect(throws: SetupKeys.Failure.refused) { try keys.commit(changes) }
        #expect(writes == ["model", "removed", "added", "voice", "added", "removed", "model"])
        #expect(items == original)
        refuse = false
        writes.removeAll()
        try keys.commit(changes)
        #expect(writes == ["model", "removed", "added", "voice"])
        #expect(items == ["model": Data("new".utf8), "added": Data("first".utf8),
                          "voice": Data("last".utf8), "unrelated": Data([7])])
    }

    @Test func aNewItemAppearingAfterPreflightIsNotOverwritten() {
        var items: [String: Data] = [:], writes: [String] = []
        let keys = SetupKeys(read: { items[$0] }) { slot, _, value in
            writes.append(slot)
            items[slot] = value
            if slot == "model" && value != nil { items["voice"] = Data([9]) }
            return true
        }
        #expect(throws: SetupKeys.Failure.changed) { try keys.commit([("model", "one"), ("voice", "two")]) }
        #expect(items == ["voice": Data([9])] && writes == ["model", "model"])
    }

    @Test(arguments: ["changed", "unreadable", "refused", "not restored"])
    func incompleteRollbackIsReportedAndOtherKeysStillRecover(_ reason: String) {
        var items = ["model": Data([1])]
        var rollingBack = false, attempted = false
        let keys = SetupKeys(read: { slot in
            if rollingBack && slot == "added" && reason == "unreadable" { throw SetupKeys.Failure.unavailable }
            return items[slot]
        }) { slot, _, value in
            if slot == "voice" {
                rollingBack = true
                if reason == "changed" { items["added"] = Data([9]) }
                return false
            }
            if rollingBack && slot == "added" {
                attempted = true
                return reason == "not restored" // Even a reported success requires readback.
            }
            items[slot] = value
            return true
        }
        #expect(throws: SetupKeys.Failure.incomplete) {
            try keys.commit([("model", "new"), ("added", "first"), ("voice", "last")])
        }
        #expect(attempted == (reason == "refused" || reason == "not restored"))
        #expect(items["model"] == Data([1]))
        #expect(items["added"] == (reason == "changed" ? Data([9]) : Data("first".utf8)))
    }
}
