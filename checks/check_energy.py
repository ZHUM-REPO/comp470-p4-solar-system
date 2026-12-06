import importlib
import logging

import numpy as np

import kepler
import physics as physics_module
from checks.support import ROOT, load_data, make_physics, markdown_table, setup_logging
from physics import MASSLESS_RAILS_OFF_STEPS, MASSLESS_RAILS_ON_STEPS, RAILS_OFF_STEPS, RAILS_ON_STEPS, Physics, rails_steps

log = logging.getLogger("checks.energy")
STEP_S = physics_module.MAX_SUBSTEP_S
ENERGY_YEARS = 10
ENERGY_LIMIT = 1e-6
FRAME_FPS = 60.0
REVERSE_SPEEDS = [(86400.0, "1 day/s", 1), (365.25 * 86400.0, "1 year/s", 10), (3652.5 * 86400.0, "10 years/s", 10)]
REVERSE_LIMIT_KM = 1.0
BAND_STEPS = 110.0
FAST_STEPS = 50.0
BAND_ORBITS = 2
FAST_FRAMES = 10
CATALOGUE_PLAN = [(86400.0, 30.0), (365.25 * 86400.0, 3652.5)]


def energy_drift(day):
    physics = make_physics(max_substep=STEP_S, rails=False)
    e0 = physics.energy()
    steps = int(ENERGY_YEARS * 365.25 * day / STEP_S)
    worst = 0.0
    for k in range(steps):
        physics.advance(STEP_S)
        if k % 24 == 0:
            worst = max(worst, abs(physics.energy() / e0 - 1.0))
    final = abs(physics.energy() / e0 - 1.0)
    log.info("energy over %d years at %g s steps: max drift %.3e, final %.3e", ENERGY_YEARS, STEP_S, worst, final)
    return steps, worst, final


def reversal(rate, years):
    physics = make_physics()
    start = physics.world_positions()
    frame = rate / FRAME_FPS
    frames = int(round(years * 365.25 * 86400.0 / frame))
    railed = set()
    for _ in range(frames):
        physics.advance(frame)
        railed |= {physics.names[i] for i, r in enumerate(physics.on_rails()) if r}
    for _ in range(frames):
        physics.advance(-frame)
    err = np.linalg.norm(physics.world_positions() - start, axis=1)
    worst = int(np.argmax(err))
    log.info("reverse test at %g s per frame: worst %s %.3e km, rails used by %s", frame, physics.names[worst],
             err[worst], sorted(railed))
    return float(err[worst]), physics.names[worst], sorted(railed), frames


def band_reversal(change_speed):
    physics = make_physics(["Sun", "Earth", "Moon"], max_substep=1.0e12, max_substeps=1)
    moon = physics.names.index("Moon")
    period = float(kepler.period(physics.local_positions()[moon], physics.local_velocities()[moon],
                                 physics.gm[physics.parent[moon]] + physics.gm[moon])[0])
    slow = period / BAND_STEPS
    fast = period / FAST_STEPS if change_speed else slow
    plan = [slow] * int(BAND_ORBITS * BAND_STEPS) + [fast] * FAST_FRAMES
    start = physics.local_positions()[moon].copy()
    forward = []
    for dt in plan:
        physics.advance(dt)
        forward.append(physics.on_rails()[moon])
    back = []
    for dt in reversed(plan):
        physics.advance(-dt)
        back.append(physics.on_rails()[moon])
    err = float(np.linalg.norm(physics.local_positions()[moon] - start))
    slow_frames = int(BAND_ORBITS * BAND_STEPS)
    mode = lambda flags: "rails" if any(flags) else "N-body"
    log.info("band reversal (speed change %s): Moon back within %.3g km; slow leg forward %s, back %s",
             change_speed, err, mode(forward[:slow_frames]), mode(back[-slow_frames:]))
    return err, mode(forward[:slow_frames]), mode(back[-slow_frames:])


def catalogue_reversal():
    if not (ROOT / "bodies.py").exists():
        return None
    bodies = importlib.import_module("bodies")
    records, states = bodies.load_bodies()
    physics = Physics(records, states)
    start = physics.world_positions()
    slow_h = physics.max_substep
    for rate, _ in CATALOGUE_PLAN[:1]:
        slow_h = min(slow_h, rate / FRAME_FPS)
    pos, vel = physics.local_positions(), physics.local_velocities()
    child = np.nonzero(physics.parent >= 0)[0]
    periods = kepler.period(pos[child], vel[child], physics.gm[physics.parent[child]] + physics.gm[child])
    steps = periods / slow_h
    on_steps, off_steps = rails_steps(physics.gm[child])
    in_band = [(physics.names[i], float(n)) for i, n, lo, hi in zip(child, steps, on_steps, off_steps) if lo <= n < hi]
    plan = []
    for rate, days in CATALOGUE_PLAN:
        frame = rate / FRAME_FPS
        plan += [frame] * int(round(days * 86400.0 / frame))
    for dt in plan:
        physics.advance(dt)
    for dt in reversed(plan):
        physics.advance(-dt)
    err = np.linalg.norm(physics.world_positions() - start, axis=1)
    worst = int(np.argmax(err))
    log.info("catalogue reversal: %d bodies, worst %s %.3g km, median %.3g km", len(err), physics.names[worst],
             err[worst], float(np.median(err)))
    return len(err), physics.names[worst], float(err[worst]), float(np.median(err)), in_band


def run():
    data = load_data()
    steps, worst, final = energy_drift(data["day_s"])
    ok = worst <= ENERGY_LIMIT
    rows = []
    for rate, label, years in REVERSE_SPEEDS:
        err, name, railed, frames = reversal(rate, years)
        passed = err <= REVERSE_LIMIT_KM
        ok &= passed
        rows.append([label, f"{years} year{'s' if years != 1 else ''}", frames, ", ".join(railed) or "none", f"{err:.2e} ({name})",
                     "yes" if passed else "NO"])
    text = ("### Energy and time reversal\n\n"
            f"Total energy of the Sun, 8 planets and the Moon over {ENERGY_YEARS} years, full N-body with rails off "
            f"and {STEP_S / 3600:g} h steps ({steps:,} steps): largest relative drift |E/E₀ − 1| = {worst:.2e}, "
            f"{final:.2e} at the end (pass: below {ENERGY_LIMIT:g}). Leapfrog is symplectic: the energy error "
            "stays bounded instead of building up (the final drift is below the largest).\n\n"
            "Time reversal: run forward in frames of the given speed at "
            f"{FRAME_FPS:g} frames per second, then backward the same number of frames, with rails on as in the "
            "program. The table gives the largest distance of any body from its starting position.\n\n"
            + markdown_table(["Speed", "Run", "Frames each way", "Bodies on rails", "Largest return error (km)",
                              "Pass"], rows)
            + f"\n\nPass: every body back within {REVERSE_LIMIT_KM:g} km. Leapfrog and the two-body ellipse are both "
            "time-reversible, so at a constant speed the only error left is floating-point rounding.\n")
    same_err, same_fwd, same_back = band_reversal(False)
    change_err, change_fwd, change_back = band_reversal(True)
    band_rows = [["Constant speed", same_fwd, same_back, f"{same_err:.2e}"],
                 ["Speed raised, then lowered", change_fwd, change_back, f"{change_err:,.0f}"]]
    text += ("\n#### Reversal after a speed change\n\n"
             f"A body goes on rails below {RAILS_ON_STEPS:g} sub-steps per orbit and comes back only once it would get at least "
             f"{RAILS_OFF_STEPS:g} ({MASSLESS_RAILS_ON_STEPS:g} and {MASSLESS_RAILS_OFF_STEPS:g} for a body without mass). In between it keeps the mode it already has, which stops it flickering, but it "
             "also means the mode depends on what happened before. Test: the Moon at "
             f"{BAND_STEPS:g} sub-steps per orbit for {BAND_ORBITS} orbits, then {FAST_FRAMES} frames at "
             f"{FAST_STEPS:g} (on rails), then the same frames in reverse order and backwards in time.\n\n"
             + markdown_table(["Run", "Slow stretch forward", "Slow stretch backward", "Moon's return error (km)"],
                              band_rows)
             + "\n\nWith the speed raised in between, the Moon is still on rails when the slow stretch is run "
             "backwards, so it follows the two-body ellipse instead of the N-body path it took forwards, and it does "
             "not come back to its start. This is information, not pass/fail: it is the cost of the margin that "
             "stops flicker.\n")
    catalogue = catalogue_reversal()
    if catalogue is not None:
        n, name, worst_cat, median_cat, in_band = catalogue
        band_text = ", ".join(f"{b} ({k:.0f})" for b, k in in_band) or "none"
        text += (f"\nThe same effect in the full catalogue from `bodies.py` ({n} bodies): 30 days at 1 day/s, 10 "
                 "years at 1 year/s, then all of it backwards. The median body comes back within "
                 f"{median_cat:.2g} km; the worst is {name}, {worst_cat:,.0f} km off. Bodies inside the margin at "
                 f"1 day/s and {FRAME_FPS:g} frames per second (sub-steps per orbit at the start): {band_text}. "
                 "After the fast stretch they stay on rails for the slow stretch backwards.\n")
    else:
        text += ("\nThe full catalogue (`bodies.py`) is not in this folder, so its reversal test was skipped. In a "
                 "merge with Member 4's data, rerun it to see which bodies sit inside the margin at the default "
                 "speed.\n")
    return ok, text


if __name__ == "__main__":
    setup_logging()
    passed, report = run()
    print(report)
    raise SystemExit(0 if passed else 1)
