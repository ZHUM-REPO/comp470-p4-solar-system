import copy
import dataclasses
import logging
import math
from dataclasses import dataclass
from datetime import datetime, timedelta

import glfw
import numpy as np

import hud
import trails

log = logging.getLogger(__name__)

G_SI = 6.67430e-11
G_SI_SOURCE = "NIST CODATA recommended value, physics.nist.gov/cgi-bin/cuu/Value?bg, read 2026-12-05"
AU_KM = 149597870.7
AU_KM_SOURCE = "IAU 2012 Resolution B2, 1 au = 149 597 870 700 m exactly, read 2026-12-05"
DAY_S = 86400.0
JULIAN_YEAR_S = 365.25 * DAY_S
WEEK_S = 7.0 * DAY_S
MONTH_S = JULIAN_YEAR_S / 12.0
TIME_UNITS_SOURCE = "JPL SSD Astrodynamic Parameters (day = 86400 s, Julian year = 365.25 d), read 2026-12-05"

PULLS_ARE_KM_S2 = True

FIELDS = {
    "name": "name",
    "kind": "kind",
    "parent": "parent",
    "gm": "gm",
    "radius_eq": "radius_eq",
    "radius_polar": "radius_polar",
    "rotation_h": "rotation_h",
    "colour": "colour",
}

KIND_RANK = {"star": 3, "black hole": 3, "planet": 2, "asteroid": 1, "moon": 0}
ALWAYS_LABELLED = ("star", "black hole", "planet", "asteroid")

SPEED_UNITS = [
    (1.0, "s", "s", (1, 2, 5, 10, 30)),
    (60.0, "min", "min", (1, 2, 5, 10, 30)),
    (3600.0, "h", "h", (1, 2, 5, 10)),
    (DAY_S, "day", "days", (1, 2, 5)),
    (WEEK_S, "week", "weeks", (1, 2)),
    (MONTH_S, "month", "months", (1, 2, 5)),
    (JULIAN_YEAR_S, "year", "years", (1, 2, 5, 10)),
]
SPEEDS = [(count * unit_s, f"{count} {one if count == 1 else many}")
          for unit_s, one, many, counts in SPEED_UNITS for count in counts]
DEFAULT_SPEED = next(i for i, (_, label) in enumerate(SPEEDS) if label == "1 day")
MAX_REAL_DT = 0.1

MASS_STEP = 10.0
MASS_RATIO_LIMIT = 1e12
STAR_START_AU = 150.0
STAR_OFFSET_AU = 20.0
STAR_SPEED_KM_S = 25.0
NEW_PLANET_ORBIT_AU = 3.0
PRESET_SPACING_DEG = 137.50776
PRESET_CLEARANCE_KM = 1e6
PRESET_TRIES = 64
PRESET_SOURCE = "scenario choices for the sandbox, not measurements; GM, radius and rotation are copied from the loaded template record"

PRESETS = {
    "star": {"label": "Sun-mass star passing through", "template": "Sun", "name": "Visitor star", "kind": "star",
             "colour": (1.0, 0.55, 0.35)},
    "jupiter": {"label": "Jupiter-mass planet at 3 AU", "template": "Jupiter", "name": "Jupiter-mass planet",
                "kind": "planet", "colour": (0.55, 0.85, 1.0)},
}

MAX_ARROWS = 10
MAX_LISTED_PULLS = 8
ARROW_DECADES = 10.0
ARROW_FLOOR = 0.06
ARROW_SHOW_PX = 16.0
ARROW_FULL_PX = 40.0
ARROW_RADII = 1.0
ARROW_MIN_PX = 20.0
ARROW_MAX_FRACTION = 0.12
ARROW_WIDTH_PX = 1.2
ARROW_ALPHA = 0.55
ARROW_UNSIZED_FRACTION = 0.005
ARROW_UNSIZED_MIN_KM = 250.0
DEFAULT_FOV_DEG = 50.0
PICK_RADIUS_PX = 14.0
CLICK_SLOP_PX = 4.0
MAX_SIBLING_LABELS = 12
MAX_CHILD_LABELS = 12
MESSAGE_SECONDS = 4.0
LABEL_OFFSET_PX = 8.0
LABEL_CHAR_PX = 9.0
LABEL_LINE_PX = 18.0
LABEL_COLOUR = (0.86, 0.89, 0.94)
LABEL_ALPHA = 0.6
LABEL_SELECTED_ALPHA = 0.9
CONSOLE_PERIOD_S = 2.0
FAST_STEP = 0.35

TRAIL_MODES = ["off", "selected system", "all bodies"]

KEYS = {
    "pause": [glfw.KEY_SPACE],
    "faster": [glfw.KEY_PERIOD, glfw.KEY_EQUAL, glfw.KEY_KP_ADD],
    "slower": [glfw.KEY_COMMA, glfw.KEY_MINUS, glfw.KEY_KP_SUBTRACT],
    "next": [glfw.KEY_TAB],
    "parent": [glfw.KEY_BACKSPACE],
    "root": [glfw.KEY_HOME],
    "mass": [glfw.KEY_M],
    "delete": [glfw.KEY_DELETE, glfw.KEY_X],
    "trails": [glfw.KEY_T],
    "arrows": [glfw.KEY_V],
    "panel": [glfw.KEY_I],
    "help": [glfw.KEY_H],
}

HELP = [
    ("Left click", "select the nearest body on screen; the camera stays and turns to it"),
    ("Tab / Shift+Tab", "select next / previous body"),
    ("Backspace", "select the parent of the selected body"),
    ("Home", "select the Sun"),
    ("Space", "pause / resume time"),
    (". or + / , or -", "time faster / slower"),
    ("M / Shift+M", "multiply / divide the selected mass by 10"),
    ("Delete or X", "delete the selected body"),
    ("T", "trails: off / selected system / all bodies"),
    ("V", "gravity arrows on / off (they show once you zoom in)"),
    ("I", "info panel on / off"),
    ("H", "show / hide this list"),
]


def speed_index(label):
    for i, (_, name) in enumerate(SPEEDS):
        if name == label:
            return i
    raise ValueError(f"no time speed called {label!r}")


def field(record, key, default=None):
    attr = FIELDS.get(key, key)
    if isinstance(record, dict):
        value = record.get(attr, default)
    else:
        value = getattr(record, attr, default)
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return default
    return value


def number(record, key):
    value = field(record, key)
    if value is None:
        return None
    try:
        value = float(value)
    except (TypeError, ValueError):
        return None
    return value if math.isfinite(value) else None


def clone_record(record, **changes):
    mapped = {FIELDS.get(k, k): v for k, v in changes.items()}
    if isinstance(record, dict):
        out = copy.deepcopy(record)
        out.update(mapped)
        return out
    if dataclasses.is_dataclass(record):
        return dataclasses.replace(record, **mapped)
    out = copy.copy(record)
    for k, v in mapped.items():
        setattr(out, k, v)
    return out


def parse_colour(value):
    if value is None:
        return (0.8, 0.8, 0.8)
    if isinstance(value, str):
        text = value.strip().lstrip("#")
        if len(text) == 6:
            return tuple(int(text[k:k + 2], 16) / 255.0 for k in (0, 2, 4))
        return (0.8, 0.8, 0.8)
    rgb = [float(c) for c in list(value)[:3]]
    if max(rgb) > 1.0:
        rgb = [c / 255.0 for c in rgb]
    return tuple(rgb)


def ecliptic_to_world(v):
    v = np.asarray(v, dtype=np.float64)
    out = np.empty_like(v)
    out[..., 0] = v[..., 0]
    out[..., 1] = v[..., 2]
    out[..., 2] = -v[..., 1]
    return out


def normalize_rails(raw, n):
    mask = np.zeros(n, dtype=bool)
    if raw is None:
        return mask
    if isinstance(raw, np.ndarray) and raw.dtype == bool:
        mask[:min(n, len(raw))] = raw[:n]
        return mask
    items = list(raw)
    if items and {type(x) for x in items} <= {bool, np.bool_}:
        mask[:min(n, len(items))] = items[:n]
        return mask
    for j in items:
        j = int(j)
        if 0 <= j < n:
            mask[j] = True
    return mask


def normalize_pulls(raw):
    if raw is None:
        return []
    if isinstance(raw, dict):
        items = list(raw.items())
    elif isinstance(raw, np.ndarray) and raw.ndim == 2 and raw.shape[1] == 3:
        items = [(j, raw[j]) for j in range(len(raw)) if np.any(raw[j] != 0.0)]
    else:
        items = list(raw)
    out = []
    for item in items:
        if isinstance(item, dict):
            j = item.get("index", item.get("j"))
            vec = item.get("accel", item.get("vector"))
        else:
            j, vec = item[0], item[1]
        vec = np.asarray(vec, dtype=np.float64).reshape(3)
        if PULLS_ARE_KM_S2:
            vec = vec * 1000.0
        out.append((int(j), vec))
    return out


def camera_from_view(view):
    view = np.asarray(view, dtype=np.float64)
    return -view[:3, :3].T @ view[:3, 3]


def relative_vp(view, proj):
    v = np.array(view, dtype=np.float64)
    v[:3, 3] = 0.0
    return np.asarray(proj, dtype=np.float64) @ v


def project(points_rel, vp, width, height):
    pts = np.asarray(points_rel, dtype=np.float64).reshape(-1, 3)
    h = np.hstack([pts, np.ones((len(pts), 1))])
    clip = h @ np.asarray(vp, dtype=np.float64).T
    w = clip[:, 3]
    front = w > 1e-12
    safe = np.where(front, w, 1.0)
    ndc = clip[:, :2] / safe[:, None]
    xy = np.empty((len(pts), 2))
    xy[:, 0] = (ndc[:, 0] + 1.0) * 0.5 * width
    xy[:, 1] = (1.0 - ndc[:, 1]) * 0.5 * height
    return xy, front


def pick_index(click, xy, front, kinds, radius_px=PICK_RADIUS_PX):
    if len(xy) == 0:
        return None
    d = np.hypot(xy[:, 0] - click[0], xy[:, 1] - click[1])
    d[~front] = np.inf
    candidates = np.nonzero(d <= radius_px)[0]
    if len(candidates) == 0:
        return None
    best = d[candidates].min()
    close = [int(j) for j in candidates if d[j] <= best + 3.0]
    close.sort(key=lambda j: (-KIND_RANK.get(kinds[j], 0), d[j]))
    return close[0]


def arrow_length_factors(magnitudes, decades=ARROW_DECADES, floor=ARROW_FLOOR):
    m = np.asarray(magnitudes, dtype=np.float64)
    if len(m) == 0:
        return m
    m = np.maximum(m, 1e-300)
    top = np.log10(m.max())
    return np.clip(1.0 - (top - np.log10(m)) / decades, floor, 1.0)


def arrow_mesh(origin, directions, lengths, width, colours, view_dir, alpha=ARROW_ALPHA):
    verts = []
    cols = []
    origin = np.asarray(origin, dtype=np.float64)
    view_dir = np.asarray(view_dir, dtype=np.float64)
    for u, length, colour in zip(directions, lengths, colours):
        u = np.asarray(u, dtype=np.float64)
        p = np.cross(u, view_dir)
        if np.linalg.norm(p) < 1e-12 * max(1.0, np.linalg.norm(view_dir)):
            p = np.cross(u, np.array([0.0, 1.0, 0.0]))
            if np.linalg.norm(p) < 1e-12:
                p = np.cross(u, np.array([1.0, 0.0, 0.0]))
        p = p / np.linalg.norm(p)
        s0 = origin
        s1 = origin + u * length * 0.78
        tip = origin + u * length
        w = width
        hw = width * 2.8
        a, b, c, d = s0 + p * w, s0 - p * w, s1 - p * w, s1 + p * w
        verts.extend([a, b, c, a, c, d, s1 + p * hw, s1 - p * hw, tip])
        cols.extend([(colour[0], colour[1], colour[2], alpha)] * 9)
    if not verts:
        return np.zeros((0, 3), dtype=np.float32), np.zeros((0, 4), dtype=np.float32)
    return np.asarray(verts, dtype=np.float32), np.asarray(cols, dtype=np.float32)


@dataclass
class Pull:
    index: int
    name: str
    direction: np.ndarray
    accel: float
    force: float
    colour: tuple


class TimeControl:
    def __init__(self, start_epoch, speed_index=DEFAULT_SPEED, max_real_dt=MAX_REAL_DT):
        if isinstance(start_epoch, str):
            start_epoch = datetime.fromisoformat(start_epoch)
        self.start = start_epoch
        self.t = 0.0
        self.speed_index = speed_index
        self.direction = 1
        self.paused = False
        self.max_real_dt = max_real_dt
        log.info("time starts at %s TDB, %s/s", self.start.isoformat(), SPEEDS[speed_index][1])

    @property
    def rate(self):
        if self.paused:
            return 0.0
        return self.direction * SPEEDS[self.speed_index][0]

    def step(self, real_dt):
        real_dt = min(max(float(real_dt), 0.0), self.max_real_dt)
        dt = self.rate * real_dt
        self.t += dt
        return dt

    def faster(self):
        self.speed_index = min(self.speed_index + 1, len(SPEEDS) - 1)
        log.info("time speed %s/s", SPEEDS[self.speed_index][1])

    def slower(self):
        self.speed_index = max(self.speed_index - 1, 0)
        log.info("time speed %s/s", SPEEDS[self.speed_index][1])

    def toggle_pause(self):
        self.paused = not self.paused
        log.info("time %s", "paused" if self.paused else "running")

    def reverse(self):
        self.direction = -self.direction
        log.info("time direction %s", "forwards" if self.direction > 0 else "backwards")

    def date_text(self, seconds=False):
        try:
            return (self.start + timedelta(seconds=self.t)).strftime("%Y-%m-%d %H:%M:%S TDB" if seconds
                                                                     else "%Y-%m-%d %H:%M TDB")
        except OverflowError:
            return f"start {self.t / JULIAN_YEAR_S:+.1f} yr"

    def rate_text(self):
        rate, label = SPEEDS[self.speed_index]
        sign = "−" if self.direction < 0 else ""
        return f"{sign}{label}/s (×{sign}{rate:,.0f})"

    def speed_text(self):
        text = self.rate_text()
        if self.paused:
            text = f"paused, {text}"
        return text


class Sandbox:
    def __init__(self, physics, records, start_epoch, on_change=None):
        self.physics = physics
        self.records = list(records)
        self.loaded = {str(field(r, "name")): r for r in self.records}
        self.time = TimeControl(start_epoch)
        self.on_change = on_change
        self.selected = 0
        self.gm_override = {}
        self.deleted = []
        self.trails = trails.TrailStore()
        self.trail_mode = 1
        self.show_arrows = True
        self.show_panel = True
        self.show_help = False
        self.drawn = None
        self._covered = []
        self.ui_scale = 1.0
        self.arrows_waiting = False
        self.ui_panels = False
        self.message = ""
        self.message_until = 0.0
        self.clock = 0.0
        self.local = np.zeros((0, 3))
        self.world = np.zeros((0, 3))
        self.rails = np.zeros(0, dtype=bool)
        self.speeds = np.zeros(0)
        self._prev_local = None
        self._pull_cache = {}
        self.view = None
        self.proj = None
        self.fb_size = (1, 1)
        self.win_size = (1, 1)
        self._press = None
        self._lines = None
        self._hud = None
        self._gl_failed = False
        self._console_text = ""
        self._console_at = -1e9
        self._rebuild()
        self.refresh()
        self.select(self.root_index(), "start")
        log.info("sandbox ready with %d bodies", len(self.records))

    def _rebuild(self):
        self.names = [str(field(r, "name")) for r in self.records]
        self.index_of = {n: i for i, n in enumerate(self.names)}
        if len(self.index_of) != len(self.names):
            log.warning("duplicate body names found; selection by name may be ambiguous")
        parents = []
        for r in self.records:
            p = field(r, "parent")
            if isinstance(p, (int, np.integer)):
                p = self.names[int(p)] if 0 <= int(p) < len(self.names) else None
            parents.append(p)
        self.parent_names = [p if p in self.index_of else None for p in parents]
        self.parent_idx = np.array([self.index_of[p] if p is not None else -1 for p in self.parent_names], dtype=int)
        self.children = [[] for _ in self.records]
        for i, p in enumerate(self.parent_idx):
            if p >= 0:
                self.children[p].append(i)
        self.kinds = [str(field(r, "kind", "")) for r in self.records]
        size = [(number(r, "radius_eq") or 0.0, number(r, "gm") or 0.0) for r in self.records]
        self.big_children = [sorted(c, key=lambda j: size[j], reverse=True)[:MAX_CHILD_LABELS] for c in self.children]
        self.colours = [parse_colour(field(r, "colour")) for r in self.records]
        depth = np.full(len(self.records), -1, dtype=int)
        for i in range(len(self.records)):
            chain = []
            j = i
            while j >= 0 and depth[j] < 0 and j not in chain:
                chain.append(j)
                j = self.parent_idx[j]
            base = depth[j] if j >= 0 else -1
            for k in reversed(chain):
                base += 1
                depth[k] = base
        self.levels = [np.nonzero(depth == d)[0] for d in range(depth.max() + 1)] if len(depth) else []
        self._pull_cache = {}
        self._systems = {}
        self._labelled = None
        self._trail_rgb = np.array([np.asarray(c, dtype=np.float32)[:3] for c in self.colours],
                                   dtype=np.float32).reshape(-1, 3)

    def root_index(self):
        roots = np.nonzero(self.parent_idx < 0)[0]
        return int(roots[0]) if len(roots) else 0

    def world_from_local(self, local):
        world = np.zeros_like(local)
        for level in self.levels:
            p = self.parent_idx[level]
            has = p >= 0
            world[level] = local[level]
            world[level[has]] += world[p[has]]
        return world

    def current_gm(self, i):
        name = self.names[i]
        if name in self.gm_override:
            return self.gm_override[name]
        return number(self.records[i], "gm")

    def refresh(self, sim_dt=0.0):
        local = np.asarray(self.physics.local_positions(), dtype=np.float64).reshape(-1, 3)
        n = len(self.records)
        if len(local) != n:
            raise RuntimeError(f"physics returned {len(local)} positions for {n} records")
        self.local = local
        self.world = self.world_from_local(local)
        self.rails = normalize_rails(self.physics.on_rails(), n)
        if hasattr(self.physics, "local_velocities"):
            vel = np.asarray(self.physics.local_velocities(), dtype=np.float64).reshape(-1, 3)
            self.speeds = np.linalg.norm(vel, axis=1)
        elif sim_dt != 0.0 and self._prev_local is not None and self._prev_local.shape == local.shape:
            delta = np.linalg.norm(local - self._prev_local, axis=1)
            r = np.maximum(np.linalg.norm(local, axis=1), 1e-30)
            speeds = delta / abs(sim_dt)
            speeds[delta / r > FAST_STEP] = np.nan
            self.speeds = speeds
        elif len(self.speeds) != n:
            self.speeds = np.full(n, np.nan)
        self.trails.update(self.names, self.parent_names, local)
        self._prev_local = local.copy()
        self._pull_cache = {}

    def frame(self, real_dt):
        try:
            self.clock += max(float(real_dt), 0.0)
            sim_dt = self.time.step(real_dt)
            if sim_dt != 0.0:
                self.physics.advance(sim_dt)
                self.refresh(sim_dt)
            return sim_dt
        except Exception:
            log.exception("sandbox frame failed")
            raise

    def say(self, text):
        log.info(text)
        self.message = text
        self.message_until = self.clock + MESSAGE_SECONDS

    def emit(self, event):
        log.info("event %s", event)
        if self.on_change is not None:
            self.on_change(event)

    def select(self, i, reason="key"):
        if i is None or not (0 <= i < len(self.records)):
            return
        if i != self.selected:
            log.info("selected %s (%s)", self.names[i], reason)
        self.selected = int(i)

    def select_step(self, step):
        n = len(self.records)
        if n:
            self.select((self.selected + step) % n, "cycle")

    def select_parent(self):
        p = int(self.parent_idx[self.selected])
        if p >= 0:
            self.select(p, "parent")

    def system_indices(self, i=None, labels=False):
        i = self.selected if i is None else i
        key = (int(i), bool(labels))
        found = self._systems.get(key)
        if found is None:
            found = self._system_indices(i, labels)
            self._systems[key] = found
        return list(found)

    def _system_indices(self, i, labels):
        out = [i]
        p = int(self.parent_idx[i])
        out.extend(self.big_children[i] if labels else self.children[i])
        if p >= 0:
            out.append(p)
            siblings = [s for s in self.children[p] if s != i]
            if len(siblings) <= MAX_SIBLING_LABELS:
                out.extend(siblings)
        seen = set()
        return [j for j in out if not (j in seen or seen.add(j))]

    def scale_mass(self, factor):
        i = self.selected
        name = self.names[i]
        published = number(self.records[i], "gm")
        if published is None or published <= 0.0:
            self.say(f"{name} has no published mass: it is massless here and cannot be scaled")
            return False
        new = self.current_gm(i) * factor
        ratio = new / published
        if not (1.0 / MASS_RATIO_LIMIT <= ratio <= MASS_RATIO_LIMIT):
            self.say(f"{name}: mass limit reached ({ratio:g} × published)")
            return False
        self.physics.set_gm(i, new)
        if abs(ratio - 1.0) < 1e-9:
            self.gm_override.pop(name, None)
        else:
            self.gm_override[name] = new
        self._pull_cache = {}
        self.say(f"{name} mass ×{factor:g}: now {ratio:g} × published")
        self.emit({"type": "gm", "index": i, "name": name, "gm": new})
        return True

    def delete_selected(self):
        i = self.selected
        name = self.names[i]
        p = int(self.parent_idx[i])
        if p < 0:
            self.say(f"{name} is the root of the scene and cannot be deleted")
            return False
        parent_name = self.names[p]
        children = [self.names[c] for c in self.children[i]]
        self.physics.remove_body(i)
        for c in self.children[i]:
            self.records[c] = clone_record(self.records[c], parent=parent_name)
        del self.records[i]
        self.trails.forget(name)
        self.gm_override.pop(name, None)
        self.deleted.append(name)
        self._rebuild()
        self._prev_local = None
        self.speeds = np.full(len(self.records), np.nan)
        self.refresh()
        self.selected = self.index_of[parent_name]
        self.say(f"deleted {name}" + (f"; {len(children)} children now orbit {parent_name}" if children else ""))
        self.emit({"type": "removed", "index": i, "name": name, "parent": parent_name, "children": children})
        return True

    def remove_index(self, i, why):
        name = self.names[i]
        p = int(self.parent_idx[i])
        if p < 0:
            log.warning("%s is the root and cannot be removed (%s)", name, why)
            return False
        parent_name = self.names[p]
        keep = self.names[self.selected]
        children = [self.names[c] for c in self.children[i]]
        self.physics.remove_body(i)
        for c in self.children[i]:
            self.records[c] = clone_record(self.records[c], parent=parent_name)
        del self.records[i]
        self.trails.forget(name)
        self.gm_override.pop(name, None)
        self.deleted.append(name)
        self._rebuild()
        self._prev_local = None
        self.speeds = np.full(len(self.records), np.nan)
        self.refresh()
        self.selected = self.index_of.get(keep, self.index_of[parent_name])
        log.info("removed %s (%s); %d children now orbit %s", name, why, len(children), parent_name)
        self.emit({"type": "removed", "index": i, "name": name, "parent": parent_name, "children": children})
        return True

    def set_body_gm(self, i, gm):
        name = self.names[i]
        self.physics.set_gm(i, gm)
        published = number(self.records[i], "gm")
        if published and abs(gm / published - 1.0) < 1e-9:
            self.gm_override.pop(name, None)
        else:
            self.gm_override[name] = gm
        self._pull_cache = {}
        self.emit({"type": "gm", "index": i, "name": name, "gm": gm})

    def change_body(self, i, why, **changes):
        name = self.names[i]
        self.records[i] = clone_record(self.records[i], **changes)
        self._rebuild()
        self._pull_cache = {}
        log.info("%s changed (%s): %s", name, why, ", ".join(f"{k}={v}" for k, v in changes.items()))
        self.emit({"type": "changed", "index": i, "name": name})

    def unique_name(self, base):
        if base not in self.index_of:
            return base
        k = 2
        while f"{base} {k}" in self.index_of:
            k += 1
        return f"{base} {k}"

    def preset_state(self, key, gm_parent, gm_new, turn=0):
        if key == "star":
            pos = np.array([-STAR_START_AU * AU_KM, STAR_OFFSET_AU * AU_KM, 0.0])
            vel = np.array([STAR_SPEED_KM_S, 0.0, 0.0])
        else:
            r = NEW_PLANET_ORBIT_AU * AU_KM
            v = math.sqrt((gm_parent + gm_new) / r)
            pos = np.array([r, 0.0, 0.0])
            vel = np.array([0.0, v, 0.0])
        a = math.radians(PRESET_SPACING_DEG * turn)
        c, s = math.cos(a), math.sin(a)
        spin = np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])
        return ecliptic_to_world(spin @ pos), ecliptic_to_world(spin @ vel)

    def clear_start(self, root, key, gm_parent, gm_new, base):
        first = sum(1 for n in self.names if n == base or n.startswith(base + " "))
        for turn in range(first, first + PRESET_TRIES):
            state = self.preset_state(key, gm_parent, gm_new, turn)
            where = self.world[root] + state[0]
            gap = np.linalg.norm(self.world - where, axis=1)
            if len(gap) == 0 or gap.min() > PRESET_CLEARANCE_KM:
                return state
        return None

    def add_preset(self, key):
        preset = PRESETS[key]
        template = self.loaded.get(preset["template"])
        if template is None:
            self.say(f"cannot add: no {preset['template']} record to copy its mass and size from")
            return False
        gm_new = number(template, "gm")
        if gm_new is None:
            self.say(f"cannot add: {preset['template']} has no GM")
            return False
        root = self.root_index()
        name = self.unique_name(preset["name"])
        record = clone_record(template, name=name, kind=preset["kind"], parent=self.names[root],
                              colour=preset["colour"])
        state = self.clear_start(root, key, self.current_gm(root) or 0.0, gm_new, preset["name"])
        if state is None:
            self.say(f"cannot add: no free starting point for {preset['label']}")
            return False
        result = self.physics.add_body(record, state)
        index = int(result) if isinstance(result, (int, np.integer)) else len(self.records)
        self.records.insert(index, record)
        self._rebuild()
        self._prev_local = None
        self.speeds = np.full(len(self.records), np.nan)
        self.refresh()
        self.select(index, "added")
        log.info("added %s: %s (%s)", name, preset["label"], PRESET_SOURCE)
        self.emit({"type": "added", "index": index, "name": name, "record": record, "state": state})
        return True

    def gravity(self, i=None):
        i = self.selected if i is None else i
        if i in self._pull_cache:
            return self._pull_cache[i]
        gm = self.current_gm(i)
        mass = gm * 1e9 / G_SI if gm else None
        items = [(j, vec) for j, vec in normalize_pulls(self.physics.pulls_on(i))
                 if 0 <= j < len(self.records) and j != i]
        pulls = []
        if items:
            vecs = np.array([vec for _, vec in items], dtype=np.float64).reshape(-1, 3)
            mags = np.sqrt(np.einsum("ij,ij->i", vecs, vecs))
            for (j, _), vec, mag in zip(items, vecs, mags):
                if mag > 0.0:
                    mag = float(mag)
                    pulls.append(Pull(j, self.names[j], vec / mag, mag, mass * mag if mass else None, self.colours[j]))
        pulls.sort(key=lambda p: -p.accel)
        self._pull_cache[i] = pulls
        return pulls

    def net_pull(self, pulls):
        if not pulls:
            return 0.0
        return float(np.linalg.norm(sum(p.direction * p.accel for p in pulls)))

    def info_lines(self, i=None):
        i = self.selected if i is None else i
        rec = self.records[i]
        name = self.names[i]
        p = int(self.parent_idx[i])
        parent = self.names[p] if p >= 0 else None
        gm = self.current_gm(i)
        published = number(rec, "gm")
        kg = gm * 1e9 / G_SI if gm else None
        mass = f"mass: {hud.fmt_mass(kg)}"
        if gm and published and abs(gm / published - 1.0) > 1e-9:
            mass += f"  ({gm / published:g} × published)"
        lines = [
            f"{name}  [{self.kinds[i] or 'body'}]",
            f"parent: {parent or 'none (root of the scene)'}",
            mass,
            f"GM: {hud.sci(gm, 9)} km³/s²" if gm else "GM: none; feels gravity, does not pull",
            f"size: {hud.fmt_radius(number(rec, 'radius_eq'), number(rec, 'radius_polar'))}",
            f"rotation period: {hud.fmt_rotation(number(rec, 'rotation_h'))}",
        ]
        if parent is not None:
            speed = self.speeds[i] if i < len(self.speeds) else np.nan
            speed_text = "too fast to read at this time speed" if not np.isfinite(speed) else hud.fmt_speed(speed)
            lines.append(f"speed: {speed_text} relative to {parent}")
            lines.append(f"distance to {parent}: {hud.fmt_length(float(np.linalg.norm(self.local[i])), AU_KM)}")
        lines.append("motion: on rails (two-body ellipse)" if self.rails[i] else "motion: N-body")
        pulls = self.gravity(i)
        lines.append("")
        if not pulls:
            lines.append("gravity: no massive body pulls on it")
            return lines
        if kg:
            lines.append(f"gravity on {name} (force):")
        else:
            lines.append(f"gravity on {name} (acceleration, massless):")
        width = max(len(p.name) for p in pulls[:MAX_LISTED_PULLS])
        for pull in pulls[:MAX_LISTED_PULLS]:
            value = hud.fmt_force(pull.force) if pull.force is not None else hud.fmt_accel(pull.accel)
            lines.append(f"  {pull.name:<{width}}  {value}")
        if len(pulls) > MAX_LISTED_PULLS:
            lines.append(f"  + {len(pulls) - MAX_LISTED_PULLS} weaker pulls")
        net = self.net_pull(pulls)
        lines.append(f"  {'net':<{width}}  {hud.fmt_force(net * kg) if kg else hud.fmt_accel(net)}")
        return lines

    def status_lines(self):
        k = int(self.rails.sum())
        rails_line = f"on rails: {k} of {len(self.records)} bodies"
        nearby = [self.names[j] for j in self.system_indices() if self.rails[j]]
        if nearby:
            shown = ", ".join(nearby[:4]) + (f" +{len(nearby) - 4}" if len(nearby) > 4 else "")
            rails_line += f" (here: {shown})"
        lines = [
            None if self.ui_panels else f"{self.time.date_text()}   time {self.time.speed_text()}",
            rails_line,
            f"trails: {TRAIL_MODES[self.trail_mode]}   arrows: {self.arrows_text()}   H: controls",
        ]
        if self.message and self.clock < self.message_until:
            lines.append(self.message)
        return lines

    def help_lines(self):
        width = max(len(k) for k, _ in HELP)
        return ["Sandbox controls", ""] + [f"{k:<{width}}  {v}" for k, v in HELP]

    def title_part(self):
        return f"{self.time.date_text()} | {self.time.speed_text()} | {self.names[self.selected]} | on rails: {int(self.rails.sum())}"

    def on_key(self, key, action, mods=0):
        if action not in (glfw.PRESS, glfw.REPEAT):
            return False
        shift = bool(mods & glfw.MOD_SHIFT)
        act = next((a for a, keys in KEYS.items() if key in keys), None)
        if act is None:
            return False
        if action == glfw.REPEAT and act not in ("faster", "slower", "next"):
            return True
        if act == "pause":
            self.time.toggle_pause()
        elif act == "faster":
            self.time.faster()
        elif act == "slower":
            self.time.slower()
        elif act == "next":
            self.select_step(-1 if shift else 1)
        elif act == "parent":
            self.select_parent()
        elif act == "root":
            self.select(self.root_index(), "home")
        elif act == "mass":
            self.scale_mass(1.0 / MASS_STEP if shift else MASS_STEP)
        elif act == "delete":
            self.delete_selected()
        elif act == "trails":
            self.trail_mode = (self.trail_mode + 1) % len(TRAIL_MODES)
            self.say(f"trails: {TRAIL_MODES[self.trail_mode]}")
        elif act == "arrows":
            self.show_arrows = not self.show_arrows
            self.say(f"gravity arrows {'on' if self.show_arrows else 'off'}")
        elif act == "panel":
            self.show_panel = not self.show_panel
        elif act == "help":
            self.show_help = not self.show_help
        return True

    def _to_framebuffer(self, cursor):
        sx = self.fb_size[0] / max(self.win_size[0], 1)
        sy = self.fb_size[1] / max(self.win_size[1], 1)
        return cursor[0] * sx, cursor[1] * sy

    def on_mouse_button(self, button, action, mods, cursor):
        if button != glfw.MOUSE_BUTTON_LEFT:
            return False
        if action == glfw.PRESS:
            self._press = tuple(cursor)
            return False
        if action != glfw.RELEASE or self._press is None:
            return False
        moved = math.hypot(cursor[0] - self._press[0], cursor[1] - self._press[1])
        self._press = None
        if moved > CLICK_SLOP_PX or self.view is None:
            return False
        return self.pick(self._to_framebuffer(cursor)) is not None

    def drawn_mask(self):
        drawn = self.drawn
        if drawn is None or len(drawn) != len(self.names):
            return np.ones(len(self.names), dtype=bool)
        return np.asarray(drawn, dtype=bool)

    def pick(self, fb_xy):
        cam = camera_from_view(self.view)
        xy, front = project(self.world - cam, relative_vp(self.view, self.proj), *self.fb_size)
        j = pick_index(fb_xy, xy, front & self.drawn_mask(), self.kinds)
        if j is not None:
            self.select(j, "click")
        return j

    def trail_geometry(self, cam):
        if self.trail_mode == 0:
            idx = np.zeros(0, dtype=int)
        else:
            idx = np.asarray(self.system_indices() if self.trail_mode == 1 else range(len(self.records)), dtype=int)
        idx = idx[self.parent_idx[idx] >= 0]
        points = [self.trails.points_of(self.names[i]) for i in idx]
        offsets = self.world[self.parent_idx[idx]] - np.asarray(cam, dtype=np.float64)
        return trails.trail_points(points, offsets, self.local[idx], self._trail_rgb[idx])

    def arrow_scale(self, i, dist):
        radius = number(self.records[i], "radius_eq") or 0.0
        if radius > 0.0:
            effective = radius
        else:
            effective = max(ARROW_UNSIZED_FRACTION * float(np.linalg.norm(self.local[i])), ARROW_UNSIZED_MIN_KM)
        if self.proj is not None:
            focal = float(self.proj[1][1])
        else:
            focal = 1.0 / math.tan(math.radians(DEFAULT_FOV_DEG) / 2.0)
        px_per_radian = 0.5 * max(self.fb_size[1], 1) * focal
        return radius, effective / max(dist, 1e-300) * px_per_radian, px_per_radian

    def arrow_geometry(self, cam):
        empty = np.zeros((0, 3), dtype=np.float32), np.zeros((0, 4), dtype=np.float32)
        self.arrows_waiting = False
        i = self.selected
        pulls = self.gravity(i)[:MAX_ARROWS]
        if not pulls:
            return empty
        centre = self.world[i] - cam
        dist = float(np.linalg.norm(centre))
        radius, radius_px, px_per_radian = self.arrow_scale(i, dist)
        if dist <= radius:
            return empty
        scale = self.ui_scale
        fade = (radius_px - ARROW_SHOW_PX * scale) / ((ARROW_FULL_PX - ARROW_SHOW_PX) * scale)
        if fade <= 0.0:
            self.arrows_waiting = True
            return empty
        km_per_px = (dist - radius) / px_per_radian
        longest_px = min(max(ARROW_RADII * radius_px, ARROW_MIN_PX * scale), ARROW_MAX_FRACTION * self.fb_size[1])
        longest, width = longest_px * km_per_px, ARROW_WIDTH_PX * scale * km_per_px
        factors = arrow_length_factors([p.accel for p in pulls])
        alpha = ARROW_ALPHA * min(fade, 1.0)
        verts, cols = [], []
        for pull, f in zip(pulls, factors):
            u = pull.direction
            v, c = arrow_mesh(centre + u * radius, [u], [longest * f], width, [pull.colour], centre, alpha)
            verts.append(v)
            cols.append(c)
        return np.vstack(verts), np.vstack(cols)

    def arrows_text(self):
        if not self.show_arrows:
            return "off"
        return "on, zoom in to see them" if self.arrows_waiting else "on"

    def label_size(self, text):
        atlas = getattr(self._hud, "atlas", None)
        if atlas is not None:
            return atlas.text_width(text) + 5.0, float(atlas.line_height)
        return LABEL_CHAR_PX * len(text) + 5.0, LABEL_LINE_PX

    def labels(self, cam, vp):
        drawn = self.drawn_mask()
        idx = self.system_indices(labels=True)
        seen = set(idx)
        if self._labelled is None:
            self._labelled = sorted((j for j in range(len(self.names)) if self.kinds[j] in ALWAYS_LABELLED),
                                    key=lambda j: (-KIND_RANK.get(self.kinds[j], 0), j))
        idx += [j for j in self._labelled if j not in seen]
        idx = [j for j in idx if drawn[j]]
        if not idx:
            return []
        xy, front = project(self.world[idx] - cam, vp, *self.fb_size)
        out, placed, covered = [], [], []
        for k, j in enumerate(idx):
            if not front[k]:
                continue
            name = ("▸ " + self.names[j]) if j == self.selected else self.names[j]
            x, y = xy[k, 0] + LABEL_OFFSET_PX, xy[k, 1] - LABEL_OFFSET_PX
            w, h = self.label_size(name)
            box = (x - 2.0, y, x - 2.0 + w, y + h)
            if any(box[0] < b[2] and b[0] < box[2] and box[1] < b[3] and b[1] < box[3] for b in placed):
                covered.append(self.names[j])
                continue
            placed.append(box)
            colour = LABEL_COLOUR + (LABEL_SELECTED_ALPHA if j == self.selected else LABEL_ALPHA,)
            out.append((x, y, name, colour))
        if covered != self._covered:
            self._covered = covered
            if covered:
                log.debug("labels left out where they would overlap: %s", ", ".join(covered))
        return out

    def hud_blocks(self):
        blocks = []
        if self.show_panel and not self.ui_panels:
            blocks.append({"lines": self.info_lines(), "anchor": "tl", "colours": {0: (1.0, 1.0, 0.6, 1.0)}})
        blocks.append({"lines": self.status_lines(), "anchor": "bl"})
        if self.show_help:
            blocks.append({"lines": self.help_lines(), "anchor": "center", "colours": {0: (1.0, 1.0, 0.6, 1.0)},
                           "background": (0.0, 0.0, 0.0, 0.85)})
        return blocks

    def console_fallback(self):
        text = "\n".join(line for line in self.info_lines() + self.status_lines() if line is not None)
        if text != self._console_text and self.clock - self._console_at >= CONSOLE_PERIOD_S:
            print(text, flush=True)
            self._console_text = text
            self._console_at = self.clock

    def draw(self, view, proj, fb_size, win_size=None, ctx=None):
        self.view = np.asarray(view, dtype=np.float64)
        self.proj = np.asarray(proj, dtype=np.float64)
        self.fb_size = (int(fb_size[0]), int(fb_size[1]))
        self.win_size = tuple(win_size) if win_size is not None else self.fb_size
        if self._gl_failed:
            self.console_fallback()
            return
        try:
            if self._lines is None:
                if ctx is None:
                    import moderngl
                    ctx = moderngl.get_context()
                self._lines = trails.LineRenderer(ctx)
                try:
                    self._hud = hud.Hud(ctx)
                except Exception:
                    log.exception("info panel could not start; using the title bar and console instead")
                    self._hud = None
            cam = camera_from_view(self.view)
            vp = relative_vp(self.view, self.proj)
            verts, cols, pairs = self.trail_geometry(cam)
            self._lines.draw(vp, verts, cols, "lines", index=pairs)
            if self.show_arrows:
                verts, cols = self.arrow_geometry(cam)
                self._lines.draw(vp, verts, cols, "triangles", depth_test=False)
            if self._hud is not None:
                self._hud.draw(self.fb_size[0], self.fb_size[1], self.hud_blocks(), self.labels(cam, vp))
            else:
                self.console_fallback()
        except Exception:
            log.exception("sandbox drawing failed; using the title bar and console from now on")
            self._gl_failed = True

    def release(self):
        for obj in (self._lines, self._hud):
            if obj is not None:
                obj.release()
        self._lines = None
        self._hud = None
