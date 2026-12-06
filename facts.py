import logging
from collections import namedtuple

log = logging.getLogger(__name__)

Fact = namedtuple("Fact", "line reading")
Sheet = namedtuple("Sheet", "title source updated read")

KELVIN_TO_CELSIUS = 273.15
LINE_LIMIT = 44

SUN_SHEET = Sheet("NASA Sun Fact Sheet", "https://nssdc.gsfc.nasa.gov/planetary/factsheet/sunfact.html",
                  "last updated 9 May 2024 (Dr. David R. Williams, NSSDCA)", "read 2026-12-06")

SHEETS = {"Sun": SUN_SHEET}

FACTS = {
    "Sun": [
        Fact("type: G2 V, a main-sequence star", "'Spectral type G2 V'; the V class is the main sequence"),
        Fact("surface: 5,772 K (5,499 °C)", "'Effective temperature (K) 5772'; °C = K - 273.15"),
        Fact("core: 15.71 million K, 2.477×10¹¹ bar",
             "'Central temperature 1.571 x 10^7 K', 'Central pressure 2.477 x 10^11 bar'"),
        Fact("photosphere: 4,400-6,600 K, ~500 km thick",
             "'Temperature at top of photosphere 4400 K', 'at bottom 6600 K', 'Photosphere thickness ~500 km'"),
        Fact("chromosphere: to ~30,000 K, ~2,500 km thick",
             "'Temperature at top of chromosphere ~30,000 K', 'Chromosphere thickness ~2500 km'"),
        Fact("mass: 332,900 Earths", "Ratio (Sun/Earth): 'Mass 332,900'"),
        Fact("volume: 1,304,000 Earths", "Ratio (Sun/Earth): 'Volume 1,304,000'"),
        Fact("surface gravity: 274.0 m/s² (28.0 × Earth)", "'Surface gravity (eq.) (m/s2) 274.0', ratio '28.0'"),
        Fact("escape speed: 617.6 km/s (55.2 × Earth)", "'Escape velocity (km/s) 617.6', ratio '55.2'"),
        Fact("mean density: 1,408 kg/m³", "'Mean density (kg/m3) 1408'"),
        Fact("power: 3.828×10²⁶ W", "'Luminosity (10^24 J/s) 382.8'"),
        Fact("mass turned into energy: 4.26 million t/s", "'Mass conversion rate (10^6 kg/s) 4260'"),
        Fact("surface gas: 90.965% hydrogen, 8.889% helium", "'Photosphere Composition: H - 90.965%, He - 8.889%'"),
        Fact("sunspot cycle: 11.4 years", "'Sun Spot Cycle 11.4 yr.'"),
        Fact("magnetism: poles 1-2 G, sunspots 3,000 G", "'Polar Field 1 - 2 Gauss', 'Sunspots 3000 Gauss'"),
    ],
}

shown = set()


def header(name):
    sheet = SHEETS.get(name)
    return None if sheet is None else f"the real {name} ({sheet.title}):"


def panel_lines(name):
    facts = FACTS.get(name)
    if not facts:
        return []
    if name not in shown:
        shown.add(name)
        sheet = SHEETS[name]
        log.info("body panel: %d facts about %s from %s (%s, %s)", len(facts), name, sheet.source, sheet.updated,
                 sheet.read)
    return [header(name)] + ["  " + fact.line for fact in facts]


def describe():
    lines = []
    for name, facts in FACTS.items():
        sheet = SHEETS[name]
        lines.append(f"{name}: {len(facts)} panel facts from {sheet.title}, {sheet.source}, {sheet.updated}, "
                     f"{sheet.read}")
        lines.extend(f"{name}: {fact.line} <- {fact.reading}" for fact in facts)
    log.debug("fact catalogue: %d bodies, %d facts", len(FACTS), sum(len(facts) for facts in FACTS.values()))
    return lines
