"""The uninvited guests of the ball pit: their shapes, and what they do and when.

Shapes are sculpted as signed distance fields and turned into triangles once
(work/meshes.npz). Positions are in render space: see scene.py.

Usage: python guests.py      (rebuilds the meshes)
"""

import numpy as np

import config
import race
import scene
from scene import T, Curve, bar, bar_b, smooth
from sculpt import MATTE, METAL, PLASTIC, blend, capsule, carve, ellipsoid, frame, march, turn

MESH_FILE = config.WORK_DIR / "meshes.npz"

BLACK = (0.004, 0.004, 0.006)


def duck():
    """Rubber duck that looks towards +z."""
    def body(p):
        d = ellipsoid(p, (0, 0, 0), (0.80, 0.62, 1.02))
        d = blend(d, ellipsoid(p, (0, 0.34, -0.92), (0.30, 0.20, 0.42), 0.75), 0.30)
        for side in (-1, 1):
            d = blend(d, ellipsoid(p, (side * 0.74, 0.12, -0.12), (0.17, 0.34, 0.60), 0.25), 0.07)
        return blend(d, np.linalg.norm(p - (0, 0.94, 0.46), axis=-1) - 0.54, 0.20)

    def beak(p):
        top = ellipsoid(p, (0, 0.88, 1.06), (0.27, 0.075, 0.27), -0.22)
        low = ellipsoid(p, (0, 0.78, 1.00), (0.21, 0.06, 0.20), 0.18)
        return np.minimum(top, low)

    def eyes(p):
        return np.minimum(*(ellipsoid(p, (s * 0.25, 1.10, 0.90), (0.085, 0.12, 0.07)) for s in (-1, 1)))

    def glint(p):
        return np.minimum(*(np.linalg.norm(p - (s * 0.25 + 0.025, 1.15, 0.965), axis=-1) - 0.032 for s in (-1, 1)))

    return [(body, (1, 1, 1), PLASTIC, 1.0), (beak, (1.0, 0.24, 0.01), PLASTIC, 0.0),
            (eyes, BLACK, 1.0, 0.0), (glint, (3, 3, 3), 1.0, 0.0)]


def paw():
    """Cat's paw: the arm comes along +z and the pads look towards -y."""
    toes = [(-0.56, 0.56, 0.27), (-0.20, 0.80, 0.30), (0.20, 0.80, 0.30), (0.56, 0.56, 0.27)]

    def fur(p):
        d = blend(capsule(p, (0, 0.05, -8.5), (0, 0.05, -0.7), 0.74, 0.56),
                  ellipsoid(p, (0, 0.02, 0), (0.80, 0.56, 0.80)), 0.35)
        for x, z, r in toes:
            d = blend(d, np.linalg.norm(p - (x, 0.02, z), axis=-1) - r, 0.10)
        return d

    def sock(p):
        return np.where(p[..., 2] > -1.15 + 0.10 * np.sin(6 * np.arctan2(p[..., 1], p[..., 0])), fur(p) - 2e-3, 9.0)

    def stripes(p):
        wave = np.sin(p[..., 2] * 4.6 + 0.8 * np.cos(2 * np.arctan2(p[..., 0], p[..., 1])))
        return np.where((p[..., 2] < -1.5) & (wave > 0.45), fur(p) - 1e-3, 9.0)

    def pads(p):
        d = blend(ellipsoid(p, (0, -0.47, -0.10), (0.40, 0.17, 0.27)),
                  np.minimum(*(ellipsoid(p, (s * 0.24, -0.45, -0.26), (0.19, 0.16, 0.19)) for s in (-1, 1))), 0.10)
        for x, z, r in toes:
            d = np.minimum(d, ellipsoid(p, (x, -0.19, z + 0.06), (0.15, 0.13, 0.17)))
        return d

    def claws(p):
        return np.min([capsule(p, (x, 0.02, z + r - 0.05), (x * 1.03, -0.13, z + r + 0.20), 0.055, 0.008)
                       for x, z, r in toes], axis=0)

    return [(fur, (0.93, 0.30, 0.045), MATTE, 0.0), (stripes, (0.50, 0.10, 0.012), MATTE, 0.0),
            (sock, (0.93, 0.89, 0.84), MATTE, 0.0), (pads, (0.95, 0.26, 0.34), 0.5, 0.0),
            (claws, (0.95, 0.90, 0.78), 0.9, 0.0)]


def prong():
    """One finger of the claw machine: hangs from the origin along -y and bends to -x."""
    path = [(0.0, 0.0), (0.62, -0.38), (0.98, -1.05), (0.95, -1.75), (0.55, -2.30), (0.10, -2.52)]

    def finger(p):
        q = p * np.array((1, 1, 0.55))                      # wide and flat
        d = [capsule(q, (*a, 0), (*b, 0), 0.105, 0.105) for a, b in zip(path, path[1:])]
        return np.min(d, axis=0)

    def joint(p):
        return np.linalg.norm(p - (0.62, -0.38, 0), axis=-1) - 0.20

    return [(finger, (0.86, 0.015, 0.03), PLASTIC, 0.0), (joint, (0.95, 0.95, 0.95), METAL, 0.0)]


def hub():
    def motor(p):
        radial = np.hypot(p[..., 0], p[..., 2])
        return np.maximum(radial - 0.52, np.abs(p[..., 1] - 0.18) - 0.34) - 0.05

    def band(p):
        radial = np.hypot(p[..., 0], p[..., 2])
        return np.maximum(radial - 0.60, np.abs(p[..., 1] - 0.05) - 0.06) - 0.02

    def cable(p):
        return np.maximum(np.hypot(p[..., 0], p[..., 2]) - 0.11 - 0.02 * np.sin(p[..., 1] * 26), -p[..., 1])

    return [(motor, (0.86, 0.015, 0.03), PLASTIC, 0.0), (band, (0.95, 0.95, 0.95), METAL, 0.0),
            (cable, (0.55, 0.57, 0.60), METAL, 0.0)]


def spoon():
    """Wooden spoon: the bowl is at the origin, hollow towards +y, and the handle goes along +z."""
    def wood(p):
        bowl = ellipsoid(p, (0, 0, 0), (1.0, 0.42, 1.30))
        bowl = carve(bowl, -ellipsoid(p, (0, 0.34, -0.04), (0.80, 0.44, 1.06)), 0.06)
        return blend(bowl, capsule(p, (0, 0.04, 1.15), (0, 0.10, 12.5), 0.20, 0.27), 0.28)

    def grain(v):
        rings = np.sin(16 * v[:, 0] + 2.2 * np.sin(1.1 * v[:, 2]) + 9 * v[:, 1]) + 0.6 * np.sin(41 * v[:, 0] + 1.7 * v[:, 2])
        c = np.array((0.86, 0.53, 0.21)) + (np.array((0.56, 0.27, 0.085)) - (0.86, 0.53, 0.21)) * np.clip(0.35 + 0.3 * rings, 0, 1)[:, None]
        soaked = smooth((1.5 - v[:, 2]) / 0.7)[:, None] * 0.25          # it has stirred a lot of soup
        return c * (1 - soaked) + np.array((0.60, 0.16, 0.03)) * soaked

    return [(wood, grain, 0.35, 0.0)]


def ring(inner=1.45, outer=2.30, sides=96):
    """Flat planet ring on the xz plane, as a double-sided strip."""
    a = np.linspace(0, 2 * np.pi, sides + 1)
    circle = np.stack([np.cos(a), np.zeros_like(a), np.sin(a)], axis=1)
    vertices = np.concatenate([circle * inner, circle * outer])
    i = np.arange(sides)
    faces = np.concatenate([np.stack([i, i + 1, i + sides + 1], 1),
                            np.stack([i + 1, i + sides + 2, i + sides + 1], 1)])
    faces = np.concatenate([faces, faces[:, ::-1]])
    normal = np.tile((0, 1, 0), (len(vertices), 1))
    data = np.column_stack([vertices, normal, np.ones((len(vertices), 3)),
                            np.full(len(vertices), 0.2), np.ones(len(vertices))])
    return data.astype("f4"), faces.astype("i4")


def build():
    """The steps are fine enough for 4K: the paint changes from triangle to triangle, so big ones leave jagged edges."""
    box = (-1.05, -0.75, -1.5), (1.05, 1.6, 1.45)
    meshes = {
        "duck": march(duck(), *box, 0.013), "duck_mid": march(duck(), *box, 0.040),
        "duck_far": march(duck(), *box, 0.080),
        "paw": march(paw(), (-1.05, -0.85, -8.2), (1.05, 0.85, 1.4), 0.012),
        "prong": march(prong(), (-0.3, -2.8, -0.35), (1.3, 0.25, 0.35), 0.014),
        "hub": march(hub(), (-0.75, -0.3, -0.75), (0.75, 9.0, 0.75), 0.020),
        "spoon": march(spoon(), (-1.1, -0.55, -1.45), (1.1, 0.55, 12.9), 0.018),
        "ring": ring(),
        **{name: march(parts, low, high, 0.6 * step) for name, (parts, low, high, step) in race.sculptures().items()},
    }
    arrays = {}
    for name, (data, faces) in meshes.items():
        arrays[f"{name}_v"], arrays[f"{name}_f"] = data, faces
        print(f"{name}: {len(faces):,} triangles")
    np.savez(MESH_FILE, **arrays)


# --- Choreography ------------------------------------------------------------------------
# The cat hits with the snare, which sounds like a blow on a metal panel: beats 2 and 4, and twice in a row at the
# end of every other bar. Time of the hit; direction that the arm comes from (degrees, 0 is the right and 90 the
# top), or None when it goes for the camera; and how many times the paw slaps the same place
TAP = scene.BAR_A / 8
SWIPES = [(bar(64.25), 12, 1), (bar(64.625), 168, 2), (bar(65.25), -25, 1), (bar(65.75), 150, 1),
          (bar(66.25), 30, 1), (bar(66.625), 190, 2), (bar(67.25), -10, 1), (bar(67.75), None, 1),
          (bar(68.25), 95, 1), (bar(68.625), 12, 2), (bar(69.25), 200, 1), (bar(69.75), -20, 1),
          (bar(70.25), 160, 1), (bar(70.625), None, 2)]
# Softer ones for the finale: they follow through instead of stopping at a blow
LAST_SWIPES = [(bar_b(17.5), 10), (bar_b(18.25), 172), (bar_b(19), None), (bar_b(21), -15),
               (bar_b(21.5), 190), (bar_b(22.5), 80), (bar_b(23.25), None)]
LAST_SWIPES = [(t, angle, 0) for t, angle in LAST_SWIPES]
PAW_SCALE = 1.75


def swipe(t, hit, angle, slaps):
    """Paw centre and arm origin of one swipe, or None when it is out of sight. A slap speeds up until the hit and
    stops dead, as if it found something hard; between two of them the paw bounces back."""
    age, stay = t - hit, TAP * max(0, slaps - 1)
    if not -0.45 < age < 0.50 + stay:
        return None
    raise_, strike, leave = smooth((age + 0.45) / 0.30), smooth((age + 0.15) / 0.21), smooth((age - stay - 0.09) / 0.40)
    if slaps:
        strike = np.clip((age + 0.16) / 0.16, 0, 1) ** 2
        if 0 < age < stay:
            strike -= 0.62 * np.sin(np.pi * (age % TAP) / TAP)
        elif age >= stay:                            # and it trembles
            strike += 0.045 * np.sin(2 * np.pi * 24 * (age - stay)) * np.exp(-(age - stay) / 0.06)
    if angle is None:                                # straight at the lens, pads first
        hidden, ready, end = np.array((1.5, 9.5, -11.0)), np.array((0.9, 3.4, -8.0)), np.array((0.0, -0.1, -2.7))
        p = hidden + (ready - hidden) * raise_ + (end - ready) * strike + (hidden - end) * leave
        return p, np.array((1.5, 9.0, -15.0)) + 0.35 * p
    a = np.radians(angle)
    out, side = np.array((np.cos(a), np.sin(a), 0)), np.array((-np.sin(a), np.cos(a), 0))
    if out[0] < -0.3:
        side = -side
    hidden = out * 10.5 + np.array((0, 0, -7.0))
    ready = out * 3.6 + side * 2.5 + np.array((0, 0, -7.4))
    end = -out * 1.9 - side * 1.5 + np.array((0, 0, -5.4))
    p = hidden + (ready - hidden) * raise_ + (end - ready) * strike + (hidden - end) * leave
    return p, out * 14 + np.array((0, 0, -8.5)) + side * 0.5


def paws(t):
    """Positions of the paws in sight: list of (centre, rotation matrix)."""
    found = []
    for hit, angle, slaps in SWIPES + LAST_SWIPES:
        pose = swipe(t, hit, angle, slaps)
        if pose is not None:
            p, origin = pose
            away = np.array((0, 0.35, -1.0)) if angle is None else np.array((0, 0.15, -1.0))
            found.append((p, frame(p - origin, away)))
    return found


# The spoon goes round once per bar, then faster as the pot boils
_STIR_T = np.arange(scene.STOVE, scene.SPLASH + 0.1, 1 / 240)
_STIR = np.cumsum(2 * np.pi / scene.BAR_A * (1 + 1.2 * ((_STIR_T - scene.STOVE) / (scene.BOILING - scene.STOVE)) ** 1.5)) / 240
SPOON_SCALE = 1.75


def stirring(t):
    """Place and rotation of the wooden spoon, upright for the camera, or None when it is out."""
    if not scene.STOVE + 0.15 < t < scene.BOILING + 0.30:
        return None
    level = turn(2, np.radians(scene.pose(t)[2]))
    dip = smooth((t - scene.STOVE - 0.15) / 0.62) * (1 - smooth((t - scene.BOILING + 0.04) / 0.30))
    a = float(np.interp(t, _STIR_T, _STIR)) + 1.9
    bowl = np.array((2.7 * np.cos(a), 1.3 * np.sin(a) - 1.2 + 13 * (1 - dip), -6.2 + 0.7 * np.sin(a)))
    hand = np.array((1.8 + 0.5 * np.cos(a), 12.5 + 13 * (1 - dip), -3.4))          # somebody holds it up there
    way = (-0.5 * np.sin(a), 0.5 * np.cos(a), 1.0)                                # the hollow faces the camera
    return level @ bowl, level @ frame(hand - bowl, way)


# Balls that fly by hand. They are born at a place in the tunnel and the camera leaves them behind
_rng = np.random.default_rng(31)
STEAM = [(scene.BOILING - 1.5 * (1 - u ** 0.5) + 0.35 * u, _rng.uniform(0, 2 * np.pi), _rng.uniform(4.5, 15), _rng.uniform(0.7, 1.3))
         for u in _rng.uniform(0, 1, 90)]
DROPS = [(scene.SPLASH + 0.30 + 0.10 * _rng.uniform(), _rng.uniform(0, 2 * np.pi), _rng.uniform(0.4, 1.0), _rng.uniform(5, 13),
          _rng.uniform(0, 1)) for _ in range(150)]


def bits(t, camera):
    """Steam of the pot and drops of the splash: place, radius, colour, glow, density of the smoke, cube."""
    out = []
    if not scene.BOILING - 1.6 < t < scene.SPLASH + 1.6:
        return out
    here = camera(t, None)["ez"]
    up = turn(2, np.radians(scene.pose(t)[2]))[:2, 1]
    for born, angle, ahead, size in STEAM:
        age = t - born
        if 0 < age < 1.1 and t < scene.SPLASH + 0.3:
            gone = camera(born, None)["ez"] - here
            xy = 5.6 * np.array((np.cos(angle), np.sin(angle))) * (1 - 0.55 * smooth(age / 1.1)) + up * 1.5 * age
            out.append(((*xy, gone - ahead), size * (0.35 + 1.25 * age), (1.0, 0.93, 0.86), 0.10, 0.55 * (1 - age / 1.1) * min(1, age / 0.12), 0))
    for born, angle, wide, ahead, u in DROPS:
        age = t - born
        if 0 < age < 1.0:
            rho = 1.2 + (2.0 + 5.5 * wide) * (1 - np.exp(-2.2 * age))
            xy = rho * np.array((np.cos(angle), np.sin(angle))) - up * 2.4 * age ** 2
            z = -ahead + (camera(born, None)["ez"] - here) + 7.0 * u * age
            out.append(((*xy, z), (0.05 + 0.12 * u) * (1 - age ** 3), (0.62, 0.86, 1.0), 0.25, 1.0, 0))
    return out


DISCO = Curve((110.30, 9.0), (110.75, -0.5), (110.95, 1.0), (111.15, 0.3), (120.9, 0.3), (121.43, 0.3), linear=False)
PIZZA = Curve((121.4, 34, 3.4, 1.6), (123.2, 19, 2.8, 1.2), (131.5, 8.2, 2.3, 0.9), (132.47, 7.4, 2.6, 0.9),
              (133.6, -7.5, 4.6, 1.4), linear=False)
SPACE_DUCK = Curve((123.4, -8.5, -3.4, 9.5), (126.5, -2.4, -0.9, 6.6), (129.0, 0.4, 0.5, 5.4), (132.4, 8.0, 3.6, 7.0),
                   linear=False)


def big_duck(t):
    """The hero of the duck section: position, rotation and squash."""
    if bar_b(13.5) < t < T["all"]:
        rise = smooth((t - bar_b(13.5)) / 1.2)
        p = np.array((0.0, -0.9, -30 + 23.5 * rise))
        p[1] += 0.25 * np.sin(2 * np.pi * (t - T["ducks"]) / (2 * 60 / 180))
        lift = max(0.0, t - (T["claw"] + 0.24))
        p[1] += 34 * lift ** 2.2 + 0.45 * smooth((t - T["claw"]) / 0.15)
        return p, turn(1, 0.35 * np.sin(2.2 * t) * (t < T["claw"])) @ turn(2, 0.10 * np.sin(4.4 * t))
    return None


def joyride(t):
    """The duck comes back at the wheel of the taco: state of the car, upright for the camera."""
    if not bar_b(20) - 0.35 < t < T["coda"]:
        return None
    age = t - bar_b(20)
    level = turn(2, np.radians(scene.pose(t)[2]))
    fall = 70 * max(0.0, -age) ** 2
    hop = 0.35 * abs(np.sin(np.pi * age / BEAT_B)) if age > 0 else 0.0
    swing = np.sin(2 * np.pi * age / (4 * BEAT_B) * 0.5)
    return {"p": np.array((-1.3 * swing, -3.0 + fall + hop, -5.6)), "yaw": 0.85 * swing, "roll": 0.16 * swing,
            "pitch": 0.10, "steer": -0.65 * swing, "level": level}


BEAT_B = 60 / 180


STAR_PAINTS = ((1.0, 0.72, 0.02), (0.95, 0.06, 0.05), (0.02, 0.55, 0.95), (0.98, 0.98, 0.95), (1.0, 0.20, 0.55))


def stars(t, camera, kicks):
    """Comic stars that every hit of the drums leaves in the air of the drawing: {which: (place, size, colour, turn)}."""
    out = {}
    if not scene.CHARGE - 0.02 <= t < T["ducks"]:
        return out
    here = camera(t, None)["ez"]
    for i, hit in enumerate(kicks[(kicks > scene.CHARGE - 0.02) & (kicks <= t)]):
        age = t - hit
        z = -(10.5 + 2.0 * (i % 2)) + camera(hit, None)["ez"] - here
        if z < -1.2 and age < 0.6:
            a = 2.4 * i + 0.6
            size = 1.5 * (1 - np.exp(-age / 0.025)) * (1 + 0.5 * np.exp(-age / 0.05)) * (1 - smooth((age - 0.30) / 0.30))
            out[i] = np.array((2.7 * np.cos(a), 2.1 * np.sin(a), z)), size, STAR_PAINTS[i % 5], 0.4 * i + 1.5 * age
    return out


def claw(t):
    """Height of the claw's hub and opening of its fingers (0 closed, 1 open)."""
    if not T["claw"] - 0.75 < t < T["all"]:
        return None
    down = smooth((t - T["claw"] + 0.75) / 0.68)
    grab = smooth((t - T["claw"]) / 0.16)
    lift = max(0.0, t - (T["claw"] + 0.24))
    return 11.0 - 8.75 * down + 34 * lift ** 2.2, 1 - grab


def meshes(t):
    """Every mesh on stage: (mesh, position, rotation, scale, colour)."""
    stage = []
    yellow = (1.0, 0.62, 0.0)
    ladle = stirring(t)
    if ladle:
        stage.append(("spoon", *ladle, SPOON_SCALE, (1, 1, 1)))
    for p, r in paws(t):
        stage.append(("paw", p, r, PAW_SCALE, (1, 1, 1)))
    if 123.4 < t < 132.4:
        age = t - 123.4
        r = turn(1, 0.5 + 0.42 * age) @ turn(2, 0.5 * np.sin(0.7 * age)) @ turn(0, 0.45 * np.sin(0.5 * age))
        stage.append(("duck", SPACE_DUCK(t) * (1, 1, -1), r, 1.15, yellow))
    if 121.4 < t < 133.6:
        d, x, y = PIZZA(t)
        stage.append(("ring", np.array((x, y, -d)), turn(2, 0.42) @ turn(0, 0.30) @ turn(1, 0.2 * t), 2.45,
                      (0.82, 0.42, 0.10)))
    hero = big_duck(t)
    if hero:
        stage.append(("duck", hero[0], hero[1], 1.55, yellow))
    ride = joyride(t)
    if ride:
        parts = race.car("taco", ride, 1.75, 22 * t)
        body = race.body(ride)
        parts.append(("duck", ride["p"] + body @ np.array((0, 2.25, 0.05)), body, 1.22, yellow))
        stage += [(name, ride["level"] @ p, ride["level"] @ r, size, color) for name, p, r, size, color in parts]
    grip = claw(t)
    if grip:
        height, opened = grip
        stage.append(("hub", np.array((0, height, -6.5)), np.eye(3), 1.5, (1, 1, 1)))
        for k in range(3):
            r = turn(1, np.radians(90 + 120 * k)) @ turn(2, 0.62 * opened - 0.05)
            stage.append(("prong", np.array((0, height, -6.5)) + r @ np.array((0.25, 0, 0)), r, 1.5, (1, 1, 1)))
    return stage


def clear(p, radius):
    """Spheres that keep the view from the camera to p free of balls."""
    p = np.asarray(p, float)
    far = np.linalg.norm(p)
    return [(*(p / far * s), radius * (0.75 + 0.25 * s / far)) for s in np.arange(2.4, far - 1.0, 1.3)]


def colliders(t):
    """Spheres (x, y, z, radius) in render space that push the balls out of the way."""
    out = []
    if scene.watching(t) > 0.3:
        x, y, d = scene.WATCH(t)
        out += clear((x, y, -d), 1.5)
    ladle = stirring(t)
    if ladle:
        p, r = ladle
        out.append((*p, 1.35 * SPOON_SCALE))
        out += clear(p, 1.9)
        out += [(*(p + r[:, 2] * k * SPOON_SCALE), 0.55 * SPOON_SCALE) for k in np.arange(1.6, 7.0, 0.8)]
    for p, r in paws(t):
        out.append((*p, 1.55))
        for k in (1.4, 2.6, 3.8, 5.0):
            out.append((*(p - r[:, 2] * k * PAW_SCALE * 0.75), 1.25))
    if 110.4 < t < 121.4:
        out.append((0.0, float(DISCO(t)), -8.5, 1.8))
        out += clear((0.0, float(DISCO(t)), -8.5), 1.5)
    if 121.6 < t < 133.4:
        d, x, y = PIZZA(t)
        out.append((x, y, -d, 2.8))
        if d > 4:
            out += clear((x, y, -d), 2.2)
    if 123.4 < t < 132.4:
        x, y, d = SPACE_DUCK(t)
        out.append((x, y + 0.3, -d, 1.7))
        out += clear((x, y + 0.3, -d), 1.5)
    hero = big_duck(t)
    if hero:
        out.append((hero[0][0], hero[0][1] + 0.5, hero[0][2], 2.1))
        out += clear(hero[0] + (0, 0.5, 0), 1.7)
    ride = joyride(t)
    if ride:
        p = ride["level"] @ (ride["p"] + (0, 1.6, 0))
        out.append((*p, 2.9))
        out += clear(p, 2.3)
    grip = claw(t)
    if grip:
        for k in range(4):
            out.append((0.0, grip[0] - 2.6 + 2.2 * k, -6.5, 1.6 if k == 0 else 1.1))
    return np.array(out, dtype=np.float64).reshape(-1, 4)


if __name__ == "__main__":
    build()
