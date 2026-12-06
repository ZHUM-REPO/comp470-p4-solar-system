import argparse
import logging
import platform
import time
from datetime import datetime, timezone

import numpy as np

from checks import check_energy, check_interface, check_kepler, check_periods, check_rails, check_speed
from checks import check_with_sandbox
from checks.support import HERE, ROOT, setup_logging

log = logging.getLogger("checks.run_all")
RESULTS_FILE = HERE / "RESULTS.md"


def main():
    setup_logging()
    parser = argparse.ArgumentParser()
    parser.add_argument("--sandbox", default=str(ROOT), help="folder holding Member 3's sandbox.py and tests/")
    args = parser.parse_args()
    sections, summary = [], []
    checks = [("Kepler solver", check_kepler.run), ("Orbital periods", check_periods.run),
              ("Energy and time reversal", check_energy.run), ("Rails", check_rails.run),
              ("Interface", check_interface.run), ("Member 3's sandbox tests", lambda: check_with_sandbox.run(args.sandbox)),
              ("Speed", check_speed.run)]
    for name, fn in checks:
        start = time.perf_counter()
        log.info("running %s", name)
        print(f"running {name} ...", flush=True)
        passed, text = fn()
        seconds = time.perf_counter() - start
        state = {True: "pass", False: "FAIL", None: "info / skipped"}[passed]
        summary.append(f"| {name} | {state} | {seconds:.0f} s |")
        sections.append(text)
        log.info("%s: %s in %.1f s", name, state, seconds)
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    head = (f"# Physics checks (Member 2: Yazan)\n\nRun {stamp} with `python -m checks.run_all` on Python "
            f"{platform.python_version()}, numpy {np.__version__}. Inputs: `checks/check_data.json` "
            "(every value with its source and read date).\n\n| Check | Result | Time |\n|---|---|---|\n"
            + "\n".join(summary) + "\n\n")
    RESULTS_FILE.write_text(head + "\n".join(sections), encoding="utf-8")
    print(f"wrote {RESULTS_FILE}")
    print("\n".join(summary))
    return all("FAIL" not in s for s in summary)


if __name__ == "__main__":
    raise SystemExit(0 if main() else 1)
