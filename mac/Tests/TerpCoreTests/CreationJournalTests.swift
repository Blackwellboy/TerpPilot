import Foundation
import Testing
@testable import TerpCore

@Suite struct CreationJournalTests {
    private let a = "https://console.sensitive.invalid:443"
    private let b = "https://another-site.invalid:443"

    @Test func thePressOwnsItsWarningUntilItReturns() throws {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        let one = CreationJournal(store: store), two = CreationJournal(store: store)
        #expect(try one.pending(on: a) == nil)
        let ticket = try one.reserve(on: a)
        #expect(throws: Unsure.self) { try two.reserve(on: a) }
        #expect(throws: Unsure.self) { try two.resolve(ticket.entry) }
        ticket.close()
        #expect(try two.pending(on: a) == ticket.entry)
        #expect(throws: Unsure.self) { try two.reserve(on: a) }

        let separate = try two.reserve(on: b)
        separate.close()
        #expect(try one.resolve(ticket.entry))
        let later = try two.reserve(on: a)
        later.close()
        #expect(try one.resolve(ticket.entry) == false)
        #expect(try one.pending(on: a) == later.entry)
        #expect(try one.pending(on: b) == separate.entry)
        #expect(try two.resolve(separate.entry))
        #expect(try two.resolve(later.entry))
    }

    @Test func onlyClearlyDifferentResourcesCanProceedOnTheSameSite() throws {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        let journal = CreationJournal(store: store)
        let vm = try journal.reserve(on: a, resource: WebCreation.resourceKind("Create instance"))
        vm.close()
        #expect(try journal.pending(on: a, resource: WebCreation.resourceKind("Create VM")) == vm.entry)
        #expect(throws: Unsure.self) { try journal.reserve(on: a) }
        let database = try journal.reserve(on: a, resource: WebCreation.resourceKind("Create database"))
        database.close()
        #expect(throws: Unsure.self) { try journal.pending(on: a) }
        #expect(try journal.resolve(vm.entry))
        #expect(try journal.pending(on: a) == database.entry)
    }

    @Test func aGenericWarningBlocksAnyPressButOnlyItsOwnReviewCanClearIt() throws {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        let journal = CreationJournal(store: store)
        let path = a + "/private-project"
        let vm = try journal.reserve(on: a, context: .compute, page: path)
        vm.close()
        #expect(throws: Unsure.self) { try journal.reserve(on: a, resource: .database) }
        #expect(throws: Unsure.self) { try journal.review(vm.entry, on: a, context: .database, page: path) }
        #expect(throws: Unsure.self) { try journal.review(vm.entry, on: a, context: .compute, page: a + "/other-project") }
        let disk = try Data(contentsOf: store.folder.appendingPathComponent("pending-creates.json"))
        #expect(!String(decoding: disk, as: UTF8.self).contains("private-project"))
        #expect(try journal.review(vm.entry, on: a, context: .compute, page: path).resource == .compute)
        #expect(try journal.resolve(vm.entry))
        let unknown = try journal.reserve(on: a, page: path)
        unknown.close()
        #expect(throws: Unsure.self) { try journal.review(unknown.entry, on: a, context: nil, page: a + "/other") }
        #expect(throws: Unsure.self) { try journal.review(unknown.entry, on: a, context: .database, page: path) }
        #expect(try journal.review(unknown.entry, on: a, context: nil, page: path).resource == nil)
        let saved = try Data(contentsOf: store.folder.appendingPathComponent("pending-creates.json"))
        #expect(!String(decoding: saved, as: UTF8.self).contains("private-project"))
    }

    @Test func anUnreadableJournalIsNotAnEmptyJournal() throws {
        let store = temporary()
        defer { try? FileManager.default.removeItem(at: store.folder) }
        let journal = CreationJournal(store: store)
        let ticket = try journal.reserve(on: a)
        ticket.close()
        let file = store.folder.appendingPathComponent("pending-creates.json")
        let saved = try Data(contentsOf: file)
        #expect(!String(decoding: saved, as: UTF8.self).contains("sensitive"))
        for broken in [Data(), Data("{}".utf8), Data(saved.dropLast())] {
            try broken.write(to: file)
            #expect(throws: Unsure.self) { try journal.pending(on: a) }
            #expect(throws: Unsure.self) { try journal.reserve(on: a) }
            #expect(try Data(contentsOf: file) == broken)
        }
    }
}
