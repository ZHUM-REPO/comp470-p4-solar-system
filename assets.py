import logging
from collections import namedtuple
from pathlib import Path

log = logging.getLogger(__name__)

TEXTURE_DIR = Path(__file__).with_name("textures")
SHAPE_DIR = Path(__file__).with_name("shapes")

Texture = namedtuple("Texture", "file source credit note")
Shape = namedtuple("Shape", "file source credit diameter_km note")
RingBand = namedtuple("RingBand", "name inner outer optical_depth albedo")
Ellipsoid = namedtuple("Ellipsoid", "axes_km source")
Albedo = namedtuple("Albedo", "value source")

READ = "read 2026-12-05"
FETCHED = "file downloaded 2026-12-05"
SBDB = "JPL Small-Body Database, https://ssd-api.jpl.nasa.gov/sbdb.api?phys-par=1&sstr="
SHELL_BODY = "Earth"
EARTH_CORE_RADIUS_KM = 3485.0
EARTH_CORE_SOURCE = ("NASA NSSDCA Earth fact sheet, https://nssdc.gsfc.nasa.gov/planetary/factsheet/earthfact.html, "
                     "'Core radius (km) 3485'; " + READ)

NASA_3D = "https://github.com/nasa/NASA-3D-Resources/tree/master/Images%20and%20Textures/"
JPL = "NASA/JPL-Caltech, NASA 3D Resources (science.nasa.gov/3d-resources, mirrored on GitHub)"
PHOTOJOURNAL = "https://photojournal.jpl.nasa.gov/catalog/"
VTAD = "NASA Visualization Technology Applications and Development (VTAD), science.nasa.gov/3d-resources"
EQUIRECT = "equirectangular, north up, left edge taken as 180 W"
DERIVED = "derived by derive_maps.py"
SUN_MODEL_PAGE = "https://science.nasa.gov/learn/heat/resource/sun-3d-model"
SUN_MODEL_FILE = "Sun_1_1391000.glb"

TEXTURES = {
    "Earth": Texture("earth_bmng_200405.jpg",
                     "https://github.com/NASAWorldWind/WorldWindJava/blob/develop/src/images/"
                     "BMNG_world.topo.bathy.200405.3.2048x1024.jpg",
                     "NASA Blue Marble Next Generation (May 2004, with topography and bathymetry), "
                     "2048x1024, from the NASA WorldWind Java repository", EQUIRECT + "; no clouds"),
    "Mercury": Texture("mercury_messenger.jpg", PHOTOJOURNAL + "PIA15063",
                       "NASA/Johns Hopkins University Applied Physics Laboratory/Carnegie Institution of Washington, "
                       "MESSENGER MDIS global mosaic PIA15063, resampled from 6132x3066", EQUIRECT + "; greyscale"),
    "Venus": Texture("venus_magellan.jpg", NASA_3D + "Venus", JPL,
                     EQUIRECT + "; radar surface map, not the cloud deck seen from space"),
    "Moon": Texture("moon_lroc.jpg", "https://svs.gsfc.nasa.gov/4720",
                    "NASA's Scientific Visualization Studio, CGI Moon Kit lroc_color_2k.jpg (LROC WAC colour, 2025 "
                    "version)", EQUIRECT + "; centred on 0 longitude per the SVS page"),
    "Mars": Texture("mars.jpg", NASA_3D + "Mars", JPL, EQUIRECT),
    "Phobos": Texture("phobos.jpg", NASA_3D + "Mars%20-%20Phobos", JPL, EQUIRECT),
    "Deimos": Texture("deimos.jpg", NASA_3D + "Mars%20-%20Deimos", JPL, EQUIRECT),
    "Jupiter": Texture("jupiter_cassini.jpg", PHOTOJOURNAL + "PIA07782",
                       "NASA/JPL/Space Science Institute, Cassini ISS cylindrical map PIA07782 (December 2000), "
                       "resampled from 3601x1801", EQUIRECT),
    "Io": Texture("io.jpg", NASA_3D + "Jupiter%20-%20Io%20(A)", JPL, EQUIRECT + "; no data at the poles"),
    "Europa": Texture("europa.jpg", NASA_3D + "Jupiter%20-%20Europa", JPL, EQUIRECT),
    "Ganymede": Texture("ganymede.jpg", NASA_3D + "Jupiter%20-%20Ganymede", JPL, EQUIRECT),
    "Callisto": Texture("callisto.jpg", NASA_3D + "Jupiter%20-%20Callisto", JPL, EQUIRECT),
    "Saturn": Texture("saturn_calibrated.jpg", NASA_3D + "Saturn", JPL + "; colour ratios matched to the lit disc "
                      "in Cassini natural-colour view PIA06077 (NASA/JPL/Space Science Institute)",
                      EQUIRECT + "; 720x360; " + DERIVED),
    "Mimas": Texture("mimas.jpg", NASA_3D + "Saturn%20-%20Mimas", JPL, EQUIRECT),
    "Enceladus": Texture("enceladus.jpg", NASA_3D + "Saturn%20-%20Enceladus", JPL, EQUIRECT),
    "Tethys": Texture("tethys.jpg", NASA_3D + "Saturn%20-%20Tethys", JPL, EQUIRECT),
    "Dione": Texture("dione.jpg", NASA_3D + "Saturn%20-%20Dione", JPL, EQUIRECT),
    "Rhea": Texture("rhea.jpg", NASA_3D + "Saturn%20-%20Rhea", JPL, EQUIRECT),
    "Titan": Texture("titan.jpg", NASA_3D + "Saturn%20-%20Titan", JPL, EQUIRECT + "; haze layer, 720x360"),
    "Iapetus": Texture("iapetus.jpg", NASA_3D + "Saturn%20-%20Iapetus", JPL, EQUIRECT),
    "Miranda": Texture("miranda.jpg", NASA_3D + "Uranus%20-%20Miranda", JPL, EQUIRECT),
    "Ariel": Texture("ariel.jpg", NASA_3D + "Uranus%20-%20Ariel", JPL, EQUIRECT),
    "Umbriel": Texture("umbriel.jpg", NASA_3D + "Uranus%20-%20Umbriel", JPL, EQUIRECT),
    "Titania": Texture("titania.jpg", NASA_3D + "Uranus%20-%20Titania", JPL, EQUIRECT),
    "Oberon": Texture("oberon.jpg", NASA_3D + "Uranus%20-%20Oberon", JPL, EQUIRECT + "; greyscale"),
    "Uranus": Texture("uranus_uniform.jpg", PHOTOJOURNAL + "PIA18182",
                      "uniform colour: the median of the central 30% of the disc in Voyager 2 view PIA18182 "
                      "(NASA/JPL-Caltech, 1986)", DERIVED + "; Uranus showed no features at Voyager's resolution"),
    "Neptune": Texture("neptune_calibrated.jpg", NASA_3D + "Neptune", JPL + "; colour ratios matched to the central "
                       "disc in Voyager 2 view PIA01492 (NASA/JPL), whose blue channel is clipped",
                       EQUIRECT + "; 720x360; " + DERIVED),
    "Triton": Texture("triton.jpg", NASA_3D + "Neptune%20-%20Triton", JPL, EQUIRECT),
}

SHAPES = {
    "Bennu": Shape("bennu_vtad.glb", "https://science.nasa.gov/resource/bennu-3d-model", VTAD + ", 2692 triangles, "
                   "textured", 0.48444, "JPL SBDB diameter 0.48444 km (Daly et al. 2020), " + READ + "; model "
                   "proportions 1 : 0.947 : 0.899 against the published extent 0.5047 x 0.4918 x 0.4567 km"),
    "Vesta": Shape("vesta_vtad.glb", "https://science.nasa.gov/resource/vesta-3d-model", VTAD + ", 34560 triangles, "
                   "textured", 522.77, "JPL SBDB diameter 522.77 km (Park et al. 2025), " + READ + "; model "
                   "proportions 1 : 0.970 : 0.807 against the published extent 569.24 x 554.48 x 452.66 km"),
    "Ceres": Shape("ceres_vtad.glb", "https://science.nasa.gov/resource/ceres-3d-model", VTAD + ", 20508 triangles, "
                   "textured", 939.4, "JPL SBDB diameter 939.4 km (Nature 537, 2016), " + READ + "; model "
                   "proportions 1 : 1 : 0.923 against the published extent 964.4 x 964.2 x 891.8 km"),
    "Itokawa": Shape("itokawa_vtad.glb", "https://science.nasa.gov/resource/asteroid-itokawa-3d-model", VTAD +
                     ", 2646 triangles, textured", 0.33, "JPL SBDB diameter 0.33 km (Science 312, 2006), " + READ +
                     "; model proportions 1 : 0.543 : 0.432 against the published extent 0.535 x 0.294 x 0.209 km"),
}

TEXTURES = {name: entry._replace(note=entry.note + "; " + FETCHED) for name, entry in TEXTURES.items()}
SHAPES = {name: entry._replace(note=entry.note + "; " + FETCHED) for name, entry in SHAPES.items()}
TEXTURES["Sun"] = Texture("sun_vtad.jpg", SUN_MODEL_PAGE, VTAD + ", Sun 3D Model, " + SUN_MODEL_FILE + " (a sphere of "
                          "3072 triangles with a 2048x1536 emissive map laid out as a cube cross)", DERIVED + ": the "
                          "model's map unwrapped onto a 2048x1024 equirectangular map through the model's own "
                          "triangles, no other change; " + EQUIRECT + "; north is the model's up axis and, as the Sun "
                          "has no fixed surface, longitude 0 is the model's own x axis; file downloaded 2026-12-06")

SHARP_WIDTH = 8192
SHARP = {
    "Earth": Texture("earth_bmng_200405_sharp.jpg",
                     "https://science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/"
                     "base-topography-bathymetry/",
                     "NASA Earth Observatory, Blue Marble Next Generation with topography and bathymetry, May 2004 "
                     "(Reto Stockli), world.topo.bathy.200405.3x21600x10800.jpg, resampled from 21600x10800",
                     EQUIRECT + "; no clouds; the same May 2004 map as the normal one; " + DERIVED +
                     "; file downloaded 2026-12-07"),
    "Moon": Texture("moon_lroc_sharp.jpg", "https://svs.gsfc.nasa.gov/4720",
                    "NASA's Scientific Visualization Studio, CGI Moon Kit lroc_color_16bit_srgb_8k.tif (LROC WAC colour, "
                    "2025 version, 8192x4096), its 16-bit sRGB values cut to their top 8 bits",
                    EQUIRECT + "; centred on 0 longitude per the SVS page; " + DERIVED + "; file downloaded 2026-12-07"),
    "Mercury": Texture("mercury_messenger_sharp.jpg", PHOTOJOURNAL + "PIA15063",
                       "NASA/Johns Hopkins University Applied Physics Laboratory/Carnegie Institution of Washington, "
                       "MESSENGER MDIS global mosaic PIA15063, full 6132x3066", EQUIRECT + "; greyscale; " + DERIVED +
                       "; " + FETCHED),
    "Jupiter": Texture("jupiter_cassini_sharp.jpg", PHOTOJOURNAL + "PIA07782",
                       "NASA/JPL/Space Science Institute, Cassini ISS cylindrical map PIA07782 (December 2000), full "
                       "3601x1801", EQUIRECT + "; " + DERIVED + "; " + FETCHED),
}

SKY = Texture("starmap_2020_4k.jpg", "https://svs.gsfc.nasa.gov/4851",
              "NASA/Goddard Space Flight Center Scientific Visualization Studio, Deep Star Maps 2020 by Ernie "
              "Wright, starmap_2020_4k.exr (4096x2048); Gaia DR2 data ESA/Gaia/DPAC",
              "plate carree in ICRF/J2000 right ascension and declination, centred on 0h with right ascension "
              "increasing to the left, north up; NASA's linear values encoded to 8-bit sRGB with no other change; "
              "file downloaded 2026-12-06")

ELLIPSOIDS = {
    "Pallas": Ellipsoid((568.0, 532.0, 448.0), SBDB + "2 extent; " + READ),
    "Psyche": Ellipsoid((278.0, 238.0, 171.0), SBDB + "16 extent; " + READ),
    "Ryugu": Ellipsoid((1.004, 1.004, 0.876), SBDB + "Ryugu extent; " + READ),
    "Didymos": Ellipsoid((0.797, 0.783, 0.761), SBDB + "65803 extent; " + READ),
}

ALBEDOS = {
    "Ceres": Albedo(0.090, SBDB + "1 albedo; " + READ),
    "Vesta": Albedo(0.4228, SBDB + "4 albedo; " + READ),
    "Bennu": Albedo(0.044, SBDB + "101955 albedo; " + READ),
    "Pallas": Albedo(0.155, SBDB + "2 albedo; " + READ),
    "Psyche": Albedo(0.1203, SBDB + "16 albedo; " + READ),
    "Ryugu": Albedo(0.045, SBDB + "Ryugu albedo; " + READ),
    "Apophis": Albedo(0.35, SBDB + "99942 albedo; " + READ),
}

LOCK_SOURCE = ("IAU WGCCRE, Report of the IAU Working Group on Cartographic Coordinates and Rotational Elements: "
               "2015 (Archinal et al. 2018, Celestial Mechanics and Dynamical Astronomy 130:22), Table 2 note a: "
               "'The 0 meridian of Io is defined by the mean sub-Jovian direction'; read 2026-12-06")

RING_SOURCES = {
    "Jupiter": "https://nssdc.gsfc.nasa.gov/planetary/factsheet/jupringfact.html; " + READ,
    "Saturn": "https://nssdc.gsfc.nasa.gov/planetary/factsheet/satringfact.html; " + READ,
    "Uranus": "https://nssdc.gsfc.nasa.gov/planetary/factsheet/uranringfact.html; " + READ,
    "Neptune": "https://nssdc.gsfc.nasa.gov/planetary/factsheet/nepringfact.html; " + READ,
}

RINGS = {
    "Jupiter": [
        RingBand("Halo", 89400.0, 123000.0, 3e-6, 0.015),
        RingBand("Main", 123000.0, 128940.0, 5e-6, 0.015),
        RingBand("Amalthea", 128940.0, 181350.0, 1e-7, 0.015),
        RingBand("Thebe", 181350.0, 221900.0, 1e-7, 0.015),
        RingBand("Thebe extension", 221900.0, 280000.0, 1e-7, 0.015),
    ],
    "Saturn": [
        RingBand("D", 66900.0, 74510.0, 1e-5, 0.5),
        RingBand("C", 74658.0, 91975.0, 0.2, 0.2),
        RingBand("B", 91975.0, 117507.0, 1.45, 0.5),
        RingBand("Cassini division", 117507.0, 122340.0, 0.05, 0.3),
        RingBand("A", 122340.0, 136780.0, 0.7, 0.5),
        RingBand("G", 166000.0, 173000.0, 1e-6, 0.5),
        RingBand("E", 180000.0, 480000.0, 1e-6, 0.5),
    ],
    "Uranus": [
        RingBand("6", 41837.0 - 0.75, 41837.0 + 0.75, 0.3, 0.015),
        RingBand("5", 42234.0 - 1.0, 42234.0 + 1.0, 0.5, 0.015),
        RingBand("4", 42571.0 - 1.0, 42571.0 + 1.0, 0.3, 0.015),
        RingBand("Alpha", 44718.0 - 3.5, 44718.0 + 3.5, 0.4, 0.015),
        RingBand("Beta", 45661.0 - 4.0, 45661.0 + 4.0, 0.3, 0.015),
        RingBand("Eta", 47176.0 - 0.8, 47176.0 + 0.8, 0.4, 0.015),
        RingBand("Gamma", 47627.0 - 1.25, 47627.0 + 1.25, 0.3, 0.015),
        RingBand("Delta", 48300.0 - 2.5, 48300.0 + 2.5, 0.5, 0.015),
        RingBand("Lambda", 50024.0 - 1.0, 50024.0 + 1.0, 0.1, 0.015),
        RingBand("Epsilon", 51149.0 - 29.0, 51149.0 + 29.0, 1.4, 0.018),
        RingBand("R/2003 U 2", 67300.0 - 1900.0, 67300.0 + 1900.0, 1e-3, 0.015),
        RingBand("R/2003 U 1", 97700.0 - 8500.0, 97700.0 + 8500.0, 1e-3, 0.015),
    ],
    "Neptune": [
        RingBand("Galle", 41900.0 - 1000.0, 41900.0 + 1000.0, 1e-4, 0.015),
        RingBand("LeVerrier", 53200.0 - 50.0, 53200.0 + 50.0, 0.01, 0.015),
        RingBand("Lassell", 53200.0, 57200.0, 1e-4, 0.015),
        RingBand("Adams", 62933.0 - 7.5, 62933.0 + 7.5, 0.055, 0.015),
    ],
}

SHADOW_BANDS = {
    "Saturn": ["C", "B", "Cassini division", "A"],
    "Uranus": ["Epsilon"],
}


def texture_path(name):
    entry = TEXTURES.get(name)
    return None if entry is None else TEXTURE_DIR / entry.file


def sharp_path(name):
    entry = SHARP.get(name)
    return None if entry is None else TEXTURE_DIR / entry.file


def shape_path(name):
    entry = SHAPES.get(name)
    return None if entry is None else SHAPE_DIR / entry.file


def shadow_bands(name):
    wanted = SHADOW_BANDS.get(name, [])
    return [band for band in RINGS.get(name, []) if band.name in wanted]


def check_files():
    missing = []
    for name, entry in TEXTURES.items():
        if not (TEXTURE_DIR / entry.file).is_file():
            missing.append(f"{name}: textures/{entry.file}")
    for name, entry in SHAPES.items():
        if not (SHAPE_DIR / entry.file).is_file():
            missing.append(f"{name}: shapes/{entry.file}")
    if not (TEXTURE_DIR / SKY.file).is_file():
        missing.append(f"background: textures/{SKY.file}")
    for name, entry in SHARP.items():
        if not (TEXTURE_DIR / entry.file).is_file():
            missing.append(f"{name}: sharp map textures/{entry.file}")
    for item in missing:
        log.error("asset file missing: %s", item)
    log.info("asset catalogue: %d maps, %d sharp maps for close views, %d shape models, a background star map, ring "
             "tables for %s; %d files missing", len(TEXTURES), len(SHARP), len(SHAPES), ", ".join(RINGS), len(missing))
    return missing


def describe():
    lines = []
    for name, entry in TEXTURES.items():
        lines.append(f"{name}: map textures/{entry.file} ({entry.credit}; {entry.note}) from {entry.source}")
    for name, entry in SHARP.items():
        lines.append(f"{name}: sharp map textures/{entry.file} for close views ({entry.credit}; {entry.note}) from "
                     f"{entry.source}")
    for name, entry in SHAPES.items():
        lines.append(f"{name}: shape shapes/{entry.file} ({entry.credit}; {entry.note}) from {entry.source}")
    for name, entry in ELLIPSOIDS.items():
        lines.append(f"{name}: ellipsoid with axes {entry.axes_km} km from {entry.source}")
    for name, entry in ALBEDOS.items():
        lines.append(f"{name}: geometric albedo {entry.value:g} from {entry.source}")
    for name, bands in RINGS.items():
        lines.append(f"{name}: {len(bands)} ring bands from {RING_SOURCES[name]}")
    lines.append(f"background: textures/{SKY.file} ({SKY.credit}; {SKY.note}) from {SKY.source}")
    lines.append(f"mapped moons keep 0 longitude toward their planet, following {LOCK_SOURCE}")
    lines.append(f"depth demo shell: a sphere of {EARTH_CORE_RADIUS_KM:g} km inside {SHELL_BODY} from "
                 f"{EARTH_CORE_SOURCE}")
    return lines
