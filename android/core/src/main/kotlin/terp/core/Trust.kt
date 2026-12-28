package terp.core

import java.text.Normalizer

/** What the user answers when something waits for a yes. Decided by code. */
object Trust {
    // Whole replies only. Without the question we cannot tell if "send it" fits.
    // "tak" can also mean no in Indonesian. Korean "네" can mean "I'm listening".
    // A Spanish "ya" or "fallo" can mean enough or error. Neither can approve.
    private val replies = mapOf(
        "en" to setOf(
            "yes", "yeah", "yep", "yup", "sure", "absolutely", "definitely", "of course", "affirmative",
            "confirm", "confirmed", "approved", "do it", "go ahead", "go for it", "yes do it", "yes go ahead",
            "yes please", "yes i confirm", "yes i'm sure", "ok yes", "okay yes", "ok do it", "okay do it",
            "please do it", "please go ahead", "go ahead please", "yes terp", "yes thank you"
        ),
        "es" to setOf(
            "sí", "sí claro", "claro que sí", "por supuesto", "hazlo", "adelante", "confirmo", "confirmado"
        ),
        "de" to setOf(
            "ja", "ja klar", "jawohl", "mach das", "mach es", "ich bestätige", "auf jeden fall"
        ),
        "fr" to setOf(
            "oui", "oui bien sûr", "ouais", "vas-y", "fais-le", "confirmé", "je confirme", "absolument"
        ),
        "pt" to setOf(
            "sim", "sim claro", "claro que sim", "com certeza", "pode fazer", "faça isso", "vai em frente"
        ),
        "it" to setOf(
            "sì", "sì certo", "certo che sì", "procedi", "confermo", "confermato"
        ),
    )
    private val yes = replies.values.flatten().toSet() + setOf(
        "fes-ho", "ja hoor", "doe maar", "doe het", "ga je gang", "ja tak", "ja gerne", "ja takk", "gjør det",
        "japp", "ja visst", "ja absolut", "kyllä", "kyllä vain", "tee se", "vahvistan",
        "ano", "áno", "udělej to", "potvrzuji", "tak zrób to", "potwierdzam", "zrób to",
        "da", "da sigur", "da može", "igen", "ναι", "evet", "evet yap", "onaylıyorum",
        "да", "да конечно", "подтверждаю", "так", "так звісно", "підтверджую", "да разбира се",
        "כן", "כן בהחלט", "نعم", "نعم بالتأكيد", "أؤكد", "हाँ", "हां", "जी हाँ", "जी हां", "कर दो",
        "iya", "ya tentu", "iya tentu", "ใช่", "ใช่แล้ว", "ทำเลย", "có", "đồng ý", "xác nhận",
        "是的", "确认", "確認", "我确认", "我確認", "确定", "確定", "执行", "執行", "就这么做", "就這麼做",
        "はい", "はいお願いします", "はいそうしてください", "해 줘", "해줘", "해 주세요", "해주세요", "진행해", "승인합니다"
    )
    private val no = setOf(
        "no", "nope", "nah", "don't", "dont", "never", "stop", "cancel", "abort", "wait", "hold on",
        "never mind", "nevermind", "not now", "forget it", "don't do it", "do not do it", "no thanks",
        "no thank you", "please stop", "please cancel", "cancel it", "stop it", "leave it", "undo",
        "nein", "nö", "non", "não", "nao", "nee", "nej", "nei", "ei", "nie", "ne", "nem", "nu",
        "niemals", "warte", "noch nicht", "abbrechen", "stopp", "hör auf", "auf keinen fall",
        "nunca", "jamás", "espera", "cancela", "cancelar", "detente", "todavía no", "ni hablar",
        "jamais", "attends", "attendez", "annule", "arrête", "pas encore", "hors de question",
        "espere", "cancele", "pare", "ainda não", "nem pensar", "de jeito nenhum",
        "mai", "aspetta", "annulla", "fermati", "basta", "non ancora", "niente da fare",
        "όχι", "οχι", "hayır", "нет", "ні", "не", "לא", "لا", "نہیں", "नहीं", "नही", "ना",
        "tidak", "nggak", "ไม่", "không", "不", "不要", "取消", "否", "いいえ", "いや", "아니", "아니요"
    )
    private val refusals = setOf("no", "don't", "cancel", "nein", "non", "não", "nao")
    private val punctuation = Regex("""[.!。！।]+$""")
    private val spaces = Regex("""[\s,，、]+""")

    /** true: a clear yes. false: a clear no. null: neither, so nothing happens and it goes on waiting. */
    fun answer(said: String, language: String = ""): Boolean? {
        if (said.length > 64) return null
        val reply = Normalizer.normalize(said.trim().lowercase(), Normalizer.Form.NFC).replace('’', '\'')
        val words = reply.replace(punctuation, "").replace(spaces, " ")
        val primary = language.trim().lowercase().substringBefore('-').substringBefore('_')
        val affirmative = replies[primary] ?: yes
        return when {
            words in no || words.substringBefore(' ') in refusals -> false
            words in affirmative && ".." !in reply -> true
            else -> null
        }
    }

}
