# Integrating Member 4's part: data

Files: `bodies.py` and `data/` for the program; `evidence/` for the graded measurements. They use only numpy and the standard library, plus Member 2's `kepler.py`. Merge this after Member 2's pull request, because `bodies.py` imports `kepler`.

## What ZZ adds to main.py

```python
from bodies import load_bodies, START_EPOCH
from physics import Physics
from sandbox import Sandbox

records, states = load_bodies()          # 475 bodies, the same order everywhere
physics = Physics(records, states)
sb = Sandbox(physics, records, START_EPOCH, on_change=on_sandbox_event)
```

For the checkpoint, the core runs with fewer bodies:

```python
records, states = load_bodies(kinds=("star", "planet"))            # Sun and 8 planets
records, states = load_bodies(kinds=("star", "planet", "moon"))    # plus every planet's moons
```

A body is kept only if its own kind and every ancestor's kind are listed, so a moon never arrives without its planet.

## What load_bodies() returns

**records**: one dict per body, parents always before their children (Sun, planets, moons by planet, asteroids, then Dimorphos after Didymos).

| Key | Value |
|---|---|
| `name` | Unique; `"Sun"` and `"Jupiter"` exactly |
| `kind` | `"star"`, `"planet"`, `"moon"`, `"asteroid"` |
| `parent` | Parent's name, `None` for the Sun |
| `gm` | km³/s², `None` = massless. Planets: the planet alone |
| `radius_eq`, `radius_polar` | km, `None` = not measured (draw a dot) / not given |
| `rotation_h` | Hours, negative = retrograde, `None` = not published |
| `pole_ra`, `pole_dec` | North pole at J2000, ICRF degrees, `None` = not published |
| `obliquity` | Degrees, the fallback where no pole is published |
| `colour` | `"#rrggbb"` |
| `approximate` | `True` only for Daphnis, which starts from JPL's mean elements, and S/2009 S1, whose orbit is placed from NASA (`data/SOURCES.md`, Gaps) |
| `state_source`, `gm_source`, … | Where each value came from, with the read date |
| `horizons_id` | The Horizons target |

**states**: one `(position, velocity)` per record, numpy float64 arrays. Each is relative to the parent, in km and km/s, in **world axes** (world = ecliptic `(x, z, −y)`). The Sun's state is relative to the solar-system barycentre.

`START_EPOCH` is `datetime(2025, 1, 1, 0, 0, 0)`, in TDB: the agreed start date, in the form Member 3's `Sandbox` takes. Pass this, not `START_DATE`. `START_DATE` is the same date as text, `"2025-01-01 00:00:00 TDB"`, for titles and logs, and `Sandbox` rejects it because of the " TDB". `load_bodies()` checks that `START_EPOCH` and `data/constants.csv` give the same Julian date.

## Spin axis for the renderer (ZZ)

`pole_ra` and `pole_dec` are the north pole in the ICRF equatorial frame. To get the axis in world coordinates:

```python
import math
import numpy as np
from bodies import equatorial_to_ecliptic, ecliptic_to_world, read_constants

ra, dec = math.radians(r["pole_ra"]), math.radians(r["pole_dec"])
pole_eq = np.array([math.cos(dec) * math.cos(ra), math.cos(dec) * math.sin(ra), math.sin(dec)])
axis = ecliptic_to_world(equatorial_to_ecliptic(read_constants()["obliquity_j2000"]) @ pole_eq)
```

Spin about this axis at 360° per `rotation_h` hours; a negative period spins the other way. When there is no pole and only `obliquity`, tilt the axis by that angle from world +Y. When there is neither, do not tilt.

This recipe gives Earth 23.44° and the Sun 7.25° from world +Y, the same as NASA's values. Its angle for other planets differs from NASA's "obliquity to orbit", because that is measured from the planet's own orbit and not from the ecliptic. Mercury, for example, comes out at 7.04° here against 0.03° in NASA's table. For Venus and Uranus, the IAU north pole lies on the ecliptic-north side, and their negative rotation periods make them spin backwards.

## For the group

- **Start date:** 2025-01-01 00:00:00 TDB, as Member 2's checks already use. `data/check_tables.py` confirms that his `checks/check_data.json` and `data/states.csv` agree.
- **Member 3:** the field names are exactly the ones you asked for. G and the AU can stay in `sandbox.py` with their sources. `data/constants.csv` holds only what `bodies.py` needs (the J2000 obliquity, J2000's Julian date, the day length and the start date).
- **ZZ:** `data/constants.csv` has `day_s = 86400`, the same value Member 2 asked about, and `data/SOURCES.md` uses the JPL satellite discovery page to list moons with no orbit. ZZ approved both on 6 December 2026.
- **Speed:** with all 474 bodies, Member 2's physics took 1.7 ms per frame at 1 day/s and 6.1 ms at 100 days/s on the test machine. With Member 3's sandbox on top it took about 3 ms per frame at the default speed (`data/CHECKS.md`).
- **Tested together:** `python data/check_tables.py` also runs the full catalogue through Member 3's sandbox without a window when `sandbox.py` is present. It builds the sandbox from `load_bodies()` and `START_EPOCH`, opens the info panel for all 475 bodies, multiplies Jupiter's mass by 10, deletes Saturn and reverses time. Member 3's tests also pass against the real physics (`python -m checks.check_with_sandbox`).
