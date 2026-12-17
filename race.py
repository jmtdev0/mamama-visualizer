"""Taco drift in space: a nod to the cover of the track, a frame of an old racing game.

A taco with tomato wheels goes from the last place to the first in four bars, on a road
made of balls. It wins, and then a yellow glutton comes the other way and eats it, the road
and the camera: the next world waits in its throat. Positions are in render space before the
bend (see scene.py); a car at distance d ahead is at z = -d. Meshes point to +z.
"""

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import config
import scene
from scene import BAR_A, CHOMP, DRIFT, FINISH, GO, ROAD_HALF, ROAD_Y, SEEN, T, bar, smooth
from sculpt import PLASTIC, blend, capsule, carve, ellipsoid, turn

TACO_AHEAD, TACO_SCALE = 4.7, 1.30


# --- Sculpting -----------------------------------------------------------------------------
def blotches(p, f=3.0, seed=0.0):
    """Cheap smooth noise, 0-1."""
    x, y, z = (p[..., i] * f + seed * (i + 1) for i in range(3))
    n = np.sin(x * 1.7 + 1.9 * np.sin(y * 1.3 + z)) + np.sin(y * 2.3 + 1.7 * np.sin(z * 1.1 + x)) \
        + np.sin(z * 1.9 + 1.8 * np.sin(x * 1.5 + y))
    return np.clip(n / 5 + 0.5, 0, 1)


def mix(a, b, x):
    return np.asarray(a) + (np.asarray(b) - np.asarray(a)) * np.clip(x, 0, 1)[..., None]


def taco():
    rng = np.random.default_rng(8)
    side = np.array([(0.62, 1.04), (0.48, 0.68), (0.33, 0.34), (0.18, 0.11), (0.0, 0.03)])

    def outline(p, size=1.0):                         # half moon seen from the side
        y = np.maximum(p[..., 1] + 0.02, 0)
        return (np.sqrt((p[..., 2] / (1.38 * size)) ** 2 + (y / (1.10 * size)) ** 2) - 1) * 1.05

    def shell(p):
        x = np.abs(p[..., 0] + 0.025 * np.sin(5 * p[..., 2] + 3 * p[..., 1]))
        q = np.stack([x, p[..., 1]], axis=-1)
        d = np.min([capsule(q, a, b, 0.055, 0.055) for a, b in zip(side, side[1:])], axis=0)
        return carve(d, outline(p), 0.05)

    def tortilla(v):
        toast = np.clip((blotches(v, 4.5) - 0.56) * 5, 0, 1) * 0.75
        c = mix((0.88, 0.55, 0.10), (0.97, 0.72, 0.22), blotches(v, 2.0, 4.0))
        c = mix(c, (0.46, 0.17, 0.03), toast)
        return mix(c, (0.62, 0.28, 0.05), np.clip(outline(v) * 9 + 1, 0, 1) * 0.6)

    lumps = [((rng.uniform(-0.12, 0.12), rng.uniform(0.28, 0.60), z), rng.uniform(0.13, 0.20))
             for z in np.linspace(-0.98, 0.98, 24)]

    def meat(p):
        return np.maximum(np.min([np.linalg.norm(p - np.array(c), axis=-1) - r for c, r in lumps], axis=0),
                          outline(p, 0.86))

    def lettuce(p):
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        leaves = []
        for s in (-1, 1):
            sheet = s * 0.21 + 0.07 * np.sin(11 * z + s) + 0.05 * np.sin(23 * z + 5 * y) * y
            top = 1.00 * np.sqrt(np.maximum(0, 1 - (z / 1.26) ** 2)) + 0.09 * np.sin(14 * z + 2 * s) + 0.04 * np.sin(31 * z)
            leaves.append(np.maximum.reduce([(np.abs(x - sheet) - 0.024) * 0.6, (y - top) * 0.6, 0.45 - y, np.abs(z) - 1.22]))
        return np.minimum(*leaves)

    strips = []
    for _ in range(18):
        a = np.array((rng.uniform(-0.2, 0.2), rng.uniform(0.66, 0.86), rng.uniform(-0.85, 0.85)))
        strips.append((a, a + np.array((rng.uniform(-0.2, 0.2), rng.uniform(0.0, 0.16), rng.uniform(-0.28, 0.28)))))

    def cheese(p):
        return np.min([capsule(p, a, b, 0.030, 0.030) for a, b in strips], axis=0)

    cubes = [np.array((rng.uniform(-0.18, 0.18), rng.uniform(0.74, 0.92), z)) for z in np.linspace(-0.75, 0.75, 8)]

    def tomato_bits(p):
        return np.min([np.max(np.abs(p - c), axis=-1) - 0.065 for c in cubes], axis=0)

    def green(v):
        return mix((0.035, 0.25, 0.015), (0.38, 0.72, 0.09), (v[:, 1] - 0.5) * 1.6 + 0.25 * np.sin(23 * v[:, 2]))

    return [(shell, tortilla, 0.35, 0.0), (meat, (0.13, 0.040, 0.014), 0.5, 0.0), (lettuce, green, 0.5, 0.0),
            (cheese, (1.0, 0.46, 0.02), 0.6, 0.0), (tomato_bits, (0.80, 0.03, 0.015), 0.8, 0.0)]


def slice_wheel(skin, flesh, jelly, seed, chambers):
    """Round slice of a vegetable, with its axle along x."""
    radius = 0.46

    def body(p):
        rho = np.hypot(p[..., 1], p[..., 2])
        return carve(rho - radius, np.abs(p[..., 0]) - 0.085, 0.05)

    def drawing(v):
        rho, a = np.hypot(v[:, 1], v[:, 2]) / radius, np.arctan2(v[:, 2], v[:, 1]) / (2 * np.pi)
        wedge = (a * chambers) % 1 - 0.5
        arc = np.abs(wedge) / chambers * 2 * np.pi * rho
        inside = (rho > 0.30) & (rho < 0.80) & (arc < 0.36 * rho * 2 * np.pi / chambers)
        c = np.tile(flesh, (len(v), 1)).astype(float)
        c[rho < 0.16] = np.asarray(flesh) * 0.5 + 0.45
        c[inside] = jelly
        for at, turn_ in ((0.46, -0.16), (0.46, 0.16), (0.66, -0.22), (0.66, 0.0), (0.66, 0.22)):
            near = np.hypot((rho - at) * 1.0, (wedge - turn_) / chambers * 2 * np.pi * rho * 1.7) < 0.060
            c[near & inside] = seed
        c[rho > 0.90] = skin
        return c

    return [(body, drawing, 0.9, 0.0)]


def ring_wheel(color, tube=0.16, sprinkles=False):
    """Olive or doughnut, with its axle along x."""
    rng = np.random.default_rng(3)
    a, b = rng.uniform(0, 2 * np.pi, (2, 90))
    dots = np.stack([tube * np.sin(b), (0.28 + tube * np.cos(b)) * np.cos(a), (0.28 + tube * np.cos(b)) * np.sin(a)], axis=1)
    paints = np.array([(0.95, 0.95, 0.95), (0.05, 0.45, 0.95), (1.0, 0.75, 0.0), (0.1, 0.75, 0.2)])

    def body(p):
        return np.hypot(np.hypot(p[..., 1], p[..., 2]) - 0.28, p[..., 0]) - tube

    def drawing(v):
        if not sprinkles:
            return np.tile(color, (len(v), 1)).astype(float)
        wave = 0.05 + 0.025 * np.sin(8 * np.arctan2(v[:, 2], v[:, 1]))
        c = np.where((np.abs(v[:, 0]) > wave)[:, None], color, (0.74, 0.40, 0.13))
        d = np.linalg.norm(v[:, None] - dots[None], axis=2)
        close = d.min(1) < 0.026
        c[close] = paints[d.argmin(1)[close] % 4]
        return c

    return [(body, drawing, 0.9, 0.0)]


def hot_dog():
    def bun(p):
        d = np.minimum(*(capsule(p, (s * 0.32, 0.50, -1.0), (s * 0.32, 0.50, 1.0), 0.31, 0.31) for s in (-1, 1)))
        return blend(d, capsule(p, (0, 0.36, -0.98), (0, 0.36, 0.98), 0.27, 0.27), 0.14)

    def crust(v):
        c = mix((0.70, 0.33, 0.08), (0.90, 0.55, 0.20), v[:, 1] * 1.2 - 0.1)
        return mix(c, (0.95, 0.80, 0.52), ((np.abs(v[:, 0]) < 0.17) & (v[:, 1] > 0.5)).astype(float))

    def sausage(p):
        return capsule(p, (0, 0.76, -1.34), (0, 0.76, 1.34), 0.225, 0.225)

    def mustard(p):
        path = 0.12 * np.sin(9 * p[..., 2])
        return np.maximum(np.hypot((p[..., 0] - path) * 0.68, p[..., 1] - 0.985) - 0.048, np.abs(p[..., 2]) - 1.12)

    return [(bun, crust, 0.5, 0.0), (sausage, (0.52, 0.055, 0.016), 0.95, 0.0), (mustard, (1.0, 0.66, 0.01), 0.9, 0.0)]


def pizza_slice():
    def half(z, size=1.0):
        return size * 0.95 * (1.36 - z) / 2.35

    def wedge(p, y, thick, size, back):
        x, z = np.abs(p[..., 0]), p[..., 2]
        return np.maximum.reduce([np.abs(p[..., 1] - y) - thick, (x - half(z, size)) * 0.93, -z - back])

    def dough(p):
        return wedge(p, 0.50, 0.055, 1.0, 0.98) - 0.02

    def cheese(p):
        drip = 0.10 * np.maximum(0, np.sin(7 * p[..., 2] + 1)) * (np.abs(p[..., 0]) > half(p[..., 2], 0.82))
        return wedge(p + np.stack([0 * drip, drip, 0 * drip], axis=-1), 0.585, 0.035, 0.97, 0.90) - 0.015

    def crust(p):
        return capsule(p, (-0.96, 0.58, -1.02), (0.96, 0.58, -1.02), 0.19, 0.19)

    meats = [(-0.42, -0.62), (0.40, -0.55), (0.0, -0.18), (-0.22, 0.30), (0.12, 0.72)]

    def pepperoni(p):
        return np.min([np.maximum(np.hypot(p[..., 0] - x, p[..., 2] - z) - 0.185, np.abs(p[..., 1] - 0.645) - 0.025) - 0.01
                       for x, z in meats], axis=0)

    def melted(v):
        return mix((1.0, 0.56, 0.06), (1.0, 0.78, 0.30), blotches(v, 5.0))

    return [(dough, (0.80, 0.48, 0.16), 0.3, 0.0), (cheese, melted, 0.85, 0.0), (crust, (0.68, 0.31, 0.07), 0.5, 0.0),
            (pepperoni, (0.56, 0.035, 0.012), 0.85, 0.0)]


def burger():
    rng = np.random.default_rng(12)

    def bottom(p):
        return ellipsoid(p, (0, 0.36, 0), (0.88, 0.17, 0.88))

    def patty(p):
        return carve(np.hypot(p[..., 0], p[..., 2]) - 0.90, np.abs(p[..., 1] - 0.56) - 0.10, 0.07)

    def cheese(p):
        corner = np.abs(p[..., 0]) + np.abs(p[..., 2])
        y = p[..., 1] - 0.69 + 0.45 * np.maximum(0, corner - 0.86)
        return np.maximum(np.abs(y) - 0.025, corner - 1.30) * 0.75

    def lettuce(p):
        rho, a = np.hypot(p[..., 0], p[..., 2]), np.arctan2(p[..., 2], p[..., 0])
        y = p[..., 1] - 0.77 - 0.055 * np.sin(13 * a) * np.clip(rho * 1.6 - 0.6, 0, 1)
        return np.maximum(np.abs(y) - 0.028, rho - 0.99 - 0.04 * np.sin(9 * a)) * 0.7

    def top(p):
        return np.maximum(ellipsoid(p, (0, 0.80, 0), (0.92, 0.54, 0.92)), 0.82 - p[..., 1]) - 0.01

    a, r = rng.uniform(0, 2 * np.pi, 34), 0.72 * np.sqrt(rng.uniform(0, 1, 34))
    grains = np.stack([r * np.cos(a), 0.80 + 0.555 * np.sqrt(1 - (r / 0.92) ** 2), r * np.sin(a)], axis=1)

    def sesame(p):
        return np.min([ellipsoid(p, g, (0.035, 0.022, 0.05)) for g in grains], axis=0)

    bun = (0.72, 0.31, 0.06)
    return [(bottom, bun, 0.5, 0.0), (patty, (0.11, 0.035, 0.012), 0.35, 0.0), (cheese, (1.0, 0.50, 0.02), 0.85, 0.0),
            (lettuce, (0.16, 0.50, 0.04), 0.5, 0.0), (top, bun, 0.8, 0.0), (sesame, (0.95, 0.84, 0.60), 0.5, 0.0)]


def jaw(upper):
    """Half of the yellow glutton: its flat side is the mouth, and it bites towards +z."""
    side = 1.0 if upper else -1.0

    def hollow(p):
        return ellipsoid(p, (0, 0, 0.04), (0.87, 0.40, 0.87))

    def solid(p):
        half = carve(np.linalg.norm(p, axis=-1) - 1.0, 0.012 - side * p[..., 1], 0.07)
        return carve(half, -hollow(p), 0.05)

    def skin(v):
        return mix((0.30, 0.008, 0.02), (1.0, 0.62, 0.0), smooth((hollow(v) - 0.015) / 0.045))

    def eyes(p):
        return np.minimum(*(ellipsoid(p, (s * 0.35, 0.44, 0.82), (0.135, 0.20, 0.10)) for s in (-1, 1)))

    def glint(p):
        return np.minimum(*(np.linalg.norm(p - (s * 0.35 + 0.05, 0.53, 0.905), axis=-1) - 0.050 for s in (-1, 1)))

    def tongue(p):
        return ellipsoid(p, (0, -0.15, 0.40), (0.42, 0.13, 0.46), -0.12)

    parts = [(solid, skin, PLASTIC, 0.0)]
    if upper:
        return parts + [(eyes, (0.004, 0.004, 0.006), 1.0, 0.0), (glint, (3, 3, 3), 1.0, 0.0)]
    return parts + [(tongue, (0.90, 0.10, 0.20), 0.8, 0.0)]


def chevron():
    """Neon arrow on the yz plane that points to +z."""
    def arrow(p):
        q = np.stack([p[..., 1], p[..., 2]], axis=-1)
        bars_ = np.minimum(capsule(q, (0.56, -0.34), (0.0, 0.30), 0.15, 0.15), capsule(q, (-0.56, -0.34), (0.0, 0.30), 0.15, 0.15))
        return np.maximum(bars_, np.abs(p[..., 0]) - 0.04)

    return [(arrow, (0.02, 0.30, 1.0), PLASTIC, 0.0)]


def sculptures():
    """Parts, box and step of every mesh of the race, for guests.build."""
    wheel = (-0.17, -0.5, -0.5), (0.17, 0.5, 0.5)
    tomato = slice_wheel((0.66, 0.012, 0.008), (0.93, 0.17, 0.07), (0.72, 0.20, 0.035), (0.96, 0.78, 0.36), 6)
    pickle = slice_wheel((0.035, 0.15, 0.012), (0.50, 0.66, 0.16), (0.33, 0.50, 0.08), (0.88, 0.88, 0.55), 5)
    return {
        "taco": (taco(), (-0.80, -0.12, -1.5), (0.80, 1.25, 1.5), 0.018),
        "tomato": (tomato, *wheel, 0.011), "pickle": (pickle, *wheel, 0.016),
        "olive": (ring_wheel((0.018, 0.014, 0.022)), *wheel, 0.020),
        "donut": (ring_wheel((0.95, 0.20, 0.45), 0.17, True), (-0.22, -0.5, -0.5), (0.22, 0.5, 0.5), 0.014),
        "hotdog": (hot_dog(), (-0.75, 0.0, -1.65), (0.75, 1.15, 1.65), 0.030),
        "slice": (pizza_slice(), (-1.25, 0.2, -1.30), (1.25, 0.95, 1.45), 0.026),
        "burger": (burger(), (-1.15, 0.1, -1.15), (1.15, 1.45, 1.15), 0.030),
        "chevron": (chevron(), (-0.12, -0.8, -0.6), (0.12, 0.8, 0.6), 0.024),
        "jaw_up": (jaw(True), (-1.1, -0.2, -1.1), (1.1, 1.15, 1.1), 0.013),
        "jaw_low": (jaw(False), (-1.1, -1.1, -1.1), (1.1, 0.25, 1.1), 0.013),
    }


# --- The race ------------------------------------------------------------------------------
# When the taco passes whom: time, models. Twelve cars in all
PASSES = [(bar(72.5), ("hotdog", "slice")), (bar(73), ("burger", "duck")), (bar(73.5), ("slice", "hotdog")),
          (bar(74), ("burger",)), (bar(75), ("duck", "hotdog")), (bar(75.5), ("slice",)), (bar(75.85), ("burger",))]
GRID = (9.0, 12.6, 16.2, 19.8, 22.6, 25.8, 28.6)           # distance of each row at the start
WHEELS = {"hotdog": "pickle", "slice": "olive", "burger": "pickle", "duck": "donut", "taco": "tomato"}
YELLOW = (1.0, 0.62, 0.0)
NITRO = bar(75)


def body(state):
    """Rotation of a car whose nose points away from the camera when its yaw is zero."""
    return turn(1, np.pi - state["yaw"]) @ turn(0, -state["pitch"]) @ turn(2, state["roll"])


def car(model, state, scale, spin):
    """Meshes of a car, its body and its four wheels: (mesh, position, rotation, scale, colour)."""
    r = body(state)
    out = []
    if model == "duck":
        out.append(("duck_mid", state["p"] + r @ np.array((0, 0.80, 0.05)) * scale, r, 0.92 * scale, YELLOW))
    else:
        out.append((model, state["p"] + r @ np.array((0, 0.12, 0)) * scale, r, scale, (1, 1, 1)))
    axle, width = (0.80, 0.66) if model == "taco" else (0.66, 0.78)
    for front in (1, -1):
        for side in (1, -1):
            wheel = turn(1, -state["steer"] if front > 0 else 0.0) @ turn(0, spin)
            out.append((WHEELS[model], state["p"] + r @ np.array((side * width, 0.20, front * axle)) * scale,
                        r @ wheel, scale, (1, 1, 1)))
    return out


# --- The glutton -----------------------------------------------------------------------------
GLUTTON_SCALE, THROAT = 5.3, (0.66, -0.12)                # size of the whole; radius and place of what is in its throat
GLUTTON_D = scene.flowing((SEEN, 31), (bar(76.75), 23.5), (bar(77), 18.5), (bar(77.25), 14.0), (CHOMP - 0.05, 9.4),
                          (bar(77.66), 9.3), (bar(77.75), 9.0), (T["pixel"] - 0.13, 6.2), (T["pixel"], 3.05))


def glutton(t):
    """Distance ahead of the glutton, its height and how open its mouth is (radians), or None."""
    if not SEEN <= t < T["pixel"]:
        return None
    beat = BAR_A / 4
    opening = 12 + 36 * abs(np.sin(np.pi * (t - CHOMP) / beat))                  # it bites on every beat
    opening += (60 - opening) * smooth((t - CHOMP + 0.30) / 0.14)
    opening *= 1 - smooth((t - CHOMP + 0.075) / 0.075)
    if t > CHOMP:                                                                # two more bites, and then you
        opening = 13 * abs(np.sin(np.pi * np.clip((t - CHOMP) / 0.09, 0, 2))) + 66 * smooth((t - bar(77.68)) / 0.26)
    d = float(GLUTTON_D(t))
    return d, -1.0 + 0.16 * np.sin(2 * np.pi * (t - CHOMP) / beat) * (t < CHOMP), np.radians(opening)


def throat(t):
    """Centre, in render space before the bend, and radius of the ball with the next world."""
    d, y, _ = glutton(t)
    return np.array((0.0, y, -d + THROAT[1] * GLUTTON_SCALE)), THROAT[0] * GLUTTON_SCALE


class Race:
    """State of the race at any time. Needs the camera to know how far it has travelled."""

    def __init__(self, camera, events):
        self.camera = camera
        self.kicks = scene.Pulses(events["kick"])
        self.start_z, self.finish_z = camera(GO, None)["ez"], camera(FINISH, None)["ez"] - TACO_AHEAD
        self.rivals = []
        rng = np.random.default_rng(21)
        for (when, models), far in zip(PASSES, GRID):
            x = self.lane(when)
            sides = (-1, 1) if len(models) == 2 else (-np.sign(x) or 1,)
            for s, model in zip(sides, models):
                place = float(np.clip(x + s * 2.25, -2.9, 2.9))
                self.rivals.append({"model": model, "when": when, "far": far + (0.9 if s > 0 else 0), "x": place,
                                    "start_x": s * 1.35 if len(models) == 2 else 1.35 * s, "seed": rng.uniform(0, 6)})

    def travelled(self, a, b):
        """Units of track that the camera covers between two times."""
        return self.camera(a, None)["ez"] - self.camera(b, None)["ez"]

    @staticmethod
    def lane(t):
        """Side of the road where the taco is: it slides to the outside of each curve."""
        calm = 1 - float(smooth((t - FINISH) / 0.8))
        return float(-1.0 * DRIFT(t) + 0.18 * np.sin(5.1 * t) * calm) if t > GO else 0.0

    def hero(self, t):
        """Position, yaw, lean and steering of the taco."""
        drift = float(DRIFT(t))
        fall = max(0.0, bar(71.25) - t)
        y = ROAD_Y + 0.25 + 60 * fall ** 2
        if t < GO:                                            # lands on the grid and revs up
            y += 0.55 * abs(np.sin(np.pi * np.clip((t - bar(71.25)) / (BAR_A / 4), 0, 1)))
            y += 0.018 * np.sin(t * 150) * (t > bar(71.5))
        else:
            y += 0.22 * float(self.kicks.decay(t, 0.07))
        yaw = np.radians(43) * drift + 0.06 * np.sin(9 * t) * (t > GO)
        launch = float(smooth((t - GO) / 0.12) * (1 - smooth((t - GO - 0.25) / 0.5)))
        boost = float(smooth((t - NITRO) / 0.15) * (1 - smooth((t - NITRO - 0.7) / 0.6)))
        ahead, pitch, x = TACO_AHEAD + 0.9 * boost, 0.20 * launch + 0.12 * boost, self.lane(t)
        if t > FINISH:                                        # a lap of honour on the spot, until it sees what comes
            ahead += 1.7 * smooth((t - FINISH) / 0.9)
            panic = float(smooth((t - bar(77.02)) / 0.20))
            yaw = 2 * np.pi * float(smooth((t - FINISH - 0.06) / (bar(76.8) - FINISH))) + np.pi * panic
            x += panic * 0.07 * np.sin(95 * t)
            y += 0.10 * panic * abs(np.sin(47 * t))
            ahead -= 0.9 * smooth((t - bar(77.2)) / 0.33)     # it runs towards us, but not enough
        return {"p": np.array((x, y, -ahead)), "yaw": yaw, "roll": 0.17 * drift,
                "pitch": pitch, "steer": -0.75 * (yaw if t < FINISH else 0.4), "d": ahead}

    def meshes(self, t):
        """Cars and arrows: (mesh, position, rotation, scale, colour, glow)."""
        if not T["race"] <= t < T["pixel"]:
            return []
        run = self.travelled(T["race"], t) if t < GO else self.travelled(GO, t)
        if t > FINISH:
            run += 9 * (t - FINISH)
        out = [(*m, 0.0) for m in car("taco", self.hero(t), TACO_SCALE, run / 0.5)] if t < CHOMP - 0.02 else []
        beast = glutton(t)
        if beast:
            d, y, opening = beast
            p, flat = np.array((0.0, y, -d)), turn(0, 0.06)
            out += [("jaw_up", p, flat @ turn(0, -opening), GLUTTON_SCALE, (1, 1, 1), 0.0),
                    ("jaw_low", p, flat @ turn(0, opening), GLUTTON_SCALE, (1, 1, 1), 0.0)]
        if t > CHOMP:                                         # two of the wheels get away
            age = t - CHOMP
            for side, speed in ((1, 4.2), (-1, 6.0)):
                low = ROAD_Y + 0.46 * TACO_SCALE
                y = low + abs(2.1 * np.cos(5.5 * age)) * np.exp(-2.2 * age)
                out.append(("tomato", np.array((side * (0.9 + 3.1 * age), y, -5.0 + speed * age)),
                            turn(1, 0.35 * side + np.pi) @ turn(0, 11 * age), TACO_SCALE, (1, 1, 1), 0.0))
        for rival in self.rivals:
            before = rival["when"] - GO
            speed = (rival["far"] - TACO_AHEAD) / before
            d = TACO_AHEAD + (rival["when"] - t) * speed if t > GO else rival["far"] + self.travelled(t, GO)
            if not -4 < d < 31:
                continue
            go = float(smooth((t - GO) / min(1.2, before)))
            x = rival["start_x"] + (rival["x"] - rival["start_x"]) * go
            beaten = float(smooth((TACO_AHEAD - 0.2 - d) / 3.2)) if t > GO else 0.0      # spins out of the way
            x += 1.9 * beaten * (1 if x > self.lane(rival["when"]) else -1)
            state = {"p": np.array((x, ROAD_Y + 0.22 + 0.03 * np.sin(31 * t + rival["seed"]), -d)),
                     "yaw": 0.22 * float(DRIFT(t)) + 0.10 * np.sin(4 * t + rival["seed"]) * go + 5.5 * beaten * np.sign(x),
                     "roll": 0.06 * float(DRIFT(t)),
                     "pitch": 0.0, "steer": 0.0}
            out += [(*m, 0.0) for m in car(rival["model"], state, 0.98, (run * 0.9 + rival["seed"]) / 0.45)]
        for k in range(-1, 18):                               # arrows on the outer side of the curve
            step = 1.9
            z = np.floor(self.camera(t, None)["ez"] / step) * step - k * step
            d = self.camera(t, None)["ez"] - z
            side = -float(DRIFT(min(t + max(d, 0) / 17, FINISH)))
            size = float(smooth((abs(side) - 0.35) / 0.4))
            if size > 0.02 and -1 < d < 30:
                light = 0.55 + 1.5 * max(0.0, np.sin(d * 0.75 + t * 15)) ** 3
                out.append(("chevron", np.array((np.sign(side) * 4.75, ROAD_Y + 1.95, -d)), turn(1, np.pi), 1.05 * size,
                            (1, 1, 1), light))
        return out

    def road(self, t, cam):
        """Balls of the road, its neon edges and the finishing gate: positions, radius, colour, glow."""
        rows, cols = 100, 17
        step = scene.LENGTH / rows
        first = np.ceil((cam["ez"] - 31) / step)
        z = (first + np.arange(int(37 / step))) * step        # tunnel position, not wrapped
        u = np.linspace(-ROAD_HALF, ROAD_HALF, cols)
        zz, xx = (a.ravel() for a in np.meshgrid(z, u, indexing="ij"))
        col = np.tile(np.arange(cols), len(z))
        grain = np.abs(np.sin(zz * 91.7 + xx * 47.3) * 43758.5) % 1
        color = np.array((0.055, 0.058, 0.070)) * (0.7 + 0.8 * grain[:, None])
        dash = (np.abs(xx) < 0.25) & (zz % 5 < 2.6)
        color[dash] = (1.0, 0.55, 0.01)
        curb = (col < 2) | (col > cols - 3)
        color[curb] = np.where((zz[curb] % 4 < 2)[:, None], (0.80, 0.015, 0.02), (0.90, 0.90, 0.90))
        for line in (self.start_z - TACO_AHEAD - 2.0, self.finish_z):
            near = np.abs(zz - line) < 0.85
            check = (col + np.round(zz / step)).astype(int) % 2 == 0
            color[near] = np.where(check[near][:, None], 0.92, 0.012)
        d = cam["ez"] - zz
        rise = 1 - smooth((t - T["race"] - 0.012 * np.maximum(d, 0)) / 0.40)
        p = np.stack([xx, ROAD_Y - 0.25 - 5 * rise + 0.012 * xx ** 2, -d], axis=1)
        size = np.full(len(p), 0.265)
        glow = np.where(dash, 0.25, 0.0)

        rail = np.repeat(z[::2], 2)
        side = np.tile((-1.0, 1.0), len(z[::2]))
        d2 = cam["ez"] - rail
        rise2 = 1 - smooth((t - T["race"] - 0.15 - 0.012 * np.maximum(d2, 0)) / 0.40)
        p2 = np.stack([side * (ROAD_HALF + 0.42), ROAD_Y + 0.05 - 6 * rise2, -d2], axis=1)
        parts = [(p, size, color, glow), (p2, np.full(len(p2), 0.17), np.tile((0.02, 0.30, 1.0), (len(p2), 1)),
                                          np.full(len(p2), 1.5))]
        a, row = (v.ravel() for v in np.meshgrid(np.radians(np.arange(-32, 213, 5.2)), range(4), indexing="ij"))
        d3 = cam["ez"] - self.finish_z + row * 0.62
        if -2 < d3.min() < 30:
            check = (np.round(np.degrees(a) / 5.2).astype(int) + row) % 2 == 0
            p3 = np.stack([5.3 * np.cos(a), 5.3 * np.sin(a), -d3], axis=1)
            parts.append((p3, np.full(len(p3), 0.34), np.repeat(np.where(check, 0.92, 0.012)[:, None], 3, axis=1),
                          np.where(check, 0.25, 0.0)))
        return [np.concatenate(v) for v in zip(*parts)]

    def particles(self, t):
        """Smoke, sparks, flames and flying filling: position, radius, colour, glow, smoke density, cube."""
        out = []
        if GO <= t < T["pixel"]:
            for k in range(int(max(GO, t - 0.62) * 54), int(t * 54) + 1):
                born = k / 54
                if born < GO or born > min(t, CHOMP - 0.05):
                    continue
                state, age, x = self.hero(born), t - born, min(1.0, (t - born) / 0.62)
                slide = abs(float(DRIFT(born))) if born > GO + 0.5 else 1.0
                if born > FINISH:
                    slide = max(slide, float(smooth((born - FINISH) / 0.15) * (1 - smooth((born - bar(76.7)) / 0.3))),
                                0.8 * float(smooth((born - bar(77.05)) / 0.15)))
                r, gone = body(state), self.travelled(born, t)
                for side in (-1, 1):
                    h = (np.sin(k * 12.9898 + side * 78.233) * 43758.5) % 1
                    p = state["p"] + r @ np.array((side * 0.72, 0.06, -0.95)) * TACO_SCALE
                    p = p + np.array(((h - 0.5) * 0.7 * x - 0.8 * np.sign(state["yaw"]) * x, 0.10 + 0.9 * x * h, gone))
                    if slide > 0.25:
                        tint = (0.92, 0.94, 1.0) if h < 0.7 else (1.0, 0.78, 0.86)
                        out.append((p, (0.15 + 0.62 * x) * slide, tint, 0.10, 0.98 * (1 - x) ** 1.2, 0))
                    if slide > 0.6 and age < 0.30:            # sparks that get hotter with the drift
                        for j in range(2):
                            g = (np.sin(k * 3.17 + j * 17.1 + side * 5.3) * 23421.6) % 1
                            q = state["p"] + r @ np.array((side * 0.72, 0.05, -0.95)) * TACO_SCALE
                            q = q + np.array(((g - 0.5) * 5 * age, 3.2 * h * age - 7 * age ** 2 + 0.05, gone * (0.55 + 0.4 * g)))
                            paint = (0.1, 0.5, 1.0) if (born - GO) % (BAR_A) < BAR_A * 0.55 else (1.0, 0.42, 0.02)
                            out.append((q, 0.065 * (1 - age / 0.34), paint, 2.4, 1.0, 0))
            state = self.hero(t)
            r = body(state)
            fire = float(smooth((t - NITRO) / 0.06) * (1 - smooth((t - FINISH - 0.05) / 0.25)))
            if fire > 0:                                      # nitro: very hot sauce
                for k in range(30):
                    u, h = k / 30, (np.sin(k * 7.7 + np.floor(t * 60) * 3.1) * 9871.3) % 1
                    p = state["p"] + r @ (np.array(((h - 0.5) * 0.34 * (0.4 + u), 0.50 + (h - 0.5) * 0.2, -1.42 - 1.9 * u * fire)) * TACO_SCALE)
                    paint = (1.0, 0.85, 0.45) if u < 0.22 else (1.0, 0.40, 0.03) if u < 0.62 else (0.95, 0.07, 0.01)
                    out.append((p, (0.31 * (1 - u) + 0.05) * fire, paint, 1.9, 1.0, 0))
            recent = self.kicks.t[(self.kicks.t > t - 0.95) & (self.kicks.t <= t) & (self.kicks.t > GO) & (self.kicks.t < CHOMP - 0.1)]
            for hit in recent:                                # every kick shakes some filling off
                age, origin = t - hit, self.hero(hit)
                for j in range(5):
                    h1, h2, h3 = ((np.sin(hit * 91.7 + j * (12.3 + i)) * 43758.5) % 1 for i in range(3))
                    p = origin["p"] + np.array(((h1 - 0.5) * 3.4 * age + (h1 - 0.5) * 0.5, 1.15 + (2.6 + 3.2 * h2) * age - 8 * age ** 2,
                                                (h3 - 0.5) * 1.6 + 4.5 * age))
                    if p[1] > ROAD_Y:
                        paint = ((1.0, 0.46, 0.02), (0.80, 0.03, 0.015), (0.20, 0.60, 0.05))[j % 3]
                        out.append((p, 0.085 if j % 3 else 0.075, paint, 0.15, 1.0, 1))
            if FINISH < t:
                out += self.confetti(t)
            if CHOMP < t:
                out += self.crumbs(t)
        return out

    def confetti(self, t):
        """Two rows of cannons fire at the finish. The paper hangs in the air while the camera flies through it."""
        out, age = [], t - FINISH - 0.02
        gone = self.travelled(FINISH, t)
        paints = ((1.0, 0.05, 0.10), (1.0, 0.72, 0.0), (0.05, 0.75, 0.20), (0.05, 0.35, 1.0), (1.0, 0.15, 0.65), (0.95, 0.95, 0.95))
        for k in range(240):
            h1, h2, h3, h4 = ((np.sin((k + 1) * a) * 43758.5453) % 1 for a in (12.9898, 78.233, 37.719, 4.581))
            side = 1 if k % 2 else -1
            x = side * (4.6 - (2.0 + 5.2 * h1) * (1 - np.exp(-2.0 * age)))
            y = ROAD_Y + 0.3 + (7.5 + 6.0 * h2) * (1 - np.exp(-1.5 * age)) / 1.5 - 2.3 * max(0.0, age - 0.3) ** 1.4
            x, z = x + 0.25 * np.sin(6 * age + 9 * h3), -(TACO_AHEAD + 1.5 + 25 * h3) + gone
            if age > 0 and y > ROAD_Y and -24 < z < -0.6:
                flip = 0.45 + 0.55 * abs(np.sin(9 * age + 20 * h4))
                out.append((np.array((x, y, z)), 0.115 * flip, paints[k % 6], 0.22, 1.0, 1))
        return out

    def crumbs(self, t):
        """What falls from the glutton's mouth at each bite."""
        out = []
        paints = ((0.93, 0.62, 0.16), (1.0, 0.46, 0.02), (0.80, 0.03, 0.015), (0.20, 0.60, 0.05), (0.13, 0.04, 0.014))
        for when, how_many in ((CHOMP, 70), (CHOMP + 0.10, 26), (CHOMP + 0.18, 26)):
            age = t - when
            if not 0 < age < 1.2:
                continue
            for k in range(how_many):
                h1, h2, h3, h4 = ((np.sin((k + 3) * a + when) * 43758.5453) % 1 for a in (12.9898, 78.233, 37.719, 4.581))
                x = (h1 - 0.5) * 6.5 + (h1 - 0.5) * 7 * age
                y = -1.1 + (1.0 + 5.5 * h2) * age - 8.5 * age ** 2
                p = np.array((x, max(y, ROAD_Y + 0.05), -4.1 + (1.5 + 5.0 * h3) * age))
                if p[2] < -0.5:
                    out.append((p, 0.06 + 0.11 * h4, paints[k % 5], 0.12, 1.0, 1))
        return out

    def lamps(self, t):
        """The four balls of the starting light: position and colour, or nothing once they are behind."""
        if not T["race"] <= t < GO + 1.0:
            return []
        gone = self.travelled(GO, t) if t > GO else 0.0
        drop = 7 * (1 - smooth((t - T["race"] - 0.05) / 0.30))
        out = []
        for k in range(4):
            on = t >= bar(71 + k / 4) - 0.005
            paint, glow = ((0.02, 1.0, 0.15), 1.7) if t >= GO else ((1.0, 0.02, 0.01), 1.6) if on else ((0.10, 0.012, 0.012), 0.0)
            if 8.6 - gone > -1:
                out.append((np.array((-2.55 + 1.7 * k, 1.55 + drop, -8.6 + gone)), 0.70, paint, glow))
        return out

    def colliders(self, t):
        """Room for the taco, and the box that keeps the road clear: (spheres, road)."""
        if not T["race"] - 0.05 <= t < T["pixel"]:
            return [], np.zeros(4)
        p = self.hero(t)["p"]
        rise = float(smooth((t - T["race"]) / 0.45))
        room = [(*p, 1.7), (p[0] * 0.5, -2.2, -2.8, 1.5)]
        beast = glutton(t)
        if beast:
            room.append((0.0, beast[1], -beast[0], GLUTTON_SCALE * 1.02))
        return room, np.array((1.0, ROAD_Y - 5 * (1 - rise), ROAD_HALF + 0.9, 3.4))


# --- The display ---------------------------------------------------------------------------
HUD_SIZE = (960, 540)
PLACES = [(GO, 12)]
for _when, _models in PASSES:
    PLACES.append((_when, PLACES[-1][1] - len(_models)))
KPH = scene.Curve((GO, 0), (GO + 0.35, 118), (GO + 0.9, 241), (bar(73), 305), (bar(74), 338), (bar(74.3), 347),
                  (bar(74.95), 347), (NITRO, 347), (bar(75.35), 468), (FINISH, 512), (bar(76.5), 190), (bar(77), 0))


class Display:
    """Scoreboard of an old racing game, laid out like the cover."""

    def __init__(self):
        self.fonts = {s: ImageFont.truetype(config.FONT, s) for s in (30, 46, 84, 96, 110, 130, 150)}
        rng = np.random.default_rng(6)
        a = np.linspace(0, 2 * np.pi, 120, endpoint=False)
        r = 1 + 0.30 * np.sin(2 * a + 0.6) + 0.24 * np.sin(3 * a + 1.9) + 0.12 * np.sin(5 * a + rng.uniform(0, 6))
        self.map = np.stack([845 + 62 * r * np.cos(a), 78 + 42 * r * np.sin(a)], axis=1)

    def words(self, layer, place, text, size, top=(255, 255, 255), low=(176, 182, 196), anchor="ls", lean=0.20):
        """Slanted text with a gradient and a thick dark edge."""
        font = self.fonts[size]
        edge = max(3, size // 14)
        left, up, right, down = font.getbbox(text, anchor="ls", stroke_width=edge)
        w, h = int(right - left + 2 * size * lean + 12), int(down - up + 12)
        ox, oy = 6 - left + size * lean * 0.6, 6 - up
        mask, border = Image.new("L", (w, h)), Image.new("L", (w, h))
        ImageDraw.Draw(mask).text((ox, oy), text, font=font, fill=255, anchor="ls")
        ImageDraw.Draw(border).text((ox, oy), text, font=font, fill=255, anchor="ls", stroke_width=edge, stroke_fill=255)
        border = border.point(lambda v: 255 * (v > 110))
        slant = (1, lean, -lean * oy, 0, 1, 0)
        mask = mask.transform((w, h), Image.AFFINE, slant, Image.BILINEAR)
        border = border.transform((w, h), Image.AFFINE, slant, Image.NEAREST)
        ramp = np.linspace(0, 1, h)[:, None, None] * np.ones((1, w, 1))
        fill = Image.fromarray((np.array(top) * (1 - ramp) + np.array(low) * ramp).astype(np.uint8), "RGB")
        x, y = place
        wide = font.getlength(text)
        x = x - {"l": 0, "m": wide / 2, "r": wide}[anchor[0]] - ox
        at = (int(x), int(y - oy))
        image, ink = layer
        for dx, dy in ((2, 3), (0, 0)):
            image.paste((14, 15, 22), (at[0] + dx, at[1] + dy), border)
            ink.paste(255, (at[0] + dx, at[1] + dy), border)
        image.paste(fill, at, mask)

    def draw(self, t, race):
        """Picture of the display at a time, as RGBA rows from the bottom up."""
        if t >= CHOMP:                                        # the player has run out of tacos
            layer = Image.new("RGB", HUD_SIZE, (14, 15, 22)), Image.new("L", HUD_SIZE, 0)
            self.words(layer, (480, 462), "GAME OVER", 110, (255, 236, 120), (236, 30, 30), anchor="ms")
            return np.dstack([np.asarray(layer[0]), np.asarray(layer[1])])[::-1].astype(np.uint8)
        image = Image.new("RGB", HUD_SIZE, (0, 0, 0))
        seen = Image.new("L", HUD_SIZE, 0)
        draw = ImageDraw.Draw(image)
        kmh = float(KPH(t)) if t > GO else 0.0
        boost = NITRO <= t < FINISH + 0.3
        shake = np.random.default_rng(int(t * 30)).integers(-3, 4, 2) if boost else np.zeros(2, int)

        # Map of the track with every car on it
        line = [tuple(p) for p in self.map] + [tuple(self.map[0])]
        draw.line(line, fill=(14, 15, 22), width=15, joint="curve")
        draw.line(line, fill=(238, 240, 248), width=8, joint="curve")
        lap = min(1.0, max(0.0, t - GO) / (FINISH - GO))
        for k, rival in enumerate(race.rivals):
            at = self.map[int((0.10 + 0.012 * k + 0.80 * lap) * 120) % 120]
            draw.ellipse((at[0] - 4, at[1] - 4, at[0] + 4, at[1] + 4), fill=(60, 120, 255))
        at = self.map[int((0.02 + 0.98 * lap) * 120) % 120]
        draw.ellipse((at[0] - 8, at[1] - 8, at[0] + 8, at[1] + 8), fill=(255, 40, 30), outline=(14, 15, 22), width=2)

        # Rev counter: a quarter of a ring from red to yellow
        cx, cy, outer, inner = 912, 500, 256, 214
        revs = np.clip(0.18 + 0.80 * kmh / 512 + 0.05 * np.sin(t * 23), 0, 1) if t > GO else 0.35 + 0.30 * abs(np.sin(t * 9))
        draw.pieslice((cx - outer - 6, cy - outer - 6, cx + outer + 6, cy + outer + 6), 180, 272, fill=(14, 15, 22))
        for k in range(46):
            x = k / 45
            paint = (int(205 + 50 * x), int(20 + 205 * x ** 1.2), int(16 + 10 * x)) if x <= revs else (52, 22, 24)
            draw.pieslice((cx - outer, cy - outer, cx + outer, cy + outer), 180 + 90 * x, 182.6 + 90 * x, fill=paint)
        draw.pieslice((cx - inner, cy - inner, cx + inner, cy + inner), 178, 274, fill=(0, 0, 0))
        a = np.radians(180 + 90 * revs)
        tip, back = np.array((np.cos(a), np.sin(a))), np.array((-np.sin(a), np.cos(a)))
        c = np.array((cx, cy))
        needle = [tuple(c + tip * (inner - 2)), tuple(c + tip * (outer + 20) + back * 13), tuple(c + tip * (outer + 20) - back * 13)]
        draw.polygon(needle, fill=(255, 255, 255), outline=(14, 15, 22))
        hole = Image.new("L", HUD_SIZE, 255)                   # the inside of the ring stays clear
        ImageDraw.Draw(hole).pieslice((cx - inner + 5, cy - inner + 5, cx + inner - 5, cy + inner - 5), 176, 276, fill=0)

        # Nitro bottle and its smiling friend
        full = 1.0 if t < NITRO else max(0.0, 1 - (t - NITRO) / (FINISH - NITRO))
        bx, by = 778, 204
        draw.rounded_rectangle((bx, by, bx + 92, by + 34), 15, fill=(22, 46, 92), outline=(14, 15, 22), width=3)
        if full > 0.05:
            draw.rounded_rectangle((bx + 4, by + 4, bx + 4 + int(84 * full), by + 30), 12, fill=(64, 168, 255))
            draw.rounded_rectangle((bx + 8, by + 7, bx + 8 + int(72 * full), by + 13), 3, fill=(196, 232, 255))
        draw.rectangle((bx - 12, by + 10, bx, by + 24), fill=(214, 222, 234), outline=(14, 15, 22), width=2)
        fx, fy, fr = 904 + shake[0], 204 + shake[1], 38
        draw.ellipse((fx - fr, fy - fr, fx + fr, fy + fr), fill=(255, 206, 0), outline=(14, 15, 22), width=4)
        draw.ellipse((fx - 26, fy - 31, fx + 8, fy - 13), fill=(255, 236, 130))
        for s in (-1, 1):                                     # wicked eyebrows
            draw.line((fx + s * 25, fy - 20, fx + s * 5, fy - 8), fill=(20, 12, 0), width=6)
            draw.ellipse((fx + s * 14 - 5, fy - 9, fx + s * 14 + 5, fy + 3), fill=(20, 12, 0))
        if boost:
            draw.chord((fx - 23, fy - 14, fx + 23, fy + 28), 0, 180, fill=(20, 12, 0))
            draw.chord((fx - 13, fy + 8, fx + 13, fy + 30), 180, 360, fill=(226, 30, 40))
        else:
            draw.arc((fx - 23, fy - 22, fx + 23, fy + 24), 15, 165, fill=(20, 12, 0), width=6)

        gear = int(np.clip(1 + kmh / 62, 1, 6)) if t > GO else 1
        draw.ellipse((872, 262, 930, 320), fill=(14, 15, 22), outline=(150, 156, 170), width=3)
        image_mask = np.asarray(image).max(2) > 2
        seen = Image.fromarray((image_mask * 255).astype(np.uint8))
        seen = Image.composite(seen, Image.new("L", HUD_SIZE, 0), hole)
        # The face, the gear and the bottle lie over the hole of the ring
        patch = ImageDraw.Draw(seen)
        patch.ellipse((fx - fr, fy - fr, fx + fr, fy + fr), fill=255)
        patch.ellipse((872, 262, 930, 320), fill=255)

        # Words, on their own layer so that their dark edges count as ink
        layer = Image.new("RGB", HUD_SIZE, (14, 15, 22)), Image.new("L", HUD_SIZE, 0)
        self.words(layer, (901, 307), str(gear), 46, anchor="ms")
        self.words(layer, (866, 480), f"{kmh:.0f}", 84, anchor="rs")
        self.words(layer, (868, 480), "KPH", 30)
        place = [n for when, n in PLACES if t >= when][-1] if t >= GO else 12
        since = t - max([when for when, _ in PLACES if t >= when], default=0)
        big = 150 if since < 0.10 and t > GO + 0.1 else 96 if place > 9 else 150
        color = ((255, 246, 130), (255, 150, 20)) if since < 0.22 and t > GO + 0.1 else ((255, 255, 255), (176, 182, 196))
        self.words(layer, (40, 482), str(place), big, *color)
        wide = self.fonts[big].getlength(str(place))
        self.words(layer, (44 + wide, 490), "/12", 84)
        if GO <= t < GO + 0.62:
            self.words(layer, (480, 250), "GO!", 150, (190, 255, 120), (20, 190, 40), anchor="ms")
        if FINISH <= t < bar(76.9):
            self.words(layer, (480, 190), "FINISH!", 130, (255, 246, 130), (255, 130, 10), anchor="ms")
        written = np.asarray(layer[1]) > 0
        rgba = np.dstack([np.where(written[..., None], np.asarray(layer[0]), np.asarray(image)),
                          np.where(written, 255, np.asarray(seen))])
        return rgba[::-1].astype(np.uint8)
