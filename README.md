# Solar System Explorer (COMP 470, P4)

A Universe Sandbox-style gravity simulator of the real solar system at true scale: the Sun, the 8 planets, every moon JPL lists with an orbit and 9 asteroids, all moved by N-body gravity, with time that can run faster, stop or go backwards. It also covers the course core: a scene graph that inherits translation only, the Sun as an emissive sphere and point light, a gamma-correct vs naive lighting toggle, and a depth-precision demo.

Group: Abdulaziz Al-Humaid, Yazan Alhaj Hassan, Mohammed Naser AlMarzouk, Loai Qusay Albalawi.

## Run it

Python 3.10 or newer. From the repository root:

```bash
pip install -r requirements.txt
python main.py
```

The program logs what it does with Python's `logging` module. If it crashes, the traceback is written to the log file.

## Controls

| Key / mouse | What it does |
|---|---|
| Left drag | Orbit the camera |
| Scroll | Zoom |
| Left click | Select the nearest body (dot) on screen; a drag of more than 4 pixels does not count as a click |
| Tab / Shift+Tab | Select the next / previous body |
| Backspace | Select the parent of the selected body (moon → planet → Sun) |
| Home | Select the Sun |
| Space | Pause / resume time |
| `.` or `+` | Time faster (1 s, 1 min, 10 min, 1 h, 6 h, 1 day, 1 week, 30 days, 1 year, 10 years per real second) |
| `,` or `-` | Time slower |
| R | Reverse time (the simulation runs backwards and retraces its path) |
| M / Shift+M | Multiply / divide the selected body's mass by 10 |
| Delete or X | Delete the selected body (its moons move to its parent) |
| F1 | Add a Sun-mass star that passes through the solar system |
| F2 | Add a Jupiter-mass planet on a circular orbit at 3 AU |
| T | Orbit trails: off / selected system / all bodies |
| A | Gravity arrows on / off |
| I | Info panel on / off |
| H | Show / hide the controls list on screen |
| G | Gamma-correct vs naive lighting |
| Z | Depth-precision demo (Earth's inner shell) |
| `[` / `]` | Halve / double the near plane |
| Esc | Quit |

The sandbox keys come from Member 3's `docs/member3/CONTROLS.md`, and G, Z, `[`, `]` and the mouse from ZZ. ZZ: check the last four rows once the core is final.

On screen: the info panel (top left) shows the selected body's name, parent, mass, GM, size, rotation period, speed and distance relative to its parent, "N-body" or "on rails", and every massive body's pull on it in newtons (m/s² for a massless body). The status bar (bottom left) shows the simulated date (TDB), speed and direction, how many bodies are on rails, and the trail and arrow settings. Gravity arrows have log-scale lengths, and labels name the selected body's system.

## What is in it

| Part | Owner | Files |
|---|---|---|
| Engine, rendering, course core | ZZ | `main.py`, `scene.py`, `render.py` |
| Physics: N-body leapfrog, rails, checks | Member 2 | `kepler.py`, `physics.py`, `checks/` |
| Sandbox controls and display | Member 3 | `sandbox.py`, `trails.py`, `hud.py` |
| Data, evidence, hand-in | Member 4 | `data/`, `bodies.py`, `evidence/` |
| Supplied course code, never changed | | `common.py` |

Shared conventions: km, s and GM in km³/s²; float64 in the physics; heliocentric ecliptic J2000 axes with world (x, y, z) = ecliptic (x, z, −y); time in seconds from the start date **2025-01-01 00:00:00 TDB**.

## Data and sources

Every number the program starts from is in `data/`, with its source and the date it was read beside it. `data/SOURCES.md` lists the sources and explains the choices and gaps:

- 474 bodies: the Sun, 8 planets, 456 moons (455 of the planets plus Dimorphos) and 9 asteroids;
- 58 of them have a published mass, and 60 have a measured size;
- starting states from JPL Horizons for every body except Daphnis, whose Horizons ephemeris ends in 2018 and which starts from JPL's mean elements.

Sources: NASA NSSDCA planetary, Sun and Moon fact sheets; JPL Horizons; JPL Planetary Satellite Mean Elements and Physical Parameters; JPL Small-Body Database; JPL Approximate Positions of the Planets; IAU 2012 Resolution B2 (the AU); NIST (G); Hairer, Lubich and Wanner (2003) for the leapfrog method; COMP 470 lectures L03, L04 and L05; Marschner and Shirley, *Fundamentals of Computer Graphics*, 5th ed.

## Checks

```bash
python -m checks.run_all       # physics: periods, energy, time reversal, rails (Member 2), about a minute
python data/check_tables.py    # data: sources, ranges, states, mean elements, full catalogue in the physics (Member 4), about a second
python evidence/depth_bits.py  # depth-buffer size on this machine (Member 4)
```

The results are in `checks/RESULTS.md`, `data/CHECKS.md` and `evidence/EVIDENCE.md`.
