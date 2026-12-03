import pytest

from movie_as_code.timeline import Scene, Timeline


def tl(**kw):
    args = dict(fps=24, duration=20.0, scenes=[Scene("a", 0.0, 10.5), Scene("b", 10.0, 20.0)])
    args.update(kw)
    return Timeline(**args)


def test_frames_and_scene_frames():
    t = tl()
    assert t.frames == 480
    assert t.scene_frames("a") == 252
    assert t.scene_frames("b") == 240


def test_scene_frame_is_clamped_when_length_is_not_whole_frames():
    # 11.6 s at 24 fps is 278.4 frames: the last moment must not ask for frame 280
    t = Timeline(fps=24, duration=12.0, scenes=[Scene("s", 0.0, 11.6)])
    assert t.scene_frames("s") == 278
    assert t.scene_frame("s", 11.599) == 278


def test_scene_time_and_frame_round_trip():
    t = tl()
    for f in (1, 2, 100, 240):
        assert t.scene_frame("b", t.scene_time("b", f)) == f


def test_joins_and_weights():
    t = tl()
    (j,) = t.joins()
    assert (j.a, j.b, j.start, j.end) == ("a", "b", 10.0, 10.5)
    assert t.join_weight(10.0, j) == 0.0
    assert t.join_weight(10.5, j) == 1.0
    assert t.join_weight(10.25, j) == pytest.approx(0.5)
    assert [s.name for s in t.live(10.2)] == ["a", "b"]


def test_fades():
    t = tl(fades=[(0.0, 1.0, "in"), (19.0, 20.0, "out")])
    assert t.fade_gain(0.0) == 0.0
    assert t.fade_gain(5.0) == 1.0
    assert t.fade_gain(19.5) == pytest.approx(0.25)


@pytest.mark.parametrize("scenes,msg", [
    ([Scene("a", 0, 5), Scene("a", 5, 10)], "unique"),
    ([Scene("bad name", 0, 5)], "identifier"),
    ([Scene("a", 0, 30)], "duration"),
    ([Scene("a", 0, 5, "povray")], "engine"),
    ([Scene("a", 0, 6), Scene("b", 4, 8), Scene("c", 5, 9)], "more than two"),
    ([Scene("a", 0, 5.01), Scene("b", 5.0, 10)], "shorter than one frame"),
])
def test_validation(scenes, msg):
    with pytest.raises(ValueError, match=msg):
        Timeline(fps=24, duration=20.0, scenes=scenes)


def test_example_film_loads():
    from movie_as_code import film
    f = film.load("films/example")
    assert f.TL.frames == 576
    assert len(f.TL.joins()) == 1
    j = f.TL.joins()[0]
    assert j.start <= f.TL.events["core"] <= j.end
