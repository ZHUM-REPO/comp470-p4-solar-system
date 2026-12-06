import logging
from collections import namedtuple

log = logging.getLogger(__name__)

Fact = namedtuple("Fact", "line reading")
Sheet = namedtuple("Sheet", "title source updated read")

KELVIN_TO_CELSIUS = 273.15
LINE_LIMIT = 44

SUN_SHEET = Sheet("NASA Sun Fact Sheet", "https://nssdc.gsfc.nasa.gov/planetary/factsheet/sunfact.html",
                  "last updated 9 May 2024 (Dr. David R. Williams, NSSDCA)", "read 2026-12-06")

FACT_SHEETS = "https://nssdc.gsfc.nasa.gov/planetary/factsheet/"
READ = "read 2026-12-06"


def planet_sheet(name, updated):
    return Sheet(f"NASA {name} Fact Sheet", f"{FACT_SHEETS}{name.lower()}fact.html",
                 f"last updated {updated} (DRW, NSSDCA)", READ)


SHEETS = {
    "Sun": SUN_SHEET,
    "Mercury": planet_sheet("Mercury", "11 January 2024"),
    "Venus": planet_sheet("Venus", "11 January 2024"),
    "Earth": planet_sheet("Earth", "15 November 2024"),
    "Mars": planet_sheet("Mars", "19 May 2025"),
    "Jupiter": planet_sheet("Jupiter", "2 October 2024"),
    "Saturn": planet_sheet("Saturn", "18 March 2025"),
    "Uranus": planet_sheet("Uranus", "2 October 2024"),
    "Neptune": planet_sheet("Neptune", "3 October 2024"),
}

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
    "Mercury": [
        Fact("mass: 0.0553 Earths", "'Mass (10^24 kg) 0.33010', ratio '0.0553'"),
        Fact("volume: 0.0562 Earths", "'Volume (10^10 km3) 6.083', ratio '0.0562'"),
        Fact("surface gravity: 3.70 m/s² (0.378 × Earth)", "'Surface gravity (mean) (m/s2) 3.70', ratio '0.378'"),
        Fact("escape speed: 4.3 km/s (0.384 × Earth)", "'Escape velocity (km/s) 4.3', ratio '0.384'"),
        Fact("mean density: 5,429 kg/m³", "'Mean density (kg/m3) 5429'"),
        Fact("day: 4,222.6 h; spin: 1,407.6 h",
             "'Length of day (hrs) 4222.6', 'Sidereal rotation period (hrs) 1407.6'"),
        Fact("year: 87.969 days (0.241 × Earth's)", "'Sidereal orbit period (days) 87.969', ratio '0.241'"),
        Fact("from the Sun: 46.000-69.818 million km", "'Perihelion (10^6 km) 46.000', 'Aphelion (10^6 km) 69.818'"),
        Fact("axial tilt: 0.034°", "'Obliquity to orbit (deg) 0.034'"),
        Fact("average temperature: 440 K (167 °C)", "'Average temperature: 440 K (167 C)'"),
        Fact("sunward side: 590-725 K", "'Temperature range: 590-725 K, sunward side'"),
        Fact("surface pressure: <~5×10⁻¹⁵ bar", "'Surface pressure: <~5 x 10-15 bar (0.005 picobar)'"),
        Fact("moons: 0; rings: no", "'Number of natural satellites 0', 'Planetary ring system No'"),
        Fact("magnetic field: 0.0025-0.007 G (surface)", "'Surface (1 Rh) field strength: 0.0025 - 0.007 Gauss'"),
    ],
    "Venus": [
        Fact("mass: 0.815 Earths", "'Mass (10^24 kg) 4.8673', ratio '0.815'"),
        Fact("volume: 0.857 Earths", "'Volume (10^10 km3) 92.843', ratio '0.857'"),
        Fact("surface gravity: 8.87 m/s² (0.903 × Earth)", "'Surface gravity (mean) (m/s2) 8.87', ratio '0.903'"),
        Fact("escape speed: 10.36 km/s (0.926 × Earth)", "'Escape velocity (km/s) 10.36', ratio '0.926'"),
        Fact("mean density: 5,243 kg/m³", "'Mean density (kg/m3) 5243'"),
        Fact("day: 2,802.0 h; spin: -5,832.6 h (backwards)",
             "'Length of day (hrs) 2802.0', 'Sidereal rotation period (hrs) -5832.6'; negative is a backwards spin"),
        Fact("year: 224.701 days (0.615 × Earth's)", "'Sidereal orbit period (days) 224.701', ratio '0.615'"),
        Fact("from the Sun: 107.480-108.941 million km",
             "'Perihelion (10^6 km) 107.480', 'Aphelion (10^6 km) 108.941'"),
        Fact("axial tilt: 177.36° (upside down)", "'Obliquity to orbit (deg) 177.36'"),
        Fact("average temperature: 737 K (464 °C)", "'Average temperature: 737 K (464 C)'"),
        Fact("day-night range: ~0", "'Diurnal temperature range: ~0'"),
        Fact("surface pressure: 92 bars", "'Surface pressure: 92 bars'"),
        Fact("atmosphere: 96.5% CO2, 3.5% N2", "'Composition (near surface, by volume): Major: 96.5% CO2, 3.5% N2'"),
        Fact("surface winds: 0.3-1.0 m/s", "'Wind speeds: 0.3 to 1.0 m/s (surface)'"),
        Fact("moons: 0; rings: no", "'Number of natural satellites 0', 'Planetary ring system No'"),
    ],
    "Earth": [
        Fact("mass: 5.9722×10²⁴ kg", "'Mass (10^24 kg) 5.9722'"),
        Fact("volume: 1.08321×10¹² km³", "'Volume (10^10 km3) 108.321'"),
        Fact("surface gravity: 9.820 m/s²", "'Surface gravity (mean) (m/s2) 9.820'"),
        Fact("escape speed: 11.186 km/s", "'Escape velocity (km/s) 11.186'"),
        Fact("mean density: 5,513 kg/m³", "'Mean density (kg/m3) 5513'"),
        Fact("day: 24.0000 h; spin: 23.9345 h",
             "'Length of day (hrs) 24.0000', 'Sidereal rotation period (hrs) 23.9345'"),
        Fact("year: 365.256 days", "'Sidereal orbit period (days) 365.256'"),
        Fact("from the Sun: 147.095-152.100 million km",
             "'Perihelion (10^6 km) 147.095', 'Aphelion (10^6 km) 152.100'"),
        Fact("axial tilt: 23.44°", "'Obliquity to orbit (deg) 23.44'"),
        Fact("average temperature: 288 K (15 °C)", "'Average temperature: 288 K (15 C)'"),
        Fact("day-night range: 283-293 K (10 to 20 °C)", "'Diurnal temperature range: 283 K to 293 K (10 to 20 C)'"),
        Fact("surface pressure: 1,014 mb", "'Surface pressure: 1014 mb'"),
        Fact("atmosphere: 78.08% N2, 20.95% O2", "'Major (by volume, dry air): 78.08% N2, 20.95% O2'"),
        Fact("winds: 0-100 m/s", "'Wind speeds: 0 to 100 m/s'"),
        Fact("moons: 1; rings: no", "'Number of natural satellites 1', 'Planetary ring system No'"),
        Fact("magnetic field: 0.24-0.66 G (surface)", "'Surface (1 Re) field strength: 0.24 - 0.66 Gauss'"),
    ],
    "Mars": [
        Fact("mass: 0.107 Earths", "'Mass (10^24 kg) 0.64169', ratio '0.107'"),
        Fact("volume: 0.151 Earths", "'Volume (10^10 km3) 16.312', ratio '0.151'"),
        Fact("surface gravity: 3.73 m/s² (0.380 × Earth)", "'Surface gravity (mean) (m/s2) 3.73', ratio '0.380'"),
        Fact("escape speed: 5.03 km/s (0.450 × Earth)", "'Escape velocity (km/s) 5.03', ratio '0.450'"),
        Fact("mean density: 3,934 kg/m³", "'Mean density (kg/m3) 3934'"),
        Fact("day: 24.6597 h; spin: 24.6229 h",
             "'Length of day (hrs) 24.6597', 'Sidereal rotation period (hrs) 24.6229'"),
        Fact("year: 686.980 days (1.881 × Earth's)", "'Sidereal orbit period (days) 686.980', ratio '1.881'"),
        Fact("from the Sun: 206.650-249.261 million km",
             "'Perihelion (10^6 km) 206.650', 'Aphelion (10^6 km) 249.261'"),
        Fact("axial tilt: 25.19°", "'Obliquity to orbit (deg) 25.19'"),
        Fact("average temperature: ~214 K (-59 °C)", "'Average temperature: ~214 K (-59 C)'"),
        Fact("day-night range: 184-242 K (Viking 1)",
             "'Diurnal temperature range: 184 K to 242 K (-89 to -31 C) (Viking 1 Lander site)'"),
        Fact("surface pressure: 6.36 mb, 4.0-8.7 by season",
             "'Surface pressure: 6.36 mb at mean radius (variable from 4.0 to 8.7 mb depending on season)'"),
        Fact("atmosphere: 95.1% CO2, 2.59% N2, 1.94% Ar",
             "'Major (by volume): Carbon Dioxide (CO2) 95.1%; Nitrogen (N2) 2.59%; Argon (Ar) 1.94%'"),
        Fact("winds: 2-7 m/s, 17-30 m/s in dust storms",
             "'Wind speeds: 2-7 m/s (summer), 5-10 m/s (fall), 17-30 m/s (dust storm) (Viking Lander sites)'"),
        Fact("moons: 2; rings: no", "'Number of natural satellites 2', 'Planetary ring system No'"),
    ],
    "Jupiter": [
        Fact("mass: 317.83 Earths", "'Mass (10^24 kg) 1,898.13', ratio '317.83'"),
        Fact("volume: 1,321.33 Earths", "'Volume (10^10 km3) 143,128', ratio '1321.33'"),
        Fact("gravity at 1 bar: 25.92 m/s² (2.640 × Earth)", "'Gravity (mean, 1 bar) (m/s2) 25.92', ratio '2.640'"),
        Fact("escape speed: 59.5 km/s (5.32 × Earth)", "'Escape velocity (km/s) 59.5', ratio '5.32'"),
        Fact("mean density: 1,326 kg/m³", "'Mean density (kg/m3) 1,326'"),
        Fact("day: 9.9259 h; spin: 9.9250 h", "'Length of day (hrs) 9.9259', 'Sidereal rotation period (hrs) 9.9250*'"),
        Fact("year: 4,332.589 days (11.862 × Earth's)", "'Sidereal orbit period (days) 4,332.589', ratio '11.862'"),
        Fact("from the Sun: 740.595-816.363 million km",
             "'Perihelion (10^6 km) 740.595', 'Aphelion (10^6 km) 816.363'"),
        Fact("axial tilt: 3.13°", "'Obliquity to orbit (deg) 3.13'"),
        Fact("temperature at 1 bar: 165 K (-108 °C)", "'Temperature at 1 bar: 165 K (-108 C)'"),
        Fact("at 0.1 bar: 112 K (-161 °C)", "'Temperature at 0.1 bar: 112 K (-161 C)'"),
        Fact("atmosphere: 89.8% H2, 10.2% He",
             "'Molecular hydrogen (H2) - 89.8% (2.0%); Helium (He) - 10.2% (2.0%)' (by volume)"),
        Fact("winds: up to 150 m/s", "'Wind speeds: Up to 150 m/s (<30 degrees latitude)'"),
        Fact("moons: 95 by NASA's count; rings: yes", "'Number of natural satellites 95', 'Planetary ring system Yes'"),
        Fact("magnetic field: 4.0-13.0 G, tilted 9.4°",
             "'Surface (1 Rj) field strength: 4.0 - 13.0 Gauss', 'Dipole tilt to rotational axis: 9.4 degrees'"),
    ],
    "Saturn": [
        Fact("mass: 95.16 Earths", "'Mass (10^24 kg) 568.32', ratio '95.16'"),
        Fact("volume: 763.59 Earths", "'Volume (10^10 km3) 82,713', ratio '763.59'"),
        Fact("gravity at 1 bar: 11.19 m/s² (1.140 × Earth)", "'Gravity (mean, 1 bar) (m/s2) 11.19', ratio '1.140'"),
        Fact("escape speed: 35.5 km/s (3.172 × Earth)", "'Escape velocity (km/s) 35.5', ratio '3.172'"),
        Fact("mean density: 687 kg/m³, less than water", "'Mean density (kg/m3) 687'"),
        Fact("day: 10.656 h; spin: 10.656 h", "'Length of day (hrs) 10.656', 'Sidereal rotation period (hrs) 10.656*'"),
        Fact("year: 10,755.699 days (29.447 × Earth's)", "'Sidereal orbit period (days) 10,755.699', ratio '29.447'"),
        Fact("from the Sun: 1,357.554-1,506.527 million km",
             "'Perihelion (10^6 km) 1,357.554', 'Aphelion (10^6 km) 1,506.527'"),
        Fact("axial tilt: 26.73°", "'Obliquity to orbit (deg) 26.73'"),
        Fact("temperature at 1 bar: 134 K (-139 °C)", "'Temperature at 1 bar: 134 K (-139 C)'"),
        Fact("at 0.1 bar: 84 K (-189 °C)", "'Temperature at 0.1 bar: 84 K (-189 C)'"),
        Fact("atmosphere: 96.3% H2, 3.25% He",
             "'Molecular hydrogen (H2) - 96.3% (2.4%); Helium (He) - 3.25% (2.4%)' (by volume)"),
        Fact("winds: up to 400 m/s", "'Wind speeds: Up to 400 m/s (<30 degrees latitude)'"),
        Fact("moons: 274 by NASA's count; rings: yes",
             "'Number of natural satellites 274', 'Planetary ring system Yes'"),
        Fact("magnetic field: 0.18-0.84 G, tilted 0.0°",
             "'Surface (1 Rs) field strength: 0.18 - 0.84 Gauss', 'Dipole tilt to rotational axis: 0.0'"),
    ],
    "Uranus": [
        Fact("mass: 14.54 Earths", "'Mass (10^24 kg) 86.811', ratio '14.54'"),
        Fact("volume: 63.08 Earths", "'Volume (10^10 km3) 6,833', ratio '63.08'"),
        Fact("gravity at 1 bar: 9.01 m/s² (0.918 × Earth)", "'Gravity (mean, 1 bar) (m/s2) 9.01', ratio '0.918'"),
        Fact("escape speed: 21.3 km/s (1.903 × Earth)", "'Escape velocity (km/s) 21.3', ratio '1.903'"),
        Fact("mean density: 1,270 kg/m³", "'Mean density (kg/m3) 1,270'"),
        Fact("day: 17.24 h; spin: -17.24 h (backwards)",
             "'Length of day (hrs) 17.24', 'Sidereal rotation period (hrs) -17.24*'; negative is a backwards spin"),
        Fact("year: 30,685.400 days (84.011 × Earth's)", "'Sidereal orbit period (days) 30,685.400', ratio '84.011'"),
        Fact("from the Sun: 2,732.696-3,001.390 million km",
             "'Perihelion (10^6 km) 2,732.696', 'Aphelion (10^6 km) 3,001.390'"),
        Fact("axial tilt: 97.77° (it rolls on its side)", "'Obliquity to orbit (deg) 97.77'"),
        Fact("temperature at 1 bar: 76 K (-197 °C)", "'Temperature at 1 bar: 76 K (-197 C)'"),
        Fact("at 0.1 bar: 53 K (-220 °C)", "'Temperature at 0.1 bar: 53 K (-220 C)'"),
        Fact("atmosphere: 82.5% H2, 15.2% He, 2.3% CH4",
             "'Molecular hydrogen (H2) - 82.5% (3.3%); Helium (He) - 15.2% (3.3%); Methane (CH4) - 2.3%' (by volume)"),
        Fact("winds: 0-250 m/s", "'Wind speeds: 0-250 m/s'"),
        Fact("moons: 28 by NASA's count; rings: yes", "'Number of natural satellites 28', 'Planetary ring system Yes'"),
        Fact("magnetic field: ~0.1-1.0 G, tilted 58.6°",
             "'Surface (1 Ru) field strength: ~0.1 - 1.0 Gauss', 'Dipole tilt to rotational axis: 58.6 degrees'"),
    ],
    "Neptune": [
        Fact("mass: 17.15 Earths", "'Mass (10^24 kg) 102.409', ratio '17.15'"),
        Fact("volume: 57.74 Earths", "'Volume (10^10 km3) 6,254', ratio '57.74'"),
        Fact("gravity at 1 bar: 11.27 m/s² (1.15 × Earth)", "'Gravity (mean, 1 bar) (m/s2) 11.27', ratio '1.15'"),
        Fact("escape speed: 23.5 km/s (2.10 × Earth)", "'Escape velocity (km/s) 23.5', ratio '2.10'"),
        Fact("mean density: 1,638 kg/m³", "'Mean density (kg/m3) 1,638'"),
        Fact("day: 16.11 h; spin: 16.11 h", "'Length of day (hrs) 16.11', 'Sidereal rotation period (hrs) 16.11*'"),
        Fact("year: 60,189.018 days (164.79 × Earth's)", "'Sidereal orbit period (days) 60,189.018', ratio '164.79'"),
        Fact("from the Sun: 4,471.050-4,558.857 million km",
             "'Perihelion (10^6 km) 4,471.050', 'Aphelion (10^6 km) 4,558.857'"),
        Fact("axial tilt: 28.32°", "'Obliquity to orbit (deg) 28.32'"),
        Fact("temperature at 1 bar: 72 K (-201 °C)", "'Temperature at 1 bar: 72 K (-201 C)'"),
        Fact("at 0.1 bar: 55 K (-218 °C)", "'Temperature at 0.1 bar: 55 K (-218 C)'"),
        Fact("atmosphere: 80.0% H2, 19.0% He, 1.5% CH4",
             "'Molecular hydrogen (H2) - 80.0% (3.2%); Helium (He) - 19.0% (3.2%); Methane (CH4) - 1.5% (0.5%)' "
             "(by volume)"),
        Fact("winds: 0-580 m/s", "'Wind speeds: 0-580 m/s'"),
        Fact("moons: 16 by NASA's count; rings: yes", "'Number of natural satellites 16', 'Planetary ring system Yes'"),
        Fact("magnetic field: ~0.1-0.9 G, tilted 46.9°",
             "'Surface (1 Rn) field strength: ~0.1 - 0.9 Gauss', 'Dipole tilt to rotational axis: 46.9 degrees'"),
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
