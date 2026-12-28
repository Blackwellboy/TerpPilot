package terp.core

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
}
