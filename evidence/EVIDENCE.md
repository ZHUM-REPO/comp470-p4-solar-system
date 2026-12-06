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

**Setup.** Earth's equatorial radius is 6378.137 km (`data/sun_planets.csv`, NASA Earth fact sheet). The proposal puts the hidden inner shell at 0.995 of the radius, so it sits **31.89 km** below the surface. If ZZ's code uses another fraction, rerun the script with `--shell`.

A 24-bit depth buffer stores 2²⁴ steps between the near and far planes. With a perspective projection most of them are spent close to the near plane. At distance *d* one step covers about

  Δz ≈ d² / (near · 2²⁴)

of depth (L05 p.25). Two surfaces closer together than Δz fall into the same depth value. The depth test (L03 p.14–29) can then no longer tell which is in front, so pixels flicker between the two: **z-fighting**.

**Prediction.** For the camera 2 Earth radii above the surface (d = 12,756 km), from `python evidence/depth_step.py`:

| near (km) | Depth step Δz (km) | Δz / gap | Prediction |
|---|---|---|---|
| 4 | 2.43 | 0.08 | Clean: only Earth's blue surface shows, because one step is far smaller than the 31.9 km gap. |
| 1/64 ≈ 0.0156 | 621 | 19.5 | Z-fighting: patches of the inner shell's colour show through, shifting as the camera moves. |

The boundary is near = d²/(gap · 2²⁴) = **0.30 km** at this distance. Halving the near plane doubles the step, and moving twice as far quadruples it. Only near/d² matters.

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

**Setup.** The course shader (`common.py`, `Lit`) has a `gamma` switch. With gamma on, it turns each sRGB colour into linear light with `pow(c, 2.2)`, does the Blinn-Phong lighting, and turns the result back with `pow(c, 1/2.2)`. With gamma off, it lights the sRGB numbers directly. Key G switches between the two.

**Prediction.** Light adds and scales linearly in physical intensity, but sRGB numbers are not linear: the monitor shows roughly value^2.2.

- **Naive (gamma off):** the diffuse term cos θ is applied to sRGB numbers, so the screen shows about (cos θ)^2.2. The day side will darken too quickly away from the point facing the Sun. The terminator will look hard, the half-lit band too dark, and highlights small and harsh.
- **Correct (gamma on):** the lighting happens in linear light and is encoded once at the end. The falloff toward the terminator will look gradual. Mid-tones on the day side will be brighter, and the colours of fully lit areas will look about the same as in naive mode.

**Run.** *(after ZZ's toggle merges)* Use the same view of a planet half lit by the Sun, with no other change between shots: Earth or Jupiter, camera fixed, time paused.

| Mode | Screenshot | What happened |
|---|---|---|
| Naive (G off) | `screenshots/gamma_off.png` | |
| Correct (G on) | `screenshots/gamma_on.png` | |

**Explain.** *(fill in from the run)* Compare the brightness of the same point, halfway between the lit centre and the terminator, in both shots. Explain the difference with the 2.2 power. Say which one is physically right and why.

## Files

- `depth_bits.py`: depth-buffer size on this machine (needs the program's libraries; run it on the recording machine).
- `depth_step.py`: the predictions above, from the data tables.
- `evidence.log`: what both scripts did (ignored by git).
- `screenshots/`: the four screenshots.
