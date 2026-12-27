import CoreGraphics
import Foundation
import ImageIO
import UniformTypeIdentifiers
import Vision

/// One look at a window as it is drawn: the picture itself, and the words in it. The words are read on this Mac.
public struct Sight: Sendable {
    public struct Line: Sendable, Equatable { public let text: String, at: CGRect; public init(_ t: String, _ r: CGRect) { text = t; at = r } }
    /// For a brain that can see, if the user allowed that.
    public var image: Data?
    public let lines: [Line]
    /// What of the screen it shows.
    public let frame: CGRect
    /// The picture, very small and grey: enough to tell whether something changed.
    public let small: [UInt8]
    public init(image: Data?, lines: [Line], frame: CGRect, small: [UInt8] = []) { self.image = image; self.lines = lines; self.frame = frame; self.small = small }

    public var text: String { lines.map(\.text).joined(separator: "\n") }
    /// Places in it count from 0 to 1000, across and down, however large the window is.
    func place(_ x: Double, _ y: Double, in now: CGRect) -> CGPoint { CGPoint(x: now.minX + now.width * x / 1000, y: now.minY + now.height * y / 1000) }
    func spot(_ p: CGPoint) -> (Int, Int) { (Int((1000 * (p.x - frame.minX) / max(1, frame.width)).rounded()), Int((1000 * (p.y - frame.minY) / max(1, frame.height)).rounded())) }
    /// The words that are drawn at that place, in a window that may have been moved to `now`.
    func words(_ at: CGPoint, in now: CGRect) -> [String] { let p = CGPoint(x: at.x - now.minX + frame.minX, y: at.y - now.minY + frame.minY); return lines.filter { $0.at.insetBy(dx: -8, dy: -6).contains(p) }.map(\.text) }
    func differs(_ o: Sight) -> Bool {
        guard small.count == o.small.count, !small.isEmpty else { return text != o.text }
        return zip(small, o.small).contains { abs(Int($0) - Int($1)) > 9 }
    }
    func told(_ most: Int = 140) -> String {
        lines.isEmpty ? "(no words in it)" : lines.prefix(most).map { let (x, y) = spot(CGPoint(x: $0.at.midX, y: $0.at.midY)); return "\($0.text.cut(120).json) at \(x),\(y)" }.joined(separator: "\n") + (lines.count > most ? "\n(\(lines.count - most) more)" : "")
    }
}

public enum Eyes {
    static func simplifiedChinese(in supported: [String]) -> [String]? {
        guard supported.contains("zh-Hans") else { return nil }
        return ["zh-Hans", "en-US"].filter { supported.contains($0) }
    }

    static func reader(_ language: Tongue, photo: Bool = false) -> VNRecognizeTextRequest {
        let request = VNRecognizeTextRequest()
        request.recognitionLevel = .accurate
        request.usesLanguageCorrection = photo
        if language == .zh, let supported = try? request.supportedRecognitionLanguages(), let preferred = simplifiedChinese(in: supported) {
            // Keep the English names of controls on a mixed-language screen.
            request.recognitionLanguages = preferred
        } else if photo {
            request.automaticallyDetectsLanguage = true
        }
        return request
    }

    static func recognized(_ image: CGImage, language: Tongue, photo: Bool = false, minimum: Float? = nil) throws -> [VNRecognizedTextObservation] {
        let request = reader(language, photo: photo)
        if let minimum { request.minimumTextHeight = minimum }
        do { try VNImageRequestHandler(cgImage: image).perform([request]) }
        catch {
            // An advertised language may fail to load. Retry the same local
            // image once with the original Vision defaults.
            guard language == .zh, request.recognitionLanguages.first == "zh-Hans" else { throw error }
            return try recognized(image, language: .en, photo: photo, minimum: minimum)
        }
        return request.results ?? []
    }

    /// `frame`: what of the screen the picture shows. `keep`: the picture itself is wanted, not only its words.
    public static func read(_ i: CGImage, frame: CGRect, keep: Bool, language: Tongue = .en) -> Sight {
        let found = (try? recognized(i, language: language, minimum: 0.008)) ?? []
        let lines = found.compactMap { r -> Sight.Line? in
            guard let t = r.topCandidates(1).first, t.confidence > 0.25, !t.string.flat.isEmpty else { return nil }
            let b = r.boundingBox                           // from the bottom left, 0 to 1
            return Sight.Line(t.string.flat, CGRect(x: frame.minX + b.minX * frame.width, y: frame.minY + (1 - b.maxY) * frame.height, width: b.width * frame.width, height: b.height * frame.height))
        }
        return Sight(image: keep ? jpeg(i) : nil, lines: lines + tiles(i, frame, lines, language), frame: frame, small: small(i))
    }
    /// The first look after an update can take half a minute, because macOS prepares its text reader then. Better before anybody waits for it.
    public static func warm(language: Tongue = .en) { if let i = plate(400, 120)?.makeImage() { _ = try? recognized(i, language: language) } }

    private static func plate(_ w: Int, _ h: Int) -> CGContext? {
        guard let c = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue) else { return nil }
        c.setFillColor(gray: 1, alpha: 1); c.fill(CGRect(x: 0, y: 0, width: w, height: h)); c.interpolationQuality = .high
        return c
    }
    /// macOS overlooks a single digit or letter on a tile, which is most of what a board game shows. Written three times in a row it is read: "777" is a 7.
    private static func tiles(_ i: CGImage, _ frame: CGRect, _ known: [Sight.Line], _ language: Tongue) -> [Sight.Line] {
        let W = CGFloat(i.width), H = CGFloat(i.height), q = VNDetectRectanglesRequest()
        q.maximumObservations = 160; q.minimumSize = 0.03; q.minimumAspectRatio = 0.3; q.minimumConfidence = 0.3
        try? VNImageRequestHandler(cgImage: i).perform([q])
        var found: [(at: CGRect, ink: CGImage)] = []
        for o in (q.results ?? []).sorted(by: { $0.boundingBox.width * $0.boundingBox.height > $1.boundingBox.width * $1.boundingBox.height }) where found.count < 110 {
            let b = o.boundingBox, tile = CGRect(x: b.minX * W, y: (1 - b.maxY) * H, width: b.width * W, height: b.height * H), r = tile.insetBy(dx: tile.width * 0.07, dy: tile.height * 0.07).integral
            guard r.width > 12, r.height > 12, r.width < W / 2, r.height < H / 2, let (ink, spot) = glyph(i, r) else { continue }
            let at = CGRect(x: frame.minX + spot.minX / W * frame.width, y: frame.minY + spot.minY / H * frame.height, width: spot.width / W * frame.width, height: spot.height / H * frame.height)
            let mid = CGPoint(x: at.midX, y: at.midY)
            if known.contains(where: { $0.at.insetBy(dx: -3, dy: -3).contains(mid) }) || found.contains(where: { $0.at.insetBy(dx: -2, dy: -2).contains(mid) || at.contains(CGPoint(x: $0.at.midX, y: $0.at.midY)) }) { continue }
            found.append((at, ink))
        }
        guard !found.isEmpty else { return [] }
        let row = 64, high = 40.0, wide = 460, down = 30, across = (found.count + down - 1) / down
        guard let sheet = plate(wide * across, row * min(down, found.count) + 16) else { return [] }
        for (n, f) in found.enumerated() {
            let w = min(120, Double(f.ink.width) * high / Double(f.ink.height))
            for k in 0..<3 { sheet.draw(f.ink, in: CGRect(x: Double(n / down * wide) + 20 + Double(k) * (w + 6), y: Double(sheet.height) - Double(n % down + 1) * Double(row), width: w, height: high)) }
        }
        guard let all = sheet.makeImage(), let labels = try? recognized(all, language: language) else { return [] }
        var out: [Int: String] = [:]
        for r in labels {
            let b = r.boundingBox, n = Int((1 - b.midY) * Double(sheet.height) / Double(row)) + Int(b.minX * Double(sheet.width)) / wide * down
            guard found.indices.contains(n), let t = r.topCandidates(1).first?.string, let one = third(t) else { continue }
            out[n] = one
        }
        return out.sorted { $0.key < $1.key }.map { Sight.Line($0.value, found[$0.key].at) }
    }
    /// "777" and "7 7 7" are a 7. What does not repeat was read wrong, and is left out.
    static func third(_ t: String) -> String? {
        let c = Array(t.filter { !$0.isWhitespace })
        guard c.count % 3 == 0, (1...4).contains(c.count / 3) else { return nil }
        let n = c.count / 3, one = c.prefix(n)
        return c[n..<2 * n] == one && c[(2 * n)...] == one ? String(one) : nil
    }
    /// What is written on a tile, as black on white, and where. Nothing if it is empty, or not only a few signs.
    private static func glyph(_ i: CGImage, _ r: CGRect) -> (CGImage, CGRect)? {
        guard let crop = i.cropping(to: r) else { return nil }
        let w = crop.width, h = crop.height
        var g = [UInt8](repeating: 0, count: w * h)
        func canvas<T>(_ f: (CGContext) -> T?) -> T? { g.withUnsafeMutableBytes { p in CGContext(data: p.baseAddress, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue).flatMap(f) } }
        guard canvas({ $0.draw(crop, in: CGRect(x: 0, y: 0, width: w, height: h)); return true }) == true else { return nil }
        var many = [Int](repeating: 0, count: 256); for v in g { many[Int(v)] += 1 }
        let ground = many.indices.max { many[$0] < many[$1] }!, far = g.reduce(0) { max($0, abs(Int($1) - ground)) }
        guard far > 40 else { return nil }
        var x0 = w, x1 = -1, y0 = h, y1 = -1
        for y in 0..<h { for x in 0..<w where abs(Int(g[y * w + x]) - ground) > far / 2 { x0 = min(x0, x); x1 = max(x1, x); y0 = min(y0, y); y1 = max(y1, y) } }
        let a = x1 - x0 + 1, b = y1 - y0 + 1
        guard b > 7, a > 1, a < b * 3, a < w - 1 || b < h - 1 else { return nil }
        for k in g.indices { g[k] = UInt8(255 - min(255, abs(Int(g[k]) - ground) * 255 / far)) }
        return canvas { $0.makeImage() }?.cropping(to: CGRect(x: x0, y: y0, width: a, height: b)).map { ($0, CGRect(x: r.minX + CGFloat(x0), y: r.minY + CGFloat(y0), width: CGFloat(a), height: CGFloat(b))) }
    }
    static func jpeg(_ i: CGImage, _ most: CGFloat = 1280) -> Data? {
        let f = min(1, most / CGFloat(max(i.width, i.height))), w = Int(CGFloat(i.width) * f), h = Int(CGFloat(i.height) * f)
        guard let c = CGContext(data: nil, width: w, height: h, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue) else { return nil }
        c.interpolationQuality = .high; c.draw(i, in: CGRect(x: 0, y: 0, width: w, height: h))
        let out = NSMutableData()
        guard let small = c.makeImage(), let d = CGImageDestinationCreateWithData(out, UTType.jpeg.identifier as CFString, 1, nil) else { return nil }
        CGImageDestinationAddImage(d, small, [kCGImageDestinationLossyCompressionQuality: 0.8] as CFDictionary)
        return CGImageDestinationFinalize(d) ? out as Data : nil
    }
    /// One colour, to find out whether a brain can see.
    public static func plain(red: CGFloat, green: CGFloat, blue: CGFloat) -> Data? {
        guard let c = CGContext(data: nil, width: 128, height: 128, bitsPerComponent: 8, bytesPerRow: 0, space: CGColorSpace(name: CGColorSpace.sRGB)!, bitmapInfo: CGImageAlphaInfo.noneSkipLast.rawValue) else { return nil }
        c.setFillColor(red: red, green: green, blue: blue, alpha: 1); c.fill(CGRect(x: 0, y: 0, width: 128, height: 128))
        return c.makeImage().flatMap { jpeg($0) }
    }
    private static func small(_ i: CGImage) -> [UInt8] {
        let w = 96, h = 64
        var out = [UInt8](repeating: 0, count: w * h)
        out.withUnsafeMutableBytes { b in
            guard let c = CGContext(data: b.baseAddress, width: w, height: h, bitsPerComponent: 8, bytesPerRow: w, space: CGColorSpaceCreateDeviceGray(), bitmapInfo: CGImageAlphaInfo.none.rawValue) else { return }
            c.interpolationQuality = .medium; c.draw(i, in: CGRect(x: 0, y: 0, width: w, height: h))
        }
        return out
    }
}
