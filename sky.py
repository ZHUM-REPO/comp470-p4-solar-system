import logging
import math

import numpy as np
from PIL import Image

import assets
from scene import ECLIPTIC_OBLIQUITY_DEG

log = logging.getLogger(__name__)

SKY_BRIGHTNESS = 1.0

SKY_VERTEX_SHADER = """
#version 330
out vec2 v_ndc;
void main() {
    vec2 p = vec2(float((gl_VertexID << 1) & 2), float(gl_VertexID & 2)) * 2.0 - 1.0;
    v_ndc = p;
    gl_Position = vec4(p, 0.0, 1.0);
}
"""

SKY_FRAGMENT_SHADER = """
#version 330
uniform sampler2D u_sky;
uniform mat3 u_to_sky;
uniform vec2 u_tan_half;
uniform float u_lod;
uniform float u_brightness;
uniform vec3 u_lens;
uniform vec2 u_lens_angles;
in vec2 v_ndc;
out vec4 f_col;
const float PI = 3.14159265358979;
void main() {
    vec3 v = normalize(vec3(v_ndc * u_tan_half, -1.0));
    if (u_lens_angles.x > 0.0) {
        float c = clamp(dot(v, u_lens), -1.0, 1.0);
        float theta = acos(c);
        if (theta <= u_lens_angles.y) {
            f_col = vec4(0.0, 0.0, 0.0, 1.0);
            return;
        }
        vec3 side = v - u_lens * c;
        float len = length(side);
        if (len > 1e-7) {
            float beta = theta - u_lens_angles.x * u_lens_angles.x / theta;
            v = normalize(u_lens * cos(beta) + (side / len) * sin(beta));
        }
    }
    vec3 d = normalize(u_to_sky * v);
    float ra = atan(d.y, d.x);
    float dec = asin(clamp(d.z, -1.0, 1.0));
    vec2 uv = vec2(fract(0.5 - ra / (2.0 * PI)), 0.5 - dec / PI);
    f_col = vec4(textureLod(u_sky, uv, u_lod).rgb * u_brightness, 1.0);
}
"""


def world_to_equatorial():
    e = math.radians(ECLIPTIC_OBLIQUITY_DEG)
    world_to_ecliptic = np.array([[1.0, 0.0, 0.0], [0.0, 0.0, -1.0], [0.0, 1.0, 0.0]])
    ecliptic_to_equatorial = np.array([[1.0, 0.0, 0.0],
                                       [0.0, math.cos(e), -math.sin(e)],
                                       [0.0, math.sin(e), math.cos(e)]])
    return ecliptic_to_equatorial @ world_to_ecliptic


def ra_dec(world_dir):
    d = world_to_equatorial() @ np.asarray(world_dir, dtype=np.float64)
    d = d / np.linalg.norm(d)
    return math.degrees(math.atan2(d[1], d[0])) % 360.0, math.degrees(math.asin(max(-1.0, min(1.0, d[2]))))


def map_uv(ra_deg, dec_deg):
    return (0.5 - ra_deg / 360.0) % 1.0, 0.5 - dec_deg / 180.0


def map_lod(fov_deg, height, map_width):
    pixel = 2.0 * math.tan(math.radians(fov_deg) / 2.0) / max(int(height), 1)
    texel = 2.0 * math.pi / max(int(map_width), 1)
    return max(0.0, math.log2(pixel / texel))


class Sky:
    def __init__(self, ctx, path=None):
        import moderngl
        self.moderngl = moderngl
        self.ctx = ctx
        self.path = path if path is not None else assets.TEXTURE_DIR / assets.SKY.file
        image = Image.open(self.path).convert("RGB")
        self.size = image.size
        self.texture = ctx.texture(image.size, 3, image.tobytes())
        self.texture.build_mipmaps()
        self.texture.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        self.texture.repeat_x = True
        self.texture.repeat_y = False
        self.program = ctx.program(vertex_shader=SKY_VERTEX_SHADER, fragment_shader=SKY_FRAGMENT_SHADER)
        self.vao = ctx.vertex_array(self.program, [])
        self.rotation = world_to_equatorial()
        self.brightness = SKY_BRIGHTNESS
        log.info("background star map %s loaded: %dx%d, rotated from J2000 equatorial to the ecliptic world frame "
                 "with an obliquity of %.7f deg", self.path.name, self.size[0], self.size[1], ECLIPTIC_OBLIQUITY_DEG)

    def draw(self, view, fov_deg, aspect, height, lens=None):
        rotation = np.asarray(view, dtype=np.float64)[:3, :3]
        to_sky = self.rotation @ rotation.T
        tan_y = math.tan(math.radians(fov_deg) / 2.0)
        self.program["u_to_sky"].write(np.ascontiguousarray(to_sky.T, dtype="f4").tobytes())
        self.program["u_tan_half"].value = (tan_y * aspect, tan_y)
        self.program["u_lod"].value = map_lod(fov_deg, height, self.size[0])
        self.program["u_brightness"].value = self.brightness
        direction, theta_e, shadow = lens if lens is not None else ((0.0, 0.0, -1.0), 0.0, 0.0)
        for name, value in (("u_lens", tuple(float(x) for x in direction)), ("u_lens_angles", (float(theta_e), float(shadow)))):
            if name in self.program:
                self.program[name].value = value
        self.program["u_sky"].value = 0
        self.texture.use(0)
        mgl = self.moderngl
        target = self.ctx.fbo
        self.ctx.disable(mgl.DEPTH_TEST | mgl.BLEND)
        target.depth_mask = False
        try:
            self.vao.render(mgl.TRIANGLES, vertices=3)
        finally:
            target.depth_mask = True
            self.ctx.enable(mgl.DEPTH_TEST)

    def release(self):
        for obj in (self.vao, self.program, self.texture):
            obj.release()
        log.info("background star map released")
