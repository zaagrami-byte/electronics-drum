import unittest

from src.sensor_parser import ParseError, parse_line


class TestParser(unittest.TestCase):
    def test_valid_left(self):
        frame = parse_line("L,100,-200,16384,10,-20,30")
        self.assertEqual(frame.side, "L")
        self.assertEqual(frame.ax, 100)
        self.assertEqual(frame.az, 16384)
        self.assertEqual(frame.gz, 30)

    def test_valid_right_bytes(self):
        frame = parse_line(b"R,0,0,-16384,0,0,0\n")
        self.assertEqual(frame.side, "R")
        self.assertEqual(frame.az, -16384)

    def test_too_few_fields(self):
        with self.assertRaises(ParseError):
            parse_line("L,1,2,3")

    def test_too_many_fields(self):
        with self.assertRaises(ParseError):
            parse_line("L,1,2,3,4,5,6,7")

    def test_non_numeric(self):
        with self.assertRaises(ParseError):
            parse_line("L,1,2,abc,4,5,6")

    def test_invalid_side(self):
        with self.assertRaises(ParseError):
            parse_line("X,1,2,3,4,5,6")

    def test_banner_line_rejected(self):
        with self.assertRaises(ParseError):
            parse_line("HELLO LEFT")

    def test_out_of_int16_range(self):
        with self.assertRaises(ParseError):
            parse_line("L,40000,0,0,0,0,0")

    def test_empty_line(self):
        with self.assertRaises(ParseError):
            parse_line("   ")


if __name__ == "__main__":
    unittest.main()
