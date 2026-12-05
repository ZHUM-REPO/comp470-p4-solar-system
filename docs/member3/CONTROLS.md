# Controls (sandbox and display)

This is the controls list for the README. Member 4 can paste it into the README's controls section. ZZ's keys (G for gamma, Z and [ / ] for the depth demo, and the camera mouse controls) go in the same table once they are final.

| Key / mouse | What it does |
|---|---|
| Left click | Select the nearest body (dot) on screen. A drag of more than 4 pixels does not count as a click, so it is still free for rotating the camera. |
| Tab / Shift+Tab | Select the next / previous body |
| Backspace | Select the parent of the selected body (moon → planet → Sun) |
| Home | Select the Sun |
| Space | Pause / resume time |
| `.` or `+` | Time faster (1 s, 1 min, 10 min, 1 h, 6 h, 1 day, 1 week, 30 days, 1 year, 10 years per real second) |
| `,` or `-` | Time slower |
| R | Reverse time (the simulation runs backwards and retraces its path) |
| M | Multiply the selected body's mass by 10 |
| Shift+M | Divide the selected body's mass by 10 |
| Delete or X | Delete the selected body (its moons move to its parent) |
| F1 | Add a Sun-mass star that passes through the solar system |
| F2 | Add a Jupiter-mass planet on a circular orbit at 3 AU |
| T | Orbit trails: off / selected system / all bodies |
| A | Gravity arrows on / off |
| I | Info panel on / off |
| H | Show / hide the controls list on screen |

What is on screen:

- **Info panel (top left):** the selected body's name, parent, mass, GM, size, rotation period, speed and distance relative to its parent, whether it moves by N-body gravity or "on rails", and the pull of every massive body on it, strongest first. Forces are in newtons. A massless body (no published mass) shows accelerations in m/s² instead.
- **Status bar (bottom left):** simulated date (TDB), time speed and direction, how many bodies are on rails, and the trail and arrow settings.
- **Arrows:** one arrow per massive body pulling on the selected body, coloured like that body. Arrow length is on a log scale: each tenfold weaker pull draws the arrow 10% of the longest arrow shorter.
- **Labels:** names of the selected body's system: the body, its parent, its 12 largest moons and, if there are 12 or fewer, its siblings.
- **Window title:** date, speed, selected body and the on-rails count, followed by ZZ's depth-step readout.
