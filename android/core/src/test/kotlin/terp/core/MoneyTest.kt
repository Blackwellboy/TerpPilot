package terp.core

import org.junit.Assert.*
import org.junit.Test

class MoneyTest {
    private fun read(text: String) = Money.all(text).map { it.toString() }

    @Test fun `one price in three spellings is one price`() {
        for (all in listOf(listOf("$12", "USD 12.00", "12 USD"), listOf("12 €", "12,00 €", "EUR 12.00"), listOf("€1.234,50", "1,234.50 EUR", "1 234,50 €"), listOf("£9.90", "9.90 GBP", "GBP 9.9"))) {
            val found = all.map { Money.all(it).single() }
            assertNotNull(all.toString(), Money.one(found))
        }
        assertEquals(1, listOf("€12", "12,00 €", "12.0 EUR").map { Money.all(it).single() }.distinct().size)
    }

    @Test fun `different prices are never one`() {
        for (all in listOf(listOf("$12", "$12.01"), listOf("$12", "12 €"), listOf("AU$12", "USD 12"), listOf("$5 / month", "$5 / year"), listOf("€1.234", "€1.23")))
            assertNull(all.toString(), Money.one(all.map { Money.all(it).single() }))
        assertNull(Money.one(emptyList()))
    }

    @Test fun `thousands and cents are told apart`() {
        val all = mapOf("1.234 €" to "1234 EUR", "1,234.50 USD" to "1234.50 USD", "12,5 €" to "12.50 EUR", "$0.125" to "\$0.125", "₹1,23,456" to "123456 INR", "CHF 1'234.50" to "1234.50 CHF",
            "¥1,200" to "¥1200", "1 200 kr" to "1200 kr", "١٢ ر.س" to "12 SAR", "12円" to "12 JPY", "R$ 9,90" to "9.90 BRL")
        for ((text, amount) in all) assertEquals(text, listOf(amount), read(text))
    }

    @Test fun `what comes back every month says so`() {
        assertEquals("month", Money.all("Then $9.99/month").single().per)
        assertEquals("monat", Money.all("9,99 € pro Monat").single().per)
        assertEquals("", Money.all("$9.99 now").single().per)
    }

    @Test fun `other numbers are no price`() {
        for (text in listOf("12", "Room 12", "3 items", "Try 14 days", "0412 555 010", "14:05", "5G", "KR7 plug", "20 % off", "-$5", "Table for 2")) assertEquals(text, emptyList<String>(), read(text))
        assertEquals(listOf("\$12"), read("$12 100 g"))
    }

    @Test fun `a number alone is read only if it is all there is`() {
        assertEquals("25.50", Money.number("25,50").toString())
        assertEquals("1000", Money.number("1.000").toString())
        for (text in listOf("", "25 apples", "1.2.3,4,5", "12.10.2026", "1.1.234", "12 50", "12:30", "-5")) assertNull(text, Money.number(text))
    }
}
