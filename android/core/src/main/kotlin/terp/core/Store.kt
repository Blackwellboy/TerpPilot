package terp.core

/** Where small things are kept: settings, history, notes, routines. The app has files that only it can read; the tests have a map. */
interface Store {
    fun read(name: String): String?
    /** Whole or not at all: what was there before stays if this fails. */
    fun write(name: String, text: String)
    fun delete(name: String)
}

class MemoryStore : Store {
    private val all = java.util.concurrent.ConcurrentHashMap<String, String>()
    override fun read(name: String) = all[name]
    override fun write(name: String, text: String) { all[name] = text }
    override fun delete(name: String) { all.remove(name) }
}
