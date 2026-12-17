"""How every section looks: the skin, shape and colour of each ball, the lights and the lens.

A species dresses balls one by one; a world is a mix of species plus its lighting.
"""

import numpy as np

import scene
from scene import (BAR_A, BAR_B, CUBE, FLOWER, GEAR, HEART, OCTA, POP, SPIKY, STAR, T, TETRA, WAVE, bar_b,
                   smooth)
from shaders import SKIN

BEAT_A, BEAT_B = BAR_A / 4, BAR_B / 4


def colours(text):
    """Hex sRGB colours to linear RGB rows."""
    rgb = np.array([[int(h[i:i + 2], 16) for i in (0, 2, 4)] for h in text.split()]) / 255
    return np.where(rgb <= 0.04045, rgb / 12.92, ((rgb + 0.055) / 1.055) ** 2.4)


CLASSIC = np.array([(0.90, 0.03, 0.05), (1.00, 0.52, 0.01), (0.02, 0.22, 0.95),
                    (0.03, 0.62, 0.12), (0.95, 0.07, 0.42), (0.01, 0.62, 0.80)])
IVORY = colours("F6E7C8 FFF3D8 F6E7C8 E9C583 C21F2B 1C4FA8 1E7A3C F0A51E")
COOL = colours("0B2F5B 13A89E F4F4F4 FF7F11 2F9FE0 7FD8E8")
PASTEL = colours("FFB3D1 B3DCFF CDB4F5 A8F0DC FFF0B8 FFC9A8")
FIRE = colours("FF2400 FF7A00 FFC400 FFF1C4 5A0A02 E00010")
BLAZE = colours("EE2200 FF8C1A FFC400 FFF1C4 4A1204 FF9A2E")
HEAT = np.array(((0.0, 0.0, 0.0), (0.40, 0.010, 0.004), (0.90, 0.040, 0.003), (1.0, 0.11, 0.004), (1.0, 0.24, 0.010)))
LIDS = colours("FF7FA6 6EC6F0 FFB703 8BD36B B07CF0 FF8552")
WOOL = colours("FF8FB0 8FE3C0 C49BF2 84CDF5 FFDC7A FF9076")
NEON = colours("00E5FF FF1E9E 48FF3A FFE600 8A2BFF FF6A00")
GLAM = colours("FF1493 7A28D8 FFC928 12D8DC F2F2F2 FF4FD8")
PLANETS = colours("E8A15C C9785B 7FA6E8 D9C08A B07CE0 6FC7B0")
WATER = colours("0077C8 00A8E0 38C0EC BDEBFA 0090D4 0062A8")
DUCKLINGS = colours("FFC400 FFC400 FFC400 FFC400 FF8AB8 FFFFFF")
SUNRISE = colours("FF5E4D FF9A3D FFD35C FFF2C8 FF8FB8 D95CC8 8A55F0 4F7BFF FF5E4D")
ACID = colours("B6FF00 39FF14 0C140A F7FF8A 00C853 FFE600")
VOLT = colours("00E5FF 0057FF FFFFFF 7DF9FF 10104A 3D5AFE")
PUNK = colours("FF1E9E 101014 FFFFFF FF7AC8 8A2BFF FF3C8C")
ROYAL = colours("FFC23A FFB300 1A1420 FFD977 FFFFFF D4145A")
LOVE = colours("FF1744 FF4F87 FFB3CF FFFFFF D50032 FF2D6F")
CANDY = colours("E4002B 00A651 E4002B FF5FA2 E4002B 12A5D8")
POOLS = colours("F2B705 1440B0 D01C1F 5B2A86 F26B1D 0F7A3D 7A1218 101010")


class Context:
    """Everything about this moment that the worlds may react to, per ball or global."""

    def __init__(self, t, cam, place, d, tube, traits, kinds, events, envelopes, screen, index=None):
        self.t, self.cam, self.place, self.d, self.tube, self.r = t, cam, place, d, tube, traits
        self.giant, self.wall = kinds == 1, kinds == 2
        self.kicks, self.basses, self.hats, self.voices = events
        self.env, self.screen, self.index = envelopes, screen, index
        self.m = len(d)
        # Shock waves need time to arrive: each ball lives a little later than the camera
        self.late = t - np.maximum(0, d) / WAVE
        if scene.zoom_world(t) is not None:
            self.late = np.full(self.m, t)
        self.hit = self.kicks.last(self.late)
        self.loose = t >= scene.LOOSE

    def kick(self, tau):
        return self.kicks.decay(self.late, tau)

    def voice(self):
        f = min(int(self.t * 60), len(self.env["vocals"]) - 1)
        return float(self.env["vocals"][f])

    def level(self, name):
        return float(self.env[name][min(int(self.t * 60), len(self.env[name]) - 1)])

    def pick(self, palette, column=0):
        return palette[np.minimum((self.r[:, column] * len(palette)).astype(int), len(palette) - 1)]

    def since(self, t0):
        """Age of something that started at t0 as each ball sees it, never negative."""
        return np.maximum(self.late - t0, 0)


SHAPES = np.array((CUBE, STAR, OCTA, FLOWER, GEAR))


def thump(c):
    """How plain balls take the kicks: while the camera is calm they change shape for an instant; later they just swell."""
    if c.loose:
        return {"scale": 1 + 0.16 * c.kick(0.12)}
    return {"scale": 1 + 0.25 * c.kick(0.10), "shape": SHAPES[c.hit % len(SHAPES)], "amount": np.clip(1.25 * c.kick(0.13), 0, 1.05)}


# --- Species: they return what they change, for all the balls ------------------------------
def sp_classic(c):
    return {"color": c.pick(CLASSIC), "skin": np.where((c.r[:, 1] < 0.25) & ~c.giant, SKIN["BAND"], SKIN["PLAIN"])}


def sp_fire(c, color=None, flare=(0.35, 0.10, 0.0)):
    shapes = np.array((CUBE, STAR, OCTA, SPIKY, GEAR, TETRA, FLOWER, SPIKY))
    beat = c.kick(0.17)
    color = c.pick(FIRE) if color is None else color
    hot = np.clip(beat * 1.1, 0, 1)[:, None]
    out = {"skin": np.where(c.r[:, 2] < 0.14, SKIN["CHROME"], SKIN["PLAIN"]),
           "shape": shapes[c.hit % len(shapes)], "amount": np.clip(beat * 1.25, 0, 1.1)}
    if c.loose:
        return {**out, "color": color * (0.75 + 0.5 * hot) + hot * flare, "emit": color * hot * 0.22, "scale": 1 + 0.10 * beat}
    return {**out, "color": color * (0.88 + 0.22 * hot) + 0.4 * hot * np.asarray(flare), "emit": color * hot * 0.08,
            "scale": 1 + 0.42 * c.kick(0.11)}


def simple(skin, palette=None, **more):
    def species(c):
        out = {"color": c.pick(palette) if palette is not None else np.ones((c.m, 3)), "skin": SKIN[skin], **thump(c)}
        out.update(more)
        return out
    return species


def sp_pool(c):
    number = 1 + np.floor(c.r[:, 1] * 15)
    return {"color": POOLS[((number - 1) % 8).astype(int)], "skin": SKIN["POOL"], "a": number, "b": 0.0, **thump(c)}


def sp_numbers(c):
    return {"color": c.pick(IVORY), "skin": SKIN["NUMBER"], "a": np.floor(c.r[:, 1] * 100), "b": 0.0}


def sp_eyes(c):
    return {"color": c.pick(LIDS), "skin": SKIN["EYE"], "a": 1.0, "b": 0.30 + 0.35 * c.kick(0.15),
            "scale": 1 + 0.14 * c.kick(0.12)}


def sp_smile(c):
    yellow = np.tile(colours("FFC800"), (c.m, 1))
    odd = c.r[:, 1] < 0.18
    yellow[odd] = c.pick(NEON, 2)[odd]
    mouth = np.clip(0.15 + 1.1 * c.kick(0.16), 0, 1)
    return {"color": yellow, "skin": SKIN["SMILE"], "a": mouth, "scale": 1.05 + 0.14 * c.kick(0.12)}


def sp_hearts(c):
    beat = c.kick(0.16)
    return {"color": c.pick(LOVE), "skin": SKIN["PLAIN"], "shape": HEART, "amount": 1.0, "orient": 2,
            "scale": 1.06 + 0.30 * beat, "glow": 0.10 * beat}


def sp_wire(c):
    return {"color": c.pick(NEON), "skin": SKIN["WIRE"], "glow": 0.30 * c.kick(0.14), "scale": 1 + 0.12 * c.kick(0.1)}


def sp_gold(c):
    mirror = c.r[:, 1] < 0.25
    star = c.r[:, 2] < 0.22
    return {"color": c.pick(ROYAL), "skin": np.where(mirror, SKIN["MIRROR"], SKIN["CHROME"]),
            "shape": np.where(star, STAR, OCTA), "amount": np.where(star, 1.0, 0.0) * ~mirror,
            "scale": 1 + 0.16 * c.kick(0.12)}


def sp_lava(c):
    rock = c.r[:, 1] < 0.35
    return {"color": np.where(rock[:, None], (0.030, 0.022, 0.028), c.pick(FIRE)),
            "skin": np.where(rock, SKIN["PLAIN"], SKIN["PLANET"]), "a": 3.0,
            "glow": np.where(rock, 0.0, 0.35 * c.kick(0.18)), "scale": 1 + 0.12 * c.kick(0.12)}


def sp_planets(c):
    kinds = np.array((0, 0, 0, 1, 1, 2, 2, 3, 4, 4))
    return {"color": c.pick(PLANETS), "skin": SKIN["PLANET"], "a": kinds[(c.r[:, 1] * 10).astype(int)].astype(float)}


def sp_rainbow(c):
    hue = np.arctan2(c.tube[:, 1], c.tube[:, 0]) / (2 * np.pi) * 2 + c.d * 0.055 - c.t * 0.9
    color = np.clip(0.5 + 0.62 * np.cos(2 * np.pi * (hue[:, None] + (0, 0.33, 0.67))), 0.01, 1) ** 1.6
    return {"color": color, "skin": SKIN["PLAIN"], "emit": color * 0.15 * (1 + c.kick(0.14))[:, None],
            "shape": CUBE, "amount": np.clip(1.2 * c.kick(0.14), 0, 1), "scale": 1 + 0.1 * c.kick(0.12)}


def sp_sea(c):
    fish = c.r[:, 1] < 0.24
    color = np.where(fish[:, None], colours("FF6B2C"), c.pick(WATER * 0.6 + 0.35))
    return {"color": color, "skin": np.where(fish, SKIN["PLAIN"], SKIN["PEARL"]), "shape": STAR,
            "amount": np.where(fish, 0.8, 0.0), "pearl": np.where(fish, 0.0, 1.0), "scale": 1 + 0.15 * c.kick(0.12)}


def sp_popped(c):
    return {"color": np.ones((c.m, 3)), "skin": SKIN["POPCORN"], "shape": POP, "amount": 1.0,
            "scale": 1.25 + 0.15 * c.kick(0.12)}


def sp_bauble(c):
    fourth = "D4001A" if c.loose else "8A2BE2"
    return {"color": c.pick(colours(f"D4001A 0E8F3A E8B020 {fourth} C0C8D8 1060C0")), "skin": SKIN["BAUBLE"], **thump(c)}


SPECIES = {
    "classic": sp_classic, "fire": sp_fire, "basket": simple("BASKET"), "football": simple("FOOTBALL"),
    "tennis": simple("TENNIS"), "melon": simple("MELON"), "beach": simple("BEACH"), "pool": sp_pool,
    "bowling": simple("BOWLING", colours("7A1FA0 1B4FBF B3123A 0E7C66 D9691E 30343C")), "bauble": sp_bauble,
    "numbers": sp_numbers, "eyes": sp_eyes, "smile": sp_smile, "hearts": sp_hearts, "wire": sp_wire,
    "gold": sp_gold, "lava": sp_lava, "planets": sp_planets, "rainbow": sp_rainbow, "sea": sp_sea,
    "popped": sp_popped, "yarn": simple("YARN", WOOL), "mint": simple("MINT", CANDY, b=0.8),
    "pizza": simple("PIZZA"), "mirror": simple("MIRROR", GLAM),
}

PARADE = ("basket", "football", "tennis", "melon", "beach", "pool", "bowling", "bauble")
PARADE_FOG = np.array([(0.16, 0.06, 0.012), (0.012, 0.12, 0.03), (0.02, 0.10, 0.20), (0.15, 0.025, 0.05),
                       (0.02, 0.14, 0.24), (0.008, 0.10, 0.045), (0.08, 0.02, 0.15), (0.14, 0.012, 0.02)])
ZOOM = ("gold", "hearts", "wire", "mint", "smile", "lava", "sea", "rainbow")
ZOOM_LIGHT = {                                   # fog, accent lights
    "gold": ((0.10, 0.045, 0.004), "FFB300 FFFFFF D4145A"), "hearts": ((0.30, 0.03, 0.09), "FF4F87 FFD0E0 FF1744"),
    "wire": ((0.006, 0.002, 0.03), "00E5FF FF1E9E 8A2BFF"), "mint": ((0.16, 0.30, 0.26), "FFFFFF FF5FA2 A8FFE0"),
    "smile": ((0.10, 0.015, 0.22), "FFD000 8A2BFF FF1E9E"), "lava": ((0.09, 0.012, 0.0), "FF5A00 FF2000 FFB000"),
    "sea": ((0.01, 0.17, 0.26), "7FF0FF 38C0EC FFB38A"), "rainbow": ((0.10, 0.06, 0.16), "FF4040 40FF80 4060FF"),
}
FINALE = ("fire", "basket", "wire", "yarn", "smile", "melon", "gold", "eyes", "hearts", "football", "popped", "mint",
          "planets", "beach", "lava", "pizza", "tennis", "rainbow", "numbers", "bauble", "wire", "eyes", "gold",
          "smile", "hearts", "pizza", "popped", "rainbow", "fire", "smile")


# --- Worlds --------------------------------------------------------------------------------
def blank(c):
    m = c.m
    return {"color": np.ones((m, 3)), "skin": np.zeros(m), "a": np.zeros(m), "b": np.zeros(m), "shape": np.zeros(m),
            "amount": np.zeros(m), "scale": np.ones(m), "glow": np.zeros(m), "emit": np.zeros((m, 3)),
            "pearl": np.zeros(m), "orient": np.zeros(m), "duck": np.zeros(m, bool), "ring": np.zeros(m, bool),
            "key": np.array((2.5, 2.35, 2.2)), "key_range": 7.0, "shadows": 1.0, "ambient": np.array((0.34,) * 3),
            "fog": np.array((0.1, 0.1, 0.1)), "fog_start": 7.0, "fog_length": 15.0, "style": 0, "disco": 0.0,
            "accents": np.zeros((3, 3)), "notes": 1.0, "spin": 0.0, "gaze": None}


ARRAYS = ("color", "skin", "a", "b", "shape", "amount", "scale", "glow", "emit", "pearl", "orient", "duck", "ring")


def dress(w, species, mask=None):
    """Put a species on the balls of the mask."""
    for key, value in species.items():
        target = w[key]
        if mask is None:
            target[...] = value
        else:
            value = np.asarray(value)
            target[mask] = value[mask] if value.shape[:1] == mask.shape else value


def lights(w, c, text, power, beat=0.0):
    """Three coloured lights ahead in the tunnel that swell with the kicks, less so while the camera is calm."""
    beat *= 1.0 if c.loose else 0.4
    w["accents"] = colours(text) * power * (1 + beat * float(c.kicks.decay(c.t, 0.16)) - 0.3 * beat)


def ripple(w, c, power=0.5):
    """Every kick sends a ring of light down the tunnel."""
    last = int(c.kicks.last(c.t))
    for k in range(max(0, last - 2), last + 1):
        front = 5.5 + (c.t - c.kicks.t[k]) * WAVE
        if front < 36:
            w["emit"] += (power * np.exp(-((c.d - front) / 1.5) ** 2))[:, None] * (1.0, 0.95, 0.88)


def sparkle(w, c, share=0.05):
    """Every hi-hat flashes a different handful of balls."""
    power = 1.4 if c.loose else 1.0
    i = int(c.hats.last(c.t))
    age = c.t - c.hats.t[max(i, 0)]
    if i >= 0 and age < 0.25:
        lucky = (c.r[:, 3] * 7.31 + i * 0.61803) % 1 < share
        w["emit"] += (lucky * power * np.exp(-age / 0.06))[:, None] * (1.0, 0.95, 0.85)


def dark(c):
    w = blank(c)
    dress(w, sp_classic(c))
    w["color"][c.giant] = (0.25, 0.03, 0.85)
    dawn = smooth((c.t - 5.2) / 5.6)
    w["key"] = w["key"] * 0.16 * dawn
    w["ambient"] = np.array((0.011, 0.012, 0.018)) + dawn * np.array((0.07, 0.07, 0.11))
    w["fog"] = np.array((0.0005, 0.001, 0.004)) + dawn * np.array((0.006, 0.010, 0.040))
    w["accents"] = colours("3A5BFF B03AFF 20C0FF") * 0.45 * dawn
    w["notes"] = 0.72 + 0.28 * dawn                             # in the dark a little light goes a long way
    return w


def candy(c):
    w = blank(c)
    dress(w, sp_classic(c))
    w["color"][c.giant] = (0.27, 0.03, 0.88)
    w["fog"], w["ambient"] = np.array((0.20, 0.025, 0.26)), np.array((0.36, 0.32, 0.40))
    w["accents"] = colours("FF4FC8 8A4BFF 40D0FF") * (0.8 + 2.2 * float(c.basses.decay(c.t, 0.14)))
    g = WATCHER["giant"]
    if c.t > 16.4:                                              # one of the giants has been watching
        lid = smooth((c.t - 17.05) / 0.20) * (1 - np.exp(-((c.t - 18.55) / 0.055) ** 2)) \
            * (1 - np.exp(-((c.t - 18.82) / 0.05) ** 2)) * (1 - smooth((c.t - 19.95) / 0.16))
        w["skin"][g], w["a"][g], w["b"][g] = SKIN["EYE"], lid, 0.36 + 0.30 * float(c.basses.decay(c.t, 0.2))
        aside = smooth((c.t - 17.55) / 0.07) * (1 - smooth((c.t - 18.0) / 0.07))
        up = smooth((c.t - 17.78) / 0.07)
        w["gaze"] = c.cam["eye"] + aside * (c.cam["right"] * (12 * up - 6) - c.cam["up"] * 5 * (1 - 2 * up))
    return w


WATCHER = {}


def lottery(c):
    w = blank(c)
    dress(w, sp_numbers(c))
    w["color"][c.wall] = c.pick(colours("8C2F16 A8521C 6E1F10 C07A2A"))[c.wall]
    w["skin"][c.wall] = SKIN["PLAIN"]
    w["key"], w["ambient"] = np.array((2.9, 2.35, 1.6)), np.array((0.36, 0.29, 0.21))
    w["fog"] = np.array((0.10, 0.045, 0.012))
    lights(w, c, "FFB84A E84020 FFE0A0", 1.5, 1.2)
    return w


def countdown(c):
    w = blank(c)
    left = np.ceil((T["zero"] - c.late) / BEAT_A - 1e-6)
    age = (c.late - T["zero"]) / BEAT_A % 1 * BEAT_A
    tick = np.exp(-age / 0.07)
    warm = smooth((c.t - T["countdown"]) / 10.5)
    dress(w, {"color": c.pick(COOL), "skin": SKIN["NUMBER"], "a": np.clip(left, 0, 99),
              "b": smooth(c.since(T["countdown"]) / 0.35), "scale": 1 + (0.10 + 0.14 * warm) * tick})
    w["fog"], w["ambient"] = np.array((0.008, 0.06, 0.11)), np.array((0.30, 0.34, 0.38))
    lights(w, c, "20D8E8 FF8A20 3A80FF", 1.3 + 1.2 * warm, 1.6)
    if c.t > scene.STOVE:
        cook(w, c)
    return w


BUBBLE_TIMES = {}


def cook(w, c):
    """The countdown turns into soup: its numbers are now degrees, and the balls go red hot and turn into bubbles."""
    heat = scene.heat(c.t)
    embers = smooth((c.t - scene.BOILING) / 0.10)              # the noise stops, and only what glows is seen
    late = np.maximum(c.late, scene.STOVE)
    degrees = 44 + 56 * ((late - scene.STOVE) / (scene.BOILING - scene.STOVE)) ** 1.5
    w["a"][:] = np.where(c.late > scene.STOVE, 100 + np.clip(np.floor(degrees), 44, 100), w["a"])
    low = np.clip(0.5 - 0.5 * c.tube[:, :2] @ c.cam["up"][:2] / 6.5, 0, 1)         # the fire is under the pot
    hot = np.clip(2.6 * heat - 1.25 * (1 - low) - 0.35 * c.r[:, 2] * (1 - heat), 0, 1)
    x = hot * (len(HEAT) - 1)
    i = np.minimum(x.astype(int), len(HEAT) - 2)
    glowing = HEAT[i] + (HEAT[i + 1] - HEAT[i]) * (x - i)[:, None]
    much = smooth(hot * 3.0)[:, None]
    w["color"][:] = w["color"] * (1 - much) + glowing * much
    glowing = glowing * (1, 1 - 0.35 * embers, 1)
    deep = smooth((np.linalg.norm(c.tube[:, :2], axis=1) - 4.4) / 1.8)              # those behind are in the dark
    w["emit"] += glowing * (hot ** 1.5 * (0.45 + 1.15 * embers) * (1 - 0.92 * deep))[:, None]
    shiver = 1 + 0.07 * hot * np.sin(c.t * 100 + c.r[:, 2] * 60)
    w["scale"] *= shiver * (1 + 0.10 * hot + 0.24 * smooth((c.t - scene.BOILING) / (scene.SPLASH - scene.BOILING)))
    age = c.t - BUBBLE_TIMES["t"]
    dress(w, {"color": c.pick(PASTEL), "skin": SKIN["BUBBLE"], "emit": glowing * 0.10,
              "scale": 1.1 + 0.55 * np.exp(-np.maximum(age, 0) / 0.07)}, age > 0)
    warm = smooth(heat * 1.6)
    for key, fire, coals in (("key", (1.9, 1.15, 0.75), (0.16, 0.07, 0.04)), ("ambient", (0.30, 0.15, 0.09), (0.030, 0.010, 0.006)),
                             ("fog", (0.40, 0.045, 0.006), (0.16, 0.010, 0.002))):
        goal = np.array(fire) + (np.array(coals) - fire) * embers
        w[key] = w[key] + (goal - w[key]) * warm
    w["accents"] = w["accents"] * (1 - warm) + colours("FF7A20 FFC060 FF3A10") * 2.6 * warm * (1 - 0.45 * embers)


def bubbles(c):
    w = blank(c)
    float_ = (c.r[:, 1] < 0.62) & ~c.wall
    dress(w, {"color": c.pick(PASTEL), "skin": SKIN["PEARL"], "pearl": 0.9})
    dress(w, {"skin": SKIN["BUBBLE"], "pearl": 0.0, "scale": 1.18}, float_ | c.giant)
    w["fog"], w["ambient"] = np.array((0.34, 0.38, 0.66)), np.array((0.50, 0.50, 0.60))
    w["key"] = np.array((1.9, 1.8, 1.9))
    lights(w, c, "FFB0E0 B0D8FF FFE8B0", 1.1, 0.6)
    return w


def squeeze(c):
    w = blank(c)
    beats = (T["zero"] - c.t) / BEAT_A
    left = float(np.clip(np.ceil(beats - 1e-6), 0, 99))
    tick = float(np.exp(-((c.t - T["zero"]) / BEAT_A % 1 * BEAT_A) / 0.09))
    tension = smooth((c.t - T["squeeze"]) / 5.5)
    power = 0.68 + 0.32 * tick
    if c.t >= T["zero"]:
        power = 0.8 + 1.2 * (c.t - T["zero"]) / BEAT_A
    red = np.array((1.0, 0.025, 0.012))
    dress(w, {"color": np.tile(red * power, (c.m, 1)), "skin": SKIN["COUNTDOWN"], "a": left, "b": 1.0,
              "scale": 1 + 0.12 * tick})
    w["key"], w["ambient"] = np.array((0.50, 0.36, 0.34)) * (1 - 0.7 * tension), np.array((0.035, 0.020, 0.020))
    w["fog"] = np.array((0.028, 0.0015, 0.0015))
    w["accents"] = np.tile(red, (3, 1)) * (1.0 + 0.5 * tick) * (0.4 + 0.6 * tension)
    return w


DROP = ((BLAZE, (0.20, 0.046, 0.012), "FF8A20 FF6A28 FFD060"), (ACID, (0.055, 0.15, 0.004), "B6FF00 39FF14 FFE600"),
        (VOLT, (0.004, 0.045, 0.24), "00E5FF 3D5AFE FFFFFF"), (PUNK, (0.20, 0.004, 0.11), "FF1E9E 8A2BFF FF7AC8"))


def drop(c):
    """Explosions: a new shape on every kick and a new palette every two bars."""
    w = blank(c)
    which = np.clip((c.late - T["zero"]) / (2 * BAR_A), 0, 3.99).astype(int)
    deal = 1 + ((c.r[:, 0] + 0.618 * c.hit) % 1 * 4.999).astype(int)               # new colours on every kick...
    deal[c.r[:, 1] < 0.11] = 0                                                    # ...but the reddest stays, so as not to flash
    color = np.stack([d[0][deal] for d in DROP])[which, np.arange(c.m)]
    red = (which == 0) & (deal == 0)                           # it turns orange as it comes near and fills the picture
    color[red] += (BLAZE[1] - BLAZE[0]) * smooth((9.0 - c.d[red]) / 4.5)[:, None]
    flare = np.array(((0.06, 0.05, 0.02), (0.10, 0.22, 0.0), (0.05, 0.18, 0.30), (0.15, 0.06, 0.10)))[which]
    dress(w, sp_fire(c, color, flare))
    w["spin"] = 1.5
    ripple(w, c)
    sparkle(w, c)
    phase = (c.t - T["zero"]) / (2 * BAR_A)
    now = int(np.clip(phase, 0, 3.99))
    mix = smooth((phase - now) * 2 * BAR_A / 0.25) if now else 1.0
    _, fog, lamps = DROP[now]
    w["fog"] = np.array(DROP[max(now - 1, 0)][1]) * (1 - mix) + np.array(fog) * mix
    w["key"], w["ambient"] = np.array((2.5, 2.2, 2.0)), np.array((0.30, 0.22, 0.24))
    lights(w, c, lamps, 2.4, 1.5)
    return w


def parade(c):
    w = blank(c)
    phase = np.clip((c.late - T["parade"]) / BAR_A, 0, len(PARADE) - 0.001)
    which = phase.astype(int)
    for i in np.unique(which):
        dress(w, SPECIES[PARADE[i]](c), which == i)
    fresh = np.exp(-(phase - which) * BAR_A / 0.10)             # they pop into their new self
    w["scale"] *= 1 + 0.35 * fresh
    w["glow"] += 0.16 * fresh
    w["spin"] = 1.7
    ripple(w, c, 0.4)
    sparkle(w, c, 0.03)
    now = int(np.clip((c.t - T["parade"]) / BAR_A, 0, 7))
    w["fog"], w["ambient"] = PARADE_FOG[now] * 1.0, np.array((0.40, 0.40, 0.42))
    lights(w, c, "FFE0B0 A0D0FF FFB0C0", 1.5, 1.4)
    return w


LOOKS_AWAY = np.array([(-1, 0), (1, 0), (0, 1), (1, -0.8), (-1, -0.8), (0, 0), (1, 0.8), (-1, 0.8)]) * 14.0


def eyes(c):
    w = blank(c)
    lid = smooth((c.t - T["eyes"] - 0.05 * c.r[:, 1]) / 0.11)
    if c.t < T["scared"]:
        for blink in (77.60, 77.80, 78.04, 78.21):              # with the squeaky voice
            lid = lid * (1 - np.exp(-((c.t - blink) / 0.034) ** 2))
        pupil, scale = 0.50, 1.0
    else:
        pupil = 0.20 + 0.25 * c.kick(0.18)
        scale = 1 + 0.18 * c.kick(0.12)
        i = int(c.kicks.last(c.t))
        turn = LOOKS_AWAY[i % len(LOOKS_AWAY)] * smooth((c.t - c.kicks.t[i]) / 0.05)
        w["gaze"] = c.cam["eye"] + c.cam["right"] * turn[0] + c.cam["up"] * turn[1] - c.cam["forward"] * 0.5
        sparkle(w, c, 0.03)
    dress(w, {"color": c.pick(LIDS), "skin": SKIN["EYE"], "a": lid, "b": pupil, "scale": scale})
    w["fog"], w["ambient"] = np.array((0.26, 0.09, 0.20)), np.array((0.44, 0.42, 0.46))
    lights(w, c, "FFB0D0 B0D0FF FFE0A0", 1.0, 1.4 * (c.t > T["scared"]))
    return w


POP_TIMES = {}


def popcorn(c):
    w = blank(c)
    born = POP_TIMES["t"]
    age = c.t - born
    popped = age >= 0
    corn = np.array((0.90, 0.40, 0.03))
    shiver = 1 + 0.05 * np.sin(c.t * 90 + c.r[:, 2] * 40) * smooth((age + 0.5) / 0.5)
    dress(w, {"color": corn * (0.7 + 0.6 * c.r[:, 1:2]), "skin": SKIN["PLAIN"], "scale": 0.72 * shiver,
              "shape": TETRA, "amount": 0.25})
    burst = np.exp(-np.maximum(age, 0) / 0.07)
    dress(w, {"color": np.ones((c.m, 3)), "skin": SKIN["POPCORN"], "shape": POP, "amount": 1.0,
              "scale": 1.30 + 0.60 * burst, "glow": 0.12 * burst}, popped & ~c.wall)
    stripe = np.floor((np.arctan2(c.tube[:, 1], c.tube[:, 0]) / (2 * np.pi) + 0.5) * 16) % 2 == 0
    dress(w, {"color": np.where(stripe[:, None], (0.80, 0.015, 0.02), (0.90, 0.86, 0.78)), "skin": SKIN["PLAIN"],
              "scale": 1.0, "amount": 0.0}, c.wall)
    w["spin"] = 1.1
    w["key"], w["ambient"] = np.array((2.8, 2.4, 1.8)), np.array((0.44, 0.36, 0.26))
    w["fog"] = np.array((0.30, 0.12, 0.015))
    lights(w, c, "FFD070 FF9030 FFF0C0", 1.6, 1.6)
    return w


def cat(c):
    w = blank(c)
    deal = ((c.r[:, 0] + 0.618 * c.hit) % 1 * 5.999).astype(int)                   # new colours on every kick
    dress(w, {"color": WOOL[deal], "skin": SKIN["YARN"], **thump(c)})
    w["spin"] = 1.5
    ripple(w, c, 0.45)
    sparkle(w, c, 0.05)
    w["fog"], w["ambient"] = np.array((0.28, 0.17, 0.32)), np.array((0.50, 0.46, 0.50))
    w["key"] = np.array((2.4, 2.2, 2.1))
    lights(w, c, "FFC0E0 C0E0FF FFE8B0", 0.9, 1.4)
    return w


NIGHT = colours("0B1038 150B40 0A1A52 240F52 070A24 101F66")


def race_track(c):
    """Starry sky made of balls over the road of the taco race."""
    w = blank(c)
    beat = c.kick(0.14)
    dress(w, {"color": c.pick(NIGHT), "skin": SKIN["PLAIN"], "scale": 1 + 0.08 * beat})
    planets = sp_planets(c)
    planets["scale"] = 1.3 + 0.2 * beat
    dress(w, planets, (c.r[:, 1] > 0.95) & ~c.wall)
    dress(w, {"color": (0.40, 0.33, 0.29), "skin": SKIN["PLANET"], "a": 1.0, "scale": 1.25}, c.giant)
    twinkle = (c.r[:, 1] < 0.15) * (0.35 + 0.65 * (0.5 + 0.5 * np.sin(c.t * 6 + c.r[:, 2] * 60)) ** 2)
    w["emit"] += twinkle[:, None] * c.pick(colours("FFFFFF A8C8FF FFE2B0 9AE8FF"), 3) * 0.9
    sparkle(w, c, 0.03)
    w["key"], w["ambient"] = np.array((2.5, 2.4, 2.3)), np.array((0.30, 0.31, 0.44))
    w["fog"], w["fog_start"], w["fog_length"] = np.array((0.008, 0.010, 0.055)), 11.0, 17.0
    lights(w, c, "3A7BFF 8A4BFF 2AD0FF", 1.7, 0.8)
    return w


# Drawings of the pixel world, two per bar. '#' takes the main colour; '.' and 'o' are holes
SPRITES = (
    ("FFB020", {"g": "30E040", "r": "FF2010", "c": "FFE060"}, "........... ....ggggg.. ..ggrggrgg. .g###cg#rgg .#######cgr "
                                                             "#########cg ########### ########### .#########. "
                                                             "..rrr..rrr. ..rrr..rrr."),
    ("FFC400", {"w": "FFF6C8"}, "..#######.. #.#w#####.# #.#w#####.# #.#w#####.# .##w#####.# ..#######.. ...#####... "
                                "....###.... .....#..... ...#####... ..#######.."),
    ("FF1E5A", {}, "........... ..##...##.. .####.####. ########### ########### ########### .#########. "
                   "..#######.. ...#####... ....###.... .....#....."),
    ("FFD000", {"b": "FF5A00"}, "....####... ...######.. ...##o###.. .bb######.. bbb######.. ....####... "
                                "...#####..# ..######### .########## ..########. ...######.."),
)


def pixel(c):
    w = blank(c)
    cell = np.round(c.tube / 0.8).astype(np.int64)
    h = np.abs(cell @ (73856093, 19349663, 83492791))
    r1, r2 = h % 1009 / 1009, h % 757 / 757
    lit = r1 < 0.42
    neon = NEON[(r2 * 5.999).astype(int)]
    color = np.where(lit[:, None], neon * 0.55, np.array((0.018, 0.016, 0.075)) * (0.6 + r2[:, None]))
    beat = np.floor((c.t - T["pixel"]) / BEAT_A)
    age = (c.t - T["pixel"]) % BEAT_A
    chosen = (r1 * 977 + beat * 0.618) % 1 < 0.10               # new cells light up on every beat
    emit = neon * (chosen * 1.1 * np.exp(-age / 0.22) + (0.12 + 0.18 * c.kick(0.14)) * lit + 0.10)[:, None]
    dress(w, {"color": color, "skin": SKIN["VOXEL"], "shape": CUBE, "amount": 1.0, "scale": 1.0, "emit": emit})
    main, others, rows = SPRITES[int(np.clip((c.t - T["pixel"]) / BAR_A * 2, 0, 3))]
    under = c.screen.sprite(rows.split(), 0.80, (0, 0.5 if beat % 2 else -0.5))
    power = 1.00 + 0.45 * np.exp(-age / 0.20)
    for letter, hexa in (("#", main), *others.items()):
        dress(w, {"color": colours(hexa) * 0.7, "emit": colours(hexa) * power}, under == letter)
    hole = (np.abs(c.screen.x) < 0.95) & (np.abs(c.screen.y) < 0.95) & np.isin(under, (".", "o"))
    w["color"][hole] *= 0.45
    w["emit"][hole] *= 0.15
    w["key"], w["ambient"] = np.array((1.1, 1.1, 1.3)), np.array((0.20, 0.20, 0.30))
    w["fog"] = np.array((0.012, 0.002, 0.055))
    lights(w, c, "00E5FF FF1E9E FFE600", 2.2, 1.8)
    return w


def disco(c):
    w = blank(c)
    dress(w, {"color": c.pick(GLAM), "skin": np.where(c.r[:, 1] < 0.38, SKIN["MIRROR"], SKIN["PLAIN"]),
              "scale": 1 + 0.16 * c.kick(0.12)})
    shapes = np.array((STAR, OCTA, HEART, FLOWER))
    plain = w["skin"] == SKIN["PLAIN"]
    w["shape"][:] = shapes[(c.hit // 2) % 4]
    w["amount"][:] = np.where(plain, np.clip(1.1 * c.kick(0.18), 0, 1), 0)
    sparkle(w, c, 0.05)
    w["disco"] = 1.5 + 1.8 * float(c.kicks.decay(c.t, 0.16))
    w["key"], w["ambient"] = np.array((1.1, 0.9, 1.2)), np.array((0.20, 0.13, 0.26))
    w["fog"] = np.array((0.09, 0.008, 0.13))
    lights(w, c, "FF30B0 7A40FF 20E0F0", 2.4, 1.8)
    return w


def space(c):
    w = blank(c)
    dress(w, sp_planets(c))
    w["scale"][:] = np.where(c.giant, 1.0, 0.55 + 1.75 * c.r[:, 2] ** 3.2)
    w["ring"][:] = (c.r[:, 3] < 0.17) & (w["scale"] > 0.75) & ~c.wall & (w["a"] != 3)
    star = c.wall & (c.r[:, 1] < 0.22)
    dress(w, {"color": c.pick(colours("18226B 2A1B70 3D1D7C 101A52 1B2F7E")), "skin": SKIN["PLAIN"], "scale": 1.0}, c.wall)
    twinkle = star * (0.5 + 0.5 * np.sin(c.t * 5 + c.r[:, 2] * 60)) ** 2
    w["emit"] += twinkle[:, None] * c.pick(colours("FFFFFF A8C8FF FFD8A8"), 3) * 0.8
    w["key"], w["key_range"], w["shadows"] = np.array((1.75, 1.60, 1.40)), 1e4, 0.0
    w["ambient"], w["fog"] = np.array((0.030, 0.036, 0.085)), np.array((0.012, 0.012, 0.055))
    w["fog_start"], w["fog_length"] = 9.0, 17.0
    w["accents"] = colours("5A6CFF C050FF 40C8FF") * (0.55 + 1.6 * float(c.basses.decay(c.t, 0.25)))
    return w


ARMS = (8, 13, 21, 5, 34, 13, 8, 21)


def spiral(c):
    w = blank(c)
    n = int(np.clip((c.t - T["spiral"]) / BAR_A, 0, 7))
    arms = ARMS[n]
    index = c.index
    hue = (index % arms) / arms
    if arms <= 8:
        hue = (hue * arms) % arms / arms
    x = hue * (len(SUNRISE) - 1)
    i = np.minimum(x.astype(int), len(SUNRISE) - 2)
    color = SUNRISE[i] + (SUNRISE[i + 1] - SUNRISE[i]) * (x - i)[:, None]
    change = np.exp(-((c.t - T["spiral"]) % BAR_A) / 0.12) * (c.t > T["spiral"] + 1)
    wave = np.clip(np.sin(c.d * 0.55 + c.t * 9.0) - 0.55, 0, 1) * 2
    frenzy = smooth((c.t - T["roll"]) / 1.8)
    dress(w, {"color": color, "skin": SKIN["PEARL"], "pearl": 0.75, "scale": 1 + 0.10 * wave + 0.12 * change,
              "emit": color * (0.25 * wave + 0.35 * change + 0.5 * frenzy * c.kick(0.12))[:, None]})
    other = c.wall | c.giant
    dress(w, {"color": c.pick(colours("3A0CA3 560BAD 7209B7 480CA8")), "skin": SKIN["PLAIN"], "pearl": 0.0,
              "emit": 0.0}, other)
    w["key"], w["ambient"] = np.array((2.1, 1.95, 1.9)), np.array((0.40, 0.36, 0.44))
    w["fog"] = np.array((0.26, 0.07, 0.24)) * (1 + 0.6 * frenzy)
    lights(w, c, "FFB070 FF60C0 70A0FF", 1.5 + 1.5 * frenzy, 1.2)
    return w


def robot(c):
    """The balls switch off and become the pixels of a face that says the words."""
    w = blank(c)
    boot = smooth((c.t - T["robot"]) / 0.16)
    face, tint = c.screen.robot(c)
    glow = face * boot
    dress(w, {"color": tint * glow[:, None] * 1.5, "skin": SKIN["LED"], "scale": 1 + 0.12 * (glow > 0.4)})
    w["notes"] = 0.15
    w["key"], w["ambient"] = np.array((0.24, 0.28, 0.36)), np.array((0.016, 0.018, 0.028))
    w["fog"] = np.array((0.001, 0.003, 0.008))
    w["accents"] = np.tile(colours("30D8FF"), (3, 1)) * 0.35 * c.voice()
    return w


def zoom(c, k):
    w = blank(c)
    name = ZOOM[k]
    dress(w, SPECIES[name](c))
    if name in ("gold", "wire", "lava", "rainbow"):
        sparkle(w, c, 0.04)
    fog, accents = ZOOM_LIGHT[name]
    w["fog"], w["ambient"] = np.array(fog), np.array((0.36, 0.34, 0.38))
    if name in ("wire", "lava"):
        w["ambient"], w["key"] = w["ambient"] * 0.35, w["key"] * 0.5
    lights(w, c, accents, 2.0, 1.5)
    return w


def paper(c):
    """Everything turns into a drawing that holds its breath with the music. The drums wake it up: every hit runs
    down the tunnel as a splash of paint, and gives new colours and shapes to what it finds."""
    w = blank(c)
    hits = c.kicks.t[(c.kicks.t > scene.CHARGE - 0.02) & (c.kicks.t < T["ducks"])]
    heard = np.searchsorted(hits, c.late, side="right")        # how many hits have reached each ball
    filled = c.r[:, 1] < np.array((0.0, 0.5, 0.7, 0.85, 1.0, 1.01))[np.minimum(heard, 5)]
    age = np.where(heard > 0, c.late - hits[np.maximum(heard - 1, 0)], 9.0)
    shapes = np.array((0, STAR, CUBE, HEART, 0, OCTA))
    kind = ((c.r[:, 2] * 6).astype(int) + heard) % 6
    paint = CLASSIC[((c.r[:, 0] * 6).astype(int) + heard * (filled & (heard > 1))) % 6]
    dress(w, {"color": np.where(filled[:, None], paint * 0.85 + 0.04, (0.80, 0.77, 0.70)),
              "skin": np.where(c.r[:, 3] < 0.3, SKIN["BAND"], SKIN["PLAIN"]), "shape": shapes[kind],
              "amount": np.where((kind == 0) | (kind == 4), 0.0, 0.9), "scale": 1.05 + 0.55 * np.exp(-age / 0.08)})
    w["style"] = 1
    w["fog"] = np.array((0.80, 0.77, 0.70))
    return w


def ducks(c):
    w = blank(c)
    dress(w, {"color": c.pick(WATER), "skin": SKIN["PLAIN"], "scale": 1 + 0.10 * c.kick(0.12)})
    foam = c.r[:, 1] < 0.16
    dress(w, {"color": colours("F4FCFF"), "skin": SKIN["PEARL"], "scale": 0.8}, foam & ~c.wall)
    dress(w, {"skin": SKIN["BEACH"]}, c.giant)
    swim = (c.r[:, 2] < 0.42) & ~c.wall & ~c.giant
    dress(w, {"color": c.pick(DUCKLINGS, 3), "scale": 1.12 + 0.12 * c.kick(0.12), "orient": 1.0, "duck": True}, swim)
    w["key"], w["ambient"] = np.array((2.8, 2.6, 2.2)), np.array((0.36, 0.44, 0.52))
    w["fog"] = np.array((0.015, 0.20, 0.34))
    lights(w, c, "80E8FF FFE890 60B8FF", 1.4, 1.2)
    return w


def finale(c):
    """Everything at once: a new species on every beat, chasing the last one down the tunnel."""
    w = blank(c)
    phase = np.clip((c.late - T["all"]) / BEAT_B, 0, len(FINALE) - 0.001)
    which = phase.astype(int)
    for i in np.unique(which):
        dress(w, SPECIES[FINALE[i]](c), which == i)
    fresh = np.exp(-(phase - which) * BEAT_B / 0.07)
    w["scale"] *= 1 + 0.40 * fresh
    w["glow"] += 0.16 * fresh
    swim = (c.r[:, 2] < 0.10 + 0.10 * (c.t > bar_b(20))) & ~c.wall & ~c.giant
    dress(w, {"color": c.pick(DUCKLINGS, 3), "scale": 1.2 + 0.2 * c.kick(0.12), "orient": 1.0, "duck": True}, swim)
    sparkle(w, c, 0.05)
    now = int(np.clip((c.t - T["all"]) / BEAT_B, 0, 29))
    hue = now * 0.38
    tint = np.clip(0.5 + 0.5 * np.cos(2 * np.pi * (hue + np.array((0, 0.33, 0.67)))), 0.02, 1)
    w["fog"], w["ambient"] = tint * 0.20, np.array((0.38, 0.36, 0.40))
    lights(w, c, "FF4FA0 50E0FF FFD040", 2.2, 1.8)
    return w


def coda(c):
    w = blank(c)
    dress(w, {"color": np.full((c.m, 3), 0.004), "skin": SKIN["PLAIN"]})
    w["key"], w["ambient"], w["fog"] = np.zeros(3), np.zeros(3), np.zeros(3)
    return w


ORDER = (("dark", dark), ("candy", candy), ("lottery", lottery), ("countdown", countdown), ("bubbles", bubbles),
         ("squeeze", squeeze), ("drop", drop), ("parade", parade), ("eyes", eyes), ("popcorn", popcorn), ("cat", cat),
         ("race", race_track), ("pixel", pixel), ("disco", disco), ("space", space), ("spiral", spiral), ("robot", robot), ("zoom", None),
         ("paper", paper), ("ducks", ducks), ("all", finale), ("coda", coda))
SUDDEN = {"dark", "candy", "squeeze", "drop", "eyes", "pixel", "robot", "zoom", "paper", "ducks", "all", "coda"}
FRONT = 42.0                                     # speed of the change of world down the tunnel
WAVE_FROM, ARRIVES = 10.0, BAR_A / 4             # the splash: from this far, it takes one beat to arrive


def world(c, zoom_index=None):
    """The dressed balls and the light of this moment; a new world arrives as a travelling front."""
    if zoom_index == "pixel":
        return pixel(c)
    if zoom_index is not None and zoom_index < scene.N_WORLDS:
        return zoom(c, zoom_index)
    if zoom_index is not None:
        return paper(c)
    starts = np.array([T[name] for name, _ in ORDER])
    i = int(np.searchsorted(starts, c.t, side="right") - 1)
    name, make = ORDER[i]
    now = make(c)
    age = c.t - starts[i]
    if name in SUDDEN or age > 1.2:
        return now
    before = ORDER[i - 1][1](c)
    if name == "bubbles":                                     # a wave comes the other way and swallows the camera
        front = age - (1 - np.clip(c.d / WAVE_FROM, 0, 1)) * ARRIVES
        quenched = smooth(age / (0.6 * ARRIVES))               # the coals go out as the light comes from behind
        before["pearl"] = np.where(before["skin"] == SKIN["NUMBER"], -0.88 * quenched, before["pearl"])
        before["emit"] *= 1 - 0.8 * quenched
    else:
        front = age - np.maximum(0, c.d) / FRONT
    old = front < 0
    for key in ARRAYS:
        now[key][old] = before[key][old]
    ripple = np.where(old, 0, np.exp(-np.maximum(front, 0) / 0.09))
    now["scale"] *= 1 + 0.35 * ripple
    now["glow"] += 0.3 * ripple
    mix = smooth(age / 0.55)
    if name == "bubbles":
        foam = np.exp(-(front / 0.030) ** 2)
        now["scale"] *= 1 + 0.5 * foam
        now["emit"] += foam[:, None] * (0.40, 0.68, 0.95)
        now["fog"] = np.array((0.02, 0.30, 0.80)) + (now["fog"] - (0.02, 0.30, 0.80)) * smooth((age - ARRIVES) / 0.7)
        mix = smooth((age - 0.45 * ARRIVES) / (0.55 * ARRIVES))
        before["fog"] = before["fog"] + (now["fog"] - before["fog"]) * smooth(age / (0.4 * ARRIVES))
    for key in ("key", "ambient", "fog", "accents", "fog_start", "fog_length", "disco"):
        now[key] = before[key] + (now[key] - before[key]) * mix
    return now


# --- Lens -----------------------------------------------------------------------------------
KALEIDO = {82: 6, 83: 6, 84: 8, 85: 4, 86: 10, 87: 12}
KALEIDO_FINALE = {4: 6, 5: 6, 6: 6, 7: 6, 11: 8, 12: 4, 13: 4}       # by half bars; the taco is seen whole before the last ones


def lens(c):
    """Settings of the final picture."""
    t = c.t
    kick = float(c.kicks.decay(t, 0.12))
    out = {"split": 0.0, "rush": 0.0, "bloom": 0.22, "fade": 1.0, "hue": 0.0, "kaleido": 0.0, "kaleido_turn": 0.0,
           "block": 0.0, "levels": 0.0, "exposure": 1.0, "scan": 0.0, "hud_on": 0.0, "lines": 0.0, "pattern": 0.0}
    wild = T["drop"] <= t < T["eyes"] or T["disco"] <= t < T["space"] or t >= T["all"]
    out["split"] = kick * (1.0 if wild else 0.4) + 0.3 * float(c.basses.decay(t, 0.085))
    if c.loose:
        out["split"] = kick * (1.6 if wild else 0.7) + 0.6 * float(c.basses.decay(t, 0.085))
        if wild or T["zoom"] <= t < T["paper"]:
            out["rush"] = 0.045 * float(c.kicks.decay(t, 0.06))
    if T["race"] <= t < T["disco"]:                            # a console of the nineties, and then one of the eighties
        older = float(smooth((t - T["pixel"] + 0.25) / 0.5))
        out.update(block=3.0 + 3.0 * older, levels=26.0 - 20.0 * older, scan=0.22 * older, split=0.0, bloom=0.26 - 0.04 * older)
        if t < T["pixel"]:
            out["hud_on"] = float(smooth((t - T["race"] - 0.35) / 0.12))
    if T["disco"] <= t < T["space"]:
        out["kaleido"] = KALEIDO.get(int((t - scene.PHASE) / BAR_A), 0)
        out["kaleido_turn"] = 0.55 * (t - T["disco"]) + 0.25 * kick
    if T["all"] <= t < T["coda"]:
        n = int((t - T["all"]) / BAR_B)
        out["kaleido"] = KALEIDO_FINALE.get(int((t - T["all"]) / BAR_B * 2), 0)
        out["kaleido_turn"] = 0.9 * t + 0.3 * kick
        if n in (1, 4, 6):
            out["hue"] = 0.5 * np.pi * int((t - T["all"]) / BEAT_B) % (2 * np.pi)
    if T["robot"] <= t < T["zoom"]:
        out["bloom"], out["split"] = 0.35, 1.5 * c.voice() ** 2
    if T["paper"] <= t < T["ducks"]:                           # the lines that comics draw around a hit
        out["bloom"], out["split"] = 0.0, 0.0
        if t >= scene.CHARGE - 0.02:
            out["lines"], out["pattern"] = min(1.0, 1.5 * float(c.kicks.decay(t, 0.13))), float(c.kicks.last(t) % 64)
    if T["zero"] <= t < T["drop"]:
        out["fade"] = 1.0 if t < T["drop"] - 0.05 else 0.0
    if t < 0.4:
        out["fade"] = float(smooth(t / 0.15))
    if t >= T["coda"]:
        out.update(split=0.0, rush=0.0, bloom=0.10)
    return out
