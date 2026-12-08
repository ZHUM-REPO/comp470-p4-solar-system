import logging
import math
import threading
import time

import moderngl
import numpy as np

import assets
import blackhole
import holeview
from blackhole import C_KM_S, C_SOURCE, LENS_SOURCE, LIMB_BENDING_ARCSEC, LIMB_BENDING_SOURCE
from assets import EARTH_CORE_RADIUS_KM, SHARP, SHARP_WIDTH, SHELL_BODY, shadow_bands, shape_path, sharp_path, texture_path
from common import Orbit, look_at, perspective, scale, setu, translate
from shading import (MAX_SPOTS, Textured, cap_mesh, load_glb, load_image, load_stl, mean_reflectance, ring_mesh,
                     textured_sphere)
from sky import Sky
from trails import LineRenderer

log = logging.getLogger(__name__)

FOV = 50.0
DEPTH_BITS = 24
STRIPES = 8
STRIPE_SHADE = 0.82
SHELL_COLOR = (1.0, 0.0, 1.0)
NIGHT = 0.0
ZOOM_STEP = 0.5
ZOOM_EASE_S = 0.1
ZOOM_SNAP = 1e-4
MAX_DISTANCE = 1.0e11
NEAR_FRACTION = 0.5
MIN_DEMO_NEAR_KM = 1e-6
MAX_DEMO_NEAR_KM = 1e12
FAR_KM = 1.0e12
BACKGROUND = (0.0, 0.0, 0.0)
SPHERE_LAT = 64
SPHERE_LON = 128
RING_SEGMENTS = 360
RING_BOOSTS = (1.0, 100.0, 10000.0)
DISPLAY_GAMMA = 2.2
ICON_PX = {"star": 14.0, "black hole": 14.0, "planet": 11.0, "asteroid": 8.0, "moon": 7.0}
ICON_ORDER = ("moon", "asteroid", "planet", "black hole", "star")
ICON_RIM_PX = 1.5
ICON_RIM_MIX = 0.65
ICON_RIM_COLOR = (0.95, 0.95, 0.95)
SELECTED_RIM_COLOR = (1.0, 1.0, 0.6)
GLOW_MIN_PX = 56.0
GLOW_DISC_FACTOR = 2.5
GLOW_COLOR = (1.0, 0.86, 0.6)
GLOW_STRENGTH = 1.0
GLOW_FLICKER = ((0.04, 1.3, 0.0), (0.03, 2.9, 1.1), (0.02, 5.3, 2.3))
GLOW_FLARE_BOOST = 1.6
FINE_SPHERE_LAT = 256
FINE_SPHERE_LON = 512
FINE_SPHERE_PX = 1500.0
SHARP_PX = 300.0
SHARP_KEEP = 2
BLACK_HOLE_ICON = (0.62, 0.52, 0.95)
BLACK_HOLE_SOURCE = blackhole.HORIZON_SOURCE
HOLE_VIEW_RADII = 16.0
NO_SPOTS = np.zeros((MAX_SPOTS, 4))
CME_COLOR = (0.62, 0.78, 1.0)
CME_LAYERS = ((1.0, 1.0, 0.5), (0.985, 0.7, 0.4), (0.97, 0.4, 0.35))
SIZED_VIEW_RADII = 4.0
UNSIZED_VIEW_FRACTION = 0.02
UNSIZED_VIEW_MIN_KM = 1000.0
MIN_VIEW_RADII = 1.2
MAX_PITCH = 1.5
LOOK_RATE = 0.008
FLY_RATE = 1.0
FLY_FAST = 4.0
FLY_MIN_GAP_KM = 0.5
FLY_MAX_DT = 0.1
STATS_EVERY = 300

ICON_VERTEX_SHADER = """
#version 330
uniform mat4 u_mvp;
in vec3 in_pos;
in vec3 in_fill;
in vec3 in_rim;
in float in_size;
out vec3 v_fill;
out vec3 v_rim;
out float v_size;
void main() {
    gl_Position = u_mvp * vec4(in_pos, 1.0);
    gl_PointSize = in_size;
    v_fill = in_fill;
    v_rim = in_rim;
    v_size = in_size;
}
"""

ICON_FRAGMENT_SHADER = """
#version 330
uniform float u_rim_px;
in vec3 v_fill;
in vec3 v_rim;
in float v_size;
out vec4 f_col;
void main() {
    float radius = 0.5 * v_size;
    float r = length(gl_PointCoord - vec2(0.5)) * v_size;
    float alpha = clamp(radius - r, 0.0, 1.0);
    if (alpha <= 0.0) {
        discard;
    }
    float rim = clamp(r - (radius - u_rim_px) + 0.5, 0.0, 1.0);
    f_col = vec4(mix(v_fill, v_rim, rim), alpha);
}
"""

GLOW_VERTEX_SHADER = """
#version 330
uniform vec2 u_center;
uniform vec2 u_radius;
out vec2 v_q;
void main() {
    vec2 corner = vec2(float(gl_VertexID & 1), float((gl_VertexID >> 1) & 1)) * 2.0 - 1.0;
    v_q = corner;
    gl_Position = vec4(u_center + corner * u_radius, 0.0, 1.0);
}
"""

GLOW_FRAGMENT_SHADER = """
#version 330
uniform vec3 u_color;
uniform float u_strength;
uniform float u_time;
uniform float u_disc;
uniform int u_fx;
uniform vec3 u_flare;
in vec2 v_q;
out vec4 f_col;

float h1(float n) {
    return fract(sin(n * 91.345) * 43758.5453);
}

float n1(float x) {
    float i = floor(x);
    float f = fract(x);
    f = f * f * (3.0 - 2.0 * f);
    return mix(h1(i), h1(i + 1.0), f);
}

void main() {
    float q = length(v_q);
    if (q >= 1.0) {
        discard;
    }
    float fall = 1.0 - q;
    vec3 col = u_color * u_strength * fall * fall * (0.35 + 0.65 * exp(-8.0 * q * q));
    if (u_fx == 1 && u_disc > 0.0) {
        float ang = atan(v_q.y, v_q.x);
        float above = max(q - u_disc, 0.0);
        float turn = ang / 6.2832 + 0.5;
        float streak = 0.6 * n1(turn * 18.0 + 0.04 * u_time) + 0.4 * n1(turn * 47.0 - 0.07 * u_time);
        float corona = exp(-above / max(0.32 * u_disc, 0.01)) * (0.45 + 1.1 * streak * streak);
        col += u_color * u_strength * 0.85 * corona * fall * step(0.985 * u_disc, q);
        for (int i = 0; i < 9; i++) {
            float fi = float(i);
            float life = 8.0 + 7.0 * h1(fi + 3.1);
            float clock = u_time + life * h1(fi + 7.7);
            float age = fract(clock / life);
            float cycle = floor(clock / life);
            float centre = 6.2832 * h1(fi * 13.1 + cycle * 1.37);
            float halfw = 0.035 + 0.06 * h1(fi * 5.3 + cycle);
            float rise = u_disc * (0.025 + 0.07 * h1(fi * 2.9 + cycle)) * smoothstep(0.0, 0.45, age);
            float fade = smoothstep(0.0, 0.2, age) * (1.0 - smoothstep(0.65, 1.0, age));
            float s = atan(sin(ang - centre), cos(ang - centre)) / halfw;
            if (abs(s) < 1.0) {
                float arch = u_disc + rise * sqrt(1.0 - s * s);
                float thick = 0.0012 + 0.0035 * u_disc;
                float d = (q - arch) / thick;
                float strand = 0.55 + 0.45 * n1(s * 7.0 + fi * 3.3 + 0.3 * u_time);
                col += vec3(1.0, 0.33, 0.24) * fade * strand * step(u_disc, q) * (1.1 * exp(-d * d) + 0.25 * exp(-0.06 * d * d));
            }
        }
        if (u_flare.z > 0.0) {
            float a = acos(clamp(dot(v_q / max(q, 1e-6), u_flare.xy), -1.0, 1.0));
            col += vec3(1.0, 0.9, 0.75) * u_flare.z * 2.2 * exp(-pow(a / 0.3, 2.0))
                * exp(-above / max(0.6 * u_disc, 0.01)) * step(0.985 * u_disc, q);
        }
    }
    f_col = vec4(col, 1.0);
}
"""


def up_to(direction):
    d = np.asarray(direction, dtype=float)
    d = d / np.linalg.norm(d)
    up = np.array([0.0, 1.0, 0.0])
    axis = np.cross(up, d)
    s, c = float(np.linalg.norm(axis)), float(up @ d)
    turn = np.eye(4)
    if s < 1e-12:
        if c < 0.0:
            turn[1, 1] = turn[2, 2] = -1.0
        return turn
    k = axis / s
    K = np.array([[0.0, -k[2], k[1]], [k[2], 0.0, -k[0]], [-k[1], k[0], 0.0]])
    turn[:3, :3] = np.eye(3) + s * K + (1.0 - c) * (K @ K)
    return turn


def depth_step(distance, near, bits=DEPTH_BITS):
    return distance * distance / (near * 2.0 ** bits)


def striped_sphere(stripes=STRIPES, nlat=SPHERE_LAT, nlon=SPHERE_LON):
    positions, normals, uv, triangles = textured_sphere(nlat, nlon)
    column = np.tile(np.arange(len(triangles) // 2) % nlon, 2)
    band = column * stripes // nlon % 2
    return (positions, normals, uv, triangles[band == 0]), (positions, normals, uv, triangles[band == 1])


def direction(yaw, pitch):
    cp = math.cos(pitch)
    return np.array([cp * math.sin(yaw), math.sin(pitch), cp * math.cos(yaw)])


def angles_of(vector):
    x, y, z = (float(v) for v in vector)
    return math.atan2(x, z), math.atan2(y, math.hypot(x, z))


class FocusCamera:
    def __init__(self, yaw=0.6, pitch=0.4):
        self.orbit = Orbit(dist=1.0, yaw=yaw, pitch=pitch)
        self.body = None
        self.target_dist = self.orbit.dist
        self.last_dist = self.orbit.dist
        self.free = False
        self.free_eye = np.zeros(3)
        self.look_yaw = yaw
        self.look_pitch = pitch
        self.dolly = 0.0

    def radius(self):
        if self.body is None or not self.body.has_size:
            return 1.0
        return self.body.radius_eq

    def min_distance(self):
        return MIN_VIEW_RADII * self.radius()

    def distance(self):
        return float(np.linalg.norm(self.eye()))

    def face(self, offset):
        offset = np.asarray(offset, dtype=float)
        length = float(np.linalg.norm(offset))
        if length > 0.0 and math.isfinite(length):
            yaw, pitch = angles_of(offset)
            self.orbit.yaw, self.orbit.pitch = yaw, float(np.clip(pitch, -MAX_PITCH, MAX_PITCH))
        else:
            length = self.min_distance()
        self.orbit.dist = float(np.clip(length, self.min_distance(), MAX_DISTANCE))
        self.target_dist = self.last_dist = self.orbit.dist
        self.free = False
        self.dolly = 0.0

    def retarget(self, body):
        if self.body is None:
            self.focus(body)
            return
        where = np.asarray(self.origin(), dtype=float) + self.eye()
        before = self.body.name
        self.body = body
        self.face(where - np.asarray(body.world, dtype=float))
        log.info("camera turned from %s to %s and stays where it was, %.6g km from it", before, body.name,
                 self.orbit.dist)

    def go_free(self):
        if self.free:
            return False
        self.free_eye = self.orbit.eye().astype(float)
        self.look_yaw, self.look_pitch = self.orbit.yaw, self.orbit.pitch
        self.free = True
        self.dolly = 0.0
        log.info("camera in free roam, %.6g km from %s", float(np.linalg.norm(self.free_eye)),
                 self.body.name if self.body is not None else "the origin")
        return True

    def go_orbit(self):
        if not self.free:
            return False
        self.face(self.free_eye)
        log.info("camera back to circling %s, %.6g km from it", self.body.name if self.body is not None else
                 "the origin", self.orbit.dist)
        return True

    def axes(self):
        rows = np.asarray(self.view(), dtype=float)[:3, :3]
        return rows[0], rows[1], -rows[2]

    def look(self, dx, dy):
        entered = self.go_free()
        self.look_yaw -= float(dx) * LOOK_RATE
        self.look_pitch = float(np.clip(self.look_pitch + float(dy) * LOOK_RATE, -MAX_PITCH, MAX_PITCH))
        return entered

    def fly(self, move, dt, gap, fast=False):
        move = np.asarray(move, dtype=float)
        if not move.any():
            return False
        entered = self.go_free()
        right, up, forward = self.axes()
        way = move[0] * right + move[1] * up + move[2] * forward
        length = float(np.linalg.norm(way))
        if length == 0.0:
            return entered
        speed = max(float(gap), FLY_MIN_GAP_KM) * FLY_RATE * (FLY_FAST if fast else 1.0)
        self.free_eye = self.free_eye + way / length * speed * min(max(float(dt), 0.0), FLY_MAX_DT)
        self.hold_off()
        return entered

    def hold_off(self):
        floor = min(self.min_distance(), MAX_DISTANCE)
        length = float(np.linalg.norm(self.free_eye))
        if length > MAX_DISTANCE:
            self.free_eye = self.free_eye * (MAX_DISTANCE / length)
        elif length < floor:
            if length > 0.0:
                self.free_eye = self.free_eye * (floor / length)
            else:
                self.free_eye = direction(self.look_yaw, self.look_pitch) * floor

    def focus(self, body, distance_radii=None):
        self.body = body
        self.free = False
        self.dolly = 0.0
        if distance_radii is None:
            distance_radii = HOLE_VIEW_RADII if body.kind == "black hole" else SIZED_VIEW_RADII
        if body.has_size:
            wanted = distance_radii * body.radius_eq
        else:
            wanted = max(UNSIZED_VIEW_FRACTION * float(np.linalg.norm(body.local)), UNSIZED_VIEW_MIN_KM)
        self.orbit.dist = float(np.clip(wanted, self.min_distance(), MAX_DISTANCE))
        self.target_dist = self.last_dist = self.orbit.dist
        log.info("camera focus on %s, %.6g km from its centre", body.name, self.orbit.dist)

    def look_from(self, distance, yaw=None, pitch=None):
        if yaw is not None:
            self.orbit.yaw = float(yaw)
        if pitch is not None:
            self.orbit.pitch = float(np.clip(pitch, -MAX_PITCH, MAX_PITCH))
        self.free = False
        self.dolly = 0.0
        self.orbit.dist = float(np.clip(distance, self.min_distance(), MAX_DISTANCE))
        self.target_dist = self.last_dist = self.orbit.dist
        log.info("camera %.6g km from %s, yaw %.3f rad, pitch %.3f rad", self.orbit.dist,
                 self.body.name if self.body is not None else "the origin", self.orbit.yaw, self.orbit.pitch)

    def drag(self, dx, dy):
        self.go_orbit()
        self.orbit.drag(dx, dy)

    def zoom(self, dy, gap=None):
        if self.free:
            scale_km = self.distance() if gap is None else max(float(gap), FLY_MIN_GAP_KM)
            self.dolly += scale_km * (1.0 - ZOOM_STEP ** float(dy))
            return
        self.adopt_outside_change()
        self.target_dist = float(np.clip(self.target_dist * ZOOM_STEP ** float(dy), self.min_distance(),
                                         MAX_DISTANCE))

    def update(self, dt):
        if self.free:
            if self.dolly != 0.0:
                part = self.dolly * (1.0 - math.exp(-max(float(dt), 0.0) / ZOOM_EASE_S))
                if abs(self.dolly - part) <= ZOOM_SNAP * max(self.distance(), 1.0):
                    part = self.dolly
                self.free_eye = self.free_eye + self.axes()[2] * part
                self.dolly -= part
                self.hold_off()
            return
        self.adopt_outside_change()
        target = float(np.clip(self.target_dist, self.min_distance(), MAX_DISTANCE))
        self.target_dist = target
        current = self.orbit.dist
        if current != target and current > 0.0:
            gap = math.log(target / current)
            if abs(gap) < ZOOM_SNAP:
                self.orbit.dist = target
            else:
                self.orbit.dist = current * math.exp(gap * (1.0 - math.exp(-max(float(dt), 0.0) / ZOOM_EASE_S)))
        self.last_dist = self.orbit.dist

    def adopt_outside_change(self):
        if self.orbit.dist != self.last_dist:
            self.target_dist = self.last_dist = self.orbit.dist

    def keep_outside(self):
        floor = min(self.min_distance(), MAX_DISTANCE)
        if self.body is None or self.distance() >= floor:
            return False
        log.info("camera moved back from %.6g km to %.6g km: %s has grown, and that is as close as the view goes",
                 self.distance(), floor, self.body.name)
        if self.free:
            self.hold_off()
            self.dolly = 0.0
            return True
        self.orbit.dist = floor
        self.target_dist = max(self.target_dist, floor)
        self.last_dist = floor
        return True

    def origin(self):
        return self.body.world if self.body is not None else np.zeros(3)

    def eye(self):
        if self.free:
            return self.free_eye.copy()
        return self.orbit.eye()

    def view(self):
        if self.free:
            key = (True, float(self.free_eye[0]), float(self.free_eye[1]), float(self.free_eye[2]), self.look_yaw,
                   self.look_pitch)
        else:
            target = self.orbit.target
            key = (False, self.orbit.dist, self.orbit.yaw, self.orbit.pitch, float(target[0]), float(target[1]),
                   float(target[2]))
        cached = getattr(self, "_view", None)
        if cached is None or cached[0] != key:
            if self.free:
                matrix = look_at(self.free_eye, self.free_eye - direction(self.look_yaw, self.look_pitch))
            else:
                matrix = self.orbit.view()
            cached = (key, matrix)
            self._view = cached
        return cached[1].copy()

    def world_view(self):
        view = np.array(self.view(), dtype=np.float64)
        view[:3, 3] -= view[:3, :3] @ np.asarray(self.origin(), dtype=np.float64)
        return view


def max_texture_size(ctx):
    try:
        return min(int(ctx.info["GL_MAX_TEXTURE_SIZE"]), SHARP_WIDTH)
    except Exception:
        log.exception("could not read GL_MAX_TEXTURE_SIZE; sharp maps limited to 4096 pixels wide")
        return 4096


class SharpMaps:
    def __init__(self, make_texture, max_width=SHARP_WIDTH, keep=SHARP_KEEP):
        self.make_texture = make_texture
        self.max_width = max_width
        self.keep = keep
        self.ready = {}
        self.jobs = {}
        self.wanted = {}
        self.failed = set()
        self.frame = 0
        log.info("sharp maps for %s load when a body is over %g px in radius on screen, up to %d px wide, %d kept",
                 ", ".join(SHARP), SHARP_PX, self.max_width, self.keep)

    def texture(self, name, px):
        if px >= SHARP_PX:
            self.wanted[name] = self.frame
            if name in SHARP and name not in self.ready and name not in self.jobs and name not in self.failed:
                self.start(name, px)
        return self.ready.get(name)

    def start(self, name, px):
        path = sharp_path(name)
        job = {"path": path}

        def work():
            began = time.perf_counter()
            try:
                job["image"] = load_image(path, self.max_width)
            except Exception as error:
                log.exception("%s: could not read its sharp map %s", name, path)
                job["error"] = error
            job["seconds"] = time.perf_counter() - began
            job["done"] = True

        self.jobs[name] = job
        log.info("%s is %.0f px in radius on screen: reading its sharp map %s in the background", name, px, path.name)
        threading.Thread(target=work, name=f"sharp map {name}", daemon=True).start()

    def tick(self):
        self.frame += 1
        for name in [name for name, job in self.jobs.items() if job.get("done")]:
            job = self.jobs.pop(name)
            if "error" in job:
                self.failed.add(name)
                log.error("%s keeps its normal map: its sharp map could not be read (%s)", name, job["error"])
                continue
            began = time.perf_counter()
            try:
                self.ready[name] = self.make_texture(job["image"])
            except Exception:
                self.failed.add(name)
                log.exception("%s keeps its normal map: its sharp map could not be uploaded", name)
                continue
            log.info("%s: sharp map %s in use, %dx%d (read in %.2f s, uploaded in %.2f s)", name, job["path"].name,
                     *job["image"].size, job["seconds"], time.perf_counter() - began)
            self.trim()

    def trim(self):
        while len(self.ready) > self.keep:
            oldest = min(self.ready, key=lambda key: self.wanted.get(key, -1))
            self.ready.pop(oldest).release()
            log.info("%s: sharp map released to keep only the %d most recently needed", oldest, self.keep)

    def release(self):
        for texture in self.ready.values():
            texture.release()
        self.ready.clear()

class Renderer:
    def __init__(self, ctx):
        self.ctx = ctx
        self.textured = Textured(ctx)
        self.sharp = SharpMaps(self.textured.texture, max_texture_size(ctx))
        self.icon_prog = ctx.program(vertex_shader=ICON_VERTEX_SHADER, fragment_shader=ICON_FRAGMENT_SHADER)
        self.glow_prog = ctx.program(vertex_shader=GLOW_VERTEX_SHADER, fragment_shader=GLOW_FRAGMENT_SHADER)
        self.glow_vao = ctx.vertex_array(self.glow_prog, [])
        self.lines = LineRenderer(ctx)
        self.sphere = self.textured.mesh(textured_sphere(SPHERE_LAT, SPHERE_LON))
        self.fine = None
        self.px_per_radian = 1.0
        self.frame_t = 0.0
        light_half, dark_half = striped_sphere()
        self.halves = (self.textured.mesh(light_half), self.textured.mesh(dark_half))
        self.textures = {}
        self.gains = {}
        self.meshes = {}
        self.ring_meshes = {}
        self.failed = set()
        self.icon_vbo = None
        self.icon_vao = None
        self.icon_capacity = 0
        self._statics = (None, None)
        self.ui_scale = 1.0
        self.icon_mask = None
        self.visible = np.zeros(0, dtype=bool)
        self.orbit_lines = None
        self.hole_marks = True
        self.hole_labels = []
        self.glow_px = 0.0
        self.extras_failed = set()
        self.gamma = True
        self.falloff = True
        self.ring_boost_index = 0
        self.depth_demo = False
        self.demo_near = None
        self.demo_ready = False
        self.star_fx = True
        self.fx_time = 0.0
        self.spots = NO_SPOTS
        self.spot_count = 0
        self.flare = (0.0, 0.0, 0.0, 0.0)
        self.cmes = []
        self.caps = {}
        self.cmes_drawn = 0
        self.focus_distance = 1.0
        self.near = 1.0
        self.far = FAR_KM
        self.proj = np.eye(4)
        self.exposure_distance = 1.0
        self.spheres_drawn = 0
        self.sky = self.start_sky()
        self.icons_drawn = 0
        self.lines_drawn = 0
        self.frames = 0
        log.info("renderer ready: sphere of %d triangles, depth step for a %d-bit buffer, far plane fixed at %g km",
                 self.sphere.triangles, DEPTH_BITS, FAR_KM)

    def reset_view(self, reason):
        self.gamma = True
        self.falloff = True
        self.ring_boost_index = 0
        self.depth_demo = False
        self.demo_near = None
        self.demo_ready = False
        self.star_fx = True
        log.info("view settings back to the start (%s): gamma-correct lighting, inverse-square fall-off, rings x%g, "
                 "depth demo off, the Sun's live surface on", reason, self.ring_boost())

    def toggle_star_fx(self):
        self.star_fx = not self.star_fx
        log.info("the Sun's live surface, spots and flares %s", "on" if self.star_fx else "off")
        return self.star_fx

    def set_solar(self, spots, flare):
        count = min(len(spots), MAX_SPOTS)
        table = np.zeros((MAX_SPOTS, 4))
        if count:
            table[:count] = np.asarray(spots, dtype=float)[:count]
        self.spots, self.spot_count = table, count
        self.flare = tuple(float(v) for v in flare)

    def glow_gain(self):
        if not self.star_fx:
            return 1.0
        t = self.fx_time
        wobble = sum(amp * math.sin(rate * t + phase) for amp, rate, phase in GLOW_FLICKER)
        return 1.0 + wobble + GLOW_FLARE_BOOST * self.flare[3]

    def toggle_gamma(self):
        self.gamma = not self.gamma
        log.info("lighting switched to %s", "gamma-correct" if self.gamma else "naive")

    def toggle_falloff(self):
        self.falloff = not self.falloff
        log.info("sunlight %s", "falls off with the inverse square of distance, auto exposure on the focus"
                 if self.falloff else "is flat (no fall-off)")

    def cycle_ring_boost(self):
        self.ring_boost_index = (self.ring_boost_index + 1) % len(RING_BOOSTS)
        log.info("ring optical depth shown x%g", self.ring_boost())

    def ring_boost(self):
        return RING_BOOSTS[self.ring_boost_index]

    def toggle_depth_demo(self):
        self.depth_demo = not self.depth_demo
        self.demo_near = None
        self.demo_ready = False
        log.info("depth-precision demo %s: hidden sphere of %g km inside %s", "on" if self.depth_demo else "off",
                 EARTH_CORE_RADIUS_KM, SHELL_BODY)

    def scale_demo_near(self, factor):
        if not self.depth_demo or self.demo_near is None:
            log.info("near plane keys do nothing until the depth demo (Z) shows %s as a sphere", SHELL_BODY)
            return
        self.demo_near = float(np.clip(self.demo_near * factor, MIN_DEMO_NEAR_KM, MAX_DEMO_NEAR_KM))
        log.info("demo near plane set to %.6g km", self.demo_near)

    def demo_gap(self, body):
        return body.radius_eq - EARTH_CORE_RADIUS_KM

    def has_shell(self, body):
        return body is not None and body.name == SHELL_BODY and body.has_size and body.radius_eq > EARTH_CORE_RADIUS_KM

    def focus_step(self):
        return depth_step(self.focus_distance, self.near)

    def draw(self, scene, camera, t, size):
        width, height = size
        aspect = width / height
        origin = camera.origin()
        eye = camera.eye()
        view = camera.view()
        px_per_radian = 0.5 * height / math.tan(math.radians(FOV) / 2.0)
        self.px_per_radian = px_per_radian
        self.frame_t = t
        bodies = scene.bodies
        self.ctx.fbo.depth_mask = True
        self.ctx.clear(*BACKGROUND, 1.0)
        self.draw_sky(view, aspect, height, self.lens_for(scene, origin, eye, view))
        self.demo_ready = False
        if not bodies:
            self.spheres_drawn = self.icons_drawn = self.lines_drawn = 0
            self.visible = np.zeros(0, dtype=bool)
            self.proj = perspective(FOV, aspect, self.near, self.far)
            return
        statics = self.statics(scene)
        rel = scene.positions() - origin
        radii = statics["radius"]
        has_size = radii > 0.0
        distance = np.linalg.norm(rel - eye, axis=1)
        inside = has_size & (distance <= radii)
        apparent = radii / np.maximum(distance, 1e-300) * px_per_radian
        icon_radius = 0.5 * statics["icon_px"] * self.ui_scale
        is_sphere = has_size & ~inside & (apparent >= icon_radius)
        hidden = self.hidden_behind(rel, distance, is_sphere, radii, eye)
        is_icon = ~inside & ~is_sphere & ~hidden & self.icon_allowed(len(bodies))
        self.visible = (is_sphere | is_icon) & ~hidden
        spheres = [(float(distance[i]), bodies[i], rel[i]) for i in np.flatnonzero(is_sphere)]
        icons = np.flatnonzero(is_icon)
        self.set_planes(camera, spheres, distance, radii, inside, eye, aspect)
        self.draw_glow(scene, origin, eye, view, size, px_per_radian)
        self.draw_spheres(scene, camera, spheres, view, t)
        self.draw_orbit_lines(origin, eye, view)
        self.draw_hole_marks(scene, origin, eye, view, size)
        self.draw_cmes(scene, origin, view)
        self.draw_icons(scene, icons, rel[icons], distance[icons], view, aspect, camera.body)
        self.ctx.disable(moderngl.CULL_FACE | moderngl.BLEND | moderngl.PROGRAM_POINT_SIZE)
        self.spheres_drawn, self.icons_drawn = len(spheres), len(icons)
        self.frames += 1
        if self.frames % STATS_EVERY == 0:
            log.debug("frame %d: %d spheres, %d icons, %d orbit segments, glow %.0f px, near %.6g km, far %.6g km",
                      self.frames, len(spheres), len(icons), self.lines_drawn // 2, self.glow_px, self.near,
                      self.far)

    def statics(self, scene):
        key, arrays = self._statics
        if key != scene.version:
            bodies = scene.bodies
            kinds = [body.kind for body in bodies]
            arrays = {
                "radius": np.array([body.radius_eq if body.has_size else 0.0 for body in bodies], dtype=float),
                "icon_px": np.array([ICON_PX.get(kind, ICON_PX["moon"]) for kind in kinds], dtype=float),
                "rank": np.array([ICON_ORDER.index(kind) if kind in ICON_ORDER else 0 for kind in kinds], dtype=int),
                "fill": np.array([body.dot_color for body in bodies], dtype=float).reshape(-1, 3),
                "vanished": np.array([kind == "vanished" for kind in kinds], dtype=bool),
                "holes": [body for body in bodies if body.kind == "black hole" and body.has_size],
                "index": {body.name: k for k, body in enumerate(bodies)},
            }
            self._statics = (scene.version, arrays)
            log.debug("per-body drawing arrays rebuilt for %d bodies (scene version %d)", len(bodies), scene.version)
        return arrays

    def lens_for(self, scene, origin, eye, view):
        holes = self.statics(scene)["holes"]
        hole = holes[0] if holes else None
        if hole is None:
            return None
        rel = np.asarray(hole.world - origin, dtype=float) - eye
        distance = float(np.linalg.norm(rel))
        if distance <= hole.radius_eq:
            return None
        bent = holeview.lens(hole.radius_eq, distance)
        if bent is None:
            return None
        return (np.asarray(view, dtype=float)[:3, :3] @ (rel / distance),) + bent

    def icon_allowed(self, count):
        mask = self.icon_mask
        if mask is None:
            return np.ones(count, dtype=bool)
        mask = np.asarray(mask, dtype=bool)
        if mask.shape != (count,):
            if "icon mask" not in self.extras_failed:
                self.extras_failed.add("icon mask")
                log.error("icon mask has %d entries for %d bodies; every body gets an icon until they match",
                          mask.size, count)
            return np.ones(count, dtype=bool)
        self.extras_failed.discard("icon mask")
        return mask

    def start_sky(self):
        path = assets.TEXTURE_DIR / assets.SKY.file
        if not path.is_file():
            log.warning("background star map %s is missing; the background stays black", path.name)
            return None
        try:
            return Sky(self.ctx, path)
        except Exception:
            log.exception("background star map could not start; the background stays black")
            return None

    def draw_sky(self, view, aspect, height, lens=None):
        if self.sky is None:
            return
        try:
            self.sky.draw(view, FOV, aspect, height, lens)
        except Exception:
            log.exception("background star map failed to draw; it is off from now on")
            self.sky = None

    def set_planes(self, camera, spheres, distance, radii, inside, eye, aspect):
        gaps = (distance - radii)[~inside]
        nearest = float(gaps.min()) if len(gaps) else 1.0
        self.near = NEAR_FRACTION * max(nearest, 1e-9)
        focus = camera.body
        focus_radius = focus.radius_eq if focus is not None and focus.has_size else 0.0
        self.focus_distance = max(float(np.linalg.norm(eye)) - focus_radius, 1e-9)
        if self.depth_demo and self.has_shell(focus) and any(body is focus for _, body, _ in spheres):
            if self.demo_near is None:
                self.demo_near = self.near
                log.info("depth demo starts from the automatic near plane, %.6g km", self.demo_near)
            nearest_sphere = min(d - body.radius_eq for d, body, _ in spheres)
            self.near = min(self.demo_near, 0.9 * nearest_sphere)
            self.demo_ready = True
        self.far = FAR_KM
        self.proj = perspective(FOV, aspect, self.near, self.far)

    @staticmethod
    def hidden_behind(rel, distance, is_sphere, radii, eye):
        hidden = np.zeros(len(rel), dtype=bool)
        if not is_sphere.any():
            return hidden
        rays = (rel - eye) / distance[:, None]
        centres = rel[is_sphere] - eye
        along = rays @ centres.T
        perp2 = (centres * centres).sum(axis=1)[None, :] - along * along
        nearer = distance[is_sphere][None, :] < distance[:, None]
        blocked = nearer & (along > 0.0) & (perp2 < radii[is_sphere][None, :] ** 2)
        hidden[:] = blocked.any(axis=1)
        return hidden

    def exposure(self, scene, camera):
        stars = scene.stars()
        focus = camera.body
        if not stars or focus is None:
            self.exposure_distance = 1.0
        elif focus.kind == "star":
            self.exposure_distance = focus.radius_eq if focus.has_size else 1.0
        else:
            self.exposure_distance = max(float(np.linalg.norm(focus.world - stars[0].world)), 1e-9)
        return self.exposure_distance ** 2

    def draw_spheres(self, scene, camera, spheres, view, t):
        if not spheres:
            return
        spheres.sort(key=lambda item: item[0], reverse=True)
        stars = scene.stars()
        lights = [star.world - camera.origin() for star in stars[:2]]
        light = lights[0] if lights else np.zeros(3)
        light2 = lights[1] if len(lights) > 1 else np.zeros(3)
        exposure = self.exposure(scene, camera)
        self.ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
        self.ctx.disable(moderngl.BLEND)
        self.ctx.depth_func = "<="
        eye = camera.eye()
        self.textured.set(view=view, proj=self.proj, gamma=int(self.gamma), falloff=int(self.falloff),
                          exposure=float(exposure), light_pos=light, night=NIGHT, eye_pos=eye,
                          light_pos2=light2, light_count=len(lights))
        self.sharp.tick()
        for _, body, rel in spheres:
            distance = max(float(np.linalg.norm(rel - eye)), 1e-9)
            self.draw_body(body, rel, t, exposure, px=body.radius_eq / distance * self.px_per_radian)
            if self.demo_ready and body is camera.body:
                self.textured.set(ring_count=0)
                self.draw_mesh(self.sphere, translate(rel) @ scale(EARTH_CORE_RADIUS_KM), use_tex=0,
                               color=SHELL_COLOR, unlit=1, emit=1.0, gain=1.0)
        for _, body, rel in spheres:
            if body.rings:
                self.draw_rings(body, rel)
        self.ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)

    def draw_body(self, body, rel, t, exposure, fine=False, px=0.0):
        fine = fine or px > FINE_SPHERE_PX
        model = translate(rel) @ body.shape(t)
        if body.kind == "black hole":
            self.textured.set(star_fx=0, shadow_sphere=0, two_sided=0, alpha=1.0, ring_count=0)
            self.draw_mesh(self.sphere, model, use_tex=0, color=(0.0, 0.0, 0.0), unlit=1, emit=0.0, gain=1.0)
            return
        unlit = 1 if body.kind == "star" else 0
        emit = exposure / (body.radius_eq ** 2) if unlit else 1.0
        self.textured.set_ring_shadow(shadow_bands(body.name), rel, body.axis())
        self.textured.set(shadow_sphere=0, two_sided=0, alpha=1.0)
        if unlit and self.star_fx:
            sun = body.name == "Sun"
            self.textured.set(star_fx=1, fx_time=float(self.fx_time % 100000.0), spot_count=self.spot_count if sun else 0,
                              spots=self.spots, flare=self.flare if sun else (0.0, 0.0, 0.0, 0.0))
        else:
            self.textured.set(star_fx=0)
        mesh, texture = self.assets_for(body)
        if not unlit and texture is not None and mesh is self.sphere:
            texture = self.sharp.texture(body.name, px) or texture
        if unlit and body.name != "Sun":
            texture = self.textures.get("Sun", texture)
        if fine and mesh is self.sphere:
            mesh = self.fine_sphere()
        if texture is not None:
            texture.use(0)
            self.draw_mesh(mesh, model, use_tex=1, unlit=unlit, emit=emit, gain=self.gains.get(body.name, 1.0))
        elif mesh is not None or unlit:
            self.draw_mesh(mesh or self.sphere, model, use_tex=0, color=body.color, unlit=unlit, emit=emit, gain=1.0)
        else:
            self.draw_mesh(self.halves[0], model, use_tex=0, color=body.color, unlit=unlit, emit=emit, gain=1.0)
            self.draw_mesh(self.halves[1], model, use_tex=0, color=body.color, unlit=unlit, emit=emit,
                           gain=STRIPE_SHADE)

    def draw_rings(self, body, rel):
        tilt = body.tilt_matrix()
        model = translate(rel) @ tilt
        to_unit = scale(1.0 / body.radius_eq, 1.0 / body.radius_pol, 1.0 / body.radius_mid) @ np.linalg.inv(tilt) \
            @ translate(-rel)
        boost = self.ring_boost()
        target = self.ctx.fbo
        self.ctx.disable(moderngl.CULL_FACE)
        self.ctx.enable(moderngl.BLEND)
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        target.depth_mask = False
        try:
            self.textured.set(ring_count=0, shadow_sphere=1, to_unit=to_unit, two_sided=1, gain=1.0)
            for band in body.rings:
                alpha = 1.0 - math.exp(-band.optical_depth * boost)
                grey = band.albedo ** (1.0 / DISPLAY_GAMMA)
                self.draw_mesh(self.ring_mesh_for(body.name, band), model, use_tex=0, color=(grey,) * 3, unlit=0,
                               emit=1.0, alpha=alpha)
        finally:
            target.depth_mask = True
            self.ctx.disable(moderngl.BLEND)
            self.ctx.enable(moderngl.CULL_FACE)

    def ring_mesh_for(self, name, band):
        key = (name, band.name)
        if key not in self.ring_meshes:
            self.ring_meshes[key] = self.textured.mesh(ring_mesh(band.inner, band.outer, RING_SEGMENTS))
            log.debug("%s ring band %s: annulus %.6g to %.6g km, optical depth %g", name, band.name, band.inner,
                      band.outer, band.optical_depth)
        return self.ring_meshes[key]

    def fine_sphere(self):
        if self.fine is None:
            self.fine = self.textured.mesh(textured_sphere(FINE_SPHERE_LAT, FINE_SPHERE_LON))
            log.info("fine sphere built for close views: %d triangles", 2 * FINE_SPHERE_LAT * FINE_SPHERE_LON)
        return self.fine

    def draw_mesh(self, mesh, model, **kw):
        self.textured.draw(mesh, model, **kw)

    def assets_for(self, body):
        name = body.name
        if name in self.failed:
            return self.meshes.get(name), self.textures.get(name)
        try:
            if body.shape_model is not None and name not in self.meshes:
                self.load_shape(body)
            elif body.shape_model is None and body.texture is not None and name not in self.textures:
                self.textures[name] = self.textured.texture(load_image(texture_path(name)))
                self.meshes[name] = self.sphere
        except Exception:
            self.failed.add(name)
            log.exception("%s: could not load its map or shape model, drawing it plain", name)
        return self.meshes.get(name), self.textures.get(name)

    def load_shape(self, body):
        path = shape_path(body.name)
        if path.suffix.lower() == ".glb":
            positions, normals, uv, faces, image = load_glb(path)
            if image is not None and uv is not None:
                self.textures[body.name] = self.textured.texture(image)
                if body.albedo is not None:
                    mean = mean_reflectance(image)
                    self.gains[body.name] = body.albedo / max(mean, 1e-6)
                    log.info("%s: model texture mean reflectance %.3f scaled by %.3f to the geometric albedo %.3f",
                             body.name, mean, self.gains[body.name], body.albedo)
        else:
            positions, normals, uv, faces = load_stl(path)
        self.meshes[body.name] = self.textured.mesh((positions, normals, uv, faces))
        log.info("%s: shape model %s loaded, %d triangles, scaled to a %.6g km equivalent radius", body.name,
                 path.name, len(faces), body.radius_eq)

    def draw_icons(self, scene, idx, rel, distance, view, aspect, focus):
        statics = self.statics(scene)
        idx = np.asarray(idx, dtype=int)
        keep = ~statics["vanished"][idx]
        if not keep.all():
            idx, rel, distance = idx[keep], rel[keep], distance[keep]
        if len(idx) == 0:
            return
        mvp = perspective(FOV, aspect, max(0.5 * float(distance.min()), 1e-6), 2.0 * float(distance.max())) @ view
        rank = statics["rank"][idx]
        focus_index = statics["index"].get(focus.name) if focus is not None else None
        if focus_index is not None and scene.bodies[focus_index] is not focus:
            focus_index = None
        selected = idx == focus_index if focus_index is not None else np.zeros(len(idx), dtype=bool)
        order = np.lexsort((selected, rank))
        fill = statics["fill"][idx]
        rim = (1.0 - ICON_RIM_MIX) * fill + ICON_RIM_MIX * np.asarray(ICON_RIM_COLOR)
        rim[selected] = SELECTED_RIM_COLOR
        size = statics["icon_px"][idx] * self.ui_scale
        rows = np.hstack([rel, fill, rim, size[:, None]])[order].astype("f4")
        self.ensure_icon_capacity(len(idx))
        self.icon_vbo.write(rows.tobytes())
        setu(self.icon_prog, u_mvp=mvp, u_rim_px=ICON_RIM_PX * self.ui_scale)
        self.ctx.disable(moderngl.DEPTH_TEST)
        self.ctx.enable(moderngl.BLEND | moderngl.PROGRAM_POINT_SIZE)
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        self.icon_vao.render(moderngl.POINTS, vertices=len(idx))
        self.ctx.disable(moderngl.BLEND | moderngl.PROGRAM_POINT_SIZE)

    def ensure_icon_capacity(self, count):
        if count <= self.icon_capacity:
            return
        if self.icon_vao is not None:
            self.icon_vao.release()
            self.icon_vbo.release()
        self.icon_capacity = max(count, 2 * self.icon_capacity, 64)
        self.icon_vbo = self.ctx.buffer(reserve=40 * self.icon_capacity, dynamic=True)
        self.icon_vao = self.ctx.vertex_array(self.icon_prog, [(self.icon_vbo, "3f 3f 3f 1f", "in_pos", "in_fill",
                                                                "in_rim", "in_size")])
        log.debug("icon buffer resized to %d points", self.icon_capacity)

    def draw_glow(self, scene, origin, eye, view, size, px_per_radian):
        self.glow_px = 0.0
        if "glow" in self.extras_failed:
            return
        for star in scene.stars():
            self.glow_for(star, origin, eye, view, size, px_per_radian)

    def glow_for(self, star, origin, eye, view, size, px_per_radian):
        width, height = size
        local = np.asarray(star.world - origin, dtype=float)
        distance = float(np.linalg.norm(local - eye))
        radius = star.radius_eq if star.has_size else 0.0
        if distance <= radius:
            return
        clip = self.proj @ np.asarray(view, dtype=float) @ np.append(local, 1.0)
        if clip[3] <= 0.0:
            return
        disc_px = radius / math.sqrt(distance * distance - radius * radius) * px_per_radian
        glow_px = max(GLOW_MIN_PX * self.ui_scale, GLOW_DISC_FACTOR * disc_px)
        if disc_px > max(width, height):
            return
        try:
            centre = np.array([clip[0] / clip[3], clip[1] / clip[3]])
            reach = np.array([2.0 * glow_px / width, 2.0 * glow_px / height])
            setu(self.glow_prog, u_center=tuple(float(v) for v in centre), u_radius=tuple(float(v) for v in reach),
                 u_color=GLOW_COLOR, u_strength=GLOW_STRENGTH * self.glow_gain(), u_time=float(self.fx_time % 100000.0),
                 u_disc=float(disc_px / glow_px), u_fx=int(self.star_fx),
                 u_flare=self.flare_plume(star, local, view, centre, reach, disc_px / glow_px))
            self.ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
            self.ctx.enable(moderngl.BLEND)
            self.ctx.blend_func = moderngl.ONE, moderngl.ONE
            self.glow_vao.render(moderngl.TRIANGLE_STRIP, vertices=4)
            self.ctx.disable(moderngl.BLEND)
            self.glow_px = max(self.glow_px, glow_px)
        except Exception:
            self.extras_failed.add("glow")
            log.exception("the glow around %s failed to draw; it is off from now on", star.name)

    def flare_plume(self, star, local, view, centre, reach, disc):
        if not self.star_fx or self.flare[3] <= 0.0 or not star.has_size or star.name != "Sun":
            return (0.0, 0.0, 0.0)
        world = star.orientation(self.frame_t)[:3, :3] @ np.asarray(self.flare[:3], dtype=float)
        clip = self.proj @ np.asarray(view, dtype=float) @ np.append(local + star.radius_eq * world, 1.0)
        if clip[3] <= 0.0:
            return (0.0, 0.0, 0.0)
        offset = (clip[:2] / clip[3] - centre) / reach
        length = float(np.linalg.norm(offset))
        if length <= 0.0:
            return (0.0, 0.0, 0.0)
        edge = min(max((length / max(disc, 1e-9) - 0.3) / 0.65, 0.0), 1.0)
        return (float(offset[0] / length), float(offset[1] / length), float(self.flare[3] * edge * edge * (3.0 - 2.0 * edge)))

    def cap_for(self, half_angle):
        key = round(float(half_angle), 3)
        if key not in self.caps:
            self.caps[key] = self.textured.mesh(cap_mesh(key))
        return self.caps[key]

    def draw_cmes(self, scene, origin, view):
        self.cmes_drawn = 0
        sun = scene.get("Sun")
        if not self.cmes or sun is None or sun.kind != "star" or not self.star_fx or "cmes" in self.extras_failed:
            return
        centre = sun.world - origin
        try:
            self.ctx.enable(moderngl.DEPTH_TEST | moderngl.BLEND)
            self.ctx.disable(moderngl.CULL_FACE)
            self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE
            self.ctx.fbo.depth_mask = False
            self.textured.set(view=view, proj=self.proj, gamma=int(self.gamma), star_fx=0, ring_count=0,
                              shadow_sphere=0, two_sided=1, edge_fade=0.7)
            for direction, radius, half_angle, fade in self.cmes:
                turn = up_to(direction)
                for grow, width, alpha in CME_LAYERS:
                    model = translate(centre) @ turn @ scale(radius * grow)
                    self.draw_mesh(self.cap_for(half_angle * width), model, use_tex=0, color=CME_COLOR, unlit=1,
                                   emit=1.0, gain=1.0, alpha=float(alpha * fade))
                self.cmes_drawn += 1
        except Exception:
            self.extras_failed.add("cmes")
            log.exception("drawing the CMEs failed; they are off from now on")
        finally:
            self.ctx.fbo.depth_mask = True
            self.ctx.disable(moderngl.BLEND | moderngl.DEPTH_TEST)
            self.textured.set(two_sided=0, alpha=1.0, edge_fade=0.0)

    def place_labels(self, labels, vp, cam, size):
        width, height = size
        placed = []
        for label in labels:
            clip = vp @ np.append(np.asarray(label.point, dtype=float) - cam, 1.0)
            if clip[3] <= 0.0:
                continue
            x = (0.5 + 0.5 * clip[0] / clip[3]) * width
            y = (0.5 - 0.5 * clip[1] / clip[3]) * height
            placed.append((float(x), float(y), label.text, label.colour, label.align))
        return placed

    def draw_hole_marks(self, scene, origin, eye, view, size):
        self.hole_labels = []
        if not self.hole_marks or "hole marks" in self.extras_failed:
            return
        holes = self.statics(scene)["holes"]
        if not holes:
            return
        try:
            rotation = np.array(view, dtype=float)
            rotation[:3, 3] = 0.0
            vp = self.proj @ rotation
            cam = np.asarray(origin, dtype=float) + eye
            self.ctx.disable(moderngl.CULL_FACE)
            for hole in holes:
                marks = holeview.marks(hole.world, hole.radius_eq, cam, self.px_per_radian, self.ui_scale)
                if len(marks.verts):
                    self.lines.draw(vp, marks.verts - cam, marks.cols, "triangles", depth_test=False)
                self.hole_labels.extend(self.place_labels(marks.labels, vp, cam, size))
            self.ctx.disable(moderngl.DEPTH_TEST)
        except Exception:
            self.extras_failed.add("hole marks")
            self.hole_labels = []
            log.exception("the black hole's Einstein ring failed to draw; it is off from now on")

    def draw_orbit_lines(self, origin, eye, view):
        self.lines_drawn = 0
        if self.orbit_lines is None or "orbits" in self.extras_failed:
            return
        points, cols, pairs = self.orbit_lines
        if len(pairs) == 0:
            return
        try:
            rotation = np.array(view, dtype=float)
            rotation[:3, 3] = 0.0
            rel = (np.asarray(points, dtype=float) - origin) - eye
            self.lines.draw(self.proj @ rotation, rel, cols, "lines", depth_test=True, index=pairs)
            self.ctx.disable(moderngl.DEPTH_TEST)
            self.lines_drawn = len(pairs)
        except Exception:
            self.extras_failed.add("orbits")
            log.exception("orbit rings failed to draw; they are off from now on")

    def demo_text(self, camera):
        if not self.demo_ready:
            return f"DEPTH DEMO: select {SHELL_BODY} and zoom in until it is drawn as a sphere"
        return (f"DEPTH DEMO: depth step d²/(near·2²⁴) = {self.focus_step():.4g} km at d = {self.focus_distance:.5g} km, "
                f"near = {self.near:.4g} km, shell gap {self.demo_gap(camera.body):.4g} km")

    def status(self, camera, with_focus=True):
        parts = []
        if self.depth_demo:
            parts.append(self.demo_text(camera))
        if with_focus:
            parts.append(f"focus {camera.body.name if camera.body is not None else 'none'}")
        parts.append(f"lighting {'gamma-correct' if self.gamma else 'naive'}")
        parts.append("sunlight 1/d²" if self.falloff else "sunlight flat")
        if self.ring_boost() != 1.0:
            parts.append(f"ring depth x{self.ring_boost():g}")
        if not self.depth_demo:
            parts.append(f"near {self.near:.4g} km, depth step d²/(near·2²⁴) = {self.focus_step():.3g} km at "
                         f"d = {self.focus_distance:.5g} km")
        return " | ".join(parts)
