"""Through: the kit's example film (24 s). One continuous shot in two rendered scenes with one hidden join.

Above a field of cloud at sunrise, the camera glides, then dives into a cloud. Inside it (where the frame is filled
with the same grey in both scenes) the first scene hands over to the second. It comes out of the cloud base over the
sea, pulls level, and the title rises in front of the sun.

Everything that picture and sound share is here. world.py holds the camera path and the cloud field both scenes use."""
from movie_as_code.timeline import Scene, Timeline

TL = Timeline(
    fps=24,
    duration=24.0,
    title="Through (a Movie as Code example)",
    scenes=[
        Scene("above", 0.0, 12.5, "cycles", "above the clouds at sunrise; the dive into one"),
        Scene("below", 12.0, 24.0, "cycles", "out of the cloud base over the sea; the title"),
    ],
    chapters=[(0.0, "Above"), (11.0, "Through"), (15.0, "Below")],
    events=dict(
        dive=6.0,            # the camera tips down towards a cloud
        enter=10.8,          # it enters the cloud
        core=12.25,          # the middle of the hidden join, deep inside the cloud
        out=13.7,            # it comes out of the cloud base
        level=17.5,          # level over the sea
        title_in=18.2,       # MOVIE AS CODE
        sub_in=19.6,         # the line under it
        title_out=22.2,      # the title fades with the picture
    ),
    fades=[(0.0, 1.2, "in"), (22.6, 24.0, "out")],
)

# The cost test (cloud/gpu.py test) renders these moments: the busiest of each scene.
GPU_TEST = {"above": [3.0, 10.0], "below": [15.0, 19.0]}

TITLE = "MOVIE AS CODE"
SUBTITLE = "every frame built, not generated"
