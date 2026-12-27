import CoreGraphics
import Foundation
import Testing
@testable import TerpCore

@Suite struct LayTests {
    @Test func hiddenKeysAreNotTyped() {
        #expect(Lay.typed("yes\u{3}\u{1b}\u{7f}\u{8}\u{f702}!", tabs: true) == "yes!")
        #expect(Lay.typed("a\u{0}b\u{9b}c", tabs: true) == "abc")
    }
    @Test func everyKindOfLineIsOneNewLine() {
        #expect(Lay.typed("a\r\nb\rc\u{2028}d\u{b}e\nf", tabs: false) == "a\nb\nc\nd\ne\nf")
        #expect(Lay.typed("a\n\nb", tabs: false) == "a\n\nb")
    }
    @Test func aTabStaysOnlyWhereItIsText() {
        #expect(Lay.typed("a\tb", tabs: true) == "a\tb")
        #expect(Lay.typed("a\tb", tabs: false) == "a b")
    }
    @Test func ordinaryTextIsLeftAlone() {
        for t in ["", "Grüße, ça va? 12,50 €", "👩‍👩‍👧 👍🏽 ❤️ 🇩🇪", "e\u{301}", "مرحبا \u{200f}x", "日本語", "\u{f8ff}", "a\u{a0}b"] {
            #expect(Array(Lay.typed(t, tabs: false).utf16) == Array(t.utf16))
        }
    }
    @Test func whatHangsOverTheWindowIsItsOwnLimit() {
        let window = CGRect(x: -1000, y: 0, width: 400, height: 300), out = CGRect(x: -650, y: 200, width: 300, height: 300)
        for r in ["AXPopover", "AXSheet", "AXMenu"] { #expect(Lay.clip(r, web: false, out, window) == out) }
        #expect(Lay.clip("AXGroup", web: false, out, window) == window)
        #expect(Lay.clip("AXMenu", web: true, out, window) == window)          // a page keeps its closed menus somewhere out of sight
    }
}
