"""Turn the stems into events (kicks, snares, hats, bass hits, notes, voices) and envelopes.

Every time is in seconds from the start of the track. Output: work/events.json and
work/envelopes.npz (one value per video frame).
"""

import json

import librosa
import numpy as np
import soundfile as sf
from scipy.ndimage import maximum_filter1d, median_filter, uniform_filter1d
from scipy.signal import butter, sosfiltfilt

import config

SR = config.SAMPLE_RATE
HOP = 128          # 2.9 ms
N_FFT = 1024


def load(name):
    audio, sr = sf.read(config.STEMS_DIR / f"{name}.wav", dtype="float32")
    assert sr == SR
    return audio.mean(axis=1)


def band(x, low, high):
    if low is None:
        sos = butter(4, high, "lowpass", fs=SR, output="sos")
    elif high is None:
        sos = butter(4, low, "highpass", fs=SR, output="sos")
    else:
        sos = butter(4, (low, high), "bandpass", fs=SR, output="sos")
    return sosfiltfilt(sos, x).astype(np.float32)


def flux(x, low, high):
    """Log-spectral flux inside a frequency band, one value per hop."""
    spec = np.abs(librosa.stft(x, n_fft=N_FFT, hop_length=HOP))
    freqs = librosa.fft_frequencies(sr=SR, n_fft=N_FFT)
    mag = np.log1p(30 * spec[(freqs >= low) & (freqs < high)])
    lag = 3
    diff = np.maximum(0, mag[:, lag:] - maximum_filter1d(mag, 3, axis=0)[:, :-lag])
    return np.concatenate([np.zeros(lag), diff.mean(axis=0)])


def pick(novelty, min_gap, ratio, floor):
    """Peaks that stand out from their surroundings. Returns times and strengths 0-1."""
    ref = np.percentile(novelty, 99.5)
    nov = novelty / ref
    gap = max(1, int(min_gap * SR / HOP))
    local = median_filter(nov, int(0.5 * SR / HOP) | 1)
    is_peak = (nov == maximum_filter1d(nov, 2 * gap + 1)) & (nov > local * ratio + floor)
    idx = np.flatnonzero(is_peak)
    return idx * HOP / SR, np.clip(nov[idx], 0, 1)


def refine(x, times, before=0.015, after=0.020):
    """Move each onset to the steepest rise of the waveform's short-time energy."""
    win = int(0.002 * SR)
    energy = np.sqrt(uniform_filter1d(x ** 2, win) + 1e-12)
    out = []
    for t in times:
        a, b = max(0, int((t - before) * SR)), min(len(x), int((t + after) * SR))
        seg = energy[a:b]
        if len(seg) < 2 * win:
            out.append(t)
            continue
        rise = seg[win:] - seg[:-win]
        out.append((a + int(np.argmax(rise)) + win / 2) / SR)
    return np.array(out)


def peak_level(x, times, length=0.04):
    n = int(length * SR)
    return np.array([np.sqrt((x[int(t * SR):int(t * SR) + n] ** 2).mean() + 1e-12) for t in times])


def detect_drums(drums):
    """One list per drum: an onset counts for every band that it really moves.

    The kick is a hardstyle one: each hit starts at 120-250 Hz and dives below 60 Hz in
    about three sixteenths, so its attack is looked for there and not in the sub-bass.
    """
    onset_t, _ = pick(flux(drums, 30, 16000), 0.035, 1.25, 0.06)
    onset_t = refine(drums, onset_t)
    bands = {"kick": band(drums, 120, 250), "hat": band(drums, 7000, None)}
    n = int(0.045 * SR)
    levels = {}
    for name, x in bands.items():
        now = peak_level(x, onset_t)
        prev = np.array([np.sqrt((x[max(0, int(t * SR) - n // 2):max(1, int(t * SR) - 60)] ** 2).mean()
                                 + 1e-12) for t in onset_t])
        ref = np.percentile(now, 95)
        levels[name] = (np.clip(now / ref, 0, 1), now / (prev + 0.02 * ref))
    events = {"kick": [], "hat": []}
    for i, t in enumerate(onset_t):
        for name, (strength, jump) in levels.items():
            minimum = {"kick": 0.45, "hat": 0.15}[name]
            if strength[i] > minimum and jump[i] > 1.4:
                events[name].append((float(t), float(strength[i])))
    return events


def detect_bass(bass):
    t, s = pick(flux(bass, 30, 1200), 0.07, 1.4, 0.10)
    t = refine(bass, t)
    level = peak_level(bass, t, 0.08)
    level = level / np.percentile(level, 95)
    return [(float(a), float(min(1, b))) for a, b in zip(t, level) if b > 0.2]


def detect_notes(other):
    """Synth notes with their pitch (MIDI): onsets plus the strongest harmonic series."""
    t, s = pick(flux(other, 200, 12000), 0.045, 1.2, 0.05)
    t = refine(other, t)
    hop = 256
    low, bins = 48, 60
    cqt = np.abs(librosa.cqt(other, sr=SR, hop_length=hop, fmin=librosa.midi_to_hz(low),
                             n_bins=bins, bins_per_octave=12))
    salience = cqt.copy()
    for harmonic, weight in ((12, 0.6), (19, 0.4), (24, 0.3)):
        salience[:-harmonic] += weight * cqt[harmonic:]
    level = peak_level(other, t, 0.05)
    level = level / np.percentile(level, 95)
    notes = []
    for a, b in zip(t, level):
        if b < 0.12:
            continue
        i = int((a + 0.012) * SR / hop)
        column = salience[:, i:i + 8].mean(axis=1)
        if column.size and np.isfinite(column).all():
            notes.append((float(a), float(min(1, b)), int(low + column.argmax())))
    return notes


def detect_vocals(vocals):
    t, s = pick(flux(vocals, 150, 8000), 0.08, 1.5, 0.15)
    t = refine(vocals, t)
    level = peak_level(vocals, t, 0.08)
    level = level / np.percentile(level, 98)
    return [(float(a), float(min(1, b))) for a, b in zip(t, level) if b > 0.3]


def envelope(x, n_frames, attack=0.004, release=0.09):
    """Peak follower sampled at the video frame rate, 0-1."""
    step = 64
    rms = np.sqrt(uniform_filter1d(x ** 2, 2 * step)[::step])
    up, down = np.exp(-step / SR / attack), np.exp(-step / SR / release)
    out, value = np.empty_like(rms), 0.0
    for i, r in enumerate(rms):
        k = up if r > value else down
        value = k * value + (1 - k) * r
        out[i] = value
    out /= np.percentile(out, 99.5)
    frames = np.arange(n_frames) / config.FPS
    return np.interp(frames, np.arange(len(out)) * step / SR, np.clip(out, 0, 1.2)).astype(np.float32)


def fit_grid(events, low=172.0, high=176.0):
    """Tempo and phase whose sixteenth-note grid best holds the strong drum hits."""
    t = np.array([e[0] for e in events["kick"]])
    w = np.array([e[1] for e in events["kick"]])
    best = (-1, 0, 0)
    for bpm in np.arange(low, high, 0.005):
        step = 60 / bpm / 4
        z = (w * np.exp(2j * np.pi * t / step)).sum() / w.sum()
        if abs(z) > best[0]:
            best = (abs(z), bpm, (np.angle(z) / (2 * np.pi) * step) % step)
    return best


def main():
    config.WORK_DIR.mkdir(exist_ok=True)
    stems = {name: load(name) for name in config.STEM_NAMES}
    duration = len(stems["drums"]) / SR
    n_frames = int(np.ceil(duration * config.FPS))

    events = detect_drums(stems["drums"])
    events["bass"] = detect_bass(stems["bass"])
    events["note"] = detect_notes(stems["other"])
    events["vocal"] = detect_vocals(stems["vocals"])
    fit, bpm, phase = fit_grid(events)
    print(f"duration {duration:.3f} s, {n_frames} frames; "
          f"grid {bpm:.3f} BPM, phase {phase * 1000:.1f} ms, fit {fit:.2f}")
    for name, items in events.items():
        print(f"{name}: {len(items)}")

    np.savez(config.WORK_DIR / "envelopes.npz",
             **{name: envelope(x, n_frames) for name, x in stems.items()},
             sub=envelope(band(stems["bass"], None, 120), n_frames),
             full=envelope(sum(stems.values()), n_frames, release=0.3))
    (config.WORK_DIR / "events.json").write_text(json.dumps(
        {"duration": duration, "frames": n_frames, "bpm": bpm, "phase": phase, "events": events}))

    print("\nevents per 4 s:  " + "  ".join(f"{k:>5}" for k in events))
    for start in range(0, int(duration) + 1, 4):
        counts = [sum(start <= e[0] < start + 4 for e in v) for v in events.values()]
        print(f"{start // 60}:{start % 60:02d}             " + "  ".join(f"{c:>5}" for c in counts))


if __name__ == "__main__":
    main()
