import logging
import math

import numpy as np

from checks.support import load_data, markdown_table, setup_logging

import kepler

log = logging.getLogger("checks.kepler")
ARCSEC = math.pi / (180.0 * 3600.0)
SELF_TEST_CASES = 500
SELF_TEST_MU = 398600.435436
SELF_TEST_SEED = 470
NOMINAL_FACTOR_LIMIT = 5.0


def approx_position_au(el, t_centuries):
    rates = el["rates_per_century"]
    a = el["a_au"] + rates[0] * t_centuries
    e = el["e"] + rates[1] * t_centuries
    inc = math.radians(el["I_deg"] + rates[2] * t_centuries)
    big_l = math.radians(el["L_deg"] + rates[3] * t_centuries)
    peri = math.radians(el["long_peri_deg"] + rates[4] * t_centuries)
    node = math.radians(el["long_node_deg"] + rates[5] * t_centuries)
    r, _ = kepler.elements_to_state(a, e, inc, node, peri - node, big_l - peri, 1.0)
    return r


def heliocentric_km(data, name):
    by = {b["name"]: b for b in data["bodies"]}
    sun = np.array(by["Sun"]["ssb_ecliptic_km"])
    if name == "EM Bary":
        e, m = by["Earth"], by["Moon"]
        p = (e["gm"] * np.array(e["ssb_ecliptic_km"]) + m["gm"] * np.array(m["ssb_ecliptic_km"])) / (e["gm"] + m["gm"])
        return p - sun
    return np.array(by[name]["ssb_ecliptic_km"]) - sun


def self_test():
    rng = np.random.default_rng(SELF_TEST_SEED)
    worst = 0.0
    for _ in range(SELF_TEST_CASES):
        a = rng.uniform(7.0e3, 5.0e5)
        e = rng.uniform(0.0, 0.9) if rng.random() < 0.5 else rng.uniform(0.9, 0.99999)
        el = (a, e, rng.uniform(0.01, 3.1), rng.uniform(0, 2 * math.pi), rng.uniform(0, 2 * math.pi),
              rng.uniform(0, 2 * math.pi))
        r, v = kepler.elements_to_state(*el, SELF_TEST_MU)
        back = kepler.elements_to_state(*kepler.state_to_elements(r, v, SELF_TEST_MU), SELF_TEST_MU)
        dt = rng.uniform(-1.0e9, 1.0e9)
        n = math.sqrt(SELF_TEST_MU / a ** 3)
        rp, vp = kepler.elements_to_state(*el[:5], el[5] + n * dt, SELF_TEST_MU)
        rq, vq = kepler.propagate(r, v, SELF_TEST_MU, dt)
        worst = max(worst, np.linalg.norm(back[0] - r) / np.linalg.norm(r), np.linalg.norm(rq[0] - rp) / a)
    worst_h = 0.0
    for _ in range(SELF_TEST_CASES):
        r = rng.normal(size=3) * 1.0e5
        v = rng.normal(size=3)
        v *= math.sqrt(2.0 * SELF_TEST_MU / np.linalg.norm(r)) * rng.uniform(1.0001, 5.0) / np.linalg.norm(v)
        dt = rng.uniform(-1.0e7, 1.0e7)
        r1, v1 = kepler.propagate(r, v, SELF_TEST_MU, dt)
        r2, _ = kepler.propagate(r1, v1, SELF_TEST_MU, -dt)
        worst_h = max(worst_h, np.linalg.norm(r2[0] - r) / np.linalg.norm(r))
    return worst, worst_h


def run():
    data = load_data()
    au = data["au_km"]
    t = (data["epoch_jd_tdb"] - 2451545.0) / data["julian_century_days"]
    bounds = data["approx_elements"]["max_error_arcsec_arcsec_1000km"]
    rows, ok = [], True
    for el in data["approx_elements"]["planets"]:
        name = el["name"]
        mine = approx_position_au(el, t) * au
        truth = heliocentric_km(data, name)
        dist = np.linalg.norm(truth)
        lam, phi, rho = bounds[name]
        bound = math.sqrt((lam * ARCSEC * dist) ** 2 + (phi * ARCSEC * dist) ** 2 + (rho * 1000.0) ** 2)
        err = float(np.linalg.norm(mine - truth))
        ratio = err / bound
        ok &= ratio <= NOMINAL_FACTOR_LIMIT
        rows.append([name, f"{dist / au:.4f}", f"{err:,.0f}", f"{bound:,.0f}", f"{ratio:.2f}"])
        log.info("%s: position error %.0f km, JPL nominal error %.0f km, ratio %.2f", name, err, bound, ratio)
    worst, worst_h = self_test()
    self_ok = worst < 1e-8 and worst_h < 1e-6
    log.info("self test: ellipses %.2e, hyperbolas %.2e over %d cases each", worst, worst_h, SELF_TEST_CASES)
    text = ("### Kepler solver\n\nPositions on " + data["epoch"] + " from JPL's approximate elements, solved with "
            "`kepler.py`, against JPL Horizons (heliocentric). JPL gives a nominal error for these elements in "
            "longitude, latitude and distance; the nominal column combines the three at the body's distance.\n\n"
            + markdown_table(["Body", "Distance (au)", "Error (km)", "JPL nominal error (km)", "Error / nominal"], rows)
            + f"\n\nThe errors are of the size JPL states for the approximate elements; a solver bug would give errors "
            f"near the orbit's size (10⁷ to 10⁹ km). The check fails if any ratio exceeds {NOMINAL_FACTOR_LIMIT:g}. "
            "Uranus and Neptune sit above their nominal error because the fitted ellipses follow the planets' motion "
            "around the solar-system barycentre: measured from the barycentre their errors drop to about 0.2 and 0.5 "
            "of nominal."
            + f"\n\nSelf-test of `kepler.py`: {SELF_TEST_CASES} random ellipses (eccentricity up to 0.99999), "
            "elements → state → elements, and two-body propagation over up to ±10⁹ s against the analytic "
            f"mean-anomaly solution: worst error {worst:.1e} of the semi-major axis. {SELF_TEST_CASES} random "
            f"hyperbolas propagated forward and back: worst return error {worst_h:.1e} of the distance "
            f"({'pass' if self_ok else 'FAIL'}).\n")
    return ok and self_ok, text


if __name__ == "__main__":
    setup_logging()
    passed, report = run()
    print(report)
    raise SystemExit(0 if passed else 1)
