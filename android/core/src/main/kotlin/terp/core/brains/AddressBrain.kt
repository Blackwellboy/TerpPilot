package terp.core.brains

import kotlinx.serialization.json.Json
import kotlinx.serialization.json.JsonArray
import kotlinx.serialization.json.JsonObject
import kotlinx.serialization.json.JsonPrimitive
import terp.core.Brain
import terp.core.Down
import terp.core.Line
import java.net.HttpURLConnection

/** A model behind an address that speaks like OpenAI's: a PC in the user's own network, or a service with a key. */
class AddressBrain(
    /** "http://192.168.1.20:8080/v1". Without encryption only inside the user's own network. */
    val address: String,
    val model: String,
    private val rules: String,
    private val key: () -> String? = { null },
    override val sees: Boolean = false,
    override val room: Int = 24_000,
) : Brain {
    private val talk = Conversation(address, model, rules, key, anthropic = false)
    override val name: String get() = model
    override val near: Boolean get() = runCatching { checked(address).local && key().isNullOrBlank() }.getOrDefault(false)
    override suspend fun ask(text: String, picture: ByteArray?, onText: (String) -> Unit): String =
        talk.ask(text, picture.takeIf { sees }, onText)
    override fun fresh() = talk.fresh()
    override fun close() = talk.close()

    companion object {
        /** The models a server has. Throws [Down] with what to do about it. */
        suspend fun models(address: String, key: String? = null): List<String> =
            call(address, "/models", key) { input, _ ->
                val text = input.readText()
                if (text.trimStart().startsWith('<')) throw Down(webPage)
                val response = Json.parseToJsonElement(text) as? JsonObject
                if (response?.containsKey("error") == true) throw problem(0, text, models = true)
                val data = response?.get("data") as? JsonArray
                    ?: throw Down(Line(Line.Key.BRAIN_CHECK_MODEL_ADDRESS))
                val names = data.mapNotNull { item ->
                    val id = (item as? JsonObject)?.get("id") as? JsonPrimitive
                    id?.content?.takeIf { id.isString && it.isNotBlank() }
                }
                if (names.isEmpty()) throw Down(Line(Line.Key.BRAIN_LOAD_MODEL))
                names.distinct()
            }

        /** Why this address cannot be used, as a translatable [Line], or nothing. Does not look up names. */
        fun wrongLine(address: String): Line? = try {
            checked(address)
            null
        } catch (why: Down) {
            why.line
        }

        /** Why this address cannot be used, or nothing. Does not look up names. */
        fun wrong(address: String): String? = wrongLine(address)?.toString()

        /** Open on an IO thread. Plain HTTP stays local. Refuse redirects in the caller. */
        fun connection(address: String): HttpURLConnection = checked(address).open(hasKey = false)
    }
}
