import json
import logging
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from physics import Physics

DATA_FILE = HERE / "check_data.json"
LOG_FILE = HERE / "checks.log"

log = logging.getLogger("checks")


def setup_logging():
    root = logging.getLogger()
    if not any(isinstance(h, logging.FileHandler) for h in root.handlers):
        handler = logging.FileHandler(LOG_FILE, mode="a", encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        root.addHandler(handler)
        root.setLevel(logging.INFO)

    def hook(kind, value, tb):
        logging.getLogger("checks").critical("crash", exc_info=(kind, value, tb))
        sys.__excepthook__(kind, value, tb)

    sys.excepthook = hook


def load_data():
    return json.loads(DATA_FILE.read_text(encoding="utf-8"))


def ecliptic_to_world(v):
    v = np.asarray(v, dtype=np.float64)
    return np.stack([v[..., 0], v[..., 2], -v[..., 1]], axis=-1)


def world_to_ecliptic(v):
    v = np.asarray(v, dtype=np.float64)
    return np.stack([v[..., 0], -v[..., 2], v[..., 1]], axis=-1)


def records_and_states(names=None):
    data = load_data()
    bodies = [b for b in data["bodies"] if names is None or b["name"] in names]
    by_name = {b["name"]: b for b in bodies}
    records, states = [], []
    for b in bodies:
        if b["parent"] is not None and b["parent"] not in by_name:
            raise ValueError(f"{b['name']} needs its parent {b['parent']} in the check set")
        records.append({"name": b["name"], "kind": b["kind"], "parent": b["parent"], "gm": b["gm"]})
        p = np.array(b["ssb_ecliptic_km"])
        v = np.array(b["ssb_ecliptic_km_s"])
        if b["parent"] is not None:
            p = p - np.array(by_name[b["parent"]]["ssb_ecliptic_km"])
            v = v - np.array(by_name[b["parent"]]["ssb_ecliptic_km_s"])
        states.append((ecliptic_to_world(p), ecliptic_to_world(v)))
    log.info("loaded %d check bodies from %s", len(records), DATA_FILE.name)
    return records, states


def make_physics(names=None, **options):
    records, states = records_and_states(names)
    return Physics(records, states, **options)


def ecliptic_longitude(local_world):
    e = world_to_ecliptic(local_world)
    return np.arctan2(e[..., 1], e[..., 0])


def markdown_table(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|" + "---|" * len(header)]
    lines += ["| " + " | ".join(str(c) for c in r) + " |" for r in rows]
    return "\n".join(lines)
