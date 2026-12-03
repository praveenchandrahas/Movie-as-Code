import argparse
import importlib.util
import json
import os
import sys

import numpy as np

from .. import film as filmlib
from . import __doc__ as DOC, dsp


def main(argv=None):
    ap = argparse.ArgumentParser(description=DOC.split("\n")[0])
    ap.add_argument("film")
    ap.add_argument("--out", required=True)
    ap.add_argument("--layout", default="stereo", choices=list(dsp.LAYOUTS))
    ap.add_argument("--peak", type=float, default=-1.0, help="true peak of the finished mix, dBTP")
    a = ap.parse_args(argv)
    film = filmlib.load(a.film)
    f = os.path.join(film.PATH, "sound.py")
    if not os.path.exists(f):
        sys.exit("%s has no sound.py; give assemble a music file with --audio instead, or --no-audio" % film.PATH)
    spec = importlib.util.spec_from_file_location("film_sound", f)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    print("building the %s mix of %s (%.1f s) ..." % (a.layout, film.TL.title or "the film", film.TL.duration), flush=True)
    x = mod.mix(film.TL, a.layout)
    x = x.x if isinstance(x, dsp.Bus) else np.asarray(x, float)
    names = dsp.LAYOUTS[a.layout]
    if x.ndim != 2 or x.shape[1] != len(names):
        sys.exit("mix() returned shape %s; expected (samples, %d) for %s" % (x.shape, len(names), a.layout))
    x = dsp.normalize(x, a.peak)
    dsp.write24(a.out, x, film.TL.sample_rate)
    rep = {"layout": a.layout, "seconds": round(len(x) / film.TL.sample_rate, 2),
           "true_peak_dbtp": round(dsp.true_peak_db(x), 2),
           "integrated_lufs": round(dsp.integrated_lufs(x, names, film.TL.sample_rate), 1),
           "short_term_max_lufs": round(dsp.short_term_max(x, names, film.TL.sample_rate), 1)}
    print(json.dumps(rep), flush=True)


if __name__ == "__main__":
    main()
