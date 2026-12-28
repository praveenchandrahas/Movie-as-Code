# Film Brief — *Wavefront: Overdrive* (`films/overdrive`)

## 1. Purpose
A 90-second music video for the **WAVEFRONT** rig, made of pure code, to show the rig at its best: the BenQ W1070
is weakest in dark scenes and strongest in bright, saturated ones, so **nothing in this film is dark**, and the
5.1.2 speakers get a real track with every part given its own place in the room.

The director's words (2026-12-28): start from scratch, something entirely new, visuals and sound that astonish.
*First Light* had been made dark; this film is the answer to that. The concept, the track and the looks are the
crew's proposal, shown as stills, a 30 s audio teaser and a draft before the full render. On seeing the draft the
director cut the kaleidoscope scene (a Julia set in mirrors); the dive replaced it, and the finale's mirrored
mandala went too.

## 2. Format
- **90.0 s at 24 fps** (2,160 frames), **1920 x 1080**, 16:9. HDR10 and SDR from the same EXR frames.
- **128 beats a minute, 48 bars.** One bar is 1.875 s: exactly 45 frames. Scenes change on bar lines with hard cuts.
- Every frame's mean light is held near `film.level(t)`, 24 to 42 nits. That is about as bright as a frame of
  saturated colour can be before it has to turn pale; small highlights go to the 1000-nit mastering peak.

## 3. Scenes
| Bars | Scene | Picture | Music |
|---|---|---|---|
| 1 - 8 | `silk` | One point followed through a strange attractor for up to 35 million steps a frame: ribbons of light | Pad opening up; the arp hops speaker to speaker |
| 9 - 16 | `dive` | A dive into the Mandelbrot set's valley of spirals, lurching deeper with each kick; it runs away with the riser and ends on a tiny copy of the whole set | Kick, clap, hats, bass come in; snare roll and riser; one beat of gap |
| 17 - 24 | `lattice` | Flight through Schwarz's P surface, an endless lattice of nodes and struts, rings of light on the kick | Drop 1: the hook |
| 25 - 32 | `marble` | Ink in water with veins of gold; it stops dead for the silence | Break: bells overhead, the arp slow; climb; **1.2 s of digital zero** |
| 33 - 40 | `cathedral` | Flight down an endless Menger-sponge corridor with real shadows | Drop 2: the hook doubled in the ceiling |
| 41 - 48 | `crown` | The silk at full strength: two attractors turning against each other; WAVEFRONT on the last hit (bar 45) | Last four bars of the drop, then the final chord |

## 4. Sound
- **8-channel 24-bit / 48 kHz**, `FL, FR, C, LFE, TFL, TFR, SL, SR`, plus a stereo fold-down. Synthesised entirely
  in `sound.py`; no samples, no recordings, no voice.
- A minor: Am, F, G, Em. The sub's roots are 55, 43.7, 49 and 41.2 Hz, all inside 38 - 55 Hz; the bass's own
  fundamental is filtered out above the sub so nothing is held in 63 - 92 Hz. One gain, -1.5 dBTP, no limiter.
- Places: kick and sub in the LFE (kick body also across the front); chords in every main speaker, each detuned
  differently; arp round the seat once a bar; hats between the two ceiling speakers; clap in the surrounds; lead
  front and above with echoes behind; risers from the back floor to the front ceiling.

## 5. Budget and safety
- **US$0.** Two CPU cores.
- Flash check passing before anyone watches. The kick moves the picture (lurches, rings, zoom) far more than it
  changes its brightness: `level` lifts 7 % on a kick.
- No outside material. DejaVu Sans for the title. No imitation of any artist's track, studio logo or sound.
