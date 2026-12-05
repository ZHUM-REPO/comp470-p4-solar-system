import logging
import math

import numpy as np

import physics as physics_module
from checks.support import ecliptic_longitude, load_data, make_physics, markdown_table, setup_logging

log = logging.getLogger("checks.periods")
STEP_S = physics_module.MAX_SUBSTEP_S
LONG_STEP_S = 6 * 3600.0
LONG_RUN_DAYS = 800.0
TOLERANCE = 0.002
AVERAGE_SPAN_DAYS = 365.25


def measure_periods(physics, names, revolutions, step_s, max_days):
    idx = [physics.names.index(n) for n in names]
    start = ecliptic_longitude(physics.local_positions()[idx])
    prev = start.copy()
    unwrapped = np.zeros(len(idx))
    found = {}
    t = 0.0
    while len(found) < len(idx) and t < max_days * 86400.0:
        physics.advance(step_s)
        t += step_s
        lon = ecliptic_longitude(physics.local_positions()[idx])
        step = (lon - prev + math.pi) % (2 * math.pi) - math.pi
        before = unwrapped.copy()
        unwrapped += step
        prev = lon
        for k, name in enumerate(names):
            goal = 2 * math.pi * revolutions[name]
            if name not in found and unwrapped[k] >= goal:
                frac = (goal - before[k]) / (unwrapped[k] - before[k])
                found[name] = (t - step_s + frac * step_s) / revolutions[name]
                log.info("%s: %d revolutions, mean period %.4f days", name, revolutions[name], found[name] / 86400.0)
    return found


def run():
    data = load_data()
    day = data["day_s"]
    nasa = {p["name"]: p["days"] for p in data["nasa_periods"]}
    jpl = {p["name"]: p["years"] * 365.25 for p in data["jpl_periods"]}
    names = [b["name"] for b in data["bodies"] if b["name"] in nasa]
    reference = {n: jpl.get(n, nasa[n]) for n in names}
    revolutions = {n: max(1, int(AVERAGE_SPAN_DAYS // reference[n])) for n in names}
    short = [n for n in names if reference[n] * revolutions[n] <= LONG_RUN_DAYS]
    long = [n for n in names if n not in short]
    step_of = {n: STEP_S for n in short} | {n: LONG_STEP_S for n in long}
    found = measure_periods(make_physics(max_substep=STEP_S, rails=False), short, revolutions, STEP_S,
                            LONG_RUN_DAYS * 1.2)
    found |= measure_periods(make_physics(max_substep=LONG_STEP_S, rails=False), long, revolutions, LONG_STEP_S,
                             max(reference.values()) * 1.2)
    rows, ok = [], True
    for name in names:
        if name not in found:
            ok = False
            rows.append([name, "not completed", f"{nasa[name]:,}", "", "", "NO"])
            continue
        sim = found[name] / day
        err = sim / reference[name] - 1.0
        passed = abs(err) <= TOLERANCE
        ok &= passed
        ref_label = "JPL sidereal" if name in jpl else "NASA sidereal"
        rows.append([name, f"{step_of[name] / 3600:g} h", revolutions[name], f"{sim:,.3f}", f"{reference[name]:,.3f} ({ref_label})",
                     f"{err * 100:+.3f}%", f"{nasa[name]:,}", "yes" if passed else "NO"])
    text = ("### Orbital periods\n\nFull N-body runs (rails off, leapfrog) of the Sun, the 8 planets and the Moon "
            f"from JPL Horizons states on " + data["epoch"] + ". The simulated period is "
            "the time to complete 360° of ecliptic longitude around the parent (the Sun, or the Earth for the Moon) "
            f"in a fixed J2000 frame, averaged over as many revolutions as fit in {AVERAGE_SPAN_DAYS:g} days (at least "
            "one); it is never typed in, so it is a sidereal period. Pass: within "
            f"{TOLERANCE * 100:g}% of the reference sidereal period.\n\n"
            + markdown_table(["Body", "Step", "Revolutions", "Simulated (days)", "Reference (days)", "Difference",
                              "NASA fact sheet (days)", "Pass"], rows)
            + "\n\nReferences: JPL Planetary Physical Parameters sidereal orbital periods (years × 365.25 days) for "
            "the planets, and NASA's Moon fact sheet for the Moon. NASA's planetary fact sheet is shown for comparison "
            "but is not the reference for the planets: its notes define their 'Orbital Period' as the tropical period "
            "(equinox to equinox), which is shorter than the sidereal period because the equinox precesses. This "
            "matters most for the slow outer planets (Neptune: 59,800 tropical vs about 60,190 sidereal days). "
            "A single revolution differs slightly from the long-term mean because the planets perturb each other.\n\n"
            f"Bodies whose measurement fits in {LONG_RUN_DAYS:g} days run at the program's default sub-step "
            f"({STEP_S / 3600:g} h); the outer planets need a 165-year run and use {LONG_STEP_S / 3600:g} h steps "
            "to keep it short. Step size matters for fast orbits: at 6 h steps (about 109 steps per orbit) the Moon's "
            "simulated period comes out about 0.1% long, against 0.00% at 1 h. That is the accuracy cost of the "
            "rails threshold of 100 steps per orbit.\n")
    return ok, text


if __name__ == "__main__":
    setup_logging()
    passed, report = run()
    print(report)
    raise SystemExit(0 if passed else 1)
