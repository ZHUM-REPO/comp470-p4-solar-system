import logging
import math
import re
import unittest

from engine_tests import support

import blackhole

log = logging.getLogger(__name__)
GM_SUN = 1.32712440018e11
AU_KM = 149597870.7


def setUpModule():
    support.setup_logging()
    log.info("black hole formula tests")


class FormulaTests(unittest.TestCase):
    def setUp(self):
        self.r_s = blackhole.horizon_km(GM_SUN)

    def test_sizes_for_a_black_hole_of_the_suns_mass(self):
        self.assertAlmostEqual(self.r_s, 2.9533, places=4)
        self.assertAlmostEqual(blackhole.gm_of(self.r_s), GM_SUN, delta=1e-3)
        self.assertAlmostEqual(blackhole.photon_sphere_km(self.r_s), 4.430, places=3)
        self.assertAlmostEqual(blackhole.shadow_impact_km(self.r_s), 7.673, places=3)
        self.assertAlmostEqual(blackhole.SHADOW_RADII, 3.0 * math.sqrt(3.0) / 2.0)
        self.assertAlmostEqual(blackhole.isco_km(self.r_s), 8.860, places=3)

    def test_the_shadow_angle_follows_nemiroffs_a5_and_reaches_a_hemisphere_at_the_photon_sphere(self):
        self.assertAlmostEqual(math.degrees(blackhole.shadow_angle(self.r_s, 4.0 * self.r_s)), 34.229, places=3)
        self.assertAlmostEqual(math.sin(blackhole.shadow_angle(self.r_s, 4.0 * self.r_s)), 0.5625, places=12)
        self.assertAlmostEqual(blackhole.shadow_angle(self.r_s, 1.5 * self.r_s), 0.5 * math.pi, places=12)
        self.assertGreater(blackhole.shadow_angle(self.r_s, 1.2 * self.r_s), 0.5 * math.pi)
        self.assertEqual(blackhole.shadow_angle(self.r_s, 0.5 * self.r_s), math.pi)
        far = 1.0e6 * self.r_s
        self.assertAlmostEqual(blackhole.shadow_angle(self.r_s, far) * far / blackhole.shadow_impact_km(self.r_s), 1.0,
                               places=5)

    def test_clocks_and_light_near_and_far(self):
        self.assertAlmostEqual(blackhole.clock_rate(self.r_s, 4.0 * self.r_s), math.sqrt(0.75), places=12)
        self.assertAlmostEqual(blackhole.redshift(self.r_s, 4.0 * self.r_s), 0.15470, places=5)
        self.assertAlmostEqual(round(blackhole.clock_rate(2.8, 10.0), 2), 0.85)
        self.assertAlmostEqual(1.0 - blackhole.clock_rate(self.r_s, AU_KM), 9.871e-9, delta=1e-12)
        self.assertEqual(blackhole.clock_rate(self.r_s, self.r_s), 0.0)
        self.assertEqual(blackhole.redshift(self.r_s, self.r_s), math.inf)

    def test_tidal_stretch_matches_nasa_space_math(self):
        nasa_gm = 6.67e-11 * 1.9e30 / 1.0e9
        self.assertAlmostEqual(blackhole.tidal_m_s2(blackhole.horizon_km(nasa_gm), 100.0) / 507000.0, 1.0, delta=0.002)
        self.assertAlmostEqual(blackhole.tidal_m_s2(self.r_s, 100.0), 5.31e5, delta=0.01e5)
        self.assertAlmostEqual(blackhole.tidal_m_s2(self.r_s, 1000.0), 531.0, delta=1.0)
        self.assertAlmostEqual(507000.0 / blackhole.EARTH_GRAVITY_M_S2, 52000.0, delta=1000.0)

    def test_hawking_temperature_and_einstein_angle(self):
        self.assertAlmostEqual(blackhole.hawking_kelvin(self.r_s) / 6.17e-8, 1.0, delta=0.002)
        self.assertAlmostEqual(blackhole.einstein_angle(self.r_s, 4.0 * self.r_s), math.sqrt(0.5))
        bend = blackhole.einstein_angle(self.r_s, 695700.0) ** 2
        self.assertAlmostEqual(math.degrees(bend) * 3600.0, blackhole.LIMB_BENDING_ARCSEC, delta=0.005)

    def test_every_source_has_a_link_and_a_read_date_and_papers_are_flagged(self):
        sources = [blackhole.HORIZON_SOURCE, blackhole.PHOTON_SPHERE_SOURCE, blackhole.SHADOW_SOURCE,
                   blackhole.CLOCK_SOURCE, blackhole.SHIFT_SOURCE, blackhole.ISCO_SOURCE, blackhole.TIDAL_SOURCE,
                   blackhole.HAWKING_SOURCE, blackhole.LENS_SOURCE, blackhole.LIMB_BENDING_SOURCE, blackhole.C_SOURCE]
        for source in sources:
            self.assertIn("https://", source)
            self.assertRegex(source, re.compile(r"read \d{4}-\d{2}-\d{2}"))
        for source in (blackhole.ISCO_SOURCE, blackhole.HAWKING_SOURCE):
            self.assertIn("needs ZZ's approval", source)
        self.assertNotIn("Wambsganss", blackhole.LENS_SOURCE)


if __name__ == "__main__":
    unittest.main()
