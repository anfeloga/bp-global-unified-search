package com.sismo.alexabridge

import android.app.Notification
import android.content.ComponentName
import android.content.Context
import android.service.notification.NotificationListenerService
import android.service.notification.StatusBarNotification
import android.util.Log
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.launch

/**
 * Escucha las notificaciones del sistema y reenvía las sísmicas al puente.
 *
 * Este es el único punto del sistema donde se puede "leer" la alerta de Android:
 * el Sistema de Alertas Sísmicas no expone ninguna API pública, sólo publica una
 * notificación. Requiere que el usuario conceda "Acceso a notificaciones" a mano
 * en los ajustes del teléfono — es un permiso que no se puede pedir por diálogo.
 */
class SeismicListenerService : NotificationListenerService() {

    private val scope = CoroutineScope(SupervisorJob() + Dispatchers.IO)
    private lateinit var prefs: Prefs

    override fun onCreate() {
        super.onCreate()
        prefs = Prefs(this)
    }

    override fun onListenerConnected() {
        super.onListenerConnected()
        Log.i(TAG, "escucha de notificaciones conectada")
    }

    override fun onListenerDisconnected() {
        super.onListenerDisconnected()
        Log.w(TAG, "escucha desconectada; solicitando reenlace")
        // Android desvincula el servicio tras actualizaciones o falta de memoria.
        // Sin esto, el puente queda mudo sin avisar hasta el siguiente reinicio.
        requestRebind(componentName(this))
    }

    override fun onNotificationPosted(sbn: StatusBarNotification?) {
        val notification = sbn ?: return
        if (notification.packageName == packageName) return

        val extras = notification.notification?.extras ?: return
        val title = extras.getCharSequence(Notification.EXTRA_TITLE)?.toString()
        // BIG_TEXT trae el cuerpo completo; TEXT suele venir recortado con "…".
        val text = (extras.getCharSequence(Notification.EXTRA_BIG_TEXT)
            ?: extras.getCharSequence(Notification.EXTRA_TEXT))?.toString()

        val result = Matcher.match(
            pkg = notification.packageName,
            title = title,
            text = text,
            watched = prefs.watchedPackages,
            keywordOnly = prefs.keywordOnlyPackages,
        )

        // En modo aprendizaje se registra todo para descubrir paquetes nuevos;
        // fuera de él sólo lo que dispara, para no guardar notificaciones ajenas.
        if (prefs.learnMode || result.matched) {
            NotificationLog.record(
                NotificationLog.Entry(
                    pkg = notification.packageName,
                    title = title.orEmpty(),
                    text = text.orEmpty(),
                    at = notification.postTime,
                    matched = result.matched,
                )
            )
        }

        if (!result.matched) return

        if (!prefs.enabled) {
            Log.i(TAG, "alerta detectada pero el puente está desactivado")
            return
        }
        if (!prefs.isConfigured) {
            Log.w(TAG, "alerta detectada pero falta configurar URL o token")
            prefs.lastError = "Falta configurar la URL del puente o el token"
            return
        }

        Log.i(TAG, "ALERTA SÍSMICA de ${notification.packageName}: $title")

        val payload = AlertSender.buildPayload(
            pkg = notification.packageName,
            title = title,
            text = text,
            severity = result.severity,
            key = notification.key,
            postedAt = notification.postTime,
        )

        scope.launch {
            val outcome = AlertSender.send(prefs.alertUrl, prefs.token, payload)
            if (outcome.ok) {
                prefs.lastSentAt = System.currentTimeMillis()
                prefs.lastError = ""
            } else {
                prefs.lastError = outcome.detail
            }
            NotificationLog.markSent(
                notification.packageName, notification.postTime, outcome.ok, outcome.detail
            )
            Log.i(TAG, "envío ${if (outcome.ok) "ok" else "fallido"}: ${outcome.detail}")
        }
    }

    override fun onNotificationRemoved(sbn: StatusBarNotification?) {
        // No interesa: la alerta ya se anunció cuando llegó.
    }

    companion object {
        private const val TAG = "PuenteSismico"

        fun componentName(context: Context) =
            ComponentName(context, SeismicListenerService::class.java)

        /**
         * True si el usuario concedió "Acceso a notificaciones" a esta app.
         */
        fun isPermissionGranted(context: Context): Boolean {
            val enabled = android.provider.Settings.Secure.getString(
                context.contentResolver, "enabled_notification_listeners"
            ).orEmpty()
            return enabled.split(':').any {
                ComponentName.unflattenFromString(it)?.packageName == context.packageName
            }
        }
    }
}
