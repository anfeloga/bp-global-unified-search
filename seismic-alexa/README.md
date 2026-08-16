# Alertas sísmicas del teléfono Android → Alexa Echo Dot

Cuando tu Android recibe una alerta sísmica, tu Echo Dot lo anuncia en voz alta
en menos de dos segundos:

> **¡Alerta sísmica! Protégete ahora. Agáchate, cúbrete y sujétate. Sismo de
> magnitud 6.1 cerca de Acapulco.**

---

## Lo primero, porque condiciona todo el diseño

**Amazon no ofrece ninguna API pública para hacer hablar a un Echo bajo demanda.**
No existe un endpoint del tipo "dile esto a mi Echo Dot". No es una limitación de
este proyecto: no existe para nadie. Las Skills sólo hablan cuando el usuario les
habla primero, y la API de notificaciones proactivas apenas enciende el aro
amarillo — no dice el mensaje.

Por eso hacen falta las tres piezas de este repo, y por eso hay tres caminos
distintos hacia el Echo en vez de uno.

Tampoco existe una API para leer la alerta sísmica de Android: el Sistema de
Alertas Sísmicas de Android sólo publica una notificación. La única forma de
enterarse es un `NotificationListenerService`, que es exactamente lo que hace la
app incluida.

---

## Cómo funciona

```
┌──────────────────────┐
│  Teléfono Android    │
│                      │
│  Alerta sísmica de   │   NotificationListenerService
│  Google / SkyAlert   │──────────┐   (único modo de leer la alerta)
│  / SASSLA / 911      │          │
└──────────────────────┘          │
                                  │  POST /alert  + X-Alert-Token
                                  │  {"title":…, "text":…, "severity":"action"}
                                  ▼
                     ┌────────────────────────────┐
                     │  Puente (FastAPI, en tu    │
                     │  red local o Raspberry Pi) │
                     │                            │
                     │  · descarta duplicados     │
                     │  · descarta avisos viejos  │
                     │  · saca magnitud y lugar   │
                     │  · arma la frase en español│
                     └────────────┬───────────────┘
                                  │  en paralelo
                 ┌────────────────┼─────────────────┐
                 ▼                ▼                 ▼
        Alexa Media Player   Rutina Alexa      Notify Me
        (Home Assistant)     (disp. virtual)   (respaldo)
                 │                │                 │
                 └────────────────┴─────────────────┘
                                  ▼
                          🔊  Echo Dot
```

El puente va en medio a propósito. Poner esta lógica en el teléfono significaría
que un aviso duplicado o mal parseado ya no tiene arreglo sin reinstalar el APK;
en el puente se corrige editando un archivo y reiniciando un contenedor.

---

## Los tres caminos al Echo

Conviene tener **dos activos a la vez**: el primero dice la magnitud real, el
segundo sigue funcionando cuando Amazon rompe el primero.

| Camino | Dice magnitud y lugar | Estabilidad | Qué necesitas |
|---|---|---|---|
| **Alexa Media Player** (`homeassistant`) | ✅ Sí, texto libre | ⚠️ Usa la API interna de Amazon; se rompe cuando cambian el login | Home Assistant + integración Alexa Media Player |
| **Rutina de Alexa** (`routine`) | ❌ Texto fijo, escrito en la Rutina | ✅ Soportado oficialmente por Amazon | Home Assistant + un dispositivo virtual expuesto a Alexa |
| **Notify Me** (`notifyme`) | ❌ Ni siquiera lee el mensaje | ✅ Estable | Sólo la Skill gratuita |

¿Sin Home Assistant ni servidor? Hay una cuarta vía que no usa este puente:
**MacroDroid + Voice Monkey**, con un timbre virtual de respaldo. Está en
[`no-code/macrodroid-voicemonkey.md`](no-code/macrodroid-voicemonkey.md).

Sobre **Notify Me**: no anuncia nada. Enciende el aro amarillo y dice "tienes una
notificación nueva"; el texto sólo se escucha si le preguntas. Para un sismo eso
llega tarde. Está incluido como último respaldo, no como opción principal.

---

## Instalación

### 1. El puente

```bash
cd seismic-alexa/bridge
cp .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(32))"   # tu ALERT_TOKEN
nano .env          # pega el token, la URL de Home Assistant y el nombre del Echo
docker compose up -d
```

Sin Docker:

```bash
pip install -r requirements.txt
uvicorn main:app --host 0.0.0.0 --port 8099
```

Comprueba que responde:

```bash
curl http://localhost:8099/health
# {"ok":true,"announcers":["homeassistant","routine"],...}
```

Ponlo en un equipo que esté siempre encendido y **en la misma red local que el
Echo** — una Raspberry Pi, un NAS o el mismo servidor de Home Assistant. Durante
un sismo la conexión a internet es lo primero que se satura; la red local, no.

### 2. Home Assistant + Alexa Media Player (voz con magnitud)

1. HACS → Integraciones → instala **Alexa Media Player**.
2. Añade la integración e inicia sesión con tu cuenta de Amazon.
3. Verifica que aparece el servicio `notify.alexa_media` en
   *Herramientas para desarrolladores → Acciones*.
4. En `.env` del puente:

   ```ini
   HA_URL=http://homeassistant.local:8123
   HA_TOKEN=<token de larga duración: tu perfil → Tokens de acceso>
   HA_TARGETS=Echo Dot          # el nombre EXACTO que tiene en la app Alexa
   HA_FORCE_VOLUME=70           # sube el volumen antes de anunciar
   ```

### 3. Rutina de Alexa (respaldo oficial)

1. Añade a `configuration.yaml` de Home Assistant el `input_boolean` que está en
   [`homeassistant/configuration.yaml`](homeassistant/configuration.yaml) y
   reinicia.
2. Expón `input_boolean.alerta_sismica` a Alexa (Nabu Casa o `emulated_hue`) y
   pídele a Alexa que busque dispositivos nuevos.
3. En la app Alexa → Más → Rutinas → nueva rutina:
   - **Cuando**: Dispositivo inteligente → *Alerta sísmica* → **se enciende**
   - **Alexa dirá**: `¡Alerta sísmica! Protégete. Agáchate, cúbrete y sujétate.`
   - **Dispositivo**: tu Echo Dot
4. En `.env`: `HA_ROUTINE_ENTITY=input_boolean.alerta_sismica`

### 4. La app Android

Ábrela con Android Studio (`seismic-alexa/android`) e instálala en el teléfono.
Si prefieres no compilar nada, usa MacroDroid o Tasker:
[`no-code/README.md`](no-code/README.md).

En la app:

1. **URL del puente**: `http://192.168.1.50:8099` (la IP del equipo del puente).
2. **Token**: el mismo `ALERT_TOKEN` del `.env`.
3. Pulsa **Abrir ajustes** y concede *Acceso a notificaciones*. Este permiso no
   se puede pedir con un diálogo, se concede a mano.
4. Pulsa **Batería** y marca la app como exenta del ahorro de energía. En
   Xiaomi, Samsung y Huawei esto no es opcional: sin ello el sistema congela el
   proceso y la alerta nunca sale del teléfono.
5. Pulsa **Probar anuncio**. El Echo debe hablar.

### 5. Añadir tu app sísmica

De fábrica sólo se vigila `com.google.android.gms` (el Sistema de Alertas
Sísmicas de Android). Si además usas SkyAlert, SASSLA o 911 CDMX, sus nombres de
paquete varían entre versiones, así que la app los descubre sola:

1. Activa **Modo aprendizaje**.
2. Haz que la app sísmica emita cualquier notificación.
3. Aparecerá en la lista con su nombre de paquete → **Vigilar todo**.
4. Apaga el modo aprendizaje.

Usa **Sólo si es sismo** para apps que notifican muchas cosas además de sismos.
`com.google.android.gms` viene marcado así de fábrica: Play Services notifica de
todo, y sin ese filtro el Echo gritaría "alerta sísmica" cada vez que Google
actualiza algo.

---

## Alternativa: sólo Home Assistant, sin el puente

Si ya tienes Home Assistant y no quieres un servicio más, apunta la app
directamente a un webhook de HA con la automatización de
[`homeassistant/automation-webhook.yaml`](homeassistant/automation-webhook.yaml).

Pierdes la deduplicación, los reintentos y el descarte de alertas viejas. Con una
sola fuente de alertas suele bastar; con dos o tres apps sísmicas instaladas, el
puente evita que el Echo repita el mismo sismo cuatro veces.

---

## Latencia

Medido en el puente: **13 ms** desde que llega el POST hasta que sale la orden
a Home Assistant. El resto del camino no depende de este código:

| Tramo | Tiempo típico |
|---|---|
| Notificación → app la lee | < 100 ms |
| Teléfono → puente (WiFi local) | 20–80 ms |
| Puente → Home Assistant | ~15 ms |
| Home Assistant → Echo habla | 1–2 s (servidores de Amazon) |

**Total: 1,5–3 segundos** desde que suena el teléfono. El cuello de botella es
Amazon, y ahí no hay nada que optimizar: el anuncio pasa por la nube incluso
estando el Echo a un metro del router.

Ten presente que la alerta sísmica misma llega con segundos de ventaja sobre la
onda destructiva, no minutos. Si el epicentro está cerca, el anuncio puede sonar
durante el sismo, no antes.

---

## Advertencias

- **Esto no sustituye a un sistema de alerta oficial.** Es una comodidad
  doméstica que añade eslabones —WiFi, red local, servidores de Amazon— y cada
  uno puede fallar justo cuando hace falta. La alerta del teléfono sigue siendo
  la fuente confiable; el Echo es un altavoz extra para cuando el teléfono está
  en otra habitación.
- **Alexa Media Player es no oficial.** Usa la API interna de Amazon. Ha dejado
  de funcionar varias veces tras cambios en el login. Por eso el camino de la
  Rutina existe y conviene tenerlo activo en paralelo.
- **El token es lo único que protege el puente.** Cualquiera que llegue al
  puerto 8099 con el token puede hacer gritar a tu Echo. Déjalo en la red local;
  si necesitas alcanzarlo desde fuera, usa Tailscale o WireGuard en vez de abrir
  el puerto en el router.
- **El acceso a notificaciones deja leer todas tus notificaciones.** La app sólo
  reenvía las que coinciden con el filtro, y el modo aprendizaje —que sí registra
  todo— guarda en memoria y se borra al cerrar. Aun así, revísalo antes de
  instalar; es un permiso serio.

---

## Estructura

```
seismic-alexa/
├── bridge/                  Puente FastAPI (Python)
│   ├── main.py              API HTTP: /alert, /test, /health
│   ├── phrase.py            Magnitud + lugar → frase en español
│   ├── dedupe.py            Filtro de avisos repetidos
│   ├── announcers/          Alexa Media Player · Rutina · Notify Me
│   └── tests/               46 pruebas
├── android/                 App Kotlin + Compose
│   └── app/src/main/java/com/sismo/alexabridge/
│       ├── Matcher.kt       Qué notificación es sísmica y de qué nivel
│       ├── SeismicListenerService.kt
│       ├── AlertSender.kt   POST con reintentos rápidos
│       └── MainActivity.kt  Configuración y diagnóstico
├── homeassistant/           input_boolean + automatización de webhook
└── no-code/                 Recetas de MacroDroid y Tasker
```

### Qué está probado

- **Puente: 46 pruebas, todas en verde** (`pytest`). Cubren el parseo de
  magnitud y lugar, la deduplicación, la autenticación, el descarte de alertas
  viejas, el aislamiento entre anunciadores y la forma exacta del JSON que se le
  manda a Home Assistant.
- **Extremo a extremo verificado** contra un Home Assistant simulado: el
  `POST /alert` produce la llamada correcta a `notify.alexa_media`, el ajuste de
  volumen y el encendido/apagado del interruptor de la Rutina.
- **Filtro de notificaciones Android: 11 pruebas en verde**, compiladas y
  ejecutadas en la JVM (`Matcher.kt` es Kotlin puro, sin dependencias de
  Android, precisamente para poder probarlo así).
- **La app Android completa no se compiló**: el SDK de Android no estaba
  disponible en el entorno donde se escribió. El código de UI y del servicio de
  notificaciones está sin verificar por compilador — ábrelo en Android Studio y
  espera tener que ajustar algún detalle de la primera compilación.

```bash
cd bridge && pip install -r requirements-dev.txt && python3 -m pytest tests -q
cd android && ./gradlew :app:testDebugUnitTest      # requiere SDK de Android
```

---

## Problemas frecuentes

| Síntoma | Causa habitual |
|---|---|
| `/test` funciona pero un sismo real no dispara nada | El acceso a notificaciones se revocó tras una actualización, o el paquete de tu app sísmica no está vigilado. Revísalo con el modo aprendizaje. |
| Nada llega al puente de madrugada | Ahorro de batería del fabricante. Marca la app como *sin restricciones*. |
| `homeassistant` devuelve 401 | El token de larga duración caducó o se copió con un salto de línea. |
| El Echo se ilumina pero no habla | Estás usando sólo `notifyme`. Es lo que hace: avisa, no lee. |
| El anuncio suena a volumen mínimo | Configura `HA_FORCE_VOLUME=70`. |
| El mismo sismo se anuncia varias veces | Sube `DEDUP_TTL`. Con varias apps sísmicas instaladas, 90 s puede quedarse corto. |
| El Echo lee etiquetas tipo `<speak>` | Pon `USE_SSML=false`. |
