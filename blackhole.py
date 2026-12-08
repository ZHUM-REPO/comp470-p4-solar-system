import logging
import math

import numpy as np

log = logging.getLogger(__name__)

READ = "read 2026-12-07"
C_KM_S = 299792.458
C_SOURCE = "speed of light in vacuum (exact): NIST CODATA, https://physics.nist.gov/cgi-bin/cuu/Value?c, " + READ
HBAR_J_S = 1.054571817e-34
K_B_J_K = 1.380649e-23
NIST_SOURCE = ("reduced Planck constant 1.054 571 817e-34 J s and Boltzmann constant 1.380 649e-23 J/K, both exact: NIST "
               "CODATA 2022, https://physics.nist.gov/cuu/pdf/wall_2022.pdf and "
               "https://www.nist.gov/si-redefinition/meet-constants, " + READ)
NEMIROFF = ("R. J. Nemiroff (NASA Goddard), Visual Distortions Near a Neutron Star and Black Hole, Am. J. Phys. 61, 619 "
            "(1993), hosted by NASA at https://apod.nasa.gov/htmltest/gifcity/nslens_math.html (also arXiv "
            "astro-ph/9312003)")
HORIZON_SOURCE = ("event horizon radius R = 2GM/c^2: NASA Imagine the Universe, "
                  "https://imagine.gsfc.nasa.gov/educators/blackholes/imagine/page22.html, " + READ)
PHOTON_SPHERE_RADII = 1.5
PHOTON_SPHERE_SOURCE = ("photon sphere 1.5 R: NASA APOD 2013 July 2, Circling a Black Hole at its Photon Sphere, "
                        "https://apod.nasa.gov/rjn/apod/ap130702.html ('a sphere 50 percent further out than the event "
                        "horizon'), and " + NEMIROFF + " ('R_P = 1.5 R_S'), " + READ)
SHADOW_RADII = 1.5 * math.sqrt(3.0)
SHADOW_SOURCE = ("shadow: light from far away escapes only with an impact parameter above R_B = 3 sqrt(3) R_S / 2, and "
                 "the shadow is seen from distance D with angular radius arcsin(3 sqrt(3) R_S sqrt(1 - R_S/D) / (2D)), "
                 "Eqs. (A1)-(A5) of " + NEMIROFF + ", " + READ)
CLOCK_SOURCE = ("a clock at rest at radius r ticks sqrt(1 - R_S/r) seconds per far-away second: the metric, Eq. (1) of "
                + NEMIROFF + ", and NASA Space Math, Black Holes, Problem 19 'Time Dilation Near a Black Hole' "
                "((1 - 2.8/10)^1/2 = 0.85 at 10 km from a solar-mass black hole), "
                "https://nasa.gov/wp-content/uploads/2013/05/black_hole_math.pdf (updated February 2019), " + READ)
SHIFT_SOURCE = ("E_observed = sqrt(1 - R_S/r_emitted) / sqrt(1 - R_S/r_observed) E_emitted, Eq. (4) of " + NEMIROFF +
                "; starlight falling to you 'appears blueshifted': NASA APOD, Circling the Black Hole, "
                "https://science.nasa.gov/apod/circling-the-black-hole/, " + READ)
ISCO_RADII = 3.0
ISCO_SOURCE = ("innermost stable circular orbit 6GM/c^2 = 3 R_S: C. G. Darwin, The gravity field of a particle, Proc. R. "
               "Soc. A 249, 180 (1959), doi:10.1098/rspa.1959.0015 (a paper: needs ZZ's approval); NASA SVS 14576 "
               "(https://svs.gsfc.nasa.gov/14576) puts the inner edge of the disc of a non-rotating 4.3 million solar "
               "mass black hole at 38 million km, 3.0 R_S, " + READ)
TIDAL_LENGTH_M = 2.0
EARTH_GRAVITY_M_S2 = 9.8
TIDAL_SOURCE = ("tidal acceleration a = 2GMd/R^3 across a body of length d, with d = 2 m for a person: NASA Space Math, "
                "Black Holes, Problem 24 'Black Holes and Tidal Forces' (507,000 m/s^2 at 100 km from a solar-mass "
                "black hole, '507,000/9.8 = 52,000 times the acceleration of gravity at Earth's surface'), "
                "https://nasa.gov/wp-content/uploads/2013/05/black_hole_math.pdf, " + READ)
HAWKING_SOURCE = ("Hawking temperature T = hbar c^3 / (8 pi G M k_B): S. W. Hawking, Particle creation by black holes, "
                  "Commun. Math. Phys. 43, 199 (1975), doi:10.1007/BF02345020 (a paper: needs ZZ's approval); "
                  + NIST_SOURCE)
LENS_SOURCE = ("light passing a mass bends by a = 4m/r with m = GM/c^2 and r the closest approach: NASA Imagine the "
               "Universe, Cosmic Times Newton/Einstein fact cards, https://imagine.gsfc.nasa.gov/educators/programs/"
               "cosmictimes/educators/workshops/docs/InquiringIntoNatureUniverse/Newton_Einstein_FactCards.pdf, " + READ +
               "; a star far behind the hole, seen at angle theta from distance D (r = D theta), is drawn from "
               "beta = theta - a = theta - theta_E^2/theta with theta_E^2 = 4GM/(c^2 D) = 2R_S/D")
EARTH_AVERAGE_K = 288.0
EARTH_AVERAGE_SOURCE = ("Earth's 'Average temperature: 288 K (15 C)': NASA Earth Fact Sheet, "
                        "https://nssdc.gsfc.nasa.gov/planetary/factsheet/earthfact.html, read 2026-12-06")
SUN_SURFACE_K = 5772.0
SUN_SURFACE_SOURCE = ("the Sun's 'Effective temperature (K) 5772': NASA Sun Fact Sheet, "
                      "https://nssdc.gsfc.nasa.gov/planetary/factsheet/sunfact.html, read 2026-12-06")
VIEWS = ("all", "horizon", "photon_sphere", "shadow", "clock", "shift", "isco", "tidal", "hawking", "bending")
CLOCK_RATES = (0.5, 0.7, 0.8, 0.9)
TIDAL_RADII = (2.0, 2.5, 3.0, 3.5, 4.0)
WAVE_TICK_RADII = (1.5, 2.5, 4.0, 6.0)
LIMB_BENDING_ARCSEC = 1.75
LIMB_BENDING_SOURCE = ("starlight that grazes the Sun's edge is bent by 1.75 arcseconds: NASA Imagine the Universe, "
                       "Cosmic Times 1919 poster, "
                       "https://imagine.gsfc.nasa.gov/educators/programs/cosmictimes/downloads/posters/1919_poster.pdf, "
                       + READ)


def horizon_km(gm):
    return 2.0 * gm / C_KM_S ** 2


def gm_of(r_s):
    return 0.5 * r_s * C_KM_S ** 2


def photon_sphere_km(r_s):
    return PHOTON_SPHERE_RADII * r_s


def shadow_impact_km(r_s):
    return SHADOW_RADII * r_s


def shadow_angle(r_s, distance_km):
    if distance_km <= r_s:
        return math.pi
    s = min(SHADOW_RADII * r_s * math.sqrt(1.0 - r_s / distance_km) / distance_km, 1.0)
    angle = math.asin(s)
    return angle if distance_km >= PHOTON_SPHERE_RADII * r_s else math.pi - angle


def clock_rate(r_s, distance_km):
    return math.sqrt(1.0 - r_s / distance_km) if distance_km > r_s else 0.0


def redshift(r_s, distance_km):
    rate = clock_rate(r_s, distance_km)
    return math.inf if rate <= 0.0 else 1.0 / rate - 1.0


def isco_km(r_s):
    return ISCO_RADII * r_s


def tidal_m_s2(r_s, distance_km, length_m=TIDAL_LENGTH_M):
    return 2.0 * gm_of(r_s) * 1.0e9 * length_m / (distance_km * 1.0e3) ** 3


def hawking_kelvin(r_s):
    c = C_KM_S * 1.0e3
    return HBAR_J_S * c ** 3 / (8.0 * math.pi * gm_of(r_s) * 1.0e9 * K_B_J_K)


def einstein_angle(r_s, distance_km):
    return math.sqrt(2.0 * r_s / distance_km)


def radius_for_rate(r_s, rate):
    return r_s / (1.0 - rate * rate)


def wavelength_factor(r_s, distance_km):
    return clock_rate(r_s, distance_km)


def wave_cycles(r_s, start_km, end_km, wavelength_far_km):
    def climb(r):
        x = np.maximum(np.asarray(r, dtype=np.float64) / r_s, 1.0)
        return np.sqrt(x * (x - 1.0)) + np.log(np.sqrt(x) + np.sqrt(x - 1.0))
    return (climb(end_km) - climb(start_km)) * r_s / wavelength_far_km


def view_number(view):
    return VIEWS.index(view)


def describe(r_s):
    log.info("black hole with a %.4f km horizon: photon sphere %.4f km, shadow impact parameter %.4f km, innermost stable "
             "orbit %.4f km, Hawking temperature %.3g K", r_s, photon_sphere_km(r_s), shadow_impact_km(r_s), isco_km(r_s),
             hawking_kelvin(r_s))
