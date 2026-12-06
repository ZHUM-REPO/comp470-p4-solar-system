import logging
import time

import numpy as np

import physics as physics_module
from checks.support import records_and_states, markdown_table, setup_logging
from physics import Physics

log = logging.getLogger("checks.speed")
EXTRA_MASSIVE = 40
EXTRA_MASSLESS = 200
TEST_GM = 1.0
SEED = 470
FPS = 60.0
RATES = [(86400.0, "1 day/s"), (30 * 86400.0, "30 days/s"), (365.25 * 86400.0, "1 year/s"),
         (3652.5 * 86400.0, "10 years/s")]
FRAMES = 30
BUDGET_MS = 1000.0 / FPS


def synthetic_system():
    records, states = records_and_states()
    rng = np.random.default_rng(SEED)
    hosts = [r["name"] for r in records if r["kind"] == "planet"]
    gm = {r["name"]: r["gm"] for r in records}
    for k in range(EXTRA_MASSIVE + EXTRA_MASSLESS):
        host = hosts[k % len(hosts)]
        radius = rng.uniform(1.0e4, 2.0e6)
        speed = np.sqrt(gm[host] / radius)
        a = rng.uniform(0, 2 * np.pi)
        tilt = rng.uniform(-0.3, 0.3)
        pos = radius * np.array([np.cos(a), np.sin(tilt) * np.sin(a), np.sin(a)])
        vel = speed * np.array([-np.sin(a), np.sin(tilt) * np.cos(a), np.cos(a)])
        records.append({"name": f"test moon {k}", "kind": "moon", "parent": host,
                        "gm": TEST_GM if k < EXTRA_MASSIVE else None})
        states.append((pos, vel))
    return records, states


def run():
    records, states = synthetic_system()
    rows = []
    for rate, label in RATES:
        physics = Physics(records, states)
        dt = rate / FPS
        physics.advance(dt)
        start = time.perf_counter()
        for _ in range(FRAMES):
            physics.advance(dt)
        ms = (time.perf_counter() - start) / FRAMES * 1000.0
        on = sum(physics.on_rails())
        rows.append([label, physics.substeps_for(dt), f"{ms:.1f}", f"{on} of {len(physics.names)}"])
        log.info("%s: %.1f ms per frame, %d sub-steps, %d on rails", label, ms, physics.substeps_for(dt), on)
    text = ("### Speed\n\n"
            f"A test system of the Sun, 8 planets and the Moon plus {EXTRA_MASSIVE} massive and {EXTRA_MASSLESS} "
            "massless test moons on random circular orbits, roughly the size of the full catalogue. Physics time "
            f"per frame at {FPS:g} frames per second, averaged over {FRAMES} frames (sub-steps of at most "
            f"{physics_module.MAX_SUBSTEP_S / 3600:g} h, at most {physics_module.MAX_SUBSTEPS} per frame).\n\n"
            + markdown_table(["Speed", "Sub-steps per frame", "Physics ms per frame", "On rails"], rows)
            + f"\n\nThe frame budget at {FPS:g} fps is {BUDGET_MS:.1f} ms for everything, drawing included. "
            "Measured on the machine that ran the checks; these are information, not pass/fail.\n")
    return None, text


if __name__ == "__main__":
    setup_logging()
    _, report = run()
    print(report)
