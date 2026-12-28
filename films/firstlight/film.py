"""Wavefront: First Light (90 s). A showcase reel for the WAVEFRONT 5.1.2 home theatre, made of pure code.

One wave, followed from the first ripple to the edge of light and back: every frame is computed by the scene itself
(engine "code": numpy and numba on a CPU, no Blender, no GPU), and every sound is synthesised from the same events.
It is also a tour of the rig. Each chapter shows off one thing:

  spark    the speaker roll call: a top-down map of the room, each speaker answering the first light in turn
  tide     colour and fine detail: a prismatic sea of interference; tones beating between speaker pairs
  swarm    motion and surround: a swarm of light orbits the seat, leaving the screen and coming back round behind you
  nebula   gradients and the ceiling: a flight through glowing gas, stars igniting at points in the room
  dawn     highlights and bass: a planet's limb, and the sun coming over it
  warp     speed, front-to-back and overhead: gates of light flying past
  finale   silence, then everything: the 1.2 s of digital zero, the detonation, and WAVEFRONT

Every scene time, hidden join, chapter, fade and shared event lives here; nothing else hard-codes a time. The joins
are crossfades inside a full-frame veil of light that both scenes compute the same way (see world.through_veil)."""
import math

from movie_as_code.timeline import Scene, Timeline

TL = Timeline(
    fps=24,
    duration=90.0,
    title="Wavefront: First Light",
    aspect=16 / 9,
    sample_rate=48000,
    scenes=[
        Scene("spark", 0.0, 11.0, "code", "first light at the seat; each speaker answers with a wave; all of them at once"),
        Scene("tide", 10.5, 23.0, "code", "low over a prismatic sea of interference towards a gold horizon"),
        Scene("swarm", 22.5, 36.5, "code", "a swarm of light orbits the seat, rises overhead and pours through the frame"),
        Scene("nebula", 36.0, 50.5, "code", "through glowing gas; stars ignite; into the bright core"),
        Scene("dawn", 50.0, 63.0, "code", "a planet's night limb, then the sun comes over it and floods the frame"),
        Scene("warp", 62.5, 74.5, "code", "stars stretch to lines; gates of light fly past faster and faster into white"),
        Scene("finale", 74.0, 90.0, "code", "implosion, 1.2 s of silence, the detonation, WAVEFRONT over the sea of light"),
    ],
    chapters=[
        (0.0, "First Light"),
        (10.75, "Tide"),
        (22.75, "Swarm"),
        (36.25, "Nebula"),
        (50.25, "Dawn"),
        (62.75, "Lightspeed"),
        (74.25, "The Wavefront"),
    ],
    events=dict(
        # 1. spark (0.00 - 11.00 s): the room from above; the seat is the centre of the frame
        first_light=1.2,                    # a point of light at the seat sends out the first ring (C, pure tone)
        roll_call=(2.4, 3.2, 4.0, 4.8, 5.6, 6.4, 7.2),   # C, FL, FR, SR, SL, TFL, TFR: one bell and one wave each
        sub_wake=8.0,                       # the subwoofer: a slow, broad swell from the centre (40 Hz)
        chorus=8.7,                         # every speaker at once: the frame fills with interference
        join_caustic=10.75,                 # Join 1 middle: turquoise light fills the frame
        # 2. tide (10.50 - 23.00 s)
        tide_open=11.6,                     # the veil clears: low over the sea
        beats=(13.0, 15.4, 17.8),           # speaker pairs beat against each other: FL/FR, SL/SR, TFL/TFR
        crest_run=20.0,                     # one great crest runs in from the horizon and under the seat (LFE)
        join_gold=22.75,                    # Join 2 middle: gold horizon light fills the frame
        # 3. swarm (22.50 - 36.50 s)
        swarm_in=23.6,                      # the swarm is in front, dead centre
        orbit=(24.0, 32.0),                 # two full clockwise orbits of the seat (see SWARM_PERIOD)
        ascend=(32.0, 35.0),                # a third turn that spirals up to the ceiling; the camera looks up after it
        pour=35.3,                          # it pours down through the frame
        join_magenta=36.25,                 # Join 3 middle: magenta light fills the frame
        # 4. nebula (36.00 - 50.50 s)
        nebula_open=37.3,                   # the veil thins into glowing gas
        star_births=(39.4, 41.6, 43.6, 45.4),   # four stars ignite (see STAR_BIRTHS for where)
        canopy=42.4,                        # a shimmer opens across the ceiling
        core_dive=47.4,                     # acceleration into the bright core (LFE swell)
        join_core=50.25,                    # Join 4 middle: warm white core light fills the frame
        # 5. dawn (50.00 - 63.00 s)
        limb_reveal=51.4,                   # the night limb of a planet, a thin blue line of air
        sunrise=55.0,                       # the sun's edge clears the limb (42 Hz slam, full chord)
        light_sweep=(55.4, 59.4),           # daylight runs across the cloud tops towards the seat
        sun_flood=60.4,                     # the sun takes the frame
        join_sun=62.75,                     # Join 5 middle: sunlight fills the frame
        # 6. warp (62.50 - 74.50 s)
        warp_engage=64.2,                   # the stars begin to stretch
        gates=(65.6, 67.0, 68.2, 69.2, 70.0, 70.7, 71.3, 71.8),   # eight gates of light pass, each one sooner
        lightspeed=72.4,                    # everything is lines; the white ahead starts to grow
        join_white=74.25,                   # Join 6 middle: white fills the frame
        # 7. finale (74.00 - 90.00 s)
        implode=(74.6, 76.3),               # light and sound fall inward to one star
        silence=(76.3, 77.5),               # 1.20 s of exact digital zero while the star holds still
        detonate=77.5,                      # 40 Hz slam; a prismatic shockwave opens the last world
        brand_in=78.1,                      # WAVEFRONT
        sub_in=80.6,                        # A SOFTWARE DEFINED HOME THEATRE
        tag_in=83.4,                        # Immerse your senses; a halo circles overhead
        horizon_hold=86.5,                  # the chord settles before the fade
    ),
    fades=[(0.0, 0.75, "in"), (88.0, 90.0, "out")],
)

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
FILE_ORDER = ["FL", "FR", "C", "LFE", "TFL", "TFR", "SL", "SR"]   # 7.1 FLAC container order; heights ride in BL/BR

# ---------------------------------------------------------------------------------------------- shared by picture and sound
# Veils: the full-frame light of each hidden join, scene-linear BT.709 (1.0 = 100 nits). All about 70 nits: bright
# enough to fill the frame, low enough that fading into one in about a second stays well inside the flash check.
VEILS = {
    "join_caustic": (0.16, 0.80, 0.92),
    "join_gold": (1.05, 0.68, 0.20),
    "join_magenta": (1.50, 0.30, 1.30),
    "join_core": (0.92, 0.70, 0.42),
    "join_sun": (0.80, 0.72, 0.55),
    "join_white": (0.70, 0.70, 0.76),
}

# spark: the order of the roll call, each speaker's colour, and where it sits on the top-down map of the room
ROLL_CALL = ("C", "FL", "FR", "SR", "SL", "TFL", "TFR")
SPEAKER_TINT = {
    "C": (1.00, 1.00, 1.00), "FL": (0.25, 0.95, 1.00), "FR": (1.00, 0.80, 0.25), "SR": (1.00, 0.35, 0.30),
    "SL": (0.35, 1.00, 0.45), "TFL": (0.65, 0.45, 1.00), "TFR": (1.00, 0.40, 0.85),
}
RIPPLE_SPEED = 1.1          # map units a second (the frame is 2.1 units tall)


def speaker_map(name):
    """A speaker's place on spark's map: the seat is (0, 0), the screen wall is up."""
    x, y, _ = SPEAKERS[name]
    return (0.80 * x, 0.42 * y)


# swarm: the dense head of the swarm circles the seat clockwise seen from above; 0 degrees is dead ahead
SWARM_PERIOD = 4.0


def swarm_head(t):
    """Where the swarm's head is at film time t: (azimuth in degrees, height in metres, radius in metres)."""
    ev = TL.events
    az = 360.0 * (t - ev["orbit"][0]) / SWARM_PERIOD
    a0, a1 = ev["ascend"]
    u = min(1.0, max(0.0, (t - a0) / (a1 - a0)))
    u = u * u * (3 - 2 * u)
    height = 0.15 + 2.1 * u
    radius = 2.6 - 1.5 * u
    return az, height, radius


def swarm_look_up(t):
    """How far the swarm scene's camera looks up (radians): it follows the head to the ceiling and comes back down."""
    ev = TL.events
    a0, a1 = ev["ascend"]

    def s(a, b, x):
        u = min(1.0, max(0.0, (x - a) / (b - a)))
        return u * u * (3 - 2 * u)
    return 1.42 * s(a0 + 0.2, a0 + 1.8, t) * (1.0 - s(a1 - 0.5, ev["pour"] + 0.25, t))


# nebula: where each star ignites, as seen from the seat at that moment (x right, y forward, z up, metres)
STAR_BIRTHS = ((-1.5, 2.4, 0.9), (1.7, 2.2, 0.3), (0.2, 2.0, 1.9), (-0.5, 2.6, -0.1))

# warp: which side each gate passes closest on (x right, z up); the picture shifts the gate, the sound follows it
GATE_SIDE = ((-1.0, 0.2), (1.0, 0.2), (0.0, 1.0), (-1.0, 0.6), (1.0, 0.6), (0.0, 1.0), (-1.0, 0.3), (1.0, 0.3))
WARP_RATE = 0.42            # the flight's speed grows as exp(WARP_RATE * seconds since warp_engage)


def warp_distance(t):
    """How far the warp flight has gone by film time t (arbitrary units; 1 unit a second before warp_engage)."""
    t0 = TL.events["warp_engage"]
    if t <= t0:
        return t - t0
    return (math.exp(WARP_RATE * (t - t0)) - 1.0) / WARP_RATE


def warp_speed(t):
    t0 = TL.events["warp_engage"]
    return 1.0 if t <= t0 else math.exp(WARP_RATE * (t - t0))


BRAND = "WAVEFRONT"
SUBTITLE = "A SOFTWARE DEFINED HOME THEATRE"
TAGLINE = "Immerse your senses"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"      # the same faces as Horizon Rush's title
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
VOICE = []
