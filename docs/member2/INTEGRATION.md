# Integrating Member 2's part: physics

Member 2: Yazan. Files: `kepler.py`, `physics.py`, `checks/`. Only numpy and the standard library; nothing in `common.py` is used or changed.

## What ZZ adds to main.py

```python
from physics import Physics

records, states = load_bodies()        # Member 4's bodies.py
physics = Physics(records, states)     # bodies keep this order everywhere
sb = Sandbox(physics, records, START_EPOCH, on_change=on_sandbox_event)

while running:
    sb.frame(real_dt)                  # Member 3's sandbox calls physics.advance(sim_dt)
    local = physics.local_positions()  # scene.py: world = parent's world + local
```

Without Member 3's sandbox, call `physics.advance(sim_dt)` once per frame instead.

## Inputs

- **records**: dicts, dataclasses or plain objects. Physics reads only `name` (unique), `parent` (the parent's name, or an index; empty for the Sun) and `gm` (km³/s²; empty or `None` = massless). Exactly one body has no parent.
- **states**: one `(position, velocity)` per record, **relative to the parent**, in **world axes** (world = ecliptic `(x, z, −y)`), km and km/s, float64. The Sun's state is relative to the solar-system barycentre, so the Sun moves as it really does.

## The interface

| Call | Returns / does |
|---|---|
| `Physics(records, states)` | Builds the simulation. Optional: `max_substep` (s), `max_substeps`, `rails` (False turns rails off). |
| `advance(dt)` | Moves time by `dt` seconds. Negative `dt` runs time backwards and retraces the path. |
| `local_positions()` | `(n, 3)` float64 array, km, each body relative to its parent, world axes. |
| `local_velocities()` | Same, km/s. Bodies on rails give their exact ellipse velocity. |
| `on_rails()` | List of Python `bool`, one per body. |
| `set_gm(i, gm)` | GM in km³/s². The next step and `pulls_on` use it at once. |
| `add_body(record, state)` | `state` as above, relative to `record["parent"]`. Appends the body and returns its index. |
| `remove_body(i)` | Like `list.pop(i)`: later indices move down by one. The body's children move to its parent and keep their world position and velocity. The Sun cannot be removed. |
| `pulls_on(i)` | List of `(j, a)` for every massive body `j ≠ i`: `a` is `j`'s pull on `i` as an acceleration in km/s², world axes. Force in newtons = `a × 1000 × GM_i / G`. |
| `world_positions()`, `world_velocities()` | Helpers: positions and velocities relative to the barycentre. |
| `energy()` | Total energy × G (km⁵/s⁴), for the checks. |
| `names`, `gm` | The body names and GM array, kept in the same order as the records (Member 3's tests read them). |

`checks/check_interface.py` tests each row of this table.

## How it moves the bodies

- **N-body leapfrog (kick-drift-kick).** States are stored relative to each parent; each step uses the body's acceleration minus its parent's, which gives the same motion as stepping world positions but keeps moons precise far from the Sun.
- **Massive and massless.** Only bodies with a GM pull; every body feels them.
- **Sub-steps.** Each frame's `dt` is cut into sub-steps of at most `MAX_SUBSTEP_S` = 3600 s, and at most `MAX_SUBSTEPS` = 32 per frame (both in `physics.py`).
- **Rails.** A body goes on rails when its orbit would get fewer than 100 sub-steps per revolution and returns when it would get at least 120 (the margin stops flicker). A body without mass uses 300 and 360 (`MASSLESS_RAILS_ON_STEPS`, `MASSLESS_RAILS_OFF_STEPS`), because it pulls nothing. On rails it follows the exact two-body ellipse around its parent from its own state at that moment, so it never jumps. A body on rails stops pulling others; its GM is added to its parent's for every other body. Moons of a body on rails go on rails with it. A moon that is no longer bound to that body (the Moon, for example, once the Sun's mass has been doubled and it has been pulled off Earth) does not ride its open path away from it: while its parent is on rails it follows the two-body orbit around the nearest body up the tree that it is still bound to, or around the top body if it is bound to none (`Physics._escaped`; `Physics.adrift` maps each such body to the one it follows; added by ZZ on 8 December 2026).

## Speed

On a test system the size of the full catalogue (250 bodies, 50 massive), physics takes about 2 ms per frame at 1 day/s and at most about 9 ms at any speed (`checks/RESULTS.md`). If the final program is too slow, lower `MAX_SUBSTEPS`: more bodies go on rails at high speeds, and the frame gets cheaper.

## Running the checks

```bash
python -m checks.run_all
```

This takes about a minute and writes `checks/RESULTS.md`, with a log in `checks/checks.log`. Before the merge, point it at Member 3's branch with `--sandbox <folder>` to run their tests against the real physics.

## For the group

- **ZZ**: the checks count time in days of 86,400 s (`check_data.json`, `day_s`). This is the same value Member 3 asked about. Approved by ZZ on 6 December 2026.
- **Member 2**: two fixes by ZZ on 8 December 2026 for you to look over, found with the "Twice the Sun's mass" scenario. (1) `kepler.propagate`: on a strongly hyperbolic path far from a small mass, Newton's method crept towards the answer and stopped after 200 steps far short of it, so the position came out wrong by many orders of magnitude. Such cases are now finished by bisection (`kepler.bisect`), and a value that overflows counts as past the answer. Orbits that already converged take exactly the same steps as before, and `checks/RESULTS.md` keeps every number. (2) `Physics.advance`: the rule above for a moon that has left its planet. Before, such a moon rode a hyperbola away from its planet at tens of km/s while the planet was on rails, and the program stopped when its position was no longer a finite number. Tests: `engine_tests/test_escapes.py`.
- **Member 2**: speed changes by ZZ on 8 December 2026 for you to look over. (1) `kepler.propagate`: a Newton step that lands exactly on the edge of the bracket now counts as inside it. It lands there once it has converged to the last digit, and before it was refused, so bisection ran about 40 more halvings. The bracket-doubling loop is skipped when no path is unbound. (2) `Physics.advance` keeps the last acceleration of a frame and starts the next frame from it when nothing changed in between (the same bodies off rails, the same GM and the same positions), so the first half-kick no longer works the pulls out again. (3) `_gm_effective` and `pulls_on` use numpy instead of Python loops. All checks pass, and `checks/RESULTS.md` was run again: the worst return error at 10 years/s went from 5.99e-02 to 4.29e-04 km and the hyperbola return error from 2.1e-08 to 2.7e-09, and physics time per frame at 1 day/s went from 3.3 to 0.5 ms on the machine that ran the checks.
- **ZZ**: `remove_body` shifts later indices down by one. `scene.py` should do the same, or the scene and the physics will name different bodies. Done: `Scene.remove` shifts indices the same way.
- **Member 4 and ZZ**: NASA's Planetary Fact Sheet "Orbital Period" is the **tropical** period for the planets, according to its own notes page. The simulation gives **sidereal** periods, so the checks compare the planets with JPL's sidereal periods (Planetary Physical Parameters, on our source list) and show NASA's values beside them. The Moon's fact-sheet period is sidereal and is used directly. Approved by ZZ on 6 December 2026.
- **Member 4**: `checks/check_data.json` holds Horizons states for 2025-01-01 TDB, used only by the checks. Once `bodies.py` exists, the program uses your tables, and the checks can switch to the agreed start date.
