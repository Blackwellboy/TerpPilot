"""What he says about his routines in German, Spanish, French, Portuguese and Italian, as the English sentence that course.py, amend.py, tutor.py and cues.py understand.

    english(raw, code, names=())    "mach mit Schritt drei weiter" is "go on from step 3". None for everything else, and then it is an ordinary request
                                    names: the routines there are. Without them a routine only counts with the word "Routine" next to its name

Only whole sentences count, and only the few in SAID. His names, texts and steps come back in his own spelling. "Go on" and "done" in their plainest forms are in
languages.toml already, so tongue.py is asked for those. Whether "go on" is about a routine at all, the English parsers decide, as they do in English.

In SAID a word stands for itself, without capitals and accents. (a|b) is one of them, [a|b] may be left out, and
    {n} a step: "Schritt 3", "der dritte Schritt", "der letzte Schritt"      {r} a routine      {name} a new name      {step} a request, as he said it
    {text} what stands in a window      {c} {u} {d} {v} "1 minute" and "30 seconds"
"""
import functools
import re
import unicodedata

import tongue
import words

LONG = 1000                     # letters. Nobody says one of these in more

SAID = dict(
    de={
        "where did you stop": ["wo (bist du|sind sie|sind wir|seid ihr|warst du|waren sie|waren wir) [gerade|denn|zuletzt|eben] (stehen geblieben|stehengeblieben|stecken geblieben|steckengeblieben|hängen geblieben|hängengeblieben)", "wo (hast du|haben sie|haben wir) [denn|zuletzt|gerade] (aufgehört|angehalten|abgebrochen)",
                               "(bei|an) (welchem schritt|welcher stelle) (bist du|sind sie|sind wir|hast du|haben sie|haben wir) [gerade] (stehen geblieben|stehengeblieben|hängen geblieben|hängengeblieben|aufgehört|angehalten)", "wie weit (bist du|sind sie|sind wir) gekommen"],
        "where did you stop with {r}": ["wo (bist du|sind sie|sind wir) (bei|mit|in) {r} (stehen geblieben|stehengeblieben|hängen geblieben|hängengeblieben)", "wo (hast du|haben sie|haben wir) (bei|mit|in) {r} aufgehört", "wie weit (bist du|sind sie|sind wir) (bei|mit|in) {r} [gekommen]"],
        "try again": ["(versuch|versuche|probier|probiere|versuchen sie|probieren sie) (es|das) (nochmal|noch mal|noch einmal|erneut|wieder)", "(versuch's|versuchs|probier's|probiers) (nochmal|noch mal|noch einmal|erneut)", "[es|das] (nochmal|noch mal|noch einmal|erneut) (versuchen|probieren)", "(versuch|versuche|probier|probiere) (nochmal|noch mal|noch einmal|erneut)"],
        "skip it": ["(überspring|überspringe|überspringen sie) (das|es|den|ihn|diesen|den schritt|diesen schritt)", "(das|den schritt|diesen schritt) überspringen", "(lass|lassen sie) (das|den schritt|diesen schritt|den) (aus|weg)", "(den schritt|diesen schritt) (auslassen|weglassen)"],
        "go on": ["machen sie weiter", "(fahr|fahre|fahren sie) fort", "(mach|mache|machen sie) da weiter wo (du aufgehört hast|sie aufgehört haben|du stehen geblieben bist|du stehengeblieben bist|sie stehen geblieben sind|wir aufgehört haben)"],
        "go on from {n}": ["(mach|mache|machen sie|fahr|fahre|fahren sie) (mit|ab|bei|von|beim|vom) {n} (weiter|fort)", "(mit|ab|bei|von) {n} (weitermachen|weiter|fortfahren)", "[mach|mache|machen sie] weiter (mit|ab|bei|beim) {n}", "(fang|fange|fangen sie|starte|starten sie) [wieder] (mit|ab|bei) {n} [wieder] [an]"],
        "go on with {r}": ["(mach|mache|machen sie|fahr|fahre|fahren sie) mit {r} (weiter|fort)", "mit {r} (weitermachen|weiter|fortfahren)", "weiter mit {r}", "(setz|setze|setzen sie) {r} fort", "{r} (fortsetzen|weitermachen)"],
        "start over": ["(fang|fange|fangen sie) [nochmal|noch mal|noch einmal|wieder] (von vorne|von vorn|von anfang an) an", "[nochmal|noch mal|noch einmal|wieder|alles] (von vorne|von vorn|von anfang an) [anfangen|beginnen|starten]", "(mach|mache|machen sie|starte|starten sie|beginn|beginne|beginnen sie) [es|das|alles] [nochmal|noch mal|noch einmal|wieder] (von vorne|von vorn|von anfang an)"],
        "start over with {r}": ["(fang|fange|fangen sie) [mit] {r} [nochmal|noch mal|noch einmal|wieder] (von vorne|von vorn|von anfang an) an", "(starte|starten sie|mach|mache|machen sie|beginne|beginnen sie) {r} [nochmal|noch mal|noch einmal] (von vorne|von vorn|von anfang an)", "{r} [nochmal|noch mal|noch einmal] (von vorne|von vorn|von anfang an) (starten|beginnen)"],
        "pause {r}": ["(pausier|pausiere|pausieren sie|unterbrich|unterbrechen sie) {r}", "(halt|halte|halten sie) {r} an", "(stopp|stoppe|stoppen sie|stop|beende|beenden sie) {r}", "(brich|breche|brechen sie) {r} ab", "{r} (stoppen|beenden|abbrechen)", "{r} (pausieren|anhalten|unterbrechen)", "(mach|mache|machen sie) (eine pause|pause) (bei|mit) {r}"],
        "forget the rest": ["(vergiss|vergessen sie|lass|lassen sie|streich|streiche|streichen sie) den rest [weg|sein]", "den rest (vergessen|weglassen|auslassen|kannst du vergessen|können sie vergessen|kannst du weglassen|brauche ich nicht|brauche ich nicht mehr|brauch ich nicht|brauch ich nicht mehr)"],
        "forget the rest of {r}": ["(vergiss|vergessen sie|lass|lassen sie) den rest (von|vom|der) {r} [weg|sein]"],
        "what are the steps of {r}": ["(was|welche|welches) sind die [einzelnen] schritte (von|vom|der|in|im|bei) {r}", "welche schritte (hat|gibt es in|sind in|enthält|gehören zu) {r}", "(lies|lesen sie) [mir] die schritte (von|vom|der|in) {r} vor", "mir die schritte (von|vom|der|in) {r} (vorlesen|zeigen|sagen|nennen)", "(zeig|zeige|zeigen sie|sag|sage|sagen sie|nenn|nenne|nennen sie) mir die schritte (von|vom|der|in) {r}", "was macht {r}"],
        "move {n} to the start of {r}": ["(verschieb|verschiebe|verschieben sie|schieb|schiebe|schieben sie|setz|setze|setzen sie|stell|stelle|stellen sie) {n} (in|im|bei|von) {r} (an den anfang|ganz nach vorne|ganz nach vorn|ganz nach oben)", "(verschieb|verschiebe|verschieben sie|schieb|schiebe|schieben sie|setz|setze|setzen sie|stell|stelle|stellen sie) {n} (an den anfang|ganz nach vorne|ganz nach vorn|ganz nach oben) (von|vom|der|in|im) {r}", "{n} (in|im) {r} (an den anfang|ganz nach vorne|ganz nach oben) (verschieben|schieben|setzen|stellen)"],
        "move {n} to the end of {r}": ["(verschieb|verschiebe|verschieben sie|schieb|schiebe|schieben sie|setz|setze|setzen sie|stell|stelle|stellen sie) {n} (in|im|bei|von) {r} (ans ende|an das ende|ganz nach hinten|ganz nach unten)", "(verschieb|verschiebe|verschieben sie|schieb|schiebe|schieben sie|setz|setze|setzen sie|stell|stelle|stellen sie) {n} (ans ende|an das ende|ganz nach hinten|ganz nach unten) (von|vom|der|in|im) {r}", "{n} (in|im) {r} (ans ende|an das ende|ganz nach hinten|ganz nach unten) (verschieben|schieben|setzen|stellen)"],
        "remove {n} from {r}": ["(entfern|entferne|entfernen sie|lösch|lösche|löschen sie|streich|streiche|streichen sie) {n} (aus|von|vom|in|im|der) {r}", "(nimm|nehmen sie) {n} (aus|von) {r} (raus|heraus|weg)", "{n} (aus|von|vom|in|im) {r} (entfernen|löschen|streichen|rausnehmen)"],
        "rename {r} to {name}": ["(benenn|benenne|benennen sie) {r} in {name} um", "{r} in {name} umbenennen", "(ändere|ändern sie|änder) den namen (von|der|vom) {r} (in|zu|auf) {name}"],
        "let me teach you a routine": ["(ich will|ich möchte|ich werde|ich würde gern|ich würde gerne|lass mich|lassen sie mich|ich) (dir|ihnen) [jetzt|mal] (eine|eine neue|ne|ne neue|noch eine) routine (beibringen|erklären)", "ich (bringe|bring|erkläre|erklär) (dir|ihnen) [jetzt|mal] (eine|eine neue|noch eine) routine [bei]", "(lern|lerne|lernen sie) eine neue routine", "[eine] neue routine [beibringen|anlegen]"],
        "let me teach you a routine called {name}": ["(ich will|ich möchte|ich werde|ich würde gern|ich würde gerne|lass mich|lassen sie mich) (dir|ihnen) [jetzt|mal] (eine|eine neue|noch eine) routine (namens|mit dem namen) {name} (beibringen|erklären)", "(ich will|ich möchte|lass mich|lassen sie mich) (dir|ihnen) [jetzt|mal] (eine|eine neue|noch eine) routine beibringen (namens|sie heißt|die heißt|mit dem namen) {name}",
                                                     "(ich will|ich möchte|lass mich|lassen sie mich) (dir|ihnen) [jetzt|mal] (eine|eine neue|noch eine) routine beibringen die {name} heißt", "ich (bringe|bring) (dir|ihnen) [jetzt|mal] (eine|eine neue|noch eine) routine (namens|mit dem namen) {name} bei", "[eine] neue routine (namens|mit dem namen) {name}", "(lern|lerne|lernen sie) eine neue routine (namens|mit dem namen) {name}"],
        "done": ["(das war alles|das ist alles|wir sind fertig|das war der letzte schritt|das war die ganze routine)", "(beende|beenden sie) die routine"],
        "ignore that": ["(ignorier|ignoriere|ignorieren sie|streich|streiche|streichen sie) (das|den schritt|diesen schritt|das eben)", "das (zählt nicht|zählt nicht mit|gehört nicht dazu|war falsch|war ein fehler|war ein versehen)", "(das|den schritt) ignorieren"],
        "just note it, don't do it: {step}": ["[nur|bloß] (notier|notiere|notieren sie|merk dir|schreib|schreibe) (es|das) [nur|bloß|einfach] [auf] [und|aber] (mach|mache|machen sie|tu|tue) (es|das) [aber] nicht {step}", "[nur|bloß] (notier|notiere|notieren sie|schreib|schreibe) (es|das) [nur|bloß|einfach] [auf] [und|aber] (führ|führe|führen sie) (es|das) [aber] nicht aus {step}", "(nur|bloß) (notieren|aufschreiben|merken) [und|aber] nicht (machen|ausführen|tun) {step}", "nicht (machen|ausführen) [sondern] (nur|bloß) (notieren|aufschreiben|merken) {step}"],
        "save it as {name}": ["(speicher|speichere|speichern sie) (es|das|sie) (als|unter dem namen) {name} [ab]", "(es|das) (als|unter dem namen) {name} (speichern|abspeichern)", "fertig (nenn|nenne|speicher|speichere) (es|sie|das) [als] {name}"],
        "wait {c} {u}": ["(wart|warte|warten sie) [noch] {c} {u} [lang|ab]", "[noch] {c} {u} [lang] warten"],
        "wait {c} {u} {d} {v}": ["(wart|warte|warten sie) {c} {u} [und] {d} {v}", "{c} {u} [und] {d} {v} warten"],
        "wait half a minute": ["(wart|warte|warten sie) (eine|ne) halbe minute", "(eine|ne) halbe minute warten"],
        'wait until it says "{text}"': ["(wart|warte|warten sie) (bis|so lange bis|solange bis) (da|dort|es|auf dem bildschirm|im fenster|auf der seite) {text} (steht|sagt|heißt|anzeigt)", "(wart|warte|warten sie) bis {text} (da|dort|auf dem bildschirm|im fenster|auf der seite) steht", "warten bis (da|dort) {text} steht"],
        "ask me before you go on": ["(frag|frage|fragen sie) mich [erst|zuerst|vorher] (bevor|ehe) (du weitermachst|sie weitermachen|du fortfährst|sie fortfahren|es weitergeht|du weiter machst|sie weiter machen)", "(frag|frage|fragen sie) mich (vor dem weitermachen|ob du weitermachen sollst|ob sie weitermachen sollen)", "(frag|frage|fragen sie) (erst|vorher|zuerst) [mich] (bevor|ehe) (du weitermachst|sie weitermachen)"],
    },
    es={
        "where did you stop": ["[en|por|hasta] (dónde|qué paso) (te quedaste|se quedó|te has quedado|se ha quedado|nos quedamos|lo dejaste|lo dejó|lo dejamos|lo has dejado|paraste|te paraste|has parado|te detuviste|se detuvo|te atascaste)", "hasta (dónde|qué paso) (llegaste|llegó|has llegado|ha llegado|llegamos)", "por dónde (íbamos|ibas|iba)"],
        "where did you stop with {r}": ["[en|por|hasta] (dónde|qué paso) (te quedaste|se quedó|te has quedado|nos quedamos|lo dejaste|paraste) (con|en|de) {r}", "hasta dónde (llegaste|llegó|has llegado|llegamos) (con|en) {r}"],
        "try again": ["(inténtalo|inténtelo|intenta|intente|prueba|pruebe|pruébalo) (otra vez|de nuevo|nuevamente|una vez más)", "(vuelve|vuelva|volver) a (intentarlo|probar|probarlo|intentar)", "(intentarlo|probar) (otra vez|de nuevo|nuevamente)", "(reinténtalo|reintenta|reintente|reintentar)"],
        "skip it": ["(sáltalo|sáltatelo|sálteselo|sáltelo|omítelo|omítalo|saltarlo|saltártelo|omitirlo)", "(salta|salte|sáltate|sáltese|omite|omita|saltar|omitir) (eso|esto|ese|este|ese paso|este paso|el paso)"],
        "go on": ["(continúe|siga|prosigue|prosiga)", "(continúa|continúe|sigue|siga|continuar|seguir) [desde|por|en] donde (lo dejaste|te quedaste|lo dejó|se quedó|lo dejamos|nos quedamos|estabas)"],
        "go on from {n}": ["(continúa|continúe|sigue|siga|continuar|seguir|empieza|empiece|empezar|retoma|retome) [otra vez|de nuevo] (con|desde|en|a partir de|a partir del|del|por) {n}"],
        "go on with {r}": ["(continúa|continúe|sigue|siga|continuar|seguir|prosigue|prosiga) con {r}", "(retoma|retome|retomar|reanuda|reanude|reanudar) {r}"],
        "start over": ["(empieza|empiece|empezar|comienza|comience|comenzar|vuelve a empezar|vuelva a empezar|volver a empezar|hazlo|hágalo) [todo] (de nuevo|otra vez|desde cero|de cero|desde el principio|desde el comienzo|desde el inicio)", "(vuelve|vuelva|volver) a empezar"],
        "start over with {r}": ["(empieza|empiece|empezar|comienza|comience|comenzar|vuelve a empezar|vuelva a empezar) [con] {r} (de nuevo|otra vez|desde cero|de cero|desde el principio|desde el inicio)", "(reinicia|reinicie|reiniciar) {r}"],
        "pause {r}": ["(pausa|pause|pausar|detén|detenga|detener|para|pare|parar|interrumpe|interrumpa) {r} [un momento]", "(termina|termine|terminar|acaba|acabe|acabar|cancela|cancele|cancelar) {r}", "(pon|ponga|poner) {r} en pausa", "(pon|ponga|poner) en pausa {r}"],
        "forget the rest": ["(olvida|olvide|olvídate de|olvídese de|deja|deje|olvidar|cancela|cancele) (el resto|lo demás|lo que falta|lo que queda)", "(olvídate|olvídese) del resto", "no (necesito|hace falta) (el resto|lo demás)"],
        "forget the rest of {r}": ["(olvida|olvide|olvídate del|olvídese del|deja|deje|cancela|cancele) [el] resto (de|del) {r}"],
        "what are the steps of {r}": ["(cuáles son|dime|dígame|léeme|léame|lee|lea|muéstrame|muéstreme|enséñame|enséñeme) los pasos (de|del|en) {r}", "qué pasos (tiene|hay en|incluye) {r}", "qué hace {r}"],
        "move {n} to the start of {r}": ["(mueve|mueva|mover|pon|ponga|poner|pasa|pase|pasar) {n} (al principio|al inicio|al comienzo) (de|del|en) {r}", "(mueve|mueva|mover|pon|ponga|poner|pasa|pase) {n} (de|del|en) {r} (al principio|al inicio|al comienzo)", "en {r} (mueve|mueva|pon|ponga|pasa|pase) {n} (al principio|al inicio|al comienzo)"],
        "move {n} to the end of {r}": ["(mueve|mueva|mover|pon|ponga|poner|pasa|pase|pasar) {n} (al final|al último) (de|del|en) {r}", "(mueve|mueva|mover|pon|ponga|poner|pasa|pase) {n} (de|del|en) {r} al final", "en {r} (mueve|mueva|pon|ponga|pasa|pase) {n} al final"],
        "remove {n} from {r}": ["(quita|quite|quitar|elimina|elimine|eliminar|borra|borre|borrar|saca|saque|sacar) {n} (de|del|en) {r}", "(quítale|quítele) {n} a {r}"],
        "rename {r} to {name}": ["(renombra|renombre|renombrar) {r} (a|como|por) {name}", "(cambia|cambie|cambiar) el nombre (de|del) {r} (a|por) {name}", "(cámbiale|cámbiele) el nombre a {r} (a|por) {name}"],
        "let me teach you a routine": ["(déjame|déjeme|quiero|voy a|quisiera|me gustaría|vamos a|puedo) (enseñarte|enseñarle|explicarte|explicarle) una [nueva] rutina [nueva]", "(te|le) (voy a enseñar|quiero enseñar|enseño|enseñaré) una [nueva] rutina [nueva]", "(aprende|aprenda) una [nueva] rutina [nueva]", "[una] (nueva rutina|rutina nueva)"],
        "let me teach you a routine called {name}": ["(déjame|déjeme|quiero|voy a|quisiera|me gustaría|vamos a) (enseñarte|enseñarle|explicarte|explicarle) una [nueva] rutina [nueva] (llamada|que se llama|que se llame|que se llamará|con el nombre|con el nombre de|de nombre) {name}", "(te|le) (voy a enseñar|quiero enseñar|enseño|enseñaré) una [nueva] rutina [nueva] (llamada|que se llama|que se llame|que se llamará) {name}", "(aprende|aprenda) una [nueva] rutina [nueva] (llamada|que se llama|que se llame) {name}", "[una] (nueva rutina|rutina nueva) (llamada|que se llama|que se llame) {name}"],
        "done": ["(esto es todo|eso fue todo|ya hemos terminado|hemos terminado|ese fue el último paso|ese era el último paso|ya terminamos)", "(termina|termine|acaba|acabe) la rutina"],
        "ignore that": ["(ignora|ignore|ignorar) (eso|esto|ese paso|este paso|lo último|eso último)", "(ignóralo|ignórelo)", "(eso|ese paso) (no cuenta|fue un error|ha sido un error|no era un paso|no forma parte)", "no (cuentes|cuente|anotes|anote) (eso|ese paso)"],
        "just note it, don't do it: {step}": ["[solo|sólo|solamente|nada más] (anótalo|anótelo|apúntalo|apúntelo|anota|apunta|anotarlo|apuntarlo) [solo|solamente|nada más|esto|eso] [y|pero] (no lo hagas|no lo haga|no lo ejecutes|no lo ejecute|sin hacerlo|sin ejecutarlo) [todavía|aún|ahora] {step}", "(no lo hagas|no lo haga|no lo ejecutes|no lo ejecute) [y|pero] [solo|solamente|nada más] (anótalo|anótelo|apúntalo|apúntelo) [solo|solamente|nada más] {step}"],
        "save it as {name}": ["(guárdalo|guárdala|guárdelo|guárdela|guarda esto|guarde esto|guarda eso|guarde eso|guardarlo|guardarla) (como|con el nombre|con el nombre de|bajo el nombre) {name}"],
        "wait {c} {u}": ["(espera|espere|esperar|espérate|aguarda|aguarde) [unos] {c} {u} [más]"],
        "wait {c} {u} {d} {v}": ["(espera|espere|esperar|aguarda|aguarde) {c} {u} [y|con] {d} {v}"],
        "wait half a minute": ["(espera|espere|esperar|aguarda|aguarde) medio minuto"],
        'wait until it says "{text}"': ["(espera|espere|esperar|aguarda|aguarde) (hasta que|a que) [ahí|allí|la pantalla|la ventana|la página] (diga|ponga|aparezca escrito) {text}"],
        "ask me before you go on": ["(pregúntame|pregúnteme|preguntarme|consúltame|consúlteme|avísame|avíseme) [primero] antes de (seguir|continuar|proseguir)", "(pregúntame|pregúnteme) [primero] antes de que (sigas|siga|continúes|continúe)", "(pregúntame|pregúnteme) si (puedes|puede|debes|debe) (seguir|continuar)"],
    },
    fr={
        "where did you stop": ["[jusqu'où|où|à quelle étape] (est ce que tu t'es arrêté|est ce que vous vous êtes arrêté|t'es tu arrêté|vous êtes vous arrêté|tu t'es arrêté|vous vous êtes arrêté|tu t'es arrêtée)", "(où|à quelle étape) (en es tu|en étais tu|en êtes vous|en étiez vous|en sommes nous|en étions nous|en était on|tu en es|tu en étais|vous en êtes|on en est|on en était|est ce que tu en es|est ce qu'on en était)", "on en (était|est) (où|à quelle étape)", "tu (t'es arrêté|t'es arrêtée|en es|en étais) (où|à quelle étape)", "vous (vous êtes arrêté|en êtes|en étiez) (où|à quelle étape)", "jusqu'où (es tu allé|êtes vous allé|tu es allé|vous êtes allé)"],
        "where did you stop with {r}": ["(où|à quelle étape) (en es tu|en étais tu|en êtes vous|en étiez vous|en sommes nous|en était on|t'es tu arrêté|tu t'es arrêté|vous vous êtes arrêté|est ce que tu t'es arrêté|tu en es|tu en étais) (avec|dans|de) {r}"],
        "try again": ["(réessaie|réessaye|réessayer|réessayez|retente|retentez|retenter|recommence cette étape|recommencez cette étape)", "(essaie|essaye|essayez|essayer|tente|tentez) [le] (encore|à nouveau|de nouveau|encore une fois|une nouvelle fois)"],
        "skip it": ["(saute|sautez|sauter|passe|passez|ignore|ignorez) (cette étape|l'étape)", "(saute|sautez) (le|la|ça|cela)", "(laisse|laissez) (cette étape|ça|cela) de côté"],
        "go on": ["(continuez|poursuivez)", "(vas y|allez y) continue", "(reprends|reprenez|reprendre|continue|continuez) (là où|où|d'où) (tu t'es arrêté|tu t'es arrêtée|vous vous êtes arrêté|tu t'étais arrêté|tu en étais|vous en étiez|on s'est arrêté|on en était|tu étais)"],
        "go on from {n}": ["(continue|continuez|continuer|reprends|reprenez|reprendre|recommence|recommencez|recommencer|repars|repartez|poursuis|poursuivez|commence|commencez) (à|à partir de|à partir du|depuis|avec|de|dès|par) {n}"],
        "go on with {r}": ["(continue|continuez|continuer|poursuis|poursuivez|poursuivre) [avec] {r}", "(reprends|reprenez|reprendre) {r}"],
        "start over": ["(recommence|recommencez|recommencer|reprends|reprenez|reprendre|repars|repartez) [tout] (depuis le début|du début|à zéro|de zéro|au début|dès le début|à partir du début)", "(recommence|recommencez|recommencer) [tout]"],
        "start over with {r}": ["(recommence|recommencez|recommencer|reprends|reprenez|relance|relancez) {r} (depuis le début|du début|à zéro|de zéro|au début|dès le début)", "(recommence|recommencez|recommencer) {r}"],
        "pause {r}": ["(mets|mettez|mettre) {r} en pause", "(mets|mettez|mettre) en pause {r}", "(arrête|arrêtez|suspends|suspendez|suspendre|interromps|interrompez|interrompre) {r} [un instant|un moment]", "(termine|terminez|terminer|annule|annulez|annuler|stoppe|stoppez|stopper) {r}", "(fais|faites) une pause (dans|avec) {r}"],
        "forget the rest": ["(oublie|oubliez|oublier|laisse tomber|laissez tomber|abandonne|abandonnez|annule|annulez) (le reste|la suite)", "(je n'ai pas|j'ai pas|je n'ai plus|j'ai plus) besoin (du reste|de la suite)"],
        "forget the rest of {r}": ["(oublie|oubliez|laisse tomber|laissez tomber|abandonne|abandonnez|annule|annulez) (le reste|la suite) (de|du) {r}"],
        "what are the steps of {r}": ["quelles sont les étapes (de|du|dans) {r}", "(c'est quoi|dis moi|dites moi|donne moi|donnez moi|lis moi|lisez moi|montre moi|montrez moi|lis|lisez) les étapes (de|du|dans) {r}", "(quelles étapes|combien d'étapes) (a|contient|comprend|il y a dans|y a t il dans) {r}", "(que fait|qu'est ce que fait) {r}"],
        "move {n} to the start of {r}": ["(déplace|déplacez|déplacer|mets|mettez|mettre|place|placez|bouge|bougez) {n} (au début|en premier|tout au début) (de|du|dans) {r}", "(déplace|déplacez|déplacer|mets|mettez|mettre|place|placez|bouge|bougez) {n} (de|du|dans) {r} (au début|en premier)", "dans {r} (déplace|déplacez|mets|mettez|place|placez) {n} (au début|en premier)"],
        "move {n} to the end of {r}": ["(déplace|déplacez|déplacer|mets|mettez|mettre|place|placez|bouge|bougez) {n} (à la fin|en dernier|tout à la fin) (de|du|dans) {r}", "(déplace|déplacez|déplacer|mets|mettez|mettre|place|placez|bouge|bougez) {n} (de|du|dans) {r} (à la fin|en dernier)", "dans {r} (déplace|déplacez|mets|mettez|place|placez) {n} (à la fin|en dernier)"],
        "remove {n} from {r}": ["(supprime|supprimez|supprimer|enlève|enlevez|enlever|retire|retirez|retirer|efface|effacez|effacer) {n} (de|du|dans) {r}"],
        "rename {r} to {name}": ["(renomme|renommez|renommer) {r} en {name}", "(change|changez|changer) le nom (de|du) {r} (en|pour|par) {name}"],
        "let me teach you a routine": ["(laisse moi|laissez moi|je veux|je vais|je voudrais|j'aimerais|on va) (t'apprendre|vous apprendre|t'enseigner|vous enseigner|t'expliquer|vous expliquer) une [nouvelle] routine", "(apprends|apprenez) une nouvelle routine", "[une] nouvelle routine", "je (t'apprends|vous apprends) une [nouvelle] routine"],
        "let me teach you a routine called {name}": ["(laisse moi|laissez moi|je veux|je vais|je voudrais|j'aimerais|on va) (t'apprendre|vous apprendre|t'enseigner|vous enseigner|t'expliquer|vous expliquer) une [nouvelle] routine (appelée|nommée|qui s'appelle|qui s'appellera|du nom de) {name}", "[une] nouvelle routine (appelée|nommée|qui s'appelle|du nom de) {name}", "(apprends|apprenez) une nouvelle routine (appelée|nommée|qui s'appelle) {name}", "je (t'apprends|vous apprends) une [nouvelle] routine (appelée|nommée|qui s'appelle) {name}"],
        "done": ["(voilà c'est tout|ce sera tout|ça sera tout|on a fini|nous avons fini|on a terminé|c'était la dernière étape|c'était tout|j'ai tout dit)", "(termine|terminez|finis|finissez) la routine"],
        "ignore that": ["(ignore|ignorez|ignorer) (ça|cela|ceci|cette dernière étape)", "(ça|cela|cette étape) (ne compte pas|compte pas|n'en fait pas partie|était une erreur)", "c'était une erreur", "ne (note|notez|compte|comptez) pas (ça|cela|cette étape)"],
        "just note it, don't do it: {step}": ["[juste] (note|notez|noter) [le|la|ça|cela] [juste|seulement|simplement] [et|mais] (ne le fais pas|ne le faites pas|ne fais pas|le fais pas|fais le pas|ne l'exécute pas|ne l'exécutez pas|sans le faire|sans l'exécuter) {step}", "(ne le fais pas|ne le faites pas|le fais pas|ne l'exécute pas|ne l'exécutez pas) [et|mais] (note|notez) (le|la|ça|cela) [juste|seulement|simplement] {step}", "(ne le fais pas|ne le faites pas|le fais pas) [et|mais] (juste|seulement) (note|notez|noter) (le|la|ça|cela) {step}"],
        "save it as {name}": ["(enregistre|enregistrez|sauvegarde|sauvegardez|garde|gardez) (le|la|ça|cela) (comme|sous le nom|sous le nom de) {name}", "(l'enregistrer|le sauvegarder|la sauvegarder) (comme|sous le nom|sous le nom de) {name}"],
        "wait {c} {u}": ["(attends|attendez|attendre|patiente|patientez|patienter) [pendant|encore] {c} {u}"],
        "wait {c} {u} {d} {v}": ["(attends|attendez|attendre|patiente|patientez|patienter) {c} {u} [et] {d} {v}"],
        "wait half a minute": ["(attends|attendez|attendre|patiente|patientez) une demi minute"],
        'wait until it says "{text}"': ["(attends|attendez|attendre|patiente|patientez) (que ça dise|que cela dise|qu'il y ait écrit|qu'il soit écrit|que ça affiche|jusqu'à ce que ça dise|jusqu'à ce qu'il y ait écrit|jusqu'à ce que ça affiche|jusqu'à ce que la page affiche|que la page affiche) {text}", "(attends|attendez|attendre) que {text} (soit écrit|soit affiché)"],
        "ask me before you go on": ["(demande|demandez|demander) moi [d'abord] avant de (continuer|poursuivre)", "me demander avant de (continuer|poursuivre)", "(demande|demandez) moi [d'abord] avant que (tu continues|vous continuiez)", "(demande|demandez) moi si (tu peux|vous pouvez|tu dois|vous devez) continuer"],
    },
    pt={
        "where did you stop": ["[em|até] (onde|que passo|que etapa|qual passo|qual etapa) [é que] [você|vocês|tu|a gente] (parou|paraste|parámos|paramos|ficou|ficaste|ficámos|ficamos|chegou|chegaste|travou)"],
        "where did you stop with {r}": ["[em|até] (onde|que passo|que etapa|qual passo|qual etapa) [é que] [você|vocês|tu|a gente] (parou|paraste|parámos|paramos|ficou|ficaste|ficamos|ficámos|chegou|chegaste) (com|em|na|no|da|do) {r}"],
        "try again": ["(tenta|tente|tentar) (de novo|outra vez|novamente|mais uma vez)", "(tenta|tente|volta a|volte a|tentar) (tentar|fazer isso) [de novo|outra vez]", "(volta a|volte a) tentar"],
        "skip it": ["(pula|pule|pular|salta|salte|saltar) (isso|isto|esse|este|essa|esta|esse passo|este passo|essa etapa|esta etapa|o passo|a etapa)", "(salta o|salte o|pula ele|pula ela)"],
        "go on": ["(prossiga|prossegue|siga em frente|segue em frente|vá em frente)", "(continua|continue|continuar|retoma|retome) (de onde|onde|a partir de onde|do ponto em que) [você|tu|a gente] (parou|paraste|paramos|parámos|ficou|ficaste|ficamos|ficámos)"],
        "go on from {n}": ["(continua|continue|continuar|segue|siga|recomeça|recomece|retoma|retome|começa|comece) (com|de|do|da|no|na|a partir de|a partir do|a partir da|desde o|desde a|pelo|pela|em) {n}"],
        "go on with {r}": ["(continua|continue|continuar|segue|siga|seguir|prossiga|prossegue) com {r}", "(retoma|retome|retomar) {r}", "(continua|continue|continuar) {r}"],
        "start over": ["(começa|comece|começar|recomeça|recomece|recomeçar) [tudo] (de novo|outra vez|do zero|do início|do começo|do princípio|desde o início|desde o começo|desde o princípio)", "(volta|volte|voltar) (a começar|ao início|ao começo|ao princípio) da rotina", "(recomeça|recomece|recomeçar) [tudo]", "(volta|volte) a começar"],
        "start over with {r}": ["(começa|comece|começar|recomeça|recomece|recomeçar) [com] {r} (de novo|outra vez|do zero|do início|do começo|do princípio|desde o início|desde o começo)", "(recomeça|recomece|recomeçar|reinicia|reinicie|reiniciar) {r}"],
        "pause {r}": ["(pausa|pause|pausar|para|pare|parar|interrompe|interrompa|interromper|suspende|suspenda) {r} [um momento]", "(termina|termine|terminar|acaba|acabe|acabar|cancela|cancele|cancelar|encerra|encerre|encerrar) {r}", "(põe|ponha|coloca|coloque|mete|bota|pôr|colocar) {r} (em pausa|na pausa|em pausa)", "(põe|ponha|coloca|coloque) em pausa {r}"],
        "forget the rest": ["(esquece|esqueça|esquecer|deixa|deixe|cancela|cancele) (o resto|o que falta)", "não (preciso|precisa) (do resto|mais do resto)", "não preciso do resto"],
        "forget the rest of {r}": ["(esquece|esqueça|deixa|deixe|cancela|cancele) o resto (de|da|do) {r}"],
        "what are the steps of {r}": ["quais (são|sao) (os passos|as etapas) (de|da|do|na|no) {r}", "(diz me|diga me|me diz|me diga|me fala|me fale|lê me|lê|leia|me lê|me leia|mostra me|mostre me|me mostra|me mostre|mostra|mostre) (os passos|as etapas) (de|da|do|na|no) {r}", "(que|quais|quantos|quantas) (passos|etapas) (tem|há|tem na|há na|tem no) {r}", "o que [é que] faz {r}", "o que {r} faz"],
        "move {n} to the start of {r}": ["(move|mova|mover|põe|ponha|coloca|coloque|colocar|passa|passe|mude|muda|bota) {n} (para o início|para o começo|para o princípio|pro início|pro começo|no início|no começo) (de|da|do|na|no) {r}", "(move|mova|mover|põe|ponha|coloca|coloque|colocar|passa|passe|mude|muda) {n} (de|da|do|na|no) {r} (para o início|para o começo|para o princípio|pro início|pro começo|no início|no começo)", "(na|no|em) {r} (move|mova|põe|ponha|coloca|coloque|passa|passe) {n} (para o início|para o começo|para o princípio|pro início|pro começo|no início|no começo)"],
        "move {n} to the end of {r}": ["(move|mova|mover|põe|ponha|coloca|coloque|colocar|passa|passe|mude|muda|bota) {n} (para o fim|para o final|pro fim|pro final|no fim|no final) (de|da|do|na|no) {r}", "(move|mova|mover|põe|ponha|coloca|coloque|colocar|passa|passe|mude|muda) {n} (de|da|do|na|no) {r} (para o fim|para o final|pro fim|pro final|no fim|no final)", "(na|no|em) {r} (move|mova|põe|ponha|coloca|coloque|passa|passe) {n} (para o fim|para o final|pro fim|pro final|no fim|no final)"],
        "remove {n} from {r}": ["(remove|remova|remover|tira|tire|tirar|apaga|apague|apagar|elimina|elimine|eliminar|exclui|exclua|excluir|deleta|delete) {n} (de|da|do|na|no) {r}"],
        "rename {r} to {name}": ["(renomeia|renomeie|renomear) {r} (para|como) {name}", "(muda|mude|mudar|altera|altere|alterar|troca|troque) o nome (de|da|do) {r} (para|pra|por) {name}"],
        "let me teach you a routine": ["(deixa me|deixe me|deixa eu|deixe eu|quero|vou|queria|gostaria de|vamos) [te|lhe] (ensinar|ensinar te|ensinar lhe|explicar|explicar te) [te|lhe|a você] uma [nova] rotina [nova]", "(aprende|aprenda) uma [nova] rotina [nova]", "[uma] (nova rotina|rotina nova)"],
        "let me teach you a routine called {name}": ["(deixa me|deixe me|deixa eu|deixe eu|quero|vou|queria|gostaria de|vamos) [te|lhe] (ensinar|ensinar te|ensinar lhe|explicar|explicar te) uma [nova] rotina [nova] (chamada|que se chama|que se chame|que se chamará|com o nome|com o nome de|de nome) {name}", "(aprende|aprenda) uma [nova] rotina [nova] (chamada|que se chama) {name}", "[uma] (nova rotina|rotina nova) (chamada|que se chama) {name}"],
        "done": ["(é tudo|isso é tudo|isto é tudo|era isso|era só isso|foi tudo|acabámos|acabamos|terminámos|terminamos|esse foi o último passo|este foi o último passo|essa foi a última etapa)", "(termina|termine|encerra|encerre) a rotina"],
        "ignore that": ["(ignora|ignore|ignorar) (isso|isto|esse passo|este passo|essa etapa|esta etapa|o último|essa última)", "(isso|isto|esse passo|essa etapa) (não conta|foi um erro|foi engano|não faz parte)", "não (contes|conte|anotes|anote) (isso|isto|esse passo|essa etapa)"],
        "just note it, don't do it: {step}": ["[só|apenas|somente] (anota|anote|anotar|aponta|aponte) [o|a|isso|isto] [só|apenas|somente] [e|mas] (não faças|não faça|não o faças|não o faça|não faz|não executes|não execute|sem fazer|sem executar) [isso|isto|nada] [ainda|agora] {step}", "(não faças|não faça|não o faças|não o faça|não faz|não executes|não execute) [isso|isto] [e|mas] [só|apenas|somente] (anota|anote|aponta) [o|isso|isto] {step}"],
        "save it as {name}": ["(guarda|guarde|guardar|salva|salve|salvar|grava|grave|gravar) [o|a|isso|isto|lo|la] (como|com o nome|com o nome de|sob o nome) {name}"],
        "wait {c} {u}": ["(espera|espere|esperar|aguarda|aguarde|aguardar) [por|uns] {c} {u}"],
        "wait {c} {u} {d} {v}": ["(espera|espere|esperar|aguarda|aguarde|aguardar) {c} {u} [e] {d} {v}"],
        "wait half a minute": ["(espera|espere|esperar|aguarda|aguarde|aguardar) meio minuto"],
        'wait until it says "{text}"': ["(espera|espere|esperar|aguarda|aguarde|aguardar) até [que] [ali|lá|a tela|o ecrã|a página|a janela|ele|ela] (diga|dizer|aparecer escrito|estar escrito|mostrar|mostre) {text}"],
        "ask me before you go on": ["(pergunta me|pergunte me|me pergunta|me pergunte|perguntar me|me perguntar) [primeiro] antes de [você] (continuar|continuares|prosseguir|seguir|seguires|avançar)", "(pergunta me|pergunte me|me pergunta|me pergunte) se (podes|pode|deves|deve) continuar"],
    },
    it={
        "where did you stop": ["(dove|a che punto|a quale passo|a che passo|a quale passaggio|a che passaggio) (ti sei fermato|ti sei fermata|si è fermato|si è fermata|ci siamo fermati|sei rimasto|sei rimasta|eri rimasto|eri rimasta|è rimasto|siamo rimasti|eravamo rimasti|sei arrivato|sei arrivata|è arrivato|ti eri fermato|ti sei bloccato)", "(fin dove|fino a dove) (sei arrivato|sei arrivata|è arrivato|siamo arrivati)", "dov'eri (rimasto|rimasta|arrivato)", "dov'eravamo (rimasti|arrivati)", "dove eri rimasto"],
        "where did you stop with {r}": ["(dove|a che punto|a quale passo) (ti sei fermato|ti sei fermata|si è fermato|si è fermata|ci siamo fermati|sei rimasto|siamo rimasti|eravamo rimasti|sei arrivato|sei arrivata|sei|siamo) (con|in|nella|nel|di) {r}"],
        "try again": ["(riprova|riprovi|riprovare|riprovaci|ritenta|ritenti|ritentare)", "(prova|provi|provare|provaci|ci provi|tenta) (di nuovo|ancora|ancora una volta|un'altra volta|nuovamente)"],
        "skip it": ["(saltalo|saltala|lo salti|saltarlo)", "(salta|salti|saltare) (questo|quello|questo passo|quel passo|questo passaggio|quel passaggio|il passo|il passaggio)", "(lascialo|lascia) (stare|perdere) (questo passo|questo passaggio)"],
        "go on": ["(vada avanti|vai avanti|va avanti|andare avanti|continui|prosegua|proceda)", "(riprendi|riprenda|riprendere|continua|continui|ricomincia) da dove (ti sei fermato|ti sei fermata|si è fermato|eri rimasto|eri rimasta|eravamo rimasti|sei rimasto|ti eri fermato|ci siamo fermati)"],
        "go on from {n}": ["(continua|continui|continuare|riprendi|riprenda|riprendere|vai avanti|vada avanti|prosegui|prosegua|proseguire|ricomincia|ricominci|riparti|riparta|parti|parta) (da|dal|dallo|dalla|con|con il|col|con lo|a partire da|a partire dal) {n}", "(continua|continui|continuare|riprendi|riprenda|riprendere|vai avanti|vada avanti|prosegui|prosegua|ricomincia|ricominci|riparti|riparta|parti) [a partire] dall' {n}"],
        "go on with {r}": ["(continua|continui|continuare|vai avanti|vada avanti|andare avanti|prosegui|prosegua|proseguire|procedi|proceda) con {r}", "(riprendi|riprenda|riprendere|continua|continui|continuare) {r}"],
        "start over": ["(ricomincia|ricominci|ricominciare|riparti|riparta|ripartire|riprendi|riprenda|inizia|inizi|parti|rifai tutto) [tutto] (da capo|dall'inizio|dal principio|da zero)", "(ricomincia|ricominci|ricominciare)"],
        "start over with {r}": ["(ricomincia|ricominci|ricominciare|riavvia|riavvii|riprendi|riprenda|rifai) [con] {r} (da capo|dall'inizio|dal principio|da zero)", "(ricomincia|ricominci|ricominciare|riavvia|riavvii|riavviare) {r}"],
        "pause {r}": ["(metti|metta|mettere) in pausa {r}", "(metti|metta|mettere) {r} in pausa", "(ferma|fermi|fermare|sospendi|sospenda|sospendere|interrompi|interrompa|interrompere) {r} [un attimo|un momento]", "(termina|termini|terminare|annulla|annulli|annullare) {r}"],
        "forget the rest": ["(dimentica|dimentichi|dimenticare|lascia perdere|lasci perdere|lascia stare|lasci stare|annulla|annulli) (il resto|quello che manca)", "non (mi serve|ho bisogno) [più] (il resto|del resto)", "non mi serve il resto"],
        "forget the rest of {r}": ["(dimentica|dimentichi|lascia perdere|lasci perdere|lascia stare|lasci stare|annulla|annulli) il resto (di|della|del) {r}"],
        "what are the steps of {r}": ["quali sono i (passi|passaggi) (di|della|del|dello|nella|in) {r}", "(dimmi|mi dica|leggimi|mi legga|leggi|legga|mostrami|mi mostri|elencami) i (passi|passaggi) (di|della|del|dello|nella|in) {r}", "(che|quali|quanti) (passi|passaggi) (ha|ci sono in|ci sono nella|ci sono nel|contiene) {r}", "(cosa|che cosa|che) fa {r}"],
        "move {n} to the start of {r}": ["(sposta|sposti|spostare|metti|metta|mettere|porta|porti) {n} (all'inizio|al principio) (di|della|del|dello|nella|nel|in) {r}", "(sposta|sposti|spostare|metti|metta|mettere|porta|porti) {n} (di|della|del|dello|nella|nel|in) {r} (all'inizio|al principio)", "(in|nella|nel|nello) {r} (sposta|sposti|metti|metta|porta) {n} (all'inizio|al principio)"],
        "move {n} to the end of {r}": ["(sposta|sposti|spostare|metti|metta|mettere|porta|porti) {n} (alla fine|in fondo) (di|della|del|dello|nella|nel|in|a|alla|al) {r}", "(sposta|sposti|spostare|metti|metta|mettere|porta|porti) {n} (di|della|del|dello|nella|nel|in) {r} (alla fine|in fondo)", "(in|nella|nel|nello) {r} (sposta|sposti|metti|metta|porta) {n} (alla fine|in fondo)"],
        "remove {n} from {r}": ["(togli|tolga|togliere|rimuovi|rimuova|rimuovere|elimina|elimini|eliminare|cancella|cancelli|cancellare|leva) {n} (da|dalla|dal|dallo|di|della|del|dello|nella|nel|in) {r}"],
        "rename {r} to {name}": ["(rinomina|rinomini|rinominare) {r} (in|come) {name}", "(cambia|cambi|cambiare) [il] nome (di|della|del|dello|a|alla|al|allo) {r} (in|con) {name}"],
        "let me teach you a routine": ["(lascia che ti insegni|lasci che le insegni|lasciami insegnarti|ti insegno|le insegno|voglio insegnarti|voglio insegnarle|vorrei insegnarti|vorrei insegnarle|ti voglio insegnare|ti vorrei insegnare|fammi insegnarti|devo insegnarti) una [nuova] routine [nuova]", "(impara|impari) una [nuova] routine [nuova]", "[una] (nuova routine|routine nuova)"],
        "let me teach you a routine called {name}": ["(lascia che ti insegni|lasci che le insegni|lasciami insegnarti|ti insegno|le insegno|voglio insegnarti|voglio insegnarle|vorrei insegnarti|vorrei insegnarle|ti voglio insegnare|ti vorrei insegnare|fammi insegnarti|devo insegnarti) una [nuova] routine [nuova] (chiamata|che si chiama|di nome|dal nome) {name}", "(impara|impari) una [nuova] routine [nuova] (chiamata|che si chiama) {name}", "[una] (nuova routine|routine nuova) (chiamata|che si chiama|di nome) {name}"],
        "done": ["(questo è tutto|tutto qui|ecco tutto|abbiamo finito|abbiamo terminato|era l'ultimo passo|questo era l'ultimo passo|era l'ultimo passaggio)", "(termina|termini|concludi|concluda) la routine"],
        "ignore that": ["(ignora|ignori|ignorare) (questo|quello|questo passo|quel passo|questo passaggio|l'ultimo|ciò)", "(ignoralo|lo ignori)", "(questo|quello) non (conta|fa parte)", "(questo|quello) (è stato|era) un errore", "non (contare|conti|annotare|annoti) (questo|quello|questo passo)"],
        "just note it, don't do it: {step}": ["[solo|soltanto] (annotalo|annotala|lo annoti|segnalo|segnatelo|appuntalo|scrivilo|annota|segna|annotare) [solo|soltanto|e basta] [e|ma] (non farlo|non lo faccia|non lo fare|non eseguirlo|non lo esegua|senza farlo|senza eseguirlo) [ancora|adesso] {step}", "(non farlo|non lo faccia|non lo fare|non eseguirlo|non lo esegua) [e|ma] [solo|soltanto] (annotalo|lo annoti|segnalo|appuntalo|scrivilo) [solo|soltanto|e basta] {step}"],
        "save it as {name}": ["(salvalo|salvala|lo salvi|la salvi|salvarlo|salvarla|salva questo|salvi questo) (come|con il nome|col nome|con il nome di) {name}"],
        "wait {c} {u}": ["(aspetta|aspetti|aspettare|attendi|attenda|attendere) [per|altri|ancora] {c} {u}"],
        "wait {c} {u} {d} {v}": ["(aspetta|aspetti|aspettare|attendi|attenda|attendere) {c} {u} [e] {d} {v}"],
        "wait half a minute": ["(aspetta|aspetti|aspettare|attendi|attenda|attendere) mezzo minuto"],
        'wait until it says "{text}"': ["(aspetta|aspetti|aspettare|attendi|attenda|attendere) (che dica|che ci sia scritto|finché non dice|finché dice|finché non c'è scritto|finché c'è scritto|fino a quando dice|fino a quando non dice|fino a quando c'è scritto|fino a quando non c'è scritto|fino a che dica|fino a che non dice) {text}"],
        "ask me before you go on": ["(chiedimi|mi chieda|chiedermi|domandami) [prima|conferma] (prima di|di) (continuare|proseguire|andare avanti|procedere)", "(chiedimi|mi chieda) [conferma] prima di (continuare|proseguire|andare avanti|procedere)", "(chiedimi|mi chieda) se (puoi|può|devi|deve) (continuare|andare avanti|proseguire)"],
    })

# ---- the words behind the gaps -----------------------------------------------
# step: what a step is called. first: first, second ... and last: with ~ for the endings. the: what may stand before a step or a routine. called: "the routine called".
# vague: a text or a name that begins or ends with one of these is not whole, or no text at all. joins: he goes on to say something else
# if, says, then, otherwise, nothing: "if it says X, then do Y, otherwise do nothing"
WORDS = dict(
    de=dict(step="schritt", end="e|en|er|em|es", first="erst~ zweit~ dritt~ viert~ fünft~ sechst~ siebt~ acht~ neunt~ zehnt~", last="letzt~|allerletzt~", the="der die das den dem des meine meiner meinen mein meinem diese dieser", called="namens|mit dem namen",
            units="sekunde sekunden|minute minuten|stunde stunden", front="ja, können sie, könnten sie, würdest du, würden sie, du sollst, dann, äh, ähm, so", back="bitte, danke, danke dir", amid="bitte, mal, doch, eben, kurz, einfach",
            vague="der die das den dem ein eine einen einer etwas was nichts alles irgendwas ich er sie wir ihr es mein meine dein deine kein keine mehr weniger wie wo wann warum ob als zu mit von für in im auf an und oder um mindestens höchstens über unter", joins="wenn dann bis bevor sobald dass weil damit falls nachdem sondern aber oder sonst",
            places="notiz notizen video kopie entwurf vorlage bild desktop dokument dokumente downloads ordner", says="(da|dort|es|auf dem bildschirm|im fenster|auf der seite) {text} (steht|sagt|heißt|anzeigt)|{text} (da|dort|auf dem bildschirm|im fenster|auf der seite) steht",
            **{"if": "wenn|falls", "then": "dann|so", "otherwise": "sonst|ansonsten|andernfalls", "nothing": "[tu|tue|mach|mache] (nichts|gar nichts)|mach weiter|mach einfach weiter|machen sie weiter|weiter|weitermachen"}),
    es=dict(step="paso", end="o|a|", first="primer~ segund~ tercer~ cuart~ quint~ sext~ séptim~ octav~ noven~ décim~", last="últim~", the="el la los las del al mi este esta", called="llamada|que se llama|de nombre",
            units="segundo segundos|minuto minutos|hora horas", front="sí, puede, podría, pues, luego, después, eh, bien", back="por favor, porfa, gracias, porfavor", amid="por favor, porfa",
            vague="el la los las un una unos unas lo algo nada todo que qué yo él ella ellos nosotros mi mis tu su sus más menos cómo dónde cuándo quién a de del con en por para y o como al sí no", joins="que cuando si entonces luego después antes hasta porque pero sino mientras",
            places="nota notas video copia borrador plantilla imagen escritorio documento documentos descargas carpeta", says="[ahí|allí|la pantalla|la ventana|la página] (dice|pone) {text}",
            **{"if": "si", "then": "entonces", "otherwise": "si no|sino|de lo contrario|en caso contrario|de otro modo", "nothing": "(no hagas|no haga) nada|nada|sigue|siga|continúa|continúe|sigue adelante"}),
    fr=dict(step="(étape|l'étape|d'étape)", end="", first="(premier|première) (deuxième|second|seconde) troisième quatrième cinquième sixième septième huitième neuvième dixième", last="dernier|dernière", the="la le les du de ma mon cette", called="appelée|nommée|qui s'appelle",
            units="seconde secondes|minute minutes|heure heures", front="oui, pouvez vous, pourriez vous, vous pouvez, vous pourriez, tu peux, peux tu, ensuite, puis, euh, bon, d'accord", back="s'il te plaît, s'il vous plaît, stp, svp, merci", amid="s'il te plaît, s'il vous plaît, stp, svp, donc",
            vague="le la les un une des du de quelque quelqu'un quoi rien tout que qui je tu il elle on nous vous ils mon ma mes ton ta son sa plus moins comment où quand pourquoi à en dans avec sur et ou pour comme au aux ce cette ça", joins="que quand si alors puis ensuite avant après jusqu'à parce mais sinon lorsque pendant",
            places="note notes vidéo copie brouillon modèle image bureau document documents téléchargements dossier", says="(ça dit|cela dit|il y a écrit|y a écrit|c'est écrit|il est écrit|ça affiche|la page dit|la page affiche) {text}",
            **{"if": "si|s'il", "then": "alors", "otherwise": "sinon|autrement|dans le cas contraire", "nothing": "(ne fais|ne faites|fais) rien|rien|continue|continuez"}),
    pt=dict(step="(passo|etapa)", end="o|a", first="primeir~ segund~ terceir~ quart~ quint~ sext~ sétim~ oitav~ non~ décim~", last="últim~", the="o a os as do da no na ao à minha meu esta este essa esse", called="chamada|que se chama|de nome",
            units="segundo segundos|minuto minutos|hora horas", front="sim, você poderia, pode, podia, podias, poderias, depois, bem, é", back="por favor, obrigado, obrigada, faz favor, se faz favor, faça favor", amid="por favor, se faz favor, faz favor",
            vague="o a os as um uma uns umas algo nada tudo que quê eu ele ela nós meu minha seu sua teu tua mais menos como onde quando quem de do da com em no na por para pra e ou ao à sim não", joins="que quando se então depois antes até porque mas senão enquanto",
            places="nota notas vídeo ficheiro cópia rascunho modelo imagem desktop documento documentos downloads transferências pasta", says="[ali|lá|a tela|o ecrã|a página|a janela|ele|ela] (diz|disser|estiver escrito|está escrito|mostrar|aparecer escrito) {text}",
            **{"if": "se|caso", "then": "então", "otherwise": "senão|se não|caso contrário|do contrário", "nothing": "(não faças|não faça|não faz) nada|nada|continua|continue|segue|siga"}),
    it=dict(step="(passo|passaggio|step)", end="o|a", first="prim~ second~ terz~ quart~ quint~ sest~ settim~ ottav~ non~ decim~", last="ultim~|l'ultim~", the="il la lo i gli le del della dello dal dalla dallo nella nel mia mio questa questo", called="chiamata|che si chiama|di nome",
            units="secondo secondi|minuto minuti|ora ore", front="sì, può, potrebbe, poi, quindi, ehm, beh, va bene", back="per favore, per piacere, grazie, per cortesia", amid="per favore, per piacere, pure, un po'",
            vague="il lo la i gli le un uno una qualcosa niente nulla tutto che chi io lui lei noi loro mio mia tuo tua suo sua più meno come dove quando perché di del della a al con in su per e o da dal sì no", joins="che quando se allora poi prima dopo finché perché ma altrimenti mentre",
            places="nota note video copia bozza modello immagine desktop scrivania documento documenti download scaricati cartella", says="(dice|c'è scritto|la pagina dice|la finestra dice|sullo schermo c'è scritto) {text}",
            **{"if": "se", "then": "allora", "otherwise": "altrimenti|sennò|se no|in caso contrario", "nothing": "non fare niente|non fare nulla|non faccia niente|niente|nulla|continua|continui|vai avanti|vada avanti"}))

FILES = set("pdf doc docx xls xlsx ppt pptx csv txt png jpg jpeg gif mp3 mp4 html zip".split())
MARKS = ('""', "\u201c\u201d", "\u201e\u201c", "\u201e\u201d", "\u00ab\u00bb", "\u00bb\u00ab", "\u2018\u2019", "\u201a\u2018", "''")
WHOLE = {"alles", "todo", "tout", "tudo", "tutto"}          # "All done" is a text, "all" alone is none
TALK = re.compile(r"\b(?:sag|sprich|red|erzahl|rest\b|dikt|dec|habl|cuent|conta|contando|dict|parl|suite|dis|diz|fal|ditad|dic|dett|resto|quello|hor)\w*")          # "go on talking" and "end of the dictation" are "go on" and "done" for tongue.py as well
UNITS = ("second", "minute", "hour")


# ---- the sentence in words -----------------------------------------------------
def bare(word):
    """Without capitals and accents, also in short words: he may write "ate" for "até". Here a whole sentence has to fit, so nothing is mixed up by that."""
    return "".join(c for c in unicodedata.normalize("NFD", word.casefold()) if not unicodedata.combining(c))


def cut(text):
    """[(word, from, to)]. A hyphen ends a word, an apostrophe does not."""
    return [(bare(m[0]), m.start(), m.end()) for m in re.finditer(r"[^\W_]+(?:'[^\W_]+)*'?", text)]


def flat(text):
    return " ".join(w for w, _, _ in cut(tongue.tidy(text)))


# ---- the patterns ----------------------------------------------------------------
def rule(pattern, gaps, code):
    """A pattern of SAID as a regular expression. Every word brings the space behind it, so that what is left out leaves none."""
    def word(m):
        if m[0] in "()[]|":
            return {"(": "(?:", "[": "(?:", ")": ")", "]": ")?", "|": "|"}[m[0]]
        if m[0][0] == "{":
            return gaps[m[0][1:-1]]
        out = re.escape(bare(m[0]))
        if code == "de":                        # "ue" for "ü", and "ss" is what casefold makes of "ß"
            out = "".join(re.escape(c) if c not in "äöü" else bare(c) + "e?" for c in m[0].casefold())
        return out + " " * (m[0][-1] != "'")    # "dall' {n}" is "dall'ultimo passo"
    pattern = re.sub(r"(?<=[(\[])[^()\[\]]+(?=[)\]])", lambda m: "|".join(sorted(m[0].split("|"), key=len, reverse=True)), pattern)          # "unter dem Namen" before "unter"
    return "".join(map(word, re.finditer(r"[()\[\]|]|\{\w+\}|[^\s()\[\]|{}]+", pattern)))


class Words:
    """One language, made ready."""

    def __init__(self, code):
        d, have = WORDS[code], tongue.ALL.get(code, {})
        some = lambda text: {flat(x) for x in text.split(",")} - {""}
        numbers = have.get("numbers", {})
        self.numbers = {flat(w): n for n, w in enumerate(numbers.get("words", []))} | {flat(w): n for w, n in numbers.get("more", {}).items()}
        number = rf"(?:\d{{1,4}}|{self.any(self.numbers)})"
        nth = lambda x: rule(re.sub(r"([\w']+)~", lambda m: "(" + "|".join(m[1] + e for e in d["end"].split("|")) + ")", x), {}, code)
        self.nth, self.last = [re.compile(nth(x)) for x in re.findall(r"\([^)]*\)|\S+", d["first"])], re.compile(nth(f"({d['last']})"))
        order, the, noun = "|".join(x.pattern for x in (*self.nth, self.last)), self.any(bare(x) for x in d["the"].split()), rule(d["step"], {}, code)
        self.step = re.compile(rf"(?:(?:{the}) )*(?:{noun}(?:(?:nummer|numero|no|nr) )?(?P<n>{number}) |(?:(?P<o>{order})|(?P<d>\d\d?)(?:[^\W\d]{{1,3}})? ){noun})")
        inner = re.sub(r"\?P<\w>", "?:", self.step.pattern)
        units = [x.split() for x in d["units"].split("|")]
        self.units = {bare(w): n for n, some_ in enumerate(units) for w in some_}
        unit = self.any(self.units)
        gaps = {k: f"(?P<{k}>{x}) " for k, x in dict(r=r"\S+(?: \S+){0,8}", name=r"\S+(?: \S+){0,5}?", step=r"\S+(?: \S+)*", text=r"\S+(?: \S+){0,11}?", c=number, d=number, u=unit, v=unit).items()} | {"n": rf"(?P<n>{inner})"}
        full = lambda p: re.compile(rule(p, gaps, code))
        self.said = [(full(p), what) for what, ways in SAID[code].items() for p in ways]
        self.note = [(full(p.removesuffix(" {step}")), "just note it, don't do it") for p in SAID[code]["just note it, don't do it: {step}"]]
        self.says = [full(p) for p in re.split(r"\|(?=\{)", d["says"])]
        self.nothing = full(d["nothing"])
        self.front = re.compile(rf"(?:(?:{self.any({flat(x) for k in ('please', 'calls', 'sounds') for x in have.get(k, [])} | some(d['front']) | {'terppilot', 'terp pilot', 'terp'})}) )+")
        self.back = re.compile(rf"(?: (?:{self.any(some(d['back']) | {'terppilot', 'terp pilot', 'terp'})}))+ $")
        self.amid = [[x.split() for x in sorted(some(d[k]), key=len, reverse=True)] for k in ("back", "amid")]
        self.the, self.vague, self.joins, self.places = ({bare(x) for x in d[k].split()} for k in ("the", "vague", "joins", "places"))
        self.routine = {"de": "routine", "es": "rutina", "fr": "routine", "pt": "rotina", "it": "routine"}[code]
        self.called = [flat(x).split() for x in d["called"].split("|")]
        self.if_, self.then = ({flat(x) for x in d[k].split("|")} for k in ("if", "then"))
        self.otherwise = [flat(x).split() for x in d["otherwise"].split("|")]

    @staticmethod
    def any(phrases):
        return "|".join(re.escape(p) for p in sorted(phrases, key=len, reverse=True)) or "(?!)"


@functools.lru_cache(None)
def known(code):
    return Words(code)


# ---- one sentence ----------------------------------------------------------------
class Line:
    """Some of the words of a sentence, and where each stands in what he said."""

    def __init__(self, raw, some):
        self.raw, self.some = raw, some
        self.said = "".join(w + " " for w, _, _ in some)

    def part(self, a, b):
        """The words between these letters of said."""
        i = self.said[:a].count(" ")
        return Line(self.raw, self.some[i:i + self.said[a:b].strip().count(" ") + 1])

    def quoted(self):
        """What he put into quotes, if that is all of these words."""
        a, b = self.some[0][1], self.some[-1][2]
        for x, y in MARKS:
            i, j = self.raw.rfind(x, 0, a), self.raw.find(y, b)
            if i >= 0 and j >= 0 and not re.search(r"\w" if x == "\u00ab" else r"[\w\s]", self.raw[i + 1:a] + self.raw[b:j]):
                return self.raw[i + 1:j].strip()
        return ""

    def text(self):
        """In his spelling: "C++", "50%", "{who}", without the marks around it."""
        if got := self.quoted():
            return got
        a, b = self.some[0][1], self.some[-1][2]
        while a and not self.raw[a - 1].isspace() and not self.raw[a - 1].isalnum():
            a -= 1
        while b < len(self.raw) and not self.raw[b].isspace() and not self.raw[b].isalnum():
            b += 1
        marks = "\"\u201c\u201d\u201e\u00ab\u00bb\u2018\u2019\u201a'"
        out = " ".join(self.raw[a:b].split()).lstrip(",;:.!?\u00bf\u00a1-\u2013\u2014 " + marks).rstrip(",;:.!?-\u2013\u2014 ")
        return out[:-1] if out[-1:] in marks and not any(x in out[:-1] for x in marks) else out


def number(x, w):
    return w.numbers[x] if x in w.numbers else int(x)


def step(said, w):
    m = w.step.fullmatch(said)
    if m["o"]:
        return "the last step" if w.last.fullmatch(m["o"]) else f"step {next(n for n, x in enumerate(w.nth, 1) if x.fullmatch(m['o']))}"
    n = number(m["n"] or m["d"], w)
    return f"step {n}" if n else None


def routine(part, w, names):
    """"the podcast setup routine", or "the routine" if he does not name it. None if it may be something else."""
    some = part.some
    while some:
        key, name = " ".join(x for x, _, _ in some), None
        if key in names:
            name = some
        elif some[0][0] == w.routine:
            name = some[1:]
            name = next((name[len(c):] for c in w.called if [x for x, _, _ in name[:len(c)]] == c), name)
        elif some[-1][0] == w.routine and some[0][0] not in w.the:
            name = some[:-1]
        if name is not None:
            if not name:
                return "the routine"
            his, key = Line(part.raw, name).text(), " ".join(x for x, _, _ in name)
            if names and key not in names or len(name) > 6 or not names and {x for x, _, _ in name} & w.joins:
                return None
            if names:
                said = words.clean(his)
                if not any(words.clean(n) == said for n in names[key]):
                    matches = [n for n in names[key] if bare(" ".join(words.clean(n))) == bare(" ".join(said))]
                    if len(matches) != 1:
                        return None             # he may leave out an accent, but Notepad is not Notepad++
                    his = matches[0]
            return his if key.split()[-1] == "routine" else f"the {his} routine"
        if some[0][0] not in w.the:
            return None
        some = some[1:]
    return None


def named(part, w):
    """A new name. Not a file, not a place, and he is done talking."""
    some = [x for x, _, _ in part.some]
    text = part.text()
    if not text or some[-1] in w.vague or not part.quoted() and (set(some) & w.joins or w.back.search(part.said)) or set(some) & (FILES | w.places) or re.search(r"\w\.\w|[/\\\n]|[,;:.!?] ", text):
        return None
    return text


def shown(part, w):
    """A text that is to stand in a window: in quotes, or a few words that can be nothing else."""
    text, some = part.quoted(), [x for x, _, _ in part.some]
    if text:
        return None if '"' in text else text
    text = part.text()
    if not text or len(some) > 6 or some[0] in w.vague and not (some[0] in WHOLE and len(some) > 1) or some[-1] in w.vague or set(some) & (w.joins | set(w.units)) or re.search("[,;:!?] |\\. |[\"\u201c\u201d\u201e\u00ab\u00bb]", text):
        return None
    return text


def fill(m, line, what, w, names):
    """The English sentence for one that fits, or None if something in a gap is not certain."""
    got = {}
    for k, x in m.groupdict().items():
        if x is None:
            continue
        part = line.part(*m.span(k))
        if k in "cd":
            got[k] = number(x, w) or None
        elif k in "uv":
            n = got["c" if k == "u" else "d"]
            got[k] = UNITS[w.units[x]] + "s" * (n != 1)
        else:
            got[k] = step(x, w) if k == "n" else routine(part, w, names) if k == "r" else named(part, w) if k == "name" else shown(part, w) if k == "text" else part.text()
        if not got[k]:
            return None
    if "v" in got and w.units[m["v"]] >= w.units[m["u"]]:
        return None                             # "10 seconds and 5 minutes" is a mistake
    return what.format(**got)


def ways(line, w):
    """The sentence as it is, and without what is only polite."""
    yield line
    a = m.end() if (m := w.front.match(line.said)) and m.end() < len(line.said) else 0
    b = m.start() + 1 if (m := w.back.search(line.said, max(a - 1, 0))) and m.start() >= a else len(line.said)
    if a or b < len(line.said):
        yield (line := line.part(a, b))
    some = [x for x, _, _ in line.some]
    for polite in w.amid:                       # "versuch es bitte noch mal" without the "bitte" first: there the "mal" counts
        out = []
        while len(some) > (i := len(out)):
            k = next((len(x) for x in polite if some[i:i + len(x)] == x), 0) if out else 0
            out += [False] * k if k else [True]
        if not all(out):
            yield Line(line.raw, [x for x, keep in zip(line.some, out) if keep])


def choice(line, w):
    """"Wenn da Bereit steht, öffne OBS, sonst warte 10 Sekunden"."""
    some, raw = [x for x, _, _ in line.some], line.raw
    first = next((x for x in w.if_ if some[0] == x), "")
    if not first or len(some) < 4:
        return None
    # inside quotes nothing is looked at
    hidden = [m.span() for x, y in MARKS for m in re.finditer(rf"(?<!\w){re.escape(x)}[^{re.escape(x + y)}\n]+{re.escape(y)}(?!\w)", raw)]
    inside = lambda at: any(a <= at < b for a, b in hidden)
    between = lambda i: raw[line.some[i - 1][2]:line.some[i][1]]
    marked = lambda i, marks: any(c in marks and not inside(line.some[i - 1][2] + n) for n, c in enumerate(between(i)))
    start = 0 if first == "s'il" else 1         # "s'il y a écrit" is one word with the "it"
    words_ = [("il", *line.some[0][1:])] + line.some[1:] if not start else line.some[1:]
    free = [i for i in range(2, len(some)) if not inside(line.some[i][1])]
    text = end = None
    for end in [i for i in free if marked(i, ",;") or some[i] in w.then][:1] + [i for i in free if inside(line.some[i - 1][1])][:1]:       # the first mark ends the condition, or the text in quotes does
        asked = Line(raw, words_[:end - start])
        if text := next((x for rule_ in w.says if (m := rule_.fullmatch(asked.said)) and (x := shown(asked.part(*m.span("text")), w))), None):
            break
    if not text:
        return None
    end += some[end] in w.then
    cuts = [(i, len(x)) for i in range(end + 1, len(some)) for x in w.otherwise if some[i:i + len(x)] == x and not inside(line.some[i][1]) and marked(i, ",;.")]
    if len({i for i, _ in cuts}) > 1 or end >= len(some):
        return None
    at, k = max(cuts, key=lambda x: x[1]) if cuts else (len(some), 0)
    sides = [Line(raw, line.some[a:b]) for a, b in ((end, at), (at + k, len(some)))]
    if cuts and not sides[1].some:
        return None
    done = []
    for side in sides:
        if side.some:
            text_ = side.text()
            done.append("do nothing" if w.nothing.fullmatch(side.said) else next((x for x in [plainly(side, w, {})] if x and x.startswith(("wait ", "ask me "))), text_))
    return f'if it says "{text}", {done[0]}' + (f", otherwise {done[1]}" if len(done) > 1 else "")


def plainly(line, w, names):
    for one in ways(line, w):
        for rule_, what in (*w.said, *w.note):
            if (m := rule_.fullmatch(one.said)) and (got := fill(m, one, what, w, names)):
                return got
        if got := choice(one, w):
            return got
    return None


def english(raw, code, names=()):
    """The English sentence for one of his about a routine, a lesson or a step that waits or asks. None: it is something else, or not certain."""
    if code not in SAID or code not in tongue.ALL or not isinstance(raw, str) or len(raw) > LONG:
        return None
    raw, w = " ".join(tongue.tidy(raw).split()), known(code)
    line = Line(raw, cut(raw))
    if not line.some:
        return None
    by_name = {}
    for n in names:
        by_name.setdefault(flat(n), []).append(n)
    if got := plainly(line, w, by_name):
        return got
    got = None if TALK.search(line.said) else tongue.known(code).command(raw)
    return got if got in ("go on", "done") else None
