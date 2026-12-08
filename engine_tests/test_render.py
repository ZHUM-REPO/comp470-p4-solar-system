import logging
import math
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

import numpy as np
from PIL import Image

from engine_tests import support

import assets
import kepler
import orbits
import render
import sky
from render import DEPTH_BITS, FAR_KM, FOV, ZOOM_STEP, FocusCamera, Renderer, depth_step
from scene import ECLIPTIC_OBLIQUITY_DEG, Body, Scene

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
        cls.star_map = cls.renderer.sky
        cls.renderer.sky = None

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

    def test_star_is_drawn_unlit_with_the_nasa_model_map(self):
        scene = support.small_scene({"Sun", "Earth"})
        camera = FocusCamera()
        camera.focus(scene.get("Sun"), 3.0)
        self.renderer.star_fx = False
        try:
            pixels = self.frame(scene, camera)
        finally:
            self.renderer.star_fx = True
        self.assertIn("Sun", self.renderer.textures)
        live = self.frame(scene, camera)[HEIGHT // 2 - 40:HEIGHT // 2 + 40, WIDTH // 2 - 40:WIDTH // 2 + 40]
        live = live.reshape(-1, 3).astype(float).mean(axis=0)
        self.assertTrue(live[0] > live[1] > live[2])
        disc = pixels[HEIGHT // 2 - 40:HEIGHT // 2 + 40, WIDTH // 2 - 40:WIDTH // 2 + 40].reshape(-1, 3).mean(axis=0)
        sun_map = np.asarray(Image.open(assets.texture_path("Sun")).convert("RGB"), dtype=float)
        np.testing.assert_allclose(disc, sun_map.reshape(-1, 3).mean(axis=0), atol=25)
        self.assertTrue(disc[0] > disc[1] > disc[2])
        left = pixels[HEIGHT // 2 - 30:HEIGHT // 2 + 30, WIDTH // 2 - 60:WIDTH // 2 - 20].mean()
        right = pixels[HEIGHT // 2 - 30:HEIGHT // 2 + 30, WIDTH // 2 + 20:WIDTH // 2 + 60].mean()
        self.assertLess(abs(left - right), 0.15 * max(left, right))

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

    def test_icons_take_the_table_colours_and_planets_cover_their_moons(self):
        records, positions = support.load_records()
        scene = Scene.from_records(records, positions)
        camera = FocusCamera(yaw=0.3, pitch=1.2)
        camera.focus(scene.get("Sun"))
        camera.orbit.dist = 8.0e9
        pixels = self.frame(scene, camera)
        self.assertEqual(self.renderer.spheres_drawn, 0)
        self.assertGreater(self.renderer.icons_drawn, 400)
        view = camera.view()
        for name in ("Uranus", "Neptune", "Saturn"):
            body = scene.get(name)
            clip = self.renderer.proj @ view @ np.append(body.world - camera.origin(), 1.0)
            x = int((clip[0] / clip[3] + 1.0) * 0.5 * WIDTH)
            y = int((1.0 - clip[1] / clip[3]) * 0.5 * HEIGHT)
            wanted = np.round(np.array(body.dot_color) * 255.0)
            np.testing.assert_allclose(pixels[y, x], wanted, atol=2, err_msg=name)


class SkyTests(RenderCase):
    def test_world_directions_map_to_right_ascension_and_declination(self):
        ra, dec = sky.ra_dec((1.0, 0.0, 0.0))
        self.assertAlmostEqual(ra % 360.0, 0.0, places=9)
        self.assertAlmostEqual(dec, 0.0, places=9)
        ra, dec = sky.ra_dec((0.0, 1.0, 0.0))
        self.assertAlmostEqual(ra, 270.0, places=9)
        self.assertAlmostEqual(dec, 90.0 - ECLIPTIC_OBLIQUITY_DEG, places=9)
        self.assertEqual(sky.map_uv(0.0, 0.0), (0.5, 0.5))
        u, v = sky.map_uv(90.0, 45.0)
        self.assertAlmostEqual(u, 0.25)
        self.assertAlmostEqual(v, 0.25)

    def test_nasa_star_map_loads_and_fills_the_background(self):
        self.assertIsNotNone(self.star_map)
        self.assertEqual(self.star_map.size, (4096, 2048))
        renderer = self.renderer
        renderer.sky = self.star_map
        try:
            camera = FocusCamera(yaw=0.3, pitch=0.2)
            pixels = self.frame(Scene(), camera)
        finally:
            renderer.sky = None
        self.assertGreater(float(pixels.mean()), 5.0)
        self.assertGreater(int(support.lit(pixels, 60).sum()), 1000)

    def test_shader_follows_the_map_convention(self):
        width, height = 512, 256
        u = (np.arange(width) + 0.5) / width
        v = (np.arange(height) + 0.5) / height
        image = np.zeros((height, width, 3), dtype=np.uint8)
        image[..., 0] = np.round(u * 255.0)[None, :]
        image[..., 1] = np.round(v * 255.0)[:, None]
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "gradient.png"
            Image.fromarray(image).save(path)
            gradient = sky.Sky(self.ctx, path)
        renderer = self.renderer
        renderer.sky = gradient
        try:
            camera = FocusCamera(yaw=2.0, pitch=0.5)
            pixels = self.frame(Scene(), camera)
        finally:
            renderer.sky = None
            gradient.release()
        w, h = support.SIZE
        rotation = np.asarray(camera.view(), dtype=np.float64)[:3, :3]
        tan_y = math.tan(math.radians(FOV) / 2.0)
        tan_x = tan_y * w / h
        checked = 0
        for px, py in [(x, y) for x in (60, 190, 320, 450, 580) for y in (60, 180, 300, 420)]:
            ndc_x = (px + 0.5) / w * 2.0 - 1.0
            ndc_y = 1.0 - (py + 0.5) / h * 2.0
            ray = rotation.T @ np.array([ndc_x * tan_x, ndc_y * tan_y, -1.0])
            want_u, want_v = sky.map_uv(*sky.ra_dec(ray))
            if not 0.05 < want_u < 0.95:
                continue
            got_u, got_v = pixels[py, px, 0] / 255.0, pixels[py, px, 1] / 255.0
            self.assertAlmostEqual(got_u, want_u, delta=0.02, msg=f"u at pixel {px},{py}")
            self.assertAlmostEqual(got_v, want_v, delta=0.02, msg=f"v at pixel {px},{py}")
            checked += 1
        self.assertGreaterEqual(checked, 8)


class ZoomTests(unittest.TestCase):
    def test_scroll_eases_toward_its_target_instead_of_jumping(self):
        scene = support.small_scene({"Sun", "Earth"})
        camera = FocusCamera()
        camera.focus(scene.get("Earth"), 40.0)
        start = camera.orbit.dist
        camera.zoom(1.0)
        self.assertEqual(camera.orbit.dist, start)
        camera.update(1.0 / 60.0)
        first = camera.orbit.dist
        self.assertLess(first, start)
        self.assertGreater(first, ZOOM_STEP * start)
        for _ in range(120):
            camera.update(1.0 / 60.0)
        self.assertAlmostEqual(camera.orbit.dist, ZOOM_STEP * start, delta=1e-6 * start)
        camera.zoom(-2.5)
        for _ in range(120):
            camera.update(1.0 / 60.0)
        self.assertAlmostEqual(camera.orbit.dist, ZOOM_STEP ** -1.5 * start, delta=1e-6 * start)

    def test_a_distance_set_from_outside_is_kept(self):
        scene = support.small_scene({"Sun", "Earth"})
        camera = FocusCamera()
        camera.focus(scene.get("Earth"), 4.0)
        camera.orbit.dist = 5.0e5
        camera.update(1.0 / 60.0)
        self.assertEqual(camera.orbit.dist, 5.0e5)

    def test_look_from_sets_distance_and_angle(self):
        scene = support.small_scene({"Sun", "Earth"})
        camera = FocusCamera()
        camera.focus(scene.get("Sun"))
        camera.look_from(1.0e10, pitch=0.6)
        camera.update(1.0)
        self.assertEqual(camera.orbit.dist, 1.0e10)
        self.assertEqual(camera.orbit.pitch, 0.6)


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



def screen_xy(renderer, camera, body):
    clip = renderer.proj @ camera.view() @ np.append(body.world - camera.origin(), 1.0)
    return (clip[0] / clip[3] + 1.0) * 0.5 * WIDTH, (1.0 - clip[1] / clip[3]) * 0.5 * HEIGHT


class IconTests(RenderCase):
    def neptune_far_away(self, ui_scale=1.0, mask=None):
        scene = support.small_scene({"Sun", "Neptune"})
        camera = FocusCamera(yaw=0.3, pitch=1.2)
        camera.focus(scene.get("Sun"))
        camera.orbit.dist = 8.0e9
        self.renderer.ui_scale = ui_scale
        self.renderer.icon_mask = mask
        try:
            pixels = self.frame(scene, camera)
        finally:
            self.renderer.ui_scale = 1.0
            self.renderer.icon_mask = None
        x, y = screen_xy(self.renderer, camera, scene.get("Neptune"))
        return scene, pixels, x, y

    def footprint(self, pixels, x, y, reach=16):
        yy, xx = np.mgrid[:HEIGHT, :WIDTH]
        near = np.hypot(xx - x, yy - y) <= reach
        return near & support.lit(pixels, 30), np.hypot(xx - x, yy - y)

    def test_icons_are_round_with_a_light_rim(self):
        scene, pixels, x, y = self.neptune_far_away()
        shown, r = self.footprint(pixels, x, y)
        radius = 0.5 * render.ICON_PX["planet"]
        self.assertTrue(0.7 < shown.sum() / (np.pi * radius ** 2) < 1.4, shown.sum())
        self.assertEqual(int((shown & (r > radius + 1.0)).sum()), 0)
        fill = np.round(np.array(scene.get("Neptune").dot_color) * 255.0)
        np.testing.assert_allclose(pixels[int(round(y)), int(round(x))], fill, atol=2)
        rim = pixels[shown & (r > radius - 1.5) & (r < radius - 0.5)].sum(axis=-1)
        self.assertGreater(rim.mean(), fill.sum() + 60)

    def test_icons_grow_with_the_screen_scale(self):
        _, small, x, y = self.neptune_far_away(1.0)
        _, large, x2, y2 = self.neptune_far_away(2.0)
        ratio = self.footprint(large, x2, y2, 30)[0].sum() / self.footprint(small, x, y)[0].sum()
        self.assertTrue(3.0 < ratio < 5.0, ratio)

    def test_masked_bodies_get_no_icon_and_are_not_visible(self):
        scene, pixels, x, y = self.neptune_far_away(mask=[True, False])
        self.assertEqual(int(self.footprint(pixels, x, y, 8)[0].sum()), 0)
        self.assertEqual(list(self.renderer.visible), [True, False])
        self.assertEqual(self.renderer.icons_drawn, 1)
        with self.assertLogs("render", level="ERROR"):
            self.neptune_far_away(mask=[True])
        self.assertEqual(self.renderer.icons_drawn, 2)

    def test_a_sphere_turns_into_its_icon_at_icon_size(self):
        scene = support.small_scene({"Sun", "Earth"})
        earth = scene.get("Earth")
        px_per_radian = 0.5 * HEIGHT / math.tan(math.radians(FOV) / 2.0)
        radius_px = 0.5 * render.ICON_PX["planet"]
        camera = FocusCamera()
        camera.focus(earth)
        drawn = []
        for pixels_wanted in (radius_px * 1.2, radius_px * 0.8):
            camera.orbit.dist = earth.radius_eq * px_per_radian / pixels_wanted
            self.frame(scene, camera)
            drawn.append((self.renderer.spheres_drawn, self.renderer.icons_drawn))
        self.assertEqual(drawn, [(1, 1), (0, 2)])

    def test_a_moon_behind_its_planet_is_not_visible(self):
        scene = Scene()
        sun = scene.add(Body("Sun", "star", 1.0))
        planet = scene.add(Body("Planet", "planet", 6000.0, albedo=0.5), sun, (1.0e8, 0.0, 0.0))
        camera = FocusCamera(yaw=0.4, pitch=0.3)
        camera.focus(planet)
        camera.orbit.dist = 3.0e4
        behind = -camera.eye() / np.linalg.norm(camera.eye()) * 5.0e4
        moon = scene.add(Body("Moon", "moon", 100.0, albedo=0.5), planet, tuple(behind))
        self.frame(scene, camera)
        self.assertEqual(list(self.renderer.visible), [True, True, False])
        moon.local = np.cross(camera.eye(), [0.0, 1.0, 0.0]) * 3.0
        self.frame(scene, camera)
        self.assertTrue(self.renderer.visible[2])


class GlowTests(RenderCase):
    def test_the_sun_glows_from_far_away(self):
        scene = support.small_scene({"Sun"})
        camera = FocusCamera()
        camera.focus(scene.get("Sun"))
        camera.orbit.dist = 1.2e10
        pixels = self.frame(scene, camera)
        self.assertEqual(self.renderer.glow_px, render.GLOW_MIN_PX)
        yy, xx = np.mgrid[:HEIGHT, :WIDTH]
        r = np.hypot(xx - WIDTH / 2.0, yy - HEIGHT / 2.0)
        halo = support.lit(pixels, 30)[(r > 12) & (r < 22)]
        self.assertGreater(halo.mean(), 0.9)
        self.assertEqual(int(pixels[r > render.GLOW_MIN_PX + 2].max()), 0)
        self.assertGreater(pixels[(r > 8) & (r < 12)][:, 0].mean(), pixels[(r > 8) & (r < 12)][:, 2].mean())

    def test_the_glow_widens_with_the_disc_and_stops_inside_the_sun(self):
        scene = support.small_scene({"Sun"})
        camera = FocusCamera()
        camera.focus(scene.get("Sun"), 4.0)
        self.frame(scene, camera)
        disc = support.disc_radius_px(4.0)
        self.assertAlmostEqual(self.renderer.glow_px, render.GLOW_DISC_FACTOR * disc, delta=1.0)
        camera.orbit.dist = 0.5 * scene.get("Sun").radius_eq
        self.frame(scene, camera)
        self.assertEqual(self.renderer.glow_px, 0.0)


class FakeTexture:
    def __init__(self, size):
        self.size = size
        self.released = False

    def release(self):
        self.released = True


class SharpMapTests(unittest.TestCase):
    def wait(self, maps, name, timeout=60.0):
        end = time.perf_counter() + timeout
        while name in maps.jobs and time.perf_counter() < end:
            time.sleep(0.02)
            maps.tick()
        maps.tick()

    def test_a_sharp_map_is_read_in_the_background_once_a_body_is_big_and_only_two_are_kept(self):
        made = []
        maps = render.SharpMaps(lambda image: made.append(FakeTexture(image.size)) or made[-1], max_width=1024)
        self.assertIsNone(maps.texture("Earth", render.SHARP_PX - 1.0))
        self.assertEqual(maps.jobs, {})
        self.assertIsNone(maps.texture("Saturn", 1.0e4))
        self.assertEqual(maps.jobs, {})
        for name in ("Earth", "Moon", "Mercury"):
            maps.texture(name, render.SHARP_PX)
            self.wait(maps, name)
            self.assertIs(maps.texture(name, 10.0), made[-1], name)
        self.assertEqual([texture.size for texture in made], [(1024, 512)] * 3)
        self.assertEqual(sorted(maps.ready), ["Mercury", "Moon"])
        self.assertTrue(made[0].released)
        maps.release()
        self.assertEqual(maps.ready, {})
        self.assertTrue(all(texture.released for texture in made))

    def test_a_missing_sharp_map_leaves_the_normal_one(self):
        maps = render.SharpMaps(FakeTexture, max_width=512)
        broken = assets.SHARP["Moon"]._replace(file="no_such_sharp_map.jpg")
        with mock.patch.dict(assets.SHARP, {"Moon": broken}), self.assertLogs("render", "ERROR") as logs:
            self.assertIsNone(maps.texture("Moon", 2.0 * render.SHARP_PX))
            self.wait(maps, "Moon")
        self.assertIn("Moon", maps.failed)
        self.assertIsNone(maps.texture("Moon", 2.0 * render.SHARP_PX))
        self.assertEqual(maps.jobs, {})
        self.assertTrue(any("keeps its normal map" in line for line in logs.output))

class OrbitTests(unittest.TestCase):
    MU = 1.32712440041e11

    def test_ring_starts_at_the_body_closes_and_follows_where_it_will_be(self):
        r = np.array([1.496e8, 0.0, 0.0])
        v = np.array([0.0, 4.0, -27.0])
        points, fraction = orbits.bound_rings([r], [v], [self.MU], 128)
        np.testing.assert_allclose(points[0, 0], r, rtol=1e-9, atol=1e-3)
        np.testing.assert_allclose(points[0, -1], r, rtol=1e-9, atol=1e-3)
        self.assertTrue(np.all(np.diff(fraction[0]) > 0.0))
        self.assertAlmostEqual(fraction[0, 0], 0.0)
        self.assertAlmostEqual(fraction[0, -1], 1.0)
        period = 2.0 * np.pi * math.sqrt(kepler.state_to_elements(r, v, self.MU)[0] ** 3 / self.MU)
        for k in (17, 64, 100):
            later = kepler.propagate(r, v, self.MU, fraction[0, k] * period)[0][0]
            np.testing.assert_allclose(points[0, k], later, rtol=1e-7, atol=1.0)

    def test_ring_size_matches_the_orbital_elements(self):
        r = np.array([2.0e8, 1.0e7, -3.0e7])
        v = np.array([3.0, 2.0, 24.0])
        a, e = kepler.state_to_elements(r, v, self.MU)[:2]
        points, _ = orbits.bound_rings([r], [v], [self.MU], 2048)
        distance = np.linalg.norm(points[0], axis=1)
        self.assertAlmostEqual(distance.min() / (a * (1.0 - e)), 1.0, places=5)
        self.assertAlmostEqual(distance.max() / (a * (1.0 + e)), 1.0, places=5)
        normal = np.cross(r, v)
        self.assertLess(np.abs(points[0] @ normal).max() / (np.linalg.norm(normal) * distance.max()), 1e-12)

    def test_samples_crowd_near_the_body_so_close_views_stay_smooth(self):
        steps = orbits.anomaly_steps(2.0 * np.pi, orbits.SAMPLES)
        self.assertTrue(np.all(np.diff(steps) > 0.0))
        self.assertEqual((steps[0], steps[-1]), (0.0, 2.0 * np.pi))
        self.assertAlmostEqual(steps[1], orbits.NEAR_MIN_RAD)
        self.assertAlmostEqual(2.0 * np.pi - steps[-2], orbits.NEAR_MIN_RAD)
        gaps = np.diff(steps)
        self.assertLessEqual(gaps.max(), 2.0 * np.pi / orbits.SAMPLES * (1.0 + 1e-9))
        near = steps[1:orbits.NEAR_STEPS]
        self.assertTrue(np.all(np.diff(near) / near[:-1] < 0.5))

    def test_circular_orbit_draws_a_circle(self):
        r = np.array([0.0, 0.0, 7.0e5])
        v = np.array([math.sqrt(self.MU / 7.0e5), 0.0, 0.0])
        points, _ = orbits.bound_rings([r], [v], [self.MU], 64)
        np.testing.assert_allclose(np.linalg.norm(points[0], axis=1), 7.0e5, rtol=1e-9)

    def test_escape_path_starts_at_the_body_and_heads_out(self):
        r = np.array([1.5e8, 0.0, 0.0])
        v = np.array([0.0, 0.0, -1.2 * math.sqrt(2.0 * self.MU / 1.5e8)])
        points, fraction = orbits.escape_path(r, v, self.MU, 100)
        np.testing.assert_allclose(points[0], r, rtol=1e-9, atol=1e-3)
        distance = np.linalg.norm(points, axis=1)
        self.assertTrue(np.all(np.diff(distance) >= -1e-9 * distance[1:]))
        self.assertAlmostEqual(distance[-1] / (orbits.ESCAPE_REACH * 1.5e8), 1.0, places=6)
        self.assertGreater((points[1] - points[0]) @ v, 0.0)
        self.assertIsNone(orbits.escape_path(r, np.array([0.0, 0.0, -10.0]), self.MU))

    def test_rings_sit_around_the_parent_with_their_style(self):
        rings = orbits.OrbitRings()
        parent = [-1, 0, 0, 1]
        local = [[0.0, 0.0, 0.0], [1.496e8, 0.0, 0.0], [2.0e8, 0.0, 0.0], [4.0e5, 0.0, 0.0]]
        velocity = [[0.0, 0.0, 0.0], [0.0, 0.0, -29.8], [0.0, 0.0, 0.0], [0.0, 0.0, -1.0]]
        gm = [self.MU, 3.986e5, 0.0, 0.0]
        world = np.array([[1.0e6, 0.0, 0.0], [1.0e6 + 1.496e8, 0.0, 0.0], [2.01e8, 0.0, 0.0],
                          [1.0e6 + 1.496e8 + 4.0e5, 0.0, 0.0]])
        colours = [[1.0, 1.0, 0.0], [0.0, 0.4, 1.0], [0.5, 0.5, 0.5], [0.6, 0.6, 0.6]]
        kinds = ["star", "planet", "asteroid", "moon"]
        points, shades, pairs = rings.geometry([True, True, True, True], parent, local, velocity, gm, world, colours,
                                               kinds, [False, False, False, True], 1, ["Sun", "Earth", "Rock", "Speck"])
        big = len(orbits.anomaly_steps(2.0 * np.pi, orbits.SAMPLES)) - 1
        small = len(orbits.anomaly_steps(2.0 * np.pi, orbits.SMALL_SAMPLES)) - 1
        self.assertEqual(len(points), big + small + 2)
        self.assertEqual(pairs.dtype, np.uint32)
        verts, cols = points[pairs], shades[pairs]
        self.assertEqual(len(verts), 2 * (big + small))
        np.testing.assert_array_equal(pairs[1:2 * big - 1:2], pairs[2:2 * big:2])
        earth = verts[:2 * big]
        np.testing.assert_allclose(earth[0], world[1], rtol=1e-12, atol=1e-3)
        centre = 0.5 * (earth.max(axis=0) + earth.min(axis=0))
        self.assertLess(np.linalg.norm(centre - world[0]), 0.05 * 1.496e8)
        self.assertAlmostEqual(cols[0, 3], orbits.SELECTED_ALPHA, places=6)
        self.assertAlmostEqual(cols[2 * big - 1, 3], orbits.SELECTED_ALPHA * (1.0 - orbits.FADE), places=6)
        self.assertAlmostEqual(cols[2 * big, 3], orbits.SMALL_MOON_ALPHA, places=6)
        np.testing.assert_allclose(cols[0, :3], 0.7 * np.array(colours[1]) + 0.3, atol=1e-6)
        self.assertEqual(rings.summary, (3, 2, 0, 1))

    def test_rings_can_be_turned_off_and_turn_off_after_a_failure(self):
        rings = orbits.OrbitRings()
        self.assertFalse(rings.toggle())
        self.assertIsNone(rings.geometry([True], [-1], [[0.0] * 3], [[0.0] * 3], [1.0], [[0.0] * 3], [[1.0] * 3],
                                         ["star"], [False], 0))
        rings.toggle()
        with self.assertLogs("orbits", level="ERROR"):
            self.assertIsNone(rings.geometry([True, True], [-1, 0], [[0.0] * 3], [[0.0] * 3], [1.0], [[0.0] * 3],
                                             [[1.0] * 3], ["star"], [False], 0))
        self.assertTrue(rings.failed)


if __name__ == "__main__":
    unittest.main()
