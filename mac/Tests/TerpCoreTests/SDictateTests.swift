import Foundation
import Testing
@testable import TerpCore

/// What a hostile reader found: words that got lost, doubled or turned into something else.
@Suite struct SDictateTests {
    @Test(arguments: [
        "Uh-huh, I agree.", "We looked at all five, no one left.", "We need two, no one cares.", "We sold ten, well five of them were free.", "Come at five, no, make it quick.", "The meeting is at noon, actually make it work.", "I will do it, no, make it happen.",
        "There was no question mark at the end.", "The list needs no comma there.", "Use comma separated values.", "Export semicolon separated files.", "He has cancer of colon, liver and lung.", "The car came to full stop.",
        "The first bullet point needs work.", "Add new line characters.", "There are two bullet point styles.", "The plan, in quotes, is done.", "Delete the word um from it.", "Look at capital allowance rules.", "Twenty fifteen minute talks.", "Turn all caps on, please.",
    ]) func staysAsSaid(_ t: String) { #expect(Dictation.written(t) == t) }

    @Test(arguments: [
        ("I got a quote for the roof and she said quote yes unquote.", "I got a quote for the roof and she said \"yes\"."), ("Um, so it is.", "So it is."), ("We need ten, no, five of them.", "We need five of them."), ("Did it stop question mark", "Did it stop?"),
        ("In twenty fifteen we met", "In 2015 we met"), ("The red one, no, make that the blue one.", "The blue one."), ("Milk comma eggs", "Milk, eggs"), ("Hello new line bye", "Hello\nBye"), ("Is it over question mark", "Is it over?"),
    ]) func stillWorks(_ t: String, _ want: String) { #expect(Dictation.written(t).lowercased() == want.lowercased()) }

    @Test(arguments: [(Tongue.es, "Tenemos la nueva línea de productos."), (.es, "Hay nueva línea de metro."), (.fr, "La nouvelle ligne de métro est là."), (.it, "Una nuova riga di abiti"), (.it, "È a capo del progetto."), (.de, "Das ist die neue Zeile im Text"), (.pt, "A nova linha de metrô abriu.")])
    func otherTonguesTalkAboutLines(_ l: Tongue, _ t: String) { #expect(l.dictated(t) == t) }
    @Test func otherTonguesStillBreak() {
        #expect(Tongue.es.dictated("Hola nueva línea adiós") == "Hola\nadiós"); #expect(Tongue.de.dictated("Hallo, neue Zeile, wie geht es?") == "Hallo\nwie geht es?"); #expect(Tongue.de.dictated("Neuer Absatz.") == "\n\n"); #expect(Tongue.it.dictated("Ciao a capo come va") == "Ciao\ncome va"); #expect(Tongue.fr.dictated("Bonjour, à la ligne, merci") == "Bonjour\nmerci")
    }
    /// "Comma" is a paragraph in Italian, and "colon" a part of the body in French.
    @Test func englishSignsStayEnglish() throws {
        var s = Dictation.Sheet(foreign: true); _ = try s.hear("Articolo tre", before: ""); _ = try s.hear("Comma", before: "Articolo tre"); #expect(s.typed == "Articolo tre Comma")
        var e = Dictation.Sheet(); _ = try e.hear("Hello", before: ""); _ = try e.hear("Comma", before: "Hello"); #expect(e.typed == "Hello,")
    }
    @Test func hayIsNoGreetingInASentence() {
        for t in ["We put hay tarp on it", "They cut hay turf and more"] { #expect(Wake.find(t) == nil) }
        #expect(Wake.find("Hay turp open YouTube") == "Open YouTube"); #expect(Wake.find("See you later. Hay terp, open Notes") == "Open Notes")
    }
    /// Ordinary talk without any word that is a command or a number comes out word for word.
    @Test func everyWordIsKept() {
        let all = "lamp house green river went slowly because Anna Peter bread window they often sing under old bridge maybe carton umbrella period colon quote line paragraph".split(separator: " ").map(String.init)
        var x: UInt64 = 7
        func next(_ n: Int) -> Int { x = x &* 6364136223846793005 &+ 1442695040888963407; return Int((x >> 33) % UInt64(n)) }
        for _ in 0..<300 {
            var w: [String] = []
            for _ in 0..<(4 + next(14)) { let n = all[next(all.count)]; if n != w.last { w.append(n + (next(6) == 0 && !["period", "colon", "quote"].contains(n) ? "," : "")) } }
            let t = "They " + w.joined(separator: " ") + " there."
            #expect(Words.clean(Dictation.written(t)) .map { $0.lowercased() } == Words.clean(t).map { $0.lowercased() }, "\(t)")
        }
    }
    @Test func longTextIsQuick() {
        let a = Date()
        for p in ["ten, no, make that five, ", "he said open quote yes and open paren no ", "a quote for you ", "one dot two dash three "] { _ = Dictation.written(String(repeating: p, count: 60)) }
        #expect(Date().timeIntervalSince(a) < 10)
    }
}
