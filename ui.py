import logging
import math
from dataclasses import dataclass
from datetime import datetime

import glfw

import bodies
import facts
import hud
import sandbox
import solar

log = logging.getLogger(__name__)

MARGIN = 12
BAR_H = 46
BUTTON_W = 40
BUTTON_H = 32
GAP = 6
SECTION_GAP = 14
PAD = 10
PANEL_TOP_GAP = 10
PANEL_MAX_FRACTION = 0.42
PANEL_BUTTON_H = 28
TOOLTIP_GAP = 6
TOOLTIP_PAD = 4
FPS_PAD = 6
FORMULA_MAX_W = 560
FORMULA_MIN_W = 300
FORMULA_WIDTH_FRACTION = 0.38
ITEM_GAP = 3
LABEL_PAD = 4
LABEL_GAP = 8
LABEL_REACH = 60
SCALE_TOP = 4
SCALE_MARK = 8
SCALE_AXIS_H = 2
SCALE_TICK_EVERY = 4
RESTART_CONFIRM_S = 3.0
START_TEXT = f"{bodies.START_EPOCH.day} {bodies.START_EPOCH:%b %Y}"

PANEL = (0.03, 0.04, 0.09, 0.82)
BORDER = (0.32, 0.36, 0.50, 0.60)
BUTTON = (0.14, 0.16, 0.24, 0.95)
BUTTON_HOVER = (0.25, 0.29, 0.42, 1.0)
BUTTON_PRESSED = (0.36, 0.41, 0.58, 1.0)
BUTTON_ON = (0.60, 0.42, 0.10, 1.0)
BUTTON_DISABLED = (0.09, 0.10, 0.14, 0.90)
TEXT = (0.92, 0.94, 1.0, 1.0)
TEXT_DIM = (0.46, 0.48, 0.56, 1.0)
TITLE = (1.0, 1.0, 0.6, 1.0)
PAUSED = (1.0, 0.78, 0.35, 1.0)
ICON = (0.96, 0.97, 1.0, 1.0)
TOOLTIP = (0.0, 0.0, 0.0, 0.88)
FORMULA = (0.80, 0.92, 1.0, 1.0)
LABEL_BOX = (0.0, 0.0, 0.0, 0.55)
LABEL_BOX_SOLID = (0.0, 0.0, 0.0, 0.94)
SCALE_AXIS = (0.55, 0.60, 0.75, 1.0)

ACTIONS = {
    "slower": (glfw.KEY_COMMA, 0, "Slower (, or -)"),
    "pause": (glfw.KEY_SPACE, 0, "Pause / play (Space)"),
    "faster": (glfw.KEY_PERIOD, 0, "Faster (. or +)"),
    "restart": (glfw.KEY_R, 0, f"Restart from {START_TEXT} (R): press or click twice within {RESTART_CONFIRM_S:g} s"),
    "mass_up": (glfw.KEY_M, 0, "Multiply the mass by 10 (M)"),
    "mass_down": (glfw.KEY_M, glfw.MOD_SHIFT, "Divide the mass by 10 (Shift+M)"),
    "delete": (glfw.KEY_DELETE, 0, "Delete this body (Delete or X)"),
    "scenarios": (None, 0, "What-if scenarios and the way back to the original"),
    "original": (None, 0, f"Back to the original solar system on {START_TEXT}, right away"),
    "vsync": (None, 0, "Vsync on: the frame rate follows your screen. Off: it can go higher"),
    "formula_prev": (glfw.KEY_B, glfw.MOD_SHIFT, "Previous black hole formula (Shift+B)"),
    "formula_next": (glfw.KEY_B, 0, "Next black hole formula (B): one formula at a time"),
    "black_hole": (None, 0, "Same mass, event horizon radius 2GM/c\u00b2 (NASA): orbits stay, starlight bends"),
    "jupiter_star": (None, 0, "Jupiter gets the Sun's mass, size and light; its moons are swallowed"),
    "sun_vanishes": (None, 0, "The Sun's gravity and light switch off"),
    "sun_double": (None, 0, "The Sun's mass doubles; its light stays the same"),
    "visitor_star": (None, 0, "A star as heavy as the Sun, from 150 AU out at 25 km/s"),
    "jupiter_planet": (None, 0, "A planet as heavy as Jupiter, on a circular orbit at 3 AU"),
}

MENU_ITEMS = ["original", "black_hole", "jupiter_star", "sun_vanishes", "sun_double", "visitor_star",
              "jupiter_planet"]
MENU_LABELS = {"original": "Original solar system", "black_hole": "The Sun becomes a black hole",
               "jupiter_star": "Jupiter becomes a second Sun", "sun_vanishes": "The Sun vanishes",
               "sun_double": "Twice the Sun's mass", "visitor_star": "A star flies through",
               "jupiter_planet": "A second Jupiter at 3 AU"}


def menu_state(box, name):
    sun = box.kinds[box.index_of["Sun"]] if "Sun" in box.index_of else None
    jupiter = box.kinds[box.index_of["Jupiter"]] if "Jupiter" in box.index_of else None
    sun_gone = {None: "the Sun has been deleted", "vanished": "the Sun has vanished"}.get(sun)
    if name == "black_hole":
        ok, why = sun == "star", sun_gone or "the Sun is already a black hole"
    elif name == "jupiter_star":
        ok, why = jupiter == "planet", "Jupiter has been deleted" if jupiter is None else "Jupiter is already a star"
    elif name in ("sun_vanishes", "sun_double"):
        ok, why = sun in ("star", "black hole"), sun_gone
    elif name == "jupiter_planet":
        ok, why = sun in ("star", "black hole"), f"{sun_gone}, so there is nothing for it to orbit"
    else:
        ok, why = True, ""
    return ok, "" if ok else why

PANEL_BUTTONS = [("mass_up", "Mass ×10"), ("mass_down", "Mass ×0.1"), ("delete", "Delete")]


@dataclass
class Button:
    name: str
    rect: tuple
    label: str = ""
    icon: str = ""
    enabled: bool = True
    active: bool = False
    reason: str = ""

    def contains(self, xy):
        if xy is None:
            return False
        x0, y0, x1, y1 = self.rect
        return x0 <= xy[0] < x1 and y0 <= xy[1] < y1


def inside(rect, xy):
    if xy is None:
        return False
    x0, y0, x1, y1 = rect
    return x0 <= xy[0] < x1 and y0 <= xy[1] < y1


SOURCE_WORDS = {"observed": "NOAA, observed", "predicted": "NOAA forecast"}


def sunspot_line(box):
    when = solar.when_from(box.time.start, box.time.t)
    key, value, kind = solar.month_value(when)
    if kind == "repeat":
        source = f"repeats {datetime.strptime(key, '%Y-%m'):%b %Y}"
    else:
        source = SOURCE_WORDS[kind]
    return f"  {when:%b %Y}: sunspot no. {value:.1f} ({source})"


def panel_lines(box, hole_lines=None):
    lines = box.info_lines()
    name = box.names[box.selected]
    if hole_lines and box.kinds[box.selected] == "black hole":
        k = lines.index("") if "" in lines else len(lines)
        return lines[:k] + [""] + list(hole_lines) + lines[k:], k + 1
    extra = facts.panel_lines(name)
    if not extra or box.kinds[box.selected] != ("star" if name == "Sun" else "planet"):
        return lines, None
    if name == "Sun":
        extra = extra + [sunspot_line(box)]
    k = lines.index("") if "" in lines else len(lines)
    return lines[:k] + [""] + extra + lines[k:], k + 1


def status_box(box, atlas, width, height):
    lines = [line for line in box.status_lines() if line is not None]
    if not lines:
        return None
    return hud.block_rect(atlas, lines, "bl", width, height)


def fit_lines(atlas, lines, fits, limit):
    if len(lines) <= fits:
        return lines, 0
    keep = max(fits - 1, 1)
    hidden = len(lines) - keep
    noun = "line" if hidden == 1 else "lines"
    more = f"+ {hidden} more {noun} (make the window taller)"
    if atlas.text_width(more) > limit:
        more = f"+ {hidden} more {noun}"
    return lines[:keep] + [more], hidden


def wrap(atlas, text, limit):
    rows, row = [], ""
    for word in text.split():
        longer = f"{row} {word}" if row else word
        if row and atlas.text_width(longer) > limit:
            rows.append(row)
            row = word
        else:
            row = longer
    return rows + [row] if row else rows


def flow(atlas, items, limit, gap):
    rows, row, used = [], [], 0.0
    for text, colour in items:
        w = atlas.text_width(text)
        if row and used + gap + w > limit:
            rows.append(row)
            row, used = [], 0.0
        row.append((text if not row else " " * ITEM_GAP + text, colour))
        used += w + (gap if len(row) > 1 else 0.0)
    return rows + [row] if row else rows


def clip_text(atlas, text, limit):
    if atlas.text_width(text) <= limit:
        return text
    while text and atlas.text_width(text + "...") > limit:
        text = text[:-1]
    return text + "..."


class UIBuilder(hud.QuadBuilder):
    def tri(self, p0, p1, p2, colour):
        u, v = self.atlas.solid_uv
        r, g, b, a = colour
        for x, y in (p0, p1, p2):
            self.rows.append((x, y, u, v, r, g, b, a))

    def frame(self, rect, fill, edge):
        x0, y0, x1, y1 = rect
        self.rect(x0 - 1, y0 - 1, x1 + 1, y1 + 1, edge)
        self.rect(x0, y0, x1, y1, fill)


def draw_icon(out, icon, cx, cy, colour):
    if icon == "menu_down":
        out.tri((cx - 5, cy - 3), (cx + 5, cy - 3), (cx, cy + 3), colour)
    elif icon == "menu_up":
        out.tri((cx - 5, cy + 3), (cx + 5, cy + 3), (cx, cy - 3), colour)
    if icon == "play":
        out.tri((cx - 5, cy - 8), (cx - 5, cy + 8), (cx + 8, cy), colour)
    elif icon == "pause":
        out.rect(cx - 7, cy - 8, cx - 2, cy + 8, colour)
        out.rect(cx + 2, cy - 8, cx + 7, cy + 8, colour)
    elif icon == "faster":
        out.tri((cx - 10, cy - 7), (cx - 10, cy + 7), (cx, cy), colour)
        out.tri((cx, cy - 7), (cx, cy + 7), (cx + 10, cy), colour)
    elif icon == "slower":
        out.tri((cx + 10, cy - 7), (cx + 10, cy + 7), (cx, cy), colour)
        out.tri((cx, cy - 7), (cx, cy + 7), (cx - 10, cy), colour)
    elif icon == "next":
        out.tri((cx - 4, cy - 6), (cx - 4, cy + 6), (cx + 5, cy), colour)
    elif icon == "prev":
        out.tri((cx + 4, cy - 6), (cx + 4, cy + 6), (cx - 5, cy), colour)


class ControlUI:
    def __init__(self):
        self.buttons = []
        self.panels = []
        self.panel_raised = False
        self.menu_open = False
        self.vsync = False
        self.hole_lines = None
        self.hole_labels = []
        self.label_rects = []
        self.formula = None
        self.column_bottom = None
        self.body_rect = None
        self.formula_rect = None
        self.fps = None
        self.fps_rect = None
        self.hover = None
        self.pressed = None
        self.captured = False
        self.hud = None
        self.failed = False
        self._speed_slot = None
        self._panel_cut = None
        self._formula_cut = None
        self.broken = set()
        self.restart_armed = False

    def speed_slot(self, atlas):
        if self._speed_slot is None:
            longest = max((f"{label}/s (×{rate:,.0f})" for rate, label in sandbox.SPEEDS), key=atlas.text_width)
            self._speed_slot = atlas.text_width(longest)
        return self._speed_slot

    def build(self, box, atlas, width, height):
        out = UIBuilder(atlas)
        buttons, panels = [], []
        self.safely("black hole labels", self.world_labels, out, atlas, width, height)
        self.time_bar(out, box, atlas, width, buttons, panels)
        self.scenarios_menu(out, box, atlas, panels[-1], buttons, panels)
        self.fps_rect = self.fps_counter(out, box, atlas, width, height)
        self.body_rect = None
        self.formula_rect = None
        if box.show_panel and not box.show_help:
            self.body_panel(out, box, atlas, width, height, buttons, panels)
        if self.formula is not None and not self.menu_open and not box.show_help:
            self.safely("black hole formula box", self.formula_box, out, box, atlas, width, height, buttons, panels)
        self.buttons, self.panels = buttons, panels
        for button in buttons:
            self.draw_button(out, atlas, button)
        self.tooltip(out, atlas, width, height)
        return out.array()

    def safely(self, what, draw, *args):
        if what in self.broken:
            return
        try:
            draw(*args)
        except Exception:
            self.broken.add(what)
            self.formula_rect = None
            log.exception("the %s failed and is off from now on; the rest of the controls go on", what)

    def time_bar(self, out, box, atlas, width, buttons, panels):
        time = box.time
        date = time.date_text(seconds=True)
        speed = time.rate_text()
        slot = max(self.speed_slot(atlas), atlas.text_width(speed))
        restart_w = atlas.text_width("Restart") + 2 * PAD
        buttons_w = 3 * BUTTON_W + 2 * GAP

        def inner_width(date_w, slot_w):
            return buttons_w + SECTION_GAP + (date_w + SECTION_GAP if date_w else 0.0) + slot_w + SECTION_GAP + restart_w

        room = width - 2 * MARGIN - 2 * PAD
        date_w = atlas.text_width(date)
        if inner_width(date_w, slot) > room:
            slot = atlas.text_width(speed)
        if inner_width(date_w, slot) > room:
            date = date.replace(" TDB", "")
            date_w = atlas.text_width(date)
        if inner_width(date_w, slot) > room:
            date, date_w = "", 0.0
        inner = inner_width(date_w, slot)
        x0 = round(max((width - inner - 2 * PAD) / 2, MARGIN))
        rect = (x0, MARGIN, x0 + inner + 2 * PAD, MARGIN + BAR_H)
        out.frame(rect, PANEL, BORDER)
        panels.append(rect)
        top = MARGIN + (BAR_H - BUTTON_H) / 2
        x = x0 + PAD
        slowest = time.speed_index <= 0
        fastest = time.speed_index >= len(sandbox.SPEEDS) - 1
        for name, icon, enabled, reason in (
                ("slower", "slower", not slowest, "already the slowest speed"),
                ("pause", "play" if time.paused else "pause", True, ""),
                ("faster", "faster", not fastest, "already the fastest speed")):
            buttons.append(Button(name, (x, top, x + BUTTON_W, top + BUTTON_H), icon=icon, enabled=enabled,
                                  reason=reason))
            x += BUTTON_W + GAP
        x += SECTION_GAP - GAP
        text_y = MARGIN + (BAR_H - atlas.line_height) / 2 + 1
        if date:
            out.text(x, text_y, date, TEXT)
            x += date_w + SECTION_GAP
        out.text(x + (slot - atlas.text_width(speed)) / 2, text_y, speed, PAUSED if time.paused else TEXT)
        x += slot + SECTION_GAP
        buttons.append(Button("restart", (x, top, x + restart_w, top + BUTTON_H), label="Restart",
                              active=self.restart_armed))

    def menu_label(self, name):
        if name == "vsync":
            return f"Vsync: {'on' if self.vsync else 'off'}"
        return MENU_LABELS.get(name, name)

    def scenarios_menu(self, out, box, atlas, bar, buttons, panels):
        label = "Scenarios   "
        w = atlas.text_width(label) + 2 * PAD
        x0, y0 = MARGIN, MARGIN + (BAR_H - BUTTON_H) / 2
        if x0 + w + GAP > bar[0]:
            y0 = bar[3] + GAP
        button = Button("scenarios", (x0, y0, x0 + w, y0 + BUTTON_H), label=label, active=self.menu_open)
        buttons.append(button)
        panels.append(button.rect)
        self.column_bottom = button.rect[3] + GAP + BUTTON_H
        if not self.menu_open:
            text = self.menu_label("vsync")
            top = button.rect[3] + GAP
            vsync = Button("vsync", (x0, top, x0 + max(w, atlas.text_width(text) + 2 * PAD), top + BUTTON_H), label=text,
                           active=self.vsync)
            buttons.append(vsync)
            panels.append(vsync.rect)
            return
        labels = [self.menu_label(name) for name in MENU_ITEMS]
        item_w = max(atlas.text_width(text) for text in labels) + 2 * PAD
        top = button.rect[3] + GAP
        rect = (x0, top, x0 + item_w + 2 * PAD, top + 2 * PAD + len(labels) * PANEL_BUTTON_H + (len(labels) - 1) * GAP)
        out.frame(rect, PANEL, BORDER)
        panels.append(rect)
        y = top + PAD
        for name, text in zip(MENU_ITEMS, labels):
            enabled, reason = menu_state(box, name)
            buttons.append(Button(name, (x0 + PAD, y, x0 + PAD + item_w, y + PANEL_BUTTON_H), label=text,
                                  enabled=enabled, reason=reason))
            y += PANEL_BUTTON_H + GAP

    def fps_counter(self, out, box, atlas, width, height):
        if self.fps is None:
            return None
        text = f"{self.fps:.0f} fps"
        w = atlas.text_width("0000 fps") + 2 * FPS_PAD
        h = atlas.line_height + 2 * FPS_PAD
        bottom = height - MARGIN
        status = status_box(box, atlas, width, height)
        if status is not None and status[2] + GAP > width - MARGIN - w and status[1] < bottom:
            bottom = status[1] - GAP
        rect = (width - MARGIN - w, bottom - h, width - MARGIN, bottom)
        out.frame(rect, PANEL, BORDER)
        out.text(rect[2] - FPS_PAD - atlas.text_width(text), rect[1] + FPS_PAD, text, TEXT)
        return rect

    def body_panel(self, out, box, atlas, width, height, buttons, panels):
        lines, header = panel_lines(box, self.hole_lines)
        labels = [label for _, label in PANEL_BUTTONS]
        button_widths = [atlas.text_width(label) + 2 * PAD for label in labels]
        buttons_w = sum(button_widths) + GAP * (len(button_widths) - 1)
        text_w = max(atlas.text_width(line) for line in lines) if lines else 0.0
        w = max(min(max(text_w, buttons_w) + 2 * PAD, PANEL_MAX_FRACTION * width), buttons_w + 2 * PAD)
        x1 = width - MARGIN
        x0 = x1 - w
        y0 = MARGIN + BAR_H + PANEL_TOP_GAP
        floor = height - MARGIN if self.fps_rect is None else self.fps_rect[1] - GAP
        status = status_box(box, atlas, width, height)
        raised = status is not None and status[2] + GAP > x0
        self.panel_raised = raised
        if raised:
            floor = min(floor, status[1] - GAP)
        room = floor - y0 - 2 * PAD - GAP - PANEL_BUTTON_H
        fits = max(int(room // atlas.line_height), 1)
        full = len(lines)
        lines, hidden = fit_lines(atlas, lines, fits, w - 2 * PAD)
        cut = (box.selected, hidden, raised, width, height)
        if cut != self._panel_cut:
            self._panel_cut = cut
            if hidden:
                log.debug("body panel for %s leaves out its last %d of %d lines in a %dx%d window%s",
                          box.names[box.selected], hidden, full, width, height,
                          ", kept above the status box" if raised else "")
        y1 = y0 + 2 * PAD + len(lines) * atlas.line_height + GAP + PANEL_BUTTON_H
        rect = (round(x0), y0, round(x1), round(y1))
        out.frame(rect, PANEL, BORDER)
        panels.append(rect)
        self.body_rect = rect
        limit = w - 2 * PAD
        for k, line in enumerate(lines):
            colour = TITLE if k in (0, header) else TEXT_DIM if hidden and k == len(lines) - 1 else TEXT
            out.text(x0 + PAD, y0 + PAD + k * atlas.line_height, clip_text(atlas, line, limit), colour)
        i = box.selected
        published = sandbox.number(box.records[i], "gm")
        has_mass = published is not None and published > 0.0
        is_root = int(box.parent_idx[i]) < 0
        state = {
            "mass_up": (has_mass, "no published mass: it feels gravity but does not pull"),
            "mass_down": (has_mass, "no published mass: it feels gravity but does not pull"),
            "delete": (not is_root, "the root of the scene cannot be deleted"),
        }
        x = x0 + PAD
        top = y1 - PAD - PANEL_BUTTON_H
        for (name, label), bw in zip(PANEL_BUTTONS, button_widths):
            enabled, reason = state[name]
            buttons.append(Button(name, (x, top, x + bw, top + PANEL_BUTTON_H), label=label, enabled=enabled,
                                  reason=reason))
            x += bw + GAP

    def world_labels(self, out, atlas, width, height):
        placed = []
        for x, y, text, colour, align in self.hole_labels:
            if not (-LABEL_REACH <= x <= width + LABEL_REACH and -LABEL_REACH <= y <= height + LABEL_REACH):
                continue
            w = atlas.text_width(text) + 2 * LABEL_PAD
            h = atlas.line_height + 2
            if align == "centre":
                x0, y0 = x - w / 2, y - h / 2
            elif align == "above":
                x0, y0 = x - w / 2, y - LABEL_GAP - h
            elif align == "below":
                x0, y0 = x - w / 2, y + LABEL_GAP
            elif align == "left" or x - LABEL_GAP - w < MARGIN:
                x0, y0 = x + LABEL_GAP, y - h / 2
            else:
                x0, y0 = x - LABEL_GAP - w, y - h / 2
            x0 = round(min(max(x0, MARGIN), max(width - MARGIN - w, MARGIN)))
            y0 = round(min(max(y0, MARGIN), max(height - MARGIN - h, MARGIN)))
            rect = (x0, y0, x0 + w, y0 + h)
            if any(rect[0] < other[2] and other[0] < rect[2] and rect[1] < other[3] and other[1] < rect[3]
                   for other in placed):
                continue
            placed.append(rect)
            out.rect(*rect, LABEL_BOX_SOLID if align == "centre" else LABEL_BOX)
            out.text(x0 + LABEL_PAD, y0 + 1, text, tuple(colour[:3]) + (1.0,))
        self.label_rects = placed

    def formula_rows(self, atlas, info, limit):
        body, sources = [[(info["title"], TITLE)]], []
        for kind, payload in info["lines"]:
            if kind == "items":
                body.extend(flow(atlas, payload, limit, ITEM_GAP * atlas.text_width(" ")))
            elif kind == "source":
                sources.extend([(piece, TEXT_DIM)] for piece in wrap(atlas, payload, limit))
            elif kind == "formula" and atlas.text_width(payload) <= limit:
                body.append([(payload, FORMULA)])
            else:
                colour = FORMULA if kind == "formula" else TEXT
                body.extend([(piece, colour)] for piece in wrap(atlas, payload, limit))
        if not info.get("drawn", True):
            body.append([("The drawings are off: press P to show them.", PAUSED)])
        return body, sources

    def scale_height(self, atlas, scale):
        if not scale:
            return 0
        return SCALE_TOP + atlas.line_height * (2 + len(scale["marks"])) + SCALE_MARK + SCALE_AXIS_H + 10

    def draw_scale(self, out, atlas, scale, x0, y, w):
        low, high = scale["decades"]
        marks = scale["marks"]

        def at(value):
            return x0 + min(max((math.log10(value) - low) / (high - low), 0.0), 1.0) * w

        y += SCALE_TOP
        for k, (value, _, colour) in enumerate(marks):
            digit = str(k + 1)
            out.text(at(value) - atlas.text_width(digit) / 2, y, digit, colour)
        y += atlas.line_height
        for value, _, colour in marks:
            x = at(value)
            out.tri((x - 5, y), (x + 5, y), (x, y + SCALE_MARK), colour)
        y += SCALE_MARK + 1
        out.rect(x0, y, x0 + w, y + SCALE_AXIS_H, SCALE_AXIS)
        for decade in range(low, high + 1):
            x = round(x0 + (decade - low) / (high - low) * w)
            tick = 6 if (decade - low) % SCALE_TICK_EVERY == 0 else 3
            out.rect(x - 1, y, x + 1, y + SCALE_AXIS_H + tick, SCALE_AXIS)
        y += SCALE_AXIS_H + 9
        for decade in range(low, high + 1, SCALE_TICK_EVERY):
            text = "1 K" if decade == 0 else f"10{str(decade).translate(hud.SUPERSCRIPT)} K"
            x = x0 + (decade - low) / (high - low) * w - atlas.text_width(text) / 2
            out.text(min(max(x, x0), x0 + w - atlas.text_width(text)), y, text, TEXT_DIM)
        y += atlas.line_height
        for k, (_, label, colour) in enumerate(marks):
            out.text(x0, y, f"{k + 1}  {label}", colour)
            y += atlas.line_height

    def formula_fit(self, atlas, info, limit, room):
        body, sources = self.formula_rows(atlas, info, limit)
        scale = info.get("scale")
        line = atlas.line_height
        left_out = []
        if (len(body) + len(sources)) * line + self.scale_height(atlas, scale) > room and scale:
            scale = None
            left_out.append("the temperature scale")
        if (len(body) + len(sources)) * line > room and sources:
            sources = []
            left_out.append("the source line")
        keep = max(int(room // line), 2)
        if len(body) > keep:
            left_out.append(f"{len(body) - keep} lines of text")
            body = body[:keep]
        return body, sources, scale, left_out

    def formula_box(self, out, box, atlas, width, height, buttons, panels):
        info = self.formula
        x0 = MARGIN
        y0 = (self.column_bottom if self.column_bottom is not None else MARGIN + BAR_H) + GAP
        right = self.body_rect[0] - GAP if self.body_rect is not None else width - MARGIN
        w = min(max(FORMULA_WIDTH_FRACTION * width, FORMULA_MIN_W), FORMULA_MAX_W, right - x0)
        status = status_box(box, atlas, width, height)
        floor = status[1] - GAP if status is not None else height - MARGIN
        head = 2 * PAD + PANEL_BUTTON_H + GAP
        room = floor - y0 - head
        if w < FORMULA_MIN_W or room < 2 * atlas.line_height:
            cut = (info["view"], "hidden", width, height)
            if cut != self._formula_cut:
                self._formula_cut = cut
                log.debug("no room for the black hole formula box in a %dx%d window; B still changes the formula", width,
                          height)
            return
        limit = w - 2 * PAD
        body, sources, scale, left_out = self.formula_fit(atlas, info, limit, room)
        cut = (info["view"], tuple(left_out), width, height)
        if cut != self._formula_cut:
            self._formula_cut = cut
            if left_out:
                log.debug("formula box for %s leaves out %s in a %dx%d window", info["title"], ", ".join(left_out), width,
                          height)
        h = head + (len(body) + len(sources)) * atlas.line_height + self.scale_height(atlas, scale)
        rect = (x0, round(y0), round(x0 + w), round(y0 + h))
        out.frame(rect, PANEL, BORDER)
        panels.append(rect)
        self.formula_rect = rect
        x, top = x0 + PAD, y0 + PAD
        buttons.append(Button("formula_prev", (x, top, x + BUTTON_W, top + PANEL_BUTTON_H), icon="prev"))
        x += BUTTON_W + GAP
        label = "Next formula   "
        next_w = atlas.text_width(label) + 2 * PAD
        buttons.append(Button("formula_next", (x, top, x + next_w, top + PANEL_BUTTON_H), label=label))
        counter = "all 9 formulas" if info["view"] == "all" else f"formula {info['counter']}"
        if x + next_w + GAP + atlas.text_width(counter) <= x0 + w - PAD:
            out.text(x0 + w - PAD - atlas.text_width(counter), top + (PANEL_BUTTON_H - atlas.line_height) / 2 + 1, counter,
                     TEXT_DIM)
        y = top + PANEL_BUTTON_H + GAP

        def write(rows, y):
            for row in rows:
                pen = x0 + PAD
                for text, colour in row:
                    pen = out.text(pen, y, clip_text(atlas, text, limit), colour)
                y += atlas.line_height
            return y

        y = write(body, y)
        if scale:
            self.draw_scale(out, atlas, scale, x0 + PAD, y, limit)
            y += self.scale_height(atlas, scale)
        write(sources, y)

    def draw_button(self, out, atlas, button):
        hovered = button.contains(self.hover)
        if not button.enabled:
            fill = BUTTON_DISABLED
        elif self.pressed == button.name and hovered:
            fill = BUTTON_PRESSED
        elif button.active:
            fill = BUTTON_ON
        elif hovered:
            fill = BUTTON_HOVER
        else:
            fill = BUTTON
        x0, y0, x1, y1 = button.rect
        out.rect(x0, y0, x1, y1, fill)
        colour = ICON if button.enabled else TEXT_DIM
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        if button.icon:
            draw_icon(out, button.icon, cx, cy, colour)
        else:
            out.text(cx - atlas.text_width(button.label) / 2, cy - atlas.line_height / 2 + 1, button.label, colour)
        if button.name == "scenarios":
            draw_icon(out, "menu_up" if self.menu_open else "menu_down", x1 - PAD - 8, cy, colour)
        elif button.name == "formula_next":
            draw_icon(out, "next", x1 - PAD - 6, cy, colour)

    def tooltip(self, out, atlas, width, height):
        button = self.button_at(self.hover)
        if button is None:
            return
        text = ACTIONS[button.name][2]
        if button.name == "vsync":
            text = "Vsync is on: click to let the frame rate go higher" if self.vsync else \
                "Vsync is off: click to follow your screen's refresh rate"
        if button.name == "restart" and self.restart_armed:
            text = f"Click again to restart from {START_TEXT}"
        room = width - 2 * MARGIN - 2 * PAD
        if not button.enabled and button.reason:
            joined = f"{text}: {button.reason}"
            text = joined if atlas.text_width(joined) <= room else button.reason[:1].upper() + button.reason[1:]
        text = clip_text(atlas, text, room)
        w = atlas.text_width(text) + 2 * PAD
        h = atlas.line_height + 2 * TOOLTIP_PAD
        x = min(max(button.rect[0], MARGIN), width - MARGIN - w)
        y = button.rect[3] + TOOLTIP_GAP
        if y + h > height - MARGIN:
            y = button.rect[1] - TOOLTIP_GAP - h
        out.rect(x, y, x + w, y + h, TOOLTIP)
        out.text(x + PAD, y + TOOLTIP_PAD, text, TEXT)

    def contains(self, xy):
        return any(inside(rect, xy) for rect in self.panels)

    def button_at(self, xy):
        return next((button for button in self.buttons if button.contains(xy)), None)

    def press(self, xy):
        if not self.contains(xy):
            if self.menu_open:
                self.menu_open = False
                log.debug("scenarios menu closed by a click outside it")
                return True
            return False
        button = self.button_at(xy)
        self.pressed = button.name if button is not None and button.enabled else None
        self.captured = True
        return True

    def release(self, xy):
        if not self.captured:
            return None
        name, self.pressed, self.captured = self.pressed, None, False
        if name is None:
            return None
        button = self.button_at(xy)
        if button is not None and button.name == name and button.enabled:
            return name
        log.debug("button %s released outside itself; nothing done", name)
        return None

    def draw(self, ctx, box, width, height):
        if self.failed:
            return
        try:
            if self.hud is None:
                self.hud = hud.Hud(ctx)
                log.info("time bar and body panel ready")
            self.hud.draw_rows(width, height, self.build(box, self.hud.atlas, width, height))
        except Exception:
            log.exception("time bar and body panel failed; the keys still work and the old panels come back")
            self.failed = True

    def release_gl(self):
        if self.hud is not None:
            self.hud.release()
            self.hud = None
