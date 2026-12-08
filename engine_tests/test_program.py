import contextlib
import inspect
import io
import logging
import math
import types
import time
import unittest
import warnings
from unittest import mock
from datetime import datetime, timedelta

import glfw
import numpy as np

from engine_tests import support

import blackhole
import facts
import holeview
import hud
import kepler
import assets
import main
import render
import sandbox
import solar
import ui

log = logging.getLogger(__name__)
WIDTH, HEIGHT = support.SIZE
KEY_LABELS = {
    glfw.KEY_SPACE: "Space",
    glfw.KEY_PERIOD: ".",
    glfw.KEY_EQUAL: "+",
    glfw.KEY_KP_ADD: "+",
    glfw.KEY_COMMA: ",",
    glfw.KEY_MINUS: "-",
    glfw.KEY_KP_SUBTRACT: "-",
    glfw.KEY_R: "R",
    glfw.KEY_TAB: "Tab",
    glfw.KEY_BACKSPACE: "Backspace",
    glfw.KEY_HOME: "Home",
    glfw.KEY_M: "M",
    glfw.KEY_DELETE: "Delete",
    glfw.KEY_X: "X",
    glfw.KEY_T: "T",
    glfw.KEY_V: "V",
    glfw.KEY_I: "I",
    glfw.KEY_H: "H",
    glfw.KEY_F: "F",
    glfw.KEY_G: "G",
    glfw.KEY_L: "L",
    glfw.KEY_O: "O",
    glfw.KEY_P: "P",
    glfw.KEY_U: "U",
    glfw.KEY_Z: "Z",
    glfw.KEY_LEFT_BRACKET: "[",
    glfw.KEY_RIGHT_BRACKET: "]",
}


def setUpModule():
    support.setup_logging()
    log.info("whole-program tests")


def help_tokens():
    tokens = set()
    for label, _ in sandbox.HELP:
        tokens.update(label.replace("/", " ").replace(" or ", " ").split())
        tokens.update(part for word in label.split() for part in word.split("+") if part)
    return tokens


class ProgramCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = support.gl_context()
        if cls.ctx is None:
            raise unittest.SkipTest("no OpenGL context available")
        cls.canvas = support.Canvas(cls.ctx)
        cls.canvas.use()
        cls.explorer = main.Explorer(cls.ctx)

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "explorer", None) is not None:
            cls.explorer.sandbox.release()
        if getattr(cls, "canvas", None) is not None:
            cls.canvas.release()

    def frames(self, count=1, dt=1.0 / 60.0, explorer=None):
        explorer = explorer or self.explorer
        self.canvas.use()
        for _ in range(count):
            explorer.update(dt)
            self.assertTrue(explorer.draw(support.SIZE))
        self.assertEqual(self.ctx.error, "GL_NO_ERROR")
        return self.canvas.pixels()

    def press(self, key, mods=0, repeat=False, explorer=None):
        return (explorer or self.explorer).on_key(key, mods, repeat)

    def in_step(self, explorer):
        self.assertEqual(explorer.scene.names(), list(explorer.sandbox.names))
        explorer.update(0.0)
        world = np.array([body.world for body in explorer.scene.bodies])
        np.testing.assert_array_equal(world, explorer.sandbox.world)
        for body, parent in zip(explorer.scene.bodies, explorer.sandbox.parent_names):
            self.assertEqual(None if body.parent is None else body.parent.name, parent, body.name)


class StartTests(ProgramCase):
    def test_starts_on_the_sun_far_away_at_one_day_per_second_with_every_body(self):
        explorer = main.Explorer(self.ctx)
        try:
            self.assertEqual(len(explorer.scene.bodies), 475)
            self.assertEqual(main.START_FOCUS, "Sun")
            self.assertEqual(explorer.camera.body.name, "Sun")
            self.assertAlmostEqual(explorer.camera.orbit.dist / sandbox.AU_KM, main.START_DISTANCE_AU, places=6)
            self.assertEqual(explorer.camera.orbit.pitch, main.START_PITCH_RAD)
            self.assertEqual(explorer.camera.orbit.yaw, main.START_YAW_RAD)
            self.assertEqual(explorer.sandbox.time.rate, sandbox.DAY_S)
            self.in_step(explorer)
        finally:
            explorer.sandbox.release()

    def test_frames_draw_the_sky_the_time_bar_and_the_body_panel(self):
        pixels = self.frames(3)
        self.assertGreater(int(support.lit(pixels, 30).sum()), 5000)
        bar = pixels[:60, :]
        self.assertGreater(int((bar.min(axis=-1) > 180).sum()), 150)
        panel = pixels[70:HEIGHT // 2, WIDTH // 2:]
        self.assertGreater(int((panel.min(axis=-1) > 180).sum()), 200)
        self.assertEqual(self.explorer.frames >= 3, True)
        self.assertIn(self.explorer.camera.body.name, self.explorer.title())
        self.assertIn("lighting gamma-correct", self.explorer.title())
        names = [button.name for button in self.explorer.ui.buttons]
        self.assertEqual(names, ["slower", "pause", "faster", "restart", "scenarios", "vsync", "mass_up", "mass_down", "delete"])

    def test_positions_stay_equal_to_the_sandbox_while_time_runs(self):
        self.frames(20)
        self.in_step(self.explorer)

    def test_opengl_errors_are_counted_and_logged(self):
        self.frames(1)
        self.assertEqual(self.explorer.check_gl(), "GL_NO_ERROR")
        errors = self.explorer.gl_errors
        self.explorer.ctx = types.SimpleNamespace(error="GL_INVALID_ENUM")
        try:
            with self.assertLogs("main", level="ERROR") as caught:
                self.assertEqual(self.explorer.check_gl(), "GL_INVALID_ENUM")
        finally:
            self.explorer.ctx = self.ctx
        self.assertIn("GL_INVALID_ENUM", caught.output[0])
        self.assertEqual(self.explorer.gl_errors, errors + 1)
        self.assertIn(f"{errors + 1} OpenGL errors", self.explorer.summary())

    def test_zero_sized_window_is_skipped(self):
        self.assertFalse(self.explorer.draw((0, 0)))
        self.assertFalse(self.explorer.draw((640, 0)))


class MoonTests(ProgramCase):
    def sub_planet(self, name):
        body = self.explorer.scene.get(name)
        turn = body.orientation(self.explorer.sandbox.time.t)[:3, :3]
        toward = turn.T @ (-body.local / np.linalg.norm(body.local))
        return float(np.degrees(np.arctan2(-toward[2], toward[0])))

    def test_mapped_moons_keep_facing_their_planet_as_time_runs_both_ways(self):
        explorer = self.explorer
        box = explorer.sandbox
        for _ in range(3):
            self.press(glfw.KEY_PERIOD)
        self.frames(20)
        for name in ("Moon", "Io", "Titan", "Triton"):
            self.assertAlmostEqual(self.sub_planet(name), 0.0, places=6, msg=name)
        box.time.reverse()
        self.frames(20)
        box.time.reverse()
        for name in ("Moon", "Io", "Titan", "Triton"):
            self.assertAlmostEqual(self.sub_planet(name), 0.0, places=6, msg=name)
        for _ in range(3):
            self.press(glfw.KEY_COMMA)
        self.assertEqual(box.time.direction, 1)


class KeyTests(ProgramCase):
    def test_view_keys_do_not_clash_with_sandbox_keys(self):
        self.assertEqual(main.key_clashes(), [])
        taken = {key for keys in sandbox.KEYS.values() for key in keys}
        self.assertEqual(taken & set(main.ENGINE_KEYS.values()), set())
        self.assertNotIn(glfw.KEY_ESCAPE, taken | set(main.ENGINE_KEYS.values()))

    def test_every_key_is_in_the_on_screen_controls_list(self):
        tokens = help_tokens()
        used = {key for keys in sandbox.KEYS.values() for key in keys} | set(main.ENGINE_KEYS.values())
        unknown = sorted(key for key in used if key not in KEY_LABELS)
        self.assertEqual(unknown, [], "add these key codes to KEY_LABELS in this test")
        missing = sorted({KEY_LABELS[key] for key in used if KEY_LABELS[key] not in tokens})
        self.assertEqual(missing, [])
        for label in ("Left click", "Left drag", "Scroll", "Esc"):
            self.assertIn(label, [row[0] for row in sandbox.HELP])
        self.assertTrue(all(text for label, text in sandbox.HELP if label))

    def test_controls_list_is_not_extended_twice(self):
        rows = len(sandbox.HELP)
        self.assertEqual(main.extend_help(), [])
        self.assertEqual(len(sandbox.HELP), rows)
        self.assertEqual(len({label for label, _ in sandbox.HELP if label}), rows - 1)

    def test_controls_list_is_drawn_when_h_is_pressed(self):
        before = self.frames(1)
        self.assertTrue(self.press(glfw.KEY_H))
        try:
            shown = self.frames(1)
        finally:
            self.press(glfw.KEY_H)
        self.assertGreater(int((np.abs(shown - before).sum(axis=-1) > 60).sum()), 5000)
        self.assertIn("ring optical depth", "\n".join(self.explorer.sandbox.help_lines()))

    def test_view_keys(self):
        renderer = self.explorer.renderer
        self.assertTrue(self.press(glfw.KEY_G))
        self.assertFalse(renderer.gamma)
        self.press(glfw.KEY_G)
        self.assertTrue(renderer.gamma)
        self.press(glfw.KEY_L)
        self.assertFalse(renderer.falloff)
        self.press(glfw.KEY_L)
        self.assertTrue(renderer.falloff)
        boosts = []
        for _ in range(3):
            self.press(glfw.KEY_O)
            boosts.append(renderer.ring_boost())
        self.assertEqual(boosts, [100.0, 10000.0, 1.0])
        box = self.explorer.sandbox
        start = box.selected
        box.select(box.index_of["Mars"], "test")
        self.explorer.sync_focus()
        self.frames(1)
        self.press(glfw.KEY_Z)
        self.assertTrue(renderer.depth_demo)
        self.assertEqual(self.explorer.camera.body.name, "Earth")
        self.press(glfw.KEY_LEFT_BRACKET)
        self.assertIsNone(renderer.demo_near)
        self.frames(1)
        near = renderer.demo_near
        self.assertAlmostEqual(near, 1.5 * 6378.137, delta=1e-3)
        self.assertTrue(self.explorer.title().startswith(main.TITLE + " | DEPTH DEMO: depth step"))
        self.press(glfw.KEY_LEFT_BRACKET)
        self.press(glfw.KEY_LEFT_BRACKET, repeat=True)
        self.assertAlmostEqual(renderer.demo_near, near / 4.0)
        self.press(glfw.KEY_RIGHT_BRACKET)
        self.assertAlmostEqual(renderer.demo_near, near / 2.0)
        self.press(glfw.KEY_Z, repeat=True)
        self.assertTrue(renderer.depth_demo)
        self.press(glfw.KEY_Z)
        self.assertFalse(renderer.depth_demo)
        self.frames(1)
        self.assertIn("depth step d²/(near·2²⁴)", self.explorer.title())
        box.select(start, "test")
        self.explorer.sync_focus()

    def test_sandbox_keys_reach_the_sandbox_and_not_the_view(self):
        renderer, box = self.explorer.renderer, self.explorer.sandbox
        paused = box.time.paused
        self.assertTrue(self.press(glfw.KEY_SPACE))
        self.assertEqual(box.time.paused, not paused)
        self.assertEqual(renderer.ring_boost(), 1.0)
        self.press(glfw.KEY_SPACE)
        mode = box.trail_mode
        self.assertTrue(self.press(glfw.KEY_T))
        self.assertNotEqual(box.trail_mode, mode)
        self.press(glfw.KEY_T)
        self.press(glfw.KEY_T)
        self.assertEqual(box.trail_mode, mode)
        self.assertTrue(renderer.gamma and renderer.falloff and not renderer.depth_demo)

    def test_unused_keys_are_ignored(self):
        self.assertFalse(self.press(glfw.KEY_N))
        self.assertFalse(self.press(glfw.KEY_J))
        self.assertFalse(self.press(glfw.KEY_F5))

    def test_tab_moves_the_camera_to_the_next_body(self):
        box = self.explorer.sandbox
        start = box.selected
        self.press(glfw.KEY_TAB)
        self.assertEqual(self.explorer.camera.body.name, box.names[(start + 1) % len(box.names)])
        self.press(glfw.KEY_TAB, mods=glfw.MOD_SHIFT)
        self.assertEqual(self.explorer.camera.body.name, box.names[start])

    def test_click_selects_the_body_under_the_cursor(self):
        explorer = self.explorer
        box = explorer.sandbox
        start = box.selected
        shown = box.show_panel
        box.show_panel = False
        try:
            box.select(box.index_of["Earth"], "test")
            explorer.sync_focus()
            explorer.camera.orbit.dist = 1.5e6
            self.frames(1, dt=0.0)
            moon = box.index_of["Moon"]
            camera = sandbox.camera_from_view(box.view)
            xy, front = sandbox.project(box.world[[moon]] - camera, sandbox.relative_vp(box.view, box.proj), WIDTH,
                                        HEIGHT)
            self.assertTrue(bool(front[0]))
            self.assertTrue(0 <= xy[0, 0] < WIDTH and 0 <= xy[0, 1] < HEIGHT, xy)
            self.assertFalse(explorer.ui.contains(tuple(xy[0])))
            explorer.on_button(glfw.MOUSE_BUTTON_LEFT, True, xy[0])
            explorer.on_button(glfw.MOUSE_BUTTON_LEFT, False, xy[0])
            self.assertEqual(box.names[box.selected], "Moon")
            self.assertEqual(explorer.camera.body.name, "Moon")
        finally:
            box.show_panel = shown
            box.select(start, "test")
            explorer.sync_focus()



class ViewTests(ProgramCase):
    def select(self, name):
        box = self.explorer.sandbox
        box.select(box.index_of[name], "test")
        self.explorer.sync_focus()
        self.explorer.camera.focus(self.explorer.scene.get(name))

    def small_moons_of(self, planet):
        return [i for i, body in enumerate(self.explorer.scene.bodies)
                if body.parent is not None and body.parent.name == planet and not body.has_size]

    def test_icons_and_rings_cover_planets_asteroids_and_the_selected_system(self):
        box = self.explorer.sandbox
        start = box.selected
        try:
            self.select("Jupiter")
            icons, rings = self.explorer.view_masks()
            shown = {box.names[j] for j in np.flatnonzero(icons)}
            self.assertTrue({"Sun", "Jupiter", "Io", "Callisto", "Saturn", "Ceres", "Bennu"} <= shown)
            self.assertNotIn("Titan", shown)
            ringed = {box.names[j] for j in np.flatnonzero(rings)}
            self.assertTrue({"Jupiter", "Io", "Earth", "Ceres"} <= ringed)
            self.assertNotIn("Sun", ringed)
            small = self.small_moons_of("Jupiter")
            self.assertGreater(len(small), 50)
            self.assertFalse(icons[small].any() or rings[small].any())
            self.select(box.names[small[0]])
            icons, rings = self.explorer.view_masks()
            self.assertTrue(icons[small[0]] and rings[small[0]])
            self.assertTrue(icons[box.index_of["Jupiter"]] and icons[box.index_of["Io"]])
            self.assertFalse(icons[small[1:]].any())
        finally:
            box.select(start, "test")
            self.explorer.sync_focus()

    def test_u_shows_and_hides_the_small_moons(self):
        box = self.explorer.sandbox
        start = box.selected
        try:
            self.select("Saturn")
            small = self.small_moons_of("Saturn")
            self.assertFalse(self.press(glfw.KEY_S))
            self.assertFalse(self.explorer.view_masks()[0][small].any())
            self.assertTrue(self.press(glfw.KEY_U))
            self.assertTrue(self.explorer.view_masks()[0][small].all())
            self.assertIn("small moons with no measured size shown", box.message)
            self.press(glfw.KEY_U)
            self.assertFalse(self.explorer.view_masks()[0][small].any())
            self.assertIn("still simulated", box.message)
        finally:
            box.select(start, "test")
            self.explorer.sync_focus()

    def test_gravity_arrows_wait_for_the_zoom_and_stay_small(self):
        box = self.explorer.sandbox
        start = box.selected
        try:
            self.select("Sun")
            self.explorer.camera.look_from(main.START_DISTANCE_AU * sandbox.AU_KM, pitch=main.START_PITCH_RAD)
            self.frames(1)
            self.assertTrue(box.show_arrows and box.arrows_waiting)
            self.assertIn("zoom in to see them", "\n".join(line for line in box.status_lines() if line))
            self.select("Earth")
            self.frames(1)
            self.assertFalse(box.arrows_waiting)
            verts, cols = box.arrow_geometry(sandbox.camera_from_view(box.view))
            self.assertGreater(len(verts), 0)
            self.assertLessEqual(float(cols[:, 3].max()), sandbox.ARROW_ALPHA + 1e-6)
            xy, _ = sandbox.project(verts.astype(float), sandbox.relative_vp(box.view, box.proj), *box.fb_size)
            centre, _ = sandbox.project(box.world[[box.selected]] - sandbox.camera_from_view(box.view),
                                        sandbox.relative_vp(box.view, box.proj), *box.fb_size)
            radius_px = np.hypot(*(xy - centre[0]).T).max()
            limit = 0.5 * HEIGHT / np.tan(np.radians(25.0)) / 4.0 + sandbox.ARROW_MAX_FRACTION * HEIGHT
            self.assertLess(radius_px, limit + 3.0)
        finally:
            box.select(start, "test")
            self.explorer.sync_focus()
            self.explorer.camera.look_from(main.START_DISTANCE_AU * sandbox.AU_KM, yaw=main.START_YAW_RAD,
                                           pitch=main.START_PITCH_RAD)

    def test_p_turns_the_orbit_rings_off_and_on(self):
        renderer = self.explorer.renderer
        self.frames(1)
        self.assertGreater(renderer.lines_drawn, 0)
        self.assertTrue(self.press(glfw.KEY_P))
        try:
            self.frames(1)
            self.assertEqual(renderer.lines_drawn, 0)
            self.assertIsNone(renderer.orbit_lines)
            self.assertEqual(self.explorer.sandbox.message, "orbit rings off")
        finally:
            self.press(glfw.KEY_P)
        self.frames(1)
        self.assertGreater(renderer.lines_drawn, 0)

    def test_labels_belong_to_drawn_bodies_and_never_overlap(self):
        box = self.explorer.sandbox
        start = box.selected
        try:
            for name in ("Sun", "Jupiter", "Earth"):
                self.select(name)
                self.explorer.camera.look_from(6.0e7 if name != "Sun" else 4.0 * sandbox.AU_KM, pitch=0.5)
                self.frames(2)
                visible = self.explorer.renderer.visible
                labels = box.labels(sandbox.camera_from_view(box.view), sandbox.relative_vp(box.view, box.proj))
                self.assertGreater(len(labels), 2, name)
                boxes = []
                for x, y, text, _ in labels:
                    self.assertTrue(visible[box.index_of[text.replace("\u25b8 ", "")]], text)
                    w, h = box.label_size(text)
                    boxes.append((x - 2.0, y, x - 2.0 + w, y + h))
                for k, a in enumerate(boxes):
                    for b in boxes[k + 1:]:
                        self.assertFalse(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3], (a, b))
                self.assertIn("\u25b8 " + name, [text for _, _, text, _ in labels])
        finally:
            box.select(start, "test")
            self.explorer.sync_focus()
            self.explorer.camera.look_from(main.START_DISTANCE_AU * sandbox.AU_KM, yaw=main.START_YAW_RAD,
                                           pitch=main.START_PITCH_RAD)

    def test_a_click_cannot_select_a_hidden_small_moon(self):
        box = self.explorer.sandbox
        start = box.selected
        try:
            self.select("Jupiter")
            self.explorer.camera.look_from(6.0e7, pitch=0.5)
            self.frames(2)
            xy, front = sandbox.project(box.world - sandbox.camera_from_view(box.view),
                                        sandbox.relative_vp(box.view, box.proj), *box.fb_size)
            small = self.small_moons_of("Jupiter")
            on_screen = [j for j in small if front[j] and 20 < xy[j, 0] < WIDTH - 20 and 80 < xy[j, 1] < HEIGHT - 80]
            others = np.flatnonzero(self.explorer.renderer.visible)
            lonely = [j for j in on_screen
                      if np.hypot(*(xy[others] - xy[j]).T).min() > 2.0 * sandbox.PICK_RADIUS_PX]
            self.assertTrue(lonely)
            target = lonely[0]
            self.assertIsNone(box.pick(tuple(xy[target])))
            self.press(glfw.KEY_U)
            try:
                self.frames(1)
                self.assertEqual(box.pick(tuple(xy[target])), target)
            finally:
                self.press(glfw.KEY_U)
        finally:
            box.select(start, "test")
            self.explorer.sync_focus()
            self.explorer.camera.look_from(main.START_DISTANCE_AU * sandbox.AU_KM, yaw=main.START_YAW_RAD,
                                           pitch=main.START_PITCH_RAD)

class CameraTests(ProgramCase):
    def fresh(self):
        explorer = main.Explorer(self.ctx)
        self.frames(1, explorer=explorer)
        return explorer

    def where(self, explorer):
        camera = explorer.camera
        return np.asarray(camera.origin(), dtype=float) + camera.eye()

    def on_screen(self, explorer, name):
        box = explorer.sandbox
        xy, front = sandbox.project(box.world[[box.index_of[name]]] - sandbox.camera_from_view(box.view),
                                    sandbox.relative_vp(box.view, box.proj), *box.fb_size)
        self.assertTrue(front[0], name)
        return xy[0]

    def click(self, explorer, name):
        xy = self.on_screen(explorer, name)
        explorer.on_button(glfw.MOUSE_BUTTON_LEFT, True, xy)
        explorer.on_button(glfw.MOUSE_BUTTON_LEFT, False, xy)
        return xy

    def assert_facing(self, explorer, name):
        camera = explorer.camera
        body = explorer.scene.get(name)
        self.assertIs(camera.body, body)
        toward = np.asarray(body.world, dtype=float) - self.where(explorer)
        np.testing.assert_allclose(camera.axes()[2], toward / np.linalg.norm(toward), atol=1e-9)

    def test_a_click_keeps_the_camera_in_place_and_turns_it_to_the_body(self):
        explorer = self.fresh()
        try:
            box = explorer.sandbox
            before = self.where(explorer)
            far = explorer.camera.distance()
            xy = self.click(explorer, "Saturn")
            self.assertEqual(box.names[box.selected], "Saturn")
            self.assertFalse(explorer.camera.free)
            np.testing.assert_allclose(self.where(explorer), before, rtol=1e-12, atol=1e-3)
            self.assert_facing(explorer, "Saturn")
            self.assertGreater(explorer.camera.distance(), 0.5 * far)
            self.frames(2, explorer=explorer)
            centre = self.on_screen(explorer, "Saturn")
            self.assertAlmostEqual(centre[0], WIDTH / 2.0, delta=1.0)
            self.assertAlmostEqual(centre[1], HEIGHT / 2.0, delta=1.0)
            self.assertGreater(np.hypot(*(xy - centre)), 20.0)
            for _ in range(30):
                explorer.update(1.0 / 60.0)
            self.assertGreater(explorer.camera.distance(), 0.5 * far)
        finally:
            explorer.sandbox.release()

    def test_a_double_click_flies_in_and_a_slow_second_click_does_not(self):
        explorer = self.fresh()
        try:
            self.click(explorer, "Saturn")
            self.frames(1, explorer=explorer)
            far = explorer.camera.distance()
            explorer.clock += main.DOUBLE_CLICK_S + 0.1
            self.click(explorer, "Saturn")
            self.assertAlmostEqual(explorer.camera.distance(), far, delta=1e-6 * far)
            with self.assertLogs("main", level="INFO") as logs:
                self.click(explorer, "Saturn")
            self.assertTrue(any("double-click on Saturn: the camera flies in" in line for line in logs.output))
            saturn = explorer.scene.get("Saturn")
            self.assertAlmostEqual(explorer.camera.distance(), render.SIZED_VIEW_RADII * saturn.radius_eq)
            self.assertIsNone(explorer.last_click)
        finally:
            explorer.sandbox.release()

    def test_keys_that_change_the_selection_also_keep_the_camera_in_place(self):
        explorer = self.fresh()
        try:
            box = explorer.sandbox
            box.select(box.index_of["Jupiter"], "test")
            explorer.camera.focus(explorer.scene.get("Jupiter"))
            self.frames(1, explorer=explorer)
            before = self.where(explorer)
            self.assertTrue(self.press(glfw.KEY_HOME, explorer=explorer))
            self.assertEqual(box.names[box.selected], "Sun")
            np.testing.assert_allclose(self.where(explorer), before, rtol=1e-12, atol=1e-3)
            self.assert_facing(explorer, "Sun")
            before = self.where(explorer)
            box.select(box.index_of["Io"], "test")
            explorer.sync_focus()
            np.testing.assert_allclose(self.where(explorer), before, rtol=1e-12, atol=1e-3)
            self.assert_facing(explorer, "Io")
        finally:
            explorer.sandbox.release()

    def test_turning_to_a_body_from_inside_it_steps_out_to_the_closest_view(self):
        explorer = self.fresh()
        try:
            box = explorer.sandbox
            earth = explorer.scene.get("Earth")
            box.select(box.index_of["Earth"], "test")
            explorer.camera.focus(earth)
            self.frames(1, explorer=explorer)
            moon = explorer.scene.get("Moon")
            explorer.camera.focus(moon, 1.3)
            inside = np.asarray(earth.world, dtype=float) - np.asarray(moon.world, dtype=float)
            explorer.camera.free_eye = inside + 0.5 * earth.radius_eq * inside / np.linalg.norm(inside)
            explorer.camera.free = True
            explorer.camera.retarget(earth)
            self.assertAlmostEqual(explorer.camera.distance(), 1.2 * earth.radius_eq)
            self.assertFalse(explorer.camera.free)
        finally:
            explorer.sandbox.release()

    def test_wasd_flies_the_camera_and_shift_goes_four_times_as_fast(self):
        explorer = self.fresh()
        try:
            box = explorer.sandbox
            earth = explorer.scene.get("Earth")
            box.select(box.index_of["Earth"], "test")
            explorer.camera.focus(earth)
            box.time.paused = True
            self.frames(1, explorer=explorer)
            camera = explorer.camera
            start = camera.distance()
            gap = explorer.camera_gap()
            self.assertAlmostEqual(gap, start - earth.radius_eq, delta=1e-6 * start)
            self.assertTrue(explorer.fly({glfw.KEY_W}, 0.1))
            self.assertTrue(camera.free)
            self.assertEqual(box.message, main.FREE_ROAM_TEXT)
            self.assertAlmostEqual(camera.distance(), start - 0.1 * render.FLY_RATE * gap, delta=1e-6 * start)
            box.message = ""
            gap = explorer.camera_gap()
            before = camera.distance()
            explorer.fly({glfw.KEY_S, glfw.KEY_LEFT_SHIFT}, 0.05)
            self.assertAlmostEqual(camera.distance(), before + 0.05 * render.FLY_FAST * render.FLY_RATE * gap,
                                   delta=1e-6 * start)
            self.assertEqual(box.message, "")
            right, up, forward = camera.axes()
            here = camera.eye()
            gap = explorer.camera_gap()
            explorer.fly({glfw.KEY_D, glfw.KEY_E}, 0.02)
            step = camera.eye() - here
            np.testing.assert_allclose(step / np.linalg.norm(step), (right + up) / np.sqrt(2.0), atol=1e-9)
            self.assertAlmostEqual(float(np.linalg.norm(step)), 0.02 * gap, delta=1e-6 * gap)
            here = camera.eye()
            explorer.fly({glfw.KEY_A, glfw.KEY_Q}, 0.02)
            step = camera.eye() - here
            np.testing.assert_allclose(step / np.linalg.norm(step), -(right + up) / np.sqrt(2.0), atol=1e-9)
            camera.focus(earth)
            explorer.fly({glfw.KEY_W}, 0.0)
            angles = (camera.look_yaw, camera.look_pitch)
            for _ in range(300):
                explorer.fly({glfw.KEY_W, glfw.KEY_LEFT_SHIFT}, 0.1)
            self.assertEqual((camera.look_yaw, camera.look_pitch), angles)
            self.assertGreaterEqual(camera.distance(), 1.2 * earth.radius_eq * (1.0 - 1e-9))
            self.assertLess(camera.distance(), 1.2 * earth.radius_eq * (1.0 + 1e-9))
            camera.look(math.pi / render.LOOK_RATE, 0.0)
            for _ in range(40):
                explorer.fly({glfw.KEY_W}, 0.1)
            self.assertGreater(camera.distance(), 2.0 * earth.radius_eq)
            self.assertFalse(explorer.fly(set(), 0.1))
            self.assertFalse(explorer.fly({glfw.KEY_W, glfw.KEY_S}, 0.1))
        finally:
            explorer.sandbox.release()

    def test_right_drag_looks_around_and_left_drag_circles_the_body_again(self):
        explorer = self.fresh()
        try:
            box = explorer.sandbox
            box.select(box.index_of["Mars"], "test")
            explorer.camera.focus(explorer.scene.get("Mars"))
            box.time.paused = True
            self.frames(1, explorer=explorer)
            centre = self.on_screen(explorer, "Mars")
            explorer.look(40.0, 0.0)
            self.assertTrue(explorer.camera.free)
            self.assertEqual(box.message, main.FREE_ROAM_TEXT)
            self.frames(1, explorer=explorer)
            moved = self.on_screen(explorer, "Mars")
            self.assertLess(moved[0], centre[0] - 50.0)
            self.assertLess(abs(moved[1] - centre[1]), 0.5 * abs(moved[0] - centre[0]))
            explorer.look(-40.0, 30.0)
            self.frames(1, explorer=explorer)
            moved = self.on_screen(explorer, "Mars")
            self.assertAlmostEqual(moved[0], centre[0], delta=1.0)
            self.assertLess(moved[1], centre[1] - 10.0)
            where = self.where(explorer)
            explorer.drag(0.0, 0.0)
            self.assertFalse(explorer.camera.free)
            np.testing.assert_allclose(self.where(explorer), where, rtol=1e-12, atol=1e-3)
            self.assert_facing(explorer, "Mars")
        finally:
            explorer.sandbox.release()

    def test_scroll_in_free_roam_moves_forward_and_a_click_faces_a_body_again(self):
        explorer = self.fresh()
        try:
            box = explorer.sandbox
            jupiter = explorer.scene.get("Jupiter")
            box.select(box.index_of["Jupiter"], "test")
            explorer.camera.focus(jupiter, 20.0)
            box.time.paused = True
            self.frames(1, explorer=explorer)
            explorer.fly({glfw.KEY_W}, 0.001)
            start = explorer.camera.distance()
            gap = explorer.camera_gap()
            explorer.zoom(1.0)
            for _ in range(60):
                explorer.update(1.0 / 60.0)
            self.assertAlmostEqual(explorer.camera.distance(), start - (1.0 - render.ZOOM_STEP) * gap,
                                   delta=1e-6 * start)
            self.assertTrue(explorer.camera.free)
            explorer.look(-200.0, 0.0)
            self.frames(1, explorer=explorer)
            before = self.where(explorer)
            explorer.clicked_body()
            self.assertFalse(explorer.camera.free)
            np.testing.assert_allclose(self.where(explorer), before, rtol=1e-12, atol=1e-3)
            self.assert_facing(explorer, "Jupiter")
        finally:
            explorer.sandbox.release()

    def test_the_old_a_and_s_keys_toggle_nothing_and_v_and_u_took_their_jobs(self):
        explorer = self.fresh()
        try:
            box = explorer.sandbox
            arrows, small = box.show_arrows, explorer.show_small
            for key in (glfw.KEY_W, glfw.KEY_A, glfw.KEY_S, glfw.KEY_D, glfw.KEY_Q, glfw.KEY_E):
                self.assertFalse(self.press(key, explorer=explorer), key)
            self.assertEqual((box.show_arrows, explorer.show_small), (arrows, small))
            self.assertTrue(self.press(glfw.KEY_V, explorer=explorer))
            self.assertEqual(box.show_arrows, not arrows)
            self.assertTrue(self.press(glfw.KEY_U, explorer=explorer))
            self.assertEqual(explorer.show_small, not small)
            for key in (glfw.KEY_W, glfw.KEY_A, glfw.KEY_S, glfw.KEY_D, glfw.KEY_Q, glfw.KEY_E):
                self.assertNotIn(key, main.ENGINE_KEYS.values())
                self.assertFalse(any(key in keys for keys in sandbox.KEYS.values()))
            labels = [label for label, _ in sandbox.HELP]
            for label in ("W A S D", "Q / E", "Shift", "Right drag", "Double-click", "V", "U"):
                self.assertIn(label, labels)
        finally:
            explorer.sandbox.release()


class UITests(ProgramCase):
    def setUp(self):
        self.frames(1)

    def button(self, name, explorer=None):
        explorer = explorer or self.explorer
        return next(button for button in explorer.ui.buttons if button.name == name)

    def click(self, name, explorer=None):
        explorer = explorer or self.explorer
        x0, y0, x1, y1 = self.button(name, explorer).rect
        xy = ((x0 + x1) / 2.0, (y0 + y1) / 2.0)
        explorer.on_button(glfw.MOUSE_BUTTON_LEFT, True, xy)
        explorer.on_button(glfw.MOUSE_BUTTON_LEFT, False, xy)
        self.frames(1, explorer=explorer)

    def test_the_scenarios_menu_switches_vsync_and_goes_back_to_the_original(self):
        explorer = main.Explorer(self.ctx)
        switched = []
        explorer.vsync_switch = switched.append
        try:
            self.frames(2, explorer=explorer)
            buttons = {b.name: b for b in explorer.ui.buttons}
            scenarios, vsync = buttons["scenarios"], buttons["vsync"]
            self.assertEqual((vsync.label, vsync.active), ("Vsync: off", False))
            self.assertEqual(vsync.rect[0], scenarios.rect[0])
            self.assertEqual(vsync.rect[1], scenarios.rect[3] + ui.GAP)
            self.assertIn(vsync.rect, explorer.ui.panels)
            self.click("scenarios", explorer)
            self.assertTrue(explorer.ui.menu_open)
            self.assertEqual([b.label for b in explorer.ui.buttons if b.name in ui.MENU_ITEMS],
                             [ui.MENU_LABELS[name] for name in ui.MENU_ITEMS])
            self.assertNotIn("vsync", [b.name for b in explorer.ui.buttons])
            self.click("scenarios", explorer)
            self.assertFalse(explorer.ui.menu_open)
            self.click("vsync", explorer)
            self.assertEqual(switched, [True])
            self.assertTrue(explorer.vsync and explorer.ui.vsync)
            self.assertIn("vsync on", explorer.sandbox.message)
            self.frames(1, explorer=explorer)
            vsync = next(b for b in explorer.ui.buttons if b.name == "vsync")
            self.assertEqual((vsync.label, vsync.active), ("Vsync: on", True))
            box = explorer.sandbox
            self.frames(10, dt=0.1, explorer=explorer)
            self.assertFalse(box.time.date_text().startswith("2025-01-01"))
            self.click("scenarios", explorer)
            self.click("original", explorer)
            self.assertIsNot(explorer.sandbox, box)
            self.assertTrue(explorer.sandbox.time.date_text().startswith("2025-01-01"))
            self.click("scenarios", explorer)
            middle = (support.SIZE[0] / 2.0, support.SIZE[1] / 2.0)
            explorer.on_button(glfw.MOUSE_BUTTON_LEFT, True, middle)
            explorer.on_button(glfw.MOUSE_BUTTON_LEFT, False, middle)
            self.assertFalse(explorer.ui.menu_open)
        finally:
            explorer.sandbox.release()

    def test_the_fps_counter_sits_bottom_right_with_the_body_panel_above_it(self):
        box = self.explorer.sandbox
        width, height = support.SIZE
        controls = self.explorer.ui
        for message in ("", "x" * 200):
            box.say(message)
            with mock.patch.object(main, "FPS_WINDOW_S", 0.0):
                self.frames(3)
            self.assertGreater(controls.fps, 0.0)
            rect = controls.fps_rect
            status = ui.status_box(box, controls.hud.atlas, width, height)
            under = status is not None and status[2] + ui.GAP > rect[0]
            self.assertEqual((rect[2], rect[3]), (width - ui.MARGIN, status[1] - ui.GAP if under else height - ui.MARGIN))
            if message:
                self.assertTrue(under)
            body = [p for p in controls.panels if p[2] == width - ui.MARGIN and p[1] > ui.BAR_H]
            self.assertTrue(body)
            self.assertLessEqual(body[0][3], rect[1] - ui.GAP)

    def test_the_frame_cap_and_vsync_options(self):
        self.assertEqual((main.parse_args([]).fps, main.parse_args([]).vsync), (main.MAX_FPS, False))
        self.assertTrue(main.parse_args(["--vsync"]).vsync)
        self.assertEqual(main.parse_args(["--fps", "0"]).fps, 0)
        with contextlib.redirect_stderr(io.StringIO()), self.assertRaises(SystemExit):
            main.parse_args(["--fps", "-1"])

    def test_the_log_file_option_and_the_run_reports_own_log(self):
        self.assertEqual(main.parse_args([]).log, main.LOG_PATH)
        self.assertEqual(main.parse_args(["--log", "elsewhere.log"]).log.name, "elsewhere.log")
        import run_report
        program = [suite for suite in run_report.suites(5) if suite.name == "Program run"][0]
        self.assertEqual(program.log, run_report.PROGRAM_LOG)
        self.assertEqual(program.command[-2:], ["--log", run_report.PROGRAM_LOG])
        self.assertNotEqual(run_report.PROGRAM_LOG, main.LOG_PATH.name)

    def test_the_built_in_graphics_hint(self):
        hint = main.graphics_hint("Intel(R) Graphics", "win32")
        self.assertIn("High performance", hint)
        for path in main.interpreter_paths():
            self.assertIn(path, hint)
        self.assertIn("__NV_PRIME_RENDER_OFFLOAD=1", main.graphics_hint("Mesa Intel(R) UHD Graphics 620", "linux"))
        self.assertIn("software", main.graphics_hint("llvmpipe (LLVM 15.0.7, 256 bits)", "linux"))
        self.assertIsNone(main.graphics_hint("NVIDIA GeForce RTX 5070 Laptop GPU/PCIe/SSE2", "win32"))
        self.assertIsNone(main.graphics_hint("Intel(R) Graphics", "darwin"))

    def test_the_sunspot_line_shows_noaas_value_for_the_simulated_month(self):
        start = datetime(2025, 1, 1)

        def line(when):
            return ui.sunspot_line(types.SimpleNamespace(time=types.SimpleNamespace(
                start=start, t=(when - start).total_seconds())))

        self.assertEqual(line(start), "  Jan 2025: sunspot no. 137.0 (NOAA, observed)")
        self.assertEqual(line(datetime(2026, 12, 6)), "  Dec 2026: sunspot no. 80.9 (NOAA forecast)")
        self.assertEqual(line(datetime(2033, 1, 15)), "  Jan 2033: sunspot no. 22.0 (repeats Aug 2021)")
        for when in (datetime(2024, 8, 9), datetime(2031, 2, 1), datetime(2099, 9, 30)):
            self.assertLessEqual(len(line(when)), facts.LINE_LIMIT + 2, line(when))
        self.assertIn(f"from {ui.START_TEXT} (R)", ui.ACTIONS["restart"][2])
        self.assertEqual(ui.START_TEXT, "1 Jan 2025")
        self.assertIn(("R", "restart from 1 Jan 2025 (press twice within 3 s)"), main.ENGINE_HELP)

    def test_the_sun_panel_adds_nasa_facts_before_the_pulls(self):
        box = self.explorer.sandbox
        start = box.selected
        try:
            box.select(box.index_of["Sun"], "test")
            self.explorer.sync_focus()
            lines, header = ui.panel_lines(box)
            self.assertEqual(lines[header], "the real Sun (NASA Sun Fact Sheet):")
            self.assertIn("  surface: 5,772 K (5,499 \u00b0C)", lines)
            self.assertIn("  sunspot cycle: 11.4 years", lines)
            self.assertRegex(lines[header + len(facts.FACTS["Sun"]) + 1],
                             r"^  [A-Z][a-z]{2} \d{4}: sunspot no\. \d+\.\d \((NOAA, observed|NOAA forecast)\)$")
            pulls = next(k for k, line in enumerate(lines) if line.startswith("gravity on"))
            self.assertLess(header, pulls)
            self.assertEqual(lines[header - 1], "")
            self.assertEqual(lines[:header - 1], box.info_lines()[:header - 1])
            before = self.frames(1)
            panel = self.explorer.ui.panels[-1]
            self.assertGreater(panel[3], self.explorer.ui.fps_rect[1] - ui.GAP - 3 * self.explorer.ui.hud.atlas.line_height)
            self.assertGreater(int((before[panel[1]:panel[3], panel[0]:panel[2]].min(axis=-1) > 180).sum()), 400)
            box.select(box.index_of["Earth"], "test")
            self.explorer.sync_focus()
            lines, header = ui.panel_lines(box)
            self.assertEqual(lines[header], "the real Earth (NASA Earth Fact Sheet):")
            self.assertIn("  axial tilt: 23.44°", lines)
            box.select(box.index_of["Moon"], "test")
            self.explorer.sync_focus()
            lines, header = ui.panel_lines(box)
            self.assertIsNone(header)
            self.assertEqual(lines, box.info_lines())
        finally:
            box.select(start, "test")
            self.explorer.sync_focus()

    def test_a_tall_panel_stops_above_the_status_box_it_would_cover(self):
        box = self.explorer.sandbox
        start = box.selected
        atlas = hud.GlyphAtlas(hud.FONT_PX)
        raised = []
        try:
            box.select(box.index_of["Sun"], "test")
            for width, height in ((640, 480), (1100, 750), (1600, 900)):
                controls = ui.ControlUI()
                controls.build(box, atlas, width, height)
                panel = controls.panels[-1]
                status = ui.status_box(box, atlas, width, height)
                below = [button.rect[3] for button in controls.buttons if button.name in ("mass_up", "delete")]
                self.assertLessEqual(max(below), panel[3])
                self.assertEqual(controls.panel_raised, status[2] + ui.GAP > panel[0])
                if controls.panel_raised:
                    raised.append((width, height))
                    self.assertLessEqual(panel[3], status[1] - ui.GAP)
                else:
                    self.assertLessEqual(panel[3], height - ui.MARGIN)
            self.assertIn((640, 480), raised)
            self.assertNotIn((1600, 900), raised)
            lines, _ = ui.panel_lines(box)
            with self.assertLogs("ui", level="DEBUG") as logs:
                ui.ControlUI().build(box, atlas, 1100, 750)
            self.assertTrue(any("body panel for Sun leaves out its last" in line and "1100x750" in line
                                and "kept above the status box" in line for line in logs.output))
            kept, hidden = ui.fit_lines(atlas, lines, 20, 400.0)
            self.assertEqual((len(kept), hidden), (20, len(lines) - 19))
            self.assertEqual(kept[:19], lines[:19])
            self.assertEqual(kept[-1], f"+ {hidden} more lines (make the window taller)")
            self.assertEqual(ui.fit_lines(atlas, lines, 20, 150.0)[0][-1], f"+ {hidden} more lines")
            self.assertEqual(ui.fit_lines(atlas, lines, len(lines), 400.0), (lines, 0))
        finally:
            box.select(start, "test")
            self.explorer.sync_focus()

    def test_time_bar_buttons_change_speed_and_pause(self):
        time = self.explorer.sandbox.time
        start = time.speed_index
        self.click("faster")
        self.assertEqual(time.speed_index, start + 1)
        self.click("slower")
        self.assertEqual(time.speed_index, start)
        paused = time.paused
        self.click("pause")
        self.assertEqual(time.paused, not paused)
        self.assertEqual(self.button("pause").icon, "play" if time.paused else "pause")
        self.click("pause")
        self.assertEqual(time.paused, paused)
        self.assertEqual(time.direction, 1)

    def test_the_restart_button_asks_first_then_restarts_from_the_start(self):
        explorer = main.Explorer(self.ctx)
        try:
            self.frames(1, explorer=explorer)
            box = explorer.sandbox
            self.click("faster", explorer)
            self.frames(30, explorer=explorer)
            self.assertGreater(box.time.t, 1.0)
            self.assertFalse(self.button("restart", explorer).active)
            self.click("restart", explorer)
            self.assertIs(explorer.sandbox, box)
            self.assertTrue(self.button("restart", explorer).active)
            self.assertIn("click Restart again within 3 s to restart from 1 Jan 2025", box.message)
            self.click("restart", explorer)
            self.assertIsNot(explorer.sandbox, box)
            self.assertEqual(explorer.restarts, 1)
            self.assertTrue(explorer.sandbox.time.date_text().startswith("2025-01-01"))
            self.assertEqual(explorer.sandbox.time.rate, sandbox.DAY_S)
            self.assertFalse(self.button("restart", explorer).active)
            self.assertTrue(explorer.sandbox.message.startswith("restarted from 1 Jan 2025"))
        finally:
            explorer.sandbox.release()

    def test_a_disabled_button_does_nothing_and_says_why(self):
        time = self.explorer.sandbox.time
        before = time.speed_index
        time.speed_index = 0
        try:
            self.frames(1)
            slower = self.button("slower")
            self.assertFalse(slower.enabled)
            self.assertEqual(slower.reason, "already the slowest speed")
            self.click("slower")
            self.assertEqual(time.speed_index, 0)
        finally:
            time.speed_index = before

    def test_clicks_and_drags_on_the_bar_do_not_select_or_turn_the_camera(self):
        explorer = self.explorer
        selected = explorer.sandbox.selected
        yaw = explorer.camera.orbit.yaw
        x0, y0, x1, y1 = self.button("faster").rect
        xy = (x1 + 20.0, (y0 + y1) / 2.0)
        self.assertTrue(explorer.ui.contains(xy))
        self.assertIsNone(explorer.ui.button_at(xy))
        explorer.on_button(glfw.MOUSE_BUTTON_LEFT, True, xy)
        explorer.drag(60.0, 0.0)
        explorer.on_button(glfw.MOUSE_BUTTON_LEFT, False, xy)
        self.assertEqual(explorer.sandbox.selected, selected)
        self.assertEqual(explorer.camera.orbit.yaw, yaw)
        self.assertFalse(explorer.ui.captured)

    def test_body_panel_buttons_change_the_mass_and_delete(self):
        explorer = main.Explorer(self.ctx)
        try:
            box = explorer.sandbox
            box.time.speed_index = 0
            self.frames(1, explorer=explorer)
            self.assertFalse(self.button("delete", explorer).enabled)
            jupiter = box.index_of["Jupiter"]
            box.select(jupiter, "test")
            explorer.sync_focus()
            self.frames(1, explorer=explorer)
            gm = box.current_gm(jupiter)
            self.click("mass_up", explorer)
            self.assertAlmostEqual(box.current_gm(box.index_of["Jupiter"]) / gm, 10.0)
            self.click("mass_down", explorer)
            self.assertAlmostEqual(box.current_gm(box.index_of["Jupiter"]) / gm, 1.0)
            box.select(box.index_of["S/2009 S1"], "test")
            explorer.sync_focus()
            self.frames(1, explorer=explorer)
            self.assertFalse(self.button("mass_up", explorer).enabled)
            self.assertTrue(self.button("delete", explorer).enabled)
            box.select(box.index_of["Phobos"], "test")
            explorer.sync_focus()
            self.frames(1, explorer=explorer)
            self.click("delete", explorer)
            self.assertNotIn("Phobos", box.index_of)
            self.assertEqual(len(explorer.scene.bodies), 474)
            self.assertEqual(explorer.camera.body.name, "Mars")
            self.in_step(explorer)
        finally:
            explorer.sandbox.release()


class SunSurfaceTests(ProgramCase):
    def sun_patch(self, clock):
        self.explorer.clock = clock
        pixels = self.frames(1, dt=0.0).astype(float)
        return pixels[190:290, 150:250]

    def test_the_sun_surface_moves_in_real_time_and_f_turns_it_off(self):
        explorer = self.explorer
        box = explorer.sandbox
        start = box.selected
        try:
            box.select(box.index_of["Sun"], "test")
            explorer.sync_focus()
            explorer.camera.look_from(2.6 * 695700.0, yaw=0.3, pitch=0.2)
            explorer.camera.update(1.0)
            self.assertTrue(explorer.renderer.star_fx)
            a, b = self.sun_patch(10.0), self.sun_patch(14.0)
            self.assertGreater(float(a.mean()), 120.0)
            self.assertGreater(float(np.abs(a - b).mean()), 2.0)
            self.assertTrue(self.press(glfw.KEY_F))
            self.assertFalse(explorer.renderer.star_fx)
            self.assertIn("live surface, spots and flares off", box.message)
            c, d = self.sun_patch(10.0), self.sun_patch(14.0)
            np.testing.assert_array_equal(c, d)
            self.assertEqual(explorer.renderer.glow_gain(), 1.0)
        finally:
            if not explorer.renderer.star_fx:
                self.press(glfw.KEY_F)
            box.select(start, "test")
            explorer.sync_focus()

    def test_spots_darken_the_sun_where_they_are(self):
        explorer = self.explorer
        box = explorer.sandbox
        start = box.selected
        real = explorer.sunspots
        try:
            box.select(box.index_of["Sun"], "test")
            explorer.sync_focus()
            explorer.camera.look_from(2.6 * 695700.0, yaw=0.3, pitch=0.2)
            explorer.camera.update(1.0)
            explorer.sunspots = types.SimpleNamespace(spots=lambda when: [])
            plain = self.sun_patch(10.0)
            sun = explorer.scene.get("Sun")
            toward = np.asarray(explorer.camera.eye(), dtype=float)
            toward = sun.orientation(box.time.t)[:3, :3].T @ (toward / np.linalg.norm(toward))
            explorer.sunspots = types.SimpleNamespace(spots=lambda when: [(*toward, 0.8)])
            spotted = self.sun_patch(10.0)
            self.assertLess(float(spotted.mean()), 0.8 * float(plain.mean()))
        finally:
            explorer.sunspots = real
            box.select(start, "test")
            explorer.sync_focus()

    def test_a_cme_is_drawn_as_a_glowing_cap_around_the_sun(self):
        explorer = self.explorer
        box = explorer.sandbox
        start = box.selected
        try:
            box.select(box.index_of["Sun"], "test")
            explorer.sync_focus()
            explorer.camera.look_from(3.0e8, yaw=0.3, pitch=1.2)
            explorer.camera.update(1.0)
            plain = self.frames(1, dt=0.0).astype(float)
            real = explorer.activity.cmes
            explorer.activity.cmes = lambda when: [(np.array([1.0, 0.0, 0.0]), 1.0e8, 0.8, 1.0)]
            try:
                cloud = self.frames(1, dt=0.0).astype(float)
            finally:
                explorer.activity.cmes = real
            self.assertEqual(explorer.renderer.cmes_drawn, 1)
            self.assertGreater(float((cloud - plain).clip(min=0.0).sum()), 50000.0)
        finally:
            box.select(start, "test")
            explorer.sync_focus()

    def test_the_glow_flickers_a_little_and_flares_brighten_it(self):
        renderer = self.explorer.renderer
        gains = []
        for t in np.linspace(0.0, 30.0, 200):
            renderer.fx_time = float(t)
            gains.append(renderer.glow_gain())
        self.assertGreater(max(gains) - min(gains), 0.05)
        self.assertLess(max(abs(g - 1.0) for g in gains), sum(amp for amp, _, _ in render.GLOW_FLICKER) + 1e-9)
        renderer.set_solar([], (0.0, 1.0, 0.0, 1.0))
        try:
            self.assertGreater(renderer.glow_gain(), 1.0 + render.GLOW_FLARE_BOOST - 0.1)
        finally:
            renderer.set_solar([], (0.0, 0.0, 0.0, 0.0))


class RestartTests(ProgramCase):
    def state(self, explorer):
        box, renderer, camera = explorer.sandbox, explorer.renderer, explorer.camera
        return {
            "date": box.time.date_text(seconds=True), "rate": box.time.rate, "paused": box.time.paused,
            "direction": box.time.direction, "names": list(box.names), "selected": box.names[box.selected],
            "focus": camera.body.name, "distance": round(camera.target_dist, 3), "yaw": camera.orbit.yaw,
            "pitch": camera.orbit.pitch, "trails": box.trail_mode, "arrows": box.show_arrows,
            "panel": box.show_panel, "help": box.show_help, "rings": explorer.orbits.enabled,
            "small moons": explorer.show_small, "gamma": renderer.gamma, "falloff": renderer.falloff,
            "ring boost": renderer.ring_boost(), "depth demo": renderer.depth_demo,
            "sun surface": renderer.star_fx,
        }

    def test_r_twice_puts_everything_back_as_at_launch(self):
        explorer = main.Explorer(self.ctx)
        try:
            launch = self.state(explorer)
            positions = explorer.physics.local_positions().copy()
            gm = explorer.physics.gm.copy()
            self.frames(1, explorer=explorer)
            box = explorer.sandbox
            box.time.reverse()
            for _ in range(5):
                self.press(glfw.KEY_PERIOD, explorer=explorer)
            box.select(box.index_of["Earth"], "test")
            explorer.sync_focus()
            self.press(glfw.KEY_M, explorer=explorer)
            box.select(box.index_of["Phobos"], "test")
            explorer.sync_focus()
            self.press(glfw.KEY_DELETE, explorer=explorer)
            for key in (glfw.KEY_T, glfw.KEY_V, glfw.KEY_I, glfw.KEY_H, glfw.KEY_P, glfw.KEY_U, glfw.KEY_G,
                        glfw.KEY_L, glfw.KEY_O, glfw.KEY_Z, glfw.KEY_F):
                self.press(key, explorer=explorer)
            explorer.zoom(-4.0)
            explorer.drag(80.0, 20.0)
            self.frames(20, explorer=explorer)
            self.press(glfw.KEY_SPACE, explorer=explorer)
            changed = self.state(explorer)
            self.assertEqual(sorted(k for k in launch if launch[k] != changed[k]), sorted(launch))
            self.assertTrue(self.press(glfw.KEY_R, explorer=explorer))
            self.assertTrue(explorer.restart_armed())
            self.assertIs(explorer.sandbox, box)
            self.assertIn("press R or click Restart again within 3 s", box.message)
            self.assertTrue(self.press(glfw.KEY_R, explorer=explorer))
            self.assertIsNot(explorer.sandbox, box)
            self.assertFalse(explorer.restart_armed())
            self.assertEqual(self.state(explorer), launch)
            np.testing.assert_array_equal(explorer.physics.local_positions(), positions)
            np.testing.assert_array_equal(explorer.physics.gm, gm)
            self.assertEqual(len(explorer.scene.bodies), 475)
            self.in_step(explorer)
            self.frames(3, explorer=explorer)
            self.assertIn("restarted from 1 Jan 2025", explorer.sandbox.message)
        finally:
            explorer.sandbox.release()

    def test_restart_waits_three_seconds_for_the_second_press(self):
        explorer = self.explorer
        box = explorer.sandbox
        self.frames(1)
        self.assertTrue(self.press(glfw.KEY_R))
        self.assertTrue(self.press(glfw.KEY_R, repeat=True))
        self.assertTrue(explorer.restart_armed())
        self.assertIs(explorer.sandbox, box)
        self.frames(2, dt=1.0)
        self.assertTrue(explorer.restart_armed())
        self.frames(2, dt=1.0)
        self.assertFalse(explorer.restart_armed())
        self.assertEqual(box.message, "restart not confirmed; nothing changed")
        t = box.time.t
        self.press(glfw.KEY_R)
        self.assertIs(explorer.sandbox, box)
        self.assertEqual(box.time.t, t)
        self.frames(4, dt=1.0)
        self.assertIs(explorer.sandbox, box)
        self.assertFalse(box.on_key(glfw.KEY_R, glfw.PRESS))

    def test_a_failed_restart_keeps_the_running_simulation(self):
        explorer = self.explorer
        box = explorer.sandbox
        real = main.bodies.load_bodies

        def broken():
            raise OSError("test: data files missing")

        main.bodies.load_bodies = broken
        try:
            with self.assertLogs("main", level="ERROR") as logs:
                self.press(glfw.KEY_R)
                self.assertFalse(explorer.request_restart("test"))
        finally:
            main.bodies.load_bodies = real
        self.assertIs(explorer.sandbox, box)
        self.assertTrue(any("restart failed" in line for line in logs.output))
        self.assertIn("restart failed", box.message)
        self.frames(1)


class EventTests(ProgramCase):
    def test_deleted_bodies_keep_scene_and_sandbox_in_step(self):
        explorer = self.explorer
        box = explorer.sandbox
        self.press(glfw.KEY_SPACE)
        self.assertFalse(self.press(glfw.KEY_F1))
        self.assertFalse(self.press(glfw.KEY_F2))
        self.assertEqual(len(explorer.scene.bodies), 475)
        self.in_step(explorer)
        box.select(box.index_of["Phobos"], "test")
        explorer.sync_focus()
        self.press(glfw.KEY_DELETE)
        self.assertEqual(len(explorer.scene.bodies), 474)
        self.assertIsNone(explorer.scene.get("Phobos"))
        self.assertEqual(explorer.camera.body.name, "Mars")
        self.in_step(explorer)
        self.frames(2)
        box.select(box.index_of["Jupiter"], "test")
        explorer.sync_focus()
        moons = [body.name for body in explorer.scene.get("Jupiter").children]
        before = {name: explorer.scene.get(name).world.copy() for name in moons}
        self.press(glfw.KEY_X)
        self.assertIsNone(explorer.scene.get("Jupiter"))
        self.assertGreater(len(moons), 90)
        for name in moons:
            self.assertEqual(explorer.scene.get(name).parent.name, "Sun")
            np.testing.assert_allclose(explorer.scene.get(name).world, before[name], rtol=0, atol=1e-3)
        self.in_step(explorer)
        self.press(glfw.KEY_SPACE)
        self.frames(5)
        self.in_step(explorer)
        self.press(glfw.KEY_HOME)
        self.assertFalse(box.delete_selected())
        self.assertEqual(len(explorer.scene.bodies), 473)
        box.select(box.index_of["Earth"], "test")
        self.press(glfw.KEY_DELETE)
        self.assertEqual(explorer.scene.get("Moon").parent.name, "Sun")
        self.frames(1)
        self.assertIsNone(explorer.scene.get("Moon").lock_frame())
        self.assertIsNone(explorer.scene.get("Io").lock_frame())
        self.assertIsNotNone(explorer.scene.get("Titan").lock_frame())
        with self.assertLogs("main", level="WARNING"):
            self.press(glfw.KEY_Z)
        self.assertFalse(explorer.renderer.depth_demo)
        self.frames(2)
        self.in_step(explorer)

    def test_mass_change_is_logged_and_changes_nothing_in_the_scene(self):
        explorer = self.explorer
        names = explorer.scene.names()
        with self.assertLogs("main", level="INFO") as caught:
            self.press(glfw.KEY_M)
        self.press(glfw.KEY_M, mods=glfw.MOD_SHIFT)
        self.assertTrue(any("GM" in record.getMessage() for record in caught.records))
        self.assertEqual(explorer.scene.names(), names)

    def test_event_that_cannot_be_followed_rebuilds_the_scene(self):
        explorer = self.explorer
        with self.assertLogs("main", level="ERROR"):
            explorer.on_sandbox_event({"type": "removed", "index": 3, "name": "Nobody"})
        self.in_step(explorer)
        with self.assertLogs("main", level="WARNING"):
            explorer.on_sandbox_event({"type": "renamed"})
        self.in_step(explorer)


class SolarEventTests(ProgramCase):
    def go_to(self, explorer, when):
        explorer.sandbox.time.t = (when - explorer.sandbox.time.start).total_seconds()

    def settled(self):
        explorer = main.Explorer(self.ctx)
        explorer.sandbox.time.speed_index = 0
        self.frames(24, dt=0.25, explorer=explorer)
        return explorer

    def test_event_messages_take_turns_of_2_s_and_only_the_newest_3_wait(self):
        explorer = self.settled()
        box = explorer.sandbox
        try:
            self.go_to(explorer, datetime(2026, 3, 1))
            with self.assertLogs("main", level="DEBUG") as logs:
                self.frames(1, explorer=explorer)
            skipped = [line for line in logs.output if "not shown on screen at this speed" in line]
            self.assertEqual(len(skipped), len(solar.FLARES) + len(solar.NOTES) - main.EVENT_QUEUE)
            texts, times = [box.message], [explorer.clock]
            while explorer.clock < times[0] + 3 * main.EVENT_MESSAGE_S + 1.0:
                self.frames(1, dt=0.25, explorer=explorer)
                if box.message != texts[-1]:
                    texts.append(box.message)
                    times.append(explorer.clock)
            self.assertEqual(len(texts), 3)
            self.assertTrue(texts[0].startswith("geomagnetic storm at Earth: Kp 8.67"), texts)
            self.assertTrue(texts[1].startswith("X1.0 flare from region 14366, 01 Feb 2026"), texts)
            self.assertTrue(texts[2].startswith("X2.8 flare from region 14366, 02 Feb 2026"), texts)
            for a, b in zip(times, times[1:]):
                self.assertGreaterEqual(b - a, main.EVENT_MESSAGE_S - 1e-9)
                self.assertLess(b - a, main.EVENT_MESSAGE_S + 0.3)
        finally:
            explorer.sandbox.release()

    def test_an_event_waits_until_a_key_message_has_been_read(self):
        explorer = self.settled()
        box = explorer.sandbox
        try:
            x51 = next(f for f in solar.FLARES if f.klass == "X5.1")
            self.go_to(explorer, x51.peak - timedelta(minutes=1))
            explorer.activity.previous = None
            self.frames(1, explorer=explorer)
            self.assertTrue(self.press(glfw.KEY_P, explorer=explorer))
            said_at = box.clock
            self.go_to(explorer, x51.peak + timedelta(minutes=1))
            self.frames(1, explorer=explorer)
            self.assertEqual(box.message, "orbit rings off")
            while box.message == "orbit rings off" and box.clock < said_at + sandbox.MESSAGE_SECONDS + 1.0:
                self.frames(1, dt=0.25, explorer=explorer)
            self.assertTrue(box.message.startswith("X5.1 flare from region 14274"), box.message)
            self.assertGreaterEqual(box.clock, said_at + sandbox.MESSAGE_SECONDS)
        finally:
            explorer.sandbox.release()

    def test_restart_forgets_waiting_messages(self):
        explorer = self.settled()
        try:
            self.go_to(explorer, datetime(2026, 3, 1))
            self.frames(1, explorer=explorer)
            self.assertEqual(len(explorer.events), main.EVENT_QUEUE - 1)
            self.press(glfw.KEY_R, explorer=explorer)
            self.assertTrue(self.press(glfw.KEY_R, explorer=explorer))
            self.assertEqual(len(explorer.events), 0)
            self.frames(12, dt=0.25, explorer=explorer)
            self.assertTrue(explorer.sandbox.message.startswith("restarted from 1 Jan 2025"), explorer.sandbox.message)
        finally:
            explorer.sandbox.release()

    def test_without_earth_the_cme_still_flies_out_past_1_au(self):
        explorer = main.Explorer(self.ctx)
        box = explorer.sandbox
        box.time.speed_index = 0
        try:
            box.select(box.index_of["Earth"], "test")
            explorer.sync_focus()
            self.assertTrue(self.press(glfw.KEY_DELETE, explorer=explorer))
            self.assertNotIn("Earth", box.names)
            cme = solar.CMES[0]
            self.go_to(explorer, cme.time21_5 - timedelta(hours=1))
            self.frames(1, explorer=explorer)
            radii = []
            for hours in range(2, 80, 6):
                self.go_to(explorer, cme.time21_5 + timedelta(hours=hours))
                self.frames(1, explorer=explorer)
                self.assertEqual(len(explorer.renderer.cmes), 1, hours)
                radii.append(explorer.renderer.cmes[0][1])
            self.assertTrue(all(b > a for a, b in zip(radii, radii[1:])), radii)
            self.assertIsNone(explorer.activity.reach[cme.name])
            self.go_to(explorer, cme.arrival)
            self.frames(1, explorer=explorer)
            self.assertAlmostEqual(explorer.renderer.cmes[0][1], solar.AU_KM, delta=50.0)
        finally:
            explorer.sandbox.release()

class SharpMapProgramTests(ProgramCase):
    def test_zooming_in_on_earth_brings_in_its_sharp_map(self):
        explorer = main.Explorer(self.ctx)
        box = explorer.sandbox
        try:
            box.time.speed_index = 0
            box.select(box.index_of["Earth"], "test")
            explorer.sync_focus()
            explorer.camera.look_from(1.3 * explorer.scene.get("Earth").radius_eq)
            sharp = explorer.renderer.sharp
            end = time.perf_counter() + 60.0
            self.frames(1, explorer=explorer)
            while "Earth" not in sharp.ready and "Earth" not in sharp.failed and time.perf_counter() < end:
                self.frames(1, explorer=explorer)
                time.sleep(0.05)
            self.assertIn("Earth", sharp.ready)
            self.assertEqual(sharp.ready["Earth"].size[0], min(assets.SHARP_WIDTH, render.max_texture_size(self.ctx)))
            self.frames(2, explorer=explorer)
            self.assertEqual(self.ctx.error, "GL_NO_ERROR")
        finally:
            explorer.sandbox.release()

class ScenarioTests(ProgramCase):
    def fresh(self):
        explorer = main.Explorer(self.ctx)
        self.frames(1, explorer=explorer)
        return explorer

    def test_the_sun_becomes_a_black_hole_of_the_same_mass(self):
        explorer = self.fresh()
        box = explorer.sandbox
        try:
            sun = box.index_of["Sun"]
            gm = box.current_gm(sun)
            earth = float(np.linalg.norm(box.local[box.index_of["Earth"]]))
            self.assertTrue(explorer.run_scenario("black_hole"))
            radius = sandbox.number(box.records[sun], "radius_eq")
            self.assertAlmostEqual(radius, 2.0 * gm / render.C_KM_S ** 2)
            self.assertAlmostEqual(radius, 2.95, delta=0.01)
            self.assertEqual((box.kinds[sun], box.current_gm(sun)), ("black hole", gm))
            self.assertEqual(explorer.scene.stars(), [])
            self.assertIsNone(ui.panel_lines(box)[1])
            self.assertFalse(ui.menu_state(box, "black_hole")[0])
            camera = explorer.camera
            self.assertIsNotNone(explorer.renderer.lens_for(explorer.scene, camera.origin(), camera.eye(), camera.view()))
            self.frames(20, explorer=explorer)
            self.assertAlmostEqual(float(np.linalg.norm(box.local[box.index_of["Earth"]])) / earth, 1.0, delta=0.01)
        finally:
            explorer.sandbox.release()

    def test_jupiter_becomes_a_twin_of_the_sun_and_swallows_its_moons(self):
        explorer = self.fresh()
        box = explorer.sandbox
        try:
            count = len(box.names)
            moons = list(box.parent_names).count("Jupiter")
            self.assertTrue(explorer.run_scenario("jupiter_star"))
            j = box.index_of["Jupiter"]
            self.assertEqual(len(box.names), count - moons)
            self.assertNotIn("Jupiter", list(box.parent_names))
            self.assertEqual(box.kinds[j], "star")
            self.assertEqual(box.current_gm(j), sandbox.number(box.records[box.index_of["Sun"]], "gm"))
            self.assertEqual([star.name for star in explorer.scene.stars()], ["Sun", "Jupiter"])
            self.assertIn(f"its {moons} moons", box.message)
            self.frames(5, explorer=explorer)
        finally:
            explorer.sandbox.release()

    def test_the_sun_doubles_then_vanishes(self):
        explorer = self.fresh()
        box = explorer.sandbox
        try:
            sun = box.index_of["Sun"]
            gm = box.current_gm(sun)
            self.assertTrue(explorer.run_scenario("sun_double"))
            self.assertAlmostEqual(box.current_gm(sun), 2.0 * gm)
            self.assertTrue(explorer.run_scenario("sun_vanishes"))
            self.assertEqual((box.kinds[sun], box.current_gm(sun)), ("vanished", 0.0))
            self.assertEqual(explorer.scene.stars(), [])
            self.assertFalse(ui.menu_state(box, "sun_double")[0])
            self.frames(5, explorer=explorer)
        finally:
            explorer.sandbox.release()

    def test_loais_presets_add_a_visitor_star_and_a_second_jupiter_and_original_removes_them(self):
        explorer = self.fresh()
        try:
            box = explorer.sandbox
            self.assertTrue(explorer.run_scenario("visitor_star"))
            star = box.index_of["Visitor star"]
            self.assertAlmostEqual(np.linalg.norm(box.local[star]) / sandbox.AU_KM, math.hypot(150.0, 20.0), delta=0.5)
            self.assertEqual(len(explorer.scene.stars()), 2)
            self.assertTrue(explorer.run_scenario("jupiter_planet"))
            planet = box.index_of["Jupiter-mass planet"]
            self.assertAlmostEqual(np.linalg.norm(box.local[planet]) / sandbox.AU_KM, 3.0, delta=0.01)
            self.frames(3, explorer=explorer)
            explorer.run_ui_action("original")
            self.assertEqual(len(explorer.sandbox.names), 475)
            self.assertNotIn("Visitor star", explorer.sandbox.index_of)
        finally:
            explorer.sandbox.release()

    def test_moons_of_a_heavier_jupiter_fall_in_and_are_swallowed_even_at_high_speed(self):
        explorer = self.fresh()
        box = explorer.sandbox
        try:
            jupiter = box.index_of["Jupiter"]
            gm = box.current_gm(jupiter)
            fallen = ["Metis", "Adrastea", "Amalthea", "Thebe", "Io", "Europa", "Ganymede"]
            extra = sum(box.current_gm(box.index_of[name]) or 0.0 for name in fallen)
            box.time.speed_index = sandbox.speed_index("1 week")
            box.select(jupiter, "test")
            box.scale_mass(10.0)
            self.frames(6, dt=0.1, explorer=explorer)
            self.assertEqual([name for name in fallen if name in box.index_of], [])
            self.assertIn("Callisto", box.index_of)
            self.assertAlmostEqual(box.current_gm(box.index_of["Jupiter"]), 10.0 * gm + extra, delta=1.0)
        finally:
            explorer.sandbox.release()

    def test_a_black_holes_horizon_grows_with_its_mass(self):
        explorer = self.fresh()
        box = explorer.sandbox
        try:
            explorer.run_scenario("black_hole")
            before = sandbox.number(box.records[box.index_of["Sun"]], "radius_eq")
            explorer.run_scenario("sun_double")
            self.frames(1, explorer=explorer)
            sun = box.index_of["Sun"]
            self.assertAlmostEqual(sandbox.number(box.records[sun], "radius_eq") / before, 2.0, places=9)
            self.assertAlmostEqual(explorer.scene.get("Sun").radius_eq / before, 2.0, places=9)
        finally:
            explorer.sandbox.release()

    def test_the_lens_bends_light_at_the_suns_edge_by_nasas_value(self):
        explorer = self.fresh()
        box = explorer.sandbox
        try:
            explorer.run_scenario("black_hole")
            camera = explorer.camera
            origin, eye = camera.origin(), camera.eye()
            _, einstein, _ = explorer.renderer.lens_for(explorer.scene, origin, eye, camera.view())
            hole = explorer.scene.get("Sun")
            distance = float(np.linalg.norm(np.asarray(hole.world - origin, dtype=float) - eye))
            edge = sandbox.number(explorer.sun_record, "radius_eq")
            bend = math.degrees(einstein ** 2 * distance / edge) * 3600.0
            self.assertAlmostEqual(bend, render.LIMB_BENDING_ARCSEC, delta=0.005)
        finally:
            explorer.sandbox.release()

    def test_loais_presets_copy_the_loaded_records_whatever_the_sun_has_become(self):
        explorer = self.fresh()
        box = explorer.sandbox
        try:
            explorer.run_scenario("black_hole")
            self.assertTrue(explorer.run_scenario("visitor_star"))
            star = box.index_of["Visitor star"]
            self.assertEqual(box.kinds[star], "star")
            self.assertEqual(sandbox.number(box.records[star], "radius_eq"), sandbox.number(explorer.sun_record, "radius_eq"))
            explorer.run_scenario("jupiter_star")
            self.assertTrue(explorer.run_scenario("jupiter_planet"))
            planet = box.index_of["Jupiter-mass planet"]
            self.assertEqual(box.kinds[planet], "planet")
            self.assertEqual(sandbox.number(box.records[planet], "radius_eq"),
                             sandbox.number(box.loaded["Jupiter"], "radius_eq"))
        finally:
            explorer.sandbox.release()

    def test_greyed_menu_items_say_why(self):
        explorer = self.fresh()
        box = explorer.sandbox
        try:
            self.assertEqual([ui.menu_state(box, name) for name in ui.MENU_ITEMS], [(True, "")] * len(ui.MENU_ITEMS))
            explorer.run_scenario("black_hole")
            self.assertEqual(ui.menu_state(box, "black_hole"), (False, "the Sun is already a black hole"))
            explorer.run_scenario("sun_vanishes")
            self.assertEqual(ui.menu_state(box, "sun_double"), (False, "the Sun has vanished"))
            self.assertEqual(ui.menu_state(box, "jupiter_planet"),
                             (False, "the Sun has vanished, so there is nothing for it to orbit"))
            self.assertEqual(ui.menu_state(box, "visitor_star"), (True, ""))
            box.select(box.index_of["Jupiter"], "test")
            box.delete_selected()
            self.assertEqual(ui.menu_state(box, "jupiter_star"), (False, "Jupiter has been deleted"))
            explorer.run_ui_action("original")
            self.assertEqual([ui.menu_state(explorer.sandbox, name)[0] for name in ui.MENU_ITEMS], [True] * len(ui.MENU_ITEMS))
        finally:
            explorer.sandbox.release()

    def test_scenarios_keep_the_view_but_the_black_hole_is_brought_into_sight(self):
        explorer = self.fresh()
        box = explorer.sandbox
        try:
            box.select(box.index_of["Earth"], "test")
            explorer.sync_focus()
            explorer.camera.look_from(1.0e6, yaw=0.2, pitch=0.3)
            for name in ("jupiter_star", "sun_double", "jupiter_planet"):
                box.select(box.index_of["Earth"], "test")
                explorer.sync_focus()
                explorer.run_scenario(name)
                if name != "jupiter_planet":
                    self.assertEqual((explorer.camera.body.name, explorer.camera.orbit.dist), ("Earth", 1.0e6), name)
            self.assertEqual(explorer.camera.body.name, "Jupiter-mass planet")
            explorer.run_scenario("black_hole")
            sun = explorer.scene.get("Sun")
            self.assertIs(explorer.camera.body, sun)
            self.assertAlmostEqual(explorer.camera.orbit.dist, render.HOLE_VIEW_RADII * sun.radius_eq)
            self.assertIn(f"seen from {explorer.camera.orbit.dist:.0f} km", box.message)
            self.frames(2, explorer=explorer)
            self.assertIs(explorer.camera.body, explorer.scene.get("Sun"))
        finally:
            explorer.sandbox.release()

    def test_the_black_hole_shows_the_light_bending_formula_for_the_camera(self):
        explorer = self.fresh()
        box = explorer.sandbox
        try:
            explorer.run_scenario("black_hole")
            self.frames(1, explorer=explorer)
            info = explorer.ui.formula
            self.assertEqual((info["title"], info["drawn"]), ("Light bending", True))
            lines = [payload for _, payload in info["lines"]]
            self.assertIn("bend angle = 4GM/(c\u00b2 r) = 2R/r radians", lines)
            self.assertIn("Einstein ring: 2 sqrt(2R/D) = 40.5\u00b0 across", lines)
            self.assertIn("R = 2.953 km (horizon); D = 47.3 km (you)", lines)
            self.assertEqual(lines[-1], holeview.SOURCE)
            panel, header = ui.panel_lines(box)
            self.assertIsNone(header)
            self.assertEqual(panel, [ui.HOLE_ROTATION if line.startswith("rotation period:") else line
                                     for line in box.info_lines()])
            hole = explorer.scene.get("Sun")
            explorer.camera.look_from(4.0 * hole.radius_eq)
            self.frames(1, explorer=explorer)
            lines = [payload for _, payload in explorer.ui.formula["lines"]]
            self.assertIn("Einstein ring: 2 sqrt(2R/D) = 81.0\u00b0 across", lines)
            self.assertIn("R = 2.953 km (horizon); D = 11.8 km (you)", lines)
            explorer.run_scenario("sun_double")
            self.frames(1, explorer=explorer)
            hole = explorer.scene.get("Sun")
            lines = [payload for _, payload in explorer.ui.formula["lines"]]
            self.assertIn(f"R = {hud.sci(hole.radius_eq, 4)} km (horizon); D = {hud.sci(explorer.hole_here(hole), 3)} km (you)",
                          lines)
            self.assertIn("R = 5.907 km (horizon)", "\n".join(lines))
            self.assertNotIn("hole marks", explorer.renderer.extras_failed)
            self.assertEqual(self.ctx.error, "GL_NO_ERROR")
            box.select(box.index_of["Earth"], "test")
            explorer.sync_focus()
            self.frames(1, explorer=explorer)
            self.assertIsNone(explorer.ui.formula)
            self.assertIsNone(explorer.ui.formula_rect)
            self.assertTrue(explorer.has_black_hole())
            self.assertEqual(explorer.renderer.hole_labels, [])
        finally:
            explorer.sandbox.release()

    def test_the_camera_comes_as_close_to_a_black_hole_as_to_any_other_body(self):
        explorer = self.fresh()
        try:
            explorer.run_scenario("black_hole")
            hole = explorer.scene.get("Sun")
            explorer.camera.look_from(0.5 * hole.radius_eq)
            self.frames(2, explorer=explorer)
            self.assertAlmostEqual(explorer.camera.orbit.dist, 1.2 * hole.radius_eq)
            camera = explorer.camera
            _, ring, disc = explorer.renderer.lens_for(explorer.scene, camera.origin(), camera.eye(), camera.view())
            self.assertAlmostEqual(ring, math.sqrt(2.0 / 1.2), places=9)
            self.assertAlmostEqual(disc, math.asin(1.0 / 1.2), places=9)
            self.assertNotIn("hole marks", explorer.renderer.extras_failed)
            self.assertFalse(hasattr(render, "HOLE_VIEW_MIN_RADII"))
        finally:
            explorer.sandbox.release()

    def test_the_black_holes_panel_does_not_give_it_the_suns_rotation(self):
        explorer = self.fresh()
        box = explorer.sandbox
        try:
            box.select(box.index_of["Sun"], "test")
            before, _ = ui.panel_lines(box)
            spin = [line for line in before if line.startswith("rotation period:")]
            self.assertEqual(len(spin), 1)
            self.assertIn(" h (", spin[0])
            explorer.run_scenario("black_hole")
            self.frames(1, explorer=explorer)
            lines, header = ui.panel_lines(box)
            self.assertIsNone(header)
            self.assertEqual([line for line in lines if line.startswith("rotation period:")],
                             ["rotation period: none (modelled as not rotating)"])
            self.assertEqual(len(lines), len(box.info_lines()))
            self.assertEqual([c for c in ui.HOLE_ROTATION if c not in hud.CHARSET], [])
            explorer.run_ui_action("original")
            self.frames(1, explorer=explorer)
            box = explorer.sandbox
            box.select(box.index_of["Sun"], "test")
            again, _ = ui.panel_lines(box)
            self.assertEqual([line for line in again if line.startswith("rotation period:")], spin)
        finally:
            explorer.sandbox.release()

    def test_the_camera_steps_back_when_a_black_hole_grows_past_it(self):
        explorer = self.fresh()
        try:
            explorer.run_scenario("black_hole")
            self.frames(2, explorer=explorer)
            camera = explorer.camera
            before = explorer.scene.get("Sun").radius_eq
            start = render.HOLE_VIEW_RADII * before
            self.assertAlmostEqual(camera.orbit.dist, start)
            with self.assertLogs("render", level="INFO") as logs:
                logging.getLogger("render").info("the mass goes up ten times")
                self.press(glfw.KEY_M, explorer=explorer)
                self.frames(1, explorer=explorer)
            self.assertAlmostEqual(explorer.scene.get("Sun").radius_eq / before, 10.0, places=9)
            self.assertAlmostEqual(camera.orbit.dist, start)
            self.assertFalse(any("camera moved back" in line for line in logs.output))
            with self.assertLogs("render", level="INFO") as logs:
                self.press(glfw.KEY_M, explorer=explorer)
                self.frames(1, explorer=explorer)
            hole = explorer.scene.get("Sun")
            self.assertAlmostEqual(hole.radius_eq / before, 100.0, places=7)
            self.assertLess(start, hole.radius_eq)
            self.assertAlmostEqual(camera.orbit.dist, 1.2 * hole.radius_eq)
            self.assertAlmostEqual(camera.target_dist, 1.2 * hole.radius_eq)
            moved = [line for line in logs.output if "camera moved back" in line]
            self.assertEqual(len(moved), 1)
            self.assertIn("Sun has grown", moved[0])
            hint = "Sun grew past the camera, so the view moved back; scroll to zoom out"
            self.assertEqual([text for text in list(explorer.events) + [explorer.sandbox.message] if text == hint], [hint])
            self.assertEqual([c for c in hint if c not in hud.CHARSET], [])
            _, ring, disc = explorer.renderer.lens_for(explorer.scene, camera.origin(), camera.eye(), camera.view())
            self.assertAlmostEqual(disc, math.asin(1.0 / 1.2), places=9)
            lines = [payload for _, payload in explorer.ui.formula["lines"]]
            self.assertNotIn("(no ring is seen from inside the horizon)", lines)
            self.assertIn(f"R = {hud.sci(hole.radius_eq, 4)} km (horizon); D = {hud.sci(1.2 * hole.radius_eq, 3)} km (you)",
                          lines)
            with self.assertLogs("render", level="INFO") as logs:
                logging.getLogger("render").info("three more frames")
                self.frames(3, explorer=explorer)
            self.assertFalse(any("camera moved back" in line for line in logs.output))
            self.assertAlmostEqual(camera.orbit.dist, 1.2 * hole.radius_eq)
            camera.zoom(-40.0)
            self.frames(30, explorer=explorer)
            self.assertGreater(camera.orbit.dist, 10.0 * hole.radius_eq)
            self.assertFalse(camera.keep_outside())
        finally:
            explorer.sandbox.release()

    def test_the_camera_steps_back_when_jupiter_becomes_a_star_around_it(self):
        explorer = self.fresh()
        box = explorer.sandbox
        try:
            box.select(box.index_of["Jupiter"], "test")
            explorer.camera.focus(explorer.scene.get("Jupiter"))
            self.frames(1, explorer=explorer)
            camera = explorer.camera
            near = render.SIZED_VIEW_RADII * explorer.scene.get("Jupiter").radius_eq
            self.assertIs(camera.body, explorer.scene.get("Jupiter"))
            self.assertAlmostEqual(camera.orbit.dist, near)
            with self.assertLogs("render", level="INFO") as logs:
                self.assertTrue(explorer.run_scenario("jupiter_star"))
                explorer.update(0.0)
            star = explorer.scene.get("Jupiter")
            self.assertIs(camera.body, star)
            self.assertGreater(star.radius_eq, near)
            self.assertAlmostEqual(camera.orbit.dist, 1.2 * star.radius_eq)
            self.assertTrue(any("camera moved back" in line and "Jupiter has grown" in line for line in logs.output))
            self.frames(3, explorer=explorer)
            self.assertAlmostEqual(camera.orbit.dist, 1.2 * star.radius_eq)
        finally:
            explorer.sandbox.release()

    def test_twice_the_suns_mass_can_be_sped_up_after_the_moon_has_left_the_earth(self):
        explorer = self.fresh()
        box = explorer.sandbox
        try:
            self.assertTrue(explorer.run_scenario("sun_double"))
            box.time.speed_index = sandbox.speed_index("1 month")
            for _ in range(360):
                explorer.update(4.0 / 60.0)
            sun, earth, moon = (box.index_of[name] for name in ("Sun", "Earth", "Moon"))
            self.assertEqual(box.parent_names[moon], "Earth")
            box.time.speed_index = sandbox.speed_index("10 years")
            with warnings.catch_warnings():
                warnings.simplefilter("error", RuntimeWarning)
                with self.assertNoLogs("kepler", level="WARNING"):
                    for _ in range(360):
                        explorer.update(1.0 / 60.0)
                        self.assertTrue(np.isfinite(box.world).all())
                        self.assertLess(float(np.linalg.norm(box.world[moon] - box.world[sun])), 3.0 * sandbox.AU_KM)
                        self.assertLess(float(np.linalg.norm(box.world[earth] - box.world[sun])), 3.0 * sandbox.AU_KM)
            self.assertTrue(box.rails[earth] and box.rails[moon])
            bound = math.isfinite(float(kepler.period(box.local[moon], explorer.physics.local_velocities()[moon],
                                                      box.current_gm(earth) + box.current_gm(moon))[0]))
            self.assertEqual(explorer.physics.adrift.get("Moon"), None if bound else "Sun")
            self.in_step(explorer)
            self.frames(1, explorer=explorer)
        finally:
            explorer.sandbox.release()

    def test_the_scenario_frames_the_whole_einstein_ring_in_the_default_window(self):
        defaults = inspect.signature(main.App.__init__).parameters
        width, height = defaults["width"].default, defaults["height"].default
        self.assertEqual((width, height), (1100, 750))
        explorer = self.fresh()
        try:
            explorer.run_scenario("black_hole")
            hole = explorer.scene.get("Sun")
            self.assertAlmostEqual(explorer.camera.orbit.dist, render.HOLE_VIEW_RADII * hole.radius_eq)
            box = explorer.sandbox
            box.message = ""
            per_radian = 0.5 * height / math.tan(math.radians(render.FOV) / 2.0)
            ring_px = math.tan(blackhole.einstein_angle(hole.radius_eq, explorer.camera.orbit.dist)) * per_radian
            self.assertGreater(height / 2.0 - ring_px, ui.MARGIN + ui.BAR_H + ui.GAP)
            self.assertLess(height / 2.0 + ring_px, height - ui.MARGIN - 4.0 * hud.FONT_PX)
            self.assertGreater(2.0 * ring_px, 0.75 * height)
        finally:
            explorer.sandbox.release()

    def test_crash_course_needs_a_pass_or_a_hit_within_the_frame(self):
        r = np.array([[100000.0, 0.0, 0.0], [100000.0, 0.0, 0.0], [100000.0, 0.0, 0.0]])
        v = np.array([[0.1, 2.0, 0.0], [-0.1, 2.0, 0.0], [0.0, 40.0, 0.0]])
        mu = np.full(3, 1.267e8)
        fresh = np.zeros(3, dtype=bool)
        hit, closing = main.crash_course(r, v, mu, 71492.0, 60.0, fresh)
        self.assertEqual((list(hit), list(closing)), ([False, False, False], [False, True, False]))
        hit, _ = main.crash_course(r, v, mu, 71492.0, 60.0, np.ones(3, dtype=bool))
        self.assertEqual(list(hit), [True, False, False])
        hit, _ = main.crash_course(r, v, mu, 71492.0, 1e6, fresh)
        self.assertEqual(list(hit), [False, True, False])


class LightBendingTests(ProgramCase):
    BIG = (1280, 720)

    def hole(self):
        explorer = main.Explorer(self.ctx)
        self.frames(1, explorer=explorer)
        explorer.run_scenario("black_hole")
        self.frames(1, explorer=explorer)
        return explorer

    def bent(self, explorer):
        camera = explorer.camera
        return explorer.renderer.lens_for(explorer.scene, camera.origin(), camera.eye(), camera.view())

    def test_the_black_hole_bends_the_sky_and_labels_its_ring_with_no_steps_to_click_through(self):
        explorer = self.hole()
        try:
            self.assertEqual([button.name for button in explorer.ui.buttons if "formula" in button.name], [])
            self.assertEqual([name for name in ui.ACTIONS if "formula" in name], [])
            self.assertNotIn(glfw.KEY_B, main.ENGINE_KEYS.values())
            self.assertFalse(any(label.startswith("B") for label, _ in main.ENGINE_HELP))
            self.assertFalse(hasattr(explorer, "hole_view") or hasattr(explorer, "hole_clock_lag"))
            self.assertFalse(hasattr(explorer.renderer, "hole_view"))
            direction, ring, disc = self.bent(explorer)
            self.assertAlmostEqual(ring, blackhole.einstein_angle(1.0, render.HOLE_VIEW_RADII), places=9)
            self.assertAlmostEqual(disc, math.asin(1.0 / render.HOLE_VIEW_RADII), places=9)
            np.testing.assert_allclose(direction, (0.0, 0.0, -1.0), atol=1e-9)
            (x, y, text, colour, align), = explorer.renderer.hole_labels
            self.assertEqual((text, align, tuple(colour)), ("Einstein ring", "left", holeview.EINSTEIN))
            self.assertIs(explorer.ui.hole_labels, explorer.renderer.hole_labels)
            width, height = support.SIZE
            per_radian = 0.5 * height / math.tan(math.radians(render.FOV) / 2.0)
            self.assertAlmostEqual(x, width / 2.0 - per_radian * math.tan(ring), delta=0.5)
            self.assertAlmostEqual(y, height / 2.0, delta=0.5)
            under = explorer.ui.formula_rect
            self.assertTrue(under[0] < x + ui.LABEL_GAP < under[2] and under[1] < y < under[3])
            self.assertEqual(explorer.ui.label_rects, [])
            said = explorer.sandbox.message
            self.press(glfw.KEY_B, explorer=explorer)
            self.press(glfw.KEY_B, glfw.MOD_SHIFT, explorer=explorer)
            self.assertEqual(explorer.sandbox.message, said)
            self.assertAlmostEqual(explorer.camera.orbit.dist, render.HOLE_VIEW_RADII * explorer.scene.get("Sun").radius_eq)
        finally:
            explorer.sandbox.release()

    def test_p_hides_the_ring_and_the_box_says_how_to_bring_it_back(self):
        explorer = self.hole()
        try:
            box = explorer.sandbox
            self.assertEqual(len(explorer.renderer.hole_labels), 1)
            self.press(glfw.KEY_P, explorer=explorer)
            self.assertEqual(box.message, "orbit rings and the Einstein ring off")
            self.frames(1, explorer=explorer)
            self.assertEqual((explorer.renderer.hole_labels, explorer.ui.hole_labels, explorer.ui.label_rects), ([], [], []))
            self.assertFalse(explorer.ui.formula["drawn"])
            atlas = explorer.ui.hud.atlas
            body, _ = explorer.ui.formula_rows(atlas, explorer.ui.formula, 400.0)
            self.assertEqual(body[-1][0][0], "The ring is off: press P to show it.")
            self.assertIsNotNone(self.bent(explorer))
            self.press(glfw.KEY_P, explorer=explorer)
            self.assertEqual(box.message, "orbit rings and the Einstein ring on")
            self.frames(1, explorer=explorer)
            self.assertTrue(explorer.ui.formula["drawn"])
            self.assertEqual(len(explorer.renderer.hole_labels), 1)
            body, _ = explorer.ui.formula_rows(atlas, explorer.ui.formula, 400.0)
            self.assertNotIn("The ring is off", body[-1][0][0])
            explorer.run_ui_action("original")
            self.press(glfw.KEY_P, explorer=explorer)
            self.assertEqual(explorer.sandbox.message, "orbit rings off")
        finally:
            explorer.sandbox.release()

    def test_a_failed_ring_is_switched_off_and_logged_and_the_sky_stays_bent(self):
        explorer = self.hole()
        try:
            with mock.patch.object(holeview, "marks", side_effect=RuntimeError("test")):
                with self.assertLogs("render", level="ERROR") as logs:
                    self.frames(1, explorer=explorer)
            self.assertIn("the black hole's Einstein ring failed to draw; it is off from now on", logs.output[0])
            self.assertIn("hole marks", explorer.renderer.extras_failed)
            with self.assertNoLogs("render", level="ERROR"):
                self.frames(1, explorer=explorer)
            self.assertEqual(explorer.renderer.hole_labels, [])
            self.assertEqual(explorer.ui.formula["title"], "Light bending")
            self.assertIsNotNone(self.bent(explorer))
        finally:
            explorer.sandbox.release()

    def test_a_failed_box_is_left_out_and_logged_and_the_ring_stays(self):
        explorer = self.hole()
        try:
            with mock.patch.object(holeview, "caption", side_effect=ZeroDivisionError("test")):
                with self.assertLogs("main", level="ERROR") as logs:
                    self.frames(2, explorer=explorer)
            self.assertEqual(len(logs.output), 1)
            self.assertIn("the black hole's light-bending box failed; it is left out from now on", logs.output[0])
            self.frames(1, explorer=explorer)
            self.assertIsNone(explorer.ui.formula)
            self.assertIsNone(explorer.ui.formula_rect)
            self.assertEqual(len(explorer.renderer.hole_labels), 1)
            explorer.run_ui_action("original")
            self.assertFalse(explorer.caption_failed)
        finally:
            explorer.sandbox.release()

    def test_the_ring_and_the_bent_sky_are_what_change_the_picture(self):
        explorer = self.hole()
        canvas = support.Canvas(self.ctx, self.BIG)
        try:
            explorer.sandbox.time.paused = True
            width, height = self.BIG
            covered = np.zeros((height, width), dtype=bool)

            def shoot():
                canvas.use()
                explorer.update(0.0)
                self.assertTrue(explorer.draw(self.BIG))
                self.assertEqual(self.ctx.error, "GL_NO_ERROR")
                rects = explorer.ui.panels + explorer.ui.label_rects
                rects = rects + ([explorer.ui.fps_rect] if explorer.ui.fps_rect else [])
                for x0, y0, x1, y1 in rects:
                    covered[max(int(y0) - 2, 0):int(math.ceil(y1)) + 2, max(int(x0) - 2, 0):int(math.ceil(x1)) + 2] = True
                return canvas.pixels()

            normal = shoot()
            (label,) = explorer.ui.label_rects
            for panel in explorer.ui.panels + [explorer.ui.fps_rect]:
                self.assertFalse(panel is not None and label[0] < panel[2] and panel[0] < label[2]
                                 and label[1] < panel[3] and panel[1] < label[3])
            again = shoot()
            explorer.renderer.extras_failed.add("hole marks")
            no_ring = shoot()
            explorer.renderer.extras_failed.discard("hole marks")
            with mock.patch.object(holeview, "lens", return_value=None):
                flat_sky = shoot()
            status = ui.status_box(explorer.sandbox, explorer.ui.hud.atlas, width, height)
            covered[int(status[1]) - 2:, :int(math.ceil(status[2])) + 2] = True
            self.assertLess(covered.mean(), 0.6)

            def differing(a, b):
                return (np.abs(a - b).max(axis=2) > 24) & ~covered

            self.assertEqual(int(differing(normal, again).sum()), 0)
            ring_only = differing(normal, no_ring)
            self.assertGreater(int(ring_only.sum()), 1000)
            per_radian = 0.5 * height / math.tan(math.radians(render.FOV) / 2.0)
            ring_px = math.tan(blackhole.einstein_angle(1.0, render.HOLE_VIEW_RADII)) * per_radian
            hole_px = math.tan(math.asin(1.0 / render.HOLE_VIEW_RADII)) * per_radian
            ys, xs = np.nonzero(ring_only)
            from_centre = np.hypot(xs + 0.5 - width / 2.0, ys + 0.5 - height / 2.0)
            on_ring = np.abs(from_centre - ring_px) < 4.0
            on_outline = np.abs(from_centre - hole_px) < 4.0
            self.assertTrue((on_ring | on_outline).all())
            self.assertGreater(int(on_ring.sum()), 800)
            green = normal[ys[on_ring], xs[on_ring]]
            self.assertGreater(float(np.mean(green[:, 1] > np.maximum(green[:, 0], green[:, 2]))), 0.9)
            self.assertGreater(int(differing(normal, flat_sky).sum()), 20000)
            inside = slice(height // 2 - 30, height // 2 - 22), slice(width // 2 - 20, width // 2 - 12)
            self.assertEqual((int(normal[inside].max()), int(flat_sky[inside].max())), (0, 0))
            self.assertNotIn("hole marks", explorer.renderer.extras_failed)
        finally:
            canvas.release()
            self.canvas.use()
            explorer.sandbox.release()


class BendingBoxTests(ProgramCase):
    def setUp(self):
        self.atlas = hud.GlyphAtlas(hud.FONT_PX)
        self.r_s = blackhole.horizon_km(1.32712440018e11)
        self.here = render.HOLE_VIEW_RADII * self.r_s
        self.rows = 1 + len(holeview.caption(self.r_s, self.here)["lines"])

    def controls(self):
        controls = ui.ControlUI()
        controls.formula = holeview.caption(self.r_s, self.here)
        return controls

    def test_words_wrap_onto_rows_that_fit(self):
        atlas = self.atlas
        text = "light passing a mass bends by 4GM/(c\u00b2 r), so a star right behind it becomes a ring"
        rows = ui.wrap(atlas, text, 300.0)
        self.assertGreater(len(rows), 1)
        self.assertEqual(" ".join(rows), text)
        self.assertTrue(all(atlas.text_width(row) <= 300.0 for row in rows))
        self.assertEqual(ui.wrap(atlas, text, 5000.0), [text])
        self.assertEqual(ui.wrap(atlas, "", 300.0), [])
        self.assertEqual(ui.wrap(atlas, "unbreakable", 10.0), ["unbreakable"])

    def test_the_box_sits_under_vsync_clear_of_the_panel_and_the_status_box(self):
        box = self.explorer.sandbox
        start = box.selected
        try:
            box.select(box.index_of["Sun"], "test")
            for width, height in ((1100, 750), (1600, 900), (1920, 1080), (640, 480)):
                controls = self.controls()
                controls.build(box, self.atlas, width, height)
                rect = controls.formula_rect
                where = f"{width}x{height}"
                self.assertIsNotNone(rect, where)
                self.assertIn(rect, controls.panels, where)
                buttons = {button.name: button for button in controls.buttons}
                self.assertEqual([name for name in buttons if "formula" in name], [], where)
                self.assertEqual((rect[0], rect[1]), (ui.MARGIN, buttons["vsync"].rect[3] + ui.GAP), where)
                self.assertLessEqual(rect[2], controls.body_rect[0] - ui.GAP, where)
                status = ui.status_box(box, self.atlas, width, height)
                self.assertLessEqual(rect[3], status[1] - ui.GAP, where)
                wide = min(max(ui.FORMULA_WIDTH_FRACTION * width, ui.FORMULA_MIN_W), ui.FORMULA_MAX_W)
                self.assertEqual(rect[2] - rect[0], round(wide), where)
                if (width, height) != (640, 480):
                    self.assertEqual(controls._formula_cut[0], (), where)
                    body, sources = controls.formula_rows(self.atlas, controls.formula, rect[2] - rect[0] - 2 * ui.PAD)
                    self.assertEqual(rect[3] - rect[1], 2 * ui.PAD + (len(body) + len(sources)) * self.atlas.line_height,
                                     where)
                    self.assertGreaterEqual(len(body) + len(sources), self.rows, where)
                    self.assertTrue(controls.contains((rect[0] + 5, rect[1] + 5)), where)
                    self.assertIsNone(controls.button_at((rect[0] + 5, rect[1] + 5)), where)
        finally:
            box.select(start, "test")

    def test_a_small_window_leaves_out_the_source_then_lines_and_says_so_in_the_log(self):
        box = self.explorer.sandbox
        start = box.selected
        try:
            box.select(box.index_of["Sun"], "test")
            controls = self.controls()
            wide, line = 5000.0, self.atlas.line_height
            body, sources, left_out = controls.formula_fit(self.atlas, controls.formula, wide, 2000.0)
            self.assertEqual((len(body), len(sources), left_out), (self.rows - 1, 1, []))
            body, sources, left_out = controls.formula_fit(self.atlas, controls.formula, wide, (self.rows - 1) * line)
            self.assertEqual((len(body), sources, left_out), (self.rows - 1, [], ["the source line"]))
            body, sources, left_out = controls.formula_fit(self.atlas, controls.formula, wide, 2.5 * line)
            self.assertEqual((len(body), sources), (2, []))
            self.assertEqual(left_out, ["the source line", f"{self.rows - 3} lines of text"])
            cut = hidden = None
            for height in range(600, 100, -10):
                with self.assertLogs("ui", level="DEBUG") as logs:
                    logging.getLogger("ui").debug("a %d px tall window", height)
                    controls.build(box, self.atlas, 640, height)
                if controls.formula_rect is None:
                    hidden = (height, logs.output)
                    break
                status = ui.status_box(box, self.atlas, 640, height)
                self.assertLessEqual(controls.formula_rect[3], status[1] - ui.GAP, height)
                if cut is None and controls._formula_cut[0]:
                    cut = (height, logs.output)
            self.assertIsNotNone(cut)
            self.assertTrue(any("the black hole's Light bending box leaves out the source line" in line
                                and f"in a 640x{cut[0]} window" in line for line in cut[1]))
            self.assertIsNotNone(hidden)
            self.assertLess(hidden[0], cut[0])
            self.assertTrue(any(f"no room for the black hole's Light bending box in a 640x{hidden[0]} window" in line
                                for line in hidden[1]))
        finally:
            box.select(start, "test")

    def test_the_box_gives_way_to_the_menu_and_the_help_list(self):
        box = self.explorer.sandbox
        start = box.selected
        try:
            box.select(box.index_of["Sun"], "test")
            controls = self.controls()
            controls.build(box, self.atlas, 1100, 750)
            self.assertIsNotNone(controls.formula_rect)
            controls.menu_open = True
            controls.build(box, self.atlas, 1100, 750)
            self.assertIsNone(controls.formula_rect)
            controls.menu_open = False
            box.show_help = True
            controls.build(box, self.atlas, 1100, 750)
            self.assertIsNone(controls.formula_rect)
            box.show_help = False
            controls.formula = None
            controls.build(box, self.atlas, 1100, 750)
            self.assertIsNone(controls.formula_rect)
        finally:
            box.show_help = False
            box.select(start, "test")

    def test_a_broken_box_does_not_take_the_other_controls_with_it(self):
        box = self.explorer.sandbox
        start = box.selected
        try:
            box.select(box.index_of["Sun"], "test")
            controls = self.controls()
            controls.hole_labels = [(400.0, 300.0, "a label", (1.0, 1.0, 1.0, 1.0), "right")]
            with mock.patch.object(controls, "formula_rows", side_effect=RuntimeError("test")):
                with self.assertLogs("ui", level="ERROR") as logs:
                    controls.build(box, self.atlas, 1100, 750)
            self.assertIn("the black hole formula box failed and is off from now on", logs.output[0])
            self.assertEqual(controls.broken, {"black hole formula box"})
            self.assertIsNone(controls.formula_rect)
            names = [button.name for button in controls.buttons]
            for name in ("pause", "faster", "slower", "restart", "scenarios", "vsync"):
                self.assertIn(name, names)
            self.assertEqual(len(controls.label_rects), 1)
            with self.assertNoLogs("ui", level="ERROR"):
                controls.build(box, self.atlas, 1100, 750)
            self.assertIsNone(controls.formula_rect)
            controls = self.controls()
            controls.hole_labels = [("not a number", 300.0, "a label", (1.0, 1.0, 1.0, 1.0), "right")]
            with self.assertLogs("ui", level="ERROR") as logs:
                controls.build(box, self.atlas, 1100, 750)
            self.assertIn("the black hole labels failed and is off from now on", logs.output[0])
            self.assertIsNotNone(controls.formula_rect)
            self.assertIn(controls.formula_rect, controls.panels)
            self.assertEqual(controls.label_rects, [])
            self.assertEqual(controls.broken, {"black hole labels"})
        finally:
            box.select(start, "test")

    def test_a_label_is_left_out_where_a_panel_the_status_box_or_the_frame_rate_would_cover_it(self):
        box = self.explorer.sandbox
        start = box.selected
        green = holeview.EINSTEIN

        def centre(rect):
            return (rect[0] + rect[2]) / 2.0, (rect[1] + rect[3]) / 2.0

        try:
            box.select(box.index_of["Sun"], "test")
            controls = self.controls()
            controls.fps = 60.0
            controls.build(box, self.atlas, 1100, 750)
            status = ui.status_box(box, self.atlas, 1100, 750)
            taken = controls.panels + [controls.fps_rect, status]
            self.assertIn(controls.formula_rect, taken)
            self.assertIn(controls.body_rect, taken)
            self.assertNotIn(None, taken)
            free = (controls.formula_rect[2] + 30.0, controls.formula_rect[3] + 150.0)
            reach = self.atlas.text_width("Einstein ring") + 2 * ui.LABEL_PAD + ui.LABEL_GAP
            for rect in taken:
                self.assertFalse(rect[0] < free[0] + reach and free[0] < rect[2] and rect[1] < free[1] + 20
                                 and free[1] - 20 < rect[3])
            for rect in taken:
                controls.hole_labels = [centre(rect) + ("covered", green, "left")]
                controls.build(box, self.atlas, 1100, 750)
                self.assertEqual(controls.label_rects, [], rect)
            edge = controls.formula_rect
            controls.hole_labels = [(edge[2] - ui.LABEL_GAP - 3.0, edge[3] - 3.0, "half under the box", green, "left")]
            controls.build(box, self.atlas, 1100, 750)
            self.assertEqual(controls.label_rects, [])
            controls.hole_labels = [free + ("Einstein ring", green, "left")]
            rows = controls.build(box, self.atlas, 1100, 750)
            (rect,) = controls.label_rects
            self.assertEqual(rect[0], round(free[0] + ui.LABEL_GAP))
            np.testing.assert_allclose(rows[0][4:8], ui.LABEL_BOX, atol=1e-6)
            np.testing.assert_allclose(rows[0][0:2], rect[0:2], atol=1e-6)
            box.show_help = True
            controls.build(box, self.atlas, 1100, 750)
            self.assertEqual(controls.label_rects, [])
            box.show_help = False
            controls.menu_open = True
            controls.build(box, self.atlas, 1100, 750)
            self.assertEqual(len(controls.label_rects), 1)
            menu = [panel for panel in controls.panels if panel not in taken]
            self.assertEqual(len(menu), 1)
            controls.hole_labels = [centre(menu[0]) + ("under the menu", green, "left")]
            controls.build(box, self.atlas, 1100, 750)
            self.assertEqual(controls.label_rects, [])
        finally:
            box.show_help = False
            box.select(start, "test")

    def test_labels_keep_clear_of_each_other_and_of_the_window_edge(self):
        controls = ui.ControlUI()
        green = holeview.EINSTEIN
        controls.hole_labels = [(400.0, 300.0, "Einstein ring", green, "left"),
                                (404.0, 304.0, "hidden by the first", green, "left"),
                                (700.0, 500.0, "Einstein ring", green, "right"),
                                (30.0, 600.0, "no room on the left", green, "right"),
                                (600.0, 4.0, "kept inside", green, "left"),
                                (5000.0, 300.0, "far off screen", green, "left")]
        out = ui.UIBuilder(self.atlas)
        box = self.explorer.sandbox
        controls.world_labels(out, box, self.atlas, 1100, 750)
        rects = controls.label_rects
        self.assertEqual(len(rects), 4)
        height = self.atlas.line_height + 2
        wide = self.atlas.text_width("Einstein ring") + 2 * ui.LABEL_PAD
        self.assertEqual(rects[0], (round(400.0 + ui.LABEL_GAP), round(300.0 - height / 2.0),
                                    round(400.0 + ui.LABEL_GAP) + wide, round(300.0 - height / 2.0) + height))
        self.assertEqual(rects[1][2], round(700.0 - ui.LABEL_GAP - wide) + wide)
        self.assertEqual(rects[2][0], round(30.0 + ui.LABEL_GAP))
        self.assertEqual(rects[3][1], ui.MARGIN)
        for k, first in enumerate(rects):
            for second in rects[k + 1:]:
                self.assertFalse(first[0] < second[2] and second[0] < first[2] and first[1] < second[3]
                                 and second[1] < first[3])
        controls.hole_labels = []
        controls.world_labels(out, box, self.atlas, 1100, 750)
        self.assertEqual(controls.label_rects, [])


if __name__ == "__main__":
    unittest.main()
