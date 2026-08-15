package com.sismo.alexabridge

import android.util.Log
import kotlinx.coroutines.delay
import kotlinx.coroutines.withContext
import kotlinx.coroutines.Dispatchers
import okhttp3.MediaType.Companion.toMediaType
import okhttp3.OkHttpClient
import okhttp3.Request
import okhttp3.RequestBody.Companion.toRequestBody
import org.json.JSONObject
import java.util.concurrent.TimeUnit

/**
 * Envía la alerta al puente.
 *
 * Los tiempos están calibrados para un sismo, no para una app cualquiera: los
 * timeouts son cortos y los reintentos rápidos. Un aviso que llega 30 segundos
 * tarde no sirve de nada, así que más vale rendirse pronto que insistir.
 */
object AlertSender {

    private const val TAG = "PuenteSismico"
    private const val MAX_ATTEMPTS = 3

    /** Espera antes de cada reintento. El primer intento sale de inmediato. */
    private val BACKOFF_MS = longArrayOf(0, 400, 1200)

    private val client = OkHttpClient.Builder()
        .connectTimeout(3, TimeUnit.SECONDS)
        .writeTimeout(3, TimeUnit.SECONDS)
        .readTimeout(5, TimeUnit.SECONDS)
        .retryOnConnectionFailure(true)
        .build()

    private val JSON = "application/json; charset=utf-8".toMediaType()

    data class Outcome(val ok: Boolean, val detail: String)

    fun buildPayload(
        pkg: String,
        title: String?,
        text: String?,
        severity: Matcher.Severity,
        key: String?,
        postedAt: Long,
    ): String = JSONObject().apply {
        put("source", pkg)
        put("title", title.orEmpty())
        put("text", text.orEmpty())
        put("severity", severity.wire)
        put("key", key.orEmpty())
        put("posted_at", postedAt)
    }.toString()

    suspend fun send(url: String, token: String, payload: String): Outcome =
        withContext(Dispatchers.IO) {
            var lastError = "sin intentos"

            for (attempt in 0 until MAX_ATTEMPTS) {
                if (BACKOFF_MS[attempt] > 0) delay(BACKOFF_MS[attempt])

                val request = Request.Builder()
                    .url(url)
                    .addHeader("X-Alert-Token", token)
                    .post(payload.toRequestBody(JSON))
                    .build()

                try {
                    client.newCall(request).execute().use { response ->
                        if (response.isSuccessful) {
                            return@withContext Outcome(true, "HTTP ${response.code}")
                        }
                        lastError = "HTTP ${response.code}"
                        // Un 401 es configuración equivocada, no un fallo de red:
                        // reintentar sólo gasta batería y tiempo.
                        if (response.code == 401 || response.code == 403) {
                            return@withContext Outcome(false, "$lastError (token incorrecto)")
                        }
                    }
                } catch (e: Exception) {
                    lastError = e.javaClass.simpleName + ": " + (e.message ?: "")
                    Log.w(TAG, "intento ${attempt + 1} falló: $lastError")
                }
            }

            Outcome(false, lastError)
        }
}
