import argparse
import logging
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bodies

log = logging.getLogger("evidence.depth_step")

LOG_FILE = HERE / "evidence.log"
DEPTH_BITS = 24
SHELL_FRACTION = 0.995
SUGGESTED_NEAR_KM = (4.0, 0.015625)
SUGGESTED_SURFACE_DISTANCE_RADII = 2.0


def setup_logging():
    handler = logging.FileHandler(LOG_FILE, mode="a", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.addHandler(handler)
    root.setLevel(logging.INFO)

    def hook(kind, value, tb):
        logging.getLogger("evidence").critical("crash", exc_info=(kind, value, tb))
        sys.__excepthook__(kind, value, tb)

    sys.excepthook = hook


def depth_step(distance_km, near_km, bits=DEPTH_BITS):
    return distance_km * distance_km / (near_km * 2.0 ** bits)


def critical_near(distance_km, gap_km, bits=DEPTH_BITS):
    return distance_km * distance_km / (gap_km * 2.0 ** bits)


def main(argv=None):
    setup_logging()
    earth = next(r for r in bodies.read_table("sun_planets.csv") if r["name"] == "Earth")
    radius = float(earth["radius_eq"])
    parser = argparse.ArgumentParser(description="Predict z-fighting between Earth and its inner shell.")
    parser.add_argument("--distance", type=float, default=SUGGESTED_SURFACE_DISTANCE_RADII * radius,
                        help="camera distance d to the surface in km (the d in ZZ's title)")
    parser.add_argument("--near", type=float, nargs="+", default=list(SUGGESTED_NEAR_KM), help="near plane values in km")
    parser.add_argument("--shell", type=float, default=SHELL_FRACTION, help="inner shell radius as a fraction of Earth's")
    parser.add_argument("--bits", type=int, default=DEPTH_BITS, help="depth buffer bits (evidence/depth_bits.py)")
    args = parser.parse_args(argv)
    gap = radius * (1.0 - args.shell)
    near_crit = critical_near(args.distance, gap, args.bits)
    print(f"Earth equatorial radius {radius:g} km ({earth['radius_eq_source']})")
    print(f"Inner shell at {args.shell:g} of the radius: {gap:.2f} km below the surface")
    print(f"Camera distance d = {args.distance:,.0f} km, depth buffer {args.bits} bits")
    print(f"z-fighting starts when the depth step reaches the gap, at near = d^2/(gap*2^{args.bits}) = {near_crit:.4g} km")
    print()
    print(f"{'near (km)':>12} {'depth step (km)':>16} {'step / gap':>11}  prediction")
    for near in args.near:
        step = depth_step(args.distance, near, args.bits)
        verdict = "z-fighting: shell shows through in patches" if step >= gap else "clean: only Earth's surface shows"
        print(f"{near:>12g} {step:>16.4g} {step / gap:>11.3g}  {verdict}")
        log.info("d=%g km near=%g km step=%g km gap=%g km -> %s", args.distance, near, step, gap, verdict)


if __name__ == "__main__":
    main()
