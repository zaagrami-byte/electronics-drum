import unittest

from src.drum_mapper import DEFAULT_MAPPING, DrumMapper, side_name


class TestMapper(unittest.TestCase):
    def test_defaults(self):
        mapper = DrumMapper()
        self.assertEqual(mapper.resolve("LEFT"), "snare")
        self.assertEqual(mapper.resolve("RIGHT"), "hihat_closed")

    def test_set_and_resolve(self):
        mapper = DrumMapper()
        mapper.set_instrument("LEFT", "crash")
        mapper.set_instrument("RIGHT", "kick")
        self.assertEqual(mapper.resolve("LEFT"), "crash")
        self.assertEqual(mapper.resolve("RIGHT"), "kick")

    def test_invalid_instrument_rejected(self):
        mapper = DrumMapper()
        with self.assertRaises(ValueError):
            mapper.set_instrument("LEFT", "piano")

    def test_invalid_side_rejected(self):
        mapper = DrumMapper()
        with self.assertRaises(ValueError):
            mapper.set_instrument("MIDDLE", "snare")

    def test_load_from_config(self):
        mapper = DrumMapper({"LEFT": "tom", "RIGHT": "ride", "BAD": "kick"})
        self.assertEqual(mapper.resolve("LEFT"), "tom")
        self.assertEqual(mapper.resolve("RIGHT"), "ride")

    def test_side_name_conversion(self):
        self.assertEqual(side_name("L"), "LEFT")
        self.assertEqual(side_name("r"), "RIGHT")


if __name__ == "__main__":
    unittest.main()
