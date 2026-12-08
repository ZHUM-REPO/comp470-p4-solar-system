import logging
import math

log = logging.getLogger(__name__)

READ = "read 2026-12-07"
C_KM_S = 299792.458
C_SOURCE = "speed of light in vacuum (exact): NIST CODATA, https://physics.nist.gov/cgi-bin/cuu/Value?c, " + READ
HORIZON_SOURCE = ("event horizon radius R = 2GM/c^2: NASA Imagine the Universe, "
                  "https://imagine.gsfc.nasa.gov/educators/blackholes/imagine/page22.html, " + READ)
LENS_SOURCE = ("light passing a mass bends by a = 4m/r with m = GM/c^2 and r the closest approach: NASA Imagine the "
               "Universe, Cosmic Times Newton/Einstein fact cards, https://imagine.gsfc.nasa.gov/educators/programs/"
               "cosmictimes/educators/workshops/docs/InquiringIntoNatureUniverse/Newton_Einstein_FactCards.pdf, " + READ +
               "; a star far behind the hole, seen at angle theta from distance D (r = D theta), is drawn from "
               "beta = theta - a = theta - theta_E^2/theta with theta_E^2 = 4GM/(c^2 D) = 2R_S/D")
LIMB_BENDING_ARCSEC = 1.75
LIMB_BENDING_SOURCE = ("starlight that grazes the Sun's edge is bent by 1.75 arcseconds: NASA Imagine the Universe, "
                       "Cosmic Times 1919 poster, "
                       "https://imagine.gsfc.nasa.gov/educators/programs/cosmictimes/downloads/posters/1919_poster.pdf, "
                       + READ)


def horizon_km(gm):
    return 2.0 * gm / C_KM_S ** 2


def bend_angle(r_s, closest_km):
    return 2.0 * r_s / closest_km


def einstein_angle(r_s, distance_km):
    return math.sqrt(2.0 * r_s / distance_km)


def source_angle(seen_angle, einstein):
    return seen_angle - einstein * einstein / seen_angle


def describe(r_s, distance_km):
    ring = einstein_angle(r_s, distance_km)
    log.info("black hole with a %.4f km event horizon, seen from %.1f km: its Einstein ring is %.1f degrees across, and "
             "light that passes it at the ring's distance (%.1f km) is bent by %.1f degrees", r_s, distance_km,
             math.degrees(2.0 * ring), distance_km * ring, math.degrees(bend_angle(r_s, distance_km * ring)))
