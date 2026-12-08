import argparse
import logging
import platform
import sys
import time
from collections import deque
from pathlib import Path

import glfw
import moderngl
import numpy as np
import OpenGL
import PIL
from OpenGL import GL

import assets
import bodies
import facts
import orbits
import sandbox
import blackhole
import holeview
import render
import solar
import ui
from common import App
from physics import Physics
from assets import SHELL_BODY
from render import DEPTH_BITS, FocusCamera, Renderer
from scene import Scene

LOG_PATH = Path(__file__).resolve().with_name("solar_system.log")
SOFTWARE_GL = ("llvmpipe", "softpipe", "swrast", "gdi generic", "basic render", "swiftshader")
BUILT_IN_GPU = ("intel", "radeon(tm) graphics", "radeon graphics")
log_file = LOG_PATH
TITLE = "Solar System Explorer"
START_FOCUS = "Sun"
START_DISTANCE_AU = 80.0
START_PITCH_RAD = 0.6
START_YAW_RAD = 3.74
SLOW_FRAME_S = 0.25
SLOW_FRAME_LOG_GAP_S = 5.0
STATS_EVERY_S = 30.0
GL_CHECK_EVERY = 600
RESTART_CONFIRM_S = ui.RESTART_CONFIRM_S
DOUBLE_CLICK_S = 0.4
FLY_KEYS = ((glfw.KEY_D, (1.0, 0.0, 0.0)), (glfw.KEY_A, (-1.0, 0.0, 0.0)), (glfw.KEY_E, (0.0, 1.0, 0.0)),
            (glfw.KEY_Q, (0.0, -1.0, 0.0)), (glfw.KEY_W, (0.0, 0.0, 1.0)), (glfw.KEY_S, (0.0, 0.0, -1.0)))
FAST_KEYS = (glfw.KEY_LEFT_SHIFT, glfw.KEY_RIGHT_SHIFT)
FREE_ROAM_TEXT = "free roam: W A S D to move, Q / E down / up, Shift faster; click a body to face it again"
EVENT_MESSAGE_S = 2.0
MAX_FPS = 360
FPS_WINDOW_S = 0.5
SWALLOWERS = ("star", "black hole", "planet")
MAX_SWALLOWS = 200
SCENARIOS = ("black_hole", "jupiter_star", "sun_vanishes", "sun_double", "visitor_star", "jupiter_planet")
PACE_SPIN_S = 0.0015
EVENT_QUEUE = 3
ALWAYS_SHOWN = ("star", "planet", "asteroid")
MAX_UI_SCALE = 3.0
ENGINE_HELP = [
    ("", ""),
    ("Left drag", "turn the camera around the selected body"),
    ("Right drag", "look around (free roam)"),
    ("W A S D", "free roam: forward, left, back, right"),
    ("Q / E", "free roam: down / up"),
    ("Shift", "free roam: 4x faster"),
    ("Double-click", "fly to the body"),
    ("Scroll", "zoom in / out (eased); in free roam, forward / back"),
    ("Click the time bar", "slower, pause / play, faster, restart"),
    ("Click the body panel", "mass x10 / x0.1, delete"),
    ("R", f"restart from {ui.START_TEXT} (press twice within {RESTART_CONFIRM_S:g} s)"),
    ("Scenarios (top left)", "what-ifs and the way back to the original"),
    ("Vsync (under Scenarios)", f"vsync on / off; off lets the frame rate reach {MAX_FPS} fps"),
    ("G", "lighting: gamma-correct / naive"),
    ("L", "sunlight: inverse-square fall-off / flat"),
    ("O", "ring optical depth shown x1 / x100 / x10000"),
    ("F", "the Sun's live surface, spots and flares on / off"),
    ("P", "orbit rings and a black hole's Einstein ring on / off"),
    ("U", "small moons (no measured size): hidden / shown"),
    ("Z", "depth-precision demo on / off"),
    ("[ / ]", "demo near plane: halve / double"),
    ("Esc", "quit"),
]

log = logging.getLogger("main")


def setup_logging(path=LOG_PATH):
    global log_file
    log_file = Path(path)
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    formatter = logging.Formatter("%(asctime)s %(levelname)-8s %(name)s: %(message)s")
    to_console = logging.StreamHandler()
    to_console.setLevel(logging.INFO)
    to_console.setFormatter(formatter)
    handlers = [to_console]
    problem = None
    try:
        to_file = logging.FileHandler(path, mode="w", encoding="utf-8")
        to_file.setLevel(logging.DEBUG)
        to_file.setFormatter(formatter)
        handlers.insert(0, to_file)
    except OSError as error:
        problem = error
    root = logging.getLogger()
    root.setLevel(logging.DEBUG)
    root.handlers[:] = handlers
    logging.getLogger("PIL").setLevel(logging.INFO)
    sys.excepthook = log_uncaught
    glfw.set_error_callback(log_glfw_error)
    if problem is not None:
        log.warning("could not open the log file %s (%s); logging to the console only", path, problem)


def interpreter_paths():
    paths = (sys.executable, getattr(sys, "_base_executable", None) or sys.executable)
    return list(dict.fromkeys(str(Path(p)) for p in paths if p))


def graphics_hint(renderer, system=None):
    name = str(renderer).lower()
    system = system or sys.platform
    if any(word in name for word in SOFTWARE_GL):
        return (f"OpenGL is running in software ({renderer}), so the frame rate stays low; install the driver for "
                "this computer's graphics card so the program can use it")
    if not any(word in name for word in BUILT_IN_GPU):
        return None
    if system.startswith("win"):
        return (f"drawing on {renderer}, the processor's built-in graphics. If this computer also has an NVIDIA or "
                f"AMD graphics card, open Settings > System > Display > Graphics, add {' and '.join(interpreter_paths())}"
                ", set them to High performance, and start the program again")
    if system.startswith("linux"):
        return (f"drawing on {renderer}, the processor's built-in graphics. If this computer also has an NVIDIA card, "
                "start the program with __NV_PRIME_RENDER_OFFLOAD=1 __GLX_VENDOR_LIBRARY_NAME=nvidia in front; "
                "for an AMD card, DRI_PRIME=1")
    return None


def log_uncaught(kind, value, trace):
    if issubclass(kind, KeyboardInterrupt):
        log.info("stopped from the keyboard")
        return
    log.critical("uncaught error", exc_info=(kind, value, trace))


def log_glfw_error(code, description):
    if isinstance(description, bytes):
        description = description.decode(errors="replace")
    log.error("GLFW error %s: %s", code, description)


def log_versions():
    log.info("Python %s on %s", platform.python_version(), platform.platform())
    log.info("numpy %s, moderngl %s, glfw %s, PyOpenGL %s, Pillow %s", np.__version__, moderngl.__version__,
             getattr(glfw, "__version__", "unknown"), getattr(OpenGL, "__version__", "unknown"), PIL.__version__)


ENGINE_KEYS = {
    "F": glfw.KEY_F,
    "G": glfw.KEY_G,
    "L": glfw.KEY_L,
    "O": glfw.KEY_O,
    "P": glfw.KEY_P,
    "R": glfw.KEY_R,
    "U": glfw.KEY_U,
    "Z": glfw.KEY_Z,
    "[": glfw.KEY_LEFT_BRACKET,
    "]": glfw.KEY_RIGHT_BRACKET,
}


def key_clashes():
    taken = {key for keys in sandbox.KEYS.values() for key in keys}
    return sorted(name for name, key in ENGINE_KEYS.items() if key in taken)


def extend_help():
    known = {key for key, _ in sandbox.HELP}
    rows = [row for row in ENGINE_HELP[1:] if row[0] not in known]
    if rows:
        sandbox.HELP.extend(ENGINE_HELP[:1] + rows)
    clashes = key_clashes()
    if clashes:
        log.error("these view keys are also sandbox keys, so the sandbox takes them first: %s", ", ".join(clashes))
    log.info("controls list (H): %d rows, %d added for the view and lighting keys", len(sandbox.HELP), len(rows))
    return rows


def crash_course(r, v, mu, radius, sim_dt, was_closing):
    distance = np.linalg.norm(r, axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        energy = 0.5 * np.einsum("ij,ij->i", v, v) - mu / distance
        h = orbits.cross_rows(r, v)
        h2 = np.einsum("ij,ij->i", h, h)
        e = np.sqrt(np.maximum(1.0 + 2.0 * energy * h2 / (mu * mu), 0.0))
        dives = (mu > 0.0) & (h2 / (mu * (1.0 + e)) < radius)
    closing = np.einsum("ij,ij->i", r, v) < 0.0
    soon = closing & (distance - radius < np.linalg.norm(v, axis=1) * sim_dt)
    passed = was_closing & ~closing
    return dives & (soon | passed), closing


class Explorer:
    def __init__(self, ctx):
        self.ctx = ctx
        self.frames = 0
        self.started = time.perf_counter()
        self.last_stats = self.started
        self.last_slow_log = -SLOW_FRAME_LOG_GAP_S
        self.slow_frames = 0
        self.gl_errors = 0
        self.fb_size = (1, 1)
        self.win_size = (1, 1)
        self.ui = ui.ControlUI()
        missing = assets.check_files()
        if missing:
            log.warning("%d map or shape files are missing; those bodies are drawn plain", len(missing))
        for line in assets.describe():
            log.debug("asset: %s", line)
        for line in facts.describe():
            log.debug("fact: %s", line)
        for line in solar.describe():
            log.debug("solar data: %s", line)
        holeview.describe()
        self.clock = 0.0
        self.vsync = False
        self.vsync_switch = None
        self.fps = None
        self.fps_since = None
        self.fps_frames = 0
        self.restart_until = None
        self.restarts = 0
        self.last_click = None
        self.renderer = Renderer(ctx)
        self.start_world(self.new_world())
        extend_help()
        log.info("ready: %d bodies, focus %s", len(self.scene.bodies), self.camera.body.name)

    def new_world(self):
        records, states = bodies.load_bodies()
        log.info("loaded %d bodies for %s", len(records), bodies.START_DATE)
        physics = Physics(records, states)
        box = sandbox.Sandbox(physics, records, bodies.START_EPOCH, on_change=self.on_sandbox_event)
        box.ui_panels = True
        scene = Scene.from_records(box.records, box.local, physics.local_velocities())
        return physics, box, scene

    def start_world(self, world):
        self.physics, self.sandbox, self.scene = world
        stars = self.scene.stars()
        self.sunspots = solar.Sunspots(stars[0].radius_eq if stars and stars[0].has_size else 695700.0)
        self.sun_record = self.sandbox.records[self.sandbox.index_of["Sun"]] if "Sun" in self.sandbox.index_of else None
        self.activity = solar.Activity()
        self.events = deque()
        self.closing = None
        self.caption_failed = False
        self.event_until = 0.0
        self.event_text = None
        self.orbits = orbits.OrbitRings()
        self.show_small = False
        self.camera = FocusCamera()
        start = self.sandbox.index_of.get(START_FOCUS)
        if start is None:
            log.warning("no body called %s to start on; starting on %s", START_FOCUS,
                        self.sandbox.names[self.sandbox.selected])
        else:
            self.sandbox.select(start, "start")
        self.sync_focus()
        if start is not None:
            self.camera.look_from(START_DISTANCE_AU * sandbox.AU_KM, yaw=START_YAW_RAD, pitch=START_PITCH_RAD)

    def start_text(self):
        start = self.sandbox.time.start
        return f"{start.day} {start:%b %Y}"

    def restart_armed(self):
        return self.restart_until is not None and self.clock <= self.restart_until

    def request_restart(self, source):
        if self.restart_armed():
            return self.restart(source)
        self.restart_until = self.clock + RESTART_CONFIRM_S
        log.info("restart asked for (%s) at %s; waiting %.0f s for a second press or click", source,
                 self.sandbox.time.date_text(), RESTART_CONFIRM_S)
        self.sandbox.say(f"press R or click Restart again within {RESTART_CONFIRM_S:.0f} s to restart from "
                         f"{self.start_text()}")
        return False

    def restart(self, source):
        old = self.sandbox
        self.restart_until = None
        log.info("restart (%s) at %s: every body, mass, date, setting and the view go back to the start", source,
                 old.time.date_text())
        try:
            world = self.new_world()
        except Exception:
            log.exception("restart failed; the simulation goes on as it was")
            old.say("restart failed (see solar_system.log); nothing changed")
            return False
        try:
            old.release()
        except Exception:
            log.exception("could not release the old sandbox's drawing objects")
        self.renderer.reset_view("restart")
        self.start_world(world)
        self.restarts += 1
        self.sandbox.say(f"restarted from {self.start_text()}: every body, mass and setting as at the start")
        log.info("restart %d done: %d bodies at %s, %s, focus %s", self.restarts, len(self.scene.bodies),
                 self.sandbox.time.date_text(), self.sandbox.time.speed_text(), self.camera.body.name)
        return True

    def sync_focus(self):
        selected = self.sandbox.selected
        if not 0 <= selected < len(self.scene.bodies):
            log.error("the sandbox selects index %d but the scene has %d bodies", selected, len(self.scene.bodies))
            return
        body = self.scene.bodies[selected]
        if body is not self.camera.body:
            self.camera.retarget(body)

    def selected_body(self):
        selected = self.sandbox.selected
        if 0 <= selected < len(self.scene.bodies):
            return self.scene.bodies[selected]
        log.error("the sandbox selects index %d but the scene has %d bodies", selected, len(self.scene.bodies))
        return None

    def clicked_body(self):
        body = self.selected_body()
        if body is None:
            return
        double = (self.last_click is not None and self.last_click[0] == body.name
                  and self.clock - self.last_click[1] <= DOUBLE_CLICK_S)
        self.last_click = None if double else (body.name, self.clock)
        if double:
            log.info("double-click on %s: the camera flies in", body.name)
            self.camera.focus(body)
        elif body is not self.camera.body or self.camera.free:
            self.camera.retarget(body)

    def say_free_roam(self):
        self.sandbox.say(FREE_ROAM_TEXT)

    def camera_gap(self):
        bodies = self.scene.bodies
        where = np.asarray(self.camera.origin(), dtype=float) + self.camera.eye()
        world = np.asarray(self.sandbox.world, dtype=float)
        if len(world) != len(bodies):
            return self.camera.distance()
        radius = self.renderer.statics(self.scene)["radius"]
        sized = radius > 0.0
        gaps = [self.camera.distance()]
        if sized.any():
            gaps.append(float(np.min(np.abs(np.linalg.norm(world[sized] - where, axis=1) - radius[sized]))))
        return min(gaps)

    def fly(self, held, dt):
        move = np.zeros(3)
        for key, way in FLY_KEYS:
            if key in held:
                move += way
        if not move.any() or self.ui.captured:
            return False
        fast = any(key in held for key in FAST_KEYS)
        if self.camera.fly(move, dt, self.camera_gap(), fast):
            self.say_free_roam()
        return True

    def look(self, dx, dy):
        if self.ui.captured:
            return
        if self.camera.look(dx, dy):
            self.say_free_roam()

    def rebuild_scene(self, reason):
        log.error("scene and sandbox differ (%s); rebuilding the scene from the sandbox's %d records", reason,
                  len(self.sandbox.records))
        self.scene = Scene.from_records(self.sandbox.records, self.sandbox.local, self.physics.local_velocities())
        self.sync_focus()

    def on_sandbox_event(self, event):
        kind = event.get("type")
        try:
            if kind == "removed":
                body = self.scene.bodies[int(event["index"])]
                if body.name != event["name"]:
                    raise ValueError(f"index {event['index']} is {body.name} here but {event['name']} in the sandbox")
                self.scene.remove(body)
            elif kind in ("added", "changed"):
                self.refresh_scene(f"{kind} {event['name']}")
            elif kind == "gm":
                log.info("%s now has GM %.6g km^3/s^2", event["name"], event["gm"])
            else:
                log.warning("unknown sandbox event %r ignored", kind)
        except Exception:
            log.exception("could not follow the sandbox event %r", kind)
            self.rebuild_scene(f"event {kind!r} failed")
            return
        if self.scene.names() != list(self.sandbox.names):
            self.rebuild_scene(f"body order differs after event {kind!r}")
            return
        self.sync_focus()

    def drag(self, dx, dy):
        if self.ui.captured:
            return
        self.camera.drag(dx, dy)

    def hover(self, x, y):
        self.ui.hover = self.to_framebuffer((x, y))

    def to_framebuffer(self, cursor):
        sx = self.fb_size[0] / max(self.win_size[0], 1)
        sy = self.fb_size[1] / max(self.win_size[1], 1)
        return float(cursor[0]) * sx, float(cursor[1]) * sy

    def run_ui_action(self, name):
        key, mods, what = ui.ACTIONS[name]
        log.info("button: %s", what)
        if name == "scenarios":
            self.ui.menu_open = not self.ui.menu_open
            return
        self.ui.menu_open = False
        if name == "original":
            self.restart("Scenarios menu")
        elif name == "vsync":
            self.set_vsync(not self.vsync)
        elif name in SCENARIOS:
            self.run_scenario(name)
        elif name == "restart":
            self.request_restart("Restart button")
        elif self.sandbox.on_key(key, glfw.PRESS, mods):
            self.sync_focus()

    def refresh_scene(self, reason):
        watched = self.camera.body.name if self.camera.body is not None else None
        self.scene = Scene.from_records(self.sandbox.records, self.sandbox.local, self.physics.local_velocities())
        selected = self.sandbox.selected
        if 0 <= selected < len(self.scene.bodies) and self.scene.bodies[selected].name == watched:
            self.camera.body = self.scene.bodies[selected]
        else:
            self.sync_focus()
        log.info("scene rebuilt from the sandbox (%s): %d bodies, %d stars; the camera %s", reason,
                 len(self.scene.bodies), len(self.scene.stars()),
                 "keeps its view" if self.camera.body is not None and self.camera.body.name == watched else
                 "stays where it was and turns to the selected body")

    def has_black_hole(self):
        return bool(self.renderer.statics(self.scene)["holes"])

    def selected_hole(self):
        box = self.sandbox
        if not 0 <= box.selected < len(self.scene.bodies):
            return None
        hole = self.scene.bodies[box.selected]
        return hole if hole.kind == "black hole" and hole.has_size else None

    def hole_here(self, hole):
        return float(np.linalg.norm(np.asarray(hole.world - self.camera.origin(), dtype=float) - self.camera.eye()))

    def hole_caption(self):
        hole = self.selected_hole()
        if hole is None or self.caption_failed:
            return None
        try:
            caption = holeview.caption(hole.radius_eq, self.hole_here(hole))
            caption["drawn"] = self.orbits.enabled
            return caption
        except Exception:
            self.caption_failed = True
            log.exception("the black hole's light-bending box failed; it is left out from now on")
            return None

    def fix_horizons(self):
        box = self.sandbox
        if "black hole" not in box.kinds:
            return False
        changed = False
        for i, kind in enumerate(box.kinds):
            if kind != "black hole":
                continue
            radius = 2.0 * (box.current_gm(i) or 0.0) / render.C_KM_S ** 2
            now = sandbox.number(box.records[i], "radius_eq") or 0.0
            if radius > 0.0 and abs(radius - now) > 1e-9 * radius:
                box.change_body(i, "its event horizon follows its mass", radius_eq=radius, radius_polar=radius)
                log.info("%s: event horizon now %.4f km (%s)", box.names[i], radius, render.BLACK_HOLE_SOURCE)
                changed = True
        return changed

    def swallow(self, sim_dt=0.0):
        eaten = 0
        while eaten < MAX_SWALLOWS and self.swallow_one(sim_dt):
            eaten += 1
        return eaten

    def swallow_one(self, sim_dt):
        box = self.sandbox
        count = len(box.records)
        if count == 0:
            return False
        if self.closing is None or self.closing[0] is not box.names or len(self.closing[1]) != count:
            before = dict(zip(self.closing[0], self.closing[1])) if self.closing else {}
            radius = np.array([(sandbox.number(record, "radius_eq") or 0.0) if kind in SWALLOWERS else 0.0
                               for record, kind in zip(box.records, box.kinds)])
            stars = [k for k in np.nonzero(radius > 0.0)[0] if box.kinds[k] in ("star", "black hole")]
            flags = np.array([bool(before.get(name, False)) for name in box.names], dtype=bool)
            self.closing = (box.names, flags, radius, stars)
            log.debug("swallow check rebuilt for %d bodies, %d of them stars", count, len(stars))
        _, was_closing, radius, stars = self.closing
        gms = np.asarray(self.physics.gm, dtype=float)
        parents = np.asarray(box.parent_idx)
        hit = np.zeros(count, dtype=bool)
        into = np.full(count, -1)
        kids = np.nonzero((parents >= 0) & (radius[np.maximum(parents, 0)] > 0.0))[0]
        if len(kids):
            p = parents[kids]
            r = box.local[kids]
            crash, closing = crash_course(r, self.physics.local_velocities()[kids], gms[p] + gms[kids], radius[p],
                                          sim_dt, was_closing[kids])
            was_closing[kids] = closing
            hit[kids] = crash | (np.linalg.norm(r, axis=1) < radius[p])
            into[kids] = p
        for s in stars:
            inside = np.linalg.norm(box.world - box.world[s], axis=1) < radius[s]
            inside[s] = False
            into[inside & ~hit] = s
            hit |= inside
        for j in (int(k) for k in np.nonzero(hit)[0]):
            i = int(into[j])
            if parents[j] < 0 or gms[j] > gms[i]:
                continue
            name, target = box.names[j], box.names[i]
            if gms[j] > 0.0:
                box.set_body_gm(i, gms[i] + gms[j])
            box.remove_index(j, f"fell into {target}")
            self.queue_events([f"{name} fell into {target} and was swallowed"])
            return True
        return False

    def run_scenario(self, name):
        box = self.sandbox
        try:
            text = getattr(self, f"scenario_{name}")()
        except Exception:
            log.exception("the scenario %s failed", name)
            box.say(f"that scenario failed; see {log_file.name}")
            self.refresh_scene(f"after the failed scenario {name}")
            return False
        self.refresh_scene(f"scenario {name}")
        if text:
            log.info("scenario %s: %s", name, text)
            box.say(text)
        return True

    def scenario_black_hole(self):
        box = self.sandbox
        i = box.index_of["Sun"]
        radius = 2.0 * box.current_gm(i) / render.C_KM_S ** 2
        box.change_body(i, "scenario: the Sun becomes a black hole", kind="black hole", radius_eq=radius,
                        radius_polar=radius, colour=render.BLACK_HOLE_ICON)
        log.info("event horizon %.4f km (%s; %s); starlight bent by %s, checked against %s", radius,
                 render.BLACK_HOLE_SOURCE, render.C_SOURCE, render.LENS_SOURCE, render.LIMB_BENDING_SOURCE)
        box.select(box.index_of["Sun"], "scenario")
        self.camera.focus(self.scene.get("Sun"))
        blackhole.describe(radius, self.camera.orbit.dist)
        return (f"the Sun is now a {2.0 * radius:.1f} km black hole, seen from {self.camera.orbit.dist:.0f} km: "
                f"same mass, so orbits stay, but nothing shines")

    def scenario_jupiter_star(self):
        box = self.sandbox
        sun = self.sun_record
        j = box.index_of["Jupiter"]
        moons = [k for k in range(len(box.records)) if int(box.parent_idx[k]) == j]
        for k in sorted(moons, reverse=True):
            box.remove_index(k, "fell into Jupiter when it became a star")
        j = box.index_of["Jupiter"]
        box.change_body(j, "scenario: Jupiter becomes a twin of the Sun", kind="star",
                        radius_eq=sandbox.number(sun, "radius_eq"), radius_polar=sandbox.number(sun, "radius_polar"),
                        rotation_h=sandbox.number(sun, "rotation_h"), colour=sandbox.field(sun, "colour"))
        box.set_body_gm(j, sandbox.number(sun, "gm"))
        return f"Jupiter is now a twin of the Sun; its {len(moons)} moons were swallowed, as they would fall in within days"

    def scenario_sun_vanishes(self):
        box = self.sandbox
        i = box.index_of["Sun"]
        box.set_body_gm(i, 0.0)
        box.change_body(i, "scenario: the Sun vanishes", kind="vanished", radius_eq=None, radius_polar=None)
        return "the Sun has vanished: no gravity and no light, so every planet flies off in a nearly straight line"

    def scenario_sun_double(self):
        box = self.sandbox
        i = box.index_of["Sun"]
        gm = 2.0 * box.current_gm(i)
        box.set_body_gm(i, gm)
        return (f"the Sun's mass is now {gm / sandbox.number(self.sun_record, 'gm'):g} times the real Sun's: "
                f"every orbit shrinks and stretches into an ellipse")

    def scenario_visitor_star(self):
        if not self.sandbox.add_preset("star"):
            return None
        years = sandbox.STAR_START_AU * sandbox.AU_KM / sandbox.STAR_SPEED_KM_S / sandbox.JULIAN_YEAR_S
        return (f"a Sun-mass star {sandbox.STAR_START_AU:g} AU out, at {sandbox.STAR_SPEED_KM_S:g} km/s, passes the Sun "
                f"in about {years:.0f} years: speed up to watch")

    def scenario_jupiter_planet(self):
        if not self.sandbox.add_preset("jupiter"):
            return None
        return f"a planet as heavy as Jupiter now orbits the Sun at {sandbox.NEW_PLANET_ORBIT_AU:g} AU"

    def set_vsync(self, on):
        self.vsync = bool(on)
        if self.vsync_switch is not None:
            self.vsync_switch(self.vsync)
        self.sandbox.say("vsync on: the frame rate follows your screen" if self.vsync else
                         f"vsync off: up to {MAX_FPS} fps")

    def count_frame(self):
        now = time.perf_counter()
        if self.fps_since is None:
            self.fps_since, self.fps_frames = now, 0
            return
        self.fps_frames += 1
        if now - self.fps_since >= FPS_WINDOW_S:
            self.fps = self.fps_frames / (now - self.fps_since)
            self.fps_since, self.fps_frames = now, 0

    def zoom(self, dy):
        self.camera.zoom(dy, self.camera_gap() if self.camera.free else None)

    def on_button(self, button, pressed, cursor):
        if button == glfw.MOUSE_BUTTON_LEFT:
            xy = self.to_framebuffer(cursor)
            if pressed and self.ui.press(xy):
                return
            if not pressed and self.ui.captured:
                name = self.ui.release(xy)
                if name is not None:
                    self.run_ui_action(name)
                return
        action = glfw.PRESS if pressed else glfw.RELEASE
        if self.sandbox.on_mouse_button(button, action, 0, (float(cursor[0]), float(cursor[1]))):
            self.clicked_body()

    def on_key(self, key, mods, repeat):
        if self.sandbox.on_key(key, glfw.REPEAT if repeat else glfw.PRESS, mods):
            self.sync_focus()
            return True
        if key == glfw.KEY_LEFT_BRACKET:
            self.renderer.scale_demo_near(0.5)
        elif key == glfw.KEY_RIGHT_BRACKET:
            self.renderer.scale_demo_near(2.0)
        elif key not in ENGINE_KEYS.values():
            return False
        elif repeat:
            return True
        elif key == glfw.KEY_G:
            self.renderer.toggle_gamma()
        elif key == glfw.KEY_L:
            self.renderer.toggle_falloff()
        elif key == glfw.KEY_O:
            self.renderer.cycle_ring_boost()
        elif key == glfw.KEY_P:
            what = "orbit rings and the Einstein ring" if self.has_black_hole() else "orbit rings"
            self.sandbox.say(f"{what} {'on' if self.orbits.toggle() else 'off'}")
        elif key == glfw.KEY_R:
            self.request_restart("R key")
        elif key == glfw.KEY_F:
            state = "on" if self.renderer.toggle_star_fx() else "off"
            self.sandbox.say(f"the Sun's live surface, spots and flares {state}")
        elif key == glfw.KEY_U:
            self.toggle_small_moons()
        elif key == glfw.KEY_Z:
            self.toggle_depth_demo()
        return True

    def toggle_depth_demo(self):
        target = self.sandbox.index_of.get(SHELL_BODY)
        if not self.renderer.depth_demo:
            if target is None:
                log.warning("the depth demo needs %s, which is not in the scene", SHELL_BODY)
                self.sandbox.say(f"the depth demo needs {SHELL_BODY}, which is not in the scene")
                return
            if self.sandbox.selected != target:
                log.info("depth demo: selecting %s, the body that holds the hidden sphere", SHELL_BODY)
                self.sandbox.select(target, "depth demo")
                self.camera.focus(self.scene.bodies[target])
        self.renderer.toggle_depth_demo()

    def update(self, dt):
        self.clock += max(float(dt), 0.0)
        if self.restart_until is not None and self.clock > self.restart_until:
            self.restart_until = None
            log.info("restart not confirmed within %.0f s; nothing changed", RESTART_CONFIRM_S)
            self.sandbox.say("restart not confirmed; nothing changed")
        self.camera.update(dt)
        sim_dt = self.sandbox.frame(dt)
        self.fix_horizons()
        self.swallow(float(sim_dt or 0.0))
        if len(self.sandbox.local) != len(self.scene.bodies):
            self.rebuild_scene("body counts differ")
        self.scene.sync(self.sandbox.local, self.physics.local_velocities(), self.sandbox.world)
        self.sync_focus()
        if self.camera.keep_outside():
            self.queue_events([f"{self.camera.body.name} grew past the camera, so the view moved back; scroll to zoom out"])
        self.watch_frame_time(dt)

    def watch_frame_time(self, dt):
        now = time.perf_counter()
        if dt >= SLOW_FRAME_S and self.frames > 1:
            self.slow_frames += 1
            if now - self.last_slow_log >= SLOW_FRAME_LOG_GAP_S:
                self.last_slow_log = now
                log.warning("slow frame: %.0f ms or more (frame %d, %d bodies, time %s, focus %s)", dt * 1000.0,
                            self.frames, len(self.scene.bodies), self.sandbox.time.speed_text(),
                            self.camera.body.name)
        if now - self.last_stats >= STATS_EVERY_S:
            log.debug("after %.0f s: %d frames, %d slow, %d spheres, %d icons and %d orbit segments in the last "
                      "frame, date %s", now - self.started, self.frames, self.slow_frames,
                      self.renderer.spheres_drawn, self.renderer.icons_drawn, self.renderer.lines_drawn // 2,
                      self.sandbox.time.date_text())
            self.last_stats = now

    def toggle_small_moons(self):
        self.show_small = not self.show_small
        count = sum(1 for body in self.scene.bodies if body.kind == "moon" and not body.has_size)
        log.info("small moons (%d with no measured size) %s", count, "shown" if self.show_small else "hidden")
        self.sandbox.say(f"{count} small moons with no measured size {'shown' if self.show_small else 'hidden'}"
                         f"{'' if self.show_small else ' (still simulated; Tab or U shows them)'}")

    def scene_arrays(self):
        key = (self.scene.version, id(self.sandbox), len(self.sandbox.kinds))
        if getattr(self, "_arrays_key", None) != key:
            bodies = self.scene.bodies
            kinds = np.array(self.sandbox.kinds, dtype=object)
            self._arrays = {
                "kinds": kinds,
                "small": np.array([body.kind == "moon" and not body.has_size for body in bodies], dtype=bool),
                "always": np.isin(kinds, ALWAYS_SHOWN),
                "colours": np.array([body.dot_color for body in bodies], dtype=float).reshape(-1, 3),
            }
            self._arrays_key = key
        return self._arrays

    def view_masks(self):
        arrays = self.scene_arrays()
        kinds, small = arrays["kinds"], arrays["small"]
        parent = np.asarray(self.sandbox.parent_idx, dtype=int)
        n = len(kinds)
        system = np.zeros(n, dtype=bool)
        i = self.sandbox.selected
        if 0 <= i < n:
            system |= parent == i
            if kinds[i] == "moon" and parent[i] >= 0:
                system[parent[i]] = True
                system |= parent == parent[i]
            if not self.show_small:
                system &= ~small
            system[i] = True
        shown = arrays["always"] | system
        return shown, shown & (parent >= 0)

    def orbit_lines(self, rings):
        arrays = self.scene_arrays()
        return self.orbits.geometry(
            rings, self.physics.parent, self.sandbox.local, self.physics.local_velocities(), self.physics.gm,
            self.scene.positions(), arrays["colours"], self.sandbox.kinds, arrays["small"], self.sandbox.selected,
            self.sandbox.names)

    def prepare_view(self, ui_scale):
        self.renderer.ui_scale = ui_scale
        self.renderer.icon_mask = None
        self.renderer.orbit_lines = None
        self.renderer.hole_marks = self.orbits.enabled
        n = len(self.scene.bodies)
        if len(self.sandbox.names) != n or len(self.physics.gm) != n or len(self.physics.parent) != n:
            log.debug("view masks skipped this frame: %d scene bodies, %d sandbox bodies, %d physics bodies", n,
                      len(self.sandbox.names), len(self.physics.gm))
            return
        icons, rings = self.view_masks()
        self.renderer.icon_mask = icons
        if self.orbits.enabled:
            self.renderer.orbit_lines = self.orbit_lines(rings)

    def draw(self, fb_size, win_size=None, ui_scale=1.0):
        width, height = int(fb_size[0]), int(fb_size[1])
        if width <= 0 or height <= 0:
            return False
        self.fb_size = (width, height)
        self.win_size = tuple(win_size) if win_size is not None else (width, height)
        self.prepare_view(ui_scale)
        self.renderer.fx_time = self.clock
        self.update_sun()
        self.show_event()
        self.renderer.draw(self.scene, self.camera, self.sandbox.time.t, (width, height))
        visible = self.renderer.visible
        self.sandbox.drawn = visible if len(visible) == len(self.sandbox.names) else None
        self.sandbox.ui_scale = ui_scale
        self.sandbox.draw(self.camera.world_view(), self.renderer.proj, (width, height), self.win_size, self.ctx)
        self.ui.restart_armed = self.restart_armed()
        self.count_frame()
        self.ui.fps = self.fps
        self.ui.vsync = self.vsync
        self.ui.formula = self.hole_caption()
        self.ui.hole_labels = self.renderer.hole_labels
        self.ui.draw(self.ctx, self.sandbox, width, height)
        if self.ui.failed and self.sandbox.ui_panels:
            self.sandbox.ui_panels = False
        self.frames += 1
        if self.frames == 1 or self.frames % GL_CHECK_EVERY == 0:
            self.check_gl()
        return True

    def update_sun(self):
        when = solar.when_from(self.sandbox.time.start, self.sandbox.time.t)
        sun = self.scene.get("Sun")
        if not self.renderer.star_fx or sun is None or sun.kind != "star":
            self.renderer.set_solar([], (0.0, 0.0, 0.0, 0.0))
            self.renderer.cmes = []
            self.activity.previous = when
            return
        earth = self.scene.get("Earth")
        toward = earth.world if earth is not None else None
        try:
            spots = self.sunspots.spots(when)
            flare, cmes, said = self.activity.step(when, self.clock, sun.world, toward, sun.axis(),
                                                   sun.orientation(self.sandbox.time.t)[:3, :3].T)
        except Exception:
            log.exception("solar activity failed at %s; the Sun is drawn plain from now on", when)
            self.renderer.star_fx = False
            return
        self.queue_events(said)
        self.renderer.set_solar(spots, flare)
        self.renderer.cmes = cmes

    def queue_events(self, said):
        self.events.extend(said)
        dropped = len(self.events) - EVENT_QUEUE
        for _ in range(max(dropped, 0)):
            log.debug("not shown on screen at this speed (it is in the log above): %s", self.events.popleft())

    def show_event(self):
        box = self.sandbox
        if not self.events or self.clock < self.event_until:
            return
        if box.message and box.clock < box.message_until and box.message != self.event_text:
            return
        self.event_text = self.events.popleft()
        self.event_until = self.clock + EVENT_MESSAGE_S
        box.say(self.event_text)

    def check_gl(self):
        error = self.ctx.error
        if error != "GL_NO_ERROR":
            self.gl_errors += 1
            log.error("OpenGL reported %s by frame %d (focus %s, %d spheres, %d icons, depth demo %s)", error,
                      self.frames, self.camera.body.name if self.camera.body else "none", self.renderer.spheres_drawn,
                      self.renderer.icons_drawn, "on" if self.renderer.depth_demo else "off")
        return error

    def title(self):
        status = self.renderer.status(self.camera, False)
        if self.renderer.depth_demo:
            return f"{TITLE} | {status} | {self.sandbox.title_part()}"
        return f"{TITLE} | {self.sandbox.title_part()} | {status}"

    def summary(self):
        seconds = max(time.perf_counter() - self.started, 1e-9)
        return (f"{self.frames} frames in {seconds:.1f} s ({self.frames / seconds:.1f} per second), "
                f"{self.slow_frames} slow, {self.gl_errors} OpenGL errors, {len(self.scene.bodies)} bodies, "
                f"ended at {self.sandbox.time.date_text()}")


class Window(App):
    def __init__(self, max_frames=None, fps=MAX_FPS, vsync=False):
        super().__init__(TITLE)
        self.frame_s = 1.0 / fps if fps else 0.0
        self.next_frame = None
        if vsync:
            log.info("frame rate: vsync on (the course default), so it follows the screen's refresh rate")
        else:
            glfw.swap_interval(0)
            log.info("frame rate: vsync off, %s", f"capped at {fps} fps" if fps else "no cap")
        renderer = self.ctx.info["GL_RENDERER"]
        log.info("OpenGL %s on %s", self.ctx.info["GL_VERSION"], renderer)
        hint = graphics_hint(renderer)
        if hint:
            log.warning(hint)
        self.max_frames = max_frames
        self.check_framebuffer()
        self.explorer = Explorer(self.ctx)
        self.explorer.vsync = vsync
        self.explorer.vsync_switch = self.set_vsync
        self.ui_scale = None

    def check_framebuffer(self):
        try:
            depth_bits = int(GL.glGetFramebufferAttachmentParameteriv(
                GL.GL_FRAMEBUFFER, GL.GL_DEPTH, GL.GL_FRAMEBUFFER_ATTACHMENT_DEPTH_SIZE))
            samples = int(GL.glGetIntegerv(GL.GL_SAMPLES))
        except Exception as error:
            log.warning("could not read the window's depth buffer size: %s", error)
            return
        log.info("window depth buffer: %d bits, %d samples", depth_bits, samples)
        if depth_bits != DEPTH_BITS:
            log.warning("the depth-step formula assumes %d bits but this window has %d", DEPTH_BITS, depth_bits)

    def on_cursor(self, x, y, dx, dy):
        self.explorer.hover(x, y)
        if glfw.MOUSE_BUTTON_LEFT in self.buttons:
            self.explorer.drag(dx, dy)
        elif glfw.MOUSE_BUTTON_RIGHT in self.buttons:
            self.explorer.look(dx, dy)

    def on_scroll(self, dy):
        self.explorer.zoom(dy)

    def on_button(self, button, pressed):
        self.explorer.on_button(button, pressed, self.mouse)

    def on_key(self, key, mods, repeat):
        self.explorer.on_key(key, mods, repeat)

    def update(self, dt):
        self.explorer.fly(self.keys, dt)
        self.explorer.update(dt)

    def content_scale(self):
        try:
            scale = float(max(glfw.get_window_content_scale(self.win)))
        except Exception:
            scale = 1.0
            if self.ui_scale is None:
                log.exception("could not read the window's content scale; icons are drawn at 1x")
        scale = min(max(scale, 1.0), MAX_UI_SCALE)
        if scale != self.ui_scale:
            log.info("window content scale %.2f: icons and the glow are drawn at %.2fx", scale, scale)
            self.ui_scale = scale
        return scale

    def draw(self):
        try:
            self.draw_frame()
        finally:
            self.pace()

    def set_vsync(self, on):
        try:
            glfw.swap_interval(1 if on else 0)
            log.info("vsync %s", "on: the frame rate follows the screen" if on else f"off: capped at {MAX_FPS} fps")
        except Exception:
            log.exception("could not switch vsync %s", "on" if on else "off")

    def pace(self):
        if self.frame_s <= 0.0:
            return
        now = glfw.get_time()
        if self.next_frame is None or now > self.next_frame + self.frame_s:
            self.next_frame = now + self.frame_s
            return
        wait = self.next_frame - now
        if wait > PACE_SPIN_S:
            time.sleep(wait - PACE_SPIN_S)
        while glfw.get_time() < self.next_frame:
            pass
        self.next_frame += self.frame_s

    def draw_frame(self):
        if not self.explorer.draw(self.fb_size, self.win_size, self.content_scale()):
            return
        self.set_title(self.explorer.title())
        if self.max_frames is not None and self.explorer.frames >= self.max_frames:
            log.info("frame limit of %d reached, closing", self.max_frames)
            glfw.set_window_should_close(self.win, True)


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description=TITLE)
    parser.add_argument("--frames", type=int, default=None, metavar="N",
                        help="close the window after N frames (used by run_report.py)")
    parser.add_argument("--fps", type=int, default=MAX_FPS, metavar="N",
                        help=f"most frames per second (default {MAX_FPS}; 0 for no cap)")
    parser.add_argument("--vsync", action="store_true",
                        help="keep the course's vsync, so the frame rate follows the screen")
    parser.add_argument("--log", type=Path, default=LOG_PATH, metavar="FILE",
                        help=f"log file to write (default {LOG_PATH.name} next to main.py; run_report.py uses its own)")
    args = parser.parse_args(argv)
    if args.frames is not None and args.frames < 1:
        parser.error("--frames must be 1 or more")
    if args.fps < 0:
        parser.error("--fps must be 0 or more")
    return args


def main(argv=None):
    args = parse_args(argv)
    setup_logging(args.log)
    log.info("starting, log file %s", log_file)
    log_versions()
    window = None
    try:
        window = Window(max_frames=args.frames, fps=args.fps, vsync=args.vsync)
        window.run()
    except Exception:
        log.exception("the program stopped because of an error")
        if window is not None and getattr(window, "explorer", None) is not None:
            log.info("before the error: %s", window.explorer.summary())
        return 1
    log.info("window closed: %s", window.explorer.summary())
    return 0


if __name__ == "__main__":
    sys.exit(main())
