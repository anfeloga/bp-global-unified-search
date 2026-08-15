package com.sismo.alexabridge

/**
 * Decide si una notificación del teléfono es una alerta sísmica.
 *
 * El filtro tiene dos niveles porque las fuentes son de dos tipos:
 *
 *  - Apps dedicadas (SkyAlert, SASSLA, 911 CDMX): todo lo que emiten es sísmico,
 *    basta con que el paquete esté vigilado.
 *  - Google Play Services (`com.google.android.gms`), que manda el Sistema de
 *    Alertas Sísmicas de Android pero también decenas de notificaciones sin
 *    relación. Ahí se exige además una palabra clave.
 *
 * Sin esa distinción, o se cuelan avisos de actualización de Play Services, o se
 * pierden alertas de apps que no usan la palabra "sismo" en el título.
 *
 * Código Kotlin puro y sin dependencias de Android, para poder probarlo en la JVM.
 */
object Matcher {

    /** Paquetes vigilados de fábrica. Ajustables desde la pantalla de ajustes. */
    val DEFAULT_WATCHED = setOf(
        "com.google.android.gms",          // Sistema de Alertas Sísmicas de Android
    )

    /**
     * Paquetes ruidosos: se vigilan, pero sólo disparan si además hay palabra clave.
     */
    val DEFAULT_KEYWORD_ONLY = setOf(
        "com.google.android.gms",
    )

    /** Sin acentos: el texto se normaliza antes de comparar. */
    val DEFAULT_KEYWORDS = listOf(
        "sismo",
        "sismica",
        "sismico",
        "terremoto",
        "earthquake",
        "temblor",
        "seismic",
        "alerta sismica",
    )

    /** Frases de la alerta de sacudida fuerte de Google (nivel "Take Action"). */
    private val ACTION_HINTS = listOf(
        "protegete",
        "take action",
        "agachate",
        "cubrete",
        "actua ahora",
        "sacudida fuerte",
        "strong shaking",
        "sujetate",
    )

    /** Frases del nivel informativo ("Be Aware"). */
    private val AWARE_HINTS = listOf(
        "ten cuidado",
        "be aware",
        "sismo detectado",
        "earthquake detected",
        "sacudida ligera",
        "light shaking",
    )

    enum class Severity(val wire: String) {
        ACTION("action"),
        AWARE("aware"),
        UNKNOWN("unknown"),
    }

    data class Result(val matched: Boolean, val severity: Severity)

    /**
     * Quita acentos y pasa a minúsculas para que "sísmica" y "sismica" coincidan.
     */
    fun normalize(text: String?): String {
        if (text.isNullOrEmpty()) return ""
        val sb = StringBuilder(text.length)
        for (ch in text.lowercase()) {
            sb.append(
                when (ch) {
                    'á', 'à', 'ä', 'â' -> 'a'
                    'é', 'è', 'ë', 'ê' -> 'e'
                    'í', 'ì', 'ï', 'î' -> 'i'
                    'ó', 'ò', 'ö', 'ô' -> 'o'
                    'ú', 'ù', 'ü', 'û' -> 'u'
                    'ñ' -> 'n'
                    else -> ch
                }
            )
        }
        return sb.toString()
    }

    fun detectSeverity(title: String?, text: String?): Severity {
        val blob = normalize("${title.orEmpty()} ${text.orEmpty()}")
        if (ACTION_HINTS.any { blob.contains(it) }) return Severity.ACTION
        if (AWARE_HINTS.any { blob.contains(it) }) return Severity.AWARE
        return Severity.UNKNOWN
    }

    /**
     * @param pkg paquete que emitió la notificación
     * @param watched paquetes vigilados
     * @param keywordOnly subconjunto de [watched] que además exige palabra clave
     */
    fun match(
        pkg: String,
        title: String?,
        text: String?,
        watched: Set<String> = DEFAULT_WATCHED,
        keywordOnly: Set<String> = DEFAULT_KEYWORD_ONLY,
        keywords: List<String> = DEFAULT_KEYWORDS,
    ): Result {
        if (pkg !in watched) return Result(false, Severity.UNKNOWN)

        if (pkg in keywordOnly) {
            val blob = normalize("${title.orEmpty()} ${text.orEmpty()}")
            val hit = keywords.any { blob.contains(normalize(it)) }
            if (!hit) return Result(false, Severity.UNKNOWN)
        }

        return Result(true, detectSeverity(title, text))
    }
}
