"""Sound helpers for a film's soundtrack: synthesis, 2D/3D panning, pre-phasing, reverb, BS.1770 loudness, WAV I/O.

Everything works on a "bus": a float array (samples, channels) for the whole film, in one of three layouts:
    stereo  L R
    5.1     L R C LFE Ls Rs             (the order WAV and FLAC files use)
    5.1.2   FL FR C LFE TFL TFR SL SR   (8-channel 7.1 FLAC order; heights ride in BL/BR for PipeWire / CamillaDSP)
Times are film seconds from the timeline; nothing here hard-codes a time."""
import math
import wave

import numpy as np
from scipy import signal

LAYOUTS = {
    "stereo": ["L", "R"],
    "5.1": ["L", "R", "C", "LFE", "Ls", "Rs"],
    "5.1.2": ["FL", "FR", "C", "LFE", "TFL", "TFR", "SL", "SR"],
}
# loudspeaker azimuths (degrees, 0 = ahead, positive to the right) for 2D panning; LFE and heights take no 2D ring pan
AZIMUTH = {
    "L": -30.0, "R": 30.0, "FL": -26.0, "FR": 26.0, "C": 0.0,
    "Ls": -110.0, "Rs": 110.0, "SL": -123.5, "SR": 118.8,
}
# Measured WAVEFRONT 5.1.2 unit vectors from the seat (x right, y forward, z up).
SPEAKERS_512 = {
    "FL": (-0.437, 0.896, 0.085),
    "FR": (0.436, 0.894, 0.099),
    "TFL": (-0.345, 0.458, 0.819),
    "TFR": (0.374, 0.555, 0.743),
    "C": (0.0, 0.995, 0.103),
    "SL": (-0.812, -0.536, 0.230),
    "SR": (0.858, -0.472, 0.203),
}
VBAP_ORDER_512 = ["FL", "FR", "TFL", "TFR", "C", "SL", "SR"]
C_SOUND = 343.0


def _unit(v):
    v = np.asarray(v, dtype=float)
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-12)


class Vbap:
    """3D Vector Base Amplitude Panning (Pulkki 1997) over a speaker hemisphere with an imaginary nadir speaker."""

    def __init__(self, directions):
        self.dirs = _unit(np.asarray(directions, dtype=float))
        self.n = len(self.dirs)
        self.pts = np.vstack([self.dirs, np.array([[0.0, 0.0, -1.0]])])
        self.tris, self.inv = self._build()

    def _build(self):
        pts, m = self.pts, len(self.pts)
        faces = []
        for i in range(m):
            for j in range(i + 1, m):
                for k in range(j + 1, m):
                    a, b, c = pts[i], pts[j], pts[k]
                    nrm = np.cross(b - a, c - a)
                    ln = np.linalg.norm(nrm)
                    if ln < 1e-12:
                        continue
                    nrm = nrm / ln
                    d = pts @ nrm - a @ nrm
                    if np.all(d <= 1e-9) or np.all(d >= -1e-9):
                        faces.append((i, j, k))
        want = 2 * m - 4
        if len(faces) > want:
            kept = []
            for f in faces:
                cent = _unit(pts[list(f)].sum(axis=0))
                clash = False
                for g in kept:
                    mat = pts[list(g)]
                    if abs(np.linalg.det(mat)) >= 1e-9 and np.all(cent @ np.linalg.inv(mat) >= -1e-6):
                        clash = True
                        break
                if not clash:
                    kept.append(f)
            faces = kept
        tris, inv = [], []
        for f in faces:
            mat = pts[list(f)]
            if abs(np.linalg.det(mat)) >= 1e-9:
                tris.append(f)
                inv.append(np.linalg.inv(mat))
        if not tris:
            raise ValueError("speaker directions do not enclose a volume")
        return tris, np.array(inv)

    def gains(self, direction):
        p = _unit(np.asarray(direction, dtype=float))
        g_all = np.einsum("j,tjk->tk", p, self.inv)
        best = int(np.argmax(g_all.min(axis=1)))
        g = np.zeros(self.n + 1)
        for idx, val in zip(self.tris[best], np.clip(g_all[best], 0.0, None)):
            g[idx] += val
        g = g[:self.n]
        s = float(np.sqrt(np.sum(g * g)))
        if s < 1e-6:
            out = np.zeros(self.n)
            out[int(np.argmax(self.dirs @ p))] = 1.0
            return out
        return g / s

    def gains_spread(self, direction, spread_deg, taps=6):
        if spread_deg <= 0.01:
            return self.gains(direction)
        p = _unit(np.asarray(direction, dtype=float))
        ref = np.array([0.0, 0.0, 1.0]) if abs(p[2]) < 0.95 else np.array([1.0, 0.0, 0.0])
        u = _unit(np.cross(p, ref))
        v = np.cross(p, u)
        ang = math.radians(spread_deg)
        acc = self.gains(p) ** 2
        for k in range(taps):
            a = 2 * math.pi * k / taps
            q = math.cos(ang) * p + math.sin(ang) * (math.cos(a) * u + math.sin(a) * v)
            acc += self.gains(q) ** 2
        g = np.sqrt(acc / (taps + 1))
        return g / np.sqrt(np.sum(g * g))


class Bus:
    def __init__(self, tl, layout="stereo", speakers=None):
        if layout not in LAYOUTS:
            raise ValueError("layout must be one of %s" % list(LAYOUTS))
        self.tl, self.layout, self.fs = tl, layout, tl.sample_rate
        self.names = LAYOUTS[layout]
        self.x = np.zeros((int(round(tl.duration * self.fs)), len(self.names)))
        self.rng = np.random.default_rng(23)
        sp = speakers or SPEAKERS_512
        self._vbap_names = [n for n in VBAP_ORDER_512 if n in sp]
        self._vbap_dirs = np.array([sp[n] for n in self._vbap_names], dtype=float)
        self._vbap = Vbap(self._vbap_dirs) if layout == "5.1.2" else None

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
        """Constant-power gains for an azimuth, between the two nearest ear-level speakers of the layout."""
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

    def place3d(self, mono, t0, pos_fn, gain=1.0, spread=0.0, block=256, dist_gain=True, phase_cue=True, doppler=False):
        """Pre-pan and pre-phase a mono source along pos_fn(film_time) -> (x, y, z) metres (x right, y front, z up).
        In 5.1.2, combines 3D VBAP with sub-ms inter-channel Haas precedence delays and complementary all-pass phase
        cues so phantom images lock in 3D space and pull inside the room. Folds cleanly to 5.1 and stereo."""
        src = np.asarray(mono, float)
        if len(src) == 0:
            return self
        p_fn = pos_fn if callable(pos_fn) else (lambda _t, p=tuple(pos_fn): p)
        if doppler:
            src = doppler_3d(src, t0, p_fn, self.fs)
        src, i0, n = self._span(src, t0)
        if n == 0:
            return self
        if self.layout != "5.1.2":
            def _az(tt):
                px, py, _ = p_fn(tt)
                return math.degrees(math.atan2(px, py))

            if dist_gain:
                ts = t0 + np.arange(0, n, block) / self.fs
                rs = np.array([max(np.linalg.norm(p_fn(tk)), 0.35) for tk in ts])
                dg = np.interp(np.arange(n), np.arange(0, n, block)[:len(rs)], np.minimum(1.65, (2.2 / rs) ** 0.75))
                src = src * dg
            if phase_cue and self.layout == "stereo":
                # subtle complementary all-pass phase shift when source elevates or moves behind
                p_mid = p_fn(t0 + 0.5 * n / self.fs)
                if p_mid[2] > 0.4 or p_mid[1] < 0:
                    src = allpass_phase(src, 700.0, self.fs, stages=2)
            return self.pan(src, i0 / self.fs, _az, gain=gain, block=block)

        edges = list(range(0, n, block)) + [n]
        ch_idx = [self.idx(nm) for nm in self._vbap_names]

        def _g_and_d(sample_k):
            p = np.asarray(p_fn(i0 / self.fs + sample_k / self.fs), float)
            r = max(float(np.linalg.norm(p)), 0.35)
            u = p / r
            g = self._vbap.gains_spread(u, spread) if spread > 0.01 else self._vbap.gains(u)
            if dist_gain:
                g = g * min(1.65, (2.2 / r) ** 0.75)
            # Pre-phased precedence cue: leading speaker arrives first; supporting speakers trail by up to 0.75 ms
            dots = np.clip(self._vbap_dirs @ u, -1.0, 1.0)
            proximity = min(1.0, 1.8 / r)
            delays_s = (1.0 - dots) * 0.00042 * proximity if phase_cue else np.zeros(len(ch_idx))
            return g, delays_s

        # Build per-speaker streams, then apply smooth time-varying fractional precedence + height/surround all-pass
        streams = np.zeros((n, len(ch_idx)))
        g_prev, d_prev = _g_and_d(0)
        d_curve = np.zeros((n, len(ch_idx)))
        for a, b_edge in zip(edges[:-1], edges[1:]):
            g_cur, d_cur = _g_and_d(b_edge)
            ramp = np.linspace(0.0, 1.0, b_edge - a, endpoint=False)[:, None]
            streams[a:b_edge] = src[a:b_edge, None] * (g_prev * (1.0 - ramp) + g_cur * ramp)
            d_curve[a:b_edge] = d_prev * (1.0 - ramp) + d_cur * ramp
            g_prev, d_prev = g_cur, d_cur

        if phase_cue:
            for k, nm in enumerate(self._vbap_names):
                if np.max(np.abs(streams[:, k])) < 1e-9:
                    continue
                s_k = fractional_delay(streams[:, k], d_curve[:, k], self.fs)
                # Complementary flat-magnitude all-pass phase rotation on heights and surrounds for 360 envelopment
                if nm in ("TFL", "TFR"):
                    s_k = allpass_phase(s_k, 920.0 if nm == "TFL" else 1340.0, self.fs, stages=1)
                elif nm in ("SL", "SR"):
                    s_k = allpass_phase(s_k, 540.0 if nm == "SL" else 780.0, self.fs, stages=1)
                streams[:, k] = s_k

        for k, ci in enumerate(ch_idx):
            self.x[i0:i0 + n, ci] += gain * streams[:, k]
        return self

    def decorrelated_bed(self, mono, t0, gain=1.0, names=None, tau_ms=12.0, seed=7):
        """Spread a mono atmosphere across main speakers through unit-energy random-phase near-all-pass FIR kernels,
        so every speaker is phase-decorrelated and the room walls disappear."""
        mono, i0, n = self._span(np.asarray(mono, float), t0)
        if n == 0:
            return self
        targets = [nm for nm in (names or [c for c in self.names if c != "LFE"]) if nm in self.names]
        kernels = decorrelate_kernels(len(targets), taps=1536, tau_ms=tau_ms, seed=seed, fs=self.fs)
        scale = 1.0 / math.sqrt(max(len(targets), 1))
        for k, nm in enumerate(targets):
            y = signal.fftconvolve(mono, kernels[k])[:n]
            self.x[i0:i0 + len(y), self.idx(nm)] += gain * scale * y
        return self

    def lfe(self, mono, t0, gain=1.0, cutoff=110.0):
        """Low-pass a sound into the LFE channel (5.1 / 5.1.2); in stereo it goes, low-passed, to both channels."""
        low = filt(np.asarray(mono, float), "low", cutoff, self.fs, 4)
        if "LFE" in self.names:
            return self.direct(low, t0, ["LFE"], gain)
        return self.direct(low, t0, ["L", "R"], gain * 0.7)

    def lfe_sculpt(self, mono, t0, gain=1.0):
        """Subwoofer feed tailored for WAVEFRONT's Z906 + drone2 profile: high-passed at 30 Hz (no wasted excursion
        below 25 Hz), focused in 38-55 Hz, dipped gently at 76 Hz (rattle zone), and low-passed at 105 Hz."""
        x = filt(np.asarray(mono, float), "highpass", 30.0, self.fs, 4)
        b_pk, a_pk = signal.iirnotch(76.0, Q=2.2, fs=self.fs)
        x = 0.65 * signal.lfilter(b_pk, a_pk, x) + 0.35 * x
        return self.lfe(x, t0, gain=gain, cutoff=105.0)

    def room(self, send, seconds=2.5, gain=0.3, predelay=0.02):
        """A decorrelated reverb tail of a mono send, spread over every main channel."""
        for k, nm in enumerate(self.names):
            if nm == "LFE":
                continue
            ir = reverb_ir(seconds, self.fs, seed=k, predelay=predelay + 0.007 * k)
            y = signal.fftconvolve(send, ir)[:len(self.x)]
            self.x[:len(y), k] += gain * y
        return self


# ------------------------------------------------------------------ phase, delay & synthesis
def fractional_delay(x, delay_s, fs=48000):
    """Delay a 1D signal by `delay_s` seconds (scalar or 1D array of len(x)) using 4-point cubic Lagrange interpolation."""
    x = np.asarray(x, float)
    n = len(x)
    if n < 4:
        return x.copy()
    d = np.clip(np.asarray(delay_s, float) * fs, 0.0, n - 3.0)
    pos = np.arange(n, dtype=float) - d
    i = np.floor(pos).astype(np.int64)
    mu = pos - i
    pad = np.pad(x, (3, 3), mode="constant")
    idx = np.clip(i + 3, 1, len(pad) - 3)
    sm1, s0, s1, s2 = pad[idx - 1], pad[idx], pad[idx + 1], pad[idx + 2]
    cm1 = -mu * (mu - 1.0) * (mu - 2.0) / 6.0
    c0 = (mu + 1.0) * (mu - 1.0) * (mu - 2.0) / 2.0
    c1 = -(mu + 1.0) * mu * (mu - 2.0) / 2.0
    c2 = (mu + 1.0) * mu * (mu - 1.0) / 6.0
    out = cm1 * sm1 + c0 * s0 + c1 * s1 + c2 * s2
    out[pos < 0] = 0.0
    return out


def allpass_phase(x, freq_hz, fs=48000, stages=1):
    """Unity-gain 1st-order all-pass phase rotator: exact flat magnitude, smooth frequency-dependent phase shift."""
    t_w = math.tan(math.pi * min(max(freq_hz, 20.0), 0.45 * fs) / fs)
    a = (t_w - 1.0) / (t_w + 1.0)
    y = np.asarray(x, float)
    for _ in range(stages):
        y = signal.lfilter([a, 1.0], [1.0, a], y)
    return y


def decorrelate_kernels(channels, taps=1536, tau_ms=12.0, seed=7, fs=48000):
    """Unit-energy random-phase exponentially decaying near-all-pass FIR kernels (one per channel)."""
    rng = np.random.default_rng(seed)
    nf = taps // 2 + 1
    out = np.zeros((channels, taps))
    win = np.exp(-np.arange(taps) / (tau_ms * 1e-3 * fs))
    for c in range(channels):
        ph = rng.uniform(0.0, 2.0 * math.pi, nf)
        ph[0] = 0.0
        if taps % 2 == 0:
            ph[-1] = 0.0
        h = np.fft.irfft(np.exp(1j * ph), taps) * win
        out[c] = h / np.sqrt(np.sum(h * h))
    return out


def doppler_3d(x, t0, pos_fn, fs=48000, air_exag=2.2):
    """Physical moving-source propagation delay (Doppler pitch shift) plus high-frequency air absorption."""
    x = np.asarray(x, float)
    n = len(x)
    if n == 0:
        return x
    step = 64
    ks = np.arange(0, n, step)
    rs = np.array([max(float(np.linalg.norm(pos_fn(t0 + k / fs))), 0.25) for k in ks])
    r_full = np.interp(np.arange(n), ks, rs)
    y = fractional_delay(x, (r_full - r_full.min()) / C_SOUND, fs)
    r_med = float(np.median(r_full))
    a_db = 0.13 * r_med * air_exag
    if a_db >= 0.05:
        fc = min(20000.0, 10000.0 / math.sqrt(max(10.0 ** (a_db / 10.0) - 1.0, 1e-6)))
        if fc < 19500.0:
            y = filt(y, "low", fc, fs, 2)
    return y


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
_WEIGHT = {
    "L": 1.0, "R": 1.0, "FL": 1.0, "FR": 1.0, "C": 1.0, "LFE": 0.0,
    "TFL": 1.0, "TFR": 1.0, "Ls": 1.41, "Rs": 1.41, "SL": 1.41, "SR": 1.41,
}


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
