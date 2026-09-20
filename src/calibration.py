"""Calibration : moyenne des mesures au repos (offset accel + bias gyro).

On soustrait ces offsets avant tout calcul : au repos, le vecteur
accélération calibré est ~nul et la magnitude dynamique est ~0.
"""
from __future__ import annotations

AXES = ("ax", "ay", "az", "gx", "gy", "gz")


class Calibrator:
    def __init__(self, window=200):
        self.window = int(window)
        self.reset()

    def reset(self):
        self._n = 0
        self._sum = [0.0] * 6
        self.done = False

    def add(self, frame) -> bool:
        """Ajoute une trame. Retourne True quand la fenêtre est pleine."""
        if self.done:
            return True
        values = (frame.ax, frame.ay, frame.az, frame.gx, frame.gy, frame.gz)
        for i, value in enumerate(values):
            self._sum[i] += value
        self._n += 1
        if self._n >= self.window:
            self.done = True
        return self.done

    def offsets(self):
        if self._n == 0:
            return None
        return {axis: round(total / self._n, 3)
                for axis, total in zip(AXES, self._sum)}
