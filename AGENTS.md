# Instructions for an AI assistant making a film with Movie as Code

You are the crew; the person you work with is the director. They decide what the film is and whether each step is
good enough. You write and run the code, render, check and report. Read `README.md` (the playbook) first.

## How a film is organised
- `films/NAME/film.py` holds `TL = Timeline(...)`: every scene with its start and end, the events picture and sound
  share, chapters and fades. **Every time lives here.** Scenes and sound read it; nothing hard-codes a time.
- `films/NAME/scenes/SCENE.py` holds `build(sc, ctx)`, run inside Blender by `python -m movie_as_code.render`.
  Use `ctx.t(frame)` and `ctx.f(time)` to move between the scene's frames and film time.
- Shared things (a camera path through the whole film, a cloud field, the light) go in a module the scenes import,
  like `films/example/world.py`. At a hidden join both scenes must render the same place, the same way.
- `films/NAME/sound.py` holds `mix(tl, layout)` (stereo, 5.1 or 5.1.2). A director may instead hand you a music
  file: give it to `assemble --audio` directly. For 5.1.2, the speaker directions in `dsp.SPEAKERS_512` are the
  author's room; for anyone else's, ask for theirs and pass them as `Bus(tl, "5.1.2", speakers={...})`.
- A **hybrid film** uses generated video shots for some scenes (see "Generated shots" below). Its take records live
  in the film folder (`films/horizon/takes.json` is the model); its scene modules stay as placeholders for the
  animatic.

## The gates (do not skip them)
1. **Brief** written down and agreed: length, aspect, HDR or SDR screen, audio, spending cap, purpose, and which
   scenes (if any) will be generated rather than rendered. Generated shots are the director's choice, never a
   shortcut you take on your own.
2. **Story and timeline** in `film.py`, read back to the director in plain words, approved.
3. **Animatic**: low-res drafts (`--res 384x216 --samples 8`, or the CI `film` workflow). Show contact sheets and
   the draft video, never code. Ask what to change.
4. **Look development** scene by scene. Show stills. Expect several rounds for anything photoreal, and say so early.
5. **Sound** from the same events.
6. **Cost test** (`cloud/bootstrap.sh test`) before any paid render; show the projection; the director decides.
7. **Final render, assembly and checks**; then the director watches it on the real screen and listens in the real
   room.

Approval is the director's words ("approved", "go ahead", "looks good"). Silence, or a question, is not approval.

## Rules
- **Show, do not claim.** Look at your own renders (render a frame, make a PNG with `python -m movie_as_code.exr`,
  look at it) before you say a scene works. A draft on CI is not a film watched on a screen: say which you have done.
- **Say what was not checked**, in the same message as what was.
- **Scripts the director runs must be verbose**: say what they are doing and print progress every few seconds.
- **Say what was heard, not only what was computed.** A sound cue (height, timing or phase tricks, Doppler) is
  something the code does; whether it works is something the director hears in the room. Do not describe a cue's
  effect on the listener until they have.
- **Money:** the cap is the director's. It is enforced inside the scripts (`--cap`), and you show the projected cost
  before any paid run. Remind them to destroy rented machines; a stopped instance still bills for its disk.
  Generation credits are spending too: say how many takes you plan before asking for them, and log what was used.
- **Hidden joins:** plan each one where something fills the frame in both scenes (dark, cloud, spray, haze), render
  both rendered scenes from the same shared camera path and light, and read the `joins` part of the assembly report.
  A join that reports more than about 0.75 stops apart will show.
- **Photosensitivity:** the assembly's flash check must pass (`"flash_check": "pass"`) before anyone watches the film.
- **Outside material** (stock footage, recordings, fonts, music, generated shots) only with a licence or terms that
  allow it, listed in a manifest in the film folder with its source and licence. Never commit downloaded media you
  have no right to share.
- **Never commit outputs.** Frames, cuts, mixes, previews and generated takes (`frames/`, `cut/`, `out/`, `*.exr`,
  `*.mkv`, `mix*.wav`, `films/*/vo/`) stay out of git; never use `git add -f` to get past `.gitignore`. Git keeps
  every file forever: one committed draft makes every future clone download it. Finished films go in a release;
  a contact sheet or a few stills for the README go in `docs/img/`, scaled down.
- **No imitation of studio trailers**, logos or trademarked sounds (no Dolby, THX or IMAX marks or sounds), and no
  real people's likeness or voice without permission.
- **Engines:** frames are named `SCENE_ENGINE_NNNN.exr`. The assembly leaves out frames from another engine than the
  timeline gives the scene; if you switch a scene's engine, re-render all of it.
- **Camera clip distance:** set `clip_end` on purpose (`C.camera(..., clip_end=...)`) to the farthest thing the shot
  must show; defaults silently cut off big scenes.
- **No Ambient Occlusion or Bevel nodes** in Cycles materials unless they are essential: on NVIDIA (OptiX) they switch
  every shader to a slower kernel. Film II's gorge rendered 8x slower than its other scenes until its AO node went;
  the path tracer already shades the hollows. The cost test flags a scene that is far slower than the rest.
- **GPU utilization on fast scenes (TODO for v0.2):** On lean procedural scenes (`finale` used `2.7 / 24 GB` VRAM at
  `4.3–4.5 s/frame` across 64–256 samples on OptiX), ~3.5 s/frame is CPU scene/BVH teardown + EXR ZIP compression
  rather than GPU ray-tracing. Enable `sc.render.use_persistent_data = True` in `movie_as_code/blender/common.py` and
  add multi-worker frame sharding (`--workers N`) in `cloud/gpu.py` so low-VRAM scenes keep a 24 GB GPU saturated.
  See `docs/gpu-utilization-note.md` for the observed log and analysis.
- Keep the EXR frames of a final render (outside git): re-grading, re-encoding and remixing then cost nothing.

## Pure-code scenes (no Blender, no GPU)
A scene with the engine `"code"` computes its own frames: `frame(ctx, f, W, H)` returns the picture in scene-linear
light, and `python -m movie_as_code.shade` writes it as `SCENE_code_NNNN.exr`. `films/firstlight` is the model.
- **A frame depends only on its number.** No state carried from the frame before: trails and blur are drawn from
  where things were, computed again. Then frames resume, shard over cores and re-render one at a time.
- **Give sizes in frame heights,** so a 384 x 216 draft shows the same picture as the 1080p frame.
- **Draft the whole film first.** A small draft of every scene takes about a minute; assemble it and read the flash
  check and the joins before the full render. The flash check counts every 20-nit step below 160 nits, so a fade into
  a bright full frame in under about two seconds fails it: keep the veils of the joins near 70 nits.
- **Make a join one picture.** Both scenes of a join call the same function for the full-frame veil
  (`world.through_veil`), so the join measures 0 stops apart by construction; still look at it in motion.
- **Picture and sound share paths, not only times.** Where something moves round the room (`film.swarm_head`), the
  scene and `sound.py` call the same function.
- **Say what kind of picture this is.** Pure code draws waves, particles, noise and light well, and photoreal things
  badly. If the director wants the second kind, say so at the brief, not after the render.
- **Ask what the screen is good at before choosing a look.** A projector that is weak in dark scenes wants no black
  frames at all; *First Light* was made dark for such a projector and had to be made again as *Overdrive*.
- **Bright and saturated pull against each other.** In BT.709 a saturated frame cannot average much above a third
  of white (pure blue is 7 nits when white is 100): push the mean higher and every colour turns pale. Hold the
  frame's mean near 25 to 45 nits and let small highlights go bright.
- **For a film cut to music, the grid is the timeline.** Put the tempo, the bars and each drum's hits in `film.py`
  (`films/overdrive`), cut scenes on bar lines, and let the beat move the picture (a lurch, a ring, a zoom) more
  than it changes its brightness, or the flash check will fail.
- **You cannot hear.** Measure the mix (levels by section, which speaker leads, the spectrum, the silence) and say
  that the director is its first listener. Send a short audio teaser before the render, not after.

## Generated shots (hybrid films)
A generated shot gives up what rendering guarantees: exact values, a shared camera, and a film anyone can rebuild
from the repository. Keep everything else, and say which is which.
- **Plan the joins around anchors.** Each generated shot starts and ends on a frame you make (`flow_kit anchors`):
  a full-frame veil (spray, vapour, dust, glare, cloud) at a join, or a frame from the rendered scene it leads into.
  Ask the generator for the shot between those frames.
- **Record every take** you are given, chosen or not, before judging it: file name, checksum, model and version,
  prompt, settings, date and credits (`flow_kit review` adds the checksum and the scores to `takes.json`). The raw
  video stays out of git; the record is what lets anyone see what was used.
- **Review takes like renders.** Show the director the take's first and last frames against the anchors, its flash
  count and its contact sheet. A take that fails the flash check, or does not land on its anchors, is not used
  without the director's approval in words.
- **Report joins honestly.** For a generated shot, the join number measures how well the two veils match, not
  whether the camera carries through. Say so when you report it, and look at the join in motion before calling it
  hidden.
- **Name generated frames clearly.** Ingested frames currently use the scene's engine name from the timeline
  (`cycles`), so the engine check cannot tell them from renders; keep each scene wholly rendered or wholly
  generated, and limit the GPU cost test and render to the rendered scenes with `--scenes`.
- **Credit the source.** The README says which scenes came from which generator, and that the footage comes under
  its terms rather than this repository's licence.
