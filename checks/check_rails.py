import logging

import numpy as np

import kepler
from checks.support import make_physics, markdown_table, setup_logging
from physics import MASSLESS_RAILS_OFF_STEPS, MASSLESS_RAILS_ON_STEPS, RAILS_OFF_STEPS, RAILS_ON_STEPS

log = logging.getLogger("checks.rails")
BODIES = ["Sun", "Earth", "Moon"]
FPS = 60.0
SLOW_RATE = 86400.0
FAST_RATE = 3652.5 * 86400.0
SLOW_FRAMES = 30
FAST_FRAMES = 3
FLICKER_FRAMES = 200
FLICKER_SPREAD = 0.02
JUMP_LIMIT = 0.01


def timeline():
    return [SLOW_RATE / FPS] * SLOW_FRAMES + [FAST_RATE / FPS] * FAST_FRAMES + [SLOW_RATE / FPS] * SLOW_FRAMES


def jump_test():
    physics = make_physics(BODIES)
    reference = make_physics(BODIES, max_substeps=10 ** 7, rails=False)
    moon = physics.names.index("Moon")
    ratios, switches, drift = [], [], []
    was = False
    for k, dt in enumerate(timeline()):
        x0 = physics.local_positions()[moon]
        v0 = physics.local_velocities()[moon]
        physics.advance(dt)
        reference.advance(dt)
        now = physics.on_rails()[moon]
        if now != was:
            switches.append((k, "on" if now else "off"))
            was = now
        x1 = physics.local_positions()[moon]
        if not now:
            predicted, _ = kepler.propagate(x0, v0, physics.gm[physics.parent[moon]] + physics.gm[moon], dt)
            ratios.append(float(np.linalg.norm(x1 - x0) / np.linalg.norm(predicted[0] - x0)))
        drift.append(float(np.linalg.norm(x1 - reference.local_positions()[moon])))
    radius = float(np.linalg.norm(physics.local_positions()[moon]))
    worst_ratio = max(abs(r - 1.0) for r in ratios)
    log.info("rails jump test: switches %s, worst step ratio deviation %.2e, largest drift %.0f km",
             switches, worst_ratio, max(drift))
    return switches, worst_ratio, max(drift), drift[-1], radius


def flicker_test():
    physics = make_physics(BODIES, max_substep=1e12, max_substeps=1)
    moon = physics.names.index("Moon")
    p = float(kepler.period(physics.local_positions()[moon], physics.local_velocities()[moon],
                            physics.gm[physics.parent[moon]] + physics.gm[moon])[0])
    on_h = p / RAILS_ON_STEPS
    hysteresis, single = 0, 0
    last, last_single = False, False
    for k in range(FLICKER_FRAMES):
        h = on_h * (1.0 + FLICKER_SPREAD * (1 if k % 2 else -1))
        physics.advance(h)
        now = physics.on_rails()[moon]
        hysteresis += now != last
        last = now
        single_now = p < RAILS_ON_STEPS * h
        single += single_now != last_single
        last_single = single_now
    log.info("flicker test: %d switches with the margin, %d with a single threshold", hysteresis, single)
    return hysteresis, single, p


def run():
    switches, worst_ratio, worst_drift, end_drift, radius = jump_test()
    hysteresis, single, period = flicker_test()
    jump_ok = worst_ratio <= JUMP_LIMIT and len(switches) == 2
    flicker_ok = hysteresis == 1
    rows = [
        ["No jump", "Moon switches on and off rails: " + ", ".join(f"{s} at frame {k}" for k, s in switches),
         f"every N-body frame moves the Moon within {worst_ratio * 100:.3f}% of the two-body distance "
         f"(limit {JUMP_LIMIT * 100:g}%)", "yes" if jump_ok else "NO"],
        ["No flicker", f"sub-step alternating ±{FLICKER_SPREAD * 100:g}% around the switch-on point, "
         f"{FLICKER_FRAMES} frames", f"{hysteresis} switch with the margin; a single threshold would switch "
         f"{single} times", "yes" if flicker_ok else "NO"],
        ["Rails accuracy", f"{FAST_FRAMES} frames at 10 years/s ({FAST_FRAMES * FAST_RATE / FPS / 86400:.0f} days) "
         "on rails", f"largest distance from a full N-body run {worst_drift:,.0f} km "
         f"({worst_drift / radius * 100:.1f}% of the Earth-Moon distance)", "info"],
    ]
    text = ("### Rails\n\n"
            f"A body goes on rails when its orbit would get fewer than {RAILS_ON_STEPS:g} sub-steps per revolution, "
            f"and comes back only once it would get at least {RAILS_OFF_STEPS:g} ({MASSLESS_RAILS_ON_STEPS:g} and "
            f"{MASSLESS_RAILS_OFF_STEPS:g} for a body without mass), so a speed near the limit cannot make it flicker. The switch "
            "uses the body's own state at that moment, so the orbit continues from where it is. Test: Sun, Earth "
            f"and Moon from JPL Horizons; {SLOW_FRAMES} frames at 1 day/s, {FAST_FRAMES} at 10 years/s, then "
            f"{SLOW_FRAMES} at 1 day/s, at {FPS:g} frames per second.\n\n"
            + markdown_table(["Check", "Setup", "Result", "Pass"], rows)
            + "\n\nRails accuracy is information, not a pass/fail check: on rails the Moon follows a fixed "
            "two-body ellipse and ignores the Sun's pull, which shifts its true orbit noticeably over months. "
            "That is the trade-off the rails make to keep fast time speeds usable.\n")
    return jump_ok and flicker_ok, text


if __name__ == "__main__":
    setup_logging()
    passed, report = run()
    print(report)
    raise SystemExit(0 if passed else 1)
