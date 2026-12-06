import logging
import math

import numpy as np

log = logging.getLogger(__name__)

SAMPLES = 256
SMALL_SAMPLES = 96
NEAR_STEPS = 40
NEAR_MIN_RAD = 1e-8
ESCAPE_REACH = 6.0
ESCAPE_MARGIN_RAD = 1e-3
CIRCULAR_E = 1e-9
FADE = 0.8
WHITE_MIX = 0.3
ALPHA = {"planet": 0.55, "asteroid": 0.4, "moon": 0.4, "star": 0.4}
SMALL_MOON_ALPHA = 0.18
SELECTED_ALPHA = 0.95


def anomaly_steps(span, samples):
    reach = min(2.0 * span / samples, 0.5 * span)
    near = np.geomspace(NEAR_MIN_RAD, reach, NEAR_STEPS)
    return np.unique(np.concatenate([np.linspace(0.0, span, samples + 1), near, span - near]))


def bound_rings(r, v, mu, samples=SAMPLES):
    r = np.asarray(r, dtype=float).reshape(-1, 3)
    v = np.asarray(v, dtype=float).reshape(-1, 3)
    mu = np.asarray(mu, dtype=float).reshape(-1)
    rn = np.linalg.norm(r, axis=1)
    v2 = np.einsum("ij,ij->i", v, v)
    rv = np.einsum("ij,ij->i", r, v)
    h = np.cross(r, v)
    hn = np.linalg.norm(h, axis=1)
    e_vec = ((v2 - mu / rn)[:, None] * r - rv[:, None] * v) / mu[:, None]
    e = np.linalg.norm(e_vec, axis=1)
    a = 1.0 / (2.0 / rn - v2 / mu)
    w = h / hn[:, None]
    round_ = e < CIRCULAR_E
    safe_e = np.where(round_, 1.0, e)
    p = np.where(round_[:, None], r / rn[:, None], e_vec / safe_e[:, None])
    q = np.cross(w, p)
    cos_e0 = (1.0 - rn / a) / safe_e
    sin_e0 = rv / (safe_e * np.sqrt(mu * a))
    e0 = np.where(round_, 0.0, np.arctan2(sin_e0, cos_e0))
    steps = anomaly_steps(2.0 * np.pi, samples)
    anomaly = e0[:, None] + steps[None, :]
    x = a[:, None] * (np.cos(anomaly) - e[:, None])
    y = (a * np.sqrt(np.maximum(1.0 - e * e, 0.0)))[:, None] * np.sin(anomaly)
    points = x[..., None] * p[:, None, :] + y[..., None] * q[:, None, :]
    mean = anomaly - e[:, None] * np.sin(anomaly)
    fraction = (mean - mean[:, :1]) / (2.0 * np.pi)
    return points, fraction


def escape_path(r, v, mu, samples=SAMPLES, reach=ESCAPE_REACH):
    r = np.asarray(r, dtype=float)
    v = np.asarray(v, dtype=float)
    rn = float(np.linalg.norm(r))
    h = np.cross(r, v)
    hn = float(np.linalg.norm(h))
    if rn <= 0.0 or hn <= 0.0 or mu <= 0.0:
        return None
    e_vec = ((float(v @ v) - mu / rn) * r - float(r @ v) * v) / mu
    e = float(np.linalg.norm(e_vec))
    if e < 1.0:
        return None
    p_hat = e_vec / e
    q_hat = np.cross(h / hn, p_hat)
    semi_latus = hn * hn / mu
    nu0 = math.atan2(float(r @ q_hat), float(r @ p_hat))
    limit = math.acos(-1.0 / e) - ESCAPE_MARGIN_RAD
    nu_far = math.acos(min(max((semi_latus / (reach * rn) - 1.0) / e, -1.0), 1.0))
    nu_end = min(limit, nu_far)
    if nu_end <= nu0:
        return None
    steps = anomaly_steps(nu_end - nu0, samples)
    nu = nu0 + steps
    radius = semi_latus / (1.0 + e * np.cos(nu))
    points = radius[:, None] * (np.cos(nu)[:, None] * p_hat + np.sin(nu)[:, None] * q_hat)
    return points, steps / steps[-1]


def segments(points, fraction, colour, alpha):
    points = np.asarray(points, dtype=float).reshape(-1, points.shape[-2], 3)
    fraction = np.asarray(fraction, dtype=float).reshape(-1, fraction.shape[-1])
    verts = np.stack([points[:, :-1], points[:, 1:]], axis=2).reshape(-1, 3)
    ends = np.stack([fraction[:, :-1], fraction[:, 1:]], axis=2).reshape(len(points), -1)
    shade = np.asarray(alpha, dtype=float).reshape(-1, 1) * (1.0 - FADE * np.clip(ends, 0.0, 1.0))
    rgb = np.broadcast_to(np.asarray(colour, dtype=float).reshape(-1, 1, 3), (len(points), ends.shape[1], 3))
    cols = np.concatenate([rgb, shade[..., None]], axis=2).reshape(-1, 4)
    return verts, cols.astype(np.float32)


class OrbitRings:
    def __init__(self):
        self.enabled = True
        self.failed = False
        self.summary = None
        self.escaping = set()

    def toggle(self):
        self.enabled = not self.enabled
        log.info("orbit rings %s", "on" if self.enabled else "off")
        return self.enabled

    def styles(self, idx, kinds, small, selected, colours):
        alpha = np.array([SELECTED_ALPHA if i == selected else SMALL_MOON_ALPHA if small[i]
                          else ALPHA.get(kinds[i], ALPHA["moon"]) for i in idx], dtype=float)
        colour = (1.0 - WHITE_MIX) * np.asarray(colours, dtype=float)[idx] + WHITE_MIX
        return colour, alpha

    def geometry(self, mask, parent, local, velocity, gm, world, colours, kinds, small, selected, names=None):
        if not self.enabled or self.failed:
            return None
        try:
            return self.build(mask, parent, local, velocity, gm, world, colours, kinds, small, selected, names)
        except Exception:
            self.failed = True
            log.exception("orbit rings could not be worked out; they are off from now on")
            return None

    def build(self, mask, parent, local, velocity, gm, world, colours, kinds, small, selected, names):
        parent = np.asarray(parent, dtype=int)
        local = np.asarray(local, dtype=float)
        velocity = np.asarray(velocity, dtype=float)
        gm = np.asarray(gm, dtype=float)
        world = np.asarray(world, dtype=float)
        small = np.asarray(small, dtype=bool)
        idx = np.flatnonzero(np.asarray(mask, dtype=bool) & (parent >= 0))
        mu = gm[parent[idx]] + gm[idx]
        r, v = local[idx], velocity[idx]
        rn = np.linalg.norm(r, axis=1)
        v2 = np.einsum("ij,ij->i", v, v)
        hn = np.linalg.norm(np.cross(r, v), axis=1)
        usable = np.isfinite(mu) & (mu > 0.0) & (rn > 0.0) & (hn > 0.0) & np.all(np.isfinite(r), axis=1) & \
            np.all(np.isfinite(v), axis=1)
        energy = np.where(usable, 0.5 * v2 - mu / np.where(rn > 0.0, rn, 1.0), np.inf)
        bound = usable & (energy < 0.0)
        verts, cols = [], []
        for group, count in ((bound & ~small[idx], SAMPLES), (bound & small[idx], SMALL_SAMPLES)):
            if not group.any():
                continue
            points, fraction = bound_rings(r[group], v[group], mu[group], count)
            ok = np.all(np.isfinite(points), axis=(1, 2))
            members = idx[group][ok]
            colour, alpha = self.styles(members, kinds, small, selected, colours)
            seg, col = segments(points[ok] + world[parent[members]][:, None, :], fraction[ok], colour, alpha)
            verts.append(seg)
            cols.append(col)
        escaping = set()
        for k in np.flatnonzero(usable & ~bound):
            i = int(idx[k])
            path = escape_path(r[k], v[k], float(mu[k]))
            escaping.add(i)
            if path is None:
                continue
            colour, alpha = self.styles([i], kinds, small, selected, colours)
            seg, col = segments(path[0][None] + world[parent[i]], path[1][None], colour, alpha)
            verts.append(seg)
            cols.append(col)
        self.note(len(idx), int(bound.sum()), escaping, int((~usable).sum()), names)
        if not verts:
            return np.zeros((0, 3)), np.zeros((0, 4), dtype=np.float32)
        return np.vstack(verts), np.vstack(cols)

    def note(self, asked, bound, escaping, unusable, names):
        summary = (asked, bound, len(escaping), unusable)
        if summary != self.summary:
            log.debug("orbit rings: %d asked for, %d closed orbits, %d escape paths, %d without a usable state",
                      *summary)
            self.summary = summary
        for i in sorted(escaping - self.escaping):
            label = names[i] if names is not None and i < len(names) else f"body {i}"
            log.info("%s is on an escape path from its parent; its ring is drawn as an open curve", label)
        self.escaping = escaping
