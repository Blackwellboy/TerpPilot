package terp.core

import org.junit.Assert.*
import org.junit.Test

class StepsTest {
    private val first = Step("do" to "click", "id" to 1)
    private val second = Step("do" to "click", "id" to 2)
    private val bad = Step("do" to "unreadable")

    private fun read(text: String, size: Int = 1): List<Step> {
        val received = mutableListOf<Step>()
        val stream = Steps(received::add)
        text.chunked(size).forEach(stream::add)
        stream.end()
        return received
    }

    @Test fun `a step arrives with its last brace and only once`() {
        val received = mutableListOf<Step>()
        val stream = Steps(received::add)
        stream.add("[$first, ${second.toString().dropLast(1)}")
        assertEquals(listOf(first), received)
        stream.add("}")
        assertEquals(listOf(first, second), received)
        stream.add("]")
        stream.end()
        stream.end()
        stream.add(first.toString())
        assertEquals(listOf(first, second), received)
    }

    @Test fun `the same steps arrive in order however the answer is laid out`() {
        for (shape in listOf(
            "$first$second", "$first\n$second", "Here is the plan. $first and then $second, thanks.",
            "```json\n$first\n$second\n```", "[\n $first,\n $second\n]", """{"steps":[$first,$second]}""",
            "{\n \"do\": \"click\",\n \"id\": 1\n}\r\n{\n \"do\":\"click\"\n ,\"id\":2\n}",
            "- $first\r\n- $second\r\n", "{'do':'click','id':1}\n{do:\"click\",id:2,}",
            "$first}\n$second]", "Use {curly} ones. $first\n$second"
        )) for (size in listOf(1, 5, 1000)) assertEquals(shape, listOf(first, second), read(shape, size))
    }

    @Test fun `thoughts stay out even across chunk boundaries`() {
        val plan = "1 < 2. <think>\"{ $second <THINK>$second</THINK> $second </think>$first<think>$second"
        for (cut in 0..plan.length) {
            val received = mutableListOf<Step>()
            val stream = Steps(received::add)
            stream.add(plan.take(cut))
            stream.add(plan.drop(cut))
            stream.end()
            assertEquals("Cut at $cut", listOf(first), received)
        }
        assertEquals(listOf(first), read(plan))
    }

    @Test fun `steps and tags inside a string are just text`() {
        val words = "a } \" ] <think>$first</think> \\\\ \\\", 🌱\n\t\\"
        val step = Step("do" to "set", "id" to 8, "value" to words)
        assertEquals(listOf(step, second), read("$step$second"))
        assertEquals(listOf(Step("do" to "type", "text" to "a\nb")), read("{\"do\":\"type\",\"text\":\"a\nb\"}"))
        assertEquals(listOf(Step("do" to "type", "text" to "don't")), read("""{'do':'type','text':'don\'t'}"""))
    }

    @Test fun `nested checks and coordinates stay part of their step`() {
        val swipe = Step("do" to "swipe", "from" to listOf(10, 300), "to" to listOf(20, 500))
        val done = Step("do" to "done", "expect" to listOf(mapOf("changed" to 1), mapOf("shows" to "Hi")))
        assertEquals(listOf(swipe, done), read("$swipe$done"))
    }

    @Test fun `no cut through an answer changes a step or invents one`() {
        val all = listOf(
            Step("do" to "click", "id" to 12),
            Step("do" to "set", "id" to 3, "value" to "Dear Mia, \"hi\" {x} [1]"),
            Step("do" to "swipe", "from" to listOf(1, 2), "to" to listOf(33, 44)),
            Step("do" to "key", "keys" to "back")
        )
        for (answer in listOf(all.joinToString("\n"), all.joinToString(",", "[", "]"), all.joinToString(" ", "Sure. "))) {
            for (cut in 0..answer.length) {
                val got = read(answer.take(cut)).dropLastWhile { it == bad }
                val completed = all.takeWhile { answer.take(cut).contains(it.toString()) }
                assertEquals("Cut at $cut", completed, got)
            }
        }
    }

    @Test fun `broken selection cannot be silently skipped before another action`() {
        for (broken in listOf(
            """{"do":"click" "id":1}""", "{do click 1}", """{"thought":"first the row"}""",
            """{"do":"set","id":1,"value":"hel}""", "{}", """{"do":"click","id":}""",
            """{"do":"click","id":1,"id":2}""", """{"do":"click","id":1,"\u0069d":2}""",
            """{"do":"click","id":1""", """{"do":null}""", """{"do":3}""", """{"do":" "}""",
            """{"steps":[$first,null]}""", """{"steps":[$first,{}]}""", """{"steps":[$first],"other":1}""",
            """[null,$second]""", """{"do":"set","value":oops}""",
            """{"do":"swipe","from":[0,1}""", "{".repeat(10000)
        )) for (size in listOf(1, 1000)) {
            assertEquals(listOf(first, bad), read("$first\n$broken\n$second", size))
        }
    }

    @Test fun `the last line needs no newline but a broken step stays broken`() {
        assertEquals(listOf(first), read(first.toString()))
        for (part in listOf("""{"do":"click","id":1""", """{"do":"set","value":"Hi"""", """{"do":"cl""")) {
            assertEquals(listOf(bad), read(part))
        }
        assertTrue(read("No steps today.").isEmpty())
    }

    @Test fun `history describes each action without claiming a send or exposing what was written`() {
        fun told(action: String, vararg fields: Pair<String, Any?>) = Step("do" to action, *fields).told()
        assertEquals("Pressed Send", first.told("  Send\n"))
        assertEquals("Opened Maps", told("open", "app" to "Maps"))
        assertEquals("Went to example.org", told("go", "url" to "https://example.org/secret?q=private"))
        assertEquals("Opened the dialler", told("dial", "number" to "123"))
        assertEquals("Opened Messages", told("message", "text" to "secret"))
        assertEquals("Held the pencil", told("point", "on" to "the pencil", "how" to "hold"))
        assertEquals("Opened the timers in Clock", told("timer", "cancel" to "tea"))
        assertEquals("Set the brightness to 30%", told("phone", "act" to "brightness", "to" to 30))
        val actions = "click hold set type key scroll mark wait point swipe phone timer alarm remember forget routine private undo open go navigate event message dial settings look see done answer think ask fail"
        for (action in actions.split(" ")) {
            val history = told(action, "value" to "secret", "text" to "secret", "note" to "secret", "say" to "secret")
            assertFalse(action, history.isBlank() || history.contains("secret") || history == told("unknown"))
        }
    }
}
