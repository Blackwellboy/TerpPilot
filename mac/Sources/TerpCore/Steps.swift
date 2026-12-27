import Foundation

/// The steps in what a model writes, each as soon as its last bracket is there. Models put words in front of one, two on a line,
/// one over several lines, or all of them in a list.
///
/// A step that cannot be read is passed on as "unreadable", and nothing after it is read: a step that is left out without a word
/// turns "select the row, delete it" into "delete whatever is selected".
public final class Steps: @unchecked Sendable {
    private let lock = NSLock(), put: (Step) -> Void
    private var text: [UInt8] = [], over = false
    public init(_ put: @escaping (Step) -> Void) { self.put = put }

    public func add(_ t: String) { give { text += Array(t.utf8); return take(false) } }
    public func end() { give { defer { over = true }; return take(true) } }
    private func give(_ f: () -> [Step]) { let out = lock.withLock { over ? [] : f() }; out.forEach(put) }

    /// Can be cut off in the middle and still do no harm.
    private static let harmless: Set<String> = ["done", "answer", "ask", "fail"]
    private static let blank: Set<UInt8> = [32, 9, 10, 13]
    private static func b(_ c: Unicode.Scalar) -> UInt8 { UInt8(ascii: c) }

    private func take(_ last: Bool) -> [Step] {
        var out: [Step] = []
        while !over {
            switch start(last) {
            case .none: text = []; return out
            case .wait(let at): text.removeFirst(at); return out
            case .odd(let at): out.append(bad(Array(text[at...]))); over = true; return out
            case .step(let at): text.removeFirst(at)
            }
            guard let (body, size) = body(last) else { return out }
            let found = body.flatMap(Self.read)
            if let found { out += found; text.removeFirst(size) } else { out.append(bad(Array(text[..<size]))); over = true }
        }
        return out
    }
    private func bad(_ t: [UInt8]) -> Step { Step(["do": "unreadable " + String(decoding: t.prefix(400), as: UTF8.self).flat.cut(80)]) }

    private enum Start { case none, wait(Int), odd(Int), step(Int) }
    /// Where the next step begins: a brace, a name and a colon. A brace in the middle of a sentence is just a brace; one that begins a line was meant as a step.
    private func start(_ last: Bool) -> Start {
        var i = 0, fresh = true                              // nothing but blanks and marks of a list or a code block on this line so far
        while i < text.count {
            let c = text[i]
            if c == Self.b("{") {
                switch opens(i + 1) {
                case true?: return .step(i)
                case nil: return last ? fresh ? .odd(i) : .none : .wait((text[..<i].lastIndex(of: 10) ?? -1) + 1)          // with what stands before it on that line
                case false?: if fresh { return .odd(i) }
                }
            }
            if c == 10 { fresh = true } else if !Self.blank.contains(c), ![Self.b("`"), Self.b("["), Self.b("]"), Self.b(","), Self.b("-"), Self.b("*"), Self.b("}")].contains(c) { fresh = false }
            i += 1
        }
        // What stands on this line has to be known when the next piece comes.
        return last ? .none : fresh ? .none : .wait((text.lastIndex(of: 10) ?? -1) + 1)
    }
    /// Nil: more has to come before anybody can tell.
    private func opens(_ from: Int) -> Bool? {
        var i = from
        func skip() { while i < text.count, Self.blank.contains(text[i]) { i += 1 } }
        skip()
        guard i < text.count else { return nil }
        let q = text[i], quoted = q == 34 || q == 39
        if quoted { i += 1 }
        let a = i
        while i < text.count, text[i] == 95 || (48...57).contains(text[i]) || (65...90).contains(text[i]) || (97...122).contains(text[i]) { i += 1 }
        guard i < text.count else { return nil }
        guard i > a else { return false }
        if quoted { guard text[i] == q else { return false }; i += 1 }
        skip()
        return i < text.count ? text[i] == 58 : nil
    }

    /// The step at the beginning of the text, put right if it has to be, and how much of the text it takes. No body: it cannot be read. Nothing at all: it goes on.
    private func body(_ last: Bool) -> (String?, Int)? {
        var open: [UInt8] = [], quote: UInt8 = 0, i = 0
        let single = text.dropFirst().first { !Self.blank.contains($0) } == 39            // written with ' throughout. Elsewhere that is an apostrophe
        while i < text.count {
            let c = text[i]
            if quote != 0 {
                if c == 92 { i += 1 } else if c == quote { quote = 0 }
            } else if c == 34 || c == 39 && single { quote = c
            } else if c == Self.b("{") || c == Self.b("[") { open.append(c + 2)          // the bracket that closes it
            } else if c == Self.b("}") || c == Self.b("]") {
                if let at = open.lastIndex(of: c) { open.removeSubrange(at...) }
                if open.isEmpty { return (String(decoding: text[...i], as: UTF8.self), i + 1) }
            } else if c == 10 {
                // Broken off at the end of a line, or does it go on in the next one?
                let before = text[..<i].last { !Self.blank.contains($0) } ?? 0, next = text[i...].first { !Self.blank.contains($0) }
                if ![Self.b("{"), Self.b("["), Self.b(","), Self.b(":")].contains(before) {
                    guard let next else { if last { break }; return nil }
                    if ![Self.b("]"), Self.b("}"), Self.b(","), Self.b(":"), 34].contains(next), !(single && next == 39) { return (String(decoding: text[..<i], as: UTF8.self), i) }
                }
            }
            i += 1
        }
        guard last else { return nil }
        // The answer is over and the step is not. "Write a" may have been "Write a letter", so only what presses and writes nothing is put right here.
        let rest = String(decoding: text, as: UTF8.self).trimmingCharacters(in: CharacterSet(charactersIn: "` \t\r\n"))
        let harmless = quote == 0 && Self.read(rest).map { $0.count == 1 && Self.harmless.contains($0[0].act) } ?? false
        return (harmless ? rest : nil, text.count)
    }

    /// One step, or several in a list. Nothing if it cannot be read.
    static func read(_ body: String) -> [Step]? {
        guard let o = object(body) ?? object(mend(body)) else { return nil }
        if o["do"] == nil {
            // The way models call a tool: {"name": "click", "arguments": {"id": 5}}
            if let called = o["name"] as? String, let a = o["arguments"] ?? o["parameters"], let inside = a as? [String: Any] ?? (a as? String).flatMap(object) { return [Step(inside.merging(["do": called]) { $1 })] }
            // {"steps": [...]}
            for v in o.values { if let all = v as? [[String: Any]], !all.isEmpty, all.allSatisfy({ $0["do"] is String }) { return all.map(Step.init) } }
            return nil
        }
        return [Step(o)]
    }
    private static func object(_ s: String) -> [String: Any]? {
        let d = Data(s.utf8)
        return (try? JSONSerialization.jsonObject(with: d) as? [String: Any]) ?? (try? JSONSerialization.jsonObject(with: d, options: .json5Allowed) as? [String: Any])
    }

    /// The slips that local models make, put right: ["shows": "x"] for [{"shows": "x"}], a line break inside of quotes, and brackets that are missing or too many.
    static func mend(_ s: String) -> String {
        let t = Array(s.utf8)
        var out: [UInt8] = [], open: [(close: UInt8, names: Set<String>?)] = [], i = 0           // names: an object that was left out, and what it has so far
        while i < t.count {
            let c = t[i]
            if c == 34 {
                var e = i + 1
                var word: [UInt8] = [34]
                while e < t.count, t[e] != 34 {
                    if t[e] == 92, e + 1 < t.count { word += t[e...(e + 1)]; e += 2; continue }
                    switch t[e] { case 10: word += Array("\\n".utf8); case 13: word += Array("\\r".utf8); case 9: word += Array("\\t".utf8); default: word.append(t[e]) }
                    e += 1
                }
                guard e < t.count else { return s }          // the quotes never end: nobody knows what was meant
                word.append(34); i = e + 1
                if t[i...].first(where: { !blank.contains($0) }) == 58, let top = open.last {
                    let name = String(decoding: word, as: UTF8.self)
                    if top.close == b("]") { out.append(b("{")); open.append((b("}"), [name])) }
                    else if var names = top.names {
                        if names.contains(name) {            // the same name again: that is the next one
                            while let l = out.last, blank.contains(l) || l == b(",") { out.removeLast() }
                            out += Array("},{".utf8); names = []
                        }
                        names.insert(name); open[open.count - 1].names = names
                    }
                }
                out += word
                continue
            }
            i += 1
            if c == b("{") || c == b("[") { open.append((c + 2, nil)) }
            else if c == b("}") || c == b("]") {
                if c == b("]"), open.last?.names != nil { open.removeLast(); out.append(b("}")) }
                guard let at = open.lastIndex(where: { $0.close == c && $0.names == nil }) else { continue }
                while open.count > at + 1 { out.append(open.removeLast().close) }
                open.removeLast()
            }
            out.append(c)
            if open.isEmpty { break }
        }
        return String(decoding: out + open.reversed().map(\.close), as: UTF8.self)
    }
}
