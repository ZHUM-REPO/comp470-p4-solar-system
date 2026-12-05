import logging
from collections import deque

import numpy as np

log = logging.getLogger(__name__)

TRAIL_POINTS = 360
MIN_STEP = 0.02
MAX_STEP = 0.5
TRAIL_ALPHA = 0.85

LINE_VERTEX_SHADER = """
#version 330
uniform mat4 u_vp;
in vec3 in_pos;
in vec4 in_col;
out vec4 v_col;
void main() {
    gl_Position = u_vp * vec4(in_pos, 1.0);
    if (gl_Position.w > 0.0) {
        gl_Position.z = min(gl_Position.z, gl_Position.w * 0.99999);
    }
    v_col = in_col;
}
"""

LINE_FRAGMENT_SHADER = """
#version 330
in vec4 v_col;
out vec4 f_col;
void main() {
    f_col = v_col;
}
"""


class Trail:
    def __init__(self, parent, max_points):
        self.parent = parent
        self.points = deque(maxlen=max_points)
        self.too_fast = False


class TrailStore:
    def __init__(self, max_points=TRAIL_POINTS, min_step=MIN_STEP, max_step=MAX_STEP):
        self.max_points = max_points
        self.min_step = min_step
        self.max_step = max_step
        self.trails = {}
        log.info("trail store ready: %d points per body, sample every %.3f of the parent distance, reset above %.2f",
                 max_points, min_step, max_step)

    def update(self, names, parent_names, local_positions):
        local = np.asarray(local_positions, dtype=np.float64)
        for i, name in enumerate(names):
            parent = parent_names[i]
            if parent is None:
                continue
            rel = local[i]
            trail = self.trails.get(name)
            if trail is None or trail.parent != parent:
                trail = Trail(parent, self.max_points)
                trail.points.append(rel.copy())
                self.trails[name] = trail
                continue
            last = trail.points[-1]
            r = float(np.linalg.norm(rel))
            if r <= 0.0:
                continue
            step = float(np.linalg.norm(rel - last)) / r
            if step > self.max_step:
                if not trail.too_fast:
                    log.info("trail of %s reset: it moved %.2f of its distance in one frame", name, step)
                trail.points.clear()
                trail.points.append(rel.copy())
                trail.too_fast = True
            elif step >= self.min_step:
                trail.points.append(rel.copy())
                trail.too_fast = False

    def forget(self, name):
        if self.trails.pop(name, None) is not None:
            log.info("trail of %s removed", name)

    def clear(self):
        self.trails.clear()
        log.info("all trails cleared")

    def points_of(self, name):
        trail = self.trails.get(name)
        if trail is None:
            return np.zeros((0, 3))
        return np.array(trail.points, dtype=np.float64).reshape(-1, 3)

    def is_too_fast(self, name):
        trail = self.trails.get(name)
        return bool(trail is not None and trail.too_fast)


def trail_segments(rel_points, parent_world, current_rel, camera, colour, alpha=TRAIL_ALPHA):
    pts = np.asarray(rel_points, dtype=np.float64).reshape(-1, 3)
    if current_rel is not None:
        pts = np.vstack([pts, np.asarray(current_rel, dtype=np.float64).reshape(1, 3)])
    if len(pts) < 2:
        return np.zeros((0, 3), dtype=np.float32), np.zeros((0, 4), dtype=np.float32)
    offset = np.asarray(parent_world, dtype=np.float64) - np.asarray(camera, dtype=np.float64)
    world = pts + offset
    n = len(world)
    fade = np.linspace(0.0, 1.0, n) ** 1.5 * alpha
    starts = world[:-1]
    ends = world[1:]
    verts = np.empty((2 * (n - 1), 3), dtype=np.float64)
    verts[0::2] = starts
    verts[1::2] = ends
    a = np.empty(2 * (n - 1))
    a[0::2] = fade[:-1]
    a[1::2] = fade[1:]
    cols = np.empty((2 * (n - 1), 4), dtype=np.float32)
    cols[:, :3] = np.asarray(colour, dtype=np.float32)[:3]
    cols[:, 3] = a
    return verts.astype(np.float32), cols


class LineRenderer:
    def __init__(self, ctx):
        import moderngl
        self.moderngl = moderngl
        self.ctx = ctx
        self.program = ctx.program(vertex_shader=LINE_VERTEX_SHADER, fragment_shader=LINE_FRAGMENT_SHADER)
        self.capacity = 0
        self.vbo = None
        self.vao = None
        self._grow(4096)
        log.info("line renderer ready")

    def _grow(self, vertices):
        if vertices <= self.capacity:
            return
        size = max(vertices, self.capacity * 2, 4096)
        if self.vao is not None:
            self.vao.release()
        if self.vbo is not None:
            self.vbo.release()
        self.vbo = self.ctx.buffer(reserve=size * 7 * 4, dynamic=True)
        self.vao = self.ctx.vertex_array(self.program, [(self.vbo, "3f 4f", "in_pos", "in_col")])
        self.capacity = size
        log.debug("line buffer grown to %d vertices", size)

    def draw(self, vp_relative, verts, cols, mode="lines", depth_test=True):
        verts = np.asarray(verts, dtype=np.float32).reshape(-1, 3)
        cols = np.asarray(cols, dtype=np.float32).reshape(-1, 4)
        n = len(verts)
        if n == 0:
            return
        self._grow(n)
        data = np.hstack([verts, cols]).astype(np.float32)
        self.vbo.write(data.tobytes())
        self.program["u_vp"].write(np.asarray(vp_relative, dtype=np.float32).T.tobytes())
        mgl = self.moderngl
        self.ctx.enable(mgl.BLEND)
        self.ctx.blend_func = mgl.SRC_ALPHA, mgl.ONE_MINUS_SRC_ALPHA
        if depth_test:
            self.ctx.enable(mgl.DEPTH_TEST)
        else:
            self.ctx.disable(mgl.DEPTH_TEST)
        fbo = self.ctx.fbo
        mask = fbo.depth_mask
        fbo.depth_mask = False
        try:
            self.vao.render(mgl.LINES if mode == "lines" else mgl.TRIANGLES, vertices=n)
        finally:
            fbo.depth_mask = mask
            self.ctx.disable(mgl.BLEND)
            self.ctx.enable(mgl.DEPTH_TEST)

    def release(self):
        for obj in (self.vao, self.vbo, self.program):
            if obj is not None:
                obj.release()
        log.info("line renderer released")
