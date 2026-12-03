"""End to end without Blender: synthetic EXR frames for a tiny two-scene film, assembled to HDR10 and SDR."""
import json
import os
import shutil
import subprocess
import sys
import textwrap

import numpy as np
import pytest

from movie_as_code import exr

pytestmark = pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")


def make_film(root):
    os.makedirs(os.path.join(root, "scenes"))
    with open(os.path.join(root, "film.py"), "w") as f:
        f.write(textwrap.dedent("""
            from movie_as_code.timeline import Scene, Timeline
            TL = Timeline(fps=12, duration=3.0, title="test", scenes=[Scene("one", 0.0, 1.75), Scene("two", 1.5, 3.0)],
                          chapters=[(0.0, "One"), (1.5, "Two")])
        """))
    return root


def frames(tl, root, w=64, h=36, other_engine=False):
    os.makedirs(root, exist_ok=True)
    for s in tl.scenes:
        for f in range(1, tl.scene_frames(s.name) + 1):
            img = np.full((h, w, 3), 0.3 if s.name == "one" else 0.32, np.float32)   # 30 / 32 nits: a filled join
            exr.write(os.path.join(root, "%s_%s_%04d.exr" % (s.name, s.engine, f)), img)
    if other_engine:
        exr.write(os.path.join(root, "two_eevee_0001.exr"), np.full((h, w, 3), 50.0, np.float32))


def run(*args):
    return subprocess.run([sys.executable, "-m", "movie_as_code.assemble", *args], capture_output=True, text=True,
                          cwd=os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def test_assemble_end_to_end(tmp_path):
    film_dir = make_film(str(tmp_path / "film"))
    from movie_as_code import film
    tl = film.load(film_dir).TL
    frames(tl, str(tmp_path / "frames"), other_engine=True)
    out = str(tmp_path / "out" / "cut")
    r = run(film_dir, "--frames", str(tmp_path / "frames"), "--out", out, "--no-audio", "--sdr", "--width", "64")
    assert r.returncode == 0, r.stdout + r.stderr
    rep = json.load(open(out + "-report.json"))
    assert rep["missing"] == 0
    assert rep["other_engine_frames_left_out"] == 1
    assert rep["flash_check"] == "pass"
    assert rep["joins"] and rep["joins_ok"]
    for suffix in ("-hdr10.mkv", "-sdr.mkv"):
        assert os.path.getsize(out + suffix) > 0
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries",
                            "stream=color_transfer,color_primaries,pix_fmt", "-of", "json", out + "-hdr10.mkv"],
                           capture_output=True, text=True, check=True)
    st = json.loads(probe.stdout)["streams"][0]
    assert st["color_transfer"] == "smpte2084" and st["color_primaries"] == "bt2020"


def test_assemble_stops_on_missing_frames(tmp_path):
    film_dir = make_film(str(tmp_path / "film"))
    os.makedirs(tmp_path / "empty")
    r = run(film_dir, "--frames", str(tmp_path / "empty"), "--out", str(tmp_path / "x"), "--no-audio", "--width", "64")
    assert r.returncode != 0 and "missing frame" in (r.stdout + r.stderr)
