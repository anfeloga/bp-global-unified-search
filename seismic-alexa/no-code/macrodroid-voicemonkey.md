# MacroDroid + Voice Monkey → Echo Dot

Guía para tener el anuncio funcionando **sin servidor, sin Home Assistant y sin
compilar nada**. Sólo el teléfono y dos servicios gratuitos.

Probado contra la documentación de agosto de 2026. Las notas de Xiaomi son para
HyperOS (Xiaomi 13T), pero valen para cualquier MIUI/HyperOS.

```
Alerta sísmica de Android
        │
        ▼
   MacroDroid  ──┬──►  Voice Monkey      ──►  🔊 "Sismo de magnitud 6.1
   (lee la       │     (anuncio hablado)          cerca de Acapulco"
   notificación) │
                 └──►  URL Routine Trigger ──►  Rutina de Alexa
                       (timbre virtual)          🔊 texto fijo, de respaldo
```

Las dos salidas van **en paralelo, a propósito**: Voice Monkey da el dato útil
pero tiene cuota mensual; el timbre virtual no dice la magnitud pero no se agota.
Si una falla, la otra suena.

---

## Parte 1 · Voice Monkey (la voz con magnitud)

1. Entra a **voicemonkey.io** y crea una cuenta con tu cuenta de Amazon (la
   misma del Echo Dot — si no, no verá tus dispositivos).

2. En la app de Alexa, busca y **activa la skill "Voice Monkey"**, e inicia
   sesión con la misma cuenta.

3. En la consola de Voice Monkey crea un dispositivo de tipo **Speaker** y
   asígnalo a tu **Echo Dot**. Anota su **ID de dispositivo**.

4. Ve a **Settings → API Credentials** y copia tu **token**.

5. En esa misma consola hay un ejemplo de petición ya armado con tu token y tu
   dispositivo. **Cópialo de ahí**: es la fuente fiable si la API cambia de
   forma respecto a lo que dice esta guía.

La llamada que usarás es:

```
POST https://api-v3.voicemonkey.io/announce
Authorization: <tu token>
Content-Type: application/json

{"device": "TU-DEVICE-ID", "speech": "el texto que dirá Alexa"}
```

> **Cuota**: el plan gratuito da **200 peticiones al mes**. Para sismos sobra,
> pero cada prueba que hagas gasta una. Si se agota, la API responde
> `MONTHLY_QUOTA_EXCEEDED` y deja de anunciar hasta el mes siguiente — razón de
> más para tener el respaldo de la Parte 2.

---

## Parte 2 · URL Routine Trigger (el respaldo)

1. Entra a **virtualsmarthome.xyz/url_routine_trigger** e inicia sesión con tu
   cuenta de Amazon.

2. Crea un disparador llamado `Alerta sismica` (sin acento: Alexa se lleva mejor
   con los nombres de dispositivo sin tildes). Te dará una **URL**; cópiala.

3. En la app de Alexa, **activa la skill "URL Routine Trigger"** e inicia sesión.

4. Pídele a Alexa que **busque dispositivos nuevos**. El disparador aparecerá
   como un **timbre (doorbell)**.

5. App de Alexa → **Más → Rutinas → +**:
   - **Cuando**: Dispositivo inteligente → *Alerta sismica* → se detecta
   - **Alexa dirá**: `¡Alerta sísmica! Protégete. Agáchate, cúbrete y sujétate.`
   - **Dispositivo**: tu Echo Dot

Abrir esa URL en el navegador debe hacer hablar al Echo. Pruébalo antes de seguir
— si no funciona aquí, tampoco funcionará desde MacroDroid.

---

## Parte 3 · El macro en MacroDroid

No incluyo un archivo `.macro` para importar: el formato de exportación de
MacroDroid no está documentado y cambia entre versiones, así que un archivo
inventado se rechazaría al importarlo o, peor, se importaría a medias. Son cinco
minutos a mano.

### Disparador

**Dispositivo/Eventos → Notificación recibida**

| Campo | Valor |
|---|---|
| Aplicaciones | `Servicios de Google Play` (y tu app sísmica, si tienes SkyAlert / SASSLA / 911) |
| El texto contiene | `sismo` |

Añade **disparadores adicionales** iguales para `terremoto` y `earthquake` — si
el teléfono está en inglés o la app usa otra palabra, con uno solo se te escapa.

> MacroDroid necesita **Acceso a notificaciones** para esto:
> Ajustes → Notificaciones → Acceso a notificaciones → MacroDroid.

### Acción 1 · Voice Monkey

**Conectividad → Petición HTTP**

| Campo | Valor |
|---|---|
| Método | `POST` |
| URL | `https://api-v3.voicemonkey.io/announce` |
| Content-Type | `application/json` |
| Cabecera | `Authorization: TU-TOKEN` |
| Cuerpo | ver abajo |

```json
{"device":"TU-DEVICE-ID","speech":"¡Alerta sísmica! Protégete ahora. Agáchate, cúbrete y sujétate. [notification_message] ¡Alerta sísmica! [notification_message]"}
```

`[notification_message]` es *texto mágico* de MacroDroid: se sustituye por el
cuerpo de la notificación, que es donde vienen la magnitud y el lugar. Puedes
insertarlo con el botón de texto mágico en vez de teclearlo.

La frase va **repetida a propósito**. En un sismo, la primera mitad se pierde
mientras uno cae en cuenta de qué está oyendo.

Usa **POST con cuerpo JSON**, no GET con parámetros: el texto lleva acentos y
signos de admiración, y en GET habría que codificarlos en la URL.

### Acción 2 · El timbre de respaldo

**Conectividad → Petición HTTP**

| Campo | Valor |
|---|---|
| Método | `GET` |
| URL | la que te dio URL Routine Trigger |

### Enfriamiento (importante)

Android **actualiza** la notificación sísmica conforme refina la magnitud, y cada
actualización vuelve a disparar el macro. Sin freno, el Echo se encima consigo
mismo tres o cuatro veces y además gasta tu cuota de Voice Monkey.

En las opciones del macro (⋮ sobre el macro, en la lista) busca el
**temporizador de enfriamiento / cooldown** y ponlo en **90 segundos**. Es lo
mismo que hace `dedupe.py` en la versión con servidor.

### Restricciones

**Ninguna.** Nada de "sólo con pantalla encendida", "sólo en WiFi" ni horarios.
Una alerta sísmica a las 3 de la mañana es exactamente la que más importa.

---

## Parte 4 · Xiaomi 13T (HyperOS)

Esto no es opcional. HyperOS congela procesos en segundo plano con bastante
agresividad, y cuando lo hace **no avisa**: el macro simplemente deja de
dispararse y te enteras el día del sismo.

En **Ajustes → Aplicaciones → MacroDroid**:

- **Autoinicio** → activado
- **Ahorro de batería** → *Sin restricciones*
- **Permitir actividad en segundo plano** → activado
- **Acceso a notificaciones** → concedido

Y en la pantalla de **apps recientes**: desliza hacia abajo sobre MacroDroid y
ponle el **candado**, para que no se cierre al limpiar la lista.

Además, activa la notificación persistente de MacroDroid (en sus ajustes). Es fea
pero es el seguro: si desaparece de la barra de estado, el sistema mató la app.

> HyperOS revierte alguno de estos permisos tras ciertas actualizaciones del
> sistema. Vale la pena reprobar el macro cada par de meses.

---

## Parte 5 · Probar

**Sin gastar cuota**, prueba primero cada eslabón por separado:

1. **El timbre**: abre la URL de URL Routine Trigger en el navegador del
   teléfono. El Echo debe decir el texto fijo. *(Gratis, ilimitado.)*
2. **Voice Monkey**: dispara el macro a mano (botón ▶ en MacroDroid). El Echo
   debe decir la frase completa. *(Gasta 1 de tus 200.)*
3. **La notificación**: activa el registro del sistema en MacroDroid
   (Ajustes → Registro del sistema) y verifica que el disparador se activa
   cuando llega una notificación con la palabra `sismo`.

Android trae un simulador de su alerta sísmica, pero sólo en compilaciones de
desarrollo — en un teléfono normal no hay forma de generar una alerta real de
prueba. Por eso conviene verificar la cadena por partes.

---

## Fallos típicos

| Síntoma | Causa habitual |
|---|---|
| El macro funciona al pulsar ▶ pero nunca solo | Acceso a notificaciones revocado, o el filtro de texto no coincide. Revisa el registro del sistema. |
| Dejó de funcionar sin tocar nada | HyperOS mató MacroDroid. Revisa la Parte 4; la notificación persistente te lo confirma. |
| `MONTHLY_QUOTA_EXCEEDED` | Se agotaron las 200 peticiones. El timbre de respaldo sigue funcionando. |
| El Echo dice el texto a medias o con etiquetas | Comillas sin escapar dentro del JSON. Quita comillas dobles del texto. |
| El Echo repite el mismo sismo varias veces | Falta el enfriamiento de 90 s. |
| Suena bajísimo de madrugada | Añade una acción previa en la Rutina de Alexa que suba el volumen del Echo. |

---

## Lo que estás aceptando con esta ruta

Es la más rápida de montar, y por eso es la que recomiendo para empezar. Pero
conviene tenerlo claro:

- **Dependes de dos servicios de terceros gratuitos.** Si Voice Monkey cierra,
  cambia su API o su plan gratuito, tu alerta deja de sonar. Nada te avisará.
- **Todo pasa por internet**, incluyendo la nube de Amazon. Eso también ocurre
  con la versión con servidor — Alexa nunca habla sin conexión — pero aquí se
  suman dos saltos más.
- **No hay reintentos.** Si la petición falla, se perdió. La versión con el
  puente reintenta tres veces en menos de dos segundos.

Y lo de siempre: **esto no sustituye a la alerta oficial de tu teléfono.** Es un
altavoz extra para cuando el teléfono está en otra habitación.
