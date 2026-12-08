# Report plan (6–8 pages, PDF) — Member 4 assembles

Each member writes their own section as Markdown in `docs/memberN/REPORT_SECTION.md`. Member 4 assembles the sections into one document, adds the figures and exports the PDF. The page budget keeps the total inside 8 pages, figures included.

| # | Section | Writer | Pages | Draft |
|---|---|---|---|---|
| 1 | Overview: what we built, the course core, the true-scale sandbox (one screenshot) | ZZ | 0.5 | *(to write)* |
| 2 | Architecture: main loop, scene graph with translation-only inheritance, true-scale renderer (camera-relative float32 upload, near plane set every frame, far plane beyond every trail), Sun light, the "how the parts fit" diagram | ZZ | 1.5 | *(to write)* |
| 3 | Physics: N-body leapfrog, relative states, rails, checks | Member 2 | 1.5 | `docs/member2/REPORT_SECTION.md` |
| 4 | Sandbox: time controls, selection, mass change, delete, gravity arrows, trails, info panel | Member 3 | 1.25 | `docs/member3/REPORT_SECTION.md` |
| 5 | Data and evidence: sources, gaps, data checks, depth precision and gamma in predict → run → explain | Member 4 | 1.75 | `docs/member4/REPORT_SECTION.md` |
| 6 | Testing and limits: what was checked end to end, known limits (rails accuracy, massless bodies, mean-element moons), what we would do next | ZZ + all | 0.5 | *(to write)* |
| 7 | References | Member 4 | 0.5 | below |

## Figures

| Figure | Section | Taken by |
|---|---|---|
| Whole program at true scale, a body selected | 1 | ZZ |
| How the parts fit (from the work split) | 2 | ZZ |
| Periods table or energy plot from `checks/RESULTS.md` | 3 | Member 2 |
| Gravity arrows and info panel on a selected body | 4 | Member 3 |
| Depth demo, two near values (`evidence/screenshots/`) | 5 | Member 4 |
| Gamma off vs on (`evidence/screenshots/`) | 5 | Member 4 |
| Black hole scenario: one screenshot per formula step, each formula drawn by itself (formulas and sources in `docs/report/BLACK_HOLE.md`) | 1 or 6 | ZZ |

Member 3's figures come from their test harness for now. Replace them with screenshots from the real program once everything is merged.

## Assembly checklist (Member 4)

1. Rerun `python -m checks.run_all` and `python data/check_tables.py` on the final code, and update every number that changed.
2. Paste the sections in the order above. Use the same units (km, s, km³/s²) and names (ZZ, Member 2, …) throughout.
3. Check every claim about a number has its source in the references or in `data/SOURCES.md`.
4. Fill in the evidence results in `evidence/EVIDENCE.md` and copy them into section 5.
5. Export to PDF and check it is 6–8 pages, with readable figures and no section over its budget by more than a quarter page.
6. ZZ approves the PDF before submission.

## References (shared list)

- NASA NSSDCA Planetary Fact Sheet (metric) and per-planet, Sun and Moon fact sheets. https://nssdc.gsfc.nasa.gov/planetary/factsheet/
- JPL Horizons System. https://ssd.jpl.nasa.gov/horizons/
- JPL Planetary Satellite Mean Elements. https://ssd.jpl.nasa.gov/sats/elem/
- JPL Planetary Satellite Physical Parameters. https://ssd.jpl.nasa.gov/sats/phys_par/
- JPL Planetary Physical Parameters. https://ssd.jpl.nasa.gov/planets/phys_par.html
- JPL Small-Body Database. https://ssd.jpl.nasa.gov/tools/sbdb_lookup.html
- JPL Approximate Positions of the Planets. https://ssd.jpl.nasa.gov/planets/approx_pos.html
- IAU 2012 Resolution B2 (the astronomical unit).
- NIST, Newtonian constant of gravitation G.
- Hairer, E., Lubich, C. and Wanner, G. (2003). Geometric numerical integration illustrated by the Störmer–Verlet method. *Acta Numerica* 12, 399–450.
- COMP 470 lecture decks L03, L04 and L05.
- Marschner, S. and Shirley, P. *Fundamentals of Computer Graphics*, 5th ed.
- Black hole scenario: the references at the end of `docs/report/BLACK_HOLE.md` (NASA Imagine the Universe, APOD, Space Math and SVS; Nemiroff 1993, hosted by NASA; NIST CODATA 2022; Darwin 1959 and Hawking 1975, both awaiting ZZ's approval).
