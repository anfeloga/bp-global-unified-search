package com.sismo.alexabridge

import android.content.Intent
import android.net.Uri
import android.os.Bundle
import android.os.PowerManager
import android.provider.Settings
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.Spacer
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.height
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.foundation.lazy.items
import androidx.compose.material3.Button
import androidx.compose.material3.Card
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedButton
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Surface
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.collectAsState
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.setValue
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.text.font.FontFamily
import androidx.compose.ui.text.font.FontWeight
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import kotlinx.coroutines.launch
import java.text.SimpleDateFormat
import java.util.Date
import java.util.Locale

/**
 * Pantalla única de configuración y diagnóstico.
 *
 * La app no tiene que ser bonita, tiene que dejar claro de un vistazo si el
 * puente está vivo: si falla en silencio, uno se entera durante un sismo.
 */
class MainActivity : ComponentActivity() {

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                Surface(modifier = Modifier.fillMaxSize()) {
                    Scaffold { padding ->
                        PantallaPrincipal(Modifier.padding(padding))
                    }
                }
            }
        }
    }
}

@Composable
private fun PantallaPrincipal(modifier: Modifier = Modifier) {
    val context = LocalContext.current
    val prefs = remember { Prefs(context) }
    val alcance = rememberCoroutineScope()

    var baseUrl by remember { mutableStateOf(prefs.baseUrl) }
    var token by remember { mutableStateOf(prefs.token) }
    var activo by remember { mutableStateOf(prefs.enabled) }
    var aprendizaje by remember { mutableStateOf(prefs.learnMode) }
    var vigilados by remember { mutableStateOf(prefs.watchedPackages) }
    var permiso by remember { mutableStateOf(SeismicListenerService.isPermissionGranted(context)) }
    var resultadoPrueba by remember { mutableStateOf("") }

    // El permiso se concede fuera de la app; hay que revisarlo cada vez que se vuelve.
    val lifecycleOwner = LocalLifecycleOwner.current
    DisposableEffect(lifecycleOwner) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_RESUME) {
                permiso = SeismicListenerService.isPermissionGranted(context)
            }
        }
        lifecycleOwner.lifecycle.addObserver(observer)
        onDispose { lifecycleOwner.lifecycle.removeObserver(observer) }
    }

    val entradas by NotificationLog.entries.collectAsState()

    LazyColumn(
        modifier = modifier.fillMaxSize().padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
    ) {
        item {
            Text("Puente Alerta Sísmica → Alexa", style = MaterialTheme.typography.headlineSmall)
        }

        item {
            TarjetaEstado(
                permiso = permiso,
                configurado = prefs.isConfigured,
                activo = activo,
                ultimoEnvio = prefs.lastSentAt,
                ultimoError = prefs.lastError,
                alAbrirAjustes = {
                    context.startActivity(Intent(Settings.ACTION_NOTIFICATION_LISTENER_SETTINGS))
                },
            )
        }

        item {
            Card(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(10.dp)) {
                    Text("Puente", fontWeight = FontWeight.Bold)
                    OutlinedTextField(
                        value = baseUrl,
                        onValueChange = { baseUrl = it; prefs.baseUrl = it },
                        label = { Text("URL del puente") },
                        placeholder = { Text("http://192.168.1.50:8099") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    OutlinedTextField(
                        value = token,
                        onValueChange = { token = it; prefs.token = it },
                        label = { Text("Token compartido") },
                        singleLine = true,
                        modifier = Modifier.fillMaxWidth(),
                    )
                    FilaSwitch("Puente activo", activo) { activo = it; prefs.enabled = it }

                    Row(horizontalArrangement = Arrangement.spacedBy(8.dp)) {
                        Button(
                            enabled = prefs.isConfigured,
                            onClick = {
                                resultadoPrueba = "Enviando…"
                                alcance.launch {
                                    val r = AlertSender.send(prefs.testUrl, prefs.token, "{}")
                                    resultadoPrueba = if (r.ok) {
                                        "Enviado. El Echo debe anunciar la prueba."
                                    } else {
                                        "Falló: ${r.detail}"
                                    }
                                }
                            },
                        ) { Text("Probar anuncio") }

                        OutlinedButton(onClick = { pedirExencionBateria(context) }) {
                            Text("Batería")
                        }
                    }
                    if (resultadoPrueba.isNotEmpty()) {
                        Text(resultadoPrueba, style = MaterialTheme.typography.bodySmall)
                    }
                }
            }
        }

        item {
            Card(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    Text("Apps vigiladas", fontWeight = FontWeight.Bold)
                    if (vigilados.isEmpty()) {
                        Text(
                            "Ninguna. Activa el modo aprendizaje y añade tu app sísmica.",
                            style = MaterialTheme.typography.bodySmall,
                        )
                    }
                    vigilados.sorted().forEach { pkg ->
                        Row(
                            Modifier.fillMaxWidth(),
                            horizontalArrangement = Arrangement.SpaceBetween,
                            verticalAlignment = Alignment.CenterVertically,
                        ) {
                            Column(Modifier.weight(1f)) {
                                Text(pkg, fontFamily = FontFamily.Monospace, style = MaterialTheme.typography.bodySmall)
                                if (pkg in prefs.keywordOnlyPackages) {
                                    Text(
                                        "sólo si menciona un sismo",
                                        style = MaterialTheme.typography.labelSmall,
                                    )
                                }
                            }
                            TextButton(onClick = { prefs.unwatch(pkg); vigilados = prefs.watchedPackages }) {
                                Text("Quitar")
                            }
                        }
                    }
                }
            }
        }

        item {
            Card(Modifier.fillMaxWidth()) {
                Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(8.dp)) {
                    FilaSwitch("Modo aprendizaje", aprendizaje) {
                        aprendizaje = it
                        prefs.learnMode = it
                    }
                    Text(
                        "Registra todas las notificaciones para descubrir el paquete de tu app " +
                            "sísmica. Haz que la app notifique, tócala aquí abajo y añádela. " +
                            "Apágalo cuando termines.",
                        style = MaterialTheme.typography.bodySmall,
                    )
                    if (entradas.isNotEmpty()) {
                        TextButton(onClick = { NotificationLog.clear() }) { Text("Limpiar bitácora") }
                    }
                }
            }
        }

        items(entradas) { entrada ->
            FilaNotificacion(
                entrada = entrada,
                vigilada = entrada.pkg in vigilados,
                alVigilar = { soloPalabraClave ->
                    prefs.watch(entrada.pkg, soloPalabraClave)
                    vigilados = prefs.watchedPackages
                },
            )
        }

        item { Spacer(Modifier.height(24.dp)) }
    }
}

@Composable
private fun TarjetaEstado(
    permiso: Boolean,
    configurado: Boolean,
    activo: Boolean,
    ultimoEnvio: Long,
    ultimoError: String,
    alAbrirAjustes: () -> Unit,
) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(16.dp), verticalArrangement = Arrangement.spacedBy(6.dp)) {
            val listo = permiso && configurado && activo
            Text(
                if (listo) "✅ Vigilando" else "⚠️ No está vigilando",
                style = MaterialTheme.typography.titleMedium,
            )
            if (!permiso) {
                Text("Falta conceder acceso a las notificaciones.")
                Button(onClick = alAbrirAjustes) { Text("Abrir ajustes") }
            }
            if (!configurado) Text("Falta la URL del puente o el token.")
            if (!activo) Text("El puente está desactivado.")
            if (ultimoEnvio > 0) {
                val fecha = SimpleDateFormat("dd/MM HH:mm:ss", Locale.getDefault()).format(Date(ultimoEnvio))
                Text("Último envío correcto: $fecha", style = MaterialTheme.typography.bodySmall)
            }
            if (ultimoError.isNotEmpty()) {
                Text("Último error: $ultimoError", style = MaterialTheme.typography.bodySmall)
            }
        }
    }
}

@Composable
private fun FilaNotificacion(
    entrada: NotificationLog.Entry,
    vigilada: Boolean,
    alVigilar: (Boolean) -> Unit,
) {
    Card(Modifier.fillMaxWidth()) {
        Column(Modifier.padding(12.dp), verticalArrangement = Arrangement.spacedBy(2.dp)) {
            val hora = SimpleDateFormat("HH:mm:ss", Locale.getDefault()).format(Date(entrada.at))
            Text(entrada.pkg, fontFamily = FontFamily.Monospace, style = MaterialTheme.typography.bodySmall)
            Text("$hora · ${entrada.title}", style = MaterialTheme.typography.bodyMedium)
            if (entrada.text.isNotEmpty()) {
                Text(entrada.text, style = MaterialTheme.typography.bodySmall)
            }
            if (entrada.matched) {
                Text(
                    if (entrada.sent) "→ enviado al puente" else "→ detectada · ${entrada.detail}",
                    style = MaterialTheme.typography.labelSmall,
                )
            }
            if (!vigilada) {
                Row(horizontalArrangement = Arrangement.spacedBy(4.dp)) {
                    TextButton(onClick = { alVigilar(false) }) { Text("Vigilar todo") }
                    TextButton(onClick = { alVigilar(true) }) { Text("Sólo si es sismo") }
                }
            }
        }
    }
}

@Composable
private fun FilaSwitch(etiqueta: String, valor: Boolean, alCambiar: (Boolean) -> Unit) {
    Row(
        Modifier.fillMaxWidth(),
        horizontalArrangement = Arrangement.SpaceBetween,
        verticalAlignment = Alignment.CenterVertically,
    ) {
        Text(etiqueta)
        Switch(checked = valor, onCheckedChange = alCambiar)
    }
}

/**
 * Pide quedar exento del ahorro de batería.
 *
 * Sin esto, algunos fabricantes (Xiaomi, Samsung, Huawei) matan el proceso y la
 * alerta nunca sale del teléfono.
 */
private fun pedirExencionBateria(context: android.content.Context) {
    val power = context.getSystemService(PowerManager::class.java)
    if (power?.isIgnoringBatteryOptimizations(context.packageName) == true) {
        context.startActivity(
            Intent(Settings.ACTION_IGNORE_BATTERY_OPTIMIZATION_SETTINGS)
                .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
        )
        return
    }
    context.startActivity(
        Intent(Settings.ACTION_REQUEST_IGNORE_BATTERY_OPTIMIZATIONS)
            .setData(Uri.parse("package:${context.packageName}"))
            .addFlags(Intent.FLAG_ACTIVITY_NEW_TASK)
    )
}
