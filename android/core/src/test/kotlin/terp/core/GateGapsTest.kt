package terp.core

import org.junit.Assert.*
import org.junit.Test

class GateGapsTest {
    private val click = Step("do" to "click", "id" to 1)

    @Test fun `maps cannot swap street and unit numbers or borrow an earlier request`() {
        val phone = FakePhone()
        val request = "navigate to 12 Main Street Unit 34"
        val action = (Reflexes.read(request, phone, emptyList()) as Move.Do).steps.single()
        assertEquals("navigate", action.act)
        assertNull(Gate.risk(action, phone, spoken = request))
        assertNotNull(Gate.risk(action, phone, spoken = "navigate to 34 Main Street Unit 12"))
        assertNotNull(Gate.risk(action, phone, spoken = "$request\nnavigate to Main Plaza"))
        assertTrue(Gate.grave(action)?.contains("12 Main Street Unit 34") == true)
    }

    @Test fun `ordinary map requests stay quick with spacing and apostrophe normalization`() {
        val phone = FakePhone()
        for (request in listOf("navigate to King’s   Cross", "navigate to ‘King’s  Cross’", "walk home")) {
            val action = (Reflexes.read(request, phone, emptyList()) as Move.Do).steps.single()
            assertEquals("navigate", action.act)
            assertNull(request, Gate.risk(action, phone, spoken = request))
        }
    }

    @Test fun `a long query the user did not give needs a yes`() {
        val phone = FakePhone(listOf(Row(1, Kind.FIELD, "Search")))
        val step = Step("do" to "set", "id" to 1, "value" to "show me where the old green bridge stood")
        assertNotNull(Gate.risk(step, phone, spoken = "search"))
        assertNotNull(Gate.risk(step, phone, spoken = "search show"))
        assertNull(Gate.risk(step, phone, spoken = "search where the old green bridge stood"))
    }

    @Test fun `only the requested subdomain may open without a question`() {
        val url = "https://mia.example.org"
        assertNotNull(Gate.address(url, "open example"))
        assertNull(Gate.address(url, "open mia"))
    }

    @Test fun `one serious line in a dialog is enough to ask`() {
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Next")))
        phone.dialog = listOf("Account details", "Your changes will be lost")
        assertNotNull(Gate.risk(click, phone))
        phone.dialog = listOf("Account details", "Choose a color")
        assertNull(Gate.risk(click, phone))
    }

    @Test fun `a harmless label does not overrule the button hint`() {
        val button = Row(1, Kind.BUTTON, "Next")
        assertNotNull(Gate.risk(click, FakePhone(listOf(button.copy(hint = "Delete note")))))
        assertNull(Gate.risk(click, FakePhone(listOf(button.copy(hint = "More details")))))
    }

    @Test fun `replacing a draft just over the length limit needs confirmation`() {
        val step = Step("do" to "set", "id" to 1, "value" to "Short")
        fun replace(size: Int) = Gate.risk(step, FakePhone(listOf(Row(1, Kind.AREA, "Notes", "x".repeat(size)))))
        assertNull(replace(1500))
        assertNotNull(replace(1501))
    }

    @Test fun `a password field keeps the previous draft out of the question`() {
        val phone = FakePhone(listOf(Row(1, Kind.BUTTON, "Send")))
        val draft = Gate.Typed("Message", "Meet Mia")
        assertTrue(draft.text in Gate.risk(click, phone, draft)!!)
        phone.rows += Row(2, Kind.FIELD, "Password", secret = true)
        assertFalse(draft.text in Gate.risk(click, phone, draft)!!)
    }

    @Test fun `the user part of a web address always needs confirmation`() {
        assertNotNull(Gate.address("https://mia@example.org", "open example"))
        assertNull(Gate.address("https://example.org", "open example"))
    }

    private fun page(text: String, name: String, tongue: List<String> = listOf("en")): String? {
        val rows = listOf(Row(1, Kind.BUTTON, name, web = true), Row(2, Kind.TEXT, text, web = true), Row(3, Kind.BUTTON, "Go back", web = true))
        val phone = object : Screen by FakePhone(rows, "Browser", "example.browser") { override val tongue = Tongue(tongue) }
        return Gate.risk(click, phone, spoken = "what does it say here?")
    }

    @Test fun `a page can ask as a dialog does, and its yes needs a yes`() {
        for (text in listOf("Are you sure you want to delete your account?", "Delete account? You will not see your photos again.", "Send $50.00 to Mia?", "Do you want to cancel your subscription?",
            "We are sorry to see you go. Do you really want to close your account?", "This will permanently erase all photos.", "This action cannot be undone."))
            for (name in listOf("Yes", "Yes, I'm sure", "Continue", "OK", "Next", "Done")) {
                val question = page(text, name)
                assertNotNull("$text $name", question)
                assertEquals("$text $name", 1, question!!.lines().count { it == text })
            }
        for ((language, text, name) in listOf(Triple("de", "Möchten Sie Ihr Konto wirklich löschen?", "Ja"), Triple("fr", "Supprimer votre compte ?", "Continuer"), Triple("es", "¿Seguro que quieres eliminar tu cuenta?", "Sí"),
            Triple("it", "Questa operazione non può essere annullata.", "Avanti"), Triple("ja", "アカウントを削除しますか？", "はい")))
            assertNotNull(text, page(text, name, listOf(language)))
        // Of a long text only the sentence that asks, and in one line.
        val long = page("Your plan has many parts. ".repeat(20) + "Do you want to\ndelete your account? " + "Read it all. ".repeat(20), "Continue")!!
        assertTrue(long, "Do you want to delete your account?" in long.lines() && "many parts" !in long)
        for (name in listOf("Go back", "Go home", "Cancel", "No", "Not now", "Show details")) assertNull(name, page("Delete account? This cannot be undone.", name))
    }

    @Test fun `what is asked can stand in two lines, in the title, or behind other words`() {
        fun asks(name: String, vararg texts: String, title: String = "Browser", tongue: List<String> = listOf("en"), dialog: Boolean = false): Boolean {
            val phone = FakePhone(listOf(Row(1, Kind.BUTTON, name, web = !dialog)) + if (dialog) emptyList() else texts.mapIndexed { i, text -> Row(2 + i, Kind.TEXT, text, web = true) }, "Browser", "example.browser")
            phone.title = title
            if (dialog) phone.dialog = texts.toList() + name
            return Gate.risk(click, object : Screen by phone { override val tongue = Tongue(tongue) }, spoken = "what does it say here?") != null
        }
        for (name in listOf("Yes", "Continue", "OK", "I understand", "Got it", "Yes, I'm sure")) {
            assertTrue(name, asks(name, "Are you sure?", "This will delete your account and all of your data."))
            assertTrue(name, asks(name, "Are you sure?", "Your photos", "2 albums", "All of them", "Delete account"))
            assertTrue(name, asks(name, "Your account will be deleted."))
            assertTrue(name, asks(name, "If you continue, your account will be deleted."))
            assertTrue(name, asks(name, "All of your data will be gone.", title = "Delete account"))
            assertTrue(name, asks(name, "Delete account", "Your photos"))
        }
        assertTrue(asks("Continue", "Tap Continue to delete your account."))
        for (text in listOf("Do you want to block Mia?", "Are you sure you want to leave the group?", "Do you want to reset your phone?", "Would you like to subscribe?", "Do you really want to submit your answers?", "Would you like to call Mia?", "Shall we charge your card?",
            "Do you want to replace the file?", "Do you want to end your membership?", "Do you want to transfer $50 to Mia?", "Do you want to forget this network?", "Hey Mia, are you sure you want to block Tom?", "Before you go: do you want to leave the group?",
            "Do you want to learn more and delete your account?", "You are about to leave the group.")) for (name in listOf("Yes", "Continue")) for (dialog in listOf(false, true)) assertTrue("$dialog $text $name", asks(name, text, dialog = dialog))
        for ((language, text, name) in listOf(Triple("de", "Soll die Datei gelöscht werden?", "Ja"), Triple("de", "Ihr Konto wird gelöscht.", "OK"), Triple("fr", "Le compte sera supprimé.", "OK"), Triple("es", "Se eliminará la cuenta.", "Aceptar"), Triple("pt", "A conta será excluída.", "OK"),
            Triple("it", "Il contatto verrà eliminato.", "OK"), Triple("nl", "Het account wordt verwijderd.", "OK"), Triple("pl", "Kontakt zostanie usunięty.", "Tak"), Triple("sv", "Kontakten raderas.", "OK"), Triple("tr", "Kişi silinsin mi?", "Evet"),
            Triple("ru", "Контакт будет удалён.", "ОК"), Triple("ko", "연락처를 삭제하시겠습니까?", "예"), Triple("zh", "要删除此联系人吗？", "是"), Triple("id", "Hapus kontak?", "Ya"))) for (dialog in listOf(false, true))
            assertTrue("$dialog $text", asks(name, text, tongue = listOf(language), dialog = dialog))
        // Ordinary pages and dialogs. Nothing of this is new.
        for (text in listOf("Do you want to learn how to delete files?", "Do you share your car?", "Would you like to share your thoughts?", "You will learn how to delete files.", "Your order will be sent on Monday.")) for (name in listOf("Yes", "Continue")) assertFalse("$text $name", asks(name, text))
        for (text in listOf("Do you want to continue watching?", "Are you still there?", "Would you like a tour?", "Your changes will be kept.", "The page will reload.",
            "The bus will leave at 9:10.", "It will end soon.", "Your phone will vibrate.")) for (name in listOf("Yes", "Continue", "OK")) for (dialog in listOf(false, true))
            assertFalse("$dialog $text $name", asks(name, text, dialog = dialog))
        for ((language, text, name) in listOf(Triple("de", "Möchten Sie fortfahren?", "Ja"), Triple("fr", "Votre photo sera enregistrée.", "OK"), Triple("es", "Se guardará la foto.", "Aceptar"), Triple("it", "La foto verrà salvata.", "OK"), Triple("pl", "Czy chcesz kontynuować?", "Tak"), Triple("zh", "是否继续？", "是")))
            for (dialog in listOf(false, true)) assertFalse("$dialog $text", asks(name, text, tongue = listOf(language), dialog = dialog))
        assertFalse(asks("Yes", "Are you sure?", "You picked blue."))
        assertFalse(asks("Yes", "Was this helpful?", "Delete your account", "Open the settings.", title = "Delete your account - Help"))
        assertFalse(asks("Save", "Delete account", "Name"))
        assertFalse(asks("Next", "How to delete your account", "Open the settings."))
    }

    @Test fun `a page that only tells about such things is used as before`() {
        for (text in listOf("How do I delete my account?", "Can I cancel my order?", "Did you send the parcel?", "Which tool removes the screw?", "What to do before you sell your phone?", "Forgot to pay?",
            "How to delete a photo", "Install guide", "Your order was sent", "Do you want to go on?", "Free delivery over $50", "Free forever", "Permanently low prices", "Your photos can be deleted later in Settings.", "Welcome to the new look"))
            for (name in listOf("Continue", "Next", "Yes", "OK", "Done")) assertNull("$text $name", page(text, name))
        assertNull(page("Wie kann ich mein Konto löschen?", "Weiter", listOf("de")))
    }
}
