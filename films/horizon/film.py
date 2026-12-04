"""Wavefront: Horizon Rush (60 s). Flagship cinema intro for the WAVEFRONT 5.1.2 home theatre.

One continuous high-brightness, colour-drenched forward flight across six vivid Earth biomes — electric-turquoise surf,
sunlit emerald waterfall canyon, vermilion wildflower mesa, fiery crimson desert dunes, sapphire glacial spires, and a
golden-hour cumulus ocean — handing off inside blinding solar horizon bloom to Blender Cycles, where all light and
360-degree sound implode into 1.2 s of dead digital silence before detonating edge-to-edge across the 104-inch screen
into WAVEFRONT.

Every scene time, hidden join, chapter, fade, and shared audio-visual event lives here; nothing else hard-codes a time.
Each of the six landscape scenes is 7.75 s (186 frames at 24 fps) so a native 7.85 s (188-frame) Google Flow 1080p24
take plays 1:1 with zero time-stretching, joined by 0.50 s (12-frame) crossfades inside frame-filling spray, vapour,
dust, glare, cloud, and horizon bloom."""
from movie_as_code.timeline import Scene, Timeline

TL = Timeline(
    fps=24,
    duration=60.0,
    title="Wavefront: Horizon Rush",
    aspect=16 / 9,
    sample_rate=48000,
    scenes=[
        Scene("surf", 0.0, 7.75, "cycles", "turquoise tropical swells into exploding sunlit white sea-spray"),
        Scene("canyon", 7.25, 15.0, "cycles", "sunlit emerald gorge between twin thundering waterfalls and rainbow mist"),
        Scene("mesa", 14.5, 22.25, "cycles", "vermilion sandstone arch over sunlit wildflower cliffs into amber dust"),
        Scene("dunes", 21.75, 29.5, "cycles", "crimson-orange desert dune spine under cobalt sky into golden sun-glare"),
        Scene("glacier", 29.0, 36.75, "cycles", "sapphire glacial meltwater and sunlit snow spires into cumulus wall"),
        Scene("clouds", 36.25, 44.0, "cycles", "golden-hour cumulus ocean rushing into radiant solar horizon bloom"),
        Scene("finale", 43.5, 60.0, "cycles", "horizon implosion, 1.2 s silent star, 104-inch shockwave and WAVEFRONT"),
    ],
    chapters=[
        (0.0, "Turquoise Surge"),
        (7.5, "Emerald Falls"),
        (14.75, "Vermilion Arch"),
        (22.0, "Crimson Dunes"),
        (29.25, "Sapphire Glacier"),
        (36.5, "Golden Cloud Sea"),
        (43.75, "The Wavefront"),
    ],
    events=dict(
        # 1. surf (0.00 - 7.75 s)
        sun_glint=0.8,                      # morning sun glints across turquoise swells (FL <-> FR)
        wave_curl=2.4,                      # translucent turquoise wave curls left and overhead (FL -> TFL -> TFR -> SR)
        crest_slam=5.8,                     # wave lip crashes into sunlit white spray (42 Hz LFE slam + 360 foam wash)
        join_spray=7.5,                     # Join 1 midpoint: frame filled with bright sunlit white sea-spray
        # 2. canyon (7.25 - 15.00 s)
        falls_entry=8.4,                    # twin waterfalls lock left and right (close-field Haas/all-pass roar)
        rainbow_arc=10.4,                   # sunbeams and rainbow mist arc overhead (TFL -> TFR)
        canopy_whip=(11.6, 12.9),           # close left-then-right canyon wall/fern passes with Doppler shear
        join_vapour=14.75,                  # Join 2 midpoint: frame filled with warm golden waterfall vapour
        # 3. mesa (14.50 - 22.25 s)
        arch_pass=16.8,                     # high-speed pass under vermilion arch (46 Hz thump + front-to-rear Doppler)
        bloom_bank=19.4,                    # hard bank low over sunlit magenta and gold wildflower cliffs
        dust_swirl=21.0,                    # warm amber dust devil whips 360 degrees around the seat
        join_dust=22.0,                     # Join 3 midpoint: frame filled with sunlit golden-amber dust
        # 4. dunes (21.75 - 29.50 s)
        dune_skim=23.2,                     # low skim up wind-rippled crimson dune spine (40 Hz desert sub swell)
        sand_spiral=(24.2, 27.2),           # blown sand grains spiral FL -> FR -> SR -> SL -> TFL -> TFR
        ridge_launch=27.8,                  # cresting the razor dune spine straight into blazing sun-glare (44 Hz hit)
        join_glare=29.25,                   # Join 4 midpoint: frame filled with warm golden-white solar glare
        # 5. glacier (29.00 - 36.75 s)
        ice_skim=30.2,                      # skimming glowing sapphire meltwater channel between sunlit snow spires
        ice_cracks=(31.4, 33.1, 34.6),      # three pinpoint 3D crystalline ice-fracture snaps (SL, TFR, FR)
        cloud_punch=35.6,                   # accelerating straight into a sunlit white cumulus wall
        join_cloud=36.5,                    # Join 5 midpoint: frame filled with bright warm-white cumulus core
        # 6. clouds (36.25 - 44.00 s)
        cloud_break=37.4,                   # bursting above golden-hour cumulus ocean (7-channel decorrelated chord)
        halo_sweep=40.2,                    # sunlit cloud crests part as golden rays fan overhead (FL/FR -> TFL/TFR)
        sun_surge=42.0,                     # accelerating straight into the radiant solar horizon disc
        join_horizon=43.75,                 # Join 6 midpoint: frame filled with radiant golden-white horizon bloom
        # 7. finale (43.50 - 60.00 s, 100% Blender Cycles)
        implode=(44.0, 45.8),               # light and 360 sound pull inward from all speakers to one prismatic star
        silence=(45.8, 47.0),               # 1.20 s of exact digital zero (-inf dBFS) while the star hovers motionless
        detonate=47.0,                      # 40 Hz LFE chest slam + 360 prismatic horizon shockwave across all 104 in
        brand_in=47.6,                      # sculpted optical-glass & sunlit-gold WAVEFRONT rises over glowing horizon
        sub_in=49.8,                        # A SOFTWARE DEFINED HOME THEATRE illuminates below
        voice_in=51.5,                      # Kokoro-82M climax voice on C ("Wavefront. Immerse your senses.")
        tag_in=53.0,                        # Immerse your senses glows in as a 360 harmonic halo circles overhead
        horizon_hold=56.5,                  # warm horizon chord settles before the final fade
    ),
    fades=[(0.0, 0.75, "in"), (58.0, 60.0, "out")],
)

# Hybrid production split: all 7 have Blender animatic scenes; the first 6 take Google Flow 1080p24 clips in Gate 4.
FLOW_SCENES = ("surf", "canyon", "mesa", "dunes", "glacier", "clouds")
CYCLES_SCENES = ("finale",)

# Busiest moments for cloud/gpu.py test (final GPU render only needs --scenes finale, plus full-film animatic support).
GPU_TEST = {
    "surf": [5.8],
    "canyon": [10.4],
    "mesa": [16.8],
    "dunes": [27.8],
    "glacier": [33.1],
    "clouds": [40.2],
    "finale": [47.2, 50.5, 54.0],
}

# Measured WAVEFRONT 5.1.2 speaker directions from the listening seat (x right, y forward, z up, unit vectors).
SPEAKERS = {
    "FL": (-0.437, 0.896, 0.085),
    "FR": (0.436, 0.894, 0.099),
    "TFL": (-0.345, 0.458, 0.819),
    "TFR": (0.374, 0.555, 0.743),
    "C": (0.0, 0.995, 0.103),
    "SL": (-0.812, -0.536, 0.230),
    "SR": (0.858, -0.472, 0.203),
}
VBAP_ORDER = ["FL", "FR", "TFL", "TFR", "C", "SL", "SR"]
FILE_ORDER = ["FL", "FR", "C", "LFE", "TFL", "TFR", "SL", "SR"]   # 7.1 FLAC container order; heights ride in BL/BR

# Optional Kokoro-82M voice-over (python -m movie_as_code.voice films/horizon).
VOICE = [(51.5, "Wavefront. Immerse your senses.")]

BRAND = "WAVEFRONT"
SUBTITLE = "A SOFTWARE DEFINED HOME THEATRE"
TAGLINE = "Immerse your senses"
