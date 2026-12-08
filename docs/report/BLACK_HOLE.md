# The black hole scenario: light bending, for the report (ZZ)

Material for ZZ's sections (1 and 6). The Scenarios menu can turn the Sun into a non-rotating black hole of the same mass. The program shows one piece of physics for it: its gravity bends the light of the stars behind it. Both formulas below are used in the running program (`blackhole.py` for the formulas, `sky.py` for the bent star map, `holeview.py` for the ring and the box text, `render.py`, `ui.py` and `main.py`), and the engine tests in `engine_tests/test_blackhole.py` and `engine_tests/test_holeview.py` check them. The sources were read on 7 December 2026 unless a line says otherwise. The values are for the Sun's mass (GM = 1.32712440018 × 10¹¹ km³/s², c = 299,792.458 km/s).

| Quantity | Formula | Sun's mass | Shown as | Source |
|---|---|---|---|---|
| Event horizon (the black hole's size) | R = 2GM/c² | 2.953 km | the black sphere, outlined in grey | NASA Imagine the Universe, black hole educator guide p. 22 |
| Light bending | α ≈ 4GM/(c²r) = 2R/r for light passing at closest distance r | 1.75″ at the Sun's edge (r = 695,700 km) | the bent star map | NASA Imagine the Universe, Cosmic Times Newton/Einstein fact cards and 1919 poster |

**From the bending formula to the picture.** A star far behind the black hole, seen at an angle θ from a distance D, has light that passed at r ≈ Dθ, so it is really at the angle

β = θ − α = θ − θE²/θ, with θE = √(2R/D).

The sky shader reads the star map at β for every pixel at θ. A star exactly behind the black hole (β = 0) is seen at θ = θE in every direction, which is the **Einstein ring**; inside the ring β is negative, so that part of the sky is upside down.

| Seen from | Einstein ring, 2θE |
|---|---|
| 47.3 km (16 R, where the scenario starts) | 40.5° across |
| 11.8 km (4 R) | 81.0° across |

**On screen.** The scenario looks at the black hole from 16 R, so the whole ring fits in the default window. The ring is drawn in green and labelled, the horizon is outlined in grey, and a **Light bending** box gives the formula, the ring's width (in arcminutes or arcseconds once it is under a degree), and R and D for where the camera is. The label is left out where a panel would cover it, and if the black hole grows past the camera (its mass can be raised with M), the camera moves back to 1.2 R, the closest it goes.

**Agreement checks.**
- For the Sun's mass and radius the formula gives 1.75″ for starlight grazing the Sun's edge, the value NASA gives (Cosmic Times 1919 poster). An engine test checks it.
- NASA's Scientific Visualization Studio shows the same Einstein ring, with an inverted view of the sky inside it, for an isolated black hole (SVS 14620).

**Limits worth stating.**
- The bending formula is the weak-field one, so it is only approximate close to the black hole.
- Only the background stars are bent, not the planets and moons.
- The black sphere is the event horizon at its own size. NASA's visualisations show a wider dark shadow around a real black hole, "roughly twice the size of the event horizon" (SVS 13326, read 8 December 2026); the program does not draw it.
- There is no glowing disc of gas.

**Figure.** One screenshot of the scenario (the bent sky, the green Einstein ring and the Light bending box) can illustrate section 1 or 6.

## References

- NASA Imagine the Universe, *Black Holes* educator guide, p. 22. https://imagine.gsfc.nasa.gov/educators/blackholes/imagine/page22.html
- NASA Imagine the Universe, Cosmic Times Newton/Einstein fact cards and 1919 poster. https://imagine.gsfc.nasa.gov/educators/programs/cosmictimes/
- NASA Scientific Visualization Studio 13326 and 14620. https://svs.gsfc.nasa.gov/
- NIST CODATA, speed of light in vacuum. https://physics.nist.gov/cgi-bin/cuu/Value?c
