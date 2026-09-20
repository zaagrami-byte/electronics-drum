"""Mode simulation : trames MPU6050 réalistes sans aucun matériel.

Chaque baguette simulée émet 200 trames/s : bruit de repos (dérive
lente autour de 1 g sur l'axe Z), frappes synthétiques aléatoires
(montée ~4 ms, décroissance ~35 ms, intensité variable) et déclenchement
manuel via trigger() (touche L / R dans l'interface).
"""
from __future__ import annotations

import math
import random
import threading
import time

from .sensor_parser import SensorFrame

LSB_G = 16384.0


class SimulationDevice(threading.Thread):
    def __init__(self, side, on_frame, rate_hz=200.0):
        super().__init__(daemon=True, name=f"sim:{side}")
        assert side in ("L", "R")
        self.side = side
        self.on_frame = on_frame
        self.rate_hz = float(rate_hz)
        self.stop_event = threading.Event()
        self.auto_hits = True
        self._rng = random.Random()
        self._hit = None

    def trigger(self, strength=0.85):
        self._hit = {"strength": min(1.0, max(0.1, float(strength))),
                     "t0": time.monotonic()}

    def run(self):
        period = 1.0 / self.rate_hz
        noise = [0.0] * 6
        next_auto = time.monotonic() + self._rng.uniform(0.8, 2.5)
        next_tick = time.monotonic()
        while not self.stop_event.is_set():
            now = time.monotonic()
            if self.auto_hits and now >= next_auto:
                self.trigger(self._rng.uniform(0.25, 1.0))
                next_auto = now + self._rng.uniform(0.5, 2.0)
            # dérive lente (marche aléatoire amortie), ~±30 LSB
            for i in range(6):
                noise[i] += self._rng.gauss(0.0, 1.0) * 0.05
                noise[i] *= 0.985
            ax, ay, az = noise[0], noise[1], LSB_G + noise[2]
            gx, gy, gz = noise[3] * 0.2, noise[4] * 0.2, noise[5] * 0.2
            if self._hit is not None:
                dt_ms = (now - self._hit["t0"]) * 1000.0
                if dt_ms > 150.0:
                    self._hit = None
                else:
                    envelope = math.exp(-dt_ms / 35.0) * (1.0 - math.exp(-dt_ms / 4.0))
                    amp = self._hit["strength"] * 3.0 * LSB_G * envelope
                    ax += amp * 0.35
                    ay += amp * 0.30
                    az += amp * 0.85
                    gz += envelope * self._hit["strength"] * 1500.0
            frame = SensorFrame(self.side, int(ax), int(ay), int(az),
                                int(gx), int(gy), int(gz))
            if self.on_frame:
                self.on_frame(frame)
            next_tick += period
            delay = next_tick - time.monotonic()
            if delay > 0:
                self.stop_event.wait(delay)
            else:
                next_tick = time.monotonic()     # retard : resync, pas de boucle folle
