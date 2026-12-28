package terp.core

import org.junit.Assert.*
import org.junit.Test
import java.text.Normalizer

class ScriptNamesTest {
    private val pairs = listOf("Всё" to "Все", "Πότε" to "Ποτέ", "かく" to "がく",
        "कल" to "काल", "工作笔记测试一" to "工作笔记测试二")

    @Test fun exactOverDefaultAndNoFallbackAfterRemoval() {
        for ((left, right) in pairs) {
            val one = AppInfo(left, "org.alpha.tool")
            val two = AppInfo(right, "org.beta.tool", preferred = true)
            for (label in listOf(left, Normalizer.normalize(left, Normalizer.Form.NFD))) {
                val apps = listOf(two, one)
                val action = Reflexes.read("open $label", null, apps) as Move.Do
                val selected = action.steps.single().string("app")!!
                assertEquals(label, one.pack, Words.app(selected, apps)?.pack)
                assertNull(label, Words.app(selected, listOf(two)))
                assertNull(label, Reflexes.read("open $label", null, listOf(two)))
            }
        }
    }

    @Test fun noChoiceByDefaultWhenNeitherWasPreferred() {
        for ((left, _) in pairs) {
            val one = AppInfo(left, "org.alpha.tool")
            val two = AppInfo(left, "org.beta.tool")
            val apps = listOf(one, two)
            assertNull(left, Reflexes.read("open $left", null, apps))
            val prompt = Reflexes.appChoice("open $left", apps)!!
            assertNull(left, prompt.answer(left, apps))
            val step = prompt.answer("Alpha $left", apps.reversed())!!.steps.single()
            assertEquals(left, one.pack, Words.app(step.string("app")!!, apps)?.pack)
            assertNull(left, prompt.answer("Alpha $left", listOf(two)))
        }
    }

    @Test fun aNonLatinTargetDoesNotPressItsNeighbor() {
        for ((left, right) in pairs) {
            val one = Row(1, Kind.BUTTON, left)
            val two = Row(2, Kind.BUTTON, right)
            assertEquals(left, listOf(one), Words.find(left, listOf(two, one)))
            assertTrue(left, Words.find(left, listOf(two)).isEmpty())
        }
    }
}
