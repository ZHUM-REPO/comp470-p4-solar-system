import logging
import platform
import sys
from pathlib import Path

import glfw
import numpy as np
from OpenGL import GL

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from common import App

log = logging.getLogger("evidence.depth_bits")

LOG_FILE = HERE / "evidence.log"
EXPECTED_BITS = 24


def setup_logging():
    handler = logging.FileHandler(LOG_FILE, mode="a", encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
    root = logging.getLogger()
    root.addHandler(handler)
    root.setLevel(logging.INFO)

    def hook(kind, value, tb):
        logging.getLogger("evidence").critical("crash", exc_info=(kind, value, tb))
        sys.__excepthook__(kind, value, tb)

    sys.excepthook = hook


class Probe(App):
    def __init__(self):
        super().__init__("Depth buffer check", width=320, height=200)


def as_int(value):
    return int(np.asarray(value).reshape(-1)[0])


def main():
    setup_logging()
    app = Probe()
    try:
        app.ctx.screen.use()
        GL.glBindFramebuffer(GL.GL_DRAW_FRAMEBUFFER, 0)
        bits = as_int(GL.glGetFramebufferAttachmentParameteriv(
            GL.GL_DRAW_FRAMEBUFFER, GL.GL_DEPTH, GL.GL_FRAMEBUFFER_ATTACHMENT_DEPTH_SIZE))
        samples = as_int(GL.glGetIntegerv(GL.GL_SAMPLES))
        info = app.ctx.info
        renderer = info.get("GL_RENDERER", "?")
        vendor = info.get("GL_VENDOR", "?")
        version = info.get("GL_VERSION", "?")
    finally:
        glfw.terminate()
    lines = [
        f"Machine: {platform.node()} ({platform.system()} {platform.release()})",
        f"GPU: {renderer} ({vendor}), OpenGL {version}",
        f"Window made by common.App exactly as the program makes it ({samples} samples per pixel)",
        f"Depth buffer: {bits} bits",
    ]
    if bits == EXPECTED_BITS:
        lines.append(f"OK: the title's depth step d^2/(near*2^{EXPECTED_BITS}) matches this machine.")
    elif bits > 0:
        lines.append(f"NOT {EXPECTED_BITS} BITS: use --bits {bits} with evidence/depth_step.py "
                     f"and tell ZZ, because the title's formula assumes 2^{EXPECTED_BITS}.")
    else:
        lines.append("The driver did not report the depth size; note this in the evidence and the report.")
    for line in lines:
        print(line)
        log.info(line)


if __name__ == "__main__":
    main()
