package terp.core.brains

/** The key name is a label. The phone still keeps keys by full address, including the path. */
enum class AddressProvider(val title: String, val address: String, val keyName: String) {
    OPENAI("OpenAI", "https://api.openai.com/v1", "OPENAI_API_KEY"),
    OPENROUTER("OpenRouter", "https://openrouter.ai/api/v1", "OPENROUTER_API_KEY"),
    GOOGLE("Google Gemini", "https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY");

    companion object {
        fun at(address: String): AddressProvider? {
            val base = address.trim().trimEnd('/')
            return entries.firstOrNull { it.address == base }
        }
    }
}
