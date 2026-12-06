# Sandbox controls and the gravity display

*Member 3: Loai Qusay Albalawi (231120297). Files: `sandbox.py`, `trails.py`, `hud.py`.*

## Purpose

This part covers everything the user does to the simulation and every on-screen readout of gravity: choosing a body, running time faster, slower or backwards, changing a body's mass, adding and deleting bodies, and showing the pulls on the selected body as arrows, numbers, trails and an info panel. It changes the simulation only through Member 2's physics interface (`advance`, `set_gm`, `add_body`, `remove_body`, `pulls_on`, `local_positions`, `on_rails`), so the sandbox never touches positions or velocities directly. Figures 1–3 were taken with the development harness described under Testing. The final report should use screenshots from the merged program.

## Time controls

Time runs at one of ten speeds, from 1 simulated second to 10 years per real second. The default is 1 day per second. Each frame, the simulated step is *Δt_sim = direction × speed × Δt_real*, where *Δt_real* is capped at 0.1 s so a stalled frame cannot cause a huge jump. Space pauses (the step is zero and `advance` is not called), and R flips the direction. Running backwards is meaningful because the leapfrog integrator is time-reversible (Hairer, Lubich and Wanner, 2003). With the harness's leapfrog stand-in, 5 simulated days forwards and then 5 days backwards returned every body to its start within 10⁻⁸ km. The date is shown as start date + simulated seconds, in TDB, the time scale of the Horizons vectors.

## Selecting a body

A body is picked by projecting every body's camera-relative position through the same viewing chain as the renderer (L05: view, then perspective). With *V_rel* the view matrix without its translation and *P* the projection, *clip = P · V_rel · (p − c)*, where *c* is the camera position. A body counts only if *w > 0*, meaning it is in front of the camera. Pixel coordinates are *x = (x_ndc + 1)/2 · width* and *y = (1 − y_ndc)/2 · height*. The click selects the nearest body within 14 pixels. When dots overlap (a moon in front of its planet when zoomed out), a star wins over a planet, a planet over an asteroid and an asteroid over a moon, so a click near Saturn selects Saturn, not one of its moons. A press and release more than 4 pixels apart is treated as a camera drag, not a click. Mouse coordinates are scaled from window to framebuffer pixels so picking also works on high-DPI screens. Tab, Backspace (parent) and Home (Sun) select by keyboard, and the selected body's system is labelled on screen.

## Mass, add and delete

M multiplies the selected body's GM by 10 and Shift+M divides it by 10, through `set_gm`, so the other orbits respond on the next step. Mass is shown in kilograms as *m = GM / G*, with GM converted from km³/s² to m³/s² (× 10⁹) and *G* = 6.67430 × 10⁻¹¹ m³ kg⁻¹ s⁻² (NIST). A body without a published mass is massless in the simulation: it feels gravity but does not pull, so its mass cannot be scaled, and the panel says why.

Delete removes the selected body through `remove_body`. Its moons move to its parent, as in the scene graph. The Sun, the root, cannot be deleted. Two presets can be added. Their GM, radius and rotation are copied from the loaded Sun and Jupiter records, so no physical value is typed in.

- **F1, Sun-mass star:** starts 150 AU from the Sun with a 20 AU sideways offset, moving at 25 km/s. In the harness it came closest to the Sun, 17.7 AU (between the orbits of Saturn and Uranus), 28 years after it was added.
- **F2, Jupiter-mass planet:** starts at 3 AU on a circular, prograde orbit with speed *v = √(G(M_☉ + m)/r)*.

Adding the same preset again starts the new body 137.5° further round the Sun, and a start within 10⁶ km of an existing body is refused. Without this, two bodies placed at the same point have zero distance between them, and the gravity sum divides by zero; testing against the real physics found this. The start positions are converted from ecliptic to world axes with *world (x, y, z) = ecliptic (x, z, −y)*, the shared convention.

## Gravity arrows and values

For the selected body *i*, `pulls_on(i)` gives the acceleration *a_j* from every massive body *j*. The panel lists them strongest first. For a body with a mass, each line is a force *F_j = m_i |a_j|* in newtons. For a massless body, it is the acceleration in m/s², since a force would be zero. A "net" line gives the size of the vector sum.

The pulls differ by many powers of ten. On Earth (Figure 1), the Sun pulls with 3.54 × 10²² N and Io with 4.78 × 10¹³ N, almost 9 powers of ten less. Drawn to a linear scale, every arrow except the Sun's would be invisible. Arrow length therefore follows a log scale:

*L_j = L_max · max(0.06, 1 − log₁₀(a_max / a_j) / 10)*

Every tenfold weaker pull is 10% of the longest arrow shorter, so equal steps in length mean equal ratios of force. On Earth, the Moon's arrow is 77.5% of the Sun's (2.25 powers of ten weaker), Jupiter's is 54.6% (4.54 powers) and Io's is 11.3% (8.87 powers). *L_max* is 30% of the camera's distance to the body's surface, so the arrows stay readable at any zoom. Each arrow is coloured like the body that pulls, starts at the surface of the selected body and is drawn as a flat shaft and head facing the camera. Arrows are drawn on top of the spheres, because a pull pointing away from the camera would otherwise start on the hidden far side.

To check the numbers, the Sun's force on Earth from the panel (3.5415 × 10²² N) was compared with *GM_☉ m_⊕ / r²* computed directly. They agree to 6 significant figures.

![Figure 1: Earth selected: info panel, log-scaled arrows coloured by the pulling body, and orbit trails.](img/earth_arrows_trails.png)

![Figure 2: A massless test particle: the panel and arrows show accelerations in m/s², not forces.](img/massless_acceleration.png)

## Orbit trails

Each body keeps up to 360 past positions **relative to its parent**. At draw time they are added to the parent's current world position, so a moon's trail circles its planet instead of smearing along the planet's orbit. A new point is stored when the body has moved at least 2% of its distance from its parent since the last point, which gives about 2π/0.02 ≈ 314 points per circular orbit at any time speed. A body that moves more than half its distance in one frame (a fast moon at high speed) gets its trail cleared instead of drawing straight chords across the orbit. Older points fade out, with opacity growing as (age fraction)^1.5. Each trail is a fixed-size ring buffer, and every frame all visible trails are turned into line segments in one batch of numpy operations. The first version built each trail separately; with all 474 bodies that took most of the frame, and batching cut the sandbox's time per frame roughly in half. Trails are depth-tested, so planets hide them, but they write no depth. T cycles through off, the selected system, and all bodies.

## Info panel and on-rails display

The panel (Figure 3) shows name, parent, mass and GM, equatorial and polar size (or "size not measured" for bodies drawn only as dots), rotation period (negative values shown as retrograde, as NASA writes them), speed and distance relative to the parent, and "N-body" or "on rails". The status bar counts the bodies on rails and names those in the selected system, so it is visible when a fast moon such as Io switches to its two-body ellipse.

The text is drawn without any GUI library. Pillow renders each character once into a glyph atlas texture, and every frame the text becomes textured quads drawn with a small shader in `hud.py`. Two problems came up. Glyphs with overhangs (for example "f") leaked into neighbouring atlas cells, fixed by leaving a 4-pixel gap around every glyph. Text placed on half-pixel positions lost its top row of pixels under nearest-texel sampling, fixed by snapping every quad to whole pixels. If the panel cannot start, the same lines go to the window title and the console, and the cause is written to the log.

![Figure 3: Jupiter after M (mass × 10): the panel marks "10 × published", and at 30 days per second Io is listed as on rails.](img/jupiter_mass_x10_io_on_rails.png)

## Testing

Before the merge, this part was tested against a stand-in physics engine that follows the agreed interface (leapfrog N-body with simple rails), using a six-body data set where every value has a source. There are 56 automated tests (`python -m unittest discover -s tests`). They cover:

- time speed limits, pause, reverse and frame-time capping
- picking, including bodies behind the camera and drags
- mass scaling, including massless bodies
- delete with re-parenting, and both presets (circular speed and prograde direction)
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
