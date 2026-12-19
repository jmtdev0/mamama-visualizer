"""A warning before the video: flashing lights and a spinning camera.

Usage: python warning.py VIDEO      writes VIDEO_warning.mp4: seven seconds of warning, then the video. Its frames are
                                   copied as they are, not encoded again, and the song starts seven seconds later.
       python warning.py --still    saves the card as output/warning.png, to look at it
"""

import argparse
import json
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

import config

SECONDS, FADE = 7.0, 0.5
ITEMS = [("Flashing lights.", "This video may trigger seizures in people with photosensitive epilepsy."),
         ("Spinning camera.", "Some moments may cause dizziness or motion sickness.")]
YELLOW, WHITE, GREY, INK = (255, 196, 0), (255, 255, 255), (200, 204, 214), (14, 14, 14)
CANVAS = 7680                                 # the card is drawn this wide and then reduced: smooth edges


def wrap(draw, text, font, width):
    lines, line = [], ""
    for word in text.split():
        test = f"{line} {word}".strip()
        if line and draw.textlength(test, font=font) > width:
            lines.append(line)
            line = word
        else:
            line = test
    return lines + [line]


def sign(draw, left, bottom, height):
    """Warning sign: a triangle with round corners and an exclamation mark, drawn with shapes."""
    width = height * 2 / 3 ** 0.5
    r = 0.13 * height                                         # radius of the corners
    apex, low_left, low_right = (left + width / 2, bottom - height), (left, bottom), (left + width, bottom)
    centre = np.mean([apex, low_left, low_right], axis=0)
    # The triangle shrunk by the radius, then grown back with round joints
    inner = [tuple(centre + (np.array(p) - centre) * (1 - 2 * r / height * 1.5)) for p in (apex, low_right, low_left)]
    draw.polygon(inner, fill=YELLOW)
    for a, b in zip(inner, inner[1:] + inner[:1]):
        draw.line([a, b], fill=YELLOW, width=round(2 * r))
    for x, y in inner:
        draw.ellipse((x - r, y - r, x + r, y + r), fill=YELLOW)
    x = left + width / 2
    top, end, wide, narrow = bottom - 0.64 * height, bottom - 0.37 * height, 0.078 * height, 0.056 * height
    draw.polygon([(x - wide, top), (x + wide, top), (x + narrow, end), (x - narrow, end)], fill=INK)
    draw.ellipse((x - wide, top - wide, x + wide, top + wide), fill=INK)
    draw.ellipse((x - narrow, end - narrow, x + narrow, end + narrow), fill=INK)
    dot = 0.08 * height
    draw.ellipse((x - dot, bottom - 0.2 * height - dot, x + dot, bottom - 0.2 * height + dot), fill=INK)


def card(width, height):
    """The warning at full brightness, as an RGB array of the size of the video."""
    k = CANVAS / 1920
    big = Image.new("RGB", (CANVAS, round(CANVAS * height / width)), (0, 0, 0))
    draw = ImageDraw.Draw(big)
    title, lead, body = (ImageFont.truetype(config.FONT, round(s * k)) for s in (84, 46, 40))
    column = 1180 * k
    blocks = [(head, wrap(draw, text, body, column - 40 * k)) for head, text in ITEMS]
    total = (150 + sum(70 + 56 * len(lines) + 34 for _, lines in blocks)) * k
    left, top = (big.width - column) / 2, (big.height - total) / 2
    # The title sits on a baseline; the sign is a bit taller than its capitals and centred on them
    baseline = top + 76 * k
    capitals = -title.getbbox("W", anchor="ls")[1]
    size = 1.55 * capitals
    sign(draw, left, baseline - capitals / 2 + 0.42 * size, size)
    draw.text((left + size * 2 / 3 ** 0.5 + 26 * k, baseline), "WARNING", font=title, fill=YELLOW, anchor="ls")
    y = top + 150 * k
    for head, lines in blocks:
        draw.text((left, y), head, font=lead, fill=WHITE)
        y += 70 * k
        for line in lines:
            draw.text((left, y), line, font=body, fill=GREY)
            y += 56 * k
        y += 34 * k
    return np.asarray(big.resize((width, height), Image.LANCZOS))


def probe(path):
    ffprobe = Path(config.FFMPEG).with_name(Path(config.FFMPEG).name.replace("ffmpeg", "ffprobe"))
    out = subprocess.run([str(ffprobe), "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate",
                          "-of", "json", str(path)], capture_output=True, check=True, text=True).stdout
    stream = json.loads(out)["streams"][0]
    return stream["width"], stream["height"], stream["r_frame_rate"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("video", nargs="?")
    parser.add_argument("--still", action="store_true")
    args = parser.parse_args()
    config.OUTPUT_DIR.mkdir(exist_ok=True)
    if args.still:
        Image.fromarray(card(config.WIDTH, config.HEIGHT)).save(config.OUTPUT_DIR / "warning.png")
        return
    video = Path(args.video)
    width, height, rate = probe(video)
    if rate != f"{config.FPS}/1":
        raise SystemExit(f"{video} runs at {rate} frames a second, not {config.FPS}")
    face = card(width, height).astype(np.float32)
    clip, playlist = video.with_name(video.stem + "_card.mp4"), video.with_name(video.stem + "_parts.txt")
    encoder = subprocess.Popen(
        [config.FFMPEG, "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{width}x{height}",
         "-r", str(config.FPS), "-i", "-", "-vf", config.PICTURE, *config.encoder(), "-tag:v", "hvc1", str(clip)],
        stdin=subprocess.PIPE)
    frames = round(SECONDS * config.FPS)
    for i in range(frames):
        t = (i + 0.5) / config.FPS
        light = np.clip(min(t, SECONDS - t) / FADE, 0, 1)
        encoder.stdin.write((face * light * light * (3 - 2 * light)).round().astype(np.uint8).tobytes())
    encoder.stdin.close()
    if encoder.wait():
        raise SystemExit("ffmpeg failed with the card")
    playlist.write_text(f"file '{clip.resolve().as_posix()}'\nfile '{video.resolve().as_posix()}'\n", encoding="utf-8")
    result = video.with_name(video.stem + "_warning.mp4")
    subprocess.run(
        [config.FFMPEG, "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(playlist), "-i", str(config.MUSIC_FILE),
         "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-tag:v", "hvc1", "-af", f"adelay={round(SECONDS * 1000)}:all=1,apad",
         "-c:a", "aac", "-b:a", "256k", "-shortest", "-movflags", "+faststart", str(result)], check=True)
    clip.unlink()
    playlist.unlink()
    print(result)


if __name__ == "__main__":
    main()
