import logging
import math
from collections import namedtuple

import numpy as np

import blackhole
import hud

log = logging.getLogger(__name__)

Marks = namedtuple("Marks", "deep flat labels")
Label = namedtuple("Label", "point text colour align dy")

UP = np.array([0.0, 1.0, 0.0])
X = np.array([1.0, 0.0, 0.0])
Z = np.array([0.0, 0.0, 1.0])
SEGMENTS = 192
LINE_PX = 2.2
THIN_PX = 1.5
FAR_FADE = 0.38
MIN_LABEL_PX = 14.0
SHADOW_VIEWS = ("all", "shadow")
BENT_VIEWS = ("all", "bending")

OUTLINE = (0.62, 0.66, 0.78, 0.85)
PHOTON_SPHERE = (0.45, 0.72, 1.0, 0.95)
SHADOW_EDGE = (1.0, 0.94, 0.78, 0.95)
ISCO = (1.0, 0.62, 0.25, 0.95)
ISCO_FILL = (1.0, 0.36, 0.16, 0.22)
EINSTEIN = (0.45, 1.0, 0.55, 0.85)
CLOCK_SLOW = (1.0, 0.50, 0.15)
CLOCK_FAST = (1.0, 0.96, 0.66)
LEAVING = (1.0, 0.40, 0.32, 0.95)
ARRIVING = (0.48, 0.68, 1.0, 0.95)
TIDAL = (1.0, 0.48, 0.82, 0.95)
HOLE_TEXT = (0.78, 0.70, 1.0, 1.0)
EARTH_TEXT = (0.55, 0.88, 0.95, 1.0)
SUN_TEXT = (1.0, 0.86, 0.40, 1.0)

SPHERE_LATITUDES_DEG = (-45.0, 45.0)
WAVE_START_RADII = 1.15
WAVE_LENGTH_RADII = 1.0
WAVE_AMPLITUDE_RADII = 0.2
WAVE_TAPER_RADII = 0.35
WAVE_SAMPLES = 700
LEAVING_DEG = 180.0
LEAVING_END_RADII = 6.6
LEAVING_NOTE_RADII = 4.2
ARRIVING_DEG = 270.0
ARRIVING_END_RADII = 4.6
ARRIVING_NOTE_RADII = 3.0
TIDAL_FAN_START_DEG = 180.0
TIDAL_FAN_STEP_DEG = 16.0
TIDAL_LONGEST_RADII = 1.6
TIDAL_SPOKE = (1.0, 0.48, 0.82, 0.30)
TIDAL_HEAD_PX = 12.0
TIDAL_MIN_HEAD_PX = 5.0
BODY_PX = 3.0
BODY_COLOUR = (1.0, 1.0, 1.0, 1.0)
WAVE_HEAD_PX = 14.0
HAWKING_RAYS = 12
HAWKING_RAY_START_RADII = 1.15
HAWKING_RAY_END_RADII = 1.65
HAWKING_RAY_WAVES = 2.5
HAWKING_RAY_SWING_RADII = 0.045
HAWKING_RAY_SAMPLES = 60
HAWKING_RAY_HEAD_PX = 7.0
HAWKING_RAY = (0.78, 0.70, 1.0, 0.75)
RULER = (0.80, 0.84, 0.95, 0.9)
TICK_PX = 5.0
CIRCLING_DEG = (-38.0, 38.0)
ISCO_FILL_START_RADII = 1.03
HEAD_PX = 10.0
SCALE_DECADES = (-8, 4)

TITLES = {
    "all": "All nine together",
    "horizon": "Event horizon",
    "photon_sphere": "Photon sphere",
    "shadow": "Shadow and photon ring",
    "clock": "Time slows near the black hole",
    "shift": "Redshift and blueshift",
    "isco": "Innermost stable orbit",
    "tidal": "Tidal stretch",
    "hawking": "Hawking temperature",
    "bending": "Light bending",
}
SOURCES = {
    "horizon": "Source: NASA Imagine the Universe",
    "photon_sphere": "Source: NASA APOD 2 July 2013; Nemiroff 1993",
    "shadow": "Source: Nemiroff 1993, Am. J. Phys. 61, 619",
    "clock": "Source: Nemiroff 1993; NASA Space Math",
    "shift": "Source: Nemiroff 1993, Eq. 4; NASA APOD",
    "isco": "Source: Darwin 1959 (paper); NASA SVS 14576",
    "tidal": "Source: NASA Space Math, Black Holes no. 24",
    "hawking": "Source: Hawking 1975 (paper); NIST; NASA",
    "bending": "Source: NASA Cosmic Times fact cards",
}
FULL_SOURCES = {
    "horizon": (blackhole.HORIZON_SOURCE,),
    "photon_sphere": (blackhole.PHOTON_SPHERE_SOURCE,),
    "shadow": (blackhole.SHADOW_SOURCE,),
    "clock": (blackhole.CLOCK_SOURCE,),
    "shift": (blackhole.SHIFT_SOURCE,),
    "isco": (blackhole.ISCO_SOURCE,),
    "tidal": (blackhole.TIDAL_SOURCE,),
    "hawking": (blackhole.HAWKING_SOURCE, blackhole.EARTH_AVERAGE_SOURCE, blackhole.SUN_SURFACE_SOURCE),
    "bending": (blackhole.LENS_SOURCE,),
}


def empty():
    return np.zeros((0, 3)), np.zeros((0, 4))


def join(parts):
    parts = [part for part in parts if len(part[0])]
    if not parts:
        return empty()
    return np.concatenate([part[0] for part in parts]), np.concatenate([part[1] for part in parts])


def unit(vector):
    vector = np.asarray(vector, dtype=np.float64)
    return vector / np.linalg.norm(vector)


def circle(centre, radius, a, b, segments=SEGMENTS):
    angle = np.linspace(0.0, 2.0 * math.pi, segments, endpoint=False)[:, None]
    return np.asarray(centre, dtype=np.float64) + radius * (np.cos(angle) * a + np.sin(angle) * b)


def mix(a, b, t, alpha=0.95):
    t = min(max(float(t), 0.0), 1.0)
    return tuple(float(x + (y - x) * t) for x, y in zip(a, b)) + (alpha,)


def sphere_radius(view, r_s, distance):
    if view in SHADOW_VIEWS and distance > r_s:
        delta = min(blackhole.shadow_angle(r_s, distance), 0.5 * math.pi - 1e-3)
        return distance * math.sin(delta)
    return r_s


def lens(view, r_s, distance):
    if view not in BENT_VIEWS or distance <= r_s:
        return None
    disc = blackhole.shadow_angle(r_s, distance) if view in SHADOW_VIEWS else math.asin(r_s / distance)
    return blackhole.einstein_angle(r_s, distance), disc


class Pen:
    def __init__(self, centre, r_s, cam, px_per_radian, ui_scale=1.0):
        self.centre = np.asarray(centre, dtype=np.float64)
        self.cam = np.asarray(cam, dtype=np.float64)
        self.r_s = float(r_s)
        self.px_per_radian = float(px_per_radian)
        self.scale = float(ui_scale)
        to_hole = self.centre - self.cam
        self.distance = float(np.linalg.norm(to_hole))
        self.ahead = to_hole / self.distance
        side = np.cross(self.ahead, UP)
        if np.linalg.norm(side) < 1e-6:
            side = np.cross(self.ahead, X)
        self.side = unit(side)
        self.up = np.cross(self.side, self.ahead)
        level = self.cam - self.centre
        level = level - UP * float(level @ UP)
        if np.linalg.norm(level) > 1e-9 * self.distance:
            self.toward = unit(level)
        else:
            self.toward = -unit(self.up - UP * float(self.up @ UP))
        self.horizon_angle = math.asin(min(self.r_s / self.distance, 1.0))
        self.px_per_radius = self.r_s / self.distance * self.px_per_radian

    def km(self, px, point=None):
        distance = self.distance
        if point is not None:
            distance = float(np.linalg.norm(np.asarray(point, dtype=np.float64) - self.cam))
        return px * self.scale * distance / self.px_per_radian

    def ribbon(self, points, colour, width_px=LINE_PX, closed=False, fade=False):
        p = np.asarray(points, dtype=np.float64)
        n = len(p)
        if n < 2:
            return empty()
        tangent = np.roll(p, -1, axis=0) - np.roll(p, 1, axis=0) if closed else np.gradient(p, axis=0)
        view = p - self.cam
        distance = np.linalg.norm(view, axis=1)
        across = np.cross(tangent, view)
        across /= np.maximum(np.linalg.norm(across, axis=1), 1e-300)[:, None]
        half = (0.5 * width_px * self.scale / self.px_per_radian) * distance
        left = p + across * half[:, None]
        right = p - across * half[:, None]
        rgba = np.tile(np.asarray(colour, dtype=np.float64), (n, 1))
        if fade:
            rgba[(p - self.centre) @ (self.cam - self.centre) < 0.0, 3] *= FAR_FADE
        k = np.arange(n if closed else n - 1)
        j = (k + 1) % n
        verts = np.stack([left[k], right[k], right[j], left[k], right[j], left[j]], axis=1).reshape(-1, 3)
        cols = np.stack([rgba[k], rgba[k], rgba[j], rgba[k], rgba[j], rgba[j]], axis=1).reshape(-1, 4)
        return verts, cols

    def equator(self, radius, colour, fade=False, width_px=LINE_PX):
        return self.ribbon(circle(self.centre, radius, X, Z), colour, width_px, closed=True, fade=fade)

    def flat_dir(self, degrees):
        angle = math.radians(degrees)
        return math.cos(angle) * self.side + math.sin(angle) * self.up

    def sky_point(self, angle, degrees):
        return self.cam + self.distance * (math.cos(angle) * self.ahead + math.sin(angle) * self.flat_dir(degrees))

    def sky_ring(self, angle, colour, width_px=LINE_PX):
        angle = min(float(angle), math.pi)
        centre = self.cam + self.distance * math.cos(angle) * self.ahead
        points = circle(centre, self.distance * math.sin(angle), self.side, self.up)
        return self.ribbon(points, colour, width_px, closed=True)

    def outline(self):
        return self.sky_ring(self.horizon_angle, OUTLINE, THIN_PX)

    def left(self, radius):
        return self.centre - radius * self.side

    def front(self, radius):
        return self.centre + radius * self.toward

    def head(self, tip, direction, colour, length_px=HEAD_PX, width_px=HEAD_PX):
        tip = np.asarray(tip, dtype=np.float64)
        direction = unit(direction)
        across = unit(np.cross(direction, tip - self.cam))
        base = tip - direction * self.km(length_px, tip)
        half = 0.5 * self.km(width_px, tip)
        corners = np.array([base + across * half, base - across * half, tip])
        return corners, np.tile(np.asarray(colour, dtype=np.float64), (3, 1))

    def dot(self, point, radius_px, colour, segments=14):
        point = np.asarray(point, dtype=np.float64)
        rim = circle(point, self.km(radius_px, point), self.side, self.up, segments)
        verts = np.stack([np.tile(point, (segments, 1)), rim, np.roll(rim, -1, axis=0)], axis=1).reshape(-1, 3)
        return verts, np.tile(np.asarray(colour, dtype=np.float64), (len(verts), 1))

    def disc(self, inner, outer, colour):
        a = circle(self.centre, inner, X, Z)
        b = circle(self.centre, outer, X, Z)
        k = np.arange(len(a))
        j = (k + 1) % len(a)
        verts = np.stack([a[k], b[k], b[j], a[k], b[j], a[j]], axis=1).reshape(-1, 3)
        return verts, np.tile(np.asarray(colour, dtype=np.float64), (len(verts), 1))


def build_all(pen):
    flat = [pen.equator(blackhole.photon_sphere_km(pen.r_s), PHOTON_SPHERE),
            pen.equator(blackhole.isco_km(pen.r_s), ISCO),
            pen.sky_ring(blackhole.einstein_angle(pen.r_s, pen.distance), EINSTEIN),
            pen.sky_ring(blackhole.shadow_angle(pen.r_s, pen.distance), SHADOW_EDGE)]
    return Marks(empty(), join(flat), [])


def build_horizon(pen):
    edge = pen.left(pen.r_s)
    tick = pen.up * pen.km(TICK_PX)
    flat = [pen.outline(), pen.ribbon(np.array([pen.centre, edge]), RULER, THIN_PX),
            pen.ribbon(np.array([pen.centre - tick, pen.centre + tick]), RULER, THIN_PX),
            pen.ribbon(np.array([edge - tick, edge + tick]), RULER, THIN_PX)]
    text = f"event horizon   R = {pen.r_s:,.3f} km"
    labels = [Label(pen.sky_point(pen.horizon_angle, 180.0), text, OUTLINE, "right", 0.0)]
    return Marks(empty(), join(flat), labels)


def build_photon_sphere(pen):
    r = blackhole.photon_sphere_km(pen.r_s)
    deep = [pen.equator(r, PHOTON_SPHERE, fade=True),
            pen.ribbon(circle(pen.centre, r, X, UP), PHOTON_SPHERE, closed=True, fade=True),
            pen.ribbon(circle(pen.centre, r, Z, UP), PHOTON_SPHERE, closed=True, fade=True)]
    thin = PHOTON_SPHERE[:3] + (0.6,)
    for latitude in SPHERE_LATITUDES_DEG:
        lift = r * math.sin(math.radians(latitude))
        ring = circle(pen.centre + UP * lift, r * math.cos(math.radians(latitude)), X, Z)
        deep.append(pen.ribbon(ring, thin, THIN_PX, closed=True, fade=True))
    for degrees in CIRCLING_DEG:
        angle = math.radians(degrees)
        sideways = np.cross(UP, pen.toward)
        out = math.cos(angle) * pen.toward + math.sin(angle) * sideways
        deep.append(pen.head(pen.centre + r * out, np.cross(UP, out), PHOTON_SPHERE, 1.4 * HEAD_PX, 1.2 * HEAD_PX))
    labels = [Label(pen.left(r), "photon sphere 1.5 R", PHOTON_SPHERE, "right", 0.0)]
    return Marks(join(deep), pen.outline(), labels)


def build_shadow(pen):
    delta = blackhole.shadow_angle(pen.r_s, pen.distance)
    flat = [pen.outline(), pen.sky_ring(delta, SHADOW_EDGE, 1.4 * LINE_PX)]
    labels = [Label(pen.sky_point(delta, 180.0), "shadow edge (photon ring)", SHADOW_EDGE, "right", 0.0),
              Label(pen.sky_point(pen.horizon_angle, 90.0), "event horizon", OUTLINE, "above", 0.0)]
    return Marks(empty(), join(flat), labels)


def build_clock(pen):
    deep, labels = [], []
    rates = blackhole.CLOCK_RATES
    for k, rate in enumerate(rates):
        radius = blackhole.radius_for_rate(pen.r_s, rate)
        colour = mix(CLOCK_SLOW, CLOCK_FAST, (rate - rates[0]) / (rates[-1] - rates[0]))
        deep.append(pen.equator(radius, colour, fade=True))
        labels.append(Label(pen.front(radius), f"rate {rate:.1f}", colour, "centre", 0.0))
    return Marks(join(deep), pen.outline(), labels)


def wave(pen, degrees, end_radii):
    along = pen.flat_dir(degrees)
    across = pen.flat_dir(degrees + 90.0)
    lift = float(across @ pen.up)
    if lift < -1e-9 or (abs(lift) <= 1e-9 and float(across @ pen.side) > 0.0):
        across = -across
    r = np.linspace(WAVE_START_RADII, end_radii, WAVE_SAMPLES) * pen.r_s
    cycles = blackhole.wave_cycles(pen.r_s, r[0], r, WAVE_LENGTH_RADII * pen.r_s)
    envelope = np.clip(np.minimum(r - r[0], r[-1] - r) / (WAVE_TAPER_RADII * pen.r_s), 0.0, 1.0)
    swing = WAVE_AMPLITUDE_RADII * pen.r_s * envelope * np.sin(2.0 * math.pi * cycles)
    return pen.centre + np.outer(r, along) + np.outer(swing, across), along, across


def build_shift(pen):
    amplitude = WAVE_AMPLITUDE_RADII * pen.r_s
    flat, labels = [pen.outline()], []
    out_points, out_along, out_across = wave(pen, LEAVING_DEG, LEAVING_END_RADII)
    flat.append(pen.ribbon(out_points, LEAVING))
    reach = pen.km(WAVE_HEAD_PX)
    flat.append(pen.head(out_points[-1] + out_along * reach, out_along, LEAVING, WAVE_HEAD_PX, WAVE_HEAD_PX))
    in_points, in_along, in_across = wave(pen, ARRIVING_DEG, ARRIVING_END_RADII)
    flat.append(pen.ribbon(in_points, ARRIVING))
    flat.append(pen.head(in_points[0], -in_along, ARRIVING, WAVE_HEAD_PX, WAVE_HEAD_PX))
    for radii in blackhole.WAVE_TICK_RADII:
        factor = blackhole.wavelength_factor(pen.r_s, radii * pen.r_s)
        anchor = pen.centre + out_along * radii * pen.r_s + out_across * (amplitude + pen.km(4.0))
        labels.append(Label(anchor, f"×{factor:.2f}", LEAVING, "above", 0.0))
    labels.append(Label(pen.centre + out_along * LEAVING_NOTE_RADII * pen.r_s - out_across * (amplitude + pen.km(4.0)),
                        "leaving: stretched (redshift)", LEAVING, "below", 0.0))
    labels.append(Label(pen.centre + in_along * ARRIVING_NOTE_RADII * pen.r_s + in_across * amplitude,
                        "arriving: squeezed (blueshift)", ARRIVING, "right", 0.0))
    return Marks(empty(), join(flat), labels)


def build_isco(pen):
    r = blackhole.isco_km(pen.r_s)
    deep = [pen.disc(ISCO_FILL_START_RADII * pen.r_s, r, ISCO_FILL),
            pen.equator(r, ISCO, fade=True, width_px=1.3 * LINE_PX)]
    labels = [Label(pen.left(r), "innermost stable orbit 3 R", ISCO, "right", 0.0),
              Label(pen.front(0.5 * (pen.r_s + r)), "no stable orbit in here", ISCO, "below", 0.0)]
    return Marks(join(deep), pen.outline(), labels)


def tidal_lengths(r_s):
    radii = np.asarray(blackhole.TIDAL_RADII, dtype=np.float64) * r_s
    pulls = np.array([blackhole.tidal_m_s2(r_s, r) for r in radii])
    return radii, pulls, TIDAL_LONGEST_RADII * r_s * pulls / pulls.max()


def build_tidal(pen):
    flat, labels = [pen.outline()], []
    radii, pulls, lengths = tidal_lengths(pen.r_s)
    for k, (radius, pull, length) in enumerate(zip(radii, pulls, lengths)):
        along = pen.flat_dir(TIDAL_FAN_START_DEG + TIDAL_FAN_STEP_DEG * k)
        middle = pen.centre + along * radius
        half = 0.5 * length
        head_px = min(TIDAL_HEAD_PX, max(0.55 * half / pen.km(1.0), TIDAL_MIN_HEAD_PX))
        shaft = max(half - head_px * pen.km(1.0), 0.0)
        flat.append(pen.ribbon(np.array([pen.centre + along * pen.r_s, middle]), TIDAL_SPOKE, THIN_PX))
        if shaft > 0.0:
            flat.append(pen.ribbon(np.array([middle - along * shaft, middle + along * shaft]), TIDAL, 1.4 * LINE_PX))
        flat.append(pen.head(middle + along * half, along, TIDAL, head_px, head_px))
        flat.append(pen.head(middle - along * half, -along, TIDAL, head_px, head_px))
        flat.append(pen.dot(middle, BODY_PX, BODY_COLOUR))
        sideways = abs(float(along @ pen.side)) >= abs(float(along @ pen.up))
        text = f"{radius / pen.r_s:g} R: {hud.sci(pull, 2)} m/s²"
        labels.append(Label(middle + along * (half + pen.km(4.0)), text, TIDAL, "right" if sideways else "below", 0.0))
    return Marks(empty(), join(flat), labels)


def hawking_ray(pen, degrees):
    along = pen.flat_dir(degrees)
    across = pen.flat_dir(degrees + 90.0)
    t = np.linspace(0.0, 1.0, HAWKING_RAY_SAMPLES)
    r = (HAWKING_RAY_START_RADII + (HAWKING_RAY_END_RADII - HAWKING_RAY_START_RADII) * t) * pen.r_s
    envelope = np.clip(np.minimum(t, 1.0 - t) / 0.15, 0.0, 1.0)
    swing = HAWKING_RAY_SWING_RADII * pen.r_s * envelope * np.sin(2.0 * math.pi * HAWKING_RAY_WAVES * t)
    return pen.centre + np.outer(r, along) + np.outer(swing, across), along


def build_hawking(pen):
    kelvin = blackhole.hawking_kelvin(pen.r_s)
    flat = [pen.outline()]
    for k in range(HAWKING_RAYS):
        points, along = hawking_ray(pen, 360.0 * (k + 0.5) / HAWKING_RAYS)
        flat.append(pen.ribbon(points, HAWKING_RAY, THIN_PX))
        flat.append(pen.head(points[-1] + along * pen.km(HAWKING_RAY_HEAD_PX), along, HAWKING_RAY, HAWKING_RAY_HEAD_PX,
                             HAWKING_RAY_HEAD_PX))
    below = pen.centre - pen.up * (HAWKING_RAY_END_RADII * pen.r_s + pen.km(HAWKING_RAY_HEAD_PX))
    labels = [Label(below, f"Hawking radiation: {hud.sci(kelvin, 3)} K", HOLE_TEXT, "below", 0.0)]
    return Marks(empty(), join(flat), labels)


def build_bending(pen):
    angle = blackhole.einstein_angle(pen.r_s, pen.distance)
    labels = [Label(pen.sky_point(angle, 180.0), "Einstein ring", EINSTEIN, "left", 0.0)]
    return Marks(empty(), join([pen.outline(), pen.sky_ring(angle, EINSTEIN)]), labels)


BUILDERS = {"all": build_all, "horizon": build_horizon, "photon_sphere": build_photon_sphere, "shadow": build_shadow,
            "clock": build_clock, "shift": build_shift, "isco": build_isco, "tidal": build_tidal,
            "hawking": build_hawking, "bending": build_bending}


def marks(view, centre, r_s, cam, px_per_radian, ui_scale=1.0):
    if float(np.linalg.norm(np.asarray(centre, dtype=np.float64) - np.asarray(cam, dtype=np.float64))) <= r_s:
        return Marks(empty(), empty(), [])
    pen = Pen(centre, r_s, cam, px_per_radian, ui_scale)
    built = BUILDERS[view](pen)
    if pen.px_per_radius < MIN_LABEL_PX * pen.scale:
        return Marks(built.deep, built.flat, [])
    return built


def counter(view):
    return "all 9" if view == "all" else f"{blackhole.view_number(view)} of {len(blackhole.VIEWS) - 1}"


def degrees_across(angle):
    return math.degrees(2.0 * angle)


def panel_lines(view, r_s, here, lag_text):
    rate = blackhole.clock_rate(r_s, here)
    pull = blackhole.tidal_m_s2(r_s, here)
    fixed = {
        "horizon": [f"  event horizon   {r_s:,.3f} km"],
        "photon_sphere": [f"  photon sphere   {blackhole.photon_sphere_km(r_s):,.3f} km"],
        "shadow": [f"  shadow (far)    {blackhole.shadow_impact_km(r_s):,.3f} km"],
        "isco": [f"  stable orbits   beyond {blackhole.isco_km(r_s):,.3f} km"],
        "hawking": [f"  Hawking temp.   {hud.sci(blackhole.hawking_kelvin(r_s), 3)} K"],
    }
    local = {
        "shadow": [f"  shadow          {degrees_across(blackhole.shadow_angle(r_s, here)):.1f}° across"],
        "bending": [f"  Einstein ring   {degrees_across(blackhole.einstein_angle(r_s, here)):.1f}° across"],
        "clock": [f"  clock rate      {rate:.4f}", f"  behind by       {lag_text}"],
        "shift": [f"  redshift z      {blackhole.redshift(r_s, here):.4f}"],
        "tidal": [f"  2 m stretch     {hud.sci(pull, 2)} m/s²"],
    }
    order = ("horizon", "photon_sphere", "shadow", "isco", "hawking", "bending", "clock", "shift", "tidal")
    wanted = order if view == "all" else (view,)
    lines = ["the black hole (no spin):"]
    lines += [line for name in wanted for line in fixed.get(name, [])]
    near = [line for name in wanted for line in local.get(name, [])]
    if near:
        lines.append(f"  from here, {here:,.1f} km away:")
        lines += near
    return lines


def caption(view, r_s, here, far_clock, own_clock):
    rate = blackhole.clock_rate(r_s, here)
    z = blackhole.redshift(r_s, here)
    pull = blackhole.tidal_m_s2(r_s, here)
    kelvin = blackhole.hawking_kelvin(r_s)
    lines, scale = [], None
    if view == "all":
        lines = [("items", [("white: shadow (3)", SHADOW_EDGE), ("blue: photon sphere (2)", PHOTON_SPHERE),
                            ("orange: last stable orbit (6)", ISCO), ("green: Einstein ring (9)", EINSTEIN)]),
                 ("text", "Bent stars: light bending (9)."),
                 ("text", "Next formula (or B) shows one at a time.")]
    elif view == "horizon":
        lines = [("formula", f"R = 2GM/c² = {r_s:,.3f} km"),
                 ("text", "Nothing inside it gets out, not even light.")]
    elif view == "photon_sphere":
        lines = [("formula", f"r = 1.5 R = 3GM/c² = {blackhole.photon_sphere_km(r_s):,.3f} km"),
                 ("text", "Light can circle the hole on this sphere.")]
    elif view == "shadow":
        lines = [("formula", f"b = 3 sqrt(3)/2 × R = {blackhole.SHADOW_RADII:.3f} R = "
                             f"{blackhole.shadow_impact_km(r_s):,.3f} km"),
                 ("formula", "from D: sin(half-width) = b sqrt(1 - R/D)/D"),
                 ("text", f"From {here:,.1f} km: {degrees_across(blackhole.shadow_angle(r_s, here)):.1f}° across; "
                          f"horizon {degrees_across(math.asin(min(r_s / here, 1.0))):.1f}°")]
    elif view == "clock":
        lines = [("formula", f"rate = sqrt(1 - R/r); at {here:,.1f} km: {rate:.4f}"),
                 ("formula", f"far-away clock  {far_clock}"),
                 ("formula", f"your clock      {own_clock}"),
                 ("text", "Rings: clock rate " + ", ".join(f"{k:g}" for k in blackhole.CLOCK_RATES[:-1])
                          + f" and {blackhole.CLOCK_RATES[-1]:g}.")]
    elif view == "shift":
        lines = [("formula", "wavelength = far-away one × sqrt(1 - R/r)"),
                 ("text", f"From {here:,.1f} km: leaving ×{1.0 + z:.4f} (red), arriving ×{rate:.4f} (blue)")]
    elif view == "isco":
        lines = [("formula", f"r = 3 R = 6GM/c² = {blackhole.isco_km(r_s):,.3f} km"),
                 ("text", "Inside the orange ring no orbit is stable: any nudge sends a body in.")]
    elif view == "tidal":
        lines = [("formula", f"a = 2GMd/r³ for a body d = {blackhole.TIDAL_LENGTH_M:g} m long"),
                 ("text", f"Here: {hud.sci(pull, 2)} m/s² = "
                          f"{hud.sci(pull / blackhole.EARTH_GRAVITY_M_S2, 2)} × Earth's gravity"),
                 ("text", f"Arrows: the same body at {blackhole.TIDAL_RADII[0]:g} to {blackhole.TIDAL_RADII[-1]:g} R, "
                          f"to scale.")]
    elif view == "hawking":
        lines = [("formula", f"T = hbar c³ / (8 pi G M k) = {hud.sci(kelvin, 3)} K"),
                 ("text", "Rays: a diagram, not what you would see.")]
        scale = {"decades": SCALE_DECADES,
                 "marks": [(kelvin, f"this black hole: {hud.sci(kelvin, 3)} K", HOLE_TEXT),
                           (blackhole.EARTH_AVERAGE_K, f"Earth, average: {blackhole.EARTH_AVERAGE_K:,.0f} K",
                            EARTH_TEXT),
                           (blackhole.SUN_SURFACE_K, f"the Sun's surface: {blackhole.SUN_SURFACE_K:,.0f} K",
                            SUN_TEXT)]}
    elif view == "bending":
        lines = [("formula", "bend = 4GM/(c² r) = 2R/r (r: closest pass)"),
                 ("formula", f"Einstein ring: 2 sqrt(2R/D) = "
                             f"{degrees_across(blackhole.einstein_angle(r_s, here)):.1f}° across"),
                 ("text", "A star right behind it becomes the ring.")]
    if view in SOURCES:
        lines.append(("source", SOURCES[view]))
    return {"view": view, "counter": counter(view), "title": TITLES[view], "lines": lines, "scale": scale}


def describe():
    log.info("black hole formula views: %s", ", ".join(f"{counter(view)} {TITLES[view]}" for view in blackhole.VIEWS))
