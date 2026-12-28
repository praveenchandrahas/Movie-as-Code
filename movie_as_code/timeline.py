"""The film's one timeline: every time that picture and sound share, in seconds.

A film is a list of scenes on one clock. Scenes may overlap: where two overlap, the assembly crossfades them. That is a
hidden join: plan it where something fills the frame in both scenes (dark, cloud, spray, haze), so the crossfade cannot
be seen and the film reads as one continuous shot. Scenes that do not overlap are cuts (or black between them).

Nothing else in a film should hard-code a time: scenes, sound and assembly all read it from here."""
from dataclasses import dataclass, field

ENGINES = ("cycles", "eevee", "code")     # "code": frames computed by the scene itself (movie_as_code.shade), no Blender


@dataclass(frozen=True)
class Scene:
    name: str
    start: float
    end: float
    engine: str = "cycles"
    note: str = ""


@dataclass(frozen=True)
class Join:
    """Two overlapping scenes: `a` ends inside the overlap, `b` starts inside it."""
    a: str
    b: str
    start: float
    end: float

    @property
    def middle(self):
        return (self.start + self.end) / 2


@dataclass
class Timeline:
    fps: int
    duration: float
    scenes: list
    title: str = ""
    chapters: list = field(default_factory=list)   # [(time, name)]
    events: dict = field(default_factory=dict)     # name -> time (or a tuple of times), shared by picture and sound
    fades: list = field(default_factory=list)      # [(t0, t1, "in" | "out")]: the whole picture from or to black
    aspect: float = 16 / 9
    sample_rate: int = 48000

    def __post_init__(self):
        self.scenes = [s if isinstance(s, Scene) else Scene(*s) for s in self.scenes]
        self.validate()

    # ------------------------------------------------------------------ frames
    @property
    def frames(self):
        return int(round(self.duration * self.fps))

    def frame_of(self, t):
        """Film frame index (0-based) for film time t."""
        return int(round(t * self.fps))

    def scene(self, name):
        for s in self.scenes:
            if s.name == name:
                return s
        raise KeyError("no scene named %r (scenes: %s)" % (name, ", ".join(s.name for s in self.scenes)))

    def scene_frames(self, name):
        """How many frames a scene renders. Rounded in one place, so a scene whose length is not a whole number of
        frames (11.6 s at 24 fps is 278.4) never asks for one frame too many."""
        s = self.scene(name)
        return int(round((s.end - s.start) * self.fps))

    def scene_frame(self, name, t):
        """Frame number inside a scene's render (1-based) for film time t, clamped to the scene's frames."""
        s = self.scene(name)
        return max(1, min(int(round((t - s.start) * self.fps)) + 1, self.scene_frames(name)))

    def scene_time(self, name, f):
        """Film time of a scene's frame f (1-based)."""
        return self.scene(name).start + (f - 1) / self.fps

    def live(self, t):
        """Scenes on screen at film time t, earliest first."""
        return sorted([s for s in self.scenes if s.start <= t < s.end], key=lambda s: s.start)

    # ------------------------------------------------------------------ joins
    def joins(self):
        out = []
        ss = sorted(self.scenes, key=lambda s: s.start)
        for i, a in enumerate(ss):
            for b in ss[i + 1:]:
                if b.start < a.end:
                    out.append(Join(a.name, b.name, b.start, min(a.end, b.end)))
        return out

    def join_weight(self, t, join):
        """How much of scene b shows at time t inside a join: 0 at its start, 1 at its end, smooth in between."""
        w = (t - join.start) / max(join.end - join.start, 1e-9)
        w = min(1.0, max(0.0, w))
        return w * w * (3 - 2 * w)

    def fade_gain(self, t):
        g = 1.0
        for t0, t1, kind in self.fades:
            if t0 <= t < t1:
                x = (t - t0) / (t1 - t0)
                g *= (x if kind == "in" else 1 - x) ** 2
            elif kind == "in" and t < t0:
                g = 0.0
            elif kind == "out" and t >= t1:
                g = 0.0
        return g

    def event(self, name):
        return self.events[name]

    # ------------------------------------------------------------------ checks
    def validate(self):
        problems = []
        if self.fps <= 0 or self.duration <= 0:
            problems.append("fps and duration must be positive")
        names = [s.name for s in self.scenes]
        if len(set(names)) != len(names):
            problems.append("scene names must be unique")
        for s in self.scenes:
            if not s.name.isidentifier():
                problems.append("scene name %r must be a Python identifier (it is also a module name)" % s.name)
            if s.engine not in ENGINES:
                problems.append("scene %s: engine must be one of %s" % (s.name, ENGINES))
            if not (0 <= s.start < s.end <= self.duration + 1e-9):
                problems.append("scene %s: needs 0 <= start < end <= duration (%.3f)" % (s.name, self.duration))
        for j in self.joins():
            if (j.end - j.start) * self.fps < 1:
                problems.append("join %s/%s is shorter than one frame" % (j.a, j.b))
        for k in range(self.frames):
            if len(self.live(k / self.fps)) > 2:
                problems.append("more than two scenes overlap at %.3f s (a join is between two scenes)" % (k / self.fps))
                break
        for t, _ in self.chapters:
            if not 0 <= t < self.duration:
                problems.append("chapter at %.3f s is outside the film" % t)
        if problems:
            raise ValueError("timeline problems:\n  " + "\n  ".join(problems))

    def describe(self):
        lines = ["%s: %.2f s at %d fps, %d frames" % (self.title or "film", self.duration, self.fps, self.frames)]
        for s in sorted(self.scenes, key=lambda s: s.start):
            lines.append("  %-12s %7.2f - %7.2f s  %4d frames  %-6s %s" % (s.name, s.start, s.end, self.scene_frames(s.name),
                                                                           s.engine, s.note))
        for j in self.joins():
            lines.append("  join %s -> %s at %.2f - %.2f s (%d frames)" % (j.a, j.b, j.start, j.end,
                                                                         int(round((j.end - j.start) * self.fps))))
        return "\n".join(lines)
