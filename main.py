import glfw
import moderngl
import numpy as np
from common import App, Lit, Orbit, make_sphere, perspective

FOV = 50.0
NEAR, FAR = 0.1, 200.0


class SolarSystem(App):
    def __init__(self):
        super().__init__("Solar System Explorer")
        self.lit = Lit(self.ctx)
        self.sphere = self.lit.mesh(make_sphere())
        self.cam = Orbit(dist=20.0)
        self.near, self.far = NEAR, FAR
        self.time = 0.0

    def on_cursor(self, x, y, dx, dy):
        if glfw.MOUSE_BUTTON_LEFT in self.buttons:
            self.cam.drag(dx, dy)

    def on_scroll(self, dy):
        self.cam.zoom(dy, lo=1.5, hi=self.far / 2)

    def on_key(self, key, mods, repeat):
        pass

    def update(self, dt):
        self.time += dt

    def draw(self):
        w, h = self.fb_size
        if w == 0 or h == 0:
            return
        self.ctx.clear(0.02, 0.02, 0.05, 1.0)
        self.ctx.enable(moderngl.DEPTH_TEST)
        self.lit.set(view=self.cam.view(),
                     proj=perspective(FOV, self.aspect, self.near, self.far),
                     cam_pos=self.cam.eye(),
                     near_far=(self.near, self.far))
        self.lit.draw(self.sphere, np.eye(4), (0.95, 0.75, 0.25), unlit=1)
        self.set_title(f"Solar System Explorer | near={self.near:g} far={self.far:g}")


if __name__ == "__main__":
    SolarSystem().run()
