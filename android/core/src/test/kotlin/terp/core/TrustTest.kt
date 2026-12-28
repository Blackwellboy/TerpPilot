package terp.core

import org.junit.Assert.*
import org.junit.Test

class TrustTest {
    @Test fun `only an entire short reply can approve`() {
        for (reply in listOf("Yes!", " Yeah. ", "YEP", "Sure", "yes, please", "OK, do it", "go ahead", "yes I’m sure")) {
            assertEquals(reply, true, Trust.answer(reply))
        }
        for (reply in listOf("", "yes but change the time", "yesterday", "yeah no", "yes no", "yes?", "yes？",
            "YES؟", "you sure", "Are you sure?", "just say yes", "yes yes no", "ok", "okay", "maybe", "send it",
            "delete it", "yes if it's free", "go ahead tomorrow", "yes +", "yes\u200b", "\"yes\"", "yes ".repeat(50))) {
            assertNull(reply, Trust.answer(reply))
        }
    }

    @Test fun `short replies in every supported language`() {
        for (reply in listOf("Sí.", "Sí claro", "Ja", "oui", "sim", "sì", "نعم", "да", "fes-ho", "ano",
            "ja tak", "ναι", "kyllä", "כן", "हाँ।", "da", "igen", "iya", "はい。", "해 주세요", "doe maar",
            "ja takk", "tak zrób to", "da sigur", "подтверждаю", "áno", "japp", "ใช่", "evet", "так", "có", "確認！")) {
            assertEquals(reply, true, Trust.answer(reply))
        }
        for (reply in listOf("si", "tak", "네", "好", "うん", "はい、でも", "oui mais", "sí, espera", "ja nein", "是的但是", "да нет")) {
            assertNull(reply, Trust.answer(reply))
        }
    }

    @Test fun `a refusal ends the wait`() {
        for (reply in listOf("No.", "no thanks", "no change it", "don't send it", "stop", "cancel", "wait", "nein",
            "non", "não", "nej", "nei", "nee", "nie", "нет", "hayır", "لا", "नहीं", "いいえ", "아니요", "不要")) {
            assertEquals(reply, false, Trust.answer(reply))
        }
        assertNull(Trust.answer("notice"))
    }
}
