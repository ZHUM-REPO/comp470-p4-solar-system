import logging
import types
import unittest

import glfw
import numpy as np

from engine_tests import support

import main
import sandbox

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
    glfw.KEY_A: "A",
    glfw.KEY_I: "I",
    glfw.KEY_H: "H",
    glfw.KEY_G: "G",
    glfw.KEY_L: "L",
    glfw.KEY_O: "O",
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
    def test_starts_on_the_sun_far_away_at_real_time_with_every_body(self):
        explorer = main.Explorer(self.ctx)
        try:
            self.assertEqual(len(explorer.scene.bodies), 475)
            self.assertEqual(main.START_FOCUS, "Sun")
            self.assertEqual(explorer.camera.body.name, "Sun")
            self.assertAlmostEqual(explorer.camera.orbit.dist / sandbox.AU_KM, main.START_DISTANCE_AU, places=6)
            self.assertEqual(explorer.camera.orbit.pitch, main.START_PITCH_RAD)
            self.assertEqual(explorer.camera.orbit.yaw, main.START_YAW_RAD)
            self.assertEqual(explorer.sandbox.time.rate, 1.0)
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
        self.assertEqual(names, ["slower", "pause", "faster", "reverse", "mass_up", "mass_down", "delete"])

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
        self.press(glfw.KEY_R)
        self.frames(20)
        self.press(glfw.KEY_R)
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
        self.assertTrue(self.press(glfw.KEY_R))
        self.assertEqual(box.time.direction, -1)
        self.assertEqual(renderer.ring_boost(), 1.0)
        self.press(glfw.KEY_R)
        mode = box.trail_mode
        self.assertTrue(self.press(glfw.KEY_T))
        self.assertNotEqual(box.trail_mode, mode)
        self.press(glfw.KEY_T)
        self.press(glfw.KEY_T)
        self.assertEqual(box.trail_mode, mode)
        self.assertTrue(renderer.gamma and renderer.falloff and not renderer.depth_demo)

    def test_unused_keys_are_ignored(self):
        self.assertFalse(self.press(glfw.KEY_N))
        self.assertFalse(self.press(glfw.KEY_P))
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

    def test_time_bar_buttons_change_speed_pause_and_direction(self):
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
        direction = time.direction
        self.click("reverse")
        self.assertEqual(time.direction, -direction)
        self.assertEqual(self.button("reverse").active, time.direction < 0)
        self.click("reverse")
        self.assertEqual(time.direction, direction)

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


if __name__ == "__main__":
    unittest.main()
