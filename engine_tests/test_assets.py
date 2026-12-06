import logging
import re
import unittest

from engine_tests import support

import assets

log = logging.getLogger(__name__)
READ_DATE = re.compile(r"read \d{4}-\d{2}-\d{2}")
FILE_DATE = re.compile(r"downloaded \d{4}-\d{2}-\d{2}")


def setUpModule():
    support.setup_logging()
    log.info("asset catalogue tests")


class CatalogueTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        records, _ = support.load_records()
        cls.by_name = {record["name"]: record for record in records}

    def test_every_file_is_present(self):
        self.assertEqual(assets.check_files(), [])

    def test_every_catalogue_name_is_a_body_in_the_tables(self):
        names = (set(assets.TEXTURES) | set(assets.SHAPES) | set(assets.ELLIPSOIDS) | set(assets.ALBEDOS)
                 | set(assets.RINGS) | set(assets.SHADOW_BANDS))
        self.assertEqual(sorted(name for name in names if name not in self.by_name), [])

    def test_mapped_bodies_have_a_size(self):
        for name in list(assets.TEXTURES) + list(assets.SHAPES) + list(assets.ELLIPSOIDS):
            self.assertTrue(self.by_name[name]["radius_eq"], name)

    def test_shape_model_sizes_match_the_tables(self):
        for name, entry in assets.SHAPES.items():
            self.assertAlmostEqual(entry.diameter_km / 2.0, self.by_name[name]["radius_eq"],
                                   delta=0.01 * self.by_name[name]["radius_eq"], msg=name)

    def test_ellipsoid_sizes_are_close_to_the_table_radius(self):
        for name, entry in assets.ELLIPSOIDS.items():
            a, b, c = entry.axes_km
            mean = (a * b * c) ** (1.0 / 3.0) / 2.0
            self.assertAlmostEqual(mean, self.by_name[name]["radius_eq"], delta=0.10 * mean, msg=name)
            self.assertNotIn(name, assets.SHAPES)

    def test_every_number_has_a_source_and_a_read_date(self):
        for name, entry in assets.ELLIPSOIDS.items():
            self.assertRegex(entry.source, READ_DATE, name)
        for name, entry in assets.ALBEDOS.items():
            self.assertRegex(entry.source, READ_DATE, name)
            self.assertTrue(0.0 < entry.value <= 1.0, name)
        for name in assets.RINGS:
            self.assertRegex(assets.RING_SOURCES[name], READ_DATE, name)
        for name, entry in assets.SHAPES.items():
            self.assertRegex(entry.note, READ_DATE, name)
        self.assertRegex(assets.EARTH_CORE_SOURCE, READ_DATE)
        self.assertRegex(assets.LOCK_SOURCE, READ_DATE)

    def test_every_file_has_a_source_a_credit_and_a_download_date(self):
        for name, entry in list(assets.TEXTURES.items()) + list(assets.SHAPES.items()) + [("background", assets.SKY)]:
            self.assertTrue(entry.source.startswith("https://"), name)
            self.assertTrue(entry.credit, name)
            self.assertRegex(entry.note, FILE_DATE, name)

    def test_ring_bands_are_ordered_and_outside_the_planet(self):
        for name, bands in assets.RINGS.items():
            radius = self.by_name[name]["radius_eq"]
            for band in bands:
                self.assertLess(band.inner, band.outer, f"{name} {band.name}")
                self.assertGreater(band.inner, radius, f"{name} {band.name}")
                self.assertGreater(band.optical_depth, 0.0, f"{name} {band.name}")
                self.assertTrue(0.0 < band.albedo <= 1.0, f"{name} {band.name}")
            for wanted in assets.SHADOW_BANDS.get(name, []):
                self.assertIn(wanted, [band.name for band in bands], name)

    def test_depth_demo_shell_is_the_earth_core_radius(self):
        self.assertEqual(assets.EARTH_CORE_RADIUS_KM, 3485.0)
        self.assertEqual(assets.SHELL_BODY, "Earth")
        self.assertIn("Core radius (km) 3485", assets.EARTH_CORE_SOURCE)
        self.assertLess(assets.EARTH_CORE_RADIUS_KM, self.by_name["Earth"]["radius_polar"])

    def test_describe_lists_everything(self):
        lines = assets.describe()
        expected = (len(assets.TEXTURES) + len(assets.SHAPES) + len(assets.ELLIPSOIDS) + len(assets.ALBEDOS)
                    + len(assets.RINGS) + 3)
        self.assertEqual(len(lines), expected)


if __name__ == "__main__":
    unittest.main()
