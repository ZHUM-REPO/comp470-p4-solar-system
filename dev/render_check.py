import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import numpy as np
from PIL import Image

from dev.demo_member3 import DevRenderer, OrbitCamera, build_sandbox, frame_matrices, setup_logging
from sandbox import AU_KM, number

log = logging.getLogger("dev.render_check")

WIDTH, HEIGHT = 1280, 800


def shoot(ctx, fbo, renderer, sb, camera, path):
    fbo.use()
    fbo.clear(0.0, 0.0, 0.02, 1.0, depth=1.0)
    view, proj = frame_matrices(sb, camera, WIDTH, HEIGHT)
    renderer.draw(sb, view, proj)
    sb.draw(view, proj, (WIDTH, HEIGHT), None, ctx)
    data = fbo.read(components=3, alignment=1)
    Image.frombytes("RGB", (WIDTH, HEIGHT), data).transpose(Image.FLIP_TOP_BOTTOM).save(path)
    log.info("saved %s", path)
    return np.asarray(Image.open(path))


def main():
    setup_logging()
    import moderngl
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default=str(ROOT / "docs" / "member3" / "img"))
    args = parser.parse_args()
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    ctx = moderngl.create_context(standalone=True, backend="egl")
    fbo = ctx.simple_framebuffer((WIDTH, HEIGHT))
    renderer = DevRenderer(ctx)
    sb = build_sandbox(real=False)
    camera = OrbitCamera()

    sb.select(sb.index_of["Earth"])
    sb.time.speed_index = 4
    for _ in range(240):
        sb.frame(1 / 60)
    camera.yaw, camera.pitch = 0.9, 0.5
    camera.distance = 1.4e6
    shoot(ctx, fbo, renderer, sb, camera, out / "earth_arrows_trails.png")

    sb.select(sb.index_of["Test particle"])
    camera.reset_for(None)
    camera.distance = 0.03 * AU_KM
    shoot(ctx, fbo, renderer, sb, camera, out / "massless_acceleration.png")

    sb.select(sb.index_of["Jupiter"])
    sb.scale_mass(10.0)
    sb.time.speed_index = 7
    for _ in range(30):
        sb.frame(1 / 60)
    camera.reset_for(number(sb.records[sb.selected], "radius_eq"))
    camera.distance = 1.2e6
    shoot(ctx, fbo, renderer, sb, camera, out / "jupiter_mass_x10_io_on_rails.png")

    sb.show_help = True
    shoot(ctx, fbo, renderer, sb, camera, out / "controls_overlay.png")
    sb.show_help = False

    sb.add_preset("star")
    sb.time.speed_index = 9
    for _ in range(240):
        sb.frame(1 / 60)
    sb.select(sb.root_index())
    sb.trail_mode = 2
    camera.reset_for(None)
    camera.yaw, camera.pitch = 0.0, 1.2
    camera.distance = 60 * AU_KM
    shoot(ctx, fbo, renderer, sb, camera, out / "visitor_star_all_trails.png")
    log.info("render check finished; %d bodies, %d on rails", len(sb.records), int(sb.rails.sum()))
    sb.release()


if __name__ == "__main__":
    main()
