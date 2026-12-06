import logging
import unittest

import numpy as np

from engine_tests import support

import assets
from render import DEPTH_BITS, FAR_KM, FOV, FocusCamera, Renderer, depth_step
from scene import Body, Scene

log = logging.getLogger(__name__)
WIDTH, HEIGHT = support.SIZE


def setUpModule():
    support.setup_logging()
    log.info("render tests")


class RenderCase(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.ctx = support.gl_context()
        if cls.ctx is None:
            raise unittest.SkipTest("no OpenGL context available")
        cls.canvas = support.Canvas(cls.ctx)
        cls.renderer = Renderer(cls.ctx)

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, "canvas", None) is not None:
            cls.canvas.release()

    def frame(self, scene, camera, t=0.0):
        self.canvas.use()
        scene.update_world()
        self.renderer.draw(scene, camera, t, support.SIZE)
        self.assertEqual(self.ctx.error, "GL_NO_ERROR")
        return self.canvas.pixels()

    def grey_pair(self):
        scene = Scene()
        sun = scene.add(Body("Sun", "star", 1.0))
        near = scene.add(Body("Near", "planet", 6000.0, albedo=0.5), sun, (1.0e5, 0.0, 0.0))
        far_x = float(np.sqrt(2.0e10 - 3.0e4 ** 2))
        far = scene.add(Body("Far", "planet", 6000.0, albedo=0.5), sun, (far_x, 0.0, 3.0e4))
        scene.update_world()
        return scene, near, far


class LookTests(RenderCase):
    def test_earth_draws_lit_with_its_map(self):
        scene = support.small_scene({"Sun", "Earth"})
        camera = FocusCamera()
        support.face_sun(camera, scene, scene.get("Earth"), 3.0)
        pixels = self.frame(scene, camera)
        shown = support.lit(pixels, 3)
        expected = np.pi * support.disc_radius_px(3.0) ** 2
        self.assertTrue(0.85 < shown.sum() / expected < 1.02, shown.sum() / expected)
        blue = (pixels[..., 2] > pixels[..., 0] + 15) & shown
        self.assertGreater(blue.sum(), 0.2 * shown.sum())
        self.assertIn("Earth", self.renderer.textures)

    def test_night_side_is_black(self):
        scene = support.small_scene({"Sun", "Earth"})
        camera = FocusCamera()
        support.face_sun(camera, scene, scene.get("Earth"), 3.0)
        camera.orbit.yaw += np.pi
        camera.orbit.pitch = -camera.orbit.pitch
        pixels = self.frame(scene, camera)
        yy, xx = np.mgrid[:HEIGHT, :WIDTH]
        disc = np.hypot(yy - HEIGHT / 2, xx - WIDTH / 2) < 0.9 * support.disc_radius_px(3.0)
        self.assertLess(pixels[disc].max(), 8)

    def test_plain_grey_body_shows_its_albedo(self):
        scene, near, far = self.grey_pair()
        camera = FocusCamera()
        camera.focus(near, 6.0)
        camera.orbit.yaw, camera.orbit.pitch = -np.pi / 2, 0.0
        pixels = self.frame(scene, camera)
        middle = pixels[:, WIDTH // 3: 2 * WIDTH // 3]
        right = pixels[:, 2 * WIDTH // 3:]
        expected_near = 255 * (0.5 * (1.0e5 / (1.0e5 - 6000.0)) ** 2) ** (1 / 2.2)
        expected_far = 255 * (0.5 * (1.0e5 / (np.sqrt(2.0e10) - 6000.0)) ** 2) ** (1 / 2.2)
        self.assertAlmostEqual(middle.max(), expected_near, delta=4)
        self.assertAlmostEqual(right.max(), expected_far, delta=6)

    def test_flat_sunlight_lights_both_bodies_the_same(self):
        scene, near, far = self.grey_pair()
        camera = FocusCamera()
        camera.focus(near, 6.0)
        camera.orbit.yaw, camera.orbit.pitch = -np.pi / 2, 0.0
        self.renderer.toggle_falloff()
        try:
            pixels = self.frame(scene, camera)
        finally:
            self.renderer.toggle_falloff()
        self.assertAlmostEqual(pixels[:, WIDTH // 3: 2 * WIDTH // 3].max(), pixels[:, 2 * WIDTH // 3:].max(), delta=4)

    def test_naive_lighting_falls_off_too_fast(self):
        scene, near, far = self.grey_pair()
        camera = FocusCamera()
        camera.focus(near, 3.0)
        camera.orbit.yaw, camera.orbit.pitch = -np.pi / 2, 0.0
        correct = self.frame(scene, camera)
        self.renderer.toggle_gamma()
        try:
            naive = self.frame(scene, camera)
        finally:
            self.renderer.toggle_gamma()
        shown = support.lit(correct, 3)
        self.assertGreater(correct[shown].mean() - naive[shown].mean(), 10)
        irradiance = (1.0e5 / (1.0e5 - 6000.0)) ** 2
        self.assertAlmostEqual(correct.max(), 255 * (0.5 * irradiance) ** (1 / 2.2), delta=4)
        self.assertAlmostEqual(naive.max(), 255 * 0.5 ** (1 / 2.2) * irradiance, delta=4)

    def test_star_is_drawn_unlit_and_white(self):
        scene = support.small_scene({"Sun", "Earth"})
        camera = FocusCamera()
        camera.focus(scene.get("Sun"), 3.0)
        pixels = self.frame(scene, camera)
        self.assertEqual(tuple(pixels[HEIGHT // 2, WIDTH // 2]), (255, 255, 255))

    def test_asteroid_shape_model_loads(self):
        scene = support.small_scene({"Sun", "Bennu"})
        camera = FocusCamera()
        support.face_sun(camera, scene, scene.get("Bennu"), 3.0)
        pixels = self.frame(scene, camera)
        self.assertEqual(self.renderer.meshes["Bennu"].triangles, 2692)
        self.assertIn("Bennu", self.renderer.textures)
        shown = support.lit(pixels, 3)
        expected = np.pi * support.disc_radius_px(3.0) ** 2
        self.assertTrue(0.6 < shown.sum() / expected < 1.3, shown.sum() / expected)
        linear = ((pixels[shown] / 255.0) ** 2.2).mean()
        self.assertTrue(0.01 < linear < 0.06, linear)

    def test_missing_map_is_logged_once_and_the_body_is_drawn_plain(self):
        scene = support.small_scene({"Sun", "Mars"})
        camera = FocusCamera()
        support.face_sun(camera, scene, scene.get("Mars"), 3.0)
        saved = assets.TEXTURES["Mars"]
        assets.TEXTURES["Mars"] = saved._replace(file="no_such_file.jpg")
        self.renderer.textures.pop("Mars", None)
        self.renderer.meshes.pop("Mars", None)
        try:
            with self.assertLogs("render", level="ERROR") as caught:
                pixels = self.frame(scene, camera)
                self.frame(scene, camera)
        finally:
            assets.TEXTURES["Mars"] = saved
            self.renderer.failed.discard("Mars")
        self.assertEqual(len(caught.records), 1)
        self.assertGreater(support.lit(pixels, 3).sum(), 10000)

    def test_dots_take_the_table_colours_and_planets_cover_their_moons(self):
        records, positions = support.load_records()
        scene = Scene.from_records(records, positions)
        camera = FocusCamera(yaw=0.3, pitch=1.2)
        camera.focus(scene.get("Sun"))
        camera.orbit.dist = 8.0e9
        pixels = self.frame(scene, camera)
        self.assertEqual(self.renderer.spheres_drawn, 0)
        self.assertGreater(self.renderer.dots_drawn, 400)
        view = camera.view()
        for name in ("Uranus", "Neptune", "Saturn"):
            body = scene.get(name)
            clip = self.renderer.proj @ view @ np.append(body.world - camera.origin(), 1.0)
            x = int((clip[0] / clip[3] + 1.0) * 0.5 * WIDTH)
            y = int((1.0 - clip[1] / clip[3]) * 0.5 * HEIGHT)
            wanted = np.round(np.array(body.dot_color) * 255.0)
            np.testing.assert_allclose(pixels[y, x], wanted, atol=2, err_msg=name)


class DepthTests(RenderCase):
    def test_projection_is_shared_and_reaches_far_beyond_the_planets(self):
        scene = support.small_scene({"Sun", "Earth"})
        camera = FocusCamera()
        camera.focus(scene.get("Earth"), 4.0)
        self.frame(scene, camera)
        self.assertEqual(self.renderer.far, FAR_KM)
        self.assertAlmostEqual(self.renderer.near, 0.5 * 3.0 * 6378.137, delta=1.0)
        clip = self.renderer.proj @ camera.world_view() @ np.append(scene.get("Earth").world, 1.0)
        np.testing.assert_allclose(clip[:2] / clip[3], (0.0, 0.0), atol=1e-6)
        self.assertAlmostEqual(clip[3], 4.0 * 6378.137, delta=1e-3)

    def test_world_view_holds_the_camera_position_in_km(self):
        scene = support.small_scene({"Sun", "Neptune"})
        camera = FocusCamera()
        camera.focus(scene.get("Neptune"), 4.0)
        view = camera.world_view()
        position = -view[:3, :3].T @ view[:3, 3]
        np.testing.assert_allclose(position, camera.origin() + camera.eye(), rtol=0, atol=1e-3)

    def test_rings_do_not_write_depth(self):
        scene = support.small_scene({"Sun", "Saturn"})
        camera = FocusCamera(yaw=0.6, pitch=0.5)
        support.face_sun(camera, scene, scene.get("Saturn"), 6.0)
        camera.orbit.pitch += 0.4
        pixels = self.frame(scene, camera)
        depth = self.canvas.depth()
        yy, xx = np.mgrid[:HEIGHT, :WIDTH]
        distance = np.hypot(yy - HEIGHT / 2, xx - WIDTH / 2)
        disc = support.disc_radius_px(6.0)
        ring_only = support.lit(pixels, 12) & (distance > 1.2 * disc)
        self.assertGreater(ring_only.sum(), 400)
        self.assertEqual(float(depth[ring_only].min()), 1.0)
        self.assertLess(float(depth[HEIGHT // 2, WIDTH // 2]), 1.0)

    def test_draw_turns_depth_writes_back_on_before_clearing(self):
        scene = support.small_scene({"Sun", "Earth"})
        camera = FocusCamera()
        camera.focus(scene.get("Earth"), 3.0)
        self.frame(scene, camera)
        self.canvas.fbo.depth_mask = False
        camera.focus(scene.get("Sun"), 3.0)
        camera.orbit.dist = 5.0e9
        self.frame(scene, camera)
        self.assertTrue(self.canvas.fbo.depth_mask)
        self.assertEqual(float(self.canvas.depth().min()), 1.0)

    def test_core_sphere_shows_only_when_the_depth_step_passes_the_gap(self):
        scene = support.small_scene({"Sun", "Earth"})
        earth = scene.get("Earth")
        camera = FocusCamera()
        support.face_sun(camera, scene, earth, 4.0)
        self.frame(scene, camera)
        automatic = self.renderer.near
        self.renderer.toggle_depth_demo()
        try:
            pixels = self.frame(scene, camera)
            self.assertTrue(self.renderer.demo_ready)
            self.assertAlmostEqual(self.renderer.demo_near, automatic)
            self.assertEqual(int(support.magenta(pixels).sum()), 0)
            gap = self.renderer.demo_gap(earth)
            self.assertAlmostEqual(gap, 6378.137 - 3485.0, places=6)
            distance = self.renderer.focus_distance
            self.assertAlmostEqual(distance, 3.0 * 6378.137, delta=1e-3)
            boundary = distance ** 2 / (gap * 2.0 ** DEPTH_BITS)
            self.renderer.demo_near = boundary * 64.0
            pixels = self.frame(scene, camera)
            self.assertEqual(int(support.magenta(pixels).sum()), 0)
            self.assertLess(self.renderer.focus_step(), gap)
            self.renderer.demo_near = boundary / 8.0
            pixels = self.frame(scene, camera)
            self.assertGreater(self.renderer.focus_step(), gap)
            shown = support.magenta(pixels)
            self.assertGreater(int(shown.sum()), 2000)
            yy, xx = np.nonzero(shown)
            core_px = np.tan(np.arcsin(3485.0 / (4.0 * 6378.137))) / np.tan(np.radians(FOV) / 2.0) * HEIGHT / 2.0
            self.assertLess(float(np.hypot(yy - HEIGHT / 2, xx - WIDTH / 2).max()), core_px + 2.0)
            text = self.renderer.status(camera)
            self.assertTrue(text.startswith("DEPTH DEMO: depth step d²/(near·2²⁴) = "), text)
            self.assertIn("shell gap 2893 km", text)
        finally:
            self.renderer.toggle_depth_demo()
        self.assertEqual(int(support.magenta(self.frame(scene, camera)).sum()), 0)

    def test_hidden_sphere_exists_on_earth_only(self):
        scene = support.small_scene({"Sun", "Mars"})
        camera = FocusCamera()
        support.face_sun(camera, scene, scene.get("Mars"), 4.0)
        self.renderer.toggle_depth_demo()
        try:
            self.frame(scene, camera)
            self.assertFalse(self.renderer.demo_ready)
            self.assertIn("select Earth", self.renderer.status(camera))
            near = self.renderer.near
            self.renderer.scale_demo_near(0.5)
            self.frame(scene, camera)
            self.assertEqual(self.renderer.near, near)
        finally:
            self.renderer.toggle_depth_demo()

    def test_title_always_holds_near_d_and_the_depth_step(self):
        scene = support.small_scene({"Sun", "Earth"})
        camera = FocusCamera()
        camera.focus(scene.get("Earth"), 4.0)
        self.frame(scene, camera)
        text = self.renderer.status(camera)
        expected = depth_step(3.0 * 6378.137, 1.5 * 6378.137)
        self.assertIn(f"near {1.5 * 6378.137:.4g} km", text)
        self.assertIn(f"depth step d²/(near·2²⁴) = {expected:.3g} km at d = {3.0 * 6378.137:.5g} km", text)

    def test_depth_step_formula(self):
        self.assertAlmostEqual(depth_step(12756.274, 0.003352), 12756.274 ** 2 / (0.003352 * 2 ** 24))
        self.assertEqual(FOV, support.FOV_DEG)

    def test_empty_scene_draws_nothing(self):
        camera = FocusCamera()
        self.canvas.use()
        self.renderer.draw(Scene(), camera, 0.0, support.SIZE)
        self.assertEqual(int(self.canvas.pixels().max()), 0)


if __name__ == "__main__":
    unittest.main()
