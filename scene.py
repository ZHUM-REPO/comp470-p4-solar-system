import itertools
import logging
import math

import numpy as np

from common import normalize, rotate, scale
from assets import ALBEDOS, ELLIPSOIDS, RINGS, SHAPES, TEXTURES

log = logging.getLogger(__name__)

SECONDS_PER_HOUR = 3600.0
KINDS = ("star", "planet", "moon", "asteroid", "black hole", "vanished")
ECLIPTIC_OBLIQUITY_DEG = 84381.448 / 3600.0
UP = np.array([0.0, 1.0, 0.0])
DEFAULT_COLOUR = (0.8, 0.8, 0.8)
STAR_SURFACE = (1.0, 1.0, 1.0)
DISPLAY_GAMMA = 2.2
SIZE_TOLERANCE = 0.01
EXTENT_TOLERANCE = 0.10
LOCK_MIN_SINE = 1e-6
VERSIONS = itertools.count(1)


def pole_direction(ra_deg, dec_deg):
    ra, dec = math.radians(ra_deg), math.radians(dec_deg)
    x_eq, y_eq, z_eq = math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec)
    e = math.radians(ECLIPTIC_OBLIQUITY_DEG)
    y_ecl = math.cos(e) * y_eq + math.sin(e) * z_eq
    z_ecl = -math.sin(e) * y_eq + math.cos(e) * z_eq
    return np.array([x_eq, z_ecl, -y_ecl])


def align_up_to(axis):
    axis = normalize(np.asarray(axis, dtype=float))
    cosine = float(np.clip(UP @ axis, -1.0, 1.0))
    hinge = np.cross(UP, axis)
    if np.linalg.norm(hinge) < 1e-9:
        return np.eye(4) if cosine > 0 else rotate((1.0, 0.0, 0.0), 180.0)
    return rotate(hinge, math.degrees(math.acos(cosine)))


def parse_colour(value, name="body"):
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return DEFAULT_COLOUR
    if isinstance(value, str):
        text = value.strip().lstrip("#")
        try:
            if len(text) != 6:
                raise ValueError(text)
            return tuple(int(text[k:k + 2], 16) / 255.0 for k in (0, 2, 4))
        except ValueError:
            log.warning("%s: colour %r is not #rrggbb, using light grey", name, value)
            return DEFAULT_COLOUR
    rgb = [float(c) for c in list(value)[:3]]
    if len(rgb) != 3:
        log.warning("%s: colour %r does not have 3 parts, using light grey", name, value)
        return DEFAULT_COLOUR
    if max(rgb) > 1.0:
        rgb = [c / 255.0 for c in rgb]
    return tuple(rgb)


def record_value(record, key):
    value = record.get(key) if isinstance(record, dict) else getattr(record, key, None)
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return None
    return value


def record_number(record, key):
    value = record_value(record, key)
    if value is None:
        return None
    value = float(value)
    if not math.isfinite(value):
        raise ValueError(f"{record_value(record, 'name')}: {key} is not a finite number")
    return value


class Body:
    def __init__(self, name, kind, radius_eq=None, radius_pol=None, rotation_hours=None, obliquity_deg=0.0,
                 pole_ra_deg=None, pole_dec_deg=None, color=DEFAULT_COLOUR, albedo=None, radius_mid=None):
        if kind not in KINDS:
            raise ValueError(f"{name}: unknown kind {kind!r}, expected one of {KINDS}")
        if radius_eq is not None and radius_eq <= 0:
            raise ValueError(f"{name}: equatorial radius must be positive, got {radius_eq}")
        if radius_pol is not None and (radius_eq is None or not 0 < radius_pol <= radius_eq):
            raise ValueError(f"{name}: polar radius {radius_pol} must be positive and at most the equatorial radius")
        if radius_mid is not None and (radius_eq is None or not 0 < radius_mid <= radius_eq):
            raise ValueError(f"{name}: second equatorial radius {radius_mid} must be positive and at most the first")
        if (pole_ra_deg is None) != (pole_dec_deg is None):
            raise ValueError(f"{name}: give both the pole's right ascension and declination, or neither")
        if albedo is not None and not 0.0 <= albedo <= 1.0:
            raise ValueError(f"{name}: albedo must be between 0 and 1, got {albedo}")
        self.name = name
        self.kind = kind
        self.radius_eq = None if radius_eq is None else float(radius_eq)
        self.radius_pol = self.radius_eq if radius_pol is None else float(radius_pol)
        self.radius_mid = self.radius_eq if radius_mid is None else float(radius_mid)
        self.rotation_hours = None if not rotation_hours else float(rotation_hours)
        self.obliquity_deg = float(obliquity_deg)
        self.pole = None if pole_ra_deg is None else pole_direction(float(pole_ra_deg), float(pole_dec_deg))
        self._tilt = None
        self.albedo = None if albedo is None else float(albedo)
        self.dot_color = tuple(float(c) for c in color)
        if kind == "star":
            self.color = STAR_SURFACE
        elif albedo is not None:
            self.color = (self.albedo ** (1.0 / DISPLAY_GAMMA),) * 3
        else:
            self.color = self.dot_color
        self.texture = TEXTURES.get(name)
        self.shape_model = SHAPES.get(name)
        self.rings = RINGS.get(name, [])
        if self.shape_model is not None:
            catalogue = 0.5 * self.shape_model.diameter_km
            if self.radius_eq is None:
                self.radius_eq = catalogue
            elif abs(self.radius_eq - catalogue) > SIZE_TOLERANCE * catalogue:
                log.warning("%s: radius %.6g km given, but its shape model's catalogue entry says %.6g km; using the "
                            "given radius", name, self.radius_eq, catalogue)
            self.radius_pol = self.radius_mid = self.radius_eq
        self.locked = kind == "moon" and self.texture is not None
        self.parent = None
        self.children = []
        self.local = np.zeros(3)
        self.local_vel = np.zeros(3)
        self.world = np.zeros(3)

    @classmethod
    def from_record(cls, record):
        name = str(record_value(record, "name"))
        kind = str(record_value(record, "kind"))
        radius_eq = record_number(record, "radius_eq")
        radius_pol = record_number(record, "radius_polar")
        radius_mid = None
        ellipsoid = ELLIPSOIDS.get(name)
        if ellipsoid is not None and name not in SHAPES:
            long_axis, mid_axis, short_axis = sorted(ellipsoid.axes_km, reverse=True)
            mean = (long_axis * mid_axis * short_axis) ** (1.0 / 3.0) / 2.0
            if radius_eq is not None and abs(radius_eq - mean) > EXTENT_TOLERANCE * mean:
                log.warning("%s: table radius %.6g km and the mean of its extent, %.6g km, differ by more than "
                            "%.0f%%", name, radius_eq, mean, 100.0 * EXTENT_TOLERANCE)
            radius_eq, radius_mid, radius_pol = long_axis / 2.0, mid_axis / 2.0, short_axis / 2.0
        if radius_eq is not None and radius_pol is not None and radius_pol > radius_eq:
            log.warning("%s: polar radius %.6g km is above the equatorial %.6g km; using the equatorial for both",
                        name, radius_pol, radius_eq)
            radius_pol = radius_eq
        albedo = ALBEDOS.get(name)
        obliquity = record_number(record, "obliquity")
        return cls(name, kind, radius_eq=radius_eq, radius_pol=radius_pol, radius_mid=radius_mid,
                   rotation_hours=record_number(record, "rotation_h"),
                   obliquity_deg=0.0 if obliquity is None else obliquity,
                   pole_ra_deg=record_number(record, "pole_ra"), pole_dec_deg=record_number(record, "pole_dec"),
                   color=parse_colour(record_value(record, "colour"), name),
                   albedo=None if albedo is None else albedo.value)

    @property
    def has_size(self):
        return self.radius_eq is not None

    def lock_frame(self):
        if not self.locked or self.parent is None or self.parent.kind != "planet":
            return None
        distance = float(np.linalg.norm(self.local))
        speed = float(np.linalg.norm(self.local_vel))
        normal = np.cross(self.local, self.local_vel)
        size = float(np.linalg.norm(normal))
        if distance == 0.0 or speed == 0.0 or size <= LOCK_MIN_SINE * distance * speed:
            return None
        north = normal / size
        if north @ UP < 0.0:
            north = -north
        toward = -self.local / distance
        toward = toward - (toward @ north) * north
        return toward / np.linalg.norm(toward), north

    def axis(self):
        frame = self.lock_frame()
        if frame is not None:
            return frame[1]
        if self.pole is not None:
            return self.pole
        return (rotate((1.0, 0.0, 0.0), self.obliquity_deg) @ np.array([0.0, 1.0, 0.0, 0.0]))[:3]

    def tilt_deg(self):
        return math.degrees(math.acos(float(np.clip(UP @ self.axis(), -1.0, 1.0))))

    def spin_period_hours(self):
        if self.rotation_hours is None:
            return None
        if self.pole is None and self.obliquity_deg > 90.0:
            return abs(self.rotation_hours)
        return self.rotation_hours

    def spin_deg(self, t):
        period = self.spin_period_hours()
        if period is None:
            return 0.0
        return (360.0 * t / (period * SECONDS_PER_HOUR)) % 360.0

    def tilt_matrix(self):
        key = (self.obliquity_deg, None if self.pole is None else tuple(float(x) for x in self.pole))
        found = self._tilt
        if found is None or found[0] != key:
            matrix = align_up_to(self.pole) if self.pole is not None else rotate((1.0, 0.0, 0.0), self.obliquity_deg)
            matrix.setflags(write=False)
            found = (key, matrix)
            self._tilt = found
        return found[1]

    def orientation(self, t):
        frame = self.lock_frame()
        if frame is not None:
            toward, north = frame
            turn = np.eye(4)
            turn[:3, 0] = toward
            turn[:3, 1] = north
            turn[:3, 2] = np.cross(toward, north)
            return turn
        return self.tilt_matrix() @ rotate((0.0, 1.0, 0.0), self.spin_deg(t))

    def look(self):
        if self.shape_model is not None:
            return f"shape model shapes/{self.shape_model.file}"
        if self.texture is not None and self.locked:
            return f"map textures/{self.texture.file}, 0 longitude kept toward its planet"
        if self.texture is not None:
            return f"map textures/{self.texture.file}"
        if not self.has_size:
            return "dot only, size not measured"
        if self.albedo is not None:
            return f"no map, grey at albedo {self.albedo:g}"
        return "no map, flat colour"

    def shape(self, t, shrink=0.0):
        if not self.has_size:
            raise ValueError(f"{self.name} has no measured size, so it has no shape to draw")
        return self.orientation(t) @ scale(self.radius_eq - shrink, self.radius_pol - shrink, self.radius_mid - shrink)


class Scene:
    def __init__(self):
        self.bodies = []
        self.by_name = {}
        self.version = next(VERSIONS)
        self.world_array = None
        self._stars = (None, [])

    def changed(self):
        self.version = next(VERSIONS)
        self.world_array = None

    @classmethod
    def from_records(cls, records, locals_km, velocities=None):
        scene = cls()
        records = list(records)
        if len(records) != len(locals_km):
            raise ValueError(f"{len(records)} records but {len(locals_km)} positions")
        if velocities is not None and len(velocities) != len(records):
            raise ValueError(f"{len(records)} records but {len(velocities)} velocities")
        for k, (record, local) in enumerate(zip(records, locals_km)):
            parent_name = record_value(record, "parent")
            parent = None if parent_name is None else scene.get(str(parent_name))
            if parent_name is not None and parent is None:
                raise ValueError(f"{record_value(record, 'name')}: its parent {parent_name!r} must come before it")
            scene.add(Body.from_record(record), parent, local,
                      velocity=None if velocities is None else velocities[k])
        sized = sum(1 for body in scene.bodies if body.has_size)
        mapped = sum(1 for body in scene.bodies if body.texture is not None or body.shape_model is not None)
        log.info("scene built from %d records: %d with a size, %d with a NASA map or model, %d ringed, %d moons "
                 "keeping one face to their planet", len(scene.bodies), sized, mapped,
                 sum(1 for body in scene.bodies if body.rings), sum(1 for body in scene.bodies if body.locked))
        return scene

    def add(self, body, parent=None, local=(0.0, 0.0, 0.0), index=None, velocity=None):
        if body.name in self.by_name:
            raise ValueError(f"a body called {body.name} is already in the scene")
        if parent is not None and self.by_name.get(parent.name) is not parent:
            raise ValueError(f"parent {parent.name} of {body.name} is not in the scene")
        local = np.array(local, dtype=float)
        if local.shape != (3,) or not np.all(np.isfinite(local)):
            raise ValueError(f"{body.name}: local position must be 3 finite numbers, got {local}")
        if index is None:
            index = len(self.bodies)
        if not 0 <= index <= len(self.bodies):
            raise ValueError(f"{body.name}: index {index} is outside 0..{len(self.bodies)}")
        if velocity is not None:
            velocity = np.array(velocity, dtype=float)
            if velocity.shape != (3,) or not np.all(np.isfinite(velocity)):
                raise ValueError(f"{body.name}: velocity must be 3 finite numbers, got {velocity}")
            body.local_vel = velocity
        body.parent = parent
        body.local = local
        if parent is not None:
            parent.children.append(body)
        self.bodies.insert(index, body)
        self.by_name[body.name] = body
        body.world = body.local + parent.world if parent is not None else body.local.copy()
        self.changed()
        log.debug("added %s (%s) under %s at index %d", body.name, body.kind, parent.name if parent else "the root",
                  index)
        return body

    def get(self, name):
        return self.by_name.get(name)

    def names(self):
        return [body.name for body in self.bodies]

    def set_local(self, name, position):
        body = self.by_name[name]
        position = np.asarray(position, dtype=float)
        if position.shape != (3,) or not np.all(np.isfinite(position)):
            raise ValueError(f"{name}: bad local position {position}")
        body.local = position.copy()
        self.world_array = None

    def set_locals(self, positions):
        positions = np.asarray(positions, dtype=float)
        if positions.shape != (len(self.bodies), 3):
            raise ValueError(f"expected {len(self.bodies)} positions of 3 numbers, got an array of shape "
                             f"{positions.shape}")
        if not np.all(np.isfinite(positions)):
            bad = [self.bodies[i].name for i in np.nonzero(~np.isfinite(positions).all(axis=1))[0][:5]]
            raise ValueError(f"positions that are not finite for {bad}")
        for body, position in zip(self.bodies, positions):
            body.local = position.copy()
        self.world_array = None

    def set_velocities(self, velocities):
        velocities = np.asarray(velocities, dtype=float)
        if velocities.shape != (len(self.bodies), 3):
            raise ValueError(f"expected {len(self.bodies)} velocities of 3 numbers, got an array of shape "
                             f"{velocities.shape}")
        if not np.all(np.isfinite(velocities)):
            bad = [self.bodies[i].name for i in np.nonzero(~np.isfinite(velocities).all(axis=1))[0][:5]]
            raise ValueError(f"velocities that are not finite for {bad}")
        for body, velocity in zip(self.bodies, velocities):
            body.local_vel = velocity.copy()

    def sync(self, positions, velocities, world):
        n = len(self.bodies)
        arrays = []
        for what, values in (("positions", positions), ("velocities", velocities), ("world positions", world)):
            values = np.asarray(values, dtype=float)
            if values.shape != (n, 3):
                raise ValueError(f"expected {n} {what} of 3 numbers, got an array of shape {values.shape}")
            if not np.isfinite(values).all():
                bad = [self.bodies[i].name for i in np.nonzero(~np.isfinite(values).all(axis=1))[0][:5]]
                raise ValueError(f"{what} that are not finite for {bad}")
            arrays.append(values)
        positions, velocities, world = arrays
        for body, local, velocity, where in zip(self.bodies, positions, velocities, world):
            body.local = local
            body.local_vel = velocity
            body.world = where
        self.world_array = world

    def positions(self):
        world = self.world_array
        if world is not None and len(world) == len(self.bodies):
            return world
        return np.array([body.world for body in self.bodies], dtype=float).reshape(-1, 3)

    def update_world(self):
        self.world_array = None
        pending = [body for body in self.bodies if body.parent is None]
        done = 0
        while pending:
            body = pending.pop()
            body.world = body.local + body.parent.world if body.parent is not None else body.local.copy()
            pending.extend(body.children)
            done += 1
        if done != len(self.bodies):
            raise RuntimeError(f"the hierarchy reaches {done} of {len(self.bodies)} bodies; a parent link is broken")

    def remove(self, body):
        if self.by_name.get(body.name) is not body:
            raise ValueError(f"{body.name} is not in the scene")
        self.update_world()
        new_parent = body.parent
        for child in body.children:
            child.local = child.world - new_parent.world if new_parent is not None else child.world.copy()
            child.parent = new_parent
            if new_parent is not None:
                new_parent.children.append(child)
            log.debug("moved %s from %s to %s, keeping its world position", child.name, body.name,
                      new_parent.name if new_parent else "the root")
        moved = len(body.children)
        body.children = []
        if new_parent is not None:
            new_parent.children.remove(body)
        body.parent = None
        self.bodies.remove(body)
        del self.by_name[body.name]
        self.changed()
        self.update_world()
        log.info("removed %s; %d children moved to %s; %d bodies left", body.name, moved,
                 new_parent.name if new_parent else "the root", len(self.bodies))

    def stars(self):
        version, stars = self._stars
        if version != self.version:
            stars = [body for body in self.bodies if body.kind == "star"]
            self._stars = (self.version, stars)
        return list(stars)
