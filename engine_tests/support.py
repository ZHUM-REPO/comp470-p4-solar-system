import logging
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

LOG_FILE = Path(__file__).resolve().with_name("engine_tests.log")
SIZE = (640, 480)
FOV_DEG = 50.0

log = logging.getLogger("engine_tests")
state = {"context": None, "tried": False}


def setup_logging():
    root = logging.getLogger()
    if any(getattr(handler, "engine_tests", False) for handler in root.handlers):
        return
    handler = logging.FileHandler(LOG_FILE, mode="a", encoding="utf-8")
    handler.engine_tests = True
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)-8s %(name)s: %(message)s"))
    root.addHandler(handler)
    root.setLevel(logging.INFO)
    log.info("engine tests started with Python %s, numpy %s", sys.version.split()[0], np.__version__)


def gl_context():
    if state["tried"]:
        return state["context"]
    state["tried"] = True
    try:
        import moderngl
    except Exception as error:
        log.warning("moderngl could not be imported: %s", error)
        return None
    for options in ({}, {"backend": "egl"}):
        try:
            state["context"] = moderngl.create_context(standalone=True, require=330, **options)
            log.info("OpenGL context for the tests: %s on %s", state["context"].info["GL_VERSION"],
                     state["context"].info["GL_RENDERER"])
            break
        except Exception as error:
            log.warning("no standalone OpenGL context (%s): %s", options or "default backend", error)
    return state["context"]


class Canvas:
    def __init__(self, ctx, size=SIZE):
        self.ctx = ctx
        self.size = size
        self.colour = ctx.renderbuffer(size, 3)
        self.depth_buffer = ctx.depth_renderbuffer(size)
        self.fbo = ctx.framebuffer([self.colour], self.depth_buffer)
        log.debug("canvas of %d x %d pixels ready", size[0], size[1])

    def use(self):
        self.fbo.use()
        self.ctx.viewport = (0, 0, self.size[0], self.size[1])

    def pixels(self):
        width, height = self.size
        raw = self.fbo.read(components=3, alignment=1)
        return np.frombuffer(raw, np.uint8).reshape(height, width, 3)[::-1].astype(int)

    def depth(self):
        width, height = self.size
        raw = self.fbo.read(attachment=-1, components=1, alignment=1, dtype="f4")
        return np.frombuffer(raw, np.float32).reshape(height, width)[::-1]

    def release(self):
        for item in (self.fbo, self.colour, self.depth_buffer):
            item.release()


def load_records():
    import bodies
    records, states = bodies.load_bodies()
    return records, [state[0] for state in states]


def small_scene(names):
    from scene import Body, Scene
    records, positions = load_records()
    scene = Scene()
    for record, position in zip(records, positions):
        if record["name"] in names:
            parent = scene.get(record["parent"]) if record["parent"] else None
            scene.add(Body.from_record(record), parent, position)
    scene.update_world()
    log.debug("small scene with %s", ", ".join(scene.names()))
    return scene


def face_sun(camera, scene, body, radii=3.0):
    camera.focus(body, radii)
    to_sun = scene.stars()[0].world - body.world
    camera.orbit.yaw = float(np.arctan2(to_sun[0], to_sun[2]))
    camera.orbit.pitch = float(np.arcsin(to_sun[1] / np.linalg.norm(to_sun)))


def disc_radius_px(radii, height=SIZE[1]):
    return np.tan(np.arcsin(1.0 / radii)) / np.tan(np.radians(FOV_DEG) / 2.0) * height / 2.0


def lit(pixels, floor=30):
    return pixels.sum(axis=-1) > floor


def magenta(pixels):
    return (pixels[..., 0] > 150) & (pixels[..., 1] < 70) & (pixels[..., 2] > 150)
