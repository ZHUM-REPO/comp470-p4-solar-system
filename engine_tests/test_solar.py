import logging
import math
import unittest
from datetime import datetime, timedelta

import numpy as np

from engine_tests import support

import facts
import solar

log = logging.getLogger(__name__)


def setUpModule():
    support.setup_logging()
    log.info("solar activity tests")


class SunspotNumberTests(unittest.TestCase):
    def test_every_month_has_a_number_and_a_source(self):
        self.assertEqual(min(solar.OBSERVED_SSN), "2019-11")
        self.assertEqual(max(solar.OBSERVED_SSN), "2026-11")
        self.assertEqual(min(solar.PREDICTED_SSN), "2026-12")
        self.assertEqual(max(solar.PREDICTED_SSN), "2030-12")
        keys = list(solar.KEYS)
        self.assertEqual(len(keys), len(set(keys)))
        months = [datetime(int(k[:4]), int(k[5:]), 1) for k in keys]
        for a, b in zip(months, months[1:]):
            self.assertEqual((b.year - a.year) * 12 + b.month - a.month, 1, (a, b))
        for source in solar.SOURCES:
            self.assertTrue(source.url.startswith("https://"), source.title)
            self.assertTrue(source.read.startswith("read 2026-"), source.title)

    def test_mid_month_values_are_the_table_values(self):
        for key, value in list(solar.OBSERVED_SSN.items())[::7] + list(solar.PREDICTED_SSN.items())[::9]:
            self.assertAlmostEqual(solar.sunspot_number(solar.month_middle(key)), value, places=6)
        self.assertEqual(solar.from_data(datetime(2025, 11, 12)), "observed")
        self.assertEqual(solar.from_data(datetime(2028, 1, 1)), "predicted")
        self.assertEqual(solar.from_data(datetime(2033, 1, 1)), "repeat")

    def test_after_the_forecast_cycle_25_repeats_every_11_4_years(self):
        self.assertEqual(solar.cycle_years(), 11.4)
        self.assertIn("11.4", next(f.reading for f in facts.FACTS["Sun"] if f.line.startswith("sunspot cycle")))
        late = datetime(2036, 3, 15)
        back = late - timedelta(days=solar.CYCLE_YEARS * solar.YEAR_DAYS)
        self.assertAlmostEqual(solar.sunspot_number(late), solar.sunspot_number(back), places=6)
        self.assertEqual(solar.sunspot_number(datetime(2042, 6, 1)), solar.OBSERVED_SSN["2019-11"])


class SpotTests(unittest.TestCase):
    def test_the_band_starts_near_27_5_degrees_and_reaches_the_equator(self):
        self.assertAlmostEqual(solar.band_latitude(solar.CYCLE_START), 27.5)
        end = solar.CYCLE_START + timedelta(days=solar.CYCLE_YEARS * solar.YEAR_DAYS * 0.999)
        self.assertLess(solar.band_latitude(end), 0.1)
        self.assertAlmostEqual(solar.band_latitude(datetime(2025, 1, 1)), 15.2, delta=0.1)

    def test_groups_follow_the_sunspot_number(self):
        spots = solar.Sunspots(695700.0)

        def mean_groups(year, month):
            days = [datetime(year, month, 1) + timedelta(days=d) for d in range(0, 28, 2)]
            return sum(len(spots.active(when)) for when in days) / len(days)

        busy, quiet, low = mean_groups(2025, 2), mean_groups(2026, 10), mean_groups(2030, 12)
        self.assertGreater(busy, quiet)
        self.assertGreater(quiet, low)
        self.assertGreaterEqual(busy, 7.0)
        self.assertLessEqual(low, 2.5)
        self.assertTrue(all(len(spots.active(datetime(2025, 2, 1) + timedelta(days=d))) <= solar.MAX_GROUPS
                            for d in range(60)))

    def test_spots_sit_in_the_band_with_nasa_sizes_and_repeat_for_the_same_date(self):
        spots = solar.Sunspots(695700.0)
        counts = []
        for day in range(0, 400, 7):
            when = datetime(2025, 1, 1) + timedelta(days=day)
            out = spots.spots(when)
            self.assertLessEqual(len(out), 2 * solar.MAX_GROUPS)
            counts.append(len(out))
            band = solar.band_latitude(when)
            for x, y, z, radius in out[::2]:
                self.assertAlmostEqual(x * x + y * y + z * z, 1.0, places=9)
                latitude = math.degrees(math.asin(abs(y)))
                self.assertLessEqual(abs(latitude - band), solar.LATITUDE_SPREAD_DEG + 1e-6)
                self.assertLessEqual(2.0 * radius * 695700.0, solar.MAX_DIAMETER_KM + 1e-6)
            self.assertEqual(out, solar.Sunspots(695700.0).spots(when))
        self.assertGreater(max(counts), 6)

    def test_groups_live_from_a_few_days_to_six_weeks(self):
        lives = [solar.make_group(slot, window) for slot in range(12) for window in range(40)]
        self.assertTrue(all(solar.SHORTEST_LIFE_DAYS <= g.life_days <= solar.LONGEST_LIFE_DAYS for g in lives))
        self.assertTrue(all(solar.MIN_DIAMETER_KM <= g.diameter_km <= solar.MAX_DIAMETER_KM for g in lives))
        self.assertTrue(all(0.0 <= g.start_day < solar.WINDOW_DAYS for g in lives))
        big = max(lives, key=lambda g: g.diameter_km)
        small = min(lives, key=lambda g: g.diameter_km)
        self.assertGreater(big.life_days, small.life_days)

    def test_far_future_dates_do_not_crash(self):
        start = datetime(2025, 1, 1)
        with self.assertLogs("solar", level="WARNING"):
            self.assertEqual(solar.when_from(start, 1e13), start)
        self.assertEqual(solar.when_from(start, 86400.0), start + timedelta(days=1))


if __name__ == "__main__":
    unittest.main()
