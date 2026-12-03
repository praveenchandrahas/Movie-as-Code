"""The example's soundtrack, built from the same timeline events as the picture (python -m movie_as_code.sound).

High air over the clouds; a low swell as the camera dives; inside the cloud the world goes muffled; out under the
base the sea opens up wide; a soft bell and a deep hit for the title; everything fades with the picture."""
import numpy as np

from movie_as_code.sound import dsp


def mix(tl, layout):
    b = dsp.Bus(tl, layout)
    fs, ev = b.fs, tl.events
    d = tl.duration

    # air: band-passed pink noise drifting slowly from left to right, louder as the dive speeds up
    air = dsp.filt(dsp.pink(d, fs, seed=1), "bandpass", [400, 4000], fs, 2)
    t = dsp.tt(d, fs)
    swell = np.interp(t, [0, ev["dive"], ev["enter"], ev["core"], ev["out"], ev["level"], d],
                      [0.25, 0.3, 0.9, 0.35, 0.6, 0.3, 0.2])
    b.pan(air * swell * 0.06, 0.0, lambda tt: -40 + 80 * tt / d)
    b.pan(dsp.filt(dsp.pink(d, fs, seed=2), "bandpass", [300, 3000], fs, 2) * swell * 0.05, 0.0,
          lambda tt: 40 - 80 * tt / d)

    # inside the cloud everything muffles: a low-passed rumble between entering and coming out
    a0, a1 = ev["enter"] - 0.6, ev["out"] + 0.6
    rumble = dsp.filt(dsp.noise(a1 - a0, fs, seed=3), "low", 180, fs, 4) * dsp.env(int((a1 - a0) * fs), 1.2, 1.0, fs)
    b.direct(rumble * 0.12, a0, [n for n in b.names if n != "LFE"])
    b.lfe(rumble * 0.25, a0, 0.8)

    # the pad: a cool open chord above the clouds, a warmer one under them
    dsp.pad(b, 0.0, ev["core"] + 1.0, [110.0, 164.81, 220.0, 329.63], gain=0.035, a=3.0, r=2.5, lp=1800)
    dsp.pad(b, ev["out"] - 0.5, d - (ev["out"] - 0.5), [146.83, 220.0, 293.66, 369.99, 440.0], gain=0.04, a=3.5, r=2.5,
            lp=2600)

    # the dive's swell into the cloud: a rising tone that dissolves as the camera enters
    sw = dsp.tt(ev["enter"] + 0.6 - ev["dive"], fs)
    f = 55 * 2 ** (2 * sw / sw[-1])                     # two octaves up, 55 to 220 Hz
    rise = np.sin(2 * np.pi * np.cumsum(f) / fs) * (sw / sw[-1]) ** 2 * dsp.env(len(sw), 0.5, 0.6, fs)
    b.pan(rise * 0.08, ev["dive"], 0.0)
    b.lfe(rise * 0.2, ev["dive"], 0.6)

    # out of the cloud base: a breath of wide open air, then the title
    b.direct(dsp.filt(dsp.noise(2.5, fs, seed=4), "bandpass", [800, 6000], fs, 2) * dsp.env(int(2.5 * fs), 0.4, 2.0, fs) * 0.05,
             ev["out"] - 0.2, [n for n in b.names if n != "LFE"])
    hit = dsp.thump(70, 42, 3.0, sweep=10, decay=1.6, fs=fs)
    b.pan(hit * 0.35, ev["title_in"], 0.0)
    b.lfe(hit * 0.6, ev["title_in"], 0.9)
    bell = dsp.bell(880.0, 4.0, decay=1.1, fs=fs)
    b.pan(bell * 0.12, ev["title_in"], -12.0)
    b.pan(dsp.bell(1318.5, 3.5, decay=1.3, fs=fs) * 0.08, ev["sub_in"], 14.0)
    send = np.zeros(len(b.x))
    i = int(ev["title_in"] * fs)
    send[i:i + len(bell)] += bell * 0.12
    j = int(ev["sub_in"] * fs)
    send[j:j + int(3.5 * fs)] += dsp.bell(1318.5, 3.5, decay=1.3, fs=fs)[:len(send) - j] * 0.08
    b.room(send, seconds=3.2, gain=0.35)

    # the whole film fades with the picture
    g = np.array([tl.fade_gain(x) for x in t[::480]])
    b.x *= np.repeat(np.sqrt(g), 480)[:len(b.x), None]
    return b
