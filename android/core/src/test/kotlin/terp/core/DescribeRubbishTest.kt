package terp.core

import org.junit.Assert.*
import org.junit.Test
import kotlin.random.Random

class DescribeRubbishTest {
    private val bits = listOf(
        "", " ", "Priya", "Tom", "Mia", "Send", "Saved", "Error: failed", "No errors",
        "10", "15", "$1.25", "😀", "👨‍👩‍👧", "\ud83d", "\ude00",
        "\u200b", "\u200e", "\u200f", "\u202e", "\u00a0", "\n", "\r\n", "\"quote\"",
        """{"do":"click","id":1}""", "Verification code 482910"
    )

    private fun randText(rng: Random, maxParts: Int = 10): String = buildString {
        repeat(rng.nextInt(0, maxParts)) { append(bits[rng.nextInt(bits.size)]) }
    }

    private fun randRow(rng: Random, id: Int, secret: Boolean = false): Row = Row(
        id = id,
        kind = Kind.entries[rng.nextInt(Kind.entries.size)],
        label = if (secret) "SECRET_LABEL_$id" else randText(rng),
        value = if (secret) "SECRET_VAL_$id" else randText(rng),
        hint = if (secret) "SECRET_HINT_$id" else randText(rng),
        selected = when (rng.nextInt(3)) { 0 -> true; 1 -> false; else -> null },
        enabled = rng.nextBoolean(),
        url = if (secret) "https://secret.example/$id" else randText(rng, 4),
        code = "INTERNAL_CODE_$id",
        secret = secret,
    )

    @Test fun `thousands of generated screens never crash exceed budget or leak secrets`() {
        val rng = Random(9131)
        val rooms = listOf(Int.MIN_VALUE, -50, 0, 1, 5, 16, 40, 120, 500, 4000, 24000)
        var slowestMs = 0L
        for (i in 0 until 1500) {
            val count = rng.nextInt(0, 30)
            val rows = (1..count).map { idx ->
                val secret = rng.nextInt(5) == 0
                randRow(rng, idx, secret)
            }
            val phone = FakePhone(rows, randText(rng, 4), "example.app").apply {
                title = randText(rng, 5)
                url = randText(rng, 5)
                selection = if (rng.nextBoolean()) "SECRET_SELECTION" else null
                dialog = if (rng.nextBoolean()) List(rng.nextInt(0, 4)) { randText(rng, 4) } else null
                partial = rng.nextInt(5) == 0
                focus = if (rows.isNotEmpty() && rng.nextBoolean()) rows[rng.nextInt(rows.size)].id else rng.nextInt(-5, 50)
            }
            val seen = Seen.read(phone, 1080, 1920)
            val room = rooms[rng.nextInt(rooms.size)]
            val goal = randText(rng, 6)
            val t0 = System.nanoTime()
            val listing = Describe.list(seen, goal, room)
            val ms = (System.nanoTime() - t0) / 1_000_000
            if (ms > slowestMs) slowestMs = ms
            assertTrue("budget exceeded: ${listing.text.length} > $room", listing.text.length <= room.coerceAtLeast(0))
            assertFalse("code leaked", "INTERNAL_CODE_" in listing.text)
            assertFalse("secret label leaked", "SECRET_LABEL_" in listing.text)
            assertFalse("secret val leaked", "SECRET_VAL_" in listing.text)
            assertFalse("secret hint leaked", "SECRET_HINT_" in listing.text)
            assertFalse("secret url leaked", "secret.example" in listing.text)
            if (rows.any { it.secret }) {
                assertFalse("selection leaked on secret screen", "SECRET_SELECTION" in listing.text)
                assertFalse("selection leaked in known()", "SECRET_SELECTION" in seen.known())
            }
            assertFalse("secret val leaked in known()", "SECRET_VAL_" in seen.known())
            assertFalse("secret label leaked in known()", "SECRET_LABEL_" in seen.known())
            assertFalse("secret hint leaked in known()", "SECRET_HINT_" in seen.known())
        }
        println("DescribeRubbishTest random screens: 1500 cases, slowest=${slowestMs}ms")
        assertTrue("slowest=${slowestMs}ms", slowestMs < 500)
    }

    @Test fun `3000 rows and 100000-character labels stay fast and within budget`() {
        val rows3000 = (1..3000).map { i ->
            Row(i, if (i % 3 == 0) Kind.TEXT else Kind.BUTTON, "Item $i for Priya", value = if (i % 5 == 0) "Val $i" else "")
        }
        val phone3000 = FakePhone(rows3000, "BigApp", "example.big")
        val t0 = System.nanoTime()
        val seen3000 = Seen.read(phone3000, 1080, 1920)
        val t1 = System.nanoTime()
        val list3000 = Describe.list(seen3000, "2999", 24_000)
        val t2 = System.nanoTime()
        val list3000Tight = Describe.list(seen3000, "2999", 200)
        val t3 = System.nanoTime()
        val diff3000 = Describe.changes(list3000.text, list3000.text.replace("Item 1 for Priya", "Item 1 edited"))
        val t4 = System.nanoTime()
        val comp3000 = Describe.complaint(seen3000, seen3000.copy(rows = seen3000.rows + Row(3001, Kind.TEXT, "Saved ok")))
        val t5 = System.nanoTime()
        val proved3000 = Describe.proved(listOf(Step("shows" to "Item 3000")), seen3000.copy(rows = rows3000.dropLast(1)), seen3000)
        val t6 = System.nanoTime()

        val hugeLabel = "Priya " + "a".repeat(100_000)
        val hugeRows = listOf(
            Row(1, Kind.TEXT, hugeLabel, value = hugeLabel, hint = hugeLabel),
            Row(2, Kind.BUTTON, "Send", box = Box(0, 0, 100, 100)),
            Row(3, Kind.FIELD, "Note", value = "Verification code is 482910 " + "b".repeat(100_000))
        )
        val seenHuge = Seen.read(FakePhone(hugeRows, hugeLabel.take(500), "example.huge").apply {
            title = hugeLabel; url = hugeLabel; selection = hugeLabel; dialog = listOf(hugeLabel)
        }, 1080, 1920)
        val h0 = System.nanoTime()
        val listHuge = Describe.list(seenHuge, "Send", 24_000)
        val h1 = System.nanoTime()
        val compHuge = Describe.complaint(seenHuge, seenHuge)
        val h2 = System.nanoTime()
        val provedHuge = Describe.proved(listOf(Step("shows" to "Send")), seenHuge.copy(rows = emptyList()), seenHuge)
        val h3 = System.nanoTime()

        // Also test 20 rows each with 20k labels to expose O(N log N) uncached weight().
        val manyBig = (1..20).map { Row(it, Kind.BUTTON, "Label $it " + "x".repeat(20_000)) }
        val seenManyBig = Seen.read(FakePhone(manyBig), 1080, 1920)
        val m0 = System.nanoTime()
        val listManyBig = Describe.list(seenManyBig, "Label 19", 24_000)
        val m1 = System.nanoTime()

        println(
            "DescribeRubbishTest stress: " +
                "read3000=${(t1 - t0) / 1_000_000}ms " +
                "list3000=${(t2 - t1) / 1_000_000}ms " +
                "list3000Tight=${(t3 - t2) / 1_000_000}ms " +
                "changes3000=${(t4 - t3) / 1_000_000}ms " +
                "complaint3000=${(t5 - t4) / 1_000_000}ms " +
                "proved3000=${(t6 - t5) / 1_000_000}ms " +
                "list100k=${(h1 - h0) / 1_000_000}ms " +
                "comp100k=${(h2 - h1) / 1_000_000}ms " +
                "proved100k=${(h3 - h2) / 1_000_000}ms " +
                "list20x20k=${(m1 - m0) / 1_000_000}ms"
        )
        assertTrue(list3000.text.length <= 24_000)
        assertTrue(list3000Tight.text.length <= 200)
        assertTrue(2999 in list3000Tight.ids)
        assertNotNull(diff3000)
        assertNull(comp3000)
        assertTrue(proved3000)
        assertTrue(listHuge.text.length <= 24_000)
        assertFalse("482910" in listHuge.text)
        assertNull(compHuge)
        assertTrue(provedHuge)
        assertTrue(listManyBig.text.length <= 24_000)
    }

    @Test fun `proved and changes survive thousands of malformed checks nonexistent ids and weird strings`() {
        val rng = Random(9132)
        val before = Seen.read(FakePhone(listOf(
            Row(1, Kind.TEXT, "Draft"),
            Row(2, Kind.FIELD, "Message", "Hi"),
            Row(3, Kind.CHECKBOX, "Star", selected = false),
            Row(4, Kind.FIELD, "Password", "SECRET_PW", secret = true)
        )), 1080, 1920)
        val after = before.copy(
            rows = listOf(
                Row(1, Kind.TEXT, "Saved"),
                Row(2, Kind.FIELD, "Message", "Hello Mia"),
                Row(3, Kind.CHECKBOX, "Star", selected = true),
                Row(4, Kind.FIELD, "", "", secret = true)
            ),
            url = "https://example.org/done"
        )
        val weirdIds = listOf<Any?>(-1, 0, 4, 99, Int.MAX_VALUE, Int.MIN_VALUE, "five", "1.9", "1d", true, null, listOf(1))
        for (i in 0 until 1500) {
            val checks = List(rng.nextInt(0, 5)) {
                when (rng.nextInt(6)) {
                    0 -> Step("changed" to weirdIds[rng.nextInt(weirdIds.size)])
                    1 -> Step("shows" to bits[rng.nextInt(bits.size)])
                    2 -> Step("gone" to bits[rng.nextInt(bits.size)])
                    3 -> Step("address" to bits[rng.nextInt(bits.size)])
                    4 -> Step("id" to weirdIds[rng.nextInt(weirdIds.size)], "selected" to listOf<Any?>(true, false, "true", 1, null)[rng.nextInt(5)])
                    else -> Step("id" to weirdIds[rng.nextInt(weirdIds.size)], "value" to bits[rng.nextInt(bits.size)])
                }
            }
            Describe.proved(checks, before, after)
            Describe.changes(randText(rng, 15), randText(rng, 15))
        }
        // Nonexistent ids and secret ids can never prove anything.
        for (id in listOf(-1, 4, 999, Int.MAX_VALUE, Int.MIN_VALUE)) {
            assertFalse("changed $id", Describe.proved(listOf(Step("changed" to id)), before, after))
            assertFalse("value $id", Describe.proved(listOf(Step("id" to id, "value" to "")), before, after))
            assertFalse("selected $id", Describe.proved(listOf(Step("id" to id, "selected" to true)), before, after))
        }
    }

    @Test fun `one-time codes in plain rows dialogs and titles stay hidden`() {
        val page = Seen.read(FakePhone(listOf(
            Row(1, Kind.TEXT, "Your verification code is 482910"),
            Row(2, Kind.TEXT, "Sign-in code"),
            Row(3, Kind.TEXT, "739201"),
            Row(4, Kind.TEXT, "Error: verification code 112233 expired")
        ), "Messages", "example.sms").apply {
            title = "OTP 654321"
            dialog = listOf("Confirmation code is 998877")
            selection = "Your security code is 554433"
        }, 1080, 1920)
        val listing = Describe.list(page, "", 10_000).text
        for (code in listOf("482910", "739201", "112233", "654321", "998877", "554433")) {
            assertFalse("code $code leaked in listing", code in listing)
        }
        val complaint = Describe.complaint(page.copy(rows = emptyList(), dialog = null), page)
        assertNotNull(complaint)
        assertFalse("998877" in complaint!!)
    }
}
