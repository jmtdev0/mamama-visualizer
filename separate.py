"""Split the track into drums, bass, other and vocals with Demucs."""

import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf
import torch
from demucs.apply import apply_model
from demucs.pretrained import get_model

import config


def load_track():
    """Decode the track to float32 stereo, shape (2, samples)."""
    raw = subprocess.run(
        [config.FFMPEG, "-v", "error", "-i", str(config.MUSIC_FILE), "-ac", "2",
         "-ar", str(config.SAMPLE_RATE), "-f", "f32le", "-"],
        capture_output=True, check=True,
    ).stdout
    return np.frombuffer(raw, dtype=np.float32).reshape(-1, 2).T.copy()


def main():
    if not Path(config.MUSIC_FILE).exists():
        raise SystemExit(f"The song is missing: {config.MUSIC_FILE} (the README says where to put it)")
    config.STEMS_DIR.mkdir(exist_ok=True)
    audio = load_track()
    model = get_model("htdemucs_ft").eval()
    mix = torch.from_numpy(audio)
    mean, std = mix.mean(), mix.std()
    device = "cuda" if torch.cuda.is_available() else "cpu"
    with torch.no_grad():
        stems = apply_model(model, ((mix - mean) / std)[None], device=device,
                            shifts=2, overlap=0.25, progress=False)[0]
    stems = (stems * std + mean).cpu().numpy()
    for name, stem in zip(model.sources, stems):
        sf.write(config.STEMS_DIR / f"{name}.wav", stem.T, config.SAMPLE_RATE,
                 subtype="FLOAT")
        print(f"{name}: rms {np.sqrt((stem ** 2).mean()):.4f}")


if __name__ == "__main__":
    main()
