# The black hole scenario: formulas for the report (ZZ)

Material for ZZ's sections (1 and 6). The Scenarios menu can turn the Sun into a non-rotating black hole of the same mass. Every formula below is used in the running program (`blackhole.py`, `render.py`, `main.py`), and the engine tests in `engine_tests/test_blackhole.py` check each value. All sources were read on 7 December 2026. R is the event horizon radius, D or r the distance from the centre, and the values are for the Sun's mass (GM = 1.32712440018 × 10¹¹ km³/s², c = 299,792.458 km/s).

| Quantity | Formula | Sun's mass | Shown as | Source |
|---|---|---|---|---|
| Event horizon | R = 2GM/c² | 2.953 km | black hole's size; panel | NASA Imagine the Universe, black hole educator guide p. 22 |
| Photon sphere | 1.5 R | 4.430 km | blue ring; panel | NASA APOD 2 July 2013; Nemiroff (1993) |
| Shadow (from far) | R_B = 3√3 R / 2 = 2.598 R | 7.673 km | panel | Nemiroff (1993) |
| Shadow (from D) | δ = arcsin(3√3 R √(1 − R/D) / (2D)) | 68.5° across from 4R | black disc and white ring | Nemiroff (1993), Eq. A5 |
| Clock rate | √(1 − R/r) | 0.866 at 4R | panel, plus the camera clock's lag | Nemiroff (1993), Eq. 1; NASA Space Math, *Black Holes*, Problem 19 |
| Redshift / blueshift | E_obs = √(1 − R/r_emit) / √(1 − R/r_obs) × E_emit | z = 0.1547 at 4R | panel | Nemiroff (1993), Eq. 4; NASA APOD, *Circling the Black Hole* |
| Innermost stable orbit | 3R = 6GM/c² | 8.860 km | orange ring; panel | Darwin (1959): **needs ZZ's approval**; NASA SVS 14576 agrees (3.0R) |
| Tidal stretch | a = 2GMd/r³, d = 2 m | 3.2 × 10⁸ m/s² at 4R | panel | NASA Space Math, *Black Holes*, Problem 24 |
| Hawking temperature | T = ħc³ / (8πGMk_B) | 6.17 × 10⁻⁸ K | panel | Hawking (1975): **needs ZZ's approval**; ħ, k_B from NIST CODATA 2022 |
| Light bending | α ≈ 4GM/(c²r), so β = θ − θE²/θ with θE = √(2R/D) | 81.0° Einstein ring from 4R; 1.75″ at the Sun's edge | bent star map; green ring; panel | NASA Cosmic Times fact cards and 1919 poster |

**Agreement checks.**
- NASA's pages describe the shadow as "roughly twice" the horizon; the exact value used is 2.598, from Nemiroff.
- NASA Space Math's answers use M = 1.9 × 10³⁰ kg and R = 2.8 km. With those inputs the program's formulas reproduce NASA's 0.85 clock rate at 10 km and 507,000 m/s² at 100 km, and the engine tests check this.

**Limits worth stating.**
- The background is bent with the weak-field formula, which is only approximate near the ring.
- The rings are drawn unbent.
- The clock, redshift and stretch values are for a camera held still.
- The camera stays outside 1.6 R, just beyond the photon sphere.

**Figures.** The program shows the formulas step by step: photon sphere, shadow and photon ring, clock, red/blueshift, innermost stable orbit, tidal stretch, Hawking temperature, and light bending. Any of these screenshots can illustrate section 1 or 6.

## References

- NASA Imagine the Universe, *Black Holes* educator guide, p. 22. https://imagine.gsfc.nasa.gov/educators/blackholes/imagine/page22.html
- NASA APOD, 2 July 2013, *Circling a Black Hole at its Photon Sphere* (R. Nemiroff). https://apod.nasa.gov/rjn/apod/ap130702.html
- NASA APOD, *Circling the Black Hole* (R. Nemiroff). https://science.nasa.gov/apod/circling-the-black-hole/
- Nemiroff, R. J. (1993). Visual distortions near a neutron star and black hole. *Am. J. Phys.* 61, 619. Hosted by NASA at https://apod.nasa.gov/htmltest/gifcity/nslens_math.html; arXiv astro-ph/9312003.
- NASA Space Math, *Black Holes* (updated February 2019), Problems 19 and 24. https://nasa.gov/wp-content/uploads/2013/05/black_hole_math.pdf
- NASA Imagine the Universe, Cosmic Times Newton/Einstein fact cards and 1919 poster. https://imagine.gsfc.nasa.gov/educators/programs/cosmictimes/
- NASA Scientific Visualization Studio 13326, 14576 and 14620. https://svs.gsfc.nasa.gov/
- NIST CODATA 2022 recommended values (ħ, k_B, c). https://physics.nist.gov/cuu/pdf/wall_2022.pdf
- **Needs ZZ's approval:** Darwin, C. G. (1959). The gravity field of a particle. *Proc. R. Soc. A* 249, 180. doi:10.1098/rspa.1959.0015
- **Needs ZZ's approval:** Hawking, S. W. (1975). Particle creation by black holes. *Commun. Math. Phys.* 43, 199. doi:10.1007/BF02345020
