"""Ball tunnel physics driven by the music. Writes the state of every ball for every frame.

Usage: python simulate.py [--start SECONDS] [--end SECONDS]
The run starts from the last section saved in work/checkpoints at or before --start.
"""

import argparse
import math
import pickle
import time

import numpy as np
from numba import njit

import config
import guests
import race
import scene
from scene import LENGTH, N_BALLS, N_GIANTS, T, WAVE

SUBSTEPS, ITERATIONS = 4, 4
N = N_GIANTS + N_BALLS
CHECKPOINTS = config.WORK_DIR / "checkpoints"


@njit(cache=True, fastmath=True)
def _wall(w, x, y, z):
    radius = w[0] * (1 + w[1] * math.cos(w[2] * z - w[3]))
    if w[5] > 0:
        radius += w[5] * math.cos(w[4] * math.atan2(y, x) + w[6] * z)
    if w[7] > 0:
        d = math.sqrt(x * x + y * y) + 1e-9
        side = max(abs(x), abs(y)) / d
        radius *= 1 - w[7] + w[7] * 0.9 / max(side, 0.75)
    return radius


@njit(cache=True, fastmath=True)
def _pairs(p, r, pairs):
    """Pairs of balls that touch or are about to, from a periodic grid of unit cells."""
    n, count, margin = len(p), 0, 0.05
    nx, nz, half = 26, int(LENGTH), 13
    head = np.full(nx * nx * nz, -1, np.int32)
    nxt = np.full(n, -1, np.int32)
    for i in range(n):
        if r[i] > 0.5:
            for j in range(n):
                if r[j] <= 0.5 or j < i:
                    dz = p[i, 2] - p[j, 2]
                    dz -= LENGTH * round(dz / LENGTH)
                    reach = r[i] + r[j] + margin
                    if (p[i, 0] - p[j, 0]) ** 2 + (p[i, 1] - p[j, 1]) ** 2 + dz * dz < reach * reach:
                        pairs[count, 0], pairs[count, 1] = i, j
                        count += 1
            continue
        cx = min(nx - 2, max(1, int(p[i, 0] + half)))
        cy = min(nx - 2, max(1, int(p[i, 1] + half)))
        cz = int(p[i, 2]) % nz
        for ax in range(cx - 1, cx + 2):
            for ay in range(cy - 1, cy + 2):
                for oz in range(-1, 2):
                    j = head[(ax * nx + ay) * nz + (cz + oz) % nz]
                    while j >= 0:
                        dz = p[i, 2] - p[j, 2]
                        dz -= LENGTH * round(dz / LENGTH)
                        reach = r[i] + r[j] + margin
                        if (p[i, 0] - p[j, 0]) ** 2 + (p[i, 1] - p[j, 1]) ** 2 + dz * dz < reach * reach:
                            pairs[count, 0], pairs[count, 1] = i, j
                            count += 1
                        j = nxt[j]
        c = (cx * nx + cy) * nz + cz
        nxt[i] = head[c]
        head[c] = i
        if count > len(pairs) - 4000:
            break
    return count


@njit(cache=True, fastmath=True)
def _relax(p, r, mass, pairs, count, wall, eyes, guest, road, touch):
    n = len(p)
    for _ in range(ITERATIONS):
        for k in range(count):
            i, j = pairs[k, 0], pairs[k, 1]
            dx, dy, dz = p[i, 0] - p[j, 0], p[i, 1] - p[j, 1], p[i, 2] - p[j, 2]
            dz -= LENGTH * round(dz / LENGTH)
            reach = r[i] + r[j]
            d2 = dx * dx + dy * dy + dz * dz
            if d2 >= reach * reach or d2 < 1e-12:
                continue
            d = math.sqrt(d2)
            f = 0.8 * (reach - d) / d / (mass[i] + mass[j])
            a, b = f * mass[i], f * mass[j]
            p[i, 0] += dx * a
            p[i, 1] += dy * a
            p[i, 2] += dz * a
            p[j, 0] -= dx * b
            p[j, 1] -= dy * b
            p[j, 2] -= dz * b
            touch[i] = touch[j] = 1
        for i in range(n):
            # Room around the camera: a capsule that reaches forward (x, y, z, radius, length)
            for e in range(len(eyes)):
                dz = p[i, 2] - eyes[e, 2]
                dz -= LENGTH * round(dz / LENGTH)
                dz += min(eyes[e, 4], max(0.0, -dz))
                dx, dy = p[i, 0] - eyes[e, 0], p[i, 1] - eyes[e, 1]
                d = math.sqrt(dx * dx + dy * dy + dz * dz) + 1e-9
                depth = eyes[e, 3] + r[i] - d
                if depth > 0:
                    f = 0.30 * depth / d
                    p[i, 0] += dx * f
                    p[i, 1] += dy * f
                    p[i, 2] += dz * f
            for g in range(len(guest)):
                dx, dy, dz = p[i, 0] - guest[g, 0], p[i, 1] - guest[g, 1], p[i, 2] - guest[g, 2]
                dz -= LENGTH * round(dz / LENGTH)
                reach = guest[g, 3] + r[i]
                d2 = dx * dx + dy * dy + dz * dz
                if d2 < reach * reach:
                    d = math.sqrt(d2) + 1e-9
                    f = 0.6 * (reach - d) / d
                    p[i, 0] += dx * f
                    p[i, 1] += dy * f
                    p[i, 2] += dz * f
            # The road is a floor for the balls under it, and nothing may cross its path
            if road[0] > 0 and abs(p[i, 0]) < road[2] and road[1] - 0.3 - r[i] < p[i, 1] < road[1] + road[3]:
                if p[i, 1] < road[1] + 0.9:
                    p[i, 1] = road[1] - 0.3 - r[i]
                else:
                    p[i, 0] += 0.07 if p[i, 0] > 0 else -0.07
            rad = math.sqrt(p[i, 0] ** 2 + p[i, 1] ** 2) + 1e-9
            limit = _wall(wall, p[i, 0], p[i, 1], p[i, 2]) - r[i]
            if rad > limit:
                p[i, 0] *= limit / rad
                p[i, 1] *= limit / rad
                touch[i] = 2


@njit(cache=True, fastmath=True)
def _move(p, v, g_out, g_down, swirl, drag, homes, floats, dt):
    n, keep = len(p), math.exp(-drag * dt)
    for i in range(n):
        rad = math.sqrt(p[i, 0] ** 2 + p[i, 1] ** 2) + 1e-6
        ux, uy = p[i, 0] / rad, p[i, 1] / rad
        if i < N_GIANTS:
            for a in range(3):
                d = homes[i, a] - p[i, a]
                if a == 2:
                    d -= LENGTH * round(d / LENGTH)
                v[i, a] += (70 * d - 6 * v[i, a]) * dt
        else:
            pull = g_out * min(1.0, rad / 1.5)
            if floats[i]:                        # a bubble rises from the wall and slows down in the middle
                pull = -0.45 * g_out * min(1.0, rad / 3.0)
                for a in range(3):
                    v[i, a] *= 1 - min(1.0, 2.0 * dt)
            v[i, 0] += pull * ux * dt
            v[i, 1] += (pull * uy - g_down) * dt
            if swirl != 0:                       # the wall drags the balls around
                slip = swirl * rad - (-uy * v[i, 0] + ux * v[i, 1])
                f = min(1.0, 2.2 * dt) * slip
                v[i, 0] += -uy * f
                v[i, 1] += ux * f
        for a in range(3):
            v[i, a] *= keep
            p[i, a] += v[i, a] * dt


@njit(cache=True, fastmath=True)
def _finish(p, old, v, q, om, r, touch, swirl, dt):
    for i in range(len(p)):
        for a in range(3):
            d = p[i, a] - old[i, a]
            if a == 2:
                d -= LENGTH * round(d / LENGTH)
            v[i, a] = d / dt
        p[i, 2] %= LENGTH
        speed = math.sqrt(v[i, 0] ** 2 + v[i, 1] ** 2 + v[i, 2] ** 2)
        top = 17.0
        if speed > top:
            for a in range(3):
                v[i, a] *= top / speed
        if touch[i] > 0:
            keep = 0.982
            for a in range(3):
                v[i, a] *= keep
            # Rolling on the wall, whose inward normal is -(ux, uy, 0)
            rad = math.sqrt(p[i, 0] ** 2 + p[i, 1] ** 2) + 1e-6
            nx, ny = -p[i, 0] / rad, -p[i, 1] / rad
            sx, sy = v[i, 0] + swirl * p[i, 1], v[i, 1] - swirl * p[i, 0]
            f = 6.0 * dt
            om[i, 0] += (ny * v[i, 2] / r[i] - om[i, 0]) * f
            om[i, 1] += (-nx * v[i, 2] / r[i] - om[i, 1]) * f
            om[i, 2] += ((nx * sy - ny * sx) / r[i] - om[i, 2]) * f
        w, x, y, z = q[i, 0], q[i, 1], q[i, 2], q[i, 3]
        ox, oy, oz = om[i, 0] * dt / 2, om[i, 1] * dt / 2, om[i, 2] * dt / 2
        q[i, 0] = w - ox * x - oy * y - oz * z
        q[i, 1] = x + ox * w + oy * z - oz * y
        q[i, 2] = y + oy * w + oz * x - ox * z
        q[i, 3] = z + oz * w + ox * y - oy * x
        m = 1 / math.sqrt(q[i, 0] ** 2 + q[i, 1] ** 2 + q[i, 2] ** 2 + q[i, 3] ** 2)
        for a in range(4):
            q[i, a] *= m


class Tunnel:
    KEYS = ("p", "v", "q", "om", "glow", "morph", "shape", "hue", "waves", "turn", "kicks", "rng", "batted")

    def __init__(self, events):
        self.events, self.camera = events, scene.Camera(events)
        self.race = race.Race(self.camera, events)
        self.rng = np.random.default_rng(7)
        self.base, _ = scene.ball_traits()
        self.mass = np.ones(N)                                # inverse masses
        self.mass[:N_GIANTS] = 0.05
        self.pop_time = scene.pop_times(events, N)
        self.bubble_time = scene.bubble_times()
        self.pairs = np.empty((260000, 2), np.int32)
        a, r = self.rng.uniform(0, 2 * np.pi, N), 5.2 * np.sqrt(self.rng.uniform(0, 1, N))
        self.p = np.stack([r * np.cos(a), r * np.sin(a), self.rng.uniform(0, LENGTH, N)], axis=1)
        self.p[:N_GIANTS] = scene.giant_homes(0)
        self.v, self.om = np.zeros((N, 3)), np.zeros((N, 3))
        self.q = self.rng.normal(size=(N, 4))
        self.q /= np.linalg.norm(self.q, axis=1, keepdims=True)
        self.glow, self.morph, self.shape, self.hue = (np.zeros(N) for _ in range(4))
        self.waves, self.turn, self.kicks = [], 0, 0
        self.batted = (-9.0, np.empty(0, int))                # when the cat hit, and which balls
        self.radius = self.base.copy()
        self.watcher = scene.watcher(self.camera)

    # --- Hits ----------------------------------------------------------------------------
    def note(self, t, strength, pitch, slot, height):
        """Light the visible ball that sits at the pitch's place on the screen."""
        ring = T["drop"] <= t < T["eyes"] or T["disco"] <= t < T["space"] or t > T["zoom"]
        if ring:                                              # around the tunnel
            angle = 2 * np.pi * height + 0.55 * (slot // 16)
            sx, sy = 0.62 * np.cos(angle), 0.74 * np.sin(angle)
        else:                                                 # from left to right
            sx = -0.78 + 1.56 * height
            sy = (0.22, -0.34, 0.02, -0.52)[slot % 4] + 0.28 * np.sin(slot // 16 * 2.1)
            if T["race"] <= t < T["pixel"]:                  # in the sky, over the road
                sy = (0.66, 0.30, 0.50, 0.16)[slot % 4]
        cam = self.camera(t)
        d = self.camera.ray(cam, sx, sy)
        place = scene.to_render(self.p, cam)
        rel = place - cam["eye"]
        along = rel @ d
        miss = np.sqrt(np.maximum(0, (rel ** 2).sum(1) - along ** 2)) - self.base
        if t < 8:
            i = self.in_sight(rel, d)
        else:
            fits = (along > 3.2 + 0.08 * float(scene.SPEED(t))) & (along < 20) & (miss < 0.12)
            fits[:N_GIANTS] = False
            i = int(np.where(fits, along, np.inf).argmin()) if fits.any() else None
        if i is None:
            return
        accent = 1.0 if slot % 4 == 0 else 0.75
        self.glow[i] = self.morph[i] = accent
        self.shape[i] = (scene.STAR, scene.CUBE, scene.OCTA, scene.BLOB)[slot % 4]
        self.hue[i] = height
        inward = -self.p[i, :2] / (np.linalg.norm(self.p[i, :2]) + 1e-6)
        self.v[i, :2] += inward * accent * (0.8 if t < 8 else 2.8)
        self.om[i] += self.rng.normal(size=3) * 7

    def in_sight(self, rel, d):
        """Among tightly packed balls: the one closest to the direction d that others do not hide."""
        dist = np.linalg.norm(rel, axis=1)
        close = np.flatnonzero((dist < 6.5) & (rel @ d > 0))
        way, wide = rel[close] / dist[close, None], self.base[close] / dist[close]
        apart = np.arccos(np.clip(way @ way.T, -1, 1))
        hidden = ((apart < wide[None] * 0.95) & (dist[close][None] < dist[close][:, None] - 0.05)).any(1)
        off = np.arccos(np.clip(way @ d, -1, 1)) + 0.25 * np.maximum(0, 2.7 - dist[close]) + 9 * hidden + 9 * (close < N_GIANTS)
        best = int(off.argmin())
        return int(close[best]) if off[best] < 5 else None

    def hit_bass(self, t, strength):
        """A giant in sight swells and changes shape, and the balls around it jump."""
        cam = self.camera(t)
        d = scene.ahead(cam, self.p[:N_GIANTS, 2])
        seen = np.flatnonzero((d > 3) & (d < 17))
        if len(seen) == 0:
            return
        self.turn += 1
        g = int(seen[np.argsort(d[seen])][self.turn % len(seen)])
        self.morph[g], self.glow[g] = 0.55 + 0.6 * strength, 0.5 * strength
        self.shape[g] = int(self.rng.integers(0, 4))
        self.om[g] += self.rng.normal(size=3) * 4
        rel = self.p - self.p[g]
        rel[:, 2] -= LENGTH * np.round(rel[:, 2] / LENGTH)
        near = np.exp(-(np.linalg.norm(rel, axis=1) / 4.5) ** 2)
        quiet = 0.35 if T["bubbles"] <= t < T["squeeze"] or T["space"] <= t < T["zoom"] else 1.0
        self.throw(near * 4.6 * strength * quiet)

    def hit_kick(self, t, strength):
        self.kicks += 1
        power = float(scene.KICK_JUMP(t)) * strength
        if power > 0:
            everywhere = scene.zoom_world(t) is not None
            self.waves.append([t, power, 1e9 if everywhere else WAVE, -scene.BACK - 1.0, self.kicks])

    def hit_paw(self, t, swipe, slap):
        """The cat bats a handful of balls: they light up, change shape and cross the tunnel ahead of the camera."""
        cam = self.camera(t)
        hit, _, slaps = swipe
        start, _ = guests.swipe(hit - 0.15, *swipe)
        end, _ = guests.swipe(hit, *swipe)
        way = (end - start) / np.linalg.norm(end - start)
        rel = self.p - (start[0], start[1], cam["ez"] + start[2] - 1.5)
        rel[:, 2] -= LENGTH * np.round(rel[:, 2] / LENGTH)
        dist = np.linalg.norm(rel, axis=1)
        dist[:N_GIANTS] = np.inf
        batted = np.argsort(dist)[:48 if slap == slaps - 1 else 30]
        still = self.batted[1] if t - self.batted[0] < 0.25 else batted      # those of the first slap go on shining
        self.batted = (t, np.union1d(still, batted))
        n = len(batted)
        push = way * self.rng.uniform(9, 16, (n, 1)) + self.rng.normal(size=(n, 3)) * 2.2
        push[:, 2] -= self.rng.uniform(2, 9, n)                # ahead of the camera, so that they stay in sight for a while
        self.v[batted] = push
        self.om[batted] += self.rng.normal(size=(n, 3)) * 12
        self.shape[batted], self.hue[batted] = scene.STAR, self.rng.uniform(0, 1, n)

    def hit_hat(self, t, strength):
        if T["popcorn"] <= t < T["cat"]:
            self.pop(t)

    def pop(self, t):
        popped = np.abs(self.pop_time - t) < 1e-6
        self.throw(popped * self.rng.uniform(4.5, 8.5, N), spread=2.2)

    def throw(self, power, spread=0.25):
        """Speed towards the axis of the tunnel, with some disorder."""
        power = np.asarray(power) * self.rng.uniform(0.45, 1.2, N)
        power[:N_GIANTS] *= 0.3
        rad = np.linalg.norm(self.p[:, :2], axis=1, keepdims=True) + 0.3
        self.v[:, :2] -= self.p[:, :2] / rad * power[:, None]
        shake = spread * power[:, None] if spread < 1 else spread * (power[:, None] > 0)
        self.v += self.rng.normal(size=(N, 3)) * shake
        self.om += self.rng.normal(size=(N, 3)) * 1.1 * np.minimum(power, 6)[:, None]

    def start_section(self, name):
        """One-off pushes when a section begins."""
        rad = np.linalg.norm(self.p[:, :2], axis=1, keepdims=True) + 0.2
        out = np.concatenate([self.p[:, :2] / rad, np.zeros((N, 1))], axis=1)
        noise = self.rng.normal(size=(N, 3))
        u = self.rng.uniform(size=(N, 1))
        if name == "drop":                                    # everything blows up
            self.v = out * 12 + noise * 5 + (0, 0, -5)
            self.om += self.rng.normal(size=(N, 3)) * 9
        elif name in ("bubbles", "space"):                    # weightless
            self.v = self.v * 0.3 - out * u * (2.6 if name == "bubbles" else 3.6) + noise * 0.35
        elif name in ("eyes", "paper", "robot"):
            self.v *= 0.15 if name != "robot" else 0.0
            self.om *= 0.1
        elif name == "burst":                                 # after an implosion
            self.v = out * 13 + noise * 3.5
            self.om += self.rng.normal(size=(N, 3)) * 8
        elif name in ("zoom", "ducks", "all"):
            self.v = self.v - out * u * 6 + noise * 1.5

    # --- Time ----------------------------------------------------------------------------
    def step(self, t, dt, settle=False):
        cam = self.camera(max(t, 0))
        frozen = T["eyes"] <= t < T["scared"] or T["paper"] <= t < T["paper"] + 1 / 3
        for wave in list(self.waves):
            front = 1e9 if wave[2] > 1e8 else max(0.0, t - wave[0]) * wave[2]
            d = scene.ahead(cam, self.p[:, 2])
            reached = (d > wave[3]) & (d <= front)
            if reached.any():
                self.throw(reached * wave[1] * np.where(self.rng.uniform(size=N) < 0.45, 1.0, 0.35))
            wave[3] = front
            if front > LENGTH:
                self.waves.remove(wave)
        pull = float(scene.SPIRAL_PULL(t))
        size = self.base.copy()
        size[:N_GIANTS] *= float(scene.GIANT_SIZE(t))
        size[self.watcher] *= 1 + 0.30 * scene.watching(t)
        if pull > 0:
            even = min(1.0, pull / 8)
            size[N_GIANTS:] += (0.42 - size[N_GIANTS:]) * even
        radius = size * (1 + np.where(np.arange(N) < N_GIANTS, 0.28, 0.50) * self.morph)
        swirl = float(scene.SWIRL(t))
        cooked = scene.heat(t) if t < scene.BOILING else 0.0
        if cooked > 0:                                        # it boils: here and there a ball jumps off the wall
            jump = self.rng.uniform(size=N) < 0.55 * cooked * dt
            self.throw(jump * (3.0 + 5.5 * cooked), spread=0.3)
        old = self.p.copy()
        pull_out = float(scene.GRAVITY_OUT(t))
        if any(a <= t < b for a, b in scene.IMPLOSIONS):
            pull_out = -34.0
        floats = (self.bubble_time < t) & (t < T["bubbles"])
        _move(self.p, self.v, pull_out, float(scene.GRAVITY_DOWN(t)), swirl,
              9.0 if frozen else float(scene.DRAG(t)), scene.giant_homes(max(t, 0), cam, self.watcher), floats, dt)
        touch = np.zeros(N, np.int8)
        if pull < 2.5:
            self.p[:, 2] %= LENGTH
            speed = float(scene.SPEED(max(t, 0)))
            room = 1.55 if t < 8 else 1.9
            eyes = [(cam["eye"][0], cam["eye"][1], cam["ez"] % LENGTH, 0.0 if settle else room, min(5.0, 0.2 * speed))]
            if cam["world"] is not None:                      # room for both cameras and for the balls with worlds
                eyes = []
                for k in (cam["world"], cam["world"] + 1):
                    there, far = self.camera(t, k), scene.portal_distance(t, k)
                    eyes.append((*there["eye"][:2], there["ez"] % LENGTH, room, min(17.0, far - scene.PORTAL_RADIUS)))
                    if k < scene.N_WORLDS:
                        eyes.append((0.0, 0.0, (there["ez"] - far) % LENGTH, scene.PORTAL_RADIUS + 0.1, 0.0))
            extra, road = self.race.colliders(t)
            guest = np.concatenate([guests.colliders(t), np.reshape(extra, (-1, 4))])
            if len(guest):
                guest[:, 2] = (cam["ez"] + guest[:, 2]) % LENGTH      # the bend is only added when drawing
            count = _pairs(self.p, radius, self.pairs)
            _relax(self.p, radius, self.mass, self.pairs, count, scene.wall_parameters(t), np.array(eyes), guest, road, touch)
        if pull > 0:
            target, _ = scene.spiral_targets(N_BALLS, t, cam["ez"])
            d = target - self.p[N_GIANTS:]
            d[:, 2] -= LENGTH * np.round(d[:, 2] / LENGTH)
            self.p[N_GIANTS:] += d * (1 - np.exp(-pull * dt))
        _finish(self.p, old, self.v, self.q, self.om, size, touch, swirl, dt)
        # In the dark the lights fade slowly: twelve of them a second must not flicker
        self.glow *= np.exp(-dt / (0.15 + 0.23 * (1 - scene.smooth((t - 7) / 4))))
        self.morph *= np.exp(-dt / 0.20)
        self.radius = radius
        since, batted = t - self.batted[0], self.batted[1]
        if len(batted) and since < 0.45:                      # they shine while they cross the tunnel
            left = 1 - (since / 0.45) ** 2
            self.glow[batted] = np.maximum(self.glow[batted], 0.55 * left)
            self.morph[batted] = np.maximum(self.morph[batted], left)

    def save(self, path):
        path.write_bytes(pickle.dumps({k: getattr(self, k) for k in self.KEYS}))

    def load(self, path):
        for k, value in pickle.loads(path.read_bytes()).items():
            setattr(self, k, value)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--start", type=float, default=0.0)
    parser.add_argument("--end", type=float, default=scene.VIDEO_END + 0.1)
    args = parser.parse_args()
    CHECKPOINTS.mkdir(parents=True, exist_ok=True)
    events = scene.load_events()
    tunnel = Tunnel(events)
    dt = 1 / config.FPS / SUBSTEPS
    clock = time.time()

    sections = sorted(T.items(), key=lambda item: item[1])
    ready = [(t, CHECKPOINTS / f"{name}.pkl") for name, t in sections
             if t <= args.start + 1e-6 and (CHECKPOINTS / f"{name}.pkl").exists()]
    if args.start > 0 and ready:
        begin, path = ready[-1]
        tunnel.load(path)
        first = int(np.floor(begin * config.FPS))
    else:
        first = 0
        for i in range(int(4 / dt)):
            tunnel.step(-1, dt, settle=i < 3 / dt)
            tunnel.v *= 0.96
        print(f"settled in {time.time() - clock:.0f} s")

    queue = [(e[0], 1, tunnel.note, e) for e in events["notes"]]
    queue += [(e[0], 2, tunnel.hit_bass, e) for e in events["bass"]]
    queue += [(e[0], 3, tunnel.hit_kick, e) for e in events["kick"]]
    queue += [(e[0], 4, tunnel.hit_hat, e) for e in events["hat"]]
    queue += [(e[0], 5, lambda t, s: tunnel.pop(t), e) for e in events["kick"] if T["popcorn"] <= e[0] < T["cat"]]
    queue += [(s[0] + k * guests.TAP, 6, tunnel.hit_paw, (s[0] + k * guests.TAP, s, k)) for s in guests.SWIPES for k in range(s[2])]
    queue += [(t, 0, None, name) for name, t in sections]
    queue += [(end, 0, None, "burst") for _, end in scene.IMPLOSIONS]
    queue.sort(key=lambda item: item[:2])
    k = next((i for i, item in enumerate(queue) if item[0] >= first / config.FPS - 1e-9), len(queue))

    total = int(np.ceil(scene.VIDEO_END * config.FPS)) + 3
    shapes = {"place": (np.float32, 3), "state": (np.float16, 9)}
    out = {}
    for name, (kind, width) in shapes.items():
        path = config.WORK_DIR / f"{name}.npy"
        mode = "r+" if path.exists() and first > 0 else "w+"
        out[name] = np.lib.format.open_memmap(path, mode=mode, dtype=kind, shape=(total, N, width))
    last = min(total, int(args.end * config.FPS) + 2)
    for number in range(first, last):
        t0 = number / config.FPS
        out["place"][number] = tunnel.p
        out["state"][number] = np.column_stack([tunnel.q, tunnel.radius, tunnel.glow, tunnel.morph,
                                                tunnel.shape, tunnel.hue])
        for sub in range(SUBSTEPS):
            t = t0 + sub * dt
            while k < len(queue) and queue[k][0] < t + dt:
                _, _, action, data = queue[k]
                if action is None:
                    tunnel.start_section(data)
                else:
                    action(*data)
                k += 1
            tunnel.step(t, dt)
        for name, start in sections:
            if number + 1 == int(np.floor(start * config.FPS)):
                tunnel.save(CHECKPOINTS / f"{name}.pkl")
        if number % 600 == 599:
            print(f"{number + 1}/{last}: {(time.time() - clock):.0f} s", flush=True)
    for array in out.values():
        array.flush()
    print(f"frames {first}-{last}, {time.time() - clock:.0f} s")


if __name__ == "__main__":
    main()
