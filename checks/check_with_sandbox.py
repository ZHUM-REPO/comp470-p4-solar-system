import argparse
import importlib
import logging
import sys
import unittest
from pathlib import Path

from checks.support import ROOT, setup_logging

log = logging.getLogger("checks.sandbox")


def run(sandbox_root=ROOT):
    sandbox_root = Path(sandbox_root).resolve()
    if not (sandbox_root / "sandbox.py").exists() or not (sandbox_root / "tests" / "test_sandbox.py").exists():
        log.info("Member 3's sandbox and tests are not in %s; skipped", sandbox_root)
        return None, ("### Member 3's sandbox tests\n\nSkipped: `sandbox.py` and `tests/test_sandbox.py` are not in "
                      f"`{sandbox_root}`.\n")
    for path in (str(sandbox_root), str(ROOT)):
        if path not in sys.path:
            sys.path.insert(0, path)
    physics = importlib.import_module("physics")
    module = importlib.import_module("tests.test_sandbox")
    logging.disable(logging.NOTSET)
    module.FakePhysics = physics.Physics
    log.info("running Member 3's tests from %s against %s", sandbox_root, physics.__file__)
    suite = unittest.defaultTestLoader.loadTestsFromModule(module)
    result = unittest.TextTestRunner(stream=sys.stderr, verbosity=1).run(suite)
    failed = [str(t) for t, _ in result.failures + result.errors]
    for name in failed:
        log.error("failed with the real physics: %s", name)
    passed = result.wasSuccessful()
    text = ("### Member 3's sandbox tests\n\n"
            f"Member 3's `tests/test_sandbox.py` run with `physics.Physics` in place of their stand-in "
            f"`dev/fake_physics.FakePhysics`: {result.testsRun - len(failed)} of {result.testsRun} passed.\n"
            + "".join(f"\n- Failed: `{name}`" for name in failed) + "\n")
    return passed, text


if __name__ == "__main__":
    setup_logging()
    parser = argparse.ArgumentParser()
    parser.add_argument("sandbox_root", nargs="?", default=str(ROOT))
    args = parser.parse_args()
    passed, report = run(args.sandbox_root)
    print(report)
    raise SystemExit(0 if passed in (True, None) else 1)
