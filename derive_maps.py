import logging
import sys
from pathlib import Path

import numpy as np
from PIL import Image

log = logging.getLogger(__name__)

OUT_DIR = Path(__file__).with_name("textures")
MAP_WIDTH = 2048
DISC_THRESHOLD = 0.03
CORE_RADIUS = 0.3


def find_disc(image):
    lum = np.asarray(image.convert("L"), dtype=float)
    mask = lum > DISC_THRESHOLD * lum.max()
    ys, xs = np.nonzero(mask)
    cx, cy = xs.mean(), ys.mean()
    radius = np.sqrt(mask.sum() / np.pi)
    log.info("disc centre (%.1f, %.1f), radius %.1f px, %d px inside", cx, cy, radius, mask.sum())
    return cx, cy, radius


def sample(rgb, x, y):
    h, w = rgb.shape[:2]
    x0 = np.clip(np.floor(x).astype(int), 0, w - 2)
    y0 = np.clip(np.floor(y).astype(int), 0, h - 2)
    fx = np.clip(x - x0, 0.0, 1.0)[..., None]
    fy = np.clip(y - y0, 0.0, 1.0)[..., None]
    top = rgb[y0, x0] * (1 - fx) + rgb[y0, x0 + 1] * fx
    bottom = rgb[y0 + 1, x0] * (1 - fx) + rgb[y0 + 1, x0 + 1] * fx
    return top * (1 - fy) + bottom * fy


def disc_core(rgb, cx, cy, radius, fraction=CORE_RADIUS):
    h, w = rgb.shape[:2]
    yy, xx = np.mgrid[:h, :w]
    inside = np.hypot(xx - cx, yy - cy) < fraction * radius
    return rgb[inside].reshape(-1, 3)


def uniform_from_disc(source, name):
    image = Image.open(source).convert("RGB")
    rgb = np.asarray(image, dtype=float)
    cx, cy, radius = find_disc(image)
    core = disc_core(rgb, cx, cy, radius)
    colour = np.median(core, axis=0)
    out = OUT_DIR / f"{name}_uniform.jpg"
    Image.fromarray(np.tile(colour.astype(np.uint8), (32, 64, 1))).save(out, quality=95)
    log.info("%s: uniform map %s = median colour %s of the central %.0f%% of the disc in %s (spread %s)", name,
             out.name, colour.round(1), 100 * CORE_RADIUS, Path(source).name, core.std(axis=0).round(1))
    return out


def calibrate_colour(map_path, photo_path, name, box=None):
    image = Image.open(map_path).convert("RGB")
    rgb = np.asarray(image, dtype=float)
    photo_image = Image.open(photo_path).convert("RGB")
    photo = np.asarray(photo_image, dtype=float)
    if box is None:
        cx, cy, radius = find_disc(photo_image)
        region = disc_core(photo, cx, cy, radius)
        where = f"the central {100 * CORE_RADIUS:.0f}% of the disc"
    else:
        x0, y0, x1, y1 = box
        region = photo[y0:y1, x0:x1].reshape(-1, 3)
        where = f"the box {box}"
    bright = region[region.mean(axis=1) > np.percentile(region.mean(axis=1), 50)]
    target = bright.mean(axis=0)
    current = rgb.reshape(-1, 3).mean(axis=0)
    gain = (target / target.mean()) / (current / current.mean())
    out = OUT_DIR / f"{name}_calibrated.jpg"
    Image.fromarray(np.clip(rgb * gain, 0, 255).astype(np.uint8)).save(out, quality=92)
    log.info("%s: colour ratios of %s matched to %s of %s (photo mean %s, map mean %s, channel gains %s) -> %s",
             name, Path(map_path).name, where, Path(photo_path).name, target.round(1), current.round(1),
             gain.round(3), out.name)
    return out


def resample(source, name, width=MAP_WIDTH):
    image = Image.open(source).convert("RGB")
    original = image.size
    if image.width > width:
        image = image.resize((width, width // 2), Image.LANCZOS)
    out = OUT_DIR / f"{name}.jpg"
    image.save(out, quality=92)
    log.info("%s: %s %dx%d -> %s %dx%d", name, Path(source).name, *original, out.name, *image.size)
    return out


def main(downloads):
    downloads = Path(downloads)
    resample(downloads / "PIA15063.jpg", "mercury_messenger")
    resample(downloads / "PIA07782.jpg", "jupiter_cassini")
    resample(downloads / "lroc_color_2k.jpg", "moon_lroc")
    uniform_from_disc(downloads / "PIA18182.jpg", "uranus")
    calibrate_colour(OUT_DIR / "neptune.jpg", downloads / "PIA01492.jpg", "neptune")
    calibrate_colour(OUT_DIR / "saturn.jpg", downloads / "PIA06077.jpg", "saturn", box=(700, 650, 1100, 850))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
