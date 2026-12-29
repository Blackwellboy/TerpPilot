package terp.core

import java.math.BigDecimal
import java.math.RoundingMode

private val small = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split(" ")
private val tens = "twenty thirty forty fifty sixty seventy eighty ninety".split(" ")
private val hyphen = Regex("(?<=[a-z])-(?=[a-z])")

internal fun spokenInt(words: String): Int? {
    if (words.isEmpty()) return null
    if (words.all { it in '0'..'9' }) return words.toIntOrNull()
    val parts = words.replace(hyphen, " ").split(" ")
    fun belowHundred(p: List<String>): Int? {
        if (p.size !in 1..2) return null
        if (p.size == 1) small.indexOf(p.first()).takeIf { it >= 0 }?.let { return it }
        val ten = tens.indexOf(p.first())
        if (ten < 0) return null
        val unit = if (p.size == 1) 0 else small.indexOf(p.last()).takeIf { it in 1..9 } ?: return null
        return 10 * (ten + 2) + unit
    }
    if (parts.getOrNull(1) != "hundred") return belowHundred(parts)
    val hundreds = if (parts.first() == "a") 1 else small.indexOf(parts.first()).takeIf { it in 1..9 } ?: return null
    if (parts.size == 2) return 100 * hundreds
    val rest = belowHundred(parts.drop(if (parts[2] == "and") 3 else 2)) ?: return null
    return (100 * hundreds + rest).takeIf { rest > 0 }
}

private val decimal = Regex("""(?:\d{1,15}(?:\.\d{1,10})?|\.\d{1,10})""")
private val question = Regex("^(?:(?:tell me )?(?:what's|what is|how much is|what does) |calculate |compute |work out )")
private val operator = Regex(""" (?:plus|minus|times|multiplied by|divided by|over|percent of|per cent of|x) | ?(?:[+*/×÷−]|-(?![a-z])|% of) ?""")
private val subtract = Regex("subtract (.+) from (.+)")
private val multiply = Regex("multiply (.+) by (.+)")
private val divide = Regex("divide (.+) by (.+)")

internal fun amount(s: String): BigDecimal? {
    val n = if (s.startsWith("-") || s.startsWith("−")) s.drop(1) else s.removePrefix("negative ")
    val value = if (decimal.matches(n)) n.toBigDecimal() else spokenInt(n)?.toBigDecimal() ?: return null
    return if (s != n) value.negate() else value
}

// "A hundred and nine" is one number. The "and" between two leaves a number on both sides.
private fun addends(words: String): Pair<String, String>? {
    if (amount(words) != null) return null
    val join = if (" to " in words) " to " else " and "
    return generateSequence(words.indexOf(join)) { words.indexOf(join, it + 1) }.takeWhile { it >= 0 }
        .map { words.take(it) to words.drop(it + join.length) }
        .singleOrNull { (a, b) -> amount(a) != null && amount(b) != null }
}

// A slash inside a fraction is distinct from the operator between the two operands.
private const val fractionPart = """([-−]?\d{1,5})(?:/(\d{1,5}))?"""
private val fractionSum = Regex("""$fractionPart (plus|minus|times|multiplied by|divided by|[+*×÷−-]) $fractionPart""")

private fun calculateFractions(match: MatchResult): String? {
    val (left, bottom, sign, right, other) = match.destructured
    val a = left.replace('−', '-').toLong()
    val b = bottom.ifEmpty { "1" }.toLong()
    val c = right.replace('−', '-').toLong()
    val d = other.ifEmpty { "1" }.toLong()
    if (b == 0L || d == 0L) return null
    // Each factor has at most five digits. Round only the final quotient.
    val (n, divisor) = when (sign) {
        "+", "plus" -> a * d + c * b to b * d
        "-", "−", "minus" -> a * d - c * b to b * d
        "*", "×", "times", "multiplied by" -> a * c to b * d
        "÷", "divided by" -> a * d to b * c
        else -> return null
    }
    return quotient(n.toBigDecimal(), divisor.toBigDecimal())
}

private fun quotient(a: BigDecimal, b: BigDecimal): String? {
    if (b.signum() == 0) return null
    val value = a.divide(b, 8, RoundingMode.HALF_UP)
    val approximate = (value * b).compareTo(a) != 0
    if (approximate && value.signum() == 0) return null
    return (if (approximate) "About " else "") + value.stripTrailingZeros().toPlainString()
}

/** One operation only. Never round an operand or execute the user's text as code. */
internal fun sumAnswer(s: String): String? {
    if (s.length > 160) return null
    val words = s.replaceFirst(question, "")
    if (words.isEmpty()) return null
    val asked = words != s
    if ('/' in words) fractionSum.matchEntire(words)?.let { return calculateFractions(it) }
    val (first, sign, second) = when {
        words.startsWith("add ") -> {
            val (a, b) = addends(words.removePrefix("add ")) ?: return null
            Triple(a, "+", b)
        }
        words.startsWith("subtract ") -> {
            val m = subtract.matchEntire(words) ?: return null
            Triple(m.groupValues[2], "-", m.groupValues[1])
        }
        words.startsWith("multiply ") -> {
            val m = multiply.matchEntire(words) ?: return null
            Triple(m.groupValues[1], "*", m.groupValues[2])
        }
        words.startsWith("divide ") -> {
            val m = divide.matchEntire(words) ?: return null
            Triple(m.groupValues[1], "/", m.groupValues[2])
        }
        else -> {
            val m = operator.find(words, 1) ?: return null
            Triple(words.take(m.range.first), m.value.trim(), words.drop(m.range.last + 1))
        }
    }
    fun operand(part: String) = amount(if (asked && part.startsWith("minus ")) "negative " + part.removePrefix("minus ") else part)
    val a = operand(first) ?: return null
    val b = operand(second) ?: return null
    val result = when (sign) {
        "+", "plus" -> a + b
        "-", "−", "minus" -> a - b
        "*", "times", "×", "x", "multiplied by" -> a * b
        "percent of", "per cent of", "% of" -> (a * b).movePointLeft(2)
        "/", "÷", "over", "divided by" -> return quotient(a, b)
        else -> return null
    }
    return result.stripTrailingZeros().toPlainString()
}
