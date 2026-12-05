import json
import logging
import math
from pathlib import Path

import numpy as np

from sandbox import AU_KM, ecliptic_to_world, field

log = logging.getLogger(__name__)

DATA_FILE = Path(__file__).with_name("demo_bodies.json")
MAX_SUBSTEP_S = 3600.0
MAX_SUBSTEPS = 400
RAILS_STEPS_PER_ORBIT = 100.0


class FakePhysics:
    def __init__(self, records, states):
        self.names = [field(r, "name") for r in records]
        self.parent = [self.names.index(field(r, "parent")) if field(r, "parent") else -1 for r in records]
        self.gm = np.array([field(r, "gm", 0.0) or 0.0 for r in records], dtype=np.float64)
        n = len(records)
        self.pos = np.zeros((n, 3))
        self.vel = np.zeros((n, 3))
        for i in self._order():
            p, v = states[i]
            base_p = self.pos[self.parent[i]] if self.parent[i] >= 0 else 0.0
            base_v = self.vel[self.parent[i]] if self.parent[i] >= 0 else 0.0
            self.pos[i] = base_p + np.asarray(p, dtype=np.float64)
            self.vel[i] = base_v + np.asarray(v, dtype=np.float64)
        self.rails = np.zeros(n, dtype=bool)
        log.info("fake physics ready with %d bodies", n)

    def _order(self):
        done, order = set(), []
        while len(order) < len(self.parent):
            for i, p in enumerate(self.parent):
                if i not in done and (p < 0 or p in done):
                    done.add(i)
                    order.append(i)
        return order

    def _accel(self, pos, active):
        massive = np.nonzero((self.gm > 0.0) & active)[0]
        acc = np.zeros_like(pos)
        for j in massive:
            d = pos[j] - pos
            r3 = np.sum(d * d, axis=1) ** 1.5
            r3[j] = np.inf
            acc += self.gm[j] * d / r3[:, None]
        return acc

    def _period(self, i):
        p = self.parent[i]
        if p < 0 or self.gm[p] <= 0.0:
            return math.inf
        r = np.linalg.norm(self.pos[i] - self.pos[p])
        return 2.0 * math.pi * math.sqrt(r ** 3 / self.gm[p])

    def advance(self, dt):
        if dt == 0.0:
            return
        steps = min(MAX_SUBSTEPS, max(1, math.ceil(abs(dt) / MAX_SUBSTEP_S)))
        h = dt / steps
        self.rails = np.array([self._period(i) < RAILS_STEPS_PER_ORBIT * abs(h) for i in range(len(self.names))])
        free = ~self.rails
        rel = {}
        for i in np.nonzero(self.rails)[0]:
            p = self.parent[i]
            rel[i] = (self.pos[i] - self.pos[p], self.vel[i] - self.vel[p])
        acc = self._accel(self.pos, free)
        for _ in range(steps):
            self.vel[free] += 0.5 * h * acc[free]
            self.pos[free] += h * self.vel[free]
            acc = self._accel(self.pos, free)
            self.vel[free] += 0.5 * h * acc[free]
        for i in self._order():
            if i in rel:
                p = self.parent[i]
                r, v = rel[i]
                n_rate = math.sqrt(self.gm[p] / np.linalg.norm(r) ** 3)
                axis = np.cross(r, v)
                axis /= np.linalg.norm(axis)
                r2, v2 = rotate(r, axis, n_rate * dt), rotate(v, axis, n_rate * dt)
                self.pos[i] = self.pos[p] + r2
                self.vel[i] = self.vel[p] + v2

    def local_positions(self):
        out = self.pos.copy()
        for i, p in enumerate(self.parent):
            if p >= 0:
                out[i] -= self.pos[p]
        return out

    def local_velocities(self):
        out = self.vel.copy()
        for i, p in enumerate(self.parent):
            if p >= 0:
                out[i] -= self.vel[p]
        return out

    def on_rails(self):
        return self.rails.copy()

    def set_gm(self, i, gm):
        log.info("set_gm(%d, %g)", i, gm)
        self.gm[i] = gm

    def add_body(self, record, state):
        name = field(record, "name")
        p = self.names.index(field(record, "parent"))
        self.names.append(name)
        self.parent.append(p)
        self.gm = np.append(self.gm, field(record, "gm", 0.0) or 0.0)
        self.pos = np.vstack([self.pos, self.pos[p] + state[0]])
        self.vel = np.vstack([self.vel, self.vel[p] + state[1]])
        self.rails = np.append(self.rails, False)
        log.info("add_body(%s) at index %d", name, len(self.names) - 1)
        return len(self.names) - 1

    def remove_body(self, i):
        log.info("remove_body(%d) %s", i, self.names[i])
        gp = self.parent[i]
        self.parent = [gp if p == i else p for p in self.parent]
        self.parent = [p - 1 if p > i else p for k, p in enumerate(self.parent) if k != i]
        del self.names[i]
        self.gm = np.delete(self.gm, i)
        self.pos = np.delete(self.pos, i, axis=0)
        self.vel = np.delete(self.vel, i, axis=0)
        self.rails = np.delete(self.rails, i)

    def pulls_on(self, i):
        out = []
        for j in np.nonzero(self.gm > 0.0)[0]:
            if j == i:
                continue
            d = self.pos[j] - self.pos[i]
            out.append((int(j), self.gm[j] * d / np.linalg.norm(d) ** 3))
        return out


def rotate(v, axis, angle):
    c, s = math.cos(angle), math.sin(angle)
    return v * c + np.cross(axis, v) * s + axis * np.dot(axis, v) * (1.0 - c)


def load_demo(path=DATA_FILE):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    records = data["bodies"]
    by_name = {r["name"]: r for r in records}
    states = []
    for r in records:
        if r["parent"] is None:
            states.append((np.zeros(3), np.zeros(3)))
            continue
        radius = r["orbit_au"] * AU_KM if r.get("orbit_au") else r["orbit_km"]
        gm_parent = by_name[r["parent"]]["gm"]
        speed = math.sqrt((gm_parent + (r["gm"] or 0.0)) / radius)
        a = math.radians(r["phase_deg"])
        pos = ecliptic_to_world(np.array([radius * math.cos(a), radius * math.sin(a), 0.0]))
        vel = ecliptic_to_world(np.array([-speed * math.sin(a), speed * math.cos(a), 0.0]))
        states.append((pos, vel))
    log.info("demo data loaded from %s (%d bodies)", path, len(records))
    return records, states, data["start_epoch"]
