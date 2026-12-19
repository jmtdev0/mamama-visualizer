"""Settings for Mamama: a ball pit that plays every sound of the track."""

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
WORK_DIR = BASE_DIR / "work"
STEMS_DIR = BASE_DIR / "stems"
OUTPUT_DIR = BASE_DIR / "output"

MUSIC_FILE = BASE_DIR / "mamama.m4a"          # not in the repository: the song belongs to its author
FFMPEG = "ffmpeg"
FONT = "C:/Windows/Fonts/ariblk.ttf"          # Arial Black, for the numbers and the scoreboard
ENCODER = "hevc_nvenc"                        # "libx265" if there is no NVIDIA graphics card

# Colours of the encoded picture, and the encoder's settings: the same for the video and for its warning
PICTURE = ("scale=out_color_matrix=bt709:out_range=tv,format=yuv420p,"
           "setparams=range=tv:colorspace=bt709:color_primaries=bt709:color_trc=bt709")


def encoder(quick=False):
    if ENCODER == "hevc_nvenc":
        speed = ("-preset", "p4", "-cq", "24") if quick else ("-preset", "p7", "-cq", "19", "-multipass", "fullres")
        return ["-c:v", ENCODER, "-rc", "vbr", *speed, "-b:v", "0"]
    return ["-c:v", ENCODER, "-preset", "fast" if quick else "medium", "-crf", "24" if quick else "18"]


SAMPLE_RATE = 44100
WIDTH, HEIGHT, FPS = 1920, 1080, 60

STEM_NAMES = ("drums", "bass", "other", "vocals")

try:                                          # local.py, out of git: the same names with the values of your computer
    from local import *
except ModuleNotFoundError:
    pass
