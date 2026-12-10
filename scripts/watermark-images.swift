import AppKit
import CryptoKit
import Foundation

let watermarkText = "Mộc Tâm : 0898765865"
let manifestFile = ".watermark-manifest.json"
let supportedExtensions: Set<String> = ["jpg", "jpeg", "png"]

struct WatermarkCLI {
    static func sha256Hex(of data: Data) -> String {
        let digest = SHA256.hash(data: data)
        return digest.map { String(format: "%02x", $0) }.joined()
    }

    static func loadManifest(at path: String) -> [String: String] {
        guard let data = try? Data(contentsOf: URL(fileURLWithPath: path)),
              let dict = try? JSONSerialization.jsonObject(with: data) as? [String: String] else {
            return [:]
        }
        return dict
    }

    static func saveManifest(_ manifest: [String: String], to path: String) throws {
        let sortedKeys = manifest.keys.sorted()
        var ordered: [String: String] = [:]
        for k in sortedKeys { ordered[k] = manifest[k] }
        let data = try JSONSerialization.data(withJSONObject: ordered, options: [.prettyPrinted, .sortedKeys])
        var finalData = data
        if let newline = "\n".data(using: .utf8) {
            finalData.append(newline)
        }
        try finalData.write(to: URL(fileURLWithPath: path), options: .atomic)
    }

    static func applyWatermark(to inputURL: URL, outputURL: URL) throws {
        guard let imageData = try? Data(contentsOf: inputURL),
              let rep = NSBitmapImageRep(data: imageData) else {
            throw NSError(domain: "Watermark", code: 1, userInfo: [NSLocalizedDescriptionKey: "Không đọc được ảnh: \(inputURL.path)"])
        }

        let width = rep.pixelsWide
        let height = rep.pixelsHigh
        guard width > 0 && height > 0 else {
            throw NSError(domain: "Watermark", code: 2, userInfo: [NSLocalizedDescriptionKey: "Kích thước ảnh không hợp lệ: \(inputURL.path)"])
        }

        guard let canvasRep = NSBitmapImageRep(
            bitmapDataPlanes: nil,
            pixelsWide: width,
            pixelsHigh: height,
            bitsPerSample: 8,
            samplesPerPixel: 4,
            hasAlpha: true,
            isPlanar: false,
            colorSpaceName: .deviceRGB,
            bytesPerRow: 0,
            bitsPerPixel: 0
        ) else {
            throw NSError(domain: "Watermark", code: 3, userInfo: [NSLocalizedDescriptionKey: "Không khởi tạo được vùng vẽ cho ảnh: \(inputURL.path)"])
        }
        canvasRep.size = NSSize(width: width, height: height)

        guard let context = NSGraphicsContext(bitmapImageRep: canvasRep) else {
            throw NSError(domain: "Watermark", code: 4, userInfo: [NSLocalizedDescriptionKey: "Không tạo được NSGraphicsContext"])
        }

        NSGraphicsContext.saveGraphicsState()
        NSGraphicsContext.current = context
        let cg = context.cgContext
        cg.interpolationQuality = .high

        // Vẽ ảnh gốc đúng kích thước pixel
        let fullRect = NSRect(x: 0, y: 0, width: width, height: height)
        if let cgImage = rep.cgImage {
            cg.draw(cgImage, in: fullRect)
        }

        let minDim = CGFloat(min(width, height))
        let maxDim = CGFloat(max(width, height))

        // Lớp 1: Chữ chìm chéo nhẹ chống cắt ghép (hiện rõ dịu mắt trên cả nền trắng và nền tối)
        let tileFontSize = max(16.0, minDim * 0.032)
        let tileFont = NSFont(name: "HelveticaNeue-Bold", size: tileFontSize) ?? NSFont.boldSystemFont(ofSize: tileFontSize)

        let darkShadowAttrs: [NSAttributedString.Key: Any] = [
            .font: tileFont,
            .foregroundColor: NSColor(calibratedRed: 0.04, green: 0.13, blue: 0.09, alpha: 0.15)
        ]
        let lightTileAttrs: [NSAttributedString.Key: Any] = [
            .font: tileFont,
            .foregroundColor: NSColor(calibratedRed: 0.98, green: 0.97, blue: 0.95, alpha: 0.22)
        ]

        let attrSample = NSAttributedString(string: watermarkText, attributes: lightTileAttrs)
        let textSize = attrSample.size()
        let stepX = max(textSize.width * 1.45, minDim * 0.42)
        let stepY = max(textSize.height * 4.2, minDim * 0.24)

        cg.saveGState()
        cg.translateBy(x: CGFloat(width) / 2.0, y: CGFloat(height) / 2.0)
        cg.rotate(by: -26.0 * .pi / 180.0)
        let span = maxDim * 1.5
        var rowIdx = 0
        var y = -span
        while y <= span {
            let xOffset = (rowIdx % 2 == 0) ? 0.0 : stepX * 0.5
            var x = -span + xOffset
            while x <= span {
                let darkStr = NSAttributedString(string: watermarkText, attributes: darkShadowAttrs)
                let lightStr = NSAttributedString(string: watermarkText, attributes: lightTileAttrs)
                darkStr.draw(at: NSPoint(x: x + 1.2, y: y - 1.2))
                lightStr.draw(at: NSPoint(x: x, y: y))
                x += stepX
            }
            rowIdx += 1
            y += stepY
        }
        cg.restoreGState()

        // Lớp 2: Nhãn dấu bản quyền sắc nét ở góc dưới bên phải
        let badgeFontSize = max(14.0, minDim * 0.026)
        let badgeFont = NSFont(name: "HelveticaNeue-Bold", size: badgeFontSize) ?? NSFont.boldSystemFont(ofSize: badgeFontSize)
        let badgeTextAttrs: [NSAttributedString.Key: Any] = [
            .font: badgeFont,
            .foregroundColor: NSColor(calibratedRed: 0.93, green: 0.85, blue: 0.56, alpha: 0.96)
        ]
        let badgeStr = NSAttributedString(string: watermarkText, attributes: badgeTextAttrs)
        let badgeTextSize = badgeStr.size()
        let padX = badgeFontSize * 0.85
        let padY = badgeFontSize * 0.45
        let margin = max(14.0, minDim * 0.025)

        let pillW = badgeTextSize.width + padX * 2.0
        let pillH = badgeTextSize.height + padY * 2.0
        let pillX = CGFloat(width) - pillW - margin
        let pillY = margin
        let pillRect = NSRect(x: pillX, y: pillY, width: pillW, height: pillH)
        let pillPath = NSBezierPath(roundedRect: pillRect, xRadius: pillH / 2.0, yRadius: pillH / 2.0)

        NSColor(calibratedRed: 0.04, green: 0.13, blue: 0.09, alpha: 0.78).setFill()
        pillPath.fill()
        NSColor(calibratedRed: 0.83, green: 0.69, blue: 0.22, alpha: 0.75).setStroke()
        pillPath.lineWidth = max(1.2, minDim * 0.002)
        pillPath.stroke()

        badgeStr.draw(at: NSPoint(x: pillX + padX, y: pillY + padY))

        NSGraphicsContext.restoreGraphicsState()

        let ext = outputURL.pathExtension.lowercased()
        let encodedData: Data?
        if ext == "png" {
            encodedData = canvasRep.representation(using: .png, properties: [:])
        } else {
            encodedData = canvasRep.representation(using: .jpeg, properties: [.compressionFactor: 0.90])
        }

        guard let finalBytes = encodedData else {
            throw NSError(domain: "Watermark", code: 5, userInfo: [NSLocalizedDescriptionKey: "Không xuất được dữ liệu ảnh"])
        }
        try finalBytes.write(to: outputURL, options: .atomic)
    }
}

let args = CommandLine.arguments
if args.count >= 4 && args[1] == "--preview" {
    let input = URL(fileURLWithPath: args[2])
    let output = URL(fileURLWithPath: args[3])
    try WatermarkCLI.applyWatermark(to: input, outputURL: output)
    print("Preview written:", output.path)
    exit(0)
}

let rootURL = URL(fileURLWithPath: FileManager.default.currentDirectoryPath)
let manifestPath = rootURL.appendingPathComponent(manifestFile).path
var manifest = WatermarkCLI.loadManifest(at: manifestPath)

let enumerator = FileManager.default.enumerator(
    at: rootURL,
    includingPropertiesForKeys: [.isRegularFileKey],
    options: [.skipsHiddenFiles]
)

var imageFiles: [String] = []
while let fileURL = enumerator?.nextObject() as? URL {
    let relPath = fileURL.path.replacingOccurrences(of: rootURL.path + "/", with: "")
    if relPath.hasPrefix(".git") || relPath.hasPrefix("scripts/") || relPath.hasPrefix(".agents/") || relPath.hasPrefix("content-inbox/") || relPath.hasPrefix("content-published/") || relPath.hasPrefix("studio/") {
        continue
    }
    let ext = fileURL.pathExtension.lowercased()
    if supportedExtensions.contains(ext) {
        imageFiles.append(relPath)
    }
}
imageFiles.sort()

var processedCount = 0
var skippedCount = 0

for relPath in imageFiles {
    let fileURL = rootURL.appendingPathComponent(relPath)
    let rawData = try Data(contentsOf: fileURL)
    let currentHash = WatermarkCLI.sha256Hex(of: rawData)
    if manifest[relPath] == currentHash {
        skippedCount += 1
        continue
    }
    try WatermarkCLI.applyWatermark(to: fileURL, outputURL: fileURL)
    let newData = try Data(contentsOf: fileURL)
    manifest[relPath] = WatermarkCLI.sha256Hex(of: newData)
    processedCount += 1
    print("Watermarked:", relPath)
}

try WatermarkCLI.saveManifest(manifest, to: manifestPath)
print("Done. Watermarked: \(processedCount), Skipped (already watermarked): \(skippedCount)")
