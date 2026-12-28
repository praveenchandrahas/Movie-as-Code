"""Loading a film folder.

A film is a folder:
    film.py          defines TL = Timeline(...) and anything else the film's scenes and sound share
    scenes/NAME.py   one module per scene in the timeline, with build(sc, ctx) (runs inside Blender), or, for a
                     scene whose engine is "code", frame(ctx, f, W, H) -> the picture as numbers (movie_as_code.shade)
    sound.py         optional: mix(tl, layout) -> numpy array (samples, channels) of the soundtrack
"""
import importlib.util
import os
import sys
from types import SimpleNamespace


def load(path):
    """Import a film folder's film.py and return the module (it must define TL)."""
    path = os.path.abspath(path)
    f = os.path.join(path, "film.py")
    if not os.path.exists(f):
        sys.exit("%s has no film.py (a film folder holds film.py, scenes/ and optionally sound.py)" % path)
    if path not in sys.path:
        sys.path.insert(0, path)
    spec = importlib.util.spec_from_file_location("film", f)
    mod = importlib.util.module_from_spec(spec)
    sys.modules["film"] = mod
    spec.loader.exec_module(mod)
    if not hasattr(mod, "TL"):
        sys.exit("%s does not define TL (the film's Timeline)" % f)
    mod.PATH = path
    return mod


def scene_module(film, name):
    film.TL.scene(name)                       # fails clearly if the timeline has no such scene
    f = os.path.join(film.PATH, "scenes", name + ".py")
    if not os.path.exists(f):
        sys.exit("scene %s is in the timeline but %s does not exist" % (name, f))
    spec = importlib.util.spec_from_file_location("scene_" + name, f)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    if not (hasattr(mod, "build") or hasattr(mod, "frame")):
        sys.exit("%s has no build(sc, ctx) (Blender) or frame(ctx, f, W, H) (pure code)" % f)
    return mod


def context(film, name, draft=False):
    """What a scene's build(sc, ctx) gets: the timeline, its own scene, frame and time helpers."""
    tl = film.TL
    s = tl.scene(name)
    return SimpleNamespace(
        film=film, tl=tl, scene=s, n=tl.scene_frames(name), fps=tl.fps, draft=draft,
        t=lambda f: tl.scene_time(name, f),          # film time of this scene's frame f
        f=lambda t: tl.scene_frame(name, t),         # this scene's frame at film time t
        ev=tl.events,
    )
