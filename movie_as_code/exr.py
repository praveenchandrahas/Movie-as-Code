"""Scene-linear EXR frames (1.0 = 100 nits) to numbers and to SDR previews.

usage: python -m movie_as_code.exr OUT.png FRAME.exr [FRAME.exr ...]     (a contact sheet of the frames)
"""
import sys

import numpy as np


def read(path):
    """An EXR frame as H x W x 3 float32, scene-linear (1.0 = 100 nits)."""
    import OpenEXR
    with OpenEXR.File(path) as f:
        ch = f.channels()
        for k in ("RGB", "RGBA"):
            if k in ch:
                return np.asarray(ch[k].pixels, np.float32)[..., :3]
        return np.dstack([np.asarray(ch[c].pixels, np.float32) for c in "RGB"])


def write(path, rgb):
    """Write H x W x 3 scene-linear values as a half-float EXR (used by the tests)."""
    import OpenEXR
    header = {"compression": OpenEXR.ZIP_COMPRESSION, "type": OpenEXR.scanlineimage}
    with OpenEXR.File(header, {"RGB": np.ascontiguousarray(rgb.astype(np.float16))}) as f:
        f.write(path)


def to_sdr8(nits, peak=100.0):
    """Light in nits to 8-bit SDR the way a player shows it on an SDR screen: linear to `peak`, a soft shoulder above,
    gamma 2.4, and a little dither so dark gradients do not band."""
    x = np.maximum(nits / peak, 0)
    x = np.where(x < 0.75, x, 0.75 + 0.25 * (1 - np.exp(-(x - 0.75) / 0.9)))
    v = np.clip(x, 0, 1) ** (1 / 2.4) * 255
    d = np.random.default_rng(7).random(v.shape[:2], np.float32)[..., None] - 0.5
    return np.clip(v + d + 0.5, 0, 255).astype(np.uint8)


def sheet(out, paths, cols=2):
    from PIL import Image, ImageDraw
    ims = []
    for p in paths:
        a = read(p)
        print("%s %s peak %.0f nits, mean %.1f nits" % (p, a.shape, a.max() * 100, a.mean() * 100))
        im = Image.fromarray(to_sdr8(a * 100.0))
        ImageDraw.Draw(im).text((8, 8), p.rsplit("/", 1)[-1], fill=(255, 200, 120))
        ims.append(im)
    w, h = ims[0].size
    cols = min(cols, len(ims))
    out_im = Image.new("RGB", (w * cols, h * ((len(ims) + cols - 1) // cols)), (40, 0, 40))
    for i, im in enumerate(ims):
        out_im.paste(im.resize((w, h)), ((i % cols) * w, (i // cols) * h))
    out_im.save(out)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    sheet(sys.argv[1], sys.argv[2:])
