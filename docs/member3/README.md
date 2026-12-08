# Member 3: sandbox controls and display

**Loai Qusay Albalawi (231120297)**, COMP 470 P4 Solar System Explorer

This folder documents Member 3's part of the work split: time controls, selection, mass change, delete, gravity arrows and values, orbit trails, and the info panel.

**Changed by ZZ on 6 December 2026:** the time speeds (1-2-5 steps per unit, real-time default), where the info panel and date are drawn (ZZ's time bar and body panel in `ui.py`), labels and clicks, which now reach only bodies that are drawn, with no overlapping labels, the gravity arrows, which are now small and dim and show only when you zoom in, and the labels, which now share one colour and are partly see-through. Details are at the end of `CONTROLS.md`.

**Changed by ZZ on 8 December 2026:** gravity arrows moved from A to V (W A S D now fly the camera), and trails, the line renderer, text and the sandbox's per-frame work were made faster without changing what is drawn. Details are at the end of `CONTROLS.md`.

## Files

| File | What it does |
|---|---|
| `sandbox.py` | Time controls, selection (click and keys), mass ×10 / ÷10, delete, gravity values, arrow geometry, labels, the `Sandbox` class ZZ calls each frame |
| `trails.py` | Parent-relative fading orbit trails and the small line/triangle shader used for trails and arrows |
| `hud.py` | Info panel: Pillow glyph atlas on a texture with its own shader, number formatting, console fallback (`draw_rows` and `block_rect` added by ZZ, 6 Dec 2026, for his time bar and body panel) |
| `tests/` | 66 unit tests, including checks of the project rules (no comments or docstrings, logging, allowed libraries) |
| `dev/` | Development harness: stand-in physics engine with the agreed interface, sourced demo data, windowed demo, headless screenshots |
| `docs/member3/CONTROLS.md` | Controls list for the README |
| `docs/member3/REPORT_SECTION.md` | Report section on the sandbox and the gravity display, with figures in `img/` |
| `docs/member3/INTEGRATION.md` | How ZZ calls this code, and the interface conventions to confirm with Member 2 |

## Run it

Requirements: Python 3.10+, glfw, moderngl, numpy, Pillow.

```bash
pip install glfw moderngl numpy pillow
python -m unittest discover -s tests          # 66 tests
python dev/demo_member3.py                    # windowed demo: real data and physics if bodies.py and physics.py are present, otherwise the stand-in
```

In the demo, drag with the left mouse button to rotate, scroll to zoom and press H for the controls. Logs go to `logs/member3_demo.log`, and a crash writes its traceback there.

`python dev/render_check.py` needs an EGL-capable machine (Linux). It renders the report figures without a window.
