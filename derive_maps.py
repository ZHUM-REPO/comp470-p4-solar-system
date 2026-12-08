import logging
import sys
from pathlib import Path

import numpy as np
from PIL import Image

from assets import SHARP_WIDTH, SUN_MODEL_FILE
from shading import load_glb

log = logging.getLogger(__name__)

OUT_DIR = Path(__file__).with_name("textures")
MAP_WIDTH = 2048
DISC_THRESHOLD = 0.03
CORE_RADIUS = 0.3
EDGE_SAMPLES = 9
INSIDE_TOLERANCE = 1e-9
LARGEST_SOURCE_PIXELS = 21600 * 10800

Image.MAX_IMAGE_PIXELS = LARGEST_SOURCE_PIXELS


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


def open_rgb(source):
    image = Image.open(source)
    if image.mode in ("RGB", "L"):
        return image.convert("RGB")
    if image.mode.startswith("I;16") or image.mode in ("RGB;16", "RGBA;16"):
        values = np.asarray(image, dtype=np.float64)
        return Image.fromarray(np.clip(np.round(values / 257.0), 0, 255).astype(np.uint8)).convert("RGB")
    return image.convert("RGB")


def resample(source, name, width=MAP_WIDTH):
    image = open_rgb(source)
    original = image.size
    if image.width > width:
        image = image.resize((width, width // 2), Image.LANCZOS)
    out = OUT_DIR / f"{name}.jpg"
    image.save(out, quality=92)
    log.info("%s: %s %dx%d -> %s %dx%d", name, Path(source).name, *original, out.name, *image.size)
    return out


def map_directions(lon, lat):
    lon, lat = np.broadcast_arrays(np.asarray(lon, dtype=float), np.asarray(lat, dtype=float))
    cos_lat = np.cos(lat)
    return np.stack([cos_lat * np.cos(lon), np.sin(lat), -cos_lat * np.sin(lon)], axis=-1)


def lon_lat(directions):
    d = directions / np.linalg.norm(directions, axis=-1, keepdims=True)
    return np.arctan2(-d[..., 2], d[..., 0]), np.arcsin(np.clip(d[..., 1], -1.0, 1.0))


def ray_hits(directions, a, b, c, tolerance=INSIDE_TOLERANCE):
    e1, e2 = b - a, c - a
    pvec = np.cross(directions, e2)
    det = pvec @ e1
    safe = np.where(np.abs(det) > 1e-300, det, 1.0)
    tvec = -a
    u = (pvec @ tvec) / safe
    qvec = np.cross(tvec, e1)
    v = (directions @ qvec) / safe
    t = (e2 @ qvec) / safe
    inside = (np.abs(det) > 1e-300) & (u >= -tolerance) & (v >= -tolerance) & (u + v <= 1.0 + tolerance) & (t > 0.0)
    return inside, u, v


def triangle_box(a, b, c, width, height):
    steps = np.linspace(0.0, 1.0, EDGE_SAMPLES)[:, None]
    edges = np.vstack([a + (b - a) * steps, b + (c - b) * steps, c + (a - c) * steps])
    lon, lat = lon_lat(edges)
    poles = np.array([[0.0, 1.0, 0.0], [0.0, -1.0, 0.0]])
    north, south = ray_hits(poles, a, b, c)[0]
    if north or south:
        lat_top = np.pi / 2 if north else lat.max()
        lat_bottom = -np.pi / 2 if south else lat.min()
        columns = np.arange(width)
    else:
        lat_top, lat_bottom = lat.max(), lat.min()
        if lon.max() - lon.min() > np.pi:
            lon = np.where(lon < 0.0, lon + 2.0 * np.pi, lon)
        first = int(np.floor((lon.min() + np.pi) / (2.0 * np.pi) * width)) - 1
        last = int(np.ceil((lon.max() + np.pi) / (2.0 * np.pi) * width)) + 1
        columns = np.arange(first, last + 1) % width
    top = max(int(np.floor((np.pi / 2 - lat_top) / np.pi * height)) - 1, 0)
    bottom = min(int(np.ceil((np.pi / 2 - lat_bottom) / np.pi * height)) + 1, height - 1)
    return np.arange(top, bottom + 1), np.unique(columns)


def sample_clamped(rgb, x, y, box):
    x0, y0, x1, y1 = box
    return sample(rgb, np.clip(x, x0, x1), np.clip(y, y0, y1))


def fill_gaps(out, filled):
    missing = int((~filled).sum())
    rounds = 0
    while not filled.all() and rounds < 8:
        total = np.zeros_like(out)
        count = np.zeros(filled.shape)
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            shifted = np.roll(np.roll(filled, dy, axis=0), dx, axis=1)
            total += np.roll(np.roll(out * filled[..., None], dy, axis=0), dx, axis=1)
            count += shifted
        grow = ~filled & (count > 0)
        out[grow] = total[grow] / count[grow][:, None]
        filled = filled | grow
        rounds += 1
    return missing, int((~filled).sum())


def unwrap_model_map(source, name, width=MAP_WIDTH):
    positions, _, uv, faces, image = load_glb(source)
    if image is None or uv is None:
        raise ValueError(f"{source}: the model has no texture to unwrap")
    rgb = np.asarray(image, dtype=float)
    image_h, image_w = rgb.shape[:2]
    height = width // 2
    lon = (np.arange(width) + 0.5) / width * 2.0 * np.pi - np.pi
    lat = np.pi / 2 - (np.arange(height) + 0.5) / height * np.pi
    out = np.zeros((height, width, 3))
    filled = np.zeros((height, width), dtype=bool)
    texel = np.column_stack([uv[:, 0] * image_w - 0.5, uv[:, 1] * image_h - 0.5])
    for tri in faces:
        a, b, c = positions[tri]
        rows, columns = triangle_box(a, b, c, width, height)
        rr, cc = np.meshgrid(rows, columns, indexing="ij")
        open_ = ~filled[rr, cc]
        if not open_.any():
            continue
        rr, cc = rr[open_], cc[open_]
        directions = map_directions(lon[cc], lat[rr])
        inside, u, v = ray_hits(directions, a, b, c)
        if not inside.any():
            continue
        rr, cc, u, v = rr[inside], cc[inside], u[inside], v[inside]
        corners = texel[tri]
        x = (1.0 - u - v) * corners[0, 0] + u * corners[1, 0] + v * corners[2, 0]
        y = (1.0 - u - v) * corners[0, 1] + u * corners[1, 1] + v * corners[2, 1]
        box = (corners[:, 0].min() + 0.5, corners[:, 1].min() + 0.5, corners[:, 0].max() - 0.5,
               corners[:, 1].max() - 0.5)
        out[rr, cc] = sample_clamped(rgb, x, y, box)
        filled[rr, cc] = True
    missing, left = fill_gaps(out, filled)
    target = OUT_DIR / f"{name}.jpg"
    Image.fromarray(np.clip(np.round(out), 0, 255).astype(np.uint8)).save(target, quality=92)
    log.info("%s: %s map %dx%d unwrapped through the model's %d triangles onto %s %dx%d "
             "(%d pixels between triangles filled from their neighbours, %d left)", name, Path(source).name,
             image_w, image_h, len(faces), target.name, width, height, missing, left)
    return target


def main(downloads):
    downloads = Path(downloads)
    resample(downloads / "PIA15063.jpg", "mercury_messenger")
    resample(downloads / "PIA07782.jpg", "jupiter_cassini")
    resample(downloads / "lroc_color_2k.jpg", "moon_lroc")
    uniform_from_disc(downloads / "PIA18182.jpg", "uranus")
    calibrate_colour(OUT_DIR / "neptune.jpg", downloads / "PIA01492.jpg", "neptune")
    calibrate_colour(OUT_DIR / "saturn.jpg", downloads / "PIA06077.jpg", "saturn", box=(700, 650, 1100, 850))
    unwrap_model_map(downloads / SUN_MODEL_FILE, "sun_vtad")
    resample(downloads / "PIA15063.jpg", "mercury_messenger_sharp", SHARP_WIDTH)
    resample(downloads / "PIA07782.jpg", "jupiter_cassini_sharp", SHARP_WIDTH)
    resample(downloads / "world.topo.bathy.200405.3x21600x10800.jpg", "earth_bmng_200405_sharp", SHARP_WIDTH)
    resample(downloads / "lroc_color_16bit_srgb_8k.tif", "moon_lroc_sharp", SHARP_WIDTH)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")
    main(sys.argv[1] if len(sys.argv) > 1 else ".")
