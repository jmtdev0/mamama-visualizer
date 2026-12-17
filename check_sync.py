"""Does the picture move when the music does? Frame differences around the hits, per section.

Usage: python check_sync.py VIDEO      (the whole song)
"""

import subprocess
import sys

import numpy as np

import config
import scene


def frames(path):
    """The video in small, as floats."""
    raw = subprocess.run([config.FFMPEG, "-v", "error", "-i", path, "-vf", "scale=160:90:flags=area", "-pix_fmt", "rgb24",
                          "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, 90, 160, 3).astype(np.float32)


def sound(path):
    raw = subprocess.run([config.FFMPEG, "-v", "error", "-i", path, "-ac", "1", "-ar", "8000", "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32)


def main():
    video = sys.argv[1]
    v = frames(video)
    print("frames", len(v), "of", round(scene.VIDEO_END * 60))
    change = np.r_[0, np.abs(np.diff(v, axis=0)).mean((1, 2, 3))]
    jerk = np.r_[0, np.maximum(0, np.diff(change))]            # sudden starts of movement
    events = scene.load_events()
    names = sorted(scene.T, key=scene.T.get)
    print(f"{'section':10s} {'kicks':>5s}  sudden change at frame offsets -3..+4 from each kick")
    for a, b in zip(names, names[1:] + [None]):
        lo, hi = scene.T[a], scene.T[b] if b else scene.VIDEO_END
        hits = np.array([k[0] for k in events["kick"] if lo + 0.05 < k[0] < hi - 0.1])
        if len(hits) < 4:
            continue
        f = np.floor(hits * 60).astype(int)
        row = [float(np.mean(jerk[np.clip(f + o, 0, len(jerk) - 1)])) for o in range(-3, 5)]
        print(f"{a:10s} {len(hits):5d}  " + " ".join(f"{x:5.2f}" for x in row) + f"   peak at {int(np.argmax(row)) - 3:+d}")
    still = [round(i / 60, 2) for i in range(5, len(change) - 5) if change[i - 2:i + 3].max() < 0.02]
    print("frozen moments:", still[:3], "...", still[-3:] if still else "", len(still))
    dark = v.max(3).mean((1, 2)) < 3
    print("black frames at:", sorted({round(float(i) / 60, 2) for i in np.flatnonzero(dark)})[:12], "total", int(dark.sum()))
    big = np.argsort(-change)[:25]
    print("biggest jumps:", sorted(round(float(i) / 60, 2) for i in big))

    a, b = sound(video), sound(str(config.MUSIC_FILE))
    n = min(len(a), len(b))
    c = np.fft.irfft(np.fft.rfft(a[:n], 2 * n) * np.conj(np.fft.rfft(b[:n], 2 * n)))
    k = int(c.argmax())
    print("audio shift:", (k - 2 * n if k > n else k) / 8, "ms; lengths", len(a) / 8000, len(b) / 8000)


if __name__ == "__main__":
    main()
