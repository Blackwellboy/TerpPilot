package terp.core

/** Password managers, sign-in codes and places that somebody locked on purpose. */
internal object Vaults {
    private val packages = setOf(
        "com.agilebits.onepassword", "com.onepassword.android", "com.x8bit.bitwarden", "com.bitwarden.authenticator",
        "com.lastpass.lpandroid", "com.lastpass.authenticator", "com.dashlane", "com.nordpass.android.app",
        "com.android.keepass", "keepass2android.keepass2android", "keepass2android.keepass2android_nonet",
        "com.kunzisoft.keepass.free", "com.kunzisoft.keepass.libre", "com.kunzisoft.keepass.pro",
        "com.callpod.android_apps.keeper", "io.enpass.app", "in.sinew.enpass", "com.siber.roboform",
        "proton.android.pass", "me.proton.android.pass", "com.zoho.vault", "com.zoho.accounts.oneauth",
        "com.google.android.apps.authenticator2", "com.google.android.apps.authenticator",
        "com.microsoft.msa.authenticator", "com.azure.authenticator", "com.authy.authy", "com.duosecurity.duomobile",
        "com.beemdevelopment.aegis", "org.shadowice.flocke.andotp", "org.fedorahosted.freeotp",
        "org.liberty.android.freeotpplus", "com.yubico.yubioath", "com.okta.android.auth",
        "com.rsa.securidapp", "com.pingidentity.pingid", "com.samsung.android.samsungpass",
        "com.samsung.android.samsungpassautofill", "com.samsung.android.authfw", "com.google.android.apps.passwordmanager",
        "com.google.android.gms.passwordmanager", "io.getpixels.authenticator", "io.raivo.otp", "io.ente.auth",
        "com.twofasapp", "com.twofasapp.pass", "com.authenticator.authenticatorapp",
        // Places that somebody locked on purpose.
        "com.samsung.knox.securefolder"
    )
    private val makers = Regex(
        """1password|onepassword|agilebits|bitwarden|vaultwarden|lastpass|dashlane|nordpass|keepass|keepersecurity|""" +
            """roboform|enpass|proton.*\.(pass|authenticator)\b|password_?manager|password_?safe|authenticator|""" +
            """(?:^|\.)(?:authy|duomobile|freeotp|andotp|aegis|twofasapp|authenticator2?|totp)(?:\.|$)"""
    )
    private val labels = Regex(
        """\b(?:1password|bitwarden|lastpass|dashlane|nordpass|keepass\w*|proton (?:pass|authenticator)|roboform|""" +
            """passwords?|password manager|authenticator|authy|duo mobile|samsung pass|secure folder|locked folder|private space|okta verify|2fas|aegis authenticator)\b"""
    )

    fun app(pack: String, app: String): Boolean {
        val name = pack.lowercase()
        return name in packages || makers.containsMatchIn(name) || labels.containsMatchIn(app.lowercase())
    }
}
