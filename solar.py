import logging
import math
from collections import namedtuple
from datetime import datetime, timedelta

import numpy as np

import facts

log = logging.getLogger(__name__)

Source = namedtuple("Source", "title url reading read")
Group = namedtuple("Group", "hemisphere latitude longitude diameter_km life_days start_day")

READ = "read 2026-12-06"
SWPC_OBSERVED = Source("NOAA SWPC observed solar cycle indices",
                       "https://services.swpc.noaa.gov/json/solar-cycle/observed-solar-cycle-indices.json",
                       "'ssn': mean monthly S.I.D.C. sunspot number", READ)
SWPC_PREDICTED = Source("NOAA SWPC predicted solar cycle",
                        "https://services.swpc.noaa.gov/json/solar-cycle/predicted-solar-cycle.json",
                        "'predicted_ssn': predicted sunspot number", READ)
NASA_CYCLE_START = Source("NASA: Solar Cycle 25 Is Here (15 September 2020)",
                          "https://www.nasa.gov/news-release/solar-cycle-25-is-here-nasa-noaa-scientists-explain-what-"
                          "that-means/", "'solar minimum occurred in December 2019'", READ)
NASA_STARCHILD = Source("NASA StarChild: What is the solar cycle?",
                        "https://starchild.gsfc.nasa.gov/docs/StarChild/questions/question17.html",
                        "'sunspots appear at an average latitude of about 25 - 30 degrees'; 'Sunspots come in sizes "
                        "between about 2500 km and about 50,000 km'; the largest 'last several weeks'", READ)
NASA_MSFC = Source("NASA Marshall Solar Physics: The Sunspot Cycle", "https://solarscience.msfc.nasa.gov/SunspotCycle.shtml",
                   "the sunspot number is the spots plus ten times the groups; 'most sunspot groups have, on average, "
                   "about ten spots'", READ)
NASA_BUTTERFLY = Source("NASA Earth Observatory: The Butterfly Diagram",
                        "https://earthobservatory.nasa.gov/features/SolarMax/solarmax_3.php",
                        "'By the time the sunspots reach the equator, the cycle is at a minimum'", READ)
SOURCES = (SWPC_OBSERVED, SWPC_PREDICTED, NASA_CYCLE_START, NASA_STARCHILD, NASA_MSFC, NASA_BUTTERFLY)

OBSERVED_SSN = {
    "2019-11": 0.5, "2019-12": 1.5, "2020-01": 6.2, "2020-02": 0.2, "2020-03": 1.5, "2020-04": 5.2, "2020-05": 0.2,
    "2020-06": 5.8, "2020-07": 6.1, "2020-08": 7.5, "2020-09": 0.6, "2020-10": 14.6, "2020-11": 34.5, "2020-12": 23.1,
    "2021-01": 10.4, "2021-02": 8.2, "2021-03": 17.2, "2021-04": 24.5, "2021-05": 21.2, "2021-06": 25.0,
    "2021-07": 34.3, "2021-08": 22.0, "2021-09": 51.3, "2021-10": 37.4, "2021-11": 34.8, "2021-12": 67.5,
    "2022-01": 55.3, "2022-02": 60.9, "2022-03": 78.6, "2022-04": 84.0, "2022-05": 96.5, "2022-06": 70.3,
    "2022-07": 91.4, "2022-08": 74.6, "2022-09": 96.0, "2022-10": 95.5, "2022-11": 80.5, "2022-12": 112.8,
    "2023-01": 144.4, "2023-02": 111.3, "2023-03": 123.3, "2023-04": 97.6, "2023-05": 137.4, "2023-06": 160.5,
    "2023-07": 160.0, "2023-08": 114.8, "2023-09": 134.2, "2023-10": 99.9, "2023-11": 107.1, "2023-12": 113.5,
    "2024-01": 126.0, "2024-02": 123.0, "2024-03": 103.7, "2024-04": 137.0, "2024-05": 172.1, "2024-06": 164.1,
    "2024-07": 196.8, "2024-08": 216.0, "2024-09": 141.1, "2024-10": 165.8, "2024-11": 154.1, "2024-12": 154.6,
    "2025-01": 137.0, "2025-02": 155.7, "2025-03": 134.2, "2025-04": 141.4, "2025-05": 78.5, "2025-06": 114.6,
    "2025-07": 125.9, "2025-08": 133.7, "2025-09": 129.7, "2025-10": 114.8, "2025-11": 91.7, "2025-12": 124.2,
    "2026-01": 115.0, "2026-02": 77.4, "2026-03": 86.6, "2026-04": 79.0, "2026-05": 101.8, "2026-06": 93.3,
    "2026-07": 78.1, "2026-08": 76.0, "2026-09": 60.3, "2026-10": 45.7, "2026-11": 67.0,
}
PREDICTED_SSN = {
    "2026-12": 80.9, "2027-01": 81.4, "2027-02": 81.8, "2027-03": 81.6, "2027-04": 80.7, "2027-05": 79.1,
    "2027-06": 76.8, "2027-07": 74.2, "2027-08": 71.3, "2027-09": 68.4, "2027-10": 65.6, "2027-11": 62.9,
    "2027-12": 60.3, "2028-01": 57.8, "2028-02": 55.3, "2028-03": 53.1, "2028-04": 50.8, "2028-05": 48.6,
    "2028-06": 46.4, "2028-07": 44.3, "2028-08": 42.3, "2028-09": 40.2, "2028-10": 38.4, "2028-11": 36.5,
    "2028-12": 34.7, "2029-01": 32.9, "2029-02": 31.2, "2029-03": 29.7, "2029-04": 28.1, "2029-05": 26.6,
    "2029-06": 25.2, "2029-07": 23.8, "2029-08": 22.5, "2029-09": 21.2, "2029-10": 20.0, "2029-11": 18.8,
    "2029-12": 17.7, "2030-01": 16.6, "2030-02": 15.6, "2030-03": 14.7, "2030-04": 13.8, "2030-05": 12.9,
    "2030-06": 12.1, "2030-07": 11.3, "2030-08": 10.6, "2030-09": 9.9, "2030-10": 9.2, "2030-11": 8.6,
    "2030-12": 8.0,
}

CYCLE_START = datetime(2019, 12, 1)
EPOCH = datetime(2000, 1, 1)
CYCLE_YEARS = 11.4
YEAR_DAYS = 365.25
START_LATITUDE_DEG = 27.5
LATITUDE_SPREAD_DEG = 2.5
MIN_DIAMETER_KM = 2500.0
MAX_DIAMETER_KM = 50000.0
SHORTEST_LIFE_DAYS = 3.0
LONGEST_LIFE_DAYS = 42.0
WINDOW_DAYS = 14.0
SSN_PER_GROUP = 10.0
MAX_GROUPS = 12
MAX_SLOTS = 24
FOLLOWER_SIZE = 0.6
FOLLOWER_GAP = 1.5


def month_key(when):
    return f"{when.year:04d}-{when.month:02d}"


def seconds(when):
    return (when - EPOCH).total_seconds()


def month_middle(key):
    year, month = (int(part) for part in key.split("-"))
    first = datetime(year, month, 1)
    following = datetime(year + month // 12, month % 12 + 1, 1)
    return first + (following - first) / 2


def monthly_table():
    table = dict(OBSERVED_SSN)
    for key, value in PREDICTED_SSN.items():
        table.setdefault(key, value)
    keys = sorted(table)
    times = np.array([seconds(month_middle(key)) for key in keys])
    return keys, times, np.array([table[key] for key in keys])


KEYS, TIMES, VALUES = monthly_table()
CYCLE_S = CYCLE_YEARS * YEAR_DAYS * 86400.0


def cycle_years():
    sheet = next((fact.reading for fact in facts.FACTS["Sun"] if fact.line.startswith("sunspot cycle")), "")
    if str(CYCLE_YEARS) not in sheet:
        log.warning("the sunspot cycle here (%s years) is not the Sun Fact Sheet's (%s)", CYCLE_YEARS, sheet)
    return CYCLE_YEARS


def sunspot_number(when):
    stamp = seconds(when)
    if stamp > TIMES[-1]:
        stamp -= math.ceil((stamp - TIMES[-1]) / CYCLE_S) * CYCLE_S
    return float(np.interp(stamp, TIMES, VALUES))


def from_data(when):
    if seconds(when) > TIMES[-1]:
        return "repeat"
    return "observed" if month_key(when) in OBSERVED_SSN else "predicted"


def month_value(when):
    stamp = seconds(when)
    kind = from_data(when)
    if kind == "repeat":
        when = EPOCH + timedelta(seconds=stamp - math.ceil((stamp - TIMES[-1]) / CYCLE_S) * CYCLE_S)
    key = min(max(month_key(when), KEYS[0]), KEYS[-1])
    if kind != "repeat":
        kind = "observed" if key in OBSERVED_SSN else "predicted"
    return key, OBSERVED_SSN.get(key, PREDICTED_SSN.get(key)), kind


def cycle_phase(when):
    return ((when - CYCLE_START).total_seconds() / CYCLE_S) % 1.0


def band_latitude(when):
    return START_LATITUDE_DEG * (1.0 - cycle_phase(when))


def make_group(slot, window):
    rng = np.random.default_rng([slot, window, 470])
    diameter = MIN_DIAMETER_KM * (MAX_DIAMETER_KM / MIN_DIAMETER_KM) ** rng.random()
    share = (diameter - MIN_DIAMETER_KM) / (MAX_DIAMETER_KM - MIN_DIAMETER_KM)
    life = SHORTEST_LIFE_DAYS + share * (LONGEST_LIFE_DAYS - SHORTEST_LIFE_DAYS)
    return Group(1.0 if rng.random() < 0.5 else -1.0, (rng.random() * 2.0 - 1.0) * LATITUDE_SPREAD_DEG,
                 rng.random() * 360.0, diameter, life, rng.random() * WINDOW_DAYS)


def direction(lat_deg, lon_deg):
    lat, lon = math.radians(lat_deg), math.radians(lon_deg)
    return np.array([math.cos(lat) * math.cos(lon), math.sin(lat), -math.cos(lat) * math.sin(lon)])


class Sunspots:
    def __init__(self, sun_radius_km):
        self.sun_radius_km = float(sun_radius_km)
        self.groups = {}
        self.last = None
        self.cached = None
        cycle_years()
        log.info("sunspots: monthly sunspot numbers %s to %s (NOAA SWPC, observed to %s, then predicted), cycle %g "
                 "years from %s (NASA), up to %d groups", KEYS[0], KEYS[-1], max(OBSERVED_SSN), CYCLE_YEARS,
                 CYCLE_START.strftime("%B %Y"), MAX_GROUPS)

    def group(self, slot, window):
        key = (slot, window)
        if key not in self.groups:
            if len(self.groups) > 8 * MAX_SLOTS:
                self.groups.clear()
            self.groups[key] = make_group(slot, window)
        return self.groups[key]

    def active(self, when):
        slots = min(int(round(sunspot_number(when) / SSN_PER_GROUP)), MAX_SLOTS)
        day = (when - CYCLE_START).total_seconds() / 86400.0
        found = []
        for slot in range(slots):
            shifted = day + slot * WINDOW_DAYS / MAX_SLOTS
            now = math.floor(shifted / WINDOW_DAYS)
            for window in range(now - math.ceil(LONGEST_LIFE_DAYS / WINDOW_DAYS), now + 1):
                group = self.group(slot, window)
                age = shifted - window * WINDOW_DAYS - group.start_day
                if 0.0 <= age < group.life_days:
                    found.append((group, age))
        found.sort(key=lambda item: -item[0].diameter_km)
        return found[:MAX_GROUPS]

    def spots(self, when):
        if self.cached is not None and self.cached[0] == when:
            return list(self.cached[1])
        band = band_latitude(when)
        out = []
        found = self.active(when)
        for group, age in found:
            grow = math.sqrt(math.sin(math.pi * age / group.life_days))
            latitude = group.hemisphere * max(band + group.latitude, 0.0)
            radius = 0.5 * group.diameter_km * grow / self.sun_radius_km
            gap = math.degrees(2.0 * radius) * FOLLOWER_GAP
            out.append((*direction(latitude, group.longitude), radius))
            out.append((*direction(latitude + 0.3 * group.hemisphere * gap, group.longitude - gap),
                        FOLLOWER_SIZE * radius))
        state = (when.year, when.month)
        if state != self.last:
            self.last = state
            log.debug("sunspots %s: sunspot number %.1f (%s), %d groups at about %.1f degrees latitude", month_key(when),
                      sunspot_number(when), from_data(when), len(found), band)
        self.cached = (when, out)
        return list(out)


def describe():
    lines = [f"{source.title}: {source.url} ({source.reading}; {source.read})" for source in SOURCES]
    lines.append(f"{len(OBSERVED_SSN)} observed months {min(OBSERVED_SSN)} to {max(OBSERVED_SSN)}, "
                 f"{len(PREDICTED_SSN)} predicted months {min(PREDICTED_SSN)} to {max(PREDICTED_SSN)}")
    return lines + events_text()


def when_from(start, seconds):
    try:
        return start + timedelta(seconds=float(seconds))
    except OverflowError:
        log.warning("simulated date out of range (%.3g s after %s); the Sun stays as at the start", seconds, start)
        return start

Flare = namedtuple("Flare", "peak klass latitude longitude region source")
Cme = namedtuple("Cme", "name flare time21_5 speed latitude longitude half_angle arrival source")
Note = namedtuple("Note", "when text source")

DONKI = "NASA DONKI"
DONKI_FLARES = "https://kauai.ccmc.gsfc.nasa.gov/DONKI/view/FLR/"
FLARES = [
    Flare(datetime(2025, 5, 13, 15, 38), "X1.2", 7.0, 80.0, "14086", f"{DONKI_FLARES}38840/2 (N07W80)"),
    Flare(datetime(2025, 6, 19, 23, 50), "X1.9", 19.0, 38.0, "14114", f"{DONKI_FLARES}39625/2 (N19W38)"),
    Flare(datetime(2025, 11, 10, 9, 19), "X1.2", 25.0, 16.0, "14274", f"{DONKI_FLARES}42570/2 (N25W16)"),
    Flare(datetime(2025, 11, 11, 10, 4), "X5.1", 27.0, 27.0, "14274", f"{DONKI_FLARES}42610/2 (N27W27)"),
    Flare(datetime(2025, 12, 1, 2, 49), "X1.9", 23.0, -90.0, "14299", f"{DONKI_FLARES}43152/4 (N23E90)"),
    Flare(datetime(2026, 1, 18, 18, 9), "X1.9", -15.0, -20.0, "14341", f"{DONKI_FLARES}44029/2 (S15E20)"),
    Flare(datetime(2026, 2, 1, 12, 33), "X1.0", 13.0, -42.0, "14366", f"{DONKI_FLARES}44326/2 (N13E42)"),
    Flare(datetime(2026, 2, 2, 0, 36), "X2.8", 13.0, -35.0, "14366", f"{DONKI_FLARES}44364/2 (N13E35)"),
]
CMES = [
    Cme("2025-11-11T10:23:00-CME-001", "X5.1", datetime(2025, 11, 11, 11, 54), 1856.0, 24.0, 22.0, 45.0,
        datetime(2025, 11, 12, 18, 52),
        "direction 22/24 and Time@21.5 2025-11-11T11:54Z: https://webtools.ccmc.gsfc.nasa.gov/DONKI/view/CMEAnalysis/"
        "42622/1; speed 1856 km/s and half width 45 deg: https://kauai.ccmc.gsfc.nasa.gov/CMEscoreboard/prediction/"
        "detail/5044; Earth shock 2025-11-12T18:52 (IPS linked to https://kauai.ccmc.gsfc.nasa.gov/DONKI/view/GST/"
        "42662/1)"),
    Cme("2026-01-18T18:09:00-CME-001", "X1.9", datetime(2026, 1, 18, 19, 55), 1820.0, -6.0, -2.0, 53.0,
        datetime(2026, 1, 19, 18, 0),
        "'2026-01-18T19:55 lat=-6 lon=-2 rad=53 vel=1820': https://kauai.ccmc.gsfc.nasa.gov/DONKI/report/"
        "generateEnlilInputs/WSAENLIL/2026-01-17/2026-01-18/PDF?mostAccurateOnly=false; at Earth by the storm's "
        "start, 2026-01-19T18:00Z: https://webtools.ccmc.gsfc.nasa.gov/DONKI/view/GST/44061/1"),
]
NOAA_SCALE = Source("NOAA SWPC: NOAA Space Weather Scales", "https://www.spaceweather.gov/noaa-scales-explanation",
                    "'Kp = 5 (G1) Kp = 6 (G2) Kp = 7 (G3) Kp = 8, 9- (G4) Kp = 9o (G5)'", READ)
NOTES = [
    Note(datetime(2025, 4, 16, 20, 55), "G4 (severe) geomagnetic storm at Earth (NOAA SWPC)",
         "https://www.spaceweather.gov/news/g4-severe-geomagnetic-storm-levels-observed"),
    Note(datetime(2025, 6, 1, 9, 0), "geomagnetic storm at Earth: Kp 8.0, G4 (NOAA Kp via NASA DONKI)",
         "https://kauai.ccmc.gsfc.nasa.gov/DONKI/view/GST/39234/1"),
    Note(datetime(2025, 11, 12, 1, 20), "G4 (severe) geomagnetic storm at Earth (NOAA SWPC)",
         "https://www.spaceweather.gov/news/g4-severe-storm-levels-reached"),
    Note(datetime(2025, 11, 12, 18, 52), "the CME from the X5.1 flare reaches Earth (NASA DONKI)",
         "https://kauai.ccmc.gsfc.nasa.gov/DONKI/view/GST/42662/1"),
    Note(datetime(2026, 1, 19, 21, 0), "geomagnetic storm at Earth: Kp 8.33, G4 (NOAA Kp via NASA DONKI)",
         "https://webtools.ccmc.gsfc.nasa.gov/DONKI/view/GST/44061/1"),
    Note(datetime(2026, 1, 20, 0, 0), "geomagnetic storm at Earth: Kp 8.67, G4 (NOAA Kp via NASA DONKI)",
         "https://webtools.ccmc.gsfc.nasa.gov/DONKI/view/GST/44061/1"),
]
FLASH_REAL_S = 2.5
CME_FADE_AU = 1.6
AU_KM = 149597870.7
CME_START_KM = 21.5 * 695700.0
NO_EARTH = np.array([1.0, 0.0, 0.0])


def unit(v):
    v = np.asarray(v, dtype=float)
    n = float(np.linalg.norm(v))
    return v / n if n > 0.0 else v


def heliographic(latitude, longitude, toward_earth, north):
    north = unit(north)
    x = unit(toward_earth - (toward_earth @ north) * north)
    west = np.cross(north, x)
    lat, lon = math.radians(latitude), math.radians(longitude)
    return unit(math.cos(lat) * math.cos(lon) * x + math.cos(lat) * math.sin(lon) * west + math.sin(lat) * north)


def even_slowing(cme, trip, distance):
    slowing = max(2.0 * (CME_START_KM + cme.speed * trip - distance) / (trip * trip), 0.0)
    return slowing if slowing * trip <= cme.speed else None


def cme_target(cme, earth_km):
    trip = (cme.arrival - cme.time21_5).total_seconds()
    if earth_km:
        slowing = even_slowing(cme, trip, earth_km)
        if slowing is not None:
            return earth_km, slowing, "Earth"
        why = "Earth is nearer than it could slow down for"
    else:
        why = "Earth is not in the scene"
    slowing = even_slowing(cme, trip, AU_KM)
    return AU_KM, 0.0 if slowing is None else slowing, f"1 au ({why})"


def cme_radius(cme, seconds, earth_km):
    if cme.arrival is None:
        return CME_START_KM + cme.speed * seconds
    trip = (cme.arrival - cme.time21_5).total_seconds()
    slowing = cme_target(cme, earth_km)[1]
    if seconds <= trip:
        return CME_START_KM + cme.speed * seconds - 0.5 * slowing * seconds * seconds
    return (CME_START_KM + cme.speed * trip - 0.5 * slowing * trip * trip
            + (cme.speed - slowing * trip) * (seconds - trip))


def crossed(previous, now, when):
    return previous is not None and previous < when <= now


class Activity:
    def __init__(self):
        self.previous = None
        self.flashes = []
        self.directions = {}
        self.reach = {}
        log.info("solar events: %d X-class flares, %d CMEs and %d storm notes from NASA DONKI and NOAA SWPC, "
                 "%s to %s", len(FLARES), len(CMES), len(NOTES), min(f.peak for f in FLARES).date(),
                 max(n.when for n in NOTES).date())

    def step(self, when, real_time, sun_world, earth_world, north, to_object):
        if earth_world is None:
            toward, earth_km = NO_EARTH, None
        else:
            toward = np.asarray(earth_world, dtype=float) - sun_world
            earth_km = float(np.linalg.norm(toward))
        events = []
        for flare in FLARES:
            if crossed(self.previous, when, flare.peak):
                world = heliographic(flare.latitude, flare.longitude, toward, north)
                self.flashes.append((flare, real_time, unit(to_object @ world)))
                events.append((flare.peak, f"{flare.klass} flare from region {flare.region}, "
                                           f"{flare.peak:%d %b %Y %H:%M} UTC (NASA DONKI)"))
                log.info("flare %s at %s UTC from region %s (%s)", flare.klass, flare.peak, flare.region, flare.source)
        for note in NOTES:
            if crossed(self.previous, when, note.when):
                events.append((note.when, f"{note.text}, {note.when:%d %b %Y %H:%M} UTC"))
                log.info("space weather: %s at %s UTC (%s)", note.text, note.when, note.source)
        for cme in CMES:
            if cme.name not in self.directions and when >= cme.time21_5:
                self.directions[cme.name] = heliographic(cme.latitude, cme.longitude, toward, north)
                self.reach[cme.name] = earth_km
                self.describe_cme(cme, earth_km)
        self.previous = when
        self.flashes = [item for item in self.flashes if real_time - item[1] < FLASH_REAL_S]
        said = [text for _, text in sorted(events, key=lambda item: item[0])]
        return self.flare(when, real_time), self.cmes(when), said

    @staticmethod
    def describe_cme(cme, earth_km):
        if cme.arrival is None:
            log.info("CME %s leaves the Sun at %.0f km/s (%s)", cme.name, cme.speed, cme.source)
            return
        target, slowing, aim = cme_target(cme, earth_km)
        trip = (cme.arrival - cme.time21_5).total_seconds()
        log.log(logging.INFO if aim == "Earth" else logging.WARNING,
                "CME %s leaves the Sun at %.0f km/s and slows evenly to reach %s, %.4g km out, at %s, arriving at "
                "%.0f km/s (%s)", cme.name, cme.speed, aim, target, cme.arrival, cme.speed - slowing * trip,
                cme.source)

    def flare(self, when, real_time):
        best = (0.0, 0.0, 0.0, 0.0)
        for flare, started, direction in self.flashes:
            age = real_time - started
            level = min(max(age, 0.03) / 0.15, 1.0) * max(0.0, 1.0 - age / FLASH_REAL_S) ** 1.5
            if level > best[3]:
                best = (*direction, level)
        return best

    def cmes(self, when):
        out = []
        for cme in CMES:
            direction = self.directions.get(cme.name)
            if direction is None:
                continue
            radius = cme_radius(cme, (when - cme.time21_5).total_seconds(), self.reach.get(cme.name))
            if radius <= 0.0 or radius > CME_FADE_AU * AU_KM:
                continue
            fade = 1.0 - radius / (CME_FADE_AU * AU_KM)
            out.append((direction, radius, math.radians(cme.half_angle), fade))
        return out

    def reset(self):
        self.previous = None
        self.flashes = []
        self.directions = {}
        self.reach = {}


def events_text():
    lines = [f"flare {f.klass} {f.peak:%Y-%m-%d %H:%M} UTC, {f.source}" for f in FLARES]
    lines += [f"CME {c.name}: {c.speed:g} km/s, half width {c.half_angle:g} deg, {c.source}" for c in CMES]
    lines += [f"note {n.when:%Y-%m-%d %H:%M} UTC: {n.text}, {n.source}" for n in NOTES]
    lines.append(f"{NOAA_SCALE.title}: {NOAA_SCALE.url} ({NOAA_SCALE.reading}; {NOAA_SCALE.read})")
    return lines
