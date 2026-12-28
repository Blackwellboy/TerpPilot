import Foundation
import CoreGraphics

public enum Kind: String, Sendable {
    case button, link, field, text, checkbox, radio, tab, popup, row, slider, image, area, menu, progress, other
    /// Things a name can press.
    var pressable: Bool { [.button, .link, .tab, .radio, .checkbox, .row, .menu, .popup].contains(self) }
    public var holdsText: Bool { self == .field || self == .area }
}

/// One control in a window, as the brain sees it.
public struct Row: Sendable, Equatable {
    public var id: Int
    public var kind: Kind
    /// Structural metadata for this read. A heading is still a text row.
    var isHeading = false
    /// Flattening a text label for the planner loses the original line breaks.
    var wasMultiline = false
    /// Visit of the enclosing article or region in this scan only. Never serialized.
    var passageGroup: Int?
    public var label: String
    public var value: String
    /// Only for clipped fields. The unseen suffix stays out of the displayed value.
    var clippedTextHash: Int?
    public var hint: String
    public var selected: Bool?
    /// Reader-local AX identity for a verified direct radio group, never part of the prompt.
    var radioGroup: Int? = nil
    public var enabled: Bool
    public var frame: CGRect            // in points, origin at the top left of the main screen
    public var url: String
    public var web: Bool
    var nativeOutline = false
    /// Keep each part of a synthesized row name separate, even past the display limit.
    struct NamePart: Sendable, Equatable {
        let field: Int?
        let text: Int
    }
    var nameParts: [NamePart] = []
    /// Finder can distinguish two folder names that differ only by whitespace.
    var completion: String?

    public init(id: Int, kind: Kind, label: String, value: String = "", hint: String = "", selected: Bool? = nil, enabled: Bool = true, frame: CGRect = .zero, url: String = "", web: Bool = false) {
        self.id = id; self.kind = kind; self.label = label; self.value = value; self.hint = hint
        self.selected = selected; self.enabled = enabled; self.frame = frame; self.url = url; self.web = web
    }

    public var name: String { !label.isEmpty ? label : !hint.isEmpty ? hint : value.cut(60) }

    // An AX title can hide the consequence in a secondary attribute. Keep
    // these local to the gate, out of line() and the planner's screen text.
    private var buttonAttributes: [String] = []
    mutating func noteButtonAction(description: String, help: String, value: String?) {
        guard kind == .button else { return }
        buttonAttributes = [description, help, value ?? ""]
    }
    var buttonDetails: [String] { kind == .button ? [hint, value] + buttonAttributes : [] }

    private static let digits = Rule(#"\d+"#)
    /// A button's words without its numbers: a like count may move on, "Save draft" may not turn into "Publish".
    var wording: String { kind.rawValue + "|" + Row.plain(label) }
    static func plain(_ s: String) -> String { digits.replace(s, "") }
    /// How it looks, to tell afterwards whether anything changed.
    var looks: String { kind == .progress ? label : "\(label)|\(value)|\(selected.map(String.init) ?? "-")|\(enabled)" }

    /// `more`: how much of a text box is shown.
    func line(_ more: Int = 300, headings: Bool = false) -> String {
        let role = headings && isHeading && kind == .text ? "heading" : kind.rawValue
        var s = "[\(id)] \(role) \(label.cut(160).json)"
        if !value.isEmpty { s += " = " + value.cut(kind == .area ? more : 300).json }
        else if !hint.isEmpty && hint != label { s += " hint " + hint.cut(80).json }
        if selected == true { s += kind == .checkbox ? " (on)" : " (selected)" } else if selected == false && kind == .checkbox { s += " (off)" }
        if !enabled { s += " (disabled)" }
        return s
    }
}

/// A step did not run. The text goes back to the brain once, then to the user.
public struct Trouble: Error, CustomStringConvertible {
    public let description: String
    public init(_ why: String) { description = why }
}
/// It ran and ended with an error, so part of it may be done. What it printed is data and never part of the reason.
public struct Failed: Error, CustomStringConvertible {
    public let description: String, printed: String
    public init(_ why: String, printed: String) { description = why; self.printed = printed }
}
/// It may have been done, or not. Nobody should do it a second time without looking.
public struct Unsure: Error, CustomStringConvertible {
    public let description: String
    public init(_ what: String) { description = what }
}
/// The user said stop.
public struct Halt: Error {}
/// The user said no.
struct Declined: Error { let what: String }

/// What belongs to one native panel in this reading of the window.
/// The field and buttons must be in the same panel, not behind each other.
public struct ReturnPanel: Equatable, Sendable {
    let id: Int
    let controls: Set<Int>
    let defaultButton: Int?
}

/// One window. The real one reads macOS accessibility; the tests have one made of plain values.
public protocol Screen: AnyObject {
    var app: String { get }
    var bundle: String { get }
    var title: String { get }
    var url: String { get }
    var key: Int { get }
    var rows: [Row] { get }
    var isBrowser: Bool { get }
    /// The site that is in it right now, if it is a browser.
    var host: String { get }
    /// The live document, even if the browser switched tabs since read().
    var currentPage: String { get }
    func read() throws
    func press(_ row: Row) throws
    func set(_ row: Row, _ value: String, add: Bool) throws
    func type(_ text: String) throws
    func key(_ combo: String) throws
    /// Puts the cursor on it, without pressing it.
    func focus(_ row: Row) throws
    func scroll(_ way: String) throws
    func menu(_ path: [String]) throws
    /// Only Chrome's already selected window and the verified native menu path.
    func pressChromeNewTab(_ path: [String]) throws
    func menuCommands() -> [[String]]
    func focused() -> Row?
    /// All of the text in it. A row holds only the beginning of a long one.
    func whole(_ row: Row) -> String
    /// The menu command behind a shortcut, with its whole path.
    func command(_ c: Chord) -> [String]?
    /// The words of a dialog that is open here, or nothing.
    var dialog: [String]? { get }
    var returnPanels: [ReturnPanel] { get }
    /// There was more than could be read in time, so what is missing in `rows` may still be there.
    var partial: Bool { get }
    /// The same as `read`, but with more patience: for what a yes depends on.
    func readAll() throws
    /// A separate complete native strip when page content exhausted the ordinary read.
    /// Return nil if any of the strip could be missing.
    func readNativeTabs() throws -> [Row]?
    /// Is it a whole display, and no window?
    var display: Bool { get }
    /// What the user said to stay out of, if this window is part of it.
    var cover: Shut? { get }
    /// Where the window stands now, and moving it.
    var place: CGRect? { get }
    func move(to r: CGRect) throws
    func window(_ act: String) throws
    var frame: CGRect { get }
    /// What the user has selected, or nothing.
    var selection: String? { get }
    /// UTF-16 offsets, including a caret with no selection, when available.
    var textRange: NSRange? { get }
    /// A stable area can remain visible while all its rows scroll away.
    var scrollAnchor: Int? { get }
    /// Puts this in its place. Gives the way back.
    func replace(_ text: String) throws -> () throws -> Void
    /// The shortcut of a menu command, as it is written in the menu.
    func shortcut(_ path: [String]) -> String?
    /// Where the next step to that menu command is on the screen right now: the menu itself, and the command once the menu is open.
    func spot(_ path: [String]) -> (at: CGRect, name: String, last: Bool)?
    func raise()
    /// The real mouse and keys, for places that no control stands for.
    func touch(_ t: Touch) throws
    /// What is called so under that place, if anything is.
    func called(_ at: CGPoint) -> String?
    /// Takes away what was just written, if it stands right before the cursor.
    func retract(_ text: String) throws
    /// So much of what stands before the cursor, or nothing if this box does not tell.
    func before(_ n: Int) -> String?
    /// The same window, read apart from this one.
    func twin() -> Screen
}

public extension Screen {
    var host: String { isBrowser ? Shut.site(url) : "" }
    var currentPage: String { isBrowser ? url : "" }
    func whole(_ row: Row) -> String { row.value }
    func focus(_ row: Row) throws { throw Trouble("\(row.name.json) does not take the cursor") }
    var selection: String? { nil }
    var textRange: NSRange? { nil }
    var scrollAnchor: Int? { nil }
    func replace(_ text: String) throws -> () throws -> Void { throw Trouble("nothing is selected") }
    func shortcut(_ path: [String]) -> String? { nil }
    func spot(_ path: [String]) -> (at: CGRect, name: String, last: Bool)? { nil }
    func raise() {}
    func touch(_ t: Touch) throws { throw Trouble("I can't use the mouse here") }
    /// The smallest control there.
    func called(_ at: CGPoint) -> String? { rows.filter { ($0.kind.pressable || $0.kind.holdsText) && $0.frame.contains(at) }.min { $0.frame.size.area < $1.frame.size.area }?.name }
    func twin() -> Screen { self }
    func command(_ c: Chord) -> [String]? { nil }
    func pressChromeNewTab(_ path: [String]) throws { throw Trouble("I cannot verify Chrome's New Tab command here") }
    func retract(_ text: String) throws { throw Trouble("I can't take that back here") }
    func before(_ n: Int) -> String? { nil }
    var dialog: [String]? { nil }
    var returnPanels: [ReturnPanel] { [] }
    var partial: Bool { false }
    var display: Bool { false }
    var cover: Shut? { nil }
    var isClosed: Bool { cover != nil }
    func readAll() throws { try read() }
    func readNativeTabs() throws -> [Row]? {
        try readAll()
        return partial ? nil : tabs
    }
    var place: CGRect? { nil }
    func move(to r: CGRect) throws { throw Trouble("that window does not let itself be moved") }
    func row(_ id: Int?) -> Row? { id.flatMap { i in rows.first { $0.id == i } } }
    var tabs: [Row] { rows.filter { $0.kind == .tab && !$0.web } }
    func readTabs(retryAll: Bool = false) throws -> [Row] {
        try read()
        let seen = tabs
        guard partial else { return seen }
        // Missing rows on a partial read cannot establish a hidden single tab.
        // A complete strip must also agree with every native tab already seen.
        let ids = Set(seen.map(\.id))
        guard !isClosed else { throw Closed.no }
        var native = try readNativeTabs()
        // A browser control outside the tab strip may have no children
        // attribute. Before opening a new tab, allow one fuller reading.
        // Never replace a conflicting strip or retry a press.
        if native == nil, retryAll, !isClosed {
            try readAll()
            if !partial { native = tabs }
        }
        guard !isClosed, let strip = native, !strip.isEmpty,
              strip.allSatisfy({ $0.kind == .tab && !$0.web && $0.selected != nil }),
              Set(strip.map(\.id)).count == strip.count,
              strip.filter({ ids.contains($0.id) }).elementsEqual(seen, by: { $0.id == $1.id && $0.selected == $1.selected })
        else { throw Trouble("I couldn't verify the complete tab bar") }
        return strip
    }
    var text: String { rows.map { $0.label + "\n" + $0.value }.joined(separator: "\n") }
}

public struct WindowInfo: Sendable {
    public let number: Int, app: String, title: String, current: Bool
    public init(number: Int, app: String, title: String, current: Bool) { self.number = number; self.app = app; self.title = title; self.current = current }
}

/// Everything beyond the window in front.
public protocol Desktop: AnyObject {
    func current() -> Screen?
    func windows() -> [WindowInfo]
    func view(_ number: Int) throws -> Screen
    /// The same window, only to be read: it stays where it is.
    func peek(_ number: Int) throws -> Screen
    func open(_ app: String) throws -> Screen
    /// Target the installed Chrome bundle without fuzzy app matching.
    func openChrome() throws -> Screen
    func go(_ url: String, from: Screen?) throws -> Screen
    func has(_ app: String) -> Bool
    /// Exact app name or known alias. Fuzzy matches cannot redirect a browser task.
    func named(_ name: String) -> (name: String, bundle: String)?
    func isRunning(_ app: String) -> Bool
    func quit(_ app: String) throws
    func quitOpened(_ target: Screen) throws
    /// Opening something can take a while. It is given up as soon as this says so.
    func until(_ stop: @escaping () -> Bool)
    /// The front window of an app, which is started if it has none.
    func window(of app: String) throws -> Screen
    /// A whole display, the first or another one.
    func whole(_ number: Int) throws -> Screen
    /// Whether this screen is still visible on a desktop the user is viewing.
    func isShowing(_ screen: Screen) -> Bool
}
public extension Desktop {
    func named(_ name: String) -> (name: String, bundle: String)? { nil }
    func isShowing(_ screen: Screen) -> Bool { screen.display || current()?.key == screen.key }
    func openChrome() throws -> Screen { throw Trouble("I cannot open Google Chrome here") }
    func peek(_ number: Int) throws -> Screen { throw Trouble("I can only read the window in front here") }
    func quitOpened(_ target: Screen) throws {
        let name = Words.joined(target.app)
        guard let now = current(), now.key == target.key, now.bundle == target.bundle,
              !name.isEmpty, isRunning(name) else { throw Trouble("the app in front changed") }
        try quit(name)
    }
    func until(_ stop: @escaping () -> Bool) {}
    func window(of app: String) throws -> Screen { try open(app) }
    func whole(_ number: Int) throws -> Screen { throw Trouble("I can only see windows here") }
}

/// Sound, timers, memory and the like. Each call reads back what it did, and throws if it did not take.
public protocol Services: AnyObject {
    /// The step with what it is really about, before the user is asked. `heard`: their own words made it, and no model.
    func ready(_ step: Step, _ screen: Screen?, heard: Bool) throws -> Step
    /// Gives words worth telling, or "".
    func serve(_ step: Step, _ screen: Screen?) throws -> String
    /// Facts for the brain: timers, notes, the time.
    func facts() -> String
    /// Is this on the list of what the user keeps private? "This" is about the window.
    func isPrivate(_ name: String, _ screen: Screen?) -> Bool
}
public extension Services {
    func isPrivate(_ name: String, _ screen: Screen?) -> Bool { false }
    func ready(_ step: Step, _ screen: Screen?, heard: Bool) throws -> Step { step }
}
