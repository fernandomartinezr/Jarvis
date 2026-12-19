# Jarvis - Asistente de voz local para Windows

Asistente de voz que controla mi PC con Windows: abre programas, controla la música y el volumen y ejecuta rutinas. Todo funciona **en local**, sin servicios de voz en la nube, y con una **palabra de activación "Jarvis" entrenada por mí**.

## Arquitectura

```
Micrófono -> GLaSSIST (detecta "Jarvis") -> Home Assistant
                                              |-- Whisper   (voz -> texto)
                                              |-- Automatización (frase -> acción)
                                              |-- Piper     (texto -> voz)
                                              '-- MQTT (Mosquitto) -> HASS.Agent -> Windows
```

| Componente | Función |
|---|---|
| Home Assistant (Docker) | Cerebro: interpreta las frases y lanza las acciones |
| Mosquitto (Docker) | Broker MQTT entre Home Assistant y el PC |
| Wyoming Whisper (Docker) | Reconocimiento de voz en local (modelo `small`, español) |
| Wyoming Piper (Docker) | Síntesis de voz en local (voz `es_ES-davefx`) |
| HASS.Agent (Windows) | Ejecuta en el PC solo los comandos configurados |
| GLaSSIST (Windows) | Satélite de voz: micrófono, palabra de activación y audio |
| openWakeWord | Modelo propio de palabra de activación "Jarvis" |

## Contenido del repositorio

| Ruta | Descripción |
|---|---|
| `docker-compose.yml` | Define los cuatro contenedores: Home Assistant, Mosquitto, Whisper y Piper |
| `mosquitto/config/mosquitto.conf` | Configuración del broker MQTT |
| `homeassistant/configuration.yaml` | Configuración base de Home Assistant |
| `homeassistant/automations.yaml` | Frases de voz, rutinas y respuestas del asistente |
| `wakeword/` | Modelo de palabra de activación "Jarvis" (`.onnx` y `.tflite`) |

## Comandos de voz

- **Programas:** "abre Steam / Discord / Spotify / Minecraft / el navegador", "cierra Steam / Discord"
- **Rutinas:** "modo gaming", "modo estudio", "buenas noches"
- **Música:** "pon la música", "pausa", "siguiente", "anterior"
- **Volumen:** "sube el volumen", "baja el volumen", "silencia"
- **PC:** "bloquea el PC", "apaga la pantalla", "apaga el PC", "cancela el apagado"

### Rutinas

| Rutina | Acciones |
|---|---|
| Modo gaming | Abre Steam, Discord y Spotify |
| Modo estudio | Cierra Steam y Discord y abre Visual Studio Code |
| Buenas noches | Programa el apagado en 5 minutos, apaga la pantalla y bloquea el PC |

## Comandos de HASS.Agent

La automatización pulsa botones que HASS.Agent publica en Home Assistant mediante MQTT. Estos son los comandos configurados:

| Name | Tipo | Comando |
|---|---|---|
| abrir_steam | Custom | Ruta a `steam.exe` |
| abrir_discord | Custom | `"%LocalAppData%\Discord\Update.exe" --processStart Discord.exe` |
| abrir_spotify | LaunchUrl | `spotify:` |
| abrir_minecraft | Custom | Ruta al launcher |
| abrir_browser | Custom | Ruta al navegador |
| abrir_vscode | Custom | Ruta a `Code.exe` |
| cerrar_steam | Custom | `steam.exe -shutdown` |
| cerrar_discord | Custom | `taskkill /IM Discord.exe /F` |
| apagar_en_30 | Custom | `shutdown /s /t 1800` |
| apagar_en_5 | Custom | `shutdown /s /t 300` |
| cancell_shutdown | Custom | `shutdown /a` |
| cerrar_con_llave | Lock | - |
| monitorenreposo | MonitorSleep | - |
| mediaplaypausa, siguiente_cancion, mediosanterior | Media | - |
| subir_volumen, bajar_volumen, silenciar | Media | - |

## Palabra de activación personalizada

`wakeword/jarvis.onnx` está entrenado con openWakeWord usando el notebook
[openwakeword-colab-2026](https://github.com/pafernanr/openwakeword-colab-2026) en Google Colab.

Configuración usada:

- `TARGET_PHRASE = ['jarvis', 'yarvis']`
- `LANGUAGE = 'es_ES'` (5 voces Piper en castellano)
- 2.000 + 1.000 muestras positivas y negativas, aumento de datos con ruido y reverberación, 20.000 pasos de entrenamiento.

Ajustes necesarios para que funcionara en Colab (diciembre de 2026):

- Entorno de ejecución fijado a la versión `2026.07` (Python 3.12), porque `piper-phonemize` no tiene versión para Python 3.13.
- Stub del módulo `piper_train`, que solo necesita el generador `.pt` en inglés.
- Descarga del modelo `en_us_cmudict_forward.pt` de DeepPhonemizer desde un mirror de Hugging Face, porque el bucket original de S3 devuelve 403.

## Seguridad

- **Lista cerrada de acciones:** el asistente solo puede ejecutar los comandos definidos; nunca ejecuta comandos arbitrarios.
- **Procesamiento local:** el audio no sale del PC.
- **Sin puertos expuestos:** el broker MQTT solo escucha en `127.0.0.1`.
- Los datos sensibles de Home Assistant (`.storage`, `secrets.yaml`, bases de datos) están excluidos del repositorio.

## Puesta en marcha

1. Arrancar los contenedores:
   ```
   docker compose up -d
   ```
2. Crear el usuario de Mosquitto dentro del volumen `mosquitto_auth`:
   ```
   docker compose run --rm mosquitto sh -c "mosquitto_passwd -c /mosquitto/auth/passwd USUARIO && chown mosquitto:mosquitto /mosquitto/auth/passwd && chmod 0600 /mosquitto/auth/passwd"
   ```
3. Configurar Home Assistant en `http://localhost:8123`:
   - Integración **MQTT** (broker `mosquitto`, puerto `1883`).
   - Integraciones **Wyoming** para Whisper (`whisper:10300`) y Piper (`piper:10200`).
   - Asistente de voz con faster-whisper y Piper en español.
   - En *Configuración > Sistema > Red*, URL de red local `http://localhost:8123`.
4. Instalar **HASS.Agent** en Windows, conectarlo a la API de Home Assistant y a MQTT (`127.0.0.1:1883`) y crear los comandos de la tabla anterior.
5. Instalar **GLaSSIST** en modo ESPHome Satellite, añadir el modelo `wakeword/jarvis.onnx` y conectarlo desde la integración ESPHome de Home Assistant (host `host.docker.internal`, puerto `6053`).

## Licencia

- Código y configuración: MIT (ver `LICENSE`).
- `wakeword/jarvis.onnx` y `wakeword/jarvis.tflite`: **solo uso personal y no comercial** (CC BY-NC-SA 4.0), por las licencias de los datos de entrenamiento de openWakeWord.

## Créditos

Home Assistant, Eclipse Mosquitto, Rhasspy (Wyoming, Piper), faster-whisper, HASS.Agent, GLaSSIST, openWakeWord y el notebook [openwakeword-colab-2026](https://github.com/pafernanr/openwakeword-colab-2026).
