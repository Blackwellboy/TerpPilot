import AppKit
import SwiftUI
import TerpCore
import UniformTypeIdentifiers

/// The colours of a diagram, on dark and on light. Lime is where it begins and ends, amber is a choice.
struct DiagramPaper {
    let back: Color, ink: Color, dim: Color, hair: Color, fill: Color, lime: Color, amber: Color, line: Color
    static let dark = DiagramPaper(back: Look.deep, ink: Look.ink, dim: Look.dim, hair: Color.white.opacity(0.22), fill: Color(red: 0.094, green: 0.102, blue: 0.082), lime: Look.lime, amber: Look.amber, line: Look.off)
    static let light = DiagramPaper(back: Color(red: 0.988, green: 0.99, blue: 0.98), ink: Color(red: 0.09, green: 0.1, blue: 0.075), dim: Color(red: 0.34, green: 0.36, blue: 0.31), hair: Color.black.opacity(0.24), fill: Color.white, lime: Color(red: 0.27, green: 0.5, blue: 0.02), amber: Color(red: 0.7, green: 0.42, blue: 0.0), line: Color(red: 0.5, green: 0.53, blue: 0.47))
    static func of(_ s: ColorScheme) -> DiagramPaper { s == .dark ? .dark : .light }
}

@MainActor @Observable final class DiagramModel {
    var diagram: Diagram?
    var picture = DiagramPicture()
    var zoom: CGFloat = 1
    var began = Date()
    var note = ""
    var lasts: Double { min(2.6, 0.5 + 0.2 * Double(picture.boxes.count)) }
}

/// Draws what `Diagram.layout` has placed. All text is drawn letter by letter as it is, never read as markup.
private enum DiagramBrush {
    static func draw(_ c: GraphicsContext, _ p: DiagramPicture, _ paper: DiagramPaper, _ now: Double) {
        if let t = p.title { words(c, t, paper.ink) }
        for l in p.lines { line(c, l, paper, DiagramPicture.shown(l.turn, now)) }
        for b in p.boxes { box(c, b, paper, DiagramPicture.shown(b.turn, now)) }
    }
    private static func words(_ c: GraphicsContext, _ w: DiagramPicture.Words, _ tone: Color) {
        let font: Font = .system(size: w.size, weight: w.bold ? .medium : .regular)
        for i in w.rows.indices {
            let t: Text = Text(verbatim: w.rows[i]).font(font).foregroundStyle(tone)
            c.draw(t, at: w.middle(i), anchor: .center)
        }
    }
    private static func line(_ c: GraphicsContext, _ l: DiagramPicture.Line, _ paper: DiagramPaper, _ part: Double) {
        guard part > 0, let first = l.points.first, let tip = l.points.last else { return }
        var path = Path()
        path.move(to: first)
        for q in l.points.dropFirst() { path.addLine(to: q) }
        c.stroke(path.trimmedPath(from: 0, to: part), with: .color(paper.line), style: StrokeStyle(lineWidth: 1.6, lineCap: .butt, lineJoin: .round))
        var late = c
        late.opacity = max(0, part * 3 - 2)
        if let w = l.words { words(late, w, paper.dim) }
        guard let h = DiagramPicture.head(l.points) else { return }
        var head = Path()
        head.move(to: tip); head.addLine(to: h.0); head.addLine(to: h.1); head.closeSubpath()
        late.fill(head, with: .color(paper.line))
    }
    private static func shape(_ b: DiagramPicture.Box) -> Path {
        guard b.kind == .choice else { return Path(roundedRect: b.rect, cornerRadius: b.corner) }
        let r = b.rect, k = b.corner
        var p = Path()                                       // cut corners: something is decided here
        p.move(to: CGPoint(x: r.minX + k, y: r.minY)); p.addLine(to: CGPoint(x: r.maxX - k, y: r.minY))
        p.addLine(to: CGPoint(x: r.maxX, y: r.minY + k)); p.addLine(to: CGPoint(x: r.maxX, y: r.maxY - k))
        p.addLine(to: CGPoint(x: r.maxX - k, y: r.maxY)); p.addLine(to: CGPoint(x: r.minX + k, y: r.maxY))
        p.addLine(to: CGPoint(x: r.minX, y: r.maxY - k)); p.addLine(to: CGPoint(x: r.minX, y: r.minY + k))
        p.closeSubpath()
        return p
    }
    private static func box(_ c: GraphicsContext, _ b: DiagramPicture.Box, _ paper: DiagramPaper, _ part: Double) {
        guard part > 0 else { return }
        var c = c
        c.opacity = part
        c.translateBy(x: 0, y: CGFloat(1 - part) * 6)
        let path = shape(b)
        var edge = paper.hair, wide: CGFloat = 1.2
        switch b.kind {
        case .start, .end: edge = paper.lime; wide = 1.8
        case .choice: edge = paper.amber; wide = 1.8
        case .person: edge = paper.ink.opacity(0.6)
        case .step, .data, .note: break
        }
        c.fill(path, with: .color(paper.fill))
        if b.kind == .end { c.fill(path, with: .color(paper.lime.opacity(0.13))) }
        c.stroke(path, with: .color(edge), style: StrokeStyle(lineWidth: wide, dash: b.kind == .note ? [4, 3] : []))
        if b.kind == .data {                                 // the lid of a drum
            var lid = Path()
            lid.move(to: CGPoint(x: b.rect.minX, y: b.rect.minY + 8)); lid.addLine(to: CGPoint(x: b.rect.maxX, y: b.rect.minY + 8))
            c.stroke(lid, with: .color(edge), lineWidth: wide)
        }
        words(c, b.words, b.kind == .note ? paper.dim : paper.ink)
    }
}

/// The whole picture at once, for the clipboard and for files.
private struct DiagramStill: View {
    let picture: DiagramPicture, paper: DiagramPaper
    var body: some View {
        Canvas { c, _ in DiagramBrush.draw(c, picture, paper, 1) }
            .frame(width: picture.size.width, height: picture.size.height).background(paper.back)
    }
}

private struct DiagramButton: ButtonStyle {
    let paper: DiagramPaper
    func makeBody(configuration c: Configuration) -> some View {
        c.label.font(.system(size: 12.5, weight: .medium)).foregroundStyle(paper.ink).padding(.horizontal, 11).frame(minHeight: 26)
            .background(paper.ink.opacity(c.isPressed ? 0.2 : 0.09), in: .capsule).contentShape(.capsule)
    }
}

struct DiagramView: View {
    var model: DiagramModel
    var act: (DiagramBoard.Order) -> Void
    @State private var finished: Date?                       // the drawing of which picture is over
    @Environment(\.accessibilityReduceMotion) private var still
    @Environment(\.colorScheme) private var scheme
    static let bar: CGFloat = 46

    var body: some View {
        let paper = DiagramPaper.of(scheme)
        VStack(spacing: 0) {
            buttons(paper).padding(.leading, 78).padding(.trailing, 12).frame(height: Self.bar)
            GeometryReader { g in sheet(paper, g.size) }
        }
        .background(paper.back).ignoresSafeArea()
        .task(id: model.began) {
            let mine = model.began
            if !still { try? await Task.sleep(for: .seconds(model.lasts)) }
            if !Task.isCancelled { finished = mine }
        }
    }

    private func buttons(_ paper: DiagramPaper) -> some View {
        HStack(spacing: 8) {
            Text(verbatim: model.note).font(.system(size: 12.5)).foregroundStyle(paper.dim).lineLimit(1)
            Spacer(minLength: 0)
            Button(ui("Smaller", "Réduire"), systemImage: "minus") { act(.smaller) }.labelStyle(.iconOnly).keyboardShortcut("-")
            Button(ui("Bigger", "Agrandir"), systemImage: "plus") { act(.bigger) }.labelStyle(.iconOnly).keyboardShortcut("+")
            Button(ui("Copy as picture", "Copier comme image")) { act(.copy) }.keyboardShortcut("c")
            Button(ui("Save as PDF…", "Enregistrer en PDF…")) { act(.save("pdf")) }.keyboardShortcut("s")
            Button(ui("PNG…", "PNG…")) { act(.save("png")) }.accessibilityLabel(ui("Save as PNG", "Enregistrer en PNG"))
            Button(ui("Close", "Fermer")) { act(.close) }.keyboardShortcut(.cancelAction).frame(width: 0, height: 0).opacity(0).accessibilityHidden(true)          // Escape
        }
        .buttonStyle(DiagramButton(paper: paper))
    }

    private func sheet(_ paper: DiagramPaper, _ room: CGSize) -> some View {
        let p = model.picture, s = p.scale(in: room, zoom: model.zoom), done = still || finished == model.began
        let wide = p.size.width * s, tall = p.size.height * s, began = model.began, lasts = model.lasts
        return ScrollView([.horizontal, .vertical]) {
            TimelineView(.animation(minimumInterval: 1 / 60, paused: done)) { t in
                Canvas { c, _ in
                    c.scaleBy(x: s, y: s)
                    DiagramBrush.draw(c, p, paper, done ? 1 : t.date.timeIntervalSince(began) / lasts)
                }
            }
            .frame(width: wide, height: tall)
            .accessibilityElement(children: .ignore)
            .accessibilityLabel(Text(verbatim: model.diagram?.spoken ?? ""))
            .accessibilityAddTraits(.isImage)
            .frame(width: max(wide, room.width), height: max(tall, room.height))
        }
        .scrollBounceBehavior(.basedOnSize, axes: [.horizontal, .vertical])
    }
}

private final class DiagramPanel: NSPanel {
    override var canBecomeKey: Bool { true }
    override func cancelOperation(_ sender: Any?) { close() }
}

/// The window a diagram is drawn in. It stays on top and takes the keyboard only once it is clicked, so what you or Terp are typing elsewhere does not land in it.
@MainActor final class DiagramWindow: NSObject, NSWindowDelegate {
    static let shared = DiagramWindow()
    /// Is it seen in recordings and screen shares?
    var recorded = true { didSet { panel?.sharingType = recorded ? .readOnly : .none } }
    private let model = DiagramModel()
    private var panel: DiagramPanel?

    /// As this Mac draws them.
    private static let letters = Letters { s, size, bold in
        let f = NSFont.systemFont(ofSize: size, weight: bold ? .medium : .regular)
        return (s as NSString).size(withAttributes: [.font: f]).width + 0.5
    }

    func start() {
        DiagramBoard.shared.open = { o in
            if Thread.isMainThread { return MainActor.assumeIsolated { DiagramWindow.shared.take(o) } }
            return DispatchQueue.main.sync { MainActor.assumeIsolated { DiagramWindow.shared.take(o) } }
        }
    }

    func take(_ o: DiagramBoard.Order) -> Bool {
        model.note = ""
        switch o {
        case .draw(let d): return show(d)
        case .close: panel?.close(); return true
        case .bigger: return grow(1.25)
        case .smaller: return grow(0.8)
        case .copy: return copy()
        case .save(let kind): return save(kind)
        }
    }

    private func area() -> CGRect {
        let m = NSEvent.mouseLocation
        let s = panel?.screen ?? NSScreen.screens.first { $0.frame.contains(m) } ?? NSScreen.main
        return s?.visibleFrame ?? CGRect(x: 0, y: 0, width: 1280, height: 800)
    }
    private func show(_ d: Diagram) -> Bool {
        model.diagram = d; model.picture = d.layout(Self.letters); model.zoom = 1
        let a = area(), want = model.picture.size
        var w = min(a.width * 0.8, max(560, want.width)), h = min(a.height * 0.8, max(300, want.height + DiagramView.bar))
        let p = panel ?? Self.make(model) { [weak self] in _ = self?.take($0) }
        var mid = CGPoint(x: a.midX, y: a.midY + a.height * 0.04)
        if panel != nil { w = max(w, p.frame.width); h = max(h, p.frame.height); mid = CGPoint(x: p.frame.midX, y: p.frame.midY) }          // where the user has put it
        p.title = d.title.isEmpty ? ui("Diagram", "Diagramme") : d.title
        p.delegate = self; p.sharingType = recorded ? .readOnly : .none
        p.setFrame(Self.fit(CGRect(x: mid.x - w / 2, y: mid.y - h / 2, width: w, height: h), a), display: true)
        panel = p
        model.began = Date()
        p.orderFrontRegardless()
        return p.isVisible
    }
    private static func fit(_ r: CGRect, _ a: CGRect) -> CGRect {
        let w = min(r.width, a.width), h = min(r.height, a.height)
        return CGRect(x: max(a.minX, min(a.maxX - w, r.minX)), y: max(a.minY, min(a.maxY - h, r.minY)), width: w, height: h).integral
    }
    private static func make(_ m: DiagramModel, _ act: @escaping (DiagramBoard.Order) -> Void) -> DiagramPanel {
        let p = DiagramPanel(contentRect: NSRect(x: 0, y: 0, width: 640, height: 480), styleMask: [.titled, .closable, .resizable, .fullSizeContentView, .nonactivatingPanel], backing: .buffered, defer: false)
        p.titleVisibility = .hidden; p.titlebarAppearsTransparent = true; p.isReleasedWhenClosed = false; p.hidesOnDeactivate = false
        p.level = .floating; p.isMovableByWindowBackground = true; p.minSize = NSSize(width: 520, height: 260)
        p.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary]
        let host = NSHostingView(rootView: DiagramView(model: m, act: act))
        host.sizingOptions = []
        p.contentView = host
        return p
    }
    func windowWillClose(_ n: Notification) { panel?.delegate = nil; panel = nil; DiagramBoard.shared.gone() }

    /// First the window, as far as the screen goes, and then the picture in it.
    private func grow(_ by: CGFloat) -> Bool {
        guard let p = panel else { return false }
        let a = area(), f = p.frame, room = CGSize(width: f.width, height: f.height - DiagramView.bar), now = model.picture.scale(in: room)
        let canGrow = by > 1 && now > 0.56 && now < 1.49 && f.width < a.width - 2 && f.height < a.height - 2
        let canShrink = by < 1 && model.zoom <= 1 && f.width > p.minSize.width + 2 && f.height > p.minSize.height + 2 && now > 0.56
        if canGrow || canShrink {
            let w = max(p.minSize.width, f.width * by), h = max(p.minSize.height, f.height * by)
            let to = Self.fit(CGRect(x: f.midX - w / 2, y: f.midY - h / 2, width: w, height: h), a)
            p.setFrame(to, display: true, animate: !NSWorkspace.shared.accessibilityDisplayShouldReduceMotion)
            return true
        }
        let z = model.zoom * by
        guard z < 4, z > 0.5 else { return false }
        model.zoom = z
        return true
    }

    // MARK: taking it along

    private var isDark: Bool { (panel?.effectiveAppearance ?? NSApp.effectiveAppearance).bestMatch(from: [.aqua, .darkAqua]) == .darkAqua }
    private func image() -> NSBitmapImageRep? {
        let r = ImageRenderer(content: DiagramStill(picture: model.picture, paper: isDark ? .dark : .light))
        r.scale = 2
        return r.cgImage.map { NSBitmapImageRep(cgImage: $0) }
    }
    /// Always on light paper: it will be printed. The words in it stay words.
    private func pdf() -> Data? {
        let out = NSMutableData(), r = ImageRenderer(content: DiagramStill(picture: model.picture, paper: .light))
        r.render { size, draw in
            var page = CGRect(origin: .zero, size: size)
            guard let to = CGDataConsumer(data: out as CFMutableData), let c = CGContext(consumer: to, mediaBox: &page, nil) else { return }
            c.beginPDFPage(nil)
            draw(c)
            c.endPDFPage()
            c.closePDF()
        }
        return out.length > 0 ? out as Data : nil
    }
    private func copy() -> Bool {
        guard panel != nil, let i = image(), let png = i.representation(using: .png, properties: [:]) else { return false }
        let board = NSPasteboard.general
        board.clearContents()
        guard board.setData(png, forType: .png) else { return false }
        if let tiff = i.tiffRepresentation { board.setData(tiff, forType: .tiff) }          // for older apps
        model.note = ui("Copied", "Copié")
        return true
    }
    private func save(_ kind: String) -> Bool {
        let data: Data? = kind == "png" ? image()?.representation(using: .png, properties: [:]) : pdf()
        guard let panel, let data else { return false }
        let ask = NSSavePanel(), name = panel.title.components(separatedBy: CharacterSet(charactersIn: "/:\\")).joined(separator: " ")
        ask.allowedContentTypes = [kind == "png" ? UTType.png : UTType.pdf]
        ask.nameFieldStringValue = name.cut(80); ask.canCreateDirectories = true
        ask.level = .modalPanel                              // above the diagram, which floats
        NSApp.activate()
        ask.begin { [weak self] answer in
            guard answer == .OK, let url = ask.url else { return }
            do { try data.write(to: url, options: .atomic); self?.model.note = ui("Saved", "Enregistré") } catch { self?.model.note = ui("Could not be saved: \(error.localizedDescription)", "Impossible d'enregistrer : \(error.localizedDescription)") }
        }
        return true
    }

    #if DEBUG
    /// For `--shots`: finished, and without the board knowing of it.
    static func sample(dark: Bool) -> NSWindow {
        let boxes: [[String: Any]] = [["id": "a", "text": "Customer asks", "kind": "start"], ["id": "b", "text": "Within 30 days?", "kind": "choice"], ["id": "c", "text": "Look up the order", "kind": "data"], ["id": "d", "text": "Money goes back", "kind": "end"], ["id": "e", "text": "Offer store credit"]]
        let arrows: [[String: Any]] = [["from": "a", "to": "b"], ["from": "b", "to": "c", "text": "yes"], ["from": "c", "to": "d"], ["from": "b", "to": "e", "text": "no"]]
        let m = DiagramModel()
        if let d = try? Diagram(["title": "How a refund works", "boxes": boxes, "arrows": arrows, "way": "down"]) { m.diagram = d; m.picture = d.layout(letters) }
        m.began = Date.distantPast
        let p = make(m) { _ in }
        p.appearance = NSAppearance(named: dark ? .darkAqua : .aqua)
        p.setContentSize(NSSize(width: 640, height: 620)); p.orderFrontRegardless()
        return p
    }
    #endif
}
