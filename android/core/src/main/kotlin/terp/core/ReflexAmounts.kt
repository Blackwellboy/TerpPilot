package terp.core

/** Only translate complete quantities. Keep free text out of the English parser. */
internal object ReflexAmounts {
    private val decimal = Regex("""-?\d{1,15}(?:[.,]\d{1,10})?""")
    private val leadingComma = Regex("""-?,\d{1,10}""")
    // The same separator could mean either a decimal or a group of thousands.
    private val grouped = Regex("""-?[1-9]\d{0,2}[.,]\d{3}""")
    private val leadingPoint = Regex("""(?<![\p{L}\d.,])\.(?=\d)""")
    private val relative = Regex("^(?:sube|suba|baja|baje|monte|baisse|aumenta|abaixa|diminui|alza|abbassa) ")
    // After a relative verb, "en" and "em" can specify the size of the
    // change. Absolute settings like "coloque o volume em 20%" still work.
    private val destination = Regex(" (?:al|a|à|sur|no|para|pra) $")
    private val numericMinus = Regex("""−(?=[\d.,])""")
    private val digital = Regex("""(\d{1,2}) ?[:h] ?(\d{2})""")

    private class Language(
        val numbers: Map<String, Int>,
        question: String, signs: String, volume: String,
        timer: String, units: String, half: String,
        alarm: String, hour: String, morning: String, afternoon: String
    ) {
        val question = Regex("^(?:$question) ")
        val operator = Regex(""" (?:$signs|x) | ?(?:[+*/×÷−]|-(?!\p{L})) ?""")
        val volume = Regex(volume)
        val timer = Regex("^(?:$timer) ")
        val unit = Regex(" (?:$units)$")
        val half = Regex(half)
        val alarm = Regex("^(?:$alarm) ")
        val hour = Regex(" (?:$hour)$")
        val morning = Regex(" (?:$morning|am)$")
        val afternoon = Regex(" (?:$afternoon|pm)$")

        fun number(s: String): String? = numbers[s]?.toString()
            ?: s.takeIf { decimal.matches(it) && !grouped.matches(it) }?.replace(',', '.')

        fun sumNumber(s: String): String? = number(s)
            ?: s.takeIf { leadingComma.matches(it) }?.replace(',', '.')

        fun sum(text: String): String? {
            if (text.length > 160) return null
            val s = text.replace(numericMinus, "-").replaceFirst(question, "").replace(leadingPoint, "0.")
            if (s.isEmpty()) return null
            val match = operator.find(s, 1) ?: return null
            val a = sumNumber(s.take(match.range.first)) ?: return null
            val b = sumNumber(s.drop(match.range.last + 1)) ?: return null
            val sign = when (val name = match.value.trim()) {
                "plus", "más", "mas", "mais", "più" -> "+"
                "minus", "menos", "moins", "meno" -> "-"
                "mal", "por", "fois", "vezes", "per" -> "*"
                "geteilt durch", "durch", "entre", "dividido por", "dividido entre", "divisé par", "diviso", "diviso per" -> "/"
                else -> name
            }
            return sumAnswer("$a $sign $b")?.replace("About ", "≈ ")
        }

        fun duration(s: String): String? {
            if (half.matches(s)) return "30 minutes"
            val match = unit.find(s) ?: return null
            val count = number(s.take(match.range.first)) ?: return null
            val scale = when {
                match.groupValues[1].isNotEmpty() -> "seconds"
                match.groupValues[2].isNotEmpty() -> "minutes"
                else -> "hours"
            }
            return "$count $scale"
        }

        fun clock(s: String): String? {
            val period = when {
                morning.containsMatchIn(s) -> " am"
                afternoon.containsMatchIn(s) -> " pm"
                else -> ""
            }
            val time = when (period) {
                " am" -> s.replace(morning, "")
                " pm" -> s.replace(afternoon, "")
                else -> s
            }.replace(hour, "")
            val digits = digital.matchEntire(time)
            val value = if (digits != null) digits.groupValues[1] + ":" + digits.groupValues[2]
                else number(time) ?: return null
            // Noon and midnight need an explicit clock time or an unambiguous am/pm.
            if (period.isNotEmpty() && value.substringBefore(':').toIntOrNull() == 12 &&
                !s.endsWith(period)) return null
            return value + period
        }

        fun read(s: String): Move? {
            volume.matchEntire(s)?.let {
                val raw = it.groupValues[1]
                val prefix = s.take(it.groups[1]!!.range.first)
                if (relative.containsMatchIn(s) && !destination.containsMatchIn(prefix)) return null
                if (raw.startsWith("-")) return null
                val level = number(raw)?.toIntOrNull()?.takeIf { n -> n in 0..100 } ?: return null
                return Move.Do(listOf(Step("do" to "phone", "act" to "volume", "to" to level)))
            }
            timer.find(s)?.let {
                val value = duration(s.drop(it.value.length)) ?: return null
                val step = ReflexTimes.read("timer for $value") ?: return null
                return Move.Do(listOf(step))
            }
            alarm.find(s)?.let {
                val value = clock(s.drop(it.value.length)) ?: return null
                val step = ReflexTimes.read("alarm at $value") ?: return null
                return Move.Do(listOf(step))
            }
            return sum(s)?.let { Move.Tell(it) }
        }
    }

    private val languages = listOf(
        Language(
            ReflexNumbers.german,
            question = "wie viel (?:ist|sind|ergibt)|wieviel ist|was (?:ist|ergibt|macht)|berechne|rechne",
            signs = "plus|minus|mal|geteilt durch|durch",
            volume = "(?:(?:stell|stelle|setz|setze|mach|dreh) )?(?:die )?lautstärke (?:auf )?(.+?)(?: ?%| prozent)?(?: stellen)?",
            timer = "(?:(?:stell|stelle|starte|mach) (?:mir )?)?(?:einen )?timer(?: auf| für| von)?",
            units = "(sekunden?)|(minuten?|min)|stunden?", half = "eine halbe stunde|einer halben stunde",
            alarm = "(?:(?:stell|stelle|setz|mach) (?:mir )?)?(?:(?:einen|den) )?wecker(?: auf| für| um)?|wecke? mich um",
            hour = "uhr", morning = "morgens|am morgen|vormittags", afternoon = "nachmittags|am nachmittag|abends|am abend"
        ),
        Language(
            ReflexNumbers.spanish,
            question = "¿?cu[áa]nto (?:es|son|da)|calcula",
            signs = "más|mas|menos|por|dividido por|dividido entre|entre",
            volume = "(?:(?:pon|ponga|sube|suba|baja|baje|poner|ajusta) )?(?:el )?volumen (?:al |a |en )?(.+?)(?: ?%| por ciento)?",
            timer = "(?:(?:pon|ponga|ponme|poner|crea|inicia) )?(?:un |el )?(?:temporizador|timer)(?: de| para| a| en)?",
            units = "(segundos?)|(minutos?|min)|horas?", half = "media hora",
            alarm = "(?:(?:pon|ponga|ponme|poner|crea|programa) )?(?:una |la )?alarma(?: a| para)?(?: las?)?|despiértame a las?",
            hour = "horas?", morning = "de la mañana|de la madrugada", afternoon = "de la tarde"
        ),
        Language(
            ReflexNumbers.french,
            question = "combien (?:font|fait|vaut|ça fait)|ça fait combien|calcule",
            signs = "plus|moins|fois|divisé par",
            volume = "(?:(?:mets|mettez|règle|réglez|monte|baisse) )?(?:le )?(?:volume|son) (?:à |sur )?(.+?)(?: ?%| pour cent)?",
            timer = "(?:(?:mets|mettez|lance|lancez|règle|réglez|crée) )?(?:un |une |le )?(?:minuteur|minuterie|timer)(?: de| à| sur| pour)?",
            units = "(secondes?)|(minutes?|min)|heures?", half = "(?:d')?une demi-heure",
            alarm = "(?:(?:mets|mettez|règle|réglez|programme) )?(?:une alarme|l'alarme|alarme|un réveil|le réveil|réveil)(?: à| pour)?|réveillez?-moi à",
            hour = "heures?", morning = "du matin|le matin", afternoon = "de l'après-midi|l'après-midi|du soir|le soir"
        ),
        Language(
            ReflexNumbers.portuguese,
            question = "quanto (?:é|são|dá)|calcula|calcule",
            signs = "mais|menos|vezes|dividido por",
            volume = "(?:(?:coloca|coloque|põe|bota|deixa|aumenta|abaixa|diminui|ajuste) )?(?:o )?volume (?:em |no |para |pra |a )?(.+?)(?: ?%| por cento)?",
            timer = "(?:(?:coloca|coloque|põe|bota|cria|inicia|inicie) )?(?:um )?(?:temporizador|timer)(?: de| para)?",
            units = "(segundos?)|(minutos?|min)|horas?", half = "meia hora",
            alarm = "(?:(?:coloca|coloque|põe|bota|cria|programa) )?(?:um |o )?(?:alarme|despertador)(?: para| pra)?(?: às?| as?)?|(?:me acorda|me acorde|acorda-me) às?",
            hour = "horas?", morning = "da manhã|de manhã", afternoon = "da tarde|à tarde"
        ),
        Language(
            ReflexNumbers.italian,
            question = "quanto (?:fa|fanno|è)|calcola",
            signs = "più|meno|per|diviso per|diviso",
            volume = "(?:(?:metti|imposta|alza|abbassa|porta) )?(?:il )?volume (?:a |al )?(.+?)(?: ?%| per cento)?",
            timer = "(?:(?:metti|imposta|avvia|crea) )?(?:un )?timer(?: di| da| per)?",
            units = "(second[oi])|(minut[oi]|min)|or[ae]", half = "mezz'?ora",
            alarm = "(?:(?:metti|imposta|crea|punta) )?(?:una |la |un )?(?:sveglia|allarme)(?: alle| per le)?|svegliami alle",
            hour = "ore", morning = "di mattina|del mattino|della mattina", afternoon = "di pomeriggio|del pomeriggio|di sera|della sera"
        )
    )

    fun read(s: String): Move? = languages.firstNotNullOfOrNull { it.read(s) }
}
