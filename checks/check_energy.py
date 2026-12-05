import logging

import numpy as np

import physics as physics_module
from checks.support import load_data, make_physics, markdown_table, setup_logging

log = logging.getLogger("checks.energy")
STEP_S = physics_module.MAX_SUBSTEP_S
ENERGY_YEARS = 10
ENERGY_LIMIT = 1e-6
FRAME_FPS = 60.0
REVERSE_SPEEDS = [(86400.0, "1 day/s", 1), (365.25 * 86400.0, "1 year/s", 10), (3652.5 * 86400.0, "10 years/s", 10)]
REVERSE_LIMIT_KM = 1.0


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
            "time-reversible, so the only error left is floating-point rounding.\n")
    return ok, text


if __name__ == "__main__":
    setup_logging()
    passed, report = run()
    print(report)
    raise SystemExit(0 if passed else 1)
