"""Détection de frappe : magnitude d'accélération calibrée + machine à états.

Pourquoi la magnitude ?  L'accélération linéaire réelle change ‖a‖, alors
qu'une rotation de la baguette ne fait que réorienter le vecteur gravité
(‖g‖ constant). La détection sur ‖a - offset‖ est donc naturellement
insensible aux rotations pures, sans coût de fusion quaternion.

États :  IDLE → (dyn ≥ seuil) → ARMED (peak-hold) → (dyn < 0.45 × seuil)
         → validation (durée min + montée rapide + gyro gate) → COOLDOWN.
"""
from __future__ import annotations

import time
from dataclasses import dataclass


@dataclass(slots=True)
class HitEvent:
    timestamp_ms: float
    peak_g: float
    duration_ms: float
    gyro_peak_dps: float


class HitDetector:
    IDLE = 0
    ARMED = 1
    COOLDOWN = 2

    def __init__(self, threshold_g=0.6, retrigger_ms=80.0, smoothing=0.35,
                 min_hit_ms=12.0, max_rise_ms=60.0, gyro_gate_dps=0.0):
        self.threshold_g = float(threshold_g)
        self.retrigger_ms = float(retrigger_ms)
        self.smoothing = float(smoothing)
        self.min_hit_ms = float(min_hit_ms)
        self.max_rise_ms = float(max_rise_ms)
        self.gyro_gate_dps = float(gyro_gate_dps)
        self.reset()

    def reset(self):
        self._state = self.IDLE
        self._smoothed = 0.0
        self._peak = 0.0
        self._peak_t = 0.0
        self._gyro_peak = 0.0
        self._armed_t = 0.0
        self._hit_t = 0.0

    def update(self, dyn_g, gyro_dps=0.0, t_ms=None):
        """Consomme un échantillon. Retourne un HitEvent ou None."""
        if t_ms is None:
            t_ms = time.monotonic() * 1000.0
        # lissage exponentiel (anti-bruit), réponse suffisamment vive
        self._smoothed += self.smoothing * (dyn_g - self._smoothed)
        s = self._smoothed

        if self._state == self.COOLDOWN:
            if t_ms - self._hit_t >= self.retrigger_ms:
                self._state = self.IDLE
            else:
                return None

        if self._state == self.IDLE:
            if s >= self.threshold_g:
                self._state = self.ARMED
                self._armed_t = t_ms
                self._peak = s
                self._peak_t = t_ms
                self._gyro_peak = abs(gyro_dps)
            return None

        # --- ARMED : peak-hold jusqu'au retour sous le seuil de relâchement
        if s > self._peak:
            self._peak = s
            self._peak_t = t_ms
        if abs(gyro_dps) > self._gyro_peak:
            self._gyro_peak = abs(gyro_dps)
        if s <= self.threshold_g * 0.45:
            duration = t_ms - self._armed_t
            # montée rapide : le pic doit être atteint peu après l'armement
            # (une vraie frappe culmine en < 20 ms ; une dérive lente non)
            fast_rise = (self._peak_t - self._armed_t) <= self.max_rise_ms
            ok = (duration >= self.min_hit_ms
                  and fast_rise
                  and self._gyro_peak >= self.gyro_gate_dps)
            event = None
            if ok:
                event = HitEvent(self._peak_t, self._peak, duration, self._gyro_peak)
                self._state = self.COOLDOWN
                self._hit_t = t_ms
            else:
                self._state = self.IDLE   # faux positif, sans cooldown
            return event
        return None
