import logging
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

log = logging.getLogger(__name__)

FONT_PX = 15
PADDING = 10
MARGIN = 12
GUTTER = 4
LABEL_BOX_ALPHA = 0.25

FONT_CANDIDATES = [
    "DejaVuSansMono.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    "/usr/share/fonts/TTF/DejaVuSansMono.ttf",
    "C:/Windows/Fonts/consola.ttf",
    "C:/Windows/Fonts/cour.ttf",
    "consola.ttf",
    "cour.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "/System/Library/Fonts/Monaco.ttf",
    "/Library/Fonts/Courier New.ttf",
]

SUPERSCRIPT = str.maketrans("0123456789-", "⁰¹²³⁴⁵⁶⁷⁸⁹⁻")
CHARSET = "".join(chr(c) for c in range(32, 127)) + "⁰¹²³⁴⁵⁶⁷⁸⁹⁻×·−±°→▸"

HUD_VERTEX_SHADER = """
#version 330
uniform vec2 u_screen;
in vec2 in_pos;
in vec2 in_uv;
in vec4 in_col;
out vec2 v_uv;
out vec4 v_col;
void main() {
    vec2 p = in_pos / u_screen * 2.0 - 1.0;
    gl_Position = vec4(p.x, -p.y, 0.0, 1.0);
    v_uv = in_uv;
    v_col = in_col;
}
"""

HUD_FRAGMENT_SHADER = """
#version 330
uniform sampler2D u_tex;
in vec2 v_uv;
in vec4 v_col;
out vec4 f_col;
void main() {
    float a = texture(u_tex, v_uv).r;
    f_col = vec4(v_col.rgb, v_col.a * a);
}
"""


def sci(value, digits=4):
    if value is None:
        return "n/a"
    value = float(value)
    if value == 0.0 or not math.isfinite(value):
        return f"{value:g}"
    exponent = int(math.floor(math.log10(abs(value))))
    if -2 <= exponent < 6:
        decimals = max(0, digits - 1 - exponent)
        return f"{value:,.{decimals}f}"
    mantissa = value / 10.0 ** exponent
    if abs(mantissa) >= 9.9995 and digits <= 4:
        mantissa /= 10.0
        exponent += 1
    return f"{mantissa:.{digits - 1}f}×10{str(exponent).translate(SUPERSCRIPT)}"


def fmt_mass(kg):
    return "not published (massless)" if kg is None else f"{sci(kg)} kg"


def fmt_force(newtons):
    return f"{sci(newtons, 3)} N"


def fmt_accel(m_s2):
    return f"{sci(m_s2, 3)} m/s²"


def fmt_length(km, au_km):
    if km is None:
        return "n/a"
    if km >= 0.01 * au_km:
        return f"{km / au_km:.4f} AU ({sci(km)} km)"
    return f"{km:,.0f} km"


def fmt_radius(eq_km, polar_km):
    if eq_km is None:
        return "size not measured (drawn as an icon)"
    if polar_km is None or abs(polar_km - eq_km) < 1e-9:
        return f"{eq_km:,.1f} km radius"
    return f"{eq_km:,.1f} km equatorial, {polar_km:,.1f} km polar"


def fmt_rotation(hours):
    if hours is None:
        return "not published"
    text = f"{abs(hours):,.2f} h"
    if abs(hours) >= 48.0:
        text += f" ({abs(hours) / 24.0:,.2f} days)"
    if hours < 0:
        text += " retrograde"
    return text


def fmt_speed(km_s):
    if km_s is None:
        return "n/a"
    if km_s >= 0.01:
        return f"{km_s:,.3f} km/s"
    return f"{sci(km_s * 1000.0, 3)} m/s"


def load_font(px):
    for path in FONT_CANDIDATES:
        try:
            font = ImageFont.truetype(path, px)
            log.info("HUD font: %s at %d px", path, px)
            return font, path
        except OSError:
            continue
    try:
        font = ImageFont.load_default(size=px)
        log.info("HUD font: Pillow default at %d px", px)
        return font, "Pillow default"
    except TypeError:
        log.warning("HUD font: Pillow bitmap default, size fixed")
        return ImageFont.load_default(), "Pillow bitmap default"


WIDTH_CACHE = 4096
QUAD_CACHE = 512

class GlyphAtlas:
    def __init__(self, px=FONT_PX):
        font, self.font_name = load_font(px)
        try:
            ascent, descent = font.getmetrics()
        except AttributeError:
            ascent, descent = px, px // 4
        self.line_height = ascent + descent + 3
        self.advance = {}
        widths = []
        for ch in CHARSET:
            try:
                w = font.getlength(ch)
            except AttributeError:
                w = font.getsize(ch)[0]
            self.advance[ch] = float(w)
            widths.append(w)
        self.gutter = GUTTER
        self.cell_w = int(math.ceil(max(widths))) + 3
        self.cell_h = self.line_height
        self.quad_w = self.cell_w + 2 * self.gutter
        self.quad_h = self.cell_h + 2 * self.gutter
        cols = 16
        rows = int(math.ceil((len(CHARSET) + 1) / cols))
        self.width = cols * self.quad_w
        self.height = rows * self.quad_h
        image = Image.new("L", (self.width, self.height), 0)
        draw = ImageDraw.Draw(image)
        draw.rectangle([0, 0, self.quad_w - 1, self.quad_h - 1], fill=255)
        self.uv = {}
        for k, ch in enumerate(CHARSET, start=1):
            cx = (k % cols) * self.quad_w
            cy = (k // cols) * self.quad_h
            draw.text((cx + self.gutter + 1, cy + self.gutter + 1), ch, font=font, fill=255)
            self.uv[ch] = (cx / self.width, cy / self.height,
                           (cx + self.quad_w) / self.width, (cy + self.quad_h) / self.height)
        self.solid_uv = ((self.quad_w * 0.5) / self.width, (self.quad_h * 0.5) / self.height)
        self.image = image
        self.widths = {}
        self.runs = ({}, {})
        self.placed = ({}, {})
        log.info("glyph atlas built: %d glyphs, %dx%d px", len(CHARSET), self.width, self.height)

    def text_width(self, text):
        width = self.widths.get(text)
        if width is None:
            if len(self.widths) >= WIDTH_CACHE:
                self.widths.clear()
            width = sum(self.advance.get(ch, self.advance["?"]) for ch in text)
            self.widths[text] = width
        return width

    def remembered(self, caches, key, make):
        new, old = caches
        found = new.get(key)
        if found is None:
            found = old.get(key)
            if found is None:
                found = make()
            if len(new) >= QUAD_CACHE:
                old = new
                new = {}
                caches = (new, old)
            new[key] = found
        return found, caches

    def run(self, text):
        found, self.runs = self.remembered(self.runs, text, lambda: self.make_run(text))
        return found

    def make_run(self, text):
        chars = [ch if ch in self.uv else "?" for ch in text]
        advances = np.array([self.advance[ch] for ch in chars], dtype=np.float64)
        drawn = np.array([k for k, ch in enumerate(chars) if ch != " "], dtype=np.int64)
        uv = np.array([self.uv[chars[k]] for k in drawn], dtype=np.float64).reshape(-1, 4)
        template = np.zeros((len(drawn), 6, 8), dtype=np.float32)
        for corner, (dx, dy, us, vs) in enumerate(((0, 0, 0, 1), (1, 0, 2, 1), (1, 1, 2, 3),
                                                   (0, 0, 0, 1), (1, 1, 2, 3), (0, 1, 0, 3))):
            template[:, corner, 0] = dx * self.quad_w
            template[:, corner, 1] = dy * self.quad_h
            template[:, corner, 2] = uv[:, us]
            template[:, corner, 3] = uv[:, vs]
        return np.concatenate(([0.0], advances)), drawn, template

    def place(self, text, pen, y, colour):
        found, self.placed = self.remembered(self.placed, (text, pen, y, colour),
                                             lambda: self.make_place(text, pen, y, colour))
        return found

    def make_place(self, text, pen, y, colour):
        steps, drawn, template = self.run(text)
        steps = steps.copy()
        steps[0] = pen
        pens = np.cumsum(steps)
        block = None
        if len(drawn):
            block = template.copy()
            block[:, :, 0] += (np.round(pens[drawn]) - self.gutter)[:, None]
            block[:, :, 1] += y - self.gutter
            block[:, :, 4:] = colour
            block = block.reshape(-1, 8)
            block.setflags(write=False)
        return block, float(pens[-1])

    def block_size(self, lines):
        if not lines:
            return 0.0, 0.0
        return max(self.text_width(t) for t in lines), len(lines) * self.line_height


class QuadBuilder:
    def __init__(self, atlas):
        self.atlas = atlas
        self.rows = []

    def rect(self, x0, y0, x1, y1, colour):
        u, v = self.atlas.solid_uv
        self._quad(x0, y0, x1, y1, u, v, u, v, colour)

    def text(self, x, y, text, colour):
        pen = float(round(x))
        y = float(round(y))
        if not text:
            return pen
        block, end = self.atlas.place(text, pen, y, tuple(float(c) for c in colour))
        if block is not None:
            self.rows.append(block)
        return end

    def _quad(self, x0, y0, x1, y1, u0, v0, u1, v1, colour):
        r, g, b, a = colour
        self.rows.extend([
            (x0, y0, u0, v0, r, g, b, a), (x1, y0, u1, v0, r, g, b, a), (x1, y1, u1, v1, r, g, b, a),
            (x0, y0, u0, v0, r, g, b, a), (x1, y1, u1, v1, r, g, b, a), (x0, y1, u0, v1, r, g, b, a),
        ])

    def array(self):
        if not self.rows:
            return np.zeros((0, 8), dtype=np.float32)
        parts, pending = [], []
        for item in self.rows:
            if isinstance(item, np.ndarray):
                if pending:
                    parts.append(np.asarray(pending, dtype=np.float32))
                    pending = []
                parts.append(item)
            else:
                pending.append(item)
        if pending:
            parts.append(np.asarray(pending, dtype=np.float32))
        return np.concatenate(parts).astype(np.float32, copy=False)


def block_rect(atlas, lines, anchor, width, height):
    w, h = atlas.block_size(lines)
    if anchor == "tl":
        x0, y0 = MARGIN, MARGIN
    elif anchor == "tr":
        x0, y0 = width - MARGIN - w - 2 * PADDING, MARGIN
    elif anchor == "bl":
        x0, y0 = MARGIN, height - MARGIN - h - 2 * PADDING
    else:
        x0, y0 = (width - w) / 2 - PADDING, (height - h) / 2 - PADDING
    x0, y0 = round(x0), round(y0)
    return x0, y0, x0 + w + 2 * PADDING, y0 + h + 2 * PADDING


def layout(atlas, blocks, labels, width, height):
    builder = QuadBuilder(atlas)
    for label in labels:
        x, y, text, colour = label
        if -200 < x < width and -40 < y < height:
            alpha = float(colour[3]) if len(colour) > 3 else 1.0
            w = atlas.text_width(text)
            builder.rect(x - 2, y, x + w + 3, y + atlas.line_height, (0.0, 0.0, 0.0, LABEL_BOX_ALPHA * alpha))
            builder.text(x, y, text, (colour[0], colour[1], colour[2], alpha))
    for block in blocks:
        lines = [line for line in block["lines"] if line is not None]
        if not lines:
            continue
        x0, y0, x1, y1 = block_rect(atlas, lines, block.get("anchor", "tl"), width, height)
        builder.rect(x0, y0, x1, y1, block.get("background", (0.02, 0.03, 0.08, 0.72)))
        colours = block.get("colours") or {}
        base = block.get("colour", (0.92, 0.94, 1.0, 1.0))
        for k, line in enumerate(lines):
            builder.text(x0 + PADDING, y0 + PADDING + k * atlas.line_height, line, colours.get(k, base))
    return builder.array()


class Hud:
    def __init__(self, ctx, font_px=FONT_PX):
        import moderngl
        self.moderngl = moderngl
        self.ctx = ctx
        self.atlas = GlyphAtlas(font_px)
        self.texture = ctx.texture(self.atlas.image.size, 1, self.atlas.image.tobytes(), alignment=1)
        self.texture.filter = (moderngl.NEAREST, moderngl.NEAREST)
        self.program = ctx.program(vertex_shader=HUD_VERTEX_SHADER, fragment_shader=HUD_FRAGMENT_SHADER)
        self.capacity = 0
        self.vbo = None
        self.vao = None
        self._grow(6 * 4000)
        log.info("HUD ready (text drawn with Pillow glyphs on a texture, own shader)")

    def _grow(self, vertices):
        if vertices <= self.capacity:
            return
        size = max(vertices, self.capacity * 2)
        if self.vao is not None:
            self.vao.release()
        if self.vbo is not None:
            self.vbo.release()
        self.vbo = self.ctx.buffer(reserve=size * 8 * 4, dynamic=True)
        self.vao = self.ctx.vertex_array(self.program, [(self.vbo, "2f 2f 4f", "in_pos", "in_uv", "in_col")])
        self.capacity = size

    def draw(self, width, height, blocks, labels):
        self.draw_rows(width, height, layout(self.atlas, blocks, labels, width, height))

    def draw_rows(self, width, height, data):
        if len(data) == 0:
            return
        self._grow(len(data))
        self.vbo.write(data.tobytes())
        self.program["u_screen"].value = (float(width), float(height))
        self.program["u_tex"].value = 0
        self.texture.use(0)
        mgl = self.moderngl
        self.ctx.disable(mgl.DEPTH_TEST)
        self.ctx.enable(mgl.BLEND)
        self.ctx.blend_func = mgl.SRC_ALPHA, mgl.ONE_MINUS_SRC_ALPHA
        try:
            self.vao.render(mgl.TRIANGLES, vertices=len(data))
        finally:
            self.ctx.disable(mgl.BLEND)
            self.ctx.enable(mgl.DEPTH_TEST)

    def release(self):
        for obj in (self.vao, self.vbo, self.program, self.texture):
            if obj is not None:
                obj.release()
        log.info("HUD released")
