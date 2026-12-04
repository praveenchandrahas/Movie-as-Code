# Movie as Code

![Movie as Code: you direct, an AI writes the Blender code, one timeline makes one continuous shot, and the film comes out in HDR10](docs/img/header.png)

Make short cinematic films by directing an AI that writes Blender code: one timeline, hidden-join long takes, HDR10,
and a cost-capped GPU render. Every frame is built, not generated.

You are the director. You say what the film is, look at stills and drafts, and approve each step. An AI coding
assistant (Claude Code, or any agent that can run Python) writes the scenes as Python for Blender, renders them,
assembles the film and runs the checks. This repository holds what every such film needs, a playbook for working
that way, and an example film.

**Status: v0.1, new (December 2026).** The core was taken out of two films made this way for a home theatre
([Wavefront film I and film II, "One Drop"](#showreel)); the kit itself has been used for its own example film only.
See [What has been checked](#what-has-been-checked).

## What it makes

The example film, *Through* (24 s, [`films/example`](films/example)): a glide over cloud at sunrise, a dive into a
cloud, out of its base over the sea, and the title. Two rendered scenes, joined inside the cloud, so it plays as one
continuous shot.

| Above the cloud (3 s) | Inside the cloud: the hidden join (12.25 s) |
|---|---|
| ![above the clouds at sunrise](docs/img/example-above.jpg) | ![inside the cloud, where the two scenes are crossfaded](docs/img/example-join.jpg) |
| **Out of the cloud base (16 s)** | **The title (20.5 s)** |
| ![below the cloud over the sea](docs/img/example-below.jpg) | ![the title over the sea](docs/img/example-title.jpg) |

*Single frames rendered at 640 x 360 with 24 samples on a laptop CPU, shown in SDR. The final film is HDR10.*

### Showreel

The two films this kit was extracted from live in the
[Software-Defined-Home-Theatre](https://github.com/praveenchandrahas/Software-Defined-Home-Theatre) repository:
film I (an intro with test patterns, object sound and a voice-over) in `intro/`, and film II, *One Drop*, a 109 s
single continuous shot following one water drop from a home theatre through a storm, a river gorge and the sea to the
edge of space and back, in `film2/`. They use Blender 5.3 and their own copies of these tools.

**Film II, *Wavefront: One Drop*, the final render** (109 s; a 360p stereo preview, with sound):

https://github.com/user-attachments/assets/84b20d0e-5b57-4735-9e46-3fed4b1694af

| The room (10 s) | Rising into the storm (26 s) | The fall (41 s) | The gorge (52 s) |
|---|---|---|---|
| ![the drop in a wireframe room](docs/img/film2-room.jpg) | ![the drop rising through rain](docs/img/film2-storm.jpg) | ![falling towards a river through farmland](docs/img/film2-fall.jpg) | ![flying down a sandstone gorge above the river](docs/img/film2-gorge.jpg) |
| **The sea (62 s)** | **Edge of space (79 s)** | **Home (91 s)** | **Title (104 s)** |
| ![the sea at sunset under broken cloud](docs/img/film2-sea.jpg) | ![the curve of the Earth at the edge of space](docs/img/film2-space.jpg) | ![the drop landing, with rings spreading](docs/img/film2-landing.jpg) | ![the WAVEFRONT title](docs/img/film2-title.jpg) |

*Frames from the final 1920 x 1080 render (Cycles at 192 samples, Eevee for the room and the landing), shown in SDR
and scaled down. The film was rendered in about 7.5 hours on one rented RTX 4090 for about US$2.94. The full-quality
HDR10 and SDR files, with the 8-channel 5.1.2 mix, are in the
[film II release](https://github.com/praveenchandrahas/SDHT-Cinematic-Demos/releases/tag/film2-v1).*

## Why build a film instead of generating one

- **Every value is chosen, not guessed.** Timing to the frame, light in nits, exact colours, sound locked to picture.
  A generative video model gives you something that looks right; this gives you something that is right, which
  matters for test patterns, demo reels and anything that must sync.
- **Long continuous shots.** One camera path runs through every scene; where the world changes, the camera is inside
  something that fills the frame and the two scenes are crossfaded there. This is the old hidden-cut trick (*Rope*,
  *Birdman*, *1917*). It works because every scene renders from the same camera path; generated clips each invent
  their own camera, and joining them seamlessly is exactly what they are bad at.
- **The film is source code.** Anyone can rebuild it, re-time it, change a line and render again. Its licence is clear.
- **It is cheap.** Drafts render on free CI runners or a laptop. Film II's final 1080p render took about 7.5 hours on
  one rented RTX 4090 and cost about US$2.94 (US$3.25 with the GPU tests), under a cap of US$6.50.

Where it loses: **photoreal imagery.** Procedural Earth, farmland and clouds took many rounds in film II and still
read as CG in places. If you want 20 beautiful photoreal seconds and do not care about exact values or continuity,
a generative model will get there with less effort.

## How it works

```
films/NAME/film.py      TL = Timeline(...)     every scene, event, chapter and fade: the one clock
films/NAME/scenes/*.py  build(sc, ctx)         each scene in Blender Python, reading its times from TL
films/NAME/sound.py     mix(tl, layout)        the soundtrack from the same events (or bring a music file)
        |
        v
python -m movie_as_code.render   ->  EXR frames, scene-linear light (1.0 = 100 nits)
python -m movie_as_code.sound    ->  24-bit WAV, stereo, 5.1, or 5.1.2 (8-ch pre-panned/pre-phased)
python -m movie_as_code.assemble ->  HDR10 MKV (SDR with --sdr), chapters, and a report:
                                     missing frames, flashes, how visible each hidden join is, peak light
```

## The playbook

Each stage ends in a **gate**: the director approves in their own words before the next one starts.
[`AGENTS.md`](AGENTS.md) gives the assistant the same rules.

1. **Brief.** Length, aspect, where it will be shown (an HDR screen or SDR), the sound you want (synthesised,
   recorded, music, a voice), a spending cap, and what the film is for.
2. **Story and timeline.** A one-line idea, then a timed list of scenes written straight into `film.py`. Cuts, or one
   continuous shot? For one shot, plan every join: what fills the frame in both scenes, and an overlap of about half a
   second. A story that moves *through* things (cloud, spray, haze, darkness) hides joins best.
3. **Animatic.** Low-resolution drafts of every scene with placeholder looks. Look at contact sheets and a draft
   video, not code.
4. **Look development,** scene by scene. Expect several rounds for anything photoreal. Outside material (stock
   footage, recordings, fonts) only with a licence that allows it, listed in a manifest.
5. **Sound,** from the same timeline events, so it stays in sync after every re-time.
6. **Cost test, then the final render.** A short test on a rented GPU measures real cost and projects the whole film;
   the final render stops itself at your cap. Keep the EXR frames: re-grading and re-encoding then cost nothing.
7. **Assemble and check,** then watch it on the real screen.

## Quick start

Linux or macOS with Python 3.13 (Blender's `bpy` wheels need it) and ffmpeg built with libx265 and libx264.

```bash
git clone https://github.com/praveenchandrahas/Movie-as-Code && cd Movie-as-Code
python3.13 -m venv .venv && . .venv/bin/activate
pip install -r requirements.txt -r requirements-blender.txt pytest     # bpy is about 400 MB
python -m pytest -q                                                    # no Blender needed for the tests

python -m movie_as_code.film_describe films/example                    # the timeline
python -m movie_as_code.render films/example above --frames 72 --res 640x360 --samples 16 --out frames
python -m movie_as_code.exr still.png frames/above_cycles_0072.exr     # look at it
```

A whole draft of the example on a laptop CPU takes hours (about 30-60 s a frame at 480 x 270 on two cores). On
GitHub the **film** workflow renders it in parallel on free runners and uploads the HDR10 and SDR drafts, contact
sheets and the report (Actions -> film -> Run workflow; it also runs when a film changes).

Assembling by hand:

```bash
python -m movie_as_code.render films/example below --frames all --res 640x360 --samples 16 --out frames   # and "above"
python -m movie_as_code.sound films/example --out mix.wav                  # --layout 5.1 for surround
python -m movie_as_code.assemble films/example --frames frames --audio mix.wav --out cut/through --sdr --width 640
python -m movie_as_code.sheet cut/through-sdr.mkv --out cut                # contact sheets with time stamps
```

## Making your own film

Copy `films/example` to `films/yourfilm` and tell your assistant what you want; `AGENTS.md` tells it how to work.
The pieces:

- **`film.py`**: `TL = Timeline(fps, duration, scenes=[Scene(name, start, end, engine, note)], events={...},
  chapters=[...], fades=[...])`. Scenes that overlap are crossfaded (a hidden join); the timeline refuses three-way
  overlaps, joins shorter than a frame and scenes past the end.
- **`scenes/NAME.py`**: `build(sc, ctx)`. `ctx.t(frame)` gives film time, `ctx.f(time)` the scene's frame,
  `ctx.ev` the events, `ctx.draft` whether this is a draft. A module-level `CYCLES = dict(volume_step=8.0, ...)`
  tunes Cycles for the scene. [`movie_as_code/blender/parts.py`](movie_as_code/blender/parts.py) has a physical sky
  and sun, broken cumulus with a cloud guaranteed where a join happens, open water, rain, a camera path, cards that
  fill the frame, and titles.
- **Sound**: `sound.py` with `mix(tl, layout)` built from [`dsp.py`](movie_as_code/sound/dsp.py) (stereo, 5.1, or
  pre-panned/pre-phased 5.1.2 with 3D VBAP, Haas ITD, all-pass phase cues, Doppler, decorrelated beds, sculpted LFE,
  pads, bells, low hits, reverb, BS.1770 loudness and true peak), or any music file given to `assemble --audio`.
- **Voice-over (optional)**: list `VOICE = [(time, "text")]` in `film.py`, run `scripts/get-voice-model.sh` once and
  `python -m movie_as_code.voice films/yourfilm`. It uses Kokoro-82M, a small open model that runs on the CPU; any
  voice you have the right to use works instead, as long as its WAV files land in `films/yourfilm/vo/`.
- **Output**: HDR10 (PQ, BT.2020, mastered to 1000 nits by default, `--peak` to change) is the default; `--sdr` adds
  a BT.709 file.

## Hybrid workflow & 5.1.2 spatial sound

[`films/horizon`](films/horizon) (*Wavefront: Horizon Rush*, 60 s at 24 fps) extends the pipeline to pair Blender
Cycles precision with photoreal 1080p generative biome shots and discrete 5.1.2 spatial audio:

- **Hybrid anchor & EXR workflow ([`flow_kit.py`](films/horizon/tools/flow_kit.py))**:
  - `anchors`: generates frame-locked mist-veil plates (`01-join-spray.png`..`05-join-cloud.png`) plus `06-join-horizon.png`
    straight from Cycles `finale` so both scenes share exact join imagery.
  - `review`: scores each 1080p take for anchor seam stops/SSIM, Harding-style flashes/s, and optical-flow motion curves
    into [`films/horizon/takes.json`](films/horizon/takes.json) and `motion_curves.json`.
  - `ingest --anchors`: lifts SDR takes into scene-linear EXRs with clamped temporal de-flicker (`temporal_deflicker`)
    and smoothstep mist-veil boundary easing (`apply_join_eases`) so generative biomes (`surf`, `canyon`, `mesa`,
    `dunes`, `glacier`, `clouds`) join seamlessly into the Cycles climax (`finale`, 396 frames).
- **Pre-panned & pre-phased 5.1.2 (`--layout 5.1.2`)**: outputs 8 channels (`FL, FR, C, LFE, TFL, TFR, SL, SR` in 7.1
  FLAC container order for PipeWire / CamillaDSP rigs) with measured room speaker vectors (`SPEAKERS`), `Bus.place3d`
  (3D VBAP, cubic fractional-delay Haas ITD, complementary all-pass phase steering, Doppler), `Bus.decorrelated_bed`,
  `Bus.lfe_sculpt` (30–105 Hz contour), and optical-flow envelope modulation.

![Wavefront: Horizon Rush Gate 5 contact sheet](docs/img/horizon-gate5-sheet.jpg)

*Gate 5 `960 x 540` preview contact sheet (`1.5 s` steps): 6 ingested 1080p Flow biomes joined via softened mist veils into the animatic `finale` placeholder ahead of the Cycles GPU render.*

## The final render on a rented GPU

Drafts belong on CI; finals on a GPU. [`cloud/bootstrap.sh`](cloud/bootstrap.sh) sets up a rented NVIDIA machine
(Vast.ai, as used for film II) and runs either a 15-minute cost test or the final render:

```bash
# in the rented machine's terminal; PRICE is the $/hour the provider shows
curl -fsSL https://raw.githubusercontent.com/praveenchandrahas/Movie-as-Code/main/cloud/bootstrap.sh \
  | bash -s -- test --price PRICE --film films/example --cap 7
```

- **Before spending anything** it checks that a program can really use the GPU (a CUDA context and a 1 GB allocation),
  that there is disk for the frames, and that Blender downloads at 3 MB/s or more: a bad host fails in seconds.
- **The test** renders the hardest frames of every scene (a film names them in `GPU_TEST`), measures how time grows
  with samples, flags a scene that is far slower than the rest, and projects the cost of the whole film.
- **The render** (`render` instead of `test`, with the samples the test recommends) runs in the background, so it
  survives your connection dropping. One Blender process per scene; it resumes where it left off, writes a
  `DONE` file and checksums for each finished scene so you can download it while the next renders, and stops itself
  before your cap. With `--drive REMOTE:PATH` it backs the frames up with rclone as it goes, checks the backup
  against the local files at the end, and then stops its own Vast.ai instance so nobody needs to stay connected.

Destroy the instance afterwards: a stopped one still bills for its disk.

**Proven on film II, not yet with this copy.** This is the method that rendered film II on one RTX 4090 (about 7.5
hours, about US$2.94); this general copy has only been run on a CPU with a tiny test film (render, resume after a
deleted frame, checksums, the cost test), not on a GPU yet.

## What the assembly checks

| Check | Why it is there |
|---|---|
| Missing frames | Stops the assembly (or draws black with `--allow-missing` for a draft) and lists them. |
| Frames from another engine | Left out and counted. Old draft frames mixed into a new cut once gave film II a title half in one look and half in another. |
| Flashes | Harding-style count of flashes per second, over the whole frame and each quarter; more than 3 fails. Light is capped at 10,000 nits first, since a rendered sun disc once faked a flash. |
| Hidden joins | At the middle of each join: how far apart the two scenes are, in stops, and how filled each frame is. Above about 0.75 stops apart, the join will show. |
| Peak light | The 99.9th percentile per frame, against the HDR10 mastering peak. |

## What has been checked

| What | How | Result |
|---|---|---|
| Timeline maths, PQ curve, flash and join checks, 5.1.2 3D VBAP/decorrelation/LFE, `flow_kit` & spatial signature | 31 automated tests (`python -m pytest`) | Pass, locally |
| *Wavefront: Horizon Rush* (`films/horizon`) Gate 3–5 | Gate 3 animatic, Gate 4 Round 2 `finale` stills, 6 ingested 1080p Flow takes (`1,116` EXRs), and Gate 5 `960 x 540` HDR10 + SDR preview with 8-ch 24-bit FLAC; contact sheet inspected | 0 missing frames; joins `0.000–0.101` stops (`joins_ok: true`); `flash_check: pass` (`1.5/s` full, `2.0/s` quarter); GPU `finale` render not yet run |
| Assembly end to end | A synthetic two-scene film assembled to HDR10 and SDR in the tests; HDR10 flags read back with ffprobe | Pass |
| The example film's scenes render | Single frames at 480 x 270 and 640 x 360 on a laptop CPU, looked at | Rendered |
| The example film as a whole | The CI **film** workflow, 2026-12-03: all 576 frames at 384 x 216, 8 samples, 25 parallel jobs (median 12 s a frame), the stereo mix, HDR10 and SDR files; contact sheet looked at | 0 missing frames; join 0.001 stops apart (filled frames, 0.01 stops of spread); flash check pass (at most 2.5 a second in one quarter of the frame, under the limit of 3) |
| HDR10 output on a real HDR screen | Not yet | Not checked |
| The rented-GPU scripts | Film II's originals rendered film II on an RTX 4090; this copy run on a CPU with a tiny two-scene film (render, resume, checksums, cost test) | Not yet run on a GPU |

## Related work

Making films from code with an AI agent is a fast-moving, popular idea; these projects came first or alongside:

- [**cinecode**](https://github.com/sarpstar/cinecode) by Sarp Yıldız (MIT): an agent skill for short films, long
  videos, ads and explainers, rendered from code in headless Chrome with three.js and ffmpeg.
- [**cinecode**](https://github.com/zakariaf/cinecode) by Zakaria Fatahi (MIT): animated films from a screenplay and a
  JSON storyboard, with rigged characters, painted sets, camera work, a composed score and a mix.
- [**Lemo-Opuscar**](https://github.com/lemomo-ai/lemo-opuscar) by Lemomo (LemoLab): dozens of film styles, each with
  a short film made in code by an AI agent, with a single timeline driving picture, voice and music; mostly web
  rendering, and one thank-you film built in Blender from Python.
- [**Blender MCP**](https://github.com/ahujasid/blender-mcp): connects an AI assistant to a running Blender.
- Research on AI writing Blender code: *Kubrick* (2024, multi-agent video generation through Blender scripts),
  *SceneCraft* (2024, scenes as Blender code) and *LL3M* (2025, 3D assets as Blender code).

Where Movie as Code differs, as far as their READMEs say: it renders with Blender's path tracer (photographic light
and volumes such as cloud, spray and haze), masters to HDR10 with light in nits, is built around one continuous shot
with checked hidden joins, and plans the final render as a cost-capped GPU rental. It is smaller and newer than all of
them.

## Credits and licence

Apache-2.0 (see [LICENSE](LICENSE)). Built on [Blender](https://www.blender.org) (GPL; installed separately as `bpy`),
[ffmpeg](https://ffmpeg.org), x265 and x264, NumPy, SciPy, OpenCV and OpenEXR. The optional voice uses
[Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) through [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx)
(Apache-2.0). The header drawing was made with [Rough.js](https://roughjs.com) and the Caveat font (SIL OFL).

The code and docs were written by an AI (Claude) directed by the author, who chose what to build and checks the
results; the method comes from the two Wavefront films above.
