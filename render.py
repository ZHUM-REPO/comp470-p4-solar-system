import logging
import math

import moderngl
import numpy as np

import assets
from assets import EARTH_CORE_RADIUS_KM, SHELL_BODY, shadow_bands, shape_path, texture_path
from common import Flat, Orbit, perspective, scale, setu, translate
from shading import Textured, load_glb, load_image, load_stl, mean_reflectance, ring_mesh, textured_sphere
from sky import Sky

log = logging.getLogger(__name__)

FOV = 50.0
DEPTH_BITS = 24
DOT_LIMIT_PX = 2.0
STRIPES = 8
STRIPE_SHADE = 0.82
SHELL_COLOR = (1.0, 0.0, 1.0)
NIGHT = 0.0
ZOOM_STEP = 0.8
ZOOM_EASE_S = 0.12
ZOOM_SNAP = 1e-4
MAX_DISTANCE = 1.0e11
NEAR_FRACTION = 0.5
MIN_DEMO_NEAR_KM = 1e-6
MAX_DEMO_NEAR_KM = 1e12
FAR_KM = 1.0e12
BACKGROUND = (0.0, 0.0, 0.0)
SPHERE_LAT = 64
SPHERE_LON = 128
RING_SEGMENTS = 360
RING_BOOSTS = (1.0, 100.0, 10000.0)
DISPLAY_GAMMA = 2.2
DOT_SIZES = {"star": 7.0, "planet": 5.0, "moon": 3.0, "asteroid": 3.0}
DOT_ORDER = ("moon", "asteroid", "planet", "star")
SIZED_VIEW_RADII = 4.0
UNSIZED_VIEW_FRACTION = 0.02
UNSIZED_VIEW_MIN_KM = 1000.0
STATS_EVERY = 300


def depth_step(distance, near, bits=DEPTH_BITS):
    return distance * distance / (near * 2.0 ** bits)


def striped_sphere(stripes=STRIPES, nlat=SPHERE_LAT, nlon=SPHERE_LON):
    positions, normals, uv, triangles = textured_sphere(nlat, nlon)
    column = np.tile(np.arange(len(triangles) // 2) % nlon, 2)
    band = column * stripes // nlon % 2
    return (positions, normals, uv, triangles[band == 0]), (positions, normals, uv, triangles[band == 1])


class FocusCamera:
    def __init__(self, yaw=0.6, pitch=0.4):
        self.orbit = Orbit(dist=1.0, yaw=yaw, pitch=pitch)
        self.body = None
        self.target_dist = self.orbit.dist
        self.last_dist = self.orbit.dist

    def radius(self):
        if self.body is None or not self.body.has_size:
            return 1.0
        return self.body.radius_eq

    def min_distance(self):
        return 1.2 * self.radius()

    def focus(self, body, distance_radii=SIZED_VIEW_RADII):
        self.body = body
        if body.has_size:
            wanted = distance_radii * body.radius_eq
        else:
            wanted = max(UNSIZED_VIEW_FRACTION * float(np.linalg.norm(body.local)), UNSIZED_VIEW_MIN_KM)
        self.orbit.dist = float(np.clip(wanted, self.min_distance(), MAX_DISTANCE))
        self.target_dist = self.last_dist = self.orbit.dist
        log.info("camera focus on %s, %.6g km from its centre", body.name, self.orbit.dist)

    def look_from(self, distance, yaw=None, pitch=None):
        if yaw is not None:
            self.orbit.yaw = float(yaw)
        if pitch is not None:
            self.orbit.pitch = float(np.clip(pitch, -1.5, 1.5))
        self.orbit.dist = float(np.clip(distance, self.min_distance(), MAX_DISTANCE))
        self.target_dist = self.last_dist = self.orbit.dist
        log.info("camera %.6g km from %s, yaw %.3f rad, pitch %.3f rad", self.orbit.dist,
                 self.body.name if self.body is not None else "the origin", self.orbit.yaw, self.orbit.pitch)

    def drag(self, dx, dy):
        self.orbit.drag(dx, dy)

    def zoom(self, dy):
        self.adopt_outside_change()
        self.target_dist = float(np.clip(self.target_dist * ZOOM_STEP ** float(dy), self.min_distance(),
                                         MAX_DISTANCE))

    def update(self, dt):
        self.adopt_outside_change()
        target = float(np.clip(self.target_dist, self.min_distance(), MAX_DISTANCE))
        self.target_dist = target
        current = self.orbit.dist
        if current != target and current > 0.0:
            gap = math.log(target / current)
            if abs(gap) < ZOOM_SNAP:
                self.orbit.dist = target
            else:
                self.orbit.dist = current * math.exp(gap * (1.0 - math.exp(-max(float(dt), 0.0) / ZOOM_EASE_S)))
        self.last_dist = self.orbit.dist

    def adopt_outside_change(self):
        if self.orbit.dist != self.last_dist:
            self.target_dist = self.last_dist = self.orbit.dist

    def origin(self):
        return self.body.world if self.body is not None else np.zeros(3)

    def eye(self):
        return self.orbit.eye()

    def view(self):
        return self.orbit.view()

    def world_view(self):
        view = np.array(self.orbit.view(), dtype=np.float64)
        view[:3, 3] -= view[:3, :3] @ np.asarray(self.origin(), dtype=np.float64)
        return view


class Renderer:
    def __init__(self, ctx):
        self.ctx = ctx
        self.textured = Textured(ctx)
        self.flat = Flat(ctx)
        self.sphere = self.textured.mesh(textured_sphere(SPHERE_LAT, SPHERE_LON))
        light_half, dark_half = striped_sphere()
        self.halves = (self.textured.mesh(light_half), self.textured.mesh(dark_half))
        self.textures = {}
        self.gains = {}
        self.meshes = {}
        self.ring_meshes = {}
        self.failed = set()
        self.dot_vbo = None
        self.dot_vao = None
        self.dot_capacity = 0
        self.gamma = True
        self.falloff = True
        self.ring_boost_index = 0
        self.depth_demo = False
        self.demo_near = None
        self.demo_ready = False
        self.focus_distance = 1.0
        self.near = 1.0
        self.far = FAR_KM
        self.proj = np.eye(4)
        self.exposure_distance = 1.0
        self.spheres_drawn = 0
        self.sky = self.start_sky()
        self.dots_drawn = 0
        self.frames = 0
        log.info("renderer ready: sphere of %d triangles, depth step for a %d-bit buffer, far plane fixed at %g km",
                 self.sphere.triangles, DEPTH_BITS, FAR_KM)

    def toggle_gamma(self):
        self.gamma = not self.gamma
        log.info("lighting switched to %s", "gamma-correct" if self.gamma else "naive")

    def toggle_falloff(self):
        self.falloff = not self.falloff
        log.info("sunlight %s", "falls off with the inverse square of distance, auto exposure on the focus"
                 if self.falloff else "is flat (no fall-off)")

    def cycle_ring_boost(self):
        self.ring_boost_index = (self.ring_boost_index + 1) % len(RING_BOOSTS)
        log.info("ring optical depth shown x%g", self.ring_boost())

    def ring_boost(self):
        return RING_BOOSTS[self.ring_boost_index]

    def toggle_depth_demo(self):
        self.depth_demo = not self.depth_demo
        self.demo_near = None
        self.demo_ready = False
        log.info("depth-precision demo %s: hidden sphere of %g km inside %s", "on" if self.depth_demo else "off",
                 EARTH_CORE_RADIUS_KM, SHELL_BODY)

    def scale_demo_near(self, factor):
        if not self.depth_demo or self.demo_near is None:
            log.info("near plane keys do nothing until the depth demo (Z) shows %s as a sphere", SHELL_BODY)
            return
        self.demo_near = float(np.clip(self.demo_near * factor, MIN_DEMO_NEAR_KM, MAX_DEMO_NEAR_KM))
        log.info("demo near plane set to %.6g km", self.demo_near)

    def demo_gap(self, body):
        return body.radius_eq - EARTH_CORE_RADIUS_KM

    def has_shell(self, body):
        return body is not None and body.name == SHELL_BODY and body.has_size and body.radius_eq > EARTH_CORE_RADIUS_KM

    def focus_step(self):
        return depth_step(self.focus_distance, self.near)

    def draw(self, scene, camera, t, size):
        width, height = size
        aspect = width / height
        origin = camera.origin()
        eye = camera.eye()
        view = camera.view()
        px_per_radian = 0.5 * height / math.tan(math.radians(FOV) / 2.0)
        bodies = scene.bodies
        self.ctx.fbo.depth_mask = True
        self.ctx.clear(*BACKGROUND, 1.0)
        self.draw_sky(view, aspect, height)
        self.demo_ready = False
        if not bodies:
            self.spheres_drawn = self.dots_drawn = 0
            self.proj = perspective(FOV, aspect, self.near, self.far)
            return
        rel = np.array([body.world for body in bodies]) - origin
        radii = np.array([body.radius_eq if body.has_size else 0.0 for body in bodies])
        has_size = radii > 0.0
        distance = np.linalg.norm(rel - eye, axis=1)
        inside = has_size & (distance <= radii)
        is_sphere = has_size & ~inside & (radii / distance * px_per_radian >= DOT_LIMIT_PX)
        is_dot = ~inside & ~is_sphere & ~self.hidden_behind(rel, distance, is_sphere, radii, eye)
        spheres = [(float(distance[i]), bodies[i], rel[i]) for i in np.flatnonzero(is_sphere)]
        dots = np.flatnonzero(is_dot)
        self.set_planes(camera, spheres, distance, radii, inside, eye, aspect)
        self.draw_spheres(scene, camera, spheres, view, t)
        self.draw_dots([bodies[i] for i in dots], rel[dots], distance[dots], view, aspect)
        self.ctx.disable(moderngl.CULL_FACE | moderngl.BLEND)
        self.spheres_drawn, self.dots_drawn = len(spheres), len(dots)
        self.frames += 1
        if self.frames % STATS_EVERY == 0:
            log.debug("frame %d: %d spheres, %d dots, near %.6g km, far %.6g km", self.frames, len(spheres),
                      len(dots), self.near, self.far)

    def start_sky(self):
        path = assets.TEXTURE_DIR / assets.SKY.file
        if not path.is_file():
            log.warning("background star map %s is missing; the background stays black", path.name)
            return None
        try:
            return Sky(self.ctx, path)
        except Exception:
            log.exception("background star map could not start; the background stays black")
            return None

    def draw_sky(self, view, aspect, height):
        if self.sky is None:
            return
        try:
            self.sky.draw(view, FOV, aspect, height)
        except Exception:
            log.exception("background star map failed to draw; it is off from now on")
            self.sky = None

    def set_planes(self, camera, spheres, distance, radii, inside, eye, aspect):
        gaps = (distance - radii)[~inside]
        nearest = float(gaps.min()) if len(gaps) else 1.0
        self.near = NEAR_FRACTION * max(nearest, 1e-9)
        focus = camera.body
        focus_radius = focus.radius_eq if focus is not None and focus.has_size else 0.0
        self.focus_distance = max(float(np.linalg.norm(eye)) - focus_radius, 1e-9)
        if self.depth_demo and self.has_shell(focus) and any(body is focus for _, body, _ in spheres):
            if self.demo_near is None:
                self.demo_near = self.near
                log.info("depth demo starts from the automatic near plane, %.6g km", self.demo_near)
            nearest_sphere = min(d - body.radius_eq for d, body, _ in spheres)
            self.near = min(self.demo_near, 0.9 * nearest_sphere)
            self.demo_ready = True
        self.far = FAR_KM
        self.proj = perspective(FOV, aspect, self.near, self.far)

    @staticmethod
    def hidden_behind(rel, distance, is_sphere, radii, eye):
        hidden = np.zeros(len(rel), dtype=bool)
        if not is_sphere.any():
            return hidden
        rays = (rel - eye) / distance[:, None]
        centres = rel[is_sphere] - eye
        along = rays @ centres.T
        perp2 = (centres * centres).sum(axis=1)[None, :] - along * along
        nearer = distance[is_sphere][None, :] < distance[:, None]
        blocked = nearer & (along > 0.0) & (perp2 < radii[is_sphere][None, :] ** 2)
        hidden[:] = blocked.any(axis=1)
        return hidden

    def exposure(self, scene, camera):
        stars = scene.stars()
        focus = camera.body
        if not stars or focus is None:
            self.exposure_distance = 1.0
        elif focus.kind == "star":
            self.exposure_distance = focus.radius_eq if focus.has_size else 1.0
        else:
            self.exposure_distance = max(float(np.linalg.norm(focus.world - stars[0].world)), 1e-9)
        return self.exposure_distance ** 2

    def draw_spheres(self, scene, camera, spheres, view, t):
        if not spheres:
            return
        spheres.sort(key=lambda item: item[0], reverse=True)
        stars = scene.stars()
        light = stars[0].world - camera.origin() if stars else np.zeros(3)
        exposure = self.exposure(scene, camera)
        self.ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
        self.ctx.disable(moderngl.BLEND)
        self.ctx.depth_func = "<="
        self.textured.set(view=view, proj=self.proj, gamma=int(self.gamma), falloff=int(self.falloff),
                          exposure=float(exposure), light_pos=light, night=NIGHT)
        for _, body, rel in spheres:
            self.draw_body(body, rel, t, exposure)
            if self.demo_ready and body is camera.body:
                self.textured.set(ring_count=0)
                self.draw_mesh(self.sphere, translate(rel) @ scale(EARTH_CORE_RADIUS_KM), use_tex=0,
                               color=SHELL_COLOR, unlit=1, emit=1.0, gain=1.0)
        for _, body, rel in spheres:
            if body.rings:
                self.draw_rings(body, rel)
        self.ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)

    def draw_body(self, body, rel, t, exposure):
        model = translate(rel) @ body.shape(t)
        unlit = 1 if body.kind == "star" else 0
        emit = exposure / (body.radius_eq ** 2) if unlit else 1.0
        self.textured.set_ring_shadow(shadow_bands(body.name), rel, body.axis())
        self.textured.set(shadow_sphere=0, two_sided=0, alpha=1.0)
        mesh, texture = self.assets_for(body)
        if texture is not None:
            texture.use(0)
            self.draw_mesh(mesh, model, use_tex=1, unlit=unlit, emit=emit, gain=self.gains.get(body.name, 1.0))
        elif mesh is not None or unlit:
            self.draw_mesh(mesh or self.sphere, model, use_tex=0, color=body.color, unlit=unlit, emit=emit, gain=1.0)
        else:
            self.draw_mesh(self.halves[0], model, use_tex=0, color=body.color, unlit=unlit, emit=emit, gain=1.0)
            self.draw_mesh(self.halves[1], model, use_tex=0, color=body.color, unlit=unlit, emit=emit,
                           gain=STRIPE_SHADE)

    def draw_rings(self, body, rel):
        tilt = body.tilt_matrix()
        model = translate(rel) @ tilt
        to_unit = scale(1.0 / body.radius_eq, 1.0 / body.radius_pol, 1.0 / body.radius_mid) @ np.linalg.inv(tilt) \
            @ translate(-rel)
        boost = self.ring_boost()
        target = self.ctx.fbo
        self.ctx.disable(moderngl.CULL_FACE)
        self.ctx.enable(moderngl.BLEND)
        self.ctx.blend_func = moderngl.SRC_ALPHA, moderngl.ONE_MINUS_SRC_ALPHA
        target.depth_mask = False
        try:
            self.textured.set(ring_count=0, shadow_sphere=1, to_unit=to_unit, two_sided=1, gain=1.0)
            for band in body.rings:
                alpha = 1.0 - math.exp(-band.optical_depth * boost)
                grey = band.albedo ** (1.0 / DISPLAY_GAMMA)
                self.draw_mesh(self.ring_mesh_for(body.name, band), model, use_tex=0, color=(grey,) * 3, unlit=0,
                               emit=1.0, alpha=alpha)
        finally:
            target.depth_mask = True
            self.ctx.disable(moderngl.BLEND)
            self.ctx.enable(moderngl.CULL_FACE)

    def ring_mesh_for(self, name, band):
        key = (name, band.name)
        if key not in self.ring_meshes:
            self.ring_meshes[key] = self.textured.mesh(ring_mesh(band.inner, band.outer, RING_SEGMENTS))
            log.debug("%s ring band %s: annulus %.6g to %.6g km, optical depth %g", name, band.name, band.inner,
                      band.outer, band.optical_depth)
        return self.ring_meshes[key]

    def draw_mesh(self, mesh, model, **kw):
        self.textured.draw(mesh, model, **kw)

    def assets_for(self, body):
        name = body.name
        if name in self.failed:
            return self.meshes.get(name), self.textures.get(name)
        try:
            if body.shape_model is not None and name not in self.meshes:
                self.load_shape(body)
            elif body.shape_model is None and body.texture is not None and name not in self.textures:
                self.textures[name] = self.textured.texture(load_image(texture_path(name)))
                self.meshes[name] = self.sphere
        except Exception:
            self.failed.add(name)
            log.exception("%s: could not load its map or shape model, drawing it plain", name)
        return self.meshes.get(name), self.textures.get(name)

    def load_shape(self, body):
        path = shape_path(body.name)
        if path.suffix.lower() == ".glb":
            positions, normals, uv, faces, image = load_glb(path)
            if image is not None and uv is not None:
                self.textures[body.name] = self.textured.texture(image)
                if body.albedo is not None:
                    mean = mean_reflectance(image)
                    self.gains[body.name] = body.albedo / max(mean, 1e-6)
                    log.info("%s: model texture mean reflectance %.3f scaled by %.3f to the geometric albedo %.3f",
                             body.name, mean, self.gains[body.name], body.albedo)
        else:
            positions, normals, uv, faces = load_stl(path)
        self.meshes[body.name] = self.textured.mesh((positions, normals, uv, faces))
        log.info("%s: shape model %s loaded, %d triangles, scaled to a %.6g km equivalent radius", body.name,
                 path.name, len(faces), body.radius_eq)

    def draw_dots(self, bodies, rel, distance, view, aspect):
        if len(bodies) == 0:
            return
        mvp = perspective(FOV, aspect, max(0.5 * float(distance.min()), 1e-6), 2.0 * float(distance.max())) @ view
        groups = {}
        for index, body in enumerate(bodies):
            groups.setdefault((DOT_ORDER.index(body.kind), body.dot_color), []).append(index)
        self.ensure_dot_capacity(len(bodies))
        self.ctx.disable(moderngl.DEPTH_TEST | moderngl.BLEND)
        for (rank, color), members in sorted(groups.items(), key=lambda group: group[0][0]):
            self.dot_vbo.write(np.ascontiguousarray(rel[members], dtype="f4").tobytes())
            setu(self.flat.prog, mvp=mvp, color=tuple(color) + (1.0,))
            self.ctx.point_size = DOT_SIZES[DOT_ORDER[rank]]
            self.dot_vao.render(moderngl.POINTS, vertices=len(members))

    def ensure_dot_capacity(self, count):
        if count <= self.dot_capacity:
            return
        if self.dot_vao is not None:
            self.dot_vao.release()
            self.dot_vbo.release()
        self.dot_capacity = max(count, 2 * self.dot_capacity, 64)
        self.dot_vbo = self.ctx.buffer(reserve=12 * self.dot_capacity, dynamic=True)
        self.dot_vao = self.ctx.vertex_array(self.flat.prog, [(self.dot_vbo, "3f", "in_pos")])
        log.debug("dot buffer resized to %d points", self.dot_capacity)

    def demo_text(self, camera):
        if not self.demo_ready:
            return f"DEPTH DEMO: select {SHELL_BODY} and zoom in until it is drawn as a sphere"
        return (f"DEPTH DEMO: depth step d²/(near·2²⁴) = {self.focus_step():.4g} km at d = {self.focus_distance:.5g} km, "
                f"near = {self.near:.4g} km, shell gap {self.demo_gap(camera.body):.4g} km")

    def status(self, camera, with_focus=True):
        parts = []
        if self.depth_demo:
            parts.append(self.demo_text(camera))
        if with_focus:
            parts.append(f"focus {camera.body.name if camera.body is not None else 'none'}")
        parts.append(f"lighting {'gamma-correct' if self.gamma else 'naive'}")
        parts.append("sunlight 1/d²" if self.falloff else "sunlight flat")
        if self.ring_boost() != 1.0:
            parts.append(f"ring depth x{self.ring_boost():g}")
        if not self.depth_demo:
            parts.append(f"near {self.near:.4g} km, depth step d²/(near·2²⁴) = {self.focus_step():.3g} km at "
                         f"d = {self.focus_distance:.5g} km")
        return " | ".join(parts)
