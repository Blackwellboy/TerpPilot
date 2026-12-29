package terp.core

import java.math.BigDecimal
import java.math.MathContext
import java.math.RoundingMode

internal object ReflexMeasures {
    private data class Unit(val kind: String, val symbol: String, val scale: BigDecimal)
    private val units = buildMap {
        fun add(kind: String, symbol: String, scale: String, names: String) {
            val unit = Unit(kind, symbol, scale.toBigDecimal())
            for (name in names.split('|')) put(name, unit)
        }
        add("length", "km", "1000", "km|kms|kilometers|kilometer|kilometres|kilometre")
        add("length", "m", "1", "m|metre|metres|meter|meters")
        add("length", "cm", ".01", "cm|cms|centimetres|centimetre|centimeters|centimeter")
        add("length", "mm", ".001", "mm|millimetres|millimetre|millimeters|millimeter")
        add("length", "mi", "1609.344", "mi|mile|miles")
        add("length", "yd", ".9144", "yd|yds|yard|yards")
        add("length", "ft", ".3048", "ft|foot|feet")
        add("length", "in", ".0254", "in|inch|inches")
        add("mass", "g", "1", "g|gram|grams|gramme|grammes")
        add("mass", "kg", "1000", "kg|kgs|kilos|kilo|kilograms|kilogram|kilogrammes|kilogramme")
        add("mass", "lb", "453.59237", "lb|lbs|pound|pounds")
        add("mass", "oz", "28.349523125", "oz|ounce|ounces")
        add("volume", "ml", "1", "ml|mls|milliliters|milliliter|millilitres|millilitre")
        add("volume", "l", "1000", "l|liter|liters|litre|litres")
        add("temperature", "K", "1", "k|kelvin|kelvins")
        add("temperature", "°C", "1", "c|celsius")
        add("temperature", "°F", "1", "f|fahrenheit")
    }
    private val question = Regex("^(?:what is|what's|how much is|convert) ")
    private val conversion = Regex("""(.+?)(?: |(?<=\d)|(?=°))(?:degrees? |° ?)?([a-z]+) (?:in|to|into) (?:degrees? |° ?)?([a-z]+)""")
    private val bill = Regex("""split (.+?)(?: (?:by|between|among) (.+?)(?: people)?| (.+?) ways)(?: with (?:a )?(.+?)(?: ?%| per ?cent) tip)?""")
    private val fraction = Regex("""(\d{1,5})/(\d{1,5})""")

    // The capital M of Mm and ML is a million, and not the thousandth of mm and ml.
    private val mega = Regex("""(?<!\p{L})M(?:m|[lL][sS]?)(?!\p{L})""")

    fun read(said: String): Move.Tell? {
        if (said.length > 160 || mega.containsMatchIn(said)) return null
        val s = said.lowercase()
        bill.matchEntire(s)?.let { match ->
            val (sum, by, ways, tip) = match.destructured
            val total = amount(sum)?.takeIf { it.signum() >= 0 } ?: return null
            val people = spokenInt(by + ways)?.takeIf { it > 0 } ?: return null
            val extra = if (tip.isEmpty()) BigDecimal.ZERO else amount(tip)?.takeIf { it.signum() >= 0 } ?: return null
            return rounded(total * (BigDecimal.ONE + extra.movePointLeft(2)), people.toBigDecimal(), "each")
        }
        val (raw, from, to) = conversion.matchEntire(s.replaceFirst(question, ""))?.destructured ?: return null
        val target = units[to] ?: return null
        val value = raw.trim().removePrefix("half of ")
        val half = raw.trim().startsWith("half of ")
        val f = fraction.matchEntire(value)
        val divisor = (f?.groupValues?.get(2)?.toInt() ?: 1) * if (half) 2 else 1
        if (divisor == 0) return null
        val n = when (value) {
            "a", "an" -> BigDecimal.ONE
            "half", "half a", "half an" -> "0.5".toBigDecimal()
            else -> if (f != null) f.groupValues[1].toBigDecimal() else amount(value.replaceFirst(Regex("^minus "), "negative ")) ?: return null
        }
        val d = divisor.toBigDecimal()
        if (target.kind != "temperature" && (n.signum() < 0 || "degree" in s || '°' in s)) return null
        if ((from == "cup" || from == "cups") && target.symbol == "ml") {
            val metric = rounded(n * 250.toBigDecimal(), d, "ml") ?: return null
            val us = rounded(n * "236.5882365".toBigDecimal(), d, "ml") ?: return null
            return Move.Tell(Line(Line.Key.CUP_BOTH, metric.line ?: metric.words, us.line ?: us.words))
        }
        val source = units[from] ?: return null
        if (source.kind != target.kind || source == target) return null
        if (source.kind != "temperature") return rounded(n * source.scale, d * target.scale, target.symbol)
        val kelvin = "273.15".toBigDecimal()
        val (cNum, cDen) = when (source.symbol) {
            "°C" -> n to d
            "°F" -> ((n - 32.toBigDecimal() * d) * 5.toBigDecimal()) to (d * 9.toBigDecimal())
            else -> (n - kelvin * d) to d
        }
        val kNum = cNum + kelvin * cDen
        if (kNum.signum() < 0) return null
        return when (target.symbol) {
            "°C" -> rounded(cNum, cDen, target.symbol)
            "°F" -> rounded(cNum * 9.toBigDecimal() + 32.toBigDecimal() * 5.toBigDecimal() * cDen, cDen * 5.toBigDecimal(), target.symbol)
            else -> rounded(kNum, cDen, target.symbol)
        }
    }

    private fun rounded(n: BigDecimal, d: BigDecimal, unit: String): Move.Tell? {
        val value = if (unit != "each" && n.abs() < d) n.divide(d, MathContext(3, RoundingMode.HALF_UP)) else n.divide(d, 2, RoundingMode.HALF_UP)
        if (value.signum() == 0 && n.signum() != 0) return null
        val result = value.stripTrailingZeros().toPlainString() + " " + unit
        return if ((value * d).compareTo(n) == 0) Move.Tell(result) else Move.Tell(Line(Line.Key.ABOUT_NUMBER, result))
    }
}
