import unittest

from src.hit_detector import HitDetector


def feed(detector, values, step_ms=5.0, gyro=60.0):
    events = []
    t = 0.0
    for value in values:
        event = detector.update(value, gyro_dps=gyro, t_ms=t)
        if event is not None:
            events.append(event)
        t += step_ms
    return events


def hit_signal(peak=2.0, baseline=0.05):
    # montée rapide (~10 ms), plateau court, retour au repos
    return ([baseline] * 10 + [0.6, 1.2, peak, 1.4, 0.8, 0.4, 0.2, baseline]
            + [baseline] * 40)


class TestHitDetector(unittest.TestCase):
    def test_no_hit_when_quiet(self):
        det = HitDetector(threshold_g=0.6, smoothing=0.9)
        events = feed(det, [0.02, -0.01, 0.03, 0.0] * 40)
        self.assertEqual(events, [])

    def test_noise_below_threshold(self):
        det = HitDetector(threshold_g=0.6, smoothing=0.9)
        events = feed(det, [0.35, -0.4, 0.45, 0.3] * 30)
        self.assertEqual(events, [])

    def test_single_strong_hit(self):
        det = HitDetector(threshold_g=0.6, smoothing=0.9, min_hit_ms=10)
        events = feed(det, hit_signal(peak=2.2))
        self.assertEqual(len(events), 1)
        self.assertTrue(1.8 < events[0].peak_g <= 2.2 + 1e-6)
        self.assertGreaterEqual(events[0].duration_ms, 10.0)

    def test_single_soft_hit(self):
        det = HitDetector(threshold_g=0.6, smoothing=0.9)
        events = feed(det, hit_signal(peak=0.9))
        self.assertEqual(len(events), 1)

    def test_no_double_trigger_during_retrigger(self):
        det = HitDetector(threshold_g=0.6, smoothing=0.9, retrigger_ms=100)
        # deux pics espacés de 40 ms (< retrigger) : oscillation d'UNE frappe
        signal = ([0.05] * 10 + [0.6, 1.5, 2.0, 0.5, 0.7, 1.8, 0.4, 0.1]
                  + [0.05] * 60)
        events = feed(det, signal, step_ms=5.0)
        self.assertEqual(len(events), 1)

    def test_two_distinct_hits(self):
        det = HitDetector(threshold_g=0.6, smoothing=0.9, retrigger_ms=80)
        signal = hit_signal(peak=1.5) + [0.05] * 60 + hit_signal(peak=2.0)
        events = feed(det, signal, step_ms=5.0)
        self.assertEqual(len(events), 2)

    def test_slow_drift_is_rejected(self):
        # dérive lente 0.05 → 0.85 g sur 2 s : pas de montée rapide → pas de hit
        det = HitDetector(threshold_g=0.6, smoothing=0.9, max_rise_ms=60)
        values = [0.05 + (0.8 * i / 400) for i in range(400)]
        values += list(reversed(values))
        events = feed(det, values, step_ms=5.0)
        self.assertEqual(events, [])

    def test_gyro_gate_blocks_translation_without_rotation(self):
        det = HitDetector(threshold_g=0.6, smoothing=0.9, gyro_gate_dps=100.0)
        events = feed(det, hit_signal(peak=1.5), gyro=20.0)
        self.assertEqual(events, [])

    def test_glitch_shorter_than_min_hit_rejected(self):
        det = HitDetector(threshold_g=0.6, smoothing=1.0, min_hit_ms=15)
        # un seul échantillon au-dessus du seuil (5 ms) puis retour : glitch
        signal = [0.05] * 10 + [1.0] + [0.05] * 40
        events = feed(det, signal, step_ms=5.0)
        self.assertEqual(events, [])


if __name__ == "__main__":
    unittest.main()
