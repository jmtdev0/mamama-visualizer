# Mamama

A three-minute flight through an endless tunnel of balls that plays every sound of
["Mamama"](https://soundcloud.com/djtimmypizza/mamama), by DJ Timmy Pizza. **[Watch it on YouTube](https://www.youtube.com/watch?v=r7lzCviVgSQ)**, in 4K.

The code in this repository draws everything on screen: no footage, no AI-generated images and no downloaded 3D models.
Only the song and the typeface, Arial Black, come from outside.

It was made in three days of conversation. jmtdev0 had the ideas and the good ear, GPT-6.3 Astra
[listened to the song](#what-astra-heard), and Claude Opus 5.5 wrote the code. The whole chat is here,
[in English](docs/chat.md) and [in the original Spanish](docs/chat.es.md).

![Sixteen frames of the video, each one with a different world made of balls](docs/images/worlds.jpg)

<sub>In order: the ball pit, bingo, the pot at 51 degrees, bubbles, a corkscrew, the crowd of eyes, the cat, the taco
race, the glutton, the disco, pizza planet, the spiral, the robot, rainbow cubes, the drawing, and the duck at the wheel
of the taco.</sub>

> **Photosensitivity:** the video moves fast, spins and has strong colours from start to finish. It stays at three
> flashes a second or fewer, but that comes from a home-made test (`check_flash.py`), not from a certified one. The video
> opens with seven seconds of warning about flashing lights and the spinning camera.

Times on this page are those of the song: in the video they come seven seconds later, after the warning.

## What plays what

| Sound | What it moves |
|---|---|
| Kick, 510 hits | A wave runs down the tunnel and throws the balls off the wall. In the fast parts it carries a ring of light, and the balls change shape and colour as it passes. From 1:50 on it also pushes the camera |
| Snare | The cat: between 1:28 and 1:38, one slap for each hit and two for the double ones |
| Bass, 575 hits | A giant ball swells, changes shape and shoves the ones around it |
| Melody, 1,807 notes | Each note lights the ball that sits at its pitch on the screen and turns it into a star, a cube, an octahedron or a blob |
| Hi-hats, 405 hits | Handfuls of balls light up, and the popcorn pops |
| Voices | The crowd of eyes blinks with the squeaky one at 1:17, and the mouth of the robot at 2:23 is the waveform of the other |
| The noise that rises from 0:40 | A thermometer climbs from 44 to 100 degrees while a wooden spoon stirs the balls |

## What Astra heard

Claude cannot hear, so the first thing jmtdev0 asked for was a model that can. GPT-6.3 Astra, by OpenAI, takes audio
natively: the song reaches it as sound, not as text or as a list of measurements. It listened to the whole track through
the Codex CLI, with orders to judge only by ear and to say so if it could not hear.

It described drum and bass and jungle with breakcore, chiptune and hardcore in it, at about 174 BPM, that "sounds like an
arcade machine being pushed beyond its operating limits". Its map of the song became the map of the video:

| Moment | What Astra heard | What happens in the video |
|---|---|---|
| 0:55.2 | The wait before the first drop. It suggests "a brief blackout" | The countdown reaches zero on dark balls, and everything blows up |
| 1:17.2 | A comic interruption with a tiny voice, "almost laughing or talking" | Thousands of eyes look at the camera and blink with it |
| 2:01.4 | The drums fall away: "floating, flying, falling through space" | Gravity disappears, and the balls become planets |
| 2:23.0 | A robotic voice that seems to say "We are here". It suggests holding a face | The tunnel becomes the face of a robot, and its mouth is the waveform of that voice |
| 2:24.8 | The final drop, the place for "the largest visual reveal" | A flight through worlds inside balls |
| 2:46.0 | A shout that sounds like "Gimme!", good for a visual punchline | The claw of a machine takes the rubber duck |
| 2:56.8 | An abrupt end: cut to black | Black, and two eyes that blink |

Claude then measured the song to put every hit on its frame, and the two agree almost everywhere: of the 23 changes of
section that Astra marked by ear, 19 are within a tenth of a second. The measurements corrected three things:

- The beat comes back from the comic stop at 1:18.3, not at 1:19.0.
- The tempo is not the same to the end: the last drop speeds up from 174 to 180 BPM.
- After the pause at 2:35, the kick is back at 2:35.8. Astra put the return of the groove at 2:37.5, and the video was
  just as late until jmtdev0 noticed.

Two days later Astra listened again, to find a sound that jmtdev0 could hum but not name: "as if you hit a metal panel".
It said, with 85% confidence, that it was a metallic snare on top of some of the kicks. The separated drums agreed, and
since then the cat plays it.

Its complete analysis is in [docs/astra.md](docs/astra.md), with the briefs it received and every time compared with the
measured one.

## How it was made

| Day | What happened |
|---|---|
| 15 December 2026, 22:08 to 23:47 | It starts as a voice call. The first 20 seconds of video are ready 15 minutes after the song comes up, and a draft of the whole song before midnight |
| 16 December, 18:01 to 23:35 | The flight becomes smooth, the taco race arrives, and the second version gets the pot, the corkscrews and a real way out of the race |
| 17 December, 15:57 to 18:32 | The cat learns to play the snare, a shadow that should not be there disappears, and the final renders come out at 1080p and in 4K |

Most of the video comes from a short sentence in the chat (translated from Spanish here):

| What jmtdev0 said | What it became |
|---|---|
| "As if we were inside a ball pit" | 6,200 balls that really collide (9,000 in the end) |
| "Don't let the background of the scene be seen" | The pit turned into an endless tunnel, with balls on every side |
| "Bring in elements I would never expect" | Eyes that blink, a cat, a robot, ducks, and worlds inside balls |
| "It went in intermittent bursts of acceleration" | The hits moved from the camera to the balls. The camera only dances in the finale |
| "A bit of Taco drifting in space would go down really well" | A race like the one on the cover of the track, with its 5/12 and its 347 KPH |
| "Something that has been cooking since 0:40" | The countdown stops at 44, turns into degrees and boils |
| "It's a very abrupt cut" | A glutton eats the taco and then the camera, and the next world is already waiting in its throat |
| "Until 2:38 it seems we don't react to that comeback" | The drawing holds its breath with the music and wakes up with the first kick |
| "As if you hit a metal panel" | It was the snare, and that is how the cat got its job |
| "A sort of little shadow on the left side" | A bug that had been there since the first version: the shadow map was narrower than the picture |

What we learned on the way:

- Claude never saw the video move and never heard the song. It worked with still frames and measurements, so the jerky
  flight, the hits that did not show and the shadow were all found by a person watching.
- A camera that jumps with every kick is exciting for ten seconds and tiring for a minute.
- Whatever replaces an effect has to be measured. When the camera stopped jumping, the kicks vanished from the cat's
  section, although the code still had five effects for them.
- A change of section needs a reason inside the picture: water that boils over, a mouth that closes, a drawing that
  holds its breath.
- To find a defect that never moves, average the frames: everything else blurs away.

## Conditions

### The models

| | |
|---|---|
| Code | Claude Opus 5.5 in Claude Code (the Code tab of the Claude desktop app) |
| Reasoning effort | Medium for the first 20 seconds of video, max from there on |
| Conversation | 47 messages from jmtdev0, 8 of them spoken, over about nine hours of work in three days, renders included |
| Output | About 900,000 tokens, reasoning included, and 542 tool calls |
| Listening | GPT-6.3 Astra through the Codex CLI, at medium effort, twice: [what it heard](#what-astra-heard) |
| Instruments | Demucs (`htdemucs_ft`) separates drums, bass, voices and the rest |

### The render

| | Draft | Preview | 1080p | 4K |
|---|---|---|---|---|
| Picture | 640×360 | 1280×720 | 1920×1080 | 3840×2160 |
| Drawn at | 800×450 | 1280×720 | 2400×1350 | 4800×2700 |
| Sub-frames in each frame | 8 | 12 | 28 | 28 |
| Whole video | 6 min | 7 min, two halves at once | 23 min 30 s | 57 min |
| Graphics card | | | about 165 W | about 205 W, 62 °C, 2 GB of memory |
| File | | | 360 MB | 715 MB |

- **Computer:** NVIDIA GeForce RTX 5070 (12 GB, driver 610.88), AMD Ryzen 5 7600X, 64 GB of RAM, Windows 11, Python 3.13
  and FFmpeg 7.1.1.
- **Video:** 2:59 at 60 frames a second, 10,722 frames, after 7 seconds of warning. HEVC through NVENC (preset p7,
  constant quality 19, two passes), BT.709, and the sound in AAC at 256 kb/s.
- **Each frame** is the average of 28 complete pictures, each with a slightly different instant, lens point and pixel
  offset. Motion blur, depth of field, soft shadows and smooth edges all come from there.
- **Physics:** 9,000 balls and 7 giant ones, 240 steps a second, about four minutes on the processor. Its result takes
  3 GB of disk.
- **Checks on both final files:** they decode without errors, the sound is not shifted, the hits show on their frame or
  the next one, and the home-made test finds no second with more than three flashes, of brightness or of saturated red.
  The two were also compared with each other frame by frame.

## How it works

| File | What it does |
|---|---|
| `separate.py` | Splits the song into instruments with Demucs |
| `analyze.py` | Finds every kick, bass hit, hi-hat, note and voice, with its time and strength |
| `scene.py` | The score: sections, tempo (174 BPM, and 180 in the last drop), tunnel and camera |
| `simulate.py` | The physics: a tunnel without end whose gravity pulls outwards, compiled with Numba |
| `sculpt.py`, `guests.py`, `race.py` | The figures, sculpted as signed distance fields and turned into triangles, and what each one does |
| `worlds.py` | How every section looks: the skin, shape and colour of each ball, and the lights |
| `shaders.py`, `render.py` | The OpenGL renderer: 11 shapes and 28 skins for the balls, painted with formulas (only the numbers come from a typeface) |
| `check_sync.py`, `check_flash.py` | Does the picture move with the music? Does it flash too much? |
| `warning.py` | The warning card, put in front of the finished video without encoding it again |
| `config.py` | Paths and sizes |

## Run it

You need Python 3.13, [FFmpeg](https://ffmpeg.org) on the PATH, a graphics card with OpenGL 4.3 and about 5 GB of disk. The
song is not in the repository: put your copy in the folder as `mamama.m4a`.

```
git clone https://github.com/jmtdev0/mamama-visualizer
cd mamama-visualizer
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

On Windows this brings PyTorch without CUDA. It works, but `separate.py` takes several minutes; `requirements.txt` says
how to install the other one first.

If something is different on your computer, write it in a `local.py` next to `config.py`:

```python
MUSIC_FILE = "D:/Music/mamama.m4a"
FFMPEG = "C:/ffmpeg/bin/ffmpeg.exe"
FONT = "/usr/share/fonts/truetype/msttcorefonts/Arial_Black.ttf"    # outside Windows
ENCODER = "libx265"                                                 # without an NVIDIA card
```

Then, in this order:

| Command | Time here |
|---|---|
| `python separate.py` | 30 s with CUDA |
| `python analyze.py` | 20 s |
| `python guests.py` | 1 min |
| `python simulate.py` | 4 min |
| `python render.py --draft --name draft` | 6 min |
| `python check_flash.py output/draft.mp4 --even` | 10 s |
| The last two again, until the test finds nothing over three | one or two rounds |
| `python render.py --name mamama` (add `--uhd` for 4K) | 23 min 30 s (57 min) |
| `python warning.py output/mamama.mp4` | 20 s (1 min for 4K) |

> **The first draft is not safe for photosensitive people.** Until it is corrected, the picture can flash seven times a
> second.

The last step writes `output/mamama_warning.mp4`: the card, then the video with its frames copied as they are, and the
song seven seconds later. `python warning.py --still` saves the card as a picture.

To try a moment without drawing the whole video, `python render.py --stills 41 58.8 95.8` saves pictures of those
seconds, and `--start 88 --end 98` draws only that part.

Every run is a little different. Demucs works with random shifts, so a few hits change (507 kicks instead of 510 in the
last test), and from there every ball ends up somewhere else. The worlds, the camera and the timing stay the same, but
the correction of the flashes only fits the run it was measured on: that is why it is not in the repository.
`check_flash.py --even` writes it in `work/exposure.npy`, and the renderer reads it from there. In a test from a clean
copy, one round brought the last sprint down from 7.5 flashes a second to 3.

## License

MIT, see [LICENSE](LICENSE).

It does not cover the song. "Mamama" belongs to DJ Timmy Pizza, all rights reserved. Neither the song nor anything taken
from it, such as the separated instruments or the list of notes, is in this repository.
