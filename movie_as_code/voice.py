"""Optional voice-over with Kokoro-82M, a small open text-to-speech model that runs on the CPU (Apache-2.0).

usage: python -m movie_as_code.voice FILM [--voice af_heart] [--speed 0.92] [--models DIR]

The film's film.py lists the lines: VOICE = [(start_time, "text"), ...]. Writes FILM/vo/NN.wav (48 kHz) and prints
how long each line runs, so the timeline can be adjusted to the real takes. The film's sound.py places them
(dsp.load(...) then bus.direct(..., ["C"]) for 5.1, or both channels for stereo).

Needs: pip install kokoro-onnx soundfile, and the model files (scripts/get-voice-model.sh, about 355 MB).
Kokoro is only the default: any voice you have the right to use works, as long as its WAV files land in FILM/vo/.
"""
import argparse
import os
import sys

from . import film as filmlib


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("film")
    ap.add_argument("--voice", default="af_heart")
    ap.add_argument("--speed", type=float, default=0.92)
    ap.add_argument("--lang", default="en-us")
    ap.add_argument("--models", default=os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "models"))
    a = ap.parse_args(argv)
    film = filmlib.load(a.film)
    lines = getattr(film, "VOICE", None)
    if not lines:
        sys.exit("film.py has no VOICE = [(time, 'text'), ...]")
    try:
        import numpy as np
        import soundfile as sf
        from kokoro_onnx import Kokoro
        from scipy import signal
    except ImportError as e:
        sys.exit("voice needs: pip install kokoro-onnx soundfile (%s)" % e)
    onnx, voices = os.path.join(a.models, "kokoro-v1.0.onnx"), os.path.join(a.models, "voices-v1.0.bin")
    if not (os.path.exists(onnx) and os.path.exists(voices)):
        sys.exit("model files not found in %s: run scripts/get-voice-model.sh" % a.models)
    tts = Kokoro(onnx, voices)
    out = os.path.join(film.PATH, "vo")
    os.makedirs(out, exist_ok=True)
    fs = film.TL.sample_rate
    for i, (t0, say) in enumerate(lines):
        audio, sr = tts.create(say, voice=a.voice, speed=a.speed, lang=a.lang)
        audio = signal.resample_poly(np.asarray(audio, float), fs, sr) if sr != fs else np.asarray(audio, float)
        sf.write(os.path.join(out, "%02d.wav" % i), audio, fs, subtype="PCM_24")
        print("%02d  at %6.2f s, %5.2f s long  %s" % (i, t0, len(audio) / fs, say), flush=True)


if __name__ == "__main__":
    main()
