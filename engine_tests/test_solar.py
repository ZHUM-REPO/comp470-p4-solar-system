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


class EventTests(unittest.TestCase):
    def setUp(self):
        self.north = np.array([0.0, 1.0, 0.0])
        self.sun = np.zeros(3)
        self.earth = np.array([1.5e8, 0.0, 0.0])

    def test_heliographic_directions_follow_earth_and_the_suns_north(self):
        toward = self.earth - self.sun
        np.testing.assert_allclose(solar.heliographic(0.0, 0.0, toward, self.north), [1.0, 0.0, 0.0], atol=1e-12)
        np.testing.assert_allclose(solar.heliographic(90.0, 0.0, toward, self.north), self.north, atol=1e-12)
        west = solar.heliographic(0.0, 90.0, toward, self.north)
        np.testing.assert_allclose(west, np.cross(self.north, [1.0, 0.0, 0.0]), atol=1e-12)
        east = solar.heliographic(0.0, -90.0, toward, self.north)
        np.testing.assert_allclose(east, -west, atol=1e-12)

    def test_every_event_has_a_nasa_or_noaa_source_and_a_date_in_the_simulation(self):
        start, now = datetime(2025, 1, 1), datetime(2026, 12, 6)
        for flare in solar.FLARES:
            self.assertTrue(start < flare.peak < now, flare)
            self.assertTrue(flare.source.startswith("https://kauai.ccmc.gsfc.nasa.gov/DONKI/"), flare)
            self.assertRegex(flare.klass, r"^X\d\.\d$")
        for cme in solar.CMES:
            self.assertTrue(start < cme.time21_5 < now, cme)
            self.assertGreater(cme.speed, 1000.0)
            self.assertIn("ccmc.gsfc.nasa.gov", cme.source)
        for note in solar.NOTES:
            self.assertTrue(note.source.startswith(("https://www.spaceweather.gov/", "https://kauai.ccmc.gsfc.nasa.gov/",
                                                    "https://webtools.ccmc.gsfc.nasa.gov/")), note)
        self.assertEqual(len(solar.describe()), len(solar.SOURCES) + 1 + len(solar.FLARES) + len(solar.CMES)
                         + len(solar.NOTES) + 1)

    def test_a_flare_flashes_where_it_was_seen_and_fades_in_real_time(self):
        activity = solar.Activity()
        x51 = next(f for f in solar.FLARES if f.klass == "X5.1")
        before, after = x51.peak - timedelta(minutes=2), x51.peak + timedelta(minutes=2)
        flare, cmes, said = activity.step(before, 10.0, self.sun, self.earth, self.north, np.eye(3))
        self.assertEqual(flare[3], 0.0)
        self.assertEqual(said, [])
        flare, cmes, said = activity.step(after, 10.1, self.sun, self.earth, self.north, np.eye(3))
        self.assertEqual(said, ["X5.1 flare from region 14274, 11 Nov 2025 10:04 UTC (NASA DONKI)"])
        np.testing.assert_allclose(flare[:3], solar.heliographic(27.0, 27.0, self.earth, self.north), atol=1e-12)
        self.assertGreater(flare[3], 0.0)
        flare, _, _ = activity.step(after, 10.3, self.sun, self.earth, self.north, np.eye(3))
        self.assertGreater(flare[3], 0.8)
        flare, _, said = activity.step(after, 10.1 + solar.FLASH_REAL_S, self.sun, self.earth, self.north, np.eye(3))
        self.assertEqual(flare[3], 0.0)
        self.assertEqual(said, [])

    def test_the_cme_travels_at_its_speed_and_fades_past_earth(self):
        activity = solar.Activity()
        cme = solar.CMES[0]
        activity.step(cme.time21_5 - timedelta(hours=1), 0.0, self.sun, self.earth, self.north, np.eye(3))
        _, cmes, _ = activity.step(cme.time21_5 + timedelta(hours=10), 1.0, self.sun, self.earth, self.north,
                                   np.eye(3))
        self.assertEqual(len(cmes), 1)
        direction, radius, half_angle, fade = cmes[0]
        self.assertAlmostEqual(radius, solar.cme_radius(cme, 36000.0, 1.5e8), places=3)
        self.assertLess(radius, 21.5 * 695700.0 + cme.speed * 36000.0)
        self.assertAlmostEqual(half_angle, math.radians(cme.half_angle))
        np.testing.assert_allclose(direction, solar.heliographic(cme.latitude, cme.longitude, self.earth, self.north))
        self.assertTrue(0.0 < fade < 1.0)
        late = cme.time21_5 + timedelta(seconds=solar.CME_FADE_AU * solar.AU_KM / cme.speed + 3600.0)
        _, cmes, _ = activity.step(late, 2.0, self.sun, self.earth, self.north, np.eye(3))
        self.assertEqual([c for c in cmes if abs(c[1] - radius) < 1.0], [])

    def test_each_cme_starts_at_its_measured_speed_and_reaches_earth_when_nasa_says(self):
        for cme in solar.CMES:
            trip = (cme.arrival - cme.time21_5).total_seconds()
            self.assertAlmostEqual(solar.cme_radius(cme, 0.0, 1.48e8), 21.5 * 695700.0)
            self.assertAlmostEqual((solar.cme_radius(cme, 1.0, 1.48e8) - solar.cme_radius(cme, 0.0, 1.48e8)),
                                   cme.speed, delta=0.01)
            self.assertAlmostEqual(solar.cme_radius(cme, trip, 1.48e8), 1.48e8, delta=1.0)
            radii = [solar.cme_radius(cme, s, 1.48e8) for s in np.linspace(0.0, 2.0 * trip, 50)]
            self.assertTrue(all(b >= a for a, b in zip(radii, radii[1:])), cme.name)

    def test_storm_notes_appear_when_their_time_is_passed(self):
        activity = solar.Activity()
        note = solar.NOTES[-1]
        activity.step(note.when - timedelta(minutes=1), 0.0, self.sun, self.earth, self.north, np.eye(3))
        _, _, said = activity.step(note.when + timedelta(minutes=1), 0.1, self.sun, self.earth, self.north, np.eye(3))
        self.assertIn("geomagnetic storm at Earth: Kp 8.67, G4 (NOAA Kp via NASA DONKI), 20 Jan 2026 00:00 UTC", said)
        activity.reset()
        _, _, said = activity.step(note.when + timedelta(minutes=2), 0.2, self.sun, self.earth, self.north, np.eye(3))
        self.assertEqual(said, [])


if __name__ == "__main__":
    unittest.main()
