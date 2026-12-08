# The black hole scenario: formulas for the report (ZZ)

Material for ZZ's sections (1 and 6). The Scenarios menu can turn the Sun into a non-rotating black hole of the same mass. Every formula below is used in the running program (`blackhole.py` for the formulas, `holeview.py` for each formula's drawing and box text, `render.py`, `ui.py` and `main.py`), and the engine tests in `engine_tests/test_blackhole.py` and `engine_tests/test_holeview.py` check each value and drawing. All sources were read on 7 December 2026 unless a line says otherwise. R is the event horizon radius, D or r the distance from the centre, and the values are for the Sun's mass (GM = 1.32712440018 × 10¹¹ km³/s², c = 299,792.458 km/s).

The program shows the formulas one at a time: with the black hole selected, **Next formula** (or the B key) steps through them, and each step has its own drawing, its value, a short note and its source. The step numbers below are the ones on screen. The scenario looks at the black hole from 12 R (35.4 km).

| Step | Quantity | Formula | Sun's mass | Its own drawing | Source |
|---|---|---|---|---|---|
| 1 | Event horizon | R = 2GM/c² | 2.953 km | the black sphere at that size, outlined in grey, radius marked | NASA Imagine the Universe, black hole educator guide p. 22 |
| 2 | Photon sphere | 1.5 R | 4.430 km | blue wire sphere with arrows where light circles | NASA APOD 2 July 2013; Nemiroff (1993) |
| 3 | Shadow (from far) | R_B = 3√3 R / 2 = 2.598 R | 7.673 km | the black disc grown to the shadow, white ring at its edge, horizon outlined inside | Nemiroff (1993) |
| 3 | Shadow (from D) | δ = arcsin(3√3 R √(1 − R/D) / (2D)) | 23.9° across from 12R; 68.5° from 4R | as above | Nemiroff (1993), Eq. A5 |
| 4 | Clock rate | √(1 − R/r) | 0.957 at 12R; 0.866 at 4R | rings where the rate is 0.5, 0.7, 0.8 and 0.9 (at 1.33, 1.96, 2.78 and 5.26 R); a far-away clock beside the camera's clock | Nemiroff (1993), Eq. 1; NASA Space Math, *Black Holes*, Problem 19 |
| 5 | Redshift / blueshift | E_obs = √(1 − R/r_emit) / √(1 − R/r_obs) × E_emit | z = 0.0445 at 12R; 0.1547 at 4R | a red wave leaving and stretching, a blue wave arriving and squeezed, marked with √(1 − R/r) | Nemiroff (1993), Eq. 4; NASA APOD, *Circling the Black Hole* |
| 6 | Innermost stable orbit | 3R = 6GM/c² | 8.860 km | orange ring with the inside shaded | Darwin (1959): **needs ZZ's approval**; NASA SVS 14576 agrees (3.0R) |
| 7 | Tidal stretch | a = 2GMd/r³, d = 2 m | 2.6 × 10⁹ m/s² at 2R; 3.2 × 10⁸ m/s² at 4R | double arrows on a 2 m body at 2, 2.5, 3, 3.5 and 4 R, to scale with each other | NASA Space Math, *Black Holes*, Problem 24 |
| 8 | Hawking temperature | T = ħc³ / (8πGMk_B) | 6.17 × 10⁻⁸ K | wavy rays (a diagram); a temperature scale beside Earth's average (288 K) and the Sun's surface (5,772 K) | Hawking (1975): **needs ZZ's approval**; ħ, k_B from NIST CODATA 2022; NASA Earth and Sun fact sheets (read 6 December 2026) |
| 9 | Light bending | α ≈ 4GM/(c²r), so β = θ − θE²/θ with θE = √(2R/D) | 46.8° Einstein ring from 12R; 81.0° from 4R; 1.75″ at the Sun's edge | bent star map with the green Einstein ring | NASA Cosmic Times fact cards and 1919 poster |

Before step 1 the box shows **all nine together**: the shadow, the bent sky and four rings (photon sphere, innermost stable orbit, photon ring, Einstein ring), with every number in the body panel.

**Agreement checks.**
- NASA's pages describe the shadow as "roughly twice" the horizon; the exact value used is 2.598, from Nemiroff.
- NASA Space Math's answers use M = 1.9 × 10³⁰ kg and R = 2.8 km. With those inputs the program's formulas reproduce NASA's 0.85 clock rate at 10 km and 507,000 m/s² at 100 km, and the engine tests check this.

**Limits worth stating.**
- The background is bent with the weak-field formula, which is only approximate near the ring.
- The rings and drawings are placed unbent.
- The clock, redshift and stretch values are for a camera held still.
- The one-formula steps are teaching pictures: only step 9 bends the sky and only step 3 grows the black disc; the waves of step 5 use the wavelength a still observer would measure at each radius, laid out along the radius; the arrows of step 7 are to scale with each other, not with the scene; the rays of step 8 are a diagram.
- The camera stays outside 1.6 R, just beyond the photon sphere.

**Figures.** One screenshot per step (all nine together, then steps 1 to 9) can illustrate section 1 or 6: each shows one formula alone, so the ten pictures are easy to tell apart.

## References

- NASA Imagine the Universe, *Black Holes* educator guide, p. 22. https://imagine.gsfc.nasa.gov/educators/blackholes/imagine/page22.html
- NASA APOD, 2 July 2013, *Circling a Black Hole at its Photon Sphere* (R. Nemiroff). https://apod.nasa.gov/rjn/apod/ap130702.html
- NASA APOD, *Circling the Black Hole* (R. Nemiroff). https://science.nasa.gov/apod/circling-the-black-hole/
- Nemiroff, R. J. (1993). Visual distortions near a neutron star and black hole. *Am. J. Phys.* 61, 619. Hosted by NASA at https://apod.nasa.gov/htmltest/gifcity/nslens_math.html; arXiv astro-ph/9312003.
- NASA Space Math, *Black Holes* (updated February 2019), Problems 19 and 24. https://nasa.gov/wp-content/uploads/2013/05/black_hole_math.pdf
- NASA Imagine the Universe, Cosmic Times Newton/Einstein fact cards and 1919 poster. https://imagine.gsfc.nasa.gov/educators/programs/cosmictimes/
- NASA Scientific Visualization Studio 13326, 14576 and 14620. https://svs.gsfc.nasa.gov/
- NIST CODATA 2022 recommended values (ħ, k_B, c). https://physics.nist.gov/cuu/pdf/wall_2022.pdf
- NASA NSSDCA, Earth Fact Sheet and Sun Fact Sheet (the two temperatures on the scale of step 8; read 6 December 2026). https://nssdc.gsfc.nasa.gov/planetary/factsheet/
- **Needs ZZ's approval:** Darwin, C. G. (1959). The gravity field of a particle. *Proc. R. Soc. A* 249, 180. doi:10.1098/rspa.1959.0015
- **Needs ZZ's approval:** Hawking, S. W. (1975). Particle creation by black holes. *Commun. Math. Phys.* 43, 199. doi:10.1007/BF02345020
