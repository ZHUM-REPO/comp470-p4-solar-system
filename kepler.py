import logging
import math

import numpy as np

log = logging.getLogger(__name__)

TWO_PI = 2.0 * math.pi
KEPLER_TOL = 1e-12
KEPLER_MAX_ITER = 50
PROPAGATE_TOL = 1e-12
PROPAGATE_MAX_ITER = 200
BRACKET_MAX_DOUBLINGS = 200
BISECT_MAX_ITER = 2200
SLOW_LOG_EVERY = 1000
slow_calls = 0


def solve_kepler(mean_anomaly, e, tol=KEPLER_TOL):
    m = np.asarray(mean_anomaly, dtype=np.float64)
    e = np.asarray(e, dtype=np.float64)
    if np.any((e < 0.0) | (e >= 1.0)):
        raise ValueError("solve_kepler needs 0 <= e < 1")
    m = np.remainder(m + math.pi, TWO_PI) - math.pi
    big_e = m + e * np.sin(m)
    for _ in range(KEPLER_MAX_ITER):
        delta_m = m - (big_e - e * np.sin(big_e))
        delta_e = delta_m / (1.0 - e * np.cos(big_e))
        big_e = big_e + delta_e
        if np.all(np.abs(delta_e) <= tol):
            return big_e
    log.warning("solve_kepler stopped after %d iterations, last step %g rad",
                KEPLER_MAX_ITER, float(np.max(np.abs(delta_e))))
    return big_e


def orbit_rotation(inclination, node, arg_periapsis):
    ci, si = math.cos(inclination), math.sin(inclination)
    cn, sn = math.cos(node), math.sin(node)
    cw, sw = math.cos(arg_periapsis), math.sin(arg_periapsis)
    return np.array([
        [cw * cn - sw * sn * ci, -sw * cn - cw * sn * ci, sn * si],
        [cw * sn + sw * cn * ci, -sw * sn + cw * cn * ci, -cn * si],
        [sw * si, cw * si, ci],
    ])


def elements_to_state(a, e, inclination, node, arg_periapsis, mean_anomaly, mu):
    if not (0.0 <= e < 1.0) or a <= 0.0:
        raise ValueError(f"elements_to_state needs an ellipse, got a={a}, e={e}")
    big_e = float(solve_kepler(mean_anomaly, e))
    ce, se = math.cos(big_e), math.sin(big_e)
    b = a * math.sqrt(1.0 - e * e)
    r_orb = np.array([a * (ce - e), b * se, 0.0])
    rate = math.sqrt(mu / a ** 3) / (1.0 - e * ce)
    v_orb = np.array([-a * se * rate, b * ce * rate, 0.0])
    rot = orbit_rotation(inclination, node, arg_periapsis)
    return rot @ r_orb, rot @ v_orb


def state_to_elements(r, v, mu):
    r = np.asarray(r, dtype=np.float64)
    v = np.asarray(v, dtype=np.float64)
    rn = np.linalg.norm(r)
    h = np.cross(r, v)
    hn = np.linalg.norm(h)
    energy = 0.5 * np.dot(v, v) - mu / rn
    if energy >= 0.0:
        raise ValueError("state_to_elements needs a bound orbit")
    a = -mu / (2.0 * energy)
    e_vec = np.cross(v, h) / mu - r / rn
    e = float(np.linalg.norm(e_vec))
    inclination = math.acos(max(-1.0, min(1.0, h[2] / hn)))
    n_vec = np.array([-h[1], h[0], 0.0])
    nn = np.linalg.norm(n_vec)
    node = math.atan2(n_vec[1], n_vec[0]) % TWO_PI if nn > 1e-12 * hn else 0.0
    n_dir = n_vec / nn if nn > 1e-12 * hn else np.array([1.0, 0.0, 0.0])
    h_dir = h / hn
    if e > 1e-12:
        arg_periapsis = math.atan2(np.dot(np.cross(n_dir, e_vec), h_dir), np.dot(n_dir, e_vec)) % TWO_PI
        nu = math.atan2(np.dot(np.cross(e_vec, r), h_dir), np.dot(e_vec, r)) % TWO_PI
    else:
        arg_periapsis = 0.0
        nu = math.atan2(np.dot(np.cross(n_dir, r), h_dir), np.dot(n_dir, r)) % TWO_PI
    big_e = 2.0 * math.atan2(math.sqrt(1.0 - e) * math.sin(nu / 2.0), math.sqrt(1.0 + e) * math.cos(nu / 2.0))
    mean_anomaly = (big_e - e * math.sin(big_e)) % TWO_PI
    return a, e, inclination, node, arg_periapsis, mean_anomaly


def period(r, v, mu):
    r = np.atleast_2d(np.asarray(r, dtype=np.float64))
    v = np.atleast_2d(np.asarray(v, dtype=np.float64))
    mu = np.broadcast_to(np.asarray(mu, dtype=np.float64), (len(r),))
    rn = np.linalg.norm(r, axis=1)
    alpha = np.zeros(len(r))
    ok = (mu > 0.0) & (rn > 0.0)
    alpha[ok] = 2.0 / rn[ok] - np.sum(v[ok] * v[ok], axis=1) / mu[ok]
    out = np.full(len(r), np.inf)
    bound = ok & (alpha > 0.0)
    out[bound] = TWO_PI * np.sqrt(1.0 / (alpha[bound] ** 3 * mu[bound]))
    return out


def stumpff(z):
    z = np.asarray(z, dtype=np.float64)
    c = np.empty_like(z)
    s = np.empty_like(z)
    pos = z > 1e-6
    neg = z < -1e-6
    mid = ~(pos | neg)
    sz = np.sqrt(z[pos])
    c[pos] = (1.0 - np.cos(sz)) / z[pos]
    s[pos] = (sz - np.sin(sz)) / sz ** 3
    sn = np.sqrt(-z[neg])
    c[neg] = (np.cosh(sn) - 1.0) / -z[neg]
    s[neg] = (np.sinh(sn) - sn) / sn ** 3
    zm = z[mid]
    c[mid] = 0.5 - zm / 24.0 + zm * zm / 720.0
    s[mid] = 1.0 / 6.0 - zm / 120.0 + zm * zm / 5040.0
    return c, s


def bisect(universal, chi, lo, hi, far, done):
    global slow_calls
    slow = int(np.count_nonzero(~done))
    done = done.copy()
    for _ in range(BISECT_MAX_ITER):
        mid = 0.5 * (lo + hi)
        f, _ = universal(mid)
        f = np.where(np.isfinite(f), f, far)
        lo = np.where(~done & (f < 0.0), mid, lo)
        hi = np.where(~done & (f >= 0.0), mid, hi)
        chi = np.where(done, chi, 0.5 * (lo + hi))
        done |= hi - lo <= PROPAGATE_TOL * np.maximum(1.0, np.abs(chi))
        if np.all(done):
            break
    else:
        log.warning("propagate: bisection stopped after %d steps for %d of %d bodies", BISECT_MAX_ITER,
                    int(np.count_nonzero(~done)), len(chi))
    slow_calls += 1
    if slow_calls % SLOW_LOG_EVERY == 1:
        log.info("propagate: Newton's method had not settled after %d steps for %d of %d bodies, so bisection "
                 "finished them (call %d of this kind; logged once every %d)", PROPAGATE_MAX_ITER, slow, len(chi),
                 slow_calls, SLOW_LOG_EVERY)
    return chi


def propagate(r, v, mu, dt):
    r0 = np.atleast_2d(np.asarray(r, dtype=np.float64))
    v0 = np.atleast_2d(np.asarray(v, dtype=np.float64))
    n = len(r0)
    mu = np.broadcast_to(np.asarray(mu, dtype=np.float64), (n,)).copy()
    dt = np.broadcast_to(np.asarray(dt, dtype=np.float64), (n,)).copy()
    if np.any(mu <= 0.0):
        raise ValueError("propagate needs mu > 0")
    rn0 = np.linalg.norm(r0, axis=1)
    vr0 = np.sum(r0 * v0, axis=1) / rn0
    alpha = 2.0 / rn0 - np.sum(v0 * v0, axis=1) / mu
    sqmu = np.sqrt(mu)
    bound = alpha > 0.0
    p = np.full(n, np.inf)
    p[bound] = TWO_PI / np.sqrt(alpha[bound] ** 3 * mu[bound])
    dt[bound] = np.fmod(dt[bound], p[bound])
    a1 = rn0 * vr0 / sqmu
    a2 = 1.0 - alpha * rn0

    def universal(x):
        z = alpha * x * x
        c, s = stumpff(z)
        f = a1 * x * x * c + a2 * x ** 3 * s + rn0 * x - sqmu * dt
        df = a1 * x * (1.0 - z * s) + a2 * x * x * c + rn0
        return f, df

    span = np.zeros(n)
    span[bound] = TWO_PI / np.sqrt(alpha[bound])
    free = ~bound
    span[free] = 0.1 * np.sqrt(rn0[free])
    with np.errstate(over="ignore", invalid="ignore"):
        for _ in range(BRACKET_MAX_DOUBLINGS if free.any() else 0):
            f_end, _ = universal(np.sign(dt) * span)
            grow = free & (np.sign(dt) * f_end < 0.0)
            if not np.any(grow):
                break
            span[grow] *= 2.0
    lo = np.where(dt >= 0.0, 0.0, -span)
    hi = np.where(dt >= 0.0, span, 0.0)
    chi = np.where(bound, sqmu * alpha * dt, 0.5 * (lo + hi))
    chi = np.clip(chi, lo, hi)
    done = dt == 0.0
    chi[done] = 0.0
    far = np.where(dt >= 0.0, np.inf, -np.inf)
    with np.errstate(over="ignore", invalid="ignore"):
        for _ in range(PROPAGATE_MAX_ITER):
            f, df = universal(chi)
            f = np.where(np.isfinite(f), f, far)
            lo = np.where(f < 0.0, chi, lo)
            hi = np.where(f >= 0.0, chi, hi)
            newton = chi - f / df
            inside = (newton >= lo) & (newton <= hi) & np.isfinite(newton)
            nxt = np.where(inside, newton, 0.5 * (lo + hi))
            step = np.abs(nxt - chi)
            chi = np.where(done, chi, nxt)
            done |= (step <= PROPAGATE_TOL * np.maximum(1.0, np.abs(chi))) | (hi - lo <= PROPAGATE_TOL * np.maximum(1.0, np.abs(chi)))
            if np.all(done):
                break
        else:
            chi = bisect(universal, chi, lo, hi, far, done)
    z = alpha * chi * chi
    c, s = stumpff(z)
    f = 1.0 - chi * chi / rn0 * c
    g = dt - chi ** 3 * s / sqmu
    r1 = f[:, None] * r0 + g[:, None] * v0
    rn1 = np.linalg.norm(r1, axis=1)
    fdot = sqmu / (rn1 * rn0) * (alpha * chi ** 3 * s - chi)
    gdot = 1.0 - chi * chi / rn1 * c
    v1 = fdot[:, None] * r0 + gdot[:, None] * v0
    return r1, v1
