# Evidence: depth precision and gamma (Member 4)

The course grades these measurements in the labs' **predict → run → explain** order. The predictions below were written before running anything. Fill in the *Run* parts once ZZ's depth demo (key Z, `[` / `]`) and gamma toggle (key G) are merged, and put the screenshots in `evidence/screenshots/`.

## 0. Check the machine first

On the machine used for the recording, from the repository root:

```bash
python evidence/depth_bits.py
```

It opens a window with `common.App`, exactly as the program does, and asks OpenGL for the depth buffer's size. The title's depth step `d²/(near·2²⁴)` assumes **24 bits**. If it prints another number, rerun `depth_step.py` with `--bits N` and tell ZZ.

| Machine | GPU | Depth bits | Date |
|---|---|---|---|
| *(fill in)* | *(fill in)* | *(fill in)* | *(fill in)* |

## 1. Depth precision (L05 p.25; L03 p.14–29)

**Setup.** Earth's equatorial radius is 6378.137 km (`data/sun_planets.csv`, NASA Earth fact sheet). The hidden sphere inside it has the radius of Earth's core, **3,485 km** (NASA Earth fact sheet, "Core radius (km) 3485", read 5 December 2026), so its surface sits **2,893.14 km** below Earth's. The script reads this radius from the renderer's catalogue (`assets.py`), so the program and the prediction use the same number.

A 24-bit depth buffer stores 2²⁴ steps between the near and far planes. With a perspective projection most of them are spent close to the near plane. At distance *d* one step covers about

  Δz ≈ d² / (near · 2²⁴)

of depth (L05 p.25). Two surfaces closer together than Δz fall into the same depth value. The depth test (L03 p.14–29) can then no longer tell which is in front, so pixels flicker between the two: **z-fighting**.

**Prediction.** Key Z selects Earth and keeps the camera where the program puts it, 3 Earth radii above the surface (d = 19,134 km). From `python evidence/depth_step.py`:

| near (km) | Depth step Δz (km) | Δz / gap | Prediction |
|---|---|---|---|
| 4 | 5.46 | 0.002 | Clean: only Earth's surface shows, because one step is far smaller than the 2,893 km gap. |
| 0.002 (2 m) | 10,911 | 3.8 | Z-fighting: patches of the hidden sphere's magenta show through, shifting as the camera moves. |

The boundary is near = d²/(gap · 2²⁴) = **7.5 m** at this distance. Halving the near plane doubles the step, and moving twice as far quadruples it. Only near/d² matters. The demo starts from the program's own near plane (half the distance to the surface, 9,567 km here), and each `[` halves it, so the title will show values such as 4.67 km and 2.28 m rather than exactly 4 km and 2 m.

If the program starts the camera elsewhere, read **d** and **near** off the title and rerun:

```bash
python evidence/depth_step.py --distance D_KM --near NEAR1 NEAR2
```

**Run.** *(after ZZ's demo merges)*

| near (km) | Title text (copy it) | Screenshot | What happened |
|---|---|---|---|
| | | `screenshots/depth_near_large.png` | |
| | | `screenshots/depth_near_small.png` | |

**Explain.** *(fill in from the run)* Compare each result with its prediction: was the shell hidden when Δz was well below the gap and visible when Δz was above it? Point to where the patches appear first. Near the edge of the disc, the ray reaches the surface farther from the camera, so *d* and Δz are larger there. Close with the fix the renderer uses at true scale: set the near plane from the distance to the focused body every frame, so near/d² stays small.

## 2. Gamma: naive vs correct (L03 p.30–39)

**Setup.** The planets and moons are drawn by the program's own texture shader (`shading.py`, class `Textured`), not the course `Lit` shader, because `Lit` has no textures. With gamma on, it turns each sRGB texel or colour into linear light with `pow(c, 2.2)`, applies the Lambert diffuse term max(N·L, 0) times the sunlight's inverse-square fall-off, and turns the result back with `pow(c, 1/2.2)`. With gamma off, it lights the sRGB numbers directly. There is no specular term. Key G switches between the two.

**Prediction.** Light adds and scales linearly in physical intensity, but sRGB numbers are not linear: the monitor shows roughly value^2.2.

- **Naive (gamma off):** the diffuse term cos θ is applied to sRGB numbers, so the screen shows about (cos θ)^2.2. The day side will darken too quickly away from the point facing the Sun. The terminator will look hard and the half-lit band too dark.
- **Correct (gamma on):** the lighting happens in linear light and is encoded once at the end. The falloff toward the terminator will look gradual. Mid-tones on the day side will be brighter, and the colours of fully lit areas will look about the same as in naive mode.

**Run.** *(after ZZ's toggle merges)* Use the same view of a planet half lit by the Sun, with no other change between shots: Earth or Jupiter, camera fixed, time paused.

| Mode | Screenshot | What happened |
|---|---|---|
| Naive (G off) | `screenshots/gamma_off.png` | |
| Correct (G on) | `screenshots/gamma_on.png` | |

**Explain.** *(fill in from the run)* Compare the brightness of the same point, halfway between the lit centre and the terminator, in both shots. Explain the difference with the 2.2 power. Say which one is physically right and why.

## Files

- `depth_bits.py`: depth-buffer size on this machine (needs the program's libraries; run it on the recording machine).
- `depth_step.py`: the predictions above, from the data tables and the renderer's catalogue.
- `evidence.log`: what both scripts did (ignored by git).
- `screenshots/`: the four screenshots.
