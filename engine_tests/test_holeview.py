import logging
import math
import re
import textwrap
import unittest

import numpy as np

from engine_tests import support

import blackhole
import holeview
import hud

log = logging.getLogger(__name__)
GM_SUN = 1.32712440018e11
R = blackhole.horizon_km(GM_SUN)
PX_PER_RADIAN = 0.5 * 900.0 / math.tan(math.radians(25.0))
CENTRE = np.array([1.0e6, -2.0e5, 3.0e5])
RING = 6 * holeview.SEGMENTS
BOX_CHARS = 44


def setUpModule():
    support.setup_logging()
    log.info("black hole drawing and light-bending box tests")


def camera(radii=16.0, yaw=0.6, pitch=0.5):
    direction = np.array([math.cos(pitch) * math.sin(yaw), math.sin(pitch), math.cos(pitch) * math.cos(yaw)])
    return CENTRE + radii * R * direction


def pen(radii=16.0, yaw=0.6, pitch=0.5, scale=1.0):
    return holeview.Pen(CENTRE, R, camera(radii, yaw, pitch), PX_PER_RADIAN, scale)


def marks(radii=16.0, scale=1.0):
    return holeview.marks(CENTRE, R, camera(radii), PX_PER_RADIAN, scale)


def angle_from_axis(drawer, verts):
    rays = np.asarray(verts) - drawer.cam
    rays /= np.linalg.norm(rays, axis=1)[:, None]
    return np.arccos(np.clip(rays @ drawer.ahead, -1.0, 1.0))


class LensTests(unittest.TestCase):
    def test_the_sky_is_bent_by_the_einstein_angle_around_a_disc_the_size_of_the_horizon(self):
        for radii in (1.2, 4.0, 16.0, 1.0e5):
            ring, disc = holeview.lens(R, radii * R)
            self.assertEqual(ring, blackhole.einstein_angle(R, radii * R))
            self.assertAlmostEqual(disc, math.asin(1.0 / radii), places=12)
            self.assertGreater(ring, disc)
        self.assertIsNone(holeview.lens(R, R))
        self.assertIsNone(holeview.lens(R, 0.5 * R))


class PenTests(unittest.TestCase):
    def test_the_pens_frame_is_square_and_faces_the_hole(self):
        for yaw, pitch in ((0.6, 0.5), (2.5, -0.4), (0.0, 0.0), (1.0, 0.5 * math.pi)):
            drawer = pen(yaw=yaw, pitch=pitch)
            frame = np.array([drawer.side, drawer.up, drawer.ahead])
            np.testing.assert_allclose(frame @ frame.T, np.eye(3), atol=1e-9)
            self.assertAlmostEqual(drawer.distance / R, 16.0, places=9)
            np.testing.assert_allclose(drawer.cam + drawer.distance * drawer.ahead, CENTRE, atol=1e-6)
        self.assertGreater(float(pen().up @ holeview.UP), 0.0)
        self.assertAlmostEqual(pen().horizon_angle, math.asin(1.0 / 16.0), places=12)
        self.assertAlmostEqual(pen().einstein_angle, math.sqrt(2.0 / 16.0), places=12)
        self.assertAlmostEqual(pen().px(0.25), math.tan(0.25) * PX_PER_RADIAN, places=9)

    def test_a_ribbon_is_a_closed_line_of_the_asked_width_facing_the_camera(self):
        drawer = pen()
        points = holeview.circle(CENTRE, 3.0 * R, drawer.side, drawer.up, 64)
        verts, cols = drawer.ribbon(points, (0.2, 0.4, 0.6, 0.8), 4.0)
        self.assertEqual((verts.shape, cols.shape), ((6 * 64, 3), (6 * 64, 4)))
        np.testing.assert_allclose(cols, np.tile((0.2, 0.4, 0.6, 0.8), (len(cols), 1)))
        pairs = verts.reshape(-1, 6, 3)
        middle = 0.5 * (pairs[:, 0] + pairs[:, 1])
        width_px = np.linalg.norm(pairs[:, 0] - pairs[:, 1], axis=1) * PX_PER_RADIAN / np.linalg.norm(
            middle - drawer.cam, axis=1)
        np.testing.assert_allclose(width_px, 4.0, rtol=1e-3)
        np.testing.assert_allclose(np.linalg.norm(middle - CENTRE, axis=1), 3.0 * R, rtol=1e-9)
        np.testing.assert_allclose(pairs[:, 2], np.roll(pairs[:, 1], -1, axis=0))
        wide, _ = holeview.Pen(CENTRE, R, camera(), PX_PER_RADIAN, 2.0).ribbon(points, (1.0, 1.0, 1.0, 1.0), 4.0)
        doubled = np.linalg.norm(wide.reshape(-1, 6, 3)[:, 0] - wide.reshape(-1, 6, 3)[:, 1], axis=1)
        np.testing.assert_allclose(doubled / np.linalg.norm(pairs[:, 0] - pairs[:, 1], axis=1), 2.0, rtol=1e-9)
        self.assertEqual(len(drawer.ribbon(points[:1], (1.0, 1.0, 1.0, 1.0))[0]), 0)


class DrawingTests(unittest.TestCase):
    def test_the_drawing_is_the_horizons_outline_and_the_einstein_ring(self):
        built = marks()
        drawer = pen()
        self.assertEqual((built.verts.shape, built.cols.shape), ((2 * RING, 3), (2 * RING, 4)))
        self.assertTrue(np.isfinite(built.verts).all())
        self.assertTrue(0.0 <= built.cols.min() and built.cols.max() <= 1.0)
        outline, ring = built.verts[:RING], built.verts[RING:]
        thin = 0.5 * holeview.THIN_PX / PX_PER_RADIAN * 1.01
        thick = 0.5 * holeview.LINE_PX / PX_PER_RADIAN * 1.01
        self.assertLess(np.abs(angle_from_axis(drawer, outline) - math.asin(1.0 / 16.0)).max(), thin)
        self.assertLess(np.abs(angle_from_axis(drawer, ring) - blackhole.einstein_angle(R, 16.0 * R)).max(), thick)
        np.testing.assert_allclose(built.cols[:RING], np.tile(holeview.OUTLINE, (RING, 1)))
        np.testing.assert_allclose(built.cols[RING:], np.tile(holeview.EINSTEIN, (RING, 1)))
        np.testing.assert_allclose(outline, drawer.outline()[0])
        np.testing.assert_allclose(ring, drawer.ring()[0])
        self.assertGreater(holeview.EINSTEIN[1], max(holeview.EINSTEIN[0], holeview.EINSTEIN[2]))

    def test_the_ring_on_screen_is_as_wide_as_the_formula_says(self):
        drawer = pen()
        ring = drawer.ring()[0]
        across = (ring - drawer.cam) @ drawer.side
        depth = (ring - drawer.cam) @ drawer.ahead
        on_screen = across / depth * PX_PER_RADIAN
        wanted = math.tan(math.sqrt(2.0 / 16.0)) * PX_PER_RADIAN
        self.assertAlmostEqual(on_screen.max(), wanted, delta=holeview.LINE_PX)
        self.assertAlmostEqual(on_screen.min(), -wanted, delta=holeview.LINE_PX)
        self.assertAlmostEqual(drawer.px(drawer.einstein_angle), wanted, places=9)

    def test_the_label_sits_on_the_ring_inside_it_when_there_is_room(self):
        built = marks()
        drawer = pen()
        (label,) = built.labels
        self.assertEqual((label.text, label.colour, label.align), ("Einstein ring", holeview.EINSTEIN, "left"))
        self.assertLess(abs(angle_from_axis(drawer, [label.point])[0] - drawer.einstein_angle), 1e-12)
        self.assertLess(float((label.point - drawer.cam) @ drawer.side), 0.0)
        self.assertAlmostEqual(float((label.point - drawer.cam) @ drawer.up), 0.0, places=6)
        room = drawer.px(drawer.einstein_angle) - drawer.px(drawer.horizon_angle)
        self.assertGreater(room, holeview.INSIDE_LABEL_ROOM_PX)

    def test_a_small_ring_is_labelled_from_outside_and_a_tiny_one_not_at_all(self):
        (label,) = marks(200.0).labels
        self.assertEqual((label.text, label.align), ("Einstein ring", "right"))
        self.assertLess(pen(200.0).px(pen(200.0).einstein_angle), holeview.INSIDE_LABEL_ROOM_PX)
        self.assertEqual(marks(20000.0).labels, [])
        self.assertLess(pen(20000.0).px(pen(20000.0).einstein_angle), holeview.MIN_RING_LABEL_PX)
        self.assertEqual(len(marks(20000.0).verts), 2 * RING)
        self.assertEqual(marks(12.0, scale=2.0).labels[0].align, "left")
        self.assertEqual(marks(40.0).labels[0].align, "left")
        self.assertEqual(marks(40.0, scale=2.0).labels[0].align, "right")
        self.assertEqual(len(marks(4000.0).labels), 1)
        self.assertEqual(marks(4000.0, scale=2.0).labels, [])

    def test_nothing_is_drawn_from_inside_and_a_close_camera_still_gets_numbers(self):
        for where in (CENTRE, CENTRE + np.array([0.5 * R, 0.0, 0.0]), CENTRE + np.array([0.999 * R, 0.0, 0.0])):
            built = holeview.marks(CENTRE, R, where, PX_PER_RADIAN)
            self.assertEqual((built.verts.shape, built.cols.shape, built.labels), ((0, 3), (0, 4), []))
        close = marks(1.2)
        self.assertEqual(len(close.verts), 2 * RING)
        self.assertTrue(np.isfinite(close.verts).all())
        self.assertLess(pen(1.2).einstein_angle, 0.5 * math.pi)


class BoxTests(unittest.TestCase):
    def test_the_box_gives_the_formula_the_ring_and_the_numbers_for_the_camera(self):
        info = holeview.caption(R, 16.0 * R)
        self.assertEqual(set(info), {"title", "lines"})
        self.assertEqual(info["title"], "Light bending")
        self.assertEqual(info["lines"], [("formula", "bend angle = 4GM/(c² r) = 2R/r radians"),
                                         ("text", "r: how close the light passes the hole"),
                                         ("text", "So a star right behind it becomes a ring:"),
                                         ("formula", "Einstein ring: 2 sqrt(2R/D) = 40.5° across"),
                                         ("formula", "R = 2.953 km (horizon); D = 47.3 km (you)"),
                                         ("source", "Source: NASA Cosmic Times fact cards")])
        near = dict((payload.split(":")[0], payload) for _, payload in holeview.caption(R, 4.0 * R)["lines"])
        self.assertEqual(near["Einstein ring"], "Einstein ring: 2 sqrt(2R/D) = 81.0° across")
        self.assertIn(("formula", "R = 2.953 km (horizon); D = 11.8 km (you)"), holeview.caption(R, 4.0 * R)["lines"])
        heavy = holeview.caption(10.0 * R, 160.0 * R)["lines"]
        self.assertIn(("formula", "R = 29.533 km (horizon); D = 472.5 km (you)"), heavy)
        self.assertIn(("formula", "Einstein ring: 2 sqrt(2R/D) = 40.5° across"), heavy)
        across = float(re.search(r"= ([\d.]+)° across", info["lines"][3][1]).group(1))
        self.assertAlmostEqual(across, math.degrees(2.0 * math.sqrt(2.0 * R / (16.0 * R))), delta=0.05)

    def test_every_word_on_screen_is_in_the_font_and_fits_the_default_window(self):
        info = holeview.caption(R, 16.0 * R)
        words = [info["title"], holeview.RING_LABEL] + [payload for _, payload in info["lines"]]
        for text in words:
            self.assertEqual([c for c in text if c not in hud.CHARSET], [], text)
            self.assertLessEqual(len(text), BOX_CHARS, text)
        self.assertLessEqual(1 + sum(len(textwrap.wrap(payload, BOX_CHARS)) for _, payload in info["lines"]), 7)
        self.assertEqual([kind for kind, _ in info["lines"]].count("source"), 1)
        self.assertEqual(info["lines"][-1][0], "source")

    def test_the_short_source_names_what_the_full_source_names(self):
        self.assertTrue(holeview.SOURCE.startswith("Source: "))
        self.assertIn("NASA", holeview.SOURCE)
        self.assertIn("Cosmic Times", holeview.SOURCE)
        self.assertIs(holeview.FULL_SOURCE, blackhole.LENS_SOURCE)
        self.assertIn("Cosmic Times", holeview.FULL_SOURCE)
        self.assertIn("fact cards", holeview.FULL_SOURCE)
        self.assertIn("https://imagine.gsfc.nasa.gov/", holeview.FULL_SOURCE)
        self.assertNotIn("(paper)", holeview.SOURCE)

    def test_describe_logs_what_is_drawn(self):
        with self.assertLogs("holeview", level="INFO") as logs:
            holeview.describe()
        self.assertIn("the horizon's outline and the Einstein ring", logs.output[0])
        self.assertIn("Light bending", logs.output[0])


if __name__ == "__main__":
    unittest.main()
