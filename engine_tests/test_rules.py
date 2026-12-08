import ast
import hashlib
import re
import logging
import sys
import tokenize
import unittest

from engine_tests import support

log = logging.getLogger(__name__)
ROOT = support.ROOT
ENGINE_FILES = ["main.py", "scene.py", "render.py", "shading.py", "assets.py", "sky.py", "ui.py", "orbits.py", "solar.py",
                "blackhole.py", "holeview.py", "facts.py", "derive_maps.py", "run_report.py"]
LIBRARIES = {"glfw", "moderngl", "OpenGL", "numpy", "PIL"}
PROJECT = {"assets", "blackhole", "bodies", "common", "derive_maps", "engine_tests", "facts", "holeview", "hud",
           "kepler", "main", "orbits", "solar", "physics", "render", "run_report", "sandbox", "scene", "shading", "sky",
           "trails", "ui"}
COMMON_SHA256 = "667cbc68c1b666b0a843147f09d0dc4e4dd7cb894e1b6669e1321a9a37a1db02"
LOG_CALLS = {"debug", "info", "warning", "error", "exception", "critical"}


def setUpModule():
    support.setup_logging()
    log.info("project rule tests")


def engine_paths():
    paths = [ROOT / name for name in ENGINE_FILES]
    paths += sorted((ROOT / "engine_tests").glob("*.py"))
    return [path for path in paths if not path.exists() or path.read_text(encoding="utf-8").strip()]


class RuleTests(unittest.TestCase):
    def test_every_engine_file_exists(self):
        self.assertEqual([path.name for path in engine_paths() if not path.exists()], [])

    def test_no_comments(self):
        for path in engine_paths():
            with open(path, "rb") as handle:
                found = [token.start[0] for token in tokenize.tokenize(handle.readline)
                         if token.type == tokenize.COMMENT]
            self.assertEqual(found, [], f"comments in {path.name} on lines {found}")

    def test_no_docstrings(self):
        for path in engine_paths():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                    self.assertIsNone(ast.get_docstring(node), f"docstring in {path.name}")

    def test_every_file_logs(self):
        for path in engine_paths():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            imported = any(isinstance(node, ast.Import) and any(alias.name == "logging" for alias in node.names)
                           for node in ast.walk(tree))
            calls = [node for node in ast.walk(tree)
                     if isinstance(node, ast.Call) and isinstance(node.func, ast.Attribute)
                     and node.func.attr in LOG_CALLS and isinstance(node.func.value, ast.Name)
                     and node.func.value.id == "log"]
            self.assertTrue(imported and calls, f"{path.name} does not log")

    def test_only_allowed_imports(self):
        allowed = LIBRARIES | PROJECT | set(sys.stdlib_module_names)
        for path in engine_paths():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [alias.name for alias in node.names]
                elif isinstance(node, ast.ImportFrom) and node.level == 0:
                    names = [node.module]
                for name in names:
                    self.assertIn(name.split(".")[0], allowed, f"{path.name} imports {name}")

    def test_common_is_unchanged(self):
        digest = hashlib.sha256((ROOT / "common.py").read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        self.assertEqual(digest, COMMON_SHA256)

    def test_requirements_list_only_the_allowed_libraries(self):
        lines = [line.strip() for line in (ROOT / "requirements.txt").read_text(encoding="utf-8").splitlines()
                 if line.strip()]
        names = {re.match(r"[A-Za-z0-9_.-]+", line).group(0) for line in lines}
        self.assertEqual(names, {"glfw", "moderngl", "PyOpenGL", "numpy", "Pillow", "glcontext"})
        self.assertTrue(all(";" in line for line in lines if line.startswith("glcontext")))


if __name__ == "__main__":
    unittest.main()
