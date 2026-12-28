import AppKit
import SwiftUI
import TerpCore

/// What Terp shows on top of everything: a pointer of its own, an outline around what it presses, and circles around what you asked for.
/// Clicks go straight through it.
@MainActor @Observable final class Overlay {
    struct Touch: Identifiable, Equatable { let id = UUID(); var rect: CGRect, amber: Bool }
    struct Ring: Identifiable, Equatable { let id = UUID(); var rect: CGRect, name: String }
    struct Readout: Identifiable {
        let id = UUID()
        let count: FolderCount
        let origin: CGPoint
        let center: CGPoint
        let width: CGFloat
    }
    private(set) var readout: Readout?
    @ObservationIgnored private var dismissReadout: Task<Void, Never>?
    private(set) var touch: Touch?
    private(set) var rings: [Ring] = []
    struct Badge: Identifiable, Equatable { let id: Int; var rect: CGRect }
    private(set) var badges: [Badge] = []
    private(set) var at: CGPoint?
    private(set) var down = false
    var pointer = true
    @ObservationIgnored var recorded = true { didSet { panels.forEach { $0.sharingType = recorded ? .readOnly : .none } } }
    @ObservationIgnored private var panels: [NSPanel] = []
    @ObservationIgnored private var fade: Task<Void, Never>?
    @ObservationIgnored private var screens = ""

    /// Places come as accessibility gives them: from the top left of the first screen.
    private func ready() {
        let now = NSScreen.screens.map { NSStringFromRect($0.frame) }.joined()
        if now != screens {
            screens = now; panels.forEach { $0.close() }
            let top = NSScreen.screens.first?.frame.height ?? 0
            panels = NSScreen.screens.map { s in
                let p = NSPanel(contentRect: s.frame, styleMask: [.borderless, .nonactivatingPanel], backing: .buffered, defer: false)
                p.level = NSWindow.Level(NSWindow.Level.popUpMenu.rawValue + 1); p.isOpaque = false; p.backgroundColor = .clear; p.hasShadow = false; p.ignoresMouseEvents = true; p.isReleasedWhenClosed = false
                p.collectionBehavior = [.canJoinAllSpaces, .fullScreenAuxiliary, .stationary, .ignoresCycle]
                p.sharingType = recorded ? .readOnly : .none
                p.contentView = NSHostingView(rootView: Glass(overlay: self, origin: CGPoint(x: s.frame.minX, y: top - s.frame.maxY), size: s.frame.size))
                p.setFrame(s.frame, display: false)
                return p
            }
        }
        panels.forEach { $0.orderFrontRegardless() }
    }

    /// Use the existing click-through panel on one display. Its content is
    /// never a screenshot, a chat transcript, or text from the planner.
    @discardableResult func showCount(_ count: FolderCount, barAtTop: Bool) -> Bool {
        guard let display = NSScreen.main ?? NSScreen.screens.first, let first = NSScreen.screens.first else { return false }
        let visible = display.visibleFrame, frame = display.frame
        guard visible.width >= 220, visible.height >= 130 else { return false }
        let inset = min(visible.height / 2, barAtTop ? 172 : 76)
        let item = Readout(count: count, origin: CGPoint(x: frame.minX, y: first.frame.height - frame.maxY),
                           center: CGPoint(x: visible.midX - frame.minX, y: frame.maxY - visible.maxY + inset),
                           width: min(470, visible.width - 32))
        ready()
        dismissReadout?.cancel()
        withAnimation(.easeOut(duration: 0.16)) { readout = item }
        dismissReadout = Task { [weak self, id = item.id] in
            do { try await Task.sleep(for: .seconds(6)) } catch { return }
            guard let self, self.readout?.id == id else { return }
            withAnimation(.easeOut(duration: 0.32)) { self.readout = nil }
            self.dismissReadout = nil
            self.tidy()
        }
        return true
    }
    func hideCount() {
        guard readout != nil else { return }
        dismissReadout?.cancel(); dismissReadout = nil; readout = nil
        tidy()
    }

    /// With "Reduce motion" on, things only fade.
    private var still: Bool { NSWorkspace.shared.accessibilityDisplayShouldReduceMotion }
    func touch(_ r: CGRect, amber: Bool) {
        guard pointer, r.width > 1 else { return }
        ready(); fade?.cancel()
        withAnimation(still ? .easeOut(duration: 0.15) : Look.ease) { touch = Touch(rect: r, amber: amber) }
        withAnimation(still ? nil : .spring(response: 0.3, dampingFraction: 0.85)) { at = CGPoint(x: r.midX, y: r.midY) }
        guard !amber, !still else { if !amber { rest(1.1) }; return }
        withAnimation(.easeOut(duration: 0.1).delay(0.16)) { down = true }
        withAnimation(.easeOut(duration: 0.2).delay(0.3)) { down = false }
        rest(1.1)
    }
    func release() { if touch?.amber == true { withAnimation(.easeOut(duration: 0.2)) { touch = nil } } }
    func mark(_ r: CGRect, _ name: String) {
        guard r.width > 1 else { return }
        ready(); let ring = Ring(rect: r, name: name); rings.append(ring)
        Task { try? await Task.sleep(for: .seconds(9)); withAnimation(.easeOut(duration: 0.4)) { rings.removeAll { $0.id == ring.id } }; tidy() }
    }
    /// Beside each control its number, to be said.
    func numbers(_ all: [CGRect]) {
        if !all.isEmpty { ready() }
        withAnimation(.easeOut(duration: 0.15)) { badges = all.enumerated().map { Badge(id: $0 + 1, rect: $1) } }
        counting?.cancel()
        if all.isEmpty { tidy() } else { counting = Task { try? await Task.sleep(for: .seconds(Pilot.lasts(all.count))); if !Task.isCancelled { numbers([]) } } }
    }
    /// The squares over a window. The numbers are what one says to go in.
    private(set) var cells: [CGRect] = []
    func grid(_ all: [CGRect]) {
        if !all.isEmpty { ready() }
        withAnimation(.easeOut(duration: 0.15)) { cells = all }
        gridding?.cancel()
        if all.isEmpty { tidy() } else { gridding = Task { try? await Task.sleep(for: .seconds(Pilot.lasts(80))); if !Task.isCancelled { grid([]) } } }
    }
    @ObservationIgnored private var gridding: Task<Void, Never>?
    @ObservationIgnored private var counting: Task<Void, Never>?
    func clear() { hideCount(); withAnimation(.easeOut(duration: 0.25)) { rings = []; touch = nil; at = nil; badges = []; cells = [] }; tidy() }
    /// Only the circles.
    func unmark() { withAnimation(.easeOut(duration: 0.2)) { rings = [] }; tidy() }
    func rest(_ after: Double = 0.9) {
        fade?.cancel()
        fade = Task {
            try? await Task.sleep(for: .seconds(after)); if Task.isCancelled { return }
            withAnimation(.easeOut(duration: 0.3)) { touch = nil }
            try? await Task.sleep(for: .seconds(1.4)); if Task.isCancelled { return }
            withAnimation(.easeOut(duration: 0.4)) { at = nil }
            tidy()
        }
    }
    private func tidy() { Task { try? await Task.sleep(for: .seconds(0.6)); if at == nil, touch == nil, rings.isEmpty, badges.isEmpty, cells.isEmpty, readout == nil { panels.forEach { $0.close() }; panels = []; screens = "" } } }     // as large as the screens, so not kept
}

struct Glass: View {
    var overlay: Overlay, origin: CGPoint, size: CGSize
    @Environment(\.accessibilityReduceMotion) private var still
    var body: some View {
        ZStack(alignment: .topLeading) {
            Color.clear
            if let t = overlay.touch {
                let r = t.rect.insetBy(dx: -5, dy: -5), tone = t.amber ? Look.amber : Look.lime
                RoundedRectangle(cornerRadius: min(12, r.height / 2.4)).strokeBorder(tone, lineWidth: 2.5)
                    .background(tone.opacity(0.1), in: .rect(cornerRadius: min(12, r.height / 2.4)))
                    .shadow(color: tone.opacity(0.55), radius: 9)
                    .frame(width: r.width, height: r.height).offset(x: r.minX - origin.x, y: r.minY - origin.y)
                    .transition(still ? .opacity : .scale(scale: 1.12).combined(with: .opacity)).id(t.id)
            }
            ForEach(overlay.rings) { RingView(ring: $0, origin: origin).transition(.opacity) }
            if !overlay.cells.isEmpty { Squares(cells: overlay.cells, origin: origin).transition(.opacity) }
            // Only on the display where the control is, not at the edge of the other one.
            ForEach(overlay.badges.filter { shows($0.rect) }) { b in
                let x: CGFloat = max(14, b.rect.minX - origin.x), top: CGFloat = b.rect.height > 44 ? b.rect.minY + 10 : b.rect.midY
                Number(id: b.id).position(x: x, y: max(12, top - origin.y))          // on its left edge, so that the name stays readable
                    .transition(still ? .opacity : .scale(scale: 0.6).combined(with: .opacity))
            }
            if let item = overlay.readout, item.origin == origin {
                VStack(spacing: 5) {
                    Text(ui("\(item.count.place.capitalized) · Visible items", "\(item.count.place.capitalized) · Éléments visibles"))
                        .font(.system(size: 15, weight: .medium)).foregroundStyle(Look.lime)
                    Text(item.count.totals)
                        .font(.system(size: 32, weight: .semibold, design: .rounded)).monospacedDigit()
                        .foregroundStyle(Look.ink)
                }
                .lineLimit(1).minimumScaleFactor(0.5)
                .padding(.horizontal, 22).padding(.vertical, 16).frame(maxWidth: item.width)
                .background(Look.solid, in: .rect(cornerRadius: 20))
                .overlay { RoundedRectangle(cornerRadius: 20).strokeBorder(Look.lime.opacity(0.45), lineWidth: 1) }
                .shadow(color: .black.opacity(0.32), radius: 14, y: 6)
                .position(item.center).transition(.opacity).id(item.id)
            }
            if let at = overlay.at {
                Arrow().fill(Look.lime).stroke(Look.solid, style: StrokeStyle(lineWidth: 1.8, lineJoin: .round))
                    .frame(width: 21, height: 25).shadow(color: .black.opacity(0.4), radius: 5, y: 3)
                    .scaleEffect(overlay.down ? 0.82 : 1, anchor: .topLeading)
                    .offset(x: at.x - origin.x, y: at.y - origin.y).transition(.opacity)
            }
        }
        .frame(maxWidth: .infinity, maxHeight: .infinity, alignment: .topLeading).ignoresSafeArea().allowsHitTesting(false).accessibilityHidden(true)
    }
    private func shows(_ r: CGRect) -> Bool { CGRect(origin: origin, size: size).contains(CGPoint(x: r.midX, y: r.midY)) }
}

/// Thin lines, dark beside light, so that they are seen on anything. The last square has only its middle marked, where the press goes.
private struct Squares: View {
    var cells: [CGRect], origin: CGPoint
    var body: some View {
        ZStack(alignment: .topLeading) {
            Lines(cells: cells, origin: origin).stroke(Look.solid.opacity(0.7), lineWidth: 3)
            Lines(cells: cells, origin: origin).stroke(Look.lime, lineWidth: 1)
            ForEach(Array(cells.enumerated()), id: \.offset) { i, r in
                let x: CGFloat = r.midX - origin.x, y: CGFloat = r.midY - origin.y
                if cells.count > 1 { digit(i + 1, r).position(x: x, y: y) }
                else { Circle().fill(Look.lime).stroke(Look.solid, lineWidth: 1).frame(width: 5, height: 5).position(x: x, y: y) }
            }
        }
    }
    private func digit(_ n: Int, _ r: CGRect) -> some View {
        let size: CGFloat = min(17, 0.7 * min(r.width, r.height)), roomy: Bool = min(r.width, r.height) > 34
        return Text("\(n)").font(.system(size: size, weight: .bold).monospacedDigit()).foregroundStyle(roomy ? Look.onLime : Look.lime)
            .padding(.horizontal, roomy ? 7 : 0).padding(.vertical, roomy ? 2 : 0)
            .background(roomy ? Look.lime.opacity(0.85) : Color.clear, in: .rect(cornerRadius: 7))
            .shadow(color: .black.opacity(roomy ? 0.3 : 0.9), radius: roomy ? 3 : 1).fixedSize()
    }
}
private struct Lines: Shape {
    var cells: [CGRect], origin: CGPoint
    func path(in r: CGRect) -> Path {
        var p = Path()
        for c in cells { p.addRect(c.offsetBy(dx: -origin.x, dy: -origin.y)) }
        return p
    }
}

private struct Number: View {
    var id: Int
    var body: some View {
        Text("\(id)").font(.system(size: 13, weight: .bold).monospacedDigit()).foregroundStyle(Look.onLime)
            .padding(.horizontal, 6).frame(minWidth: 22, minHeight: 20)
            .background(Look.lime, in: .rect(cornerRadius: 7))
            .overlay(RoundedRectangle(cornerRadius: 7).strokeBorder(Look.solid, lineWidth: 1.5))
            .shadow(color: .black.opacity(0.35), radius: 3, y: 1).fixedSize()
    }
}

private struct Arrow: Shape {
    func path(in r: CGRect) -> Path {
        var p = Path()
        p.move(to: r.origin)
        p.addLine(to: CGPoint(x: r.minX + r.width * 0.98, y: r.minY + r.height * 0.6))
        p.addLine(to: CGPoint(x: r.minX + r.width * 0.5, y: r.minY + r.height * 0.67))
        p.addLine(to: CGPoint(x: r.minX + r.width * 0.2, y: r.maxY))
        p.closeSubpath()
        return p
    }
}

/// A circle as a hand draws it: not quite round, and the end runs past the beginning.
private struct Hand: Shape {
    func path(in r: CGRect) -> Path {
        var p = Path()
        for i in 0...110 {
            let a = -2.2 + Double(i) / 100 * 2 * .pi, drift = 1 + 0.035 * sin(a * 2 + 0.6) + 0.05 * Double(i) / 110
            let x: CGFloat = r.midX + r.width / 2 * drift * cos(a)
            let y: CGFloat = r.midY + r.height / 2 * drift * sin(a)
            let at = CGPoint(x: x, y: y)
            i == 0 ? p.move(to: at) : p.addLine(to: at)
        }
        return p
    }
}

private struct RingView: View {
    var ring: Overlay.Ring, origin: CGPoint
    @State private var drawn = 0.0
    @Environment(\.accessibilityReduceMotion) private var still
    var body: some View {
        let r = ring.rect.insetBy(dx: -max(14, ring.rect.width * 0.12), dy: -max(12, ring.rect.height * 0.3))
        Hand().trim(from: 0, to: drawn).stroke(Look.lime, style: StrokeStyle(lineWidth: 4.5, lineCap: .round, lineJoin: .round))
            .shadow(color: .black.opacity(0.35), radius: 3, y: 1)
            .frame(width: r.width, height: r.height).offset(x: r.minX - origin.x, y: r.minY - origin.y)
            .onAppear { withAnimation(still ? nil : .easeInOut(duration: 0.55)) { drawn = 1 } }
    }
}
