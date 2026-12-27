import Foundation

/// What a diagram says. A brain writes it in one step, and it is read with patience: a box may be a word, an arrow "a -> b".
///
/// How it looks is no business of the brain: see `layout`.
public struct Diagram: Equatable, Sendable {
    public enum Kind: String, Sendable { case step, start, end, choice, data, person, note }
    public enum Way: String, Sendable { case down, right, circle }
    public struct Box: Equatable, Sendable { public var id: String, text: String, kind: Kind = .step }
    /// From and to are places in `boxes`.
    public struct Arrow: Equatable, Sendable { public var from: Int, to: Int, text = "" }

    public var title = "", boxes: [Box], arrows: [Arrow] = [], way = Way.down

    public static let most = (boxes: 40, arrows: 80, text: 120, label: 40, title: 100)

    // MARK: reading

    public init(title: String = "", boxes: [Box], arrows: [Arrow] = [], way: Way = .down) { self.title = title; self.boxes = boxes; self.arrows = arrows; self.way = way }

    /// Throws what a brain can put right.
    public init(_ raw: [String: Any]) throws {
        let given = Self.list(raw, ["boxes", "nodes", "steps", "items"]), links = Self.list(raw, ["arrows", "edges", "links", "connections"])
        guard (given?.count ?? 0) <= Self.most.boxes else { throw Trouble("that is too much for one diagram: at most \(Self.most.boxes) boxes") }
        guard (links?.count ?? 0) <= Self.most.arrows else { throw Trouble("that is too much for one diagram: at most \(Self.most.arrows) arrows") }
        title = Self.words(raw["title"] ?? raw["name"], Self.most.title); boxes = []
        var at: [String: Int] = [:], byText: [String: Int] = [:]
        func add(_ id: String, _ text: String, _ kind: Kind) {
            if byText[text.lowercased()] == nil { byText[text.lowercased()] = boxes.count }
            at[id] = boxes.count; boxes.append(Box(id: id, text: text, kind: kind))
        }
        for (i, g) in (given ?? []).enumerated() {
            let d = g as? [String: Any] ?? [:]
            var text = Self.words(g is [String: Any] ? d["text"] ?? d["label"] ?? d["title"] ?? d["name"] ?? d["id"] : g, Self.most.text)
            if text.isEmpty { text = Self.words(d["id"], Self.most.text) }
            guard !text.isEmpty else { throw Trouble("box \(i + 1) of the diagram has no text") }
            let id = Self.name(d["id"] ?? text)
            guard at[id] == nil else { throw Trouble("two boxes of the diagram have the id \(id.cut(40).json)") }
            add(id, text, Self.kind(d["kind"] ?? d["type"] ?? d["shape"]))
        }
        // Only arrows were written: their ends are the boxes.
        let bare = boxes.isEmpty
        func find(_ v: Any?) throws -> Int {
            let n = Self.name(v)
            if let i = at[n] ?? byText[n] ?? at.first(where: { $0.key.lowercased() == n.lowercased() })?.value ?? byText[Self.words(v, Self.most.text).lowercased()] { return i }
            guard bare, !n.isEmpty else { throw Trouble("an arrow of the diagram goes to \(n.cut(40).json), and no box has that id") }
            guard boxes.count < Self.most.boxes else { throw Trouble("that is too much for one diagram: at most \(Self.most.boxes) boxes") }
            add(n, Self.words(v, Self.most.text), .step); return boxes.count - 1
        }
        for l in links ?? [] {
            var ends: [Any] = [], text = ""
            if let d = l as? [String: Any] {
                let to = d["to"] ?? d["target"] ?? d["b"]
                text = Self.words(d["text"] ?? d["label"], Self.most.label)
                for t in to as? [Any] ?? [to as Any] { arrows.append(Arrow(from: try find(d["from"] ?? d["source"] ?? d["a"]), to: try find(t), text: text)) }
                continue
            } else if let a = l as? [Any], a.count == 2 || a.count == 3 { ends = [a[0], a[1]]; text = a.count == 3 ? Self.words(a[2], Self.most.label) : ""
            } else if let s = l as? String {
                let m = Self.typed.full(s)
                guard let a = m?[1], let b = m?[2] else { throw Trouble("the arrow \(s.cut(40).json) of the diagram has no from and to") }
                ends = [a, b]; text = Self.words(m?[3], Self.most.label)
            } else { throw Trouble("an arrow of the diagram has no from and to") }
            arrows.append(Arrow(from: try find(ends[0]), to: try find(ends[1]), text: text))
        }
        guard !boxes.isEmpty else { throw Trouble("the diagram has no boxes") }
        guard arrows.count <= Self.most.arrows else { throw Trouble("that is too much for one diagram: at most \(Self.most.arrows) arrows") }
        // Nothing said about arrows: one after the other. An empty list means none.
        if links == nil { arrows = (1..<max(1, boxes.count)).map { Arrow(from: $0 - 1, to: $0) } }
        tidy()
        let asked = Self.name(raw["way"] ?? raw["direction"]).lowercased()
        switch asked {
        case "circle", "cycle", "round", "ring", "loop": way = .circle
        case "right", "lr", "horizontal", "across", "sideways", "left to right": way = .right
        case "down", "tb", "td", "vertical", "top to bottom": way = .down
        default: way = boxes.count <= 5 && arrows.count == boxes.count - 1 && arrows.enumerated().allSatisfy { $1.from == $0 && $1.to == $0 + 1 } ? .right : .down
        }
    }
    /// The same arrow twice is one, and a box has one arrow to itself.
    private mutating func tidy() {
        var out: [Arrow] = []
        for a in arrows where !out.contains(a) {
            if a.from == a.to, let i = out.firstIndex(where: { $0.from == a.from && $0.to == a.to }) { out[i].text = [out[i].text, a.text].filter { !$0.isEmpty }.joined(separator: " / ").cut(Self.most.label); continue }
            out.append(a)
        }
        arrows = out
    }

    private static let typed = Rule(#"\s*(.+?)\s*(?:-+>|=+>|→)\s*(.+?)(?:\s*:\s+(.+?))?\s*"#)
    private static func list(_ raw: [String: Any], _ names: [String]) -> [Any]? {
        for n in names {
            if let a = raw[n] as? [Any] { return a }
            if let s = raw[n] as? String, let a = try? JSONSerialization.jsonObject(with: Data(s.utf8)) as? [Any] { return a }
        }
        return nil
    }
    private static func name(_ v: Any?) -> String { (v as? String ?? (v as? NSNumber)?.stringValue ?? "").flat }
    /// Text and nothing else: one line, and no signs that turn the direction of what stands around them.
    private static func words(_ v: Any?, _ most: Int) -> String {
        let odd: (Unicode.Scalar) -> Bool = { ($0.value < 32 && $0.value != 10 && $0.value != 9) || (0x7F...0x9F).contains($0.value) || (0x202A...0x202E).contains($0.value) || (0x2066...0x2069).contains($0.value) || $0.value == 0xFEFF }
        var s = String.UnicodeScalarView(); s.append(contentsOf: name(v).unicodeScalars.filter { !odd($0) })
        return String(s).flat.cut(most)
    }
    private static func kind(_ v: Any?) -> Kind {
        let s = name(v).lowercased()
        switch s {
        case "decision", "question", "diamond", "if", "condition": return .choice
        case "database", "db", "store", "storage", "file", "cylinder": return .data
        case "begin", "trigger": return .start
        case "finish", "stop", "result", "goal", "done": return .end
        case "user", "actor", "who", "people", "customer": return .person
        case "comment", "hint", "info": return .note
        default: return Kind(rawValue: s) ?? .step
        }
    }

    // MARK: saying

    /// As a brain would write it, so that it can write it again with a change.
    public var line: String {
        var o: [String: Any] = ["do": "diagram", "way": way.rawValue]
        if !title.isEmpty { o["title"] = title }
        o["boxes"] = boxes.map { b -> [String: String] in b.kind == .step ? ["id": b.id, "text": b.text] : ["id": b.id, "text": b.text, "kind": b.kind.rawValue] }
        o["arrows"] = arrows.map { a -> [String: String] in
            var d = ["from": boxes[a.from].id, "to": boxes[a.to].id]
            if !a.text.isEmpty { d["text"] = a.text }
            return d
        }
        return Step(o).description
    }

    /// The boxes as somebody would read them: along the arrows, and otherwise as they were written.
    public var order: [Int] {
        let back = Self.back(boxes.count, arrows.map { ($0.from, $0.to) })
        var waits = [Int](repeating: 0, count: boxes.count), out: [Int] = [], ready = Set<Int>()
        for (k, a) in arrows.enumerated() where !back[k] && a.from != a.to { waits[a.to] += 1 }
        for i in boxes.indices where waits[i] == 0 { ready.insert(i) }
        while let i = ready.min() {
            ready.remove(i); out.append(i)
            for (k, a) in arrows.enumerated() where !back[k] && a.from == i && a.to != i { waits[a.to] -= 1; if waits[a.to] == 0 { ready.insert(a.to) } }
        }
        return out
    }

    /// For VoiceOver: every box in its turn, and where it leads.
    public var spoken: String {
        var s = [title.isEmpty ? "Diagram" : title.hasSuffix(".") ? String(title.dropLast()) : title, boxes.count == 1 ? "1 box" : "\(boxes.count) boxes"]
        for (n, i) in order.enumerated() {
            let b = boxes[i], on = arrows.filter { $0.from == i }
            let kind = [.choice: ", a choice", .data: ", data", .person: ", a person", .note: ", a note"][b.kind] ?? ""
            let to = on.map { a in (a.text.isEmpty ? "" : "\(a.text): ") + (a.to == i ? "back to itself" : "to \(boxes[a.to].text)") }
            s.append("\(n + 1): \(b.text)\(kind)" + (to.isEmpty ? "" : ". Leads " + to.joined(separator: ", and ")))
        }
        return s.joined(separator: ". ") + "."
    }

    // MARK: circles in it

    /// Which arrows run backwards: without them nothing leads to itself.
    static func back(_ n: Int, _ e: [(Int, Int)]) -> [Bool] {
        var out = [[Int]](repeating: [], count: n), into = [Int](repeating: 0, count: n), back = [Bool](repeating: false, count: e.count), state = [Int](repeating: 0, count: n)
        for (k, p) in e.enumerated() where p.0 != p.1 { out[p.0].append(k); into[p.1] += 1 }
        func walk(_ v: Int) {                                // never deeper than there are boxes
            state[v] = 1
            for k in out[v] { let t = e[k].1; if state[t] == 1 { back[k] = true } else if state[t] == 0 { walk(t) } }
            state[v] = 2
        }
        for v in 0..<n where into[v] == 0 { walk(v) }
        for v in 0..<n where state[v] == 0 { walk(v) }
        return back
    }
}

/// How wide letters are. An estimate, a little too wide rather than too narrow; a window puts its own font here.
public struct Letters: Sendable {
    public var wide: @Sendable (String, CGFloat, Bool) -> CGFloat
    public init(_ wide: @escaping @Sendable (String, CGFloat, Bool) -> CGFloat) { self.wide = wide }

    public static let guess = Letters { s, size, bold in
        var w: CGFloat = 0
        for c in s.unicodeScalars {
            switch c.value {
            case 0x20, 0x27, 0x2C, 0x2E, 0x3A, 0x3B, 0x21, 0x7C, 0x28, 0x29, 0x69, 0x6A, 0x6C, 0x49, 0x66, 0x74, 0x72: w += 0.36
            case 0x6D, 0x77, 0x4D, 0x57, 0x40, 0x25: w += 0.94
            case 0x41...0x5A: w += 0.72
            case 0x300...0x36F, 0xFE00...0xFE0F, 0x200D: break
            case 0x2E80...: w += c.value > 0xFFFF ? 1.3 : 1.05
            default: w += 0.6
            }
        }
        return w * size * (bold ? 1.05 : 1)
    }

    /// Lines of about equal length, as few as fit in `room`. A word that is too long is cut in pieces.
    func rows(_ text: String, _ size: CGFloat, _ bold: Bool, _ room: CGFloat) -> [String] {
        var words: [(String, CGFloat)] = []
        for w in text.split(separator: " ").map(String.init) {
            let x = wide(w, size, bold)
            if x <= room { words.append((w, x)); continue }
            var piece = ""
            for c in w { if !piece.isEmpty, wide(piece + String(c), size, bold) > room { words.append((piece, wide(piece, size, bold))); piece = "" }; piece.append(c) }
            words.append((piece, wide(piece, size, bold)))
        }
        guard let widest = words.map(\.1).max() else { return [] }
        let blank = wide(" ", size, bold)
        func fill(_ limit: CGFloat) -> [String] {
            var out: [String] = [], now = "", w: CGFloat = 0
            for (t, x) in words {
                if !now.isEmpty, w + blank + x > limit { out.append(now); now = t; w = x } else { w += now.isEmpty ? x : blank + x; now += (now.isEmpty ? "" : " ") + t }
            }
            return out + [now]
        }
        let first = fill(room)
        guard first.count > 1 else { return first }
        var low = widest, high = room
        for _ in 0..<6 { let mid = (low + high) / 2; if fill(mid).count <= first.count { high = mid } else { low = mid } }
        return fill(high)
    }
}

/// A diagram as plain rectangles, lines and texts, from the top left. Whatever draws it needs to know nothing more.
public struct DiagramPicture: Equatable, Sendable {
    public struct Words: Equatable, Sendable { public var rows: [String], rect: CGRect, size: CGFloat, bold: Bool
        /// The middle of one row.
        public func middle(_ i: Int) -> CGPoint { let h = rect.height / CGFloat(max(1, rows.count)); return CGPoint(x: rect.midX, y: rect.minY + h * (CGFloat(i) + 0.5)) }
    }
    /// `turn`: when it appears, 0 to 1.
    public struct Box: Equatable, Sendable { public var rect: CGRect, corner: CGFloat, kind: Diagram.Kind, words: Words, turn: Double }
    /// The last point is where the arrow points.
    public struct Line: Equatable, Sendable { public var points: [CGPoint], from: Int, to: Int, words: Words?, turn: Double }
    public var size = CGSize.zero, title: Words?, boxes: [Box] = [], lines: [Line] = []
    public init() {}

    /// The two other corners of the head of an arrow.
    public static func head(_ p: [CGPoint], _ long: CGFloat = 9) -> (CGPoint, CGPoint)? {
        guard let tip = p.last, let before = p.dropLast().last(where: { hypot($0.x - tip.x, $0.y - tip.y) >= long * 0.6 }) ?? p.first else { return nil }
        let d = hypot(tip.x - before.x, tip.y - before.y); guard d > 0 else { return nil }
        let ux = (tip.x - before.x) / d, uy = (tip.y - before.y) / d, w = long * 0.5
        return (CGPoint(x: tip.x - ux * long - uy * w, y: tip.y - uy * long + ux * w), CGPoint(x: tip.x - ux * long + uy * w, y: tip.y - uy * long - ux * w))
    }
    /// How much of something is there, `now` being 0 to 1 for the whole picture.
    public static func shown(_ turn: Double, _ now: Double) -> Double { now >= 1 ? 1 : max(0, min(1, (now - turn * 0.8) / 0.2)) }
    /// As large as fits, but never so small that nobody can read it: then it is scrolled.
    public func scale(in room: CGSize, zoom: CGFloat = 1) -> CGFloat {
        guard size.width > 0, size.height > 0, room.width > 0, room.height > 0 else { return zoom }
        return max(0.55, min(1.5, min(room.width / size.width, room.height / size.height))) * zoom
    }
}

// MARK: - where everything goes

public extension Diagram {
    func layout(_ letters: Letters = .guess) -> DiagramPicture { var p = Sketch(self, letters); return p.picture() }
}

/// In layers, as Sugiyama did it: arrows that run backwards are turned round, every box gets a layer, every arrow a place in each layer it passes,
/// the order in a layer is chosen for few crossings, and then all is pulled straight. The words of an arrow have a place in a layer of their own,
/// and arrows change sides only between two layers. So nothing can lie on anything else, however odd the diagram is.
private struct Sketch {
    let d: Diagram, letters: Letters
    var words: [DiagramPicture.Words] = [], labels: [DiagramPicture.Words?] = [], sizes: [CGSize] = []
    static let edge: CGFloat = 30, gap: CGFloat = 30, near: CGFloat = 16

    init(_ d: Diagram, _ l: Letters) {
        self.d = d; letters = l
        words = d.boxes.map { Self.set($0.text, 14, true, 176, l) }
        labels = d.arrows.map { $0.text.isEmpty ? nil : Self.set($0.text, 12, false, 124, l) }
        sizes = words.map { CGSize(width: max(96, ceil($0.rect.width) + 36), height: max(46, ceil($0.rect.height) + 26)) }
        // Nearly the same width looks like a mistake, so then it is the same.
        let wide = sizes.map(\.width).max() ?? 0, slim = sizes.map(\.width).min() ?? 0, even = wide < slim * 1.7
        for i in sizes.indices { sizes[i].width = even ? wide : max(sizes[i].width, wide * 0.6) }
    }
    static func set(_ t: String, _ size: CGFloat, _ bold: Bool, _ room: CGFloat, _ l: Letters) -> DiagramPicture.Words {
        let rows = l.rows(t, size, bold, room), w = rows.map { l.wide($0, size, bold) }.max() ?? 0
        return DiagramPicture.Words(rows: rows, rect: CGRect(x: 0, y: 0, width: ceil(w), height: ceil(CGFloat(rows.count) * size * 1.28)), size: size, bold: bold)
    }
    static func corner(_ k: Diagram.Kind, _ s: CGSize) -> CGFloat {
        switch k { case .start, .end, .person, .choice: 14; case .note: 3; default: 8 }          // small enough for an arrow to the box itself
    }

    /// Some of the boxes with their arrows, from 0, 0.
    struct Piece { var size = CGSize.zero, boxes: [(Int, CGRect)] = [], lines: [(Int, [CGPoint])] = [], texts: [(Int, CGRect)] = [] }

    mutating func picture() -> DiagramPicture {
        let body: Piece = (d.way == .circle ? circle() : nil) ?? shelves()
        var out = DiagramPicture()
        let title = d.title.isEmpty ? nil : Self.set(d.title, 20, true, max(320, body.size.width), letters)
        let top = Self.edge + (title.map { $0.rect.height + 24 } ?? 0)
        out.size = CGSize(width: ceil(max(body.size.width, title?.rect.width ?? 0) + 2 * Self.edge), height: ceil(top + body.size.height + Self.edge))
        let dx = (out.size.width - body.size.width) / 2, dy = top
        if var t = title { t.rect.origin = CGPoint(x: (out.size.width - t.rect.width) / 2, y: Self.edge); out.title = t }
        var place = [Int](repeating: 0, count: d.boxes.count)
        for (n, i) in d.order.enumerated() { place[i] = n }
        let all = Double(max(1, d.boxes.count))
        for (i, r) in body.boxes.sorted(by: { $0.0 < $1.0 }) {
            let r = r.offsetBy(dx: dx, dy: dy)
            var w = words[i]; w.rect.origin = CGPoint(x: r.midX - w.rect.width / 2, y: r.midY - w.rect.height / 2)
            out.boxes.append(.init(rect: r, corner: Self.corner(d.boxes[i].kind, r.size), kind: d.boxes[i].kind, words: w, turn: Double(place[i]) / all))
        }
        let texts = Dictionary(body.texts.map { ($0.0, $0.1) }, uniquingKeysWith: { a, _ in a })
        for (k, p) in body.lines.sorted(by: { $0.0 < $1.0 }) {
            let a = d.arrows[k]
            var w = labels[k]; if let r = texts[k] { w?.rect = r.offsetBy(dx: dx, dy: dy) }
            // Not before both of its boxes are there.
            out.lines.append(.init(points: p.map { CGPoint(x: $0.x + dx, y: $0.y + dy) }, from: a.from, to: a.to, words: w, turn: min(1, (Double(max(place[a.from], place[a.to])) + 0.5) / all)))
        }
        return out
    }

    // MARK: what hangs together, beside each other

    func shelves() -> Piece {
        var home = Array(d.boxes.indices)
        func root(_ i: Int) -> Int { var i = i; while home[i] != i { i = home[i] }; return i }
        for a in d.arrows { let x = root(a.from), y = root(a.to); if x != y { home[max(x, y)] = min(x, y) } }
        let groups = Dictionary(grouping: d.boxes.indices, by: root).sorted { $0.key < $1.key }.map { layers($0.value) }
        guard groups.count > 1 else { return groups[0] }
        let between: CGFloat = 44, area = groups.reduce(CGFloat(0)) { $0 + ($1.size.width + between) * ($1.size.height + between) }
        let room = max(groups.map(\.size.width).max() ?? 0, (area * 1.5).squareRoot())
        var out = Piece(), x: CGFloat = 0, y: CGFloat = 0, tall: CGFloat = 0
        for g in groups {
            if x > 0, x + g.size.width > room { x = 0; y += tall + between; tall = 0 }
            out.boxes += g.boxes.map { ($0.0, $0.1.offsetBy(dx: x, dy: y)) }
            out.texts += g.texts.map { ($0.0, $0.1.offsetBy(dx: x, dy: y)) }
            out.lines += g.lines.map { l in (l.0, l.1.map { CGPoint(x: $0.x + x, y: $0.y + y) }) }
            tall = max(tall, g.size.height); out.size = CGSize(width: max(out.size.width, x + g.size.width), height: y + tall)
            x += g.size.width + between
        }
        return out
    }

    // MARK: in layers

    /// Along: the way the arrows go. Across: the other way. `lo` and `hi` are what a thing needs across, on both sides of the line through it.
    struct Node { var lo: CGFloat, hi: CGFloat, thick: CGFloat, box = -1, layer: Int }

    func layers(_ group: [Int]) -> Piece {
        let flat = d.way == .right, n = group.count
        func along(_ s: CGSize) -> CGFloat { flat ? s.width : s.height }
        func across(_ s: CGSize) -> CGFloat { flat ? s.height : s.width }
        var local: [Int: Int] = [:]; for (i, b) in group.enumerated() { local[b] = i }
        let mine = d.arrows.indices.filter { local[d.arrows[$0].from] != nil }, own = mine.filter { d.arrows[$0].from == d.arrows[$0].to }
        let arrows = mine.filter { d.arrows[$0].from != d.arrows[$0].to }
        let ends = arrows.map { (local[d.arrows[$0].from]!, local[d.arrows[$0].to]!) }, back = Diagram.back(n, ends)
        let e = zip(ends, back).map { $1 ? ($0.1, $0.0) : $0 }

        // 1. Every box in a layer: behind everything that leads to it, but no farther from what it leads to than needed.
        var rank = [Int](repeating: 0, count: n), wait = [Int](repeating: 0, count: n), turn: [Int] = []
        for p in e { wait[p.1] += 1 }
        var ready = (0..<n).filter { wait[$0] == 0 }
        while !ready.isEmpty {
            let v = ready.removeFirst(); turn.append(v)
            for p in e where p.0 == v { rank[p.1] = max(rank[p.1], rank[v] + 1); wait[p.1] -= 1; if wait[p.1] == 0 { ready.append(p.1) } }
        }
        for v in turn.reversed() {
            let on = e.filter { $0.0 == v }.map { rank[$0.1] }
            if let m = on.min(), on.count > e.filter({ $0.1 == v }).count { rank[v] = m - 1 }
        }
        let low = rank.min() ?? 0, fold = arrows.contains { labels[$0] != nil } ? 2 : 1
        var nodes = (0..<n).map { v -> Node in
            let s = sizes[group[v]]; return Node(lo: across(s) / 2, hi: across(s) / 2, thick: along(s), box: group[v], layer: (rank[v] - low) * fold)
        }
        for k in own {                                       // an arrow to itself needs room beside the box
            let v = local[d.arrows[k].from]!, l = labels[k]?.rect.size
            nodes[v].hi += 24 + (l.map { across($0) + 8 } ?? 0); nodes[v].thick = max(nodes[v].thick, l.map(along) ?? 0)
        }

        // 2. An arrow over several layers has a place in each of them. Its words stand near where it begins.
        var chains: [[Int]] = [], tagged: [Int] = []
        for (k, p) in e.enumerated() {
            let a = nodes[p.0].layer, b = nodes[p.1].layer, l = labels[arrows[k]]?.rect.size, at = back[k] ? b - 1 : a + 1
            var c = [p.0], tag = -1
            for r in a + 1..<max(b, a + 1) {
                if r == at, let l { tag = nodes.count; nodes.append(Node(lo: 2, hi: across(l) + 8, thick: along(l), layer: r)) } else { nodes.append(Node(lo: 1, hi: 1, thick: 0, layer: r)) }
                c.append(nodes.count - 1)
            }
            chains.append(c + [p.1]); tagged.append(tag)
        }
        var before = [[Int]](repeating: [], count: nodes.count), after = before
        for c in chains { for i in 1..<c.count { before[c[i]].append(c[i - 1]); after[c[i - 1]].append(c[i]) } }

        // 3. Who stands beside whom.
        var rows = [[Int]](repeating: [], count: (nodes.map(\.layer).max() ?? 0) + 1), seen = [Bool](repeating: false, count: nodes.count)
        func visit(_ first: Int) {
            var todo = [first]
            while let v = todo.popLast() { if seen[v] { continue }; seen[v] = true; rows[nodes[v].layer].append(v); todo += after[v].reversed() }
        }
        for v in 0..<n where before[v].isEmpty { visit(v) }
        for v in nodes.indices { visit(v) }
        untangle(&rows, before, after)

        // 4. How far across: everything close to what it is tied to, with enough room between neighbours.
        var x = [CGFloat](repeating: 0, count: nodes.count)
        func apart(_ a: Int, _ b: Int) -> CGFloat { nodes[a].hi + nodes[b].lo + (nodes[a].box >= 0 && nodes[b].box >= 0 ? Self.gap : Self.near) }
        /// An arrow keeps to the end that has fewer others, so that it bends once, where they part.
        func bend(_ v: Int, _ up: Bool, _ down: Bool) -> CGFloat {
            let a = before[v][0], b = after[v][0]
            guard up, down else { return up ? x[a] : x[b] }
            let s = CGFloat(after[a].count) - 0.98, t = CGFloat(before[b].count) - 0.98
            return (x[a] * t + x[b] * s) / (s + t)
        }
        func settle(_ row: [Int], _ up: Bool, _ down: Bool) {
            var steps: [CGFloat] = [0]; for i in 1..<max(1, row.count) { steps.append(steps[i - 1] + apart(row[i - 1], row[i])) }
            var blocks: [(sum: CGFloat, weight: CGFloat, count: Int)] = []           // the nearest places in this order, all at once
            for (i, v) in row.enumerated() {
                let ties = (up ? before[v] : []) + (down ? after[v] : []), wish = ties.isEmpty ? x[v] : nodes[v].box < 0 ? bend(v, up, down) : ties.reduce(CGFloat(0)) { $0 + x[$1] } / CGFloat(ties.count)
                let weight: CGFloat = ties.isEmpty ? 0.1 : nodes[v].box < 0 ? 3 : 1
                blocks.append(((wish - steps[i]) * weight, weight, 1))
                while blocks.count > 1 {
                    let b = blocks[blocks.count - 1], a = blocks[blocks.count - 2]
                    guard a.sum / a.weight > b.sum / b.weight else { break }
                    blocks.removeLast(2); blocks.append((a.sum + b.sum, a.weight + b.weight, a.count + b.count))
                }
            }
            var i = 0
            for b in blocks { for _ in 0..<b.count { x[row[i]] = b.sum / b.weight + steps[i]; i += 1 } }
        }
        for row in rows { settle(row, false, false) }
        for _ in 0..<5 { for row in rows.dropFirst() { settle(row, true, false) }; for row in rows.dropLast().reversed() { settle(row, false, true) } }
        for _ in 0..<3 { for row in rows { settle(row, true, true) } }

        // 5. Where arrows leave and arrive: side by side, in the order of where they go.
        var leave = [CGFloat](repeating: 0, count: chains.count), arrive = leave
        for v in 0..<n {
            let half = across(sizes[group[v]]) / 2 - Self.corner(d.boxes[group[v]].kind, sizes[group[v]]) - 1
            func spread(_ ks: [Int], _ to: (Int) -> CGFloat, _ put: (Int, CGFloat) -> Void) {
                let ks = ks.sorted { (to($0), $0) < (to($1), $1) }, step = ks.count > 1 ? min(20, 2 * half / CGFloat(ks.count - 1)) : 0
                for (i, k) in ks.enumerated() { put(k, x[v] + (CGFloat(i) - CGFloat(ks.count - 1) / 2) * step) }
            }
            spread(e.indices.filter { e[$0].0 == v }, { x[chains[$0][1]] }) { leave[$0] = $1 }
            spread(e.indices.filter { e[$0].1 == v }, { x[chains[$0][chains[$0].count - 2]] }) { arrive[$0] = $1 }
        }
        func side(_ k: Int, _ i: Int) -> CGFloat { i == 0 ? leave[k] : i == chains[k].count - 1 ? arrive[k] : x[chains[k][i]] }

        // 6. How far along. The farther an arrow has to go across, the more room it gets for that.
        let thick = rows.map { $0.map { nodes[$0].thick }.max() ?? 0 }
        var far = [CGFloat](repeating: 0, count: rows.count)
        for (k, c) in chains.enumerated() { for i in 1..<c.count { let r = nodes[c[i]].layer; far[r] = max(far[r], abs(side(k, i) - side(k, i - 1))) } }
        var start: [CGFloat] = [0]
        for r in 1..<max(1, rows.count) { start.append(start[r - 1] + thick[r - 1] + min(110, (fold == 2 ? 28 : 44) + far[r] * 0.12)) }

        // 7. All of it from 0, 0, and turned if it goes to the right.
        let left = nodes.indices.map { x[$0] - nodes[$0].lo }.min() ?? 0, right = nodes.indices.map { x[$0] + nodes[$0].hi }.max() ?? 0, long = start.last! + thick.last!
        func point(_ c: CGFloat, _ a: CGFloat) -> CGPoint { flat ? CGPoint(x: a, y: c - left) : CGPoint(x: c - left, y: a) }
        func rect(_ c: CGFloat, _ a: CGFloat, _ s: CGSize) -> CGRect { CGRect(origin: point(c, a), size: s) }
        func middle(_ v: Int) -> CGFloat { start[nodes[v].layer] + thick[nodes[v].layer] / 2 }
        var out = Piece(size: flat ? CGSize(width: long, height: right - left) : CGSize(width: right - left, height: long))
        for v in 0..<n { let s = sizes[group[v]]; out.boxes.append((group[v], rect(x[v] - across(s) / 2, middle(v) - along(s) / 2, s))) }
        for (k, c) in chains.enumerated() {
            var p = [point(leave[k], middle(c[0]) + along(sizes[group[c[0]]]) / 2)]
            func go(_ q: CGPoint) { if let l = p.last, hypot(l.x - q.x, l.y - q.y) > 0.01 { p.append(q) } }
            for i in 1..<c.count {
                let r = nodes[c[i]].layer, tip: CGFloat = 9          // the head of an arrow stands straight
                let a0 = start[r - 1] + thick[r - 1] + (back[k] && i == 1 ? tip : 0), a1 = start[r] - (!back[k] && i == c.count - 1 ? tip : 0), c0 = side(k, i - 1), c1 = side(k, i)
                go(point(c0, a0))
                if abs(c0 - c1) > 0.01 { for s in 1..<14 { let t = CGFloat(s) / 14, u = t * t * (3 - 2 * t), w = 1.5 * t * (1 - t) + t * t * t; go(point(c0 + (c1 - c0) * u, a0 + (a1 - a0) * w)) } }
                go(point(c1, a1))
            }
            let last = c.last!; go(point(arrive[k], middle(last) - along(sizes[group[last]]) / 2))
            out.lines.append((arrows[k], back[k] ? p.reversed() : p))
            if tagged[k] >= 0, let l = labels[arrows[k]]?.rect.size { out.texts.append((arrows[k], rect(x[tagged[k]] + 7, middle(tagged[k]) - along(l) / 2, l))) }
        }
        for k in own {
            let v = local[d.arrows[k].from]!, s = sizes[group[v]], c = x[v] + across(s) / 2, a = middle(v)
            out.lines.append((k, [point(c, a - 9), point(c + 16, a - 9), point(c + 20, a - 5), point(c + 20, a + 5), point(c + 16, a + 9), point(c, a + 9)]))
            if let l = labels[k]?.rect.size { out.texts.append((k, rect(c + 27, a - along(l) / 2, l))) }
        }
        return out
    }

    /// Few crossings: each layer by the middle of what it is tied to in the one beside it, down and up again, and the best of all that is kept.
    private func untangle(_ rows: inout [[Int]], _ before: [[Int]], _ after: [[Int]]) {
        var place = [Int](repeating: 0, count: before.count)
        func number(_ r: [Int]) { for (i, v) in r.enumerated() { place[v] = i } }
        rows.forEach(number)
        func crossings(_ rows: [[Int]]) -> Int {
            var sum = 0
            for r in rows.indices.dropLast() {
                let size = rows[r + 1].count; var tree = [Int](repeating: 0, count: size + 1), all = 0
                for v in rows[r] {
                    let to = after[v].map { place[$0] }
                    for t in to { var i = t + 1, s = 0; while i > 0 { s += tree[i]; i -= i & -i }; sum += all - s }
                    for t in to { all += 1; var i = t + 1; while i <= size { tree[i] += 1; i += i & -i } }
                }
            }
            return sum
        }
        var best = rows, least = crossings(rows), idle = 0
        for turn in 0..<14 where least > 0 && idle < 5 {
            let down = turn % 2 == 0, ties = down ? before : after
            for r in down ? Array(rows.indices.dropFirst()) : Array(rows.indices.dropLast().reversed()) {
                let keyed = rows[r].enumerated().map { i, v -> (Double, Int, Int) in (ties[v].isEmpty ? Double(i) : Double(ties[v].reduce(0) { $0 + place[$1] }) / Double(ties[v].count), turn % 4 < 2 ? i : -i, v) }
                rows[r] = keyed.sorted { ($0.0, $0.1) < ($1.0, $1.1) }.map(\.2); number(rows[r])
            }
            let now = crossings(rows)
            if now < least { least = now; best = rows; idle = 0 } else { idle += 1 }
        }
        rows = best; rows.forEach(number)
        // Two neighbours change places if that helps.
        func tangled(_ a: Int, _ b: Int) -> Int {
            var s = 0
            for t in [before, after] { for i in t[a] { for j in t[b] { if place[i] > place[j] { s += 1 } else if place[i] < place[j] { s -= 1 } } } }
            return s
        }
        for _ in 0..<4 where least > 0 {
            var better = false
            for r in rows.indices { for i in rows[r].indices.dropLast() where tangled(rows[r][i], rows[r][i + 1]) > 0 { rows[r].swapAt(i, i + 1); place[rows[r][i]] = i; place[rows[r][i + 1]] = i + 1; better = true } }
            if !better { break }
        }
    }

    // MARK: in a circle

    /// Clockwise from the top, for what comes round again. It grows until nothing touches; nothing if that does not help, and then it is done in layers.
    func circle() -> Piece? {
        let n = sizes.count
        guard (2...12).contains(n), !d.arrows.contains(where: { $0.from == $0.to }), Set(d.arrows.map { [$0.from, $0.to] }).count == d.arrows.count else { return nil }
        let wide = sizes.map(\.width).max() ?? 0, tall = sizes.map(\.height).max() ?? 0
        var ry = max(tall * 1.4, 90), rx = max(wide * 0.9, 120)
        for _ in 0..<16 { if let p = ring(rx, ry) { return p }; rx *= 1.14; ry *= 1.14 }
        return nil
    }
    private func ring(_ rx: CGFloat, _ ry: CGFloat) -> Piece? {
        let n = sizes.count
        let boxes = (0..<n).map { i -> CGRect in
            let a = 2 * Double.pi * Double(i) / Double(n) - Double.pi / 2, s = sizes[i]
            return CGRect(x: rx * CGFloat(cos(a)) - s.width / 2, y: ry * CGFloat(sin(a)) - s.height / 2, width: s.width, height: s.height)
        }
        for i in 0..<n { for j in 0..<i where boxes[i].insetBy(dx: -18, dy: -18).intersects(boxes[j]) { return nil } }
        var lines: [[CGPoint]] = []
        for a in d.arrows {
            let r = boxes[a.from], q = boxes[a.to], dx = q.midX - r.midX, dy = q.midY - r.midY, long = max(1, hypot(dx, dy))
            // There and back again are two lines.
            let twin: CGFloat = d.arrows.contains { $0.from == a.to && $0.to == a.from } ? 9 : 0, ox = -dy / long * twin, oy = dx / long * twin
            let p = Self.rim(r, Self.corner(d.boxes[a.from].kind, r.size), dx, dy, ox, oy), t = Self.rim(q, Self.corner(d.boxes[a.to].kind, q.size), -dx, -dy, ox, oy)
            guard hypot(p.x - t.x, p.y - t.y) > 34 else { return nil }
            for i in 0..<n where i != a.from && i != a.to { if Self.hits(p, t, boxes[i].insetBy(dx: -8, dy: -8)) { return nil } }
            if Self.hits(p, t, r.insetBy(dx: 1, dy: 1)) || Self.hits(p, t, q.insetBy(dx: 1, dy: 1)) { return nil }
            lines.append([p, t])
        }
        var texts: [(Int, CGRect)] = []
        for (k, l) in lines.enumerated() {
            guard let s = labels[k]?.rect.size else { continue }
            let a = l[0], b = l[1], long = hypot(b.x - a.x, b.y - a.y), nx = -(b.y - a.y) / long, ny = (b.x - a.x) / long
            var found: CGRect?
            search: for t in [0.5, 0.4, 0.6, 0.3, 0.7] as [CGFloat] { for way in [-1, 1] as [CGFloat] {
                let off = abs(nx) * s.width / 2 + abs(ny) * s.height / 2 + 7
                let r = CGRect(x: a.x + (b.x - a.x) * t + nx * off * way - s.width / 2, y: a.y + (b.y - a.y) * t + ny * off * way - s.height / 2, width: s.width, height: s.height)
                let free = r.insetBy(dx: -4, dy: -4)
                if !boxes.contains(where: free.intersects), !texts.contains(where: { free.intersects($0.1) }), !lines.contains(where: { Self.hits($0[0], $0[1], free) }) { found = r; break search }
            } }
            guard let found else { return nil }
            texts.append((k, found))
        }
        let all = (boxes + texts.map(\.1)).reduce(boxes[0]) { $0.union($1) }
        func move(_ r: CGRect) -> CGRect { r.offsetBy(dx: -all.minX, dy: -all.minY) }
        return Piece(size: all.size, boxes: boxes.enumerated().map { ($0, move($1)) }, lines: lines.enumerated().map { ($0, $1.map { CGPoint(x: $0.x - all.minX, y: $0.y - all.minY) }) }, texts: texts.map { ($0.0, move($0.1)) })
    }
    /// Where a line from the middle leaves the box, but never at a corner, where the box is round.
    static func rim(_ r: CGRect, _ corner: CGFloat, _ dx: CGFloat, _ dy: CGFloat, _ ox: CGFloat, _ oy: CGFloat) -> CGPoint {
        func hold(_ v: CGFloat, _ half: CGFloat) -> CGFloat { let h = max(0, half - corner); return max(-h, min(h, v)) }
        let w = r.width / 2, h = r.height / 2
        if abs(dx) * h > abs(dy) * w { return CGPoint(x: r.midX + (dx > 0 ? w : -w), y: r.midY + hold(dy / abs(dx) * w + oy, h)) }
        return CGPoint(x: r.midX + hold(dx / max(0.001, abs(dy)) * h + ox, w), y: r.midY + (dy > 0 ? h : -h))
    }
    static func hits(_ a: CGPoint, _ b: CGPoint, _ r: CGRect) -> Bool {
        var t0: CGFloat = 0, t1: CGFloat = 1
        for (p, d, lo, hi) in [(a.x, b.x - a.x, r.minX, r.maxX), (a.y, b.y - a.y, r.minY, r.maxY)] {
            if abs(d) < 1e-9 { if p < lo || p > hi { return false }; continue }
            let u = (lo - p) / d, v = (hi - p) / d
            t0 = max(t0, min(u, v)); t1 = min(t1, max(u, v))
            if t0 > t1 { return false }
        }
        return true
    }
}
