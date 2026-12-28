package terp.core

import org.junit.Assert.*
import org.junit.Test

class DescribeGapsTest {
    @Test fun `a code is hidden in each part of the screen and in a new dialog`() {
        val phone = FakePhone(listOf(
            Row(1, Kind.FIELD, "First", hint = "Verification code 123456"),
            Row(2, Kind.FIELD, "Second", value = "Security code 234567"),
            Row(3, Kind.TEXT, "Booking code 345678")
        ))
        val before = Seen.read(phone, phone.width, phone.height)
        val page = before.copy(
            title = "Sign-in code 456789",
            selection = "Access code 567890",
            dialog = listOf("Confirmation code 678901", "Try again")
        )
        val text = Describe.list(page, "", 5000).text
        for (number in listOf("123456", "234567", "456789", "567890", "678901")) {
            assertFalse(number, number in text)
        }
        assertTrue("Booking code 345678" in text)
        assertEquals("Confirmation code (hidden code) Try again", Describe.complaint(before, page))
    }

    @Test fun `numbers two rows before and after a code label are hidden but farther ones remain`() {
        val lines = listOf("123456", "234567", "New", "Verification code", "Today", "345678", "456789")
        val phone = FakePhone(lines.mapIndexed { i, label -> Row(i + 1, Kind.TEXT, label) })
        val text = Describe.list(Seen.read(phone, phone.width, phone.height), "", 5000).text
        assertFalse("234567" in text)
        assertFalse("345678" in text)
        assertTrue("123456" in text)
        assertTrue("456789" in text)
    }

    @Test fun `a promo code mention does not make a verification code safe`() {
        assertEquals("Promo code 1234", Describe.hideCodes("Promo code 1234"))
        assertEquals("Promo code or verification code (hidden code)",
            Describe.hideCodes("Promo code or verification code 1234"))
    }
}
