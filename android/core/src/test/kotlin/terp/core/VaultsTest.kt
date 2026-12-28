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
}
