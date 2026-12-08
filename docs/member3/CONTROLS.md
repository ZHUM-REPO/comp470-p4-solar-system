# Controls (sandbox and display)

This is the controls list for the README. Member 4 can paste it into the README's controls section. ZZ's keys (G for gamma, Z and [ / ] for the depth demo, and the camera mouse controls) go in the same table once they are final.

| Key / mouse | What it does |
|---|---|
| Left click | Select the nearest body on screen, among the bodies that are drawn (changed by ZZ on 6 December 2026). A drag of more than 4 pixels does not count as a click, so it is still free for rotating the camera. Since 8 December 2026 the camera stays where it is and turns to the body (ZZ's `main.py`). |
| Tab / Shift+Tab | Select the next / previous body |
| Backspace | Select the parent of the selected body (moon → planet → Sun) |
| Home | Select the Sun |
| Space | Pause / resume time |
| `.` or `+` | Time faster, in steps of 1, 2, 5, 10, 30 s/s, 1, 2, 5, 10, 30 min/s, 1, 2, 5, 10 h/s, 1, 2, 5 days/s, 1, 2 weeks/s, 1, 2, 5 months/s and 1, 2, 5, 10 years/s (changed by ZZ on 6 December 2026; it was ten steps from 1 s/s to 10 years/s) |
| `,` or `-` | Time slower |
| M | Multiply the selected body's mass by 10 |
| Shift+M | Divide the selected body's mass by 10 |
| Delete or X | Delete the selected body (its moons move to its parent) |
| T | Orbit trails: off / selected system / all bodies |
| V | Gravity arrows on / off; they show only once you zoom in on the selected body (changed by ZZ on 6 December 2026). The key was A until 8 December 2026, when ZZ's free-roam camera took W A S D |
| I | Body panel (formerly the info panel) on / off |
| H | Show / hide the controls list on screen |

What is on screen:

- **Body panel (right; the info panel's lines, drawn by ZZ's `ui.py` with mass and delete buttons since 6 December 2026):** the selected body's name, parent, mass, GM, size, rotation period, speed and distance relative to its parent, whether it moves by N-body gravity or "on rails", and the pull of every massive body on it, strongest first. Forces are in newtons. A massless body (no published mass) shows accelerations in m/s² instead.
- **Status bar (bottom left):** how many bodies are on rails, the trail and arrow settings, and short messages. The date and speed moved to ZZ's time bar at the top on 6 December 2026.
- **Arrows:** one arrow per massive body pulling on the selected body, coloured like that body. Arrow length is on a log scale: each tenfold weaker pull draws the arrow 10% of the longest arrow shorter. Since 6 December 2026 (see below) they show only when you are zoomed in, and they are small and half transparent.
- **Labels:** names of the selected body's system: the body, its parent, its 12 largest moons and, if there are 12 or fewer, its siblings; since 6 December 2026 also the Sun, every planet and every asteroid, only for bodies the renderer drew, and never two overlapping (see below). All labels share one soft white colour and are partly see-through; the selected body's is marked ▸ and is more opaque.
- **Window title:** date, speed, selected body and the on-rails count, followed by ZZ's depth-step readout.

## Changes by ZZ (6 December 2026)

ZZ asked for a Universe Sandbox-style time bar and body panel, a real-time start and finer speed steps, and made these changes to this part:

- **Speeds (`sandbox.py`):** `SPEED_UNITS` builds `SPEEDS` in steps of 1-2-5 per unit, from 1 s/s to 10 years/s (26 steps; a month is 1/12 of the 365.25-day year). `DEFAULT_SPEED` was 1 day/s, then 1 s/s (real time) from 6 December, and is 1 day/s again since 7 December, when ZZ asked for it. `rate_text()` shows the speed with its multiplier, e.g. "2 days/s (×172,800)", and `speed_text()` adds "paused, " in front when paused. `speed_index(label)` finds a speed by its label. `date_text(seconds=True)` adds the seconds.
- **Panels:** with `ui_panels` on (set by `main.py`), the info panel and the date line are drawn by ZZ's `ui.py` instead (time bar at the top, body panel at the right, with clickable buttons). Off, everything looks as before.
- **`hud.py`:** `Hud.draw_rows()` draws ready-made rectangles and text, so `ui.py` uses this module's glyph atlas and shader.
- **Tests:** `make()` in `tests/test_sandbox.py` sets 1 day/s explicitly, so the existing time tests keep their meaning; new tests cover the real-time default, the speed steps, the multiplier text and the `ui_panels` switch.

Later the same day ZZ asked that no name or dot be shown without a body behind it, for small, dim gravity arrows that show only when zoomed in, and for see-through names in one colour. These changes followed:

- **Drawn bodies only (`sandbox.py`):** `main.py` sets `drawn`, one flag per body, from the renderer each frame: true for a body drawn as a sphere or an icon and not hidden behind a nearer sphere. `labels()` and `pick()` skip the others, so a label never floats over empty space and a click cannot select a body that is not drawn. With `drawn` unset, or of the wrong length, every body counts as drawn, as before.
- **Labels (`sandbox.py`):** after the selected body's system, the Sun, the planets and the asteroids are label candidates too (`ALWAYS_LABELLED`). A label whose box would overlap one already placed is left out; the selected body's label is placed first, then the system's in the old order. `label_size()` takes the box from the HUD's glyph atlas, or 9 × 18 pixels a character before the HUD starts.
- **`hud.py`:** the panel's size line for a body with no measured size now ends "(drawn as an icon)", as the renderer draws round icons instead of square dots.
- **Help list (`sandbox.py`):** the Left click row says "select the nearest body (icon or sphere) on screen", and the A row adds "(they show once you zoom in)".
- **Gravity arrows (`sandbox.py`):** ZZ asked for smaller, dimmer arrows that show only when you zoom in. `arrow_geometry()` now measures the selected body's radius on screen (`arrow_scale()`; a body with no measured size counts as 0.5% of its distance to its parent, at least 250 km). Below 16 pixels (`ARROW_SHOW_PX`) there are no arrows and the status bar says "arrows: on, zoom in to see them"; they fade in up to 40 pixels (`ARROW_FULL_PX`). The longest arrow is the body's radius on screen, at least 20 pixels and at most 12% of the window height (it was 30% of the camera's distance to the surface), the shaft is 2.4 pixels wide, and the opacity is 0.55 instead of 0.95 (`arrow_mesh()` takes an `alpha`). Pixel sizes follow the screen scale that `main.py` sets in `ui_scale`.
- **Label colour (`sandbox.py`, `hud.py`):** ZZ asked for more transparent names that all share one colour. `labels()` gives every label `LABEL_COLOUR` (0.86, 0.89, 0.94) with opacity `LABEL_ALPHA` 0.6, or `LABEL_SELECTED_ALPHA` 0.9 for the selected body, which keeps its ▸ (it was yellow, and the others took their body's colour at full opacity). `hud.layout()` reads a fourth colour value as the label's opacity and draws the box behind it at `LABEL_BOX_ALPHA` 0.25 times that (it was 0.45); a label with three colour values stays opaque, as before.
- **Tests:** `DrawnFilterTests` in `tests/test_sandbox.py` cover the drawn filter for labels and clicks, the overlap rule and labels for planets outside the selected system. In `GravityTests`, the arrow direction test now uses a camera close enough for arrows, and new tests cover the wait for the zoom, the fade-in, the size limits, the opacity and a body with no measured size. `test_every_label_has_the_same_colour_and_is_see_through` and `test_label_alpha_reaches_the_text_and_its_box` (in `tests/test_trails_hud.py`) cover the label colour.

ZZ then asked for more facts about the Sun when it is clicked. The facts live in ZZ's `facts.py` and `ui.py`, and the Sun's longer panel needed one change here:

- **`hud.py`:** `block_rect(atlas, lines, anchor, width, height)` gives the box a text block is drawn in, and `layout()` now uses it (the boxes are the same as before). ZZ's body panel calls it to stop above the status box in the bottom left when the two would share columns, as they do in the 1100 × 750 start window, instead of covering the end of the status lines.
- **Tests:** `test_block_rect_is_the_box_layout_draws` in `tests/test_trails_hud.py` checks that the box matches what `layout()` draws for every anchor.

ZZ then asked for R and the time bar's Reverse button to restart the whole simulation from the beginning, and for running time backwards to be taken out:

- **R (`sandbox.py`):** R is no longer a sandbox key: it left `KEYS`, `HELP` and `on_key()`. ZZ's `main.py` now handles R and the Restart button, which put everything back as at launch after a second press within 3 s. `TimeControl.reverse()` stays, because Member 4's data check calls it.
- **Tests:** `test_reverse_runs_backwards_and_retraces` and `test_speed_text_shows_unit_and_multiplier` call `time.reverse()` directly, and the first also checks that the sandbox no longer takes R.

On 7 December ZZ asked for the program to start at 1 day/s and asked whether the repeated trail lines in the log were intended. These changes followed:

- **Start speed (`sandbox.py`):** `DEFAULT_SPEED` is the index of "1 day" in `SPEEDS`.
- **Trail log (`trails.py`):** a body whose trail is cleared because it moved more than half its distance to its parent in one frame is logged once, in one line per frame that lists the bodies newly cleared, and not again until it has drawn normally for `TRAIL_CALM_FRAMES` (120) frames. Before, frame-time jitter let a fast moon's trail draw for a frame and clear again, so the same line came back every few frames for dozens of moons. Clearing the trail itself is unchanged and intended: at those speeds such a moon goes round its planet several times a second.
- **Tests:** `test_default_speed_is_one_day_per_second` replaces the real-time default test in `tests/test_sandbox.py`, and `test_a_too_fast_body_is_logged_once_while_its_steps_flicker` in `tests/test_trails_hud.py` covers the log.

Later on 7 December ZZ asked for a Scenarios menu at the top left, with what-if scenarios (the Sun becomes a black hole, Jupiter becomes a second Sun, the Sun vanishes, twice the Sun's mass) and Member 3's two presets back. These changes followed:

- **Presets back (`sandbox.py`):** Member 3's `PRESETS` (a Sun-mass star passing through, a Jupiter-mass planet at 3 AU), their constants (`STAR_START_AU`, `STAR_OFFSET_AU`, `STAR_SPEED_KM_S`, `NEW_PLANET_ORBIT_AU`, `PRESET_SPACING_DEG`, `PRESET_CLEARANCE_KM`, `PRESET_TRIES`, `PRESET_SOURCE`) and `unique_name()`, `preset_state()`, `clear_start()` and `add_preset()` are back as they were in his merged pull request #1 (merge commit 3a2ef1c). They had been taken out, with their keys, when the parts were joined into one program on 5 December (commit 5647582). They are now items in ZZ's Scenarios menu instead of keys. Two changes: `add_preset()` copies the mass, size and rotation from the record as loaded (`loaded`, kept by `__init__`), so a star added after the Sun has become a black hole still gets the Sun's real size; and it writes its "added" line to the log, as the menu shows its own message.
- **New methods (`sandbox.py`):** `remove_index(i, why)` removes a body by index, like `delete_selected()` but without selecting it first, and keeps the current selection when it can (used when a body is swallowed and when Jupiter becomes a star). `set_body_gm(i, gm)` sets a body's GM and sends a "gm" event. `change_body(i, why, **changes)` changes fields of a body's record (its kind, radii, rotation or colour) and sends a "changed" event.
- **Kinds (`sandbox.py`):** `KIND_RANK` and `ALWAYS_LABELLED` include "black hole", so a black hole ranks and is labelled like a star.
- **Tests:** `test_add_jupiter_mass_planet_on_circular_prograde_orbit`, `test_add_star_twice_gets_unique_names` and `test_repeated_presets_never_overlap` are back in `tests/test_sandbox.py` as they were in pull request #1, except that the first calls `add_preset("jupiter")` instead of pressing a key. New tests there cover copying the loaded record, `remove_index()`, `set_body_gm()` and `change_body()`. The scenarios themselves are tested in ZZ's `engine_tests/test_program.py` (`ScenarioTests`).

On 8 December ZZ asked for a camera that stays where it is when a body is clicked, for W A S D to fly the camera freely, and for a much higher frame rate. These changes followed:

- **Keys and help (`sandbox.py`):** gravity arrows moved from A to V (`KEYS["arrows"]`), because W A S D now fly the camera in ZZ's `main.py`. The Left click row of `HELP` says the camera stays and turns to the body, and the V row replaces the A row.
- **Trails (`trails.py`):** `TrailStore.update` keeps the match between names and trails from the last frame while the names and parents stay the same (`_match`, `found_mask`), and counts frames (`frame`) to let a too-fast trail draw again after `TRAIL_CALM_FRAMES`. The trails it keeps are the same, point for point, as before. `trail_points()` stores each trail point once and returns an index list of the line pairs (`chain_pairs()`), which, with the fade, is reused while the trail lengths stay the same (`chain_layout()`). `batch_segments()` and `trail_segments()` are unchanged.
- **Line renderer (`trails.py`):** `LineRenderer.draw` takes an optional `index` list and draws through an index buffer (`ibo`), written again only when the list changes. The lines are the same as drawing every pair twice, as before, at about half the data.
- **Text (`hud.py`):** `GlyphAtlas` remembers text widths and the quads of each line of text at each place (`run()`, `place()`, two generations of `QUAD_CACHE` = 512 entries each), and `QuadBuilder.text` adds a line's quads as one block. The quads are the same as before, number for number.
- **Sandbox (`sandbox.py`):** `system_indices()` is worked out once per selected body until the bodies change, `labels()` keeps the sorted list of always-labelled bodies, `gravity()` measures all pulls in one numpy step, `normalize_rails()` checks the types in one pass, and `trail_geometry()` uses `trail_points()`.
- **Tests:** `test_shared_points_give_the_same_lines_as_segment_pairs`, `test_indexed_lines_match_plain_lines` and `test_text_quad_caches_stay_small_and_give_the_same_quads` in `tests/test_trails_hud.py`. A side-by-side render of five views with the code before and after these changes gave the same picture, pixel for pixel, apart from the frame-rate counter.

