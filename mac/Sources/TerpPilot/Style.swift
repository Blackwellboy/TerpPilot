import AppKit
import SwiftUI
import TerpCore

/// TerpPilot's own colours: lime is on or working, amber needs you, grey is stopped. Nothing else is coloured.
enum Look {
    static let lime = Color(red: 0.714, green: 1.0, blue: 0.231)
    static let amber = Color(red: 1.0, green: 0.71, blue: 0.271)
    static let red = Color(red: 1.0, green: 0.478, blue: 0.42)
    static let ink = Color(red: 0.957, green: 0.965, blue: 0.941)
    static let dim = Color(red: 0.651, green: 0.675, blue: 0.624)
    static let off = Color(red: 0.482, green: 0.506, blue: 0.455)
    static let solid = Color(red: 0.055, green: 0.059, blue: 0.047)
    static let deep = Color(red: 0.036, green: 0.04, blue: 0.03)
    static let onLime = Color(red: 0.067, green: 0.086, blue: 0.039)
    static let hair = Color.white.opacity(0.1)
    static let soft = Color.white.opacity(0.08)
    static let softer = Color.white.opacity(0.045)

    /// With "Reduce motion" on, nothing springs: it only fades, and quickly.
    @MainActor static var ease: Animation { still ? .easeOut(duration: 0.12) : .spring(response: 0.36, dampingFraction: 0.86) }
    @MainActor static var quick: Animation { still ? .easeOut(duration: 0.1) : .spring(response: 0.22, dampingFraction: 0.9) }
    @MainActor private static var still: Bool { NSWorkspace.shared.accessibilityDisplayShouldReduceMotion }
}

extension Font {
    /// Headings: the system face, set wide.
    static func wide(_ size: CGFloat, _ weight: Font.Weight = .semibold) -> Font { .system(size: size, weight: weight).width(.expanded) }
}

/// The five bars. They rest when nobody speaks, move with a voice, and roll while Terp works.
struct Mark: View {
    enum Mood { case off, on, working, ask, broken }
    var mood: Mood
    var levels: Levels?
    var speaking = false
    var size: CGFloat = 26
    @Environment(\.accessibilityReduceMotion) private var still

    private var tone: Color { switch mood { case .off: Look.off; case .on, .working: Look.lime; case .ask: Look.amber; case .broken: Look.red } }
    /// Without a microphone behind it, "on" stands still.
    private var moves: Bool { !still && (speaking || mood == .working || mood == .on && levels != nil) }

    /// At rest there is no clock at all: one that runs for nothing lays the whole window out again for every picture on the screen.
    var body: some View {
        Group {
            if moves { TimelineView(.animation(minimumInterval: 1 / 24)) { t in bars(t.date.timeIntervalSinceReferenceDate, levels?.now ?? []) } } else { bars(0, levels?.now ?? []) }
        }
        .accessibilityHidden(true)
    }

    private func bars(_ time: Double, _ bands: [Float]) -> some View {
        Canvas { ctx, canvasSize in
            let barW = size * 0.115, gap = size * 0.095
            let startX = (canvasSize.width - (barW * 5 + gap * 4)) / 2
            let shading = GraphicsContext.Shading.color(tone)
            for i in 0..<5 {
                let h = max(size * 0.15, size * 0.86 * height(i, time, bands))
                let rect = CGRect(x: startX + CGFloat(i) * (barW + gap), y: (canvasSize.height - h) / 2, width: barW, height: h)
                ctx.fill(Path(roundedRect: rect, cornerRadius: barW / 2), with: shading)
            }
        }
        .frame(width: size, height: size)
    }
    private func height(_ i: Int, _ t: Double, _ bands: [Float]) -> Double {
        if speaking { return 0.24 + 0.3 * abs(sin(t * 5.3 + Double(i) * 1.7)) + 0.24 * abs(sin(t * 8.1 - Double(i))) }
        if mood == .working { return still ? 0.4 : 0.36 + 0.24 * sin(t * 4.4 - Double(i) * 0.9) }
        if mood == .on, bands.count == Levels.count { return 0.17 + 0.83 * Double(bands[[13, 7, 3, 9, 17][i]]) }
        return [0.24, 0.5, 0.86, 0.5, 0.24][i]
    }
}

struct Key: View {
    var text: String
    var body: some View {
        Text(text).font(.system(size: 12, weight: .medium, design: .rounded)).foregroundStyle(Look.ink)
            .padding(.horizontal, 7).padding(.vertical, 3)
            .background(Look.soft, in: .rect(cornerRadius: 6)).overlay(RoundedRectangle(cornerRadius: 6).strokeBorder(Look.hair))
    }
}

/// One main button per view, in lime. The rest is quiet.
struct Pill: ButtonStyle {
    enum Kind { case main, quiet, amber }
    var kind: Kind = .quiet
    var tall: CGFloat = 34
    var wide = false
    @Environment(\.isEnabled) private var on
    func makeBody(configuration c: Configuration) -> some View { Inner(c: c, kind: kind, tall: tall, wide: wide, on: on) }
    private struct Inner: View {
        let c: ButtonStyleConfiguration, kind: Kind, tall: CGFloat, wide: Bool, on: Bool
        @State private var over = false
        var body: some View {
            c.label.font(.system(size: 13.5, weight: kind == .quiet ? .medium : .semibold)).lineLimit(1)
                .foregroundStyle(kind == .quiet ? Look.ink : Look.onLime)
                .fixedSize().frame(maxWidth: wide ? .infinity : nil).padding(.horizontal, tall * 0.44).frame(minHeight: tall)
                .background(fill, in: .capsule)
                .contentShape(.capsule)
                .opacity(on ? 1 : 0.42).scaleEffect(c.isPressed ? 0.97 : 1)
                .animation(Look.quick, value: c.isPressed).animation(.easeOut(duration: 0.12), value: over)
                .onHover { over = $0 }
        }
        private var fill: Color {
            switch kind {
            case .main: over ? Color(red: 0.8, green: 1, blue: 0.47) : Look.lime
            case .amber: over ? Color(red: 1, green: 0.78, blue: 0.43) : Look.amber
            case .quiet: .white.opacity(over ? 0.15 : 0.085)
            }
        }
    }
}

struct RoundIcon: ButtonStyle {
    var active = false
    var size: CGFloat = 34
    func makeBody(configuration c: Configuration) -> some View { Inner(c: c, active: active, size: size) }
    private struct Inner: View {
        let c: ButtonStyleConfiguration, active: Bool, size: CGFloat
        @State private var over = false
        var body: some View {
            c.label.font(.system(size: size * 0.42, weight: .medium)).foregroundStyle(over || active ? Look.ink : Look.dim)
                .frame(width: size, height: size).background(over || active ? Look.soft : .clear, in: .circle).contentShape(.circle)
                .scaleEffect(c.isPressed ? 0.94 : 1).onHover { over = $0 }.animation(.easeOut(duration: 0.12), value: over)
        }
    }
}

/// A page with a heading, the same everywhere.
struct Page<Content: View, Right: View>: View {
    var title: String
    @ViewBuilder var right: Right
    @ViewBuilder var content: Content
    var body: some View {
        ScrollView {
            VStack(alignment: .leading, spacing: 0) {
                HStack(alignment: .firstTextBaseline) { Text(title).font(.wide(26)).accessibilityAddTraits(.isHeader); Spacer(); right }.padding(.bottom, 24)
                content
            }
            .frame(maxWidth: 680, alignment: .leading).padding(.horizontal, 40).padding(.top, 48).padding(.bottom, 40).frame(maxWidth: .infinity)
        }
        .scrollEdgeEffectStyle(.soft, for: .top)
    }
}
extension Page where Right == EmptyView { init(title: String, @ViewBuilder content: () -> Content) { self.init(title: title, right: { EmptyView() }, content: content) } }

struct Empty: View {
    var title: String, hint: String
    var body: some View {
        VStack(alignment: .leading, spacing: 5) {
            Text(title).font(.system(size: 15, weight: .semibold))
            Text(hint).font(.system(size: 14)).foregroundStyle(Look.dim).lineSpacing(3).fixedSize(horizontal: false, vertical: true)
        }
        .frame(maxWidth: 470, alignment: .leading).padding(.vertical, 10)
    }
}

/// ⌘F goes to it, Escape empties it.
struct SearchBox: View {
    @Binding var text: String
    var name: String
    @FocusState private var on: Bool
    var body: some View {
        HStack(spacing: 7) {
            Button { on = true } label: { Image(systemName: "magnifyingglass").font(.system(size: 12)).foregroundStyle(Look.dim) }.buttonStyle(.plain).keyboardShortcut("f", modifiers: .command).help(ui("Search (⌘F)", "Rechercher (⌘F)")).accessibilityHidden(true)
            TextField(ui("Search", "Rechercher"), text: $text).textFieldStyle(.plain).font(.system(size: 14)).focused($on).onExitCommand { text = "" }.accessibilityLabel(name)
            if !text.isEmpty { Button { text = "" } label: { Image(systemName: "xmark.circle.fill").font(.system(size: 12)).foregroundStyle(Look.dim) }.buttonStyle(.plain).accessibilityLabel(ui("Clear the search", "Effacer la recherche")) }
        }
        .padding(.horizontal, 12).frame(width: 210, height: 32).background(Look.softer, in: .capsule).overlay(Capsule().strokeBorder(on ? .white.opacity(0.28) : Look.hair))
    }
}

/// Rows in one quiet block, with hairlines between them.
struct Block<Content: View>: View {
    @ViewBuilder var content: Content
    var body: some View {
        VStack(spacing: 0) {
            Group(subviews: content) { all in
                ForEach(Array(all.enumerated()), id: \.offset) { i, v in
                    if i > 0 { Rectangle().fill(Look.hair.opacity(0.7)).frame(height: 1).padding(.leading, 18) }
                    v.padding(.horizontal, 18).padding(.vertical, 13)
                }
            }
        }
        .background(Look.softer, in: .rect(cornerRadius: 18)).overlay(RoundedRectangle(cornerRadius: 18).strokeBorder(Look.hair.opacity(0.6)))
    }
}

struct Heading: View {
    var text: String
    var body: some View { Text(text).font(.system(size: 13, weight: .semibold)).foregroundStyle(Look.dim).padding(.top, 26).padding(.bottom, 10).padding(.leading, 2).accessibilityAddTraits(.isHeader) }
}

/// Lime when on, also while another window is in front.
struct Switch: ToggleStyle {
    func makeBody(configuration c: Configuration) -> some View {
        Button { withAnimation(Look.quick) { c.isOn.toggle() } } label: {
            Capsule().fill(c.isOn ? Look.lime : .white.opacity(0.14)).frame(width: 42, height: 25)
                .overlay(alignment: c.isOn ? .trailing : .leading) { Circle().fill(c.isOn ? Look.onLime : Look.ink).padding(3.5) }.contentShape(.capsule)
        }
        .buttonStyle(.plain).accessibilityRepresentation { Toggle(isOn: c.$isOn) { c.label } }
    }
}
