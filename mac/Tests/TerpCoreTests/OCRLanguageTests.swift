import Testing
import Vision
@testable import TerpCore

@Suite struct OCRLanguageTests {
    @Test func simplifiedChineseOnlyWhenAvailable() {
        #expect(Eyes.simplifiedChinese(in: ["en-US", "zh-Hans", "fr-FR"]) == ["zh-Hans", "en-US"])
        #expect(Eyes.simplifiedChinese(in: ["zh-Hans"]) == ["zh-Hans"])
        #expect(Eyes.simplifiedChinese(in: ["zh-Hant", "en-US"]) == nil)
    }

    @Test func actualVisionRequestsRespectTheSelectedLanguage() throws {
        let original = Eyes.reader(.en)
        #expect(Eyes.reader(.de).recognitionLanguages == original.recognitionLanguages)
        #expect(!original.usesLanguageCorrection)
        #expect(Eyes.reader(.en, photo: true).automaticallyDetectsLanguage)
        let supported = try original.supportedRecognitionLanguages()
        for photo in [false, true] {
            let request = Eyes.reader(.zh, photo: photo)
            #expect(request.usesLanguageCorrection == photo)
            if supported.contains("zh-Hans") {
                #expect(request.recognitionLanguages.first == "zh-Hans")
                if supported.contains("en-US") { #expect(request.recognitionLanguages.contains("en-US")) }
            } else {
                #expect(request.recognitionLanguages == original.recognitionLanguages)
                #expect(request.automaticallyDetectsLanguage == photo)
            }
        }
    }
}
