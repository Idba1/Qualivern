package com.qualivern.app

import kotlinx.serialization.EncodeDefault
import kotlinx.serialization.ExperimentalSerializationApi
import kotlinx.serialization.Serializable
import java.security.MessageDigest
import java.security.SecureRandom
import java.util.Base64

enum class Provider(val id: String, val label: String) {
    Google("google", "Google"), GitHub("github", "GitHub"),
}

@Serializable
data class Providers(val google: Boolean, val github: Boolean) {
    operator fun get(provider: Provider) = when (provider) {
        Provider.Google -> google
        Provider.GitHub -> github
    }
}

// Do not serialize an absent password at login, even when the serializer encodes defaults.
@OptIn(ExperimentalSerializationApi::class)
@Serializable
class BrowserStart(
    val intent: String, val challenge: String,
    @EncodeDefault(EncodeDefault.Mode.NEVER) val password: String? = null,
    val channel: String = "native",
)

@Serializable
class BrowserFlow(val authorizationUrl: String, val flowId: String)

@Serializable
class BrowserProof(val flowId: String, val code: String, val verifier: String)

@Serializable
class LinkResult(val linked: Boolean)

private val encoder = Base64.getUrlEncoder().withoutPadding()

internal fun verifier(): String =
    encoder.encodeToString(ByteArray(32).also { SecureRandom().nextBytes(it) })

internal fun challenge(verifier: String): String =
    encoder.encodeToString(MessageDigest.getInstance("SHA-256").digest(verifier.toByteArray(Charsets.US_ASCII)))

// Only an opaque flow ID leaves through the system browser. The verifier lives in the
// view model's process memory until cancellation, completion or session expiry.
internal class BrowserAttempt(
    val provider: Provider,
    val link: Boolean,
    private val flow: BrowserFlow,
    private val verifier: String,
) {
    val url = "${API_BASE}auth/oauth/${provider.id}/browser?flowId=${flow.flowId}"

    init {
        if (!flow.flowId.matches(Regex("[A-Za-z0-9_-]{16,128}")) || flow.authorizationUrl != url) {
            throw ApiError(502)
        }
    }

    fun proof(code: String) = BrowserProof(flow.flowId, code, verifier)
}
