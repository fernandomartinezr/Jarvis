"""
Detector de dos palmadas para Jarvis.

Escucha el microfono y, cuando detecta dos palmadas seguidas, avisa a
Home Assistant mediante un webhook local. La automatizacion de Home
Assistant decide que hacer (por ejemplo, poner la musica de Iron Man).

Para no confundir la voz con una palmada, cada golpe tiene que cumplir
tres condiciones:
  1. Aparecer de repente (sonido seco).
  2. Tener mucha energia en frecuencias agudas (la voz es mas grave).
  3. Apagarse muy rapido (una silaba dura mucho mas que una palmada).

Uso:
    py dos_palmadas.py --list      # lista los microfonos disponibles
    py dos_palmadas.py --debug     # muestra cada golpe y por que se acepta o descarta
    py dos_palmadas.py             # modo normal
    py dos_palmadas.py --device 3  # usa un microfono concreto (indice de --list)

Requisitos:
    py -m pip install sounddevice numpy requests
"""

import argparse
import queue

import numpy as np
import requests
import sounddevice as sd

# --- Configuracion -----------------------------------------------------------
WEBHOOK_URL = "http://localhost:8123/api/webhook/dos_palmadas"

SAMPLE_RATE = 16000
BLOCK_MS = 20          # tamano de cada bloque de audio analizado

THRESHOLD = 0.35       # nivel minimo (0-1) para considerar un golpe
ONSET_RATIO = 0.4      # el bloque anterior debe ser mucho mas flojo (sonido repentino)
HF_CUTOFF = 2000       # Hz a partir de los que se considera "agudo"
HF_MIN = 0.30      # fraccion minima de energia aguda (palmada ~0.35-0.9, voz ~0.0-0.25)
DECAY_RATIO = 0.35     # tras el golpe, el nivel debe caer por debajo de este % del pico...
DECAY_BLOCKS = 3       # ...en como mucho estos bloques (3 x 20 ms = 60 ms)

MIN_GAP = 0.12         # segundos minimos entre las dos palmadas
MAX_GAP = 1.20         # segundos maximos entre las dos palmadas
COOLDOWN = 4.0         # segundos sin volver a disparar tras una deteccion
# -----------------------------------------------------------------------------

events = queue.Queue()


def high_freq_ratio(x):
    """Fraccion de la energia del bloque que esta por encima de HF_CUTOFF."""
    spectrum = np.abs(np.fft.rfft(x * np.hanning(len(x)))) ** 2
    freqs = np.fft.rfftfreq(len(x), d=1.0 / SAMPLE_RATE)
    total = spectrum.sum()
    if total <= 0:
        return 0.0
    return float(spectrum[freqs >= HF_CUTOFF].sum() / total)


def make_callback(debug):
    # El tiempo se calcula contando muestras de audio, no con el reloj del PC:
    # Windows a veces entrega varios bloques de golpe y el reloj daria tiempos falsos.
    state = {"prev": 0.0, "cand": None, "samples": 0}  # cand = [tiempo, pico, agudos, bloques]

    def callback(indata, frames, time_info, status):
        x = indata[:, 0]
        peak = float(np.abs(x).max())
        now = state["samples"] / SAMPLE_RATE
        state["samples"] += frames
        cand = state["cand"]

        if cand is not None:
            # Hay un golpe candidato: comprobamos si se apaga rapido
            cand[3] += 1
            if peak < cand[1] * DECAY_RATIO:
                events.put(cand[0])
                if debug:
                    print(f"PALMADA   nivel {cand[1]:.2f}  agudos {cand[2]:.2f}")
                state["cand"] = None
            elif cand[3] >= DECAY_BLOCKS:
                if debug:
                    print(f"descartado (sonido largo, voz?)  nivel {cand[1]:.2f}  agudos {cand[2]:.2f}")
                state["cand"] = None

        elif peak >= THRESHOLD and state["prev"] < peak * ONSET_RATIO:
            hf = high_freq_ratio(x)
            if hf >= HF_MIN:
                state["cand"] = [now, peak, hf, 0]
            elif debug:
                print(f"descartado (poco agudo, voz?)    nivel {peak:.2f}  agudos {hf:.2f}")

        state["prev"] = peak

    return callback


def send_webhook():
    try:
        r = requests.post(WEBHOOK_URL, timeout=5)
        print(f"Dos palmadas detectadas -> Home Assistant respondio {r.status_code}")
    except requests.RequestException as e:
        print(f"No se pudo avisar a Home Assistant: {e}")


def main():
    parser = argparse.ArgumentParser(description="Detector de dos palmadas para Jarvis")
    parser.add_argument("--list", action="store_true", help="lista los microfonos y sale")
    parser.add_argument("--debug", action="store_true", help="muestra cada golpe detectado")
    parser.add_argument("--device", type=int, default=None, help="indice del microfono")
    args = parser.parse_args()

    if args.list:
        print(sd.query_devices())
        return

    block = int(SAMPLE_RATE * BLOCK_MS / 1000)
    last_clap = None
    last_trigger = -COOLDOWN

    with sd.InputStream(device=args.device, channels=1, samplerate=SAMPLE_RATE,
                        blocksize=block, callback=make_callback(args.debug)):
        print("Escuchando palmadas... (Ctrl + C para salir)")
        while True:
            t = events.get()

            if t - last_trigger < COOLDOWN:
                continue

            if args.debug and last_clap is not None:
                print(f"  (separacion con la anterior: {t - last_clap:.2f} s)")

            if last_clap is not None and MIN_GAP <= t - last_clap <= MAX_GAP:
                last_trigger = t
                last_clap = None
                send_webhook()
            else:
                last_clap = t


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nDetector parado.")