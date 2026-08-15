package com.sismo.alexabridge

import android.content.Context

/**
 * Ajustes persistentes de la app.
 *
 * Se usa SharedPreferences y no DataStore a propósito: el servicio de
 * notificaciones lee esto en el instante en que llega la alerta, y una lectura
 * síncrona de memoria no puede quedarse esperando una corrutina.
 */
class Prefs(context: Context) {

    private val sp = context.applicationContext
        .getSharedPreferences("puente_sismico", Context.MODE_PRIVATE)

    /** URL base del puente, sin ruta: http://192.168.1.50:8099 */
    var baseUrl: String
        get() = sp.getString(KEY_BASE_URL, "").orEmpty()
        set(value) = sp.edit().putString(KEY_BASE_URL, value.trim().trimEnd('/')).apply()

    /** Secreto compartido; viaja en la cabecera X-Alert-Token. */
    var token: String
        get() = sp.getString(KEY_TOKEN, "").orEmpty()
        set(value) = sp.edit().putString(KEY_TOKEN, value.trim()).apply()

    /** Interruptor general: permite silenciar el puente sin desinstalar nada. */
    var enabled: Boolean
        get() = sp.getBoolean(KEY_ENABLED, true)
        set(value) = sp.edit().putBoolean(KEY_ENABLED, value).apply()

    /**
     * Modo aprendizaje: registra TODAS las notificaciones para poder descubrir
     * el nombre de paquete de la app sísmica instalada. Consume batería, así que
     * se apaga solo tras un rato de uso.
     */
    var learnMode: Boolean
        get() = sp.getBoolean(KEY_LEARN, false)
        set(value) = sp.edit().putBoolean(KEY_LEARN, value).apply()

    var watchedPackages: Set<String>
        get() = sp.getStringSet(KEY_WATCHED, null) ?: Matcher.DEFAULT_WATCHED
        set(value) = sp.edit().putStringSet(KEY_WATCHED, value).apply()

    var keywordOnlyPackages: Set<String>
        get() = sp.getStringSet(KEY_KEYWORD_ONLY, null) ?: Matcher.DEFAULT_KEYWORD_ONLY
        set(value) = sp.edit().putStringSet(KEY_KEYWORD_ONLY, value).apply()

    /** Momento del último envío correcto, para mostrarlo en la pantalla de estado. */
    var lastSentAt: Long
        get() = sp.getLong(KEY_LAST_SENT, 0L)
        set(value) = sp.edit().putLong(KEY_LAST_SENT, value).apply()

    var lastError: String
        get() = sp.getString(KEY_LAST_ERROR, "").orEmpty()
        set(value) = sp.edit().putString(KEY_LAST_ERROR, value).apply()

    val alertUrl: String get() = "$baseUrl/alert"
    val testUrl: String get() = "$baseUrl/test"

    /** True cuando hay lo mínimo para poder enviar algo. */
    val isConfigured: Boolean get() = baseUrl.isNotEmpty() && token.isNotEmpty()

    fun watch(pkg: String, keywordOnly: Boolean) {
        watchedPackages = watchedPackages + pkg
        keywordOnlyPackages = if (keywordOnly) {
            keywordOnlyPackages + pkg
        } else {
            keywordOnlyPackages - pkg
        }
    }

    fun unwatch(pkg: String) {
        watchedPackages = watchedPackages - pkg
        keywordOnlyPackages = keywordOnlyPackages - pkg
    }

    private companion object {
        const val KEY_BASE_URL = "base_url"
        const val KEY_TOKEN = "token"
        const val KEY_ENABLED = "enabled"
        const val KEY_LEARN = "learn_mode"
        const val KEY_WATCHED = "watched_packages"
        const val KEY_KEYWORD_ONLY = "keyword_only_packages"
        const val KEY_LAST_SENT = "last_sent_at"
        const val KEY_LAST_ERROR = "last_error"
    }
}
