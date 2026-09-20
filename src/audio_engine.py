"""Moteur audio basse latence : sounddevice (PortAudio) + mixage numpy.

Choix : sounddevice avec OutputStream en mode callback. Le callback tourne
dans le thread temps réel de PortAudio et ne fait QUE du mixage
vectorisé numpy sur des samples préchargés en RAM (float32) : aucune
allocation lourde, aucune I/O disque, aucun verrou long. Avec un buffer
de 128 frames @ 44.1 kHz, la latence de sortie est de ~3 ms.

Anti-clic : fondu d'attaque de 32 échantillons au démarrage de chaque
voix et fondu de sortie sur les 64 derniers échantillons du sample.
Polyphonie : liste de voix mixées additivement, limite douce (vol de la
plus ancienne) pour ne jamais bloquer.
"""
from __future__ import annotations

import logging
import threading

import numpy as np
import sounddevice as sd

logger = logging.getLogger(__name__)

FADE_IN = 32
FADE_OUT = 64


class AudioEngine:
    def __init__(self, sample_rate=44100, blocksize=128, channels=2,
                 device=None, volume=0.9, max_voices=32):
        self.sample_rate = int(sample_rate)
        self.blocksize = int(blocksize)
        self.channels = int(channels)
        self.device = device
        self.volume = float(volume)
        self.max_voices = int(max_voices)
        self._samples = {}                 # instrument -> np.ndarray float32 mono
        self._voices = []
        self._lock = threading.Lock()
        self._stream = None
        self.xruns = 0
        self.played = 0

    # ---------- chargement ----------
    def load_sample(self, instrument, path):
        try:
            from .drum_kit import load_sample_file
            self._samples[instrument] = load_sample_file(path, self.sample_rate)
            logger.info("sample chargé: %s (%s)", instrument, path)
        except Exception as exc:
            logger.error("sample '%s' illisible (%s): %s", instrument, path, exc)

    def load_kit(self, kit, base_dir=None):
        for instrument, rel_path in kit.samples.items():
            path = rel_path
            if base_dir is not None:
                from pathlib import Path
                path = Path(base_dir) / rel_path
            self.load_sample(instrument, path)

    # ---------- transport ----------
    def start(self):
        if self._stream is not None:
            return
        self._stream = sd.OutputStream(
            samplerate=self.sample_rate,
            blocksize=self.blocksize,
            channels=self.channels,
            dtype="float32",
            device=self.device,
            latency="low",
            callback=self._callback,
        )
        self._stream.start()
        logger.info("audio démarré: sr=%d block=%d latence=%.1f ms",
                    self.sample_rate, self.blocksize, self.output_latency * 1000.0)

    def stop(self):
        if self._stream is not None:
            try:
                self._stream.stop()
                self._stream.close()
            finally:
                self._stream = None
            logger.info("audio arrêté")

    @property
    def running(self):
        return self._stream is not None

    @property
    def output_latency(self):
        try:
            return float(self._stream.latency) if self._stream is not None else 0.0
        except Exception:
            return 0.0

    def set_volume(self, value):
        self.volume = min(1.0, max(0.0, float(value)))

    def active_voices(self):
        with self._lock:
            return len(self._voices)

    # ---------- déclenchement (appelé depuis n'importe quel thread) ----------
    def play(self, instrument, velocity=127):
        sample = self._samples.get(instrument)
        if sample is None:
            logger.warning("instrument inconnu ou non chargé: %s", instrument)
            return
        gain = (min(127, max(0, int(velocity))) / 127.0) ** 1.5 * self.volume
        voice = {"data": sample, "pos": 0, "gain": float(gain),
                 "fade_in": FADE_IN}
        with self._lock:
            if len(self._voices) >= self.max_voices:
                self._voices.pop(0)      # vole la voix la plus ancienne
            self._voices.append(voice)
        self.played += 1

    # ---------- callback temps réel PortAudio ----------
    def _callback(self, outdata, frames, time_info, status):
        if status:
            self.xruns += 1
            if self.xruns <= 5 or self.xruns % 200 == 0:
                logger.warning("statut audio: %s", status)
        outdata[:] = 0.0
        with self._lock:
            voices = self._voices
            self._voices = []
        if not voices:
            return
        mix = np.zeros(frames, dtype=np.float32)
        alive = []
        for voice in voices:
            data = voice["data"]
            pos = voice["pos"]
            remaining = data.shape[0] - pos
            if remaining <= 0:
                continue
            n = frames if remaining >= frames else remaining
            chunk = data[pos:pos + n] * voice["gain"]
            if voice["fade_in"] > 0:                      # fondu d'attaque
                k = min(voice["fade_in"], n)
                chunk[:k] *= np.linspace(0.0, 1.0, k, dtype=np.float32)
                voice["fade_in"] -= n
            tail = remaining - n
            if 0 < tail < FADE_OUT:                       # fondu de fin
                chunk[tail:n] *= np.linspace(1.0, 0.0, n - tail,
                                             dtype=np.float32)
            mix[:n] += chunk
            voice["pos"] = pos + n
            if voice["pos"] < data.shape[0]:
                alive.append(voice)
        peak = float(np.max(np.abs(mix))) if mix.size else 0.0   # limiteur doux
        if peak > 1.0:
            mix *= 1.0 / peak
        for channel in range(self.channels):
            outdata[:, channel] = mix
        if alive:
            with self._lock:
                self._voices.extend(alive)
