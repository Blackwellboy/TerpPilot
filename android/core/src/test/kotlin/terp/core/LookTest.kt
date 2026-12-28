package terp.core

import org.junit.Assert.*
import org.junit.Test

class LookTest {
    @Test fun `what was chosen is there again after a restart`() {
        val store = MemoryStore()
        val chosen = Look.All(Look.Theme.LIGHT, wallpaper = true, strong = true, menus = "pt-BR", right = false, height = .2f, size = Look.Size.LARGE, fade = 30, tuck = true,
            away = 1_800_000_000_000, sounds = false, answers = true, names = true, hidden = setOf("example.video", "example.maps"), step = 4)
        Look(store).change { chosen }
        assertEquals(chosen, Look(store).all)
        assertEquals(Look.All(), Look(MemoryStore()).all)
    }

    @Test fun `whoever draws hears of a change at once and only once`() {
        val look = Look(MemoryStore())
        val before = look.view.value
        look.change { it.copy(right = false) }
        assertFalse(look.view.value.right)
        val after = look.view.value
        look.change { it.copy(right = false) }
        assertSame(after, look.view.value)
        assertNotEquals(before, after)
    }

    @Test fun `only a saved false hides the bubble`() {
        val store = MemoryStore()
        for (text in listOf("{}", "{", """{"showBubble":null}""", """{"showBubble":"false"}""", """{"showBubble":0}""", """{"showBubble":[]}""")) {
            store.write("look", text)
            assertTrue(text, Look(store).all.showBubble)
        }
        val look = Look(store)
        look.change { it.copy(showBubble = false) }
        assertFalse(look.view.value.showBubble)
        assertFalse(Look(store).all.showBubble)
        look.change { it.copy(showBubble = true) }
        assertTrue(Look(store).all.showBubble)
    }

    @Test fun `position and fading cannot make the bubble leave the screen or disappear`() {
        val look = Look(MemoryStore())
        for (height in listOf(-3f, 7f, Float.NaN, Float.POSITIVE_INFINITY)) {
            look.change { it.copy(height = height, fade = 100, step = -2) }
            assertTrue(look.all.height in 0f..1f)
            assertEquals(40, look.all.fade)
            assertEquals(0, look.all.step)
        }
    }

    @Test fun `one bad value takes nothing else with it and a broken file is the usual look`() {
        val store = MemoryStore()
        store.write("look", """{"theme":"PURPLE","wallpaper":"maybe","menus":"../../x","right":false,"height":"high","size":7,"fade":-4,"hidden":{"a":1},"step":3,"new":[1]}""")
        assertEquals(Look.All(right = false, step = 3), Look(store).all)
        for (text in listOf("", "null", "[]", "{", "[".repeat(100_000), "\u0000")) {
            store.write("look", text)
            assertEquals(text.take(9), Look.All(), Look(store).all)
        }
    }

    @Test fun `a full disk keeps the old look`() {
        val store = object : Store {
            override fun read(name: String): String? = null
            override fun write(name: String, text: String): Unit = throw Trouble("The storage is full.")
            override fun delete(name: String) = Unit
        }
        val look = Look(store)
        assertThrows(Trouble::class.java) { look.change { it.copy(fade = 20) } }
        assertEquals(Look.All(), look.all)
    }

    @Test fun `what the person sees already counts without being saved and is saved with the next chance`() {
        var full = true
        val kept = MemoryStore()
        val store = object : Store by kept {
            override fun write(name: String, text: String) = if (full) throw Trouble("The storage is full.") else kept.write(name, text)
        }
        val look = Look(store)
        assertThrows(Trouble::class.java) { look.change(anyway = true) { it.copy(right = false) } }
        assertFalse(look.all.right)
        assertTrue(Look(store).all.right)
        full = false
        look.change { it.copy(right = false) }
        assertFalse(Look(store).all.right)
    }
}
