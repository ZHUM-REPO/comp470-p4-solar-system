import logging
import math
import unittest
import warnings
from unittest import mock

import numpy as np

from engine_tests import support

import kepler
import physics

log = logging.getLogger(__name__)
TOY_STAR_GM = 2.0e11
TOY_PLANET_GM = 4.0e5
TOY_PLANET_KM = 1.0e8
TOY_MOON_KM = 4.0e5
FRAME_S = 5.0e6


def setUpModule():
    support.setup_logging()
    log.info("escaped moon tests on a made-up star, planet and moon")


def toy(moon_speed, moon_gm=0.0):
    records = [{"name": "Star", "parent": None, "gm": TOY_STAR_GM},
               {"name": "Planet", "parent": "Star", "gm": TOY_PLANET_GM},
               {"name": "Moon", "parent": "Planet", "gm": moon_gm}]
    states = [((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
              ((TOY_PLANET_KM, 0.0, 0.0), (0.0, math.sqrt(TOY_STAR_GM / TOY_PLANET_KM), 0.0)),
              ((TOY_MOON_KM, 0.0, 0.0), (0.0, moon_speed, 0.0))]
    return physics.Physics(records, states)


def world(sim):
    local = sim.local_positions()
    out = local.copy()
    for i in np.argsort(sim.depth):
        if sim.parent[i] >= 0:
            out[i] = local[i] + out[sim.parent[i]]
    return out


class SolverTests(unittest.TestCase):
    def strict(self):
        caught = warnings.catch_warnings()
        caught.__enter__()
        self.addCleanup(caught.__exit__, None, None, None)
        warnings.simplefilter("error", RuntimeWarning)

    def test_a_fast_pass_far_from_a_small_mass_ends_where_a_straight_line_does(self):
        self.strict()
        r = np.array([1.9e8, -7.0e5, -1.06e9])
        v = np.array([1.6, -0.06, -101.9])
        r1, v1 = kepler.propagate(r, v, TOY_PLANET_GM, FRAME_S)
        self.assertTrue(np.isfinite(r1).all() and np.isfinite(v1).all())
        self.assertLess(float(np.linalg.norm(r1[0] - (r + v * FRAME_S))), 10.0)
        energy = 0.5 * float(v @ v) - TOY_PLANET_GM / float(np.linalg.norm(r))
        after = 0.5 * float(v1[0] @ v1[0]) - TOY_PLANET_GM / float(np.linalg.norm(r1[0]))
        self.assertAlmostEqual(after / energy, 1.0, places=11)
        np.testing.assert_allclose(np.cross(r1[0], v1[0]), np.cross(r, v), rtol=1e-11)
        r2, v2 = kepler.propagate(r1, v1, TOY_PLANET_GM, -FRAME_S)
        np.testing.assert_allclose(r2[0], r, rtol=1e-10, atol=1e-3)
        np.testing.assert_allclose(v2[0], v, rtol=1e-10, atol=1e-9)

    def test_an_inbound_pass_is_turned_by_the_angle_of_its_hyperbola(self):
        self.strict()
        miss, speed = 3.0e5, 80.0
        r = np.array([2.0e9, miss, 0.0])
        v = np.array([-speed, 0.0, 0.0])
        r1, v1 = kepler.propagate(r, v, TOY_PLANET_GM, 6.0e7)
        self.assertTrue(np.isfinite(r1).all() and np.isfinite(v1).all())
        self.assertLess(r1[0][0], -2.0e9)
        turn = math.acos(float(v1[0] @ v) / (float(np.linalg.norm(v1[0])) * speed))
        self.assertAlmostEqual(turn, 2.0 * math.atan(TOY_PLANET_GM / (miss * speed * speed)), delta=1e-9)
        r2, _ = kepler.propagate(r1, v1, TOY_PLANET_GM, -6.0e7)
        np.testing.assert_allclose(r2[0], r, rtol=1e-9, atol=1.0)

    def test_the_fallback_is_logged_once_in_a_while_and_not_every_time(self):
        r = np.array([1.9e8, -7.0e5, -1.06e9])
        v = np.array([1.6, -0.06, -101.9])
        with mock.patch.object(kepler, "slow_calls", 0):
            with self.assertLogs("kepler", level="INFO") as logs:
                kepler.propagate(r, v, TOY_PLANET_GM, FRAME_S)
            self.assertEqual(len(logs.output), 1)
            self.assertIn("so bisection finished them", logs.output[0])
            with self.assertNoLogs("kepler", level="INFO"):
                for _ in range(5):
                    kepler.propagate(r, v, TOY_PLANET_GM, FRAME_S)
            self.assertEqual(kepler.slow_calls, 6)

    def test_ordinary_orbits_do_not_need_the_fallback(self):
        self.strict()
        radius = 1.0e5
        speed = math.sqrt(TOY_PLANET_GM / radius)
        quarter = 0.5 * math.pi * radius / speed
        with mock.patch.object(kepler, "bisect", side_effect=AssertionError("the fallback ran")) as fallback:
            r1, v1 = kepler.propagate([radius, 0.0, 0.0], [0.0, speed, 0.0], TOY_PLANET_GM, quarter)
            np.testing.assert_allclose(r1[0], [0.0, radius, 0.0], atol=1e-6)
            np.testing.assert_allclose(v1[0], [-speed, 0.0, 0.0], atol=1e-11)
            r2, v2 = kepler.propagate([radius, 0.0, 0.0], [0.0, 3.0 * speed, 0.0], TOY_PLANET_GM, 4.0e4)
            r3, _ = kepler.propagate(r2, v2, TOY_PLANET_GM, -4.0e4)
            np.testing.assert_allclose(r3[0], [radius, 0.0, 0.0], atol=1e-6)
            many_r = np.tile([radius, 0.0, 0.0], (50, 1)) * np.linspace(1.0, 40.0, 50)[:, None]
            many_v = np.tile([0.0, speed, 0.0], (50, 1)) * np.linspace(0.2, 3.0, 50)[:, None]
            r4, v4 = kepler.propagate(many_r, many_v, TOY_PLANET_GM, 7.0e5)
            self.assertTrue(np.isfinite(r4).all() and np.isfinite(v4).all())
        fallback.assert_not_called()


class RailsTests(unittest.TestCase):
    def test_a_moon_pulled_off_its_planet_goes_round_the_star_while_its_planet_is_on_rails(self):
        sim = toy(3.0)
        start = world(sim)[2]
        speed = np.array([0.0, math.sqrt(TOY_STAR_GM / TOY_PLANET_KM) + 3.0, 0.0])
        self.assertFalse(math.isfinite(float(kepler.period(sim.pos[2], sim.vel[2], TOY_PLANET_GM)[0])))
        year = float(kepler.period(start, speed, TOY_STAR_GM)[0])
        self.assertTrue(math.isfinite(year))
        nearest = float(np.linalg.norm(start))
        farthest = 2.0 * (TOY_STAR_GM * (year / (2.0 * math.pi)) ** 2) ** (1.0 / 3.0) - nearest
        self.assertGreater(farthest, 1.2 * nearest)
        with warnings.catch_warnings():
            warnings.simplefilter("error", RuntimeWarning)
            with self.assertLogs("physics", level="INFO") as logs:
                for frame in range(1, 13):
                    sim.advance(FRAME_S)
                    self.assertEqual(list(sim.on_rails()), [False, True, True], frame)
                    want, _ = kepler.propagate(start, speed, TOY_STAR_GM, frame * FRAME_S)
                    here = world(sim)[2]
                    np.testing.assert_allclose(here, want[0], rtol=1e-9, atol=1.0)
                    self.assertGreater(float(np.linalg.norm(here)), nearest * (1.0 - 1e-9))
                    self.assertLess(float(np.linalg.norm(here)), farthest * (1.0 + 1e-9))
        said = [line for line in logs.output if "Moon is not bound to its parent any more" in line]
        self.assertEqual(len(said), 1)
        self.assertIn("its two-body orbit around Star", said[0])
        self.assertEqual(sim.adrift, {"Moon": "Star"})
        self.assertGreater(float(np.linalg.norm(sim.local_positions()[2])), 100.0 * TOY_MOON_KM)
        with self.assertLogs("physics", level="INFO") as logs:
            sim.advance(60.0)
        self.assertEqual(list(sim.on_rails()), [False, False, False])
        self.assertTrue(any("Moon is back to its usual motion" in line for line in logs.output))
        self.assertEqual(sim.adrift, {})

    def test_a_moon_that_is_still_bound_rides_with_its_planet_as_before(self):
        for moon_gm in (0.0, 5.0e3):
            sim = toy(math.sqrt((TOY_PLANET_GM + moon_gm) / TOY_MOON_KM), moon_gm)
            want_r, want_v = kepler.propagate(sim.pos[2], sim.vel[2], TOY_PLANET_GM + moon_gm, FRAME_S)
            with self.assertNoLogs("physics", level="WARNING"):
                sim.advance(FRAME_S)
            self.assertEqual(list(sim.on_rails()), [False, True, True])
            np.testing.assert_array_equal(sim.local_positions()[2], want_r[0])
            np.testing.assert_array_equal(sim.local_velocities()[2], want_v[0])
            self.assertEqual(sim.adrift, {})

    def test_a_moon_bound_to_nothing_leaves_on_its_path_past_the_star(self):
        sim = toy(40.0, 5.0e3)
        start = world(sim)[2]
        speed = np.array([0.0, math.sqrt(TOY_STAR_GM / TOY_PLANET_KM) + 40.0, 0.0])
        self.assertFalse(math.isfinite(float(kepler.period(start, speed, TOY_STAR_GM + 5.0e3)[0])))
        with warnings.catch_warnings():
            warnings.simplefilter("error", RuntimeWarning)
            for frame in range(1, 9):
                sim.advance(FRAME_S)
                want, _ = kepler.propagate(start, speed, TOY_STAR_GM + 5.0e3, frame * FRAME_S)
                np.testing.assert_allclose(world(sim)[2], want[0], rtol=1e-9, atol=1.0)
        self.assertEqual(sim.adrift, {"Moon": "Star"})
        self.assertTrue(np.isfinite(sim.local_positions()).all() and np.isfinite(sim.local_velocities()).all())

    def test_several_escaped_moons_are_moved_in_one_go_each_on_its_own_path(self):
        orbit = math.sqrt(TOY_STAR_GM / TOY_PLANET_KM)
        records = [{"name": "Star", "parent": None, "gm": TOY_STAR_GM},
                   {"name": "Planet", "parent": "Star", "gm": TOY_PLANET_GM},
                   {"name": "Stays", "parent": "Planet", "gm": 0.0},
                   {"name": "Slow", "parent": "Planet", "gm": 0.0},
                   {"name": "Fast", "parent": "Planet", "gm": 5.0e3},
                   {"name": "Back", "parent": "Planet", "gm": 0.0}]
        states = [((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
                  ((TOY_PLANET_KM, 0.0, 0.0), (0.0, orbit, 0.0)),
                  ((TOY_MOON_KM, 0.0, 0.0), (0.0, 1.0, 0.0)),
                  ((0.0, TOY_MOON_KM, 0.0), (-3.0, 0.0, 0.0)),
                  ((-TOY_MOON_KM, 0.0, 0.0), (0.0, 40.0, 0.0)),
                  ((0.0, 0.0, 2.0 * TOY_MOON_KM), (0.0, -6.0, 2.0))]
        sim = physics.Physics(records, states)
        start = world(sim)
        speed = np.array([np.array(state[1]) for state in states])
        speed[2:] += speed[1]
        pull = {3: TOY_STAR_GM, 4: TOY_STAR_GM + 5.0e3, 5: TOY_STAR_GM}
        with warnings.catch_warnings():
            warnings.simplefilter("error", RuntimeWarning)
            for frame in range(1, 7):
                sim.advance(FRAME_S)
                self.assertEqual(list(sim.on_rails()), [False, True, True, True, True, True], frame)
                here = world(sim)
                for i, mu in pull.items():
                    want, _ = kepler.propagate(start[i], speed[i], mu, frame * FRAME_S)
                    np.testing.assert_allclose(here[i], want[0], rtol=1e-9, atol=1.0, err_msg=f"{records[i]['name']} {frame}")
                self.assertAlmostEqual(float(np.linalg.norm(here[2] - here[1])), TOY_MOON_KM, delta=1e-3)
        self.assertEqual(sim.adrift, {"Slow": "Star", "Fast": "Star", "Back": "Star"})

    def test_with_no_mass_to_go_round_it_keeps_a_straight_line(self):
        records = [{"name": "Hub", "parent": None, "gm": 0.0},
                   {"name": "Heavy", "parent": "Hub", "gm": 1.0e6},
                   {"name": "Speck", "parent": "Heavy", "gm": 0.0}]
        states = [((0.0, 0.0, 0.0), (0.0, 0.0, 0.0)),
                  ((1.0e4, 0.0, 0.0), (0.0, 0.1, 0.0)),
                  ((5.0e4, 0.0, 0.0), (0.0, 20.0, 0.0))]
        sim = physics.Physics(records, states)
        start = world(sim)[2]
        step = 1.0e5
        with warnings.catch_warnings():
            warnings.simplefilter("error", RuntimeWarning)
            for frame in range(1, 6):
                sim.advance(step)
                self.assertEqual(list(sim.on_rails()), [False, True, True], frame)
                np.testing.assert_allclose(world(sim)[2], start + np.array([0.0, 20.1, 0.0]) * frame * step,
                                           rtol=1e-12, atol=1e-6)
        self.assertEqual(sim.adrift, {"Speck": "Hub"})


if __name__ == "__main__":
    unittest.main()
