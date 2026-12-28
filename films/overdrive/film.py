"""Wavefront: Overdrive (90 s). A music video for the WAVEFRONT 5.1.2 home theatre, made of pure code.

A track drives everything: 128 beats a minute, 48 bars, so one bar is 1.875 s, which is exactly 45 frames at 24 fps.
Picture and sound read the same grid from here: where the bars fall, when the kick, clap and hats play, which chord
is sounding, how hard the piece is pushing. Scenes change on bar lines with hard cuts (no hidden joins in this film).

  bars  1 -  8   silk        intro: points of light weave into ribbons
  bars  9 - 16   dive        build: a dive into the Mandelbrot set; the kick comes in, the zoom runs away with the riser
  bars 17 - 24   lattice     drop 1: flight down a tunnel cut through a gyroid
  bars 25 - 32   marble      break: liquid ink and gold; it freezes for 1.2 s of digital silence
  bars 33 - 40   cathedral   drop 2: flight down an endless fractal corridor
  bars 41 - 48   crown       the silk at full strength; WAVEFRONT from bar 45

The projector this is for is weakest in dark scenes and strongest in bright, saturated ones, so nothing here is
black: level(t) is the mean light every frame is held to (see world.finish)."""
import bisect
import math

from movie_as_code.timeline import Scene, Timeline

BPM = 128.0
BEAT = 60.0 / BPM               # 0.46875 s
BAR = 4 * BEAT                  # 1.875 s
BARS = 48


def bar(n, beat=0.0):
    """Film time of bar n (the first bar is 1), plus some beats."""
    return (n - 1) * BAR + beat * BEAT


TL = Timeline(
    fps=24,
    duration=bar(BARS + 1),
    title="Wavefront: Overdrive",
    aspect=16 / 9,
    sample_rate=48000,
    scenes=[
        Scene("silk", bar(1), bar(9), "code", "intro: points of light weave into ribbons of silk"),
        Scene("dive", bar(9), bar(17), "code", "build: a dive into the Mandelbrot set that runs away with the riser"),
        Scene("lattice", bar(17), bar(25), "code", "drop 1: flight down a tunnel cut through a gyroid"),
        Scene("marble", bar(25), bar(33), "code", "break: liquid ink and gold veins; frozen for the silence"),
        Scene("cathedral", bar(33), bar(41), "code", "drop 2: flight down an endless fractal corridor"),
        Scene("crown", bar(41), bar(49), "code", "the silk at full strength, then WAVEFRONT"),
    ],
    chapters=[(bar(1), "Silk"), (bar(9), "Dive"), (bar(17), "Lattice"), (bar(25), "Marble"), (bar(33), "Cathedral"),
              (bar(41), "Crown")],
    events=dict(
        build=bar(9),
        riser1=(bar(15), bar(17)),          # two bars of riser and snare roll into drop 1
        gap1=bar(16, 3.0),                  # the last beat before drop 1: everything stops but the tail
        drop1=bar(17),
        breakdown=bar(25),
        riser2=(bar(31), bar(33) - 1.2),    # the roll into the silence
        silence=(bar(33) - 1.2, bar(33)),   # 1.20 s of exact digital zero; the picture holds still
        drop2=bar(33),
        crown=bar(41),
        last_hit=bar(45),                   # the final downbeat: WAVEFRONT
        sub_in=bar(46),                     # A SOFTWARE DEFINED HOME THEATRE
        tag_in=bar(47),                     # Immerse your senses
    ),
    fades=[(0.0, 0.5, "in"), (bar(49) - 1.6, bar(49), "out")],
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
RING = ("C", "FR", "SR", "SL", "FL")            # the ear-level speakers, clockwise from the front


# ---------------------------------------------------------------------------------------------- the grid
def _grid():
    kicks, claps, hats = [], [], []
    for b in range(9, 46):
        if 25 <= b <= 28:
            continue                                    # the break has no kick
        if b == 45:
            beats = (0,)                                # the last hit
        elif b == 16:
            beats = (0, 1, 2)                           # the gap before drop 1
        elif b in (29, 30):
            beats = (0, 2)                              # half time as the break starts to climb
        elif b == 32:
            beats = (0, 1)                              # then the roll, then silence
        else:
            beats = (0, 1, 2, 3)
        kicks += [bar(b, k) for k in beats]
        if (11 <= b <= 15) or (17 <= b <= 24) or (33 <= b <= 44):
            claps += [bar(b, 1), bar(b, 3)]
        if (13 <= b <= 15) or (17 <= b <= 24) or (33 <= b <= 44):
            hats += [bar(b, k + 0.5) for k in range(4)]
    return kicks, claps, hats


KICKS, CLAPS, HATS = _grid()
CHORDS = ("Am", "F", "G", "Em")                 # one bar each, round and round
ROOTS = {"Am": 55.0, "F": 43.654, "G": 48.999, "Em": 41.203}       # the sub's notes: all inside 38 - 55 Hz


def _since(times, t):
    i = bisect.bisect_right(times, t + 1e-9) - 1
    return t - times[i] if i >= 0 else 1e9


def kick(t, tau=0.11):
    """1 at each kick, dying away over about tau seconds."""
    d = _since(KICKS, t)
    return math.exp(-d / tau) if d < 10 * tau else 0.0


def clap(t, tau=0.09):
    d = _since(CLAPS, t)
    return math.exp(-d / tau) if d < 10 * tau else 0.0


def hat(t, tau=0.05):
    d = _since(HATS, t)
    return math.exp(-d / tau) if d < 10 * tau else 0.0


def kicks_so_far(t):
    """How many kicks have landed by t, with a smooth ramp over each one (for motion that lurches on the beat)."""
    i = bisect.bisect_right(KICKS, t + 1e-9)
    if i == 0:
        return 0.0
    return i - math.exp(-(t - KICKS[i - 1]) / 0.09)


def where(t):
    """(bar number from 1, beat inside the bar 0..4) at film time t."""
    b = min(max(t, 0.0) / BAR, BARS - 1e-9)
    return int(b) + 1, (b - int(b)) * 4.0


def chord(t):
    return CHORDS[(where(t)[0] - 1) % 4]


def smooth(a, b, x):
    u = min(1.0, max(0.0, (x - a) / (b - a)))
    return u * u * (3.0 - 2.0 * u)


def frozen(t):
    """The time the picture shows: it stops dead for the silence."""
    s0, _ = TL.events["silence"]
    return min(t, s0) if t < TL.events["drop2"] else t


def riser(t):
    """0..1 through each riser."""
    ev = TL.events
    for a, b in (ev["riser1"], ev["riser2"]):
        if a <= t < b:
            return (t - a) / (b - a)
    return 0.0


def level(t):
    """The mean light of the frame at t, scene-linear (1.0 = 100 nits). Never dark; lifts a little with each kick.
    About a third of white is as bright as a frame of saturated colour can be: any brighter and it has to go pale."""
    ev = TL.events
    base = (0.24 + 0.07 * smooth(0.0, bar(9), t) + 0.06 * smooth(bar(9), bar(17), t) + 0.04 * smooth(bar(17) - 0.01, bar(17), t)
            - 0.10 * smooth(bar(25) - 0.01, bar(25), t) + 0.06 * smooth(bar(29), ev["silence"][0], t)
            + 0.07 * smooth(bar(33) - 0.01, bar(33), t) - 0.08 * smooth(bar(45), bar(46), t))
    return base * (1.0 + 0.07 * kick(t, 0.14))


BRAND = "WAVEFRONT"
SUBTITLE = "A SOFTWARE DEFINED HOME THEATRE"
TAGLINE = "Immerse your senses"
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"      # the same faces as the other Wavefront films
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"
VOICE = []
