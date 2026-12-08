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


def found_mask(found):
    return np.array([trail is not None for trail in found], dtype=bool)


class TrailStore:
    def __init__(self, max_points=TRAIL_POINTS, min_step=MIN_STEP, max_step=MAX_STEP):
        self.max_points = max_points
        self.fast_names = {}
        self.min_step = min_step
        self.max_step = max_step
        self.trails = {}
        self.frame = 0
        self._order = None
        log.info("trail store ready: %d points per body, sample every %.3f of the parent distance, reset above %.2f",
                 max_points, min_step, max_step)

    def _match(self, names, parent_names, local):
        order = self._order
        if order is not None and order[0] == names and order[1] == parent_names:
            return order[2], order[3], order[4]
        n = len(names)
        lasts = np.zeros((n, 3))
        found = [None] * n
        known = np.zeros(n, dtype=bool)
        for i, name in enumerate(names):
            parent = parent_names[i]
            if parent is None:
                continue
            trail = self.trails.get(name)
            if trail is None or trail.parent != parent:
                trail = Trail(parent, self.max_points)
                trail.append(local[i])
                self.trails[name] = trail
            else:
                known[i] = True
            lasts[i] = trail.last()
            found[i] = trail
        self._order = (list(names), list(parent_names), lasts, found, found_mask(found))
        return lasts, found, known

    def update(self, names, parent_names, local_positions):
        local = np.asarray(local_positions, dtype=np.float64)
        self.frame += 1
        lasts, found, known = self._match(names, parent_names, local)
        idx = np.nonzero(known)[0]
        if len(idx):
            rel = local[idx]
            r = np.linalg.norm(rel, axis=1)
            step = np.linalg.norm(rel - lasts[idx], axis=1) / np.where(r > 0.0, r, np.inf)
            newly = []
            for k in idx[step > self.max_step]:
                trail = found[k]
                if names[k] not in self.fast_names:
                    newly.append(names[k])
                self.fast_names[names[k]] = self.frame
                trail.reset(local[k])
                trail.too_fast = True
                lasts[k] = local[k]
            if newly:
                log.info("trails cleared for %d bodies that move too far in one frame at this speed: %s%s",
                         len(newly), ", ".join(newly[:TRAIL_LOG_NAMES]), " ..." if len(newly) > TRAIL_LOG_NAMES else "")
            for k in idx[(step >= self.min_step) & (step <= self.max_step)]:
                trail = found[k]
                trail.append(local[k])
                trail.too_fast = False
                lasts[k] = local[k]
        if self.fast_names and self.frame - min(self.fast_names.values()) >= TRAIL_CALM_FRAMES:
            for name, since in list(self.fast_names.items()):
                if self.frame - since >= TRAIL_CALM_FRAMES:
                    del self.fast_names[name]
                    log.debug("trail of %s draws again", name)

    def forget(self, name):
        self._order = None
        if self.trails.pop(name, None) is not None:
            log.info("trail of %s removed", name)

    def clear(self):
        self._order = None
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


LAYOUT_CACHE = 4
LAYOUTS = {}


def chain_layout(lengths):
    lengths = np.asarray(lengths, dtype=np.int64)
    key = lengths.tobytes()
    found = LAYOUTS.pop(key, None)
    if found is not None:
        LAYOUTS[key] = found
    else:
        while len(LAYOUTS) >= LAYOUT_CACHE:
            LAYOUTS.pop(next(iter(LAYOUTS)))
        first = np.cumsum(lengths) - lengths
        position = np.arange(int(lengths.sum())) - np.repeat(first, lengths)
        last = np.repeat(lengths - 1, lengths)
        seg = np.nonzero(position < last)[0]
        pairs = np.empty(2 * len(seg), dtype=np.uint32)
        pairs[0::2] = seg
        pairs[1::2] = seg + 1
        ramp = (position / np.maximum(last, 1)) ** 1.5
        for array in (pairs, ramp):
            array.setflags(write=False)
        found = (pairs, ramp)
        LAYOUTS[key] = found
    return found


def chain_pairs(lengths):
    return chain_layout(lengths)[0]


def trail_points(point_lists, offsets, current, colours, alpha=TRAIL_ALPHA):
    count = len(point_lists)
    if count == 0:
        return np.zeros((0, 3), dtype=np.float32), np.zeros((0, 4), dtype=np.float32), np.zeros(0, dtype=np.uint32)
    current = np.asarray(current, dtype=np.float64).reshape(count, 3)
    parts = []
    for pts, now in zip(point_lists, current):
        parts.append(pts)
        parts.append(now[None])
    lengths = np.array([len(pts) for pts in point_lists], dtype=np.int64) + 1
    points = np.concatenate(parts)
    points += np.repeat(np.asarray(offsets, dtype=np.float64).reshape(count, 3), lengths, axis=0)
    pairs, ramp = chain_layout(lengths)
    cols = np.empty((len(points), 4), dtype=np.float32)
    cols[:, :3] = np.repeat(np.asarray(colours, dtype=np.float32).reshape(count, 3), lengths, axis=0)
    cols[:, 3] = ramp * alpha
    return points.astype(np.float32), cols, pairs


def trail_segments(rel_points, parent_world, current_rel, camera, colour, alpha=TRAIL_ALPHA):
    return batch_segments([(rel_points, parent_world, current_rel, colour)], camera, alpha)


class LineRenderer:
    def __init__(self, ctx):
        import moderngl
        self.moderngl = moderngl
        self.ctx = ctx
        self.program = ctx.program(vertex_shader=LINE_VERTEX_SHADER, fragment_shader=LINE_FRAGMENT_SHADER)
        self.capacity = 0
        self.index_capacity = 0
        self.vbo = None
        self.ibo = None
        self.vao = None
        self.indexed = None
        self.index_source = None
        self._grow(4096, 4096)
        log.info("line renderer ready")

    def _grow(self, vertices, indices=0):
        more_vertices = vertices > self.capacity
        more_indices = indices > self.index_capacity
        if not (more_vertices or more_indices):
            return
        for vao in (self.vao, self.indexed):
            if vao is not None:
                vao.release()
        if more_vertices:
            size = max(vertices, self.capacity * 2, 4096)
            if self.vbo is not None:
                self.vbo.release()
            self.vbo = self.ctx.buffer(reserve=size * 7 * 4, dynamic=True)
            self.capacity = size
            log.debug("line buffer grown to %d vertices", size)
        if more_indices:
            size = max(indices, self.index_capacity * 2, 4096)
            if self.ibo is not None:
                self.ibo.release()
            self.ibo = self.ctx.buffer(reserve=size * 4, dynamic=True)
            self.index_capacity = size
            self.index_source = None
            log.debug("line index buffer grown to %d indices", size)
        layout = [(self.vbo, "3f 4f", "in_pos", "in_col")]
        self.vao = self.ctx.vertex_array(self.program, layout)
        self.indexed = self.ctx.vertex_array(self.program, layout, index_buffer=self.ibo, index_element_size=4)

    def draw(self, vp_relative, verts, cols, mode="lines", depth_test=True, index=None):
        verts = np.asarray(verts, dtype=np.float32).reshape(-1, 3)
        cols = np.asarray(cols, dtype=np.float32).reshape(-1, 4)
        n = len(verts)
        if n == 0 or (index is not None and len(index) == 0):
            return
        if index is not None and not (isinstance(index, np.ndarray) and index.dtype == np.uint32):
            index = np.asarray(index, dtype=np.uint32)
        self._grow(n, 0 if index is None else len(index))
        data = np.empty((n, 7), dtype=np.float32)
        data[:, :3] = verts
        data[:, 3:] = cols
        self.vbo.write(data)
        if index is not None and index is not self.index_source:
            if int(index.max()) >= n:
                raise ValueError(f"line index {int(index.max())} points past the {n} vertices given")
            self.ibo.write(index)
            self.index_source = index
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
            vao, count = (self.vao, n) if index is None else (self.indexed, len(index))
            vao.render(mgl.LINES if mode == "lines" else mgl.TRIANGLES, vertices=count)
        finally:
            fbo.depth_mask = mask
            self.ctx.disable(mgl.BLEND)
            self.ctx.enable(mgl.DEPTH_TEST)

    def release(self):
        for obj in (self.vao, self.indexed, self.vbo, self.ibo, self.program):
            if obj is not None:
                obj.release()
        log.info("line renderer released")
