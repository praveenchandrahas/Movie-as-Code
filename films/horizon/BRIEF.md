# Film Brief — *Wavefront: Horizon Rush* (`films/horizon`)

## 1. Purpose
A flagship theatrical cinema intro and 360° sensory showreel engineered specifically for the **WAVEFRONT** rig: built around the **BenQ W1070** projector's core strengths — bright, high-APL imagery and rich, saturated RGBRGB colours across landscapes — filling every inch of the **104" screen** while enveloping the seat in pre-panned, pre-phased 5.1.2 spatial sound.

## 2. Format, Length & Screen
- **Duration:** **60.0 seconds** at **24 fps** (`1,440` frames), one continuous forward rush across vivid biomes into the title finale.
- **Resolution & Aspect Ratio:** **1920 x 1080 (`16:9` / `1.78:1`)** edge-to-edge from frame 1 to frame 1,440 — zero letterbox bars, using 100% of the **104" matte screen**.
- **HDR & Display Mastering:**
  - **HDR10** (10-bit PQ, BT.2020 container, Rec.709 colour primaries matched to the **BenQ W1070**'s native gamut), mastered high-APL and graded for `mpv` / `libplacebo` (`--vo=gpu-next --tone-mapping=bt.2390 --target-peak=60`) so sunlit colours pop with high ANSI contrast and specular glints roll off cleanly.
  - **SDR** (`BT.709`, `--sdr`) assembled alongside.

## 3. Hybrid Visual Pipeline (Google Flow / Veo + Blender Cycles)
- **Continuous Biome Arc (60 s):**
  1. **Turquoise Surf (`surf`):** Blazing morning sun skimming electric-turquoise ocean swells into a curling wave crest exploding in sunlit white sea-spray *(hidden join in bright spray)*.
  2. **Emerald Waterfall Canyon (`canyon`):** Bursting through rainbow mist between twin thundering waterfalls in a sunbeam-lit emerald gorge *(hidden join in sunlit waterfall vapour)*.
  3. **Vermilion Wildflower Mesa (`mesa`):** Racing out of golden vapour through a glowing terracotta sandstone arch over sunlit wildflower cliffs into a warm amber dust swirl *(hidden join in sunlit amber dust)*.
  4. **Crimson Desert Dunes (`dunes`):** Skimming low and fast up the razor spine of fiery crimson-orange dunes under a deep cobalt sky into wind-whipped golden sun-glare *(hidden join in golden glare)*.
  5. **Sapphire Glacial Ridge (`glacier`):** Soaring over glowing sapphire meltwater channels and sunlit snow spires straight into a luminous cumulus wall *(hidden join in bright cloud core)*.
  6. **Golden Cloud-Top Sea (`clouds`):** Skimming an endless golden-hour ocean of illuminated cumulus clouds straight into the radiant solar horizon bloom *(hidden join in golden-white horizon light)*.
  7. **Prismatic Horizon Finale (`finale`, 100% Blender Cycles):** The blinding horizon light collapses inward during a **1.2 s dead-silent beat**, then detonates across all 104 inches in a luminous horizon wave revealing **WAVEFRONT** / *A SOFTWARE DEFINED HOME THEATRE* / *Immerse your senses*.
- **How Code & Generated Takes Fit Together:**
  - **Gate 3 (Animatic):** Lightweight Blender `scenes/*.py` build fast placeholder biome flythroughs for all 7 scenes so we can check the full 60 s cut, pacing, joins, and 5.1.2 sync before spending Flow credits (and so CI stays runnable from code alone).
  - **Gate 4 (Look Development — expect multiple rounds):** Anchor frames and prompts are built and reviewed scene by scene. Approved **Google Flow / Veo** `1080p24` takes (~7.85 s each in `Frames` mode, Flow's audio discarded) are recorded by `sha256`, model, date, and settings in `films/horizon/takes.json` (raw MP4s stay gitignored), scored automatically for seam stops/SSIM, optical-flow continuity, flicker, and flashes, and converted to 16-bit scene-linear EXR frames (`SCENE_cycles_NNNN.exr`) with inverse-shoulder sun/water specular headroom for `movie_as_code.assemble`.
  - **Cycles Finale:** Rendered in Blender Cycles (zero `Ambient Occlusion` or `Bevel` shader nodes).

## 4. Audio & Voice Specification (5.1.2 Pre-Panned & Pre-Phased)
- **Delivery Format:** **8-channel 24-bit / 48 kHz FLAC** in 7.1 container order: `FL, FR, C, LFE, BL (TFL left height), BR (TFR right height), SL, SR` (for PipeWire -> CamillaDSP -> Vantec 7.1 USB -> Logitech Z906 + Salcon ceiling amp; **no Atmos objects at playback**), plus `stereo` preview support.
- **360° Spatial Engine (extending `movie_as_code/sound/dsp.py`):**
  - **3D VBAP** panning across the seven measured WAVEFRONT speaker vectors (`FL, FR, C, TFL, TFR, SL, SR`), locked both to `film.py` timeline events and optical-flow motion curves measured from the chosen video takes.
  - **Pre-phased spatial cues:** sub-millisecond cubic fractional-delay (Haas/ITD) + frequency-dependent all-pass phase steering to pull waves, waterfalls, canyon wind, and swirling sand *inside* the room across ear and ceiling planes; random-phase near-all-pass FIR decorrelation (`~12 ms`) so ambient beds dissolve the 10x10 ft walls; true variable-delay Doppler + ISO 9613-1 air absorption on high-speed pass-bys.
  - **`drone2`-aware LFE & Dynamics:** Tight, phase-locked **38–55 Hz** surf/waterfall/shockwave slams (high-passed above `<28 Hz`, avoiding sustained `63–92 Hz` rattle-prone drones; `-1.5 dBTP` single-gain normalization with **no brickwall limiter**), featuring **1.2 s of digital-zero (`-inf dBFS`)** silence right before the climax slam.
- **Voice:** Single local **Kokoro-82M** (Apache-2.0) climax voice line on `C` with light 3D hall tail: *"Wavefront. Immerse your senses."*

## 5. Budget & Safety Constraints
- **Cloud GPU Spending Cap:** **US$5.00 total** (`--cap 5` enforced in `cloud/bootstrap.sh` for any rented GPU Cycles rendering, which will be tiny since only the Cycles finale/layers need full GPU path-tracing; Google Flow takes use account credits logged in `takes.json`). Always destroy any rented Vast.ai instance immediately after backup check.
- **Safety & Originality:** Harding flash check strictly passing (`<= 3` flashes/s full-frame and per-quarter, `"flash_check": "pass"`). 100% original WAVEFRONT identity — zero Dolby, THX, or IMAX marks, layouts, or sound imitations, and zero unlicensed third-party media.
