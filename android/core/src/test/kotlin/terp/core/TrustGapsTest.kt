package terp.core

import org.junit.Assert.*
import org.junit.Test

class TrustGapsTest {
    @Test fun `the length limit applies before trimming the reply`() {
        assertEquals(true, Trust.answer("yes".padEnd(64)))
        assertNull(Trust.answer("yes".padEnd(65)))
    }

    @Test fun `an underscore in the language tag still limits the choice of yes`() {
        assertEquals(true, Trust.answer("yes", "en_GB"))
        assertNull(Trust.answer("oui", "en_GB"))
    }

    @Test fun `hold on declines but a longer sentence about holding does not`() {
        assertEquals(false, Trust.answer("Hold on."))
        assertNull(Trust.answer("Hold on to the receipt"))
    }
}
