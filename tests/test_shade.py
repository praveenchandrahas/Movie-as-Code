"""The pure-code engine: a scene that computes its own frames (python -m movie_as_code.shade)."""
import os
import textwrap

import numpy as np
import pytest

from movie_as_code import exr, film as filmlib, shade
from movie_as_code.timeline import Scene, Timeline

FILM = """
from movie_as_code.timeline import Scene, Timeline
TL = Timeline(fps=4, duration=2.0, scenes=[Scene("a", 0.0, 1.25, "code"), Scene("b", 0.75, 2.0, "code")])
"""
SCENE = """
import numpy as np
def frame(ctx, f, W, H):
    return np.full((H, W, 3), {level} + 0.01 * f, np.float32)
"""


def make_film(tmp_path):
    d = tmp_path / "film"
    (d / "scenes").mkdir(parents=True)
    (d / "film.py").write_text(textwrap.dedent(FILM))
    (d / "scenes" / "a.py").write_text(textwrap.dedent(SCENE.format(level=1.0)))
    (d / "scenes" / "b.py").write_text(textwrap.dedent(SCENE.format(level=2.0)))
    return str(d)


def test_timeline_takes_code_scenes():
    tl = Timeline(fps=24, duration=2.0, scenes=[Scene("a", 0.0, 2.0, "code")])
    assert tl.scene("a").engine == "code"
    with pytest.raises(ValueError):
        Timeline(fps=24, duration=2.0, scenes=[Scene("a", 0.0, 2.0, "sketch")])


def test_shade_writes_named_linear_frames(tmp_path):
    film = make_film(tmp_path)
    out = str(tmp_path / "frames")
    shade.main([film, "a", "--frames", "all", "--res", "32x18", "--out", out])
    names = sorted(os.listdir(out))
    assert names == ["a_code_%04d.exr" % f for f in range(1, 6)]            # 1.25 s at 4 fps
    img = exr.read(os.path.join(out, "a_code_0003.exr"))
    assert img.shape == (18, 32, 3)
    assert np.allclose(img, 1.03, atol=2e-3)                                # scene-linear values survive


def test_shade_shards_and_resumes(tmp_path):
    film = make_film(tmp_path)
    out = str(tmp_path / "frames")
    shade.main([film, "b", "--frames", "all", "--res", "16x10", "--out", out, "--shard", "1/2"])
    assert sorted(os.listdir(out)) == ["b_code_0001.exr", "b_code_0003.exr", "b_code_0005.exr"]
    stamp = os.path.getmtime(os.path.join(out, "b_code_0001.exr"))
    shade.main([film, "b", "--frames", "all", "--res", "16x10", "--out", out, "--resume"])
    assert len(os.listdir(out)) == 5
    assert os.path.getmtime(os.path.join(out, "b_code_0001.exr")) == stamp   # an existing frame is left alone


def test_shade_refuses_a_blender_scene(tmp_path):
    film = make_film(tmp_path)
    p = os.path.join(film, "film.py")
    open(p, "w").write(open(p).read().replace('Scene("a", 0.0, 1.25, "code")', 'Scene("a", 0.0, 1.25, "cycles")'))
    with pytest.raises(SystemExit):
        shade.main([film, "a", "--out", str(tmp_path / "x")])


def test_first_light_timeline_is_whole():
    """Every join of First Light has its event at the join's middle and a veil; every scene has a module."""
    here = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "films", "firstlight")
    film = filmlib.load(here)
    tl = film.TL
    assert tl.frames == 2160 and all(s.engine == "code" for s in tl.scenes)
    joins = tl.joins()
    assert len(joins) == len(tl.scenes) - 1 == len(film.VEILS)
    middles = sorted(tl.events[k] for k in film.VEILS)
    assert middles == pytest.approx([j.middle for j in joins])
    for s in tl.scenes:
        assert "def frame(ctx, f, W, H)" in open(os.path.join(here, "scenes", s.name + ".py")).read()
    s0, s1 = tl.events["silence"]
    assert s1 == tl.events["detonate"] and s1 - s0 == pytest.approx(1.2)
    az0, _, _ = film.swarm_head(tl.events["orbit"][0])
    az1, h1, r1 = film.swarm_head(tl.events["ascend"][1])
    assert az0 == 0.0 and h1 > 2.0 and r1 < 1.5                              # ahead at the start; overhead at the end
    assert len(film.GATE_SIDE) == len(tl.events["gates"]) and len(film.STAR_BIRTHS) == len(tl.events["star_births"])


def test_overdrive_grid_is_whole():
    """Overdrive's picture and sound share one grid: bars on frames, scenes on bars, the silence before drop 2."""
    here = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "films", "overdrive")
    film = filmlib.load(here)
    tl = film.TL
    assert film.BAR * tl.fps == pytest.approx(45.0) and tl.frames == 2160
    assert tl.joins() == []                                               # hard cuts only
    for s in tl.scenes:
        assert (s.start / film.BAR) == pytest.approx(round(s.start / film.BAR))
        assert "def frame(ctx, f, W, H)" in open(os.path.join(here, "scenes", s.name + ".py")).read()
    s0, s1 = tl.events["silence"]
    assert s1 == tl.events["drop2"] and s1 - s0 == pytest.approx(1.2)
    assert not [t for t in film.KICKS + film.CLAPS + film.HATS if s0 - 1e-6 <= t < s1 - 1e-6]
    assert film.KICKS == sorted(film.KICKS) and film.kick(film.KICKS[0]) == pytest.approx(1.0)
    assert film.frozen(s0 + 0.5) == s0 and film.frozen(s1 + 0.5) == s1 + 0.5
    assert all(38.0 <= f <= 55.0 for f in film.ROOTS.values())           # the room's subwoofer rules
    levels = [film.level(t) for t in np.arange(0.0, tl.duration, 0.05)]
    assert 0.2 < min(levels) and max(levels) < 0.5                        # never dark, never so bright it goes pale
