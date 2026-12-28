package terp.core

import java.math.BigDecimal
import java.text.Normalizer

/** Reads amounts the way people write them: "$12", "12,00 €" and "USD 12.00". It guesses nothing: what it cannot read is no amount. */
internal object Money {
    private val names = mapOf(
        "US$" to "USD", "€" to "EUR", "£" to "GBP", "₹" to "INR", "₩" to "KRW", "원" to "KRW", "₽" to "RUB", "руб" to "RUB", "₺" to "TRY", "TL" to "TRY",
        "zł" to "PLN", "Kč" to "CZK", "A$" to "AUD", "AU$" to "AUD", "C$" to "CAD", "CA$" to "CAD", "NZ$" to "NZD", "HK$" to "HKD", "S$" to "SGD", "R$" to "BRL",
        "NT$" to "TWD", "MX$" to "MXN", "₫" to "VND", "đ" to "VND", "₴" to "UAH", "грн" to "UAH", "₪" to "ILS", "฿" to "THB", "Rp" to "IDR", "円" to "JPY",
        "元" to "CNY", "RMB" to "CNY", "Ft" to "HUF", "lei" to "RON", "ر.س" to "SAR", "د.إ" to "AED", "Rs" to "Rs", "$" to "$", "¥" to "¥", "kr" to "kr")
    private val codes = ("USD EUR GBP AUD NZD CAD CHF JPY CNY INR KRW SEK NOK DKK PLN CZK HUF RON RUB UAH BRL MXN ZAR SGD HKD TWD IDR VND THB ILS AED SAR EGP").split(" ")
    // One sign for several currencies.
    private val shared = mapOf("$" to setOf("USD", "AUD", "CAD", "NZD", "HKD", "SGD", "TWD", "MXN"), "¥" to setOf("JPY", "CNY"), "kr" to setOf("SEK", "NOK", "DKK"))

    private fun any(words: Collection<String>) = words.sortedByDescending { it.length }.joinToString("|") { Regex.escape(it) }
    // "TRY 14 DAYS" is no Turkish price.
    private val before = any(names.keys + codes - setOf("원", "円", "元", "lei", "Ft", "TL", "kr", "руб", "грн", "Kč", "zł"))
    private val after = any(names.keys + codes + "TRY")
    // "$12 100 g" is no twelve thousand. With a kr or a € the space may stand for one.
    private val tight = any(names.keys.filter { it.last() in "$£₹¥₩" })
    private const val TIGHT = """\d{1,3}(?:['’٬]\d{3})+(?:[.,٫]\d{1,2})?|\d{1,3}(?:[.,]\d{2,3})+(?:[.,]\d{1,2})?|\d+(?:[.,٫]\d{1,2})?"""
    private const val NUMBER = """\d{1,3}(?:[ '’٬]\d{3})+(?:[.,٫]\d{1,2})?|\d{1,3}(?:[.,]\d{2,3})+(?:[.,]\d{1,2})?|\d+(?:[.,٫]\d{1,2})?"""
    private val amount = Regex("""(?<![\p{L}\p{N}]|[\p{N}][.,]|(?:^|[^\p{N}])[-−])(?:(?:($tight) ?($TIGHT)|($before) ?($NUMBER))(?![\p{N}]|[.,]\d)|($NUMBER) ?($after)(?![\p{L}\p{N}]))""")
    private val again = Regex("""^ ?(?:/ ?|(?:per|pro|par|por|al|a|an|each|every|all') )(\p{L}+)|^ (monthly|yearly|weekly|daily)\b""", RegexOption.IGNORE_CASE)

    /** Signs and digits of every script in one form, so that a price can be compared. */
    private fun plain(text: String) = Normalizer.normalize(text, Normalizer.Form.NFKC).flat
        .map { if (it.isDigit()) Character.digit(it, 10).digitToChar() else it }.joinToString("")

    fun number(text: String): BigDecimal? {
        val digits = gap.replace(plain(text), "").replace('٫', '.')
        if (!Regex("""\d+(?:[.,]\d+)*""").matches(digits)) return null
        val marks = digits.filter { it == '.' || it == ',' }
        val decimal = when {
            marks.isEmpty() -> null
            marks.toSet().size == 2 -> marks.last()
            marks.length > 1 -> null
            // "1.234" and "1,234" are thousands, "0.125" is not.
            digits.substringAfterLast(marks[0]).length == 3 && !digits.startsWith("0") -> null
            else -> marks[0]
        }
        val whole = if (decimal == null) digits else digits.substringBeforeLast(decimal)
        val groups = whole.split('.', ',')
        // "1.2.3" and "12.10.2026" are no amounts.
        if (groups.size > 1 && (groups.last().length != 3 || groups.first().length > 3 || groups.drop(1).any { it.length !in 2..3 } || decimal != null && decimal in whole)) return null
        return tidy((groups.joinToString("") + if (decimal == null) "" else "." + digits.substringAfterLast(decimal)).toBigDecimal())
    }
    private val gap = Regex("""(?<=\d)[ '’٬](?=\d{3}(?!\d))""")

    // 12, 12.0 and 12.00 are the same amount.
    private fun tidy(value: BigDecimal): BigDecimal {
        val bare = value.stripTrailingZeros()
        return if (bare.scale() <= 0) bare.setScale(0) else bare.setScale(maxOf(2, bare.scale()))
    }

    fun all(text: String): List<Asked.Total> {
        val words = plain(text)
        return amount.findAll(words).mapNotNull { hit ->
            val (a, one, b, two, three, c) = hit.destructured
            val sign = a + b + c
            val value = number(one + two + three) ?: return@mapNotNull null
            val more = again.find(words.substring(hit.range.last + 1))
            Asked.Total(value, names[sign] ?: sign, more?.groupValues?.drop(1)?.firstOrNull { it.isNotEmpty() }?.lowercase().orEmpty())
        }.toList()
    }

    /** One amount in several spellings, or nothing if they say different things. */
    fun one(all: List<Asked.Total>): Asked.Total? = all.reduceOrNull { a, b -> join(a, b) ?: return null }

    private fun join(a: Asked.Total, b: Asked.Total): Asked.Total? {
        if (a.amount.compareTo(b.amount) != 0) return null
        val currency = when {
            a.currency == b.currency || b.currency.isEmpty() || b.currency in shared && a.currency in shared.getValue(b.currency) -> a.currency
            a.currency.isEmpty() || a.currency in shared && b.currency in shared.getValue(a.currency) -> b.currency
            else -> return null
        }
        if (a.per != b.per && a.per.isNotEmpty() && b.per.isNotEmpty()) return null
        return a.copy(currency = currency, per = a.per.ifEmpty { b.per })
    }
}
