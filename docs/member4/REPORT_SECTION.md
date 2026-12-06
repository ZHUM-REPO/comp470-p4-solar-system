# Data and evidence (Member 4) — draft

The numbers below come from `data/CHECKS.md` (`python data/check_tables.py`) and `evidence/EVIDENCE.md`. Rerun both on the final code before the hand-in and update any number that changes. The parts marked *(to fill)* need ZZ's depth demo and gamma toggle.

## Data

The program starts from **475 bodies** at **2025-01-01 00:00:00 TDB**: the Sun, the 8 planets, 457 moons and 9 asteroids. The moons are every moon of the planets that JPL lists with an orbit, the Saturn moonlet S/2009 S1, and Dimorphos, the moon of the asteroid Didymos. No size, mass, period or speed from the tables is typed into the code. Every value sits in a table in `data/` with its source and the date it was read (5 December 2026), and `data/SOURCES.md` lists the sources. The renderer's own catalogue, `assets.py` (maps, shape models, ring bands, the asteroids' measured axes and albedos, Earth's core radius), keeps each of its numbers with its source and read date in the same way.

| What | Source |
|---|---|
| Starting positions and velocities | JPL Horizons, ecliptic J2000, each body relative to its parent (the Sun relative to the solar-system barycentre) |
| GM of the Sun and planets | JPL Horizons physical data. Planets use the planet alone, not the planet system: the moons are separate bodies, so a system GM would count their mass twice. |
| Radii, rotation periods, poles of the Sun, planets and Moon | NASA NSSDCA fact sheets |
| GM and size of the other moons | JPL Planetary Satellite Physical Parameters |
| GM, size, rotation and pole of asteroids | JPL Small-Body Database (Didymos and Dimorphos: Horizons) |

**Gaps.** Only 58 bodies have a published mass. They pull on everything, and the other 417 are massless: they feel gravity but do not pull. Their real pull is negligible, and leaving it out keeps each step cheap. Only 60 bodies have a measured size; the others are drawn as dots marked "size not measured". Horizons has a starting state for every body but two. Its ephemeris for Daphnis ends in 2018, so Daphnis starts from JPL's mean elements. S/2009 S1 has no JPL orbit at all; NASA's Cassini caption places it about 650 km inside the outer edge of the B ring, so it starts on a circular orbit there, on the far side of Saturn from its nearest neighbour, S/2009 S2. Both are marked approximate.

**Loader.** `bodies.py` reads the tables and returns the records and starting states in the form the physics takes: world axes, km and km/s, float64. For a moon that needs mean elements, it moves the mean anomaly and the node to the start date. It then rotates the elements from the planet's Laplace plane or equator into the ecliptic, using the plane's pole from the same JPL table. For Uranus, whose rotation is retrograde, it uses the spin axis rather than the IAU north pole.

## Checks

| Check | Result |
|---|---|
| Every value has a source and read date; values in range | 1,583 values and rows, pass |
| States against Member 2's separately read Horizons data | Same to 5.5 × 10⁻¹¹ of the distance; GM identical except the Moon's (1.3 × 10⁻⁸, two JPL sources) |
| Two-body period of each moon's starting state vs JPL's period | Regular moons: median 0.20%, largest 1.4%. Irregular moons: median 1.3%. |
| Mean elements turned into states, for 454 moons that also have a Horizons state | Orbit planes within 0.06° (Laplace frame) and 0.11° (equatorial) median |
| Full catalogue in Member 2's physics | 1.7 ms per frame at 1 day/s, 6.1 ms at 100 days/s, all positions finite |
| Full catalogue in Member 3's sandbox | Info panel for all 475 bodies, mass change, deleting Saturn and reversing time all work; about 3 ms per frame |

**Periods.** The two-body period check shows that each starting state belongs to the right moon and parent and is in the right units. A mistake there would show as tens of percent or more. Distant irregular moons differ more because the Sun keeps changing their orbits, so a period taken at one instant differs from JPL's long-term mean.

**Mean elements.** The test also shows why mean elements are a last resort. The orbit planes agree, but after 25 years the positions along the orbit are off by a median of 19–75° depending on the frame. This matches JPL's warning that these elements are not meant for computing positions.

## Evidence

**Depth buffer.** On the recording machine, `evidence/depth_bits.py` reports a *(to fill)*-bit depth buffer. The title's depth step d²/(near·2²⁴) assumes 24 bits.

**Depth precision (L05 p.25; L03 p.14–29).** The hidden sphere has the radius of Earth's core, 3,485 km (NASA Earth fact sheet), so its surface lies 2,893 km below Earth's. From the program's starting view, 19,134 km from the surface, one depth step is 5.5 km with near = 4 km, so the sphere is predicted to stay hidden. With near = 2 m the step is 10,911 km, so z-fighting is predicted. *(to fill: what happened, with the two screenshots and the title values.)* Halving the near plane doubles the step: precision depends on near/d². That is why the renderer sets the near plane from the distance to the focused body every frame.

**Gamma (L03 p.30–39).** Naive lighting applies cos θ to sRGB values, which the screen raises to about the power 2.2. The day side is predicted to fall off too fast toward the terminator. Gamma-correct lighting works in linear light and encodes once at the end, so the falloff should look gradual. *(to fill: the two screenshots and the comparison of one point in both.)*
