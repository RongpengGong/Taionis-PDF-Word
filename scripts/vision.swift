import Foundation
import Vision
import ImageIO

let path = URL(fileURLWithPath: CommandLine.arguments[1])
let request = VNRecognizeTextRequest()
request.recognitionLevel = .accurate
request.usesLanguageCorrection = false
request.recognitionLanguages = ["zh-Hans","en-US"]
let handler = VNImageRequestHandler(url:path, options:[:])
try handler.perform([request])
let output = (request.results ?? []).compactMap { observation -> [String:Any]? in
    guard let candidate = observation.topCandidates(1).first else { return nil }
    let b = observation.boundingBox
    return ["text":candidate.string, "confidence":Double(candidate.confidence),
            "rect":[b.minX,1-b.maxY,b.maxX,1-b.minY]]
}
FileHandle.standardOutput.write(try JSONSerialization.data(withJSONObject:output))
