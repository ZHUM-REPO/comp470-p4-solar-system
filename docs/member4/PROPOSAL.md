# COMP 470 Project Proposal — P4: Solar System Explorer

Members: Abdulaziz Al-Humaid (231120332), Yazan Alhaj Hassan (231120205), Mohammed Naser AlMarzouk (231120301), Loai Qusay Albalawi (231120297)

*Revised proposal, approved by ZZ on 6 December 2026: scope, split, main risk and fallback, matching the work split of 3 December 2026. A PDF copy is `docs/member4/PROPOSAL.pdf`.*

## 1. Overview

A Universe Sandbox-style gravity simulator of the real solar system at true scale, built with the lab stack (Python 3.10+, glfw, moderngl, PyOpenGL, numpy, Pillow) and common.py, which we never change. Every body is moved by gravity, and time can run faster, stop or go backwards. The course core (L03, L04, L05) is built first; the extras are added only once it works.

## 2. Committed scope (core)

**Hierarchy and orbits:** Sun → planets → moons as a scene graph that inherits translation only, so a planet's spin, tilt and flattening never skew its moons. Orbits come from the simulation.

**Sun and light:** the Sun is an emissive (unlit) sphere with a point light at its centre. The planets and moons use our own per-fragment Lambert (diffuse) shader with NASA surface maps, and the sunlight falls off with the inverse square of the distance, giving a correct day and night side.

**Gamma toggle (G):** naive lighting on sRGB values vs gamma-correct lighting: decode to linear, shade, then encode with about pow(1/2.2).

**Depth-precision demo (Z):** a hidden sphere the size of Earth's core (3,485 km, NASA Earth fact sheet), 2,893 km below the surface, z-fights with it when the near plane is small. Keys [ and ] halve and double the near plane, and the title shows near, d and the depth step d²/(near·2²⁴) every frame.

**Camera:** an orbit camera that centres on the selected body, with zoom limits from its radius.

## 3. Extras (after the core is merged)

**Bodies:** the Sun, the 8 planets, every moon JPL lists with an orbit (455, plus Dimorphos), the Saturn moonlet S/2009 S1 and 9 asteroids, 475 bodies in all, at true size and distance. Sizes, masses, rotation, poles and the 2025-01-01 TDB starting states come only from NASA and JPL, with the source stored beside every value.

**Simulation and sandbox:** N-body leapfrog, massless small bodies and automatic rails for fast orbits. Pause, faster, slower and reverse; select, change mass ×10 or ÷10, delete bodies; gravity arrows with values in newtons, orbit trails and an info panel.

**Look:** NASA surface maps for the 8 planets and 20 moons, NASA shape models of Bennu, Ceres, Itokawa and Vesta, ellipsoids with JPL's measured axes for Pallas, Psyche, Ryugu and Didymos, and the four ring systems from NASA's ring fact sheets, with the ring shadows.

## 4. Work split

| Member | Owns |
|---|---|
| ZZ | Engine, rendering and the course core; merges everyone's work (main.py, scene.py, render.py, shading.py, assets.py, textures/, shapes/) |
| Member 2 | Physics: N-body leapfrog, rails, validation (kepler.py, physics.py, checks/) |
| Member 3 | Sandbox controls and display: time, selection, mass, delete, arrows, trails, info panel |
| Member 4 | Data tables and loader (data/, bodies.py), depth and gamma evidence, proposal, report, README, recording |

## 5. Main risk and fallback

**Risk: speed.** Neptune's Naiad and Jupiter's Metis orbit in about 7 hours, so stepping every moon accurately in Python reached only about 2 simulated days per real second in a first test. **Plan:** bodies without a published mass are massless (they feel gravity but do not pull), and a body goes on rails, following its exact two-body ellipse, when its orbit gets fewer than about 100 steps (300 for a massless body). Checked on 5 December 2026 with the full data: 1.7 ms of physics per frame at 1 day/s and 6.1 ms at 100 days/s. **Fallback:** moons and asteroids always ride rails, while the Sun, the planets and the Moon stay N-body. The core is unaffected.

## 6. Testing

Physics checks against NASA and JPL (sidereal periods, energy drift, time reversal, no jump at the rails switch); data checks (a source and read date for every value, states matching an independent Horizons read); the depth demo measured at two near values in predict → run → explain order on a machine with a confirmed 24-bit depth buffer; a gamma on/off comparison; a final one-command run from a clean copy, with `python run_report.py` running every check and the program and writing the results to one file.
