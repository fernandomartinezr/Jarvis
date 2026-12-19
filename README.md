**# Jarvis - Asistente de voz local para Windows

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

## Comandos de voz

- **Programas:** "abre Steam / Discord / Spotify / Minecraft / el navegador", "cierra Steam / Discord"
- **Rutinas:** "modo gaming", "modo estudio", "buenas noches"
- **Música:** "pon la música", "pausa", "siguiente", "anterior"
- **Volumen:** "sube el volumen", "baja el volumen", "silencia"
- **PC:** "bloquea el PC", "apaga la pantalla", "apaga el PC", "cancela el apagado"

## Palabra de activación personalizada

`wakeword/jarvis.onnx` está entrenado con openWakeWord en Google Colab:

- Unas 3.000 muestras sintéticas positivas generadas con voces Piper en castellano ("jarvis" / "yarvis").
- Muestras negativas de palabras parecidas para reducir activaciones falsas.
- Aumento de datos con ruido de fondo y reverberación.
- Clasificador entrenado sobre embeddings de voz preentrenados.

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
4. Instalar **HASS.Agent** en Windows, conectarlo a la API de Home Assistant y a MQTT, y crear los comandos.
5. Instalar **GLaSSIST** en modo ESPHome Satellite, añadir el modelo `wakeword/jarvis.onnx` y conectarlo desde la integración ESPHome de Home Assistant.

## Licencia

- Código y configuración: MIT (ver `LICENSE`).
- `wakeword/jarvis.onnx` y `wakeword/jarvis.tflite`: **solo uso personal y no comercial** (CC BY-NC-SA 4.0), por las licencias de los datos de entrenamiento de openWakeWord.

## Créditos

Home Assistant, Eclipse Mosquitto, Rhasspy (Wyoming, Piper), faster-whisper, HASS.Agent, GLaSSIST, openWakeWord y el notebook *openwakeword-colab-2026*.**
