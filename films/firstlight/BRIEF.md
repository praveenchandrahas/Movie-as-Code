# Film Brief — *Wavefront: First Light* (`films/firstlight`)

## 1. Purpose
A showcase reel for the **WAVEFRONT** rig (BenQ W1070 on the 104" screen, 5.1.2 through the Z906 and the ceiling
pair), made with **no GPU and no Blender**: every frame is computed by the scene's own code on a CPU, and every sound
is synthesised from the same timeline. It is one continuous journey (waves of light and sound, then a flight through
the cosmos) and also a tour of the rig: each chapter shows off one thing.

Agreed with the director on 2026-12-28: pure code on the CPU; the three directions combined (waves of light and
sound, cosmic journey, rig demo tour); 90 seconds.

## 2. Format, length and screen
- **90.0 s at 24 fps** (2,160 frames), **1920 x 1080**, 16:9, edge to edge.
- **HDR10** (10-bit PQ, BT.2020 container, BT.709 primaries) and an **SDR** BT.709 file, both from the same EXR frames.
- Graded for a projector: the full-frame veils of the joins sit at about 70 nits; small highlights (stars, the sun's
  edge, crests, the title's writing edge) reach the 1000-nit mastering peak.

## 3. Chapters
| Time | Scene | What you see | What it shows off |
|---|---|---|---|
| 0 - 11 s | `spark` | The room from above. A point of light at the seat; each speaker, where it really stands, answers with a wave in its own colour | Each speaker alone, by name: C, FL, FR, SR, SL, TFL, TFR, then the sub |
| 10.5 - 23 s | `tide` | Low over a sea of interference towards a gold horizon; one great crest runs under the seat | Fine detail and colour; two tones a few Hz apart in a speaker pair, beating across the room |
| 22.5 - 36.5 s | `swarm` | 140,000 points of light circle the seat, climb to the ceiling (the camera looks up after them) and pour down | Motion; one sound going all the way round the seat, then into the ceiling pair |
| 36 - 50.5 s | `nebula` | A flight through glowing gas; four stars ignite; into the bright core | Smooth gradients; sounds at points in the room; a shimmer in the ceiling pair only |
| 50 - 63 s | `dawn` | A planet's night limb; the sun comes over it; daylight runs across the cloud tops | Small bright highlights on a dark frame; the quietest passage, then the hardest low hit |
| 62.5 - 74.5 s | `warp` | Stars stretch to lines; eight gates of light fly past, sooner and sooner | Speed; front-to-back passes left, right and overhead |
| 74 - 90 s | `finale` | The white falls inward to one star; 1.2 s of stillness; a shockwave opens the last world; WAVEFRONT | Exact digital silence, the detonation, the full chord |

The six joins are crossfades inside a full frame of one colour that both scenes compute with the same function, so
at the join the two pictures are the same picture.

## 4. Sound
- **8-channel 24-bit / 48 kHz** in 7.1 container order `FL, FR, C, LFE, TFL, TFR, SL, SR` (heights in BL/BR), plus a
  stereo fold-down for previews. No voice.
- Panned with the measured WAVEFRONT speaker directions (`film.SPEAKERS`). Moving sounds follow the functions the
  picture uses (`film.swarm_head`, `film.GATE_SIDE`, `film.STAR_BIRTHS`), so picture and sound cannot drift apart.
- LFE by the rules Horizon Rush set for this room (`Bus.lfe_sculpt`): hits centred on 38-55 Hz, nothing sustained in
  63-92 Hz, one gain for the whole film at -1.5 dBTP, no limiter, and 1.2 s of digital zero before the detonation.

## 5. Budget and safety
- **Spending cap: US$0.** Nothing is rented and nothing is generated; the film renders on two CPU cores in about an hour.
- Flash check passing (at most 3 a second, full frame and each quarter) before anyone watches it.
- No outside material: no footage, recordings or music. The title uses DejaVu Sans, the same face as Horizon Rush.
  No imitation of any studio's trailer, logo or sound.
