package terp.core

import org.junit.Assert.*
import org.junit.Test

/** What a question of our own offers has to be understood in the language in which it offers it. */
class OwnQuestionsTest {
    @Test fun goOnAsItIsQuoted() {
        for (said in listOf("go on", "تابع", "fortsæt", "weiter", "sigue", "continuez", "जारी रखें", "lanjutkan", "vai avanti", "続けて", "계속해 주세요", "fortsett",
            "ga verder", "kontynuuj", "pode continuar", "продолжайте", "fortsätt", "devam edin", "продовжуйте", "tiếp tục", "继续")) assertEquals(said, Later.Kind.GO_ON, Later.kind(said))
    }
}
