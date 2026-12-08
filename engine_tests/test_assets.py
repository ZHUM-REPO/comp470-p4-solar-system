import logging
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

from engine_tests import support

import assets
import derive_maps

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
        expected = (len(assets.TEXTURES) + len(assets.SHARP) + len(assets.SHAPES) + len(assets.ELLIPSOIDS)
                    + len(assets.ALBEDOS) + len(assets.RINGS) + 3)
        self.assertEqual(len(lines), expected)

    def test_sharp_maps_are_bigger_copies_of_the_same_nasa_maps(self):
        self.assertEqual(sorted(assets.SHARP), ["Earth", "Jupiter", "Mercury", "Moon"])
        for name, entry in assets.SHARP.items():
            self.assertIn(name, assets.TEXTURES)
            self.assertTrue(entry.source.startswith("https://"), name)
            self.assertTrue(entry.credit, name)
            self.assertRegex(entry.note, FILE_DATE, name)
            with Image.open(assets.sharp_path(name)) as sharp, Image.open(assets.texture_path(name)) as normal:
                self.assertGreater(sharp.width, normal.width, name)
                self.assertLessEqual(sharp.width, assets.SHARP_WIDTH, name)
                self.assertAlmostEqual(sharp.width / sharp.height, 2.0, delta=0.002, msg=name)
                small = [np.asarray(image.convert("RGB").resize((256, 128), Image.BOX), dtype=float)
                         for image in (sharp, normal)]
            difference = float(np.abs(small[0] - small[1]).mean())
            log.info("%s: sharp map %dx%d, mean difference from the normal map %.2f levels", name, *sharp.size, difference)
            self.assertLess(difference, 6.0, name)



class UnwrapTests(unittest.TestCase):
    COLOURS = [(255, 0, 0), (0, 255, 0), (0, 0, 255), (255, 255, 0), (255, 0, 255), (0, 255, 255), (128, 64, 0),
               (255, 255, 255)]

    def octahedron(self):
        positions = np.array([[1.0, 0.0, 0.0], [-1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, -1.0, 0.0], [0.0, 0.0, 1.0],
                              [0.0, 0.0, -1.0]])
        faces, uv, octants = [], [], []
        image = np.zeros((32, 64, 3), dtype=np.uint8)
        for k, (sx, sy, sz) in enumerate([(sx, sy, sz) for sx in (1, -1) for sy in (1, -1) for sz in (1, -1)]):
            column, row = k % 4, k // 4
            image[row * 16:(row + 1) * 16, column * 16:(column + 1) * 16] = self.COLOURS[k]
            corners = [0 if sx > 0 else 1, 2 if sy > 0 else 3, 4 if sz > 0 else 5]
            base = len(uv)
            for corner, (du, dv) in zip(corners, ((2, 2), (14, 2), (2, 14))):
                uv.append(((column * 16 + du) / 64.0, (row * 16 + dv) / 32.0))
            faces.append([base, base + 1, base + 2])
            octants.append((sx, sy, sz))
        expanded = np.array([positions[c] for k, (sx, sy, sz) in enumerate(octants)
                             for c in (0 if sx > 0 else 1, 2 if sy > 0 else 3, 4 if sz > 0 else 5)])
        return expanded, np.array(uv), np.array(faces), Image.fromarray(image), octants

    def test_every_map_pixel_takes_the_colour_of_the_triangle_its_ray_hits(self):
        positions, uv, faces, image, octants = self.octahedron()
        with tempfile.TemporaryDirectory() as folder, \
                mock.patch.object(derive_maps, "OUT_DIR", Path(folder)), \
                mock.patch.object(derive_maps, "load_glb", return_value=(positions, None, uv, faces, image)):
            with self.assertLogs("derive_maps", level="INFO") as caught:
                out = derive_maps.unwrap_model_map("model.glb", "octahedron", width=128)
            unwrapped = np.asarray(Image.open(out).convert("RGB"), dtype=int)
        self.assertEqual(unwrapped.shape, (64, 128, 3))
        self.assertIn("0 left", caught.output[-1])
        lon = (np.arange(128) + 0.5) / 128 * 2.0 * np.pi - np.pi
        lat = np.pi / 2 - (np.arange(64) + 0.5) / 64 * np.pi
        directions = derive_maps.map_directions(lon[None, :], lat[:, None])
        checked = 0
        for k, signs in enumerate(octants):
            inside = np.all(directions * np.array(signs) > 0.25, axis=-1)
            checked += int(inside.sum())
            np.testing.assert_allclose(unwrapped[inside], np.broadcast_to(self.COLOURS[k], (inside.sum(), 3)), atol=6,
                                       err_msg=str(signs))
        self.assertGreater(checked, 1000)

    def test_a_model_without_a_texture_is_refused(self):
        positions, uv, faces, _, _ = self.octahedron()
        with mock.patch.object(derive_maps, "load_glb", return_value=(positions, None, uv, faces, None)):
            with self.assertRaises(ValueError):
                derive_maps.unwrap_model_map("model.glb", "octahedron", width=64)

if __name__ == "__main__":
    unittest.main()
