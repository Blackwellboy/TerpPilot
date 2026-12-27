import CoreGraphics
import Foundation
import Testing
@testable import TerpCore

/// The same numbers in every run, so that a failure can be looked at again.
private struct DiagramDice: RandomNumberGenerator {
    var s: UInt64
    mutating func next() -> UInt64 { s ^= s << 13; s ^= s >> 7; s ^= s << 17; return s }
}
private func diagramOf(_ json: String) throws -> Diagram { try Diagram(try #require(Step.parse(json)).raw) }
private func randomDiagram(_ seed: UInt64, most: Int = 14) -> Diagram {
    var g = DiagramDice(s: seed &* 0x9E3779B97F4A7C15 | 1)
    let words = ["Order", "Customer asks for the money back", "Pay", "Internationalisierungsbeauftragter", "Check", "Is it within thirty days?", "Database", "注文を確認する", "Ship it", "Supercalifragilisticexpialidocious-and-then-some-more-letters"]
    let kinds: [Diagram.Kind] = [.step, .start, .end, .choice, .data, .person, .note], n = Int.random(in: 1...most, using: &g)
    let boxes = (0..<n).map { Diagram.Box(id: "\($0)", text: words.randomElement(using: &g)! + " \($0)", kind: kinds.randomElement(using: &g)!) }
    var arrows: [Diagram.Arrow] = []
    for _ in 0..<Int.random(in: 0...(n * 3 / 2), using: &g) {
        let a = Diagram.Arrow(from: Int.random(in: 0..<n, using: &g), to: Int.random(in: 0..<n, using: &g), text: ["", "", "yes", "no", "after thirty days or more"].randomElement(using: &g)!)
        if !arrows.contains(where: { $0.from == a.from && $0.to == a.to }) { arrows.append(a) }
    }
    return Diagram(title: ["", "How it works", "A very long title that has to be put on more than one line because it never ends, or so it seems"].randomElement(using: &g)!, boxes: boxes, arrows: arrows, way: [.down, .right, .circle].randomElement(using: &g)!)
}
private extension CGRect { func holds(_ r: CGRect) -> Bool { r.minX >= minX - 0.01 && r.minY >= minY - 0.01 && r.maxX <= maxX + 0.01 && r.maxY <= maxY + 0.01 } }
/// Everything that must hold for any picture, as a list of what is wrong.
private func diagramFaults(_ d: Diagram, _ p: DiagramPicture) -> [String] {
    var bad: [String] = []
    let canvas = CGRect(origin: .zero, size: p.size)
    if p.boxes.count != d.boxes.count { bad.append("boxes are missing") }
    if p.lines.count != d.arrows.count { bad.append("arrows are missing") }
    for (i, b) in p.boxes.enumerated() {
        if !canvas.holds(b.rect) { bad.append("box \(i) is outside") }
        if !b.rect.insetBy(dx: 5, dy: 5).holds(b.words.rect) { bad.append("the words of \(i) run out of the box") }
        if b.words.rows.joined().filter({ $0 != " " }) != d.boxes[i].text.filter({ $0 != " " }) { bad.append("words of \(i) are lost") }
        for (j, c) in p.boxes.enumerated().prefix(i) where b.rect.insetBy(dx: -4, dy: -4).intersects(c.rect) { bad.append("\(i) and \(j) overlap") }
        if let t = p.title, t.rect.intersects(b.rect) { bad.append("the title lies on \(i)") }
    }
    func onEdge(_ q: CGPoint, _ b: DiagramPicture.Box) -> Bool {
        let r = b.rect, near: CGFloat = 0.6
        let sides = (abs(q.x - r.minX) < near || abs(q.x - r.maxX) < near) && q.y >= r.minY + b.corner - near && q.y <= r.maxY - b.corner + near
        let ends = (abs(q.y - r.minY) < near || abs(q.y - r.maxY) < near) && q.x >= r.minX + b.corner - near && q.x <= r.maxX - b.corner + near
        return sides || ends
    }
    let texts = p.lines.compactMap(\.words)
    if texts.count != d.arrows.filter({ !$0.text.isEmpty }).count { bad.append("words of arrows are missing") }
    for (k, l) in p.lines.enumerated() {
        if l.from != d.arrows[k].from || l.to != d.arrows[k].to { bad.append("arrow \(k) has changed") }
        guard let a = l.points.first, let z = l.points.last, l.points.count > 1 else { bad.append("arrow \(k) is nothing"); continue }
        if !onEdge(a, p.boxes[l.from]) || !onEdge(z, p.boxes[l.to]) { bad.append("arrow \(k) does not end at its boxes") }
        for (q, r) in zip(l.points, l.points.dropFirst()) {
            if !canvas.contains(q) || !canvas.contains(r) { bad.append("arrow \(k) leaves the picture"); break }
            // Sampled closely, so that no box is jumped over.
            for s in 0...8 {
                let t = CGFloat(s) / 8, m = CGPoint(x: q.x + (r.x - q.x) * t, y: q.y + (r.y - q.y) * t)
                for (i, b) in p.boxes.enumerated() where b.rect.insetBy(dx: 0.8, dy: 0.8).contains(m) { bad.append("arrow \(k) runs through box \(i)") }
                for w in texts where w.rect.contains(m) { bad.append("arrow \(k) runs through the words \(w.rows)") }
            }
        }
    }
    for (i, w) in texts.enumerated() {
        if !canvas.holds(w.rect) { bad.append("words outside") }
        if texts.prefix(i).contains(where: { $0.rect.intersects(w.rect) }) { bad.append("words on words") }
        if p.boxes.contains(where: { $0.rect.intersects(w.rect) }) { bad.append("words on a box") }
    }
    return Array(Set(bad)).sorted()
}
private final class DiagramWall: @unchecked Sendable { var got: [DiagramBoard.Order] = [], can = true, ways: [() throws -> Void] = [] }
private func wall() -> (DiagramKnack, DiagramWall, Moment) {
    let b = DiagramBoard(), w = DiagramWall(); b.open = { w.got.append($0); return w.can }
    return (DiagramKnack(board: b), w, Moment(store: temporary(), keep: { w.ways.append($0) }))
}
private let refund = #"{"do":"diagram","title":"Refund","boxes":[{"id":"a","text":"Ask","kind":"start"},{"id":"b","text":"In time?","kind":"decision"},{"id":"c","text":"Pay"},{"id":"d","text":"Refuse"}],"arrows":[{"from":"a","to":"b"},{"from":"b","to":"c","text":"yes"},{"from":"b","to":"d","text":"no"}],"way":"down"}"#

@Suite struct DiagramReading {
    @Test func asAsked() throws {
        let d = try diagramOf(refund)
        #expect(d.title == "Refund" && d.boxes.map(\.kind) == [.start, .choice, .step, .step] && d.way == .down)
        #expect(d.arrows == [.init(from: 0, to: 1), .init(from: 1, to: 2, text: "yes"), .init(from: 1, to: 3, text: "no")])
        #expect(try diagramOf(d.line) == d)
    }
    @Test func patient() throws {
        let words = try diagramOf(#"{"do":"diagram","boxes":["Seed","Plant","Flower"]}"#)
        #expect(words.arrows.count == 2 && words.way == .right)
        #expect(try diagramOf(#"{"boxes":["A","B"],"arrows":[]}"#).arrows.isEmpty)
        let typed = try diagramOf(#"{"nodes":[{"id":1,"label":"One"},{"id":2,"label":"Two"}],"edges":["1 -> 2: then",{"source":2,"target":"one"}],"direction":"LR"}"#)
        #expect(typed.arrows == [.init(from: 0, to: 1, text: "then"), .init(from: 1, to: 0)] && typed.way == .right)
        #expect(try diagramOf(#"{"arrows":["Egg -> Hen","Hen -> Egg"],"way":"circle"}"#).boxes.map(\.text) == ["Egg", "Hen"])
        #expect(try diagramOf(#"{"boxes":["A","B","C"],"arrows":[{"from":"A","to":["B","C"]},["A","B"]]}"#).arrows.count == 2)
        #expect(try diagramOf(#"{"boxes":["A"],"arrows":[{"from":"A","to":"A","text":"x"},{"from":"A","to":"A","text":"y"}]}"#).arrows == [.init(from: 0, to: 0, text: "x / y")])
    }
    @Test(arguments: [#"{"do":"diagram"}"#, #"{"boxes":[]}"#, #"{"boxes":[{"kind":"step"}]}"#, #"{"boxes":["A"],"arrows":[{"from":"A","to":"Z"}]}"#, #"{"boxes":["A"],"arrows":["A and B"]}"#, #"{"boxes":["A"],"arrows":[7]}"#, #"{"boxes":[{"id":"a","text":"x"},{"id":"a","text":"y"}]}"#])
    func refused(_ t: String) { #expect(throws: Trouble.self) { try diagramOf(t) } }
    @Test func limits() throws {
        #expect(throws: Trouble.self) { try Diagram(["boxes": (0..<41).map { "Box \($0)" }]) }
        #expect(throws: Trouble.self) { try Diagram(["boxes": ["A", "B"], "arrows": (0..<81).map { ["from": "A", "to": "B", "text": "\($0)"] }]) }
        #expect(try Diagram(["boxes": [String(repeating: "word ", count: 90)]]).boxes[0].text.count <= Diagram.most.text)
        #expect(try Diagram(["boxes": ["a\u{202E}b\u{7}c\nd"]]).boxes[0].text == "abc d")
        #expect(try Diagram(["boxes": ["**<b>hi</b>** [x](http://a.b)"]]).boxes[0].text == "**<b>hi</b>** [x](http://a.b)")
    }
    @Test func aloud() throws {
        #expect(try diagramOf(refund).spoken == "Refund. 4 boxes. 1: Ask. Leads to In time?. 2: In time?, a choice. Leads yes: to Pay, and no: to Refuse. 3: Pay. 4: Refuse.")
        let round = try diagramOf(#"{"arrows":["A -> B","B -> C","C -> A"]}"#)
        #expect(round.order == [0, 1, 2])
    }
}

@Suite struct DiagramLayout {
    @Test func random() {
        for seed in 1...260 as ClosedRange<UInt64> {
            let d = randomDiagram(seed), bad = diagramFaults(d, d.layout())
            #expect(bad.isEmpty, "seed \(seed), \(d.way): \(bad.prefix(4)) \(d.line.prefix(700))")
        }
    }
    @Test func large() {
        for seed in 300...312 as ClosedRange<UInt64> { let d = randomDiagram(seed, most: 40), bad = diagramFaults(d, d.layout()); #expect(bad.isEmpty, "seed \(seed): \(bad.prefix(4))") }
    }
    @Test func same() { for seed in 1...25 as ClosedRange<UInt64> { let d = randomDiagram(seed, most: 30); #expect(d.layout() == d.layout()) } }
    @Test func ways() throws {
        var d = try diagramOf(#"{"boxes":["A","B","C"],"way":"down"}"#)
        let down = d.layout().boxes.map(\.rect); d.way = .right
        let right = d.layout().boxes.map(\.rect); d.way = .circle; d.arrows.append(.init(from: 2, to: 0))
        let round = d.layout().boxes.map(\.rect)
        #expect(down[0].maxY < down[1].minY && down[1].maxY < down[2].minY && abs(down[0].midX - down[2].midX) < 0.01)
        #expect(right[0].maxX < right[1].minX && right[1].maxX < right[2].minX && abs(right[0].midY - right[2].midY) < 0.01)
        #expect(round[1].midX > round[0].midX && round[2].midX < round[0].midX && round[0].midY < round[1].midY)          // clockwise
    }
    @Test func straight() throws {                           // a chain is one straight line, also with words on it
        let p = try diagramOf(#"{"boxes":["A","B","C"],"arrows":[["A","B","first of all"],["B","C"]],"way":"down"}"#).layout()
        for l in p.lines { #expect(Set(l.points.map { Int($0.x.rounded()) }).count == 1) }
    }
    @Test func noNeedlessCrossing() throws {
        let p = try diagramOf(#"{"arrows":["R -> A","R -> B","A -> C","B -> D","A -> D","B -> C","C -> E","D -> F"]}"#).layout(), q = try diagramOf(#"{"boxes":["A","B","X","Y"],"arrows":["A -> Y","B -> X"],"way":"down"}"#).layout()
        #expect(p.boxes.count == 7); #expect((q.boxes[0].rect.midX < q.boxes[1].rect.midX) == (q.boxes[3].rect.midX < q.boxes[2].rect.midX))
    }
    @Test func ownFont() throws {                            // the view's font is wider: still nothing runs out
        let d = randomDiagram(7), wide = Letters { t, s, _ in CGFloat(t.count) * s * 0.9 }
        #expect(diagramFaults(d, d.layout(wide)).isEmpty)
    }
    @Test func turns() throws {
        let p = try diagramOf(refund).layout()
        #expect(p.boxes[0].turn == 0 && p.boxes.allSatisfy { $0.turn < 1 } && p.lines.allSatisfy { $0.turn > max(p.boxes[$0.from].turn, p.boxes[$0.to].turn) })
        #expect(DiagramPicture.shown(1, 0.8) == 0 && DiagramPicture.shown(1, 1) == 1 && DiagramPicture.shown(0, 0.1) == 0.5 && DiagramPicture.shown(0, 0) == 0)
        #expect(p.scale(in: CGSize(width: 10, height: 10)) == 0.55 && p.scale(in: .zero) == 1)
        let h = try #require(DiagramPicture.head([CGPoint(x: 0, y: 0), CGPoint(x: 0, y: 50)])); #expect(h.0.y == 41 && h.1.y == 41 && h.0.x == -h.1.x)
    }
    @Test func quick() {
        var g = DiagramDice(s: 77)
        let boxes = (0..<40).map { Diagram.Box(id: "\($0)", text: "A step with number \($0)") }
        let arrows = (1..<40).map { Diagram.Arrow(from: Int.random(in: max(0, $0 - 6)..<$0, using: &g), to: $0, text: $0 % 4 == 0 ? "yes" : "") } + (0..<20).map { Diagram.Arrow(from: $0, to: $0 + 11) }
        let d = Diagram(title: "Large", boxes: boxes, arrows: arrows)
        let best = (0..<7).map { _ -> Double in let t = Date(); _ = d.layout(); return Date().timeIntervalSince(t) * 1000 }.min()!
        print("40 boxes, 59 arrows: \(best) ms"); #expect(diagramFaults(d, d.layout()).isEmpty)
        #if DEBUG
        #expect(best < 400)                                  // without the optimiser, on a machine that may be busy
        #else
        #expect(best < 50)
        #endif
    }
}

@Suite struct DiagramEye {
    /// `TERP_DIAGRAMS=folder`: writes some as SVG, to be looked at.
    @Test func forTheEye() throws {
        guard let to = ProcessInfo.processInfo.environment["TERP_DIAGRAMS"] else { return }
        let all = [refund, #"{"title":"How a rocket gets to orbit","way":"circle","arrows":["Launch -> Gravity turn","Gravity turn -> Main engine cut-off: at 70 km","Main engine cut-off -> Coast","Coast -> Circularise","Circularise -> Launch: again"]}"#, #"{"title":"Web shop","boxes":[{"id":"u","text":"Customer","kind":"person"},{"id":"w","text":"Web shop"},{"id":"c","text":"Cache","kind":"data"},{"id":"d","text":"Database","kind":"data"},{"id":"p","text":"Payment provider"},{"id":"m","text":"Mail with the receipt","kind":"end"}],"arrows":[["u","w","orders"],["w","c","asks first"],["c","d","if missing"],["d","c"],["w","p","charges"],["p","w","result"],["p","m"],["w","m"],["w","w","retries"]],"way":"right"}"#].map { try! diagramOf($0) } + [randomDiagram(303, most: 40), randomDiagram(11), randomDiagram(12)]
        for (i, d) in all.enumerated() {
            let p = d.layout(); var s = "<svg xmlns='http://www.w3.org/2000/svg' width='\(p.size.width)' height='\(p.size.height)' font-family='DejaVu Sans' text-anchor='middle'><rect width='100%' height='100%' fill='white'/>"
            func put(_ w: DiagramPicture.Words) { for (n, r) in w.rows.enumerated() { let m = w.middle(n); s += "<text x='\(m.x)' y='\(m.y + w.size * 0.35)' font-size='\(w.size * 0.9)'>\(r)</text>" } }
            for l in p.lines { s += "<polyline fill='none' stroke='gray' stroke-width='1.5' points='" + l.points.map { "\($0.x),\($0.y)" }.joined(separator: " ") + "'/>"; if let h = DiagramPicture.head(l.points) { s += "<polygon points='\(l.points.last!.x),\(l.points.last!.y) \(h.0.x),\(h.0.y) \(h.1.x),\(h.1.y)'/>" }; l.words.map(put) }
            for b in p.boxes { s += "<rect x='\(b.rect.minX)' y='\(b.rect.minY)' width='\(b.rect.width)' height='\(b.rect.height)' rx='\(b.corner)' fill='#eef' stroke='black'/>"; put(b.words) }
            p.title.map(put); try Data((s + "</svg>").utf8).write(to: URL(fileURLWithPath: to).appendingPathComponent("d\(i).svg"))
        }
    }
}

@Suite struct DiagramAsked {
    @Test func nothingWithoutOne() {
        let (k, _, _) = wall()
        for t in ["close the diagram", "make it bigger", "make the diagram bigger", "show me the diagram again", "copy the diagram"] { #expect(k.asked(t, t) == nil) }
    }
    @Test func about() throws {
        let (k, w, m) = wall()
        #expect(try k.serve(Step.parse(refund)!, m) == "Here is the diagram: Refund.")
        #expect(w.got == [.draw(try diagramOf(refund))] && k.facts(m).contains(#""In time?""#))
        for (t, a) in [("close the diagram", "close"), ("hide that flowchart", "close"), ("make it bigger", "bigger"), ("make it a little bigger", "bigger"), ("make the diagram a lot smaller", "smaller"), ("zoom in on the diagram", "bigger"), ("copy the diagram as a picture", "copy"), ("save the diagram", "pdf"), ("save the flow chart as a picture", "png"), ("export the diagram as pdf", "pdf"), ("show me the diagram again", "again")] {
            #expect(k.asked(t, t) == ["do": "diagram", "act": a], "\(t)")
        }
        for t in ["close it", "close the window", "make the text bigger", "make it bigger and red", "copy it", "close the chart", "save the diagram to my desktop", "draw me a diagram of a rocket", "make it simpler", "bigger", "search for the diagram", "open diagram", "close the diagram and open mail", "delete the diagram", "click close the diagram"] { #expect(k.asked(t, t) == nil, "\(t)") }
    }
    @Test func undone() throws {
        let (k, w, m) = wall(), first = Step.parse(refund)!, other = Step.parse(#"{"do":"diagram","boxes":["X"],"arrows":[]}"#)!
        _ = try k.serve(first, m); #expect(try k.serve(other, m) == "Here is the diagram.")
        try w.ways.removeLast()(); #expect(k.board.now?.title == "Refund")
        _ = try k.serve(Step(["do": "diagram", "act": "close"]), m); #expect(k.board.now == nil && k.facts(m).isEmpty && w.got.last == .close)
        #expect(k.asked("show the diagram again", "") == ["do": "diagram", "act": "again"] && k.asked("make it bigger", "") == nil)
        try w.ways.removeLast()(); #expect(k.board.now?.title == "Refund")
        k.board.gone(); #expect(throws: Trouble.self) { try k.serve(Step(["do": "diagram", "act": "close"]), m) }
        _ = try k.serve(Step(["do": "diagram", "act": "again"]), m); #expect(k.board.now != nil)
    }
    @Test func honest() throws {
        let (k, w, m) = wall(); _ = try k.serve(Step.parse(refund)!, m); w.can = false
        #expect(try k.serve(Step(["do": "diagram", "act": "bigger"]), m) == "It can't get any bigger.")
        for a in ["close", "copy", "pdf", "explode"] { #expect(throws: Trouble.self) { try k.serve(Step(["do": "diagram", "act": a]), m) } }
        #expect(throws: Trouble.self) { try k.serve(Step(["do": "diagram", "boxes": ["other"]]), m) }
        #expect(k.board.now?.title == "Refund")
        #expect(throws: Trouble.self) { try DiagramKnack().serve(Step.parse(refund)!, m) }          // practice, and the user's own board
        #expect(throws: Trouble.self) { try DiagramKnack(board: DiagramBoard()).serve(Step.parse(refund)!, m) }
    }
}
