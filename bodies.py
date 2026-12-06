import csv
import datetime
import logging
import math
import sys
from pathlib import Path

import numpy as np

import kepler

log = logging.getLogger(__name__)

DATA_DIR = Path(__file__).resolve().parent / "data"
BODY_TABLES = ("sun_planets.csv", "moons.csv", "asteroids.csv")
STATES_TABLE = "states.csv"
ELEMENTS_TABLE = "moon_elements.csv"
CONSTANTS_TABLE = "constants.csv"
KINDS = ("star", "planet", "moon", "asteroid")
NUMBER_FIELDS = ("gm", "radius_eq", "radius_polar", "rotation_h", "pole_ra", "pole_dec", "obliquity")
BARYCENTRE = "Solar System Barycenter"
START_EPOCH = datetime.datetime(2025, 1, 1, 0, 0, 0)
START_DATE = START_EPOCH.strftime("%Y-%m-%d %H:%M:%S") + " TDB"
J2000_EPOCH = datetime.datetime(2000, 1, 1, 12, 0, 0)


def read_table(name, data_dir=DATA_DIR):
    path = Path(data_dir) / name
    with open(path, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    log.info("read %d rows from %s", len(rows), path.name)
    return rows


def to_number(text, what):
    text = (text or "").strip()
    if text == "":
        return None
    try:
        value = float(text)
    except ValueError:
        raise ValueError(f"{what}: {text!r} is not a number") from None
    if not math.isfinite(value):
        raise ValueError(f"{what}: {text!r} is not finite")
    return value


def read_constants(data_dir=DATA_DIR):
    return {r["name"]: to_number(r["value"], r["name"]) for r in read_table(CONSTANTS_TABLE, data_dir)}


def ecliptic_to_world(v):
    v = np.asarray(v, dtype=np.float64)
    return np.stack([v[..., 0], v[..., 2], -v[..., 1]], axis=-1)


def world_to_ecliptic(v):
    v = np.asarray(v, dtype=np.float64)
    return np.stack([v[..., 0], -v[..., 2], v[..., 1]], axis=-1)


def rot_x(angle):
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[1.0, 0.0, 0.0], [0.0, c, -s], [0.0, s, c]])


def rot_z(angle):
    c, s = math.cos(angle), math.sin(angle)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def plane_to_equatorial(pole_ra_deg, pole_dec_deg):
    return rot_z(math.radians(pole_ra_deg) + math.pi / 2.0) @ rot_x(math.pi / 2.0 - math.radians(pole_dec_deg))


def equatorial_to_ecliptic(obliquity_arcsec):
    return rot_x(-math.radians(obliquity_arcsec / 3600.0))


def epoch_to_jd(text, j2000_jd):
    day_text, _, frac_text = text.strip().partition(".")
    date = datetime.date.fromisoformat(day_text)
    frac = float("0." + frac_text) if frac_text else 0.0
    return j2000_jd + (date - datetime.date(2000, 1, 1)).days + frac - 0.5


def frame_rotation(element, parent_record, constants):
    frame = element["frame"].strip().lower()
    if frame == "ecliptic":
        return np.eye(3)
    if frame == "laplace":
        ra = to_number(element["laplace_ra_deg"], f"{element['name']} laplace_ra_deg")
        dec = to_number(element["laplace_dec_deg"], f"{element['name']} laplace_dec_deg")
    elif frame == "equatorial":
        ra, dec = parent_record["pole_ra"], parent_record["pole_dec"]
        if ra is not None and dec is not None and (parent_record["rotation_h"] or 0.0) < 0.0:
            ra, dec = (ra + 180.0) % 360.0, -dec
    else:
        raise ValueError(f"{element['name']}: unknown frame {element['frame']!r}")
    if ra is None or dec is None:
        raise ValueError(f"{element['name']}: frame {frame} needs a pole, none found")
    return equatorial_to_ecliptic(constants["obliquity_j2000"]) @ plane_to_equatorial(ra, dec)


def state_from_elements(element, parent_record, gm, start_jd, constants):
    name = element["name"]
    a = to_number(element["a_km"], f"{name} a_km")
    e = to_number(element["e"], f"{name} e")
    period = to_number(element["period_days"], f"{name} period_days")
    elapsed = start_jd - epoch_to_jd(element["epoch_tdb"], constants["j2000_jd_tdb"])
    mean_anomaly = to_number(element["mean_anomaly_deg"], f"{name} mean_anomaly_deg") + 360.0 * elapsed / period
    inclination = to_number(element["inclination_deg"], f"{name} inclination_deg")
    node = to_number(element["node_deg"], f"{name} node_deg")
    node_text = element["node_period_yr"].strip()
    node_years = to_number("" if node_text == "-" else node_text, f"{name} node_period_yr")
    if node_years:
        year_days = constants["julian_century_days"] / 100.0
        node -= math.copysign(1.0, math.cos(math.radians(inclination))) * 360.0 * elapsed / (node_years * year_days)
    mu = (parent_record["gm"] or 0.0) + (gm or 0.0)
    if mu <= 0.0:
        raise ValueError(f"{name}: parent {parent_record['name']} has no GM, so its elements cannot be used")
    pos, vel = kepler.elements_to_state(
        a, e,
        math.radians(inclination),
        math.radians(node % 360.0),
        math.radians(to_number(element["arg_peri_deg"], f"{name} arg_peri_deg")),
        math.radians(mean_anomaly % 360.0),
        mu)
    rot = frame_rotation(element, parent_record, constants)
    return rot @ pos, rot @ vel


def make_record(row):
    record = dict(row)
    for key in NUMBER_FIELDS:
        record[key] = to_number(row.get(key), f"{row['name']} {key}")
    record["name"] = row["name"].strip()
    record["parent"] = row["parent"].strip() or None
    record["kind"] = row["kind"].strip()
    record["approximate"] = False
    if record["kind"] not in KINDS:
        raise ValueError(f"{record['name']}: kind {record['kind']!r} is not one of {KINDS}")
    if record["gm"] is not None and record["gm"] < 0.0:
        raise ValueError(f"{record['name']}: GM must not be negative")
    return record


def element_key(row):
    return row.get("horizons_id", "").strip() or row["name"].strip()


def pick_elements(rows):
    best = {}
    for row in rows:
        key = element_key(row)
        old = best.get(key)
        if old is None or row["epoch_tdb"] > old["epoch_tdb"]:
            best[key] = row
    return best


def load_bodies(kinds=None, data_dir=DATA_DIR):
    data_dir = Path(data_dir)
    constants = read_constants(data_dir)
    start_jd = constants["start_epoch_jd_tdb"]
    epoch_jd = constants["j2000_jd_tdb"] + (START_EPOCH - J2000_EPOCH).total_seconds() / constants["day_s"]
    if abs(epoch_jd - start_jd) > 1e-9:
        raise ValueError(f"START_EPOCH {START_DATE} is JD {epoch_jd}, but {CONSTANTS_TABLE} says JD {start_jd}")
    records = [make_record(row) for table in BODY_TABLES for row in read_table(table, data_dir)]
    names = [r["name"] for r in records]
    if len(set(names)) != len(names):
        raise ValueError("body names must be unique: " + ", ".join(sorted({n for n in names if names.count(n) > 1})))
    by_name = {r["name"]: r for r in records}
    roots = [r["name"] for r in records if r["parent"] is None]
    if len(roots) != 1:
        raise ValueError(f"exactly one body must have no parent, found {roots}")
    for r in records:
        if r["parent"] is not None and r["parent"] not in by_name:
            raise ValueError(f"{r['name']}: unknown parent {r['parent']!r}")
    if kinds is not None:
        kinds = set(kinds)
        keep = []
        for r in records:
            chain, ok = r, True
            while chain is not None:
                ok = ok and chain["kind"] in kinds
                chain = by_name.get(chain["parent"]) if chain["parent"] else None
            if ok:
                keep.append(r)
        log.info("kinds %s keep %d of %d bodies", sorted(kinds), len(keep), len(records))
        records = keep
    state_rows = {}
    for row in read_table(STATES_TABLE, data_dir):
        if row["name"] in state_rows:
            raise ValueError(f"{row['name']}: two starting states")
        state_rows[row["name"]] = row
    elements = pick_elements(read_table(ELEMENTS_TABLE, data_dir))
    states = []
    for r in records:
        row = state_rows.get(r["name"])
        if row is not None:
            jd = to_number(row["epoch_jd_tdb"], f"{r['name']} epoch_jd_tdb")
            if abs(jd - start_jd) > 1e-9:
                raise ValueError(f"{r['name']}: state is for JD {jd}, the start date is JD {start_jd}")
            expected = r["parent"] if r["parent"] else BARYCENTRE
            if row["center"].strip() != expected:
                raise ValueError(f"{r['name']}: state is relative to {row['center']!r}, expected {expected!r}")
            pos = np.array([to_number(row[k], f"{r['name']} {k}") for k in ("x", "y", "z")])
            vel = np.array([to_number(row[k], f"{r['name']} {k}") for k in ("vx", "vy", "vz")])
            r["state_source"] = row["state_source"]
        else:
            element = elements.get(element_key(r))
            if element is None:
                raise ValueError(f"{r['name']}: no starting state and no mean elements")
            pos, vel = state_from_elements(element, by_name[r["parent"]], r["gm"], start_jd, constants)
            r["approximate"] = True
            r["state_source"] = (element["source"] + f"; moved from {element['epoch_tdb']} to the start date by bodies.py"
                                 + f" (mean anomaly by the period, node by its precession period), frame {element['frame']} turned to ecliptic J2000")
            log.warning("%s: no Horizons state at the start date, using its row in %s (approximate)", r["name"],
                        ELEMENTS_TABLE)
        states.append((ecliptic_to_world(pos), ecliptic_to_world(vel)))
    massive = sum(1 for r in records if r["gm"])
    sized = sum(1 for r in records if r["radius_eq"])
    log.info("loaded %d bodies (%d with GM, %d with a size, %d approximate) for %s",
             len(records), massive, sized, sum(1 for r in records if r["approximate"]), START_DATE)
    return records, states


def setup_logging(path):
    handler = logging.FileHandler(path, mode="a", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.addHandler(handler)
    root.setLevel(logging.INFO)

    def hook(kind, value, tb):
        logging.getLogger("bodies").critical("crash", exc_info=(kind, value, tb))
        sys.__excepthook__(kind, value, tb)

    sys.excepthook = hook


def main():
    setup_logging(Path(__file__).resolve().parent / "bodies.log")
    records, states = load_bodies()
    counts = {k: sum(1 for r in records if r["kind"] == k) for k in KINDS}
    print(f"{len(records)} bodies for {START_DATE}: " + ", ".join(f"{n} {k}" for k, n in counts.items()))
    print(f"{sum(1 for r in records if r['gm'])} with GM, {sum(1 for r in records if r['radius_eq'])} with a size")
    for r, (p, v) in zip(records, states):
        if r["kind"] != "moon" or r["approximate"]:
            flag = "  approximate" if r["approximate"] else ""
            print(f"  {r['name']:<10} {r['kind']:<8} parent {str(r['parent']):<8} "
                  f"|r| {np.linalg.norm(p):.6e} km  |v| {np.linalg.norm(v):.4f} km/s{flag}")


if __name__ == "__main__":
    main()
