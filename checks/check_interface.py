import logging

import numpy as np

from checks.support import make_physics, markdown_table, setup_logging

log = logging.getLogger("checks.interface")
BODIES = ["Sun", "Earth", "Moon", "Mars", "Jupiter"]
TOL = 1e-9


def close(a, b):
    a, b = np.asarray(a, float), np.asarray(b, float)
    return bool(np.all(np.abs(a - b) <= TOL * np.maximum(1.0, np.abs(b))))


def run():
    results = []

    def check(name, passed, detail):
        results.append([name, detail, "yes" if passed else "NO"])
        log.info("%s: %s (%s)", name, "pass" if passed else "FAIL", detail)

    p = make_physics(BODIES)
    n = len(p.names)
    check("local_positions / local_velocities", p.local_positions().shape == (n, 3)
          and p.local_velocities().shape == (n, 3) and p.local_positions().dtype == np.float64,
          "(n, 3) float64 arrays, km and km/s, relative to the parent")
    rails = p.on_rails()
    check("on_rails", isinstance(rails, list) and len(rails) == n and all(type(r) is bool for r in rails),
          "list of Python bools, one per body")
    earth, moon, sun = p.names.index("Earth"), p.names.index("Moon"), p.names.index("Sun")
    world = p.world_positions()
    pulls = dict(p.pulls_on(earth))
    d = world[moon] - world[earth]
    expect = p.gm[moon] * d / np.linalg.norm(d) ** 3
    check("pulls_on", earth not in pulls and set(pulls) == {j for j in range(n) if p.gm[j] > 0 and j != earth}
          and close(pulls[moon], expect), "(j, km/s² vector) for every massive j ≠ i; matches GM·d/‖d‖³")
    p.set_gm(earth, p.gm[earth] * 10.0)
    check("set_gm", close(dict(p.pulls_on(moon))[earth] / 10.0,
                          (p.gm[earth] / 10.0) * (world[earth] - world[moon]) / np.linalg.norm(world[earth] - world[moon]) ** 3),
          "GM in km³/s²; the pulls follow at once")
    before_w = p.world_positions()[moon].copy()
    before_v = p.world_velocities()[moon].copy()
    mars = p.names.index("Mars")
    p.remove_body(earth)
    m2 = p.names.index("Moon")
    check("remove_body", p.names == [x for x in BODIES if x != "Earth"] and m2 == moon - 1
          and p.parent[m2] == p.names.index("Sun") and close(p.world_positions()[m2], before_w)
          and close(p.world_velocities()[m2], before_v) and p.names.index("Mars") == mars - 1,
          "later indices shift down by one; children move to the parent and keep world position and velocity")
    rec = {"name": "Visitor", "kind": "star", "parent": "Sun", "gm": 132712440041.93938}
    state = (np.array([1.0e9, 0.0, 0.0]), np.array([0.0, 0.0, 25.0]))
    idx = p.add_body(rec, state)
    check("add_body", idx == len(p.names) - 1 and close(p.local_positions()[idx], state[0])
          and close(p.local_velocities()[idx], state[1]) and len(p.on_rails()) == len(p.names),
          "state relative to the parent (named in the record), world axes; returns the new index")
    p.advance(86400.0)
    p.advance(-86400.0)
    check("advance", np.all(np.isfinite(p.local_positions())), "accepts negative dt (time reversed)")
    ok = all(r[2] == "yes" for r in results)
    text = ("### Interface\n\nThe physics interface used by ZZ and Member 3, checked call by call on the Sun, Earth, "
            "Moon, Mars and Jupiter.\n\n" + markdown_table(["Call", "Behaviour", "Pass"], results) + "\n")
    return ok, text


if __name__ == "__main__":
    setup_logging()
    passed, report = run()
    print(report)
    raise SystemExit(0 if passed else 1)
