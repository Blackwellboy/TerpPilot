package terp.core

import kotlinx.coroutines.runBlocking
import org.junit.Assert.*
import org.junit.Test

class ChangingAppsTest {
    private val google = AppInfo("Messages", "com.google.android.apps.messaging")
    private val samsung = AppInfo("Messages", "com.samsung.android.messaging")
    private val choices = listOf(google, samsung)

    private fun target(said: String, apps: List<AppInfo>): String {
        val step = (Reflexes.read(said, null, apps) as Move.Do).steps.single()
        assertEquals("open", step.act)
        return step.string("app")!!
    }

    @Test fun makerReplyAfterDefaultChanges() {
        assertNotNull(Reflexes.clarifyApp("open Messages", choices))
        for (list in listOf(choices, choices.reversed())) {
            val updated = list.map { it.copy(preferred = it.pack == samsung.pack) }
            val selected = target("open Google Messages", updated)
            assertEquals(google.pack, Words.app(selected, updated)?.pack)
        }
    }

    @Test fun absentMakerNeverFallsBackToTheRemainingApp() {
        assertNotNull(Reflexes.clarifyApp("open Messages", choices))
        assertNull(Reflexes.read("open Google Messages", null, listOf(samsung)))
    }

    @Test fun aFreshDefaultResolvesATieOnce() {
        assertNull(Reflexes.read("open Messages", null, choices))
        val selected = target("open Messages", listOf(google.copy(preferred = true), samsung))
        assertEquals(google.pack, Words.app(selected, listOf(samsung.copy(preferred = true), google))?.pack)
    }

    @Test fun aPackageRequestStaysBoundWhenOnlyOneCopyWasInstalled() {
        val selected = target("open ${google.pack}", listOf(google))
        assertNull(Words.app(selected, listOf(samsung)))
    }

    @Test fun explicitChoiceSurvivesASecondDefaultChange() {
        assertNotNull(Reflexes.clarifyApp("open Messages", choices))
        val selected = target("open Google Messages", listOf(google.copy(preferred = true), samsung))
        val changed = listOf(samsung.copy(preferred = true), google)
        assertEquals(google.pack, Words.app(selected, changed)?.pack)
    }

    @Test fun explicitChoiceNeverRebindsAfterRemoval() {
        assertNotNull(Reflexes.clarifyApp("open Messages", choices))
        val selected = target("open Samsung Messages", listOf(samsung))
        assertNull(Words.app(selected, listOf(google)))
    }

    @Test fun aMissingPackageCannotResolveThroughASimilarDisplayName() {
        val selected = target("open Google Messages", choices)
        val unrelated = AppInfo(google.pack.replace('.', ' '), "org.example.unrelated")
        assertNull(Words.app(selected, listOf(unrelated)))
    }

    @Test fun replacementWithSameMakerCannotInheritADuplicateChoice() {
        val selected = target("open Google Messages", choices)
        val replacement = google.copy(pack = "com.google.other.messaging")
        assertNull(Words.app(selected, listOf(samsung, replacement)))
    }

    /** Presses control 2. The page changes while the place is being shown, after it was checked. */
    private fun pressed(goal: String, rows: List<Row>, later: FakePhone.() -> Unit): List<String> = runBlocking {
        val phone = FakePhone(rows, "Clock", "com.google.android.deskclock")
        val brain = object : Brain {
            override val name = "Prepared"
            override val room = 9000
            private var turn = 0
            override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit) =
                (if (turn++ == 0) """{"do":"click","id":2}{"do":"look"}""" else """{"do":"fail","say":"No."}""").also(onText)
            override fun fresh() {}
        }
        Pilot(phone, phone, { brain }, { null }, { true }, { if (it is Event.Touch && !it.amber) phone.later() }).run(goal)
        phone.did
    }

    @Test fun `one of several buttons with the same name is only pressed beside what it stood beside`() {
        fun line(id: Int, file: String, y: Int) = listOf(Row(id, Kind.TEXT, file, box = Box(0, y, 500, y + 90)), Row(id + 1, Kind.BUTTON, "Select", box = Box(600, y, 700, y + 90)))
        val list = line(1, "a.pdf", 100) + line(3, "b.pdf", 200) + line(5, "c.pdf", 300) + Row(9, Kind.TEXT, "00:12.10", box = Box(0, 900, 500, 990))
        // The rows of a list that moves on are used again: the ids stay, and other files stand beside them.
        assertEquals(emptyList<String>(), pressed("choose a.pdf", list) { rows = line(1, "b.pdf", 100) + line(3, "c.pdf", 200) + line(5, "d.pdf", 300) + rows.last() })
        assertEquals(emptyList<String>(), pressed("choose a.pdf", list) { replace(rows[0].copy(label = "z.pdf")) })
        // A long item: its name stands five rows before its "Select".
        fun item(id: Int, file: String, y: Int) = listOf("a.pdf", "2 MB", "Yesterday").mapIndexed { i, text -> Row(id + i, Kind.TEXT, if (i == 0) file else text, box = Box(0, y + 30 * i, 500, y + 30 * i + 29)) } +
            listOf("Open", "Details").mapIndexed { i, name -> Row(id + 3 + i, Kind.BUTTON, name, box = Box(600, y + 30 * i, 700, y + 30 * i + 29)) } + Row(if (id == 11) 2 else id + 5, Kind.BUTTON, "Select", box = Box(800, y, 900, y + 90))
        for (goal in listOf("choose the first file", "choose a.pdf")) assertEquals(goal, emptyList<String>(), pressed(goal, item(11, "a.pdf", 100) + item(21, "b.pdf", 200)) { replace(rows[0].copy(label = "z.pdf")) })
        assertEquals(listOf("press Select"), pressed("choose the first file", item(11, "a.pdf", 100) + item(21, "b.pdf", 200)) {})
        // Something else on the page may go on. A button that is the only one of its name needs no neighbours, but what the user named has to stand there still.
        assertEquals(listOf("press Select"), pressed("choose a.pdf", list) { replace(rows.last().copy(label = "00:12.90")) })
        assertEquals(listOf("press Select"), pressed("select this file", line(1, "a.pdf", 100)) { replace(rows[0].copy(label = "z.pdf")) })
        assertEquals(emptyList<String>(), pressed("choose a.pdf", line(1, "a.pdf", 100)) { replace(rows[0].copy(label = "z.pdf")) })
    }

    @Test fun `a yes to delete one alarm does not delete the one a minute later`() {
        val alarm = listOf(Row(1, Kind.TEXT, "7:00", box = Box(0, 100, 500, 190)), Row(2, Kind.BUTTON, "Delete", box = Box(600, 100, 700, 190)))
        assertEquals(listOf("press Delete"), pressed("delete the first alarm", alarm) {})
        assertEquals(emptyList<String>(), pressed("delete the first alarm", alarm) { replace(rows[0].copy(label = "7:01")) })
    }
}
