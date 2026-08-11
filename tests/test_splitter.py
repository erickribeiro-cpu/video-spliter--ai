"""
Unit tests for QuickSplit Video helper functions and calculation logic.
"""

import unittest
import os
import sys

# Add parent directory to path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from ffmpeg_utils import parse_time_to_seconds, format_seconds_to_ffmpeg_time


class TestFFmpegUtils(unittest.TestCase):
    def test_parse_time_numeric(self):
        self.assertEqual(parse_time_to_seconds("120"), 120.0)
        self.assertEqual(parse_time_to_seconds("45.5"), 45.5)

    def test_parse_time_mmss(self):
        self.assertEqual(parse_time_to_seconds("05:30"), 330.0)
        self.assertEqual(parse_time_to_seconds("00:10"), 10.0)

    def test_parse_time_hhmmss(self):
        self.assertEqual(parse_time_to_seconds("01:00:00"), 3600.0)
        self.assertEqual(parse_time_to_seconds("01:15:30"), 4530.0)

    def test_parse_time_invalid(self):
        with self.assertRaises(ValueError):
            parse_time_to_seconds("invalid")
        with self.assertRaises(ValueError):
            parse_time_to_seconds("-10")

    def test_format_seconds_to_ffmpeg_time(self):
        self.assertEqual(format_seconds_to_ffmpeg_time(3600.0), "01:00:00.000")
        self.assertEqual(format_seconds_to_ffmpeg_time(90.5), "00:01:30.500")


if __name__ == "__main__":
    unittest.main()
