import Foundation
import Testing
@testable import TerpCore

/// Whose question it is, and what a yes or a correction is compared with. The app asks with "For Claude: " in front, and compares without it.
@Suite struct WhoseYesTests {
    @Test func aYesIsComparedWithTheStepAndNotWithWhoWantsIt() {
        let step = "Delete “notes.txt” in Finder"
        #expect(Tongue.en.verdict("yes, delete it", to: step) == true)
        #expect(Tongue.en.verdict("yes, delete it", to: "For Claude: " + step) != true)          // why the app leaves the name out
        #expect(Tongue.en.verdict("yes, send it", to: step) != true)
        #expect(Tongue.en.verdict("yes", to: step) == true)
    }
    @Test func aCorrectionNeedsSomethingToCorrect() {
        #expect(Slips.merged("no, make that four", into: "") == nil)
        #expect(Slips.merged("no, make that four", into: "order three chairs")?.goal == "order four chairs")          // so a question of another program must not see the user's request
    }
}
