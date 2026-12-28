package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class TrustLanguagesTest {
    @Test fun `unknown language excludes ambiguous replies too`() {
        for ((lang, yes) in mapOf("es-ES" to "sí", "en_GB" to "yes", "fr" to "oui",
                "pt-BR" to "sim", "it" to "sì", "de" to "ja")) {
            assertEquals(true, Trust.answer(yes, lang))
            assertNull(Trust.answer(yes + "?", lang))
            assertEquals(false, Trust.answer("no", lang))
        }
        for (lang in listOf("", "es", "it", "id", "es-MX", "fr")) {
            assertNull(Trust.answer("Fallo.", lang))
            assertNull(Trust.answer("Ya!", lang))
        }
    }

    @Test fun `only complete answers can give the same yes as English`() {
        for (word in listOf("yes", "ja", "sí", "oui", "sim", "sì")) {
            assertEquals(word, true, Trust.answer(word.uppercase() + "."))
            assertEquals(word, true, Trust.answer("$word!"))
            for (reply in listOf("$word?", "«$word»", "$word...", "$word…", "$word no", "$word\u200b", word.repeat(40))) {
                assertNull(reply, Trust.answer(reply))
            }
        }
        for (reply in listOf("si", "¿Sí?", "ja aber", "sí, espera", "oui mais", "sim se", "sì però",
            "schick es ab", "sí bórralo", "envoie-le", "pode enviar", "sì cancellalo",
            "Jahr", "síntoma", "ouistiti", "simples", "sì domani", "send it")) {
            assertNull(reply, Trust.answer(reply))
        }
    }

    @Test fun `a localized answer still needs the same approval card`() = runBlocking {
        for (reply in listOf("yes", "ja", "sí", "oui", "sim", "sì")) {
            for (spoken in listOf(reply, "$reply?")) {
                val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Delete"))).apply {
                    dialog = listOf("Delete this note?")
                }
                val cards = mutableListOf<String>()
                val pilot = Pilot(phone, phone, { null }, { null }, {
                    cards += it.question
                    Trust.answer(spoken) == true
                })
                val outcome = pilot.run("press Delete")
                assertEquals(spoken, true, "Delete" in cards.single())
                assertEquals(spoken, if (spoken == reply) Status.DONE else Status.DECLINED, outcome.status)
                assertEquals(spoken, if (spoken == reply) listOf("press Delete") else emptyList(), phone.did)
            }
        }
    }

    @Test fun `a clear refusal ends the wait in each language`() {
        for (reply in listOf("Nein, danke", "Warte", "No, gracias", "Espera", "Non merci", "Attends",
            "Não, obrigado", "Ainda não", "No grazie", "Aspetta")) {
            assertEquals(reply, false, Trust.answer(reply))
        }
        for (reply in listOf("Neinsager", "noticia", "nonstop", "nãos", "novità")) {
            assertNull(reply, Trust.answer(reply))
        }
    }
}
