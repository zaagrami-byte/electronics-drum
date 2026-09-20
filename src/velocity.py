"""Conversion pic d'accélération (g) → vélocité MIDI 0-127."""
from __future__ import annotations


def velocity_from_peak(peak_g, threshold_g, sensitivity=1.0,
                       min_v=20, max_v=127, curve=1.0):
    """Mappe le pic de la frappe sur [min_v, max_v].

    sensitivity règle l'échelle : pleine échelle = sensitivity × 4 g.
    Une frappe atteignant sensitivity × 4 g donne max_v.
    """
    sensitivity = max(0.05, float(sensitivity))
    full_scale = 4.0 * sensitivity
    span = max(1e-6, full_scale - float(threshold_g))
    x = (float(peak_g) - float(threshold_g)) / span
    x = 0.0 if x < 0.0 else (1.0 if x > 1.0 else x)
    value = float(min_v) + (float(max_v) - float(min_v)) * (x ** curve)
    return int(round(value))
