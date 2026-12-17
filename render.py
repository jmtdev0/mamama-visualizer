"""Draw the simulated ball tunnel with OpenGL and encode it with the music.

Each video frame averages several sub-frames with a different time, lens point and pixel
offset, which gives motion blur, depth of field, soft shadows and antialiasing at once.

Usage:
  python render.py --stills 0.5 4 11.2 [--draft | --preview | --uhd]         PNG stills in output/
  python render.py [--start S] [--end S] [--draft | --preview | --uhd] --name NAME      video in output/
"""

import argparse
import subprocess
import time

import moderngl
import numpy as np
import soundfile as sf
from PIL import Image, ImageDraw, ImageFont

import config
import guests
import race
import scene
import shaders
import worlds
from scene import CORNER, FISHEYE, LENGTH, N_GIANTS, T, Pulses, smooth
from shaders import SKIN

SHUTTER, INK_SHUTTER = 0.36, 0.08                             # part of each frame that it sees; drawings do not blur
MAX_LIGHTS = 24
ASPECT = config.WIDTH / config.HEIGHT
SHADOW_SIZE = (4096, 3584)
GUESTS = ("paw", "prong", "hub", "spoon", "jaw_up", "jaw_low", "taco", "tomato", "pickle", "olive", "donut", "hotdog",
          "slice", "burger", "chevron")
ROW = ("i_p0", "i_p1", "i_q0", "i_q1", "i_color", "i_shape", "i_skin", "i_emit")


# --- Geometry -------------------------------------------------------------------------------
def cube_sphere(n):
    """Unit directions of a cube subdivided n times per side, as triangles."""
    s = np.tan(np.linspace(-1, 1, n + 1) * np.pi / 4)
    u, v = np.meshgrid(s, s, indexing="ij")
    vertices, faces = [], []
    for axis in range(3):
        for sign in (1, -1):
            face = np.empty((n + 1, n + 1, 3))
            face[..., axis] = sign
            face[..., (axis + 1) % 3] = u * sign
            face[..., (axis + 2) % 3] = v
            base = len(vertices) * (n + 1) ** 2
            vertices.append(face.reshape(-1, 3))
            a = (np.arange(n)[:, None] * (n + 1) + np.arange(n)).ravel() + base
            faces.append(np.stack([a, a + n + 1, a + n + 2, a, a + n + 2, a + 1], axis=1))
    vertices = np.concatenate(vertices)
    vertices /= np.linalg.norm(vertices, axis=1, keepdims=True)
    return vertices.astype("f4"), np.concatenate(faces).astype("i4")


def look(eye, right, up, forward):
    m = np.eye(4)
    m[0, :3], m[1, :3], m[2, :3] = right, up, -forward
    m[:3, 3] = -m[:3, :3] @ eye
    return m


def perspective(tan_y, aspect, near, far):
    m = np.zeros((4, 4))
    m[0, 0], m[1, 1] = 1 / (tan_y * aspect), 1 / tan_y
    m[2, 2], m[2, 3], m[3, 2] = (near + far) / (near - far), 2 * near * far / (near - far), -1
    return m


def unit(v):
    return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-9)


def quaternions(x, y, z):
    """Rotations (w, x, y, z) whose matrix columns are the given axes (n, 3)."""
    trace = np.stack([1 + x[:, 0] + y[:, 1] + z[:, 2], 1 + x[:, 0] - y[:, 1] - z[:, 2],
                      1 - x[:, 0] + y[:, 1] - z[:, 2], 1 - x[:, 0] - y[:, 1] + z[:, 2]], axis=1)
    q = np.sqrt(np.maximum(trace, 0)) / 2
    q[:, 1] = np.copysign(q[:, 1], y[:, 2] - z[:, 1])
    q[:, 2] = np.copysign(q[:, 2], z[:, 0] - x[:, 2])
    q[:, 3] = np.copysign(q[:, 3], x[:, 1] - y[:, 0])
    return unit(q)


def note_color(hue):
    """Low notes are cyan, high ones go through green and yellow to magenta."""
    stops = np.array([(0.0, 0.45, 1.0), (0.0, 1.0, 0.65), (0.75, 1.0, 0.05),
                      (1.0, 0.45, 0.02), (1.0, 0.05, 0.55)])
    x = np.clip(hue, 0, 1) * (len(stops) - 1)
    i = np.minimum(x.astype(int), len(stops) - 2)
    return stops[i] + (stops[i + 1] - stops[i]) * (x - i)[:, None]


def draw_digits(cell=320):
    """Sheet with the numbers 0-99, and then 0-109 degrees; 6 and 9 are underlined, as on real bingo balls."""
    sheet = Image.new("L", (cell * 10, cell * 21))
    draw = ImageDraw.Draw(sheet)
    fonts = {k: ImageFont.truetype(config.FONT, int(cell * size))
             for k, size in ((1, 0.86), (2, 0.62), (3, 0.50), (4, 0.39))}
    for n in range(210):
        text = str(n) if n < 100 else f"{n - 100}\N{DEGREE SIGN}"
        x, y = (n % 10 + 0.5) * cell, (n // 10 + 0.5) * cell
        draw.text((x, y), text, font=fonts[len(text)], fill=255, anchor="mm")
        if n in (6, 9, 66, 99):
            w = cell * (0.22 if n < 10 else 0.36)
            draw.rectangle((x - w, y + cell * 0.36, x + w, y + cell * 0.42), fill=255)
    return np.asarray(sheet)


class Screen:
    """Place of each ball in the final picture: lets the balls work as the pixels of a drawing."""

    def __init__(self, place, cam, voice):
        rel = place - cam["eye"]
        depth = rel @ cam["forward"]
        safe = np.maximum(depth, 0.05) * cam["tan"]
        u, v = rel @ cam["right"] / safe, rel @ cam["up"] / safe
        goal = np.hypot(u, v) * (1 + FISHEYE * CORNER)
        rho = np.minimum(goal, 4.0)
        for _ in range(8):
            rho = rho - (rho * (1 + FISHEYE * rho * rho) - goal) / (1 + 3 * FISHEYE * rho * rho)
        k = rho / (np.hypot(u, v) + 1e-9)
        hidden = depth < 0.05
        self.x, self.y = np.where(hidden, 99, u * k), np.where(hidden, 99, v * k)
        self.voice = voice

    def sprite(self, rows, size, shift=(0, 0)):
        """Character of a pixel drawing under each ball (a space where there is none)."""
        n = len(rows)
        col = np.floor((self.x / size + 1) / 2 * n - shift[0]).astype(int)
        row = np.floor((1 - self.y / size) / 2 * n - shift[1]).astype(int)
        inside = (col >= 0) & (col < n) & (row >= 0) & (row < n)
        sheet = np.array([list(r) for r in rows])
        return np.where(inside, sheet[np.clip(row, 0, n - 1), np.clip(col, 0, n - 1)], ".")

    def robot(self, c):
        """Face of a robot whose mouth is the waveform of the voice: brightness and colour."""
        x, y, t = self.x, self.y + 0.02, c.t
        on, tint = np.zeros(len(x)), np.tile((0.05, 0.75, 1.0), (len(x), 1))
        box = np.maximum(np.abs(x) / 1.16, np.abs(y) / 0.86)
        on[(box < 1.0) & (box > 0.885)] = 0.75
        wink = 1 - np.exp(-((t - 143.62) / 0.05) ** 2)
        shift = 0.07 * np.sign(np.sin(2 * np.pi * (t - T["robot"]) * 1.45))
        for side in (-1, 1):
            ex, ey = np.abs(x - side * 0.47), np.abs(y - 0.29)
            eye = (ex < 0.25) & (ey < 0.23 * max(wink, 0.12))
            pupil = (np.abs(x - side * 0.47 - shift) < 0.095) & (ey < 0.095)
            on[eye], tint[eye] = 1.1, (0.75, 0.97, 1.0)
            on[pupil & (wink > 0.5)] = 0.0
        i = int(t * config.SAMPLE_RATE)
        bars = 9                                             # a mouth of bars, like an old equaliser
        pieces = self.voice[i - 1350:i + 1350].reshape(bars, -1)
        level = np.sqrt((pieces ** 2).mean(1)) / 0.16 * np.sin(np.linspace(0.5, np.pi - 0.5, bars))
        at = np.clip(((x / 0.80 + 1) / 2 * bars).astype(int), 0, bars - 1)
        gap = np.abs((x / 0.80 + 1) / 2 * bars % 1 - 0.5) < 0.40
        mouth = (np.abs(x) < 0.80) & gap & (np.abs(y + 0.42) < 0.055 + 0.30 * np.clip(level[at], 0, 1))
        on[mouth], tint[mouth] = 1.35, (1.0, 0.16, 0.50)
        mast = (np.abs(x) < 0.045) & (y > 0.86)
        on[mast], tint[mast] = 1.0, (1.0, 0.75, 0.1)
        return on, tint


# --- Renderer -------------------------------------------------------------------------------
class Pack:
    """One world ready to be drawn: groups of instances, camera, light."""


class Renderer:
    def __init__(self, samples, scale):
        self.samples = samples
        self.events = events = scene.load_events()
        self.camera = scene.Camera(events)
        self.race, self.display = race.Race(self.camera, events), race.Display()
        self.place = np.load(config.WORK_DIR / "place.npy", mmap_mode="r")
        self.state = np.load(config.WORK_DIR / "state.npy", mmap_mode="r")
        self.envelopes = dict(np.load(config.WORK_DIR / "envelopes.npz"))
        even = config.WORK_DIR / "exposure.npy"                # see check_flash.py
        self.exposure = np.load(even) if even.exists() else np.ones((len(self.place), 1, 1), "f4")
        self.pulses = [Pulses(events[k]) for k in ("kick", "bass", "hat", "vocal")]
        self.digits = draw_digits()
        self.voice = sf.read(config.STEMS_DIR / "vocals.wav", dtype="float32")[0].mean(axis=1)
        self._static_balls()
        worlds.WATCHER["giant"] = scene.watcher(self.camera)
        self.offsets = self._offsets(samples)
        self._gl(scale)

    def _static_balls(self):
        """Layer of balls behind the simulated ones, and a lid far ahead: nothing to see behind."""
        rows, around = 60, 62
        i, j = np.meshgrid(np.arange(rows), np.arange(around), indexing="ij")
        loose = np.random.default_rng(17).uniform(-1, 1, (3, rows * around))
        self.wall_angle = ((j + 0.5 * (i % 2)) / around * 2 * np.pi).ravel() + loose[0] * 0.022
        self.wall_z = ((i + 0.5) * LENGTH / rows).ravel() + loose[1] * 0.14
        self.wall_depth = 0.45 + loose[2] * 0.22
        s = 0.80
        a, b = np.meshgrid(np.arange(-14, 15), np.arange(-14, 15), indexing="ij")
        x, y = (a + 0.5 * (b % 2)).ravel() * s, (b * 0.866).ravel() * s
        keep = x * x + y * y < 9.6 ** 2
        self.lid = np.stack([x[keep], y[keep]], axis=1)
        self.n = len(self.place[0])
        self.m = self.n + len(self.wall_z) + len(self.lid)
        extra = np.random.default_rng(23).uniform(size=(self.m - self.n, 4))
        self.traits = np.concatenate([scene.ball_traits()[1], extra])
        self.kinds = np.zeros(self.m, int)
        self.kinds[:N_GIANTS], self.kinds[self.n:] = 1, 2
        self.seeds = np.random.default_rng(3).uniform(0, 6, self.m)
        pops = scene.pop_times(self.events, self.n)
        worlds.POP_TIMES["t"] = np.concatenate([pops, np.full(self.m - self.n, 1e9)])
        worlds.BUBBLE_TIMES["t"] = np.concatenate([scene.bubble_times(), np.full(self.m - self.n, 1e9)])

    @staticmethod
    def _offsets(n):
        """Well spread points: time, lens (disc) and pixel jitter for each sub-frame."""
        k = np.arange(n)
        radius, angle = np.sqrt((k + 0.5) / n), k * 2.399963
        lens = np.stack([radius * np.cos(angle), radius * np.sin(angle)], axis=1)
        order = np.random.default_rng(1).permutation(n)
        jitter = np.stack([(k * 0.754878) % 1, (k * 0.569840) % 1], axis=1) - 0.5
        return list(zip((order + 0.5) / n, lens, jitter))

    # --- OpenGL objects
    def _gl(self, scale):
        ctx = self.ctx = moderngl.create_standalone_context(require=430)
        self.out_size = (config.WIDTH, config.HEIGHT)
        size = self.size = (int(config.WIDTH * scale) // 2 * 2, int(config.HEIGHT * scale) // 2 * 2)

        def variant(source, name):
            return source.replace("#version 430", f"#version 430\n#define {name}", 1)

        self.programs = {
            "ball": ctx.program(vertex_shader=shaders.BALL_VS, fragment_shader=shaders.BALL_FS),
            "ghost": ctx.program(vertex_shader=shaders.BALL_VS, fragment_shader=variant(shaders.BALL_FS, "NEAR")),
            "mesh": ctx.program(vertex_shader=shaders.MESH_VS, fragment_shader=shaders.MESH_FS),
            "ring": ctx.program(vertex_shader=shaders.MESH_VS, fragment_shader=variant(shaders.MESH_FS, "RING")),
            "ball_shadow": ctx.program(vertex_shader=shaders.BALL_VS, fragment_shader=shaders.SHADOW_FS),
            "mesh_shadow": ctx.program(vertex_shader=shaders.MESH_VS, fragment_shader=shaders.SHADOW_FS),
        }
        self.geometry = {}
        for name, detail in (("hero", 72), ("near", 28 if config.HEIGHT <= 1080 else 40), ("mid", 16), ("small", 10), ("far", 6)):
            vertices, faces = cube_sphere(detail)
            self.geometry[name] = (ctx.buffer(vertices.tobytes()), ctx.buffer(faces.tobytes()), ["3f"], ["in_dir"])
        stored = np.load(guests.MESH_FILE)
        for name in {key[:-2] for key in stored.files}:
            self.geometry[name] = (ctx.buffer(stored[f"{name}_v"].tobytes()), ctx.buffer(stored[f"{name}_f"].tobytes()),
                                   ["3f", "3f", "3f", "2f"], ["in_pos", "in_normal", "in_color", "in_kind"])
        # Groups of instances: (program, shadow program, geometry, room)
        big = self.m
        self.groups = {
            "hero": ("ball", "ball_shadow", "hero", 64), "near": ("ball", None, "near", big),
            "mid": ("ball", None, "mid", big), "small": ("ball", None, "small", big), "far": ("ball", None, "far", big),
            "ghost": ("ghost", None, "near", big), "ghost_small": ("ghost", None, "small", big),
            "cast_mid": (None, "ball_shadow", "small", big),
            "cast_far": (None, "ball_shadow", "far", big), "duck": ("mesh", "mesh_shadow", "duck", 16),
            "duck_mid": ("mesh", None, "duck_mid", 2048), "duck_far": ("mesh", None, "duck_far", big),
            "cast_duck": (None, "mesh_shadow", "duck_far", big), "ring": ("ring", None, "ring", big),
        }
        for name in GUESTS:
            self.groups[name] = ("mesh", "mesh_shadow", name, 64)
        self.slots = [self._slot(), self._slot()]

        def texture(shape, components, kind, smooth_=True):
            tex = ctx.texture(shape, components, dtype=kind)
            f = moderngl.LINEAR if smooth_ else moderngl.NEAREST
            tex.filter = (f, f)
            tex.repeat_x = tex.repeat_y = False
            return tex

        self.g = [texture(size, 4, k, False) for k in ("f2", "f2", "f4", "f2")]
        self.g_fbo = ctx.framebuffer(self.g, ctx.depth_renderbuffer(size))
        self.shadow_tex = ctx.depth_texture(SHADOW_SIZE)
        self.shadow_tex.compare_func = "<="
        self.shadow_tex.repeat_x = self.shadow_tex.repeat_y = False
        self.shadow_fbo = ctx.framebuffer(depth_attachment=self.shadow_tex)
        self.inside = texture(size, 4, "f2")
        self.inside_fbo = ctx.framebuffer([self.inside])
        self.sum_tex = texture(size, 4, "f4")
        self.sum_fbo = ctx.framebuffer([self.sum_tex])
        self.finest = max(0, round(np.log2(config.HEIGHT / 1080)))      # so that the glow is as wide in 4K as at 1080p
        self.mips, shape = [], size
        for _ in range(6 + self.finest):
            shape = (shape[0] // 2, shape[1] // 2)
            tex = texture(shape, 4, "f4")
            self.mips.append((tex, ctx.framebuffer([tex])))
        self.out_fbo = ctx.framebuffer([ctx.texture(self.out_size, 3)])
        self.hud_tex = texture(race.HUD_SIZE, 4, "f1", False)
        self.zone_tex = texture(self.exposure.shape[:0:-1], 1, "f4")
        self.digit_tex = ctx.texture(self.digits.shape[::-1], 1, self.digits[::-1].tobytes())
        self.digit_tex.build_mipmaps()
        self.digit_tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        quad = ctx.buffer(np.array([-1, -1, 3, -1, -1, 3], "f4").tobytes())
        self.quads = {}
        for name, fs in (("light", shaders.LIGHT_FS), ("copy", shaders.COPY_FS), ("final", shaders.FINAL_FS)):
            program = ctx.program(vertex_shader=shaders.QUAD_VS, fragment_shader=fs)
            self.quads[name] = (program, ctx.vertex_array(program, [(quad, "2f", "in_pos")]))

    def _slot(self):
        """Instance buffers and vertex arrays for one world."""
        slot = {}
        for name, (draw, cast, geometry, room) in self.groups.items():
            buffer = self.ctx.buffer(reserve=room * 128, dynamic=True)
            slot[name] = (buffer, *(self._array(p, geometry, buffer) if p else None for p in (draw, cast)))
        return slot

    def _array(self, program, geometry, instances):
        program = self.programs[program]
        vbo, ibo, formats, names = self.geometry[geometry]

        def layout(formats, names, tail=""):
            text = " ".join(f if n in program else f"{int(f[0]) * 4}x" for f, n in zip(formats, names))
            return text + tail, [n for n in names if n in program]

        a, a_names = layout(formats, names)
        b, b_names = layout(["4f"] * 8, ROW, "/i")
        return self.ctx.vertex_array(program, [(vbo, a, *a_names), (instances, b, *b_names)], index_buffer=ibo)

    @staticmethod
    def put(program, **values):
        for name, value in values.items():
            if name in program:
                if isinstance(value, np.ndarray) and value.ndim == 2:
                    value = value.T if value.shape == (4, 4) else value
                    program[name].write(np.ascontiguousarray(value, "f4").tobytes())
                elif isinstance(value, np.ndarray):
                    program[name].value = tuple(float(v) for v in value)
                else:
                    program[name].value = value

    # --- One world at one moment
    def _tube(self, number, t, cam):
        """Tunnel positions of all the balls, the simulated ones and the fixed ones."""
        w = scene.wall_parameters(t)
        angle = self.wall_angle + scene.wall_spin(t)
        c, s = np.cos(angle), np.sin(angle)
        radius = scene.wall_radius(w, c, s, self.wall_z) + self.wall_depth
        wall = np.stack([radius * c, radius * s, self.wall_z], axis=1)
        lid = np.column_stack([self.lid, np.full(len(self.lid), cam["ez"] - 31.4)])
        return np.concatenate([self.place[number].astype(np.float64), wall, lid])

    def prepare(self, number, t, zoom_index, slot):
        """Dress, place and sort everything that one world shows during this frame."""
        pack = Pack()
        pack.slot = slot
        inside = zoom_index == "pixel"                        # the cubes, seen before the camera gets there
        held = T["paper"] <= t < scene.CHARGE if zoom_index is None else not inside and zoom_index >= scene.N_WORLDS
        if held:                                              # until it wakes up, the drawing moves at 12 pictures per second
            number = number // 5 * 5
        follow = 0 if held else 1
        t0 = number / config.FPS
        t1 = t0 + follow / config.FPS
        cam0 = pack.cam0 = self.camera(t0, zoom_index)
        cam1 = pack.cam1 = self.camera(t1, zoom_index)
        wall = T["pixel"] if inside else None
        tube0, tube1 = self._tube(number, wall or t0, cam0), self._tube(number + follow, wall or t1, cam1)
        state = self.state[number].astype(np.float64)
        state1 = self.state[number + follow].astype(np.float64)
        voxel = inside or T["pixel"] <= t < T["disco"]
        if voxel:
            tube0 = np.round(tube0 / 0.8) * 0.8
            tube1 = tube0
        d0 = scene.ahead(cam0, tube0[:, 2])
        d1 = cam1["ez"] - tube1[:, 2]
        d1 = d1 - LENGTH * np.round((d1 - d0) / LENGTH)
        p0, p1 = scene.to_render(tube0, cam0, d0), scene.to_render(tube1, cam1, d1)

        index = None
        if T["spiral"] - 0.1 <= t < T["robot"] + 1.3:
            index = np.zeros(self.m)
            index[N_GIANTS:self.n] = scene.spiral_targets(self.n - N_GIANTS, t, cam0["ez"])[1]
        screen = Screen(p0, cam0, self.voice)
        c = worlds.Context(t, cam0, p0, d0, tube0, self.traits, self.kinds, self.pulses, self.envelopes, screen, index)
        w = pack.world = worlds.world(c, zoom_index)
        pack.context = c

        n = self.n
        radius, glow, morph, shape, hue = np.full(self.m, 0.47), *(np.zeros(self.m) for _ in range(4))
        radius[n:] += 0.07 * (self.traits[n:, 0] - 0.4)
        radius[:n], glow[:n], morph[:n] = state[:, 4], state[:, 5], state[:, 6]
        shape[:n], hue[:n] = state1[:, 7], state1[:, 8]
        q0, q1 = np.tile((1.0, 0, 0, 0), (self.m, 1)), np.tile((1.0, 0, 0, 0), (self.m, 1))
        if not voxel:
            q0[:n], q1[:n] = unit(state[:, :4]), unit(state1[:, :4])
            q0[n:] = q1[n:] = unit(self.traits[n:] - 0.5)
            q1 *= np.sign((q0 * q1).sum(1, keepdims=True) + 1e-9)
        glow, morph = glow * w["notes"], morph * w["notes"]
        morph[worlds.WATCHER["giant"]] *= 1 - scene.watching(t)
        if w["spin"] and not voxel:                           # every kick gives each ball a sharp turn
            axis = unit(self.traits[:, :3] - 0.5)
            last = np.maximum(c.hit, 0)
            for q, later in ((q0, 0.0), (q1, t1 - t0)):
                age = np.maximum(c.late + later - c.kicks.t[last], 0)
                half = 0.5 * w["spin"] * (last + 1 - np.exp(-age / 0.045))
                turn_w, turn_v = np.cos(half), axis * np.sin(half)[:, None]
                q[:] = np.column_stack([turn_w * q[:, 0] - (turn_v * q[:, 1:]).sum(1),
                                        turn_w[:, None] * q[:, 1:] + q[:, :1] * turn_v + np.cross(turn_v, q[:, 1:])])
            q1 *= np.sign((q0 * q1).sum(1, keepdims=True) + 1e-9)
        tint = np.clip(morph * 1.6, 0, 1)[:, None] * (self.kinds[:, None] == 0)
        color = w["color"] * (1 - tint) + note_color(hue) * tint
        scale = w["scale"] * radius
        if voxel:
            scale = np.where(self.kinds == 1, 1.395, 0.466)
            morph = morph * 0
        glow = glow + w["glow"]

        # Balls that must look somewhere: ducks stand on the wall, hearts face the camera
        for kind in (1, 2):
            i = np.flatnonzero(w["orient"] == kind)
            if len(i) == 0:
                continue
            if kind == 1:
                up = unit(-np.column_stack([tube0[i, :2], np.zeros(len(i))]))
                a = (self.traits[i, 3] - 0.5) * 1.8 + 0.25 * np.sin(t * 6 + self.seeds[i] * 3)
                front = np.column_stack([np.sin(a) * -up[:, 1], np.sin(a) * up[:, 0], np.cos(a)])
            else:
                front = unit(cam0["eye"] - p0[i])
                a = 0.5 * (self.traits[i, 3] - 0.5) + 0.22 * np.sin(t * 9 + self.seeds[i] * 4)
                side = unit(np.cross(cam0["up"], front))
                up = np.cos(a)[:, None] * cam0["up"] + np.sin(a)[:, None] * side
            front = unit(front)
            up = unit(up - front * (up * front).sum(1, keepdims=True))
            q0[i] = q1[i] = quaternions(np.cross(up, front), up, front)

        # How exposed each ball is: the deeper in the wall, the darker
        shade = np.ones(self.m)
        if t > 8 and not T["bubbles"] < t < T["squeeze"] and not T["space"] < t < T["spiral"]:
            rad = np.linalg.norm(tube0[:n, :2], axis=1)
            ahead = (d0[:n] > -2) & (d0[:n] < 22)
            inner = np.percentile(rad[ahead], 20)
            fade = smooth((t - 8) / 3)
            shade[:n] = 1 - 0.85 * fade * smooth((rad - inner - 0.35) / 1.7)
            shade[:N_GIANTS] = 1
            shade[n:] = 1 - 0.80 * fade
            if voxel:
                shade[:] = np.clip(shade + 0.5, 0, 1)
        rows = np.empty((self.m, 32), "f4")
        rows[:, 0:3], rows[:, 3], rows[:, 4:7], rows[:, 7] = p0, scale, p1, glow
        rows[:, 8:12], rows[:, 12:16] = q0, q1
        rows[:, 16:19], rows[:, 19] = color, self.seeds
        rows[:, 20], rows[:, 21], rows[:, 22], rows[:, 23] = shape, morph, w["shape"], w["amount"]
        rows[:, 24], rows[:, 25], rows[:, 26], rows[:, 27] = w["skin"], w["a"], w["b"], shade
        rows[:, 28:31], rows[:, 31] = w["emit"], w["pearl"]

        # What the camera can see, from front to back
        seen = np.zeros(self.m, bool)
        for p, cam in ((p0, cam0), (p1, cam1)):
            rel = p - cam["eye"]
            depth, reach = rel @ cam["forward"], scale * 1.9 + 0.1
            side, tall = np.hypot(1, cam["tan"] * ASPECT), np.hypot(1, cam["tan"])
            seen |= (depth > -reach) & (np.abs(rel @ cam["right"]) < depth * cam["tan"] * ASPECT + reach * side) \
                & (np.abs(rel @ cam["up"]) < depth * cam["tan"] + reach * tall)
        dist = np.linalg.norm(p0 - cam0["eye"], axis=1)
        order = np.argsort(dist)
        order = order[seen[order]]
        if voxel:                                             # one cube per cell, the brightest
            best = order[np.argsort(-glow[order], kind="stable")]
            cells = np.round(tube0[best] / 0.8).astype(np.int64) @ np.array((1, 1000, 1000000))
            keep = best[np.unique(cells, return_index=True)[1]]
            order = keep[np.argsort(dist[keep])]
        duck = w["duck"][order]
        b, swimmers = order[~duck], order[duck]
        shaped = (morph > 0.05) | ((w["amount"] > 0.05) & (not voxel))
        giant = self.kinds == 1
        ghost = (dist < 2.9) | (w["skin"] == SKIN["BUBBLE"])
        # Detail by radius in pixels of the final picture; shapes with points need more
        pixels = scale / np.maximum(dist, 0.5) * config.HEIGHT / 2 / cam0["tan"] * np.where(shaped, 5.0, 1.0)
        level = np.digitize(pixels, (34, 95, 280))
        groups = {"ghost": b[ghost[b] & (level[b] > 1)], "ghost_small": b[ghost[b] & (level[b] < 2)],
                  "near": b[~ghost[b] & (level[b] == 3)], "mid": b[~ghost[b] & (level[b] == 2)],
                  "small": b[~ghost[b] & (level[b] == 1)], "far": b[~ghost[b] & (level[b] == 0)],
                  "duck_mid": swimmers[dist[swimmers] < 7], "duck_far": swimmers[dist[swimmers] >= 7],
                  "ring": order[w["ring"][order]]}
        pack.rows = {name: rows[i] for name, i in groups.items()}

        # Key light beside the camera, and what casts shadows from it
        eye, f, r, u = cam0["eye"], cam0["forward"], cam0["right"], cam0["up"]
        pack.light = eye + u * 2.1 + r * 1.35 - f * 0.5
        if w["shadows"] < 0.5:
            pack.light = eye - r * 45 + u * 30 - f * 22
        from_light = np.linalg.norm(p0 - pack.light, axis=1)
        casts = (self.kinds < 2) & (from_light > scale + 0.9) & (from_light < 22) & (w["skin"] != SKIN["BUBBLE"]) \
            & ((p0 - pack.light) @ f > -0.5) & (w["shadows"] > 0.5)
        pack.rows["cast_mid"] = rows[casts & (shaped | giant) & ~w["duck"]]
        pack.rows["cast_far"] = rows[casts & ~shaped & ~giant & ~w["duck"]]
        pack.rows["cast_duck"] = rows[casts & w["duck"]]

        # Balls lit by a note light up their neighbours
        score = glow / (1 + 0.04 * dist ** 2) * (d0 > -3) * (w["skin"] != SKIN["COUNTDOWN"])
        chosen = np.argsort(-score)[:MAX_LIGHTS]
        chosen = chosen[glow[chosen] > 0.03]
        pack.l_pos, pack.l_col = np.zeros((MAX_LIGHTS, 4)), np.zeros((MAX_LIGHTS, 3))
        pack.l_pos[:len(chosen)] = np.column_stack([p0[chosen], scale[chosen]])
        power = np.where(giant[chosen], 2.4, 1.15) * np.minimum(glow[chosen], 1.2)
        pack.l_col[:len(chosen)] = color[chosen] * power[:, None]
        pack.n_lights = len(chosen)
        far = np.array((6.5, 14.0, 22.0))
        turn = t * 1.3 + np.array((0, 2.1, 4.2))
        pack.a_pos = np.column_stack([scene.curve(cam0, far) + 1.5 * np.stack([np.cos(turn), np.sin(turn)], axis=1), -far])
        self._actors(pack, t0, t1, zoom_index)
        pack.count = {}
        for name, data in pack.rows.items():
            room = self.groups[name][3]
            pack.count[name] = min(len(data), room)
            if len(data):
                slot[name][0].orphan()
                slot[name][0].write(np.ascontiguousarray(data[:room], "f4").tobytes())
        return pack

    def _actors(self, pack, t0, t1, zoom_index):
        """Guests and special balls, which are placed by hand."""
        for name in ("hero", "duck", *GUESTS):
            pack.rows[name] = np.zeros((0, 32), "f4")
        cameras = (pack.cam0, pack.cam1)

        def row(p0, p1, size, color, q0=(1, 0, 0, 0), q1=None, skin="PLAIN", a=0.0, b=0.0, glow=0.0, seed=0.1):
            out = np.zeros(32, "f4")
            out[0:3], out[3], out[4:7], out[7] = p0, size, p1, glow
            out[8:12], out[12:16] = q0, q0 if q1 is None else q1
            out[16:19], out[19] = color, seed
            out[24], out[25], out[26], out[27] = SKIN[skin], a, b, 1.0
            return out

        def add(group, data):
            pack.rows[group] = np.concatenate([pack.rows[group], data[None]])

        def bent(p, cam):
            return np.asarray(p, float) + (*scene.curve(cam, -p[2]), 0)

        def rotation(m):
            return quaternions(m[:, 0][None], m[:, 1][None], m[:, 2][None])[0]

        def portal(now, later, size):
            """Ball with the next world inside."""
            pack.portal, pack.portal_size = bent(now, cameras[0]), size
            add("hero", row(pack.portal, bent(later, cameras[1]), size, (1, 1, 1), skin="PORTAL"))

        if zoom_index == "pixel" or zoom_index == scene.N_WORLDS:
            return
        if zoom_index is not None:
            d0, d1 = scene.portal_distance(t0, zoom_index), scene.portal_distance(t1, zoom_index)
            if t1 >= scene.bar_b(zoom_index + 1):
                d1 = d0
            portal((0, 0, -d0), (0, 0, -d1), scene.PORTAL_RADIUS)
            return
        if race.glutton(t0):
            (now, size), (later, _) = race.throat(t0), race.throat(t1 if race.glutton(t1) else t0)
            portal(now, later, size)
        first, second = guests.meshes(t0), guests.meshes(t1)
        if [m[0] for m in first] != [m[0] for m in second]:
            second = first
        for (name, p, r, size, color), (_, p_, r_, _, _) in zip(first, second):
            q0, q1 = rotation(r), rotation(r_)
            q1 = q1 * (1 if q0 @ q1 >= 0 else -1)
            add(name, row(bent(p, cameras[0]), bent(p_, cameras[1]), size, color, q0, q1))

        def ball(position, size, skin, color=(1, 1, 1), spin=0.0, tilt=0.0, **more):
            """position is a function of time in render space, before the bend."""
            points = [bent(np.asarray(position(t), float), cam) for t, cam in zip((t0, t1), cameras)]
            turns = [rotation(guests.turn(2, tilt) @ guests.turn(1, spin * t)) for t in (t0, t1)]
            add("hero", row(*points, size, color, *turns, skin, **more))

        self._bits(pack, guests.bits(t0, self.camera))
        later = guests.stars(t1 - 1e-4, self.camera, self.pulses[0].t)
        for which, star in guests.stars(t0, self.camera, self.pulses[0].t).items():
            p, size, color, spin = star
            p_ = later.get(which, star)[0]
            data = row(bent(p, cameras[0]), bent(p_, cameras[1]), size, color, rotation(guests.turn(2, spin) @ guests.turn(0, 0.5 * spin)))
            data[20], data[21] = scene.SPIKY, 0.8
            add("hero", data)
        if T["race"] <= t0 < T["pixel"]:
            self._race(pack, t0, t1, row, add, bent, rotation)
        if 110.35 < t0 < 121.43:
            kick = float(self.pulses[0].decay(t0, 0.14))
            ball(lambda t: (0.0, guests.DISCO(t), -8.5), 1.55 * (1 + 0.10 * kick), "MIRROR", spin=0.9, seed=2.0)
        if 121.45 < t0 < 133.55:
            ball(lambda t: guests.PIZZA(t)[[1, 2, 0]] * (1, 1, -1), 2.45, "PIZZA", spin=0.22, tilt=0.42)
        if t0 >= T["coda"]:                                    # somebody is still there
            for name in pack.rows:
                pack.rows[name] = pack.rows[name][:0]
            t = t0 - T["coda"]
            lid = smooth((t - 0.30) / 0.10) * (1 - np.exp(-((t - 0.86) / 0.045) ** 2)) \
                * (1 - np.exp(-((t - 1.05) / 0.045) ** 2)) * (1 - smooth((t - 1.52) / 0.10))
            cam = pack.cam0
            aside = -9 * smooth((t - 0.50) / 0.06) + 9 * smooth((t - 0.78) / 0.04)
            pack.world["gaze"] = cam["eye"] + cam["right"] * aside
            if lid > 0.01:
                for side in (-1, 1):
                    p = cam["eye"] + cam["forward"] * 5.0 + cam["right"] * side * 1.05
                    add("hero", row(p, p, 0.82, (0, 0, 0), skin="EYE", a=lid, b=0.5, glow=0.55, seed=1.0))

    @staticmethod
    def _balls(pack, p, size, color, glow):
        """Rows for plain balls that stand still in the tunnel while the camera flies."""
        out = np.zeros((len(p), 32), "f4")
        moved = p + (0, 0, pack.cam0["ez"] - pack.cam1["ez"])
        for k, (q, cam) in enumerate(((p, pack.cam0), (moved, pack.cam1))):
            out[:, 4 * k:4 * k + 2] = q[:, :2] + scene.curve(cam, -q[:, 2])
            out[:, 4 * k + 2] = q[:, 2]
        out[:, 3], out[:, 7], out[:, 8], out[:, 12] = size, glow, 1, 1
        out[:, 16:19], out[:, 19], out[:, 24], out[:, 27] = color, 0.1, SKIN["PLAIN"], 1
        return out

    def _bits(self, pack, bits):
        """Small things that fly: smoke, drops, sparks, paper, crumbs."""
        if not bits:
            return
        p, size, color, glow, smoke, cube = (np.array(v, float) for v in zip(*bits))
        rows = self._balls(pack, p, size, color, glow)
        rows[:, 22], rows[:, 23] = scene.CUBE, cube
        rows[:, 24] = np.where(smoke < 1, SKIN["SMOKE"], SKIN["PLAIN"])
        rows[:, 25] = smoke
        pack.rows["ghost_small"] = np.concatenate([pack.rows["ghost_small"], rows[smoke < 1]])
        pack.rows["small"] = np.concatenate([pack.rows["small"], rows[smoke >= 1]])

    def _race(self, pack, t0, t1, row, add, bent, rotation):
        """Road, cars, smoke and starting lights of the taco race."""
        cameras = (pack.cam0, pack.cam1)

        def along(r, p, cam):
            """Turn something with the track, which is curved where it stands."""
            bend = 2 * cam["bend"] * -p[2]
            return guests.turn(1, -np.arctan(bend[0])) @ guests.turn(0, np.arctan(bend[1])) @ r

        first, second = self.race.meshes(t0), self.race.meshes(t1)
        if [m[0] for m in first] != [m[0] for m in second]:
            second = first
        for (name, p, r, size, color, glow), (_, p_, r_, _, _, _) in zip(first, second):
            q0, q1 = rotation(along(r, p, cameras[0])), rotation(along(r_, p_, cameras[1]))
            q1 = q1 * (1 if q0 @ q1 >= 0 else -1)
            add(name, row(bent(p, cameras[0]), bent(p_, cameras[1]), size, color, q0, q1, glow=glow))

        road, size, color, glow = self.race.road(t0, pack.cam0)
        rows = self._balls(pack, road, size, color, glow)
        near = road[:, 2] > -9
        for name, part in (("small", rows[near]), ("far", rows[~near])):
            pack.rows[name] = np.concatenate([pack.rows[name], part])
        self._bits(pack, self.race.particles(t0))
        lamps, later = self.race.lamps(t0), self.race.lamps(t1)
        for (p, size, color, glow), (p_, _, _, _) in zip(lamps, later if len(later) == len(lamps) else lamps):
            add("hero", row(bent(p, cameras[0]), bent(p_, cameras[1]), size, color, glow=glow))

    # --- Drawing
    @staticmethod
    def _draw(pack, names, which):
        for name in names:
            count = pack.count.get(name, 0)
            array = pack.slot[name][which]
            if count and array is not None:
                array.render(instances=count)

    def draw(self, pack, part, lens, jitter, index, target, weight, inside=None):
        """One sub-frame of one world, lit, added to the target."""
        ctx, w = self.ctx, pack.world
        a, b = pack.cam0, pack.cam1
        eye0, forward, up, tan, focus = (a[k] + (b[k] - a[k]) * part for k in ("eye", "forward", "up", "tan", "focus"))
        forward = unit(forward)
        right = unit(np.cross(forward, up))
        up = np.cross(right, forward)
        aperture = 0.0 if w["style"] == 1 else 0.05
        eye = eye0 + aperture * (lens[0] * right + lens[1] * up)
        forward = unit(eye0 + forward * focus - eye)
        right = unit(np.cross(forward, up))
        up = np.cross(right, forward)
        proj = perspective(tan, ASPECT, 0.12, 90)
        proj[0, 2], proj[1, 2] = -jitter[0] * 2 / self.size[0], -jitter[1] * 2 / self.size[1]
        view_proj = proj @ look(eye, right, up, forward)
        # The light, which is above and to the right of the camera, must see all that the camera does from 0.8 ahead:
        # otherwise the shadows end in plain sight, along a line that never moves
        wide, tall = (1.03 * max(view, (0.8 * view + away) / 1.3) for view, away in ((a["tan"] * ASPECT, 1.35), (a["tan"], 2.1)))
        light_proj = perspective(tall, wide / tall, 0.45, 45) @ look(pack.light, a["right"], a["up"], a["forward"])
        t = pack.context.t
        gaze = w["gaze"] if w["gaze"] is not None else eye0
        mesh_names = ("duck", "duck_mid", "duck_far", *GUESTS)
        portal = hasattr(pack, "portal")

        ctx.enable(moderngl.DEPTH_TEST)
        if w["shadows"] > 0.5:
            self.shadow_fbo.use()
            self.shadow_fbo.clear(depth=1.0)
            for name in ("ball_shadow", "mesh_shadow"):
                self.put(self.programs[name], view_proj=light_proj, time=t, part=part)
            self._draw(pack, ("cast_mid", "cast_far", "cast_duck", "duck", *GUESTS[:-1]), 2)
            if not portal:
                self._draw(pack, ("hero",), 2)
        self.g_fbo.use()
        self.g_fbo.clear()
        self.digit_tex.use(6)
        for name in ("ball", "ghost", "mesh", "ring"):
            self.put(self.programs[name], view_proj=view_proj, time=t, part=part, eye=eye, cam_up=up, gaze=gaze,
                     digits=6, grain=float(index) * 0.137 + 0.01)
        self._draw(pack, ("hero",) + mesh_names + ("near", "mid", "small", "far", "ghost", "ghost_small", "ring"), 1)
        ctx.disable(moderngl.DEPTH_TEST)

        program, quad = self.quads["light"]
        for k, tex in enumerate((*self.g, self.shadow_tex)):
            tex.use(k)
        if inside is not None:
            inside.use(5)
        cover, ball = 0.0, np.zeros(3)
        if portal:                                             # where the ball with the next world is on the picture
            sine = min(0.999, pack.portal_size / np.linalg.norm(pack.portal - eye0))
            cover = float(smooth((sine - 0.45) / 0.45))
            at = view_proj @ np.append(pack.portal, 1.0)
            ball = np.array((*(at[:2] / at[3] * 0.5 + 0.5), sine / np.sqrt(1 - sine ** 2) / tan * 0.5))
        self.put(program, g_albedo=0, g_normal=1, g_world=2, g_emit=3, shadow_map=4, inside=5, view_proj=view_proj,
                 light_proj=light_proj, penumbra=(0.0056 / wide, 0.0056 / tall), eye=eye, cam_f=forward, cam_r=right, cam_u=up, key_pos=pack.light,
                 key_color=np.asarray(w["key"]), ambient=np.asarray(w["ambient"]), fog=np.asarray(w["fog"]),
                 tan_fov=(tan * ASPECT, tan), key_range=float(w["key_range"]), grain=float(index) + 0.5,
                 weight=weight, fog_start=float(w["fog_start"]), fog_length=float(w["fog_length"]),
                 disco=float(w["disco"]), shadows=float(w["shadows"]), cover=cover, portal=ball, opened=float(inside is not None), time=t, style=int(w["style"]),
                 disco_pos=np.array((*scene.curve(a, 8.5), -8.5)) + (0, 0.3, 0),
                 rim_color=np.asarray(w["accents"][0]) * 0.5 + 0.15, n_lights=pack.n_lights, l_pos=pack.l_pos,
                 l_col=pack.l_col, a_pos=pack.a_pos, a_col=np.asarray(w["accents"]))
        target.use()
        ctx.enable(moderngl.BLEND)
        ctx.blend_func = moderngl.ONE, moderngl.ONE
        quad.render()
        ctx.disable(moderngl.BLEND)

    def frame(self, number):
        t = number / config.FPS
        further = scene.next_world(t)
        outer = self.prepare(number, t, scene.zoom_world(t), self.slots[0])
        inner = self.prepare(number, t, further, self.slots[1]) if further is not None else None
        self.sum_fbo.use()
        self.sum_fbo.clear()
        shutter = INK_SHUTTER if outer.world["style"] == 1 else SHUTTER
        for i, (when, lens, jitter) in enumerate(self.offsets):
            if inner is not None:
                self.inside_fbo.use()
                self.inside_fbo.clear()
                self.draw(inner, when * shutter, lens, jitter, i, self.inside_fbo, 1.0)
            self.draw(outer, when * shutter, lens, jitter, i, self.sum_fbo, 1 / self.samples,
                      self.inside if inner is not None else None)
        settings = worlds.lens(outer.context)
        settings["block"] = round(settings["block"] * self.out_size[1] / 1080)
        zones = self.exposure[min(number, len(self.exposure) - 1)]
        self.zone_tex.write(np.ascontiguousarray(zones[::-1], "f4").tobytes())
        if settings["hud_on"] > 0:
            self.hud_tex.write(self.display.draw(t, self.race).tobytes())
        return self.finish(settings)

    def finish(self, settings):
        """Bloom, lens and colour."""
        ctx = self.ctx
        program, quad = self.quads["copy"]
        source = self.sum_tex
        for level, (tex, fbo) in enumerate(self.mips):
            source.use(0)
            self.put(program, tex=0, texel=(1 / source.size[0], 1 / source.size[1]), mode=1 if level == 0 else 2, gain=1.0)
            fbo.use()
            quad.render()
            source = tex
        ctx.enable(moderngl.BLEND)
        ctx.blend_func = moderngl.ONE, moderngl.ONE
        for level in range(len(self.mips) - 1, self.finest, -1):
            tex = self.mips[level][0]
            tex.use(0)
            self.put(program, texel=(1 / tex.size[0], 1 / tex.size[1]), mode=2, gain=0.8)
            self.mips[level - 1][1].use()
            quad.render()
        ctx.disable(moderngl.BLEND)
        self.sum_tex.build_mipmaps()
        self.sum_tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        program, quad = self.quads["final"]
        self.sum_tex.use(0)
        self.mips[self.finest][0].use(1)
        self.hud_tex.use(2)
        self.zone_tex.use(3)
        self.put(program, tex=0, glow=1, hud=2, zones=3, size=tuple(float(v) for v in self.out_size), fisheye=FISHEYE, corner=CORNER,
                 **{name: float(value) for name, value in settings.items()})
        self.out_fbo.use()
        quad.render()
        self.sum_tex.filter = (moderngl.LINEAR, moderngl.LINEAR)
        return self.out_fbo.read(components=3, alignment=1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stills", type=float, nargs="*")
    parser.add_argument("--start", type=float, default=0.0)
    parser.add_argument("--end", type=float, default=scene.VIDEO_END)
    parser.add_argument("--samples", type=int, default=28)
    parser.add_argument("--scale", type=float, default=1.25)
    parser.add_argument("--draft", action="store_true", help="640x360 with few samples, for quick tests")
    parser.add_argument("--preview", action="store_true", help="1280x720 with some more samples, to watch it")
    parser.add_argument("--uhd", action="store_true", help="3840x2160 at full quality")
    parser.add_argument("--name", default="mamama")
    args = parser.parse_args()
    if args.draft:
        config.WIDTH, config.HEIGHT, args.samples, args.scale = 640, 360, 8, 1.25
    if args.preview:
        config.WIDTH, config.HEIGHT, args.samples, args.scale = 1280, 720, 12, 1.0
    if args.uhd:
        config.WIDTH, config.HEIGHT = 3840, 2160
    config.OUTPUT_DIR.mkdir(exist_ok=True)
    renderer = Renderer(args.samples, args.scale)
    clock = time.time()
    if args.stills:
        for t in args.stills:
            data = renderer.frame(round(t * config.FPS))
            image = Image.frombytes("RGB", renderer.out_size, data).transpose(Image.FLIP_TOP_BOTTOM)
            image.save(config.OUTPUT_DIR / f"still_{t:07.3f}.png")
        print(f"{(time.time() - clock) / len(args.stills):.2f} s per frame")
        return
    first, last = round(args.start * config.FPS), round(args.end * config.FPS)
    path = config.OUTPUT_DIR / f"{args.name}.mp4"
    quick = args.draft or args.preview
    if config.ENCODER == "hevc_nvenc":
        quality = ["-rc", "vbr", *(("-preset", "p4", "-cq", "24") if quick else ("-preset", "p7", "-cq", "19", "-multipass", "fullres")), "-b:v", "0"]
    else:
        quality = ["-preset", "fast" if quick else "medium", "-crf", "24" if quick else "18"]
    encoder = subprocess.Popen(
        [config.FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
         "-s", f"{config.WIDTH}x{config.HEIGHT}", "-r", str(config.FPS), "-i", "-",
         "-ss", f"{first / config.FPS}", "-i", str(config.MUSIC_FILE), "-map", "0:v", "-map", "1:a", "-vf",
         "vflip,scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
         "setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709", "-c:v", config.ENCODER,
         *quality, "-tag:v", "hvc1", "-c:a", "aac", "-b:a", "256k", "-af", "apad", "-t", f"{(last - first) / config.FPS}",
         "-movflags", "+faststart", str(path)], stdin=subprocess.PIPE)
    for number in range(first, last):
        encoder.stdin.write(renderer.frame(number))
        done = number + 1 - first
        if done % 300 == 0:
            print(f"{done}/{last - first} frames, {done / (time.time() - clock):.1f} fps", flush=True)
    encoder.stdin.close()
    if encoder.wait():
        raise SystemExit("ffmpeg failed")
    print(path)


if __name__ == "__main__":
    main()
