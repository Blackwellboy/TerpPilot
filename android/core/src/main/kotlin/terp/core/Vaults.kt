package terp.core

import java.net.IDN
import java.net.URLDecoder

/** What needs no entry on the user's private list. */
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

    private val sites = setOf(
        "vault.bitwarden.com", "vault.bitwarden.eu", "passwords.google.com", "app.dashlane.com",
        "pass.proton.me", "app.nordpass.com", "online.roboform.com", "vault.zoho.com", "password-manager",
        "vault.lastpass.com", "auth.ente.io", "authenticator.proton.me", "vault.keepersecurity.com"
    )
    private val public = setOf("www", "support", "blog", "developer", "releases", "status")
    private val paths = Regex(
        """^(?:lastpass\.com/(?:vault|[a-z-]+/vault)|(?:[\w-]+\.)?keepersecurity\.\w+(?:\.\w+)?/vault|""" +
            """icloud\.com/passwords|settings/(?:.*/)?passwords|wallet/passwords|preferences/passwords)"""
    )
    private val titles = Regex(
        """\b(?:bitwarden web vault|vaultwarden web|(?:google |saved )?password manager|keeper vault|saved passwords|""" +
            """passwords and (?:passkeys|autofill)|proton pass|(?:google |microsoft )authenticator|""" +
            """my vault\b.*\b(?:1password|lastpass|nordpass|dashlane|roboform|zoho))\b"""
    )

    fun holds(url: String, title: String): Boolean {
        if (titles.containsMatchIn(title.lowercase()) || title.trim().equals("Passwords", true)) return true
        if (url.trim().startsWith("about:logins", ignoreCase = true)) return true
        val host = host(url)
        if (host.isEmpty()) return false
        if (sites.any { host == it || host.endsWith(".$it") }) return true
        for (owner in listOf(".1password.com", ".1password.eu", ".1password.ca")) {
            if (host.endsWith(owner)) return host.removeSuffix(owner) !in public
        }
        val path = address(url).substringAfter('/', "").substringBefore('?').substringBefore('#')
        return paths.containsMatchIn(host.removePrefix("www.") + "/" + decode(path))
    }

    // Address bars often omit the scheme, and may show unescaped spaces in the path.
    private val scheme = Regex("""^[a-zA-Z][a-zA-Z0-9+.-]*://""")
    private fun address(url: String) = url.trim().replace('\\', '/').replace(scheme, "").removePrefix("//")
    private fun decode(s: String) = try { URLDecoder.decode(s, "UTF-8").lowercase() } catch (_: Exception) { s.lowercase() }

    fun credentials(url: String): Boolean {
        if (url.isBlank()) return false
        val authority = address(url).substringBefore('/').substringBefore('?').substringBefore('#')
        return '@' in authority || containsSecret(url) || containsSecret(decode(url))
    }

    fun host(url: String): String {
        val name = address(url).substringBefore('/').substringBefore('?').substringBefore('#')
            .substringAfterLast('@').substringBefore(':')
        val decoded = decode(name).trimEnd('.')
        return try { IDN.toASCII(decoded).trimEnd('.').lowercase() } catch (_: IllegalArgumentException) { decoded }
    }
}
