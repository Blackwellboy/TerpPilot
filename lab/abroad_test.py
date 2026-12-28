"""What he says about his routines in German, Spanish, French, Portuguese and Italian: the English sentence for it, whether the English parsers understand that, and that ordinary requests stay what they are.

    python lab/abroad_test.py
"""
from here import ROOT
import sys, time
sys.path.insert(0, ROOT); sys.stdout.reconfigure(encoding="utf-8")
import abroad, amend, course, cues, tongue, tutor, words

count = [0, 0]


def ok(name, good, note=""):
    count[0] += bool(good); count[1] += 1
    print("PASS" if good else "FAIL", f"{name:90}", note)


NAMES = {"Podcast Früh": ["open OBS", "start the recording", "open Twitch", "mute Discord"], "Café Mañana": ["open OBS", "open Spotify", "open Slack"], "Fokus": ["open Word", "mute Discord"]}
KEYS = "de es fr pt it".split()

# English: how it is said, one or more ways with | between them, for each of the five
SAID = {
    "where did you stop": ("Wo bist du stehen geblieben?|Wo sind Sie stehengeblieben?|Wo hast du aufgehört?|Bei welchem Schritt bist du hängengeblieben?", "¿Dónde te quedaste?|donde te quedaste|¿Dónde se quedó?|¿En qué paso te has quedado?",
                           "Où en es-tu ?|ou en es tu|Où vous êtes-vous arrêté ?|Tu t'es arrêté où ?", "Onde você parou?|Onde é que paraste?|Em que passo ficaste?|em qual etapa voce parou", "Dove ti sei fermato?|Dove eravamo rimasti?|A che punto sei arrivato?|Dove si è fermato?"),
    "where did you stop with the Fokus routine": ("Wo bist du bei der Routine Fokus stehen geblieben?", "¿Dónde te quedaste con la rutina Fokus?", "Où en es-tu avec la routine Fokus ?", "Onde você parou na rotina Fokus?", "Dove ti sei fermato con la routine Fokus?"),
    "try again": ("Versuch es nochmal|Versuch's bitte noch mal|Versuchen Sie es noch einmal|nochmal versuchen", "Inténtalo otra vez|intentalo de nuevo|Inténtelo de nuevo, por favor|Vuelve a intentarlo", "Réessaie|reessaie|Réessayez s'il vous plaît|Essaie encore une fois", "Tenta de novo|Tente novamente|Tenta outra vez|Volta a tentar", "Riprova|Prova di nuovo|Riprovi, per favore|provaci ancora"),
    "skip it": ("Überspring das|ueberspring den Schritt|Überspringen Sie das bitte|Lass den Schritt aus", "Sáltalo|saltalo|Salta ese paso|Omítalo", "Saute cette étape|saute cette etape|Passez cette étape|Saute-la", "Pula isso|Pule essa etapa|Salta esse passo|Salta isto", "Saltalo|Salta questo passo|Salti questo passaggio"),
    "go on": ("Mach weiter|Machen Sie weiter|Mach da weiter, wo du aufgehört hast", "Continúa|Continúe, por favor|sigue donde lo dejaste", "Continue|Continuez|Reprends là où tu t'es arrêté|reprends la ou tu t'es arrete", "Continua|Continue|Continue de onde parou|Continua de onde paraste", "Continua|Vai avanti|Riprendi da dove ti sei fermato"),
    "go on from step 3": ("Mach mit Schritt drei weiter|Mach ab dem dritten Schritt weiter|Machen Sie bitte mit Schritt 3 weiter|Weiter mit Schritt 3.|Mach beim dritten Schritt weiter", "Continúa desde el paso tres|sigue con el tercer paso|Continúe con el paso 3|Empieza en el paso 3", "Continue à partir de l'étape 3|Reprends à la troisième étape|reprenez a l'etape trois|Recommence depuis l'étape trois",
                         "Continua do passo três|Continue a partir da terceira etapa|Recomeça no passo 3|continue da etapa tres", "Continua dal passo tre|Riprendi dal terzo passaggio|Vada avanti dal passo 3"),
    "go on from the last step": ("Mach mit dem letzten Schritt weiter", "Sigue desde el último paso", "Reprends à la dernière étape", "Continua do último passo", "Riprendi dall'ultimo passo"),
    "go on with the Fokus routine": ("Mach mit der Routine Fokus weiter|Mach mit Fokus weiter", "Sigue con la rutina Fokus|Retoma Fokus", "Continue la routine Fokus|Reprenez Fokus", "Continua com a rotina Fokus|Retoma a rotina Fokus", "Continua con la routine Fokus|Riprenda Fokus"),
    "go on with the routine": ("Setz die Routine fort", "Sigue con la rutina", "Continuez la routine", "Continue com a rotina", "Vai avanti con la routine"),
    "start over": ("Fang von vorne an|Fangen Sie noch mal von vorn an|Von vorne|Noch einmal von Anfang an", "Empieza de nuevo|Vuelve a empezar|Empiece desde el principio|desde cero empieza de nuevo#", "Recommence depuis le début|Recommencez|Reprends du début", "Começa de novo|comece do zero|Recomeça do início|Volta a começar", "Ricomincia|Ricomincia da capo|Riparta dall'inizio"),
    "start over with the Fokus routine": ("Starte die Routine Fokus von vorne", "Reinicia la rutina Fokus", "Recommence la routine Fokus depuis le début", "Reinicia a rotina Fokus", "Ricomincia la routine Fokus da capo"),
    "pause the routine": ("Pausiere die Routine|Halt die Routine an|Halten Sie bitte die Routine an|Kannst du die Routine pausieren?|Stopp die Routine|Beende die Routine|Beenden Sie bitte die Routine|Brich die Routine ab|Routine beenden", "Pausa la rutina|Pon la rutina en pausa|Detenga la rutina|¿Puedes pausar la rutina?|Termina la rutina|Cancele la rutina", "Mets la routine en pause|Mettez la routine en pause, s'il vous plaît|Tu peux mettre en pause la routine ?|Termine la routine|Annulez la routine|stoppe la routine", "Pausa a rotina|Põe a rotina em pausa|Coloque a rotina em pausa|Você pode pausar a rotina?|Termine a rotina|Cancela a rotina|Encerra a rotina", "Metti in pausa la routine|Metti la routine in pausa|Sospenda la routine|Puoi mettere in pausa la routine?|Termina la routine|Annulla la routine"),
    "pause the Fokus routine": ("Stopp Fokus|Beende die Routine Fokus|Brich die Routine Fokus ab", "Termina la rutina Fokus|Cancela Fokus", "Termine la routine Fokus|Annulez Fokus", "Termina a rotina Fokus|Cancele Fokus", "Termina la routine Fokus|Annulla Fokus"),
    "forget the rest": ("Vergiss den Rest|Vergessen Sie den Rest|Den Rest brauche ich nicht mehr|Lass den Rest weg", "Olvida el resto|Olvídate del resto|Olvide lo demás|Deja el resto", "Oublie le reste|Oubliez la suite|Laisse tomber le reste", "Esquece o resto|Esqueça o resto|Deixa o resto", "Dimentica il resto|Lascia perdere il resto|Lasci stare il resto"),
    "what are the steps of the Podcast Früh routine": ("Was sind die Schritte von Podcast Früh?|Welche Schritte hat die Routine Podcast Früh?|Zeigen Sie mir die Schritte der Routine podcast frueh#", "¿Cuáles son los pasos de la rutina Podcast Früh?|¿Qué pasos tiene Podcast Früh?|Dígame los pasos de Podcast Früh", "Quelles sont les étapes de la routine Podcast Früh ?|quelles sont les etapes de Podcast Früh|Donnez-moi les étapes de Podcast Früh",
                                                      "Quais são os passos da rotina Podcast Früh?|Quais são as etapas do Podcast Früh?|Me diz os passos de Podcast Früh", "Quali sono i passi della routine Podcast Früh?|Dimmi i passaggi di Podcast Früh"),
    "move step 3 to the start of the Podcast Früh routine": ("Verschieb Schritt 3 in der Routine Podcast Früh an den Anfang|Setzen Sie Schritt drei an den Anfang von Podcast Früh", "Mueve el paso 3 al principio de la rutina Podcast Früh|Ponga el tercer paso de Podcast Früh al inicio", "Mets l'étape 3 au début de la routine Podcast Früh|Déplacez la troisième étape au début de Podcast Früh",
                                                            "Move o passo 3 para o início da rotina Podcast Früh|Coloque a etapa três no começo da rotina Podcast Früh", "Sposta il passo 3 all'inizio della routine Podcast Früh|Metta il terzo passaggio all'inizio di Podcast Früh"),
    "move step 2 to the end of the Podcast Früh routine": ("Verschiebe den zweiten Schritt in Podcast Früh ans Ende|Kannst du Schritt zwei in der Routine Podcast Früh ans Ende verschieben?", "Mueve el paso dos al final de la rutina Podcast Früh|Pasa el segundo paso al final de Podcast Früh", "Mets l'étape deux à la fin de la routine Podcast Früh|deplace la deuxieme etape a la fin de Podcast Früh",
                                                          "Passa o segundo passo para o fim da rotina Podcast Früh|Põe a etapa 2 no final da rotina Podcast Früh", "Sposta il secondo passo alla fine della routine Podcast Früh|Sposta il passo due in fondo a Podcast Früh"),
    "remove step 2 from the Café Mañana routine": ("Entferne Schritt 2 aus der Routine Café Mañana|Lösch den zweiten Schritt aus Café Mañana|Nehmen Sie Schritt zwei aus Café Mañana raus", "Quita el paso 2 de la rutina Café Mañana|Elimine el segundo paso de Café Mañana|borra el paso dos de cafe manana", "Supprime l'étape 2 de la routine Café Mañana|Enlevez la deuxième étape de Café Mañana",
                                                   "Remove o passo 2 da rotina Café Mañana|Tira a segunda etapa da rotina Café Mañana|Apague o passo dois de Café Mañana", "Togli il passo 2 dalla routine Café Mañana|Elimini il secondo passaggio da Café Mañana"),
    "remove the last step from the Café Mañana routine": ("Entferne den letzten Schritt aus Café Mañana", "Quita el último paso de Café Mañana", "Supprime la dernière étape de Café Mañana", "Remove a última etapa de Café Mañana", "Togli l'ultimo passo da Café Mañana"),
    "rename the Fokus routine to Größte Ruhe": ("Benenne Fokus in Größte Ruhe um|Benennen Sie die Routine Fokus in „Größte Ruhe“ um", "Renombra la rutina Fokus a Größte Ruhe|Cambia el nombre de Fokus a Größte Ruhe", "Renomme la routine Fokus en Größte Ruhe|Changez le nom de Fokus en « Größte Ruhe »", "Renomeia a rotina Fokus para Größte Ruhe|Mude o nome da rotina Fokus para Größte Ruhe", "Rinomina la routine Fokus in Größte Ruhe|Cambia il nome di Fokus in Größte Ruhe"),
    "let me teach you a routine": ("Ich will dir eine Routine beibringen|Ich möchte Ihnen eine neue Routine beibringen|Ich bringe dir eine neue Routine bei", "Déjame enseñarte una rutina|Quiero enseñarle una rutina nueva|Te voy a enseñar una rutina", "Laisse-moi t'apprendre une routine|Je veux vous apprendre une nouvelle routine|je vais t'expliquer une routine", "Deixa eu te ensinar uma rotina|Deixa-me ensinar-te uma rotina|Quero ensinar uma nova rotina", "Voglio insegnarti una routine|Ti insegno una nuova routine|Lasci che le insegni una routine"),
    "let me teach you a routine called Früh Énergie": ("Ich will dir eine Routine namens Früh Énergie beibringen|Lass mich dir eine Routine beibringen, die Früh Énergie heißt|Neue Routine namens Früh Énergie", "Déjame enseñarte una rutina llamada Früh Énergie|Te voy a enseñar una rutina que se llama «Früh Énergie»", "Laisse-moi t'apprendre une routine appelée Früh Énergie|Je vais vous apprendre une nouvelle routine qui s'appelle Früh Énergie",
                                                       "Deixa eu te ensinar uma rotina chamada Früh Énergie|Quero ensinar-te uma rotina que se chama Früh Énergie", "Voglio insegnarti una routine chiamata Früh Énergie|Ti insegno una routine che si chiama Früh Énergie"),
    "done": ("Fertig|Ich bin fertig|Das war alles", "Listo|Ya he terminado|Eso es todo", "C'est fini|J'ai terminé|C'est tout", "Pronto|Já terminei|Isso é tudo", "Fatto|Ho finito|Questo è tutto"),
    "ignore that": ("Ignorier das|Ignorieren Sie das bitte|Das zählt nicht|das zaehlt nicht", "Ignora eso|Ignore eso|No cuentes eso", "Ignore ça|Ignorez cela|ignore ca|Ça ne compte pas", "Ignora isso|Ignore isso|Isso não conta|isso nao conta", "Ignora questo|Ignoralo|Questo non conta"),
    "just note it, don't do it: @": ("Notier es nur, mach es nicht: @|Notieren Sie es nur, machen Sie es nicht: @|Nur notieren, nicht ausführen: @|Schreib es nur auf, aber führ es nicht aus: @", "Solo anótalo, no lo hagas: @|Anótelo solamente, pero no lo haga: @|No lo hagas, solo apúntalo: @", "Note-le juste, ne le fais pas : @|Notez-le seulement, ne le faites pas : @|Note ça sans le faire : @",
                                     "Só anota, não faças: @|Só anota isso, não faz: @|Apenas anote, não faça isso: @", "Annotalo e basta, non farlo: @|Solo annotalo, non farlo: @|Lo annoti soltanto, non lo faccia: @"),
    "save it as Früh Énergie": ("Speicher es als Früh Énergie|Speichern Sie das unter dem Namen „Früh Énergie“|Speichere das als Früh Énergie ab", "Guárdalo como Früh Énergie|guardala como Früh Énergie|Guárdelo con el nombre Früh Énergie", "Enregistre-la sous le nom Früh Énergie|Enregistrez ça comme Früh Énergie", "Guarda isso como Früh Énergie|Salva como Früh Énergie|Salve com o nome Früh Énergie", "Salvala come Früh Énergie|Salvalo con il nome Früh Énergie"),
    "wait 10 seconds": ("Warte 10 Sekunden|Warten Sie zehn Sekunden|Zehn Sekunden warten", "Espera 10 segundos|Espere diez segundos|Aguarda diez segundos", "Attends 10 secondes|Attendez dix secondes|Patiente dix secondes", "Espera 10 segundos|Aguarde dez segundos|Espere por dez segundos", "Aspetta 10 secondi|Attenda dieci secondi|Aspettare dieci secondi"),
    "wait 1 minute 30 seconds": ("Warte eine Minute und 30 Sekunden", "Espera un minuto y treinta segundos", "Attends une minute et trente secondes", "Espera um minuto e trinta segundos", "Aspetta un minuto e trenta secondi"),
    'wait until it says "Todo OK"': ("Warte, bis da Todo OK steht|Warten Sie, bis da „Todo OK“ steht", "Espera hasta que diga Todo OK|Espere hasta que ponga \"Todo OK\"", "Attends que ça dise Todo OK|Attendez jusqu'à ce qu'il y ait écrit « Todo OK »", "Espera até dizer Todo OK|Aguarde até que diga “Todo OK”", "Aspetta che dica Todo OK|Attenda finché non c'è scritto \"Todo OK\""),
    "ask me before you go on": ("Frag mich, bevor du weitermachst|Fragen Sie mich, bevor Sie weitermachen", "Pregúntame antes de seguir|preguntame antes de continuar|Pregúnteme antes de continuar", "Demande-moi avant de continuer|Demandez-moi avant de continuer", "Pergunta-me antes de continuar|Me pergunta antes de continuar|Pergunte-me antes de prosseguir", "Chiedimi prima di continuare|Mi chieda prima di andare avanti"),
}
STEP = ("Öffne Twitch und schalte Discord stumm", "Abre Twitch y silencia Discord", "Ouvre l'Élysée sur YouTube", "Abre a Câmara no YouTube", "Apri Perché No su Spotify")

# with two sides, each in his own words
IF = {
    "de": {"Wenn da Bereit steht, öffne OBS": 'if it says "Bereit", öffne OBS', "Falls da „Bereit, los“ steht, dann öffne OBS, sonst warte 10 Sekunden": 'if it says "Bereit, los", öffne OBS, otherwise wait 10 seconds', "Wenn dort Fehler steht, öffne Notepad, ansonsten mach nichts": 'if it says "Fehler", öffne Notepad, otherwise do nothing'},
    "es": {"Si dice Listo, abre OBS": 'if it says "Listo", abre OBS', "Si pone \"Todo listo\", entonces abre OBS, si no espera diez segundos": 'if it says "Todo listo", abre OBS, otherwise wait 10 seconds', "si dice Error, abre Notepad, de lo contrario no hagas nada": 'if it says "Error", abre Notepad, otherwise do nothing'},
    "fr": {"Si ça dit Prêt, ouvre OBS": 'if it says "Prêt", ouvre OBS', "S'il y a écrit « C'est prêt », alors ouvre OBS, sinon attends dix secondes": 'if it says "C\'est prêt", ouvre OBS, otherwise wait 10 seconds', "Si la page affiche Erreur, ouvrez Notepad, sinon continue": 'if it says "Erreur", ouvrez Notepad, otherwise do nothing'},
    "pt": {"Se diz Pronto, abre o OBS": 'if it says "Pronto", abre o OBS', "Se disser “Tudo pronto”, então abra o OBS, senão espera dez segundos": 'if it says "Tudo pronto", abra o OBS, otherwise wait 10 seconds', "se estiver escrito Erro, abre o Notepad, caso contrário não faças nada": 'if it says "Erro", abre o Notepad, otherwise do nothing'},
    "it": {"Se dice Pronto, apri OBS": 'if it says "Pronto", apri OBS', "Se c'è scritto «Tutto pronto», allora apri OBS, altrimenti aspetta dieci secondi": 'if it says "Tutto pronto", apri OBS, otherwise wait 10 seconds', "se dice Errore, apri Notepad, sennò non fare niente": 'if it says "Errore", apri Notepad, otherwise do nothing'},
}

ORDINARY = {
    "de": "Öffne YouTube|Mach die Musik lauter|Mach mit dem Video weiter|Spiel das Lied von vorne|Benenne die Datei in Bericht um|Speicher das als Rechnung.pdf|Speicher das als Kopie|Speicher das unter Projekte|Warte 5 Minuten und dann öffne OBS|Vergiss den Rest vom Text|Lösch die dritte Zeile|Wie spät ist es?|Erinnere mich in 10 Minuten an den Tee|Stell einen Timer auf 10 Sekunden|Überspring das Intro|Überspring die Werbung|Nächstes Lied|Pausiere das Video|Halt die Musik an|"
          "Schreib Anna, dass ich fertig bin|Notier Milch und Eier|Schreib es auf den Zettel|Wo ist mein Handy?|Wo hast du die Datei gespeichert?|Mach nicht weiter|Warte|Warte mal kurz|Wenn ich Feierabend sage, schließ alles|Sag mir Bescheid, wenn da Fertig steht|Frag mich etwas|Wiederhole das|Vergiss das|Stopp|Was sind die Schritte zum Kuchenbacken?|Entferne den Hintergrund|"
          "Verschieb das Fenster nach links|Nenn mir die Schritte|Versuch mal, das Dokument zu öffnen|Fang mit dem Bericht an|Was wolltest du sagen?|Warte, bis das Fenster weg ist|Speicher das als|Wenn es regnet, mach das Licht an|Wie viele Schritte bin ich gelaufen?|Schreib: mach mit Schritt drei weiter",
    "es": "Abre YouTube|Sube el volumen|Sigue con el video|Pon la canción desde el principio|Renombra el archivo a informe|Guárdalo como factura.pdf|Guárdalo como copia|Guarda esto como nota|Reinicia el ordenador|Continúa con los deberes|Borra la tercera línea|¿Qué hora es?|Recuérdame el té en 10 minutos|Pon un temporizador de 10 segundos|Salta el anuncio|Salta la intro|Siguiente canción|Pausa el video|Para la música|"
          "Escribe a Ana que ya he terminado|Anota leche y huevos|Apunta esto en mis notas|¿Dónde está mi teléfono?|¿Dónde guardaste el archivo?|No sigas|Espera|Espera un momento|Cuando diga buenas noches, cierra todo|Avísame cuando diga Listo|Pregúntame algo|Repítelo|Olvídalo|Para|¿Cuáles son los pasos para hacer pan?|Quita el fondo|"
          "Mueve la ventana a la izquierda|Dime los pasos|Intenta abrir el documento|Empieza el informe|¿Qué decías?|Espera hasta que se cierre la ventana|Guárdalo como|Si llueve, enciende la luz|Espera hasta que diga algo|Escribe: sigue con el paso tres",
    "fr": "Ouvre YouTube|Monte le son|Continue la vidéo|Remets la chanson au début|Renomme le fichier en rapport|Enregistre ça sous facture.pdf|Enregistre ça comme brouillon|Enregistre ça sous Projets|Recommence la partie|Supprime la troisième ligne|Quelle heure est-il ?|Rappelle-moi le thé dans 10 minutes|Mets un minuteur de 10 secondes|Passe la pub|Saute l'intro|Chanson suivante|Mets la vidéo en pause|Arrête la musique|"
          "Écris à Anne que j'ai terminé|Note du lait et des œufs|Note ça dans mes notes|Où est mon téléphone ?|Où as-tu enregistré le fichier ?|Ne continue pas|Attends|Attends un moment|Quand je dis bonne nuit, ferme tout|Préviens-moi quand ça dit Prêt|Demande-moi quelque chose|Répète|Oublie ça|Stop|Quelles sont les étapes pour faire du pain ?|Enlève l'arrière-plan|"
          "Déplace la fenêtre à gauche|Dis-moi les étapes|Essaie d'ouvrir le document|Commence le rapport|Tu disais quoi ?|Attends que la fenêtre se ferme|Enregistre ça sous|S'il pleut, allume la lumière|Attends que ça dise quelque chose|Écris : continue à l'étape trois",
    "pt": "Abre o YouTube|Aumenta o volume|Continua o vídeo|Põe a música do início|Renomeia o arquivo para relatório|Salva como fatura.pdf|Guarda isso como cópia|Apaga a terceira linha|Que horas são?|Lembra-me do chá daqui a 10 minutos|Põe um temporizador de 10 segundos|Pula o anúncio|Salta a introdução|Próxima música|Pausa o vídeo|Para a música|"
          "Escreve à Ana que já terminei|Anota leite e ovos|Anota isso nas minhas notas|Onde está o meu telemóvel?|Onde você salvou o arquivo?|Não continues|Espera|Espera um momento|Quando eu disser boa noite, fecha tudo|Me avisa quando disser Pronto|Pergunta-me uma coisa|Repete isso|Esquece isso|Para|Quais são os passos para fazer pão?|Tira o fundo|"
          "Move a janela para a esquerda|Me diz os passos|Tenta abrir o documento|Começa o relatório|O que ias dizer?|Espera até a janela fechar|Salva como|Se chover, acende a luz|Espera até dizer alguma coisa que eu goste|Escreve: continua do passo três",
    "it": "Apri YouTube|Alza il volume|Continua il video|Metti la canzone dall'inizio|Rinomina il file in relazione|Salvalo come fattura.pdf|Salvalo come copia|Cancella la terza riga|Che ore sono?|Ricordami il tè tra 10 minuti|Metti un timer di 10 secondi|Salta la pubblicità|Salta l'intro|Prossima canzone|Metti in pausa il video|Ferma la musica|"
          "Scrivi ad Anna che ho finito|Annota latte e uova|Annota questo nelle mie note|Dov'è il mio telefono?|Dove hai salvato il file?|Non continuare|Aspetta|Aspetta un momento|Quando dico buonanotte, chiudi tutto|Avvisami quando dice Pronto|Chiedimi qualcosa|Ripetilo|Lascia stare|Basta|Quali sono i passi per fare il pane?|Togli lo sfondo|"
          "Sposta la finestra a sinistra|Dimmi i passaggi|Prova ad aprire il documento|Inizia la relazione|Cosa stavi dicendo?|Aspetta che la finestra si chiuda|Salvalo come|Se piove, accendi la luce|Aspetta che dica qualcosa|Scrivi: continua dal passo tre",
}


def understood(english):
    """Which of the English parsers takes it."""
    said, run = " ".join(words.clean(english)), course.new("Fokus", ["open OBS", "start the recording", "open Twitch", "mute Discord"])
    course.mark(run, 0, "done"); course.stop(run, 1, "failed", "it did not load")
    if english.startswith("pause"):
        return course.quick(said, run, True)
    if english.startswith("let me teach"):
        got = tutor.start(said, english)
        return got is not None and (got["name"] == "Früh Énergie" if "called" in english else got["name"] == "")
    if english.startswith(("done", "ignore", "just note", "save it")):
        lesson = tutor.Lesson(); lesson.begin(); lesson.note("open OBS")
        got = lesson.take(said, english)
        return got and got["act"] == ("only" if "note" in english else "undo" if "ignore" in english else "done") and got.get("name", "Früh Énergie") == "Früh Énergie" and english.endswith(got.get("what", ""))
    if english.startswith(("what are", "move", "remove", "rename")):
        got = amend.quick(said, NAMES, english)
        return got and got["act"] == dict(what="tell").get(english.split()[0], english.split()[0]) and got.get("new", "Größte Ruhe") == "Größte Ruhe"
    if english.startswith(("wait", "if", "ask me")):
        return cues.parse(english)
    return course.quick(said, run)


for n, code in enumerate(KEYS):
    tongue.use(code)
    said, wrong, lost, stops = 0, [], [], []
    for want, ways in SAID.items():
        want = want.replace("@", STEP[n])
        for x in ways[n].split("|"):
            if x.endswith("#"):                 # said in another order or another spelling: these may be left to the model, but never be taken for something else
                if (got := abroad.english(x[:-1], code, NAMES)) not in (None, want): wrong.append(f"{x!r}: {got!r}")
                continue
            x, said = x.replace("@", STEP[n]), said + 1
            got = abroad.english(x, code, NAMES)
            if got != want: wrong.append(f"{x!r}: {got!r}")
            elif not understood(got): lost.append(f"{got!r}")
            if tongue.stops(x): stops.append(x)
    for x, want in IF[code].items():
        got = abroad.english(x, code)
        said += 1
        if got != want: wrong.append(f"{x!r}: {got!r}")
        elif not understood(got): lost.append(f"{got!r}")
    ok(f"{code}: {said} sentences are the right English", said >= 40 and not wrong, "; ".join(wrong))
    ok(f"{code}: the English parsers understand it", not lost, "; ".join(dict.fromkeys(lost)))
    ok(f"{code}: none of them is a stop", not stops, "; ".join(stops))
    loud = [x for ways in SAID.values() for x in ways[n].split("|") if "#" not in x and "@" not in x and len(x) > 6 and "Routine" not in x and (abroad.english(x.upper().replace("SS", "ss"), code, NAMES) is None)]
    ok(f"{code}: in capitals as well", len(loud) <= 1, "; ".join(loud))
    some = ORDINARY[code].split("|")
    took = [f"{x!r}: {got!r}" for x in some if (got := abroad.english(x, code, NAMES))]
    ok(f"{code}: {len(some)} ordinary requests stay what they are", len(some) >= 40 and not took, "; ".join(took))
    others = [f"{c} {x!r}" for m, c in enumerate(KEYS) if c != code for want, ways in SAID.items() for x in ways[m].split("|") if (got := abroad.english(x.rstrip("#").replace("@", STEP[m]), code, NAMES)) and got != want.replace("@", STEP[m])]
    ok(f"{code}: a sentence of another language is never taken for something else", not others, "; ".join(others))
    long = max(((lambda t: (abroad.english(x, code, NAMES), time.perf_counter() - t)[1])(time.perf_counter()), x[:30]) for x in ("mach mit " + "schritt " * 110, "wo bist du bei " + "a " * 480, "si dice " + "x, " * 300, "x" * 999, "note le " + "si " * 300))
    ok(f"{code}: a long sentence takes no time", long[0] < .3, f"{long[0]:.3f} s, {long[1]}")

tongue.use("de")
e = abroad.english
ok("a routine without that word and without the names is not certain", e("Mach mit Fokus weiter", "de") is None and e("Mach mit der Routine Fokus weiter", "de") == "go on with the Fokus routine")
ok("a routine that there is not", e("Mach mit der Routine Garten weiter", "de", NAMES) is None and e("Entferne Schritt 2 aus der Liste", "de", NAMES) is None)
ok("the word in front or behind", e("Pausiere die Fokus-Routine", "de", NAMES) == "pause the Fokus routine")
ok("he leaves out an accent of the name", e("Quita el paso 2 de Cafe Manana", "es", NAMES) == "remove step 2 from the Café Mañana routine")
ok("two routines differ by an accent", e("Quita el paso 2 de Café", "es", ("Café", "Cafe")) == "remove step 2 from the Café routine")
ok("without accents it could be either", e("Quita el paso 2 de Cafe Manana", "es", ("Café Manana", "Cafe Mañana")) is None)
ok("Notepad is not Notepad++", e("Lösch Schritt zwei aus Notepad", "de", ("Notepad++",)) is None and e("Lösch Schritt zwei aus Notepad++", "de", ("Notepad++", "Notepad")) == "remove step 2 from the Notepad++ routine")
ok("a blank of a routine", e("Warte, bis da {who} steht", "de") == 'wait until it says "{who}"')
ok("signs in a name stay", e("Benenne Fokus in C++ Zeit um", "de", NAMES) == "rename the Fokus routine to C++ Zeit")
ok("please is not part of the new name", all(e(text, code, NAMES) == "rename the Fokus routine to Nova" for code, text in (("it", "Rinomina Fokus in Nova per favore"), ("fr", "Renomme Fokus en Nova s'il te plaît"), ("pt", "Renomeia Fokus para Nova por favor"))))
ok("thanks stays inside quotes", e("Renomme Fokus en « Non merci »", "fr", NAMES) == "rename the Fokus routine to Non merci")
ok("what is asked for behind a text in quotes only", e('Wenn da "Wenn, dann, sonst" steht, öffne OBS', "de") == 'if it says "Wenn, dann, sonst", öffne OBS')
ok("two texts, or no end of it", e("Warte, bis da Bereit oder Fertig steht", "de") is None and e("Espera hasta que diga Listo y luego abre OBS", "es") is None)
ok("no language, English, and nothing", e("go on", "en") is None and e("weiter", "xx") is None and e("", "de") is None and e(None, "de") is None and e("...", "de") is None and e("a" * 2000, "de") is None)
ok("numbers that are none", e("Warte 0 Sekunden", "de") is None and e("Mach mit Schritt blau weiter", "de") is None and e("Warte 2,5 Sekunden", "de") is None)

print(f"{count[0]}/{count[1]}")
sys.exit(count[0] != count[1])
