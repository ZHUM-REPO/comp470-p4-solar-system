# Integrating Member 3's part (for ZZ and Member 2)

Member 3: Loai Qusay Albalawi (231120297). Files: `sandbox.py`, `trails.py`, `hud.py`.

The sandbox only reaches the simulation through Member 2's physics interface, and it draws its trails, arrows and info panel with its own two small shaders (one in `trails.py`, one in `hud.py`). It does not import or change `common.py`, so none of the `common.py` traps (`lit.draw` state, numpy booleans in `lit.set`) apply to it.

## What ZZ adds to main.py

```python
import glfw
from sandbox import Sandbox

sb = Sandbox(physics, records, START_EPOCH, on_change=on_sandbox_event)

def on_key(window, key, scancode, action, mods):
    if sb.on_key(key, action, mods):
        return
    # ZZ's own keys: G, Z, [ and ]

def on_mouse_button(window, button, action, mods):
    sb.on_mouse_button(button, action, mods, glfw.get_cursor_pos(window))
    # ZZ's camera drag can still use the same events

while not glfw.window_should_close(window):
    sb.frame(real_dt)                     # moves time and calls physics.advance(sim_dt) itself
    target = sb.world[sb.selected]        # focus camera centres on the selected body
    # ZZ draws the Sun, planets, moons and dots here
    sb.draw(view, proj,
            glfw.get_framebuffer_size(window),
            glfw.get_window_size(window),
            ctx)                          # trails, arrows, labels, info panel
    set_title(f"{sb.title_part()} | {depth_step_text}")   # every frame, because set_title is rate-limited
```

`on_sandbox_event(event)` receives a dict, so the scene graph can follow changes:

| `event["type"]` | Other keys | ZZ's scene should |
|---|---|---|
| `"added"` | `index`, `name`, `record`, `state` | add a node for the new body (parent = `record["parent"]`) |
| `"removed"` | `index`, `name`, `parent`, `children` | remove the node and move its children to `parent` |
| `"gm"` | `index`, `name`, `gm` | nothing; listed for logging |

Other things the sandbox gives the rest of the program:

- `sb.selected`: index of the selected body, for the focus camera
- `sb.world`: world positions (km, float64) computed from `physics.local_positions()` and the parent chain, the same rule as `scene.py`
- `sb.rails`: one bool per body (on rails or not)
- `sb.records`: the body list, kept in the same order as the physics

## Conventions the code assumes

Member 2 confirmed conventions 1–5 and 10 on 2026-12-05 and added `local_velocities()`. Member 3's tests pass against `physics.Physics` (`python -m checks.check_with_sandbox <member 3 folder>` on Member 2's branch).

| # | Assumption | Where to change it if we agree on something else |
|---|---|---|
| 1 | `pulls_on(i)` returns a list of `(j, a)` pairs: `j` is the index of a massive body, `a` its pull on body `i` as an acceleration vector in **km/s²**, world axes. A dict `{j: a}` or an `(n, 3)` array also works. | `normalize_pulls` and `PULLS_ARE_KM_S2` in `sandbox.py` |
| 2 | `add_body(record, state)`: `state = (position, velocity)` **relative to the parent**, world axes, km and km/s. It returns the new index, or appends at the end if it returns nothing. | `Sandbox.add_preset` |
| 3 | `remove_body(i)` moves body `i`'s children to its parent, and later indices move down by one (like `list.pop`). | `Sandbox.delete_selected` |
| 4 | `on_rails()` returns one bool per body, or a set or list of indices. | `normalize_rails` |
| 5 | `set_gm(i, gm)` takes GM in km³/s². | `Sandbox.scale_mass` |
| 6 | Record fields (Member 4's `bodies.load_bodies()` uses exactly these) are `name, kind, parent, gm, radius_eq, radius_polar, rotation_h, colour`. Records can be dicts, dataclasses or plain objects. `parent` is the parent's name (an index also works). | `FIELDS` at the top of `sandbox.py` |
| 7 | `view` and `proj` are numpy 4×4 float64 matrices for column vectors (`clip = proj @ view @ p`), and `view` includes the camera translation in km. The sandbox removes the translation itself and uploads camera-relative float32, like `render.py`. | `relative_vp` and `camera_from_view` |
| 8 | `START_EPOCH` is a `datetime` (or ISO text) in TDB. Pass `bodies.START_EPOCH`, not `bodies.START_DATE`, whose " TDB" ending is not ISO text. | `TimeControl` |
| 9 | Keys G, Z, `[` and `]` belong to ZZ, so the sandbox does not use them. | `KEYS` at the top of `sandbox.py` |
| 10 | If the physics can give velocities, `physics.local_velocities()` (optional) makes the speed readout exact. Without it, speed comes from the position change over the last frame, and the panel says "too fast to read" when a body moved more than about 20° in one frame. | `Sandbox.refresh` |

## GL state after `sb.draw`

Depth test on, blending off, depth writes restored to what they were. Trails are depth-tested (planets hide them) but write no depth. Arrows and text are drawn on top. Call `sb.draw` after the bodies so the trails can be hidden behind them.

## Numbers in these files

| Value | Source stored next to it |
|---|---|
| `G_SI = 6.67430e-11` m³ kg⁻¹ s⁻² | NIST CODATA value, read 2026-12-05 |
| `AU_KM = 149597870.7` km | IAU 2012 Resolution B2, read 2026-12-05 |
| `DAY_S`, `JULIAN_YEAR_S` | JPL SSD Astrodynamic Parameters, read 2026-12-05 (not on our source list; ZZ to approve) |
| Preset star: 150 AU start, 20 AU offset, 25 km/s; preset planet at 3 AU | Scenario choices, not measurements (ZZ to approve). Their GM, radius and rotation are copied from the loaded Sun and Jupiter records, so they keep Member 4's sources. |

If Member 4 keeps `G` and the AU in `data/`, `sandbox.py` can import them from there instead.

## The dev harness

`dev/` holds a stand-in physics engine (`fake_physics.py`, leapfrog N-body with simple rails) that follows the interface above, a small test data set with a source for every value (`demo_bodies.json`), a windowed demo and a headless screenshot script. It is for testing Member 3's part before the merge and is not part of the final program. ZZ can delete `dev/` at the final merge, or keep it with the tests.
