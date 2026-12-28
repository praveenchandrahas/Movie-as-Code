"""The track for Wavefront: Overdrive, synthesised from nothing and placed in 5.1.2.

128 beats a minute, A minor, four chords round and round (Am, F, G, Em: their roots are 55, 43.7, 49 and 41.2 Hz,
all inside the 38 - 55 Hz the room's subwoofer likes, and nothing is held in the 63 - 92 Hz that makes it rattle).
The grid is film.py's: the picture reads the same kicks, claps, chords and risers.

Where things are in the room:
  kick, sub         LFE, with the kick's body also in the three front speakers
  bass              across the front
  chords            every main speaker, each with its own detuning, so the chord is the room
  arp               hops speaker to speaker in the intro, then runs round the seat once a bar
  hats              ping-pong between the two ceiling speakers
  clap              the two surrounds
  lead              front and above, with echoes thrown to the back
  risers            from the back of the floor to the front of the ceiling

Builds in "5.1.2" (FL, FR, C, LFE, TFL, TFR, SL, SR), and folds to "5.1" and "stereo" for previews.
One gain for the whole film, no limiter; 1.2 s of exact digital zero before the second drop."""
import math
import os
import sys

import numpy as np
from scipy import signal

from movie_as_code.sound import dsp


def _film():
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import film
    return film


def hz(m):
    return 440.0 * 2.0 ** ((m - 69) / 12.0)


TONES = {"Am": (57, 60, 64, 69), "F": (53, 57, 60, 65), "G": (55, 59, 62, 67), "Em": (52, 55, 59, 64)}
# the hook: (sixteenth it starts on, sixteenths long, note), one bar per chord
HOOK = (((0, 3, 76), (3, 3, 72), (6, 2, 74), (8, 3, 76), (11, 3, 81), (14, 2, 79)),
        ((0, 3, 81), (3, 3, 79), (6, 2, 77), (8, 6, 72), (14, 2, 74)),
        ((0, 3, 74), (3, 3, 71), (6, 2, 74), (8, 3, 79), (11, 3, 74), (14, 2, 76)),
        ((0, 6, 76), (6, 2, 74), (8, 8, 71)))


def saw(f, n, fs, ph=0.0):
    return 2.0 * ((f * np.arange(n) / fs + ph) % 1.0) - 1.0


def lowpass_sweep(x, cutoff, fs):
    """A low-pass filter whose cutoff (Hz, one value per sample) moves: a blend between fixed filters."""
    bands = np.array([250.0, 700.0, 1800.0, 4500.0, 11000.0])
    ys = [dsp.filt(x, "low", f, fs, 2) for f in bands]
    pos = np.clip(np.interp(np.log(np.maximum(cutoff, 1.0)), np.log(bands), np.arange(len(bands))), 0, len(bands) - 1.001)
    i = pos.astype(int)
    w = pos - i
    out = np.zeros(len(x))
    for k in range(len(bands) - 1):
        m = i == k
        out[m] = ys[k][m] * (1 - w[m]) + ys[k + 1][m] * w[m]
    return out


def mix(tl, layout="5.1.2"):
    film = _film()
    b = dsp.Bus(tl, layout, speakers=film.SPEAKERS)
    fs, ev = b.fs, tl.events
    N = len(b.x)
    T = np.arange(N) / fs
    BAR, BEAT = film.BAR, film.BEAT
    S16 = BEAT / 4
    rng = np.random.default_rng(128)
    mains = [n for n in b.names if n != "LFE"]
    send = np.zeros(N)

    def at(buf, mono, t0, gain=1.0):
        i0 = int(round(t0 * fs))
        if i0 < 0:
            mono, i0 = mono[-i0:], 0
        n = min(len(mono), len(buf) - i0)
        if n > 0:
            buf[i0:i0 + n] += gain * mono[:n]

    def speaker(mono, t0, name, gain=1.0):
        if name in b.names:
            b.direct(mono, t0, [name], gain)
        else:
            x, y, z = film.SPEAKERS[name]
            b.place3d(np.asarray(mono) * gain, t0, (2.2 * x, 2.2 * y, 2.2 * z), phase_cue=False, dist_gain=False)

    def ramp(points):
        """A curve over the whole film through (time, value) points."""
        ts, vs = zip(*points)
        return np.interp(T, ts, vs)

    bar = film.bar
    chord_of = lambda n: film.CHORDS[(n - 1) % 4]                      # noqa: E731
    s0, s1 = ev["silence"]
    gap0 = ev["gap1"]

    # everything held (chords, bass, sub) stops for the gap before drop 1 and for the silence
    hold = np.ones(N)
    for a, z in ((gap0, bar(17)), (s0, s1)):
        i, j = int(a * fs), int(z * fs)
        k = int(0.012 * fs)
        hold[i - k:i] *= np.linspace(1, 0, k)
        hold[i:j] = 0.0

    # the pump: everything ducks under each kick
    duck = np.zeros(N)
    tk = np.arange(int(0.45 * fs)) / fs
    for t0 in film.KICKS:
        i0 = int(round(t0 * fs))
        n = min(len(tk), N - i0)
        duck[i0:i0 + n] = np.maximum(duck[i0:i0 + n], np.exp(-tk[:n] / 0.16))

    # ================================================================== kick and sub
    kick = np.zeros(N)
    f = 46.0 + 125.0 * np.exp(-tk / 0.026)
    body = np.sin(2 * np.pi * np.cumsum(f) / fs) * np.exp(-tk / 0.17) * (1 - np.exp(-tk / 0.0015))
    body = np.tanh(1.8 * body) / math.tanh(1.8)
    click = dsp.filt(rng.standard_normal(len(tk)), "highpass", 2500.0, fs, 2) * np.exp(-tk / 0.004) * 0.35
    for t0 in film.KICKS:
        big = 1.25 if abs(t0 - ev["last_hit"]) < 1e-6 or abs(t0 - ev["drop1"]) < 1e-6 or abs(t0 - ev["drop2"]) < 1e-6 else 1.0
        at(kick, body + click, t0, big)
    b.lfe_sculpt(kick, 0.0, gain=0.8)
    front = dsp.filt(kick, "highpass", 38.0, fs, 2)
    speaker(front, 0.0, "C", 0.46)
    speaker(front, 0.0, "FL", 0.30)
    speaker(front, 0.0, "FR", 0.30)

    sub = np.zeros(N)
    bass_bars = [n for n in range(13, 45) if not 25 <= n <= 28]
    for n in bass_bars + [45, 46]:
        t0 = bar(n)
        d = BAR if n < 45 else (2 * BAR if n == 45 else 0.0)
        if d == 0.0:
            continue
        m = int(d * fs)
        tone = np.sin(2 * np.pi * film.ROOTS[chord_of(n)] * np.arange(m) / fs) * dsp.env(m, 0.012, 0.03 if n < 45 else 2.5, fs)
        at(sub, tone, t0)
    sub *= (1.0 - 0.93 * duck) * hold
    b.lfe_sculpt(sub, 0.0, gain=0.48)

    for t0, g in ((ev["drop1"], 0.8), (ev["drop2"], 1.0), (ev["crown"], 0.7), (ev["last_hit"], 1.0), (ev["breakdown"], 0.6)):
        boom = dsp.thump(95.0, 40.0, 3.2, sweep=11.0, decay=1.5, fs=fs)
        b.lfe_sculpt(boom, t0, gain=0.8 * g)
        b.place3d(boom * 0.30 * g, t0, (0.0, 2.2, 0.2), spread=34.0, phase_cue=False)

    # ================================================================== bass: three sixteenths after every kick
    bass = np.zeros(N)
    bright = np.zeros(N)
    nlen = int(S16 * 0.95 * fs)
    tn = np.arange(nlen) / fs
    amp = (1 - np.exp(-tn / 0.002)) * np.exp(-tn / 0.07)
    for n in bass_bars:
        f0 = film.ROOTS[chord_of(n)] * 2.0
        for beat in range(4):
            for k in (1, 2, 3):
                t0 = bar(n, beat + k / 4)
                if t0 >= s0 - 0.02 and t0 < s1:
                    continue
                note = (saw(f0, nlen, fs, rng.random()) + saw(f0 * 1.006, nlen, fs, rng.random()) + 0.6 * saw(f0 * 2.0, nlen, fs)) * amp
                at(bass, note, t0, 1.0 if k != 2 else 0.85)
                at(bright, np.exp(-tn / 0.045), t0)
    bass = dsp.filt(bass, "highpass", 100.0, fs, 2)                    # its weight is the sub's job
    lo, hi = dsp.filt(bass, "low", 450.0, fs, 2), dsp.filt(bass, "low", 2600.0, fs, 2)
    bass = np.tanh(1.4 * (lo + np.clip(bright, 0, 1) * (hi - lo))) * hold
    for name, g in (("C", 0.27), ("FL", 0.20), ("FR", 0.20)):
        speaker(bass, 0.0, name, g)

    # ================================================================== chords: every speaker its own supersaw
    cutoff = ramp([(0, 650), (bar(5), 1100), (bar(9), 1400), (bar(15), 2200), (gap0, 9000), (bar(17), 9000), (bar(25) - 0.01, 9000),
                   (bar(25), 1100), (bar(29), 1500), (s0, 7000), (bar(33), 10000), (bar(45), 10000), (bar(47), 1500), (bar(49), 300)])
    level = ramp([(0, 0.0), (1.5, 0.75), (bar(9), 0.8), (bar(13), 0.7), (bar(17) - 0.01, 0.9), (bar(17), 1.0), (bar(25) - 0.01, 1.0),
                  (bar(25), 0.8), (s0, 0.9), (bar(33), 1.05), (bar(45), 1.05), (bar(49), 0.0)])
    pump = ramp([(0, 0.0), (bar(9), 0.0), (bar(9) + 0.01, 0.55), (bar(17), 0.8), (bar(25), 0.8), (bar(25) + 0.01, 0.0), (bar(29), 0.5),
                 (bar(33), 0.82), (bar(45), 0.82), (bar(45) + 0.5, 0.0), (bar(49), 0.0)])
    det = np.array([-0.011, -0.0055, 0.0, 0.0055, 0.011])
    m = int(BAR * fs)
    for name in mains:
        x = np.zeros(N)
        for n in range(1, 49):
            tones = list(TONES[chord_of(n) if n < 46 else "Am"])
            if n >= 45:
                tones = [57, 60, 64, 71]                               # the last chord: A minor with the ninth on top
            seg = np.zeros(m)
            for note in tones:
                for dt in det:
                    seg += saw(hz(note) * (1 + dt + rng.uniform(-0.0015, 0.0015)), m, fs, rng.random())
            at(x, seg * dsp.env(m, 0.01, 0.01, fs) / (len(tones) * len(det)), bar(n))
        x = lowpass_sweep(x, cutoff, fs) * level * (1.0 - pump * duck) * hold
        speaker(x, 0.0, name, 0.62)

    # ================================================================== arp
    def pluck(note, d=0.30, bright_=1.0):
        n = int(d * fs)
        t = np.arange(n) / fs
        x = saw(hz(note), n, fs, rng.random()) + 0.5 * signal.square(2 * np.pi * hz(note) * 1.003 * t)
        x = dsp.filt(x, "low", 1200.0 + 3800.0 * bright_, fs, 2)
        return x * (1 - np.exp(-t / 0.002)) * np.exp(-t / 0.075) * dsp.env(n, 0.0, 0.03, fs)

    def ladder(name):
        t = TONES[name]
        up = [t[0] + 12, t[1] + 12, t[2] + 12, t[3] + 12, t[1] + 24, t[2] + 24]
        return up + up[-2:0:-1]

    def ring_pos(az_deg, height=0.3, r=2.2):
        a = math.radians(az_deg)
        return (r * math.sin(a), r * math.cos(a), height)

    spots = list(film.RING) + ["TFL", "TFR"]
    count = 0
    for n in range(1, 45):
        if 25 <= n <= 26:
            continue
        lad = ladder(chord_of(n))
        step = 4 if n <= 4 else (2 if n <= 8 or 27 <= n <= 30 else 1)         # quarter notes, then eighths, then sixteenths
        g = 0.42 if n <= 8 else (0.26 if n < 17 else (0.32 if n >= 27 and n < 33 else 0.23))
        for k in range(0, 16, step):
            t0 = bar(n) + k * S16
            if (gap0 <= t0 < bar(17)) or (s0 - 0.05 <= t0 < s1):
                continue
            note = pluck(lad[(k // step) % len(lad)], bright_=min(1.0, 0.3 + n / 20.0)) * g
            if n <= 8:                                                        # the intro: one speaker at a time
                speaker(note, t0, spots[count % len(spots)])
            else:                                                             # then round the seat once a bar
                az = 360.0 * k / 16.0 + 22.5 * (n % 4)
                hgt = 0.3 + (1.3 * (0.5 - 0.5 * math.cos(math.pi * k / 8.0)) if n >= 33 else 0.0)
                b.place3d(note, t0, ring_pos(az, hgt), spread=6.0, phase_cue=True)
                b.place3d(note * 0.42, t0 + 3 * S16, ring_pos(az + 180.0, hgt), spread=10.0, phase_cue=False)      # its echo, opposite
            at(send, note, t0, 0.5 if n <= 8 or 27 <= n <= 32 else 0.22)
            count += 1

    # ================================================================== lead: the hook
    def lead_line(first_bar, bars, octave=0, bell=False):
        x = np.zeros(int(bars * BAR * fs) + fs)
        for j in range(bars):
            for st, ln, note in HOOK[(first_bar - 1 + j) % 4]:
                d = ln * S16
                n = int((d + 0.12) * fs)
                t = np.arange(n) / fs
                f0 = hz(note + octave) * (1 + 0.004 * np.sin(2 * np.pi * 5.6 * t) * np.minimum(t / 0.25, 1.0))
                ph = np.cumsum(f0) / fs
                if bell:
                    v = dsp.bell(hz(note + octave), d + 1.2, decay=2.2, fs=fs)
                    at(x, v, j * BAR + st * S16)
                    continue
                v = sum(2.0 * ((ph * (1 + dt) + r) % 1.0) - 1.0 for dt, r in ((-0.006, 0.1), (0.0, 0.5), (0.006, 0.8)))
                v = v + 0.5 * np.sign(np.sin(np.pi * ph))                       # a square an octave down
                e = (1 - np.exp(-t / 0.006)) * np.where(t < d, 1.0, np.exp(-(t - d) / 0.03)) * (0.75 + 0.25 * np.exp(-t / 0.15))
                at(x, v * e / 3.5, j * BAR + st * S16)
        return x if bell else dsp.filt(x, "low", 4200.0, fs, 2)

    def play_lead(first_bar, bars, gain, octave=0, where=None, bell=False):
        t0 = bar(first_bar)
        x = lead_line(first_bar, bars, octave, bell) * gain
        cut = max(0, int((min(t0 + bars * BAR, s0 if t0 < s0 else 1e9) - t0) * fs))
        if t0 < s0 < t0 + bars * BAR:
            x = x[:cut]
        pos = where or (lambda t: (0.7 * math.sin(0.8 * (t - t0)), 2.2, 0.75))
        b.place3d(x, t0, pos, spread=10.0, phase_cue=True)
        at(send, x, t0, 0.35)
        echo = np.zeros(len(x) + fs)
        at(echo, x, 3 * S16, 0.32)
        b.place3d(echo, t0, (-1.8, -1.2, 0.5), spread=16.0, phase_cue=False)
        b.place3d(echo, t0 + 3 * S16, (1.8, -1.2, 0.5), spread=16.0, phase_cue=False, gain=0.7)

    play_lead(17, 8, 0.42)
    # the break: the hook as bells overhead
    play_lead(27, 4, 0.24, octave=12, where=lambda t: (1.2 * math.sin(0.9 * (t - bar(27))), 0.8, 2.2), bell=True)
    play_lead(33, 12, 0.45)
    # drop 2: doubled in the ceiling
    play_lead(33, 12, 0.16, octave=12, where=lambda t: (-0.9 * math.sin(0.7 * (t - bar(33))), 0.9, 2.2))

    # ================================================================== drums
    def burst(d, lo, hi, decay, seed):
        n = int(d * fs)
        x = dsp.filt(np.random.default_rng(seed).standard_normal(n), "bandpass", [lo, hi], fs, 2)
        return x * np.exp(-np.arange(n) / fs / decay)

    clap = np.zeros(int(0.4 * fs))
    for k, dly in enumerate((0.0, 0.011, 0.023)):
        at(clap, burst(0.3, 900.0, 6500.0, 0.012 if k < 2 else 0.09, 300 + k), dly, 0.8 if k < 2 else 1.0)
    for t0 in film.CLAPS:
        speaker(clap, t0, "SL", 0.34)
        speaker(clap, t0, "SR", 0.34)
        speaker(clap, t0, "C", 0.16)
        at(send, clap, t0, 0.25)
    hn = int(0.08 * fs)
    hat = dsp.filt(np.random.default_rng(310).standard_normal(hn), "highpass", 8000.0, fs, 3) * np.exp(-np.arange(hn) / fs / 0.018)
    for k, t0 in enumerate(film.HATS):
        speaker(hat, t0, "TFL" if k % 2 == 0 else "TFR", 0.20)
    for n in list(range(21, 25)) + list(range(33, 45)):                        # sixteenth shakers, circling
        for k in range(16):
            if k % 4 != 0:
                b.place3d(hat * (0.07 if k % 2 else 0.10), bar(n) + k * S16, ring_pos(-360.0 * k / 16.0, 1.2), phase_cue=False)

    def roll(a, z):
        """A snare roll from a to z: eighths, then sixteenths, then thirty-seconds, rising all the way."""
        ts = np.arange(int(0.16 * fs)) / fs
        snare = burst(0.16, 180.0, 7000.0, 0.05, 320) + 0.5 * np.sin(2 * np.pi * 190.0 * ts) * np.exp(-ts / 0.04)
        t0 = a
        while t0 < z - 0.01:
            u = (t0 - a) / (z - a)
            az = 180.0 - 180.0 * u                                              # from behind to dead ahead
            b.place3d(snare * (0.09 + 0.26 * u), t0, ring_pos(az, 0.3 + 0.8 * u), spread=20.0, phase_cue=False)
            at(send, snare, t0, 0.10 * u)
            t0 += S16 * (2 if u < 0.5 else (1 if u < 0.82 else 0.5))

    roll(ev["riser1"][0], gap0)
    roll(ev["riser2"][0], s0)

    def crash(t0, g):
        n = int(2.6 * fs)
        x = dsp.filt(np.random.default_rng(int(t0 * 10) + 7).standard_normal(n), "highpass", 3500.0, fs, 2)
        x = x * np.exp(-np.arange(n) / fs / 0.55)
        b.decorrelated_bed(x * 0.24 * g, t0, gain=1.0, tau_ms=9.0, seed=int(t0) + 3)

    for t0, g in ((ev["build"], 0.6), (ev["drop1"], 1.0), (ev["breakdown"], 0.7), (ev["drop2"], 1.1), (ev["crown"], 0.9),
                  (ev["last_hit"], 1.1)):
        crash(t0, g)

    # ================================================================== risers and swells
    def riser(a, z, g):
        d = z - a
        n = int(d * fs)
        t = np.arange(n) / fs
        u = t / d
        nz = np.random.default_rng(int(a)).standard_normal(n)
        x = lowpass_sweep(nz, 300.0 * (40.0 ** u), fs) - dsp.filt(nz, "low", 200.0, fs, 2)
        tone = np.sin(2 * np.pi * np.cumsum(110.0 * 2.0 ** (3.0 * u)) / fs)
        x = (x * 0.20 + tone * 0.09) * u ** 1.6 * dsp.env(n, 0.05, 0.012, fs)
        b.place3d(x * g, a, lambda tt: (1.6 * math.sin(5.0 * (tt - a)) * (1.0 - (tt - a) / d), -2.0 + 4.2 * (tt - a) / d,
                                        0.2 + 2.0 * (tt - a) / d),
                  spread=24.0, phase_cue=True)
        b.decorrelated_bed(x * g * 0.6, a, gain=1.0, tau_ms=10.0, seed=int(a) + 1)

    riser(ev["riser1"][0], gap0, 1.0)
    riser(ev["riser2"][0], s0, 1.1)

    def swell(z, d, g):
        """Noise that grows into z: the breath before a section."""
        n = int(d * fs)
        x = dsp.filt(np.random.default_rng(int(z) + 50).standard_normal(n), "bandpass", [1500.0, 9000.0], fs, 2) * (np.arange(n) / n) ** 3
        b.decorrelated_bed(x * 0.15 * g * dsp.env(n, 0.01, 0.01, fs), z - d, gain=1.0, tau_ms=9.0, seed=int(z) + 5)

    for z, d, g in ((ev["build"], 2.0, 1.0), (ev["breakdown"], 1.2, 0.8), (ev["crown"], 1.5, 1.0), (ev["last_hit"], 1.8, 1.0)):
        swell(z, d, g)

    # sparkles in the ceiling through the intro and the break
    for n in list(range(3, 9)) + list(range(25, 31)):
        for k in (6, 14):
            note = TONES[chord_of(n)][(n + k) % 4] + 24
            bell = dsp.bell(hz(note), 2.2, decay=1.6, fs=fs) * 0.11
            speaker(bell, bar(n) + k * S16, "TFL" if (n + k // 8) % 2 else "TFR")
            at(send, bell, bar(n) + k * S16, 0.5)

    # the last chord's bells, falling round the room
    for k, note in enumerate((81, 76, 72, 71, 69, 64)):
        bell = dsp.bell(hz(note), 5.0, decay=0.7, fs=fs) * 0.16
        b.place3d(bell, ev["last_hit"] + 0.02 + 0.47 * k, ring_pos(60.0 * k, 1.6 - 0.2 * k), spread=8.0, phase_cue=True)
        at(send, bell, ev["last_hit"] + 0.02 + 0.47 * k, 0.5)

    # ================================================================== the room, the silence, the fades
    send[int(s0 * fs):int(s1 * fs)] = 0.0
    b.room(send, seconds=2.3, gain=0.26, predelay=0.02)
    z0, z1 = int(round(s0 * fs)), int(round(s1 * fs))
    k = int(0.02 * fs)
    b.x[z0 - k:z0] *= np.linspace(1.0, 0.0, k)[:, None]
    b.x[z0:z1] = 0.0
    step = 480
    g = np.array([tl.fade_gain(tt) for tt in T[::step]])
    b.x *= np.repeat(np.sqrt(g), step)[:N, None]
    b.x[z0:z1] = 0.0
    return b
