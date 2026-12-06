# Data checks (Member 4)

Run 2026-12-05 16:42 UTC with `python data/check_tables.py` on Python 3.13.18, numpy 2.5.3. Start date 2025-01-01 00:00:00 TDB.

Overall: pass. Took 1 s.

## What the tables hold

| Kind | Bodies |
|---|---|
| star | 1 |
| planet | 8 |
| moon | 456 |
| asteroid | 9 |
| total | 474 |

58 bodies have a published GM and pull on the others; the rest are massless. 60 have a published size; the rest are drawn as dots. 1 start from JPL's mean elements because Horizons has no state for them: Daphnis.

## Sources and values

1583 values and rows checked: every value has a source and a read date beside it, every colour is #rrggbb, radii are positive with the polar radius at most the equatorial one, and poles are in range.

Result: pass.

## Same numbers as Member 2's checks

Member 2's `checks/check_data.json` (2025-01-01 00:00:00 TDB) was read from Horizons separately. The table compares each body's state relative to its parent and its GM.

| Body | Position difference (km) | Relative | Velocity difference (km/s) | GM (relative difference) |
|---|---|---|---|---|
| Sun | 0.00e+00 | 0.0e+00 | 0.00e+00 | same |
| Mercury | 8.95e-09 | 1.4e-16 | 8.88e-16 | same |
| Venus | 1.49e-08 | 1.4e-16 | 4.44e-16 | same |
| Earth | 8.68e-09 | 5.9e-17 | 8.89e-16 | same |
| Moon | 8.66e-09 | 2.3e-14 | 5.51e-15 | 4902.8 vs 4902.800066 (1.3e-08) |
| Mars | 9.02e-08 | 3.7e-16 | 3.67e-15 | same |
| Jupiter | 1.32e-07 | 1.7e-16 | 1.83e-15 | same |
| Saturn | 0.00e+00 | 0.0e+00 | 1.82e-15 | same |
| Uranus | 1.61e-01 | 5.5e-11 | 2.02e-10 | same |
| Neptune | 1.61e-01 | 3.6e-11 | 2.02e-10 | same |

Result: pass (positions within 1e-09 of the distance, GM within 1e-06).

## Starting states against JPL's moon periods

For each moon, the two-body period from its Horizons starting state (GM of planet + moon) is compared with the period column of JPL's mean-elements table. Agreement shows each state belongs to the right moon and parent and is in km and km/s. Regular moons are those JPL refers to the planet's Laplace plane or equator; irregular moons are those it refers to the ecliptic.

| Group | Moons | Median difference | Largest | Above 5% |
|---|---|---|---|---|
| regular | 61 | 0.20% | 1.4% | 0 |
| irregular | 393 | 1.30% | 115.4% | 26 |

Largest differences among regular moons:

| Moon | From state (days) | JPL (days) | Difference |
|---|---|---|---|
| Aegaeon | 0.8133 | 0.8081 | +0.64% |
| Europa | 3.5530 | 3.5255 | +0.78% |
| Pan | 0.5809 | 0.5751 | +1.02% |
| Adrastea | 0.3024 | 0.2983 | +1.39% |
| Metis | 0.2989 | 0.2948 | +1.41% |

JPL's period belongs to its fitted precessing ellipse, while the two-body period ignores the planet's oblateness, the other moons and the Sun, so the two are not expected to match exactly. The regular moons agree to a fraction of a percent; a wrong moon, parent or unit would show up as tens of percent or more. Distant irregular moons differ more because the Sun changes their orbits strongly, so a two-body period taken at one instant differs from JPL's long-term mean.

Every body is bound to its parent (negative two-body energy).

## Mean elements turned into states

`bodies.py` turns JPL mean elements into a state for any moon Horizons lacks: it moves the mean anomaly to the start date with the tabulated period and the node with its precession period (regressing for prograde orbits, advancing for retrograde ones), then rotates Laplace-plane and equatorial elements into the ecliptic. To test that code where the answer is known, it is run for every moon that also has a Horizons state, comparing the orbit planes (angle between the orbit normals) and the positions (angle seen from the planet).

| Frame | Moons | Plane, median (deg) | Plane, worst (deg) | Position, median (deg) |
|---|---|---|---|---|
| Laplace | 47 | 0.06 | 3.95 (Phoebe) | 32.5 |
| ecliptic | 393 | 2.70 | 34.29 (S/2023 S38) | 18.6 |
| equatorial | 14 | 0.11 | 6.35 (Triton) | 75.4 |

A wrong rotation would tilt whole families of orbit planes by tens of degrees; the Laplace-plane and equatorial planes agree to about 0.1 degree, so the rotations are right. The irregular moons' planes agree less well because the mean elements are fitted over centuries and the Sun keeps changing these orbits. Positions along the orbit differ much more after 25 years, as JPL warns (mean elements are not meant for ephemerides). That is why they are used only where Horizons has nothing, and why such moons are marked approximate.

## The full catalogue in Member 2's physics

`Physics(records, states)` built from `load_bodies()`, then 30 frames of 1/60 s timed at each speed.

| Speed | Physics ms per frame | Bodies on rails | Positions finite |
|---|---|---|---|
| 1 day/s | 1.6 | 43 | yes |
| 100 days/s | 6.1 | 54 | yes |

## The full catalogue in Member 3's sandbox

`Sandbox(Physics(records, states), records, START_EPOCH)` with the real data, without a window.

| Step | Result |  |
|---|---|---|
| Sandbox built from `load_bodies()` and `START_EPOCH` | 474 bodies, date shown 2025-01-01 00:00 TDB | pass |
| Info panel for every body | 474 of 474 without error | pass |
| 30 frames at the default speed | 2.8 ms per frame (physics, trails, panel data) | pass |
| Jupiter's mass ×10 | accepted | pass |
| Add the F1 star and the F2 planet | added | pass |
| Delete Saturn | 292 moons moved to the Sun | pass |
| Reverse time, then compare body order | same order in sandbox and physics | pass |
| Positions finite after all of this | yes | pass |
