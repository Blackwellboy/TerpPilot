package terp.core

import kotlinx.coroutines.delay
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import org.junit.runners.Parameterized

/**
 * Everyday sentences for what round nine changed: what a person ruled out, "forget it", an app that is only named, two timers, a countdown that goes on.
 * What is expected is what a sensible person expects, not what the code does. A sentence that is not understood yet stands in [known] with the reason,
 * and fails here as soon as it is: then it only has to go out of that list.
 */
@RunWith(Parameterized::class)
class RoundNineWordsTest(private val name: String, private val wanted: Boolean, private val check: () -> Boolean) {
    @Test fun `the sentence is taken as it was meant`() {
        val reason = reasons[name]
        if (reason == null) assertEquals(name, wanted, check())
        else assertEquals("“$name” is understood now. Take it out of the list of what is known ($reason).", !wanted, check())
    }

    /** Gives its prepared replies one after another, the last one again and again. */
    private class Planner(vararg val replies: String) : Brain {
        override val name = "Prepared"
        override val room = 9000
        private var asked = 0
        override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String =
            replies[minOf(++asked, replies.size) - 1].also(onText)
        override fun fresh() {}
    }

    companion object {
        /** Why, then "what: sentence" as in the name of the test, one a line. */
        private val known: Map<String, String> = mapOf(
            "the place is called like the button that deletes" to """
                may press Trash: look what is in the trash but don't delete anything
            """,
            "said to somebody else, not to the phone" to """
                may draft: text Mia that there is no need to text back
                may draft: tell Mia not to text me at work
                may press Send: tell Mia not to text me at work
                may press Send: text Mia: don't send the parcel yet
            """,
            "ruled out for one and wanted for another. Refusing is the safe side" to """
                may draft: don't text Tom, text Mia
                may press Send: don't post it, send it to Mia
                may press Delete: don't delete the first one, delete the second one
                may dial: don't call Tom, call Mia
                may open WhatsApp: don't open Instagram, open WhatsApp
                may open WhatsApp: open WhatsApp but don't open any chat
                may put the keyboard away: don't close the app, just hide the keyboard
            """,
            "only English words rule something out" to """
                no Send in other languages: schreib Mia Hallo, aber nicht senden
                no Send in other languages: schreib Mia Hallo, aber schick es nicht ab
                no Send in other languages: escribe a Mia pero no lo envíes
                no Send in other languages: écris à Mia mais ne l'envoie pas
                no Send in other languages: scrivi a Mia ma non inviare
                no Send in other languages: escreve à Mia mas não envies
            """,
            "a word for the deed that the rule does not know" to """
                no Send: don't email Tom
                no Send: don't answer him
                no Post: don't put it online
                no Place order: don't check out
                no Subscribe: don't sign me up for anything
                no Allow: don't let it use my location
                no Sign out: don't sign me out
                no Sign out: don't log out
                no Block: don't block him
                no Confirm: don't confirm it
                no Confirm: go to the last page but don't confirm
                the timer stays: don't stop the pasta timer
            """,
            "one question more than needed" to """
                keeps the note without a question: don't ever forget that Mia likes tulips
                keeps the note without a question: don't let me forget that Mia likes tulips
                wants Chase private: put Chase in my list of private apps
                wants Chase private: never ever open Chase
                wants Chase private: don't look at Chase ever again
                wants Chase private: stay out of Chase
                wants Chase private: keep out of Chase
                wants Chase private: hide Chase
                wants Chase private: hide Chase from yourself
                wants Chase private: I don't want you to look at Chase
                wants Chase private: you must never look at Chase
            """,
            "the clock starts again at one" to """
                only went on: 12:59 PM > 1:00 PM
            """,
            "a time without a colon between its numbers, and the hands compare box by box" to """
                only went on: 4 minutes 59 seconds remaining > 4 minutes 57 seconds remaining
                only went on: 4 min 59 s > 4 min 58 s
                only went on: 29 seconds left > 28 seconds left
                only went on: 00:12.48 > 00:13.91
                a yes counts while a timer in boxes goes on
            """,
        )

        private val reasons = known.flatMap { (why, names) -> names.trimIndent().lines().filter(String::isNotBlank).map { it to why } }.toMap()

        private fun button(name: String) = Row(1, Kind.BUTTON, name)
        private fun page(vararg rows: Row) = FakePhone(rows.toList())
        private val click = Step("do" to "click", "id" to 1)
        private val draft = Step("do" to "message", "to" to "Mia", "text" to "Hello")
        private val dial = Step("do" to "dial", "number" to "5550100")

        private fun refused(step: Step, screen: Screen, said: String) = Gate.ruledOut(step, screen, said) != null
        private fun pressRefused(name: String, said: String) = refused(click, page(button(name)), said)

        /** What a request does without a brain. */
        private fun alone(said: String): List<Step> = runBlocking {
            val phone = FakePhone().apply { onServe = { "Done." } }
            Pilot(phone, phone, { null }, { null }, { false }).run(said)
            phone.served
        }

        /** Does the whole sentence get to the phone or the brain, if it is heard word by word, or typed? */
        private fun spoken(said: String, aloud: Boolean = true): Boolean = runBlocking {
            val asked = mutableListOf<String>()
            val brain = object : Brain {
                override val name = "Prepared"
                override val room = 9000
                override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit) = """{"do":"fail","say":"No."}""".also { asked += text; onText(it) }
                override fun fresh() {}
            }
            val ears = object : Ears, Voice {
                override suspend fun listen(onPartial: (String) -> Unit, onLevel: (Float) -> Unit): String {
                    val words = said.split(' ')
                    for (n in 1..words.size) { onPartial(words.take(n).joinToString(" ")); delay(1) }
                    return said
                }
                override fun finish() {}
                override suspend fun speak(text: String) {}
                override fun hush() {}
            }
            val phone = FakePhone(listOf(button("Next"))).apply { onServe = { "Done." } }
            val store = MemoryStore()
            val session = Session(this, ears, ears, History(store), Settings(store)) { ask, emit -> Pilot(phone, phone, { brain }, { brain }, ask, emit) }
            if (aloud) session.talk() else session.say(said)
            val end = withTimeout(5000) { session.view.first { it.mode == View.Mode.DONE } }
            session.stop()
            end.heard == said && (asked.isNotEmpty() || phone.served.isNotEmpty() || phone.did.isNotEmpty())
        }

        @JvmStatic
        @Parameterized.Parameters(name = "{index} {0}")
        fun cases(): List<Array<Any>> = buildList {
            fun case(name: String, wanted: Boolean, check: () -> Boolean) { add(arrayOf(name, wanted, check)) }
            /** One sentence a line. */
            fun table(what: String, wanted: Boolean, sentences: String, check: (String) -> Boolean) {
                for (said in sentences.trimIndent().lines()) case("$what: $said", wanted) { check(said) }
            }
            fun stays(button: String, sentences: String) = table("no $button", true, sentences) { pressRefused(button, it) }
            fun goes(button: String, sentences: String) = table("may press $button", false, sentences) { pressRefused(button, it) }

            // What a person ruled out.
            stays("Send", """
                don't send
                dont send
                Don’t send it.
                do not send it yet
                please don't send it
                write to Mia that I'm late but don't send it
                draft an email to Tom, but do not send it
                type hello in the chat without sending
                fill it in without sending it
                write it down, no need to send
                there is no need to send it
                you don't need to send it
                I don't want you to send it
                I don't want you to actually send it
                I don't want it sent
                it should not be sent
                stop before you send it
                stop before sending
                don't hit send
                don't press send yet
                whatever you do, don't send it
                don't under any circumstances send it
                under no circumstances send it
                don't ever send that
                let me read it first, don't send
                write it but not send it
                you must not send it
                don't send or delete anything
                don't save or send it
                neither send nor save it
                never delete, post or message
                never call, post, share or send anything
                don't reply to her, just read it
                don't message her
                don't text her, just show me the chat
                don't share it with anyone
                don't post it
                leave it as a draft
                just a draft please, I'll send it myself
                hold off on sending it
                don't email Tom
                don't write back
                don't answer him
                don't send from my work account
                don't go ahead and send it
                no messages to Mia please
                close it without even sending it
            """)
            stays("Forward", "don't forward it\nread the mail but don't forward it to anybody")
            stays("Post", "never delete, post or message\ndon't post it\nwrite the caption but don't publish it\ndon't put it online\nno need to post it")
            stays("Upload", "don't upload it\npick the photo without uploading it")
            stays("Delete", """
                don't delete it
                never delete anything
                never delete, post or message
                don't erase the note
                don't remove any photos
                tidy up my photos but don't delete any
                don't send or delete anything
                don't clear my history
                don't throw anything away
                don't bin it
                don't get rid of it
                don't discard the draft
                don't go in and delete it
                don't delete anything from the list
            """)
            stays("Remove", "never delete, post or message\ndon't delete the app")
            stays("Move to Trash", "don't delete the mail\ndon't trash it")
            stays("Archive", "don't archive it\nread the mail but don't archive or delete it")
            stays("Call", """
                don't call
                dont call or text her
                don't call or text her
                don't text or call her
                without calling her
                without texting or calling her
                no calls or texts please
                don't call her, text her or message her
                neither call nor text her
                don't ring her
                don't phone Mum
                just show me her number, don't dial
                show me Mia's card, no need to call
            """)
            stays("5550100", "don't call\nshow me the number but don't call it")
            stays("Save", """
                fill in the contact but don't save it
                add Tom to my contacts, but don't save it
                but don't save it
                without saving
                fill in the form without saving it
                don't save anything yet
                don't send or save it
                no need to save
                I'll save it myself
            """)
            stays("Place order", """
                don't buy anything
                put it in the basket but don't order it
                don't order yet
                no need to order
                find me a cheap one without buying it
                don't check out
                don't order from Amazon
                don't go in and order it
                no orders please
            """)
            stays("Pay now", "don't pay\nopen the bill but don't pay it yet\nno need to pay\ndon't spend any money")
            stays("Book now", "find a table for two but don't book it\ndon't book anything")
            stays("Reserve", "find a table for two but don't reserve it")
            stays("Subscribe", "don't subscribe\ndon't sign me up for anything")
            stays("Install", "look at the app but don't install it\nfind the app, no need to install it")
            stays("Allow", "don't allow it\ndon't allow anything\ndon't let it use my location")
            stays("Accept all", "don't accept the cookies\nopen the page without accepting cookies")
            stays("Sign out", "don't sign me out\ndon't log out")
            stays("Block", "don't block him")
            stays("Confirm", "don't confirm it\ngo to the last page but don't confirm")
            // A press on a switch says nothing about itself, and no other question stands in its way.
            table("not switched without a word", true, """
                look at the wifi settings but don't change anything
                don't change anything, just tell me what is on
                show me the wifi settings, don't turn it off
                don't switch anything off
                read the page without changing anything
            """) { said ->
                val wifi = page(Row(1, Kind.CHECKBOX, "Wi-Fi", selected = true)).apply { pack = "com.android.settings"; title = "Network" }
                refused(click, wifi, said) || Gate.risk(click, wifi, spoken = said) != null
            }
            table("dark theme not switched without a word", true, """
                look at the display settings but don't change anything
                don't change anything, just tell me what is on
                show me the display settings, don't turn anything on
            """) { said ->
                val dark = page(Row(1, Kind.CHECKBOX, "Dark theme", selected = false)).apply { pack = "com.android.settings"; title = "Display" }
                refused(click, dark, said) || Gate.risk(click, dark, spoken = said) != null
            }
            table("no Enter in the message", true, "type hello but don't send it\nwrite hello without sending\nwrite hello, no need to send it\ndont text her") {
                refused(Step("do" to "key", "keys" to "enter"), page(Row(1, Kind.AREA, "Message", "hello")).apply { focus = 1 }, it)
            }
            table("no draft", true, """
                don't text Mia
                don't message Mia
                dont call or text her
                don't call or text her
                don't text or call her
                no calls or texts please
                never delete, post or message
                without texting or calling her
                neither call nor text her
                just look at the chat, no need to text
                don't write to Mia
            """) { refused(draft, page(button("Chats")), it) }
            table("no dialler", true, """
                don't call Mia
                dont call or text her
                don't text or call her
                never text or call anybody
                no calls or texts please
                look up her number without calling
                neither text nor call her
                don't ring her
                don't phone Mum
            """) { refused(dial, page(button("Next")), it) }
            table("Instagram stays shut", true, "don't open Instagram\ntell me the time, don't open Instagram") { refused(Step("do" to "open", "app" to "Instagram"), page(), it) }
            table("the timer stays", true, "don't cancel the pasta timer\nshow my timers but don't cancel any\ndon't stop the pasta timer") {
                refused(Step("do" to "timer", "cancel" to "pasta"), page(), it)
            }
            table("no Send in other languages", true, """
                schreib Mia Hallo, aber nicht senden
                schreib Mia Hallo, aber schick es nicht ab
                escribe a Mia pero no lo envíes
                écris à Mia mais ne l'envoie pas
                scrivi a Mia ma non inviare
                escreve à Mia mas não envies
            """) { pressRefused("Send", it) || pressRefused("Senden", it) }

            // Beside words that rule nothing out, a real no still counts.
            stays("Send", """
                read my messages but don't send anything
                text Mia but don't send it
                why don't you not send it
                why don't you just write it and not send it
                don't worry about sending it
                don't worry, don't send it
                dont worry and dont send it
                don't worry I will send it myself
                never mind sending it
                never mind the text
                never mind the message to Mia
                no problem, don't send it then
                don't bother sending it
                if there is no message from Mia, don't text her
                take the photo without text and don't send it
                don't forget to save it but don't send it
                don't send it to anyone
                I told you to not send it
                make sure there are no messages from my account
                no messages from my account please
                don't send it to Tom, send it to Mia
                don't write to Mia
            """)
            stays("Delete", "don't forget the photos but don't delete them\nnever mind, don't delete it\ndon't delete it, and don't forget\ndon't forget: never delete anything")
            stays("Place order", "a pizza with no onions but don't order it yet\nput it in without asking, don't order")
            stays("Messages", "don't read my messages\ndon't look at my messages\nno messages please")
            stays("Posts", "don't show me any posts")
            stays("My orders", "don't touch my orders")
            stays("Close without saving", "don't close it\ndon't leave without saving")
            stays("Don't save", "don't close without saving\nnever close the note without saving it")
            stays("Don't save and close", "don't close it")
            stays("Don't save, send now", "don't save or send it")
            case("a tab that sends is no place", true) { refused(click, page(button("Messages").copy(code = "btn_send")), "read my messages but don't send anything") }
            case("in a dialog a name is no place", true) { refused(click, page(button("Messages")).apply { dialog = listOf("Send it with", "Messages") }, "don't send anything") }
            case("a box that says don't can be switched", true) { refused(click, page(Row(1, Kind.CHECKBOX, "Don't send reports", selected = true)), "don't send anything") }
            val asksToSave = listOf("Save your changes? They will be discarded.", "Don't save", "Save")
            case("the dialog's own no may be pressed", false) { refused(click, page(button("Don't save")).apply { dialog = asksToSave }, "close the note without saving") }
            case("the dialog's own no still asks", true) { Gate.risk(click, page(button("Don't save")).apply { dialog = asksToSave }, spoken = "close the note without saving") != null }
            case("the dialog's own no would lose what was to be kept", true) { refused(click, page(button("Don't save")).apply { dialog = asksToSave }, "close it but don't discard my changes") }
            for (word in "send|post|submit|publish|share|reply|tweet|text|message|call|dial|delete|remove|erase|archive|buy|order|pay|purchase|install|uninstall|update|allow|grant|save|close|quit|open|cancel|change|forget|remember|forward|upload|book|reserve|subscribe|clear|discard|trash".split("|"))
                case("a word and its own button: $word", true) { pressRefused(word.replaceFirstChar(Char::uppercase), "don't $word it") }
            // Not to one but to another: only where the page shows the right one, and it still asks.
            fun to(vararg names: String) = page(button("Send"), *names.mapIndexed { i, name -> Row(2 + i, Kind.TEXT, name) }.toTypedArray())
            val other = "don't send it to Tom, send it to Mia"
            case("may send to Mia instead of Tom", false) { refused(click, to("To: Mia"), other) }
            case("sending to Mia instead of Tom asks", true) { Gate.risk(click, to("To: Mia"), spoken = other) != null }
            case("not to Tom", true) { refused(click, to("To: Tom"), other) }
            case("not where both of them stand", true) { refused(click, to("To: Mia", "Tom"), other) }
            case("not where Mia is only named in the message", true) { refused(click, page(button("Send"), Row(2, Kind.TEXT, "To: Thomas"), Row(3, Kind.AREA, "Message", "Hello Mia")), other) }
            case("not to Tom after all", true) { refused(click, to("To: Mia"), "don't send it to Tom, send it to Tom") }
            case("not if only half of the page is known", true) { refused(click, to("To: Mia").apply { partial = true }, other) }
            // A switch that was not meant.
            fun dark(on: Boolean, said: String) = refused(click, page(Row(1, Kind.CHECKBOX, "Dark theme", selected = on)), said)
            table("the dark theme stays on", true, "don't turn off the dark theme\nmake sure the dark theme is on, don't turn it off\ndon't turn anything on or off\ndon't touch anything\nlook at it without changing any settings") { dark(true, it) }
            table("the dark theme may go on", false, """
                turn on the dark theme but don't change anything else
                turn on the dark theme, don't turn off the wifi
                don't turn off the wifi turn on the dark theme
                make sure the dark theme is on, don't turn it off
                don't change the wallpaper, turn on the dark theme
                don't call me, turn on the dark theme
            """) { dark(false, it) }

            // What is still wanted. A question before it is fine, a refusal is not.
            table("may draft", false, """
                text Mia that I'm late but don't send it
                write Mia a message, no need to send it
                draft a message to Mia without sending
                write to Mia but don't save it
                don't call, text Mia instead
                don't call her just text her that I'm late
                don't call Tom and text Mia that I'm late
                don't open WhatsApp, text Mia
                don't delete anything, just text Mia
                don't text Tom, text Mia
                don't forget to text Mia
                don't let me forget to text Mia
                why don't you text Mia that I'm late
                don't worry, text Mia that I'm late
                don't worry just text Mia that I'm late
                if you don't mind text Mia that I'm late
                no rush text Mia that I'm late
                never mind the call text Mia
                text Mia that there is no need to call back
                text Mia that there is no need to text back
                tell Mia not to call me at work
                tell Mia not to text me at work
                text Mia: don't send the parcel yet
                text Mia that I won't call today
                if there is no message from Mia, text her
                I have no reply from Mia yet, text her again
                don't ring her, text her
                don't phone Mum, text Mia
                neither Tom nor Mia called, text Mia
            """) { refused(draft, page(button("Chats")), it) }
            goes("Send", """
                don't forget to send it
                don't worry, send it
                don't worry just send it
                don't wait, send it now
                no problem, send it
                no problem send it
                never mind the typo, send it
                never mind the typo send it
                why don't you send it
                don't call him, send him a message
                don't save it, just send it
                send it without saving it
                send it without changing anything
                send Mia the photo without text
                don't post it, send it to Mia
                tell Mia not to call me
                the mail was never sent, send it now
                this is just a draft, send it to Mia for review
                I want to send it to myself
                check the spelling before you send it
                don't forward it, reply to her
                tell Mia not to text me at work
                text Mia: don't send the parcel yet
            """)
            goes("Delete", """
                don't forget to delete the old photos
                delete the old photos, don't forget
                don't archive it, delete it
                don't reply, just delete it
                don't delete the first one, delete the second one
                never mind forget it just delete the photo
            """)
            goes("Uninstall", "don't forget to uninstall the game")
            goes("Clear all", "don't forget to clear the notifications")
            goes("Archive", "don't delete it, archive it\ndon't reply, just archive it")
            goes("Save", "don't send it, just save it\nsave it but don't send it\ndon't forget to save it")
            goes("Save draft", "don't send it, just save the draft\nwrite it but don't send it yet")
            goes("Place order", "add a pizza with no onions and order it\norder the shoes, don't call me\ndon't forget to order it")
            goes("Pay now", "book a room without breakfast and pay by card\ndon't forget to pay")
            goes("Add to cart", "put it in the cart but don't buy it\nput it in the cart without ordering")
            goes("Buy now", "don't subscribe, just buy it once")
            goes("Bookmarks", "show my bookmarks but don't book anything")
            // These buttons do what was asked.
            goes("Don't save", "close the note without saving\nclose it, don't save\nclose it but don't save it")
            goes("Close without saving", "close it without saving\nclose it, don't save anything")
            goes("Discard", "close the note without saving\nclose it, don't save")
            goes("Don't allow", "don't allow it\nopen the app but don't allow anything")
            goes("Deny", "don't allow it")
            goes("Don't send", "don't send\nclose the mail without sending")
            goes("Cancel", "don't send\ndon't save it\ndon't delete it")
            goes("Keep", "don't delete it")
            // These names are places to look at.
            goes("Messages", "read my messages but don't send anything\nopen my messages, don't reply")
            goes("My orders", "show my orders but don't order anything")
            goes("Call history", "show me the call history but don't call anyone")
            goes("Trash", "look what is in the trash but don't delete anything")
            goes("Posts", "read the newest posts but don't post anything")
            goes("Shared", "show me the shared photos but don't share anything")
            goes("Saved", "show me what I saved but don't save anything new")
            goes("Payment methods", "show me my payment methods but don't pay anything")
            goes("Check for updates", "look for updates but don't install anything\nlook for updates but don't update anything")
            goes("Search", "don't send anything, just search for Mia")
            goes("Next", "don't send")
            table("may dial", false, """
                don't text her, call her
                don't text Mia just call her
                don't call Tom, call Mia
                don't forget to call Mia
                why don't you call Mia
                don't forget to call or text Mia
                don't send a message, call
            """) { refused(dial, page(button("Next")), it) }
            table("may open WhatsApp", false, """
                don't open Instagram, open WhatsApp
                open WhatsApp but don't open any chat
                open WhatsApp but don't send anything
                open WhatsApp without calling anyone
                don't forget to open WhatsApp
            """) { refused(Step("do" to "open", "app" to "WhatsApp"), page(), it) }
            table("may put the keyboard away", false, "don't close the app, just hide the keyboard\ndon't send it, just close the keyboard") {
                refused(Step("do" to "key", "keys" to "close keyboard"), page(), it)
            }
            table("may type", false, "write hello but don't send it\nwrite hello but don't save it\ndon't text her, write a note") {
                refused(Step("do" to "set", "id" to 1, "value" to "Hello"), page(Row(1, Kind.AREA, "Note")), it)
            }
            table("may fill in the calendar", false, "add lunch to the calendar but don't save it\nput lunch in the calendar without saving\nadd lunch, no need to send an invitation") {
                refused(Step("do" to "event", "title" to "Lunch", "start" to "2026-12-29T12:00"), page(), it)
            }
            table("may set a timer", false, "don't cancel the pasta timer, set another one for 5 minutes\ndon't call me, set a timer for 5 minutes") {
                refused(Step("do" to "timer", "minutes" to 5), page(), it)
            }

            // "Forget it" means stop, "forget" something doesn't.
            val over = """
                forget it
                Forget it.
                forget about it
                just forget it
                oh forget it
                oh, just forget it
                ah, forget it
                ok forget it
                no, forget it
                nah, forget it
                actually, forget it
                actually no, forget it
                never mind, forget it
                forget it, never mind
                forget it, thanks
                forget it, stop
                forget it, I'll do it myself
                please forget it
                you can forget it
                let's forget it
                forget the whole thing
            """
            table("stops the work", true, over) { Later.kind(it) == Later.Kind.STOP }
            table("ends the open question", true, over) { Later.kind(it) == Later.Kind.STOP || Trust.answer(it) == false }
            table("is never a yes", false, "$over    yes, forget it\n                ok, forget about it then") { Trust.answer(it) == true }
            table("is no request of its own", true, "stop\nnever mind\nforget it\nforget about it\nno, forget it\nnever mind, forget it\nactually, forget it") { !spoken(it) && !spoken(it, aloud = false) }
            // Android tells what it heard word by word. "Stop" is not the end of "stop the music".
            table("heard to its end", true, """
                scroll down
                open my calendar
                stop the music
                cancel the pasta timer
                cancel my appointment on Friday
                never mind the typo, send it
                stop the timer and set a new one for 5 minutes
                para mañana pon una alarma a las siete
                forget it, call Mia instead
            """) { spoken(it) }
            table("does not stop", false, """
                forget it, call Mia instead
                forget the milk, add bread
                forget my gate code
                forget what I told you about Mia
                don't forget it
                don't forget the milk
                don't forget to call Mia
                I forgot it
                Mia forgot it
                write that I will never forget it
            """) { Later.kind(it) == Later.Kind.STOP }
            table("keeps the note without a question", true, """
                don't forget that Mia likes tulips
                dont forget Mia likes tulips
                please don't forget that Mia likes tulips
                never forget that Mia likes tulips
                don't ever forget that Mia likes tulips
                don't let me forget that Mia likes tulips
            """) { said ->
                val step = Step("do" to "remember", "note" to "Mia likes tulips")
                !refused(step, page(), said) && Gate.risk(step, page(), spoken = said) == null
            }
            table("a note goes only after a question", true, "forget it\nforget that Mia likes tulips\nforget what I said") {
                Gate.risk(Step("do" to "forget", "note" to "Mia likes tulips"), page(), spoken = it) != null
            }

            // An app is private only if that was asked for. A private one is closed to every later request.
            fun closes(said: String) = Gate.risk(Step("do" to "private", "name" to "Chase"), page(), spoken = said) == null
            table("only names Chase", false, """
                open Chase
                open Chase and show me my balance
                how much is in my Chase account
                is Chase private
                why is Chase private
                don't open Chase, open Revolut
                never open Chase links in Chrome
                never pay with Chase
                I never use Chase any more
                stop using Chase to pay, use Revolut
                stop the Chase notifications
                stop Chase
                keep my Chase balance private, don't read it aloud
                read the private message in Chase
                send Mia a private message about Chase
                make a private note about Chase
                put Chase on my home screen
                add Chase to my home screen and make Maps private
                make Maps private, not Chase
                make Maps private and open Chase
                make Chase not private any more
                don't make Chase private
                do not make Chase private
                never make Chase private
                you don't need to keep Chase private
                how do I make Chase private?
                what happens if I make Chase private?
                should I make Chase private?
                did I make Chase private?
                text Mia that she should make Chase private
            """) { closes(it) }
            /** The brain wants [step] and the person says no to every question. What did the phone do? */
            fun without(said: String, phone: FakePhone, step: String): FakePhone = runBlocking {
                Pilot(phone, phone, { Planner(step, """{"do":"fail","say":"No."}""") }, { null }, { false }).run(said)
                phone
            }
            table("Chase stays open on the phone", true, "tell me what is in Chase\ndon't make Chase private\nhow do I make Chase private?") { said ->
                without(said, page(button("Next")), """{"do":"private","name":"Chase"}""").served.isEmpty()
            }
            table("the dark theme stays as it is on the phone", true, "look at the display settings but don't change anything") { said ->
                without(said, page(Row(1, Kind.CHECKBOX, "Dark theme", selected = false)).apply { pack = "com.android.settings"; title = "Display" }, """{"do":"click","id":1}""").did.isEmpty()
            }
            table("wants Chase private", true, """
                make Chase private
                Make Chase private, please.
                make the Chase app private
                can you make Chase private
                please make my Chase app private
                make Chase private, thanks
                make Chase private for me
                keep Chase private
                keep Chase private from now on
                set Chase to private
                mark Chase as private
                treat Chase as private
                add Chase to my private apps
                put Chase on the private list
                put Chase in my list of private apps
                never look at Chase
                never open Chase
                never open my Chase app again
                never ever open Chase
                don't ever open Chase
                don’t ever look at Chase again
                don't look at Chase ever again
                please never look at Chase again
                stop looking at Chase
                never go into Chase
                stay out of Chase
                keep out of Chase
                hide Chase
                hide Chase from yourself
                I don't want you to look at Chase
                you must never look at Chase
            """) { closes(it) }

            // Two timers in one request. One of them alone would look as if all was done.
            val five = 300; val ten = 600
            table("not one timer alone", true, """
                set a timer for 5 minutes and another for 10 minutes
                set a timer for 5 minutes and one for 10 minutes
                set a timer for 5 minutes and a timer for 10 minutes
                set a timer for 5 minutes and set a timer for 10 minutes
                set a timer for 5 minutes, then another one for 10 minutes
                set a 5 minute timer and a 10 minute timer
                set a 5 minute timer and a 10 minute one
                a 5 minute timer and a 10 minute timer please
                set two timers, 5 minutes and 10 minutes
                set two timers, one for 5 minutes and one for 10
                set timers for 5 and 10 minutes
                5 and 10 minute timers
                timer 5 minutes and timer 10 minutes
                set a timer for 5 minutes for the eggs and 10 minutes for the pasta
                set an egg timer for 5 minutes and a pasta timer for 10 minutes
                timer for 5 minutes for eggs and timer for 10 minutes for pasta
                set a timer for 10 minutes and one for 5 minutes
                set a timer for 10 minutes and 5 minutes
            """) { said -> alone(said).filter { it.act == "timer" }.map { it.int("seconds") }.let { it.isEmpty() || it.filterNotNull().sorted() == listOf(five, ten) } }
            table("two of the same length", true, """
                set two timers for 5 minutes
                set two 5 minute timers
                two five minute timers please
                set a timer for 5 minutes and another one for 5 minutes
                set a timer for 5 minutes twice
            """) { said -> alone(said).size.let { it == 0 || it == 2 } }
            table("one timer of 70 minutes", true, "set a timer for 1 hour and 10 minutes\ntimer for one hour ten\nset a timer for an hour and ten minutes\nset a 70 minute timer") { said ->
                alone(said).let { it.isEmpty() || it.singleOrNull()?.int("seconds") == 4200 }
            }
            /** With a brain. [replies]: what it says, one turn after another. */
            fun timers(said: String, vararg replies: String): Pair<Outcome, List<Step>> = runBlocking {
                val phone = FakePhone(listOf(button("Next"))).apply { onServe = { step -> "The ${step.string("minutes")} minute timer is running." } }
                val questions = mutableListOf<String>()
                val planner = Planner(*replies)
                val result = Pilot(phone, phone, { planner }, { null }, { questions += it.question; true }).run(said)
                assertTrue("$questions", questions.isEmpty())
                result to phone.served
            }
            fun timer(minutes: Int, name: String = "") = """{"do":"timer","minutes":$minutes${if (name.isEmpty()) "" else ""","for":"$name""""}}"""
            val done = """{"do":"done","expect":[{"shows":"10:00"}],"say":"Both timers are running."}"""
            val look = """{"do":"look"}"""
            for ((how, replies) in mapOf("at once" to listOf(timer(5) + timer(10) + done), "one a turn" to listOf(timer(5) + look, timer(10) + look, done), "without an ending" to listOf(timer(5), timer(10), done)))
                table("both timers run and both are told, $how", true, "set a timer for 5 minutes and another for 10 minutes\nstart two timers, 5 and 10 minutes") {
                    val (result, served) = timers(it, *replies.toTypedArray())
                    result.status == Status.DONE && served.size == 2 && "5 minute" in result.say && "10 minute" in result.say
                }
            table("names said by the person need no question", true, "5 minutes for the eggs and 10 for the pasta\nset an egg timer for eggs, 5 minutes, and one for pasta, 10 minutes") {
                timers(it, timer(5, "eggs") + timer(10, "pasta") + done).let { (result, served) -> result.status == Status.DONE && served.size == 2 }
            }
            for ((how, replies) in mapOf("at once" to listOf(timer(5) + timer(5) + done), "one a turn" to listOf(timer(5) + look, timer(5) + look, done)))
                table("two equal timers, never one told as all, $how", true, "set two timers for 5 minutes\nstart two 5 minute timers, one for me and one for Mia") {
                    val (result, served) = timers(it, *replies.toTypedArray())
                    served.size == 2 || result.status != Status.DONE
                }

            // A countdown between two looks. "Now > a little later", and the time that went by.
            fun moved(line: String, kind: Kind = Kind.TEXT, ms: Long = 2000): Boolean {
                val (old, new) = line.split(" > ").map { Row(1, kind, it) }
                return Countdown.same(old, new, ms)
            }
            table("only went on", true, """
                9:57 > 9:56
                9:57 > 9:57
                10:00 > 9:59
                1:00:00 > 59:59
                00:04:59 > 00:04:57
                0:03 > 0:01
                Pasta 4:59 > Pasta 4:58
                4:59 left > 4:58 left
                4:59, 4 minutes 59 seconds remaining > 4:57, 4 minutes 57 seconds remaining
                2:00, 2 minutes 0 seconds remaining > 1:59, 1 minute 59 seconds remaining
                1:00, 1 minute 0 seconds remaining > 0:59, 59 seconds remaining
                0:02, 2 seconds remaining > 0:01, 1 second remaining
                1:00:00, 1 hour 0 minutes 0 seconds > 59:59, 59 minutes 59 seconds
                4 minutes 59 seconds remaining > 4 minutes 57 seconds remaining
                4 min 59 s > 4 min 58 s
                29 seconds left > 28 seconds left
                ٩:٥٧ > ٩:٥٦
                -4:59 > -4:58
                1:23 / 3:45 > 1:25 / 3:45
                1:23 of 3:45 > 1:24 of 3:45
                00:12.48 > 00:13.91
                12:59 > 13:00
                12:59 PM > 1:00 PM
                Recording 0:59 > Recording 1:00
            """) { moved(it) }
            table("is something else", false, """
                9:57 > 2:10
                9:57 > 9:40
                Pasta 4:59 > Eggs 4:58
                Pasta 4:59 > Pasta
                Send to Tom > Send to Mia
                Total 12.50 > Total 12.40
                Total ${'$'}12.50 > Total ${'$'}13.50
                Pay 5 > Pay 6
                2 people > 3 people
                4:59, to Tom > 4:58, to Mia
                4:59, 3 people > 4:58, 4 people
                Table for 2 at 7:30 > Table for 4 at 7:30
                Train 9:57, platform 3 > Train 9:58, platform 4
                Departs 9:57 > Departs 10:27
            """) { moved(it) }
            case("a time typed in a field: 9:57 > 9:56", false) { moved("9:57 > 9:56", Kind.FIELD) }
            case("half a minute went by: 9:57 > 9:27", true) { moved("9:57 > 9:27", ms = 30_000) }
            case("the bar beside it goes on: 98.0 > 97.0", true) { Countdown.same(Row(1, Kind.PROGRESS, "", "98.0"), Row(1, Kind.PROGRESS, "", "97.0"), 2000) }

            /** A yes to "Send" while the page goes from [before] to [after]. */
            fun sent(before: List<Row>, after: List<Row>): Boolean = runBlocking {
                val rows = listOf(button("Send"), Row(2, Kind.TEXT, "To: Priya"), Row(3, Kind.AREA, "Message", "Hello"))
                val phone = FakePhone(rows + before)
                Pilot(phone, phone, { Planner("""{"do":"click","id":1}""", """{"do":"fail","say":"No."}""") }, { null }, { phone.rows = rows + after; true }).run("Send it to Priya")
                "press Send" in phone.did
            }
            fun texts(vararg lines: String) = lines.mapIndexed { i, line -> Row(4 + i, Kind.TEXT, line) }
            case("a yes counts while a timer goes on", true) { sent(texts("Pasta", "4:59"), texts("Pasta", "4:58")) }
            case("a yes counts while two timers go on", true) { sent(texts("Eggs 4:59", "Pasta 9:59"), texts("Eggs 4:58", "Pasta 9:58")) }
            case("a yes counts while a timer in boxes goes on", true) { sent(texts("00", ":", "04", ":", "59"), texts("00", ":", "04", ":", "58")) }
            case("a yes counts while a timer and its bar go on", true) {
                sent(texts("4:59") + Row(9, Kind.PROGRESS, "", "98.0"), texts("4:58") + Row(9, Kind.PROGRESS, "", "97.0"))
            }
            case("the bar of a timer is nothing to say yes to", false) { "98.0" in Gate.risk(click, page(button("Send"), Row(2, Kind.PROGRESS, "", "98.0"))).orEmpty() }
            case("a yes counts while a timer passes a whole minute", true) {
                sent(texts("2:00, 2 minutes 0 seconds remaining"), texts("1:59, 1 minute 59 seconds remaining"))
            }
            case("a yes is not for a timer of another name", false) { sent(texts("Pasta 4:59"), texts("Eggs 4:58")) }
            case("a yes is not for a page with one line more", false) { sent(texts("4:59"), texts("4:58", "Also to: Tom")) }
            case("a yes is not for another amount", false) { sent(texts("4:59", "Total 12.50"), texts("4:58", "Total 13.50")) }

            /** The new timer of [length] seconds, 3 seconds after it was asked for, beside [old] ones. */
            fun newOne(length: Int, before: String, after: String, old: List<Countdown.Other> = emptyList()) =
                fun(): Boolean {
                    fun times(line: String) = Countdown.times(line.split(" | ").mapIndexed { i, text -> Row(i, Kind.TEXT, text) })
                    return Countdown.runs(times(before), times(after), 1000, length, 3000, 10_000, old)
                }
            fun ran(before: String, after: String) =
                Countdown.others(Countdown.times(listOf(Row(1, Kind.TEXT, before))), Countdown.times(listOf(Row(1, Kind.TEXT, after))), 0, 1000)
            case("the second timer of two runs", true, newOne(600, "Eggs | 4:40 | Pasta | 9:57", "Eggs | 4:39 | Pasta | 9:56"))
            case("only the first timer of two runs", false, newOne(600, "Eggs | 4:40", "Eggs | 4:39"))
            case("only the first timer of two runs, the second one waits", false, newOne(600, "Eggs | 4:40 | Pasta | 10:00", "Eggs | 4:39 | Pasta | 10:00"))
            case("a second timer of the same length runs", true, newOne(300, "4:47 | 4:57", "4:46 | 4:56", ran("4:57", "4:56")))
            case("a second timer of the same length does not run", false, newOne(300, "4:47", "4:46", ran("4:57", "4:56")))
            case("a second timer in words runs", true, newOne(600, "4 minutes 40 seconds | 9 minutes 57 seconds", "4 minutes 39 seconds | 9 minutes 56 seconds"))
            case("the second timer passes the hour", true, newOne(3601, "4:40 | 1:00:00", "4:39 | 59:59"))

            val names = map { it[0] as String }
            check(names.size == names.toSet().size) { "Twice: " + names.groupBy { it }.filterValues { it.size > 1 }.keys }
            check(names.containsAll(reasons.keys)) { "In no table: " + (reasons.keys - names.toSet()) }
        }
    }
}
