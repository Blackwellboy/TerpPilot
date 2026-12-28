import Foundation
import Testing
@testable import TerpCore

private let tonguesAbroad: [Tongue] = [.de, .es, .fr, .pt, .it]
private func tongueTable(_ t: Tongue) -> TongueTable { switch t { case .de: .de; case .es: .es; case .fr: .fr; case .pt: .pt; default: .it } }
private let tongueFill = ["{n}": "7", "{x}": "Discord", "{site}": "youtube", "{words}": "lofi beats"]
private func tongueFilled(_ s: String) -> String { tongueFill.reduce(s) { $0.replacingOccurrences(of: $1.key, with: $1.value) }.flat }
private func tongueBar(_ s: String) -> [String] { s.components(separatedBy: "|") }

@Suite struct TongueTablesAreWhole {
    /// Every way of saying every command, through to its English.
    @Test(arguments: tonguesAbroad) func everyPhrase(_ t: Tongue) {
        var wrong: [String] = []
        for (english, ways) in tongueTable(t).does {
            for p in ways.flatMap(Lingo.spread) {
                let said = tongueFilled(p), got = t.command(said)
                if got != tongueFilled(english) { wrong.append("\(said) gives \(got), not \(tongueFilled(english))") }
                if t.isStop(said) { wrong.append("\(said) is a stop") }
                if t.verdict(said) == true { wrong.append("\(said) is a yes") }
            }
        }
        #expect(wrong.isEmpty, "\(wrong.prefix(12))")
    }
    @Test func sameCommandsEverywhere() {
        let all = Set(TongueTable.de.does.map(\.0))
        for t in tonguesAbroad { #expect(Set(tongueTable(t).does.map(\.0)) == all); #expect(t.command("") == ""); #expect(Set(tongueTable(t).numbers.values).isSuperset(of: 0...20)) }
    }
    @Test(arguments: tonguesAbroad) func answers(_ t: Tongue) {
        let d = tongueTable(t)
        for x in d.yes { #expect(t.verdict(x + ".") == true, "\(x)"); #expect(!t.isStop(x), "\(x)"); #expect(t.onlyAnswer(x), "\(x)") }
        for x in d.no { #expect(t.verdict(x + "!") == false, "\(x)") }
        for x in d.stop { #expect(t.isStop(x.capitalized + "."), "\(x)"); #expect(t.isStop("Hey TerpPilot, \(x)!"), "\(x)"); #expect(t.isStop("\(x) TerpPilot"), "\(x)") }
        for y in d.yes { for x in d.no { #expect(t.verdict("\(y), \(x)") != true && t.verdict("\(x), \(y)") != true, "\(x) \(y)") } }
        for x in d.please + d.agrees + d.calls + d.sounds { #expect(t.verdict(x) != true, "\(x)") }
        #expect(Words.isStop("stop") && t.isStop("Stop!") && t.isStop("stop it please"))
    }
    /// What the English comes to on this Mac.
    @Test func theEnglishWorks() {
        let page = Fake(form); page.isBrowser = true
        for (e, want) in [("go back", Reflex.page("back")), ("refresh", .page("reload")), ("scroll down", .scroll("down")), ("volume to 7", .step(["do": "pc", "act": "volume", "to": "7"])), ("next song", .step(["do": "pc", "act": "next"])),
                          ("previous tab", .step(["do": "pc", "act": "previous tab"])), ("exit full screen", .step(["do": "pc", "act": "leave full screen"])), ("close this window", .step(["do": "pc", "act": "close"])), ("new tab", .step(["do": "pc", "act": "new tab"])),
                          ("pause the music", .step(["do": "pc", "act": "pause"])), ("lock the screen", .step(["do": "pc", "act": "lock"])), ("undo", .step(["do": "undo"])), ("show numbers", .numbers), ("take a screenshot", .step(["do": "pc", "act": "screenshot"]))] {
            #expect(reflex(e, page) == want, "\(e)")
        }
        #expect(Words.mode("type everything i say") == .dictate && Words.mode("be quiet") == .hush && Words.mode("you can talk again") == .loud)
        #expect(Words.endsDictation("done") && Words.isGoodbye("hang up") && Words.isEnough("that's enough"))
    }
}

@Suite struct TongueSentences {
    @Test(arguments: [
        (Tongue.es, "¿Puedes abrir YouTube, por favor?", ["open YouTube"]), (.es, "Oye, sube un poco el volumen.", ["volume up"]), (.es, "Pon el volumen al 30%.", ["volume to 30"]), (.es, "Busca en YouTube música de Rosalía.", ["search youtube for música de Rosalía"]),
        (.es, "Busca C++ en GitHub", ["search github for C++"]), (.es, "Abre YouTube y baja un poco", ["open YouTube", "scroll down"]), (.es, "Pon un temporizador de diez minutos para la pasta", ["set a timer for 10 minutes for la pasta"]),
        (.es, "Pulsa el botón Configuración", ["click Configuración"]), (.es, "Vuelve atrás. Abre Discord.", ["go back", "open Discord"]), (.es, "Abre Discord y dime qué hay", ["open Discord", "dime qué hay"]),
        (.de, "Kannst du bitte YouTube öffnen?", ["open YouTube"]), (.de, "Mach mal Discord auf.", ["open Discord"]), (.de, "Mach die Musik etwas leiser.", ["volume down"]), (.de, "Stell die Lautstärke auf dreißig Prozent.", ["volume to 30"]),
        (.de, "Such auf YouTube nach Größe von Köln", ["search youtube for Größe von Köln"]), (.de, "YouTube öffnen und nach unten scrollen", ["open YouTube", "scroll down"]), (.de, "Öffne Hacker News und lies mir die erste Überschrift vor", ["open Hacker News", "lies mir die erste Überschrift vor"]),
        (.de, "Hey TerpPilot, YouTube öffnen", ["open YouTube"]), (.de, "Öffne Übersicht", ["open Übersicht"]),
        (.fr, "Tu peux ouvrir YouTube s'il te plaît ?", ["open YouTube"]), (.fr, "Monte un peu le son", ["volume up"]), (.fr, "Cherche des recettes de crêpes sur YouTube", ["search youtube for des recettes de crêpes"]), (.fr, "Rappelle-moi dans 10 minutes d’appeler maman", ["remind me in 10 minutes to appeler maman"]),
        (.fr, "Va à l’onglet suivant", ["next tab"]), (.fr, "Ferme Discord et mets la musique en pause", ["close Discord", "pause"]), (.fr, "Ouvre Aperçu", ["open Aperçu"]),
        (.pt, "Você pode abrir o YouTube, por favor?", ["open YouTube"]), (.pt, "Aumenta um pouco o som.", ["volume up"]), (.pt, "Pesquisa por receitas de pão no YouTube", ["search youtube for receitas de pão"]), (.pt, "Coloca um timer de 5 minutos para o café", ["set a timer for 5 minutes for o café"]), (.pt, "Vai para a próxima aba", ["next tab"]),
        (.it, "Puoi aprire YouTube, per favore?", ["open YouTube"]), (.it, "Alza un po' il volume", ["volume up"]), (.it, "Cerca su YouTube musica rilassante", ["search youtube for musica rilassante"]), (.it, "Metti il video a schermo intero", ["full screen"]), (.it, "Imposta un timer di dieci minuti", ["set a timer for 10 minutes"]), (.it, "Clicca sull'icona Profilo", ["click icona Profilo"]),
    ]) func commands(_ t: Tongue, _ said: String, _ want: [String]) { #expect(t.parts(said) == want) }

    /// Nothing for here: the brain gets every word as it was said.
    @Test(arguments: [
        (Tongue.es, "abre el|no abras YouTube|Abre YouTube no, Discord|Busca cómo hacer pan|Busca el correo de Ana|Busca recetas y escribe la primera en una nota|Abre el correo que me mandó Ana ayer por la tarde|Escribe a Ana que llego tarde|abre esto|Para la reunión necesito el informe"),
        (.de, "Mach das nicht auf|Öffne die|Such nach warum der Himmel blau ist|Schreib Anna, dass ich später komme|Such meine Rechnung vom Mai|TerpPilot aktualisieren|Das Fenster ist offen"),
        (.fr, "N'ouvre pas YouTube|Ouvre le|Cherche comment faire du pain|Écris à Paul que je suis en retard"), (.pt, "Não abra o YouTube|Abre o|Escreve para a Ana que vou chegar tarde|Para a Ana, um café"), (.it, "Non aprire YouTube|Apri il|Cerca come si fa il pane|Scrivi ad Anna che arrivo tardi"),
    ]) func notForHere(_ t: Tongue, _ all: String) { for said in tongueBar(all) { #expect(t.command(said) == said); #expect(t.parts(said) == [said]) } }

    @Test func namesKeepTheirAccents() {
        guard case .search(_, let what, _)? = reflex(Tongue.fr.command("Cherche crêpes bretonnes sur YouTube")) else { Issue.record("no search"); return }
        #expect(what == "crêpes bretonnes")
        #expect(reflex(Tongue.de.command("Klick auf Übernehmen"), Fake([Row(id: 9, kind: .button, label: "Übernehmen")])) == .click(Row(id: 9, kind: .button, label: "Übernehmen")))
        #expect(Reflexes.shaped(Tongue.es.command("Abre Discord")) && !Reflexes.shaped(Tongue.es.command("Abre el")))
        #expect(Tongue.de.counted("Nummer drei") == "3" && Tongue.it.counted("ventuno") == "ventuno" && Tongue.fr.counted("numéro deux") == "2" && Tongue.en.counted("nummer drei") == "nummer drei")
    }
    @Test func dictation() {
        #expect(Tongue.es.dictated("Hola Ana, nueva línea ¿qué tal?") == "Hola Ana\n¿qué tal?" && Tongue.es.dictated("Borra eso.") == nil && Tongue.de.dictated("Neuer Absatz") == "\n\n" && Tongue.de.dictated("Ich lösche das") == "Ich lösche das")
        #expect(Words.endsDictation(Tongue.de.command("Fertig.")) && !Words.endsDictation(Tongue.de.command("Ich bin gleich fertig")) && Words.mode(Tongue.fr.command("Écris ce que je dis")) == .dictate)
    }
    @Test func howItIsMeant() {
        #expect(Tongue.es.settles("abre el") == 1.8 && Tongue.es.settles("¿Qué hora es?") == 0.7 && Tongue.es.settles("Tengo una reunión mañana") == 1.4 && Tongue.es.settles("Abre la puerta de casa") == 0.75)
        #expect(Tongue.de.wantsWords("Wie spät ist es") && !Tongue.de.wantsWords("Kannst du YouTube öffnen?") && !Tongue.de.wantsWords("Schreib Anna, dass ich komme"))
        #expect(Tongue.de.isLater("Sag mir Bescheid, wenn der Download fertig ist") && Tongue.fr.isLater("Préviens-moi quand c'est fini") && !Tongue.de.isLater("Sag mir die Uhrzeit") && !Tongue.es.isLater("Dime la hora"))
    }
}

@Suite struct GermanPauses {
    @Test func completeTheThoughtOnlyInTheSameLanguage() {
        let at = Date()
        for (start, end, wanted) in [
            ("Wie spät", "ist es", "Wie spät ist es"),
            ("Kannst du mir", "die Uhrzeit sagen", "Kannst du mir die Uhrzeit sagen"),
            ("Ich möchte", "Safari öffnen", "Ich möchte Safari öffnen"),
            ("Öffne", "Zeig mir das Wetter", "Zeig mir das Wetter"),
            ("Öffne", "Wieso ist der Himmel blau?", "Wieso ist der Himmel blau?"),
            ("Öffne", "Weshalb kommt der Zug nicht?", "Weshalb kommt der Zug nicht?"),
            ("Öffne", "Öffne Safari", "Öffne Safari")
        ] {
            var phrase = Words.Beginning()
            #expect(Tongue.de.settles(start) == 1.8)
            let partial = phrase.take(start, listening: true, tongue: .de, at: at)
            let full = phrase.take(end, listening: true, tongue: .de, at: at.addingTimeInterval(4))
            #expect(partial == nil && full == wanted)
            #expect(!phrase.waiting(at: at.addingTimeInterval(5)))
        }
        for (tongue, word) in [(Tongue.de, "Ja"), (.de, "Nein"), (.de, "Stopp"), (.es, "Safari"), (.en, "Safari")] {
            var phrase = Words.Beginning()
            _ = phrase.take("Öffne", listening: true, tongue: .de)
            let fresh = phrase.take(word, listening: true, tongue: tongue)
            #expect(fresh == word && !phrase.waiting())
        }
        var phrase = Words.Beginning()
        _ = phrase.take("Öffne", listening: true, tongue: .de, at: at)
        let late = phrase.take("Safari", listening: true, tongue: .de, at: at.addingTimeInterval(12))
        #expect(late == "Safari")
        #expect(Tongue.de.stump("Lösch das") == nil)
        #expect(Tongue.de.verdict("Genau") == nil)
    }

    @Test func aSecondGermanCommandWaitsForItsObject() {
        #expect(Tongue.de.stump("Tippe Hallo und warum") == nil)
        for (start, end) in [("Öffne YouTube und suche nach", "Katzen"),
                             ("Öffne YouTube und dann öffne", "Safari")] {
            var pending = Words.Beginning()
            #expect(Tongue.de.settles(start) == 1.8)
            #expect(pending.take(start, listening: true, tongue: .de) == nil)
            #expect(pending.take(end, listening: true, tongue: .de) == start + " " + end)
            #expect(!pending.waiting())
        }
        for fresh in ["Stopp", "Nein", "Öffne Mail"] {
            var pending = Words.Beginning()
            _ = pending.take("Öffne YouTube und suche", listening: true, tongue: .de)
            #expect(pending.take(fresh, listening: true, tongue: .de) == fresh)
        }
        for complete in ["Öffne YouTube und suche nach Katzen", "Schreib Öffne YouTube und suche", "Öffne YouTube und dann öffne Safari"] {
            var pending = Words.Beginning()
            #expect(pending.take(complete, listening: true, tongue: .de) == complete)
        }
    }

    @Test func speakingDelaysEvenTheEarlyPath() {
        var pause = Levels.Pause()
        let at = Date()
        pause.take(0.18, at: at)
        pause.take(0.001, at: at.addingTimeInterval(0.25))
        let early = pause.quiet(at: at.addingTimeInterval(0.32))
        #expect(Tongue.de.speechContinues(quietFor: early, unchangedFor: 0.32))
        #expect(!Tongue.en.speechContinues(quietFor: early, unchangedFor: 0.32))
        #expect(!Tongue.de.speechContinues(quietFor: pause.quiet(at: at.addingTimeInterval(0.7)), unchangedFor: 0.7))
        pause.take(0.18, at: at.addingTimeInterval(1))
        #expect(Tongue.de.speechContinues(quietFor: pause.quiet(at: at.addingTimeInterval(1.1)), unchangedFor: 1.1))
        #expect(!Tongue.de.speechContinues(quietFor: 0.0, unchangedFor: 4.0))
    }
}

@Suite struct TongueAnswers {
    @Test func punctuationCannotTurnQuestionsOrQuotationsIntoConsent() {
        for (t, yes) in [(Tongue.en, "yes"), (.fr, "oui"), (.de, "ja"), (.it, "sì"), (.pt, "sim"), (.es, "sí")] {
            #expect(t.verdict(yes + ".", to: "Send") == true)
            for q in "?\u{037E}¿՞؟፧᥅‽⁇⁈⁉❓❔⳺⳻⸘⸮⹔꘏꛷︖﹖？𑅃𞥟🙹🙺🙻🯄" {
                #expect(t.verdict(yes + String(q), to: "Send") != true)
                #expect(t.verdict(String(q) + yes, to: "Send") != true)
            }
            for reply in [yes + "？", yes + "?", "« \(yes) »", "\"\(yes)\"", yes + "…", yes + "..."] {
                #expect(t.verdict(reply, to: "Send") != true)
            }
        }
        #expect(Tongue.fr.verdict("Oui, pourquoi pas ?") == true)
        #expect(Tongue.fr.verdict("Non, ouvre le dossier") == false)
    }
    @Test(arguments: [
        (Tongue.es, "sí|Sí, hazlo.|Sí, bórralo.|Vale, hazlo|sí por favor|Sí, por qué no.|Sí, ¿por qué no?", "si|Vale.|Claro.|¿sí o qué?|sí, el de la izquierda está abierto|Si quieres|gracias|¿Sí?|Sí, y...|Bórralo.|Claro, por qué no.|¿Por qué no?|¿Estás seguro?", "No.|No, déjalo|sí, pero espera|No, no hay problema."),
        (.de, "Ja.|Ja, bitte.|Okay, mach das.|Ja, warum nicht.|Ja, kein Problem.", "Okay.|Gut.|Klar?|Ja und das andere auch|ja sagen|Genau|Ja?|Ja, und|Lösch es!|Klar, warum nicht.|Warum nicht?|Bist du sicher?", "Nein.|Nee, lass mal|Ja, aber noch nicht|Bloß nicht|Nein, kein Problem.|Nein, schick es stattdessen bitte an Anna und an den Chef"),
        (.fr, "Oui.|Oui, vas-y.|Bon, vas-y|Oui, pourquoi pas ?", "D'accord.|Bon.|OK|Oui et l'autre aussi|Oui ?|Supprime-le.|Sûre.|Pas de problème.", "Non.|Non merci|Oui mais attends|Surtout pas"),
        (.pt, "Sim.|Sim, pode enviar.|Sim, sem problema.", "Pode.|Tá.|OK|Sim e o outro também|Sim?|Pode apagar.|no computador|Tem certeza?", "Não.|Não, deixa|Sim, mas espera"),
        (.it, "Sì.|Sì, fallo.|Sì, perché no.", "si|Va bene.|OK|Bene.|Sì e anche l'altro|Sì?|Cancellalo.|Sei sicuro?", "No.|No, lascia stare|Sì, ma aspetta"),
    ]) func yesAndNo(_ t: Tongue, _ yes: String, _ unclear: String, _ no: String) {
        for x in tongueBar(yes) { #expect(t.verdict(x) == true, "\(x)") }
        for x in tongueBar(unclear) where !["Pas de problème."].contains(x) { #expect(t.verdict(x) == nil, "\(x)") }
        for x in tongueBar(no) { #expect(t.verdict(x) == false, "\(x)") }
        #expect(t.verdict("Pas de problème.") != true)
    }
    /// The yes of one language is nobody else's.
    @Test func neverAcrossLanguages() {
        let yes: [Tongue: String] = [.en: "yes", .de: "ja", .es: "sí", .fr: "oui", .pt: "sim", .it: "sì"]
        for t in Tongue.allCases { for (o, y) in yes { #expect((t.verdict(y) == true) == (t == o), "\(t) \(y)") } }
        for t in tonguesAbroad { for x in ["sure", "yeah", "do it", "go ahead", "delete it"] { #expect(t.verdict(x) != true, "\(t) \(x)") } }
        #expect(Tongue.pt.verdict("no") == nil && Tongue.es.verdict("no") == false && Tongue.it.verdict("no") == false && Tongue.fr.verdict("no") == nil)
        #expect(Tongue.en.verdict("nein") == nil && Tongue.es.verdict("nein") == nil)
    }
    @Test func aYesFitsItsQuestion() {
        #expect(Tongue.de.verdict("Schick es ab", to: "Send: “Hallo”") == true && Tongue.de.verdict("Schick es ab", to: "Delete 3 files") == nil)
        #expect(Tongue.de.verdict("Ja, lösch es", to: "Send: “Hallo”") == nil && Tongue.de.verdict("Ja", to: "Delete 3 files") == true && Tongue.pt.verdict("Manda ver", to: "Delete 3 files") == true)
        #expect(Tongue.it.verdict("Sì, eliminalo", to: "Delete 3 files") == true && Tongue.es.verdict("Mándalo", to: "Delete 3 files") == nil)
    }
    @Test(arguments: [
        (Tongue.de, "Nein, das andere.|Nein, an Anna.|Nein, öffne nur den Ordner.|Nein, ich meinte die andere.|Nein, nicht die, die andere.", "Nein.|Nein, danke.|Nein, lass es.|Nein, ich telefoniere gerade.|Nein, das ist falsch.|Nein, später.|Nein, einen Moment.|Ja, mach das."),
        (.es, "No, el otro.|No, para Ana.|No, abre solo la carpeta.|No, quise decir la otra.", "No, gracias.|No, déjalo.|No, estoy al teléfono.|No, más tarde.|No, un momento."),
        (.fr, "Non, l'autre.|Non, à Anna.|Non, ouvre juste le dossier.|Non, celui de vendredi.", "Non merci.|Non, laisse.|Non, je suis au téléphone.|Non, pas celui-là.|Non, c'est bon."),
        (.pt, "Não, o outro.|Não, para a Ana.|Não, abre só a pasta.|Não, eu quis dizer o outro.", "Não, obrigado.|Não, deixa.|Não, estou no telefone.|Não, esse não."),
        (.it, "No, l'altro.|No, ad Anna.|No, apri solo la cartella.|No, intendevo l'altro.", "No, grazie.|No, lascia stare.|No, sono al telefono.|No, non quello.|No, va bene così."),
    ]) func aNoThatGoesOn(_ t: Tongue, _ more: String, _ only: String) {
        for x in tongueBar(more) { #expect(!t.onlyAnswer(x), "\(x)") }
        for x in tongueBar(only) { #expect(t.onlyAnswer(x), "\(x)") }
    }
    @Test(arguments: [
        (Tongue.de, "Nein, stopp!|Nein, nein, hör auf|Warte, stopp|Nein. Stopp.|Oh nein, stopp!|Äh, stopp|Äh stopp|Stopp stopp stopp!|Hör bitte auf|TerpPilot, hör jetzt bitte auf|Nein TerpPilot, stopp!", "Nein|nicht aufhören|Nein, nicht aufhören|Morgen, stopp|Äh, stopp die Musik|Hey TerpPilot|Hör nicht auf|Das macht TerpPilot halt|TerpPilot, stopp die Musik"),
        (.es, "No, para|No, detente|Espera, para|¡Ay no, para!|¡Para para para!|¿Puedes parar?|¡TerpPilot, para, para!", "No para|no pares|No basta|No, para mañana|Ay, para la música|Ay no, para Ana|Un momento|TerpPilot, no para|TerpPilot, para el vídeo|Un mensaje para TerpPilot|para"  + " mañana"),
        (.fr, "Non, arrête !|Attends, arrête|Euh, stop.|Tu peux arrêter ?|Arrête tout de suite.|TerpPilot, s'il te plaît, arrête", "n'arrête pas|Non, n'arrête pas|Euh, arrête la musique|TerpPilot, n'arrête pas"),
        (.pt, "Não, para!|Não, pare|Ai não, para!|Meu Deus, para!|Pare com isso.|TerpPilot, para agora", "Não para|Não pare|Não esquece|Ai, para a música|É para a Ana|para a Ana|vai para casa|TerpPilot, para o vídeo"),
        (.it, "No, ferma|No, basta|Oh no, fermati!|Oddio, ferma!|Puoi fermarti?|Ferma ferma!|TerpPilot, per favore, basta", "non fermarti|Non basta|Eh, ferma la musica|Un attimo|TerpPilot, non fermarti"),
    ]) func stops(_ t: Tongue, _ yes: String, _ no: String) {
        for x in tongueBar(yes) { #expect(t.isStop(x), "\(x)"); #expect(t.verdict(x) == false, "\(x)") }
        for x in tongueBar(no) { #expect(!t.isStop(x), "\(x)") }
    }
    @Test func paraNeedsAMoment() { #expect(Tongue.es.isOpen("Para") && Tongue.pt.isOpen("para.") && !Tongue.es.isOpen("¡Para, para!") && !Tongue.de.isOpen("stopp") && !Tongue.en.isOpen("stop") && Tongue.pt.settles("Para") < 0.5) }
}

@Suite struct TongueEnglish {
    @Test(arguments: ["stop", "yes", "no", "yes, but wait", "open Discord", "open Notes and write hello", "para", "ja", "nein, stopp", "halt", "abre YouTube", "search for salt and pepper", "scroll down", "send it", "no, the other one", "um", "Open", "new line", "tell me when it's done", "what time is it?", "I want"])
    func asBefore(_ x: String) {
        let t = Tongue.en
        #expect(t.command(x) == x && t.parts(x) == Reflexes.parts(x) && t.counted(x) == x && t.isStop(x) == Words.isStop(x) && t.isEnough(x) == Words.isEnough(x) && !t.isOpen(x) && t.settles(x) == Words.settles(x))
        #expect(t.verdict(x) == Words.verdict(x) && t.verdict(x, to: "Delete 3 files") == Words.verdict(x, to: "Delete 3 files") && t.onlyAnswer(x) == Words.onlyAnswer(x))
        #expect(t.stump(x) == Words.stump(x) && t.whole("Open", x) == Words.whole("Open", x) && (t.dictated(x) == nil) == Words.isScratch(x) && t.wantsWords(x) == Words.wantsWords(x) && t.isLater(x) == Reflexes.isLater(x) && t.goesOn(x) == Reflexes.goesOn(x))
        #expect(t.note.isEmpty)
    }
    @Test func aLanguageOfAVoice() { #expect(Tongue.pt.fits("pt-BR") && Tongue.de.fits("de_AT") && !Tongue.it.fits("en-IT") && Tongue(rawValue: "xx") == nil) }
}

@Suite struct TonguePilot {
    @Test(arguments: ["Mets le volume à −30", "Mets le volume à +30", "Lance un minuteur de -10 minutes",
                      "Clique sur Enregistrer ?", "Ouvre Calculette？", "« Ouvre Calculette »", "Pause ?", "Dictée ?", "Terminé ?"])
    func ambiguousFrenchRequestsCannotBecomeCommands(_ goal: String) async {
        let screen = Fake(form), desk = Desk(screen)
        let (p, b) = pilot(desk, [])
        p.tongue = .fr
        #expect(Tongue.fr.command(goal) == goal && Tongue.fr.parts(goal) == [goal])
        let preview = await p.run(goal, quick: true)
        #expect(preview == nil)
        let result = await p.run(goal, direct: true)
        #expect(result?.status == .ask && result?.say.contains("préciser") == true)
        #expect(b.asked.isEmpty && desk.did.isEmpty && screen.did.isEmpty && screen.touched.isEmpty)
    }
    @Test func aShortCommandNeedsNoBrain() async {
        let d = Desk(Fake(form)), (p, b) = pilot(d, []); p.tongue = .de
        let o = await p.run("Kannst du bitte den Calculator öffnen?")
        #expect(o?.status == .done && d.did == ["open calculator"] && b.asked.isEmpty)
    }
    @Test func theBrainIsToldTheLanguage() async {
        let (p, b) = pilot(Desk(Fake(form)), [#"{"do":"answer","say":"Drei."}"#]); p.tongue = .de
        let o = await p.run("Wie viele Nachrichten habe ich?")
        #expect(o?.say == "Drei." && b.asked.first?.contains("The user speaks German") == true && b.asked.first?.contains("Wie viele Nachrichten habe ich?") == true)
        let (e, c) = pilot(Desk(Fake(form)), [#"{"do":"answer","say":"Three."}"#])
        _ = await e.run("How many messages do I have?")
        #expect(c.asked.first?.contains("The user speaks") == false)
    }
    /// "Fertig" ends a dictation, and may also be what a button says.
    @Test func theButtonItself() async {
        let s = Fake([Row(id: 1, kind: .button, label: "Fertig")]), (p, _) = pilot(Desk(s), []); p.tongue = .de
        _ = await p.run("Fertig")
        #expect(s.did == ["press Fertig"])
    }
    @Test func sendingStillAsks() async {
        let s = Fake([Row(id: 1, kind: .button, label: "Senden")]), (p, _) = pilot(Desk(s), []); p.tongue = .de
        var asked: [String] = []; p.approve = { asked.append($0); return false }
        let o = await p.run("Klick auf Senden")
        #expect(o?.status == .declined && asked.count == 1 && s.did.isEmpty)
    }
}

@Suite struct TongueSheetTests {
    @Test func theEnglishRulesLeaveOtherLanguagesAlone() throws {
        var es = Dictation.Sheet(foreign: true)
        #expect(try es.hear(Tongue.es.dictated("Hola Ana, nueva línea ¿qué tal?")!, before: "").put == "Hola Ana\n¿qué tal?")
        var fr = Dictation.Sheet(foreign: true)
        #expect(try fr.hear("Il reste six places", before: "").put == "Il reste six places")
        #expect(try fr.hear("scratch that", before: "Il reste six places").back == "Il reste six places")
    }
}
