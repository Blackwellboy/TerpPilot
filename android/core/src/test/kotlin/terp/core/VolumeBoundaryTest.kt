package terp.core

import org.junit.Assert.*
import org.junit.Test

class VolumeBoundaryTest {
    private val rows = listOf(Row(1, Kind.FIELD, "Music volume"), Row(2, Kind.FIELD, "Voice volume"))
    private val phone = FakePhone(rows)
    private val wrong = Step("do" to "set", "id" to 2, "value" to "40")
    private val volume = Step("do" to "phone", "act" to "volume", "to" to 40)

    @Test fun phoneShortcutIsStillThePhone() {
        for (phrase in listOf("phone volume to 40", "Set the system volume to 40", "media volume to 40")) {
            val result = (Reflexes.read(phrase, phone, emptyList()) as? Move.Do)?.steps?.single()
            assertEquals("phone", result?.act)
            assertEquals("volume", result?.string("act"))
            assertNull(Gate.ruledOut(volume, phone, phrase))
            assertNull(Gate.risk(volume, phone, spoken = phrase))
        }
        assertTrue(phone.did.isEmpty())
    }

    @Test fun noOfflineFieldGuess() {
        for (phrase in listOf("Set Voice volume to 40", "Set music volume to 40", "Set microphone volume to 40")) {
            val result = Reflexes.read(phrase, phone, emptyList())
            assertNull(result)
        }
    }

    @Test fun explicitFieldRefusal() {
        val phrase = "Set Music volume to 40, don't change Voice volume"
        assertNotNull(Gate.ruledOut(wrong, phone, phrase))
        assertNull(Gate.ruledOut(Step("do" to "set", "id" to 1, "value" to "40"), phone, phrase))
    }

    @Test fun phoneRefusal() {
        val phrase = "Don't change the phone volume"
        assertNotNull(Gate.ruledOut(volume, phone, phrase))
    }

    @Test fun wrongFieldNeedsAQuestion() {
        val phrase = "Set Music volume to 40"
        assertNotNull(Gate.risk(wrong, phone, spoken = phrase))
        assertNull(Gate.risk(wrong, phone, spoken = "Set Voice volume to 40"))
    }

    @Test fun askRegardlessOfOrderAndOnWrongUnits() {
        for (order in listOf(rows, rows.reversed())) {
            val first = Step("do" to "set", "id" to order.first().id, "value" to "40")
            assertNotNull(Gate.risk(first, FakePhone(order), spoken = "Set volume to 40"))
        }
        val units = FakePhone(listOf(Row(1, Kind.FIELD, "Batch Yield (%)"), Row(2, Kind.FIELD, "Batch Yield (kg)")))
        assertNotNull(Gate.risk(wrong, units, spoken = "Set Batch Yield (%) to 40."))
        assertNull(Gate.risk(wrong, units, spoken = "Set Batch Yield (kg) to 40."))
        assertNotNull(Gate.risk(wrong, units, spoken = "Change Batch Yield to 40"))
        assertNotNull(Gate.risk(wrong, units, spoken = "Set microphone volume to 40"))
        assertTrue(units.did.isEmpty())
    }

    @Test fun accentedFieldAndLiteralText() {
        val same = FakePhone(listOf(Row(1, Kind.FIELD, "Café count"), Row(2, Kind.FIELD, "Cafe count")))
        assertNotNull(Gate.risk(wrong, same, spoken = "Set Café count to 40"))
        assertNull(Gate.risk(wrong, same, spoken = "Set Cafe count to 40"))
        assertNull(Gate.ruledOut(wrong, phone, "Write the words don't change Voice volume"))
        assertNull(Gate.ruledOut(volume, phone, "Don't change the brightness"))
        assertNull(Gate.ruledOut(wrong, phone, "Set Voice volume to 40, don't change Music volume"))
    }

    @Test fun namedEditorVolumeIsNotGlobal() {
        assertNotNull(Gate.risk(volume, phone, spoken = "Set Voice volume to 40"))
        assertNotNull(Gate.risk(volume, phone, spoken = "Set microphone volume to 40"))
        assertNull(Gate.risk(volume, phone, spoken = "Set media volume to 40"))
        assertNull(Gate.risk(volume, phone, spoken = "Set the phone volume to 40"))
    }

    @Test fun genericVolumeAsksBeforeThePhoneOrAFieldChanges() {
        for (order in listOf(rows, rows.reversed())) {
            val screen = FakePhone(order)
            for (phrase in listOf("Set volume to 40", "Set the volume to 40", "volume to 40", "put volume at 40")) {
                val result = Reflexes.read(phrase, screen, emptyList())
                assertTrue("$phrase -> $result", result is Move.Tell && "volume" in result.words)
                assertNotNull(Gate.risk(volume, screen, spoken = phrase))
            }
            for (phrase in listOf("Make the volume 40", "Put 40 in the volume field", "Put volume to 40")) {
                assertNotNull(Gate.risk(wrong, screen, spoken = phrase))
                assertNotNull(Gate.risk(volume, screen, spoken = phrase))
            }
            assertTrue(screen.did.isEmpty())
        }
    }

    @Test fun normalPhoneVolumeWithoutAmbiguousFields() {
        val screen = FakePhone(listOf(Row(1, Kind.TEXT, "Music volume"), Row(2, Kind.FIELD, "Text size")))
        for (phrase in listOf("Set the volume to 40", "volume to 40", "set volume to 30 percent")) {
            assertNull(Gate.risk(volume, screen, spoken = phrase))
            for (s in listOf(screen, null))
                assertEquals("volume", (Reflexes.read(phrase, s, emptyList()) as Move.Do).steps.single().string("act"))
        }
    }
}
