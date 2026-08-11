"""
Unit tests for settings_manager persistence.
"""

import unittest
import os
import sys
import tempfile

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

import settings_manager


class TestSettingsManager(unittest.TestCase):
    def setUp(self):
        self.original_settings_func = settings_manager.get_settings_file_path
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_settings_path = os.path.join(self.temp_dir.name, "test_settings.json")
        settings_manager.get_settings_file_path = lambda: self.temp_settings_path

    def tearDown(self):
        settings_manager.get_settings_file_path = self.original_settings_func
        self.temp_dir.cleanup()

    def test_load_default_settings(self):
        loaded = settings_manager.load_settings()
        self.assertEqual(loaded["mode"], "parts")
        self.assertEqual(loaded["parts_val"], "2")

    def test_save_and_load_custom_settings(self):
        custom = {
            "output_dir": "C:\\Videos\\Output",
            "mode": "duration",
            "parts_val": "5",
            "duration_val": "00:10:00",
            "custom_ffmpeg_dir": "C:\\ffmpeg\\bin"
        }
        saved_ok = settings_manager.save_settings(custom)
        self.assertTrue(saved_ok)
        self.assertTrue(os.path.exists(self.temp_settings_path))

        loaded = settings_manager.load_settings()
        self.assertEqual(loaded["output_dir"], "C:\\Videos\\Output")
        self.assertEqual(loaded["mode"], "duration")
        self.assertEqual(loaded["duration_val"], "00:10:00")


if __name__ == "__main__":
    unittest.main()
