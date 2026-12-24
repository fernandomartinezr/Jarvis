# Jarvis - Asistente de voz local para Windows

Asistente de voz que controla mi PC con Windows: abre programas, controla la música y el volumen, ejecuta rutinas y responde preguntas. Los comandos se procesan **en local**, sin servicios de voz en la nube, con una **palabra de activación "Jarvis" entrenada por mí**. Las preguntas abiertas se resuelven con un modelo de lenguaje como respaldo.

[VÍDEO AQUÍ]

## Arquitectura

```
Micrófono -> GLaSSIST (detecta "Jarvis") -> Home Assistant
                                              |-- Whisper   (voz -> texto)
                                              |-- Automatización (frase conocida -> acción)
                                              |-- OpenAI    (resto de preguntas -> respuesta)
                                              |-- Piper     (texto -> voz)
                                              '-- MQTT (Mosquitto) -> HASS.Agent -> Windows

Dos palmadas -> dos_palmadas.py -> webhook local -> Home Assistant (modo Iron Man)
```

| Componente | Función |
|---|---|
| Home Assistant (Docker) | Núcleo: interpreta las frases y lanza las acciones |
| Mosquitto (Docker) | Broker MQTT entre Home Assistant y el PC |
| Wyoming Whisper (Docker) | Reconocimiento de voz en local (modelo `small`, español) |
| Wyoming Piper (Docker) | Síntesis de voz en local (voz `es_ES-davefx`) |
| HASS.Agent (Windows) | Ejecuta en el PC solo los comandos configurados |
| GLaSSIST (Windows) | Satélite de voz: micrófono, palabra de activación y audio |
| openWakeWord | Modelo propio de palabra de activación "Jarvis" |
| OpenAI (`gpt-5.4-mini`) | Respuestas a preguntas que no son comandos |
| `tools/dos_palmadas.py` | Detector de doble palmada por el micrófono |

## Contenido del repositorio

| Ruta | Descripción |
|---|---|
| `docker-compose.yml` | Define los cuatro contenedores: Home Assistant, Mosquitto, Whisper y Piper |
| `mosquitto/config/mosquitto.conf` | Configuración del broker MQTT |
| `homeassistant/configuration.yaml` | Configuración base de Home Assistant |
| `homeassistant/automations.yaml` | Frases de voz, rutinas, modo Iron Man y respuestas del asistente |
| `tools/dos_palmadas.py` | Script que detecta dos palmadas y avisa a Home Assistant |
| `wakeword/` | Modelo de palabra de activación "Jarvis" (`.onnx` y `.tflite`) |
| `docs/jarvis-prompt.md` | Instrucciones (personalidad) del agente de conversación |

## Comandos de voz

- **Programas:** "abre Steam / Discord / Spotify / Minecraft / el navegador", "cierra Steam / Discord"
- **Rutinas:** "modo juego", "modo estudio", "buenas noches", "modo Iron Man"
- **Música:** "dale al play", "pausa", "siguiente", "anterior"
- **Volumen:** "sube el volumen", "baja el volumen", "silencia"
- **PC:** "bloquea el PC", "apaga la pantalla", "apaga el PC", "cancela el apagado"
- **Cualquier otra pregunta:** "¿qué es un deadlock?", "¿para qué sirve un índice en una base de datos?"

### Rutinas

| Rutina | Acciones |
|---|---|
| Modo juego | Abre Steam, Discord y Spotify |
| Modo estudio | Cierra Steam y Discord y abre Visual Studio Code |
| Buenas noches | Programa el apagado en 5 minutos, apaga la pantalla y bloquea el PC |
| Modo Iron Man | Saluda con "Bienvenido de vuelta, señor" y pone la música de Iron Man en Spotify |

## Modo Iron Man (dos palmadas)

Como en la película: dos palmadas seguidas y Jarvis saluda y pone la música.

- `tools/dos_palmadas.py` escucha el micrófono de forma continua y analiza cada fragmento de audio en local.
- Para distinguir una palmada de la voz o de otros ruidos combina varias comprobaciones: un pico de volumen repentino, una proporción alta de frecuencias agudas (análisis FFT) y una caída rápida del sonido después del golpe.
- Si detecta dos palmadas separadas entre 0,12 y 1 segundo, llama a un webhook de Home Assistant (`/api/webhook/dos_palmadas`).
- El webhook solo acepta peticiones desde la red local (`local_only: true`).
- La automatización anuncia el saludo por el satélite de voz y pulsa el comando `iron_man` de HASS.Agent, que abre la canción en Spotify.

También se activa por voz con "modo Iron Man" o "pon la música de Iron Man".

Uso del script:

```
python tools/dos_palmadas.py --list     # lista los micrófonos disponibles
python tools/dos_palmadas.py --debug    # muestra las palmadas detectadas y descartadas
python tools/dos_palmadas.py --device 1 # usa un micrófono concreto
```

Para que arranque con Windows, basta un acceso directo en `shell:startup` que ejecute `pyw.exe` con la ruta del script, sin ventana.

## Cerebro con IA (respaldo con LLM)

Jarvis funciona con un enfoque híbrido, local primero:

1. **Comandos conocidos** (abrir apps, rutinas, multimedia): los resuelve Home Assistant en local con frases predefinidas. Son instantáneos, gratuitos y no salen del PC.
2. **Cualquier otra pregunta**: si la frase no coincide con ningún comando, se envía a un modelo de lenguaje (OpenAI, `gpt-5.4-mini`) que responde con la personalidad de Jarvis.

| Paso | Dónde se procesa |
|---|---|
| Palabra de activación ("Jarvis") | Local (openWakeWord) |
| Voz a texto | Local (Whisper) |
| Comandos conocidos | Local (Home Assistant) |
| Preguntas abiertas | Nube (OpenAI), solo el texto |
| Texto a voz | Local (Piper) |

### Decisiones de diseño

- **Privacidad**: el audio nunca sale del PC. A OpenAI solo llega el texto de las preguntas que no son comandos.
- **Coste**: los comandos no consumen API. Una pregunta típica cuesta en torno a 0,001 $, con un límite de gasto mensual configurado en OpenAI. La búsqueda web está desactivada para mantener el coste bajo.
- **Seguridad**: el LLM no tiene control sobre Home Assistant. No puede pulsar botones ni ejecutar acciones; solo conversar. Las acciones siguen siendo una lista cerrada definida en las automatizaciones.
- **Latencia**: los comandos locales responden al instante; solo las preguntas abiertas dependen de internet.

### Configuración

1. Integración **OpenAI** en Home Assistant con una clave de API propia (se guarda en `.storage/`, excluido del repositorio).
2. Agente de conversación: modelo `gpt-5.4-mini`, máximo 300 tokens, razonamiento mínimo, verbosidad baja, sin búsqueda web y sin control de Home Assistant. Instrucciones en [`docs/jarvis-prompt.md`](docs/jarvis-prompt.md).
3. Asistente de voz **Jarvis**: agente de conversación = OpenAI, con **"Preferir la gestión local de comandos"** activado.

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
| iron_man | LaunchUrl | `spotify:track:<id de la canción>` |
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
- **El LLM solo conversa:** no tiene acceso a ninguna acción de Home Assistant.
- **Procesamiento local:** el audio no sale del PC.
- **Sin puertos expuestos:** el broker MQTT solo escucha en `127.0.0.1` y el webhook de las palmadas solo acepta peticiones locales.
- Los datos sensibles de Home Assistant (`.storage`, `secrets.yaml`, bases de datos) están excluidos del repositorio.
- La clave de API de OpenAI se guarda solo en la configuración interna de Home Assistant (`.storage/`), que no se sube al repositorio.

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
6. (Opcional) Instalar las dependencias del detector de palmadas y lanzarlo:
   ```
   pip install sounddevice numpy requests
   python tools/dos_palmadas.py
   ```
7. (Opcional) Añadir la integración **OpenAI** y configurar el agente de conversación como se indica en la sección *Cerebro con IA*.

## Licencia

- Código y configuración: MIT (ver `LICENSE`).
- `wakeword/jarvis.onnx` y `wakeword/jarvis.tflite`: **solo uso personal y no comercial** (CC BY-NC-SA 4.0), por las licencias de los datos de entrenamiento de openWakeWord.

## Créditos

Home Assistant, Eclipse Mosquitto, Rhasspy (Wyoming, Piper), faster-whisper, HASS.Agent, GLaSSIST, openWakeWord, OpenAI y el notebook [openwakeword-colab-2026](https://github.com/pafernanr/openwakeword-colab-2026).
