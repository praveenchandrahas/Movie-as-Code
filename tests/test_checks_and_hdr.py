import numpy as np
import pytest

from movie_as_code import checks, hdr


def test_pq_reference_points():
    # SMPTE ST 2084: 100 nits -> about 0.508, 1000 nits -> about 0.752, 10000 nits -> 1.0
    assert hdr.pq(100.0) == pytest.approx(0.5081, abs=2e-4)
    assert hdr.pq(1000.0) == pytest.approx(0.7518, abs=2e-4)
    assert hdr.pq(10000.0) == pytest.approx(1.0)
    assert hdr.pq_inverse(hdr.pq(203.0)) == pytest.approx(203.0, rel=1e-6)


def test_shoulder_never_exceeds_peak_and_leaves_lows_alone():
    v = np.array([10.0, 500.0, 900.0, 5000.0, 1e6], np.float32)
    s = hdr.shoulder(v, 1000.0)
    assert s[0] == 10.0 and s[1] == 500.0
    assert (s <= 1000.0).all()
    assert np.all(np.diff(s) > 0)


def test_flash_count():
    fps = 24
    steady = np.full(fps * 3, 50.0)
    assert checks.flash_count(steady, fps) == 0
    # 5 dark-bright cycles a second: 5 flashes a second, a fail
    blink = np.tile(np.r_[np.full(2, 5.0), np.full(3, 120.0)], fps)[: fps * 3]
    assert checks.flash_count(blink, fps) > 3
    # bright changes (both states above 160 nits) are not flashes under the rule
    bright = np.tile(np.r_[np.full(2, 300.0), np.full(3, 600.0)], fps)[: fps * 3]
    assert checks.flash_count(bright, fps) == 0


def test_seam():
    grey = np.full((18, 32, 3), 30.0, np.float32)
    same = checks.seam(grey, grey * 1.05)
    assert checks.seam_ok(same)
    busy = grey.copy()
    busy[:, 16:] = 900.0
    assert not checks.seam_ok(checks.seam(grey, busy))


def test_luminance_caps_the_sun():
    sun = np.full((2, 2, 3), 300000.0, np.float32)
    assert checks.luminance(sun).max() == pytest.approx(checks.HDR10_CEILING, rel=1e-4)
