import AppKit
import ImageIO
import PDFKit
import UniformTypeIdentifiers
import Vision

/// What `PicturesKnack` needs macOS for. It only reads the originals and gives back data; the knack writes it.
enum PicturesMac {
    static func tools(_ m: Moment) -> PicturesKnack.Tools {
        PicturesKnack.Tools(
            chosen: { try chosen(m) },
            picture: { p, how in try autoreleasepool { try picture(p, how) } },
            bare: { p in try autoreleasepool { try bare(p) } },
            pdf: { try pdf($0, m) },
            lighter: { try lighter($0) },
            turned: { try turned($0, $1) },
            pages: { try paper($0, whole: false).pageCount },
            text: { p in try autoreleasepool { try text(p, language: m.store.load("settings", Reading()).language) } },
            copy: { try copy($0) },
            opens: { opens($0) },
            show: { NSWorkspace.shared.activateFileViewerSelecting($0.map { URL(fileURLWithPath: $0) }) },
            trash: { try FileManager.default.trashItem(at: URL(fileURLWithPath: $0), resultingItemURL: nil) }
        )
    }

    // MARK: which files

    private static let script = """
    set printed to ""
    tell application "Finder"
        set chosenItems to (get selection)
        repeat with oneItem in chosenItems
            set printed to printed & (POSIX path of (oneItem as alias)) & linefeed
        end repeat
    end tell
    return printed
    """
    /// The script never changes, and gets nothing from outside.
    private static func chosen(_ m: Moment) throws -> [String] {
        let p = Process(), out = Pipe(), bad = Pipe()
        p.executableURL = URL(fileURLWithPath: "/usr/bin/osascript")
        p.arguments = ["-e", script]
        p.standardOutput = out; p.standardError = bad; p.standardInput = FileHandle.nullDevice
        try p.run()
        // The first time, macOS asks the user whether it may. Long lists would fill the pipe, so it is read at once and ended by the clock.
        let end = Date().addingTimeInterval(45)
        DispatchQueue.global().async { while p.isRunning { if Date() > end || m.stopped() { p.terminate(); return }; Thread.sleep(forTimeInterval: 0.05) } }
        let printed: Data = out.fileHandleForReading.readDataToEndOfFile()
        let why = String(decoding: bad.fileHandleForReading.readDataToEndOfFile(), as: UTF8.self)
        p.waitUntilExit()
        try m.check()
        guard p.terminationStatus == 0 else {
            if why.contains("-1743") || why.isEmpty { throw Trouble("macOS did not let me ask the Finder. Allow TerpPilot to control Finder in System Settings, Privacy & Security, Automation") }
            throw Trouble("the Finder did not say what is selected")
        }
        let paths = try PicturesKnack.paths(String(decoding: printed, as: UTF8.self))
        for f in paths {
            let v = try? URL(fileURLWithPath: f).resourceValues(forKeys: [.ubiquitousItemDownloadingStatusKey])
            if v?.ubiquitousItemDownloadingStatus == .notDownloaded { throw Trouble("\(PicturesKnack.said(f)) is still in iCloud. Download it first") }
        }
        return paths
    }

    // MARK: pictures

    private static func source(_ p: String) throws -> CGImageSource {
        guard let s = CGImageSourceCreateWithURL(URL(fileURLWithPath: p) as CFURL, nil), CGImageSourceGetCount(s) > 0 else { throw Trouble("the picture could not be opened") }
        return s
    }
    private static func facts(_ s: CGImageSource) -> [CFString: Any] { (CGImageSourceCopyPropertiesAtIndex(s, 0, nil) as? [CFString: Any]) ?? [:] }

    /// Upright, and not larger than `edge`.
    private static func upright(_ s: CGImageSource, _ edge: Int?) throws -> CGImage {
        let f = facts(s)
        let w: Int = (f[kCGImagePropertyPixelWidth] as? NSNumber)?.intValue ?? 0
        let h: Int = (f[kCGImagePropertyPixelHeight] as? NSNumber)?.intValue ?? 0
        let own: Int = max(w, h)
        guard own > 0 else { throw Trouble("the picture could not be opened") }
        let long: Int = min(edge ?? own, own)
        let how: [CFString: Any] = [kCGImageSourceCreateThumbnailFromImageAlways: true, kCGImageSourceCreateThumbnailWithTransform: true, kCGImageSourceThumbnailMaxPixelSize: long]
        guard let i = CGImageSourceCreateThumbnailAtIndex(s, 0, how as CFDictionary) else { throw Trouble("the picture could not be opened") }
        return i
    }
    /// Drawn again: turned clockwise by 0, 90, 180 or 270 degrees, and on white where the format has no see-through.
    private static func drawn(_ i: CGImage, turn: Int, clear: Bool) throws -> CGImage {
        let w = CGFloat(i.width), h = CGFloat(i.height), side: Bool = turn == 90 || turn == 270
        let W: Int = side ? i.height : i.width, H: Int = side ? i.width : i.height
        let alpha: CGImageAlphaInfo = clear ? .premultipliedLast : .noneSkipLast
        func plate(_ space: CGColorSpace) -> CGContext? { CGContext(data: nil, width: W, height: H, bitsPerComponent: 8, bytesPerRow: 0, space: space, bitmapInfo: alpha.rawValue) }
        // Its own colours, if they can be drawn in. Grey ones and some with a wide range cannot.
        var canvas: CGContext?
        if let own = i.colorSpace, own.model == .rgb { canvas = plate(own) }
        guard let c = canvas ?? plate(CGColorSpaceCreateDeviceRGB()) else { throw Trouble("the picture is too large") }
        if !clear { c.setFillColor(red: 1, green: 1, blue: 1, alpha: 1); c.fill(CGRect(x: 0, y: 0, width: W, height: H)) }
        c.interpolationQuality = .high
        c.translateBy(x: CGFloat(W) / 2, y: CGFloat(H) / 2)
        c.rotate(by: -CGFloat(turn) * CGFloat.pi / 180)          // it counts against the clock
        c.draw(i, in: CGRect(x: -w / 2, y: -h / 2, width: w, height: h))
        guard let out = c.makeImage() else { throw Trouble("the picture could not be drawn") }
        return out
    }
    private static func written(_ i: CGImage, png: Bool, _ how: [CFString: Any]) throws -> Data {
        let out = NSMutableData(), type: String = png ? UTType.png.identifier : UTType.jpeg.identifier
        guard let d = CGImageDestinationCreateWithData(out, type as CFString, 1, nil) else { throw Trouble("the picture could not be saved") }
        CGImageDestinationAddImage(d, i, how as CFDictionary)
        guard CGImageDestinationFinalize(d) else { throw Trouble("the picture could not be saved") }
        return out as Data
    }
    private static func picture(_ p: String, _ how: PicturesKnack.Make) throws -> Data {
        let s = try source(p), png: Bool = how.ending == "png"
        let i = try drawn(try upright(s, how.edge), turn: how.turn, clear: png)
        var f: [CFString: Any] = [:]
        if how.facts {
            f = facts(s)
            f[kCGImagePropertyPixelWidth] = nil; f[kCGImagePropertyPixelHeight] = nil
            // The picture stands upright now, so it must not be turned a second time.
            f[kCGImagePropertyOrientation] = 1
            if var t = f[kCGImagePropertyTIFFDictionary] as? [CFString: Any] { t[kCGImagePropertyTIFFOrientation] = 1; f[kCGImagePropertyTIFFDictionary] = t }
        }
        f[kCGImageDestinationLossyCompressionQuality] = how.quality
        return try written(i, png: png, f)
    }

    private static let towns: [CFString] = [kCGImagePropertyIPTCCity, kCGImagePropertyIPTCSubLocation, kCGImagePropertyIPTCProvinceState, kCGImagePropertyIPTCCountryPrimaryLocationName]
    private static let marks: [String] = ["GPSLatitude", "GPSLongitude"]
    /// In what the format says about itself, and in the text that other programs add to it.
    private static func placed(_ s: CGImageSource, _ d: Data) -> Bool {
        for n in 0..<max(1, CGImageSourceGetCount(s)) {
            let f: [CFString: Any] = (CGImageSourceCopyPropertiesAtIndex(s, n, nil) as? [CFString: Any]) ?? [:]
            if let g = f[kCGImagePropertyGPSDictionary] as? [CFString: Any], !g.isEmpty { return true }
            if let t = f[kCGImagePropertyIPTCDictionary] as? [CFString: Any], towns.contains(where: { t[$0] != nil }) { return true }
        }
        return marks.contains { d.range(of: Data($0.utf8)) != nil }
    }
    private static func placed(_ d: Data) -> Bool {
        guard let s = CGImageSourceCreateWithData(d as CFData, nil), CGImageSourceGetCount(s) > 0 else { return true }
        return placed(s, d)
    }
    private static func bare(_ p: String) throws -> (Data, String)? {
        guard let d = try? Data(contentsOf: URL(fileURLWithPath: p), options: .mappedIfSafe) else { throw Trouble("the picture could not be opened") }
        let s = try source(p)
        guard placed(s, d) else { return nil }
        // Where the format allows it, only the place goes and the picture itself stays as it is, bit for bit.
        let out = NSMutableData()
        if let type = CGImageSourceGetType(s), let to = CGImageDestinationCreateWithData(out, type, CGImageSourceGetCount(s), nil) {
            let how: [CFString: Any] = [kCGImageMetadataShouldExcludeGPS: true]
            if CGImageDestinationCopyImageSource(to, s, how as CFDictionary, nil), !placed(out as Data) { return (out as Data, PicturesKnack.ending(p)) }
        }
        // For the others it is saved again, with nothing but the day it was taken.
        let png: Bool = PicturesKnack.ending(p) == "png"
        var keep: [CFString: Any] = [kCGImageDestinationLossyCompressionQuality: 0.95]
        if let e = facts(s)[kCGImagePropertyExifDictionary] as? [CFString: Any], let day = e[kCGImagePropertyExifDateTimeOriginal] { keep[kCGImagePropertyExifDictionary] = [kCGImagePropertyExifDateTimeOriginal: day] }
        let again: Data = try written(try drawn(try upright(s, nil), turn: 0, clear: png), png: png, keep)
        guard !placed(again) else { throw Trouble("the location could not be taken out") }
        return (again, png ? "png" : "jpg")
    }

    private struct Reading: Codable { var language = Tongue.en }
    private static func text(_ p: String, language: Tongue) throws -> String {
        let i = try upright(try source(p), 4000)
        let found: [VNRecognizedTextObservation]
        do { found = try Eyes.recognized(i, language: language, photo: true) } catch { throw Trouble("macOS could not read the picture") }
        return found.compactMap { r -> String? in r.topCandidates(1).first.flatMap { $0.confidence > 0.25 ? $0.string : nil } }.joined(separator: "\n")
    }
    private static func copy(_ t: String) throws -> () throws -> Void {
        let b = NSPasteboard.general
        // A password that lies there is not fetched, not even for "undo".
        let types: [String] = (b.types ?? []).map(\.rawValue), secret: Bool = SnippetsKnack.isSecret(types, source: "")
        let old: [NSPasteboardItem] = secret ? [] : (b.pasteboardItems ?? []).map { i in
            let n = NSPasteboardItem()
            for k in i.types { if let d = i.data(forType: k) { n.setData(d, forType: k) } }
            return n
        }
        b.clearContents()
        guard b.setString(t, forType: .string), b.string(forType: .string) == t else { throw Trouble("the clipboard did not take it") }
        let mine = b.changeCount
        return {
            guard !secret else { throw Trouble("what was on the clipboard before was marked as secret, so I did not keep it") }
            guard NSPasteboard.general.changeCount == mine else { throw Trouble("something else was copied since") }
            NSPasteboard.general.clearContents()
            if !old.isEmpty { NSPasteboard.general.writeObjects(old) }
        }
    }

    // MARK: PDFs

    /// `whole`: its pages are wanted, not only their number. A protected PDF would lose its protection in the copy, and that is not for this program to take off.
    private static func paper(_ p: String, whole: Bool) throws -> PDFDocument {
        guard let d = PDFDocument(url: URL(fileURLWithPath: p)) else { throw Trouble("\(PicturesKnack.said(p)) could not be opened") }
        guard !d.isLocked else { throw Trouble("\(PicturesKnack.said(p)) needs a password") }
        guard !whole || !d.isEncrypted else { throw Trouble("\(PicturesKnack.said(p)) is protected, so I leave it as it is") }
        return d
    }
    private static func data(_ d: PDFDocument, _ how: [AnyHashable: Any] = [:]) throws -> Data {
        guard let out = d.dataRepresentation(options: how) else { throw Trouble("the PDF could not be saved") }
        return out
    }
    private static func lighter(_ p: String) throws -> Data {
        try data(try paper(p, whole: true), [PDFDocumentWriteOption.saveImagesAsJPEGOption: true, PDFDocumentWriteOption.optimizeImagesForScreenOption: true])
    }
    private static func turned(_ p: String, _ by: Int) throws -> Data {
        let d = try paper(p, whole: true)
        for n in 0..<d.pageCount { if let g = d.page(at: n) { g.rotation = (g.rotation + by) % 360 } }
        return try data(d)
    }
    /// One page with the picture on it. A JPEG goes into a PDF as it is, anything else would make it huge.
    private static func leaf(_ p: String) throws -> Data {
        let j: Data = try picture(p, PicturesKnack.Make(edge: 3000, quality: 0.85, facts: false))
        guard let from = CGDataProvider(data: j as CFData), let i = CGImage(jpegDataProviderSource: from, decode: nil, shouldInterpolate: true, intent: .defaultIntent) else { throw Trouble("\(PicturesKnack.said(p)) could not be opened") }
        let (w, h) = PicturesKnack.sheet(i.width, i.height), out = NSMutableData()
        var box = CGRect(x: 0, y: 0, width: w, height: h)
        guard let to = CGDataConsumer(data: out as CFMutableData), let c = CGContext(consumer: to, mediaBox: &box, nil) else { throw Trouble("the PDF could not be made") }
        c.beginPage(mediaBox: &box); c.draw(i, in: box); c.endPage(); c.closePDF()
        return out as Data
    }
    private static func pdf(_ all: [String], _ m: Moment) throws -> Data {
        let out = PDFDocument()
        var kept: [PDFDocument] = [], want = 0          // a page needs its document until all is written
        let end = Date().addingTimeInterval(90)
        for p in all {
            try m.check()
            guard Date() < end else { throw Trouble("that took too long. Select fewer files") }
            let d: PDFDocument
            if PicturesKnack.isPaper(p) { d = try paper(p, whole: true) } else {
                let one: Data
                do { one = try autoreleasepool { try leaf(p) } } catch let h as Halt { throw h } catch { throw Trouble("\(PicturesKnack.said(p)) could not be opened") }
                guard let made = PDFDocument(data: one) else { throw Trouble("the PDF could not be made") }
                d = made
            }
            kept.append(d); want += d.pageCount
            for n in 0..<d.pageCount { if let g = d.page(at: n)?.copy() as? PDFPage { out.insert(g, at: out.pageCount) } }
        }
        guard want > 0, out.pageCount == want else { throw Trouble("not every page could be taken over, so I made nothing") }
        let done = try data(out)
        return withExtendedLifetime(kept) { done }
    }

    private static func opens(_ p: String) -> Bool {
        if PicturesKnack.isPaper(p) { return (PDFDocument(url: URL(fileURLWithPath: p))?.pageCount ?? 0) > 0 }
        guard let s = CGImageSourceCreateWithURL(URL(fileURLWithPath: p) as CFURL, nil) else { return false }
        return CGImageSourceGetCount(s) > 0 && CGImageSourceCreateImageAtIndex(s, 0, nil) != nil
    }
}
