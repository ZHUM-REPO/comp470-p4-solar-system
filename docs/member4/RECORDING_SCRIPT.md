# 3-minute recording script — draft for the group to agree

Member 4 records the screen once everything is merged, on the machine checked with `evidence/depth_bits.py`. Each part is shown by its owner's feature and narrated by its owner, so every member presents their own part. The timings add up to 3:00.

**Before recording:** start the program fresh (it opens on the Sun from about 80 AU at 2025-01-01, real time) and pause with the time bar's pause button. Set the window to 1920 × 1080 with the title bar visible. Close every other window. Do one practice run with a stopwatch.

| Time | On screen | Narration | Who |
|---|---|---|---|
| 0:00–0:15 | Whole solar system at true scale, every planet and asteroid a round icon on its orbit ring, the Sun glowing in the middle; zoom toward the inner planets | "The real solar system at true scale on 1 January 2025: 475 bodies, every one moved by gravity." | ZZ |
| 0:15–0:40 | Double-click Earth: the camera flies there and the real sphere appears; orbit around it; Sun's light gives a day and night side | "Double-clicking a body flies the camera to it. The Sun is an emissive sphere and the point light at its centre; the scene graph passes only translation from parent to child." | ZZ |
| 0:40–1:00 | Press G twice on a half-lit planet, holding each state for 3 s | "Naive lighting on sRGB values darkens too fast toward the terminator; gamma-correct lighting works in linear light." | ZZ (Member 4's evidence) |
| 1:00–1:25 | Press Z; halve the near plane with `[` until the hidden sphere z-fights, with the title's depth step visible; double it with `]` until it is clean | "Inside Earth is a hidden sphere the size of its core, 2,900 km below the surface. When one depth step, d² over near times 2²⁴, grows past that gap, the depth test can no longer separate the two." | ZZ / Member 4 |
| 1:25–1:45 | In the time bar: pause and play, faster up to 1 day/s (the readout shows "1 day/s (×86,400)"), then click Restart twice: the date, every body and the view go back to 1 January 2025 | "Leapfrog is time-reversible: our checks run every body ten years forward and back, and each returns within half a metre. Restart puts the whole system back where it started." | Member 3 / Member 2 |
| 1:45–2:00 | Select Io (Tab or click); click faster until the body panel says "on rails"; click slower until it says "N-body" again | "Moons too fast for the time step follow their exact two-body ellipse, with no jump, and return to N-body when time slows." | Member 2 |
| 2:00–2:20 | Select Jupiter; T for its system's trails; click Mass ×10 in the body panel; watch its moons' orbits react | "Changing Jupiter's mass changes the pull on its moons immediately." | Member 3 |
| 2:20–2:40 | Select Earth; T again for all trails; the gravity arrows and the newton values in the body panel | "Each arrow is one body's pull on Earth, drawn on a log scale because the pulls differ by many powers of ten; the panel lists them in newtons." | Member 3 |
| 2:40–3:00 | Press U to show the small moons, then the body panel of a moon with no measured size ("size not measured (drawn as an icon)") and of a massless one ("feels gravity, does not pull"); end on the whole system | "Every number comes from NASA and JPL, with its source stored beside it. Bodies without a measured size stay icons, and bodies without a published mass feel gravity but do not pull." | Member 4 |

**Keys changed by ZZ on 8 December 2026:** one click now selects a body and turns the camera to it without moving it, and a double-click flies to the body, so the 0:15 step double-clicks Earth; small moons moved from S to U when W A S D became free roam. The 1:25 narration gives the return distance from the physics checks run on 8 December 2026.

**After recording:** check the length (2:50–3:00), that the title text is readable, and that there is no personal information on screen. Export as MP4.
