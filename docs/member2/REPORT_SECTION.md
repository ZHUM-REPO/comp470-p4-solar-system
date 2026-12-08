# Physics: model and checks (Member 2: Yazan) — draft

All numbers below come from `checks/RESULTS.md`, produced by `python -m checks.run_all`. Rerun it before the hand-in and update any number that changes.

## Model

Every body with a published mass pulls on every other body (full N-body gravity, Newton's law with GM in km³/s² as JPL publishes it). Moons and asteroids without a published mass are massless: they feel gravity but do not pull. All quantities are float64, in km and s.

**Integrator.** We step with leapfrog in kick-drift-kick form: half a velocity kick, a full position drift, then a second half kick with the new accelerations (Hairer, Lubich and Wanner, 2003). Leapfrog is symplectic and time-reversible. Its energy error stays bounded instead of growing, and at a constant speed running time backwards retraces the path, which the sandbox's reverse control relies on.

**Relative states.** Each body's position and velocity are stored relative to its parent, as the scene graph stores them. Each step uses the body's acceleration minus its parent's, so the motion is the same as stepping world positions. A moon's distance of a few hundred thousand km from its planet keeps full precision, instead of being added to the planet's distance of up to billions of km from the Sun.

**Sub-steps and rails.** Each frame's time is cut into sub-steps of at most 1 h, and at most 32 per frame. When a body's orbit would get fewer than 100 sub-steps per revolution, it goes on rails: it follows the exact two-body ellipse around its parent (`kepler.py`, universal-variable form of Kepler's equation), starting from its own state at that moment. It comes back to N-body when its orbit would get at least 120 sub-steps; the gap between 100 and 120 stops it flickering at the boundary. A body without mass uses 300 and 360 instead: it pulls nothing, so putting it on rails earlier costs no accuracy elsewhere, and it keeps moons very close to their planet, such as the two moonlets in Saturn's B ring, from drifting in and out with the step size. A moon that has been pulled off its planet is the exception: while the planet is on rails, it follows the two-body orbit around the nearest body up the tree that it is still bound to, usually the Sun (added by ZZ on 8 December 2026).

## Checks

| Check | Result |
|---|---|
| Kepler solver vs JPL Approximate Positions and Horizons (2025-01-01) | Mercury, Earth–Moon barycentre, Mars, Jupiter and Saturn within JPL's nominal error (0.15–0.46 of it); Venus and Uranus at 1.0; Neptune at 3.3, and 0.5 measured from the barycentre. Self-test: 10⁻⁹ of the semi-major axis. |
| Orbital periods, full N-body from Horizons states | Mercury, Venus, Earth, Moon and Mars within 0.003% of the sidereal periods; Jupiter to Neptune within 0.1%. |
| Energy, 10 years, 1 h steps | Largest drift 4.4 × 10⁻⁹, 7.8 × 10⁻¹⁰ at the end |
| Time reversal at a constant speed | Every body back within 0.0005 km (0.43 m) after 10 years, rails included (0.06 km before ZZ's change to `kepler.propagate` on 8 December 2026) |
| Time reversal after a speed change | Median body back within 0.35 km; Io 51,000 km off (see below) |
| Rails | No jump (each frame within 0.001% of the expected two-body motion); 1 switch near the threshold where a single threshold would give 199 |

**Periods.** NASA's Planetary Fact Sheet gives the *tropical* period for the planets (equinox to equinox, by its own notes page). Our simulation runs in a fixed J2000 frame and gives *sidereal* periods. The two differ most for slow planets: Neptune is 59,800 tropical days but about 60,190 sidereal days. We therefore compare the planets with JPL's sidereal periods and the Moon with NASA's sidereal month (27.3217 days). Step size matters for fast orbits: at 6 h steps (109 per orbit) the Moon's period comes out about 0.1% long, against 0.00% at 1 h. This is the accuracy behind the rails threshold of 100 steps per orbit.

**Rails accuracy.** Rails trade accuracy for speed. After 183 simulated days at 10 years/s, the Moon on rails is 120,000 km (30% of its distance) from where full N-body puts it, because a two-body ellipse ignores the Sun's pull. The display remains correct in kind (the Moon still circles the Earth), and full accuracy returns as soon as time slows.

**Reversal after a speed change.** Rewinding brings every body back exactly as long as the speed stays the same. If the speed changes along the way, a fast moon near the rails limit can come back far from its start. At the default 1 day/s, Io, Tethys, Telesto and Calypso get 106 to 114 sub-steps per orbit, inside the margin between 100 and 120 where a body keeps its current mode. After 30 days at 1 day/s and 10 years at 1 year/s, rewinding the whole run brings the median body back within 0.35 km, but Io comes back 51,000 km off: it was in full N-body going forward and stayed on rails coming back. We kept the margin anyway, because without it these moons could switch between rails and N-body whenever the frame time varies slightly at the default speed.

## Reference

Hairer, E., Lubich, C. and Wanner, G. (2003). Geometric numerical integration illustrated by the Störmer–Verlet method. *Acta Numerica* 12, 399–450.
