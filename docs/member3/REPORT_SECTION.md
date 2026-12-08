# Sandbox controls and the gravity display

*Member 3: Loai Qusay Albalawi (231120297). Files: `sandbox.py`, `trails.py`, `hud.py`.*

## Purpose

This part covers everything the user does to the simulation and every on-screen readout of gravity: choosing a body, running time faster or slower, changing a body's mass, deleting bodies, and showing the pulls on the selected body as arrows, numbers, trails and an info panel. It changes the simulation only through Member 2's physics interface (`advance`, `set_gm`, `remove_body`, `pulls_on`, `local_positions`, `on_rails`), so the sandbox never touches positions or velocities directly. Figures 1–3 were taken with the development harness described under Testing. The final report should use screenshots from the merged program.

## Time controls

Time runs at one of 26 speeds, from 1 simulated second to 10 years per real second, in steps of 1, 2 and 5 within each unit (seconds, minutes, hours, days, weeks, months, years). The default is real time, 1 s/s. (ZZ changed both on 6 December 2026; this part first had ten speeds with a default of 1 day per second.) Each frame, the simulated step is *Δt_sim = direction × speed × Δt_real*, where *Δt_real* is capped at 0.1 s so a stalled frame cannot cause a huge jump. Space pauses (the step is zero and `advance` is not called), and `reverse()` flips the direction. (R called it until 6 December 2026, when ZZ made R restart the whole simulation; Member 4's data check still calls it.) Running backwards is meaningful because the leapfrog integrator is time-reversible (Hairer, Lubich and Wanner, 2003). With the harness's leapfrog stand-in, 5 simulated days forwards and then 5 days backwards returned every body to its start within 10⁻⁸ km. The date is shown as start date + simulated seconds, in TDB, the time scale of the Horizons vectors.

## Selecting a body

A body is picked by projecting every body's camera-relative position through the same viewing chain as the renderer (L05: view, then perspective). With *V_rel* the view matrix without its translation and *P* the projection, *clip = P · V_rel · (p − c)*, where *c* is the camera position. A body counts only if *w > 0*, meaning it is in front of the camera. Pixel coordinates are *x = (x_ndc + 1)/2 · width* and *y = (1 − y_ndc)/2 · height*. The click selects the nearest body within 14 pixels, among the bodies the renderer drew (a change ZZ made on 6 December 2026, so a click cannot select a body that is hidden or not shown). When dots overlap (a moon in front of its planet when zoomed out), a star wins over a planet, a planet over an asteroid and an asteroid over a moon, so a click near Saturn selects Saturn, not one of its moons. A press and release more than 4 pixels apart is treated as a camera drag, not a click. Mouse coordinates are scaled from window to framebuffer pixels so picking also works on high-DPI screens. Tab, Backspace (parent) and Home (Sun) select by keyboard, and the selected body's system is labelled on screen; since ZZ's change of 6 December 2026 the Sun, planets and asteroids are labelled too, only bodies that are drawn get a label, and a label that would overlap another is left out.

## Mass, add and delete

M multiplies the selected body's GM by 10 and Shift+M divides it by 10, through `set_gm`, so the other orbits respond on the next step. Mass is shown in kilograms as *m = GM / G*, with GM converted from km³/s² to m³/s² (× 10⁹) and *G* = 6.67430 × 10⁻¹¹ m³ kg⁻¹ s⁻² (NIST). A body without a published mass is massless in the simulation: it feels gravity but does not pull, so its mass cannot be scaled, and the panel says why.

Delete removes the selected body through `remove_body`. Its moons move to its parent, as in the scene graph. The Sun, the root, cannot be deleted.

## Gravity arrows and values

For the selected body *i*, `pulls_on(i)` gives the acceleration *a_j* from every massive body *j*. The panel lists them strongest first. For a body with a mass, each line is a force *F_j = m_i |a_j|* in newtons. For a massless body, it is the acceleration in m/s², since a force would be zero. A "net" line gives the size of the vector sum.

The pulls differ by many powers of ten. On Earth (Figure 1), the Sun pulls with 3.54 × 10²² N and Io with 4.78 × 10¹³ N, almost 9 powers of ten less. Drawn to a linear scale, every arrow except the Sun's would be invisible. Arrow length therefore follows a log scale:

*L_j = L_max · max(0.06, 1 − log₁₀(a_max / a_j) / 10)*

Every tenfold weaker pull is 10% of the longest arrow shorter, so equal steps in length mean equal ratios of force. On Earth, the Moon's arrow is 77.5% of the Sun's (2.25 powers of ten weaker), Jupiter's is 54.6% (4.54 powers) and Io's is 11.3% (8.87 powers). *L_max* was first 30% of the camera's distance to the body's surface. Since ZZ's change of 6 December 2026 it is the body's radius on screen, at least 20 pixels and at most 12% of the window height. The arrows appear only once the body is 16 pixels or more in radius on screen, fading in up to 40 pixels, at 55% opacity, so they stay small and do not hide the rest of the solar system. Each arrow is coloured like the body that pulls, starts at the surface of the selected body and is drawn as a flat shaft and head facing the camera. Arrows are drawn on top of the spheres, because a pull pointing away from the camera would otherwise start on the hidden far side.

To check the numbers, the Sun's force on Earth from the panel (3.5415 × 10²² N) was compared with *GM_☉ m_⊕ / r²* computed directly. They agree to 6 significant figures.

![Figure 1: Earth selected: info panel, log-scaled arrows coloured by the pulling body, and orbit trails.](img/earth_arrows_trails.png)

![Figure 2: A massless test particle: the panel and arrows show accelerations in m/s², not forces.](img/massless_acceleration.png)

## Orbit trails

Each body keeps up to 360 past positions **relative to its parent**. At draw time they are added to the parent's current world position, so a moon's trail circles its planet instead of smearing along the planet's orbit. A new point is stored when the body has moved at least 2% of its distance from its parent since the last point, which gives about 2π/0.02 ≈ 314 points per circular orbit at any time speed. A body that moves more than half its distance in one frame (a fast moon at high speed) gets its trail cleared instead of drawing straight chords across the orbit. Older points fade out, with opacity growing as (age fraction)^1.5. Each trail is a fixed-size ring buffer, and every frame all visible trails are turned into line segments in one batch of numpy operations. The first version built each trail separately; with all 474 bodies that took most of the frame, and batching cut the sandbox's time per frame roughly in half. Trails are depth-tested, so planets hide them, but they write no depth. T cycles through off, the selected system, and all bodies.

## Info panel and on-rails display

The panel (Figure 3) shows name, parent, mass and GM, equatorial and polar size (or "size not measured" for bodies drawn only as icons), rotation period (negative values shown as retrograde, as NASA writes them), speed and distance relative to the parent, and "N-body" or "on rails". The status bar counts the bodies on rails and names those in the selected system, so it is visible when a fast moon such as Io switches to its two-body ellipse.

The text is drawn without any GUI library. Pillow renders each character once into a glyph atlas texture, and every frame the text becomes textured quads drawn with a small shader in `hud.py`. Two problems came up. Glyphs with overhangs (for example "f") leaked into neighbouring atlas cells, fixed by leaving a 4-pixel gap around every glyph. Text placed on half-pixel positions lost its top row of pixels under nearest-texel sampling, fixed by snapping every quad to whole pixels. If the panel cannot start, the same lines go to the window title and the console, and the cause is written to the log.

![Figure 3: Jupiter after M (mass × 10): the panel marks "10 × published", and at 30 days per second Io is listed as on rails.](img/jupiter_mass_x10_io_on_rails.png)

## Testing

Before the merge, this part was tested against a stand-in physics engine that follows the agreed interface (leapfrog N-body with simple rails), using a six-body data set where every value has a source. There are 56 automated tests (`python -m unittest discover -s tests`). They cover:

- time speed limits, pause, reverse and frame-time capping
- picking, including bodies behind the camera and drags
- mass scaling, including massless bodies
- delete with re-parenting
- force = mass × acceleration
- the log-scale arrow lengths and arrow direction
- trail sampling, parent-relative storage and resets
- number formatting
- drawing with a real OpenGL context
- the project rules: no comments or docstrings, every file logs, only the allowed libraries

The windowed demo was also run under a virtual display.

After Member 2's `physics.py` was ready, the same tests were run against it in place of the stand-in (all passed, using Member 2's `checks/check_with_sandbox.py`). The sandbox was also run with it for 3000 frames of random key presses: deleting Earth and the Moon, adding up to 40 bodies, changing masses, and running time up to 10 years per second in both directions. The sandbox and the physics always listed the same bodies in the same order with the same parents. Every position stayed finite, the slowest frame took 5.2 ms, and 20 simulated years forwards then backwards returned every body to within 20 m of its start.

Finally, the sandbox was run with Member 4's full catalogue (`bodies.load_bodies()`, 474 bodies) and Member 2's physics, using `START_EPOCH` (2025-01-01 00:00 TDB). The info panel opened without errors for all 474 bodies. With Saturn selected, a whole frame (physics plus all sandbox work, without drawing) took a median of 4–5 ms at 1 day per second and at most about 12 ms at 1 year per second on the test machine. Member 4's `data/check_tables.py` also runs this combination and passes.

## Limitations

- An arrow's length shows the strength of a pull and its direction, not the distance to the body.
- Labels show only a planet's 12 largest moons, and siblings only when there are 12 or fewer, so most of Saturn's 292 catalogued moons are not labelled. Their trails and arrows are still drawn.
- When no velocity is available from the physics, speed comes from the last frame's movement and is not shown for bodies moving more than about 20° per frame.
