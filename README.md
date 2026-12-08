# Solar System Explorer (COMP 470, P4)

A Universe Sandbox-style gravity simulator of the real solar system at true scale: the Sun, the 8 planets, every moon JPL lists with an orbit, the Saturn moonlet S/2009 S1 and 9 asteroids, 475 bodies moved by N-body gravity, with time that can run faster or slower, stop, or start again from the beginning. It covers the course core: a scene graph that inherits translation only, the Sun as an emissive sphere and point light, a gamma-correct vs naive lighting toggle, and a depth-precision demo whose depth step d²/(near·2²⁴) is shown in the title.

Group: Abdulaziz Al-Humaid, Yazan Alhaj Hassan, Mohammed Naser AlMarzouk, Loai Qusay Albalawi.

## Run it

Python 3.10 to 3.15 and a graphics card with OpenGL 3.3. From the repository root, in a fresh virtual environment so that old package versions cannot get in the way:

```bash
python -m venv .venv
```

Then activate it: `.venv\Scripts\activate` on Windows, `source .venv/bin/activate` on macOS and Linux. After that:

```bash
pip install -r requirements.txt
python main.py
```

If `python` is not found, use `python3` on macOS and Linux, or `py` on Windows.

Options: `python main.py --fps 0` removes the 360 fps cap, `--fps 144` sets another one, and `--vsync` starts with vsync on (the Vsync button under Scenarios switches it too).

`requirements.txt` asks for the package versions the project was tested with, plus limits that keep pip from having to compile anything (PyPI file lists, read 2026-12-06):

- **moderngl 5.13 or newer everywhere except Intel Macs:** moderngl 5.12 looks for `libGL.so`, which many Linux systems only have with their OpenGL developer package, and then cannot start.
- **Intel Macs:** moderngl 5.13 has no Intel Mac build, so on an Intel Mac pip takes moderngl 5.12, which has builds for Python 3.10 to 3.13 (not tested on an Intel Mac). With Python 3.14 or 3.15 on an Intel Mac, pip compiles moderngl itself, which needs Apple's command line tools (`xcode-select --install`).
- **Python 3.15:** glcontext 3.2.0, the library moderngl uses to open its OpenGL context, has no build for Python 3.15 yet, so on 3.15 pip takes glcontext 3.1.0, which has one. Without this limit, pip would try to compile glcontext, which on Windows needs Microsoft C++ Build Tools.

Python 3.10 reached its end of life in October 2026. The project still runs on it, but Python 3.12 to 3.14 is a better choice.

The program opens on the Sun, about 80 AU away, on **1 January 2025, 00:00 TDB**, with time running at 1 day per second and the planets' orbit rings showing. Use the time bar at the top to speed it up, and press **H** for the list of controls. Everything the program does is written to `solar_system.log` (see [Logs](#logs)).

To run every check and the program in one go and get one file that says what passed:

```bash
python run_report.py
```

It writes `RUN_REPORT.md` (see [Checks and the run report](#checks-and-the-run-report)).

## Controls

The same list is on screen when you press H.

| Key / mouse | What it does |
|---|---|
| Left click | Select the nearest body on screen (only bodies that are drawn, as a sphere or an icon); a drag of more than 4 pixels does not count as a click |
| Left drag | Turn the camera around the selected body |
| Scroll | Zoom in / out, ×2 per wheel click, eased so each click is mostly done within a fifth of a second (no closer than 1.2 radii, or 1.6 for a black hole, just outside its photon sphere) |
| Time bar (top) | Click: slower, pause / play, faster, restart; it shows the date and the speed, e.g. "2 days/s (×172,800)" |
| Body panel (right) | Click: mass ×10, mass ×0.1, delete; it shows the selected body's numbers, and for the Sun and the planets NASA's facts about them. Greyed buttons do not apply to this body, and hovering any button says why |
| Tab / Shift+Tab | Select the next / previous body |
| Backspace | Select the parent of the selected body (moon → planet → Sun) |
| Home | Select the Sun |
| Space | Pause / resume time |
| `.` or `+` | Time faster, in steps of 1, 2, 5, 10, 30 s/s, then 1, 2, 5, 10, 30 min/s, 1, 2, 5, 10 h/s, 1, 2, 5 days/s, 1, 2 weeks/s, 1, 2, 5 months/s (a month is 1/12 of a 365.25-day year) and 1, 2, 5, 10 years/s |
| `,` or `-` | Time slower |
| R | Restart from 1 January 2025, 00:00 TDB: every body, mass and deletion, the date and speed, the trails, the selection, the view and the view settings go back to how the program starts. Press R (or click Restart) twice within 3 s; the first press only asks, and the status bar says so |
| M / Shift+M | Multiply / divide the selected body's mass by 10 |
| Delete or X | Delete the selected body (its moons move to its parent) |
| T | Orbit trails: off / selected system / all bodies |
| A | Gravity arrows on / off (they show once you zoom in on the selected body) |
| I | Body panel on / off |
| H | Show / hide the controls list |
| F | The Sun's live surface (boiling granulation, darker edge, moving corona and loops at the edge), sunspots, flares and CMEs on / off |
| Scenarios (top left) | Opens a menu of what-ifs. Each one takes effect at once, and the status bar says what follows. **Original solar system** puts everything back as at the start. **The Sun becomes a black hole** of the same mass, 5.9 km across: the planets keep their orbits, but nothing shines. The view moves to 35 km from it, 12 times its event horizon's radius, where its drawings and the formula box show (see What is on screen); zoom out to see the rest. The other items leave the view where it is. **Jupiter becomes a second Sun**, with the Sun's mass, size and light; its moons are swallowed at once. **The Sun vanishes**: its gravity and light are gone, and the planets fly off. **Twice the Sun's mass** shrinks every orbit into an ellipse. **A star flies through** and **A second Jupiter at 3 AU** are Member 3's presets: a star as heavy as the Sun that starts 150 AU out at 25 km/s, and a planet as heavy as Jupiter on a circular orbit. A greyed item does not apply now, and hovering it says why. |
| Vsync (under Scenarios) | Switches vsync on or off: off by default, so the frame rate can go up to 360 fps; on, it follows your screen's refresh rate. The button sits just below Scenarios and is covered while the Scenarios menu is open. |
| Next formula (box under Vsync), B / Shift+B | While a black hole is selected, a box under the Vsync button shows one black hole formula at a time, each with its own drawing around the black hole. **Next formula** (or B) goes to the next one and the arrow button on its left (or Shift+B) to the one before: all nine together, then 1 event horizon, 2 photon sphere, 3 shadow and photon ring, 4 time slowing, 5 redshift and blueshift, 6 innermost stable orbit, 7 tidal stretch, 8 Hawking temperature, 9 light bending, and round to all nine again. With another body selected, B still changes the formula and the status bar names it. The box is covered while the Scenarios menu or the controls list is open. |
| G | Lighting: gamma-correct / naive |
| L | Sunlight: inverse-square fall-off / flat |
| O | Ring optical depth shown ×1 / ×100 / ×10,000 (makes the faint rings visible) |
| P | Orbit rings and a black hole's drawings on / off |
| S | Small moons (the 415 with no measured size): hidden / shown |
| Z | Depth-precision demo on / off (selects Earth) |
| `[` / `]` | Demo near plane: halve / double |
| Esc | Quit |

## What is on screen

- **Bodies:** a body with a measured size is drawn as a sphere (or its shape model) while its radius on screen is at least half its icon's width. Smaller ones, and bodies with no measured size, are round icons in the body's colour with a light rim (yellow for the selected body): 14 pixels across for the Sun, 11 for planets, 8 for asteroids and 7 for moons, scaled up on screens set to a larger text size, so they stay visible however far you zoom out. The Sun, the planets and the asteroids always have icons; moons get one in the selected body's system (its moons, or its planet and the planet's other moons). The 415 moons with no measured size are tiny and mostly far from their planet, so they are hidden unless one is selected (Tab) or S is pressed; they are still simulated. Icons behind a nearer sphere are not drawn.
- **Orbit rings:** for every planet and asteroid, and for each moon that has an icon, the orbit the body is on now around its parent, worked out from its position, velocity and the two GMs (the two-body ellipse, the same as the "rails"). The ring starts at the body and fades over one revolution, so the bright part shows where it is heading; the selected body's ring is brightest. A body on an escape path gets an open curve out to six times its present distance. P turns the rings off.
- **Time bar (top):** slower, pause / play and faster buttons, the simulated date and time (TDB), the speed with its multiplier (amber when paused), and the Restart button (amber while it waits for the second click).
- **Body panel (right):** the selected body's name, parent, mass, GM, size, rotation period, speed and distance relative to its parent, "N-body" or "on rails", and the pull of every massive body on it in newtons (m/s² for a massless body), with buttons for mass ×10, mass ×0.1 and delete. For the Sun and each planet, a block headed "the real Sun (NASA Sun Fact Sheet)", "the real Mars (NASA Mars Fact Sheet)" and so on comes before the pulls. The Sun's gives its type (G2 V), surface and core temperatures, the temperature range and thickness of the photosphere and chromosphere, its mass and volume in Earths, surface gravity, escape speed, mean density, power, the mass it turns into energy each second, the gas at its surface, the 11.4-year sunspot cycle and its magnetic field. A planet's gives its mass and volume in Earths (Earth's own in kg and km³), gravity (at the 1 bar level for the giant planets), escape speed, mean density, the length of its day and its spin (negative for Venus and Uranus, which turn backwards), its year, its nearest and farthest distance from the Sun, axial tilt, temperatures, surface pressure, main gases, winds, moons and rings, and magnetic field where its sheet gives one. These are NASA's values for the real bodies, so they stay the same when you change a mass here. The moon counts are the fact sheets' (95 for Jupiter, 274 for Saturn, 28 for Uranus), lower than the 115, 293 and 29 moons that JPL lists with orbits, which the simulation has. When the window is too short for the whole panel, the last line says how many lines are left out; in a narrow window the panel stops above the status bar instead of covering it.
- **Status bar (bottom left):** how many bodies are on rails, the trail and arrow settings, and short messages.
- **Frame rate (bottom right):** frames per second, averaged over half a second.
- **Swallowed bodies:** a body that falls inside a star, a black hole, or the planet it orbits (if it is not heavier than that body) disappears into it: its mass is added to that body, and the status bar names it. A moon whose orbit now dips inside its planet counts as soon as it reaches the surface or passes its closest point, even when time runs so fast that it would skip past the planet between two frames. Multiplying Jupiter's mass by 10, for example, makes its seven innermost moons, out to Ganymede, fall in within hours of simulated time; Callisto stays.
- **A black hole:** while it is selected (the scenario selects it), a box under the Vsync button steps through its nine formulas: **Next formula** or B goes on, Shift+B goes back. Each step shows one formula by itself, with its value, a short note, its source and its own drawing, and the body panel lists only that formula's numbers:
  1. **Event horizon**, R = 2GM/c²: the black sphere at exactly that size, outlined in grey, with its radius marked.
  2. **Photon sphere**, 1.5 R: a blue wire sphere, with arrows on it, where light can circle the black hole.
  3. **Shadow and photon ring**: the black disc grows to the shadow, which is 2.598 R seen from far away, with a white ring at its edge and the horizon's outline inside it. No light from far away reaches you from within the angle δ = arcsin(3√3 R √(1 − R/D) / (2D)) of the centre, for a horizon radius R seen from a distance D; from 12 R that is 23.9° across.
  4. **Time slows near the black hole**: rings where a clock held still runs at 0.5, 0.7, 0.8 and 0.9 of the far-away rate, and in the box a far-away clock beside the camera's own clock, which falls behind while you stay near.
  5. **Redshift and blueshift**: a red wave that leaves the black hole and stretches as it climbs, and a blue wave that arrives and is squeezed as it falls, each marked with the factor √(1 − R/r).
  6. **Innermost stable orbit**, 3 R: an orange ring, with the region inside it shaded, where no orbit is stable.
  7. **Tidal stretch**, a = 2GMd/r³: double arrows on the same 2 m body at 2, 2.5, 3, 3.5 and 4 R, drawn to scale with each other, each with its value.
  8. **Hawking temperature**: wavy rays around the black hole (a diagram) and, in the box, a scale of temperatures that sets it beside Earth's average temperature and the Sun's surface.
  9. **Light bending**: the background stars bent around the black hole, with the green Einstein ring. The star map seen at an angle θ from it is read from the angle θ − θE²/θ, with θE = √(2R/D), which gives the ring and the sky upside down inside it, as in NASA's black hole visualisations. Only the background is bent, not the bodies.

  The box opens on **all nine together**: the shadow at its true size, the bent sky, and four rings on top (blue photon sphere, orange innermost stable orbit, white photon ring at the shadow's edge, green Einstein ring), with every number in the body panel. In the one-formula steps the sky is bent only in step 9 and the black disc is the shadow only in step 3, so each picture shows what that one formula adds. The numbers that depend on where you are (the shadow's and the Einstein ring's width, the clock rate and how far the camera's clock has fallen behind since you arrived, the redshift, the stretch) are for the camera's own place, held still there. P hides the drawings with the orbit rings.
- **The Sun:** its surface boils with granulation cells and supergranules, its edge is darker and redder, and a corona with moving streamers and loops that rise and fade at the edge surrounds it (display effects that keep going at any speed and when paused). Sunspot groups come and go as simulated time runs: how many follows the real monthly sunspot number, and where and how big they are follows NASA's account of the sunspot cycle (see Data and sources). When simulated time passes one of eight real X-class flares of 2025–26, the Sun flashes at the flare's source region and the status bar names it (each event's message stays at least 2 s; at very fast speeds only the newest three wait their turn, and every event is in `solar_system.log`); the fast CMEs behind the November 2025 and January 2026 storms leave the Sun as glowing clouds and reach Earth when NASA's DONKI says they did, and the status bar reports the storm levels at Earth. The Sun's block in the body panel ends with NOAA's sunspot number for the simulated month, e.g. "Jan 2025: sunspot no. 137.0 (NOAA, observed)" (NOAA's forecast from December 2026). F turns all of this off.
- **Background:** NASA's star map of the whole sky (see below), turned into the program's ecliptic frame, so the Milky Way and the constellations sit where they are in the real sky.
- **Arrows and labels:** one arrow per massive body pulling on the selected body, with log-scale lengths. The arrows show only once you zoom in, when the selected body is at least 16 pixels in radius on screen, and fade in up to 40 pixels. They stay small, at most 12% of the window's height, thin and half transparent, so they never cover the rest of the solar system; the status bar says "zoom in to see them" while they wait. Labels name the selected body's system and the Sun, every planet and every asteroid, but only bodies that are drawn; a label that would overlap one already placed is left out, the selected body's first. Every label has the same soft white colour and is partly see-through (60% opaque, on a faint dark box); the selected body's label is marked ▸ and is 90% opaque.
- **Window title:** date, speed, selected body, on-rails count, lighting mode, and the near plane with the depth step d²/(near·2²⁴) at the camera's distance d from the selected body's surface. With the depth demo on, the demo readout comes first.

## How the course core is built

| Core item | Where | How |
|---|---|---|
| Hierarchy and orbits | `scene.py`, `physics.py` | Every body stores its position relative to its parent; world = parent's world + local, so only translation is inherited and a planet's spin, tilt and flattening never reach its moons. The physics moves the bodies; `main.py` copies its positions into the scene every frame. |
| Sun and point light | `render.py`, `shading.py` | The Sun is drawn unlit (emissive) with the map from NASA's Sun 3D model and a soft glow around it. One white point light sits at its centre; every other body uses our own per-fragment Lambert shader (`shading.py`, class `Textured`) with NASA surface maps, and the light falls off with the inverse square of the distance. An exposure set from the selected body's distance to the Sun shows that body as bright as its map or albedo, so nearer bodies look brighter and farther ones darker; key L switches the fall-off off. |
| Gamma toggle (G) | `shading.py` | Gamma-correct: decode each sRGB texel or colour with pow(c, 2.2), light in linear light, encode once with pow(c, 1/2.2). Naive: light the sRGB numbers directly. |
| Depth-precision demo (Z) | `render.py`, `assets.py` | Inside Earth is a hidden magenta sphere with the radius of Earth's core, 3,485 km (NASA Earth fact sheet), 2,893 km below the surface. `[` and `]` halve and double the near plane; once one depth step grows past the gap, the depth test can no longer separate the two surfaces and the sphere shows through. |
| True scale | `render.py` | Positions stay in float64 km; each frame they are made relative to the camera before the float32 upload, so nothing jitters 4.5 × 10⁹ km from the Sun. The near plane is set every frame from the nearest surface, and the far plane (10¹² km) lies beyond every trail. |

## Realistic look

- **Maps:** the Sun's map from NASA's Sun 3D model, and NASA surface maps for the 8 planets and 20 moons (Blue Marble for Earth, MESSENGER for Mercury, Magellan radar for Venus, LROC for the Moon, Cassini for Jupiter, NASA/JPL maps for the rest). Saturn's and Neptune's maps have their colours matched to NASA spacecraft photos, Uranus has one colour taken from Voyager 2's view, and the Sun's map is unwrapped from the model's own triangles; `derive_maps.py` rebuilds these from the NASA files. Areas no spacecraft has seen stay black, as in NASA's maps.
- **Close-ups:** four bodies have sharper NASA maps for close views: Earth and the Moon at 8192×4096, Mercury at 6132×3066 and Jupiter at 3601×1801 (NASA's full files). A body's sharp map is read in the background once the body is more than 300 pixels in radius on screen, and is used from then on; the two most recently needed stay on the graphics card. Spheres also get a finer mesh once they are more than 1,500 pixels in radius.
- **Shapes:** NASA shape models of Bennu, Ceres, Itokawa and Vesta, scaled to their measured size; Pallas, Psyche, Ryugu and Didymos are ellipsoids with JPL's measured axes and albedo.
- **Rings:** the rings of Jupiter, Saturn, Uranus and Neptune band by band from NASA's ring fact sheets (radii, optical depth, albedo). Saturn's and Uranus's rings cast shadows on the planet, and the planets shadow their rings.
- **Sun glow:** a soft warm glow around the Sun, at least 56 pixels in radius and 2.5 times the Sun's disc when it is larger, so the Sun stays visible from the edge of the solar system. It is a display choice, not a measured quantity.
- **Background:** NASA's Deep Star Maps 2020 (`textures/starmap_2020_4k.jpg`), 1.7 billion stars from the Hipparcos-2, Tycho-2 and Gaia DR2 catalogues plotted over the whole sky. Our own shader turns each pixel's view direction from the ecliptic frame into J2000 right ascension and declination (obliquity 84,381.448″) and reads the map there, so the background never moves with distance, only with the camera's direction.
- **Orientation:** every body with a published pole (right ascension and declination at J2000) is tilted to it and turns with its sidereal rotation period. The 20 moons with maps keep the centre of their map, 0° longitude, toward their planet as they orbit, with their pole square to the orbit on the side toward the ecliptic north, so the Moon shows Earth its familiar near side. The IAU report on cartographic coordinates (2015) defines Io's 0° meridian by the mean direction of Jupiter; the same rule is used for the other 19.

### Map and model credits

Every file in `textures/` and `shapes/` is NASA's, including the background star map. `assets.py` records the source of each one, and `solar_system.log` lists them at start-up. The maps are read with 0° longitude in the middle and east to the right. With that reading the program shows the full Moon of 13 January 2025 with its familiar near side toward Earth, and Iapetus with its dark side leading, as Cassini saw it.

| Body | File | Source |
|---|---|---|
| Sun | `sun_vtad.jpg` | NASA Visualization Technology Applications and Development, Sun 3D Model `Sun_1_1391000.glb` (science.nasa.gov/learn/heat/resource/sun-3d-model): its 2048×1536 emissive map, laid out as an unfolded cube, unwrapped onto a 2048×1024 equirectangular map by casting a ray from the centre through the model's own triangles for every pixel, with no other change. NASA colours the model yellow-orange; sunlight itself is white. |
| Mercury | `mercury_messenger.jpg` | MESSENGER MDIS global mosaic PIA15063 (NASA/JHU APL/Carnegie Institution of Washington), resampled from 6132×3066 |
| Venus | `venus_magellan.jpg` | NASA/JPL-Caltech, NASA 3D Resources (Magellan radar surface, not the clouds seen from space) |
| Earth | `earth_bmng_200405.jpg` | NASA Blue Marble Next Generation, May 2004, from the NASA WorldWind Java repository |
| Moon | `moon_lroc.jpg` | NASA Scientific Visualization Studio, CGI Moon Kit `lroc_color_2k.jpg` (LROC WAC colour) |
| Mars, Phobos, Deimos | `mars.jpg`, `phobos.jpg`, `deimos.jpg` | NASA/JPL-Caltech, NASA 3D Resources |
| Jupiter | `jupiter_cassini.jpg` | Cassini ISS cylindrical map PIA07782 (NASA/JPL/Space Science Institute), resampled from 3601×1801 |
| Io, Europa, Ganymede, Callisto | `io.jpg`, `europa.jpg`, `ganymede.jpg`, `callisto.jpg` | NASA/JPL-Caltech, NASA 3D Resources |
| Saturn | `saturn_calibrated.jpg` | NASA/JPL-Caltech map `saturn.jpg` with its colour ratios matched to the lit disc in Cassini natural-colour view PIA06077 |
| Mimas, Enceladus, Tethys, Dione, Rhea, Titan, Iapetus | `mimas.jpg`, … | NASA/JPL-Caltech, NASA 3D Resources |
| Uranus | `uranus_uniform.jpg` | one colour: the median of the central 30% of the disc in Voyager 2 view PIA18182 (NASA/JPL-Caltech) |
| Miranda, Ariel, Umbriel, Titania, Oberon | `miranda.jpg`, … | NASA/JPL-Caltech, NASA 3D Resources (Voyager 2 imaged one side; the rest is black) |
| Neptune | `neptune_calibrated.jpg` | NASA/JPL-Caltech map `neptune.jpg` with its colour ratios matched to the central disc in Voyager 2 view PIA01492 |
| Triton | `triton.jpg` | NASA/JPL-Caltech, NASA 3D Resources (80% unimaged, black) |
| Ceres, Vesta, Bennu, Itokawa | `shapes/*_vtad.glb` | NASA Visualization Technology Applications and Development 3D models (science.nasa.gov/3d-resources), scaled to the JPL Small-Body Database diameter; their textures are scaled to the body's geometric albedo (Itokawa has none listed) |
| Pallas, Psyche, Ryugu, Didymos | ellipsoids | JPL Small-Body Database extent as the three axes, grey at its geometric albedo |
| Background (whole sky) | `starmap_2020_4k.jpg` | NASA/Goddard Space Flight Center Scientific Visualization Studio, Deep Star Maps 2020 by Ernie Wright (svs.gsfc.nasa.gov/4851), with Gaia DR2 data from ESA/Gaia/DPAC; `starmap_2020_4k.exr` with NASA's linear values encoded to 8-bit sRGB and no other change |
| Earth, close up | `earth_bmng_200405_sharp.jpg` | NASA Earth Observatory, Blue Marble Next Generation with topography and bathymetry, May 2004, by Reto Stöckli (`world.topo.bathy.200405.3x21600x10800.jpg`, science.nasa.gov/earth/earth-observatory/blue-marble-next-generation/base-topography-bathymetry), resampled from 21600×10800 to 8192×4096; the same map as `earth_bmng_200405.jpg`, downloaded 2026-12-07 |
| Moon, close up | `moon_lroc_sharp.jpg` | NASA Scientific Visualization Studio, CGI Moon Kit `lroc_color_16bit_srgb_8k.tif` (LROC WAC colour, 2025 version, 8192×4096; svs.gsfc.nasa.gov/4720), its 16-bit values cut to their top 8 bits; downloaded 2026-12-07 |
| Mercury, close up | `mercury_messenger_sharp.jpg` | MESSENGER MDIS global mosaic PIA15063 at its full 6132×3066 |
| Jupiter, close up | `jupiter_cassini_sharp.jpg` | Cassini ISS cylindrical map PIA07782 at its full 3601×1801 |
| Rings of Jupiter, Saturn, Uranus, Neptune | tables in `assets.py` | NASA NSSDCA ring fact sheets; where a sheet gives a range, the middle is used, and rings listed without a width are not drawn |

`textures/saturn.jpg` and `textures/neptune.jpg` are the original NASA maps that `derive_maps.py` calibrates. To rebuild the resampled, calibrated, uniform, unwrapped and sharp maps from the NASA downloads: `python derive_maps.py <folder with the downloads>`.

## What is in it

| Part | Owner | Files |
|---|---|---|
| Engine, rendering, course core | ZZ | `main.py`, `scene.py`, `render.py`, `shading.py`, `assets.py`, `sky.py`, `ui.py`, `orbits.py`, `facts.py`, `solar.py`, `blackhole.py`, `holeview.py`, `derive_maps.py`, `textures/`, `shapes/`, `engine_tests/`, `run_report.py` |
| Physics: N-body leapfrog, rails, checks | Member 2 | `kepler.py`, `physics.py`, `checks/` |
| Sandbox controls and display | Member 3 | `sandbox.py`, `trails.py`, `hud.py`, `tests/`, `dev/` |
| Data, evidence, hand-in | Member 4 | `data/`, `bodies.py`, `evidence/`, `docs/member4/`, `docs/report/` |
| Supplied course code, never changed | | `common.py` |

Each member's integration notes and report section are in `docs/member2/`, `docs/member3/` and `docs/member4/`. `dev/` holds Member 3's stand-in physics and test data, used only by his tests.

Shared conventions: km, s and GM in km³/s²; float64 in the physics; ecliptic J2000 axes with world (x, y, z) = ecliptic (x, z, −y); each body's position relative to its parent (the Sun's relative to the solar-system barycentre); time in seconds from the start date **2025-01-01 00:00:00 TDB**.

## Data and sources

Every number the simulation starts from is in `data/`, with its source and the date it was read beside it. `data/SOURCES.md` lists the sources and explains the choices and gaps:

- 475 bodies: the Sun, 8 planets, 457 moons (456 of the planets plus Dimorphos) and 9 asteroids;
- 58 of them have a published mass, and 60 have a measured size;
- starting states from JPL Horizons for every body except two: Daphnis, whose Horizons ephemeris ends in 2018 and which starts from JPL's mean elements, and S/2009 S1, which has no JPL orbit and starts from a circular orbit placed from NASA's Cassini caption (`data/SOURCES.md`, Gaps).

The renderer's catalogue, `assets.py`, lists every map and shape model with its source, credit and download date, and keeps its own numbers (ring bands, the asteroids' axes and albedos, Earth's core radius) with their sources and read dates.

`facts.py` holds the facts in the Sun's and the planets' panels, each next to the line of the NASA fact sheet it comes from, with the sheet's own "last updated" date (9 May 2024 for the Sun; 11 January 2024 to 19 May 2025 for the planets) and the day it was read, 6 December 2026. The numbers are the sheets' own; the only changes are kelvin to degrees Celsius for the Sun (minus 273.15) and units written out (10²⁴ J/s as watts, 10⁶ kg/s as tonnes a second, 10⁷ K as millions of kelvin, 10¹⁰ km³ as km³). "A main-sequence star" is what the V in the Sun's G2 V means. Where NASA's planet comparison table differs from a planet's own sheet (Venus's spin, Earth's density, Mars's mean temperature), the panel follows the planet's own sheet.

`solar.py` holds the Sun's activity, each value with its source and the day it was read (6 December 2026); ZZ approved these sources that day:

- **Sunspot numbers:** NOAA SWPC's monthly sunspot numbers, observed from November 2019 to November 2026 and NOAA's forecast from December 2026 to December 2030. After that the program repeats cycle 25's numbers every 11.4 years (the Sun Fact Sheet's sunspot cycle).
- **Sunspots:** NASA's account of the cycle: cycle 25 began in December 2019 (NASA/NOAA, 15 September 2020); spots appear at about 25–30° latitude after a minimum and reach the equator by the next one (NASA StarChild, NASA Earth Observatory); they are 2,500 to 50,000 km across, and the largest last several weeks (NASA StarChild); the sunspot number counts the spots plus ten times the groups, with about ten spots in a group (NASA Marshall). The program draws one group for every 10 in the sunspot number (the whole Sun, both sides), up to 12, each a leading and a following spot, at the band's latitude ±2.5°. Sizes are spread evenly on a log scale over NASA's range, and lifetimes run from 3 days for the smallest to 6 weeks for the largest. The groups' longitudes are random, so these are not the real spots of the day.
- **Flares and CMEs:** NASA DONKI event pages for eight X-class flares (time, class, source region), and for the two CMEs: direction and the time at 21.5 solar radii from DONKI's analyses, and speed and width from DONKI or, for the 11 November 2025 CME, from NASA CCMC's CME Scoreboard entry for that CME. Each CME slows evenly from its measured speed so it reaches Earth's distance at the time DONKI gives: the shock seen at Earth at 18:52 UTC on 12 November 2025, and the start of the 19 January 2026 storm at 18:00 UTC. If Earth has been deleted, or a mass change has put it nearer than the CME could slow down for, the CME is aimed at 1 au instead, and it never turns back.
- **Storms:** NOAA SWPC's news items (G4 levels reached on 16 April 2025 and on 12 November 2025) and NOAA's Kp values listed in DONKI (Kp 8.0 on 1 June 2025, Kp 8.33 and 8.67 on 19–20 January 2026), with NOAA's scale (Kp 8 and 9− is G4).

Sources: NASA NSSDCA planetary, Sun, Moon and ring fact sheets; NOAA SWPC solar cycle data, news and space weather scales; NASA DONKI and the NASA CCMC CME Scoreboard; NASA's solar cycle pages (NASA news, StarChild, Earth Observatory, Marshall Solar Physics); JPL Horizons; JPL Planetary Satellite Mean Elements and Physical Parameters; JPL Planetary Physical Parameters; JPL Small-Body Database; JPL Approximate Positions of the Planets; IAU 2012 Resolution B2 (the AU); NIST (G); Hairer, Lubich and Wanner (2003) for the leapfrog method; NASA image maps (Photojournal, Scientific Visualization Studio, NASA 3D Resources, Blue Marble) and NASA shape models; COMP 470 lectures L03, L04 and L05; Marschner and Shirley, *Fundamentals of Computer Graphics*, 5th ed.

The Scenarios menu's black hole (read on 7 December 2026, when ZZ approved NASA's black hole pages for it; `blackhole.py` holds each formula with its source, and `holeview.py` builds the drawing and the box text for each). Several come from R. J. Nemiroff (NASA Goddard), *Visual Distortions Near a Neutron Star and Black Hole*, Am. J. Phys. 61, 619 (1993), a paper that NASA hosts in full on its APOD site (apod.nasa.gov/htmltest/gifcity/nslens_math.html; also arXiv astro-ph/9312003):

- **Size:** event horizon radius R = 2GM/c² (NASA Imagine the Universe, imagine.gsfc.nasa.gov/educators/blackholes/imagine/page22.html), with the Sun's GM and c = 299,792.458 km/s (NIST, exact): 2.95 km for the Sun's mass. It grows with the mass.
- **Light bending:** light passing a mass M at closest distance r bends by α ≈ 4GM/(c²r) (NASA Imagine the Universe, Cosmic Times Newton/Einstein fact cards). A star far behind the hole, seen at an angle θ from distance D (so r ≈ Dθ), is therefore seen where it would be at β = θ − α = θ − θE²/θ, with θE² = 4GM/(c²D) = 2R/D. For the Sun's mass this bends starlight that grazes the Sun's edge by 1.75 arcseconds, the value NASA gives (Cosmic Times 1919 poster), and an engine test checks it. The Einstein ring and the upside-down sky inside it are what NASA's Scientific Visualization Studio shows for an isolated black hole (svs.gsfc.nasa.gov/14620).
- **Photon sphere:** 1.5 horizons, where light can circle: NASA APOD of 2 July 2013, *Circling a Black Hole at its Photon Sphere* ("a sphere 50 percent further out than the event horizon"), and Nemiroff (R_P = 1.5 R_S): 4.430 km for the Sun's mass.
- **Shadow and photon ring:** light from far away escapes only if it passes outside R_B = 3√3 R/2 = 2.598 horizons (7.673 km for the Sun's mass), and the shadow's angular radius from distance D is δ above (Nemiroff, Eqs. A1–A5). NASA's own pages round the shadow to "roughly twice" the horizon (e.g. SVS 13326), which is less than the exact 2.598, so the program uses Nemiroff's value.
- **Clock rate:** a clock held at radius r ticks √(1 − R/r) seconds per far-away second (the metric, Nemiroff's Eq. 1; NASA Space Math, *Black Holes*, Problem 19, whose answer for 10 km from a solar-mass hole is 0.85, nasa.gov/wp-content/uploads/2013/05/black_hole_math.pdf). From 4 horizons that is 0.866.
- **Redshift and blueshift:** light keeps E_observed = √(1 − R/r_emitted) / √(1 − R/r_observed) × E_emitted (Nemiroff's Eq. 4), so light leaving 4 horizons arrives far away with 1.1547 times its wavelength, and starlight reaching you there has 0.866 times its wavelength; NASA's APOD *Circling the Black Hole* says such starlight "appears 'blueshifted'".
- **Tidal stretch:** a = 2GMd/R³ across a body of length d, with d = 2 m for a person (NASA Space Math, *Black Holes*, Problem 24, which gives 507,000 m/s², 52,000 times Earth's gravity, at 100 km from a solar-mass hole; with the Sun's GM the program gets 531,000 m/s²).
- **Temperatures beside the Hawking temperature:** Earth's average temperature, 288 K, and the Sun's surface, 5,772 K, are the values of the NASA Earth and Sun fact sheets (read on 6 December 2026) that the body panel also shows.
- **Needs ZZ's approval (papers):** the innermost stable circular orbit, 6GM/c² = 3 horizons (8.860 km for the Sun's mass), from C. G. Darwin, *The gravity field of a particle*, Proc. R. Soc. A 249, 180 (1959), doi:10.1098/rspa.1959.0015, which NASA SVS 14576 agrees with (the inner edge of the disc of a non-rotating 4.3-million-solar-mass hole at 38 million km, 3.0 horizons); and the Hawking temperature T = ħc³/(8πGMk_B), 6.17 × 10⁻⁸ K for the Sun's mass, from S. W. Hawking, *Particle creation by black holes*, Commun. Math. Phys. 43, 199 (1975), doi:10.1007/BF02345020, with ħ and k_B exact from NIST CODATA 2022.
- **Twin of the Sun:** Jupiter takes the Sun's GM, radii, rotation period and colour from the Sun's record as loaded from `data/`.
- **Presets:** Member 3's numbers (150 AU out, 20 AU to the side and 25 km/s for the star; a 3 AU circular orbit for the planet) are scenario choices, not measurements, as `PRESET_SOURCE` in `sandbox.py` says; the mass, size and rotation are copied from the Sun's and Jupiter's records as loaded.

## Checks and the run report

`python run_report.py` runs everything below, then the program itself for 240 frames, and writes **`RUN_REPORT.md`**: what ran and when, pass or fail for each part, the Python and library versions, the OpenGL driver, where each log is with its warning and error counts, and the full output of every part. Use `--no-window` on a machine without a display (it skips the two parts that open a window). It takes about a minute.

| Part | Command | Writes |
|---|---|---|
| Data tables (Member 4) | `python data/check_tables.py` | `data/CHECKS.md` |
| Body loader (Member 4) | `python bodies.py` | |
| Physics: periods, energy, time reversal, rails (Member 2) | `python -m checks.run_all` | `checks/RESULTS.md` |
| Sandbox tests (Member 3) | `python -m unittest discover -s tests` | |
| Depth step predictions (Member 4) | `python evidence/depth_step.py` | |
| Depth buffer size on this machine (Member 4) | `python evidence/depth_bits.py` | |
| Engine tests: scene, catalogue, renderer, keys, whole program (ZZ) | `python -m unittest discover -s engine_tests -t .` | |

The evidence for the depth demo and the gamma toggle is in `evidence/EVIDENCE.md`.

## Logs

Every file logs with Python's `logging` module, and a crash writes its traceback to the log.

| Log | Written by | Look here when |
|---|---|---|
| `solar_system.log` | `python main.py` | the window does not open or closes, a map is missing (`could not load`, `asset file missing`), the scene and the sandbox disagree (`scene and sandbox differ`), frames are slow (`slow frame`), or OpenGL reports an error |
| `bodies.log` | `python bodies.py` | a body is missing or starts in the wrong place |
| `data/check_tables.log` | `python data/check_tables.py` | a data check fails |
| `checks/checks.log` | `python -m checks.run_all` | a physics check fails |
| `evidence/evidence.log` | the two evidence scripts | the depth numbers look wrong |
| `engine_tests/engine_tests.log` | the engine tests | an engine test fails |
| `run_report.log` | `python run_report.py` | the report itself could not run a part |

## Known limits

- The Sun's granulation, darker edge, corona, loops and flicker are display effects, not measurements: the cells are drawn far larger than the real ~1,000 km granules so they can be seen.
- With vsync off the program draws up to 360 frames per second (`MAX_FPS` in `main.py`), but a screen only shows as many as its refresh rate, and Python may not reach 360 on every computer. Its sunspots follow the real sunspot number but not the real spots' places. Only eight X-class flares and two CMEs are in the program (the ones read from DONKI's event pages), a CME is drawn as an evenly slowing cloud, and the storms are messages; no aurora is drawn. Event times are UTC, while the simulation's clock is TDB, about 69 s ahead.
- The scenarios are what-ifs with the real bodies' numbers, not predictions. A black hole bends only the background stars, with the weak-field formula, which is only approximate close to the ring, and it has no glowing disc of gas. Its rings and drawings are placed where they are, not where the bending would show them, and its clock, redshift and stretch values are for a camera held still at its place (a moving or falling camera would add more). The one-formula steps are teaching pictures: each leaves out what the other formulas would add (only Light bending bends the sky, and only Shadow grows the black disc), the red and blue waves are drawn with the wavelength a still observer would measure at each radius, laid out along the radius, the tidal arrows are to scale with each other but not with the scene, and the Hawking rays are a diagram, not something you would see. When the Sun vanishes or becomes a black hole, nothing lights the planets. When Jupiter becomes a star, its moons are removed at once instead of being followed as they fall.
- When a body is swallowed, its mass is added to the body that swallows it, but its momentum is not, so that body keeps its own velocity. Only stars and black holes swallow any body that comes inside them; a planet swallows only its own moons, so two planets, or moons of different planets, can pass through each other.
- Running time backwards was taken out of the program on 6 December 2026, when R became Restart. The physics can still run backwards (Member 2's checks test it), but you can no longer watch it.
- 417 bodies have no published mass, so they feel gravity but do not pull. Fast moons ride their two-body ellipse ("on rails") when time runs fast.
- Only Earth, the Moon, Mercury and Jupiter have sharper maps for close views. The other planets and moons keep NASA maps of 1440×720 pixels or fewer, so they look soft when they fill the screen. Loading a sharp map can hold up one frame for a moment while it goes to the graphics card.
- Bodies without a measured size are icons at every distance, and the 415 small moons among them are hidden until selected or shown with S.
- An orbit ring is the two-body orbit of the moment around the parent, so it does not show the slow changes that the other bodies' pulls make over many revolutions.
- A moon's pole is drawn square to its orbit, so the Moon's 6.7° tilt to its orbit and its slow rocking (libration) are not shown. A mapped moon whose planet is deleted stops turning.
- Daphnis starts from JPL's mean elements, which JPL says are not meant for computing positions. S/2009 S1's orbit comes from NASA's "about 650 km" inside the B ring's edge, and its starting point along that orbit is a choice, not a measurement.
