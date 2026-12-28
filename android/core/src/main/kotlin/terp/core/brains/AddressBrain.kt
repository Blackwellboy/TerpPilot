package terp.core.brains

import terp.core.Down
import terp.core.Line

class AddressBrain {
    companion object {
        /** Why this address cannot be used, as a translatable [Line], or nothing. Does not look up names. */
        fun wrongLine(address: String): Line? = try {
            checked(address)
            null
        } catch (why: Down) {
            why.line
        }

        /** Why this address cannot be used, or nothing. Does not look up names. */
        fun wrong(address: String): String? = wrongLine(address)?.toString()
    }
}
