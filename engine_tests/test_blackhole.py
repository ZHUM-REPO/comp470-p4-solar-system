import logging
import math
import re
import unittest

from engine_tests import support

import blackhole
import sky

log = logging.getLogger(__name__)
GM_SUN = 1.32712440018e11
SUN_RADIUS_KM = 695700.0


def setUpModule():
    support.setup_logging()
    log.info("black hole formula tests")


class FormulaTests(unittest.TestCase):
    def setUp(self):
        self.r_s = blackhole.horizon_km(GM_SUN)

    def test_the_event_horizon_for_the_suns_mass(self):
        self.assertAlmostEqual(self.r_s, 2.9533, places=4)
        self.assertAlmostEqual(self.r_s, 2.0 * GM_SUN / 299792.458 ** 2, places=12)
        self.assertAlmostEqual(blackhole.horizon_km(2.0 * GM_SUN) / self.r_s, 2.0, places=12)

    def test_light_grazing_the_sun_bends_by_nasas_value(self):
        bend = blackhole.bend_angle(self.r_s, SUN_RADIUS_KM)
        self.assertAlmostEqual(math.degrees(bend) * 3600.0, blackhole.LIMB_BENDING_ARCSEC, delta=0.005)
        self.assertAlmostEqual(bend / (4.0 * GM_SUN / (blackhole.C_KM_S ** 2 * SUN_RADIUS_KM)), 1.0, places=12)
        self.assertAlmostEqual(blackhole.bend_angle(self.r_s, 2.0 * SUN_RADIUS_KM) / bend, 0.5, places=12)
        self.assertAlmostEqual(blackhole.bend_angle(2.0 * self.r_s, SUN_RADIUS_KM) / bend, 2.0, places=12)

    def test_the_einstein_ring_is_where_a_star_right_behind_is_seen(self):
        for radii in (4.0, 16.0, 1.0e6):
            distance = radii * self.r_s
            ring = blackhole.einstein_angle(self.r_s, distance)
            self.assertAlmostEqual(ring, math.sqrt(2.0 / radii), places=12)
            self.assertAlmostEqual(blackhole.source_angle(ring, ring), 0.0, places=12)
            self.assertAlmostEqual(blackhole.bend_angle(self.r_s, distance * ring), ring, places=12)
        self.assertAlmostEqual(math.degrees(2.0 * blackhole.einstein_angle(self.r_s, 16.0 * self.r_s)), 40.5, places=1)
        self.assertAlmostEqual(math.degrees(2.0 * blackhole.einstein_angle(self.r_s, 4.0 * self.r_s)), 81.0, places=1)

    def test_stars_are_pushed_outwards_and_the_sky_inside_the_ring_is_flipped(self):
        ring = blackhole.einstein_angle(self.r_s, 16.0 * self.r_s)
        outside = blackhole.source_angle(2.0 * ring, ring)
        self.assertAlmostEqual(outside, 1.5 * ring, places=12)
        self.assertTrue(0.0 < outside < 2.0 * ring)
        self.assertLess(blackhole.source_angle(0.5 * ring, ring), 0.0)
        self.assertAlmostEqual(blackhole.source_angle(100.0 * ring, ring) / (100.0 * ring), 1.0, places=3)
        seen = [0.6 * ring, 0.9 * ring, 1.1 * ring, 2.0 * ring, 5.0 * ring]
        real = [blackhole.source_angle(angle, ring) for angle in seen]
        self.assertEqual(real, sorted(real))
        for angle in seen:
            self.assertAlmostEqual(angle - blackhole.source_angle(angle, ring), ring * ring / angle, places=12)

    def test_the_sky_shader_bends_with_the_same_formula(self):
        self.assertIn("float beta = theta - u_lens_angles.x * u_lens_angles.x / theta;", sky.SKY_FRAGMENT_SHADER)
        self.assertIn("if (theta <= u_lens_angles.y) {", sky.SKY_FRAGMENT_SHADER)

    def test_every_source_has_a_link_and_a_read_date_and_none_waits_for_approval(self):
        sources = [blackhole.HORIZON_SOURCE, blackhole.LENS_SOURCE, blackhole.LIMB_BENDING_SOURCE, blackhole.C_SOURCE]
        for source in sources:
            self.assertIn("https://", source)
            self.assertRegex(source, re.compile(r"read \d{4}-\d{2}-\d{2}"))
            self.assertNotIn("needs ZZ's approval", source)
        for source in sources[:3]:
            self.assertIn("NASA Imagine the Universe", source)
        self.assertIn("NIST", blackhole.C_SOURCE)
        self.assertIn("a = 4m/r with m = GM/c^2", blackhole.LENS_SOURCE)
        self.assertNotIn("Wambsganss", blackhole.LENS_SOURCE)
        names = [name for name in dir(blackhole) if name.endswith("_SOURCE")]
        self.assertEqual(sorted(names), ["C_SOURCE", "HORIZON_SOURCE", "LENS_SOURCE", "LIMB_BENDING_SOURCE"])

    def test_describe_logs_the_ring_for_the_camera(self):
        with self.assertLogs("blackhole", level="INFO") as logs:
            blackhole.describe(self.r_s, 16.0 * self.r_s)
        self.assertIn("2.9533 km event horizon, seen from 47.3 km", logs.output[0])
        self.assertIn("Einstein ring is 40.5 degrees across", logs.output[0])


if __name__ == "__main__":
    unittest.main()
