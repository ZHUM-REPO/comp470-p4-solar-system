# Data sources (Member 4)

Every number the program starts from is in this folder, with its source and the date it was read beside it. All pages were read on **5 December 2026** (16:12–16:21 UTC). The start date agreed by the group is **2025-01-01 00:00:00 TDB** (JD 2460676.5).

## The files

| File | Holds | Rows |
|---|---|---|
| `sun_planets.csv` | The Sun and the 8 planets | 9 |
| `moons.csv` | Every moon of the 8 planets that JPL lists with an orbit, plus S/2009 S1 (see Gaps) | 456 |
| `asteroids.csv` | Ceres, Vesta, Pallas, Psyche, Bennu, Ryugu, Itokawa, Apophis, Didymos and its moon Dimorphos | 10 |
| `states.csv` | Starting position and velocity of every body at the start date, from JPL Horizons | 473 |
| `moon_elements.csv` | JPL's mean orbital elements for every moon, plus one row for S/2009 S1 built from NASA (used only where Horizons has no state) | 457 |
| `constants.csv` | The few constants `bodies.py` needs | 5 |
| `CHECKS.md` | Results of `python data/check_tables.py` | |

`bodies.py` (repository root) reads these files. `load_bodies()` returns `records, states` in the same order, as `docs/member2/INTEGRATION.md` asks.

### Columns of the three body tables

| Column | Meaning | Unit |
|---|---|---|
| `name` | Unique name. The Sun is `Sun` and Jupiter is `Jupiter`. | |
| `kind` | `star`, `planet`, `moon` or `asteroid` (Dimorphos is a `moon` of Didymos) | |
| `parent` | The parent's `name`; empty for the Sun only | |
| `horizons_id` | The Horizons target used for the state | |
| `gm` | G × mass. Empty = no published mass, so the body is massless. Planets: the planet alone, not the planet system | km³/s² |
| `radius_eq`, `radius_polar` | Equatorial and polar radius. Where a source gives only a mean radius, it is in `radius_eq` and `radius_polar` is empty. Empty `radius_eq` = no measured size, drawn as a dot. | km |
| `rotation_h` | Sidereal rotation period; negative = retrograde, as NASA writes it | hours |
| `pole_ra`, `pole_dec` | North pole of rotation at J2000, ICRF right ascension and declination | degrees |
| `obliquity` | Obliquity, the fallback where no pole is published | degrees |
| `colour` | Dot and trail colour, `#rrggbb`. A display choice, not a measurement. | |
| `<column>_source` | Source key (below), what was read, and `read YYYY-MM-DD` | |

An empty value means no source on our list publishes it. Its source cell is then empty too.

### Columns of `states.csv`

`x, y, z` (km) and `vx, vy, vz` (km/s) exactly as Horizons printed them: **ecliptic of J2000 (ICRF), geometric, TDB**, relative to `center`. The center is always the body's parent (the planet for a moon, the Sun for a planet or asteroid). The only exception is the Sun, whose state is relative to the Solar System Barycenter. `ephemeris` is the JPL ephemeris Horizons named.

`bodies.py` turns them into world axes, `world (x, y, z) = ecliptic (x, z, −y)`, as the shared conventions say. It keeps float64 throughout.

## Sources

| Key | Source | Address | Used for |
|---|---|---|---|
| `HORIZONS` | JPL Horizons API (vectors and target physical data) | https://ssd.jpl.nasa.gov/api/horizons.api ([documentation](https://ssd-api.jpl.nasa.gov/doc/horizons.html)) | Every starting state; GM of the Sun and of each planet alone (planet-centre targets 199–899); Didymos GM; Dimorphos GM, size, spin and pole; the J2000 obliquity used to rotate equatorial elements |
| `NASA-SUN` | NASA NSSDCA Sun Fact Sheet (last updated 9 May 2024) | https://nssdc.gsfc.nasa.gov/planetary/factsheet/sunfact.html | Sun's radius, rotation, pole, obliquity |
| `NASA-MERCURY` … `NASA-NEPTUNE` | NASA NSSDCA per-planet fact sheets (last updated between 11 January 2024 and 19 May 2025) | https://nssdc.gsfc.nasa.gov/planetary/factsheet/ → `mercuryfact.html` … `neptunefact.html` | Planets' equatorial and polar radii, sidereal rotation, north pole, obliquity |
| `NASA-MOON` | NASA NSSDCA Moon Fact Sheet (11 January 2024) | https://nssdc.gsfc.nasa.gov/planetary/factsheet/moonfact.html | Moon's radii, rotation, obliquity |
| `JPL-SAT-PHYS` | JPL Planetary Satellite Physical Parameters | https://ssd.jpl.nasa.gov/sats/phys_par/ | Moon GM (40 moons) and mean radius (41 moons) |
| `JPL-SAT-ELEM` | JPL Planetary Satellite Mean Elements | https://ssd.jpl.nasa.gov/sats/elem/ | The list of moons with an orbit; `moon_elements.csv` |
| `JPL-SBDB` | JPL Small-Body Database API | https://ssd-api.jpl.nasa.gov/sbdb.api?sstr=NUMBER&phys-par=1 | Asteroid GM, size, rotation and pole |
| `JPL-APPROX` | JPL Approximate Positions of the Planets | https://ssd.jpl.nasa.gov/planets/approx_pos.html | J2000.0 = JD 2451545.0 and the 36525-day Julian century |
| `NASA-PIA11665` | NASA Photojournal PIA11665, *A Small Find Near Equinox* (Cassini image of 26 July 2009) | https://science.nasa.gov/photojournal/a-small-find-near-equinox/ | Where S/2009 S1 orbits: about 650 km inside the outer edge of the B ring |
| `NASA-SATRING` | NASA NSSDCA Saturnian Rings Fact Sheet | https://nssdc.gsfc.nasa.gov/planetary/factsheet/satringfact.html | Outer edge of the B ring (117,507 km), for S/2009 S1's orbit. `assets.py` draws the rings from the same sheet |

Also read, and not used for any number in the tables:

- **NASA Planetary Fact Sheet (metric)** (https://nssdc.gsfc.nasa.gov/planetary/factsheet/, last updated 13 November 2026) and its notes page. The notes say its "Orbital Period" is the tropical period for the planets, so Member 2 compares the simulated periods with JPL's sidereal periods instead.
- **JPL Planetary Physical Parameters** (https://ssd.jpl.nasa.gov/planets/phys_par.html). It gives mass and mean radius but no GM and no polar radius. That is why planet GM comes from Horizons and the radii come from NASA's per-planet sheets. Its equatorial radii agree with NASA's: for example, 2440.53 km vs 2440.5 km for Mercury and 71492 km for Jupiter in both.
- **JPL Planetary Satellite Discovery Circumstances** (https://ssd.jpl.nasa.gov/sats/discovery.html). I used it only to find moons the IAU recognises that have no JPL orbit (see Gaps). It lists S/2009 S1 under *Satellites of Saturn* (IAUC 9091). It was not on the agreed source list; ZZ approved this use on 6 December 2026.

### Horizons settings

`EPHEM_TYPE=VECTORS`, `TLIST=2460676.5`, `TIME_TYPE=TDB`, `REF_PLANE=ECLIPTIC`, `REF_SYSTEM=ICRF`, `VEC_TABLE=2`, `VEC_CORR=NONE` (geometric), `OUT_UNITS=KM-S`, `CSV_FORMAT=YES`, and `CENTER` = the parent (`500@10` for planets and asteroids, `500@599` etc. for moons, `500@0` for the Sun, `500@920065803` for Dimorphos). Asteroids use Horizons' small-body records (`1;`, `4;`, …). Didymos uses `920065803`, the Didymos primary body, so Dimorphos can orbit it.

## Choices worth knowing

- **Planet GM is the planet alone.** The moons are separate bodies, so a planet-system GM would count their mass twice. Horizons' planet-centre pages (599, 699, …) give the planet-only GM. Example: Jupiter 126,686,531.9 km³/s².
- **The Moon's GM** comes from `JPL-SAT-PHYS` (4902.800, DE440). Horizons' page for 301 gives 4902.800066, which Member 2's checks use. They differ by 1.3 × 10⁻⁸ of the value.
- **Mean radius as equatorial radius.** `JPL-SAT-PHYS` and `JPL-SBDB` give a single mean radius (SBDB gives an effective diameter, halved here). It goes in `radius_eq` with `radius_polar` empty, so the body is drawn as a sphere of its mean size.
- **Rotation periods** are sidereal for the Sun, planets and Moon (NASA). For asteroids they are synodic, which is what SBDB lists. Rotation of the giant planets is in System III or magnetic coordinates, per NASA's footnotes. Other moons have no rotation period on our sources.
- **Poles** are at J2000 (T = 0 in NASA's formulas). For Neptune, NASA's formula `299.36 + 0.70 sin N`, `43.46 − 0.51 cos N` with `N = 357.85 + 52.316 T` is evaluated at T = 0. NASA gives the IAU north pole, which for Venus and Uranus (negative rotation) points opposite to the spin.
- **Uranus's equator for mean elements.** For moons whose elements JPL refers to the planet's equator, `bodies.py` uses the spin pole: it flips the IAU pole when the rotation is negative. JPL's own Laplace pole for Puck in the same table (R.A. 77.3°, Dec. 15.2°) is that flipped pole. Without the flip, the orbit planes of Uranus's moons came out 180° from Horizons' (the test is in `CHECKS.md`).
- **Names.** Moons use Horizons' names. JPL's elements table writes "Magaclite" and "Philophrosyn"; Horizons writes Megaclite and Philophrosyne. Unnamed moons use their designation in JPL's discovery-page style, for example `S/2003 J2`.
- **Puck** has two rows in JPL's elements table (URA182 and URA184). `bodies.py` uses the newer epoch when it needs elements. Puck has a Horizons state, so neither row is used.

## Gaps

- **Masses.** `JPL-SAT-PHYS` gives a GM for 40 moons. Nereid has a size but is listed with GM 0.00000, so it is massless. The other 416 moons are massless. Apophis has no published GM, so it is massless.
- **Sizes.** 41 moons have a measured size (40 from `JPL-SAT-PHYS` plus the Moon from NASA). The other 415 are drawn as dots marked "size not measured".
- **No state in Horizons: Daphnis.** Horizons answers *No ephemeris for target "Daphnis" after A.D. 2018-JAN-17*. Its state is built by `bodies.py` from JPL's mean elements and the record is marked `approximate = True`. JPL warns that mean elements are not meant for computing positions. `CHECKS.md` measures how far off they are for moons where Horizons does have a state.
- **No JPL orbit at all: S/2009 S1.** JPL's discovery page lists it among Saturn's satellites, but it has no row in JPL's elements table and no Horizons state. NASA's Cassini caption (`NASA-PIA11665`) places it about 650 km inside the outer edge of the B ring, which `NASA-SATRING` puts at 117,507 km. Its row in `moon_elements.csv` is therefore a circular orbit of 116,857 km in Saturn's equatorial plane (the ring plane), with the period worked out from that radius and Saturn's GM. No position along the orbit is published, so it starts on the far side of Saturn from S/2009 S2, the moon with the nearest orbit (JPL: 117,061 km). The record is marked `approximate = True`. It has no published mass or size, so it is a massless dot. ZZ approved adding it on 6 December 2026.
- **Out of scope:** Pluto's five moons are in JPL's tables but Pluto is not one of our 8 planets.
- **Counts.** NASA's fact sheets count 95 moons of Jupiter, 274 of Saturn, 28 of Uranus and 16 of Neptune. JPL has orbits for 115, 292, 29 and 16. Its list includes moons with provisional designations that NASA's counts do not.

## Checking the data

```bash
python data/check_tables.py
```

This takes about a second. It writes `data/CHECKS.md`, with a log in `data/check_tables.log`. It checks the following:

- every value has a source and a read date;
- the values are in range;
- the states match Member 2's separately read `checks/check_data.json`;
- every moon's starting state gives a sensible period;
- the mean-element code rotates its frames correctly;
- the full catalogue runs in Member 2's physics.
