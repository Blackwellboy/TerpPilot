package terp.core

import java.text.Normalizer
import java.time.LocalTime

/** Whole commands from src/languages.toml and the individual language files. */
internal object ReflexLanguages {
    private val please = Regex("^(?:bitte|por favor|s'il (?:te|vous) pla[îi]t|per favore),? |,? (?:bitte|por favor|s'il (?:te|vous) pla[îi]t|per favore)$")
    private val time = Regex(
        "wie (?:spät|spaet) ist es|wie viel uhr ist es|wieviel uhr ist es|sag mir die uhrzeit|" +
            "¿?qu[ée] hora es(?: ahora)?|¿?qu[ée] horas son|dime la hora|" +
            "quelle heure est-il|quelle heure est il|il est quelle heure|donne-moi l'heure|" +
            "que horas são(?: agora)?|que horas sao|que hora é|" +
            "che (?:ora è|ore sono)(?: adesso)?|dimmi l'ora"
    )
    private val timeIn = Regex("(?:${time.pattern}) (?:in|en|à|em|a) (.+)")
    // These commands have always given just the time to the planner.
    private fun now(): Move.Tell {
        val time = Line.Time(LocalTime.now())
        return Move.Tell(Line(Line.Key.TIME_IS, time), time.toString())
    }
    private val stop = Regex(
        "stopp|halt(?: an)?|hör auf|aufhören|abbrechen|brich (?:das )?ab|lass (?:das|es)|vergiss es|stopp (?:das|alles|sofort)|" +
            "para|páralo|para todo|detente|detén(?: todo)?|alto|basta|cancela|cancélalo|cancela todo|cancelar|olvídalo|déjalo|parar|" +
            "arrête(?: ça| tout|-toi)?|arrêtez|annule(?: ça| tout)?|laisse tomber|oublie(?: ça)?|ça suffit|halte|" +
            "pare|(?:para|pare|cancela) tudo|para com isso|cancele|chega|esquece|esqueça|deixa (?:pra|para) lá|" +
            "ferma(?: tutto)?|fermati|fermo|basta così|annulla(?: tutto)?|lascia (?:perdere|stare)|smettila|smetti"
    )

    private fun command(act: String, field: String, value: String) = Move.Do(listOf(Step("do" to act, field to value)))
    private fun key(name: String) = command("key", "keys", name)
    private fun scroll(way: String) = command("scroll", "way", way)
    private fun phone(act: String) = command("phone", "act", act)

    private val fixed = listOf(
        key("back") to listOf(
            "(?:gehe? )?(?:eine seite )?zur(?:ü|ue|u)ck|zurückgehen",
            "(?:(?:ve|vuelve|volver|regresa|ir) (?:hacia )?)?atr[áa]s|vuelve|regresa|página anterior",
            "retour|(?:reviens|retourne|va|revenir) en arrière|page précédente|reviens",
            "(?:volta|volte|voltar)(?: uma página| para trás| pra trás| atrás)?",
            "(?:(?:torna|vai|tornare) )?indietro|pagina precedente"
        ),
        key("home") to listOf(
            "(?:(?:(?:gehe?|zurück) )?zum )?(?:startbildschirm|homescreen)|(?:(?:gehe?|zurück) )?zur startseite",
            "(?:(?:ve|vuelve|regresa) a la )?pantalla (?:de inicio|principal)|(?:ve|vuelve|regresa) al inicio",
            "(?:(?:va|reviens|retourne|retour) à l')?écran d'accueil|(?:va|reviens|retourne|retour) à l'accueil|accueil",
            "(?:(?:vá|vai|volta|volte) (?:para a|à|pra) )?(?:tela|página|ecrã) inicial",
            "(?:(?:vai|torna) alla )?(?:schermata (?:iniziale|home)|home)"
        ),
        scroll("down") to listOf(
            "(?:(?:scroll(?:en?)?|geh) )?(?:ein bisschen |etwas |weiter )?(?:runter|nach unten)|runterscrollen|nach unten scrollen",
            "baja(?: un poco| más| un poco más)?|(?:desplázate|desliza|haz scroll) (?:hacia )?abajo|más abajo",
            "descends(?: un peu| encore| plus bas)?|plus bas|(?:défile |fais défiler |scrolle? )?vers le bas",
            "(?:desce|desça)(?: mais| um pouco)?|(?:rola|role|desliza|rolar) (?:para|pra) baixo",
            "scendi(?: un po'| ancora)?|(?:scorri|scrolla|vai) (?:in giù|giù|giu|in basso|verso il basso)"
        ),
        scroll("up") to listOf(
            "(?:(?:scroll(?:en?)?|geh) )?(?:ein bisschen |etwas |weiter )?(?:hoch|nach oben)|hochscrollen|nach oben scrollen",
            "sube(?: un poco| más| un poco más)?|(?:desplázate|desliza|haz scroll) (?:hacia )?arriba|más arriba",
            "remonte(?: un peu| encore| plus haut)?|plus haut|(?:défile |fais défiler |scrolle? )?vers le haut",
            "(?:sobe|suba)(?: mais| um pouco)?|(?:rola|role|desliza|rolar) (?:para|pra) cima",
            "sali(?: un po'| ancora)?|(?:scorri|scrolla|vai) (?:in su|su|in alto|verso l'alto)"
        ),
        scroll("top") to listOf(
            "(?:scrolle? |geh )?(?:ganz nach oben|ganz hoch|an den anfang)",
            "(?:sube |ve |vuelve )?arriba del todo|(?:sube|ve|vuelve) (?:al principio|hasta arriba)",
            "(?:remonte |va |retourne )?tout en haut|(?:remonte|va) au début",
            "(?:sobe|suba|vai|volta|vá) (?:até o|para o|pro) topo|topo da página",
            "(?:torna |vai |sali |scorri )?(?:in cima|fino in cima|all'inizio)"
        ),
        scroll("bottom") to listOf(
            "(?:scrolle? |geh )?(?:ganz nach unten|ganz runter|ans ende)",
            "(?:baja |ve )?abajo del todo|(?:baja|ve) (?:al final|hasta el final|hasta abajo)",
            "(?:descends |va )?tout en bas|(?:descends|va) à la fin",
            "(?:desce|desça|vai|vá) (?:até o|para o|pro) (?:fim|final)|fim da página",
            "(?:vai |scendi |scorri )?(?:in fondo|fino in fondo|alla fine)"
        ),
        scroll("left") to listOf(
            "scrolle? nach links|nach links scrollen", "desplázate (?:a|hacia) la izquierda",
            "(?:défile|fais défiler) (?:vers la|à) gauche", "(?:rola|role|desliza|deslize) (?:para a|pra) esquerda",
            "scorri (?:a|verso|verso la) sinistra"
        ),
        scroll("right") to listOf(
            "scrolle? nach rechts|nach rechts scrollen", "desplázate (?:a|hacia) la derecha",
            "(?:défile|fais défiler) (?:vers la|à) droite", "(?:rola|role|desliza|deslize) (?:para a|pra) direita",
            "scorri (?:a|verso|verso la) destra"
        ),
        Move.Numbers to listOf(
            "zeige?(?: mir)? (?:die )?nummern(?: an)?|(?:die )?nummern (?:an)?zeigen|(?:die )?nummern einblenden",
            "(?:muestra|muéstrame|enseña|pon|mostrar) (?:los )?números",
            "(?:affiche|montre|afficher|montrer)(?:-moi)? les numéros",
            "(?:mostra|mostre|mostrar|exibir|exiba) (?:os )?números",
            "(?:mostra|mostrami|mostrare|metti) (?:i )?numeri"
        ),
        phone("louder") to listOf(
            "(?:mach (?:das |es |die musik |den ton )?)?(?:etwas |ein bisschen )?lauter|lautstärke hoch",
            "(?:sube|subir|aumenta) (?:el )?(?:volumen|sonido)(?: un poco)?|más (?:alto|volumen|fuerte)",
            "(?:un peu )?plus fort|(?:monte|augmente|augmentez) le (?:son|volume)(?: un peu)?",
            "mais alto|(?:aumenta|aumente|aumentar|sobe) o (?:volume|som)(?: um pouco)?",
            "più forte|(?:alza|alzare|aumenta) (?:il volume|il suono|l'audio)(?: un po')?"
        ),
        phone("quieter") to listOf(
            "(?:mach (?:das |es |die musik |den ton )?)?(?:etwas |ein bisschen )?leiser|lautstärke runter",
            "(?:baja|bajar|reduce) (?:el )?(?:volumen|sonido)(?: un poco)?|más bajo|menos volumen",
            "(?:un peu )?moins fort|(?:baisse|baissez|diminue) le (?:son|volume)(?: un peu)?",
            "mais baixo|(?:abaixa|abaixe|baixa|diminui|diminua) o (?:volume|som)(?: um pouco)?",
            "meno forte|(?:abbassa|abbassare|diminuisci) (?:il volume|il suono|l'audio)(?: un po')?"
        ),
        phone("mute") to listOf(
            "stumm|stummschalten|(?:mach )?(?:den )?ton aus", "silencia(?:r| el sonido)?|quita el sonido|sin sonido",
            "coupe le son|muet|mets en muet", "mudo|silencie(?: o som)?|sem som", "(?:metti )?muto|(?:togli|disattiva) l'audio"
        ),
        phone("unmute") to listOf(
            "(?:mach )?(?:den )?ton (?:wieder )?an|stummschaltung aufheben", "(?:activa|pon|devuelve) el sonido|quita el silencio",
            "(?:remets|rétablis|réactive) le son", "(?:ativa|ative|liga) o som", "(?:riattiva|attiva|rimetti) l'audio|togli il muto"
        ),
        phone("battery") to listOf(
            "akku|akkustand|batteriestand|wie (?:(?:hoch )?ist (?:der|mein) akkustand|viel akku (?:habe ich noch|ist noch übrig))",
            "¿?(?:batería|(?:cuál es el )?nivel de (?:la )?batería|cuánta batería (?:queda|me queda|tengo))",
            "batterie|(?:quel est le )?niveau de (?:la |ma )?batterie|combien (?:me )?reste-t-il de batterie",
            "bateria|(?:qual é o )?nível (?:de|da) bateria|quanta bateria (?:resta|tenho|ainda tenho)|qual a porcentagem da bateria",
            "batteria|livello (?:di|della) batteria|quanta batteria (?:(?:mi )?(?:rimane|resta)|ho|è rimasta)"
        )
    ).map { (move, phrases) -> Regex(phrases.joinToString("|")) to move }

    private val launch = Regex(
        "(?:öffne|oeffne|starte) (?:die app )?(.+)|mach (.+) auf|(.+) (?:öffnen|aufmachen)|" +
            "(?:abre|abra|abrir|ábreme|inicia|lanza|inicie|lança) (?:la app |la aplicación |o app |o aplicativo )?(.+)|" +
            "(?:ouvre|ouvrez|ouvrir|ouvre-moi|lance|lancez|démarre) (?:l'appli |l'application )?(.+)|" +
            "(?:apri|aprire|aprimi|avvia|lancia) (?:l'app |l'applicazione )?(.+)"
    )
    private val unclear = Regex(
        """(?<![\p{L}\p{M}\p{N}_])(?:und|dann|aber|oder|nicht|nie|wenn|falls|bevor|danach|y|luego|pero|o|no|nunca|si|después|""" +
            """et|puis|mais|ou|ne|pas|jamais|ensuite|e|depois|mas|ou|não|nao|se|poi|ma|non|mai|prima|""" +
            """and|then|but|or|not|never|don't|if|unless|instead|except|without|before|after|when|until)(?![\p{L}\p{M}\p{N}_])|[,;!?]"""
    )

    fun read(text: String, apps: List<AppInfo>): Move? {
        val plain = Normalizer.normalize(text, Normalizer.Form.NFC).trimEnd().removePrefix("¡")
        val phrase = plain.removeSuffix("。").removeSuffix("？").removeSuffix("！").removeSuffix("؟").removeSuffix("।").trimEnd()
        Answers.volume(phrase) { read(it, emptyList()) }?.let { return it }
        val withoutPlease = phrase.replace(please, "")
        val request = if (withoutPlease == phrase) phrase
            else withoutPlease.trim().removePrefix("¡").removeSuffix("!").trimEnd()
        var result = original(request, apps)
        for (words in phoneWords) {
            val move = words.read(phrase, apps) { now() } ?: continue
            // Shared spellings can have different meanings, e.g. Spanish and Danish "tres".
            if (result != null && result != move) return null
            result = move
        }
        return result
    }

    private fun original(s: String, apps: List<AppInfo>): Move? {
        if (stop.matches(s)) return Move.Stop
        if (time.matches(s)) return now()
        timeIn.matchEntire(s)?.let { return ReflexWorldTime.local(it.groupValues[1]) }
        fixed.firstOrNull { it.first.matches(s) }?.let { return it.second }
        ReflexAmounts.read(s)?.let { return it }
        if (apps.isEmpty()) return null
        val match = launch.matchEntire(s) ?: return null
        val target = match.groupValues.drop(1).firstOrNull { it.isNotEmpty() } ?: return null
        if (target.length > 70 || unclearAppName(target, unclear, apps)) return null
        val app = Words.app(target, apps) ?: return null
        return command("open", "app", Reflexes.openTarget(target, app, apps))
    }
}
