package terp.core

import org.junit.Assert.*
import org.junit.Test

class PendingAppTest {
    private val google = AppInfo("Messages", "com.google.android.apps.messaging")
    private val samsung = AppInfo("Messages", "com.samsung.android.messaging")
    private val original = listOf(google, samsung)
    private val question = Reflexes.appChoice("open Messages", original)!!

    private fun checkTarget(move: Move.Do?, apps: List<AppInfo>, expected: AppInfo) {
        val step = checkNotNull(move).steps.single()
        assertEquals("open", step.act)
        assertEquals(expected.pack, step.string("app"))
        assertEquals(expected.pack, Words.app(step.string("app")!!, apps)?.pack)
    }

    @Test fun keepsOriginalPromptAndRejectsSilentDefault() {
        assertEquals(Reflexes.clarifyApp("open Messages", original), question.question)
        val apps = listOf(samsung.copy(preferred = true), google)
        assertNull(Reflexes.appChoice("open Messages", apps))
        assertNull(question.answer("Messages", apps))
        assertNull(question.answer("open Messages", apps))
        checkTarget(question.answer("Google Messages", apps), apps, google)
        checkTarget(question.answer("open Samsung Messages", apps), apps, samsung)
        checkTarget(Reflexes.read("open Messages", null, apps) as Move.Do, apps, samsung)
    }

    @Test fun snapshotsMutableInventoryAndRejectsReplacement() {
        val apps = original.toMutableList()
        val pending = Reflexes.appChoice("open Messages", apps)!!
        apps.reverse()
        checkTarget(pending.answer("Google Messages", apps), apps, google)
        apps.remove(google)
        assertNull(pending.answer("Google Messages", apps))
        assertNull(pending.answer("Messages", apps))
        val replacement = google.copy(pack = "com.google.other.messaging")
        apps.add(replacement)
        assertNull(pending.answer("open Google Messages", apps))
        assertNull(pending.answer("Google Messages", apps))
        checkTarget(Reflexes.read("open Google Messages", null, apps) as Move.Do, apps, replacement)
    }

    @Test fun newDisplayLabelCannotTakeOverTheAnswer() {
        val newApp = AppInfo("Google Messages", "org.example.messages")
        val now = original + newApp
        assertNull(question.answer("Google Messages", now))
        val fresh = (Reflexes.read("open Google Messages", null, now) as Move.Do).steps.single()
        assertEquals("open", fresh.act)
        assertEquals(newApp.name, fresh.string("app"))
        assertEquals(newApp.pack, Words.app(fresh.string("app")!!, now)?.pack)
        checkTarget(question.answer("Samsung Messages", now), now, samsung)
    }

    @Test fun theMakerStandsFirstInAPackage() {
        val boreal = AppInfo("Messages", "org.boreal.chat.samsung")
        for (preferred in listOf(false, true)) for (turned in listOf(false, true)) {
            val other = boreal.copy(preferred = preferred)
            val apps = listOf(other, samsung).let { if (turned) it.reversed() else it }
            checkTarget(Reflexes.read("open Samsung Messages", null, apps) as Move.Do, apps, samsung)
            checkTarget(Reflexes.read("open Boreal Messages", null, apps) as Move.Do, apps, other)
            if (preferred) checkTarget(Reflexes.read("open Messages", null, apps) as Move.Do, apps, other)
            else checkTarget(Reflexes.appChoice("open Messages", apps)!!.answer("Samsung Messages", apps), apps, samsung)
        }
        // With none of Samsung's own there, the one that has the name further on is still found.
        checkTarget(Reflexes.read("open Samsung Messages", null, listOf(boreal, google)) as Move.Do, listOf(boreal, google), boreal)
        // Two of the same maker: the phone's default, or a question.
        val beta = samsung.copy(pack = "com.samsung.beta.messaging")
        assertEquals(listOf(samsung, beta), Words.apps("Samsung Messages", listOf(samsung, beta, boreal.copy(preferred = true))))
        assertEquals(listOf(beta.copy(preferred = true)), Words.apps("Samsung Messages", listOf(samsung, beta.copy(preferred = true), boreal)))
    }

    @Test fun rejectQuestionsNonAnswersAndOtherCommands() {
        val apps = original + AppInfo("Maps", "org.example.maps")
        for (reply in listOf("stop", "cancel", "no", "second", "Google Messages？", "Google Messages?",
            "open Maps", "open Google Messages and open Maps", "search Google for Messages",
            "“Google Messages”", "'Google Messages'", "‘Google Messages’")) {
            assertNull(reply, question.answer(reply, apps))
        }
    }

    @Test fun duplicateOrRenamedPackageCannotResolve() {
        assertNull(question.answer("Google Messages", original + google))
        assertNull(question.answer(google.pack, listOf(google.copy(name = "Other"))))
    }

    @Test fun staysOutOfPasswordManagers() {
        val apps = listOf(AppInfo("Notes", "com.x8bit.bitwarden"), AppInfo("Notes", "org.example.notes"))
        val choice = Reflexes.appChoice("open Notes", apps)!!
        assertNull(choice.answer("Bitwarden Notes", apps))
        checkTarget(choice.answer("Example Notes", apps), apps, apps.last())
    }

    @Test fun recorderChoiceOnlyOpensTheApp() {
        val apps = listOf(AppInfo("Recorder", "com.google.recorder"), AppInfo("Recorder", "com.samsung.recorder"))
        val choice = Reflexes.appChoice("record voice memo", apps)!!
        val result = choice.answer("Google Recorder", apps)
        checkTarget(result, apps, apps.first())
        assertTrue(result!!.said.contains("did not start recording"))
    }
}
