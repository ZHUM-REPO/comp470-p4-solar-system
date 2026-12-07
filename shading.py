import io
import json
import logging
import math
import struct

import moderngl
import numpy as np
from PIL import Image

from common import setu

log = logging.getLogger(__name__)

MAX_RING_BANDS = 8
MAX_TEXTURE_WIDTH = 2048
MAX_MESH_TRIANGLES = 400000
MAX_SPOTS = 24

VERTEX_SHADER = """
#version 330
uniform mat4 model; uniform mat4 view; uniform mat4 proj;
in vec3 in_pos; in vec3 in_nrm; in vec2 in_uv;
out vec3 v_pos; out vec3 v_nrm; out vec2 v_uv; out vec3 v_obj;
void main(){
    vec4 w = model * vec4(in_pos, 1.0);
    v_pos = w.xyz;
    v_obj = in_pos;
    v_nrm = transpose(inverse(mat3(model))) * in_nrm;
    v_uv = in_uv;
    gl_Position = proj * view * w;
}"""

FRAGMENT_SHADER = """
#version 330
in vec3 v_pos; in vec3 v_nrm; in vec2 v_uv; in vec3 v_obj;
uniform int star_fx; uniform float fx_time; uniform vec3 eye_pos; uniform vec3 light_pos2; uniform int light_count;
uniform int spot_count; uniform vec4 spots[MAX_SPOTS]; uniform vec4 flare; uniform float edge_fade;
uniform sampler2D tex; uniform int use_tex; uniform vec3 color;
uniform int gamma; uniform int unlit; uniform int two_sided; uniform float emit; uniform float alpha; uniform float gain;
uniform vec3 light_pos; uniform float exposure; uniform int falloff; uniform float night;
uniform int ring_count; uniform float ring_edges[16]; uniform float ring_tau[8];
uniform vec3 ring_centre; uniform vec3 ring_axis;
uniform int shadow_sphere; uniform mat4 to_unit;
out vec4 frag;

float ring_transmission(vec3 p, vec3 l){
    if (ring_count == 0) return 1.0;
    vec3 d = l - p;
    float denom = dot(d, ring_axis);
    if (abs(denom) < 1e-20) return 1.0;
    float t = dot(ring_centre - p, ring_axis) / denom;
    if (t <= 0.0 || t >= 1.0) return 1.0;
    float r = length(p + t * d - ring_centre);
    float through = 1.0;
    for (int i = 0; i < ring_count; i++)
        if (r >= ring_edges[2 * i] && r <= ring_edges[2 * i + 1]) through *= exp(-ring_tau[i]);
    return through;
}

float sphere_shadow(vec3 p, vec3 l){
    if (shadow_sphere == 0) return 1.0;
    vec3 a = (to_unit * vec4(p, 1.0)).xyz;
    vec3 d = (to_unit * vec4(l, 1.0)).xyz - a;
    float A = dot(d, d), B = 2.0 * dot(a, d), C = dot(a, a) - 1.0;
    float disc = B * B - 4.0 * A * C;
    if (disc <= 0.0) return 1.0;
    float s = sqrt(disc);
    float t0 = (-B - s) / (2.0 * A), t1 = (-B + s) / (2.0 * A);
    return (t1 > 0.0 && t0 < 1.0) ? 0.0 : 1.0;
}

float hash3(vec3 p){
    return fract(sin(dot(p, vec3(127.1, 311.7, 74.7))) * 43758.5453);
}

float vnoise(vec3 x){
    vec3 i = floor(x);
    vec3 f = fract(x);
    f = f * f * (3.0 - 2.0 * f);
    float a = mix(hash3(i), hash3(i + vec3(1.0, 0.0, 0.0)), f.x);
    float b = mix(hash3(i + vec3(0.0, 1.0, 0.0)), hash3(i + vec3(1.0, 1.0, 0.0)), f.x);
    float c = mix(hash3(i + vec3(0.0, 0.0, 1.0)), hash3(i + vec3(1.0, 0.0, 1.0)), f.x);
    float d = mix(hash3(i + vec3(0.0, 1.0, 1.0)), hash3(i + vec3(1.0, 1.0, 1.0)), f.x);
    return mix(mix(a, b, f.y), mix(c, d, f.y), f.z);
}

vec3 hash33(vec3 p){
    p = vec3(dot(p, vec3(127.1, 311.7, 74.7)), dot(p, vec3(269.5, 183.3, 246.1)), dot(p, vec3(113.5, 271.9, 124.6)));
    return fract(sin(p) * 43758.5453);
}

vec2 granules(vec3 x, float t){
    vec3 i = floor(x);
    vec3 f = fract(x);
    float d1 = 8.0;
    float d2 = 8.0;
    for (int k = 0; k < 27; k++){
        vec3 o = vec3(float(k % 3), float((k / 3) % 3), float(k / 9)) - 1.0;
        vec3 h = hash33(i + o);
        vec3 q = o + 0.5 + 0.36 * sin(t * (0.25 + 0.35 * h) + 6.2832 * h) - f;
        float d = dot(q, q);
        if (d < d1){ d2 = d1; d1 = d; } else if (d < d2){ d2 = d; }
    }
    return sqrt(vec2(d1, d2));
}

vec3 sun_palette(float v){
    vec3 dark = vec3(0.30, 0.04, 0.0);
    vec3 mid = vec3(0.92, 0.36, 0.03);
    vec3 bright = vec3(1.0, 0.80, 0.34);
    return v < 0.5 ? mix(dark, mid, v * 2.0) : mix(mid, bright, v * 2.0 - 1.0);
}

vec3 live_surface(vec3 p, float mu){
    float t = fx_time;
    vec3 drift = vec3(0.021, 0.017, -0.013) * t;
    vec3 warp = vec3(vnoise(p * 5.0 + drift), vnoise(p * 5.0 + drift + 17.3), vnoise(p * 5.0 - drift + 31.7)) - 0.5;
    vec3 x = p * 46.0 + 1.2 * warp;
    float detail = clamp(1.6 - 2.0 * length(fwidth(x)), 0.0, 1.0);
    vec2 g = granules(x, t);
    float cell = mix(smoothstep(0.0, 0.5, g.y - g.x), 1.0 - smoothstep(0.0, 0.8, g.x), 0.45);
    vec2 g2 = granules(x * 2.3 + 11.7, 1.4 * t);
    float fine = smoothstep(0.0, 0.5, g2.y - g2.x);
    float granule = mix(0.62, 0.34 + 0.52 * cell + 0.14 * fine, detail);
    vec2 s = granules(p * 8.0 + 0.5 * warp, 0.15 * t);
    float network = 0.86 + 0.14 * smoothstep(0.0, 0.35, s.y - s.x);
    float patches = 0.92 + 0.16 * vnoise(p * 3.0 + 0.5 * drift);
    float v = granule * network * patches * (0.22 + 0.78 * pow(mu, 0.6));
    float shade = 1.0;
    for (int i = 0; i < spot_count; i++){
        float a = acos(clamp(dot(p, spots[i].xyz), -1.0, 1.0));
        float r = spots[i].w;
        float rough = 0.85 + 0.3 * vnoise(p * 60.0 + float(i) * 7.1);
        float penumbra = 1.0 - smoothstep(0.55 * r, r * rough, a);
        float umbra = 1.0 - smoothstep(0.25 * r, 0.45 * r, a);
        shade = min(shade, 1.0 - 0.5 * penumbra - 0.42 * umbra);
    }
    vec3 c = sun_palette(clamp(v * shade, 0.0, 1.0)) * (0.2 + 0.8 * shade);
    if (flare.w > 0.0){
        float a = acos(clamp(dot(p, flare.xyz), -1.0, 1.0));
        float core = exp(-pow(a / 0.07, 2.0));
        float halo = exp(-pow(a / 0.30, 2.0));
        c += flare.w * (vec3(1.0, 0.97, 0.92) * 5.0 * core + vec3(1.0, 0.78, 0.45) * 1.4 * halo);
    }
    return c;
}

float light_from(vec3 lp, vec3 N){
    vec3 L = lp - v_pos;
    float d2 = dot(L, L);
    L *= inversesqrt(d2);
    float nl = two_sided == 1 ? abs(dot(N, L)) : max(dot(N, L), 0.0);
    float irradiance = falloff == 1 ? exposure / d2 : 1.0;
    return nl * irradiance * ring_transmission(v_pos, lp) * sphere_shadow(v_pos, lp);
}

void main(){
    vec3 N = normalize(v_nrm);
    if (!gl_FrontFacing) N = -N;
    vec4 texel = use_tex == 1 ? texture(tex, v_uv) : vec4(color, 1.0);
    vec3 base = gain * (gamma == 1 ? pow(texel.rgb, vec3(2.2)) : texel.rgb);
    vec3 c;
    if (unlit == 1 && star_fx == 1){
        float mu = clamp(dot(N, normalize(eye_pos - v_pos)), 0.0, 1.0);
        c = vec3(1.0) - exp(-1.8 * live_surface(normalize(v_obj), mu) * emit);
    }
    else if (unlit == 1) c = base * emit;
    else {
        float lit = 0.0;
        if (light_count > 0) lit += light_from(light_pos, N);
        if (light_count > 1) lit += light_from(light_pos2, N);
        c = base * (night + lit);
    }
    c = clamp(c, 0.0, 1.0);
    if (gamma == 1) c = pow(c, vec3(1.0 / 2.2));
    float a = texel.a * alpha;
    if (edge_fade > 0.0) a *= 1.0 - smoothstep(1.0 - edge_fade, 1.0, v_uv.y);
    frag = vec4(c, a);
}""".replace("MAX_SPOTS", str(MAX_SPOTS))


def textured_sphere(nlat=64, nlon=128):
    lat = np.linspace(-np.pi / 2, np.pi / 2, nlat + 1)
    lon = np.linspace(-np.pi, np.pi, nlon + 1)
    phi, lam = np.meshgrid(lat, lon, indexing="ij")
    positions = np.stack([np.cos(phi) * np.cos(lam), np.sin(phi), -np.cos(phi) * np.sin(lam)], -1).reshape(-1, 3)
    uv = np.stack([(lam + np.pi) / (2.0 * np.pi), (phi + np.pi / 2) / np.pi], -1).reshape(-1, 2)
    i, j = np.meshgrid(np.arange(nlat), np.arange(nlon), indexing="ij")
    a = (i * (nlon + 1) + j).ravel()
    b = a + nlon + 1
    triangles = np.concatenate([np.stack([a, a + 1, b], 1), np.stack([a + 1, b + 1, b], 1)])
    return positions, positions.copy(), uv, triangles


def cap_mesh(half_angle, rings=24, segments=72):
    polar = np.linspace(0.0, half_angle, rings + 1)
    turn = np.linspace(0.0, 2.0 * np.pi, segments + 1)
    p, a = np.meshgrid(polar, turn, indexing="ij")
    positions = np.stack([np.sin(p) * np.cos(a), np.cos(p), np.sin(p) * np.sin(a)], -1).reshape(-1, 3)
    uv = np.stack([a / (2.0 * np.pi), p / max(half_angle, 1e-9)], -1).reshape(-1, 2)
    i, j = np.meshgrid(np.arange(rings), np.arange(segments), indexing="ij")
    first = (i * (segments + 1) + j).ravel()
    below = first + segments + 1
    triangles = np.concatenate([np.stack([first, first + 1, below], 1), np.stack([first + 1, below + 1, below], 1)])
    return positions, positions.copy(), uv, triangles


def ring_mesh(inner, outer, segments=256):
    theta = np.linspace(0.0, 2.0 * np.pi, segments + 1)
    ring = np.stack([np.cos(theta), np.zeros_like(theta), -np.sin(theta)], -1)
    positions = np.concatenate([inner * ring, outer * ring])
    normals = np.tile([0.0, 1.0, 0.0], (len(positions), 1))
    uv = np.concatenate([np.stack([np.zeros_like(theta), np.full_like(theta, 0.5)], -1),
                         np.stack([np.ones_like(theta), np.full_like(theta, 0.5)], -1)])
    a = np.arange(segments)
    b = a + segments + 1
    triangles = np.concatenate([np.stack([a, b, a + 1], 1), np.stack([a + 1, b, b + 1], 1)])
    return positions, normals, uv, triangles


def mean_reflectance(image):
    values = np.asarray(image.convert("L"), dtype=float) / 255.0
    return float(np.mean(values ** 2.2))


def load_image(path, max_width=MAX_TEXTURE_WIDTH):
    image = Image.open(path)
    original = image.size
    image = image.convert("RGB")
    if image.width > max_width:
        image = image.resize((max_width, max(1, round(image.height * max_width / image.width))), Image.LANCZOS)
    image = image.transpose(Image.FLIP_TOP_BOTTOM)
    log.info("loaded texture %s: %dx%d (file %dx%d)", path, image.width, image.height, *original)
    return image


def merge_vertices(triangles):
    flat = triangles.reshape(-1, 3)
    unique, index = np.unique(np.round(flat, 6), axis=0, return_inverse=True)
    positions = np.zeros((len(unique), 3))
    np.add.at(positions, index.ravel(), flat)
    counts = np.bincount(index.ravel(), minlength=len(unique))
    positions /= counts[:, None]
    faces = index.reshape(-1, 3)
    keep = (faces[:, 0] != faces[:, 1]) & (faces[:, 1] != faces[:, 2]) & (faces[:, 0] != faces[:, 2])
    return positions, faces[keep]


def area_normals(positions, faces):
    v0, v1, v2 = positions[faces[:, 0]], positions[faces[:, 1]], positions[faces[:, 2]]
    face_normal = np.cross(v1 - v0, v2 - v0)
    normals = np.zeros_like(positions)
    for corner in range(3):
        np.add.at(normals, faces[:, corner], face_normal)
    length = np.linalg.norm(normals, axis=1, keepdims=True)
    return normals / np.maximum(length, 1e-30)


def mesh_volume(positions, faces):
    v0, v1, v2 = positions[faces[:, 0]], positions[faces[:, 1]], positions[faces[:, 2]]
    return float(np.einsum("ij,ij->i", v0, np.cross(v1, v2)).sum() / 6.0)


def normalise_shape(positions, faces, name):
    volume = mesh_volume(positions, faces)
    if volume < 0:
        faces = faces[:, ::-1]
        volume = -volume
        log.warning("%s: triangles were wound clockwise, reversed them", name)
    if volume <= 0:
        raise ValueError(f"{name}: the mesh encloses no volume")
    centre = positions.mean(axis=0)
    radius = (3.0 * volume / (4.0 * math.pi)) ** (1.0 / 3.0)
    positions = (positions - centre) / radius
    extent = positions.max(axis=0) - positions.min(axis=0)
    log.info("%s: %d vertices, %d triangles, volume-equivalent radius %.6g model units, extent %s radii",
             name, len(positions), len(faces), radius, np.round(extent, 3))
    return positions, faces


def load_stl(path):
    with open(path, "rb") as handle:
        header = handle.read(84)
    if len(header) < 84:
        raise ValueError(f"{path}: not a binary STL file")
    count = struct.unpack("<I", header[80:84])[0]
    records = np.fromfile(path, dtype=np.dtype([("n", "<f4", 3), ("v", "<f4", (3, 3)), ("a", "<u2")]), count=count,
                          offset=84)
    if len(records) != count:
        raise ValueError(f"{path}: expected {count} triangles, file holds {len(records)}")
    positions, faces = merge_vertices(records["v"].astype(np.float64))
    positions, faces = normalise_shape(positions, faces, path)
    return positions, area_normals(positions, faces), None, faces


GLB_COMPONENT = {5120: "i1", 5121: "u1", 5122: "i2", 5123: "u2", 5125: "u4", 5126: "f4"}
GLB_COUNT = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}


def glb_accessor(doc, binary, index):
    accessor = doc["accessors"][index]
    view = doc["bufferViews"][accessor["bufferView"]]
    dtype = np.dtype(GLB_COMPONENT[accessor["componentType"]])
    width = GLB_COUNT[accessor["type"]]
    start = view.get("byteOffset", 0) + accessor.get("byteOffset", 0)
    stride = view.get("byteStride", dtype.itemsize * width)
    rows = accessor["count"]
    raw = np.frombuffer(binary, dtype="u1", count=stride * (rows - 1) + dtype.itemsize * width, offset=start)
    data = np.lib.stride_tricks.as_strided(raw.view(dtype), shape=(rows, width), strides=(stride, dtype.itemsize))
    return np.array(data, dtype=np.float64 if dtype.kind == "f" else np.int64)


def glb_node_matrix(node):
    if "matrix" in node:
        return np.array(node["matrix"], dtype=float).reshape(4, 4).T
    matrix = np.eye(4)
    if "scale" in node:
        matrix = np.diag(list(node["scale"]) + [1.0]) @ matrix
    if "rotation" in node:
        x, y, z, w = node["rotation"]
        rotation = np.array([[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
                             [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
                             [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]])
        full = np.eye(4)
        full[:3, :3] = rotation
        matrix = full @ matrix
    if "translation" in node:
        full = np.eye(4)
        full[:3, 3] = node["translation"]
        matrix = full @ matrix
    return matrix


def load_glb(path):
    with open(path, "rb") as handle:
        data = handle.read()
    magic, version, length = struct.unpack("<4sII", data[:12])
    if magic != b"glTF" or version != 2:
        raise ValueError(f"{path}: not a glTF 2 binary file")
    offset, doc, binary = 12, None, b""
    while offset < length:
        chunk_length, chunk_type = struct.unpack("<II", data[offset:offset + 8])
        chunk = data[offset + 8:offset + 8 + chunk_length]
        if chunk_type == 0x4E4F534A:
            doc = json.loads(chunk.decode("utf-8"))
        elif chunk_type == 0x004E4942:
            binary = chunk
        offset += 8 + chunk_length
    if doc is None:
        raise ValueError(f"{path}: the file has no JSON chunk")
    transforms = {}
    scene = doc["scenes"][doc.get("scene", 0)]["nodes"] if doc.get("scenes") else list(range(len(doc.get("nodes", []))))
    stack = [(index, np.eye(4)) for index in scene]
    while stack:
        index, parent = stack.pop()
        node = doc["nodes"][index]
        matrix = parent @ glb_node_matrix(node)
        if "mesh" in node:
            transforms.setdefault(node["mesh"], []).append(matrix)
        stack.extend((child, matrix) for child in node.get("children", []))
    positions, normals, uvs, faces, image, offset = [], [], [], [], None, 0
    for mesh_index, mesh in enumerate(doc["meshes"]):
        for matrix in transforms.get(mesh_index, [np.eye(4)]):
            for primitive in mesh["primitives"]:
                if primitive.get("mode", 4) != 4:
                    continue
                pos = glb_accessor(doc, binary, primitive["attributes"]["POSITION"])
                pos = pos @ matrix[:3, :3].T + matrix[:3, 3]
                idx = glb_accessor(doc, binary, primitive["indices"]).reshape(-1, 3) if "indices" in primitive \
                    else np.arange(len(pos)).reshape(-1, 3)
                positions.append(pos)
                faces.append(idx + offset)
                uvs.append(glb_accessor(doc, binary, primitive["attributes"]["TEXCOORD_0"])
                           if "TEXCOORD_0" in primitive["attributes"] else np.zeros((len(pos), 2)))
                offset += len(pos)
                if image is None and "material" in primitive:
                    image = glb_image(doc, binary, doc["materials"][primitive["material"]])
    if not positions:
        raise ValueError(f"{path}: no triangle meshes found")
    positions, faces, uvs = np.concatenate(positions), np.concatenate(faces), np.concatenate(uvs)
    positions, faces = normalise_shape(positions, faces, path)
    has_uv = np.abs(uvs).sum() > 0
    log.info("%s: %s", path, "textured" if image is not None and has_uv else "untextured")
    return positions, area_normals(positions, faces), uvs if (image is not None and has_uv) else None, faces, image


def glb_image(doc, binary, material):
    texture = material.get("pbrMetallicRoughness", {}).get("baseColorTexture")
    slot = "base colour"
    if texture is None:
        texture = material.get("emissiveTexture")
        slot = "emissive"
    if texture is None:
        return None
    source = doc["textures"][texture["index"]]["source"]
    picture = doc["images"][source]
    if "bufferView" not in picture:
        return None
    view = doc["bufferViews"][picture["bufferView"]]
    start = view.get("byteOffset", 0)
    image = Image.open(io.BytesIO(binary[start:start + view["byteLength"]])).convert("RGB")
    log.info("GLB image %s: the %s texture, %dx%d", picture.get("name", source), slot, image.width, image.height)
    if image.width > MAX_TEXTURE_WIDTH:
        image = image.resize((MAX_TEXTURE_WIDTH, max(1, round(image.height * MAX_TEXTURE_WIDTH / image.width))),
                             Image.LANCZOS)
    return image


class Textured:
    def __init__(self, ctx):
        self.ctx = ctx
        self.prog = ctx.program(vertex_shader=VERTEX_SHADER, fragment_shader=FRAGMENT_SHADER)
        setu(self.prog, tex=0, use_tex=0, color=(0.8, 0.8, 0.8), gamma=1, unlit=0, two_sided=0, emit=1.0,
             alpha=1.0, gain=1.0, exposure=1.0, falloff=1, night=0.0, ring_count=0, shadow_sphere=0, light_pos=(0.0, 0.0, 0.0))
        setu(self.prog, star_fx=0, fx_time=0.0, eye_pos=(0.0, 0.0, 0.0), light_pos2=(0.0, 0.0, 0.0), light_count=1, spot_count=0, spots=np.zeros((MAX_SPOTS, 4)), flare=(0.0, 0.0, 0.0, 0.0),
             edge_fade=0.0)
        log.info("texture program compiled, up to %d ring bands per planet and %d sunspots", MAX_RING_BANDS, MAX_SPOTS)

    def mesh(self, mesh):
        return TexturedMesh(self.ctx, self.prog, mesh)

    def set(self, **kw):
        setu(self.prog, **kw)

    def draw(self, mesh, model, **kw):
        setu(self.prog, model=model, **kw)
        mesh.vao.render()

    def texture(self, image):
        texture = self.ctx.texture(image.size, 3, image.tobytes())
        texture.build_mipmaps()
        texture.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        texture.anisotropy = 16.0
        texture.repeat_x = True
        texture.repeat_y = False
        return texture

    def set_ring_shadow(self, bands, centre, axis):
        if not bands:
            setu(self.prog, ring_count=0)
            return
        bands = bands[:MAX_RING_BANDS]
        edges = np.zeros(2 * MAX_RING_BANDS)
        tau = np.zeros(MAX_RING_BANDS)
        for i, band in enumerate(bands):
            edges[2 * i], edges[2 * i + 1], tau[i] = band.inner, band.outer, band.optical_depth
        setu(self.prog, ring_count=len(bands), ring_edges=edges, ring_tau=tau, ring_centre=np.asarray(centre),
             ring_axis=np.asarray(axis))


class TexturedMesh:
    def __init__(self, ctx, prog, mesh):
        positions, normals, uv, triangles = mesh
        if uv is None:
            uv = np.zeros((len(positions), 2))
        if len(triangles) > MAX_MESH_TRIANGLES:
            raise ValueError(f"mesh of {len(triangles)} triangles is above the limit of {MAX_MESH_TRIANGLES}")
        self.vbo = ctx.buffer(np.hstack([positions, normals, uv]).astype("f4").tobytes())
        self.ibo = ctx.buffer(np.asarray(triangles, "u4").tobytes())
        self.vao = ctx.vertex_array(prog, [(self.vbo, "3f 3f 2f", "in_pos", "in_nrm", "in_uv")], self.ibo)
        self.triangles = len(triangles)
