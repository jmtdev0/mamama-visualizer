"""The score of the video: sections, tunnel, camera and hits, shared by physics and renderer.

The pit is a tunnel along z whose wall is made of balls. It is periodic (LENGTH), so the
camera can fly towards -z forever. Render space is relative to the camera: x and y are
those of the tunnel, and z = -d, where d is the distance ahead. Distance bends the
tunnel, so its far end is always hidden behind its own wall of balls.
"""

import json

import numpy as np
from scipy.interpolate import PchipInterpolator

import config

# --- Musical time ------------------------------------------------------------------------
PHASE, BAR_A = 0.0464, 240 / 173.99          # 174 BPM up to the last drop
DROP_B, BAR_B = 144.757, 4 / 3               # then 180 BPM, 24 bars to the end
TRACK_END = 176.757
VIDEO_END = 178.7


def bar(n):
    return PHASE + n * BAR_A


def bar_b(n):
    return DROP_B + n * BAR_B


T = {
    "dark": 0.0, "candy": bar(8), "lottery": bar(16), "countdown": bar(24),
    "bubbles": bar(32), "squeeze": bar(36), "zero": bar(40), "drop": bar(40) + BAR_A / 4,
    "parade": bar(48), "eyes": bar(56), "scared": bar(56) + 0.75 * BAR_A, "popcorn": bar(60),
    "cat": bar(64), "race": bar(71), "pixel": bar(78), "disco": bar(80), "space": bar(88), "spiral": bar(96),
    "roll": bar(102), "robot": 142.72, "zoom": bar_b(0), "paper": bar_b(8), "ducks": bar_b(10),
    "claw": bar_b(16), "all": bar_b(16.5), "coda": TRACK_END,
}
# The countdown cooks while a noise rises in the track. The noise stops half a bar before the splash
STOVE, BOILING, SPLASH = bar(29), bar(31.5), bar(32)
# Until here the flight is smooth and only the balls take the hits; from here on the camera dances too
LOOSE = T["disco"]
# The music takes a breath as the world turns into a drawing, and the drums come back one beat later
CHARGE = bar_b(8.25)

# --- Tunnel ------------------------------------------------------------------------------
LENGTH, BACK = 40.0, 8.0
N_BALLS, N_GIANTS = 9000, 7
WAVE = 70.0                                   # speed of the shock waves, units per second

STAR, CUBE, OCTA, BLOB, POP, SPIKY, GEAR, TETRA, HEART, FLOWER, DISC = range(11)


def smooth(x):
    x = np.clip(x, 0, 1)
    return x * x * (3 - 2 * x)


class Curve:
    """Values over time from keyframes (time, value, ...)."""

    def __init__(self, *keys, linear=True):
        table = np.array(keys, dtype=np.float64)
        self.t, self.v, self.linear = table[:, 0], table[:, 1:], linear

    def __call__(self, t):
        i = np.clip(np.searchsorted(self.t, t, side="right") - 1, 0, len(self.t) - 2)
        x = np.clip((t - self.t[i]) / (self.t[i + 1] - self.t[i]), 0, 1)
        if not self.linear:
            x = smooth(x)
        x = np.asarray(x)[..., None]
        out = self.v[i] * (1 - x) + self.v[i + 1] * x
        return out[..., 0] if self.v.shape[1] == 1 else out


def flowing(*keys):
    """Curve without stops at its keys nor overshoots (monotone cubic)."""
    table = np.array(keys, dtype=np.float64)
    values = PchipInterpolator(table[:, 0], table[:, 1:] if table.shape[1] > 2 else table[:, 1])
    return lambda t: values(np.clip(t, table[0, 0], table[-1, 0]))


def steps(*keys):
    """Curve that holds each value until the next key (with a 30 ms ramp)."""
    table = []
    for i, (t, v) in enumerate(keys):
        if i:
            table.append((t - 0.001, keys[i - 1][1]))
        table.append((t + (0.03 if i else 0), v))
    table.append((1e4, keys[-1][1]))
    return Curve(*table)


_ = T
RADIUS = Curve((0, 5.75), (8.0, 5.75), (11.0, 7.1), (22, 7.0), (33, 6.9), (44.1, 6.9), (45.6, 8.1),
               (49.7, 7.8), (54.8, 5.95), (55.5, 5.95), (55.9, 7.5), (66, 7.0), (77.2, 6.8),
               (82.8, 7.2), (88.3, 7.5), (97.9, 7.5), (98.4, 8.4), (107.64, 8.4), (107.95, 7.0), (110.4, 7.0), (121.4, 7.3),
               (123.6, 9.4), (131.8, 9.4), (133.6, 7.4), (142.6, 7.0), (142.9, 7.4), (144.7, 7.2),
               (155.4, 7.0), (158, 7.3), (166, 7.6), (166.8, 7.0), (174, 6.8), (176.7, 6.2), (180, 6.2))
GRAVITY_OUT = Curve((0, 0), (8, 0), (11.0, 8), (11.1, 14), (22.0, 14), (22.3, 6), (33.1, 6), (33.2, 14),
                    (40.05, 14), (43.45, 9), (43.55, 1.5), (44.15, 1), (44.3, -0.5), (49.6, -0.5), (49.8, 3), (55.5, 3),
                    (55.6, 17), (121.3, 17), (121.8, 0), (142.6, 0), (142.8, 12), (144.8, 15), (180, 15))
# Half bars in which everything falls on the camera, to blow up on the next downbeat
IMPLOSIONS = [(bar(79.5), bar(80)), (bar(83.5), bar(84)), (bar_b(19.5), bar_b(20)), (bar_b(22.5), bar_b(23))]
GRAVITY_DOWN = Curve((22.0, 0), (22.4, 9.5), (32.9, 9.5), (33.2, 0))
SWIRL = Curve((22.1, 0), (22.6, 1.7), (32.9, 1.7), (33.3, 0.5), (40.05, 0.9), (43.4, 2.4), (43.9, 0.8), (44.3, 0), (55.5, 0),
              (55.7, 1.2), (66.2, 1.2), (66.4, -1.2), (77.2, -1.2), (77.3, 0), (88.3, 0.0),
              (110.4, 0), (110.6, 2.0), (121.2, 2.0), (121.4, 0), (144.7, 0), (145, 0.9),
              (155.3, 0.9), (155.5, 0), (155.75, 0), (155.9, 1.4), (158.0, 1.4), (158.1, 0), (158.3, 0.6), (166, 0.6), (166.8, 1.8), (180, 1.8))
DRAG = Curve((0, 1.6), (8, 0.6), (11, 0.15), (43.45, 0.15), (43.6, 1.6), (44.3, 0.9), (49.7, 0.6), (55.5, 0.15),
             (121.3, 0.15), (121.5, 1.6), (123, 0.5), (132, 0.5), (143, 0.4), (180, 0.15))
# Wall deformation: travelling squeeze, lobes of the cross-section and square section
SQUEEZE = Curve((55.5, 0), (55.8, 0.05), (77.2, 0.06), (77.3, 0), (88.4, 0), (89, 0.04), (97.7, 0.04),
                (98.0, 0), (110.4, 0), (110.8, 0.07), (121.3, 0.07), (122, 0), (158, 0), (158.3, 0.05),
                (166.7, 0.05), (167, 0.08), (180, 0.08))
LOBES = Curve((66.2, 0), (66.6, 0.55), (77.1, 0.55), (77.3, 0), (110.4, 0), (110.8, 0.65), (121.3, 0.65),
              (122, 0), (166.7, 0), (167, 0.5), (180, 0.5))
SQUARE = Curve((107.64, 0), (107.84, 1), (110.35, 1), (110.6, 0))
# How hard each kick throws the balls towards the camera
KICK_JUMP = steps((0, 2.4), (_["squeeze"], 1.2), (_["drop"], 3.6), (_["parade"], 3.6), (_["eyes"], 3.6),
                  (_["popcorn"], 3.6), (_["cat"], 3.8), (_["race"], 2.6), (_["pixel"], 3.8), (_["disco"], 5.2),
                  (_["space"], 0.6), (_["spiral"], 0.0), (_["zoom"], 5.0), (_["paper"], 3.4), (CHARGE, 5.4),
                  (_["ducks"], 4.0), (_["all"], 5.8), (_["coda"], 0.0))

# --- Camera ------------------------------------------------------------------------------
SPEED = Curve((0, 0.35), (5.5, 0.6), (8, 1.0), (11.05, 1.3), (11.1, 3.4), (22.1, 3.4), (22.4, 2.2),
              (33.1, 2.4), (33.3, 5), (40.05, 7), (43.3, 10.5), (43.75, 1.2), (44.15, 1.2), (44.36, 13), (44.62, 1.3),
              (49.7, 1.5), (52.5, 3), (54.8, 5.0), (55.2, 0.0), (55.54, 0.0), (55.58, 20), (66.2, 17.5), (77.2, 17.5),
              (77.28, 0), (78.3, 0), (78.6, 9), (82.8, 8.5), (87.6, 7.5), (89.4, 19.5), (97.5, 19.5), (98.5, 0), (99.36, 0),
              (99.95, 17), (103.4, 17), (104.0, 21), (104.95, 21), (106.3, 4), (106.9, 1), (107.3, 1), (107.6, 10),
              (110.4, 9), (120.0, 11), (121.4, 16), (122.6, 1.1), (132.4, 1.3), (134.5, 7), (140.7, 10),
              (142.60, 22), (142.72, 0.0), (144.7, 0.0), (144.8, 0.8), (155.4, 0.8), (155.5, 0.5),
              (155.74, 0.3), (155.80, 18), (156.6, 15), (157.4, 16), (158.05, 22), (158.12, 11), (165.6, 11), (166.0, 4), (166.7, 4), (166.8, 12), (172, 14), (175, 17),
              (176.75, 22), (176.8, 0), (180, 0))
# How much every kick makes the flight lurch forward, opens the lens and tilts the camera, and every bass closes it
LURCH = steps((0, 0.0), (_["disco"], 0.6), (_["space"], 0), (_["spiral"], 0.3), (_["robot"], 0), (CHARGE, 0.6),
              (_["claw"], 0), (_["all"], 0.6), (_["coda"], 0))
KICK_FOV = steps((0, 0), (_["disco"], 9), (_["space"], 2), (_["spiral"], 5), (_["zoom"], 9), (_["paper"], 0),
                 (CHARGE, 9), (_["ducks"], 8), (_["all"], 10))
KICK_ROLL = steps((0, 0), (_["disco"], 8), (_["space"], 0), (_["zoom"], 8), (_["paper"], 0), (CHARGE, 8), (_["ducks"], 7),
                  (_["all"], 13), (_["coda"], 0))
BASS_FOV = steps((0, 0), (_["disco"], -4), (_["space"], -1.5), (_["spiral"], -3), (_["zoom"], -3))
# Corkscrews of the flight, each one ending with a phrase: start, end, turns (negative to the other side)
CORKSCREWS = [(bar(42), bar(44), 1), (bar(46), bar(48), -1), (bar(50), bar(52), 1), (bar(52.75), bar(56), -2)]
BEND = Curve((0, 0), (8, 0), (11, 0.016), (33, 0.018), (44, 0.026), (46, 0.014), (55.5, 0.012), (56, 0.030),
             (77.2, 0.030), (77.6, 0.020), (88.3, 0.022), (89.4, 0.028), (97.5, 0.028), (99.3, 0.024), (121.3, 0.030), (123.5, 0.012),
             (132.5, 0.014), (142.6, 0.026), (143, 0.012), (155.4, 0.016), (158.2, 0.028), (180, 0.030))
# How much of a fixed corkscrew in space the tunnel is, instead of a hose that swings ahead of the camera
COILED = Curve((55.5, 0), (56.2, 1), (77.2, 1), (77.3, 0), (88.4, 0), (90, 1), (97.0, 1), (97.9, 0))
BEND_TURN = Curve((0, 0.25), (33, 0.35), (44, 0.8), (45, 0.2), (55.5, 0.3), (55.6, 1.15), (77.2, 1.0),
                  (77.3, 0.1), (78.4, 0.6), (88.3, 0.6), (89.4, 1.1), (97.5, 1.1), (99.4, 0.7), (110.4, 1.0), (121.4, 1.2), (122.5, 0.12),
                  (134, 0.5), (142.6, 1.3), (142.8, 0.1), (158, 0.2), (158.2, 0.9), (176, 1.5))
# time, yaw, pitch, roll, field of view, focus distance, x, y
# It flows through the keys instead of stopping at each one
POSE = flowing(
    (0.00, -6, 2, 0, 54, 2.8, 0, 0), (5.56, 8, 4, -5, 58, 3.2, 0.4, 0.1), (8.30, 2, -3, 3, 62, 4.0, 0, 0.2),
    (11.04, 0, 0, 0, 56, 8.0, 0, 0), (11.16, 0, 0, 0, 76, 8.0, 0, 0), (13.84, -15, 5, 12, 74, 6.5, -0.8, 0.5),
    (16.60, 13, -4, -10, 72, 6.5, 0.7, -0.4), (19.36, -9, 7, 8, 74, 6.5, -0.6, 0.5), (22.10, 0, 0, 0, 78, 8, 0, 0),
    (24.90, 22, 10, -14, 74, 6.5, 0.6, -0.8), (27.63, -20, 12, 10, 74, 6.5, -0.8, -0.6),
    (30.40, 14, -8, 16, 74, 6.5, 0.4, 0.6), (33.14, 0, 0, 0, 72, 8, 0, 0), (38.67, 6, -4, 60, 82, 9, 0.5, 0.2),
    (40.60, 0, 0, 100, 84, 7.5, 0, 0), (43.45, 0, 0, 168, 98, 7.5, 0, 0), (44.15, 0, 0, 180, 76, 7, 0, 0),
    (44.38, 0, 0, 183, 100, 7, 0, 0), (45.20, 24, 4, 186, 66, 6, 0.4, 0), (49.60, -24, -4, 174, 66, 6, -0.4, 0),
    (51.00, 0, 0, 180, 72, 6, 0, 0), (54.80, 0, 0, 180, 60, 5, 0, 0), (55.52, 0, 0, 180, 48, 5, 0, 0),
    (55.62, 0, 0, 180, 100, 9, 0, 0), (58.00, 4, -3, 198, 92, 9, 0.4, 0.3), (60.74, -3, 3, 220, 92, 9, -0.4, 0.3),
    (63.50, 4, 2, 243, 92, 9, 0.4, -0.3), (66.24, 0, 0, 266, 90, 9, 0, 0), (71.77, 4, 0, 312, 88, 8, 0.4, 0.3),
    (77.20, 0, 0, 360, 90, 8, 0, 0), (77.32, 0, 0, 360, 66, 6.5, 0, 0), (78.30, 0, 0, 360, 60, 6.5, 0, 0),
    (78.40, 0, 0, 360, 84, 7, 0, 0), (82.81, 0, 0, 330, 82, 7, 0.4, 0.4), (85.57, -8, 5, 390, 82, 7, -0.5, 0.2),
    (88.33, 0, 0, 360, 76, 7, 0, 0), (89.60, 0, 0, 360, 92, 8, 0, 0), (97.40, 0, 0, 360, 92, 8, 0, 0),
    (98.60, 0, -6, 360, 70, 5.4, 0, -1.2), (99.36, 0, -6, 360, 68, 5.4, 0, -1.2), (100.20, 0, -7, 360, 80, 5.6, 0, -1.2),
    (103.40, 0, -7, 360, 80, 5.6, 0, -1.2), (104.20, 0, -6, 360, 90, 5.8, 0, -1.2), (104.95, 0, -5, 360, 94, 6.0, 0, -1.0),
    (106.30, 0, -5, 360, 78, 6.4, 0, -1.1), (107.14, 0, -2, 360, 78, 7.0, 0, -1.0), (107.62, 0, 0, 360, 92, 6.0, 0, -1.0),
    (107.64, 0, 0, 360, 86, 8, 0, 0), (110.38, 0, 0, 360, 86, 8, 0, 0))
# From the disco on it stops for an instant at each key, as the music does
LOOSE_POSE = Curve(
    (110.38, 0, 0, 360, 86, 8, 0, 0), (110.50, 0, 0, 360, 90, 8, 0, 0),
    (115.92, 0, 0, 480, 88, 8, 0, 0), (121.20, 0, 0, 720, 96, 8, 0, 0), (122.80, -12, 5, 724, 66, 8, 0, 0),
    (127.00, 8, -5, 716, 60, 8, 0.5, 0.4), (132.40, -4, 2, 722, 64, 8, 0, 0), (134.50, 0, 0, 720, 78, 8, 0, 0),
    (140.74, 0, 0, 860, 84, 9, 0, 0), (142.66, 0, 0, 1080, 98, 9, 0, 0), (142.80, 0, 0, 1080, 62, 7, 0, 0),
    (144.70, 0, 0, 1080, 56, 7, 0, 0), (144.80, 0, 0, 1080, 80, 8, 0, 0), (155.42, 0, 0, 720, 70, 8, 0, 0),
    (155.74, 0, 0, 720, 60, 8, 0, 0), (155.84, 0, 0, 724, 98, 8, 0, 0), (156.90, -5, 3, 880, 92, 8, -0.5, 0.3),
    (158.06, 0, 0, 1080, 102, 8, 0, 0), (158.16, 0, 0, 1080, 92, 8, 0, 0), (160.76, -8, 5, 1060, 88, 8, -0.6, 0.6),
    (163.42, 8, 3, 1100, 88, 8, 0.6, 0.4), (165.70, 0, 0, 1080, 80, 7.5, 0, 0), (166.10, 0, 3, 1080, 64, 6.5, 0, 0),
    (166.70, 0, 8, 1080, 66, 6.5, 0, 0), (166.82, 0, 0, 1080, 96, 8, 0, 0), (170.00, 5, -4, 1180, 90, 8, 0.5, 0.4),
    (173.40, -5, 4, 1300, 92, 8, -0.5, 0.4), (176.75, 0, 0, 1620, 108, 8, 0, 0), (176.80, 0, 0, 1620, 60, 5, 0, 0),
    (180, 0, 0, 1620, 60, 5, 0, 0), linear=False)
FISHEYE = 0.085                               # keeps the balls round near the edges
CORNER = 1 + (config.WIDTH / config.HEIGHT) ** 2


def pose(t):
    return LOOSE_POSE(t) if t >= LOOSE else POSE(t)


def corkscrew(t):
    """Angle turned by the corkscrews so far, how fast it grows, and how far the camera is from the axis."""
    angle = speed = away = 0.0
    for a, b, turns in CORKSCREWS:
        x = (t - a) / (b - a)
        angle += 2 * np.pi * turns * float(smooth(x))
        if 0 < x < 1:
            speed, away = 2 * np.pi * turns * 6 * x * (1 - x) / (b - a), 2.1 * np.sin(np.pi * x) ** 2
    return angle, speed, away


def heat(t):
    """How much the balls of the countdown have cooked, 0-1."""
    return float(np.clip((t - STOVE) / (BOILING - STOVE), 0, 1)) ** 1.3

# --- The race -----------------------------------------------------------------------------
GO, FINISH = bar(72), bar(76)
# After the finish a glutton comes from the end of the road: it eats the taco, and then the camera
SEEN, CHOMP = bar(76.35), bar(77.5)
# Which way the track curves and the taco drifts (1 is right), with quick changes of side
DRIFT = Curve((bar(71.9), 0), (bar(72.35), 1), (bar(73.05), 1), (bar(73.45), -1), (bar(74.1), -1), (bar(74.5), 1),
              (bar(75.2), 1), (bar(75.55), -1), (bar(75.85), -0.8), (bar(76.05), 0), linear=False)
ROAD_Y, ROAD_HALF = -3.55, 3.4

# --- The zoom through worlds inside balls ------------------------------------------------
PORTAL_RADIUS, PORTAL_FAR, PORTAL_NEAR = 1.6, 22.0, 1.69
N_WORLDS = 8


def zoom_world(t):
    """Index of the world that the camera is in, or None outside the zoom section."""
    if T["zoom"] <= t < T["paper"]:
        return min(N_WORLDS - 1, int((t - T["zoom"]) / BAR_B))
    return None


def next_world(t):
    """The world that can be seen inside this one: an index of the zoom, "pixel" in the glutton's throat, or None."""
    if SEEN <= t < T["pixel"]:
        return "pixel"
    world = zoom_world(t)
    return None if world is None else world + 1


def portal_distance(t, k):
    """Distance to the ball that holds the next world: four punches, one per beat."""
    beats = np.clip((t - T["zoom"]) / BAR_B - k, 0, 1) * 4
    whole = np.floor(beats)
    eased = (whole + 1 - (1 - (beats - whole)) ** 2.6) / 4
    far, near = PORTAL_FAR - PORTAL_RADIUS, PORTAL_NEAR - PORTAL_RADIUS
    return PORTAL_RADIUS + far * (near / far) ** min(1.0, eased)


class Pulses:
    """Hits of one sound, with the decay of the last one at any time."""

    def __init__(self, hits):
        self.t = np.array([h[0] for h in hits])
        self.s = np.array([h[1] for h in hits])

    def last(self, t):
        return np.searchsorted(self.t, t, side="right") - 1

    def decay(self, t, tau):
        i = self.last(t)
        age = t - self.t[np.maximum(i, 0)]
        return np.where(i >= 0, self.s[np.maximum(i, 0)] * np.exp(-np.maximum(age, 0) / tau), 0.0)


def load_events():
    data = json.loads((config.WORK_DIR / "events.json").read_text())
    step = BAR_A / 16
    notes = data["events"]["note"]
    # The second eight bars repeat the arpeggio under the bass, whose harmonics hide the
    # pitch from the detector: those notes take their pitch from the first eight bars.
    first = {round((t - PHASE) / step): pitch for t, _, pitch in notes if t < 11.0}
    out = []
    for t, strength, pitch in notes:
        slot = round((t - PHASE) / step) if t < DROP_B else round((t - DROP_B) / (BAR_B / 16))
        if 11.0 <= t < 22.1:
            pitch = first.get(slot - 128, pitch)
        out.append([t, strength, pitch, slot])
    # Place of each note on the screen: its pitch among those of the same phrase
    times, pitches = np.array([n[0] for n in out]), np.array([n[2] for n in out], dtype=float)
    for n in out:
        near = pitches[np.abs(times - n[0]) < 5.5]
        low, high = np.percentile(near, (4, 96))
        n.append(float(np.clip((n[2] - low) / max(high - low, 1), 0, 1)))
    kicks = [k for k in data["events"]["kick"] if k[0] < TRACK_END - 0.05]
    return {"notes": out, "bass": data["events"]["bass"], "kick": kicks,
            "hat": data["events"]["hat"], "vocal": data["events"]["vocal"]}


class Camera:
    """Flight through the tunnel: smooth at first, pushed by the kicks and squeezed by the bass from the disco on."""

    def __init__(self, events):
        self.kick, self.bass = Pulses(events["kick"]), Pulses(events["bass"])
        self.grid = np.arange(0, VIDEO_END + 1, 1 / 480)
        lurch = LURCH(self.grid)
        speed = SPEED(self.grid) * (1 + lurch * (2.1 * self.kick.decay(self.grid, 0.10) - 0.55))
        self.z = -np.concatenate([[0], np.cumsum(speed[:-1])]) / 480
        self.turn = np.concatenate([[0], np.cumsum(BEND_TURN(self.grid)[:-1])]) / 480

    def __call__(self, t, world="auto"):
        """Camera at a time; world is an index of the zoom section, "pixel" for the cubes that wait in the
        glutton's throat, or None for the main path."""
        if world == "auto":
            world = zoom_world(t)
        waiting = T["pixel"] - t if world == "pixel" else 0.0
        if waiting > 0:                                       # already flying as it will when the glutton shuts its mouth
            t = T["pixel"] + 1e-3
        yaw, pitch, roll, fov, focus, x, y = pose(t)
        i = int(self.kick.last(t))
        fov = fov + KICK_FOV(t) * float(self.kick.decay(t, 0.13)) + BASS_FOV(t) * float(self.bass.decay(t, 0.085))
        tilt = KICK_ROLL(t) * float(self.kick.decay(t, 0.20)) * (1 if i % 2 else -1)
        ez = float(np.interp(t, self.grid, self.z)) + waiting * float(SPEED(t))
        turn, bend, twist = float(np.interp(t, self.grid, self.turn)), float(BEND(t)), 0.0
        if isinstance(world, int) and world < N_WORLDS:
            since = t - T["zoom"] - world * BAR_B
            ez = -200.0 - 17.3 * world + portal_distance(t, world) - PORTAL_FAR - 0.8 * since
            roll = 1080 + 75 * world + 26 * since
            turn, bend = 2.1 * world + 0.5 * t, 0.006
        yaw, pitch, roll = np.radians((yaw, pitch, roll + tilt))
        coiled, aim = float(COILED(t)), np.zeros(2)
        if coiled:
            angle, rate, away = corkscrew(t)
            speed = float(SPEED(t)) + 1e-6
            twist = coiled * float(np.clip((float(BEND_TURN(t)) + rate) / speed, -0.12, 0.12))
            turn, roll = turn + angle, roll + angle
            if away:                                          # it runs along the wall, which is always its floor
                places = []
                for later in (-0.01, 0.01):
                    more, _, off = corkscrew(t + later)
                    places.append(off * np.array((np.sin(roll + more - angle), -np.cos(roll + more - angle))))
                x, y = np.array((x, y)) + (places[0] + places[1]) / 2
                aim = 0.6 * (places[1] - places[0]) / 0.02 / speed
        bend = bend * np.array((np.cos(turn), np.sin(turn)))
        racing = float(smooth((t - T["race"] + 0.1) / 0.5)) if world is None and t < T["pixel"] else 0.0
        if racing:                                            # the track curves to the sides
            lean = float(DRIFT(t))
            bend += (np.array((0.030 * lean, 0.0035 * np.sin(2.1 * t) * (1 - smooth((t - FINISH) / 0.8)))) - bend) * racing
            roll, x = roll - np.radians(7) * lean * racing, x - 0.45 * lean * racing
        forward = np.array((np.sin(yaw) * np.cos(pitch) + aim[0], np.sin(pitch) + aim[1], -np.cos(yaw) * np.cos(pitch)))
        forward /= np.linalg.norm(forward)
        right = np.array((-forward[2], 0.0, forward[0])) / np.hypot(forward[0], forward[2])
        up = np.cross(right, forward)
        right, up = np.cos(roll) * right + np.sin(roll) * up, np.cos(roll) * up - np.sin(roll) * right
        return {"eye": np.array((x, y, 0.0)), "ez": ez, "forward": forward, "right": right, "up": up,
                "tan": np.tan(np.radians(min(fov, 118.0)) / 2) * (1 + FISHEYE * CORNER) / (1 + FISHEYE),
                "focus": focus, "bend": bend, "twist": twist, "world": world}

    @staticmethod
    def ray(cam, sx, sy):
        """Direction through a point of the final picture (-1..1 on both axes)."""
        x, y = sx * config.WIDTH / config.HEIGHT, sy
        k = (1 + FISHEYE * (x * x + y * y)) / (1 + FISHEYE * CORNER) * cam["tan"]
        d = cam["forward"] + cam["right"] * x * k + cam["up"] * y * k
        return d / np.linalg.norm(d)


def ahead(cam, z):
    """Distance ahead of the camera of a tunnel z, wrapped to [-BACK, LENGTH - BACK)."""
    return (cam["ez"] - z + BACK) % LENGTH - BACK


def curve(cam, d):
    """How far to the side the tunnel has gone at a distance ahead: x and y."""
    d = np.asarray(d, float)
    (x, y), angle = cam["bend"], cam["twist"] * d
    c, s = np.cos(angle), np.sin(angle)
    return np.stack([x * c - y * s, x * s + y * c], axis=-1) * (d * d)[..., None]


def to_render(p, cam, d=None):
    """Tunnel positions (n, 3) to render space, with the curves of the tunnel."""
    if d is None:
        d = ahead(cam, p[:, 2])
    return np.column_stack([p[:, :2] + curve(cam, d), -d])


def wall_parameters(t):
    """Numbers that define the wall at a time; see wall_radius."""
    lobes = 3 if t < 100 or t > 160 else 4
    return np.array((RADIUS(t), SQUEEZE(t), 2 * np.pi * 3 / LENGTH, 5.0 * t, lobes, LOBES(t),
                     2 * np.pi * 2 / LENGTH, SQUARE(t)), dtype=np.float64)


def wall_radius(w, x, y, z):
    """Distance from the axis to the wall in the direction of (x, y) at tunnel z."""
    radius = w[0] * (1 + w[1] * np.cos(w[2] * z - w[3]))
    angle = np.arctan2(y, x)
    if w[5] > 0:
        radius = radius + w[5] * np.cos(w[4] * angle + w[6] * z)
    if w[7] > 0:
        side = np.maximum(np.abs(np.cos(angle)), np.abs(np.sin(angle)))
        radius = radius * (1 - w[7] + w[7] * 0.9 / np.maximum(side, 0.75))
    return radius


def ball_traits():
    """Fixed random numbers of every simulated ball: radius and four uniform values."""
    rng = np.random.default_rng(11)
    n = N_GIANTS + N_BALLS
    base = rng.uniform(0.34, 0.47, n)
    base[:N_GIANTS] = (1.25, 1.4, 1.2, 1.5, 1.3, 1.45, 1.35)
    return base, rng.uniform(size=(n, 4))


def pop_times(events, n):
    """When each kernel of the popcorn section pops: on a hat or a kick, a few per hit."""
    hits = np.array(sorted(h[0] for h in events["hat"] + events["kick"]
                           if T["popcorn"] <= h[0] < T["cat"] - 0.5))
    rng = np.random.default_rng(5)
    return hits[(len(hits) * rng.uniform(0, 1, n) ** 1.25).astype(int)]


def bubble_times():
    """When some balls of the countdown become bubbles, more and more as it boils (never for the others)."""
    _, r = ball_traits()
    some = 0.16
    when = STOVE + 0.5 + (BOILING - STOVE - 0.5) * np.sqrt(r[:, 1] / some)
    when[(r[:, 1] >= some) | (np.arange(len(r)) < N_GIANTS)] = np.inf
    return when


GOLDEN = np.pi * (3 - np.sqrt(5))
SPIRAL_LAYERS = np.array((5.0, 5.85, 6.7))


def spiral_targets(n, t, cam_z):
    """Places in the golden-angle spiral, and the index of each ball in its layer."""
    per_layer = n // 3
    i = np.arange(n)
    layer, j = np.minimum(i // per_layer, 2), i % per_layer
    dz = LENGTH / per_layer
    # Unwrapped position along the tunnel: the seam of the pattern stays behind the camera
    z = -(j * dz)
    turns = np.floor((cam_z + BACK - z) / LENGTH)
    index = j - turns * per_layer
    age = min(t, T["robot"]) - T["spiral"]
    twist = 0.0012 * np.sin(age * 0.9) + 0.00025 * max(0.0, age - 6) ** 1.4
    side = np.array((1, -1, 1))[layer]
    angle = side * (index * GOLDEN + (index + cam_z / dz) * twist + 0.40 * age)
    radius = SPIRAL_LAYERS[layer] + 0.28 * np.sin(0.55 * z + 6 * layer - 7 * age)
    return np.stack([radius * np.cos(angle), radius * np.sin(angle), z], axis=1), index


GIANT_SIZE = Curve((0, 0.55), (8, 0.8), (11.0, 1.0), (44, 1.0), (49.7, 1.0), (54.8, 0.7), (55.6, 1.0), (88.3, 1.0),
                   (89.0, 0.85), (99.3, 0.85), (99.6, 1.0), (121.4, 1.0), (123.5, 1.25), (132.4, 1.2), (133.4, 0.3),
                   (142.7, 0.3), (143.2, 0.5), (145, 1.0), (157.9, 0.9), (158.4, 0.7), (166.8, 1.0), (180, 1.0))
# The balls keep their places during the robot's speech, as the pixels of a screen
SPIRAL_PULL = Curve((132.4, 0), (133.6, 5), (135.0, 16), (144.72, 16), (144.75, 0))
_SPIN_T = np.arange(0, VIDEO_END + 1, 1 / 240)
_SPIN = np.concatenate([[0], np.cumsum(SWIRL(_SPIN_T)[:-1])]) / 240


def wall_spin(t):
    """Angle that the wall has turned since the start."""
    return float(np.interp(t, _SPIN_T, _SPIN))


# The giant that has been watching: x, y and distance ahead once it leaves the wall
WATCH = Curve((16.5, 4.4, 2.4, 10.5), (17.15, 1.7, 0.8, 6.8), (18.2, 0.5, 0.1, 5.6), (19.3, -0.3, 0.2, 5.0),
              (20.0, -2.4, 1.6, 4.6), (20.6, -4.8, 2.8, 2.0), linear=False)


def watching(t):
    """How much the watcher has left its place in the wall (0-1)."""
    return float(smooth((t - 16.45) / 0.5) * (1 - smooth((t - 20.1) / 0.5)))


def watcher(camera):
    """The giant that is well placed to come out of the wall."""
    d = ahead(camera(16.6), giant_homes(16.6)[:, 2])
    return int(np.abs(d - 9.0).argmin())


def giant_homes(t, cam=None, chosen=None):
    """Where the giants hang: half sunk in the wall, except the one that comes to look."""
    k = np.arange(N_GIANTS)
    angle = 2.39996 * k + wall_spin(t)
    radius = min(float(RADIUS(t)) - 2.0, 5.6)
    if T["race"] <= t < T["pixel"]:                          # asteroids, out of the way of the cars
        angle, radius = np.radians(12 + 156 * ((k * 0.618) % 1)), 5.9
    homes = np.stack([radius * np.cos(angle), radius * np.sin(angle), (k + 0.5) * LENGTH / N_GIANTS], axis=1)
    if chosen is not None and watching(t) > 0:
        x, y, d = WATCH(t)
        goal = np.array((x, y, cam["ez"] - d))
        goal[2] = homes[chosen, 2] + (goal[2] - homes[chosen, 2] + LENGTH / 2) % LENGTH - LENGTH / 2
        homes[chosen] += (goal - homes[chosen]) * watching(t)
    return homes
