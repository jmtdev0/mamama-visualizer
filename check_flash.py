"""Photosensitivity check of a video, in the spirit of ITU-R BT.1702 (it is not a certified test).

A flash is a pair of opposite changes of brightness of a quarter of the picture. More than
three in a second is a risk. The check follows the mean brightness of windows that cover a
quarter of the picture: things that move inside a window leave its mean alone.

Usage: python check_flash.py VIDEO [--even] [--start S]      (S: moment of the song at which the video starts)
With --even it also refines work/exposure.npy, the exposure of every zone and frame that the
renderer uses. It only touches the moments with too many flashes: there the brightness stops
jumping with each hit, and everywhere else the picture stays as it was.
"""

import argparse
import subprocess

import numpy as np

import config
import scene
import worlds

W, H, FPS = 64, 36, 60
ZONES = (4, 8)              # rows and columns of the exposure
SIZE = 0.10                # change of relative luminance that counts, if the dark side is under 0.8
LIMIT = 3.0                # flashes in a second


def load(path):
    raw = subprocess.run([config.FFMPEG, "-v", "error", "-i", path, "-vf", f"scale={W}:{H}:flags=area",
                          "-pix_fmt", "rgb24", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    v = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3).astype(np.float32) / 255
    return np.where(v <= 0.04045, v / 12.92, ((v + 0.055) / 1.055) ** 2.4)


def windows(x):
    """Mean of half-by-half windows at 25 places: (frames, 25)."""
    tops, lefts = np.linspace(0, H // 2, 5).astype(int), np.linspace(0, W // 2, 5).astype(int)
    return np.stack([x[:, a:a + H // 2, b:b + W // 2].mean((1, 2)) for a in tops for b in lefts], axis=1)


def swings(x, size):
    """Frames where each window completes a rise or a fall of at least size, alternately."""
    out = np.zeros(x.shape, bool)
    low, high = x[0].copy(), x[0].copy()
    state = np.zeros(x.shape[1], np.int8)
    for i in range(1, len(x)):
        y = x[i]
        low, high = np.minimum(low, y), np.maximum(high, y)
        rise = (y - low >= size) & (low < 0.8) & (state <= 0)
        fall = (high - y >= size) & (y < 0.8) & (state >= 0) & ~rise
        turn = rise | fall
        out[i] = turn
        state[rise], state[fall] = 1, -1
        # After a turn only the new extreme matters
        high[turn], low[turn] = y[turn], y[turn]
    return out


def even_out(luminance, flashes, first):
    """Where there are too many flashes, bring each zone to the mean brightness of its surroundings in time."""
    # A second with too many flashes is corrected whole, with soft edges
    bad = np.convolve(flashes > LIMIT, np.ones(FPS + 1), "full")[:len(flashes)] > 0
    soft = np.hanning(int(0.5 * FPS) + 2)[1:-1]
    wide = np.convolve(bad, np.ones(len(soft)), "same") > 0
    strength = np.convolve(wide, soft / soft.sum(), "same")[:, None]
    rows, cols = ZONES
    level = luminance.reshape(len(luminance), rows, H // rows, cols, W // cols).mean((2, 4)).reshape(len(luminance), -1) + 0.006
    changes = [int(np.ceil(scene.T[name] * FPS)) - first for name in worlds.SUDDEN]
    cuts = sorted({0, len(level)} | {c for c in changes if 0 < c < len(level)})
    wanted = np.empty_like(level)
    half = int(1.1 * FPS)
    window = np.exp(-0.5 * (np.arange(-half, half + 1) / (0.38 * FPS)) ** 2)
    for a, b in zip(cuts, cuts[1:]):
        weight = np.convolve(np.ones(b - a), window, "full")[half:half + b - a]
        for zone in range(level.shape[1]):
            smooth = np.convolve(np.log(level[a:b, zone]), window, "full")[half:half + b - a] / weight
            wanted[a:b, zone] = np.exp(smooth)
    path = config.WORK_DIR / "exposure.npy"
    whole = np.load(path) if path.exists() else np.ones((round(scene.VIDEO_END * FPS), rows, cols), np.float32)
    before = whole[first:first + len(level)].reshape(-1, rows * cols)
    # The picture answers less than the exposure asks for, because of the tone curve
    gain = before * (wanted / level) ** (1.1 * strength)
    t = (np.arange(len(level))[:, None] + first) / FPS
    opening = t < scene.T["candy"]                             # its few lights must still be seen
    gain = np.clip(gain, np.where(opening, 0.74, 0.45), np.where(opening, 1.35, 1.65))
    gain[t[:, 0] >= scene.T["coda"]] = 1
    whole[first:first + len(level)] = gain.reshape(-1, rows, cols)
    np.save(path, whole.astype(np.float32))
    print(f"exposure: between {gain.min():.2f} and {gain.max():.2f}, corrected during {bad.mean() * len(bad) / FPS:.1f} s")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("video")
    parser.add_argument("--even", action="store_true")
    parser.add_argument("--start", type=float, default=0.0)
    args = parser.parse_args()
    lin, flashes = load(args.video), []
    luminance = lin @ np.array((0.2126, 0.7152, 0.0722), np.float32)
    red = np.maximum(0, lin[..., 0] - lin[..., 1] - lin[..., 2]) * (lin[..., 0] >= 0.8 * lin.sum(-1))
    for name, data in (("brightness", luminance), ("saturated red", red)):
        s = swings(windows(data), SIZE)
        total = np.cumsum(np.vstack([np.zeros((1, s.shape[1])), s, np.zeros((FPS, s.shape[1]))]), axis=0)
        pairs = ((total[FPS:] - total[:-FPS]) / 2).max(1)[:len(data)]
        flashes.append(pairs)
        print(f"{name}: at most {pairs.max():.1f} flashes in a second, at {args.start + pairs.argmax() / FPS:.1f} s")
        bad = np.flatnonzero(pairs > LIMIT)
        if len(bad):
            cuts = np.flatnonzero(np.diff(bad) > FPS // 2)
            spans = zip(np.r_[bad[0], bad[cuts + 1]], np.r_[bad[cuts], bad[-1]])
            print("  over three a second:", ", ".join(
                f"{args.start + a / FPS:.1f}-{args.start + b / FPS + 1:.1f} s ({pairs[a:b + 1].max():.1f})" for a, b in spans))
    if args.even:
        even_out(luminance, np.maximum(*flashes), round(args.start * FPS))


if __name__ == "__main__":
    main()
