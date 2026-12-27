import Foundation

// Where windows belong. Only arithmetic, so it can be tried with screens nobody here has.
// Everything is in points from the top left of the main screen, as accessibility counts: what lies left of it or above it is below zero.

/// One screen. `free` is the part of it that is neither menu bar nor Dock.
struct LayoutsScreen: Equatable, Sendable {
    var name: String, whole: CGRect, free: CGRect, main = false
    /// The one that is part of a MacBook or iMac.
    var own = false
}

struct LayoutsWindow: Equatable, Sendable {
    var id: Int, pid: Int32 = 0, app: String, bundle: String, title = "", at: CGRect
    /// In the Dock, or on a full screen of its own.
    var small = false, full = false
    var browser = false
}

/// One window of a saved layout.
struct LayoutsRow: Codable, Equatable, Sendable {
    var app: String, bundle: String
    /// Only where one app has several windows there, and never a private one or a page.
    var title = ""
    var full = false
    /// The screen: its name, its number, and where it was.
    var screen: String, number: Int, main: Bool, whole: CGRect
    /// Left, top, right and bottom as shares of the free part of that screen.
    var box: [Double]
}
struct LayoutsSaved: Codable, Equatable, Sendable { var name: String, rows: [LayoutsRow] }
struct LayoutsBook: Codable, Equatable, Sendable { var layouts: [LayoutsSaved] = [] }

enum LayoutsPlan {
    /// This close to an edge, a window is on it.
    static let near: CGFloat = 12

    static func area(_ r: CGRect) -> CGFloat { r.isNull ? 0 : r.width * r.height }
    static func shared(_ a: CGRect, _ b: CGRect) -> CGFloat { area(a.intersection(b)) }

    /// The screen that has the middle of this window, else most of it, else the nearest one.
    static func on(_ all: [LayoutsScreen], _ r: CGRect) -> Int {
        func off(_ s: CGRect) -> CGFloat {
            let x = max(s.minX - r.midX, 0, r.midX - s.maxX), y = max(s.minY - r.midY, 0, r.midY - s.maxY)
            return x * x + y * y
        }
        if let i = all.firstIndex(where: { $0.whole.contains(CGPoint(x: r.midX, y: r.midY)) }) { return i }
        let most = all.indices.max { shared(all[$0].whole, r) < shared(all[$1].whole, r) } ?? 0
        if all.indices.contains(most), shared(all[most].whole, r) > 0 { return most }
        return all.indices.min { off(all[$0].whole) < off(all[$1].whole) } ?? 0
    }

    private static let numbers = ["first": 1, "second": 2, "third": 3, "fourth": 4, "1": 1, "2": 2, "3": 3, "4": 4]

    /// The screen that is meant, by one word. `now` is the one the window is on.
    static func which(_ all: [LayoutsScreen], now: Int, _ word: String) throws -> Int {
        let main = all.firstIndex { $0.main } ?? 0, few = "there is only one screen"
        guard all.indices.contains(now) else { throw Trouble("there is no screen") }
        let row = all.indices.sorted { a, b in (all[a].whole.midX, all[a].whole.minY) < (all[b].whole.midX, all[b].whole.minY) }
        switch word {
        case "", "here": return now
        case "main": return main
        case "own":
            guard let i = all.firstIndex(where: { $0.own }) else { throw Trouble("the Mac's own screen is not on") }
            return i
        case "external":
            let out = all.indices.filter { !all[$0].own }
            guard out.count == 1 else { throw Trouble(out.isEmpty ? "no external screen is connected" : "there are \(out.count) external screens. Say left, right or a number") }
            return out[0]
        case "other", "next", "previous":                   // said again and again, it comes to every screen
            guard all.count > 1, let i = row.firstIndex(of: now) else { throw Trouble(few) }
            return row[(i + (word == "previous" ? row.count - 1 : 1)) % row.count]
        case "middle":
            let apart = zip(row, row.dropFirst()).allSatisfy { all[$0].whole.maxX <= all[$1].whole.minX + near }
            guard row.count > 2, row.count % 2 == 1, apart else { throw Trouble("there is no screen in the middle") }
            return row[row.count / 2]
        case "left", "right", "top", "bottom":
            guard all.count > 1 else { throw Trouble(few) }
            let tall = word == "top" || word == "bottom", last = word == "right" || word == "bottom"
            func low(_ i: Int) -> CGFloat { tall ? all[i].whole.minY : all[i].whole.minX }
            func high(_ i: Int) -> CGFloat { tall ? all[i].whole.maxY : all[i].whole.maxX }
            // Only what lies wholly beside another one is on that side: of two screens one above the other, neither is the left one.
            let side = all.indices.filter { i in all.indices.contains { j in j != i && (last ? high(j) <= low(i) + near : high(i) <= low(j) + near) } }
            guard let most = side.map({ last ? -high($0) : low($0) }).min() else { throw Trouble("none of your screens is \(["left": "left of", "right": "right of", "top": "above", "bottom": "below"][word]!) another one") }
            let out = side.filter { (last ? -high($0) : low($0)) - most < 0.25 * (high($0) - low($0)) }
            if out.contains(now) { return now }
            func across(_ i: Int) -> CGFloat {
                let a = all[i].whole, b = all[now].whole
                return tall ? min(a.maxX, b.maxX) - max(a.minX, b.minX) : min(a.maxY, b.maxY) - max(a.minY, b.minY)
            }
            return out.max { across($0) < across($1) } ?? out[0]
        default:
            guard let n = numbers[word] else { throw Trouble("I do not know which screen \(word.cut(40).json) is. Say left, right, main, second or other") }
            let order = [main] + row.filter { $0 != main }          // the main one is the first, the others follow from left to right
            guard n <= order.count else { throw Trouble(order.count == 1 ? few : "there are only \(order.count) screens") }
            return order[n - 1]
        }
    }

    // MARK: places

    private static let third = 1.0 / 3, parts: [String: [Double]] = [
        "full": [0, 0, 1, 1], "left half": [0, 0, 0.5, 1], "right half": [0.5, 0, 1, 1], "top half": [0, 0, 1, 0.5], "bottom half": [0, 0.5, 1, 1],
        "top left": [0, 0, 0.5, 0.5], "top right": [0.5, 0, 1, 0.5], "bottom left": [0, 0.5, 0.5, 1], "bottom right": [0.5, 0.5, 1, 1],
        "left third": [0, 0, third, 1], "middle third": [third, 0, 2 * third, 1], "right third": [2 * third, 0, 1, 1],
        "left two thirds": [0, 0, 2 * third, 1], "middle two thirds": [third / 2, 0, 1 - third / 2, 1], "right two thirds": [third, 0, 1, 1],
    ]
    static let places = Set(parts.keys).union(["center"])
    static let sizes: Set<String> = ["bigger", "smaller", "wider", "narrower", "taller", "shorter"]

    /// This share of an area. The edges are rounded, not the sizes, so that two halves meet and never overlap.
    static func share(_ box: [Double], of a: CGRect) -> CGRect {
        guard box.count == 4, box.allSatisfy({ $0.isFinite && abs($0) < 50 }) else { return a }
        let x0 = (a.minX + CGFloat(box[0]) * a.width).rounded(), x1 = (a.minX + CGFloat(box[2]) * a.width).rounded()
        let y0 = (a.minY + CGFloat(box[1]) * a.height).rounded(), y1 = (a.minY + CGFloat(box[3]) * a.height).rounded()
        return CGRect(x: x0, y: y0, width: max(0, x1 - x0), height: max(0, y1 - y0))
    }
    static func shares(_ r: CGRect, of a: CGRect) -> [Double] {
        guard a.width > 0, a.height > 0 else { return [0, 0, 1, 1] }
        return [(r.minX - a.minX) / a.width, (r.minY - a.minY) / a.height, (r.maxX - a.minX) / a.width, (r.maxY - a.minY) / a.height].map { Double($0) }
    }

    /// Where a window goes for one of `places`.
    static func frame(_ place: String, now: CGRect, free a: CGRect) throws -> CGRect {
        if let p = parts[place] { return share(p, of: a) }
        guard place == "center" else { throw Trouble("I can't put a window at \(place.cut(40).json)") }
        // As big as it is, unless it fills the screen: then there would be nothing to see of it.
        var w = min(now.width, a.width), h = min(now.height, a.height)
        if w >= 0.9 * a.width { w = 0.7 * a.width }
        if h >= 0.92 * a.height { h = 0.85 * a.height }
        w = w.rounded(); h = h.rounded()
        return CGRect(x: (a.midX - w / 2).rounded(), y: (a.midY - h / 2).rounded(), width: w, height: h)
    }

    /// One size bigger or smaller. What is at an edge stays there, anything else grows around its middle.
    static func resized(_ size: String, much: Bool, now: CGRect, free a: CGRect) throws -> CGRect {
        guard sizes.contains(size) else { throw Trouble("I can't make a window \(size.cut(40).json)") }
        let grow = ["bigger", "wider", "taller"].contains(size), k: CGFloat = much ? 1.5 : 1.2
        func along(_ low: CGFloat, _ long: CGFloat, _ from: CGFloat, _ room: CGFloat, least: CGFloat) -> (CGFloat, CGFloat) {
            let most = max(room, 1), want = grow ? min(most, long * k) : max(min(long, least), long / k), to = max(1, want.rounded())
            let first = abs(low - from) <= near, last = abs(from + most - low - long) <= near
            let at = first && !last ? from : last && !first ? from + most - to : low + (long - to) / 2
            return (min(max(at, from), from + max(0, most - to)).rounded(), to)
        }
        var r = now
        if !["taller", "shorter"].contains(size) { (r.origin.x, r.size.width) = along(now.minX, now.width, a.minX, a.width, least: 320) }
        if !["wider", "narrower"].contains(size) { (r.origin.y, r.size.height) = along(now.minY, now.height, a.minY, a.height, least: 200) }
        if abs(r.width - now.width) < 4, abs(r.height - now.height) < 4 { throw Trouble("it does not go any \(size)") }
        return r
    }

    /// The same window on another screen. What was at an edge is at that edge again with the same share; anything else keeps its size and its place in between.
    static func land(_ r: CGRect, from a: CGRect, to b: CGRect) -> CGRect {
        func along(_ low: CGFloat, _ long: CGFloat, _ from: CGFloat, _ room: CGFloat, _ start: CGFloat, _ space: CGFloat) -> (CGFloat, CGFloat) {
            let first = abs(low - from) <= near, last = abs(from + room - low - long) <= near
            var want = long
            if first && last { want = space } else if first || last, long >= 0.24 * room, room > 0 { want = space * min(1, long / room) }
            want = min(want, space).rounded()
            let far: CGFloat = first ? 0 : last ? 1 : room > long ? min(1, max(0, (low - from) / (room - long))) : 0.5
            return (start + (far * (space - want)).rounded(), want)
        }
        let x = along(r.minX, r.width, a.minX, a.width, b.minX, b.width), y = along(r.minY, r.height, a.minY, a.height, b.minY, b.height)
        return CGRect(x: x.0, y: y.0, width: x.1, height: y.1)
    }

    /// Moved so that it lies in this area, and smaller only if it has to be.
    static func inside(_ r: CGRect, _ a: CGRect) -> CGRect {
        let w = min(r.width, a.width), h = min(r.height, a.height)
        return CGRect(x: max(a.minX, min(r.minX, a.maxX - w)), y: max(a.minY, min(r.minY, a.maxY - h)), width: w, height: h)
    }

    /// Many windows have a smallest or largest size, or only one. Such a window goes to the edge its place is at, and is not left hanging over the side.
    static func settled(_ got: CGRect, want: CGRect, free a: CGRect) -> CGRect {
        func along(_ low: CGFloat, _ long: CGFloat, _ wLow: CGFloat, _ wLong: CGFloat, _ from: CGFloat, _ room: CGFloat) -> CGFloat {
            if abs(long - wLong) <= near { return low }
            let first = abs(wLow - from) <= near, last = abs(from + room - wLow - wLong) <= near
            let at = first && !last ? from : last && !first ? from + room - long : wLow + (wLong - long) / 2
            return max(from, min(at, from + room - long)).rounded()          // too big for the screen: its upper left corner stays in reach
        }
        return CGRect(x: along(got.minX, got.width, want.minX, want.width, a.minX, a.width), y: along(got.minY, got.height, want.minY, want.height, a.minY, a.height), width: got.width, height: got.height)
    }

    /// Puts a window there and looks where it came to stand. `big`: it does not go as small as that.
    static func stand(_ want: CGRect, free: CGRect, move: (CGRect) throws -> CGRect) throws -> (at: CGRect, big: Bool) {
        var got = try move(want)
        let better = settled(got, want: want, free: free)
        if abs(better.minX - got.minX) > 2 || abs(better.minY - got.minY) > 2 { got = try move(better) }
        return (got, got.width > want.width + near || got.height > want.height + near)
    }

    // MARK: saved layouts

    /// The rows for the windows as they stand, the front one first. `hush`: is this window private?
    static func rows(_ windows: [LayoutsWindow], _ screens: [LayoutsScreen], hush: (LayoutsWindow) -> Bool) -> [LayoutsRow] {
        guard !screens.isEmpty else { return [] }
        let open = windows.filter { !$0.small }
        return open.map { w in
            let i = on(screens, w.at), s = screens[i], several = open.filter { app($0) == app(w) }.count > 1
            return LayoutsRow(app: w.app, bundle: w.bundle, title: several && !w.browser && !hush(w) ? String(w.title.prefix(200)) : "", full: w.full, screen: s.name, number: i, main: s.main, whole: s.whole,
                              box: w.full ? [0, 0, 1, 1] : shares(w.at, of: s.free))
        }
    }
    static func app(_ w: LayoutsWindow) -> String { w.bundle.isEmpty ? Words.joined(w.app) : w.bundle }
    static func app(_ r: LayoutsRow) -> String { r.bundle.isEmpty ? Words.joined(r.app) : r.bundle }

    /// The screen a saved window belongs on now, and whether that is the one it was on. Two screens of the same make have the same name, so where they lie counts first.
    static func again(_ r: LayoutsRow, _ all: [LayoutsScreen]) -> (screen: Int, same: Bool) {
        if let i = all.firstIndex(where: { $0.name == r.screen && $0.whole == r.whole }) { return (i, true) }
        let named = all.indices.filter { all[$0].name == r.screen }
        if named.count == 1 { return (named[0], true) }                  // moved in System Settings, or with another resolution
        if let i = named.first(where: { all[$0].main == r.main }) { return (i, true) }
        let main = all.firstIndex { $0.main } ?? 0
        if r.main { return (main, false) }
        if let i = all.firstIndex(where: { !$0.main && $0.whole == r.whole }) { return (i, false) }
        if let i = all.firstIndex(where: { !$0.main && $0.whole.size == r.whole.size }) { return (i, false) }
        // Another screen in the place of the one that is gone, or else the main one.
        return (all.indices.contains(r.number) && !all[r.number].main ? r.number : all.firstIndex { !$0.main } ?? main, false)
    }

    /// Where it goes now. Shares of a much smaller screen would make it useless, so it is never smaller than it needs, and never out of reach.
    static func target(_ r: LayoutsRow, _ s: LayoutsScreen) -> CGRect {
        var t = share(r.box, of: s.free)
        t.size.width = max(t.width, min(240, s.free.width)); t.size.height = max(t.height, min(140, s.free.height))
        return inside(t, s.free)
    }

    /// Which open window is which one of the layout: its place there, and the window's id. The same title first, then the one that is nearest to its place already.
    static func pair(_ rows: [LayoutsRow], _ targets: [CGRect], _ windows: [LayoutsWindow], keeping: [Int: Int] = [:]) -> [Int: Int] {
        var out = keeping, left = windows.filter { w in !keeping.values.contains(w.id) }
        for (i, r) in rows.enumerated() where out[i] == nil && !r.title.isEmpty {
            guard let k = left.firstIndex(where: { app($0) == app(r) && $0.title.prefix(200) == r.title }) else { continue }
            out[i] = left.remove(at: k).id
        }
        func far(_ w: LayoutsWindow, _ t: CGRect) -> CGFloat { abs(w.at.minX - t.minX) + abs(w.at.minY - t.minY) + abs(w.at.maxX - t.maxX) + abs(w.at.maxY - t.maxY) + (w.small ? 1e6 : 0) }
        var all: [(row: Int, id: Int, far: CGFloat)] = []
        for (i, r) in rows.enumerated() where out[i] == nil { for w in left where app(w) == app(r) { all.append((i, w.id, far(w, targets[i]))) } }
        var used = Set<Int>()
        for p in all.sorted(by: { ($0.far, $0.row, $0.id) < ($1.far, $1.row, $1.id) }) where out[p.row] == nil && !used.contains(p.id) { out[p.row] = p.id; used.insert(p.id) }
        return out
    }

    /// The windows from front to back, by what the window server says about whose window is where.
    static func stacked(_ windows: [LayoutsWindow], _ stack: [(pid: Int32, at: CGRect)]) -> [LayoutsWindow] {
        func same(_ a: CGRect, _ b: CGRect) -> Bool { abs(a.minX - b.minX) < 3 && abs(a.minY - b.minY) < 3 && abs(a.width - b.width) < 3 && abs(a.height - b.height) < 3 }
        let depth = windows.map { w in stack.firstIndex { $0.pid == w.pid && same($0.at, w.at) } ?? Int.max }
        return windows.indices.sorted { (depth[$0], $0) < (depth[$1], $1) }.map { windows[$0] }
    }

    /// "A", "A and B", "A, B and C", each once.
    static func listed(_ names: [String]) -> String {
        var seen = Set<String>()
        let all = names.filter { seen.insert($0).inserted }
        return all.count < 2 ? all.first ?? "" : all.dropLast().joined(separator: ", ") + " and " + all.last!
    }
}
