import logging
import math
from collections import namedtuple

import numpy as np

import blackhole
import hud

log = logging.getLogger(__name__)

Marks = namedtuple("Marks", "verts cols labels")
Label = namedtuple("Label", "point text colour align")

UP = np.array([0.0, 1.0, 0.0])
X = np.array([1.0, 0.0, 0.0])
SEGMENTS = 192
LINE_PX = 2.2
THIN_PX = 1.5
MIN_RING_LABEL_PX = 20.0
INSIDE_LABEL_ROOM_PX = 150.0
OUTLINE = (0.62, 0.66, 0.78, 0.85)
EINSTEIN = (0.45, 1.0, 0.55, 0.85)
RING_LABEL = "Einstein ring"
LINE_CHARS = 44
TITLE = "Light bending"
SOURCE = "Source: NASA Cosmic Times fact cards"
FULL_SOURCE = blackhole.LENS_SOURCE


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


def lens(r_s, distance):
    if distance <= r_s:
        return None
    return blackhole.einstein_angle(r_s, distance), math.asin(r_s / distance)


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
        self.horizon_angle = math.asin(min(self.r_s / self.distance, 1.0))
        self.einstein_angle = min(blackhole.einstein_angle(self.r_s, self.distance), math.pi)

    def px(self, angle):
        return math.tan(min(angle, 1.5)) * self.px_per_radian

    def ribbon(self, points, colour, width_px=LINE_PX):
        p = np.asarray(points, dtype=np.float64)
        n = len(p)
        if n < 2:
            return empty()
        tangent = np.roll(p, -1, axis=0) - np.roll(p, 1, axis=0)
        view = p - self.cam
        distance = np.linalg.norm(view, axis=1)
        across = np.cross(tangent, view)
        across /= np.maximum(np.linalg.norm(across, axis=1), 1e-300)[:, None]
        half = (0.5 * width_px * self.scale / self.px_per_radian) * distance
        left = p + across * half[:, None]
        right = p - across * half[:, None]
        rgba = np.tile(np.asarray(colour, dtype=np.float64), (n, 1))
        k = np.arange(n)
        j = (k + 1) % n
        verts = np.stack([left[k], right[k], right[j], left[k], right[j], left[j]], axis=1).reshape(-1, 3)
        cols = np.stack([rgba[k], rgba[k], rgba[j], rgba[k], rgba[j], rgba[j]], axis=1).reshape(-1, 4)
        return verts, cols

    def sky_point(self, angle, degrees):
        turn = math.radians(degrees)
        across = math.cos(turn) * self.side + math.sin(turn) * self.up
        return self.cam + self.distance * (math.cos(angle) * self.ahead + math.sin(angle) * across)

    def sky_ring(self, angle, colour, width_px=LINE_PX):
        centre = self.cam + self.distance * math.cos(angle) * self.ahead
        points = circle(centre, self.distance * math.sin(angle), self.side, self.up)
        return self.ribbon(points, colour, width_px)

    def outline(self):
        return self.sky_ring(self.horizon_angle, OUTLINE, THIN_PX)

    def ring(self):
        return self.sky_ring(self.einstein_angle, EINSTEIN)

    def ring_label(self):
        ring_px = self.px(self.einstein_angle)
        if ring_px < MIN_RING_LABEL_PX * self.scale:
            return []
        inside = ring_px - self.px(self.horizon_angle) >= INSIDE_LABEL_ROOM_PX * self.scale
        where = self.sky_point(self.einstein_angle, 180.0)
        return [Label(where, RING_LABEL, EINSTEIN, "left" if inside else "right")]


def marks(centre, r_s, cam, px_per_radian, ui_scale=1.0):
    if float(np.linalg.norm(np.asarray(centre, dtype=np.float64) - np.asarray(cam, dtype=np.float64))) <= r_s:
        return Marks(*empty(), [])
    pen = Pen(centre, r_s, cam, px_per_radian, ui_scale)
    verts, cols = join([pen.outline(), pen.ring()])
    return Marks(verts, cols, pen.ring_label())


def angle_text(radians):
    degrees = math.degrees(radians)
    if degrees >= 1.0:
        return f"{degrees:.1f}°"
    if degrees * 60.0 >= 1.0:
        return f"{degrees * 60.0:.1f} arcmin"
    return f"{hud.sci(degrees * 3600.0, 3)} arcsec"


def ring_text(r_s, here):
    width = angle_text(2.0 * blackhole.einstein_angle(r_s, here))
    return f"{width} across" if width.endswith("°") else width


def fitted(first, second, joint):
    whole = first + joint + second
    return [whole] if len(whole) <= LINE_CHARS else [first, second]


def caption(r_s, here):
    lines = [("formula", "bend angle = 4GM/(c² r) = 2R/r radians"),
             ("text", "r: how close the light passes the hole"),
             ("text", "So a star right behind it becomes a ring:")]
    if here > r_s:
        lines.extend(("formula", part) for part in fitted("Einstein ring: 2 sqrt(2R/D)", f"= {ring_text(r_s, here)}", " "))
    else:
        lines.append(("text", "(no ring is seen from inside the horizon)"))
    lines.extend(("formula", part) for part in fitted(f"R = {hud.sci(r_s, 4)} km (horizon)",
                                                      f"D = {hud.sci(here, 3)} km (you)", "; "))
    lines.append(("source", SOURCE))
    return {"title": TITLE, "lines": lines}


def describe():
    log.info("black hole drawing: the horizon's outline and the Einstein ring, with the box '%s' (%s)", TITLE, SOURCE)
