"""Wavefront: Glowing Sea (40 s). A night ocean lit by its own water: rain, a distant storm, one great wave, calm.

Three rendered scenes and two hidden joins: the camera dips under a swell (dark water fills the frame), and the great
wave breaks over it (glowing spray fills the frame). Every time that picture and sound share is here."""
from movie_as_code.timeline import Scene, Timeline

TL = Timeline(
    fps=24,
    duration=40.0,
    title="Wavefront: Glowing Sea",
    scenes=[
        Scene("still", 0.0, 14.0, "cycles", "black water; the first drops light it; rain begins; dip under a swell"),
        Scene("storm", 13.5, 28.0, "cycles", "glowing crests, heavy rain, distant lightning; the great wave breaks"),
        Scene("calm", 27.5, 40.0, "cycles", "the rain stops, stars open, the glow settles; the title"),
    ],
    chapters=[(0.0, "Still"), (13.75, "Storm"), (27.75, "Calm")],
    events=dict(
        first_drop=2.0,                   # one drop, one ring of blue light
        rain_in=5.0,                      # rain begins and builds
        dip=12.5,                         # the camera drops into a rising swell
        under=13.75,                      # middle of the first join, under water
        surface=14.8,                     # back above, into the storm
        lightning=(17.0, 20.5, 23.0),     # far off; thunder follows each in the sound
        wave_rise=22.5,                   # the great wave rears up ahead
        wave_break=27.0,                  # its lip falls over the camera
        spray=27.75,                      # middle of the second join, inside the spray
        rain_out=29.5,                    # the rain thins to nothing
        stars=31.0,                       # the cloud opens
        title_in=33.0,                    # WAVEFRONT
        sub_in=34.5,                      # Immerse your senses
        title_out=38.5,
    ),
    fades=[(0.0, 1.0, "in"), (38.5, 40.0, "out")],
)

TITLE = "WAVEFRONT"
SUBTITLE = "Immerse your senses"

# The cost test (cloud/gpu.py test) renders these moments: the busiest of each scene.
GPU_TEST = {"still": [8.0, 12.5], "storm": [20.5, 26.5], "calm": [29.0, 35.0]}
