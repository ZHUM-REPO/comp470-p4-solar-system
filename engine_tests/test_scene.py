import logging
import math
import unittest

import numpy as np
from PIL import Image

from engine_tests import support

import assets
import bodies
from scene import Body, Scene, align_up_to, parse_colour, pole_direction

log = logging.getLogger(__name__)


def setUpModule():
    support.setup_logging()
    log.info("scene tests")


class RecordTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.records, cls.positions = support.load_records()
        cls.scene = Scene.from_records(cls.records, cls.positions)
        cls.by_name = {record["name"]: record for record in cls.records}

    def test_every_table_record_becomes_a_body_in_the_same_order(self):
        self.assertEqual(self.scene.names(), [record["name"] for record in self.records])
        self.assertEqual(len(self.scene.bodies), 474)

    def test_parents_follow_the_tables(self):
        for record, body in zip(self.records, self.scene.bodies):
            parent = None if body.parent is None else body.parent.name
            self.assertEqual(parent, record["parent"], record["name"])

    def test_world_position_is_the_sum_along_the_parent_chain(self):
        index = {record["name"]: k for k, record in enumerate(self.records)}
        for name in ("Sun", "Earth", "Moon", "Titan", "Triton", "Dimorphos"):
            expected = np.zeros(3)
            k = index[name]
            while k is not None:
                expected = expected + self.positions[k]
                parent = self.records[k]["parent"]
                k = None if parent is None else index[parent]
            np.testing.assert_allclose(self.scene.get(name).world, expected, rtol=0, atol=1e-6, err_msg=name)

    def test_sizes_come_from_the_tables(self):
        earth = self.scene.get("Earth")
        self.assertEqual((earth.radius_eq, earth.radius_pol), (6378.137, 6356.752))
        sized = sum(1 for body in self.scene.bodies if body.has_size)
        self.assertEqual(sized, sum(1 for record in self.records if record["radius_eq"]))

    def test_bodies_without_a_size_are_dots_only(self):
        unsized = [body for body in self.scene.bodies if not body.has_size]
        self.assertTrue(unsized)
        self.assertEqual(unsized[0].look(), "dot only, size not measured")
        with self.assertRaises(ValueError):
            unsized[0].shape(0.0)

    def test_pole_axis_agrees_with_the_data_module(self):
        constants = bodies.read_constants()
        to_ecliptic = bodies.equatorial_to_ecliptic(constants["obliquity_j2000"])
        checked = 0
        for record in self.records:
            if record["pole_ra"] is None:
                continue
            ra, dec = math.radians(record["pole_ra"]), math.radians(record["pole_dec"])
            pole = np.array([math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec)])
            expected = bodies.ecliptic_to_world(to_ecliptic @ pole)
            np.testing.assert_allclose(self.scene.get(record["name"]).axis(), expected, atol=1e-12,
                                       err_msg=record["name"])
            checked += 1
        self.assertGreaterEqual(checked, 15)

    def test_earth_tilt_is_the_fact_sheet_obliquity(self):
        self.assertAlmostEqual(self.scene.get("Earth").tilt_deg(), self.by_name["Earth"]["obliquity"], delta=0.01)

    def test_planet_tilts_are_near_their_obliquity_to_orbit(self):
        for name in ("Mars", "Jupiter", "Saturn", "Neptune"):
            self.assertAlmostEqual(self.scene.get(name).tilt_deg(), self.by_name[name]["obliquity"], delta=3.0,
                                   msg=name)

    def test_retrograde_planets_spin_backwards_about_their_north_pole(self):
        for name in ("Venus", "Uranus"):
            body = self.scene.get(name)
            self.assertLess(body.spin_period_hours(), 0.0, name)
            self.assertLess(body.tilt_deg(), 90.0, name)
            quarter = abs(body.spin_period_hours()) * 3600.0 / 4.0
            self.assertAlmostEqual(body.spin_deg(quarter), 270.0, places=6, msg=name)

    def test_moon_uses_its_obliquity_because_no_pole_is_published(self):
        moon = self.scene.get("Moon")
        self.assertIsNone(moon.pole)
        self.assertAlmostEqual(moon.tilt_deg(), 6.68, places=6)

    def test_earth_turns_once_per_sidereal_day(self):
        earth = self.scene.get("Earth")
        day = self.by_name["Earth"]["rotation_h"] * 3600.0
        self.assertAlmostEqual(earth.spin_deg(day / 2.0), 180.0, places=6)
        np.testing.assert_allclose(earth.orientation(day), earth.orientation(0.0), atol=1e-9)

    def test_shape_model_bodies_take_the_table_radius(self):
        for name in ("Bennu", "Vesta", "Ceres", "Itokawa"):
            body = self.scene.get(name)
            self.assertEqual(body.radius_eq, self.by_name[name]["radius_eq"], name)
            self.assertTrue(body.look().startswith("shape model"), name)

    def test_ellipsoid_asteroids_take_their_published_extent(self):
        pallas = self.scene.get("Pallas")
        self.assertEqual((pallas.radius_eq, pallas.radius_mid, pallas.radius_pol), (284.0, 266.0, 224.0))
        self.assertAlmostEqual(pallas.albedo, 0.155)
        expected = 0.155 ** (1.0 / 2.2)
        np.testing.assert_allclose(pallas.color, (expected, expected, expected))


def sub_planet_point(body, t=0.0):
    turn = body.orientation(t)[:3, :3]
    toward = turn.T @ (-body.local / np.linalg.norm(body.local))
    return math.degrees(math.atan2(-toward[2], toward[0])), math.degrees(math.asin(np.clip(toward[1], -1.0, 1.0)))


class LockTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        records, states = bodies.load_bodies()
        cls.scene = Scene.from_records(records, [state[0] for state in states], [state[1] for state in states])
        cls.scene.update_world()

    def test_every_mapped_moon_and_nothing_else_is_locked(self):
        locked = sorted(body.name for body in self.scene.bodies if body.locked)
        self.assertEqual(len(locked), 20)
        self.assertIn("Moon", locked)
        self.assertIn("Triton", locked)
        for body in self.scene.bodies:
            self.assertEqual(body.locked, body.kind == "moon" and body.texture is not None, body.name)

    def test_map_centre_faces_the_planet(self):
        for body in self.scene.bodies:
            if body.locked:
                longitude, latitude = sub_planet_point(body)
                self.assertAlmostEqual(longitude, 0.0, places=9, msg=body.name)
                self.assertAlmostEqual(latitude, 0.0, places=9, msg=body.name)
                np.testing.assert_allclose(body.orientation(0.0), body.orientation(1.0e7), atol=0.0,
                                           err_msg=body.name)

    def test_pole_is_perpendicular_to_the_orbit_on_the_north_side(self):
        for body in self.scene.bodies:
            if body.locked:
                north = body.axis()
                self.assertAlmostEqual(float(np.linalg.norm(north)), 1.0, places=12)
                self.assertGreater(north[1], 0.0, body.name)
                self.assertAlmostEqual(float(north @ body.local) / np.linalg.norm(body.local), 0.0, places=9)
                self.assertAlmostEqual(float(north @ body.local_vel) / np.linalg.norm(body.local_vel), 0.0, places=9)
                turn = body.orientation(0.0)[:3, :3]
                np.testing.assert_allclose(turn.T @ turn, np.eye(3), atol=1e-12, err_msg=body.name)
                self.assertAlmostEqual(float(np.linalg.det(turn)), 1.0, places=12)

    def test_leading_side_is_west_for_prograde_moons_and_east_for_retrograde_ones(self):
        for name, sign in (("Moon", 1.0), ("Io", 1.0), ("Iapetus", 1.0), ("Triton", -1.0), ("Ariel", -1.0)):
            body = self.scene.get(name)
            west_90 = body.orientation(0.0)[:3, 2]
            ahead = body.local_vel / np.linalg.norm(body.local_vel)
            self.assertGreater(sign * float(west_90 @ ahead), 0.99, name)

    def test_iapetus_shows_its_dark_side_ahead_and_its_bright_side_behind(self):
        body = self.scene.get("Iapetus")
        image = np.asarray(Image.open(assets.texture_path("Iapetus")).convert("L"), dtype=float) / 255.0
        height, width = image.shape
        turn = body.orientation(0.0)[:3, :3]
        ahead = body.local_vel / np.linalg.norm(body.local_vel)
        means = []
        for direction in (ahead, -ahead):
            local = turn.T @ direction
            u = (math.atan2(-local[2], local[0]) + math.pi) / (2.0 * math.pi)
            column = int(u * width) % width
            means.append(image[height // 3: 2 * height // 3, max(column - 20, 0): column + 20].mean())
        self.assertLess(means[0], 0.15)
        self.assertGreater(means[1], 0.5)

    def test_unlocked_when_the_parent_is_not_a_planet_or_there_is_no_motion(self):
        sun = Body("Sun", "star", 695700.0)
        moon = Body("Moon", "moon", 1737.4, rotation_hours=655.72)
        scene = Scene()
        scene.add(sun)
        scene.add(moon, sun, (1.5e8, 0.0, 0.0), velocity=(0.0, 0.0, -30.0))
        self.assertTrue(moon.locked)
        self.assertIsNone(moon.lock_frame())
        self.assertAlmostEqual(moon.spin_deg(655.72 * 3600.0 / 2.0), 180.0, places=6)
        earth = Body("Earth", "planet", 6378.137)
        other = Scene()
        other.add(earth)
        still = other.add(Body("Moon", "moon", 1737.4), earth, (384400.0, 0.0, 0.0))
        self.assertIsNone(still.lock_frame())
        np.testing.assert_allclose(still.axis(), (0.0, 1.0, 0.0), atol=1e-12)
        with self.assertRaises(ValueError):
            other.add(Body("Io", "moon", 1821.6), earth, (1.0, 0.0, 0.0), velocity=(0.0, float("nan"), 0.0))

    def test_set_velocities(self):
        scene = Scene()
        scene.add(Body("Earth", "planet", 6378.137))
        scene.add(Body("Moon", "moon", 1737.4), scene.get("Earth"), (384400.0, 0.0, 0.0))
        scene.set_velocities([(0.0, 0.0, 0.0), (0.0, 0.0, -1.0)])
        np.testing.assert_allclose(scene.get("Moon").axis(), (0.0, 1.0, 0.0), atol=1e-12)
        with self.assertRaises(ValueError):
            scene.set_velocities(np.zeros((3, 3)))


class BodyTests(unittest.TestCase):
    def test_bad_values_are_refused(self):
        with self.assertRaises(ValueError):
            Body("X", "comet", 1.0)
        with self.assertRaises(ValueError):
            Body("X", "planet", -1.0)
        with self.assertRaises(ValueError):
            Body("X", "planet", 10.0, 11.0)
        with self.assertRaises(ValueError):
            Body("X", "planet", 10.0, pole_ra_deg=10.0)
        with self.assertRaises(ValueError):
            Body("X", "planet", 10.0, albedo=1.5)
        with self.assertRaises(ValueError):
            Body.from_record({"name": "X", "kind": "planet", "radius_eq": float("nan")})

    def test_colours(self):
        np.testing.assert_allclose(parse_colour("#ff8000"), (1.0, 128 / 255.0, 0.0))
        self.assertEqual(parse_colour((1.0, 0.55, 0.35)), (1.0, 0.55, 0.35))
        np.testing.assert_allclose(parse_colour((255, 128, 0)), (1.0, 128 / 255.0, 0.0))
        self.assertEqual(parse_colour(None), (0.8, 0.8, 0.8))
        with self.assertLogs("scene", level="WARNING"):
            self.assertEqual(parse_colour("orange", "X"), (0.8, 0.8, 0.8))

    def test_wrong_shape_model_radius_is_reported(self):
        with self.assertLogs("scene", level="WARNING"):
            body = Body("Bennu", "asteroid", 0.5)
        self.assertEqual(body.radius_eq, 0.5)

    def test_pole_direction(self):
        np.testing.assert_allclose(pole_direction(0.0, 90.0),
                                   (0.0, math.cos(math.radians(84381.448 / 3600.0)),
                                    -math.sin(math.radians(84381.448 / 3600.0))), atol=1e-12)
        np.testing.assert_allclose(pole_direction(270.0, 90.0 - 84381.448 / 3600.0), (0.0, 1.0, 0.0), atol=1e-12)

    def test_align_up_to(self):
        for axis in ((0.0, 1.0, 0.0), (0.0, -1.0, 0.0), (1.0, 0.0, 0.0), (0.3, -0.5, 0.8)):
            unit = np.array(axis) / np.linalg.norm(axis)
            turned = (align_up_to(axis) @ np.array([0.0, 1.0, 0.0, 0.0]))[:3]
            np.testing.assert_allclose(turned, unit, atol=1e-12)


class SceneTests(unittest.TestCase):
    def build(self):
        scene = Scene()
        sun = scene.add(Body("Sun", "star", 10.0))
        planet = scene.add(Body("Planet", "planet", 5.0), sun, (100.0, 0.0, 0.0))
        scene.add(Body("Moon A", "moon", 1.0), planet, (0.0, 10.0, 0.0))
        scene.add(Body("Moon B", "moon"), planet, (0.0, 0.0, -20.0))
        scene.add(Body("Other", "planet", 4.0), sun, (-300.0, 0.0, 0.0))
        scene.update_world()
        return scene

    def test_hierarchy(self):
        scene = self.build()
        np.testing.assert_allclose(scene.get("Moon A").world, (100.0, 10.0, 0.0))
        scene.set_local("Planet", (200.0, 0.0, 0.0))
        scene.update_world()
        np.testing.assert_allclose(scene.get("Moon B").world, (200.0, 0.0, -20.0))

    def test_set_locals_takes_one_row_per_body(self):
        scene = self.build()
        locals_km = np.arange(15.0).reshape(5, 3)
        scene.set_locals(locals_km)
        scene.update_world()
        np.testing.assert_allclose(scene.get("Moon A").world, locals_km[0] + locals_km[1] + locals_km[2])
        with self.assertRaises(ValueError):
            scene.set_locals(np.zeros((4, 3)))
        locals_km[3, 1] = np.nan
        with self.assertRaises(ValueError):
            scene.set_locals(locals_km)

    def test_remove_moves_children_to_the_parent_and_shifts_indices(self):
        scene = self.build()
        before = {body.name: body.world.copy() for body in scene.bodies}
        scene.remove(scene.get("Planet"))
        self.assertEqual(scene.names(), ["Sun", "Moon A", "Moon B", "Other"])
        for name in ("Moon A", "Moon B"):
            self.assertEqual(scene.get(name).parent.name, "Sun")
            np.testing.assert_allclose(scene.get(name).world, before[name])
            np.testing.assert_allclose(scene.get(name).local, before[name])
        with self.assertRaises(ValueError):
            scene.remove(Body("Stranger", "planet", 1.0))

    def test_add_at_an_index(self):
        scene = self.build()
        scene.add(Body("New", "planet", 2.0), scene.get("Sun"), (0.0, 50.0, 0.0), index=1)
        self.assertEqual(scene.names()[:3], ["Sun", "New", "Planet"])
        np.testing.assert_allclose(scene.get("New").world, (0.0, 50.0, 0.0))
        with self.assertRaises(ValueError):
            scene.add(Body("New", "planet", 2.0))
        with self.assertRaises(ValueError):
            scene.add(Body("Far", "planet", 2.0), index=99)
        with self.assertRaises(ValueError):
            scene.add(Body("Bad", "planet", 2.0), local=(0.0, float("inf"), 0.0))

    def test_broken_parent_link_is_reported(self):
        scene = self.build()
        scene.get("Planet").children.remove(scene.get("Moon A"))
        with self.assertRaises(RuntimeError):
            scene.update_world()

    def test_records_must_list_parents_first(self):
        records = [{"name": "Moon", "kind": "moon", "parent": "Earth", "radius_eq": 1.0}]
        with self.assertRaises(ValueError):
            Scene.from_records(records, [np.zeros(3)])
        with self.assertRaises(ValueError):
            Scene.from_records(records, [])


if __name__ == "__main__":
    unittest.main()
