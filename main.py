import logging
import sys
from pathlib import Path

import glfw
from OpenGL import GL

import assets
from common import App
from preview import build_preview
from render import DEPTH_BITS, FocusCamera, Renderer

LOG_PATH = Path(__file__).with_name("solar_system.log")
START_FOCUS = "Earth"
TIME_RATES = (1.0, 3600.0)

log = logging.getLogger("main")


def setup_logging():
    formatter = logging.Formatter("%(asctime)s %(levelname)-8s %(name)s: %(message)s")
    to_file = logging.FileHandler(LOG_PATH, mode="w", encoding="utf-8")
    to_file.setLevel(logging.DEBUG)
    to_file.setFormatter(formatter)
    to_console = logging.StreamHandler()
    to_console.setLevel(logging.INFO)
    to_console.setFormatter(formatter)
    root = logging.getLogger()
    root.setLevel(logging.DEBUG)
    root.handlers[:] = [to_file, to_console]
    glfw.set_error_callback(log_glfw_error)


def log_glfw_error(code, description):
    if isinstance(description, bytes):
        description = description.decode(errors="replace")
    log.error("GLFW error %s: %s", code, description)


class SolarSystem(App):
    def __init__(self):
        super().__init__("Solar System Explorer")
        log.info("OpenGL %s on %s", self.ctx.info["GL_VERSION"], self.ctx.info["GL_RENDERER"])
        self.check_framebuffer()
        assets.check_files()
        for line in assets.describe():
            log.debug("asset: %s", line)
        self.renderer = Renderer(self.ctx)
        self.scene = build_preview()
        self.camera = FocusCamera()
        self.focus_index = [body.name for body in self.scene.bodies].index(START_FOCUS)
        self.camera.focus(self.scene.bodies[self.focus_index])
        self.time = 0.0
        self.rate_index = 0

    def check_framebuffer(self):
        try:
            depth_bits = int(GL.glGetFramebufferAttachmentParameteriv(
                GL.GL_FRAMEBUFFER, GL.GL_DEPTH, GL.GL_FRAMEBUFFER_ATTACHMENT_DEPTH_SIZE))
            samples = int(GL.glGetIntegerv(GL.GL_SAMPLES))
        except Exception as error:
            log.warning("could not read the window's depth buffer size: %s", error)
            return
        log.info("window depth buffer: %d bits, %d samples", depth_bits, samples)
        if depth_bits != DEPTH_BITS:
            log.warning("the depth-step formula assumes %d bits but this window has %d", DEPTH_BITS, depth_bits)

    def step_focus(self, step):
        bodies = self.scene.bodies
        if not bodies:
            return
        self.focus_index = (self.focus_index + step) % len(bodies)
        self.camera.focus(bodies[self.focus_index])

    def on_cursor(self, x, y, dx, dy):
        if glfw.MOUSE_BUTTON_LEFT in self.buttons:
            self.camera.drag(dx, dy)

    def on_scroll(self, dy):
        self.camera.zoom(dy)

    def on_key(self, key, mods, repeat):
        if key == glfw.KEY_G and not repeat:
            self.renderer.toggle_gamma()
        elif key == glfw.KEY_Z and not repeat:
            self.renderer.toggle_depth_demo()
        elif key == glfw.KEY_LEFT_BRACKET:
            self.renderer.scale_demo_near(0.5)
        elif key == glfw.KEY_RIGHT_BRACKET:
            self.renderer.scale_demo_near(2.0)
        elif key == glfw.KEY_N and not repeat:
            self.step_focus(1)
        elif key == glfw.KEY_P and not repeat:
            self.step_focus(-1)
        elif key == glfw.KEY_O and not repeat:
            self.renderer.cycle_ring_boost()
        elif key == glfw.KEY_L and not repeat:
            self.renderer.toggle_falloff()
        elif key == glfw.KEY_T and not repeat:
            self.rate_index = (self.rate_index + 1) % len(TIME_RATES)
            log.info("time runs at x%g", TIME_RATES[self.rate_index])

    def update(self, dt):
        self.time += dt * TIME_RATES[self.rate_index]
        self.scene.update_world()

    def draw(self):
        width, height = self.fb_size
        if width == 0 or height == 0:
            return
        self.renderer.draw(self.scene, self.camera, self.time, (width, height))
        rate = TIME_RATES[self.rate_index]
        self.set_title(f"Solar System Explorer | {self.renderer.status(self.camera)} | time x{rate:g}")


def main():
    setup_logging()
    log.info("starting, log file %s", LOG_PATH)
    try:
        SolarSystem().run()
    except Exception:
        log.exception("the program stopped because of an error")
        sys.exit(1)
    log.info("window closed")


if __name__ == "__main__":
    main()
