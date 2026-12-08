import logging
import math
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
SINGLE = blackhole.VIEWS[1:]
RING = 6 * holeview.SEGMENTS
BOX_CHARS = 44
LABELS = {
    "horizon": ["event horizon   R = 2.953 km"],
    "photon_sphere": ["photon sphere 1.5 R"],
    "shadow": ["shadow edge (photon ring)", "event horizon"],
    "clock": ["rate 0.5", "rate 0.7", "rate 0.8", "rate 0.9"],
    "shift": ["×0.58", "×0.77", "×0.87", "×0.91", "leaving: stretched (redshift)",
              "arriving: squeezed (blueshift)"],
    "isco": ["innermost stable orbit 3 R", "no stable orbit in here"],
    "tidal": ["2 R: 2.6×10⁹ m/s²", "2.5 R: 1.3×10⁹ m/s²", "3 R: 7.6×10⁸ m/s²",
              "3.5 R: 4.8×10⁸ m/s²", "4 R: 3.2×10⁸ m/s²"],
    "hawking": ["Hawking radiation: 6.17×10⁻⁸ K"],
    "bending": ["Einstein ring"],
}


def setUpModule():
    support.setup_logging()
    log.info("black hole formula view tests")


def camera(radii=12.0, yaw=0.6, pitch=0.5):
    direction = np.array([math.cos(pitch) * math.sin(yaw), math.sin(pitch), math.cos(pitch) * math.cos(yaw)])
    return CENTRE + radii * R * direction


def pen(radii=12.0, yaw=0.6, pitch=0.5):
    return holeview.Pen(CENTRE, R, camera(radii, yaw, pitch), PX_PER_RADIAN)


def marks(view, radii=12.0):
    return holeview.marks(view, CENTRE, R, camera(radii), PX_PER_RADIAN)


def radius_of(verts):
    return np.linalg.norm(np.asarray(verts) - CENTRE, axis=1)


def angle_from_axis(drawer, verts):
    rays = np.asarray(verts) - drawer.cam
    rays /= np.linalg.norm(rays, axis=1)[:, None]
    return np.arccos(np.clip(rays @ drawer.ahead, -1.0, 1.0))


def on_screen(view):
    info = holeview.caption(view, R, 12.0 * R, "2025-01-01 07:07:28 TDB", "2025-01-01 06:58:55")
    words = [info["title"], info["counter"]]
    for kind, payload in info["lines"]:
        words.extend(text for text, _ in payload) if kind == "items" else words.append(payload)
    if info["scale"]:
        words.extend(label for _, label, _ in info["scale"]["marks"])
    words.extend(holeview.panel_lines(view, R, 12.0 * R, "8 min 32 s"))
    words.extend(label.text for label in marks(view).labels)
    return info, words


class ListTests(unittest.TestCase):
    def test_every_view_has_a_drawing_a_title_and_its_sources(self):
        self.assertEqual(blackhole.VIEWS[0], "all")
        self.assertEqual(len(SINGLE), 9)
        self.assertEqual(set(holeview.BUILDERS), set(blackhole.VIEWS))
        self.assertEqual(set(holeview.TITLES), set(blackhole.VIEWS))
        self.assertEqual(set(holeview.SOURCES), set(SINGLE))
        self.assertEqual(set(holeview.FULL_SOURCES), set(SINGLE))
        self.assertEqual(len(set(holeview.TITLES.values())), len(blackhole.VIEWS))
        self.assertEqual(holeview.counter("all"), "all 9")
        self.assertEqual([holeview.counter(view) for view in SINGLE], [f"{k} of 9" for k in range(1, 10)])
        self.assertEqual([blackhole.view_number(view) for view in blackhole.VIEWS], list(range(10)))

    def test_the_short_source_in_the_box_names_what_the_full_source_names(self):
        for view, words in (("horizon", ["NASA Imagine the Universe"]), ("photon_sphere", ["APOD", "Nemiroff"]),
                            ("shadow", ["Nemiroff", "Am. J. Phys. 61, 619"]), ("clock", ["Nemiroff", "NASA Space Math"]),
                            ("shift", ["Nemiroff", "APOD"]), ("isco", ["Darwin", "SVS 14576"]),
                            ("tidal", ["NASA Space Math", "Black Holes"]), ("hawking", ["Hawking", "NIST"]),
                            ("bending", ["Cosmic Times"])):
            full = " ".join(holeview.FULL_SOURCES[view])
            self.assertTrue(holeview.SOURCES[view].startswith("Source: "), view)
            for word in words:
                self.assertIn(word, holeview.SOURCES[view], view)
                self.assertIn(word, full, view)
            self.assertIn("https://", full, view)
        for view in ("isco", "hawking"):
            self.assertIn("(paper)", holeview.SOURCES[view])
            self.assertIn("needs ZZ's approval", " ".join(holeview.FULL_SOURCES[view]))
        self.assertIn("earthfact.html", " ".join(holeview.FULL_SOURCES["hawking"]))
        self.assertIn("sunfact.html", " ".join(holeview.FULL_SOURCES["hawking"]))

    def test_every_word_on_screen_is_in_the_font(self):
        for view in blackhole.VIEWS:
            _, words = on_screen(view)
            for text in words:
                self.assertEqual([c for c in text if c not in hud.CHARSET], [], f"{view}: {text!r}")

    def test_describe_logs_the_views(self):
        with self.assertLogs("holeview", level="INFO") as logs:
            holeview.describe()
        self.assertIn("all 9 All nine together", logs.output[0])
        self.assertIn("9 of 9 Light bending", logs.output[0])


class PenTests(unittest.TestCase):
    def test_the_pens_frame_is_square_and_faces_the_hole(self):
        for yaw, pitch in ((0.6, 0.5), (2.5, -0.4), (0.0, 0.0), (1.0, 0.5 * math.pi)):
            drawer = pen(yaw=yaw, pitch=pitch)
            frame = np.array([drawer.side, drawer.up, drawer.ahead])
            np.testing.assert_allclose(frame @ frame.T, np.eye(3), atol=1e-9)
            self.assertAlmostEqual(drawer.distance / R, 12.0, places=9)
            np.testing.assert_allclose(drawer.cam + drawer.distance * drawer.ahead, CENTRE, atol=1e-6)
            self.assertAlmostEqual(float(drawer.toward @ holeview.UP), 0.0, places=9)
            self.assertAlmostEqual(float(np.linalg.norm(drawer.toward)), 1.0, places=9)
        self.assertGreater(float(pen().toward @ (camera() - CENTRE)), 0.0)
        self.assertGreater(float(pen().up @ holeview.UP), 0.0)

    def test_a_pixel_is_the_same_size_on_screen_at_any_depth(self):
        drawer = pen()
        self.assertAlmostEqual(drawer.km(1.0) * PX_PER_RADIAN / drawer.distance, 1.0, places=12)
        near = drawer.cam + 3.0 * R * drawer.ahead
        self.assertAlmostEqual(drawer.km(1.0, near) / drawer.km(1.0), 0.25, places=9)
        self.assertAlmostEqual(drawer.px_per_radius, PX_PER_RADIAN / 12.0, places=9)
        self.assertAlmostEqual(holeview.Pen(CENTRE, R, camera(), PX_PER_RADIAN, 2.0).km(1.0) / drawer.km(1.0), 2.0)

    def test_a_ribbon_is_a_line_of_the_asked_width_facing_the_camera(self):
        drawer = pen()
        points = holeview.circle(CENTRE, 3.0 * R, holeview.X, holeview.Z, 64)
        verts, cols = drawer.ribbon(points, (0.2, 0.4, 0.6, 0.8), 4.0, closed=True)
        self.assertEqual((verts.shape, cols.shape), ((6 * 64, 3), (6 * 64, 4)))
        np.testing.assert_allclose(cols, np.tile((0.2, 0.4, 0.6, 0.8), (len(cols), 1)))
        pairs = verts.reshape(-1, 6, 3)
        width_px = np.linalg.norm(pairs[:, 0] - pairs[:, 1], axis=1) * PX_PER_RADIAN / np.linalg.norm(
            0.5 * (pairs[:, 0] + pairs[:, 1]) - drawer.cam, axis=1)
        np.testing.assert_allclose(width_px, 4.0, rtol=1e-3)
        np.testing.assert_allclose(radius_of(0.5 * (pairs[:, 0] + pairs[:, 1])), 3.0 * R, rtol=1e-9)
        faded, colours = drawer.ribbon(points, (0.2, 0.4, 0.6, 0.8), 4.0, closed=True, fade=True)
        far = (faded - CENTRE) @ (drawer.cam - CENTRE) < 0.0
        self.assertTrue(far.any() and (~far).any())
        self.assertLess(np.abs(colours[far & (np.roll(far, 1)) & (np.roll(far, -1)), 3] - 0.8 * holeview.FAR_FADE).max(),
                        1e-9)
        self.assertEqual(len(drawer.ribbon(points[:1], (1.0, 1.0, 1.0, 1.0))[0]), 0)
        open_line, _ = drawer.ribbon(points[:5], (1.0, 1.0, 1.0, 1.0))
        self.assertEqual(len(open_line), 6 * 4)

    def test_heads_dots_and_discs_are_whole_triangles(self):
        drawer = pen()
        tip = drawer.left(2.0 * R)
        corners, colours = drawer.head(tip, drawer.side, (1.0, 0.0, 0.0, 1.0), 10.0, 8.0)
        self.assertEqual((corners.shape, colours.shape), ((3, 3), (3, 4)))
        np.testing.assert_allclose(corners[2], tip)
        self.assertAlmostEqual(float(np.linalg.norm(corners[0] - corners[1])) / drawer.km(8.0, tip), 1.0, places=9)
        self.assertAlmostEqual(float((tip - corners[0]) @ drawer.side) / drawer.km(10.0, tip), 1.0, places=9)
        dot, _ = drawer.dot(tip, 3.0, (1.0, 1.0, 1.0, 1.0))
        self.assertEqual(len(dot) % 3, 0)
        self.assertAlmostEqual(float(np.linalg.norm(dot - tip, axis=1).max()) / drawer.km(3.0, tip), 1.0, places=9)
        disc, _ = drawer.disc(1.03 * R, 3.0 * R, (1.0, 0.4, 0.2, 0.2))
        self.assertEqual(len(disc), RING)
        self.assertAlmostEqual(radius_of(disc).min() / R, 1.03, places=9)
        self.assertAlmostEqual(radius_of(disc).max() / R, 3.0, places=9)
        np.testing.assert_allclose(disc[:, 1], CENTRE[1], atol=1e-9)


class DrawingTests(unittest.TestCase):
    def test_each_view_is_made_of_whole_coloured_triangles_and_its_own_labels(self):
        sizes = {}
        for view in blackhole.VIEWS:
            built = marks(view)
            for verts, cols in (built.deep, built.flat):
                self.assertEqual((verts.ndim, cols.ndim), (2, 2), view)
                self.assertEqual((verts.shape[1], cols.shape[1], len(verts) % 3), (3, 4, 0), view)
                self.assertEqual(len(verts), len(cols), view)
                self.assertTrue(np.isfinite(verts).all() and np.isfinite(cols).all(), view)
                if len(cols):
                    self.assertTrue(0.0 <= cols.min() and cols.max() <= 1.0, view)
            self.assertEqual([label.text for label in built.labels], LABELS.get(view, []), view)
            for label in built.labels:
                self.assertIn(label.align, ("left", "right", "above", "below", "centre"), view)
                self.assertEqual(len(label.colour), 4, view)
                self.assertTrue(np.isfinite(label.point).all(), view)
            sizes[view] = (len(built.deep[0]), len(built.flat[0]), len(built.labels))
            self.assertGreater(sizes[view][0] + sizes[view][1], 0, view)
        self.assertEqual(len(set(sizes.values())), len(blackhole.VIEWS), sizes)

    def test_the_grey_outline_is_the_horizon_as_the_camera_sees_it(self):
        drawer = pen()
        verts, cols = drawer.outline()
        self.assertEqual(len(verts), RING)
        self.assertAlmostEqual(drawer.horizon_angle, math.asin(1.0 / 12.0))
        tolerance = 0.5 * holeview.THIN_PX / PX_PER_RADIAN * 1.01
        self.assertLess(np.abs(angle_from_axis(drawer, verts) - drawer.horizon_angle).max(), tolerance)
        for view in ("horizon", "photon_sphere", "clock", "shift", "isco", "tidal", "hawking", "bending"):
            np.testing.assert_allclose(marks(view).flat[0][:RING], verts, err_msg=view)
        np.testing.assert_allclose(cols[0], holeview.OUTLINE)

    def test_the_horizon_view_measures_the_radius(self):
        built = marks("horizon")
        drawer = pen()
        ruler = built.flat[0][RING:RING + 6]
        ends = sorted(radius_of(ruler))
        self.assertLess(ends[0], drawer.km(1.0))
        self.assertAlmostEqual(ends[-1] / R, 1.0, delta=drawer.km(1.0) / R)
        self.assertEqual(len(built.deep[0]), 0)
        self.assertLess(abs(angle_from_axis(drawer, [built.labels[0].point])[0] - drawer.horizon_angle), 1e-12)

    def test_the_photon_sphere_is_a_wire_sphere_one_and_a_half_radii_out(self):
        built = marks("photon_sphere")
        drawer = pen()
        rings = built.deep[0][:5 * RING]
        self.assertLess(np.abs(radius_of(rings) - 1.5 * R).max(), drawer.km(holeview.LINE_PX))
        self.assertEqual(len(built.deep[0]), 5 * RING + 3 * len(holeview.CIRCLING_DEG))
        heads = built.deep[0][5 * RING:].reshape(-1, 3, 3)
        for head in heads:
            self.assertAlmostEqual(float(radius_of([head[2]])[0]) / R, 1.5, places=9)
            self.assertGreater(float((head[2] - CENTRE) @ drawer.toward), 0.0)
        flow = [np.cross(holeview.UP, head[2] - CENTRE) @ (head[2] - 0.5 * (head[0] + head[1])) for head in heads]
        self.assertTrue(all(value > 0.0 for value in flow))
        self.assertAlmostEqual(float(radius_of([built.labels[0].point])[0]) / R, 1.5, places=9)
        faint = built.deep[1][:RING, 3]
        self.assertEqual(sorted(set(np.round(faint, 6))), sorted({round(0.95 * holeview.FAR_FADE, 6), 0.95}))

    def test_the_shadow_view_grows_the_black_disc_to_nemiroffs_angle(self):
        drawer = pen()
        delta = blackhole.shadow_angle(R, 12.0 * R)
        self.assertAlmostEqual(math.degrees(2.0 * delta), 23.9, places=1)
        for view in blackhole.VIEWS:
            wanted = 12.0 * R * math.sin(delta) if view in ("all", "shadow") else R
            self.assertAlmostEqual(holeview.sphere_radius(view, R, 12.0 * R), wanted, places=9, msg=view)
        self.assertAlmostEqual(holeview.sphere_radius("shadow", R, 12.0 * R) / R, 2.487, places=3)
        self.assertTrue(math.isfinite(holeview.sphere_radius("shadow", R, 1.2 * R)))
        self.assertAlmostEqual(holeview.sphere_radius("shadow", R, 1.2 * R) / R, 1.2, places=5)
        self.assertEqual(holeview.sphere_radius("shadow", R, 0.5 * R), R)
        built = marks("shadow")
        ring = built.flat[0][RING:]
        self.assertEqual(len(ring), RING)
        self.assertLess(np.abs(angle_from_axis(drawer, ring) - delta).max(), 0.5 * 1.4 * holeview.LINE_PX / PX_PER_RADIAN * 1.01)
        self.assertLess(abs(angle_from_axis(drawer, [built.labels[0].point])[0] - delta), 1e-12)
        self.assertLess(abs(angle_from_axis(drawer, [built.labels[1].point])[0] - drawer.horizon_angle), 1e-12)

    def test_the_clock_rings_sit_where_a_still_clock_runs_at_each_rate(self):
        built = marks("clock")
        drawer = pen()
        self.assertEqual(len(built.deep[0]), len(blackhole.CLOCK_RATES) * RING)
        for k, rate in enumerate(blackhole.CLOCK_RATES):
            ring = built.deep[0][k * RING:(k + 1) * RING]
            radius = R / (1.0 - rate * rate)
            self.assertAlmostEqual(blackhole.clock_rate(R, radius), rate, places=12)
            self.assertLess(np.abs(radius_of(ring) - radius).max(), 2.0 * drawer.km(holeview.LINE_PX))
            self.assertLess(np.abs(ring[:, 1] - CENTRE[1]).max(), 2.0 * drawer.km(holeview.LINE_PX))
            label = built.labels[k]
            self.assertAlmostEqual(float(radius_of([label.point])[0]), radius, places=6)
            self.assertAlmostEqual(float((label.point - CENTRE) @ drawer.toward), radius, places=6)
            self.assertEqual(label.align, "centre")
        self.assertEqual([round(R / (1.0 - k * k) / R, 3) for k in blackhole.CLOCK_RATES], [1.333, 1.961, 2.778, 5.263])
        slow, fast = built.deep[1][0], built.deep[1][-1]
        self.assertGreater(fast[1], slow[1])

    def test_the_wave_is_drawn_with_the_wavelength_the_formula_gives(self):
        drawer = pen()
        points, along, across = holeview.wave(drawer, holeview.LEAVING_DEG, holeview.LEAVING_END_RADII)
        self.assertAlmostEqual(float(along @ across), 0.0, places=12)
        r = (points - CENTRE) @ along
        swing = (points - CENTRE) @ across
        self.assertAlmostEqual(r[0] / R, holeview.WAVE_START_RADII, places=9)
        self.assertAlmostEqual(r[-1] / R, holeview.LEAVING_END_RADII, places=9)
        self.assertLess(max(abs(swing[0]), abs(swing[-1])), 1e-6)
        self.assertAlmostEqual(np.abs(swing).max() / R, holeview.WAVE_AMPLITUDE_RADII, delta=0.01)
        rising = np.nonzero((swing[:-1] < 0.0) & (swing[1:] >= 0.0))[0]
        crossings = r[rising] - swing[rising] * (r[rising + 1] - r[rising]) / (swing[rising + 1] - swing[rising])
        taper = holeview.WAVE_TAPER_RADII * R
        crossings = crossings[(crossings > r[0] + taper) & (crossings < r[-1] - taper)]
        self.assertEqual(len(crossings), 6)
        spacing = np.diff(crossings)
        self.assertTrue((np.diff(spacing) > 0.0).all())
        for start, gap in zip(crossings[:-1], spacing):
            middle = start + 0.5 * gap
            expected = holeview.WAVE_LENGTH_RADII * R * blackhole.wavelength_factor(R, middle)
            self.assertAlmostEqual(gap / expected, 1.0, delta=0.03)

    def test_the_two_waves_leave_to_the_left_and_arrive_from_below(self):
        built = marks("shift")
        drawer = pen()
        out, out_along, _ = holeview.wave(drawer, holeview.LEAVING_DEG, holeview.LEAVING_END_RADII)
        back, back_along, back_across = holeview.wave(drawer, holeview.ARRIVING_DEG, holeview.ARRIVING_END_RADII)
        np.testing.assert_allclose(out_along, -drawer.side, atol=1e-12)
        np.testing.assert_allclose(back_along, -drawer.up, atol=1e-12)
        np.testing.assert_allclose(back_across, -drawer.side, atol=1e-12)
        self.assertEqual(len(built.flat[0]), RING + 2 * (6 * (holeview.WAVE_SAMPLES - 1) + 3))
        heads = built.flat[0][RING:].reshape(-1, 3)
        leaving_head = heads[6 * (holeview.WAVE_SAMPLES - 1):6 * (holeview.WAVE_SAMPLES - 1) + 3]
        arriving_head = heads[-3:]
        self.assertGreater(float((leaving_head[2] - 0.5 * (leaving_head[0] + leaving_head[1])) @ out_along), 0.0)
        self.assertGreater(float(radius_of([leaving_head[2]])[0]), float(radius_of([out[-1]])[0]))
        self.assertLess(float((arriving_head[2] - 0.5 * (arriving_head[0] + arriving_head[1])) @ back_along), 0.0)
        self.assertAlmostEqual(float(radius_of([arriving_head[2]])[0]) / R, holeview.WAVE_START_RADII, places=9)
        self.assertGreater(holeview.WAVE_START_RADII, 1.0)
        ticks = [label for label in built.labels if label.text.startswith("×")]
        for label, radii in zip(ticks, blackhole.WAVE_TICK_RADII):
            self.assertEqual(label.text, f"×{math.sqrt(1.0 - 1.0 / radii):.2f}")
            self.assertAlmostEqual(float((label.point - CENTRE) @ out_along) / R, radii, places=9)
        np.testing.assert_allclose(built.flat[1][RING], holeview.LEAVING)
        np.testing.assert_allclose(built.flat[1][-1], holeview.ARRIVING)

    def test_the_innermost_stable_orbit_is_a_ring_three_radii_out_with_the_inside_shaded(self):
        built = marks("isco")
        drawer = pen()
        fill, ring = built.deep[0][:RING], built.deep[0][RING:]
        self.assertEqual(len(ring), RING)
        self.assertAlmostEqual(radius_of(fill).min() / R, holeview.ISCO_FILL_START_RADII, places=9)
        self.assertAlmostEqual(radius_of(fill).max() / R, 3.0, places=9)
        self.assertLess(np.abs(radius_of(ring) - 3.0 * R).max(), 2.0 * drawer.km(holeview.LINE_PX))
        np.testing.assert_allclose(built.deep[1][0], holeview.ISCO_FILL)
        self.assertLess(holeview.ISCO_FILL[3], 0.3)
        self.assertAlmostEqual(float(radius_of([built.labels[0].point])[0]) / R, 3.0, places=9)
        self.assertAlmostEqual(float(radius_of([built.labels[1].point])[0]) / R, 2.0, places=9)

    def test_the_tidal_arrows_are_to_scale_with_each_other(self):
        radii, pulls, lengths = holeview.tidal_lengths(R)
        np.testing.assert_allclose(radii / R, blackhole.TIDAL_RADII)
        np.testing.assert_allclose(pulls, [blackhole.tidal_m_s2(R, r) for r in radii])
        np.testing.assert_allclose(lengths / lengths[0], (radii[0] / radii) ** 3, rtol=1e-12)
        self.assertAlmostEqual(lengths.max() / R, holeview.TIDAL_LONGEST_RADII, places=12)
        np.testing.assert_allclose(pulls / pulls[0], lengths / lengths[0], rtol=1e-12)
        self.assertGreater(radii[0] - 0.5 * lengths[0], R)
        built = marks("tidal")
        drawer = pen()
        for k, label in enumerate(built.labels):
            along = drawer.flat_dir(holeview.TIDAL_FAN_START_DEG + holeview.TIDAL_FAN_STEP_DEG * k)
            reach = radii[k] + 0.5 * lengths[k] + drawer.km(4.0)
            np.testing.assert_allclose(label.point, CENTRE + along * reach, atol=1e-9)
            self.assertEqual(label.text, f"{blackhole.TIDAL_RADII[k]:g} R: {hud.sci(pulls[k], 2)} m/s²")
        self.assertEqual(len(built.deep[0]), 0)
        middles = [CENTRE + drawer.flat_dir(holeview.TIDAL_FAN_START_DEG + holeview.TIDAL_FAN_STEP_DEG * k) * radii[k]
                   for k in range(len(radii))]
        for middle in middles:
            self.assertLess(np.linalg.norm(built.flat[0] - middle, axis=1).min(), 1e-9)

    def test_the_hawking_view_draws_rays_all_round_and_says_they_are_a_diagram(self):
        built = marks("hawking")
        drawer = pen()
        ray = 6 * (holeview.HAWKING_RAY_SAMPLES - 1) + 3
        self.assertEqual(len(built.flat[0]), RING + holeview.HAWKING_RAYS * ray)
        rays = built.flat[0][RING:]
        self.assertGreater(radius_of(rays).min() / R, 1.1)
        self.assertLess(radius_of(rays).max() / R, 2.0)
        points, along = holeview.hawking_ray(drawer, 15.0)
        r = (points - CENTRE) @ along
        self.assertAlmostEqual(r[0] / R, holeview.HAWKING_RAY_START_RADII, places=9)
        self.assertAlmostEqual(r[-1] / R, holeview.HAWKING_RAY_END_RADII, places=9)
        self.assertTrue((np.diff(r) > 0.0).all())
        info, _ = on_screen("hawking")
        self.assertIn(("text", "Rays: a diagram, not what you would see."), info["lines"])
        self.assertGreater(float((built.labels[0].point - CENTRE) @ -drawer.up) / R, holeview.HAWKING_RAY_END_RADII)

    def test_only_the_bending_views_bend_the_sky(self):
        distance = 12.0 * R
        einstein = blackhole.einstein_angle(R, distance)
        self.assertAlmostEqual(math.degrees(2.0 * einstein), 46.8, places=1)
        for view in blackhole.VIEWS:
            bent = holeview.lens(view, R, distance)
            if view == "all":
                self.assertEqual(bent, (einstein, blackhole.shadow_angle(R, distance)))
            elif view == "bending":
                self.assertEqual(bent[0], einstein)
                self.assertAlmostEqual(bent[1], math.asin(1.0 / 12.0), places=12)
            else:
                self.assertIsNone(bent, view)
        self.assertIsNone(holeview.lens("bending", R, 0.9 * R))
        built = marks("bending")
        drawer = pen()
        ring = built.flat[0][RING:]
        self.assertLess(np.abs(angle_from_axis(drawer, ring) - einstein).max(), 0.5 * holeview.LINE_PX / PX_PER_RADIAN * 1.01)
        np.testing.assert_allclose(built.flat[1][RING], holeview.EINSTEIN)

    def test_all_nine_together_draws_the_four_rings_and_no_labels(self):
        built = marks("all")
        drawer = pen()
        self.assertEqual((len(built.deep[0]), len(built.flat[0]), built.labels), (0, 4 * RING, []))
        photon, isco, einstein, shadow = (built.flat[0][k * RING:(k + 1) * RING] for k in range(4))
        self.assertLess(np.abs(radius_of(photon) - 1.5 * R).max(), 2.0 * drawer.km(holeview.LINE_PX))
        self.assertLess(np.abs(radius_of(isco) - 3.0 * R).max(), 2.0 * drawer.km(holeview.LINE_PX))
        self.assertLess(np.abs(angle_from_axis(drawer, einstein) - blackhole.einstein_angle(R, 12.0 * R)).max(), 2e-3)
        self.assertLess(np.abs(angle_from_axis(drawer, shadow) - blackhole.shadow_angle(R, 12.0 * R)).max(), 2e-3)
        for k, colour in enumerate((holeview.PHOTON_SPHERE, holeview.ISCO, holeview.EINSTEIN, holeview.SHADOW_EDGE)):
            np.testing.assert_allclose(built.flat[1][k * RING], colour)

    def test_nothing_is_drawn_from_inside_and_labels_wait_until_the_hole_is_big_enough(self):
        for where in (CENTRE, CENTRE + np.array([0.5 * R, 0.0, 0.0]), CENTRE + np.array([0.999 * R, 0.0, 0.0])):
            for view in blackhole.VIEWS:
                built = holeview.marks(view, CENTRE, R, where, PX_PER_RADIAN)
                self.assertEqual((len(built.deep[0]), len(built.flat[0]), built.labels), (0, 0, []), view)
        far = PX_PER_RADIAN / (holeview.MIN_LABEL_PX - 1.0)
        near = PX_PER_RADIAN / (holeview.MIN_LABEL_PX + 1.0)
        for view in SINGLE:
            self.assertEqual(marks(view, far).labels, [], view)
            self.assertGreater(len(marks(view, far).flat[0]), 0, view)
            self.assertEqual(len(marks(view, near).labels), len(LABELS[view]), view)
        close = marks("clock", 1.6)
        self.assertTrue(np.isfinite(close.deep[0]).all())


class TextTests(unittest.TestCase):
    def test_the_panel_lists_every_formula_or_only_the_one_on_show(self):
        here = 12.0 * R
        everything = holeview.panel_lines("all", R, here, "8 min 32 s")
        self.assertEqual(everything, ["the black hole (no spin):",
                                      "  event horizon   2.953 km",
                                      "  photon sphere   4.430 km",
                                      "  shadow (far)    7.673 km",
                                      "  stable orbits   beyond 8.860 km",
                                      "  Hawking temp.   6.17×10⁻⁸ K",
                                      "  from here, 35.4 km away:",
                                      "  shadow          23.9° across",
                                      "  Einstein ring   46.8° across",
                                      "  clock rate      0.9574",
                                      "  behind by       8 min 32 s",
                                      "  redshift z      0.0445",
                                      "  2 m stretch     1.2×10⁷ m/s²"])
        shown = set()
        for view in SINGLE:
            lines = holeview.panel_lines(view, R, here, "8 min 32 s")
            self.assertEqual(lines[0], "the black hole (no spin):", view)
            self.assertGreaterEqual(len(lines), 2, view)
            for line in lines[1:]:
                self.assertIn(line, everything, view)
            self.assertLess(len(lines), len(everything), view)
            shown.update(lines)
        self.assertEqual(shown, set(everything))
        self.assertLessEqual(max(len(line) for line in everything), 38)
        self.assertEqual(holeview.panel_lines("clock", R, here, "8 min 32 s")[1:],
                         ["  from here, 35.4 km away:", "  clock rate      0.9574", "  behind by       8 min 32 s"])
        self.assertEqual(holeview.panel_lines("horizon", R, here, "0 s")[1:], ["  event horizon   2.953 km"])

    def test_each_caption_gives_the_formula_its_number_and_its_source(self):
        expected = {
            "horizon": ["R = 2GM/c² = 2.953 km"],
            "photon_sphere": ["r = 1.5 R = 3GM/c² = 4.430 km"],
            "shadow": ["b = 3 sqrt(3)/2 × R = 2.598 R = 7.673 km", "sin(half-width) = b sqrt(1 - R/D)/D",
                       "From 35.4 km: 23.9° across; horizon 9.6°"],
            "clock": ["rate = sqrt(1 - R/r); at 35.4 km: 0.9574", "far-away clock  2025-01-01 07:07:28 TDB",
                      "your clock      2025-01-01 06:58:55", "Rings: clock rate 0.5, 0.7, 0.8 and 0.9."],
            "shift": ["wavelength = far-away one × sqrt(1 - R/r)", "leaving ×1.0445 (red)",
                      "arriving ×0.9574 (blue)"],
            "isco": ["r = 3 R = 6GM/c² = 8.860 km"],
            "tidal": ["a = 2GMd/r³ for a body d = 2 m long", "Here: 1.2×10⁷ m/s² = 1.2×10⁶ × Earth's gravity",
                      "the same body at 2 to 4 R, to scale."],
            "hawking": ["T = hbar c³ / (8 pi G M k) = 6.17×10⁻⁸ K"],
            "bending": ["bend = 4GM/(c² r) = 2R/r (r: closest pass)", "Einstein ring: 2 sqrt(2R/D) = 46.8° across"],
        }
        for view in blackhole.VIEWS:
            info, _ = on_screen(view)
            self.assertEqual(set(info), {"view", "counter", "title", "lines", "scale"}, view)
            self.assertEqual((info["view"], info["title"], info["counter"]),
                             (view, holeview.TITLES[view], holeview.counter(view)))
            kinds = [kind for kind, _ in info["lines"]]
            self.assertTrue(set(kinds) <= {"formula", "text", "source", "items"}, view)
            text = "\n".join(payload for kind, payload in info["lines"] if kind != "items")
            for wanted in expected.get(view, []):
                self.assertIn(wanted, text, view)
            if view == "all":
                self.assertEqual(kinds[0], "items")
                self.assertNotIn("source", kinds)
                self.assertEqual([colour for _, colour in info["lines"][0][1]],
                                 [holeview.SHADOW_EDGE, holeview.PHOTON_SPHERE, holeview.ISCO, holeview.EINSTEIN])
                self.assertIn("Next formula (or B) shows one at a time.", text)
            else:
                self.assertEqual(kinds[0], "formula", view)
                self.assertEqual(info["lines"][-1], ("source", holeview.SOURCES[view]), view)
                self.assertEqual(kinds.count("source"), 1, view)
            self.assertEqual(info["scale"] is not None, view == "hawking", view)

    def test_the_captions_stay_short_enough_for_the_default_window(self):
        for view in blackhole.VIEWS:
            info, _ = on_screen(view)
            rows = 1
            for kind, payload in info["lines"]:
                if kind == "items":
                    rows += 3
                else:
                    rows += len(textwrap.wrap(payload, BOX_CHARS))
                    if kind in ("formula", "source"):
                        self.assertLessEqual(len(payload), BOX_CHARS, f"{view}: {payload}")
            self.assertLessEqual(rows, 6, view)

    def test_the_temperature_scale_compares_the_hole_with_earth_and_the_sun(self):
        info, _ = on_screen("hawking")
        scale = info["scale"]
        self.assertEqual(scale["decades"], holeview.SCALE_DECADES)
        values = [value for value, _, _ in scale["marks"]]
        self.assertEqual(values, sorted(values))
        self.assertAlmostEqual(values[0] / 6.17e-8, 1.0, delta=0.002)
        self.assertEqual(values[1:], [blackhole.EARTH_AVERAGE_K, blackhole.SUN_SURFACE_K])
        low, high = scale["decades"]
        for value in values:
            self.assertTrue(low < math.log10(value) < high)
        self.assertEqual([label for _, label, _ in scale["marks"]],
                         ["this black hole: 6.17×10⁻⁸ K", "Earth, average: 288 K", "the Sun's surface: 5,772 K"])
        self.assertEqual(len({colour for _, _, colour in scale["marks"]}), 3)
        heavy = holeview.caption("hawking", 10.0 * R, 120.0 * R, "far", "own")
        self.assertAlmostEqual(heavy["scale"]["marks"][0][0] / values[0], 0.1, places=9)

    def test_the_captions_follow_the_camera_and_the_mass(self):
        near = holeview.caption("clock", R, 4.0 * R, "far", "own")
        self.assertIn(("formula", "rate = sqrt(1 - R/r); at 11.8 km: 0.8660"), near["lines"])
        self.assertIn(("formula", "far-away clock  far"), near["lines"])
        self.assertIn(("formula", "your clock      own"), near["lines"])
        shadow = holeview.caption("shadow", R, 4.0 * R, "far", "own")
        self.assertIn(("text", "From 11.8 km: 68.5° across; horizon 29.0°"), shadow["lines"])
        bending = holeview.caption("bending", R, 4.0 * R, "far", "own")
        self.assertIn(("formula", "Einstein ring: 2 sqrt(2R/D) = 81.0° across"), bending["lines"])
        shift = holeview.caption("shift", R, 4.0 * R, "far", "own")
        self.assertIn(("text", "From 11.8 km: leaving ×1.1547 (red), arriving ×0.8660 (blue)"), shift["lines"])
        heavy = holeview.caption("horizon", 10.0 * R, 120.0 * R, "far", "own")
        self.assertIn(("formula", "R = 2GM/c² = 29.533 km"), heavy["lines"])
        tidal = holeview.caption("tidal", R, 100.0, "far", "own")
        self.assertIn(("text", "Here: 530,850 m/s² = 54,168 × Earth's gravity"), tidal["lines"])


if __name__ == "__main__":
    unittest.main()
