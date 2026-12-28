package terp.core

import org.junit.Assert.*
import org.junit.Test

class AppVersionsTest {
    private fun version(left: String, right: String) {
        val wanted = AppInfo("Studio $left", "org.alpha.studio")
        val other = AppInfo("Studio $right", "org.beta.studio", preferred = true)
        val inventory = listOf(other, wanted)
        val text = "Open ${wanted.name}"
        val selected = (Reflexes.read(text, null, inventory) as Move.Do).steps.single()
        assertEquals("open", selected.act)
        assertEquals(left, wanted.pack, Words.app(selected.string("app")!!, inventory)?.pack)
        assertNull(left, Words.app(selected.string("app")!!, listOf(other)))
        assertNull(left, Reflexes.read(text, null, listOf(other)))
    }

    @Test fun pointVersions() { version("2.2", "2.3"); version("2.3", "2.2") }
    @Test fun wholeVersions() { version("42", "142"); version("142", "42") }
    @Test fun numberBoundaries() { version("2.2", "22"); version("22", "2.2") }
    @Test fun severalComponents() { version("2.12", "21.2"); version("21.2", "2.12") }

    @Test fun ordinaryEnglishAlias() {
        val app = AppInfo("Studio Notes", "org.alpha.notes")
        val selected = (Reflexes.read("Open Notes", null, listOf(app)) as Move.Do).steps.single()
        assertEquals(app.pack, Words.app(selected.string("app")!!, listOf(app))?.pack)
    }
}
