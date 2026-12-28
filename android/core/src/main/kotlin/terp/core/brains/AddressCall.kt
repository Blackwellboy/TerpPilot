package terp.core.brains

import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.suspendCancellableCoroutine
import terp.core.Down
import terp.core.Line
import java.io.BufferedReader
import java.io.FilterInputStream
import java.io.InputStream
import java.net.HttpURLConnection
import java.net.SocketException
import java.net.SocketTimeoutException
import java.net.URI
import java.net.UnknownHostException
import java.util.concurrent.atomic.AtomicReference
import javax.net.ssl.SSLException
import kotlin.coroutines.EmptyCoroutineContext

/** Stop waiting even if the platform blocks a socket read or disconnect. */
internal suspend fun <T> call(
    address: String,
    path: String,
    key: String?,
    body: ByteArray? = null,
    anthropic: Boolean = false,
    open: (URI, Boolean) -> HttpURLConnection = URI::open,
    read: (BufferedReader, () -> Unit) -> T,
): T = suspendCancellableCoroutine { waiting ->
    val active = AtomicReference<HttpURLConnection>()
    waiting.invokeOnCancellation {
        active.get()?.let { Dispatchers.IO.dispatch(EmptyCoroutineContext) { it.disconnect() } }
    }
    fun check() {
        if (!waiting.isActive) throw CancellationException()
    }
    Dispatchers.IO.dispatch(EmptyCoroutineContext) {
        val result = runCatching {
            check()
            val base = checked(address)
            val fixed = anthropic || AddressProvider.at(address) != null
            val suffix = if (base.rawPath.trim('/').isEmpty() && !anthropic) "/v1" else ""
            var url = checked(base.toString().trimEnd('/') + suffix + path)
            val secret = key.orEmpty().trim()
            if (secret.any { it !in '!'..'~' } || fixed && secret.isEmpty()) {
                throw Down(Line(Line.Key.BRAIN_CHECK_KEY))
            }
            for (hop in 0..4) {
                check()
                val connection = open(url, secret.isNotEmpty())
                active.set(connection)
                try {
                    check()
                    connection.apply {
                        if (anthropic) {
                            setRequestProperty("x-api-key", secret)
                            setRequestProperty("anthropic-version", "2023-06-01")
                        } else if (secret.isNotEmpty()) setRequestProperty("Authorization", "Bearer $secret")
                        if (body == null) readTimeout = 8_000 else {
                            requestMethod = "POST"
                            doOutput = true
                            setFixedLengthStreamingMode(body.size)
                            setRequestProperty("Content-Type", "application/json")
                            setRequestProperty("Accept", "text/event-stream")
                            outputStream.use { it.write(body) }
                        }
                    }
                    check()
                    val code = connection.responseCode
                    if (code in 300..399) {
                        // A preset has a fixed destination. Never replay its request at another path.
                        if (fixed || code !in listOf(301, 302, 303, 307, 308)) {
                            throw Down(Line(Line.Key.BRAIN_REDIRECTED))
                        }
                        url = url.redirect(connection.getHeaderField("Location"))
                        if (body != null && code == 303) throw Down(Line(Line.Key.BRAIN_ENTER_NEW_ADDRESS))
                        continue
                    }
                    if (code == 401 || code == 402 || code == 403) throw problem(code, "")
                    if (connection.contentType?.startsWith("text/html", true) == true) throw Down(webPage)
                    if (code != 200) {
                        val part = ByteArray(4096)
                        var size = 0
                        connection.errorStream?.use { input ->
                            while (size < part.size) {
                                check()
                                val n = input.read(part, size, part.size - size)
                                if (n <= 0) break
                                size += n
                            }
                        }
                        throw problem(code, String(part, 0, size), body == null)
                    }
                    return@runCatching Limited(connection.inputStream).bufferedReader().use { read(it, ::check) }
                } finally {
                    active.set(null)
                    connection.disconnect()
                }
            }
            throw Down(Line(Line.Key.BRAIN_TOO_MANY_REDIRECTS))
        }.recoverCatching { error ->
            throw when (error) {
                is CancellationException, is Down, is Error -> error
                is SSLException -> Down(Line(Line.Key.BRAIN_SSL))
                is SocketTimeoutException -> Down(Line(Line.Key.BRAIN_TIMEOUT))
                is UnknownHostException -> Down(Line(Line.Key.BRAIN_UNKNOWN_HOST))
                is SocketException -> Down(Line(Line.Key.BRAIN_SOCKET))
                is IllegalArgumentException -> Down(Line(Line.Key.BRAIN_MODEL_LANGUAGE))
                else -> Down(Line(Line.Key.BRAIN_UNREACHABLE))
            }
        }
        waiting.resumeWith(result)
    }
}

internal val webPage = Line(Line.Key.BRAIN_WEB_PAGE)

// Bound both a model list and an endless or unterminated line from a server.
private class Limited(input: InputStream) : FilterInputStream(input) {
    private var left = 4 * 1024 * 1024
    override fun read(buffer: ByteArray, offset: Int, length: Int): Int {
        if (left <= 0) throw Down(Line(Line.Key.BRAIN_REPLY_TOO_LONG))
        val n = super.read(buffer, offset, minOf(left, length))
        if (n > 0) left -= n
        return n
    }
}

internal fun problem(code: Int, detail: String, models: Boolean = false): Down {
    val text = detail.lowercase()
    return Down(when {
        code == 401 || code == 403 || "authentication_error" in text || "invalid_api_key" in text ||
            "api_key_invalid" in text || "api key not valid" in text -> Line(Line.Key.BRAIN_CHECK_KEY)
        code == 402 || "credit balance" in text || "insufficient_quota" in text ||
            "insufficient credits" in text || "out of credits" in text || "billing_hard_limit_reached" in text ->
            Line(Line.Key.BRAIN_CREDIT)
        text.trimStart().startsWith('<') -> webPage
        "out of memory" in text || "more memory" in text || "insufficient memory" in text ->
            Line(Line.Key.BRAIN_OUT_OF_MEMORY)
        "no model" in text && "loaded" in text -> Line(Line.Key.BRAIN_LOAD_MODEL)
        "failed loading" in text || "error loading" in text -> Line(Line.Key.BRAIN_FAILED_LOADING)
        "loading model" in text || "loading the model" in text || "model is loading" in text ||
            "model is still loading" in text || "being loaded" in text ->
            Line(Line.Key.BRAIN_STILL_LOADING)
        code == 413 || "context" in text -> Line(Line.Key.BRAIN_OUT_OF_ROOM)
        code == 404 && (models || "endpoint" in text || "route" in text || "<html" in text) ->
            Line(Line.Key.BRAIN_CHECK_ADDRESS)
        code == 404 || "model_not_found" in text || "invalid_model" in text || "unknown model" in text ||
            "not a valid model" in text || "model" in text && "does not exist" in text ->
            Line(Line.Key.BRAIN_CHOOSE_AVAILABLE)
        code in listOf(429, 503, 529) || "overloaded" in text || "rate_limit" in text ->
            Line(Line.Key.BRAIN_BUSY)
        code == 400 || code == 422 -> Line(Line.Key.BRAIN_CANNOT_HANDLE)
        else -> Line(Line.Key.BRAIN_SERVER_PROBLEM)
    })
}
