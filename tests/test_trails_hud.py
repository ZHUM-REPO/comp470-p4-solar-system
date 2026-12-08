import ast
import logging
import sys
import tokenize
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np

import hud
import trails
from sandbox import AU_KM

logging.disable(logging.CRITICAL)

MEMBER3_FILES = ["sandbox.py", "trails.py", "hud.py"]


def gl_context():
    try:
        import moderngl
        return moderngl.create_context(standalone=True)
    except Exception:
        try:
            import moderngl
            return moderngl.create_context(standalone=True, backend="egl")
        except Exception:
            return None


class TrailTests(unittest.TestCase):
    def circle(self, angle, r=1000.0):
        return np.array([[0.0, 0.0, 0.0], [r * np.cos(angle), 0.0, r * np.sin(angle)]])

    def test_samples_by_angle_not_by_frame(self):
        store = trails.TrailStore(max_points=1000)
        for k in range(1000):
            store.update(["Sun", "Moon"], [None, "Sun"], self.circle(k * 0.001))
        n = len(store.points_of("Moon"))
        self.assertTrue(40 <= n <= 60, n)

    def test_trail_is_relative_to_parent(self):
        store = trails.TrailStore()
        for k in range(200):
            local = self.circle(k * 0.05)
            store.update(["Earth", "Moon"], [None, "Earth"], local)
        pts = store.points_of("Moon")
        np.testing.assert_allclose(np.linalg.norm(pts, axis=1), 1000.0)

    def test_root_has_no_trail(self):
        store = trails.TrailStore()
        store.update(["Sun"], [None], np.zeros((1, 3)))
        self.assertEqual(len(store.points_of("Sun")), 0)

    def test_too_fast_resets(self):
        store = trails.TrailStore()
        store.update(["S", "M"], [None, "S"], self.circle(0.0))
        store.update(["S", "M"], [None, "S"], self.circle(0.1))
        store.update(["S", "M"], [None, "S"], self.circle(2.0))
        self.assertEqual(len(store.points_of("M")), 1)
        self.assertTrue(store.is_too_fast("M"))

    def test_a_too_fast_body_is_logged_once_while_its_steps_flicker(self):
        store = trails.TrailStore()
        angles = [0.0]
        for k in range(1, 40):
            angles.append(angles[-1] + (2.0 if k % 2 else 0.1))
        logging.disable(logging.NOTSET)
        try:
            with self.assertLogs("trails", level="INFO") as logs:
                for angle in angles:
                    store.update(["S", "M"], [None, "S"], self.circle(angle))
        finally:
            logging.disable(logging.CRITICAL)
        self.assertEqual(sum("trails cleared" in line for line in logs.output), 1)

    def test_parent_change_starts_new_trail(self):
        store = trails.TrailStore()
        store.update(["S", "E", "M"], [None, "S", "E"], np.array([[0, 0, 0], [10, 0, 0], [1, 0, 0]], float))
        store.update(["S", "E", "M"], [None, "S", "E"], np.array([[0, 0, 0], [10, 0, 1], [1, 0, 0.1]], float))
        store.update(["S", "M"], [None, "S"], np.array([[0, 0, 0], [11, 0, 0.1]], float))
        self.assertEqual(store.trails["M"].parent, "S")
        self.assertEqual(len(store.points_of("M")), 1)

    def test_bounded_length(self):
        store = trails.TrailStore(max_points=50)
        for k in range(2000):
            store.update(["S", "M"], [None, "S"], self.circle(k * 0.03))
        self.assertEqual(len(store.points_of("M")), 50)

    def test_segments_fade_and_follow_parent(self):
        pts = np.array([[1.0, 0, 0], [0, 0, 1.0], [-1.0, 0, 0]])
        v, c = trails.trail_segments(pts, np.array([100.0, 0, 0]), np.array([0, 0, -1.0]), np.array([100.0, 0, 0]),
                                     (1, 0, 0))
        self.assertEqual(v.shape, (6, 3))
        np.testing.assert_allclose(v[0], [1.0, 0, 0])
        self.assertLess(c[0, 3], c[-1, 3])
        self.assertAlmostEqual(float(c[0, 3]), 0.0)


    def test_batch_equals_single_trails(self):
        a = (np.array([[1.0, 0, 0], [0, 0, 1.0]]), np.array([5.0, 0, 0]), np.array([-1.0, 0, 0]), (1, 0, 0))
        b = (np.array([[0, 2.0, 0], [2.0, 0, 0], [0, 0, 2.0]]), np.zeros(3), np.array([0, 0, -2.0]), (0, 1, 0))
        cam = np.array([1.0, 1.0, 1.0])
        v, c = trails.batch_segments([a, b], cam)
        va, ca = trails.trail_segments(*a[:3], cam, a[3])
        vb, cb = trails.trail_segments(*b[:3], cam, b[3])
        np.testing.assert_allclose(v, np.vstack([va, vb]))
        np.testing.assert_allclose(c, np.vstack([ca, cb]))

    def test_shared_points_give_the_same_lines_as_segment_pairs(self):
        lists = [np.array([[1.0, 0, 0], [0, 0, 1.0]]), np.zeros((0, 3)), np.array([[0, 2.0, 0], [2.0, 0, 0], [0, 0, 2.0]])]
        offsets = np.array([[5.0, 0, 0], [0, 3.0, 0], [0, 0, 0]])
        current = np.array([[-1.0, 0, 0], [0, 1.0, 0], [0, 0, -2.0]])
        colours = np.array([[1, 0, 0], [0, 0, 1], [0, 1, 0]], dtype=np.float32)
        cam = np.array([1.0, 1.0, 1.0])
        v, c = trails.batch_segments([(lists[k], offsets[k], current[k], colours[k]) for k in range(3)], cam)
        points, cols, pairs = trails.trail_points(lists, offsets - cam, current, colours)
        self.assertEqual(len(points), (2 + 1) + (0 + 1) + (3 + 1))
        self.assertEqual(pairs.dtype, np.uint32)
        np.testing.assert_array_equal(points[pairs], v)
        np.testing.assert_array_equal(cols[pairs], c)
        self.assertIs(trails.chain_pairs([3, 1, 4]), trails.chain_pairs(np.array([3, 1, 4])))
        self.assertEqual(len(trails.trail_points([], np.zeros((0, 3)), np.zeros((0, 3)), np.zeros((0, 3)))[2]), 0)

    def test_ring_buffer_keeps_order(self):
        t = trails.Trail("S", 4)
        for k in range(10):
            t.append(np.array([float(k), 0.0, 0.0]))
        np.testing.assert_array_equal(t.ordered()[:, 0], [6.0, 7.0, 8.0, 9.0])
        np.testing.assert_array_equal(t.last(), [9.0, 0.0, 0.0])


class FormatTests(unittest.TestCase):
    def test_sci(self):
        self.assertEqual(hud.sci(5.9722e24), "5.972×10²⁴")
        self.assertEqual(hud.sci(9.49e-4, 3), "9.49×10⁻⁴")
        self.assertEqual(hud.sci(29.785), "29.79")
        self.assertEqual(hud.sci(398600.436, 9), "398,600.436")

    def test_lengths(self):
        self.assertEqual(hud.fmt_length(384400.0, AU_KM), "384,400 km")
        self.assertTrue(hud.fmt_length(AU_KM, AU_KM).startswith("1.0000 AU"))

    def test_rotation_and_radius(self):
        self.assertEqual(hud.fmt_rotation(-5832.6), "5,832.60 h (243.03 days) retrograde")
        self.assertEqual(hud.fmt_rotation(None), "not published")
        self.assertIn("size not measured", hud.fmt_radius(None, None))
        self.assertIn("polar", hud.fmt_radius(6378.1, 6356.8))

    def test_mass_and_speed(self):
        self.assertIn("massless", hud.fmt_mass(None))
        self.assertEqual(hud.fmt_speed(0.001), "1.00 m/s")


class AtlasTests(unittest.TestCase):
    def test_atlas_and_layout(self):
        atlas = hud.GlyphAtlas(15)
        for ch in "km³/s²×10⁻⁴":
            self.assertIn(ch, atlas.uv)
        data = hud.layout(atlas, [{"lines": ["ab", "c d"], "anchor": "tl"}], [], 800, 600)
        self.assertEqual(data.shape, (6 * 5, 8))
        self.assertEqual(float(data[:, 0].min()), hud.MARGIN)

    def test_label_alpha_reaches_the_text_and_its_box(self):
        atlas = hud.GlyphAtlas(15)
        data = hud.layout(atlas, [], [(10.0, 10.0, "x", (0.5, 0.6, 0.7, 0.6))], 800, 600)
        self.assertEqual(data.shape, (12, 8))
        np.testing.assert_allclose(data[:6, 7], hud.LABEL_BOX_ALPHA * 0.6, rtol=1e-6)
        np.testing.assert_allclose(data[6:, 4:], np.tile([0.5, 0.6, 0.7, 0.6], (6, 1)), rtol=1e-6)
        opaque = hud.layout(atlas, [], [(10.0, 10.0, "x", (1.0, 1.0, 1.0))], 800, 600)
        np.testing.assert_allclose(opaque[6:, 7], 1.0)

    def test_block_rect_is_the_box_layout_draws(self):
        atlas = hud.GlyphAtlas(15)
        lines = ["on rails: 0 of 475 bodies", "trails: selected system"]
        for anchor in ("tl", "tr", "bl", "center"):
            data = hud.layout(atlas, [{"lines": lines, "anchor": anchor}], [], 1100, 750)
            x0, y0, x1, y1 = hud.block_rect(atlas, lines, anchor, 1100, 750)
            box = data[:6, :2]
            self.assertEqual((float(box[:, 0].min()), float(box[:, 1].min())), (x0, y0))
            self.assertEqual((float(box[:, 0].max()), float(box[:, 1].max())), (x1, y1))
        self.assertEqual(hud.block_rect(atlas, lines, "bl", 1100, 750)[3], 750 - hud.MARGIN)

    def test_text_quad_caches_stay_small_and_give_the_same_quads(self):
        atlas = hud.GlyphAtlas(15)
        first = hud.QuadBuilder(atlas)
        first.text(10.4, 20.6, "Earth 1.0 AU", (1.0, 0.5, 0.25, 1.0))
        for k in range(3 * hud.QUAD_CACHE):
            hud.QuadBuilder(atlas).text(float(k % 700), float(k // 700), f"label {k}", (1.0, 1.0, 1.0, 1.0))
        again = hud.QuadBuilder(atlas)
        again.text(10.4, 20.6, "Earth 1.0 AU", (1.0, 0.5, 0.25, 1.0))
        np.testing.assert_array_equal(first.array(), again.array())
        for caches in (atlas.runs, atlas.placed):
            self.assertLessEqual(sum(len(cache) for cache in caches), 2 * hud.QUAD_CACHE)

    def test_offscreen_labels_are_dropped(self):
        atlas = hud.GlyphAtlas(15)
        self.assertEqual(len(hud.layout(atlas, [], [(-1000.0, 10.0, "x", (1, 1, 1))], 800, 600)), 0)


class GlTests(unittest.TestCase):
    def setUp(self):
        self.ctx = gl_context()
        if self.ctx is None:
            self.skipTest("no OpenGL context available")
        self.fbo = self.ctx.simple_framebuffer((200, 100))
        self.fbo.use()
        self.fbo.clear(0.0, 0.0, 0.0, 1.0)

    def test_hud_draws_text(self):
        h = hud.Hud(self.ctx)
        h.draw(200, 100, [{"lines": ["Earth"], "anchor": "tl"}], [])
        img = np.frombuffer(self.fbo.read(components=3), dtype=np.uint8)
        self.assertGreater(int(img.max()), 150)
        h.release()

    def test_lines_draw_and_grow(self):
        lines = trails.LineRenderer(self.ctx)
        vp = np.identity(4)
        n = 10000
        verts = np.zeros((n, 3), np.float32)
        verts[0::2, 0] = -0.5
        verts[1::2, 0] = 0.5
        cols = np.ones((n, 4), np.float32)
        lines.draw(vp, verts, cols)
        img = np.frombuffer(self.fbo.read(components=3), dtype=np.uint8)
        self.assertGreater(int(img.max()), 150)
        self.assertGreaterEqual(lines.capacity, n)
        lines.release()


    def test_indexed_lines_match_plain_lines(self):
        lines = trails.LineRenderer(self.ctx)
        points = np.array([[-0.8, -0.5, 0], [0.0, 0.6, 0], [0.8, -0.5, 0], [-0.6, 0.2, 0], [0.6, 0.2, 0]], np.float32)
        cols = np.array([[1, 0, 0, 1], [0, 1, 0, 1], [0, 0, 1, 0.5], [1, 1, 0, 1], [0, 1, 1, 0.7]], np.float32)
        pairs = trails.chain_pairs([3, 2])
        lines.draw(np.identity(4), points[pairs], cols[pairs])
        plain = self.fbo.read(components=3)
        self.fbo.clear(0.0, 0.0, 0.0, 1.0)
        for _ in range(2):
            lines.draw(np.identity(4), points, cols, index=pairs)
            indexed = self.fbo.read(components=3)
            self.fbo.clear(0.0, 0.0, 0.0, 1.0)
            self.assertEqual(indexed, plain)
        self.assertGreater(max(plain), 150)
        lines.draw(np.identity(4), np.zeros((9000, 3), np.float32), np.ones((9000, 4), np.float32),
                   index=np.zeros(9000, np.uint32))
        self.assertGreaterEqual(lines.index_capacity, 9000)
        lines.release()


class ProjectRuleTests(unittest.TestCase):
    def py_files(self):
        files = [ROOT / f for f in MEMBER3_FILES]
        files += sorted((ROOT / "tests").glob("*.py")) + sorted((ROOT / "dev").glob("*.py"))
        return files

    def test_no_comments(self):
        for path in self.py_files():
            with tokenize.open(path) as fh:
                for tok in tokenize.generate_tokens(fh.readline):
                    self.assertNotEqual(tok.type, tokenize.COMMENT, f"comment in {path.name} line {tok.start[0]}")

    def test_no_docstrings(self):
        for path in self.py_files():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)):
                    self.assertIsNone(ast.get_docstring(node), f"docstring in {path.name}")

    def test_member3_files_log(self):
        for name in MEMBER3_FILES:
            text = (ROOT / name).read_text(encoding="utf-8")
            self.assertIn("log = logging.getLogger(__name__)", text, name)

    def test_only_allowed_imports(self):
        allowed = {"glfw", "moderngl", "OpenGL", "numpy", "PIL", "sandbox", "trails", "hud", "dev", "bodies", "physics", "kepler"}
        stdlib = set(sys.stdlib_module_names)
        for path in self.py_files():
            tree = ast.parse(path.read_text(encoding="utf-8"))
            for node in ast.walk(tree):
                names = []
                if isinstance(node, ast.Import):
                    names = [a.name for a in node.names]
                elif isinstance(node, ast.ImportFrom) and node.module:
                    names = [node.module]
                for n in names:
                    top = n.split(".")[0]
                    self.assertTrue(top in allowed or top in stdlib, f"{path.name} imports {n}")


if __name__ == "__main__":
    unittest.main()
