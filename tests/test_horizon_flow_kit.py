import importlib.util
import json
import os
import sys

import numpy as np

from movie_as_code import film
from movie_as_code.sound import dsp

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
TOOLS = os.path.join(ROOT, "films", "horizon", "tools")
if TOOLS not in sys.path:
    sys.path.insert(0, TOOLS)

import flow_kit  # noqa: E402


def test_sdr8_to_linear_nits_monotonic_and_lifted():
    vals = np.arange(256, dtype=np.uint8)[:, None, None]
    rgb = np.repeat(vals, 3, axis=2)
    nits = flow_kit.sdr8_to_linear_nits(rgb)[:, 0, 0]
    assert nits[0] == 0.0
    assert np.all(np.diff(nits) > 0)
    assert nits[128] < 100.0
    assert nits[255] > 250.0


def test_takes_manifest_matches_horizon_timeline():
    mod = film.load("films/horizon")
    tl = mod.TL
    man = json.load(open(flow_kit.MANIFEST))
    assert man["fps"] == tl.fps
    assert list(man["scenes"].keys()) == list(mod.FLOW_SCENES)

    prev_end = None
    for name in mod.FLOW_SCENES:
        entry = man["scenes"][name]
        assert tl.scene_frames(name) == man["target_frames"]
        s = tl.scene(name)
        assert entry["start_s"] == s.start and entry["end_s"] == s.end
        if prev_end is not None:
            assert entry["start_anchor"] == prev_end
        prev_end = entry["end_anchor"]
        assert len(entry["prompt"]) > 80
        assert entry.get("chosen") == "t1"


def test_temporal_deflicker_smooths_single_frame_dip():
    seq = np.full((12, 4, 4, 3), 100.0, dtype=np.float32)
    seq[6] = 60.0
    fixed = flow_kit.temporal_deflicker(seq, sigma=2.0)
    assert fixed[6].mean() > seq[6].mean()
    assert abs(float(fixed[0].mean()) - 100.0) < 3.0


def test_apply_join_eases_locks_join_middles():
    seq = np.full((186, 4, 4, 3), 50.0, dtype=np.float32)
    start_anchor = np.full((4, 4, 3), 120.0, dtype=np.float32)
    end_anchor = np.full((4, 4, 3), 210.0, dtype=np.float32)
    eased = flow_kit.apply_join_eases(seq, start_nits=start_anchor, end_nits=end_anchor)
    assert np.allclose(eased[6], start_anchor, atol=1e-4)
    assert np.allclose(eased[180], end_anchor, atol=1e-4)
    assert np.allclose(eased[90], 50.0, atol=1e-4)
    assert 50.0 < float(eased[12].mean()) < 120.0
    assert 50.0 < float(eased[171].mean()) < 210.0


def test_deepen_voice_lowers_pitch_and_adds_sub_bass():
    spec = importlib.util.spec_from_file_location("horizon_sound", os.path.join(ROOT, "films", "horizon", "sound.py"))
    hs = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(hs)
    fs = 48000
    t = np.arange(fs) / fs
    synth = np.sin(2.0 * np.pi * 140.0 * t) * dsp.env(fs, 0.05, 0.1, fs)
    vo_main, vo_warm, vo_lfe = hs._deepen_voice(synth, fs)
    assert len(vo_main) > int(1.14 * len(synth))
    assert len(vo_warm) == len(vo_main) and len(vo_lfe) == len(vo_main)
    sub_energy = float(np.sqrt(np.mean(dsp.filt(vo_lfe, "lowpass", 100.0, fs, 2) ** 2)))
    assert sub_energy > 0.15
