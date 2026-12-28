package terp.core

import org.junit.Assert.*
import org.junit.Test

class ClosedTest {
    private val store = MemoryStore()
    private val closed = Closed(store)

    @Test fun `vaults and authenticators are private without a list and cannot be removed`() {
        for (pack in listOf("com.agilebits.onepassword", "com.onepassword.android", "com.x8bit.bitwarden",
            "com.lastpass.lpandroid", "com.dashlane", "com.nordpass.android.app", "keepass2android.keepass2android",
            "com.android.keepass", "com.kunzisoft.keepass.libre", "com.callpod.android_apps.keeper", "io.enpass.app",
            "com.siber.roboform", "proton.android.pass", "com.zoho.vault", "com.google.android.apps.authenticator2",
            "com.azure.authenticator", "com.authy.authy", "com.duosecurity.duomobile", "com.beemdevelopment.aegis",
            "org.shadowice.flocke.andotp", "org.fedorahosted.freeotp", "com.yubico.yubioath", "com.twofasapp",
            "io.ente.auth", "com.samsung.knox.securefolder", "com.samsung.android.samsungpass", "com.okta.android.auth")) {
            assertFalse(closed.remove(pack))
            assertNotNull(pack, closed.cover("", pack, ""))
        }
        assertNull(closed.cover("Chase", "com.chase.sig.android", "Accounts"))
        assertNull(closed.cover("Chrome", "com.android.chrome", "News", browser = true))
        assertNull(closed.cover("Settings", "com.android.settings", "Wi-Fi"))
    }

    @Test fun `vault addresses are matched at the host and path`() {
        fun page(url: String) = closed.cover("Chrome", "com.android.chrome", "", url, true)
        for (url in listOf("vault.bitwarden.com", "https://VAULT.BITWARDEN.EU.:443/#/login", "pass.proton.me",
            "https://passwords.google.com/?redirect=https://example.org", "vault.zoho.com", "online.roboform.com",
            "app.dashlane.com", "app.nordpass.com", "my.1password.com", "team.1password.eu", "my.1password.ca",
            "about:logins", "chrome://password-manager", "chrome://settings/passwords", "edge://wallet/passwords",
            "https://www.lastpass.com/vault/", "https://www.icloud.com/passwords", "keepersecurity.com/vault/",
            "https://user@vault.bitwarden.com/#/my vault", "https://passwords%2Egoogle.com/")) {
            assertNotNull(url, page(url))
        }
        for (url in listOf("https://support.1password.com", "www.1password.com", "https://bitwarden.com",
            "https://vault.bitwarden.com.example.org", "https://example.org/pass.proton.me", "chrome://settings/privacy",
            "https://example.org/?go=https://vault.bitwarden.com")) {
            assertNull(url, page(url))
        }
        assertNotNull(closed.cover("Browser", "", "Bitwarden Web Vault", browser = true))
        assertNotNull(closed.cover("Browser", "", "My Vault - 1Password", browser = true))
        assertNull(closed.cover("Browser", "", "How to choose a password", browser = true))
    }

    @Test fun `a private app is covered by name package site or title after restart`() {
        val item = Closed.Shut("Chase", "com.chase.sig.android")
        closed.add(item)
        closed.add(item.copy(name = "CHASE"))
        val again = Closed(store)
        assertEquals(listOf(item), again.all)
        assertNotNull(again.cover("New name", item.pack!!, ""))
        assertNotNull(again.cover("Chase", "", ""))
        assertNotNull(again.cover("Browser", "", "Chase - Statements", browser = true))
        assertNotNull(again.cover("Browser", "", "", "https://secure.chase.com"))
        assertNull(again.cover("Browser", "", "Chased", "chased.com", true))
        assertNull(again.cover("Preview", "", "Chase statement"))
        assertFalse(again.remove("Cha"))
        assertTrue(again.remove("chase"))
        assertNull(closed.cover("Chase", item.pack, ""))
    }

    @Test fun `a private site covers subdomains but no lookalikes and uses the title until the address is known`() {
        closed.add(Closed.Shut("https://user:unsafe@www.chase.co.uk/login?token=unsafe"))
        assertEquals("chase.co.uk", closed.all.single().name)
        assertFalse(store.read("closed")!!.contains("unsafe"))
        fun page(url: String) = closed.cover("Browser", "", "Chase", url, true)
        assertNotNull(page("https://secure.chase.co.uk:443/"))
        assertNotNull(page(""))
        assertNull(page("notchase.co.uk"))
        assertNull(page("chase.co.uk.example.com"))
        closed.add(Closed.Shut("Mia"))
        assertNotNull(closed.cover("Reader", "", "Mia account"))
        assertNull(closed.cover("Reader", "", "Miami"))
    }

    @Test fun `marked credentials in an address close the page without a private list`() {
        fun page(url: String) = closed.cover("Browser", "", "Search", url, true)
        assertNotNull(page("https://example.org/a?token=sample"))
        assertNotNull(page("https://example.org/#access_token=sample"))
        assertNotNull(page("https://mia:example@example.org/"))
        assertNotNull(page("mia:example@example.org/"))
        assertNotNull(page("https://example.org/?%74oken=sample"))
        val login = "https://vault.bitwarden.com@example.org"
        assertFalse(Vaults.holds(login, ""))
        assertNotNull(page(login))
        assertNull(page("https://example.org/a?city=Leeds"))
    }

    @Test fun `an unreadable private list closes every app and is never replaced`() {
        assertNull(closed.cover("Maps", "", ""))
        closed.add(Closed.Shut("Chase"))
        val good = store.read("closed")!!
        for (bad in listOf("", "null", "{}", "[]", "[1]", good.dropLast(1), good.replace("Chase", "Phase"))) {
            store.write("closed", bad)
            val again = Closed(store)
            assertTrue(again.damaged)
            assertTrue(again.all.isEmpty())
            assertNotNull(again.cover("Maps", "", ""))
            assertThrows(Trouble::class.java) { again.add(Closed.Shut("Notes")) }
            assertThrows(Trouble::class.java) { again.remove("Chase") }
            assertEquals(bad, store.read("closed"))
        }
        store.write("closed", good)
        assertFalse(closed.damaged)
        assertNull(closed.cover("Maps", "", ""))
        assertNotNull(closed.cover("Chase", "", ""))
        val broken = object : Store by store {
            override fun read(name: String): String? = throw Trouble("Cannot read.")
        }
        assertNotNull(Closed(broken).cover("Maps", "", ""))
    }
}
