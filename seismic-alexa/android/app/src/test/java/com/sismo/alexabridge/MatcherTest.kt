package com.sismo.alexabridge

import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

/**
 * Pruebas del filtro de notificaciones. Kotlin puro, corren en la JVM sin
 * emulador: `./gradlew :app:testDebugUnitTest`
 */
class MatcherTest {

    private val skyalert = "com.skyalert.android"
    private val gms = "com.google.android.gms"

    @Test
    fun `paquete no vigilado nunca dispara`() {
        val r = Matcher.match("com.whatsapp", "Sismo", "Sismo de magnitud 6.1")
        assertFalse(r.matched)
    }

    @Test
    fun `alerta sismica de google dispara`() {
        val r = Matcher.match(gms, "Alerta de terremoto", "Sismo de magnitud 6.1 cerca de Acapulco")
        assertTrue(r.matched)
    }

    @Test
    fun `notificacion ruidosa de play services no dispara`() {
        // El caso que arruina el sistema si no se filtra: GMS notifica de todo.
        val r = Matcher.match(gms, "Google Play Services", "Se actualizó la protección de tu cuenta")
        assertFalse(r.matched)
    }

    @Test
    fun `app dedicada dispara sin necesidad de palabra clave`() {
        val watched = Matcher.DEFAULT_WATCHED + skyalert
        val r = Matcher.match(skyalert, "SkyAlert", "Alerta en curso", watched = watched)
        assertTrue(r.matched)
    }

    @Test
    fun `los acentos no impiden la coincidencia`() {
        val r = Matcher.match(gms, "Alerta sísmica", "Actívate")
        assertTrue(r.matched)
    }

    @Test
    fun `detecta el nivel de proteccion inmediata`() {
        val r = Matcher.match(gms, "Protégete", "Agáchate, cúbrete y sujétate. Sismo cerca de ti")
        assertTrue(r.matched)
        assertEquals(Matcher.Severity.ACTION, r.severity)
    }

    @Test
    fun `detecta el nivel informativo`() {
        val r = Matcher.match(gms, "Ten cuidado", "Sismo detectado cerca de ti")
        assertEquals(Matcher.Severity.AWARE, r.severity)
    }

    @Test
    fun `sin pistas de nivel queda desconocido`() {
        val watched = Matcher.DEFAULT_WATCHED + skyalert
        val r = Matcher.match(skyalert, "SkyAlert", "Evento en proceso", watched = watched)
        assertTrue(r.matched)
        assertEquals(Matcher.Severity.UNKNOWN, r.severity)
    }

    @Test
    fun `titulo o texto nulos no revientan`() {
        val r = Matcher.match(gms, null, null)
        assertFalse(r.matched)
    }

    @Test
    fun `normalize quita acentos y baja a minusculas`() {
        assertEquals("alerta sismica", Matcher.normalize("Alerta Sísmica"))
        assertEquals("nino", Matcher.normalize("Niño"))
        assertEquals("", Matcher.normalize(null))
    }

    @Test
    fun `el nivel de accion gana sobre el informativo si aparecen ambos`() {
        // Google actualiza la misma notificación de "ten cuidado" a "protégete".
        val severity = Matcher.detectSeverity("Ten cuidado", "Protégete ahora, sacudida fuerte")
        assertEquals(Matcher.Severity.ACTION, severity)
    }
}
