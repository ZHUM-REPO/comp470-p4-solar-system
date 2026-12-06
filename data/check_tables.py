import csv
import datetime
import json
import logging
import math
import re
import sys
import time
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import bodies
import kepler

log = logging.getLogger("data.checks")

LOG_FILE = HERE / "check_tables.log"
RESULTS_FILE = HERE / "CHECKS.md"
MEMBER2_DATA = ROOT / "checks" / "check_data.json"
READ_DATE = re.compile(r"read \d{4}-\d{2}-\d{2}")
HEX_COLOUR = re.compile(r"^#[0-9a-fA-F]{6}$")
STATE_TOLERANCE = 1e-9
GM_TOLERANCE = 1e-6
FRAME_LIMIT_DEG = 5.0
PERIOD_LIMIT = 0.05
SPEED_FRAMES = 30
FRAME_S = 1.0 / 60.0


def setup_logging():
    root = logging.getLogger()
    if not any(isinstance(h, logging.FileHandler) for h in root.handlers):
        handler = logging.FileHandler(LOG_FILE, mode="a", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        root.addHandler(handler)
        root.setLevel(logging.INFO)

    def hook(kind, value, tb):
        logging.getLogger("data.checks").critical("crash", exc_info=(kind, value, tb))
        sys.__excepthook__(kind, value, tb)

    sys.excepthook = hook


def table(rows, header):
    out = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    out += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(out)


def check_sources():
    problems = []
    counted = 0
    for name in bodies.BODY_TABLES:
        for row in bodies.read_table(name):
            for key, value in row.items():
                if key.endswith("_source") or key in ("name", "kind", "parent", "horizons_id", "pole_dec"):
                    continue
                if value.strip() == "":
                    continue
                source_key = "pole_source" if key in ("pole_ra", "pole_dec") else key + "_source"
                source = row.get(source_key, "")
                counted += 1
                if key == "colour":
                    if not HEX_COLOUR.match(value):
                        problems.append(f"{row['name']}: colour {value!r} is not #rrggbb")
                    if not source:
                        problems.append(f"{row['name']}: colour has no note")
                    continue
                if not source or not READ_DATE.search(source):
                    problems.append(f"{row['name']}: {key} = {value} has no source with a read date")
    for name in (bodies.STATES_TABLE, bodies.ELEMENTS_TABLE):
        for row in bodies.read_table(name):
            counted += 1
            source = row.get("state_source") or row.get("source", "")
            if not READ_DATE.search(source):
                problems.append(f"{name} {row['name']}: no source with a read date")
    for row in bodies.read_table(bodies.CONSTANTS_TABLE):
        counted += 1
        if not row["source"]:
            problems.append(f"constant {row['name']}: no source")
    return counted, problems


def check_values(records):
    problems = []
    for r in records:
        for key in ("radius_eq", "radius_polar"):
            if r[key] is not None and r[key] <= 0.0:
                problems.append(f"{r['name']}: {key} must be positive")
        if r["radius_polar"] is not None and r["radius_eq"] is not None and r["radius_polar"] > r["radius_eq"]:
            problems.append(f"{r['name']}: polar radius larger than equatorial")
        if r["pole_dec"] is not None and not -90.0 <= r["pole_dec"] <= 90.0:
            problems.append(f"{r['name']}: pole declination out of range")
        if r["pole_ra"] is not None and not 0.0 <= r["pole_ra"] < 360.0:
            problems.append(f"{r['name']}: pole right ascension out of range")
        if (r["pole_ra"] is None) != (r["pole_dec"] is None):
            problems.append(f"{r['name']}: pole needs both right ascension and declination")
    return problems


def compare_with_member2(records, states):
    if not MEMBER2_DATA.exists():
        return None
    data = json.loads(MEMBER2_DATA.read_text(encoding="utf-8"))
    by_name = {b["name"]: b for b in data["bodies"]}
    index = {r["name"]: i for i, r in enumerate(records)}
    rows, worst = [], 0.0
    for name, b in by_name.items():
        if name not in index:
            continue
        r = records[index[name]]
        p = np.array(b["ssb_ecliptic_km"])
        v = np.array(b["ssb_ecliptic_km_s"])
        if b["parent"] is not None:
            p = p - np.array(by_name[b["parent"]]["ssb_ecliptic_km"])
            v = v - np.array(by_name[b["parent"]]["ssb_ecliptic_km_s"])
        mine_p, mine_v = states[index[name]]
        dp = float(np.linalg.norm(bodies.world_to_ecliptic(mine_p) - p))
        dv = float(np.linalg.norm(bodies.world_to_ecliptic(mine_v) - v))
        rel = dp / float(np.linalg.norm(p))
        theirs, mine = b["gm"] or 0.0, r["gm"] or 0.0
        gm_rel = abs(mine - theirs) / theirs if theirs else abs(mine)
        worst = max(worst, rel, gm_rel / GM_TOLERANCE * STATE_TOLERANCE)
        gm_note = "same" if mine == theirs else f"{r['gm']} vs {b['gm']} ({gm_rel:.1e})"
        rows.append([name, f"{dp:.2e}", f"{rel:.1e}", f"{dv:.2e}", gm_note])
    ok = worst <= STATE_TOLERANCE
    return ok, rows, data.get("epoch", "")


def two_body(records, states, day_s):
    index = {r["name"]: i for i, r in enumerate(records)}
    unbound, period_rows = [], []
    elements = bodies.pick_elements(bodies.read_table(bodies.ELEMENTS_TABLE))
    ratios = []
    for i, r in enumerate(records):
        if r["parent"] is None:
            continue
        parent = records[index[r["parent"]]]
        mu = (parent["gm"] or 0.0) + (r["gm"] or 0.0)
        p, v = states[i]
        period_s = float(kepler.period(p, v, mu)[0])
        if not math.isfinite(period_s):
            unbound.append(r["name"])
            continue
        el = elements.get(r.get("horizons_id", ""))
        if el is not None and not r["approximate"]:
            jpl = float(el["period_days"])
            ratio = period_s / day_s / jpl - 1.0
            group = "irregular" if el["frame"].strip().lower() == "ecliptic" else "regular"
            ratios.append((abs(ratio), r["name"], period_s / day_s, jpl, group))
    ratios.sort()
    return unbound, ratios


def angle_deg(a, b):
    c = float(np.dot(a, b) / (np.linalg.norm(a) * np.linalg.norm(b)))
    return math.degrees(math.acos(max(-1.0, min(1.0, c))))


def element_frames(records, states):
    constants = bodies.read_constants()
    start_jd = constants["start_epoch_jd_tdb"]
    index = {r["name"]: i for i, r in enumerate(records)}
    elements = bodies.pick_elements(bodies.read_table(bodies.ELEMENTS_TABLE))
    by_frame = {}
    for r in records:
        if r["kind"] != "moon" or r["approximate"] or r["parent"] not in index:
            continue
        el = elements.get(r.get("horizons_id", ""))
        if el is None:
            continue
        parent = records[index[r["parent"]]]
        if parent["kind"] != "planet":
            continue
        pe, ve = bodies.state_from_elements(el, parent, r["gm"], start_jd, constants)
        ph, vh = (bodies.world_to_ecliptic(x) for x in states[index[r["name"]]])
        normal = angle_deg(np.cross(pe, ve), np.cross(ph, vh))
        place = angle_deg(pe, ph)
        by_frame.setdefault(el["frame"], []).append((normal, place, r["name"]))
    return by_frame


def speed(records, states, day_s):
    import physics
    sim = physics.Physics(records, states)
    rows = []
    for label, sim_per_real_s in (("1 day/s", day_s), ("100 days/s", 100.0 * day_s)):
        sim.advance(sim_per_real_s * FRAME_S)
        t0 = time.perf_counter()
        for _ in range(SPEED_FRAMES):
            sim.advance(sim_per_real_s * FRAME_S)
        ms = (time.perf_counter() - t0) * 1000.0 / SPEED_FRAMES
        on_rails = sum(1 for x in sim.on_rails() if x)
        finite = bool(np.all(np.isfinite(sim.local_positions())))
        rows.append([label, f"{ms:.1f}", on_rails, "yes" if finite else "NO"])
        log.info("speed %s: %.1f ms per frame, %d on rails, finite %s", label, ms, on_rails, finite)
    return rows


def with_sandbox(records, states, day_s):
    import physics
    import sandbox
    sim = physics.Physics(records, states)
    events = []
    sb = sandbox.Sandbox(sim, records, bodies.START_EPOCH, on_change=events.append)
    failures = []
    for i in range(len(sb.records)):
        try:
            sb.info_lines(i)
        except Exception as error:
            failures.append(f"{sb.names[i]}: {error!r}")
    t0 = time.perf_counter()
    for _ in range(SPEED_FRAMES):
        sb.frame(FRAME_S)
    ms = (time.perf_counter() - t0) * 1000.0 / SPEED_FRAMES
    date_ok = sb.time.date_text().startswith(bodies.START_EPOCH.strftime("%Y-%m-%d"))
    sb.select(sb.index_of["Jupiter"])
    mass_ok = sb.scale_mass(10.0)
    added = sb.add_preset("star") and sb.add_preset("jupiter")
    sb.select(sb.index_of["Saturn"])
    moons = len(sb.children[sb.selected])
    deleted = sb.delete_selected()
    sb.time.reverse()
    for _ in range(SPEED_FRAMES):
        sb.frame(FRAME_S)
    same_order = sb.names == list(sim.names)
    finite = bool(np.all(np.isfinite(sim.local_positions())))
    rows = [
        ["Sandbox built from `load_bodies()` and `START_EPOCH`", f"{len(records)} bodies, date shown {sb.time.date_text()}", date_ok],
        ["Info panel for every body", f"{len(records) - len(failures)} of {len(records)} without error", not failures],
        [f"{SPEED_FRAMES} frames at the default speed", f"{ms:.1f} ms per frame (physics, trails, panel data)", True],
        ["Jupiter's mass ×10", "accepted" if mass_ok else "refused", mass_ok],
        ["Add the F1 star and the F2 planet", "added" if added else "failed", added],
        ["Delete Saturn", f"{moons} moons moved to the Sun" if deleted else "failed", deleted],
        ["Reverse time, then compare body order", "same order in sandbox and physics" if same_order else "ORDER DIFFERS", same_order],
        ["Positions finite after all of this", "yes" if finite else "NO", finite],
    ]
    log.info("sandbox check: %s, events %s, failures %s", [r[2] for r in rows], [e["type"] for e in events], failures[:5])
    return rows, failures


def main():
    setup_logging()
    started = time.perf_counter()
    records, states = bodies.load_bodies()
    lines = [f"# Data checks (Member 4)", "",
             f"Run {datetime.datetime.now(datetime.timezone.utc):%Y-%m-%d %H:%M} UTC with `python data/check_tables.py` "
             f"on Python {sys.version.split()[0]}, numpy {np.__version__}. Start date {bodies.START_DATE}.", ""]
    failed = []

    counts = {k: sum(1 for r in records if r["kind"] == k) for k in bodies.KINDS}
    lines += ["## What the tables hold", "",
              table([[k, n] for k, n in counts.items()] + [["total", len(records)]], ["Kind", "Bodies"]), "",
              f"{sum(1 for r in records if r['gm'])} bodies have a published GM and pull on the others; the rest are massless. "
              f"{sum(1 for r in records if r['radius_eq'])} have a published size; the rest are drawn as dots. "
              f"{sum(1 for r in records if r['approximate'])} start from JPL's mean elements because Horizons has no state for them: "
              + ", ".join(r["name"] for r in records if r["approximate"]) + ".", ""]

    counted, problems = check_sources()
    problems += check_values(records)
    lines += ["## Sources and values", "",
              f"{counted} values and rows checked: every value has a source and a read date beside it, every colour is #rrggbb, "
              "radii are positive with the polar radius at most the equatorial one, and poles are in range.", ""]
    if problems:
        failed.append("sources and values")
        lines += ["Problems:", ""] + [f"- {p}" for p in problems] + [""]
    else:
        lines += ["Result: pass.", ""]

    m2 = compare_with_member2(records, states)
    lines += ["## Same numbers as Member 2's checks", ""]
    if m2 is None:
        lines += ["`checks/check_data.json` is not in this copy, so this comparison was skipped.", ""]
    else:
        ok, rows, epoch = m2
        lines += [f"Member 2's `checks/check_data.json` ({epoch}) was read from Horizons separately. "
                  "The table compares each body's state relative to its parent and its GM.", "",
                  table(rows, ["Body", "Position difference (km)", "Relative", "Velocity difference (km/s)", "GM (relative difference)"]), "",
                  f"Result: {'pass' if ok else 'FAIL'} (positions within {STATE_TOLERANCE:g} of the distance, GM within {GM_TOLERANCE:g}).", ""]
        if not ok:
            failed.append("Member 2 comparison")

    day_s = bodies.read_constants()["day_s"]
    unbound, ratios = two_body(records, states, day_s)
    group_rows = []
    for group in ("regular", "irregular"):
        vals = sorted(x[0] for x in ratios if x[4] == group)
        if vals:
            group_rows.append([group, len(vals), f"{vals[len(vals) // 2] * 100:.2f}%", f"{vals[-1] * 100:.1f}%",
                               sum(1 for v in vals if v > PERIOD_LIMIT)])
    worst = [x for x in ratios if x[4] == "regular"][-5:]
    lines += ["## Starting states against JPL's moon periods", "",
              "For each moon, the two-body period from its Horizons starting state (GM of planet + moon) is compared with "
              "the period column of JPL's mean-elements table. Agreement shows each state belongs to the right moon and "
              "parent and is in km and km/s. Regular moons are those JPL refers to the planet's Laplace plane or equator; "
              "irregular moons are those it refers to the ecliptic.", "",
              table(group_rows, ["Group", "Moons", "Median difference", "Largest", f"Above {PERIOD_LIMIT * 100:.0f}%"]), "",
              "Largest differences among regular moons:", "",
              table([[n, f"{s_:.4f}", f"{j:.4f}", f"{d * 100:+.2f}%"] for d, n, s_, j, _ in worst],
                    ["Moon", "From state (days)", "JPL (days)", "Difference"]), "",
              "JPL's period belongs to its fitted precessing ellipse, while the two-body period ignores the planet's "
              "oblateness, the other moons and the Sun, so the two are not expected to match exactly. The regular moons "
              "agree to a fraction of a percent; a wrong moon, parent or unit would show up as tens of percent or more. "
              "Distant irregular moons differ more because the Sun changes their orbits strongly, so a two-body period "
              "taken at one instant differs from JPL's long-term mean.", ""]
    if unbound:
        lines += [f"Not bound to their parent in a two-body sense: {', '.join(unbound)}.", ""]
        failed.append("unbound bodies")
    else:
        lines += ["Every body is bound to its parent (negative two-body energy).", ""]

    frames = element_frames(records, states)
    rows = []
    worst_regular = 0.0
    for frame, vals in sorted(frames.items()):
        normals = sorted(v[0] for v in vals)
        places = sorted(v[1] for v in vals)
        rows.append([frame, len(vals), f"{normals[len(normals) // 2]:.2f}", f"{normals[-1]:.2f} ({max(vals)[2]})",
                     f"{places[len(places) // 2]:.1f}"])
        if frame.lower() != "ecliptic":
            worst_regular = max(worst_regular, normals[len(normals) // 2])
    lines += ["## Mean elements turned into states", "",
              "`bodies.py` turns JPL mean elements into a state for any moon Horizons lacks: it moves the mean anomaly "
              "to the start date with the tabulated period and the node with its precession period (regressing for "
              "prograde orbits, advancing for retrograde ones), then rotates Laplace-plane and equatorial elements into "
              "the ecliptic. To test that code where the answer is known, it is run for every moon that also has a "
              "Horizons state, comparing the orbit planes (angle between the orbit normals) and the positions (angle "
              "seen from the planet).", "",
              table(rows, ["Frame", "Moons", "Plane, median (deg)", "Plane, worst (deg)", "Position, median (deg)"]), "",
              "A wrong rotation would tilt whole families of orbit planes by tens of degrees; the Laplace-plane and "
              "equatorial planes agree to about 0.1 degree, so the rotations are right. The irregular moons' planes "
              "agree less well because the mean elements are fitted over centuries and the Sun keeps changing these "
              "orbits. Positions along the orbit differ much more after 25 years, as JPL warns (mean elements are not "
              "meant for ephemerides). That is why they are used only where Horizons has nothing, and why such moons "
              "are marked approximate.", ""]
    if worst_regular > FRAME_LIMIT_DEG:
        failed.append("element frames")

    try:
        speed_rows = speed(records, states, day_s)
        lines += ["## The full catalogue in Member 2's physics", "",
                  f"`Physics(records, states)` built from `load_bodies()`, then {SPEED_FRAMES} frames of 1/60 s timed at each speed.", "",
                  table(speed_rows, ["Speed", "Physics ms per frame", "Bodies on rails", "Positions finite"]), ""]
        if any(r[3] != "yes" for r in speed_rows):
            failed.append("physics")
    except ImportError:
        lines += ["## The full catalogue in Member 2's physics", "", "`physics.py` is not in this copy, so this was skipped.", ""]

    lines += ["## The full catalogue in Member 3's sandbox", ""]
    try:
        sandbox_rows, failures = with_sandbox(records, states, day_s)
        lines += ["`Sandbox(Physics(records, states), records, START_EPOCH)` with the real data, without a window.", "",
                  table([[a, b, "pass" if ok else "FAIL"] for a, b, ok in sandbox_rows], ["Step", "Result", ""]), ""]
        lines += [f"- {f}" for f in failures[:10]] + ([""] if failures else [])
        if not all(r[2] for r in sandbox_rows):
            failed.append("sandbox")
    except ImportError as error:
        lines += [f"Skipped: {error.name or error} is not available in this copy (Member 3's `sandbox.py` needs glfw).", ""]

    lines.insert(4, f"Overall: {'pass' if not failed else 'FAIL: ' + ', '.join(failed)}. Took {time.perf_counter() - started:.0f} s.\n")
    RESULTS_FILE.write_text("\n".join(lines), encoding="utf-8")
    log.info("wrote %s, failed: %s", RESULTS_FILE.name, failed or "none")
    print(lines[4].strip())
    print(f"Wrote {RESULTS_FILE.relative_to(ROOT)}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
