"""Offline checks for the idle scene. Run python3 -B -m unittest discover -s tests."""

from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "terminal/kota/config"))
import city
import city_sky
import city_weather


class CityTests(unittest.TestCase):
    def test_preserve_timetable_in_every_weather(self):
        for weather in (None, *city_weather.CONDITIONS):
            for minute in (0, 239, 240, 419, 420, 959, 960, 1139, 1140, 1439):
                with self.subTest(weather=weather, minute=minute):
                    scene = city.Bay(111, 56, minute, weather=weather)
                    frame = scene.frame(0)
                    self.assertEqual(scene.train is not None, minute >= 420)
                    self.assertEqual(any(0xE65F80 in row for row in frame), minute >= 420)
                    sailing = 240 <= minute < 420 or 960 <= minute < 1140
                    self.assertEqual(any(0xC95856 in row for row in frame), sailing)

    def test_demo_and_smallest_panel(self):
        for w, h in ((44, 32), (111, 56)):
            for t in (0, 3, 7, 10, 11, 12, 13.5, 15, 17, 22.75, 28, 30, 35.9, 36):
                minute = city.scene_minute("demo", t)
                scene = city.Bay(w, h, minute, mode="demo", elapsed=t,
                                 weather=city.preview_weather("demo", t))
                frame = scene.frame(t, demo=True)
                self.assertEqual(len(frame), h)
                self.assertTrue(all(len(row) == w for row in frame))
                self.assertTrue(all(0 <= c <= 0xffffff for row in frame for c in row))
                if minute < 420:
                    self.assertFalse(any(0xE65F80 in row for row in frame))

    def test_window_schedule(self):
        def total(minute):
            return sum(city.apartment_light(x, y, minute)
                       for x in range(100) for y in range(12))
        self.assertGreater(total(1260), total(1380))
        self.assertGreater(total(1380), total(1439))
        self.assertEqual(total(1439), total(0))
        self.assertGreater(total(0), 0)
        self.assertLess(total(0), total(300))
        self.assertLess(total(300), total(360))

    def test_lunar_quarters(self):
        # https://eclipse.gsfc.nasa.gov/phase/phases2001.html (UTC)
        for quarter, when in enumerate(((1, 18, 19, 52), (1, 26, 4, 47),
                                        (2, 1, 22, 9), (2, 9, 12, 43))):
            stamp = datetime(2026, *when, tzinfo=timezone.utc).timestamp()
            angle = city_sky.moon_angle(stamp)
            error = math.remainder(angle - quarter*math.pi/2, math.tau)
            self.assertLess(abs(math.degrees(error)), 2)

    @patch.dict(os.environ, PINFETCH_FIREWORKS_DATES="17-08, 01-10")
    def test_fireworks(self):
        for date, minute, visible in (("31-12", 1429, False), ("31-12", 1430, True),
                                      ("01-01", 14, True), ("01-01", 15, False),
                                      ("17-08", 1139, False), ("17-08", 1140, True),
                                      ("01-10", 1280, True), ("02-10", 1280, False)):
            self.assertEqual(city_sky.celebration(date, minute), visible)

    def test_weather_offline_and_shared_cache(self):
        with TemporaryDirectory() as tmp, patch.dict(os.environ, XDG_CONFIG_HOME=tmp,
                XDG_CACHE_HOME=tmp), patch.object(city_weather, "fetch") as fetch:
            now = 1700000000
            with patch.object(city_weather.time, "time", side_effect=lambda: now):
                station = city_weather.Weather()
                self.assertIn("nonaktif", station.status())
                fetch.assert_not_called()
                station.config.parent.mkdir()
                station.config.write_text(json.dumps(
                    dict(city="Example", latitude=1.232, longitude=12.3456)))
                fetch.return_value = "hujan"
                for _ in range(2):
                    self.assertIn("hujan", city_weather.Weather().status())
                fetch.assert_called_once_with("latitude=1.23&longitude=12.35")
                fetch.side_effect = TimeoutError
                now += city_weather.REFRESH
                for _ in range(2):
                    self.assertIn("data tersimpan", city_weather.Weather().status())
                self.assertEqual(fetch.call_count, 2)
                now += city_weather.MAX_AGE
                self.assertIn("belum tersedia", city_weather.Weather().status())
