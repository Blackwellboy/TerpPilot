package terp.core

import org.junit.Assert.*
import org.junit.Test

class VaultsTest {
    @Test fun `password managers and authenticators are known by their package`() {
        for (pack in listOf("com.agilebits.onepassword", "com.onepassword.android", "com.x8bit.bitwarden",
            "com.lastpass.lpandroid", "com.dashlane", "com.nordpass.android.app", "keepass2android.keepass2android",
            "com.android.keepass", "com.kunzisoft.keepass.libre", "com.callpod.android_apps.keeper", "io.enpass.app",
            "com.siber.roboform", "proton.android.pass", "com.zoho.vault", "com.google.android.apps.authenticator2",
            "com.azure.authenticator", "com.authy.authy", "com.duosecurity.duomobile", "com.beemdevelopment.aegis",
            "org.shadowice.flocke.andotp", "org.fedorahosted.freeotp", "com.yubico.yubioath", "com.twofasapp",
            "io.ente.auth", "com.samsung.knox.securefolder", "com.samsung.android.samsungpass", "com.okta.android.auth"))
            assertTrue(pack, Vaults.app(pack, ""))
        assertFalse(Vaults.app("com.chase.sig.android", "Chase"))
        assertFalse(Vaults.app("com.android.chrome", "Chrome"))
        assertFalse(Vaults.app("com.android.settings", "Settings"))
    }

    @Test fun `a package or a label can identify an authenticator by itself`() {
        assertTrue(Vaults.app("com.pingidentity.pingid", "Sign in"))
        assertTrue(Vaults.app("example.totp.beta", "Sign in"))
        assertTrue(Vaults.app("example.tools", "Duo Mobile"))
        assertFalse(Vaults.app("example.tools", "Duo"))
    }

    @Test fun `vault addresses are matched at the host and path`() {
        for (url in listOf("vault.bitwarden.com", "https://VAULT.BITWARDEN.EU.:443/#/login", "pass.proton.me",
            "https://passwords.google.com/?redirect=https://example.org", "vault.zoho.com", "online.roboform.com",
            "app.dashlane.com", "app.nordpass.com", "my.1password.com", "team.1password.eu", "my.1password.ca",
            "about:logins", "chrome://password-manager", "chrome://settings/passwords", "edge://wallet/passwords",
            "https://www.lastpass.com/vault/", "https://www.icloud.com/passwords", "keepersecurity.com/vault/",
            "https://user@vault.bitwarden.com/#/my vault", "https://passwords%2Egoogle.com/"))
            assertTrue(url, Vaults.holds(url, ""))
        for (url in listOf("https://support.1password.com", "www.1password.com", "https://bitwarden.com",
            "https://vault.bitwarden.com.example.org", "https://example.org/pass.proton.me", "chrome://settings/privacy",
            "https://example.org/?go=https://vault.bitwarden.com", "https://vault.bitwarden.com@example.org"))
            assertFalse(url, Vaults.holds(url, ""))
        for (title in listOf("Bitwarden Web Vault", "My Vault - 1Password")) assertTrue(title, Vaults.holds("", title))
        assertFalse(Vaults.holds("", "How to choose a password"))
    }

    @Test fun `sign-in details in an address are noticed`() {
        for (url in listOf("https://example.org/a?token=sample", "https://example.org/#access_token=sample", "https://mia:example@example.org/",
            "mia:example@example.org/", "https://example.org/?%74oken=sample", "https://vault.bitwarden.com@example.org"))
            assertTrue(url, Vaults.credentials(url))
        for (url in listOf("", "https://example.org/a?city=Brisbane")) assertFalse(url, Vaults.credentials(url))
    }
}
