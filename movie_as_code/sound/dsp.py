"""Sound helpers for a film's soundtrack: synthesis, panning, a reverb, loudness and peak measurement, WAV in and out.

Everything works on a "bus": a float array (samples, channels) for the whole film, in one of two layouts:
    stereo  L R
    5.1     L R C LFE Ls Rs     (the order WAV and FLAC files use)
Times are film seconds from the timeline; nothing here hard-codes a time."""
import wave

import numpy as np
from scipy import signal

LAYOUTS = {"stereo": ["L", "R"], "5.1": ["L", "R", "C", "LFE", "Ls", "Rs"]}
# loudspeaker azimuths (degrees, 0 = ahead, positive to the right) for panning; LFE takes no panned sound
AZIMUTH = {"L": -30.0, "R": 30.0, "C": 0.0, "Ls": -110.0, "Rs": 110.0}


class Bus:
    def __init__(self, tl, layout="stereo"):
        if layout not in LAYOUTS:
            raise ValueError("layout must be one of %s" % list(LAYOUTS))
        self.tl, self.layout, self.fs = tl, layout, tl.sample_rate
        self.names = LAYOUTS[layout]
        self.x = np.zeros((int(round(tl.duration * self.fs)), len(self.names)))
        self.rng = np.random.default_rng(23)

    def idx(self, name):
        return self.names.index(name)

    def _span(self, mono, t0):
        i0 = int(round(t0 * self.fs))
        if i0 < 0:
            mono, i0 = mono[-i0:], 0
        n = max(0, min(len(mono), len(self.x) - i0))
        return mono[:n], i0, n

    def direct(self, mono, t0, names, gain=1.0):
        """Add a mono sound to the named channels as it is."""
        mono, i0, n = self._span(np.asarray(mono, float), t0)
        for nm in names:
            if nm in self.names:
                self.x[i0:i0 + n, self.idx(nm)] += gain * mono
        return self

    def pan(self, mono, t0, azimuth, gain=1.0, block=256):
        """Add a mono sound at an azimuth in degrees (0 ahead, -90 left, +90 right, 180 behind), constant power.
        azimuth may be a number or a function of film time (a moving sound)."""
        mono, i0, n = self._span(np.asarray(mono, float), t0)
        if n == 0:
            return self
        az = azimuth if callable(azimuth) else (lambda t, a=azimuth: a)
        edges = list(range(0, n, block)) + [n]
        prev = self.gains(az(t0))
        for a, b in zip(edges[:-1], edges[1:]):
            cur = self.gains(az(t0 + b / self.fs))
            ramp = np.linspace(0, 1, b - a, endpoint=False)[:, None]
            self.x[i0 + a:i0 + b] += gain * mono[a:b, None] * (prev * (1 - ramp) + cur * ramp)
            prev = cur
        return self

    def gains(self, az):
        """Constant-power gains for an azimuth, between the two nearest speakers of the layout."""
        g = np.zeros(len(self.names))
        az = (az + 180.0) % 360.0 - 180.0
        if self.layout == "stereo":
            x = (max(-90.0, min(90.0, az if abs(az) <= 90 else np.sign(az) * (180 - abs(az)))) + 90.0) / 180.0
            g[0], g[1] = np.cos(x * np.pi / 2), np.sin(x * np.pi / 2)
            return g
        ring = sorted([(AZIMUTH[n] % 360.0, n) for n in self.names if n in AZIMUTH])
        a360 = az % 360.0
        for k in range(len(ring)):
            (p0, n0), (p1, n1) = ring[k], ring[(k + 1) % len(ring)]
            span = (p1 - p0) % 360.0
            off = (a360 - p0) % 360.0
            if off <= span:
                x = off / span if span else 0.0
                g[self.idx(n0)] = np.cos(x * np.pi / 2)
                g[self.idx(n1)] = np.sin(x * np.pi / 2)
                return g
        return g

    def lfe(self, mono, t0, gain=1.0, cutoff=110.0):
        """Low-pass a sound into the LFE channel (5.1); in stereo it goes, low-passed, to both channels."""
        low = filt(np.asarray(mono, float), "low", cutoff, self.fs, 4)
        if self.layout == "5.1":
            return self.direct(low, t0, ["LFE"], gain)
        return self.direct(low, t0, ["L", "R"], gain * 0.7)

    def room(self, send, seconds=2.5, gain=0.3, predelay=0.02):
        """A decorrelated reverb tail of a mono send, spread over every main channel."""
        for k, nm in enumerate(self.names):
            if nm == "LFE":
                continue
            ir = reverb_ir(seconds, self.fs, seed=k, predelay=predelay + 0.007 * k)
            y = signal.fftconvolve(send, ir)[:len(self.x)]
            self.x[:len(y), k] += gain * y
        return self


# ------------------------------------------------------------------ synthesis
def tt(d, fs=48000):
    return np.arange(int(d * fs)) / fs


def env(n, a, r, fs=48000):
    """A sin^2 attack of a seconds and release of r seconds over n samples."""
    e = np.ones(n)
    na, nr = min(int(a * fs), n), min(int(r * fs), n)
    if na:
        e[:na] *= np.sin(np.linspace(0, np.pi / 2, na)) ** 2
    if nr:
        e[n - nr:] *= np.sin(np.linspace(np.pi / 2, 0, nr)) ** 2
    return e


def filt(x, kind, f, fs=48000, order=4):
    return signal.sosfilt(signal.butter(order, f, kind, fs=fs, output="sos"), x, axis=0)


def noise(d, fs=48000, seed=None):
    return np.random.default_rng(seed).standard_normal(int(d * fs))


def pink(d, fs=48000, seed=None):
    b = [0.049922035, -0.095993537, 0.050612699, -0.004408786]
    a = [1, -2.494956002, 2.017265875, -0.522189400]
    return signal.lfilter(b, a, noise(d, fs, seed)) * 8


def bell(f, d, decay=1.6, fs=48000, partials=((1, 1.0), (2.01, 0.35), (3.02, 0.16), (4.17, 0.08))):
    t = tt(d, fs)
    x = sum(a * np.sin(2 * np.pi * f * m * t) * np.exp(-t * decay * (1 + 0.9 * k)) for k, (m, a) in enumerate(partials))
    return x * env(len(t), 0.004, 0.2, fs)


def thump(f_hi, f_lo, d, sweep=18.0, decay=5.0, fs=48000):
    """A low hit: a sine sweeping from f_hi down to f_lo, decaying."""
    t = tt(d, fs)
    f = f_lo + (f_hi - f_lo) * np.exp(-t * sweep)
    return np.sin(2 * np.pi * np.cumsum(f) / fs) * np.exp(-t * decay) * env(len(t), 0.002, 0.05, fs)


def pad(bus, t0, d, freqs, gain=0.1, a=2.0, r=2.0, lp=2500, bright=0.25, names=None):
    """A sustained chord, detuned differently on every channel so the channels are decorrelated: it surrounds you
    instead of sounding from one point between the speakers."""
    t = tt(d, bus.fs)
    for nm in names or [n for n in bus.names if n != "LFE"]:
        x = 0
        for f in freqs:
            for det in (-1, 1):
                fd = f * (1 + det * bus.rng.uniform(0.001, 0.004))
                x = x + np.sin(2 * np.pi * fd * t + bus.rng.uniform(0, 6.28)) \
                    + bright * np.sin(4 * np.pi * fd * t + bus.rng.uniform(0, 6.28))
        x = filt(x / (2 * len(freqs)), "low", lp, bus.fs, 2) * env(len(t), a, r, bus.fs)
        bus.direct(x, t0, [nm], gain)
    return bus


def reverb_ir(seconds, fs=48000, seed=0, predelay=0.02, damp_hz=6000.0):
    """An exponentially decaying noise impulse response (RT60 = seconds), darker as it decays."""
    n = int(seconds * fs)
    t = np.arange(n) / fs
    x = np.random.default_rng(1000 + seed).standard_normal(n) * 10 ** (-3 * t / seconds)
    x = filt(x, "low", damp_hz, fs, 2) * 0.5 + filt(x, "low", damp_hz / 4, fs, 2) * 0.5
    ir = np.concatenate([np.zeros(int(predelay * fs)), x])
    return ir / np.sqrt(np.sum(ir ** 2))


# ------------------------------------------------------------------ measuring (ITU-R BS.1770)
_KB1 = [1.53512485958697, -2.69169618940638, 1.19839281085285]
_KA1 = [1.0, -1.69065929318241, 0.73248077421585]
_KB2 = [1.0, -2.0, 1.0]
_KA2 = [1.0, -1.99004745483398, 0.99007225036621]
_WEIGHT = {"L": 1.0, "R": 1.0, "C": 1.0, "LFE": 0.0, "Ls": 1.41, "Rs": 1.41}


def _kpower(x, names):
    k = signal.lfilter(_KB2, _KA2, signal.lfilter(_KB1, _KA1, x, axis=0), axis=0)   # the 48 kHz K-weighting
    w = np.array([_WEIGHT.get(n, 1.0) for n in names])
    return (k ** 2) @ w


def integrated_lufs(x, names, fs=48000):
    """Integrated loudness with the BS.1770-4 gates (absolute -70 LUFS, relative -10 LU), 400 ms blocks, 75 % overlap."""
    p = _kpower(np.atleast_2d(x.T).T if x.ndim == 1 else x, names)
    blk, hop = int(0.4 * fs), int(0.1 * fs)
    if len(p) < blk:
        return -0.691 + 10 * np.log10(np.mean(p) + 1e-20)
    c = np.concatenate([[0], np.cumsum(p)])
    z = (c[blk::hop][:(len(p) - blk) // hop + 1] - c[:-blk:hop][:(len(p) - blk) // hop + 1]) / blk
    lk = -0.691 + 10 * np.log10(z + 1e-20)
    z = z[lk > -70]
    if not len(z):
        return -70.0
    rel = -0.691 + 10 * np.log10(np.mean(z)) - 10
    z = z[-0.691 + 10 * np.log10(z + 1e-20) > rel]
    return float(-0.691 + 10 * np.log10(np.mean(z)))


def short_term_max(x, names, fs=48000):
    """The loudest 3 s window (short-term loudness), in LUFS."""
    p = _kpower(x, names)
    w = int(3 * fs)
    if len(p) <= w:
        return float(-0.691 + 10 * np.log10(np.mean(p) + 1e-20))
    c = np.concatenate([[0], np.cumsum(p)])
    idx = np.arange(w, len(p) + 1, int(0.1 * fs))
    return float((-0.691 + 10 * np.log10((c[idx] - c[idx - w]) / w + 1e-20)).max())


def true_peak_db(x):
    """True peak (4x oversampled), dBTP, over all channels."""
    x = np.atleast_2d(x.T).T if x.ndim == 1 else x
    return float(20 * np.log10(max(np.max(np.abs(signal.resample_poly(x[:, i], 4, 1))) for i in range(x.shape[1])) + 1e-20))


def normalize(x, peak_db=-1.0):
    """One gain for the whole film, so its true peak lands at peak_db. No limiter: the dynamics stay as written."""
    return x * 10 ** ((peak_db - true_peak_db(x)) / 20)


# ------------------------------------------------------------------ files
def write24(path, x, fs=48000):
    x = np.atleast_2d(x.T).T if x.ndim == 1 else x
    d = np.clip(np.round(x * 8388607), -8388608, 8388607).astype("<i4")
    raw = d.reshape(-1, 1).view(np.uint8).reshape(-1, 4)[:, :3].tobytes()
    with wave.open(path, "wb") as w:
        w.setnchannels(x.shape[1])
        w.setsampwidth(3)
        w.setframerate(fs)
        w.writeframes(raw)


def load(path, fs=48000):
    """A WAV file (16/24/32-bit or float) as float (samples, channels), resampled to fs if needed."""
    from scipy.io import wavfile
    sr, d = wavfile.read(path)
    if d.dtype.kind == "i":
        d = d.astype(np.float64) / float(np.iinfo(d.dtype).max)
    elif d.dtype.kind == "u":
        d = (d.astype(np.float64) - 128) / 128.0
    d = np.atleast_2d(d.T).T if d.ndim == 1 else d.astype(np.float64)
    if sr != fs:
        from math import gcd
        g = gcd(sr, fs)
        d = signal.resample_poly(d, fs // g, sr // g, axis=0)
    return d
