# Member 3: sandbox controls, gravity display, trails and info panel

**Author:** Loai Qusay Albalawi (231120297)

## What this adds

- `sandbox.py`:
  - time controls: pause, faster or slower over 10 speeds, reverse; date (TDB) and speed in the title
  - selection by click (nearest dot within 14 px, not triggered by drags), Tab, Backspace and Home, with labels for the selected system
  - mass ×10 / ÷10 through `set_gm`
  - delete, which re-parents moons
  - presets F1 (Sun-mass star flyby) and F2 (Jupiter-mass planet at 3 AU)
  - gravity values: newtons, or m/s² for massless bodies
  - log-scale gravity arrows
- `trails.py`: fading trails kept relative to each body's parent, and the line/triangle shader.
- `hud.py`: info panel drawn with a Pillow glyph atlas and its own shader. If it cannot start, the information goes to the title bar and console.
- `tests/`: 56 tests, including the project rules (no comments or docstrings, logging in every file, only the allowed libraries).
- `dev/`: stand-in physics with the agreed interface and a sourced 6-body data set, so this part runs before the merge.
- `docs/member3/`: controls list for the README, report section with figures, integration notes.

`common.py` is not imported or changed.

## How to check it

```bash
python -m unittest discover -s tests
python dev/demo_member3.py
```

## Needs a decision before the merge

See `docs/member3/INTEGRATION.md`, "Conventions the code assumes". The main ones:

1. **Member 2:** `pulls_on(i)` returns `(j, acceleration in km/s²)` pairs.
2. **Member 2:** `add_body(record, state)` takes a parent-relative `(pos, vel)` in world axes.
3. **Member 2:** `remove_body(i)` shifts later indices down by one.
4. **ZZ:** approve the preset scenario numbers, and the day and Julian-year values from JPL's astrodynamic parameters page (not on our source list).
5. **ZZ:** the key map avoids G, Z, `[` and `]`.

## Screenshots (dev harness)

![Earth](img/earth_arrows_trails.png)
![Jupiter x10](img/jupiter_mass_x10_io_on_rails.png)
