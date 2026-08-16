# Sin compilar nada: MacroDroid o Tasker

Si no quieres instalar Android Studio para generar el APK, cualquiera de estas
dos apps hace el mismo trabajo que `SeismicListenerService`: leer la
notificación sísmica y mandar un POST.

La app propia gana en dos cosas: no depende de un producto de terceros y
clasifica el nivel de la alerta (`action` / `aware`) antes de enviarla.

## ¿Tienes dónde correr el puente?

MacroDroid y Tasker sólo cubren el lado del teléfono. Hace falta algo al otro
extremo que convierta la petición HTTP en voz — **la app de Alexa no sirve para
eso: es un control remoto, no un servidor**, y las Rutinas de Alexa no tienen
disparador por HTTP.

- **Sin servidor ni Home Assistant** → **[MacroDroid + Voice
  Monkey](macrodroid-voicemonkey.md)**. Dos servicios gratuitos hacen de
  receptor. Es la ruta más corta y la que incluye los ajustes específicos de
  Xiaomi/HyperOS.
- **Con Raspberry Pi, NAS o Home Assistant siempre encendidos** → sigue en esta
  página: el puente de `bridge/` aporta deduplicación, reintentos y no depender
  de la cuota de un tercero.

---

## MacroDroid (más simple)

1. Instala **MacroDroid** y concédele *Acceso a notificaciones*
   (Ajustes → Notificaciones → Acceso a notificaciones).

2. Crea una macro nueva:

   **Disparador** → *Dispositivo/Eventos* → **Notificación recibida**
   - Aplicación: `Servicios de Google Play` (y tu app sísmica, si tienes)
   - Texto contiene: `sismo` — deja también `terremoto` y `earthquake`
     como disparadores adicionales si tu teléfono está en otro idioma.

   **Acción** → *Conectividad* → **Petición HTTP**
   - Método: `POST`
   - URL: `http://192.168.1.50:8099/alert`
   - Content-Type: `application/json`
   - Cabecera: `X-Alert-Token: TU-TOKEN`
   - Cuerpo:

     ```json
     {"source":"macrodroid","title":"[notification_title]","text":"[notification_message]"}
     ```

     Los corchetes son variables de MacroDroid: se sustituyen al dispararse.

3. **Restricciones**: ninguna. Una alerta sísmica no debe respetar el modo
   silencio ni el horario nocturno — es justo cuando más falta hace.

4. En los ajustes de batería del teléfono, marca MacroDroid como **sin
   restricciones**. Si el sistema la congela, no hay alerta.

---

## Tasker (más control)

Necesita el plugin **AutoNotification** para leer notificaciones.

**Perfil** → *Evento* → *Plugin* → AutoNotification Intercept
- Apps: Servicios de Google Play + tu app sísmica
- Filtro de texto: `sismo|terremoto|earthquake` (marca *Regex*)

**Tarea** asociada, una sola acción — *Net* → **HTTP Request**:

| Campo | Valor |
|---|---|
| Method | `POST` |
| URL | `http://192.168.1.50:8099/alert` |
| Headers | `X-Alert-Token:TU-TOKEN`<br>`Content-Type:application/json` |
| Body | `{"source":"tasker","title":"%antitle","text":"%antext"}` |
| Timeout | `10` |

Sube la prioridad del perfil y desactiva el ahorro de batería para Tasker.

---

## Comprobar que funciona

Con el puente corriendo, desde cualquier PC de la misma red:

```bash
curl -X POST http://192.168.1.50:8099/test -H 'X-Alert-Token: TU-TOKEN'
```

El Echo debe anunciar la prueba. Si eso funciona pero la macro no, el problema
está en el disparador de la notificación, no en el puente — revisa el filtro de
texto y que el acceso a notificaciones siga concedido (Android lo revoca a veces
tras actualizar).

## Probar la alerta sísmica de verdad

Android trae un simulador oculto de su Sistema de Alertas Sísmicas, pero sólo
está disponible en compilaciones de desarrollo. En un teléfono normal la única
prueba real es esperar un sismo, así que conviene verificar la cadena por
partes: `/test` prueba puente + Echo, y el **modo aprendizaje** de la app propia
(o el registro de macros de MacroDroid) confirma que la notificación se está
leyendo.
