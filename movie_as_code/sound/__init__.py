"""The soundtrack: a film's sound.py builds it from the same timeline as the picture (see dsp.py for the helpers).

usage: python -m movie_as_code.sound FILM --out MIX.wav [--layout stereo|5.1] [--peak -1.0]

Runs the film's sound.py mix(tl, layout) and writes a 24-bit WAV at the timeline's sample rate, with one gain for the
whole film so the true peak lands at --peak dBTP. Prints the loudness. A film that uses a music file instead can skip
this and give that file to assemble's --audio directly.
"""
