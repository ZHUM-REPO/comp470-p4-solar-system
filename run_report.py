import argparse
import hashlib
import logging
import os
import platform
import re
import subprocess
import sys
import time
from collections import namedtuple
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPORT_FILE = ROOT / "RUN_REPORT.md"
LOG_FILE = ROOT / "run_report.log"
PROGRAM_LOG = "program_run.log"
COMMON_SHA256 = "667cbc68c1b666b0a843147f09d0dc4e4dd7cb894e1b6669e1321a9a37a1db02"
LIBRARIES = (("numpy", "numpy"), ("moderngl", "moderngl"), ("glfw", "glfw"), ("PyOpenGL", "OpenGL"),
             ("Pillow", "PIL"))
PROBLEM = re.compile(r"\b(WARNING|ERROR|CRITICAL)\b")
SERIOUS = re.compile(r"\b(ERROR|CRITICAL)\b")
UNITTEST_RAN = re.compile(r"^Ran (\d+) tests? in", re.MULTILINE)
UNITTEST_END = re.compile(r"^(OK|FAILED)(?: \((.*)\))?\s*$", re.MULTILINE)
CHECK_STATES = ("pass", "FAIL", "info / skipped")
CHECK_ROW = re.compile(r"^\| .+ \| (pass|FAIL|info / skipped) \| .+ \|\s*$", re.MULTILINE)
STAMP = re.compile(r"^\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}[,.]\d+\s+")
OPENGL = re.compile(r"OpenGL (?:context for the tests: )?(\S.* on .+)$")
HEAD_BYTES = 256
TAIL_LINES = 25
MAX_PROBLEM_LINES = 40
MAX_OUTPUT_LINES = 400
TIMEOUT_S = 900
DEFAULT_FRAMES = 240

Suite = namedtuple("Suite", "name part command log writes window summary")
Result = namedtuple("Result", "suite state code seconds detail output log_text")

log = logging.getLogger("run_report")


def suites(frames):
    python = sys.executable
    return [
        Suite("Data tables", "data/", [python, "data/check_tables.py"], "data/check_tables.log", "data/CHECKS.md",
              False, r"^Overall:.*$"),
        Suite("Body loader", "bodies.py", [python, "bodies.py"], "bodies.log", None, False, r"^\d+ bodies for .*$"),
        Suite("Physics checks", "physics.py, kepler.py, checks/", [python, "-m", "checks.run_all"],
              "checks/checks.log", "checks/RESULTS.md", False, "rows"),
        Suite("Sandbox tests", "sandbox.py, trails.py, hud.py, tests/",
              [python, "-m", "unittest", "discover", "-s", "tests"], None, None, False, "unittest"),
        Suite("Depth step table", "evidence/depth_step.py", [python, "evidence/depth_step.py"],
              "evidence/evidence.log", None, False, r"^z-fighting starts.*$"),
        Suite("Depth buffer bits", "evidence/depth_bits.py", [python, "evidence/depth_bits.py"],
              "evidence/evidence.log", None, True, r"^Depth buffer: .*$"),
        Suite("Engine tests", "main.py, scene.py, render.py, shading.py, assets.py, sky.py, ui.py, orbits.py, "
              "facts.py, solar.py, blackhole.py, holeview.py, derive_maps.py, engine_tests/",
              [python, "-m", "unittest", "discover", "-s", "engine_tests", "-t", "."],
              "engine_tests/engine_tests.log", None, False, "unittest"),
        Suite("Program run", "main.py (the whole program)",
              [python, "main.py", "--frames", str(frames), "--log", PROGRAM_LOG], PROGRAM_LOG, None, True,
              r"window closed: (.*)$"),
    ]


def setup_logging():
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="backslashreplace")
    formatter = logging.Formatter("%(asctime)s %(levelname)-8s %(name)s: %(message)s")
    handlers = [logging.StreamHandler()]
    try:
        handlers.append(logging.FileHandler(LOG_FILE, mode="w", encoding="utf-8"))
    except OSError as error:
        print(f"could not open {LOG_FILE}: {error}", file=sys.stderr)
    root = logging.getLogger()
    root.setLevel(logging.INFO)
    for handler in handlers:
        handler.setFormatter(formatter)
    root.handlers[:] = handlers


def has_display():
    if sys.platform.startswith("linux"):
        return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))
    return True


def shown(command):
    parts = ["python" if part == sys.executable else part for part in command]
    return " ".join(parts)


def tidy(text):
    text = text.replace(str(ROOT) + os.sep, "").replace(str(ROOT), ".")
    home = str(Path.home())
    if len(home) > 3:
        text = text.replace(home, "~")
    return text


def log_mark(suite):
    if suite.log is None:
        return 0, b""
    path = ROOT / suite.log
    if not path.is_file():
        return 0, b""
    with open(path, "rb") as handle:
        head = handle.read(HEAD_BYTES)
    return path.stat().st_size, head


def log_since(suite, mark):
    if suite.log is None:
        return ""
    path = ROOT / suite.log
    if not path.is_file():
        return ""
    data = path.read_bytes()
    size, head = mark
    if len(data) < size or data[:len(head)] != head:
        size = 0
    return data[size:].decode("utf-8", errors="replace")


def distinct(lines):
    counts = {}
    for line in lines:
        key = STAMP.sub("", line)
        counts[key] = counts.get(key, 0) + 1
    return [key if count == 1 else f"{key}   (x{count})" for key, count in counts.items()]


def describe(suite, code, output):
    if suite.summary == "unittest":
        ran = UNITTEST_RAN.findall(output)
        end = UNITTEST_END.findall(output)
        if ran and end:
            word, extra = end[-1]
            return f"{ran[-1]} tests, " + (word if not extra else f"{word} ({extra})")
    elif suite.summary == "rows":
        states = CHECK_ROW.findall(output)
        if states:
            return ", ".join(f"{states.count(state)} {state}" for state in CHECK_STATES if states.count(state))
    elif suite.summary:
        found = re.findall(suite.summary, output, re.MULTILINE)
        if found and code == 0:
            return found[-1].strip()[:160]
    lines = [line.strip() for line in output.splitlines() if line.strip()]
    if code != 0:
        errors = [line for line in lines if "Error" in line or "FAIL" in line]
        return (errors[-1] if errors else (lines[-1] if lines else "no output"))[:160]
    return (lines[-1] if lines else "no output")[:160]


def run_suite(suite, skip_windows):
    if suite.window and skip_windows:
        log.info("%s: skipped, it opens a window", suite.name)
        return Result(suite, "skipped", None, 0.0, "skipped: it opens a window (--no-window)", "", "")
    if suite.window and not has_display():
        log.warning("%s: skipped, this machine has no display", suite.name)
        return Result(suite, "skipped", None, 0.0, "skipped: no display on this machine", "", "")
    mark = log_mark(suite)
    env = dict(os.environ, PYTHONIOENCODING="utf-8")
    log.info("%s: running %s", suite.name, shown(suite.command))
    started = time.perf_counter()
    try:
        done = subprocess.run(suite.command, cwd=ROOT, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                              timeout=TIMEOUT_S)
        code = done.returncode
        output = done.stdout.decode("utf-8", errors="replace")
    except subprocess.TimeoutExpired as error:
        code = None
        output = (error.stdout or b"").decode("utf-8", errors="replace") + f"\nstopped after {TIMEOUT_S} s"
    except OSError as error:
        code = None
        output = f"could not start: {error}"
    seconds = time.perf_counter() - started
    log_text = log_since(suite, mark)
    state = "pass" if code == 0 else "FAIL"
    detail = describe(suite, code, output) if code is not None else output.strip().splitlines()[-1][:160]
    serious = sum(1 for line in log_text.splitlines() if SERIOUS.search(line))
    if state == "pass" and suite.name == "Program run" and serious:
        state = "FAIL"
        detail = f"{serious} error lines in {suite.log}; {detail}"
    log.log(logging.INFO if state == "pass" else logging.ERROR, "%s: %s in %.1f s (%s)", suite.name, state, seconds,
            detail)
    return Result(suite, state, code, seconds, tidy(detail), tidy(output), tidy(log_text))


def library_versions():
    rows = []
    for label, module in LIBRARIES:
        try:
            version = getattr(__import__(module), "__version__", "unknown")
        except Exception as error:
            version = f"not importable ({error})"
            log.error("%s cannot be imported: %s", label, error)
        rows.append((label, version))
    return rows


def git_state():
    try:
        head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True,
                              timeout=20)
        if head.returncode != 0:
            return "not a git checkout", []
        branch = subprocess.run(["git", "rev-parse", "--abbrev-ref", "HEAD"], cwd=ROOT, capture_output=True,
                                text=True, timeout=20).stdout.strip()
        changed = subprocess.run(["git", "status", "--porcelain"], cwd=ROOT, capture_output=True, text=True,
                                 timeout=20).stdout.splitlines()
        own = {REPORT_FILE.name, LOG_FILE.name}
        return f"commit {head.stdout.strip()} on branch {branch}", [line[3:] for line in changed if line[3:] not in own]
    except (OSError, subprocess.SubprocessError) as error:
        log.info("git state not read: %s", error)
        return "git not available", []


def opengl_line(results):
    for result in reversed(results):
        for line in result.log_text.splitlines():
            found = OPENGL.search(line)
            if found:
                return found.group(1).strip()
    for result in results:
        for line in result.output.splitlines():
            if line.startswith("GPU:"):
                return line[4:].strip()
    return "not recorded (no part opened an OpenGL context)"


def fenced(text):
    return "```text\n" + text.rstrip("\n").replace("```", "'''") + "\n```\n"


def clip(lines, limit):
    if len(lines) <= limit:
        return lines
    keep = limit // 2
    return lines[:keep] + [f"... {len(lines) - 2 * keep} lines left out ..."] + lines[-keep:]


def log_table(results):
    rows = []
    seen = set()
    for result in results:
        name = result.suite.log
        if name is None or name in seen:
            continue
        seen.add(name)
        path = ROOT / name
        if not path.is_file():
            rows.append(f"| `{name}` | {result.suite.name} | not written | | |")
            continue
        text = "\n".join(other.log_text for other in results if other.suite.log == name)
        lines = text.splitlines()
        warnings = sum(1 for line in lines if PROBLEM.search(line) and not SERIOUS.search(line))
        errors = sum(1 for line in lines if SERIOUS.search(line))
        users = ", ".join(other.suite.name for other in results if other.suite.log == name)
        rows.append(f"| `{name}` | {users} | {len(lines)} | {warnings} | {errors} |")
    rows.append(f"| `{LOG_FILE.name}` | this report | | | |")
    return rows


def build_report(results, started, seconds, frames, code):
    failed = [result for result in results if result.state == "FAIL"]
    skipped = [result for result in results if result.state == "skipped"]
    passed = [result for result in results if result.state == "pass"]
    if failed:
        verdict = f"{len(failed)} of {len(results)} parts FAILED: " + ", ".join(r.suite.name for r in failed)
    elif skipped:
        verdict = f"{len(passed)} parts passed, {len(skipped)} skipped, none failed"
    else:
        verdict = f"all {len(results)} parts passed"
    state, changed = code
    common_ok = hashlib.sha256((ROOT / "common.py").read_bytes().replace(b"\r\n", b"\n")).hexdigest() == COMMON_SHA256
    out = ["# Run report", ""]
    out.append(f"**Result: {verdict}.**")
    out.append("")
    out.append(f"Written by `python run_report.py` on {started.astimezone().strftime('%Y-%m-%d %H:%M:%S %z')} "
               f"({started.strftime('%Y-%m-%d %H:%M UTC')}); the whole run took {seconds:.0f} s.")
    out.append("")
    out.append("## What ran")
    out.append("")
    out.append("| Part | Files it covers | Command | Result | Time | Detail |")
    out.append("|---|---|---|---|---|---|")
    for result in results:
        mark = {"pass": "pass", "FAIL": "**FAIL**", "skipped": "skipped"}[result.state]
        detail = result.detail.replace("|", "/")
        out.append(f"| {result.suite.name} | {result.suite.part} | `{shown(result.suite.command)}` | {mark} | "
                   f"{result.seconds:.1f} s | {detail} |")
    out.append("")
    out.append("## Machine")
    out.append("")
    out.append(f"- System: {platform.platform()}")
    out.append(f"- Python: {platform.python_version()} ({platform.python_implementation()})")
    for label, version in library_versions():
        out.append(f"- {label}: {version}")
    out.append(f"- OpenGL: {opengl_line(results)}")
    out.append(f"- Code: {state}" + (f", with {len(changed)} files changed before the run: "
                                      + ", ".join(f"`{name}`" for name in changed[:8])
                                      + (" …" if len(changed) > 8 else "") if changed else ""))
    out.append(f"- `common.py` is the course file, unchanged: {'yes' if common_ok else 'NO, it differs'}")
    out.append(f"- Program run length: {frames} frames")
    out.append("")
    out.append("## Where each log is")
    out.append("")
    out.append("Line counts are for this run only; older lines in the same file are not counted.")
    out.append("")
    out.append("| Log file | Written by | Lines | Warnings | Errors |")
    out.append("|---|---|---|---|---|")
    out.extend(log_table(results))
    out.append("")
    writes = [result.suite.writes for result in results if result.suite.writes and result.state != "skipped"]
    if writes:
        out.append("Result files rewritten by this run: " + ", ".join(f"`{name}`" for name in writes) + ".")
        out.append("")
    out.append("## If something fails")
    out.append("")
    out.append("| What you see | Where to look |")
    out.append("|---|---|")
    out.append("| The window does not open or closes at once | `solar_system.log`: the last lines hold the error and "
               "its traceback; GLFW and OpenGL messages are logged there too |")
    out.append("| A body is drawn plain, without its map | `solar_system.log`: search for `could not load` and "
               "`asset file missing` |")
    out.append("| Bodies are missing or in the wrong place | `bodies.log` and `data/check_tables.log`, then "
               "`solar_system.log` for `scene and sandbox differ` |")
    out.append("| Orbits drift or the program slows down | `checks/checks.log`, and `slow frame` lines in "
               "`solar_system.log` |")
    out.append("| Trails, arrows or the info panel are missing | `solar_system.log`: lines from `sandbox`, `trails` "
               "and `hud` |")
    out.append("| A test fails | the full output of that part below, then its log |")
    out.append("")
    out.append("## Full output of each part")
    out.append("")
    for result in results:
        out.append(f"### {result.suite.name}: {result.state}")
        out.append("")
        out.append(f"Command `{shown(result.suite.command)}`, exit code "
                   f"{'none' if result.code is None else result.code}, {result.seconds:.1f} s.")
        out.append("")
        if result.state == "skipped":
            out.append(result.detail + ".")
            out.append("")
            continue
        lines = result.output.splitlines()
        out.append(f"<details><summary>Console output ({len(lines)} lines)</summary>")
        out.append("")
        out.append(fenced("\n".join(clip(lines, MAX_OUTPUT_LINES)) or "(no output)"))
        out.append("</details>")
        out.append("")
        if result.suite.log is None:
            continue
        log_lines = result.log_text.splitlines()
        problems = [line for line in log_lines if PROBLEM.search(line)]
        different = distinct(problems)
        out.append(f"Log `{result.suite.log}`: {len(log_lines)} lines from this part, {len(problems)} of them "
                   f"warnings or errors ({len(different)} different).")
        out.append("")
        if problems:
            out.append("Warnings and errors, each message once:")
            out.append("")
            out.append(fenced("\n".join(clip(different, MAX_PROBLEM_LINES))))
        if log_lines:
            out.append(f"<details><summary>Last {min(TAIL_LINES, len(log_lines))} log lines</summary>")
            out.append("")
            out.append(fenced("\n".join(log_lines[-TAIL_LINES:])))
            out.append("</details>")
            out.append("")
    return "\n".join(out).rstrip("\n") + "\n"


def parse_args(argv=None):
    parser = argparse.ArgumentParser(description="Run every check of the project and write RUN_REPORT.md")
    parser.add_argument("--no-window", action="store_true", help="skip the two parts that open a window")
    parser.add_argument("--frames", type=int, default=DEFAULT_FRAMES, metavar="N",
                        help=f"frames drawn by the program run (default {DEFAULT_FRAMES})")
    args = parser.parse_args(argv)
    if args.frames < 1:
        parser.error("--frames must be 1 or more")
    return args


def main(argv=None):
    args = parse_args(argv)
    setup_logging()
    started = datetime.now(timezone.utc)
    clock = time.perf_counter()
    log.info("run report started with Python %s on %s", platform.python_version(), platform.platform())
    code = git_state()
    log.info("code: %s, %d files changed", code[0], len(code[1]))
    results = []
    for suite in suites(args.frames):
        try:
            results.append(run_suite(suite, args.no_window))
        except Exception:
            log.exception("%s: the report could not run this part", suite.name)
            results.append(Result(suite, "FAIL", None, 0.0, "run_report.py failed on this part; see run_report.log",
                                  "", ""))
    seconds = time.perf_counter() - clock
    try:
        text = build_report(results, started, seconds, args.frames, code)
        REPORT_FILE.write_text(text, encoding="utf-8", newline="\n")
    except Exception:
        log.exception("could not write %s", REPORT_FILE.name)
        return 2
    failed = [result.suite.name for result in results if result.state == "FAIL"]
    log.info("wrote %s in %.0f s: %s", REPORT_FILE.name, seconds,
             "failed: " + ", ".join(failed) if failed else "nothing failed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
