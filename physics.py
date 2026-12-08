import logging
import math

import numpy as np

import kepler

log = logging.getLogger(__name__)

MAX_SUBSTEP_S = 3600.0
MAX_SUBSTEPS = 32
RAILS_ON_STEPS = 100.0
RAILS_OFF_STEPS = 120.0
MASSLESS_RAILS_ON_STEPS = 300.0
MASSLESS_RAILS_OFF_STEPS = 360.0


def rails_steps(gm):
    massive = np.asarray(gm, dtype=np.float64) > 0.0
    return (np.where(massive, RAILS_ON_STEPS, MASSLESS_RAILS_ON_STEPS),
            np.where(massive, RAILS_OFF_STEPS, MASSLESS_RAILS_OFF_STEPS))


def field(record, key, default=None):
    if isinstance(record, dict):
        value = record.get(key, default)
    else:
        value = getattr(record, key, default)
    if value is None or (isinstance(value, str) and value.strip() == ""):
        return default
    return value


def gm_of(record):
    value = field(record, "gm")
    if value is None:
        return 0.0
    value = float(value)
    if not math.isfinite(value) or value < 0.0:
        raise ValueError(f"{field(record, 'name')}: GM must be a finite number >= 0, got {value}")
    return value


class Physics:
    def __init__(self, records, states, max_substep=MAX_SUBSTEP_S, max_substeps=MAX_SUBSTEPS, rails=True):
        records = list(records)
        states = list(states)
        if len(records) != len(states):
            raise ValueError(f"{len(records)} records but {len(states)} states")
        self.max_substep = float(max_substep)
        self.max_substeps = int(max_substeps)
        self.rails_enabled = bool(rails)
        self.time = 0.0
        self.names = [str(field(r, "name")) for r in records]
        if len(set(self.names)) != len(self.names):
            raise ValueError("body names must be unique")
        self.parent = np.array([self._parent_index(field(r, "parent")) for r in records], dtype=np.int64)
        self.gm = np.array([gm_of(r) for r in records], dtype=np.float64)
        self.pos = np.array([np.asarray(s[0], dtype=np.float64).reshape(3) for s in states]).reshape(-1, 3)
        self.vel = np.array([np.asarray(s[1], dtype=np.float64).reshape(3) for s in states]).reshape(-1, 3)
        self.rails = np.zeros(len(records), dtype=bool)
        self.adrift = {}
        self._acc_cache = None
        self._rebuild()
        log.info("physics ready: %d bodies, %d massive, max sub-step %g s, at most %d sub-steps per frame, rails %s",
                 len(self.names), int(np.count_nonzero(self.gm)), self.max_substep, self.max_substeps,
                 "on" if self.rails_enabled else "off")

    def _parent_index(self, parent):
        if parent is None:
            return -1
        if isinstance(parent, (int, np.integer)):
            return int(parent)
        if parent not in self.names:
            raise ValueError(f"unknown parent {parent!r}")
        return self.names.index(parent)

    def _rebuild(self):
        n = len(self.names)
        roots = np.nonzero(self.parent < 0)[0]
        if n and len(roots) != 1:
            raise ValueError(f"exactly one body must have no parent, found {len(roots)}")
        depth = np.full(n, -1, dtype=np.int64)
        if n:
            depth[roots] = 0
        for d in range(1, n + 1):
            todo = (depth < 0) & (depth[np.maximum(self.parent, 0)] == d - 1) & (self.parent >= 0)
            if not np.any(todo):
                break
            depth[todo] = d
        if np.any(depth < 0):
            raise ValueError("parent links must form one tree")
        self.depth = depth
        self.levels = [np.nonzero(depth == d)[0] for d in range(1, int(depth.max(initial=0)) + 1)]
        self.children = [np.nonzero(self.parent == i)[0] for i in range(n)]

    def _world(self, local):
        out = local.copy()
        for level in self.levels:
            out[level] += out[self.parent[level]]
        return out

    def world_positions(self):
        return self._world(self.pos)

    def world_velocities(self):
        return self._world(self.vel)

    def _gm_effective(self):
        gm = self.gm.copy()
        moved = np.nonzero(self.rails & (self.gm != 0.0))[0]
        if len(moved) == 0:
            return gm
        target = self.parent[moved]
        while True:
            up = (target >= 0) & self.rails[np.maximum(target, 0)]
            if not up.any():
                break
            target = np.where(up, self.parent[np.maximum(target, 0)], target)
        keep = target >= 0
        np.add.at(gm, target[keep], self.gm[moved[keep]])
        gm[moved] = 0.0
        return gm

    def _start_accel(self, gm, free):
        cache, self._acc_cache = self._acc_cache, None
        if cache is not None:
            acc, old_gm, old_free, old_pos = cache
            if (len(old_free) == len(free) and np.array_equal(old_free, free) and np.array_equal(old_gm, gm)
                    and np.array_equal(old_pos, self.pos[free])):
                return acc
        return self._relative_accel(gm)

    def _accel(self, world, gm):
        src = np.nonzero(gm > 0.0)[0]
        acc = np.zeros_like(world)
        if len(src) == 0:
            return acc
        ws = world[src]
        dx = ws[:, 0][None, :] - world[:, 0][:, None]
        dy = ws[:, 1][None, :] - world[:, 1][:, None]
        dz = ws[:, 2][None, :] - world[:, 2][:, None]
        r2 = dx * dx + dy * dy + dz * dz
        r2[src, np.arange(len(src))] = np.inf
        k = gm[src][None, :] / (r2 * np.sqrt(r2))
        acc[:, 0] = (k * dx).sum(axis=1)
        acc[:, 1] = (k * dy).sum(axis=1)
        acc[:, 2] = (k * dz).sum(axis=1)
        return acc

    def _relative_accel(self, gm):
        acc = self._accel(self._world(self.pos), gm)
        rel = acc.copy()
        child = self.parent >= 0
        rel[child] -= acc[self.parent[child]]
        return rel

    def _two_body_mu(self, idx):
        return self.gm[self.parent[idx]] + self.gm[idx]

    def _update_rails(self, h):
        old = self.rails.copy()
        n = len(self.names)
        if not self.rails_enabled or n == 0:
            self.rails[:] = False
        else:
            child = np.nonzero(self.parent >= 0)[0]
            mu = self._two_body_mu(child)
            periods = np.full(len(child), np.inf)
            ok = mu > 0.0
            periods[ok] = kepler.period(self.pos[child[ok]], self.vel[child[ok]], mu[ok])
            on_steps, off_steps = rails_steps(self.gm[child])
            limit = np.where(old[child], off_steps, on_steps) * abs(h)
            new = np.zeros(n, dtype=bool)
            new[child] = periods < limit
            for level in self.levels:
                new[level] |= new[self.parent[level]]
            self.rails = new
        changed = np.nonzero(old != self.rails)[0]
        if len(changed):
            on = [self.names[i] for i in changed if self.rails[i]]
            off = [self.names[i] for i in changed if not self.rails[i]]
            if on:
                log.info("on rails (sub-step %.0f s): %s", abs(h), ", ".join(on))
            if off:
                log.info("back to N-body (sub-step %.0f s): %s", abs(h), ", ".join(off))

    def _relative_to(self, i, stop):
        r = np.zeros(3)
        v = np.zeros(3)
        while i != stop:
            r += self.pos[i]
            v += self.vel[i]
            i = int(self.parent[i])
        return r, v

    def _escaped(self):
        railed = np.nonzero(self.rails)[0]
        out = []
        if len(railed):
            loose = railed[~np.isfinite(kepler.period(self.pos[railed], self.vel[railed], self._two_body_mu(railed)))]
            for i in sorted((int(j) for j in loose), key=lambda j: self.depth[j]):
                centre = int(self.parent[i])
                if self.parent[centre] < 0:
                    continue
                while self.parent[centre] >= 0:
                    centre = int(self.parent[centre])
                    r, v = self._relative_to(i, centre)
                    mu = float(self.gm[centre] + self.gm[i])
                    if mu > 0.0 and np.isfinite(kepler.period(r, v, mu)[0]):
                        break
                out.append((i, centre, r, v, mu))
        now = {self.names[i]: self.names[centre] for i, centre, _, _, _ in out}
        if now != self.adrift:
            for name in sorted(now):
                if self.adrift.get(name) != now[name]:
                    log.info("%s is not bound to its parent any more: while its parent is on rails it follows its "
                             "two-body orbit around %s", name, now[name])
            for name in sorted(set(self.adrift) - set(now)):
                if name in self.names:
                    log.info("%s is back to its usual motion", name)
            self.adrift = now
        return out

    def substeps_for(self, dt):
        steps = max(1, math.ceil(abs(dt) / self.max_substep))
        return min(steps, self.max_substeps)

    def advance(self, dt):
        try:
            dt = float(dt)
            if dt == 0.0 or not self.names:
                return
            if not math.isfinite(dt):
                raise ValueError(f"advance needs a finite dt, got {dt}")
            steps = self.substeps_for(dt)
            h = dt / steps
            self._update_rails(h)
            escaped = self._escaped()
            free = ~self.rails
            gm = self._gm_effective()
            acc = self._start_accel(gm, free)
            for _ in range(steps):
                self.vel[free] += 0.5 * h * acc[free]
                self.pos[free] += h * self.vel[free]
                acc = self._relative_accel(gm)
                self.vel[free] += 0.5 * h * acc[free]
            self._acc_cache = (acc, gm, free.copy(), self.pos[free].copy())
            railed = np.nonzero(self.rails)[0]
            if escaped:
                railed = np.setdiff1d(railed, [item[0] for item in escaped])
            if len(railed):
                self.pos[railed], self.vel[railed] = kepler.propagate(
                    self.pos[railed], self.vel[railed], self._two_body_mu(railed), dt)
            if escaped:
                r = np.array([item[2] for item in escaped])
                v = np.array([item[3] for item in escaped])
                mu = np.array([item[4] for item in escaped])
                pulled = mu > 0.0
                if np.any(pulled):
                    r[pulled], v[pulled] = kepler.propagate(r[pulled], v[pulled], mu[pulled], dt)
                r[~pulled] += v[~pulled] * dt
                for k, (i, centre, _, _, _) in enumerate(escaped):
                    back_r, back_v = self._relative_to(int(self.parent[i]), centre)
                    self.pos[i] = r[k] - back_r
                    self.vel[i] = v[k] - back_v
            self.time += dt
        except Exception:
            log.exception("advance(%r) failed", dt)
            raise

    def local_positions(self):
        return self.pos.copy()

    def local_velocities(self):
        return self.vel.copy()

    def on_rails(self):
        return [bool(x) for x in self.rails]

    def set_gm(self, i, gm):
        i = int(i)
        gm = 0.0 if gm is None else float(gm)
        if not math.isfinite(gm) or gm < 0.0:
            raise ValueError(f"set_gm needs a finite GM >= 0, got {gm}")
        log.info("set_gm: %s GM %g -> %g km^3/s^2", self.names[i], self.gm[i], gm)
        self.gm[i] = gm

    def add_body(self, record, state):
        name = str(field(record, "name"))
        if name in self.names:
            raise ValueError(f"a body named {name!r} already exists")
        p = self._parent_index(field(record, "parent"))
        if p < 0:
            raise ValueError(f"{name}: an added body needs a parent")
        pos = np.asarray(state[0], dtype=np.float64).reshape(1, 3)
        vel = np.asarray(state[1], dtype=np.float64).reshape(1, 3)
        self.names.append(name)
        self.parent = np.append(self.parent, p)
        self.gm = np.append(self.gm, gm_of(record))
        self.pos = np.vstack([self.pos, pos])
        self.vel = np.vstack([self.vel, vel])
        self.rails = np.append(self.rails, False)
        self._rebuild()
        index = len(self.names) - 1
        log.info("add_body: %s at index %d, parent %s, GM %g km^3/s^2", name, index, self.names[p], self.gm[index])
        return index

    def remove_body(self, i):
        i = int(i)
        p = int(self.parent[i])
        if p < 0:
            raise ValueError(f"{self.names[i]} is the root and cannot be removed")
        kids = self.children[i]
        self.pos[kids] += self.pos[i]
        self.vel[kids] += self.vel[i]
        self.parent[kids] = p
        log.info("remove_body: %s (index %d); %d children now orbit %s", self.names[i], i, len(kids), self.names[p])
        del self.names[i]
        self.parent = np.delete(self.parent, i)
        self.parent[self.parent > i] -= 1
        self.gm = np.delete(self.gm, i)
        self.pos = np.delete(self.pos, i, axis=0)
        self.vel = np.delete(self.vel, i, axis=0)
        self.rails = np.delete(self.rails, i)
        self._rebuild()

    def pulls_on(self, i):
        i = int(i)
        world = self._world(self.pos)
        src = np.nonzero(self.gm > 0.0)[0]
        src = src[src != i]
        d = world[src] - world[i]
        pulls = self.gm[src][:, None] * d / (np.sqrt(np.einsum("ij,ij->i", d, d)) ** 3)[:, None]
        return [(int(j), pull) for j, pull in zip(src, pulls)]

    def energy(self):
        world = self._world(self.pos)
        wvel = self._world(self.vel)
        m = self.gm
        kinetic = 0.5 * float(np.sum(m * np.sum(wvel * wvel, axis=1)))
        src = np.nonzero(m > 0.0)[0]
        potential = 0.0
        for a_k, a in enumerate(src):
            for b in src[a_k + 1:]:
                potential -= m[a] * m[b] / float(np.linalg.norm(world[a] - world[b]))
        return kinetic + potential
