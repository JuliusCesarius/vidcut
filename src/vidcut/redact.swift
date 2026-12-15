// Text finder and box masker for `vidcut render --mask-pii` (macOS only).
//   redact ocr   <video> <out.json>             words and boxes per changed frame
//   redact apply <video> <boxes.json> <out.mp4> cover the boxes
import AVFoundation
import CoreImage
import CoreText
import Foundation
import Vision

func die(_ msg: String) -> Never {
    FileHandle.standardError.write((msg + "\n").data(using: .utf8)!)
    exit(1)
}

func say(_ msg: String) {
    print(msg)
    fflush(stdout)
}

func openVideo(_ path: String) -> (AVAssetReader, AVAssetReaderTrackOutput, AVAssetTrack) {
    let asset = AVURLAsset(url: URL(fileURLWithPath: path))
    guard let track = asset.tracks(withMediaType: .video).first,
          let reader = try? AVAssetReader(asset: asset) else { die("Can't read \(path)") }
    let out = AVAssetReaderTrackOutput(track: track, outputSettings: [
        kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA])
    out.alwaysCopiesSampleData = false
    reader.add(out)
    if !reader.startReading() { die("Can't decode \(path)") }
    return (reader, out, track)
}

// Every 3rd pixel of every 3rd row, one channel: enough to notice a changed character.
func signature(_ buf: CVPixelBuffer) -> [UInt8] {
    CVPixelBufferLockBaseAddress(buf, .readOnly)
    defer { CVPixelBufferUnlockBaseAddress(buf, .readOnly) }
    let w = CVPixelBufferGetWidth(buf), h = CVPixelBufferGetHeight(buf)
    let stride = CVPixelBufferGetBytesPerRow(buf)
    let base = CVPixelBufferGetBaseAddress(buf)!.assumingMemoryBound(to: UInt8.self)
    var sig: [UInt8] = []
    sig.reserveCapacity((w / 3 + 1) * (h / 3 + 1))
    for y in Swift.stride(from: 0, to: h, by: 3) {
        for x in Swift.stride(from: 0, to: w, by: 3) { sig.append(base[y * stride + x * 4 + 1]) }
    }
    return sig
}

// Box (top-left pixels) around what changed, or nil if the picture is the same.
func changedRect(_ a: [UInt8], _ b: [UInt8], _ width: Int, _ height: Int) -> CGRect? {
    let cols = (width + 2) / 3
    var n = 0, x0 = width, y0 = height, x1 = 0, y1 = 0
    for i in 0..<a.count where abs(Int(a[i]) - Int(b[i])) > 24 {
        n += 1
        let x = (i % cols) * 3, y = (i / cols) * 3
        x0 = min(x0, x); y0 = min(y0, y); x1 = max(x1, x + 3); y1 = max(y1, y + 3)
    }
    return n > 6 ? CGRect(x: x0, y: y0, width: x1 - x0, height: y1 - y0) : nil
}

// Where each character starts inside its word, as fractions 0...1. Vision only
// boxes whole words, so measure the word in the system font and scale it.
func offsets(_ word: String) -> [Double] {
    let font = CTFontCreateUIFontForLanguage(.system, 14, nil)!
    let text = NSAttributedString(string: word, attributes: [
        NSAttributedString.Key(kCTFontAttributeName as String): font])
    let line = CTLineCreateWithAttributedString(text)
    let total = max(0.001, CTLineGetTypographicBounds(line, nil, nil, nil))
    var at = 0, result: [Double] = []
    for scalar in word.unicodeScalars {
        result.append(Double(CTLineGetOffsetForStringIndex(line, at, nil)) / total)
        at += scalar.utf16.count
    }
    return result + [1.0]
}

// Vision glues a leading icon to the next word ("✓name"), which shifts every
// character position. A blank column that wide can't be inside a word, so
// return where the text really starts after it.
func afterIcon(_ buf: CVPixelBuffer, _ r: CGRect) -> CGFloat? {
    CVPixelBufferLockBaseAddress(buf, .readOnly)
    defer { CVPixelBufferUnlockBaseAddress(buf, .readOnly) }
    let width = CVPixelBufferGetWidth(buf), height = CVPixelBufferGetHeight(buf)
    let stride = CVPixelBufferGetBytesPerRow(buf)
    let base = CVPixelBufferGetBaseAddress(buf)!.assumingMemoryBound(to: UInt8.self)
    let x0 = max(0, Int(r.minX)), x1 = min(width, Int(r.minX + min(r.width, r.height * 2.5)))
    let y0 = max(0, Int(r.minY)), y1 = min(height, Int(r.maxY))
    if x1 - x0 < 4 || y1 - y0 < 4 { return nil }
    func light(_ x: Int, _ y: Int) -> Int { Int(base[y * stride + x * 4 + 1]) }
    let bg = light(max(0, x0 - 3), y0)
    var blank = 0, inked = false
    for x in x0..<x1 {
        if (y0..<y1).contains(where: { abs(light(x, $0) - bg) > 40 }) {
            if inked && CGFloat(blank) >= r.height * 0.3 { return CGFloat(x) }
            inked = true
            blank = 0
        } else {
            blank += 1
        }
    }
    return nil
}

struct Line { var words: [[String: Any]]; var rect: CGRect }

// Reads the text inside `region` (top-left pixels) of the frame.
func readText(_ buf: CVPixelBuffer, _ region: CGRect) -> [Line] {
    let w = CGFloat(CVPixelBufferGetWidth(buf)), h = CGFloat(CVPixelBufferGetHeight(buf))
    let roi = CGRect(x: region.minX / w, y: 1 - region.maxY / h, width: region.width / w, height: region.height / h)
        .intersection(CGRect(x: 0, y: 0, width: 1, height: 1))
    let req = VNRecognizeTextRequest()
    req.recognitionLevel = .accurate
    req.usesLanguageCorrection = false
    req.recognitionLanguages = ["es-ES", "en-US"]
    req.regionOfInterest = roi
    req.minimumTextHeight = Float(min(0.5, 0.006 / roi.height))
    do { try VNImageRequestHandler(cvPixelBuffer: buf, options: [:]).perform([req]) }
    catch { die("Text recognition failed: \(error.localizedDescription)") }
    // Vision answers relative to the region, origin bottom-left.
    func pixels(_ r: CGRect) -> CGRect {
        CGRect(x: (roi.minX + r.minX * roi.width) * w, y: (1 - roi.minY - r.maxY * roi.height) * h,
               width: r.width * roi.width * w, height: r.height * roi.height * h)
    }
    var lines: [Line] = []
    for obs in req.results ?? [] {
        guard let top = obs.topCandidates(1).first else { continue }
        let text = top.string
        var words: [[String: Any]] = []
        for part in text.split(whereSeparator: { $0.isWhitespace }) {
            let found = (try? top.boundingBox(for: part.startIndex..<part.endIndex))??.boundingBox
            let r = pixels(found ?? obs.boundingBox)
            var word = String(part), box = r
            if word.count > 2, let start = afterIcon(buf, r) {
                word = String(word.dropFirst())
                box = CGRect(x: start, y: r.minY, width: r.maxX - start, height: r.height)
            }
            words.append(["t": word, "b": [box.minX, box.minY, box.width, box.height], "x": offsets(word)])
        }
        if !words.isEmpty { lines.append(Line(words: words, rect: pixels(obs.boundingBox))) }
    }
    return lines
}

// Re-read only around the change; lines elsewhere are kept as they were.
func update(_ lines: [Line], _ buf: CVPixelBuffer, _ dirty: CGRect) -> [Line] {
    let full = CGRect(x: 0, y: 0, width: CVPixelBufferGetWidth(buf), height: CVPixelBufferGetHeight(buf))
    var region = dirty.insetBy(dx: -24, dy: -24)
    var grew = true
    while grew {   // never cut through a known line
        grew = false
        for line in lines where region.intersects(line.rect) && !region.contains(line.rect) {
            region = region.union(line.rect.insetBy(dx: -8, dy: -8))
            grew = true
        }
    }
    region = region.intersection(full)
    if region.width * region.height > full.width * full.height * 0.4 { return readText(buf, full) }
    return lines.filter { !region.intersects($0.rect) } + readText(buf, region)
}

func ocr(_ video: String, _ out: String) {
    let (reader, output, track) = openVideo(video)
    let expected = Int((CMTimeGetSeconds(track.timeRange.duration) * Double(track.nominalFrameRate)).rounded())
    var groups: [[String: Any]] = []
    var last: [UInt8] = []
    var lines: [Line] = []
    var previous = Data()
    var n = 0
    while let sample = output.copyNextSampleBuffer() {
        autoreleasepool {
            guard let buf = CMSampleBufferGetImageBuffer(sample) else { return }
            let sig = signature(buf)
            let w = CVPixelBufferGetWidth(buf), h = CVPixelBufferGetHeight(buf)
            let dirty = last.isEmpty ? CGRect(x: 0, y: 0, width: w, height: h) : changedRect(sig, last, w, h)
            if let dirty = dirty {
                lines = last.isEmpty ? readText(buf, dirty) : update(lines, buf, dirty)
                last = sig
                let words = lines.map { $0.words }
                let key = try! JSONSerialization.data(withJSONObject: words, options: [.sortedKeys])
                if key != previous { groups.append(["from": n, "lines": words]); previous = key }
            }
            if n % 30 == 0 { say("Masking: reading text, frame \(n) of \(expected)") }
            n += 1
        }
    }
    if reader.status != .completed { die("Stopped while reading \(video)") }
    let data = try! JSONSerialization.data(withJSONObject: ["frames": n, "groups": groups])
    do { try data.write(to: URL(fileURLWithPath: out)) } catch { die("Can't write \(out)") }
}

// A flat rounded bar, a shade lighter (or darker) than what is behind the text.
// Nothing of the original survives inside it.
func bar(_ buf: CVPixelBuffer, _ rect: CGRect) -> CIImage {
    CVPixelBufferLockBaseAddress(buf, .readOnly)
    defer { CVPixelBufferUnlockBaseAddress(buf, .readOnly) }
    let height = CVPixelBufferGetHeight(buf), stride = CVPixelBufferGetBytesPerRow(buf)
    let base = CVPixelBufferGetBaseAddress(buf)!.assumingMemoryBound(to: UInt8.self)
    // rect is bottom-left origin, the buffer is top-left
    let top = max(0, height - Int(rect.maxY)), bottom = min(height, height - Int(rect.minY))
    var samples: [(Int, Int, Int)] = []
    for y in top..<bottom {
        for x in Swift.stride(from: Int(rect.minX), to: Int(rect.maxX), by: 2) {
            let p = y * stride + x * 4   // BGRA
            samples.append((Int(base[p + 2]), Int(base[p + 1]), Int(base[p])))
        }
    }
    samples.sort { $0.0 + $0.1 + $0.2 < $1.0 + $1.1 + $1.2 }
    // text is the minority of pixels, so the median is the background
    let bg = samples.isEmpty ? (0, 0, 0) : samples[samples.count / 2]
    let shift = bg.0 + bg.1 + bg.2 < 384 ? 42 : -34
    func part(_ v: Int) -> CGFloat { CGFloat(min(255, max(0, v + shift))) / 255 }
    let color = CIColor(red: part(bg.0), green: part(bg.1), blue: part(bg.2))
    return CIFilter(name: "CIRoundedRectangleGenerator", parameters: [
        "inputExtent": CIVector(cgRect: rect), "inputRadius": min(6, rect.height / 2),
        "inputColor": color])!.outputImage!.cropped(to: rect)
}

func apply(_ video: String, _ boxesPath: String, _ out: String) {
    guard let data = FileManager.default.contents(atPath: boxesPath),
          let spans = (try? JSONSerialization.jsonObject(with: data)) as? [[String: Any]]
    else { die("Can't read \(boxesPath)") }
    let (reader, output, track) = openVideo(video)
    let size = track.naturalSize
    let url = URL(fileURLWithPath: out)
    try? FileManager.default.removeItem(at: url)
    guard let writer = try? AVAssetWriter(outputURL: url, fileType: .mp4) else { die("Can't write \(out)") }
    let input = AVAssetWriterInput(mediaType: .video, outputSettings: [
        AVVideoCodecKey: AVVideoCodecType.h264,
        AVVideoWidthKey: Int(size.width), AVVideoHeightKey: Int(size.height),
        AVVideoCompressionPropertiesKey: [
            AVVideoAverageBitRateKey: max(4_000_000, Int(size.width * size.height * 6))]])
    input.expectsMediaDataInRealTime = false
    let adaptor = AVAssetWriterInputPixelBufferAdaptor(assetWriterInput: input, sourcePixelBufferAttributes: [
        kCVPixelBufferPixelFormatTypeKey as String: kCVPixelFormatType_32BGRA,
        kCVPixelBufferWidthKey as String: Int(size.width),
        kCVPixelBufferHeightKey as String: Int(size.height)])
    writer.add(input)
    writer.shouldOptimizeForNetworkUse = true
    if !writer.startWriting() { die("Can't write \(out)") }

    let context = CIContext()
    var n = 0, span = 0, started = false
    while let sample = output.copyNextSampleBuffer() {
        autoreleasepool {
            guard let buf = CMSampleBufferGetImageBuffer(sample) else { return }
            let time = CMSampleBufferGetPresentationTimeStamp(sample)
            if !started { writer.startSession(atSourceTime: time); started = true }
            while span + 1 < spans.count && (spans[span + 1]["from"] as! Int) <= n { span += 1 }
            let boxes = spans.isEmpty ? [] : spans[span]["boxes"] as! [[Double]]
            let source = CIImage(cvPixelBuffer: buf)
            var image = source
            for b in boxes {
                // boxes are top-left origin; Core Image is bottom-left
                let rect = CGRect(x: b[0], y: Double(size.height) - b[1] - b[3], width: b[2], height: b[3])
                    .intersection(source.extent).integral
                if rect.isEmpty { continue }
                image = bar(buf, rect).composited(over: image)
            }
            var dest: CVPixelBuffer?
            CVPixelBufferPoolCreatePixelBuffer(nil, adaptor.pixelBufferPool!, &dest)
            guard let target = dest else { die("Out of video buffers") }
            context.render(image, to: target)
            while !input.isReadyForMoreMediaData { usleep(2000) }
            if !adaptor.append(target, withPresentationTime: time) { die("Can't write frame \(n)") }
            if n % 30 == 0 { say("Masking: covering text, frame \(n)") }
            n += 1
        }
    }
    if reader.status != .completed { die("Stopped while reading \(video)") }
    input.markAsFinished()
    let done = DispatchSemaphore(value: 0)
    writer.finishWriting { done.signal() }
    done.wait()
    if writer.status != .completed { die("Can't finish \(out)") }
}

let a = CommandLine.arguments
if a.count == 4 && a[1] == "ocr" { ocr(a[2], a[3]) }
else if a.count == 5 && a[1] == "apply" { apply(a[2], a[3], a[4]) }
else { die("usage: redact ocr <video> <out.json> | apply <video> <boxes.json> <out.mp4>") }
