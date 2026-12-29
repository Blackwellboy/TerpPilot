package terp.core

import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.junit.runners.Parameterized

@RunWith(Parameterized::class)
class ReflexLanguagesTest(private val phrase: String, private val expected: Any?) {
    private object Time

    @Test fun `a short command must account for the whole request`() {
        val result = Reflexes.read(phrase, null, apps)
        if (expected == Time) {
            assertTrue(phrase, result is Move.Tell && Regex("""(?:[01]\d|2[0-3]):[0-5]\d""").matches(result.words))
        } else {
            assertEquals(phrase, expected, result)
        }
        if (result is Move.Do && result.steps.first().act == "open") {
            assertEquals(phrase, null, Reflexes.read(phrase, null, emptyList()))
        }
    }

    companion object {
        private val apps = listOf("Maps", "YouTube", "Notes", "Notes", "Maps und Mail", "Maps y Mail",
            "Maps et Mail", "Maps e Mail", "Cinéma", "Größe", "Diseño", "Estação", "Età", "Señal", "Señal",
            "Cinéma et Musée", "Größe nicht", "Diseño y Señal", "Estação não", "Età non").mapIndexed { i, name -> AppInfo(name, "example.app$i") }

        @JvmStatic @Parameterized.Parameters(name = "{index} {0}")
        fun sentences(): List<Array<Any?>> = buildList {
            fun expect(move: Any?, vararg phrases: String) {
                for (phrase in phrases) add(arrayOf(phrase, move))
            }
            fun move(act: String, vararg fields: Pair<String, Any?>) = Move.Do(listOf(Step("do" to act, *fields)))
            fun scroll(way: String) = move("scroll", "way" to way)
            fun phone(name: String) = move("phone", "act" to name)
            fun timer(seconds: Int) = move("timer", "seconds" to seconds, "for" to "")
            fun alarm(time: String) = move("alarm", "time" to time, "for" to "")

            expect(Time, "Quelle heure est-il, s’il vous plait ?", "S'il te plait, quelle heure est-il ?", "S'il vous plaît, quelle heure est-il ?")
            expect(null, "Quelle heure est-il, s'il te plait, et ouvre Maps")
            expect(Time, "Wie spät ist es?", "¿Qué hora es?", "Quelle heure est-il ?", "Que horas são?", "Che ore sono?")
            expect(Move.Tell("42"), "¿Cuánto es dieciseis más veintiseis?", "veintidos más veinte",
                "veintitres más diecinueve", "veintidós más veinte")
            expect(timer(1260), "Temporizador de veintiun minutos", "Temporizador de veintiún minutos")
            expect(null, "veintidos más veinte y abre Maps")
            expect(Move.Tell("25"), "Was ist einhundert geteilt durch vier?", "Was ist hundert geteilt durch vier?")
            expect(Move.Tell("5"), "einhundert minus fünfundneunzig")
            expect(Move.Tell("42"), "Was ist vierzig plus zwei?", "¿Cuánto es seis por siete?", "Combien font quarante-deux fois un ?",
                "Quanto é oitenta e quatro dividido por dois?", "Quanto fa cinquanta meno otto?", "dreiundvierzig minus eins",
                "veintidós más veinte", "quatre-vingt-quatre divisé par deux", "seis vezes sete", "ventuno più ventuno")
            expect(Move.Tell("2.5"), "Wie viel ist 5 geteilt durch 2?", "diez entre cuatro", "calcule 2,2 + 0,3",
                "quanto dá 5 dividido por 2", "calcola dieci diviso quattro")
            expect(Move.Tell("1"), "¿Cuánto es .25 por 4?", "Quanto fa .5 più .5?", "Was ist .75 plus .25?")
            expect(Move.Tell("2"), "calcule -.5 × -4", "Wie viel ist 1 durch .5?")
            expect(null, "Was ist 1..5 plus 1?", "calcule 1.000 plus .5", "¿Cuánto es . por 4?")
            expect(Move.Tell("82"), "combien font quatre-vingt-une plus une?", "quatre-vingt-un plus un", "huitante et une plus une")
            expect(Move.Tell("3"), "calcule zero plus trois", "zéro plus trois")
            expect(null, "quatre-vingt-une plus", "quatre-vingt-une plus deux plus un")
            expect(Move.Tell("25"), "quanto dá vinte e tres mais dois?", "vinte e três mais dois")
            expect(Move.Tell("9"), "tres vezes tres", "três vezes três")
            expect(Move.Tell("90"), "noventa e tres menos tres")
            expect(null, "vinte e mais tres", "tres vezes tres mais um")
            expect(Move.Tell("5"), "¿Cuanto es dos mas tres?", "dos más tres", "¿Cuánto es 2 mas 3?")
            expect(Move.Tell("10"), "calcula seis mas cuatro")
            expect(null, "dos mas", "mas tres", "dos mas tres y llama a Eva", "dos mas tres mas cuatro")
            expect(Move.Tell("-3"), "Was ist −5 plus 2?", "calcule 2 plus −5", "¿Cuánto es −1,5 por 2?")
            expect(Move.Tell("4"), "Quanto fa −2 per −2?", "calcule 2 − −2")
            expect(Move.Tell("2"), "calcule −.5 × −4", "calcule −,5 × −4")
            expect(Move.Tell("3"), "Was ist fünf−zwei?", "¿Cuánto es 5−2?")
            expect(null, "calcule −−5 plus 2", "Was ist − 5 plus 2?", "calcule −1.000 plus 2")
            expect(Move.Tell("≈ 0.33333333"), "eins durch drei", "uno entre tres", "un divisé par trois", "um dividido por três", "uno diviso tre")
            expect(Move.Tell("1"), ",5 + ,5", ",5+,5", "Was ist ,5 plus ,5?", "¿Cuánto es -,5 más 1,5?")
            expect(Move.Tell("0.5"), "-,5 + 1", "Quanto fa -,5 più 1?", ",125 + ,375")
            expect(Move.Tell("0.75"), "calcule ,5 + ,25")
            expect(Move.Tell("1.5"), "1 - -,5", "Quanto dá -,5 mais 2?", "eins plus ,5")
            expect(null, "1,000 + ,5", ",5 + 1,000", "-1,000 + ,5", "1.000 + ,5", "1,000,000 + ,5",
                "Lautstärke auf ,5", "Volume à ,5", "Volumen al ,5%", "Wecker um ,5 Uhr", "Alarma a las ,5",
                "Timer für ,5 Minuten", "Minuteur de ,5 minutes",
                ", + 1", "-, + 1", ",,5 + 1", ",5,5 + 1", ",5 / ,0", "what is ,5 + ,5")
            expect(move("open", "app" to "Cinéma"), "Ouvre Cinéma", "Ouvre Cine\u0301ma", "Ouvre l’appli Cinéma")
            expect(move("open", "app" to "Größe"), "Öffne Größe", "Mach Größe auf")
            expect(move("open", "app" to "Diseño"), "Abre Diseño", "Abre Disen\u0303o")
            expect(move("open", "app" to "Estação"), "Abra Estação")
            expect(move("open", "app" to "Età"), "Apri Età")
            expect(null, "Abre Señal", "Ouvre Cinéma et Musée", "Öffne Größe nicht", "Abre Diseño y Señal",
                "Abra Estação não", "Apri Età non")
            expect(move("open", "app" to "Maps"), "Öffne Maps", "Abre Maps", "Ouvre Maps", "Abra Maps", "Apri Maps")
            expect(move("open", "app" to "YouTube"), "Mach You Tube auf", "abre la aplicación YouTube", "ouvre l’appli YouTube",
                "abra o aplicativo YouTube", "apri l'app YouTube")
            expect(move("key", "keys" to "back"), "Bitte geh zurück", "Atrás", "Retour", "Volte", "Torna indietro")
            expect(move("key", "keys" to "home"), "Gehe zum Startbildschirm", "Zur Startseite", "Ve a la pantalla de inicio", "Va à l'accueil",
                "Volte para a tela inicial", "Vai alla schermata iniziale")
            expect(scroll("down"), "Scrolle nach unten", "Desplázate hacia abajo", "Fais défiler vers le bas", "Role para baixo", "Scorri giù")
            expect(scroll("up"), "Scroll hoch", "Sube un poco", "Remonte", "Rola pra cima", "Scorri verso l’alto")
            expect(scroll("left"), "Scrolle nach links", "Desplázate a la izquierda", "Défile à gauche", "Deslize para a esquerda", "Scorri a sinistra")
            expect(null, "tres × 2。", "tres × 2！", "tres × 2؟", "tres × 2।", "2 + tres？")
            expect(Move.Tell("6"), "tres × 2 por favor！")
            expect(Move.Tell("5"), "tres + 2 por favor。", "tres + 2 por favor？")
            expect(Move.Stop, "Arrête！", "Fermati！")
            expect(scroll("right"), "Nach rechts scrollen", "Desplázate hacia la derecha", "Défile à droite", "Role pra direita", "Scorri a destra")
            expect(Move.Tell("30"), "veintiuna más nueve", "veintiuno más nueve", "treinta y una menos uno")
            expect(Move.Tell("100"), "noventa y una más nueve", "sesenta y una más treinta y nueve")
            expect(null, "veintiuna más", "cuarenta y una más uno y dos")
            expect(scroll("top"), "Ganz nach oben", "Sube hasta arriba", "Tout en haut", "Vai pro topo", "Scorri in cima")
            expect(scroll("bottom"), "Geh ans Ende", "Ve al final", "Va à la fin", "Desça até o fim", "Vai in fondo")
            expect(phone("louder"), "Mach es lauter", "Sube el volumen", "Monte le son", "Aumente o volume", "Alza il volume")
            expect(phone("quieter"), "Leiser", "Baja el volumen", "Baisse le volume", "Diminua o volume", "Abbassa il volume")
            expect(phone("mute"), "Stummschalten", "Silencia el sonido", "Coupe le son", "Sem som", "Metti muto")
            expect(phone("unmute"), "Ton wieder an", "Activa el sonido", "Remets le son", "Ative o som", "Riattiva l'audio")
            expect(move("phone", "act" to "volume", "to" to 35), "Stell die Lautstärke auf fünfunddreißig Prozent",
                "Pon el volumen al treinta y cinco por ciento", "Mets le volume à trente-cinq pour cent", "Coloque o volume em trinta e cinco por cento",
                "Imposta il volume al trentacinque per cento", "volume a 35%", "volume à 35 %", "volumen 35")
            expect(timer(300), "Stelle mir einen Timer für fünf Minuten", "Pon un temporizador de cinco minutos",
                "Mets un minuteur de cinq minutes", "Coloque um temporizador de cinco minutos", "Imposta un timer di cinque minuti")
            expect(timer(30), "Timer auf dreißig Sekunden", "Temporizador de treinta segundos", "Minuteur de trente secondes",
                "Timer de trinta segundos", "Timer da trenta secondi")
            expect(timer(1800), "Timer für eine halbe Stunde", "Temporizador de media hora", "Minuteur d'une demi-heure",
                "Temporizador de meia hora", "Timer di mezz'ora")
            expect(timer(7200), "Timer für zwei Stunden", "Temporizador de dos horas", "Minuteur de deux heures", "Timer de duas horas", "Timer per due ore")
            expect(alarm("07:30"), "Stell einen Wecker auf 07:30 Uhr", "Pon una alarma a las 7:30", "Mets un réveil à 7h30",
                "Coloque um alarme para as 07:30", "Imposta una sveglia alle 7:30")
            expect(alarm("07:00"), "Weck mich um sieben Uhr morgens", "Despiértame a las siete de la mañana", "Réveille-moi à sept heures du matin",
                "Me acorde às sete da manhã", "Svegliami alle sette di mattina")
            expect(phone("battery"), "Wie hoch ist der Akkustand?", "¿Cuánta batería me queda?", "Niveau de batterie", "Quanta bateria resta?", "Quanta batteria rimane?")
            expect(Move.Stop, "¡Basta!", "¡Páralo!", "¡Para, por favor!", "¡Detente!")
            expect(Move.Stop, "Por favor, ¡Basta!", "¡Basta! Por favor.", "Por favor, ¡detente!")
            expect(null, "Por favor, ¡no pares!", "Por favor, ¡Basta y abre Maps!")
            expect(null, "¡No pares!", "¡Basta y abre Maps!", "¡Basta! Luego sigue", "¡¡Basta!", "«¡Basta!»")
            expect(Move.Stop, "Stopp!", "Hör auf", "Detente", "Para", "Arrête tout", "Pare", "Cancele", "Fermati", "Basta")

            // 1990 French hyphenated compound numerals in spoken arithmetic.
            expect(Move.Tell("42"), "Combien font vingt-et-un plus vingt-et-un ?", "vingt et un plus vingt et un",
                "vingt-et-une plus vingt-et-une", "trente-et-un plus onze", "quarante-et-un plus un",
                "cinquante-et-un moins neuf", "soixante-et-un moins dix-neuf", "calcule vingt-et-un fois deux")
            expect(Move.Tell("50"), "soixante-et-onze moins vingt-et-un", "septante-et-un - vingt-et-un",
                "huitante-et-un - trente-et-un", "nonante-et-un - quarante-et-un")
            expect(null,
                "vingt-et-un", "soixante-et-onze", "vingt deux plus un", "vingt--et-un plus un",
                "vingt-et-deux plus un", "quatre-vingt-et-un plus un", "quatre-vingt-et-onze plus un",
                "vingt-et-un plus un plus un"
            )

            expect(move("phone", "act" to "volume", "to" to 10), "Sube el volumen al 10%", "Baisse le son à 10%",
                "Aumenta o volume para 10%", "Alza il volume al 10%")
            expect(timer(1000), "Timer für 1000 Sekunden")
            expect(alarm("12:00"), "Réveil à 12h00")
            expect(null,
                "Timer für 1.000 Sekunden", "Timer de 1,000 segundos", "1,000 + 2", "Réveil à 12h00 du soir",
                "Despiértame a las doce de la mañana", "Svegliami alle dodici di sera", "Wecker um zwölf Uhr abends",
                "Sube el volumen 10%", "Baisse le son 10%", "Aumenta o volume 10%", "Alza il volume 10%",
                "Wie spät ist es in Rom morgen?", "¿Qué hora es en París mañana?", "Quelle heure est-il à Rome demain ?", "Que horas são em Lisboa amanhã?", "Che ore sono a Roma domani?",
                "drei mal zwei plus eins", "uno más dos más tres", "un divisé par zéro", "dois mais três depois", "due più",
                "Öffne Notes", "Abre Notes", "Ouvre Notes", "Abra Notes", "Apri Notes",
                "Öffne Maps und Mail", "Abre Maps y Mail", "Ouvre Maps et Mail", "Abra Maps e Mail", "Apri Maps e Mail",
                "Öffne Maps nicht", "No abras Maps", "N'ouvre pas Maps", "Não abra Maps", "Non aprire Maps",
                "Nicht zurück", "No vuelvas atrás", "Pas de retour", "Não volte", "Non tornare indietro",
                "Geh zum Startbildschirm wenn möglich", "Ve a la pantalla de inicio si puedes", "Accueil ou retour", "Tela inicial ou voltar", "Home o indietro",
                "Nicht nach oben", "No bajes", "Ne descends pas", "Não role para baixo", "Non scorrere giù",
                "Lautstärke auf 101 Prozent", "Volumen al -1%", "Volume à 100,1", "Volume em 101", "Volume al 101%",
                "Timer für 25 Stunden", "Temporizador de cero segundos", "Minuteur de -1 minute", "Timer de 1 minuto e pare", "Timer per due minuti domani",
                "Wecker um sieben", "Alarma a las siete", "Réveil à sept heures", "Alarme às sete", "Sveglia alle sette",
                "Wecker um 24:01", "Alarma a las 08:60", "Réveil à 26h00", "Alarme às 07:66", "Sveglia alle 99:99",
                "Wecker um 07:00 morgen", "Alarma a las 07:00 mañana", "Réveil à 07:00 demain", "Alarme às 07:00 amanhã", "Sveglia alle 07:00 domani",
                "Akkustand morgen", "Batería mañana", "Batterie faible", "Bateria amanhã", "Batteria domani",
                "Stoppuhr", "Para mañana", "Arrête la musique", "Não pare", "Fermati se puoi",
                "„Stopp“", "\"Detente\"", "«Arrête»", "'Pare'", "\"Fermati\""
            )
        }
    }
}
