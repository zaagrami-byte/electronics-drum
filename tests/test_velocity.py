import unittest

from src.velocity import velocity_from_peak


class TestVelocity(unittest.TestCase):
    def test_weak_hit_gives_min_velocity(self):
        v = velocity_from_peak(0.61, threshold_g=0.6, sensitivity=1.0,
                               min_v=20, max_v=127)
        self.assertEqual(v, 20)

    def test_strong_hit_gives_max_velocity(self):
        v = velocity_from_peak(4.5, threshold_g=0.6, sensitivity=1.0,
                               min_v=20, max_v=127)
        self.assertEqual(v, 127)

    def test_exact_full_scale_gives_max(self):
        v = velocity_from_peak(4.0, threshold_g=0.6, sensitivity=1.0,
                               min_v=20, max_v=127)
        self.assertEqual(v, 127)

    def test_monotonic_medium(self):
        v_low = velocity_from_peak(1.0, threshold_g=0.6)
        v_mid = velocity_from_peak(2.0, threshold_g=0.6)
        v_high = velocity_from_peak(3.0, threshold_g=0.6)
        self.assertLess(v_low, v_mid)
        self.assertLess(v_mid, v_high)

    def test_higher_sensitivity_lowers_velocity(self):
        v_ref = velocity_from_peak(2.0, threshold_g=0.6, sensitivity=1.0)
        v_sens = velocity_from_peak(2.0, threshold_g=0.6, sensitivity=2.0)
        self.assertLess(v_sens, v_ref)

    def test_clamping_below_threshold(self):
        v = velocity_from_peak(0.1, threshold_g=0.6, min_v=20, max_v=127)
        self.assertEqual(v, 20)


if __name__ == "__main__":
    unittest.main()
