package terp.core.brains

import terp.core.Down
import terp.core.Line
import java.net.InetAddress
import java.net.URI

private val bad = Line(Line.Key.BRAIN_BAD_ADDRESS)
private val outside = Line(Line.Key.BRAIN_HTTPS_OUTSIDE)

internal fun checked(address: String): URI {
    val uri = try {
        URI(address.trim())
    } catch (_: Exception) {
        throw Down(bad)
    }
    val host = uri.host ?: throw Down(bad)
    if (uri.scheme?.lowercase() !in setOf("http", "https") || host.isEmpty() ||
        uri.rawUserInfo != null || uri.rawFragment != null || uri.rawQuery != null ||
        '%' in host || uri.rawAuthority.endsWith(':') || uri.port !in -1..65535 || uri.port == 0
    ) throw Down(bad)
    if (uri.scheme.equals("http", true) && !uri.local) throw Down(outside)
    return uri
}

private fun String.literal(): InetAddress? {
    // Only full decimal IPv4 or a bracketed IPv6 literal. Never look up a name here.
    if (startsWith('[') && endsWith(']') && ':' in this) {
        return runCatching { InetAddress.getByName(removeSurrounding("[", "]")) }.getOrNull()
    }
    val parts = split('.')
    if (parts.size != 4) return null
    val bytes = ByteArray(4)
    for ((index, part) in parts.withIndex()) {
        val n = part.toIntOrNull() ?: return null
        if (n !in 0..255 || n.toString() != part) return null
        bytes[index] = n.toByte()
    }
    return InetAddress.getByAddress(bytes)
}

internal val InetAddress.local: Boolean
    get() {
        if (isLoopbackAddress || isLinkLocalAddress) return true
        val bytes = address
        return if (bytes.size == 16) bytes[0].toInt() and 0xfe == 0xfc
        else isSiteLocalAddress || bytes[0].toInt() == 100 && bytes[1].toInt() in 64..127
    }

internal val URI.local: Boolean
    get() {
        val name = host.lowercase()
        return name == "localhost" || name.endsWith(".local") || name.endsWith(".ts.net") ||
            name.literal()?.local == true
    }
