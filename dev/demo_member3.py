import argparse
import logging
import math
import sys
import time
import traceback
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np

from dev.fake_physics import FakePhysics, load_demo
from sandbox import AU_KM, Sandbox, number

log = logging.getLogger("dev.demo_member3")

LOG_FILE = ROOT / "logs" / "member3_demo.log"

SPHERE_VS = """
#version 330
uniform mat4 u_vp;
uniform vec3 u_centre;
uniform float u_radius;
in vec3 in_pos;
out vec3 v_normal;
out vec3 v_world;
void main() {
    v_normal = in_pos;
    v_world = u_centre + in_pos * u_radius;
    gl_Position = u_vp * vec4(v_world, 1.0);
}
"""

SPHERE_FS = """
#version 330
uniform vec3 u_colour;
uniform vec3 u_sun;
uniform int u_unlit;
in vec3 v_normal;
in vec3 v_world;
out vec4 f_col;
void main() {
    vec3 n = normalize(v_normal);
    vec3 l = normalize(u_sun - v_world);
    float k = u_unlit == 1 ? 1.0 : 0.12 + 0.88 * max(dot(n, l), 0.0);
    f_col = vec4(u_colour * k, 1.0);
}
"""

DOT_VS = """
#version 330
uniform mat4 u_vp;
in vec3 in_pos;
in vec3 in_col;
out vec3 v_col;
void main() {
    gl_Position = u_vp * vec4(in_pos, 1.0);
    gl_PointSize = 6.0;
    v_col = in_col;
}
"""

DOT_FS = """
#version 330
in vec3 v_col;
out vec4 f_col;
void main() {
    vec2 d = gl_PointCoord - vec2(0.5);
    if (dot(d, d) > 0.25) discard;
    f_col = vec4(v_col, 1.0);
}
"""


def setup_logging():
    LOG_FILE.parent.mkdir(exist_ok=True)
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        handlers=[logging.FileHandler(LOG_FILE, encoding="utf-8"), logging.StreamHandler(sys.stdout)],
    )

    def excepthook(kind, value, tb):
        log.critical("crash:\n%s", "".join(traceback.format_exception(kind, value, tb)))
        sys.__excepthook__(kind, value, tb)

    sys.excepthook = excepthook


def look_at(eye, target, up):
    f = target - eye
    f = f / np.linalg.norm(f)
    s = np.cross(f, up)
    if np.linalg.norm(s) < 1e-9:
        s = np.cross(f, np.array([1.0, 0.0, 0.0]))
    s = s / np.linalg.norm(s)
    u = np.cross(s, f)
    m = np.identity(4)
    m[0, :3], m[1, :3], m[2, :3] = s, u, -f
    m[:3, 3] = -m[:3, :3] @ eye
    return m


def perspective(fovy_deg, aspect, near, far):
    f = 1.0 / math.tan(math.radians(fovy_deg) / 2.0)
    m = np.zeros((4, 4))
    m[0, 0] = f / aspect
    m[1, 1] = f
    m[2, 2] = (far + near) / (near - far)
    m[2, 3] = 2.0 * far * near / (near - far)
    m[3, 2] = -1.0
    return m


def sphere_mesh(stacks=24, slices=48):
    verts = []
    for a in range(stacks):
        for b in range(slices):
            quad = []
            for da, db in ((0, 0), (1, 0), (1, 1), (0, 1)):
                th = math.pi * (a + da) / stacks
                ph = 2.0 * math.pi * (b + db) / slices
                quad.append((math.sin(th) * math.cos(ph), math.cos(th), math.sin(th) * math.sin(ph)))
            verts.extend([quad[0], quad[1], quad[2], quad[0], quad[2], quad[3]])
    return np.asarray(verts, dtype=np.float32)


class OrbitCamera:
    def __init__(self):
        self.yaw = 0.6
        self.pitch = 0.35
        self.distance = 0.05 * AU_KM

    def reset_for(self, radius):
        self.distance = 8.0 * radius if radius else 0.02 * AU_KM

    def limits(self, radius):
        low = 1.3 * radius if radius else 1000.0
        return low, 400.0 * AU_KM

    def matrices(self, target, radius, aspect):
        low, high = self.limits(radius)
        self.distance = min(max(self.distance, low), high)
        cp = math.cos(self.pitch)
        offset = np.array([cp * math.sin(self.yaw), math.sin(self.pitch), cp * math.cos(self.yaw)]) * self.distance
        eye = target + offset
        view = look_at(eye, target, np.array([0.0, 1.0, 0.0]))
        near = max(0.5 * (self.distance - (radius or 0.0)), 1.0)
        far = near * 2e6
        return view, perspective(45.0, aspect, near, far)


class DevRenderer:
    def __init__(self, ctx):
        import moderngl
        self.ctx = ctx
        self.mgl = moderngl
        self.sphere_prog = ctx.program(vertex_shader=SPHERE_VS, fragment_shader=SPHERE_FS)
        self.sphere_vbo = ctx.buffer(sphere_mesh().tobytes())
        self.sphere_vao = ctx.vertex_array(self.sphere_prog, [(self.sphere_vbo, "3f", "in_pos")])
        self.dot_prog = ctx.program(vertex_shader=DOT_VS, fragment_shader=DOT_FS)
        self.dot_vbo = ctx.buffer(reserve=6 * 4 * 4096, dynamic=True)
        self.dot_vao = ctx.vertex_array(self.dot_prog, [(self.dot_vbo, "3f 3f", "in_pos", "in_col")])
        log.info("dev renderer ready (stand-in for ZZ's render.py)")

    def draw(self, sb, view, proj):
        mgl = self.mgl
        self.ctx.enable(mgl.DEPTH_TEST | mgl.PROGRAM_POINT_SIZE)
        v = np.array(view)
        v[:3, 3] = 0.0
        vp = (proj @ v).astype(np.float32)
        cam = -view[:3, :3].T @ view[:3, 3]
        rel = sb.world - cam
        sun = rel[sb.root_index()]
        self.sphere_prog["u_vp"].write(vp.T.tobytes())
        self.sphere_prog["u_sun"].value = tuple(sun.astype(np.float32))
        for i, rec in enumerate(sb.records):
            radius = number(rec, "radius_eq")
            if not radius:
                continue
            self.sphere_prog["u_centre"].value = tuple(rel[i].astype(np.float32))
            self.sphere_prog["u_radius"].value = float(radius)
            self.sphere_prog["u_colour"].value = tuple(sb.colours[i])
            self.sphere_prog["u_unlit"].value = 1 if sb.kinds[i] == "star" else 0
            self.sphere_vao.render(mgl.TRIANGLES)
        data = np.hstack([rel.astype(np.float32), np.asarray(sb.colours, dtype=np.float32)])
        self.dot_vbo.write(data.astype(np.float32).tobytes())
        self.dot_prog["u_vp"].write(vp.T.tobytes())
        self.dot_vao.render(mgl.POINTS, vertices=len(data))


def build_sandbox(real=True):
    if real:
        try:
            from bodies import START_EPOCH, load_bodies
            from physics import Physics
        except ImportError:
            log.info("bodies.py or physics.py not found; using the stand-in physics and demo data")
        else:
            records, states = load_bodies()
            log.info("using Member 4's data and Member 2's physics (%d bodies)", len(records))
            return Sandbox(Physics(records, states), records, START_EPOCH)
    records, states, epoch = load_demo()
    physics = FakePhysics(records, states)
    return Sandbox(physics, records, epoch)


def frame_matrices(sb, camera, width, height):
    i = sb.selected
    return camera.matrices(sb.world[i], number(sb.records[i], "radius_eq"), width / max(height, 1))


def run(frames, screenshot):
    import glfw
    import moderngl
    if not glfw.init():
        raise RuntimeError("glfw.init failed")
    glfw.window_hint(glfw.CONTEXT_VERSION_MAJOR, 3)
    glfw.window_hint(glfw.CONTEXT_VERSION_MINOR, 3)
    glfw.window_hint(glfw.OPENGL_PROFILE, glfw.OPENGL_CORE_PROFILE)
    glfw.window_hint(glfw.OPENGL_FORWARD_COMPAT, True)
    window = glfw.create_window(1280, 800, "Member 3 sandbox, dev harness", None, None)
    if not window:
        raise RuntimeError("could not open a window")
    glfw.make_context_current(window)
    ctx = moderngl.create_context()
    sb = build_sandbox()
    camera = OrbitCamera()
    camera.reset_for(number(sb.records[sb.selected], "radius_eq"))
    renderer = DevRenderer(ctx)
    drag = {"pos": None}

    def on_key(win, key, scancode, action, mods):
        before = sb.selected
        if not sb.on_key(key, action, mods) and key == glfw.KEY_ESCAPE:
            glfw.set_window_should_close(win, True)
        if sb.selected != before:
            camera.reset_for(number(sb.records[sb.selected], "radius_eq"))

    def on_mouse(win, button, action, mods):
        before = sb.selected
        cursor = glfw.get_cursor_pos(win)
        sb.on_mouse_button(button, action, mods, cursor)
        drag["pos"] = cursor if action == glfw.PRESS else None
        if sb.selected != before:
            camera.reset_for(number(sb.records[sb.selected], "radius_eq"))

    def on_move(win, x, y):
        if drag["pos"] is not None:
            px, py = drag["pos"]
            camera.yaw -= (x - px) * 0.005
            camera.pitch = min(max(camera.pitch + (y - py) * 0.005, -1.5), 1.5)
            drag["pos"] = (x, y)

    def on_scroll(win, dx, dy):
        camera.distance *= 0.85 ** dy

    glfw.set_key_callback(window, on_key)
    glfw.set_mouse_button_callback(window, on_mouse)
    glfw.set_cursor_pos_callback(window, on_move)
    glfw.set_scroll_callback(window, on_scroll)
    last = time.perf_counter()
    count = 0
    while not glfw.window_should_close(window):
        now = time.perf_counter()
        sb.frame(now - last)
        last = now
        fw, fh = glfw.get_framebuffer_size(window)
        ww, wh = glfw.get_window_size(window)
        ctx.viewport = (0, 0, fw, fh)
        ctx.clear(0.0, 0.0, 0.02, depth=1.0)
        view, proj = frame_matrices(sb, camera, fw, fh)
        renderer.draw(sb, view, proj)
        sb.draw(view, proj, (fw, fh), (ww, wh), ctx)
        glfw.set_window_title(window, sb.title_part() + " | dev harness")
        count += 1
        if frames and count >= frames:
            if screenshot:
                save_screenshot(ctx, fw, fh, screenshot)
            break
        glfw.swap_buffers(window)
        glfw.poll_events()
    sb.release()
    glfw.terminate()
    log.info("demo closed after %d frames", count)


def save_screenshot(ctx, width, height, path):
    from PIL import Image
    data = ctx.fbo.read(components=3, alignment=1)
    Image.frombytes("RGB", (width, height), data).transpose(Image.FLIP_TOP_BOTTOM).save(path)
    log.info("screenshot saved to %s", path)


def main():
    setup_logging()
    parser = argparse.ArgumentParser()
    parser.add_argument("--frames", type=int, default=0)
    parser.add_argument("--screenshot", default="")
    args = parser.parse_args()
    log.info("dev harness starting")
    run(args.frames, args.screenshot)


if __name__ == "__main__":
    main()
