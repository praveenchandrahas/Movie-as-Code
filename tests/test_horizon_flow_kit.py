import json
import os
import sys

import numpy as np

from movie_as_code import film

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
