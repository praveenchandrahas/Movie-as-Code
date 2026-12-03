import numpy as np
import pytest

from movie_as_code.sound import dsp
from movie_as_code.timeline import Scene, Timeline


def test_bs1770_reference_sine():
    # BS.1770: a 997 Hz sine at 0 dBFS in one channel reads -3.01 LKFS
    fs = 48000
    t = np.arange(fs * 5) / fs
    x = np.sin(2 * np.pi * 997 * t)[:, None]
    assert dsp.integrated_lufs(x, ["C"], fs) == pytest.approx(-3.01, abs=0.05)


def test_pan_is_constant_power():
    tl = Timeline(fps=24, duration=1.0, scenes=[Scene("s", 0, 1)])
    for layout in ("stereo", "5.1"):
        b = dsp.Bus(tl, layout)
        for az in (-170, -110, -30, 0, 15, 30, 70, 110, 180):
            g = b.gains(az)
            assert np.sum(g ** 2) == pytest.approx(1.0, abs=1e-9), (layout, az)
            if layout == "5.1":
                assert g[b.idx("LFE")] == 0.0
    b = dsp.Bus(tl, "5.1")
    assert b.gains(0)[b.idx("C")] == pytest.approx(1.0)
    assert b.gains(-30)[b.idx("L")] == pytest.approx(1.0)


def test_normalize_and_write_read(tmp_path):
    fs = 48000
    x = np.random.default_rng(0).standard_normal((fs, 2)) * 0.1
    y = dsp.normalize(x, -3.0)
    assert dsp.true_peak_db(y) == pytest.approx(-3.0, abs=0.01)
    p = tmp_path / "t.wav"
    dsp.write24(str(p), y, fs)
    z = dsp.load(str(p), fs)
    assert z.shape == y.shape
    assert np.max(np.abs(z - y)) < 1e-5


def test_example_mix_builds():
    from movie_as_code import film
    import importlib.util
    f = film.load("films/example")
    spec = importlib.util.spec_from_file_location("s", "films/example/sound.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    b = m.mix(f.TL, "stereo")
    assert b.x.shape == (int(f.TL.duration * f.TL.sample_rate), 2)
    assert np.isfinite(b.x).all() and np.abs(b.x).max() > 0
