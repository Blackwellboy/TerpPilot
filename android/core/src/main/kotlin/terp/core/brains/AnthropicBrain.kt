package terp.core.brains

import terp.core.Brain

/** Claude, with the user's own key. */
class AnthropicBrain(
    val model: String,
    private val rules: String,
    private val key: () -> String?,
    override val sees: Boolean = true,
    override val room: Int = 60_000,
    private val address: String = "https://api.anthropic.com",
) : Brain {
    private val talk = Conversation(address, model, rules, key, anthropic = true)
    override val name: String get() = model
    override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String =
        talk.ask(text, picture.takeIf { sees }, onText)
    override fun fresh() = talk.fresh()
    override fun close() = talk.close()
}
