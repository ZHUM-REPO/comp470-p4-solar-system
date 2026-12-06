# Physics checks (Member 2: Yazan)

Run 2026-12-06 04:15 UTC with `python -m checks.run_all` on Python 3.13.18, numpy 2.5.3. Inputs: `checks/check_data.json` (every value with its source and read date).

| Check | Result | Time |
|---|---|---|
| Kepler solver | pass | 1 s |
| Orbital periods | pass | 18 s |
| Energy and time reversal | pass | 26 s |
| Rails | pass | 0 s |
| Interface | pass | 0 s |
| Member 3's sandbox tests | pass | 0 s |
| Speed | info / skipped | 1 s |

### Kepler solver

Positions on 2025-01-01 00:00:00 TDB from JPL's approximate elements, solved with `kepler.py`, against JPL Horizons (heliocentric). JPL gives a nominal error for these elements in longitude, latitude and distance; the nominal column combines the three at the body's distance.

| Body | Distance (au) | Error (km) | JPL nominal error (km) | Error / nominal |
|---|---|---|---|---|
| Mercury | 0.4203 | 703 | 4,691 | 0.15 |
| Venus | 0.7225 | 11,239 | 11,230 | 1.00 |
| EM Bary | 0.9833 | 3,068 | 16,492 | 0.19 |
| Mars | 1.6126 | 18,632 | 53,095 | 0.35 |
| Jupiter | 5.0826 | 610,051 | 1,592,324 | 0.38 |
| Saturn | 9.6304 | 2,028,168 | 4,454,586 | 0.46 |
| Uranus | 19.5533 | 1,260,186 | 1,226,208 | 1.03 |
| Neptune | 29.8943 | 985,597 | 295,768 | 3.33 |

The errors are of the size JPL states for the approximate elements; a solver bug would give errors near the orbit's size (10⁷ to 10⁹ km). The check fails if any ratio exceeds 5. Uranus and Neptune sit above their nominal error because the fitted ellipses follow the planets' motion around the solar-system barycentre: measured from the barycentre their errors drop to about 0.2 and 0.5 of nominal.

Self-test of `kepler.py`: 500 random ellipses (eccentricity up to 0.99999), elements → state → elements, and two-body propagation over up to ±10⁹ s against the analytic mean-anomaly solution: worst error 1.4e-09 of the semi-major axis. 500 random hyperbolas propagated forward and back: worst return error 2.1e-08 of the distance (pass).

### Orbital periods

Full N-body runs (rails off, leapfrog) of the Sun, the 8 planets and the Moon from JPL Horizons states on 2025-01-01 00:00:00 TDB. The simulated period is the time to complete 360° of ecliptic longitude around the parent (the Sun, or the Earth for the Moon) in a fixed J2000 frame, averaged over as many revolutions as fit in 365.25 days (at least one); it is never typed in, so it is a sidereal period. Pass: within 0.2% of the reference sidereal period.

| Body | Step | Revolutions | Simulated (days) | Reference (days) | Difference | NASA fact sheet (days) | Pass |
|---|---|---|---|---|---|---|---|
| Mercury | 1 h | 4 | 87.969 | 87.969 (JPL sidereal) | +0.000% | 88.0 | yes |
| Venus | 1 h | 1 | 224.705 | 224.701 (JPL sidereal) | +0.002% | 224.7 | yes |
| Earth | 1 h | 1 | 365.256 | 365.256 (JPL sidereal) | -0.000% | 365.2 | yes |
| Moon | 1 h | 13 | 27.322 | 27.322 (NASA sidereal) | -0.000% | 27.3217 | yes |
| Mars | 1 h | 1 | 686.962 | 686.980 (JPL sidereal) | -0.003% | 687.0 | yes |
| Jupiter | 6 h | 1 | 4,333.767 | 4,332.820 (JPL sidereal) | +0.022% | 4,331.0 | yes |
| Saturn | 6 h | 1 | 10,745.129 | 10,755.699 (JPL sidereal) | -0.098% | 10,747.0 | yes |
| Uranus | 6 h | 1 | 30,680.571 | 30,687.153 (JPL sidereal) | -0.021% | 30,589.0 | yes |
| Neptune | 6 h | 1 | 60,180.395 | 60,190.030 (JPL sidereal) | -0.016% | 59,800.0 | yes |

References: JPL Planetary Physical Parameters sidereal orbital periods (years × 365.25 days) for the planets, and NASA's Moon fact sheet for the Moon. NASA's planetary fact sheet is shown for comparison but is not the reference for the planets: its notes define their 'Orbital Period' as the tropical period (equinox to equinox), which is shorter than the sidereal period because the equinox precesses. This matters most for the slow outer planets (Neptune: 59,800 tropical vs about 60,190 sidereal days). A single revolution differs slightly from the long-term mean because the planets perturb each other.

Bodies whose measurement fits in 800 days run at the program's default sub-step (1 h); the outer planets need a 165-year run and use 6 h steps to keep it short. Step size matters for fast orbits: at 6 h steps (about 109 steps per orbit) the Moon's simulated period comes out about 0.1% long, against 0.00% at 1 h. That is the accuracy cost of the rails threshold of 100 steps per orbit.

### Energy and time reversal

Total energy of the Sun, 8 planets and the Moon over 10 years, full N-body with rails off and 1 h steps (87,660 steps): largest relative drift |E/E₀ − 1| = 4.39e-09, 7.82e-10 at the end (pass: below 1e-06). Leapfrog is symplectic: the energy error stays bounded instead of building up (the final drift is below the largest).

Time reversal: run forward in frames of the given speed at 60 frames per second, then backward the same number of frames, with rails on as in the program. The table gives the largest distance of any body from its starting position.

| Speed | Run | Frames each way | Bodies on rails | Largest return error (km) | Pass |
|---|---|---|---|---|---|
| 1 day/s | 1 year | 21915 | none | 1.99e-05 (Mercury) | yes |
| 1 year/s | 10 years | 600 | none | 3.42e-04 (Mercury) | yes |
| 10 years/s | 10 years | 60 | Mercury, Moon | 5.99e-02 (Mercury) | yes |

Pass: every body back within 1 km. Leapfrog and the two-body ellipse are both time-reversible, so at a constant speed the only error left is floating-point rounding.

#### Reversal after a speed change

A body goes on rails below 100 sub-steps per orbit and comes back only once it would get at least 120 (300 and 360 for a body without mass). In between it keeps the mode it already has, which stops it flickering, but it also means the mode depends on what happened before. Test: the Moon at 110 sub-steps per orbit for 2 orbits, then 10 frames at 50 (on rails), then the same frames in reverse order and backwards in time.

| Run | Slow stretch forward | Slow stretch backward | Moon's return error (km) |
|---|---|---|---|
| Constant speed | N-body | N-body | 8.77e-08 |
| Speed raised, then lowered | N-body | rails | 34,369 |

With the speed raised in between, the Moon is still on rails when the slow stretch is run backwards, so it follows the two-body ellipse instead of the N-body path it took forwards, and it does not come back to its start. This is information, not pass/fail: it is the cost of the margin that stops flicker.

The same effect in the full catalogue from `bodies.py` (475 bodies): 30 days at 1 day/s, 10 years at 1 year/s, then all of it backwards. The median body comes back within 0.35 km; the worst is Io, 51,146 km off. Bodies inside the margin at 1 day/s and 60 frames per second (sub-steps per orbit at the start): Io (106), Tethys (114). After the fast stretch they stay on rails for the slow stretch backwards.

### Rails

A body goes on rails when its orbit would get fewer than 100 sub-steps per revolution, and comes back only once it would get at least 120 (300 and 360 for a body without mass), so a speed near the limit cannot make it flicker. The switch uses the body's own state at that moment, so the orbit continues from where it is. Test: Sun, Earth and Moon from JPL Horizons; 30 frames at 1 day/s, 3 at 10 years/s, then 30 at 1 day/s, at 60 frames per second.

| Check | Setup | Result | Pass |
|---|---|---|---|
| No jump | Moon switches on and off rails: on at frame 30, off at frame 33 | every N-body frame moves the Moon within 0.001% of the two-body distance (limit 1%) | yes |
| No flicker | sub-step alternating ±2% around the switch-on point, 200 frames | 1 switch with the margin; a single threshold would switch 199 times | yes |
| Rails accuracy | 3 frames at 10 years/s (183 days) on rails | largest distance from a full N-body run 120,474 km (30.0% of the Earth-Moon distance) | info |

Rails accuracy is information, not a pass/fail check: on rails the Moon follows a fixed two-body ellipse and ignores the Sun's pull, which shifts its true orbit noticeably over months. That is the trade-off the rails make to keep fast time speeds usable.

### Interface

The physics interface used by ZZ and Member 3, checked call by call on the Sun, Earth, Moon, Mars and Jupiter.

| Call | Behaviour | Pass |
|---|---|---|
| local_positions / local_velocities | (n, 3) float64 arrays, km and km/s, relative to the parent | yes |
| on_rails | list of Python bools, one per body | yes |
| pulls_on | (j, km/s² vector) for every massive j ≠ i; matches GM·d/‖d‖³ | yes |
| set_gm | GM in km³/s²; the pulls follow at once | yes |
| remove_body | later indices shift down by one; children move to the parent and keep world position and velocity | yes |
| add_body | state relative to the parent (named in the record), world axes; returns the new index | yes |
| advance | accepts negative dt (time reversed) | yes |

### Member 3's sandbox tests

Member 3's `tests/test_sandbox.py` run with `physics.Physics` in place of their stand-in `dev/fake_physics.FakePhysics`: 32 of 32 passed.


### Speed

A test system of the Sun, 8 planets and the Moon plus 40 massive and 200 massless test moons on random circular orbits, roughly the size of the full catalogue. Physics time per frame at 60 frames per second, averaged over 30 frames (sub-steps of at most 1 h, at most 32 per frame).

| Speed | Sub-steps per frame | Physics ms per frame | On rails |
|---|---|---|---|
| 1 day/s | 1 | 1.8 | 32 of 250 |
| 30 days/s | 12 | 4.3 | 56 of 250 |
| 1 year/s | 32 | 6.0 | 130 of 250 |
| 10 years/s | 32 | 4.5 | 233 of 250 |

The frame budget at 60 fps is 16.7 ms for everything, drawing included. Measured on the machine that ran the checks; these are information, not pass/fail.
