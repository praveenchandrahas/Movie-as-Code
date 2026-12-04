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


def test_vbap_512_constant_power_and_heights():
    dirs = [dsp.SPEAKERS_512[n] for n in dsp.VBAP_ORDER_512]
    vb = dsp.Vbap(dirs)
    for d in [(0, 1, 0), (-1, 0, 0), (1, 0, 0), (0, -1, 0), (0, 0.3, 1.0), (0.5, 0.2, 0.7)]:
        g = vb.gains(d)
        assert np.sum(g ** 2) == pytest.approx(1.0, abs=1e-9)
    g_up = vb.gains((0.0, 0.3, 1.0))
    tfl_idx = dsp.VBAP_ORDER_512.index("TFL")
    tfr_idx = dsp.VBAP_ORDER_512.index("TFR")
    assert g_up[tfl_idx] ** 2 + g_up[tfr_idx] ** 2 > 0.7
    g_tfr = vb.gains(dsp.SPEAKERS_512["TFR"])
    assert g_tfr[tfr_idx] > 0.9
    tl = Timeline(fps=24, duration=1.0, scenes=[Scene("s", 0, 1)])
    b = dsp.Bus(tl, "5.1.2")
    assert b.gains(0)[b.idx("LFE")] == 0.0


def test_place3d_and_decorrelated_bed():
    tl = Timeline(fps=24, duration=1.5, scenes=[Scene("s", 0, 1.5)])
    fs = tl.sample_rate
    src = dsp.filt(dsp.pink(1.0, fs, seed=11), "bandpass", [300, 5000], fs, 2) * 0.2

    def path(t):
        a = 2 * np.pi * t
        return (1.6 * np.sin(a), 1.6 * np.cos(a), 0.7 + 0.6 * np.sin(a))

    for layout in ("5.1.2", "5.1", "stereo"):
        b = dsp.Bus(tl, layout)
        b.place3d(src, 0.1, path, gain=0.8, phase_cue=True, doppler=True)
        assert np.isfinite(b.x).all() and np.abs(b.x).max() > 0
        if layout == "5.1.2":
            # Verify channels are non-identical
            assert not np.allclose(b.x[:, b.idx("FL")], b.x[:, b.idx("FR")])
            assert np.abs(b.x[:, b.idx("TFL")]).max() > 0

    b_bed = dsp.Bus(tl, "5.1.2")
    bed_src = dsp.filt(dsp.pink(1.2, fs, seed=12), "highpass", 150.0, fs, 4) * 0.15
    b_bed.decorrelated_bed(bed_src, 0.1, gain=0.9)
    main_names = ["FL", "FR", "C", "TFL", "TFR", "SL", "SR"]
    idxs = [b_bed.idx(n) for n in main_names]
    max_corr = 0.0
    for i in range(len(idxs)):
        for j in range(i + 1, len(idxs)):
            a_sig = b_bed.x[:, idxs[i]]
            b_sig = b_bed.x[:, idxs[j]]
            corr = abs(np.dot(a_sig, b_sig) / (np.linalg.norm(a_sig) * np.linalg.norm(b_sig) + 1e-12))
            max_corr = max(max_corr, corr)
    assert max_corr < 0.25

    b_lfe = dsp.Bus(tl, "5.1.2")
    b_lfe.lfe_sculpt(dsp.thump(60, 40, 0.8, sweep=12, decay=4, fs=fs), 0.1, gain=0.8)
    assert np.isfinite(b_lfe.x).all() and np.abs(b_lfe.x[:, b_lfe.idx("LFE")]).max() > 0


def test_horizon_mix_builds_and_silence():
    from movie_as_code import film
    import importlib.util
    f = film.load("films/horizon")
    spec = importlib.util.spec_from_file_location("hs", "films/horizon/sound.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    fs = f.TL.sample_rate
    i0, i1 = int(round(45.85 * fs)), int(round(46.95 * fs))
    for layout, ch in (("5.1.2", 8), ("stereo", 2)):
        b = m.mix(f.TL, layout)
        assert b.x.shape == (int(round(f.TL.duration * fs)), ch)
        assert np.isfinite(b.x).all() and np.abs(b.x).max() > 0
        assert np.all(b.x[i0:i1] == 0.0)
