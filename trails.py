import logging
import numpy as np

log = logging.getLogger(__name__)

TRAIL_POINTS = 360
MIN_STEP = 0.02
MAX_STEP = 0.5
TRAIL_CALM_FRAMES = 120
TRAIL_LOG_NAMES = 8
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
        self.buf = np.empty((max_points, 3), dtype=np.float64)
        self.start = 0
        self.count = 0
        self.too_fast = False

    def append(self, point):
        size = len(self.buf)
        self.buf[(self.start + self.count) % size] = point
        if self.count < size:
            self.count += 1
        else:
            self.start = (self.start + 1) % size

    def reset(self, point):
        self.start = 0
        self.count = 0
        self.append(point)

    def last(self):
        return self.buf[(self.start + self.count - 1) % len(self.buf)]

    def ordered(self):
        end = self.start + self.count
        if end <= len(self.buf):
            return self.buf[self.start:end]
        return np.concatenate([self.buf[self.start:], self.buf[:end - len(self.buf)]])


class TrailStore:
    def __init__(self, max_points=TRAIL_POINTS, min_step=MIN_STEP, max_step=MAX_STEP):
        self.max_points = max_points
        self.fast_names = {}
        self.min_step = min_step
        self.max_step = max_step
        self.trails = {}
        log.info("trail store ready: %d points per body, sample every %.3f of the parent distance, reset above %.2f",
                 max_points, min_step, max_step)

    def update(self, names, parent_names, local_positions):
        local = np.asarray(local_positions, dtype=np.float64)
        n = len(names)
        lasts = np.zeros((n, 3))
        known = np.zeros(n, dtype=bool)
        found = []
        for i, name in enumerate(names):
            parent = parent_names[i]
            if parent is None:
                found.append(None)
                continue
            trail = self.trails.get(name)
            if trail is None or trail.parent != parent:
                trail = Trail(parent, self.max_points)
                trail.append(local[i])
                self.trails[name] = trail
                found.append(None)
                continue
            lasts[i] = trail.last()
            known[i] = True
            found.append(trail)
        idx = np.nonzero(known)[0]
        if len(idx) == 0:
            return
        rel = local[idx]
        r = np.linalg.norm(rel, axis=1)
        step = np.linalg.norm(rel - lasts[idx], axis=1) / np.where(r > 0.0, r, np.inf)
        newly = []
        for k in idx[step > self.max_step]:
            trail = found[k]
            if names[k] not in self.fast_names:
                newly.append(names[k])
            self.fast_names[names[k]] = 0
            trail.reset(local[k])
            trail.too_fast = True
        if newly:
            log.info("trails cleared for %d bodies that move too far in one frame at this speed: %s%s", len(newly),
                     ", ".join(newly[:TRAIL_LOG_NAMES]), " ..." if len(newly) > TRAIL_LOG_NAMES else "")
        for name in list(self.fast_names):
            self.fast_names[name] += 1
            if self.fast_names[name] > TRAIL_CALM_FRAMES:
                del self.fast_names[name]
                log.debug("trail of %s draws again", name)
        for k in idx[(step >= self.min_step) & (step <= self.max_step)]:
            trail = found[k]
            trail.append(local[k])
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
        return trail.ordered()

    def is_too_fast(self, name):
        trail = self.trails.get(name)
        return bool(trail is not None and trail.too_fast)


def batch_segments(entries, camera, alpha=TRAIL_ALPHA):
    parts, offsets, colours, lengths = [], [], [], []
    camera = np.asarray(camera, dtype=np.float64)
    for rel_points, parent_world, current_rel, colour in entries:
        pts = np.asarray(rel_points, dtype=np.float64).reshape(-1, 3)
        count = len(pts)
        parts.append(pts)
        if current_rel is not None:
            parts.append(np.asarray(current_rel, dtype=np.float64).reshape(1, 3))
            count += 1
        if count == 0:
            continue
        offsets.append(np.asarray(parent_world, dtype=np.float64) - camera)
        colours.append(np.asarray(colour, dtype=np.float32)[:3])
        lengths.append(count)
    empty = (np.zeros((0, 3), dtype=np.float32), np.zeros((0, 4), dtype=np.float32))
    if not lengths:
        return empty
    lengths = np.asarray(lengths)
    points = np.concatenate(parts) + np.repeat(np.asarray(offsets), lengths, axis=0)
    first = np.cumsum(lengths) - lengths
    position = np.arange(len(points)) - np.repeat(first, lengths)
    last = np.repeat(lengths - 1, lengths)
    fade = (position / np.maximum(last, 1)) ** 1.5 * alpha
    seg = np.nonzero(position < last)[0]
    if len(seg) == 0:
        return empty
    verts = np.empty((2 * len(seg), 3), dtype=np.float64)
    verts[0::2] = points[seg]
    verts[1::2] = points[seg + 1]
    cols = np.empty((2 * len(seg), 4), dtype=np.float32)
    rgb = np.repeat(np.asarray(colours), lengths, axis=0)[seg]
    cols[0::2, :3] = rgb
    cols[1::2, :3] = rgb
    cols[0::2, 3] = fade[seg]
    cols[1::2, 3] = fade[seg + 1]
    return verts.astype(np.float32), cols


def trail_segments(rel_points, parent_world, current_rel, camera, colour, alpha=TRAIL_ALPHA):
    return batch_segments([(rel_points, parent_world, current_rel, colour)], camera, alpha)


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
