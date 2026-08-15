package com.sismo.alexabridge

import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

/**
 * Bitácora en memoria de las últimas notificaciones vistas.
 *
 * Sirve para el modo aprendizaje: el usuario abre su app sísmica, la hace
 * notificar, y aquí aparece el nombre de paquete exacto que hay que vigilar.
 * Es deliberadamente volátil — son datos de diagnóstico, no vale la pena
 * escribir notificaciones ajenas en disco.
 */
object NotificationLog {

    private const val MAX_ENTRIES = 60

    data class Entry(
        val pkg: String,
        val title: String,
        val text: String,
        val at: Long,
        val matched: Boolean,
        val sent: Boolean = false,
        val detail: String = "",
    )

    private val _entries = MutableStateFlow<List<Entry>>(emptyList())
    val entries: StateFlow<List<Entry>> = _entries.asStateFlow()

    fun record(entry: Entry) {
        _entries.value = (listOf(entry) + _entries.value).take(MAX_ENTRIES)
    }

    /** Marca el resultado del envío sobre la entrada más reciente de ese paquete. */
    fun markSent(pkg: String, at: Long, sent: Boolean, detail: String) {
        _entries.value = _entries.value.map { entry ->
            if (entry.pkg == pkg && entry.at == at) {
                entry.copy(sent = sent, detail = detail)
            } else {
                entry
            }
        }
    }

    fun clear() {
        _entries.value = emptyList()
    }
}
