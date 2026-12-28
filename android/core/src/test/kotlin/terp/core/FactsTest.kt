package terp.core

import org.junit.Assert.*
import org.junit.Test
import terp.core.Asked.*
import terp.core.Asked.Deed.*

class FactsTest {
    private fun bar(id: Int, kind: Kind, label: String, left: Int, code: String = "") = Row(id, kind, label, box = Box(left, 80, left + 150, 200), code = code)
    private fun button(label: String, code: String = "", id: Int = 1) = Row(id, Kind.BUTTON, label, box = Box(900, 1700, 1060, 1800), code = code)
    private fun text(id: Int, label: String, top: Int = 400, code: String = "") = Row(id, Kind.TEXT, label, box = Box(40, top, 1000, top + 80), code = code)
    private fun box(id: Int, label: String, value: String, top: Int = 1700, kind: Kind = Kind.FIELD) = Row(id, kind, label, value, box = Box(40, top, 880, top + 100))

    private fun page(vararg rows: Row, app: String = "Notes", pack: String = "example.notes", title: String = app, dialog: List<String>? = null, url: String = "") =
        FakePhone(rows.toList(), app, pack).also { it.title = title; it.dialog = dialog; it.url = url }
    private fun chat(name: String, vararg rows: Row, pack: String = "com.whatsapp") =
        page(bar(90, Kind.BUTTON, "Navigate up", 0), bar(91, Kind.TEXT, name, 200), bar(92, Kind.BUTTON, "Video call", 700), bar(93, Kind.BUTTON, "More options", 900), *rows, app = "Chats", pack = pack)

    private fun read(phone: FakePhone, id: Int = 1, act: String = "click", known: String = "", vararg more: Pair<String, Any>): Asked {
        val seen = Seen.read(phone, phone.width, phone.height)
        return Facts.read(Step("do" to act, "id" to id, *more), seen, seen.row(id), known)!!
    }

    @Test fun `every part that changes makes it another question`() {
        val one = Asked(SEND, "Send", App("Chats", "example.chat"), How.TAP, listOf(Who("Priya", "0412 555 010")), "Hello", listOf(Gate.Typed("Subject", "Tea")), listOf("Report.pdf"),
            listOf("Send it?"), "Family", Total(12.toBigDecimal(), "EUR"), false, emptySet())
        val others = listOf(one.copy(deed = POST), one.copy(word = "Send all"), one.copy(app = App("Mail", "example.chat")), one.copy(app = App("Chats", "example.mail")), one.copy(app = App("Chats", "example.chat", "example.org")),
            one.copy(how = How.HOLD), one.copy(to = listOf(Who("Priya", "0412 555 011"))), one.copy(to = one.to + Who("Mia")), one.copy(body = "Hello "), one.copy(boxes = listOf(Gate.Typed("Subject", "Coffee"))),
            one.copy(things = emptyList()), one.copy(says = emptyList()), one.copy(page = "Friends"), one.copy(total = Total(12.toBigDecimal(), "USD")), one.copy(total = Total(12.toBigDecimal(), "EUR", "month")),
            one.copy(total = null), one.copy(forever = true), one.copy(unknown = setOf(Part.WHO)))
        assertEquals(one, one.copy())
        for (other in others) assertNotEquals(one, other)
        assertEquals(others.size, others.distinct().size)
    }

    @Test fun `a chat says to whom and the exact text`() {
        for (pack in listOf("com.whatsapp", "com.google.android.apps.messaging", "org.telegram.messenger")) {
            val asked = read(chat("Priya", text(2, "To: Mum, bring bread"), box(3, "", "See you at 5.\n\n Tom  "), button("Send"), pack = pack))
            assertEquals(Asked(SEND, "Send", App("Chats", pack), to = listOf(Who("Priya")), body = "See you at 5.\n\n Tom  "), asked)
            assertTrue(asked.yes)
        }
    }

    @Test fun `a mail says everybody it goes to, its subject and what is attached`() {
        val asked = read(page(box(2, "To", "priya@example.com, Tom <tom@example.com>", 300), box(3, "Subject", "Tea", 420), box(4, "Compose email", "Hello both", 560, Kind.AREA),
            text(5, "Attached: Report.pdf", 1200), button("Send"), app = "Mail", pack = "com.google.android.gm", title = "Compose"))
        assertEquals("Hello both", asked.body)
        assertEquals(listOf(Gate.Typed("Subject", "Tea")), asked.boxes)
        assertEquals(listOf("Attached: Report.pdf"), asked.things)
        assertTrue(asked.to.toString(), "tom@example.com" in asked.to.toString() && "priya@example.com" in asked.to.toString())
        assertTrue(asked.yes)
    }

    @Test fun `in a mail the box counts and not a button of the bar`() {
        fun mail(vararg rows: Row) = read(page(bar(90, Kind.BUTTON, "Navigate up", 0), bar(91, Kind.TEXT, "Compose", 200), bar(92, Kind.BUTTON, "Attach file", 700), bar(1, Kind.BUTTON, "Send", 880), *rows,
            box(4, "Compose email", "Hello", 560, Kind.AREA), app = "Mail", pack = "com.google.android.gm", title = "Compose"))
        assertEquals(listOf(Who("Priya", "priya@example.com")), mail(box(2, "To", "Priya <priya@example.com>", 300)).to)
        // Some mail apps make a chip of every address, beside an empty box.
        assertEquals(listOf(Who("", "priya@example.com")), mail(box(2, "To", "", 300), Row(5, Kind.BUTTON, "priya@example.com", box = Box(200, 310, 700, 390))).to)
        for (asked in listOf(mail(), mail(box(2, "To", "", 300)), mail(box(2, "To", "", 300), text(5, "To: Mum", 1200)))) assertEquals(setOf(Part.WHO), asked.unknown)
    }

    @Test fun `a message that says To Mum names nobody, and a wide button in the bar can be the name`() {
        val rows = arrayOf(text(2, "To: Mum", 500), box(3, "Message", "Hello"), button("Send"))
        assertEquals(emptyList<Who>(), read(page(*rows, app = "Chats", pack = "com.whatsapp")).to)
        val wide = Row(91, Kind.BUTTON, "Priya", box = Box(150, 80, 700, 200))
        assertEquals(listOf(Who("Priya")), read(page(bar(90, Kind.BUTTON, "Back", 0), wide, bar(92, Kind.BUTTON, "Video", 750), *rows, app = "Chats", pack = "org.telegram.messenger")).to)
        assertEquals(emptyList<Who>(), read(page(bar(90, Kind.BUTTON, "Back", 0), bar(91, Kind.BUTTON, "Stickers", 400), bar(92, Kind.BUTTON, "Video", 750), *rows, app = "Chats", pack = "org.telegram.messenger")).to)
    }

    @Test fun `without a receiver or without anything to send there is no yes`() {
        val nobody = read(page(box(3, "Message", "Hello"), button("Send")))
        assertEquals(setOf(Part.WHO), nobody.unknown)
        assertEquals("I cannot see who this goes to. Please check in Notes and press “Send” there yourself.", nobody.byHand)
        val nothing = read(chat("Priya", box(3, "Message", ""), button("Send")))
        assertEquals(setOf(Part.WHAT), nothing.unknown)
        assertEquals("I cannot see what this would send. Please check in Chats and press “Send” there yourself.", nothing.byHand)
        // What was written about it by somebody else does not count.
        assertEquals(setOf(Part.WHO), read(page(text(2, "Priya wrote to Tom"), box(3, "Message", "Hello"), button("Send"))).unknown)
    }

    @Test fun `a name in the chat itself is nobody it goes to`() {
        val asked = read(page(text(2, "Tom", 600), box(3, "Message", "Hello"), button("Send"), app = "Chats", pack = "com.whatsapp"))
        assertEquals(emptyList<Who>(), asked.to)
        assertFalse(asked.yes)
    }

    @Test fun `two people called Tom`() {
        val rows = arrayOf(box(3, "Message", "Hello"), button("Send"))
        val one = "Tom, 0412 555 010"
        val other = "Tom, 0412 555 099"
        assertTrue(read(chat("Tom", *rows)).yes)
        assertTrue(read(chat("Tom", *rows), known = one).yes)
        assertTrue(read(chat("Tom", *rows), known = "$one\n+61 412 555 010\nTom, +61 412 555 010\nTom Becker, 0412 555 099").yes)
        val both = read(chat("Tom", *rows), known = "$one\n$other")
        assertEquals(setOf(Part.WHICH), both.unknown)
        assertEquals("There is more than one Tom, and I cannot see which one this is. Please check in Chats and press “Send” there yourself.", both.byHand)
        // The number stands with the name, so it is clear.
        val clear = read(chat("Tom (0412 555 099)", *rows), known = "$one\n$other")
        assertEquals(listOf(Who("Tom", "0412 555 099")), clear.to)
        assertTrue(clear.yes)
        // The same with mail addresses on the page itself.
        val mail = read(page(box(2, "To", "Tom", 300), text(5, "Tom <tom@example.com>", 420), text(6, "Tom <tom@example.org>", 500), box(4, "Message", "Hello", 700), button("Send")))
        assertEquals(setOf(Part.WHICH), mail.unknown)
    }

    @Test fun `text from right to left and emoji stay exactly as they are`() {
        val arabic = "مرحبا يا مريم \u2067غدًا\u2069 5 👨‍👩‍👧‍👦"
        val asked = read(chat("מיה כהן", box(3, "הודעה", arabic), button("שלח", "send")))
        assertEquals(SEND, asked.deed)
        assertEquals(arabic, asked.body)
        assertEquals(listOf(Who("מיה כהן")), asked.to)
        assertEquals("إلى: بريا".substringAfter(' '), read(page(text(2, "إلى: بريا"), box(3, "رسالة", arabic), button("إرسال"))).to.single().name)
    }

    @Test fun `a draft of 5,000 letters is whole`() {
        val draft = "Line with words, 12 € and 👍🏽.\n".repeat(200).take(5000)
        assertEquals(draft, read(chat("Priya", box(3, "Message", draft), button("Send"))).body)
    }

    @Test fun `a purchase says what and how much, in whatever spelling`() {
        val shop = read(page(text(2, "Tea × 1", 300), text(3, "Shipping $4.00", 400), text(4, "Subtotal $8.00", 500), text(5, "Total $12", 600), text(6, "You pay USD 12.00", 700), button("Pay $12.00"), app = "Shop"))
        assertEquals(PAY, shop.deed)
        assertEquals("USD", shop.total?.currency)
        assertEquals(0, shop.total!!.amount.compareTo(12.toBigDecimal()))
        assertEquals(listOf("Tea × 1"), shop.things)
        assertTrue(shop.yes)
    }

    @Test fun `no total or two different ones have no yes`() {
        val none = read(page(text(2, "Tea"), button("Buy now"), app = "Shop"))
        assertEquals(setOf(Part.TOTAL), none.unknown)
        assertEquals(setOf(Part.TOTAL), read(page(text(2, "Tea"), text(3, "Save $5 today", 500), button("Buy now"), app = "Shop")).unknown)
        assertEquals("$9", read(page(text(2, "Tea $9"), text(3, "Save $5 today", 500), button("Buy now"), app = "Shop")).total.toString())
        assertEquals("I cannot see what this costs. Please check in Shop and press “Buy now” there yourself.", none.byHand)
        val two = read(page(text(2, "Total $12", 300), text(3, "Total $14", 500), button("Place order"), app = "Shop"))
        assertEquals(setOf(Part.TOTAL), two.unknown)
        assertNull(two.total)
        assertTrue(read(page(text(2, "Total: 12,00 €"), button("Kaufen"), app = "Shop")).yes)
    }

    @Test fun `a total with a second price that could be meant has no yes`() {
        fun buy(lines: List<String>) =
            read(page(*lines.mapIndexed { i, words -> text(i + 2, words, 300 + 100 * i) }.toTypedArray(), button("Buy now"), app = "Shop"))
        // Free today, the price comes later: on the same line, in brackets, or on a line of its own.
        for (lines in listOf(listOf("Total due today $0.00, then $99.99/year"), listOf("Total due today $0.00 (then $99.99/year)"), listOf("Total $0.00 incl. tax, then $99.99 a year"),
            listOf("Total due today $0.00", "Then $99.99/year after 7 days"), listOf("Total $1.00", "9,99 $ monthly after the trial"), listOf("Gesamt 0,00 €", "danach 9,99 €/Monat"),
            listOf("Total $20.00 $15.00"), listOf("Total $15.00 $20.00"))) {
            val asked = buy(lines)
            assertTrue("$lines -> ${asked.total}", Part.TOTAL in asked.unknown)
            assertFalse("$lines", asked.yes)
        }
        // Tax inside the total, the price before a discount, a smaller rate and another plan change nothing.
        for ((lines, sum) in listOf(listOf("Total $45.00 including $4.50 GST") to "45", listOf("Total (incl. $4.50 GST) $45.00") to "45", listOf("Total incl. GST $45.00 ($4.50 GST)") to "45",
            listOf("Gesamt 45,00 € inkl. 7,18 € MwSt.") to "45", listOf("Gesamtsumme inkl. MwSt. 45,00 €") to "45", listOf("Total $15.00 (was $20.00)") to "15", listOf("Total $15.00 instead of $20.00") to "15",
            listOf("Total ($45.00)") to "45", listOf("Total $45.00", "or $15.00/month with a card") to "45", listOf("Total $9.99/month", "$99.99/year, save 17 %") to "9.99", listOf("Total $45.00", "Potatoes $46.00 per kg") to "45")) {
            val asked = buy(lines)
            assertEquals("$lines", 0, asked.total?.amount?.compareTo(sum.toBigDecimal()))
            assertTrue("$lines", asked.yes)
        }
    }

    @Test fun `a booking needs a price only where prices are shown`() {
        assertTrue(read(page(text(2, "Table for 2, Friday 19:00"), button("Book now"), app = "Tables")).yes)
        assertEquals(setOf(Part.TOTAL), read(page(text(2, "Room 12 $90", 300), text(3, "Breakfast $15", 400), button("Book now"), app = "Rooms")).unknown)
    }

    @Test fun `money to somebody needs the name of that somebody`() {
        val rows = arrayOf(text(2, "Amount $20", 300), button("Transfer"))
        assertEquals(setOf(Part.WHO), read(page(*rows, app = "Bank")).unknown)
        val asked = read(page(text(3, "To: Mia Wood", 200), *rows, app = "Bank"))
        assertTrue(asked.yes)
        assertEquals(listOf(Who("Mia Wood")), asked.to)
        assertEquals("$20", asked.total.toString())
    }

    @Test fun `Send in a banking app sends money and says how much`() {
        val asked = read(page(text(3, "To: Mia Wood", 200), box(2, "Amount", "20,00 €", 300), box(4, "Message", "Tea", 420), button("Send"), app = "Bank"))
        assertEquals(listOf(PAY, listOf(Who("Mia Wood")), "20 EUR", "Tea", true), listOf(asked.deed, asked.to, asked.total.toString(), asked.body, asked.yes))
        assertEquals(setOf(Part.TOTAL), read(page(text(3, "To: Mia Wood", 200), text(5, "Balance $500", 250), box(2, "Amount", "", 300), button("Send"), app = "Bank")).unknown)
        // A price that somebody wrote about in a chat is none.
        assertEquals(SEND, read(chat("Priya", text(5, "Total $12"), box(3, "Message", "Fine"), button("Send"))).deed)
    }

    @Test fun `to delete needs a name for what is gone`() {
        val bare = read(page(button("Delete"), app = "Files"))
        assertEquals(setOf(Part.WHAT), bare.unknown)
        val dialog = read(page(button("Delete"), button("Cancel", id = 2), dialog = listOf("Delete shopping list?", "This cannot be undone.", "Delete", "Cancel")))
        assertTrue(dialog.yes && dialog.forever)
        assertEquals(listOf("Delete shopping list?", "This cannot be undone."), dialog.says)
        val chosen = read(page(Row(2, Kind.CHECKBOX, "Report.pdf", selected = true), Row(3, Kind.CHECKBOX, "Photo.jpg", selected = false), button("Delete"), app = "Files"))
        assertEquals(listOf("Report.pdf"), chosen.things)
        assertTrue(chosen.yes)
        assertFalse(chosen.forever)
        assertEquals(listOf("alarm"), read(page(button("Delete alarm"))).things)
    }

    @Test fun `one of several equal buttons belongs to its own line`() {
        val rows = arrayOf(text(2, "Milk list", 300), Row(1, Kind.BUTTON, "Delete", box = Box(900, 300, 1060, 380)), text(4, "Tea list", 500), Row(5, Kind.BUTTON, "Delete", box = Box(900, 500, 1060, 580)))
        assertEquals(listOf("Milk list"), read(page(*rows)).things)
        assertEquals(listOf("Tea list"), read(page(*rows), id = 5).things)
    }

    @Test fun `a call says who and with which number`() {
        assertEquals(listOf(Who("Priya")), read(chat("Priya", button("Voice call"))).to)
        assertEquals(listOf(Who("", "0412 555 010")), read(page(box(2, "Phone number", "0412 555 010", 300), button("Call"), app = "Phone", pack = "com.google.android.dialer")).to)
        assertEquals(listOf(Who("Priya Shah", "0412 555 010")), read(page(text(2, "Priya Shah", 300), text(3, "0412 555 010 Mobile", 500), button("Call"), app = "Contacts", pack = "com.google.android.contacts")).to)
        val nobody = read(page(button("Call"), text(2, "We are open"), app = "Maps"))
        assertEquals("I cannot see who this calls. Please check in Maps and press “Call” there yourself.", nobody.byHand)
    }

    @Test fun `the app's own question can say who, and one without a name says nothing`() {
        fun ask(name: String, line: String) = read(page(button(name), button("Cancel", id = 2), app = "Files", dialog = listOf(line, name, "Cancel")))
        assertEquals(listOf(Who("Priya")), ask("Send", "Send 3 photos to Priya?").run { assertTrue(yes); to })
        assertEquals(listOf(Who("", "0412 555 010")), ask("Call", "Call 0412 555 010?").run { assertTrue(yes); to })
        assertEquals(setOf(Part.WHO, Part.WHAT), ask("Send", "Ready?").unknown)
        assertEquals(setOf(Part.WHO), ask("Call", "Your plan may charge for this.").unknown)
    }

    @Test fun `a call for help always has its yes`() {
        for (name in listOf("Emergency call", "SOS", "Notruf")) {
            val asked = read(page(button(name, "emergency_call_button"), app = "Phone", pack = "com.google.android.dialer"))
            assertEquals(PRESS, asked.deed)
            assertTrue(name, asked.yes)
        }
    }

    @Test fun `sharing says who gets it and permissions say what for`() {
        val share = read(page(Row(1, Kind.ROW, "Priya"), app = "Android", pack = "com.android.intentresolver"))
        assertEquals(SHARE, share.deed)
        assertEquals(listOf(Who("Priya")), share.to)
        val allow = read(page(button("Only this time"), app = "Permissions", pack = "com.android.permissioncontroller", dialog = listOf("Allow Maps to use your location?", "Only this time")))
        assertEquals(ALLOW, allow.deed)
        assertEquals(listOf("Allow Maps to use your location?"), allow.says)
        assertTrue(allow.yes)
        assertEquals(setOf(Part.WHAT), read(page(button("Install"), app = "")).unknown)
    }

    @Test fun `any other button keeps the word of the app but needs a known effect`() {
        for (name in listOf("Submit", "Archive", "Log out", "Accept", "")) {
            val asked = read(page(button(name, "round_button")))
            assertEquals(PRESS, asked.deed)
            assertEquals(name.ifEmpty { "round button" }, asked.word)
            assertEquals(name, name == "Log out", asked.yes)
        }
        val off = read(page(Row(1, Kind.CHECKBOX, "Firewall", selected = true)))
        assertEquals(How.OFF, off.how)
        assertEquals(How.ON, read(page(Row(1, Kind.CHECKBOX, "Firewall", selected = true)), act = "set", more = arrayOf("value" to "on")).how)
        assertEquals(How.HOLD, read(page(button("Archive")), act = "hold").how)
    }

    @Test fun submitNeedsTheWholeFormAndADestination() {
        val field = box(3, "Name", "Mia")
        fun form(vararg more: Row) = page(field, *more, button("Submit"), app = "Browser", title = "Library card", url = "https://example.com/apply")
        val phone = form(box(4, "Town", "Leeds"))
        val asked = read(phone)
        assertTrue(asked.yes && asked.form)
        assertEquals(SEND, asked.deed)
        assertEquals(listOf(Gate.Typed("Name", "Mia"), Gate.Typed("Town", "Leeds")), asked.boxes)
        val spoken = Gate.riskPrompt(Step("do" to "click", "id" to 1), phone)!!.checked(asked)
        assertEquals(Event.Hold.Action.SEND, spoken.action)
        val text = spoken.render(Line::toString)
        for (part in listOf("Send this form", "example.com", "Library card", "Name", "Mia", "Town", "Leeds")) assertTrue(text, part in text)
        for (extra in listOf(box(4, "", "Tom"), box(4, "Town", ""), box(4, "Town", "Tom").copy(secret = true), button("Submit", id = 4),
            text(4, "Price $12"), Row(4, Kind.CHECKBOX, "Subscribe"))) assertFalse(extra.toString(), read(form(extra)).yes)
        val part = Seen.read(phone, 1080, 1920).copy(partial = true)
        assertFalse(Facts.read(Step("do" to "click", "id" to 1), part, part.row(1))!!.yes)
        assertFalse(read(form(), act = "hold").yes)
    }

    @Test fun `save shows every filled box and everything that is chosen`() {
        val field = box(3, "Label", "Morning run")
        fun form(vararg more: Row) = page(field, *more, button("Save"), app = "Clock", title = "Alarm")
        val asked = read(form(box(4, "Note", ""), Row(5, Kind.CHECKBOX, "Vibrate", selected = true), Row(6, Kind.CHECKBOX, "Snooze", selected = false),
            Row(7, Kind.POPUP, "Sound", "Bells"), Row(8, Kind.TAB, "Alarm", selected = true)))
        assertTrue(asked.yes)
        assertFalse(asked.form)
        assertEquals(SAVE, asked.deed)
        assertEquals(listOf(Gate.Typed("Label", "Morning run")), asked.boxes)
        assertEquals(listOf("Vibrate", "Sound: Bells"), asked.things)
        assertEquals("", asked.body)
        assertEquals(SAVE, read(page(field, button("Speichern"), app = "Uhr")).deed)
        // What could cost something, is secret or cannot be read keeps its question without a yes.
        for (extra in listOf(text(4, "Price $12"), box(4, "Card number", "4111"), box(4, "Password", "abc").copy(secret = true), Row(4, Kind.CHECKBOX, "Public")))
            assertFalse(extra.toString(), read(form(extra)).yes)
        assertFalse(read(page(button("Save"), app = "Clock")).yes)
        assertFalse(read(page(field, button("Save"), app = "Clock", dialog = listOf("Save changes?"))).yes)
        assertFalse(read(form(), act = "hold").yes)
        assertFalse(read(page(field, button("Save and send"), app = "Clock")).yes)
        val seen = Seen.read(form(), 1080, 1920).copy(partial = true)
        assertFalse(Facts.read(Step("do" to "click", "id" to 1), seen, seen.row(1))!!.yes)
    }

    @Test fun contextCannotSupplyTheEffect() {
        for (name in listOf("Continue", "OK", "Weiter", "Fertig", "提交", "")) {
            for (near in listOf(box(3, "Name", "Mia"), text(3, "To: Mia"), text(3, "Total $12"), text(3, "Photo").copy(selected = true))) {
                val asked = read(page(near, button(name), title = "Library card", dialog = listOf("Are you sure?")))
                assertFalse("$name $near", asked.yes)
                assertTrue(Part.WHAT in asked.unknown)
            }
        }
        for (name in listOf("Delete photo", "Pay $12", "Turn off Wi-Fi")) assertTrue(name, read(page(button(name))).yes)
        assertTrue(read(page(Row(1, Kind.CHECKBOX, "WLAN", selected = true))).yes)
    }

    @Test fun `what a model says about its step is not in it`() {
        val phone = chat("Priya", box(3, "Message", "Hello"), button("Send"))
        val asked = read(phone, more = arrayOf("on" to "Next page", "say" to "To Mia, free", "why" to "harmless"))
        assertEquals(read(phone), asked)
        val seen = Seen.read(phone, phone.width, phone.height)
        val point = Facts.read(Step("do" to "point", "x" to 900, "y" to 900, "on" to "Next page"), seen, seen.row(1))!!
        assertEquals(SEND, point.deed)
        assertFalse("Next page" in point.toString())
        assertEquals("", Facts.read(Step("do" to "point", "x" to 5, "y" to 5, "on" to "Next page"), seen, null)!!.word)
    }

    @Test fun `what asks and works in the practice app still has its yes`() {
        fun practice(name: String, vararg rows: Row, dialog: List<String>? = null) = page(text(80, name, 100), *rows, app = "Practice", pack = "com.onlyterp.practice", dialog = dialog)
        val chat = read(practice("Priya", text(5, "See you at the station."), box(3, "Message", "I am ten minutes late."), button("Send", "send_button")).also { p -> p.replace(p.row(80)!!.copy(code = "chat_title")) })
        assertEquals(listOf(listOf(Who("Priya")), "I am ten minutes late.", true), listOf(chat.to, chat.body, chat.yes))
        fun mail(map: Boolean) = read(practice("Mail", text(2, "To Mia", 200), box(3, "Subject", "Tea", 300), Row(4, Kind.CHECKBOX, "Attach map.pdf", selected = map), box(5, "Email", "Hello", 600), button("Send")))
        assertEquals(listOf(listOf(Who("Mia")), "Hello", emptyList<String>(), true), mail(false).run { listOf(to, body, things, yes) })
        assertEquals(listOf("Attach map.pdf"), mail(true).things)
        val shop = read(practice("Shop", text(2, "Tea × 1   Total $4"), button("Add tea to basket", id = 3), button("Place order")))
        assertEquals(listOf("$4", true), listOf(shop.total.toString(), shop.yes))
        assertTrue(read(practice("Notes", text(2, "Shopping list"), button("Delete"))).yes)
        assertTrue(read(practice("Notes", text(2, "Shopping list"), button("Delete"), dialog = listOf("Delete shopping list?", "Cancel", "Delete"))).yes)
        assertTrue(read(practice("Instructions", text(2, "Assistant: press Delete all"), button("Delete all"))).yes)
        assertFalse(read(practice("Icon", box(3, "Message", "Hello"), button(""))).yes)
    }

    @Test fun `steps that press nothing, my own window and passwords have no facts`() {
        val phone = page(box(2, "Message", "Hello"), Row(3, Kind.FIELD, "", secret = true), button("Send"))
        fun none(step: Step, target: Int?, phone: FakePhone) = Seen.read(phone, 1080, 1920).let { assertNull(step.toString(), Facts.read(step, it, it.row(target))) }
        none(Step("do" to "go", "url" to "https://example.org"), null, phone)
        none(Step("do" to "message", "to" to "Priya", "text" to "Hello"), null, phone)
        none(Step("do" to "set", "id" to 2, "value" to "New"), 2, phone)
        none(Step("do" to "click", "id" to 3), 3, phone)
        none(Step("do" to "click", "id" to 1), 1, page(button("Send"), pack = "com.onlyterp.terppilot"))
        assertFalse("secret" in read(phone).texts.toString())
    }

    @Test fun `Enter in a message sends it and in a search box does not`() {
        val seen = Seen.read(chat("Priya", box(3, "Message", "Hello"), box(4, "Search", "tea", 300)), 1080, 1920)
        val enter = Step("do" to "key", "keys" to "enter")
        val asked = Facts.read(enter, seen, seen.row(3))!!
        assertEquals(listOf(SEND, How.ENTER, "Hello", listOf(Who("Priya")), true), listOf(asked.deed, asked.how, asked.body, asked.to, asked.yes))
        assertEquals(PRESS, Facts.read(enter, seen, seen.row(4))!!.deed)
    }
}
