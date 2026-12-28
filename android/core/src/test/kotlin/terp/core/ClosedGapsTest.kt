package terp.core

import org.junit.Assert.*
import org.junit.Test

class ClosedGapsTest {
    private val store = MemoryStore()
    private val closed = Closed(store)

    @Test fun `two apps with the same title stay private even after a rename or an unnecessary reset`() {
        closed.add(Closed.Shut("Notes", "example.first"))
        closed.add(Closed.Shut("Notes", "example.second"))
        closed.startAgain()
        assertNotNull(closed.cover("Diary", "example.first", ""))
        assertNotNull(closed.cover("Diary", "example.second", ""))
        assertNull(closed.cover("Diary", "example.third", ""))
    }

    @Test fun `a package entered by hand protects just that package`() {
        closed.add(Closed.Shut("example.notes"))
        assertNotNull(closed.cover("Diary", "example.notes", ""))
        assertNull(closed.cover("Diary", "example.notes.extra", ""))
    }

    @Test fun `a blank package in a saved entry closes all apps until the list is reset`() {
        store.writeChecked("closed", """[{"name":"Diary","pack":" "}]""")
        assertTrue(closed.damaged)
        assertNotNull(closed.cover("Maps", "example.maps", ""))
        closed.startAgain()
        assertNull(closed.cover("Maps", "example.maps", ""))
    }

    @Test fun `private names follow hyphens and international domain names`() {
        closed.add(Closed.Shut("Mia Mail"))
        closed.add(Closed.Shut("bücher.example"))
        fun page(url: String) = closed.cover("Browser", "", "", url, true)
        assertNotNull(page("mia-mail.example"))
        assertNull(page("my-mia-mail.example"))
        assertNotNull(page("https://xn--bcher-kva.example"))
        assertNull(page("https://bucher.example"))
    }

    @Test fun `a package or a label can identify an authenticator by itself`() {
        assertNotNull(closed.cover("Sign in", "com.pingidentity.pingid", ""))
        assertNotNull(closed.cover("Sign in", "example.totp.beta", ""))
        assertNotNull(closed.cover("Duo Mobile", "example.tools", ""))
        assertNull(closed.cover("Duo", "example.tools", ""))
    }

    @Test fun `a vault may have just a title or a subdomain or an encoded path`() {
        fun page(url: String, title: String = "") = closed.cover("Browser", "", title, url, true)
        assertNotNull(page("", "Passwords"))
        assertNull(page("", "Passwords guide"))
        assertNotNull(page("https://team.vault.bitwarden.com"))
        assertNull(page("https://team.bitwarden.com"))
        assertNotNull(page("https://www.lastpass.com/%76ault"))
        assertNull(page("https://www.lastpass.com/%76iew"))
    }
}
