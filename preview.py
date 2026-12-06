import logging
import math

import numpy as np

from scene import Body, Scene

log = logging.getLogger(__name__)

AU_KM = 149597870.7
HOURS_PER_DAY = 24.0
SPREAD_DEG = 40.0
FACTSHEET = "https://nssdc.gsfc.nasa.gov/planetary/factsheet/"
JPL_PHYS = "https://ssd.jpl.nasa.gov/sats/phys_par/"
JPL_ELEM = "https://ssd.jpl.nasa.gov/sats/elem/"

NEPTUNE_N_DEG = 357.85
NEPTUNE_POLE = (299.36 + 0.70 * math.sin(math.radians(NEPTUNE_N_DEG)),
                43.46 - 0.51 * math.cos(math.radians(NEPTUNE_N_DEG)))

SUN = dict(name="Sun", kind="star", radius_eq=695700.0, rotation_hours=609.12, pole_ra_deg=286.13,
           pole_dec_deg=63.87, color=(1.0, 1.0, 1.0))

PLANETS = [
    dict(name="Mercury", radius_eq=2440.5, radius_pol=2438.3, rotation_hours=1407.6, pole_ra_deg=281.010,
         pole_dec_deg=61.414, albedo=0.142, semimajor_km=57.909e6),
    dict(name="Venus", radius_eq=6051.8, radius_pol=6051.8, rotation_hours=-5832.6, pole_ra_deg=272.76,
         pole_dec_deg=67.16, albedo=0.689, semimajor_km=108.210e6),
    dict(name="Earth", radius_eq=6378.137, radius_pol=6356.752, rotation_hours=23.9345, pole_ra_deg=0.00,
         pole_dec_deg=90.00, albedo=0.434, semimajor_km=149.598e6),
    dict(name="Mars", radius_eq=3396.2, radius_pol=3376.2, rotation_hours=24.6229, pole_ra_deg=317.681,
         pole_dec_deg=52.887, albedo=0.170, semimajor_km=227.956e6),
    dict(name="Jupiter", radius_eq=71492.0, radius_pol=66854.0, rotation_hours=9.9250, pole_ra_deg=268.057,
         pole_dec_deg=64.495, albedo=0.538, semimajor_km=778.479e6),
    dict(name="Saturn", radius_eq=60268.0, radius_pol=54364.0, rotation_hours=10.656, pole_ra_deg=40.589,
         pole_dec_deg=83.537, albedo=0.499, semimajor_km=1432.041e6),
    dict(name="Uranus", radius_eq=25559.0, radius_pol=24973.0, rotation_hours=-17.24, pole_ra_deg=257.311,
         pole_dec_deg=-15.175, albedo=0.488, semimajor_km=2867.043e6),
    dict(name="Neptune", radius_eq=24764.0, radius_pol=24341.0, rotation_hours=16.11, pole_ra_deg=NEPTUNE_POLE[0],
         pole_dec_deg=NEPTUNE_POLE[1], albedo=0.442, semimajor_km=4514.953e6),
]

MOON = dict(name="Moon", parent="Earth", radius_eq=1738.1, radius_pol=1736.0, rotation_hours=655.720,
            obliquity_deg=6.68 - 5.145, albedo=0.12, semimajor_km=384400.0)

MOONS = [
    dict(name="Phobos", parent="Mars", radius=11.08, period_days=0.3187, pole=(317.7, 52.9), semimajor_km=9375.0),
    dict(name="Deimos", parent="Mars", radius=6.2, period_days=1.2625, pole=(316.6, 53.5), semimajor_km=23457.0),
    dict(name="Io", parent="Jupiter", radius=1821.49, period_days=1.762732, pole=(268.1, 64.5),
         semimajor_km=421800.0),
    dict(name="Europa", parent="Jupiter", radius=1560.80, period_days=3.525463, pole=(268.1, 64.5),
         semimajor_km=671100.0),
    dict(name="Ganymede", parent="Jupiter", radius=2631.20, period_days=7.155588, pole=(268.2, 64.6),
         semimajor_km=1070400.0),
    dict(name="Callisto", parent="Jupiter", radius=2410.30, period_days=16.690440, pole=(268.7, 64.8),
         semimajor_km=1882700.0),
    dict(name="Mimas", parent="Saturn", radius=198.20, period_days=0.942422, pole=(40.6, 83.5),
         semimajor_km=186000.0),
    dict(name="Enceladus", parent="Saturn", radius=252.10, period_days=1.370218, pole=(40.6, 83.5),
         semimajor_km=238400.0),
    dict(name="Tethys", parent="Saturn", radius=531.10, period_days=1.887802, pole=(40.6, 83.5),
         semimajor_km=295000.0),
    dict(name="Dione", parent="Saturn", radius=561.40, period_days=2.736916, pole=(40.6, 83.5),
         semimajor_km=377700.0),
    dict(name="Rhea", parent="Saturn", radius=763.50, period_days=4.517503, pole=(40.6, 83.5),
         semimajor_km=527200.0),
    dict(name="Titan", parent="Saturn", radius=2574.76, period_days=15.945448, pole=(36.4, 84.0),
         semimajor_km=1221900.0),
    dict(name="Iapetus", parent="Saturn", radius=734.30, period_days=79.331002, pole=(288.7, 78.9),
         semimajor_km=3561700.0),
    dict(name="Miranda", parent="Uranus", radius=235.8, period_days=-1.413479, pole=(257.311, -15.175),
         semimajor_km=129846.0),
    dict(name="Ariel", parent="Uranus", radius=578.9, period_days=-2.520379, pole=(257.311, -15.175),
         semimajor_km=190929.0),
    dict(name="Umbriel", parent="Uranus", radius=584.7, period_days=-4.144177, pole=(257.311, -15.175),
         semimajor_km=265986.0),
    dict(name="Titania", parent="Uranus", radius=788.9, period_days=-8.705869, pole=(257.311, -15.175),
         semimajor_km=436298.0),
    dict(name="Oberon", parent="Uranus", radius=761.4, period_days=-13.463237, pole=(257.311, -15.175),
         semimajor_km=583511.0),
    dict(name="Triton", parent="Neptune", radius=1352.60, period_days=-5.8792, pole=NEPTUNE_POLE,
         semimajor_km=354800.0),
]

ASTEROIDS = [
    dict(name="Ceres", rotation_hours=9.074170, pole_ra_deg=291.421, pole_dec_deg=66.758, albedo=0.090,
         semimajor_km=2.77 * AU_KM),
    dict(name="Vesta", rotation_hours=5.3421276322, pole_ra_deg=309.06110, pole_dec_deg=42.232386, albedo=0.4228,
         semimajor_km=2.36 * AU_KM),
    dict(name="Pallas", radius_eq=568.0 / 2, radius_mid=532.0 / 2, radius_pol=448.0 / 2, rotation_hours=7.8132214,
         pole_ra_deg=33.0, pole_dec_deg=-3.0, albedo=0.155, semimajor_km=2.77 * AU_KM),
    dict(name="Psyche", radius_eq=278.0 / 2, radius_mid=238.0 / 2, radius_pol=171.0 / 2, rotation_hours=4.196,
         albedo=0.1203, semimajor_km=2.93 * AU_KM),
    dict(name="Bennu", rotation_hours=4.296061, pole_ra_deg=85.4522, pole_dec_deg=-60.3678, albedo=0.044,
         semimajor_km=1.13 * AU_KM),
    dict(name="Ryugu", radius_eq=1.004 / 2, radius_mid=1.004 / 2, radius_pol=0.876 / 2, rotation_hours=7.63262,
         pole_ra_deg=96.3956, pole_dec_deg=-66.3937, albedo=0.045, semimajor_km=1.19 * AU_KM),
    dict(name="Itokawa", rotation_hours=12.132, pole_ra_deg=90.53, pole_dec_deg=-66.30, semimajor_km=1.32 * AU_KM),
    dict(name="Apophis", radius_eq=0.34 / 2, rotation_hours=30.56, albedo=0.35, semimajor_km=0.922 * AU_KM),
    dict(name="Didymos", radius_eq=0.797 / 2, radius_mid=0.783 / 2, radius_pol=0.761 / 2, rotation_hours=2.2593,
         pole_ra_deg=78.0, pole_dec_deg=-71.0, albedo=(1329.0 / 0.78) ** 2 * 10 ** (-0.4 * 18.11),
         semimajor_km=1.64 * AU_KM),
]

SOURCES = {
    "Sun": FACTSHEET + "sunfact.html (radius, rotation at 16 deg latitude, pole)",
    "planets": FACTSHEET + "<planet>fact.html (radii at the 1 bar level for the giants, sidereal rotation, pole at "
               "J2000 with the century rates dropped, geometric albedo, semimajor axis)",
    "Neptune pole": "fact sheet formula evaluated at J2000: N = 357.85 deg",
    "Moon": FACTSHEET + "moonfact.html (radii, rotation, albedo, semimajor axis); tilt to the ecliptic = obliquity "
            "to orbit 6.68 minus the orbit's 5.145 deg inclination (the two planes tilt opposite ways)",
    "moons": JPL_PHYS + " (volume-equivalent mean radius), " + JPL_ELEM + " (sidereal period, taken as the "
             "synchronous rotation period, semimajor axis, Laplace-plane pole; Uranian moons and Triton use the "
             "planet's pole, so Triton's 157 deg orbit tilt is not shown)",
    "asteroids": "https://ssd-api.jpl.nasa.gov/sbdb.api?sstr=<name>&phys-par=1 (rotation period, pole, geometric "
                 "albedo, semimajor axis a in au); Ceres, Vesta, Bennu and Itokawa take their shape and size from the "
                 "asset catalogue; Pallas, Psyche, Ryugu and Didymos are ellipsoids with the SBDB extent as axes "
                 "(longest in the equator, shortest as the spin axis), Apophis a sphere at the SBDB diameter; Psyche "
                 "and Apophis have no published pole, so their axis points to ecliptic north; Didymos has no albedo entry, so "
                 "its geometric albedo 0.165 follows from the SBDB relation D = 1329 km / sqrt(p) x 10^(-H/5) with "
                 "D = 0.78 km and H = 18.11; Itokawa has no albedo entry, so its model texture is used unscaled",
    "AU": "IAU 2012 Resolution B2: 149 597 870.7 km",
    "layout": "preview only: planets at their semimajor axes spread %g deg apart, moons at their semimajor axes "
              "along the planet's +X; no ephemeris" % SPREAD_DEG,
}


def spread(index, distance):
    angle = math.radians(SPREAD_DEG * index)
    return np.array([distance * math.cos(angle), 0.0, -distance * math.sin(angle)])


def build_preview():
    scene = Scene()
    sun = scene.add(Body(**SUN))
    for index, entry in enumerate(PLANETS):
        entry = dict(entry)
        distance = entry.pop("semimajor_km")
        scene.add(Body(kind="planet", **entry), parent=sun, local=spread(index, distance))
    moon = dict(MOON)
    scene.add(Body(kind="moon", name=moon["name"], radius_eq=moon["radius_eq"], radius_pol=moon["radius_pol"],
                   rotation_hours=moon["rotation_hours"], obliquity_deg=moon["obliquity_deg"], albedo=moon["albedo"]),
              parent=scene.get(moon["parent"]), local=(moon["semimajor_km"], 0.0, 0.0))
    for entry in MOONS:
        scene.add(Body(entry["name"], "moon", radius_eq=entry["radius"],
                       rotation_hours=entry["period_days"] * HOURS_PER_DAY, pole_ra_deg=entry["pole"][0],
                       pole_dec_deg=entry["pole"][1]),
                  parent=scene.get(entry["parent"]), local=(entry["semimajor_km"], 0.0, 0.0))
    for index, entry in enumerate(ASTEROIDS):
        entry = dict(entry)
        distance = entry.pop("semimajor_km")
        scene.add(Body(kind="asteroid", **entry), parent=sun, local=spread(len(PLANETS) + index, distance))
    scene.update_world()
    for key, source in SOURCES.items():
        log.info("preview data, %s: %s", key, source)
    for body in scene.bodies:
        log.info("preview body %s (%s): radius %.6g km, tilt %.2f deg, spin %s h, %s", body.name, body.kind,
                 body.radius_eq, body.tilt_deg(), f"{body.spin_period_hours():.6g}" if body.spin_period_hours() else "-",
                 body.look())
    return scene
