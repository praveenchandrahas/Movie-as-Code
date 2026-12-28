# Movie as Code

![Movie as Code: you direct, an AI writes the Blender code, one timeline makes one continuous shot, and the film comes out in HDR10](docs/img/header.png)

Make short cinematic films by directing an AI that writes Blender code: one timeline, hidden-join long takes, HDR10,
and a cost-capped GPU render. Frames are rendered from code; a film can also bring in generated video shots, or compute
its frames itself with no Blender and no GPU at all, and they then answer to the same timeline and the same checks.

You are the director. You say what the film is, look at stills and drafts, and approve each step. An AI coding
assistant (Claude Code, or any agent that can run Python) writes the scenes as Python for Blender, renders them,
assembles the film and runs the checks. This repository holds what every such film needs, a playbook for working
that way, and four films.

**Status: v0.1, new (December 2026).** The core was taken out of two films made this way for a home theatre
([Wavefront film I and film II, "One Drop"](#showreel)). In this repository it has made one finished draft,
*Through*, and three finished 1080p films, *Horizon Rush*, *First Light* and *Overdrive*. See [What has been checked](#what-has-been-checked).

## What it makes

### *Through*: every frame rendered

*Through* (24 s, [`films/example`](films/example)): a glide over cloud at sunrise, a dive into a cloud, out of its
base over the sea, and the title. Two rendered scenes, joined inside the cloud, so it plays as one continuous shot.

| Above the cloud (3 s) | Inside the cloud: the hidden join (12.25 s) |
|---|---|
| ![above the clouds at sunrise](docs/img/example-above.jpg) | ![inside the cloud, where the two scenes are crossfaded](docs/img/example-join.jpg) |
| **Out of the cloud base (16 s)** | **The title (20.5 s)** |
| ![below the cloud over the sea](docs/img/example-below.jpg) | ![the title over the sea](docs/img/example-title.jpg) |

*Single frames rendered at 640 x 360 with 24 samples on a laptop CPU, shown in SDR. The final film is HDR10.*

### *Wavefront: Horizon Rush*: generated shots and a rendered finale

*Horizon Rush* (60 s, [`films/horizon`](films/horizon)) is a showreel for the author's home theatre. Six landscapes
(surf, a waterfall canyon, a sandstone mesa, desert dunes, a glacier, a sea of cloud) are generated video shots, about
7.75 s each, joined through bright full-frame veils of spray, vapour, dust, glare and cloud. They lead into a
16.5 s finale rendered in Blender, with the WAVEFRONT title. The sound is a 5.1.2 mix built from the same timeline.
Its [brief](films/horizon/BRIEF.md) has the details.

![Horizon Rush: contact sheet of the final 1920 x 1080 render, one frame every 1.5 s](docs/img/horizon-final-sheet.jpg)

*The final 1920 x 1080 master, one frame every 1.5 s (shown in SDR). Up to 43.5 s: the six generated 1080p shots. From
43.5 s: the 396-frame Cycles `finale` rendered at 256 samples on a rented 24 GB OptiX GPU in about 30 minutes for about
US$0.16 (US$0.18 total with the cost test).*

### *Wavefront: First Light*: every frame computed, no Blender, no GPU

*First Light* (90 s, [`films/firstlight`](films/firstlight)) is a showcase reel for the author's home theatre made of
pure code. Each scene's module computes its own frames with NumPy and Numba (engine `code`, rendered by
`python -m movie_as_code.shade`): interfering waves, a swarm of 140,000 points of light, gas marched ray by ray, a
planet and its air, a tunnel of light, and the title over a moving sea. All 2,160 frames at 1920 x 1080 render on two
CPU cores in about half an hour, for nothing. It is also a tour of the rig: a speaker roll call seen on a map of
the room, tones beating between speaker pairs, one sound circling the seat and climbing into the ceiling pair, and
1.2 s of digital zero before the detonation. Its [brief](films/firstlight/BRIEF.md) has the details.

![First Light: contact sheet of the final 1920 x 1080 render, one frame every 1.5 s](docs/img/firstlight-final-sheet.jpg)

*The final 1920 x 1080 master, one frame every 1.5 s (shown in SDR).*

### *Wavefront: Overdrive*: a music video, every frame and every sound computed

*Overdrive* (90 s, [`films/overdrive`](films/overdrive)) starts from a track instead of a story: 128 beats a
minute, 48 bars, synthesised from nothing in [`sound.py`](films/overdrive/sound.py) (kick, sub, bass, supersaw
chords, an arp, a lead, drums, risers) and placed in 5.1.2. One bar is 1.875 s, exactly 45 frames, and picture and
sound read the same grid from `film.py`: scenes cut on bar lines, the camera lurches on the kick, colour follows the
chord. Six small renderers make the picture: a strange attractor drawn with 35 million points a frame, a dive into
the Mandelbrot set, a flight through Schwarz's P surface, ink in water, a flight down a Menger-sponge corridor
with shadows, and two attractors at once under the title. It was made for a projector that is
weak in dark scenes and strong in bright saturated ones, so every frame's mean light is held between 24 and 42
nits (`film.level`): about as bright as saturated colour can go before it turns pale. Its
[brief](films/overdrive/BRIEF.md) has the details.

![Overdrive: contact sheet of the final 1920 x 1080 render, one frame every 1.5 s](docs/img/overdrive-final-sheet.jpg)

*The final 1920 x 1080 master, one frame every 1.5 s (shown in SDR).*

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

## Building, generating, or both

Building a film from code gives you:

- **Every value chosen, not guessed.** Timing to the frame, light in nits, exact colours, sound locked to picture.
  A generative video model gives you something that looks right; this gives you something that is right, which
  matters for test patterns, demo reels and anything that must sync.
- **Long continuous shots.** One camera path runs through every scene; where the world changes, the camera is inside
  something that fills the frame and the two scenes are crossfaded there. This is the old hidden-cut trick (*Rope*,
  *Birdman*, *1917*). It works because every scene renders from the same camera path.
- **A film that is source code.** Anyone can rebuild it, re-time it, change a line and render again. Its licence is
  clear.
- **Low cost.** Drafts render on free CI runners or a laptop. Film II's final 1080p render took about 7.5 hours on
  one rented RTX 4090 and cost about US$2.94 (US$3.25 with the GPU tests), under a cap of US$6.50.

Where building loses is **photoreal landscapes**. Procedural Earth, farmland and clouds took many rounds in film II and
still read as CG in places. A generative model gets photoreal seconds with far less effort.

**The pure-code route**, which *First Light* takes, drops Blender as well: a scene is a function from a frame number
to a picture. It keeps everything in the first list above and costs nothing to render, and it suits what mathematics
draws well: waves, particles, fields of noise, simple solids, light. It does not suit characters, complex shapes or
anything photoreal, and each look is a small renderer you write yourself.

**The hybrid route**, which *Horizon Rush* takes, uses generated shots for the landscapes and keeps the rest:

| Kept | Given up |
|---|---|
| One timeline in `film.py` for picture and sound | Exact values inside a generated shot: its light, colour and motion are what the model made |
| Sound built from the timeline's events, and from motion measured in the shots | A continuous camera: each generated shot invents its own. The joins are crossfades through a bright full-frame veil, so the join check measures how well the veil matches, not whether the camera carries through |
| Rendered scenes where exact control matters (the finale and the title) | Rebuilding from the repository alone: the generated video files are not committed, only their checksums and prompts |
| The flash and join checks, HDR10 and SDR assembly, chapters, the cost-capped GPU render | A single clear licence: generated footage comes under the generating service's terms, not this repository's |
| A record of every take: model, prompt, checksum, and its scores | |

## How it works

```
films/NAME/film.py      TL = Timeline(...)     every scene, event, chapter and fade: the one clock
films/NAME/scenes/*.py  build(sc, ctx)         each scene in Blender Python, reading its times from TL
                        frame(ctx, f, W, H)    or, for a scene with engine "code", the picture itself as numbers
films/NAME/sound.py     mix(tl, layout)        the soundtrack from the same events (or bring a music file)
        |
        v
python -m movie_as_code.render   ->  EXR frames, scene-linear light (1.0 = 100 nits)
python -m movie_as_code.shade    ->  the same, for pure-code scenes (no Blender, no GPU)
   (hybrid films: generated shots are converted to EXR frames under the same scene names)
python -m movie_as_code.sound    ->  24-bit WAV: stereo, 5.1 or 5.1.2
python -m movie_as_code.assemble ->  HDR10 MKV (SDR with --sdr), chapters, and a report:
                                     missing frames, flashes, how visible each hidden join is, peak light
```

## The playbook

Each stage ends in a **gate**: the director approves in their own words before the next one starts.
[`AGENTS.md`](AGENTS.md) gives the assistant the same rules.

1. **Brief.** Length, aspect, where it will be shown (an HDR screen or SDR), the sound you want (synthesised,
   recorded, music, a voice), a spending cap, what the film is for, and whether any shots will be generated.
2. **Story and timeline.** A one-line idea, then a timed list of scenes written straight into `film.py`. Cuts, or one
   continuous shot? For one shot, plan every join: what fills the frame in both scenes, and an overlap of about half a
   second. A story that moves *through* things (cloud, spray, haze, darkness) hides joins best.
3. **Animatic.** Low-resolution drafts of every scene with placeholder looks, generated scenes included. Look at
   contact sheets and a draft video, not code.
4. **Look development,** scene by scene. Expect several rounds for anything photoreal. Outside material (stock
   footage, recordings, fonts, generated shots) is recorded in a manifest with its source and licence or terms.
5. **Sound,** from the same timeline events, so it stays in sync after every re-time.
6. **Cost test, then the final render.** A short test on a rented GPU measures real cost and projects the whole film;
   the final render stops itself at your cap. Keep the EXR frames: re-grading and re-encoding then cost nothing.
7. **Assemble and check,** then watch it on the real screen and listen to it in the real room.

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

Rendered frames, cuts and mixes go in `frames/`, `cut/` and `out/`, which git ignores. Keep them out of the
repository; put finished films in a release instead.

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
- **Sound**: `sound.py` with `mix(tl, layout)` built from [`dsp.py`](movie_as_code/sound/dsp.py), or any music file
  given to `assemble --audio`. `dsp.py` has panning, pads, bells, low hits, a reverb, and BS.1770 loudness and true
  peak; for 5.1.2, see below.
- **Voice-over (optional)**: list `VOICE = [(time, "text")]` in `film.py`, run `scripts/get-voice-model.sh` once and
  `python -m movie_as_code.voice films/yourfilm`. It uses Kokoro-82M, a small open model that runs on the CPU; any
  voice you have the right to use works instead, as long as its WAV files land in `films/yourfilm/vo/`.
- **Output**: HDR10 (PQ, BT.2020, mastered to 1000 nits by default, `--peak` to change) is the default; `--sdr` adds
  a BT.709 file.

### 5.1.2 sound

`--layout 5.1.2` writes 8 channels in the order `FL, FR, C, LFE, TFL, TFR, SL, SR`. The assembly stores them as a 7.1
FLAC track, so the two height channels sit where a 7.1 player expects the back surrounds; the author's PipeWire and
CamillaDSP chain routes them to the ceiling. Another rig may need to remap them.

What the 5.1.2 bus adds: panning in three dimensions across the speakers (VBAP), sub-millisecond timing and
phase-shift cues, Doppler on moving sources, ambient beds made different in each channel, and an LFE shaper that keeps
energy away from bands that make the author's room rattle. Sources can follow motion measured in the picture.

The speaker directions in `SPEAKERS_512` are measured from the author's seat. For another room, pass your own to
`Bus(tl, "5.1.2", speakers={...})`: unit vectors from the seat, x to the right, y ahead, z up.

### Pure-code films

Give a scene the engine `"code"` in the timeline and write `frame(ctx, f, W, H)` in its module, returning an
H x W x 3 float32 picture in scene-linear BT.709 light (1.0 = 100 nits). A frame must depend only on its own number,
so any frame can be rendered alone, resumed, or split over processes:

```bash
pip install -r requirements-code.txt                                    # numba, for First Light's scenes
python -m movie_as_code.shade films/firstlight swarm --frames 135 --res 1920x1080 --out frames
python -m movie_as_code.shade films/firstlight nebula --frames all --out frames --resume --shard 0/2 &   # one process
python -m movie_as_code.shade films/firstlight nebula --frames all --out frames --resume --shard 1/2     # per core
python -m movie_as_code.sound films/firstlight --layout 5.1.2 --peak -1.5 --out mix-512.wav
python -m movie_as_code.assemble films/firstlight --frames frames --audio mix-512.wav --out cut/firstlight --sdr --final
```

Frames are named `SCENE_code_NNNN.exr`, so the assembly's engine check tells them from Blender's. Render a small draft
of the whole film first (`--res 384x216` takes about a minute for *First Light*) and assemble it: the flash check and
the joins are measured on the draft before the full render is spent. [`films/firstlight/world.py`](films/firstlight/world.py)
holds what its scenes share (noise, interfering waves, points of light, glow, stars, lettering, and the veils of the
joins); it belongs to that film and is not yet part of the general kit. [`films/overdrive`](films/overdrive) is the
model for a film cut to music: its `film.py` holds the beat grid, and its `world.finish` holds every frame to a level
of light so that hard cuts and beat-driven pictures stay inside the flash check.

### Hybrid films

The tools for generated shots are in [`films/horizon/tools/flow_kit.py`](films/horizon/tools/flow_kit.py). They were
written for *Horizon Rush* and Google Flow, and are not yet part of the general kit.

```bash
python films/horizon/tools/flow_kit.py anchors --out out/horizon-lookdev/anchors
python films/horizon/tools/flow_kit.py review SCENE TAKE.mp4 --anchors out/horizon-lookdev/anchors --out out/horizon-review
python films/horizon/tools/flow_kit.py ingest --takes-dir TAKES --out-frames frames --anchors out/horizon-lookdev/anchors
```

- **`anchors`** makes the first frame and the join frames each shot must start and end on: the veil images, and the
  first frame of the rendered finale, so the last generated shot leads into it.
- **`review`** scores a take: how close its first and last frames are to the anchors, flashes per second, and the
  motion through the shot. It records the take, its checksum and its scores in
  [`takes.json`](films/horizon/takes.json), which also holds each scene's prompt and the model used, and the motion in
  `motion_curves.json` for the sound.
- **`ingest`** turns the chosen takes into EXR frames named like rendered ones, evens out frame-to-frame flicker, and
  eases each shot into its veil at the joins. It refuses a take whose checksum no longer matches the record. From there the film assembles like any other.

The cost test and the render take `--scenes` to limit them to the rendered scenes.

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

**Known optimization opportunity (GPU utilization on fast scenes):** On lean procedural scenes (`films/horizon`'s `finale`
used `2.7 / 24 GB` VRAM at `4.3–4.5 s/frame` across 64–256 samples on OptiX), ~3.5 s/frame was CPU scene/BVH teardown
and EXR ZIP compression rather than GPU ray-tracing. Enabling `sc.render.use_persistent_data = True` in
`movie_as_code/blender/common.py` and adding multi-worker frame sharding (`--workers N`) in `cloud/gpu.py` will allow
parallel Blender workers to saturate 24 GB GPUs on future low-VRAM scenes. See
[docs/gpu-utilization-note.md](docs/gpu-utilization-note.md) for the observed log and root-cause analysis.

**Proven on film II and *Horizon Rush*'s finale.** Film II rendered end to end on one RTX 4090 (about 7.5 hours, about
US$2.94), and this copy ran end to end on a rented 24 GB NVIDIA GPU (OptiX, US$0.269/h) for *Horizon Rush*'s `finale`
(`test` + `render`, 396 frames at 256 samples, ~30 min, US$0.16 render / US$0.18 total, `SHA256SUMS` verified, stopped
via API).

## What the assembly checks

| Check | Why it is there |
|---|---|
| Missing frames | Stops the assembly (or draws black with `--allow-missing` for a draft) and lists them. |
| Frames from another engine | Left out and counted. Old draft frames mixed into a new cut once gave film II a title half in one look and half in another. |
| Flashes | Harding-style count of flashes per second, over the whole frame and each quarter; more than 3 fails. Light is capped at 10,000 nits first, since a rendered sun disc once faked a flash. |
| Hidden joins | At the middle of each join: how far apart the two scenes are, in stops, and how filled each frame is. Above about 0.75 stops apart, the join will show. For generated shots this measures the veil, not the camera (see [above](#building-generating-or-both)). |
| Peak light | The 99.9th percentile per frame, against the HDR10 mastering peak. |

## What has been checked

| What | How | Result |
|---|---|---|
| Timeline maths, PQ curve, flash and join checks, panning (including 5.1.2), loudness, WAV round trip, the take-review tools, the pure-code engine | 37 automated tests (`python -m pytest`) | Pass, locally and on CI |
| Assembly end to end | A synthetic two-scene film assembled to HDR10 and SDR in the tests; HDR10 flags read back with ffprobe | Pass |
| *Through*'s scenes render | Single frames at 480 x 270 and 640 x 360 on a laptop CPU, looked at | Rendered |
| *Through* as a whole | The CI **film** workflow, 2026-12-03: all 576 frames at 384 x 216, 8 samples, 25 parallel jobs (median 12 s a frame), the stereo mix, HDR10 and SDR files; contact sheet looked at | 0 missing frames; join 0.001 stops apart (filled frames, 0.01 stops of spread); flash check pass (at most 2.5 a second in one quarter of the frame, under the limit of 3) |
| *Horizon Rush* final | Six chosen 1080p takes (1,116 EXRs) + 396 Cycles `finale` EXRs rendered at 256 samples on a rented 24 GB OptiX GPU (~30 min, US$0.16 / US$0.18 total); assembled (`--final`) at 1920 x 1080 to HDR10 and SDR with the 8-channel 5.1.2 FLAC mix; final contact sheet and title still looked at | 0 missing frames; joins 0.000 to 0.101 stops apart (measured on the veils for generated joins); `flash_check: pass` (`1.5/s` full, `2.0/s` quarter) |
| *First Light* final | All 2,232 scene frames (2,160 film frames) computed at 1920 x 1080 on two CPU cores in about half an hour (2026-12-28), after a 384 x 216 draft of the whole film was assembled and checked; assembled (`--final`) to HDR10 and SDR with the 8-channel 5.1.2 FLAC mix; HDR10 flags, chapters and the 7.1 layout read back with ffprobe; contact sheet and stills of every scene looked at | 0 missing frames; all six joins 0.000 stops apart (both scenes compute the same veil); `flash_check: pass` (`2.0/s` full, `3.0/s` in the top-left quarter at about 35 s, which is the limit, not under it); peak 952 nits |
| *First Light*'s mix | Measured, not heard: each roll-call bell is at least 7 dB above every other channel in its own speaker; the swarm's loudest speaker goes FR, SR, SL, FL twice, then the ceiling pair; the silence is exact zero; 96 % of the LFE's energy is in 30-60 Hz and 2 % in 63-92 Hz | -1.5 dBTP, -20.7 LUFS integrated |
| *First Light* watched in motion, and its 5.1.2 cues heard in the room | Not yet: it was made in a session that could look at stills and contact sheets but could not play video or sound | Not checked |
| *Overdrive* final | A 384 x 216 draft of the whole film assembled and checked first; then all 2,160 frames computed at 1920 x 1080 on two CPU cores in about 50 minutes (2026-12-28; the cathedral at 2400 x 1350 and reduced); assembled (`--final`) to HDR10 and SDR with the 8-channel mix; contact sheet and stills of every scene looked at | 0 missing frames; hard cuts only, so no joins to measure; `flash_check: pass` (`1.0/s` full, `2.0/s` quarter); peak 959 nits; every frame's mean light between 23 and 65 nits |
| *Overdrive*'s track | Measured, not heard: 86 % of the hats' energy above 8 kHz is in the two ceiling speakers; the intro arp's loudest speaker goes C, FR, SR, SL, FL, TFL, TFR; the gap before drop 1 is 19 dB below the drop; the silence is exact zero; 90 % of the LFE's energy is in 30-60 Hz and 4 % in 63-92 Hz | -1.5 dBTP, -14.3 LUFS integrated |
| *Overdrive* watched in motion at full size, and its track heard in the room | Not yet: composed and mixed by a crew that cannot hear, in a session that cannot play video | Not checked |
| *Horizon Rush*'s 5.1.2 cues heard in the room | Not yet | Not checked |
| HDR10 output on a real HDR screen | Not yet | Not checked |
| The rented-GPU scripts | Run on a rented 24 GB NVIDIA GPU (OptiX) for *Horizon Rush*'s `finale`: cost `test`, 396-frame `render`, `SHA256SUMS` verification, and API stop | Pass (US$0.18 total) |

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
with checked hidden joins, holds generated shots to the same checks with a record of every take, and plans the final
render as a cost-capped GPU rental. It is smaller and newer than all of them.

## Credits and licence

Apache-2.0 (see [LICENSE](LICENSE)). Built on [Blender](https://www.blender.org) (GPL; installed separately as `bpy`),
[ffmpeg](https://ffmpeg.org), x265 and x264, NumPy, SciPy, OpenCV and OpenEXR. The optional voice uses
[Kokoro-82M](https://huggingface.co/hexgrad/Kokoro-82M) through [kokoro-onnx](https://github.com/thewh1teagle/kokoro-onnx)
(Apache-2.0). *First Light*'s scenes use [Numba](https://numba.pydata.org) (BSD) and its title is set in DejaVu Sans.
The header drawing was made with [Rough.js](https://roughjs.com) and the Caveat font (SIL OFL).

The generated landscapes in *Horizon Rush* were made with Google Flow (Veo 3.1). The licence above covers this
repository's code and docs, not that footage: it comes under Google's terms for Flow, and its video files are not in
the repository.

The code and docs were written by an AI (Claude) directed by the author, who chose what to build and checks the
results; the method comes from the two Wavefront films above.
