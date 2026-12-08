import logging
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import glfw
import numpy as np

import sandbox
from dev.fake_physics import FakePhysics, load_demo
from dev.demo_member3 import look_at, perspective
from sandbox import AU_KM, G_SI, Sandbox

logging.disable(logging.CRITICAL)


def make():
    records, states, epoch = load_demo()
    physics = FakePhysics(records, states)
    events = []
    sb = Sandbox(physics, records, epoch, on_change=events.append)
    sb.time.speed_index = sandbox.speed_index("1 day")
    return sb, physics, events


class Recorder:
    def __init__(self, inner):
        self.inner = inner
        self.calls = []

    def __getattr__(self, name):
        target = getattr(self.inner, name)
        if not callable(target):
            return target

        def wrapped(*args):
            self.calls.append((name, args))
            return target(*args)

        return wrapped


class TimeTests(unittest.TestCase):
    def test_default_speed_is_one_day_per_second(self):
        records, states, epoch = load_demo()
        sb = Sandbox(FakePhysics(records, states), records, epoch)
        self.assertEqual(sb.time.rate, sandbox.DAY_S)
        self.assertEqual(sb.time.speed_text(), "1 day/s (×86,400)")

    def test_one_day_per_second(self):
        sb, _, _ = make()
        self.assertEqual(sb.time.rate, sandbox.DAY_S)
        self.assertAlmostEqual(sb.frame(0.05), 0.05 * sandbox.DAY_S)

    def test_pause_stops_time_and_physics(self):
        sb, physics, _ = make()
        before = physics.local_positions().copy()
        sb.on_key(glfw.KEY_SPACE, glfw.PRESS)
        self.assertEqual(sb.frame(0.05), 0.0)
        np.testing.assert_array_equal(before, physics.local_positions())
        self.assertIn("paused", sb.time.speed_text())

    def test_faster_slower_and_limits(self):
        sb, _, _ = make()
        for _ in range(len(sandbox.SPEEDS) + 5):
            sb.on_key(glfw.KEY_PERIOD, glfw.PRESS)
        self.assertEqual(sb.time.speed_index, len(sandbox.SPEEDS) - 1)
        for _ in range(len(sandbox.SPEEDS) + 5):
            sb.on_key(glfw.KEY_COMMA, glfw.PRESS)
        self.assertEqual(sb.time.speed_index, 0)

    def test_reverse_runs_backwards_and_retraces(self):
        sb, physics, _ = make()
        start = physics.local_positions().copy()
        for _ in range(30):
            sb.frame(1 / 60)
        self.assertFalse(sb.on_key(glfw.KEY_R, glfw.PRESS))
        self.assertGreater(sb.time.rate, 0)
        sb.time.reverse()
        self.assertLess(sb.time.rate, 0)
        for _ in range(30):
            sb.frame(1 / 60)
        self.assertAlmostEqual(sb.time.t, 0.0, delta=1e-6)
        earth = sb.index_of["Earth"]
        self.assertLess(np.linalg.norm(physics.local_positions()[earth] - start[earth]), 1.0)

    def test_long_frames_are_clamped(self):
        sb, _, _ = make()
        self.assertAlmostEqual(sb.frame(5.0), sandbox.MAX_REAL_DT * sandbox.DAY_S)

    def test_date_text(self):
        sb, _, _ = make()
        sb.frame(1 / 60)
        self.assertTrue(sb.time.date_text().startswith("2026-12-03 00:24"))
        self.assertTrue(sb.time.date_text().endswith("TDB"))


class SpeedListTests(unittest.TestCase):
    def test_steps_of_one_two_five_per_unit(self):
        labels = [label for _, label in sandbox.SPEEDS]
        self.assertEqual(labels[:6], ["1 s", "2 s", "5 s", "10 s", "30 s", "1 min"])
        self.assertEqual(labels[-4:], ["1 year", "2 years", "5 years", "10 years"])
        rates = [rate for rate, _ in sandbox.SPEEDS]
        self.assertTrue(all(a < b for a, b in zip(rates, rates[1:])))
        self.assertEqual(sandbox.SPEEDS[sandbox.speed_index("1 month")][0], sandbox.JULIAN_YEAR_S / 12.0)
        self.assertEqual(sandbox.SPEEDS[sandbox.speed_index("2 weeks")][0], 14 * sandbox.DAY_S)

    def test_speed_text_shows_unit_and_multiplier(self):
        sb, _, _ = make()
        sb.time.speed_index = sandbox.speed_index("2 days")
        self.assertEqual(sb.time.speed_text(), "2 days/s (×172,800)")
        sb.time.reverse()
        self.assertEqual(sb.time.rate_text(), "−2 days/s (×−172,800)")
        sb.on_key(glfw.KEY_SPACE, glfw.PRESS)
        self.assertEqual(sb.time.speed_text(), "paused, −2 days/s (×−172,800)")
        self.assertRaises(ValueError, sandbox.speed_index, "3 days")

    def test_ui_panels_hide_the_old_panel_and_date_line(self):
        sb, _, _ = make()
        sb.ui_panels = True
        self.assertEqual([block["anchor"] for block in sb.hud_blocks()], ["bl"])
        self.assertIsNone(sb.status_lines()[0])
        self.assertTrue(sb.time.date_text(seconds=True).endswith(":00 TDB"))


class SelectionTests(unittest.TestCase):
    def test_starts_on_root_and_cycles(self):
        sb, _, _ = make()
        self.assertEqual(sb.names[sb.selected], "Sun")
        sb.on_key(glfw.KEY_TAB, glfw.PRESS)
        self.assertEqual(sb.names[sb.selected], "Earth")
        sb.on_key(glfw.KEY_TAB, glfw.PRESS, glfw.MOD_SHIFT)
        sb.on_key(glfw.KEY_TAB, glfw.PRESS, glfw.MOD_SHIFT)
        self.assertEqual(sb.names[sb.selected], sb.names[-1])

    def test_parent_and_home(self):
        sb, _, _ = make()
        sb.select(sb.index_of["Io"])
        sb.on_key(glfw.KEY_BACKSPACE, glfw.PRESS)
        self.assertEqual(sb.names[sb.selected], "Jupiter")
        sb.on_key(glfw.KEY_HOME, glfw.PRESS)
        self.assertEqual(sb.names[sb.selected], "Sun")

    def test_system_shows_parent_children_and_siblings(self):
        sb, _, _ = make()
        names = {sb.names[j] for j in sb.system_indices(sb.index_of["Earth"])}
        self.assertEqual(names, {"Earth", "Moon", "Sun", "Jupiter", "Test particle"})
        names = {sb.names[j] for j in sb.system_indices(sb.index_of["Io"])}
        self.assertEqual(names, {"Io", "Jupiter"})

    def test_labels_show_only_the_largest_moons(self):
        records = [{"name": "Sun", "kind": "star", "parent": None, "gm": 1.3e11, "radius_eq": 7e5},
                   {"name": "Big", "kind": "planet", "parent": "Sun", "gm": 3.8e7, "radius_eq": 6e4}]
        states = [(np.zeros(3), np.zeros(3)), (np.array([1.4e9, 0.0, 0.0]), np.array([0.0, 0.0, -9.7]))]
        for k in range(30):
            records.append({"name": f"m{k}", "kind": "moon", "parent": "Big", "gm": None, "radius_eq": float(k + 1)})
            r = 2e5 + 1e4 * k
            states.append((np.array([r, 0.0, 0.0]), np.array([0.0, 0.0, -math.sqrt(3.8e7 / r)])))
        sb = Sandbox(FakePhysics(records, states), records, "2025-01-01T00:00:00")
        sb.select(sb.index_of["Big"])
        labelled = [sb.names[j] for j in sb.system_indices(labels=True)]
        self.assertEqual(len([n for n in labelled if n.startswith("m")]), sandbox.MAX_CHILD_LABELS)
        self.assertIn("m29", labelled)
        self.assertNotIn("m0", labelled)
        self.assertEqual(len(sb.system_indices()), 32)

    def test_click_picks_nearest_dot(self):
        sb, _, _ = make()
        earth = sb.index_of["Earth"]
        eye = sb.world[earth] + np.array([0.0, 2e6, 3e6])
        view = look_at(eye, sb.world[earth], np.array([0.0, 1.0, 0.0]))
        proj = perspective(45.0, 1.6, 1000.0, 1e10)
        sb.view, sb.proj, sb.fb_size, sb.win_size = view, proj, (1280, 800), (640, 400)
        sb.on_mouse_button(glfw.MOUSE_BUTTON_LEFT, glfw.PRESS, 0, (320.0, 200.0))
        self.assertTrue(sb.on_mouse_button(glfw.MOUSE_BUTTON_LEFT, glfw.RELEASE, 0, (321.0, 200.0)))
        self.assertEqual(sb.names[sb.selected], "Earth")

    def test_drag_does_not_pick(self):
        sb, _, _ = make()
        sb.view = look_at(np.array([0.0, 1e8, 1e8]), np.zeros(3), np.array([0.0, 1.0, 0.0]))
        sb.proj = perspective(45.0, 1.0, 1000.0, 1e10)
        sb.on_mouse_button(glfw.MOUSE_BUTTON_LEFT, glfw.PRESS, 0, (100.0, 100.0))
        self.assertFalse(sb.on_mouse_button(glfw.MOUSE_BUTTON_LEFT, glfw.RELEASE, 0, (180.0, 100.0)))

    def test_pick_prefers_planet_over_moon_when_overlapping(self):
        xy = np.array([[100.0, 100.0], [101.0, 100.0]])
        front = np.array([True, True])
        self.assertEqual(sandbox.pick_index((101.0, 100.0), xy, front, ["planet", "moon"]), 0)
        self.assertIsNone(sandbox.pick_index((300.0, 300.0), xy, front, ["planet", "moon"]))

    def test_points_behind_camera_are_not_picked(self):
        view = look_at(np.zeros(3), np.array([0.0, 0.0, -1.0]), np.array([0.0, 1.0, 0.0]))
        proj = perspective(45.0, 1.0, 1.0, 1e6)
        xy, front = sandbox.project(np.array([[0.0, 0.0, -10.0], [0.0, 0.0, 10.0]]), sandbox.relative_vp(view, proj), 100, 100)
        self.assertTrue(front[0])
        self.assertFalse(front[1])
        np.testing.assert_allclose(xy[0], [50.0, 50.0])



class DrawnFilterTests(unittest.TestCase):
    def view_on_earth(self, distance):
        sb, _, _ = make()
        earth = sb.index_of["Earth"]
        eye = sb.world[earth] + np.array([0.0, 0.6, 0.8]) * distance
        sb.view = look_at(eye, sb.world[earth], np.array([0.0, 1.0, 0.0]))
        sb.proj = perspective(45.0, 1.6, 1000.0, 1e10)
        sb.fb_size, sb.win_size = (1280, 800), (640, 400)
        sb.select(earth)
        cam = sandbox.camera_from_view(sb.view)
        return sb, earth, cam, sandbox.relative_vp(sb.view, sb.proj)

    def texts(self, sb, cam, vp):
        return [text for _, _, text, _ in sb.labels(cam, vp)]

    def test_labels_and_clicks_skip_bodies_that_are_not_drawn(self):
        sb, earth, cam, vp = self.view_on_earth(3.6e6)
        self.assertIn("\u25b8 Earth", self.texts(sb, cam, vp))
        sb.drawn = np.ones(len(sb.names), dtype=bool)
        sb.drawn[earth] = False
        self.assertNotIn("\u25b8 Earth", self.texts(sb, cam, vp))
        sb.select(sb.index_of["Sun"])
        sb.on_mouse_button(glfw.MOUSE_BUTTON_LEFT, glfw.PRESS, 0, (320.0, 200.0))
        self.assertFalse(sb.on_mouse_button(glfw.MOUSE_BUTTON_LEFT, glfw.RELEASE, 0, (321.0, 200.0)))
        self.assertEqual(sb.names[sb.selected], "Sun")
        sb.drawn = [True]
        sb.on_mouse_button(glfw.MOUSE_BUTTON_LEFT, glfw.PRESS, 0, (320.0, 200.0))
        self.assertTrue(sb.on_mouse_button(glfw.MOUSE_BUTTON_LEFT, glfw.RELEASE, 0, (321.0, 200.0)))
        self.assertEqual(sb.names[sb.selected], "Earth")

    def test_every_label_has_the_same_colour_and_is_see_through(self):
        sb, earth, cam, vp = self.view_on_earth(3.6e6)
        labels = sb.labels(cam, vp)
        self.assertGreater(len(labels), 1)
        for _, _, text, colour in labels:
            self.assertEqual(tuple(colour[:3]), sandbox.LABEL_COLOUR)
            wanted = sandbox.LABEL_SELECTED_ALPHA if text.startswith("\u25b8 ") else sandbox.LABEL_ALPHA
            self.assertEqual(colour[3], wanted)
        self.assertLess(sandbox.LABEL_ALPHA, sandbox.LABEL_SELECTED_ALPHA)
        self.assertLess(sandbox.LABEL_SELECTED_ALPHA, 1.0)

    def test_overlapping_labels_keep_the_selected_body(self):
        sb, earth, cam, vp = self.view_on_earth(3.6e6)
        near = self.texts(sb, cam, vp)
        self.assertIn("Moon", near)
        sb, earth, cam, vp = self.view_on_earth(3.6e9)
        far = self.texts(sb, cam, vp)
        self.assertIn("\u25b8 Earth", far)
        self.assertNotIn("Moon", far)

    def test_planets_outside_the_selected_system_are_labelled(self):
        sb, _, _ = make()
        jupiter = sb.index_of["Jupiter"]
        eye = sb.world[jupiter] + np.array([0.0, 0.6, 0.8]) * 3.0e7
        sb.view = look_at(eye, sb.world[jupiter], np.array([0.0, 1.0, 0.0]))
        sb.proj = perspective(45.0, 1.6, 1000.0, 1e10)
        sb.fb_size, sb.win_size = (1280, 800), (640, 400)
        sb.select(sb.index_of["Moon"])
        self.assertNotIn(jupiter, sb.system_indices(labels=True))
        cam = sandbox.camera_from_view(sb.view)
        self.assertIn("Jupiter", self.texts(sb, cam, sandbox.relative_vp(sb.view, sb.proj)))

class MassTests(unittest.TestCase):
    def test_multiply_and_divide_through_physics(self):
        sb, physics, events = make()
        rec = Recorder(physics)
        sb.physics = rec
        j = sb.index_of["Jupiter"]
        sb.select(j)
        published = sb.current_gm(j)
        sb.on_key(glfw.KEY_M, glfw.PRESS)
        self.assertEqual(rec.calls[-1], ("set_gm", (j, published * 10.0)))
        self.assertAlmostEqual(physics.gm[j], published * 10.0)
        self.assertIn("10 × published", sb.info_lines()[2])
        sb.on_key(glfw.KEY_M, glfw.PRESS, glfw.MOD_SHIFT)
        self.assertAlmostEqual(physics.gm[j], published)
        self.assertNotIn("Jupiter", sb.gm_override)
        self.assertEqual(events[-1]["type"], "gm")

    def test_massless_body_cannot_be_scaled(self):
        sb, physics, _ = make()
        sb.select(sb.index_of["Test particle"])
        self.assertFalse(sb.scale_mass(10.0))
        self.assertIn("massless", sb.message)

    def test_heavier_jupiter_changes_io_orbit(self):
        sb1, p1, _ = make()
        sb2, p2, _ = make()
        sb2.select(sb2.index_of["Jupiter"])
        sb2.scale_mass(10.0)
        for _ in range(20):
            sb1.frame(1 / 60)
            sb2.frame(1 / 60)
        io = sb1.index_of["Io"]
        self.assertGreater(np.linalg.norm(p1.local_positions()[io] - p2.local_positions()[io]), 1e4)


class AddDeleteTests(unittest.TestCase):
    def test_delete_moves_children_to_parent(self):
        sb, physics, events = make()
        sb.select(sb.index_of["Earth"])
        self.assertTrue(sb.delete_selected())
        self.assertNotIn("Earth", sb.names)
        self.assertEqual(sb.parent_names[sb.index_of["Moon"]], "Sun")
        self.assertEqual(sb.names[sb.selected], "Sun")
        self.assertEqual(physics.names, sb.names)
        self.assertEqual(len(sb.local), len(sb.records))
        self.assertEqual(events[-1]["children"], ["Moon"])
        self.assertNotIn("Earth", sb.trails.trails)

    def test_root_cannot_be_deleted(self):
        sb, _, _ = make()
        self.assertFalse(sb.delete_selected())
        self.assertIn("Sun", sb.names)

    def test_add_jupiter_mass_planet_on_circular_prograde_orbit(self):
        sb, physics, events = make()
        self.assertTrue(sb.add_preset("jupiter"))
        i = sb.index_of["Jupiter-mass planet"]
        self.assertEqual(sb.selected, i)
        rec = sb.records[i]
        self.assertEqual(rec["gm"], sb.records[sb.index_of["Jupiter"]]["gm"])
        pos, vel = events[-1]["state"]
        r = np.linalg.norm(pos)
        self.assertAlmostEqual(r, 3.0 * AU_KM)
        gm = sb.current_gm(sb.root_index()) + rec["gm"]
        self.assertAlmostEqual(np.linalg.norm(vel), math.sqrt(gm / r))
        h_world = np.cross(pos, vel)
        self.assertGreater(h_world[1], 0.0)

    def test_add_star_twice_gets_unique_names(self):
        sb, _, _ = make()
        sb.add_preset("star")
        sb.add_preset("star")
        self.assertIn("Visitor star", sb.names)
        self.assertIn("Visitor star 2", sb.names)
        star = sb.records[sb.index_of["Visitor star"]]
        self.assertEqual(star["gm"], sb.records[sb.root_index()]["gm"])

    def test_repeated_presets_never_overlap(self):
        sb, physics, events = make()
        for _ in range(3):
            sb.add_preset("jupiter")
            sb.add_preset("star")
        starts = [e["state"][0] for e in events if e["type"] == "added"]
        for a in range(len(starts)):
            for b in range(a + 1, len(starts)):
                self.assertGreater(np.linalg.norm(starts[a] - starts[b]), sandbox.PRESET_CLEARANCE_KM)
        for _ in range(10):
            sb.frame(1 / 60)
        self.assertTrue(np.all(np.isfinite(physics.local_positions())))
        r = [np.linalg.norm(e["state"][0]) for e in events if e["name"].startswith("Jupiter-mass")]
        np.testing.assert_allclose(r, 3.0 * AU_KM)

    def test_presets_copy_the_record_as_loaded(self):
        sb, _, _ = make()
        sb.change_body(sb.index_of["Sun"], "test", kind="black hole", radius_eq=3.0, radius_polar=3.0)
        self.assertTrue(sb.add_preset("star"))
        star = sb.records[sb.index_of["Visitor star"]]
        self.assertEqual(sandbox.field(star, "kind"), "star")
        self.assertEqual(sandbox.number(star, "radius_eq"), sandbox.number(sb.loaded["Sun"], "radius_eq"))

    def test_remove_index_keeps_the_selection_and_reports_it(self):
        sb, _, events = make()
        sb.select(sb.index_of["Jupiter"], "test")
        moon = next(i for i, p in enumerate(sb.parent_names) if p == "Jupiter")
        name = sb.names[moon]
        self.assertTrue(sb.remove_index(moon, "test"))
        self.assertNotIn(name, sb.index_of)
        self.assertEqual(sb.names[sb.selected], "Jupiter")
        self.assertEqual((events[-1]["type"], events[-1]["name"]), ("removed", name))
        self.assertFalse(sb.remove_index(sb.root_index(), "test"))
        self.assertIn("Sun", sb.names)

    def test_set_body_gm_and_change_body_report_their_changes(self):
        sb, _, events = make()
        j = sb.index_of["Jupiter"]
        gm = sb.current_gm(j)
        sb.set_body_gm(j, 2.0 * gm)
        self.assertAlmostEqual(sb.current_gm(j), 2.0 * gm)
        self.assertEqual((events[-1]["type"], events[-1]["gm"]), ("gm", 2.0 * gm))
        sb.set_body_gm(j, gm)
        self.assertNotIn("Jupiter", sb.gm_override)
        sb.change_body(j, "test", kind="star")
        self.assertEqual(sb.kinds[sb.index_of["Jupiter"]], "star")
        self.assertEqual((events[-1]["type"], events[-1]["name"]), ("changed", "Jupiter"))

    def test_ecliptic_to_world_axes(self):
        np.testing.assert_array_equal(sandbox.ecliptic_to_world([1.0, 2.0, 3.0]), [1.0, 3.0, -2.0])
        x, y, z = (sandbox.ecliptic_to_world(v) for v in np.identity(3))
        np.testing.assert_allclose(np.cross(x, y), z)


class GravityTests(unittest.TestCase):
    def test_force_is_mass_times_acceleration(self):
        sb, _, _ = make()
        earth = sb.index_of["Earth"]
        pulls = sb.gravity(earth)
        self.assertEqual(pulls[0].name, "Sun")
        mass = sb.current_gm(earth) * 1e9 / G_SI
        self.assertAlmostEqual(pulls[0].force / (mass * pulls[0].accel), 1.0)
        r_m = np.linalg.norm(sb.local[earth]) * 1000.0
        expected = sb.current_gm(sb.root_index()) * 1e9 * mass / r_m ** 2
        self.assertAlmostEqual(pulls[0].force / expected, 1.0, places=6)

    def test_pulls_sorted_strongest_first(self):
        sb, _, _ = make()
        accels = [p.accel for p in sb.gravity(sb.index_of["Moon"])]
        self.assertEqual(accels, sorted(accels, reverse=True))

    def test_massless_body_shows_acceleration(self):
        sb, _, _ = make()
        sb.select(sb.index_of["Test particle"])
        lines = sb.info_lines()
        self.assertTrue(any("acceleration, massless" in line for line in lines))
        self.assertTrue(any("m/s²" in line for line in lines))
        self.assertTrue(all(p.force is None for p in sb.gravity()))

    def test_arrow_length_log_scale(self):
        f = sandbox.arrow_length_factors([1.0, 0.1, 0.01, 1e-30])
        np.testing.assert_allclose(f[:3], [1.0, 0.9, 0.8])
        self.assertEqual(f[3], sandbox.ARROW_FLOOR)

    def test_arrow_mesh_has_nine_vertices_per_arrow(self):
        v, c = sandbox.arrow_mesh(np.zeros(3), [np.array([1.0, 0.0, 0.0])] * 2, [1.0, 0.5], 0.01,
                                  [(1, 0, 0), (0, 1, 0)], np.array([0.0, 0.0, -1.0]))
        self.assertEqual(v.shape, (18, 3))
        self.assertAlmostEqual(float(v[8, 0]), 1.0)

    def earth_view(self, distance):
        sb, _, _ = make()
        earth = sb.index_of["Earth"]
        sb.select(earth)
        sb.proj = perspective(50.0, 1.6, 1000.0, 1e10)
        sb.fb_size = (1280, 800)
        cam = sb.world[earth] + np.array([0.0, 0.6, 0.8]) * distance
        return sb, earth, cam

    def test_arrow_geometry_points_at_pulling_bodies(self):
        sb, earth, cam = self.earth_view(4.2e4)
        v, _ = sb.arrow_geometry(cam)
        tip = v[8].astype(np.float64) + cam
        to_sun = sb.world[sb.root_index()] - sb.world[earth]
        along = tip - sb.world[earth]
        self.assertGreater(np.dot(along, to_sun) / np.linalg.norm(along) / np.linalg.norm(to_sun), 0.999)

    def test_arrows_wait_until_you_zoom_in(self):
        sb, earth, cam = self.earth_view(1.0e6)
        v, _ = sb.arrow_geometry(cam)
        self.assertEqual(len(v), 0)
        self.assertTrue(sb.arrows_waiting)
        self.assertIn("arrows: on, zoom in to see them", sb.status_lines()[-1])
        sb.show_arrows = False
        self.assertIn("arrows: off", sb.status_lines()[-1])

    def test_arrows_fade_in_then_stay_small_and_dim(self):
        px_per_radian = 400.0 / math.tan(math.radians(25.0))
        sb, earth, _ = self.earth_view(1.0)
        radius = sb.records[earth]["radius_eq"]
        alphas, lengths = [], []
        for radius_px in (28.0, 60.0, 400.0):
            distance = radius * px_per_radian / radius_px
            sb, earth, cam = self.earth_view(distance)
            v, c = sb.arrow_geometry(cam)
            self.assertFalse(sb.arrows_waiting)
            start = sb.world[earth] - cam
            reach = np.linalg.norm(v.astype(np.float64) - start, axis=1).max() - radius
            lengths.append(reach / ((distance - radius) / px_per_radian))
            alphas.append(float(c[:, 3].max()))
        self.assertAlmostEqual(alphas[0], sandbox.ARROW_ALPHA * 0.5, places=3)
        for alpha in alphas[1:]:
            self.assertAlmostEqual(alpha, sandbox.ARROW_ALPHA, places=5)
        self.assertLess(sandbox.ARROW_ALPHA, 0.6)
        self.assertAlmostEqual(lengths[1], 60.0, delta=2.0)
        self.assertLessEqual(lengths[2], sandbox.ARROW_MAX_FRACTION * 800 + 2.0)
        self.assertGreaterEqual(lengths[0], sandbox.ARROW_MIN_PX - 1.0)

    def test_arrows_of_a_body_with_no_size_use_its_orbit_scale(self):
        sb, _, _ = make()
        sb.proj = perspective(50.0, 1.6, 1000.0, 1e10)
        sb.fb_size = (1280, 800)
        unsized = [j for j, r in enumerate(sb.records) if not r.get("radius_eq") and sb.parent_idx[j] >= 0]
        self.assertTrue(unsized)
        j = unsized[0]
        sb.select(j)
        if not sb.gravity(j):
            self.skipTest("the demo body with no size feels no pull")
        near = max(sandbox.ARROW_UNSIZED_FRACTION * float(np.linalg.norm(sb.local[j])), sandbox.ARROW_UNSIZED_MIN_KM)
        self.assertGreater(len(sb.arrow_geometry(sb.world[j] + np.array([0.0, 0.0, 4.0 * near]))[0]), 0)
        self.assertEqual(len(sb.arrow_geometry(sb.world[j] + np.array([0.0, 0.0, 400.0 * near]))[0]), 0)

    def test_pull_formats_accepted(self):
        a = sandbox.normalize_pulls({2: [1.0, 0.0, 0.0]})
        b = sandbox.normalize_pulls([(2, [1.0, 0.0, 0.0])])
        c = sandbox.normalize_pulls(np.array([[0.0, 0.0, 0.0], [0.0, 0.0, 0.0], [1.0, 0.0, 0.0]]))
        d = sandbox.normalize_pulls([{"index": 2, "accel": [1.0, 0.0, 0.0]}])
        for out in (a, b, c, d):
            self.assertEqual(out[0][0], 2)
            np.testing.assert_allclose(out[0][1], [1000.0, 0.0, 0.0])

    def test_rails_formats_accepted(self):
        self.assertEqual(list(sandbox.normalize_rails([False, True, False], 3)), [False, True, False])
        self.assertEqual(list(sandbox.normalize_rails({2}, 3)), [False, False, True])
        self.assertEqual(list(sandbox.normalize_rails(np.array([True, False]), 3)), [True, False, False])


class RailsTests(unittest.TestCase):
    def test_fast_moon_goes_on_rails_and_is_reported(self):
        sb, _, _ = make()
        sb.time.speed_index = sandbox.speed_index("1 year")
        sb.frame(1 / 60)
        io = sb.index_of["Io"]
        self.assertTrue(sb.rails[io])
        sb.select(io)
        self.assertIn("motion: on rails (two-body ellipse)", sb.info_lines())
        self.assertIn("Io", sb.status_lines()[1])
        self.assertIn("on rails: 1", sb.title_part())


class RecordTests(unittest.TestCase):
    def test_field_handles_dicts_objects_and_blanks(self):
        class R:
            name = "X"
            gm = ""
        self.assertEqual(sandbox.field({"name": "A"}, "name"), "A")
        self.assertEqual(sandbox.field(R(), "name"), "X")
        self.assertIsNone(sandbox.field(R(), "gm"))
        self.assertIsNone(sandbox.number({"gm": "n/a"}, "gm"))

    def test_clone_record_dataclass(self):
        import dataclasses

        @dataclasses.dataclass
        class Body:
            name: str
            parent: str

        b = sandbox.clone_record(Body("Moon", "Earth"), parent="Sun")
        self.assertEqual((b.name, b.parent), ("Moon", "Sun"))

    def test_colour_parsing(self):
        self.assertEqual(sandbox.parse_colour("#ff0000"), (1.0, 0.0, 0.0))
        self.assertEqual(sandbox.parse_colour([255, 0, 0]), (1.0, 0.0, 0.0))
        self.assertEqual(sandbox.parse_colour([0.5, 0.5, 0.5]), (0.5, 0.5, 0.5))


if __name__ == "__main__":
    unittest.main()
