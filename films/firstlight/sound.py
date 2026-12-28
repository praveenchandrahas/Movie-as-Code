"""5.1.2 soundtrack for Wavefront: First Light, synthesised from the same events and paths as the picture.

All times come from film.TL; the moving sounds follow the same functions the picture uses (film.swarm_head,
film.GATE_SIDE, film.STAR_BIRTHS, film.warp_speed). Builds in "5.1.2" (FL, FR, C, LFE, TFL, TFR, SL, SR in 7.1
container order), and folds to "5.1" and "stereo" for previews.

What each chapter is for, as sound:
  spark    each speaker alone, by name: one bell in one speaker, in the order of film.ROLL_CALL, then the subwoofer
  tide     speaker pairs: two pure tones a few Hz apart, one in each speaker of a pair, so they beat across the room
  swarm    one source circling the seat for two turns, then climbing into the ceiling pair and falling
  nebula   stars at points in the room; a shimmer in the ceiling pair only
  dawn     the quietest passage, then the hardest low hit
  warp     front-to-back passes on the left, the right and overhead, closer and closer together
  finale   1.2 s of exact digital zero, the detonation, the chord

The LFE keeps to the rules Horizon Rush set for this room (Bus.lfe_sculpt): hits centred on 38-55 Hz, nothing
sustained in the 63-92 Hz band, one gain for the whole film and no limiter."""
import math
import os
import sys

import numpy as np

from movie_as_code.sound import dsp

A2, CS3, E3, GS3, A3, CS4, E4, A4, B4, CS5, E5, FS5, A5, B5 = (110.0, 138.59, 164.81, 207.65, 220.0, 277.18, 329.63, 440.0,
                                                               493.88, 554.37, 659.25, 739.99, 880.0, 987.77)
ROLL_NOTES = {"C": A4, "FL": B4, "FR": CS5, "SR": E5, "SL": FS5, "TFL": A5, "TFR": B5}


def _film():
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import film
    return film


def _whoosh(d, f_lo, f_hi, fs, seed, a=0.12, r=0.28):
    x = dsp.filt(dsp.pink(d, fs, seed=seed), "bandpass", [f_lo, f_hi], fs, 2)
    return x * dsp.env(len(x), a * d, r * d, fs)


def _clamp01(x):
    return min(1.0, max(0.0, x))


def _shepard(d, fs, octaves_up, f_lo=110.0, n=5):
    """A tone that seems to rise for ever: n partials an octave apart, each fading in at the bottom and out at the
    top. octaves_up: how many octaves the tone has risen at each sample."""
    x = np.zeros(int(d * fs))
    for k in range(n):
        pos = (k + octaves_up) % n
        f = f_lo * 2.0 ** pos
        x += np.exp(-((pos - n / 2) / (n / 4.4)) ** 2) * np.sin(2 * np.pi * np.cumsum(f) / fs)
    return x / n


def mix(tl, layout="5.1.2"):
    film = _film()
    b = dsp.Bus(tl, layout, speakers=film.SPEAKERS)
    fs, ev = b.fs, tl.events
    d_total = tl.duration
    n_total = len(b.x)
    send = np.zeros(n_total)
    mains = [n for n in b.names if n != "LFE"]

    def rev(mono, t0, gain):
        i0 = int(round(t0 * fs))
        if i0 < 0:
            mono, i0 = mono[-i0:], 0
        n = min(len(mono), n_total - i0)
        if n > 0:
            send[i0:i0 + n] += gain * mono[:n]

    def speaker(mono, t0, name, gain=1.0):
        """A sound in one speaker and no other. Where the layout has no such speaker it is panned to where it was."""
        if name in b.names:
            b.direct(mono, t0, [name], gain)
        else:
            x, y, z = film.SPEAKERS[name]
            b.place3d(mono * gain, t0, (2.2 * x, 2.2 * y, 2.2 * z), phase_cue=False, dist_gain=False)

    # ================================================================== 1. spark: the roll call
    t1 = ev["first_light"]
    speaker(dsp.bell(A4, 5.0, decay=0.7, fs=fs) * 0.20, t1, "C")
    for name, tk in zip(film.ROLL_CALL, ev["roll_call"]):
        f0 = ROLL_NOTES[name]
        note = dsp.bell(f0, 3.2, decay=1.1, fs=fs) * 0.24
        breath = _whoosh(0.9, 500.0, 5000.0, fs, seed=20 + int(f0), a=0.05, r=0.6) * 0.05      # the ring leaving it
        note[:len(breath)] += breath
        speaker(note, tk, name)
        rev(note, tk, 0.12)
        # the wave reaching the seat: a soft low knock, everywhere at once
        x, y = film.speaker_map(name)
        arrive = tk + 1.6 * math.hypot(x, y) / film.RIPPLE_SPEED
        b.direct(dsp.bell(f0 / 4, 0.6, decay=5.0, fs=fs) * 0.035, arrive, mains)
    ts = ev["sub_wake"]
    tt = dsp.tt(2.8, fs)
    swell = np.sin(2 * np.pi * 40.0 * tt) * dsp.env(len(tt), 0.55, 1.7, fs)
    b.lfe_sculpt(swell, ts, gain=0.9)
    b.lfe_sculpt(dsp.thump(58.0, 38.0, 1.6, sweep=9.0, decay=2.2, fs=fs), ts + 0.42, gain=0.55)
    b.direct(dsp.bell(A2, 2.6, decay=1.2, fs=fs) * 0.06, ts, mains)
    tc = ev["chorus"]
    for k, name in enumerate(film.ROLL_CALL):
        speaker(dsp.bell(ROLL_NOTES[name], 3.4, decay=0.8, fs=fs) * 0.15, tc + 0.05 * k, name)
    dsp.pad(b, tc - 0.2, ev["tide_open"] + 1.0 - tc, [A2, E3, A3, CS4, E4, B4], gain=0.05, a=1.6, r=1.6, lp=3000, bright=0.3)
    rise = _whoosh(2.4, 300.0, 6000.0, fs, seed=3, a=0.75, r=0.2) * 0.16
    b.decorrelated_bed(rise, tc, gain=1.0, tau_ms=12.0, seed=1)

    # ================================================================== 2. tide: pairs that beat
    t0 = ev["join_caustic"] - 0.4
    d = ev["join_gold"] + 0.6 - t0
    water = dsp.filt(dsp.pink(d, fs, seed=11), "bandpass", [200.0, 3200.0], fs, 2)
    tw = dsp.tt(d, fs)
    water *= dsp.env(len(water), 1.0, 1.2, fs) * (0.6 + 0.4 * np.sin(2 * np.pi * 0.21 * tw) ** 2)
    b.decorrelated_bed(water * 0.11, t0, gain=1.0, tau_ms=14.0, seed=2)
    dsp.pad(b, ev["tide_open"] - 0.5, ev["join_gold"] + 0.7 - (ev["tide_open"] - 0.5), [A2, E3, A3, E4, B4], gain=0.04, a=2.0,
            r=1.5, lp=2400)
    pairs = ((("FL", "FR"), A3, 3.0), (("SL", "SR"), CS4, 3.5), (("TFL", "TFR"), E4, 4.5))
    for tb, (names, f0, beat) in zip(ev["beats"], pairs):
        tb_ = dsp.tt(2.3, fs)
        e = dsp.env(len(tb_), 0.5, 0.9, fs) * 0.10
        speaker(np.sin(2 * np.pi * f0 * tb_) * e, tb, names[0])
        speaker(np.sin(2 * np.pi * (f0 + beat) * tb_) * e, tb, names[1])
    rng = np.random.default_rng(5)
    for k in range(9):                                        # glints on the water, each at its own point in the room
        tg = ev["tide_open"] + 0.6 + (ev["crest_run"] - 1.0 - ev["tide_open"]) * (k + rng.random() * 0.6) / 9
        f0 = (E5, A5, B5, 1318.5, 1760.0)[k % 5]
        pos = (rng.uniform(-2.2, 2.2), rng.uniform(-1.5, 2.4), rng.uniform(0.1, 1.6))
        g = dsp.bell(f0, 1.6, decay=2.4, fs=fs) * 0.07
        b.place3d(g, tg, pos, spread=6.0, phase_cue=True)
        rev(g, tg, 0.4)
    tcr = ev["crest_run"]
    crest = _whoosh(2.4, 140.0, 3800.0, fs, seed=12, a=0.5, r=0.25) * 0.30
    b.place3d(crest, tcr - 1.8, lambda t: (0.0, 4.0 - 3.6 * (t - (tcr - 1.8)), 0.25), spread=30.0, phase_cue=True, doppler=True)
    hit = dsp.thump(86.0, 42.0, 2.0, sweep=13.0, decay=2.6, fs=fs)
    b.lfe_sculpt(hit, tcr, gain=0.8)
    b.place3d(hit * 0.25, tcr, (0.0, 1.5, 0.1), spread=40.0, phase_cue=False)
    rev(hit * 0.2, tcr, 0.4)

    # ================================================================== 3. swarm: one source round the seat
    s0, s1 = ev["swarm_in"] - 0.7, ev["pour"] + 1.0
    d = s1 - s0
    tsw = dsp.tt(d, fs)

    def head(t):
        az, height, radius = film.swarm_head(t)
        a = math.radians(az)
        return (radius * math.sin(a), radius * math.cos(a), height)

    flutter = 0.55 + 0.45 * np.sin(2 * np.pi * (13.0 * tsw + 1.5 * np.sin(2 * np.pi * 0.7 * tsw))) ** 2
    wings = dsp.filt(dsp.pink(d, fs, seed=21), "bandpass", [700.0, 6500.0], fs, 2) * flutter
    up = np.clip((s0 + tsw - ev["ascend"][0]) / (ev["ascend"][1] - ev["ascend"][0]), 0.0, 1.0)       # the climb
    tone = sum(np.sin(2 * np.pi * np.cumsum(f * 2.0 ** (0.9 * up) * (1 + 0.004 * np.sin(2 * np.pi * (5.0 + k) * tsw))) / fs)
               for k, f in enumerate((A4, CS5, E5, 987.77))) / 4
    body = dsp.filt(dsp.pink(d, fs, seed=22), "bandpass", [110.0, 420.0], fs, 2)
    e = dsp.env(len(tsw), 0.9, 0.5, fs)
    b.place3d((wings * 0.34 + tone * 0.09 * flutter) * e, s0, head, spread=16.0, phase_cue=True, doppler=True)
    b.place3d(body * 0.22 * e, s0, head, spread=34.0, phase_cue=False)
    rest = dsp.filt(dsp.pink(d, fs, seed=23), "bandpass", [2500.0, 9000.0], fs, 2) * e
    b.decorrelated_bed(rest * 0.022, s0, gain=1.0, tau_ms=10.0, seed=3)
    for n_turn in range(3):                                   # each time the head crosses the screen: a low pulse
        tp = ev["orbit"][0] + n_turn * film.SWARM_PERIOD
        b.lfe_sculpt(dsp.thump(64.0, 42.0, 1.8, sweep=6.0, decay=2.0, fs=fs), tp - 0.15, gain=0.42)
    tp = ev["pour"]
    fall = _whoosh(1.5, 250.0, 7000.0, fs, seed=24, a=0.2, r=0.4) * 0.30
    b.place3d(fall, tp - 0.3, lambda t: (0.0, 0.6 + 1.2 * _clamp01((t - tp + 0.3) / 1.2), 2.3 - 2.9 * _clamp01((t - tp + 0.3) / 1.2)),
              spread=26.0, phase_cue=True, doppler=True)
    pour_hit = dsp.thump(80.0, 44.0, 1.8, sweep=10.0, decay=2.4, fs=fs)
    b.lfe_sculpt(pour_hit, tp + 0.55, gain=0.7)
    b.decorrelated_bed(_whoosh(2.0, 400.0, 8000.0, fs, seed=25, a=0.3, r=0.5) * 0.16, tp + 0.3, gain=1.0, tau_ms=10.0, seed=4)

    # ================================================================== 4. nebula: points in the room, and the ceiling
    n0 = ev["join_magenta"] - 0.4
    dsp.pad(b, n0, ev["join_core"] + 0.6 - n0, [A2, CS3, E3, GS3, CS4, 415.30], gain=0.06, a=2.2, r=1.4, lp=2600, bright=0.22)
    for k, (tk, pos) in enumerate(zip(ev["star_births"], film.STAR_BIRTHS)):
        f0 = (A5, E5, 1318.5, CS5)[k]
        star = dsp.bell(f0, 3.0, decay=1.0, fs=fs) * 0.17 + dsp.bell(f0 * 1.5, 3.0, decay=1.5, fs=fs) * 0.09
        spark = dsp.filt(dsp.noise(0.35, fs, seed=40 + k), "highpass", 3000.0, fs, 3) * dsp.env(int(0.35 * fs), 0.002, 0.3, fs) * 0.10
        star[:len(spark)] += spark
        b.place3d(star, tk, pos, spread=4.0, phase_cue=True)
        rev(star, tk, 0.5)
        b.lfe_sculpt(dsp.thump(60.0, 45.0, 1.2, sweep=8.0, decay=3.0, fs=fs), tk, gain=0.25)
    tcn = ev["canopy"]
    dc = 4.4
    tcc = dsp.tt(dc, fs)
    shimmer = dsp.filt(dsp.pink(dc, fs, seed=41), "bandpass", [3000.0, 10000.0], fs, 2)
    shimmer *= dsp.env(len(tcc), 1.0, 1.6, fs) * (0.6 + 0.4 * np.sin(2 * np.pi * 6.0 * tcc) ** 2)
    b.decorrelated_bed(shimmer * 0.085, tcn - 0.4, gain=1.0, names=[c for c in ("TFL", "TFR") if c in b.names] or mains,
                       tau_ms=9.0, seed=5)
    for k, f0 in enumerate((E5, A5, B5, 1318.5, 1760.0, 1318.5)):
        tk = tcn + 0.1 + 0.52 * k
        x = (-1.0, 1.0, -0.6, 0.6, -0.2, 0.9)[k]
        chime = dsp.bell(f0, 2.2, decay=1.5, fs=fs) * 0.07
        b.place3d(chime, tk, (x, 0.9, 2.2), spread=6.0, phase_cue=True)
        rev(chime, tk, 0.4)
    tcd = ev["core_dive"]
    dd = ev["join_core"] + 0.3 - tcd
    tdv = dsp.tt(dd, fs)
    grow = (tdv / dd) ** 1.6
    dive = dsp.filt(dsp.pink(dd, fs, seed=42), "bandpass", [160.0, 5000.0], fs, 2) * grow * dsp.env(len(tdv), 0.1, 0.35, fs)
    b.decorrelated_bed(dive * 0.20, tcd, gain=1.0, tau_ms=12.0, seed=6)
    glide = np.sin(2 * np.pi * np.cumsum(A2 * 2.0 ** (tdv / dd)) / fs) * grow * dsp.env(len(tdv), 0.1, 0.35, fs)
    b.place3d(glide * 0.10, tcd, (0.0, 2.2, 0.3), spread=30.0, phase_cue=False)
    b.lfe_sculpt(np.sin(2 * np.pi * 42.0 * tdv) * grow * dsp.env(len(tdv), 0.1, 0.4, fs), tcd, gain=0.6)

    # ================================================================== 5. dawn: quiet, then the hit
    q0 = ev["join_core"] - 0.2
    tsr = ev["sunrise"]
    dsp.pad(b, q0, tsr + 0.4 - q0, [A3, E4, 1318.5], gain=0.014, a=1.5, r=0.8, lp=3000, bright=0.1,
            names=[c for c in ("FL", "FR", "TFL", "TFR", "L", "R") if c in b.names])
    db = 2.6                                                  # the breath in before the sun
    tbr = dsp.tt(db, fs)
    breath = dsp.filt(dsp.pink(db, fs, seed=51), "bandpass", [900.0, 9000.0], fs, 2) * (tbr / db) ** 3 * dsp.env(len(tbr), 0.05, 0.04, fs)
    b.place3d(breath * 0.22, tsr - db, (0.0, 2.4, 0.5), spread=24.0, phase_cue=True)
    sun = dsp.thump(95.0, 42.0, 3.4, sweep=12.0, decay=1.6, fs=fs)
    b.lfe_sculpt(sun, tsr, gain=1.0)
    b.place3d(sun * 0.40, tsr, (0.0, 2.2, 0.2), spread=34.0, phase_cue=False)
    rev(sun * 0.3, tsr + 0.02, 0.45)
    dsp.pad(b, tsr, ev["join_sun"] + 0.7 - tsr, [A2, E3, A3, CS4, E4, A4, E5], gain=0.07, a=0.06, r=1.6, lp=3600, bright=0.3)
    for f0, x in ((E5, -0.9), (A5, 0.0), (1318.5, 0.9)):
        ray = dsp.bell(f0, 4.0, decay=0.8, fs=fs) * 0.10
        b.place3d(ray, tsr + 0.03, (x, 2.2, 0.9), spread=8.0, phase_cue=True)
        rev(ray, tsr + 0.03, 0.4)
    l0, l1 = ev["light_sweep"]
    sweep = _whoosh(l1 - l0, 260.0, 5200.0, fs, seed=52, a=0.3, r=0.3) * 0.17
    b.place3d(sweep, l0, lambda t: (0.0, 3.0 - 5.0 * _clamp01((t - l0) / (l1 - l0)),
                                    0.3 + 1.5 * math.sin(math.pi * _clamp01((t - l0) / (l1 - l0)))),
              spread=26.0, phase_cue=True)
    tf = ev["sun_flood"]
    df = ev["join_sun"] + 0.4 - tf
    flood = _whoosh(df, 500.0, 9000.0, fs, seed=53, a=0.7, r=0.2) * 0.13
    b.decorrelated_bed(flood, tf, gain=1.0, tau_ms=11.0, seed=7)

    # ================================================================== 6. warp: passes, closer and closer together
    te = ev["warp_engage"]
    w1 = ev["join_white"] + 0.35
    dw = w1 - te
    twp = dsp.tt(dw, fs)
    level = (0.25 + 0.75 * (twp / dw) ** 1.3) * dsp.env(len(twp), 1.0, 0.12, fs)
    riser = _shepard(dw, fs, 0.30 * twp + 0.035 * twp ** 2) * level
    b.decorrelated_bed(riser * 0.38, te, gain=1.0, tau_ms=13.0, seed=8)
    rush = dsp.filt(dsp.pink(dw, fs, seed=61), "bandpass", [300.0, 7000.0], fs, 2) * level ** 2
    b.decorrelated_bed(rush * 0.17, te, gain=1.0, tau_ms=10.0, seed=9)
    engine = dsp.filt(dsp.noise(dw, fs, seed=62), "bandpass", [36.0, 56.0], fs, 4) * level * 9.0
    b.lfe_sculpt(engine, te, gain=0.9)
    for k, tg in enumerate(ev["gates"]):
        ox, oz = film.GATE_SIDE[k]
        dg = 1.15 - 0.075 * k                                 # each pass is quicker than the last
        zing = np.sin(2 * np.pi * (A4 * 2.0 ** (k / 7.0)) * dsp.tt(dg, fs)) * dsp.env(int(dg * fs), 0.3 * dg, 0.4 * dg, fs)
        gate = _whoosh(dg, 300.0, 7000.0, fs, seed=70 + k, a=0.35, r=0.35) * 0.40 + zing * 0.09
        b.place3d(gate, tg - dg / 2, lambda t, tg=tg, dg=dg, ox=ox, oz=oz: (1.5 * ox, -9.0 * (t - tg) / dg, 0.3 + 1.7 * oz),
                  spread=10.0, phase_cue=True, doppler=True)
        b.lfe_sculpt(dsp.thump(72.0, 46.0, 0.6, sweep=14.0, decay=7.0, fs=fs), tg, gain=0.36)

    # ================================================================== 7. finale
    i0, i1 = ev["implode"]
    di = i1 - i0
    tim = dsp.tt(di, fs)
    pull = (np.sin(2 * np.pi * np.cumsum(520.0 * 0.22 ** (tim / di)) / fs) * 0.20
            + dsp.filt(dsp.pink(di, fs, seed=81), "bandpass", [200.0, 4200.0], fs, 2) * 0.20) * dsp.env(len(tim), 0.15, 0.03, fs)
    pull *= 0.5 + 0.9 * (tim / di)
    b.place3d(pull, i0, lambda t: (2.4 * (1.0 - (t - i0) / di) * math.sin(4.5 * math.pi * (t - i0)),
                                   0.4 + 2.0 * (t - i0) / di - 1.6 * (1.0 - (t - i0) / di) * math.cos(4.5 * math.pi * (t - i0)) * 0.5,
                                   1.5 * (1.0 - (t - i0) / di)),
              spread=12.0, phase_cue=True, doppler=True)
    sink = np.sin(2 * np.pi * np.cumsum(54.0 - 14.0 * tim / di) / fs) * (tim / di) ** 2 * dsp.env(len(tim), 0.1, 0.02, fs)
    b.lfe_sculpt(sink, i0, gain=0.6)

    tdet = ev["detonate"]
    boom = dsp.thump(95.0, 39.0, 3.4, sweep=12.0, decay=1.7, fs=fs)
    b.lfe_sculpt(boom, tdet, gain=1.0)
    b.place3d(boom * 0.44, tdet, (0.0, 2.2, 0.2), spread=34.0, phase_cue=False)
    rev(boom * 0.35, tdet + 0.02, 0.45)
    shock = _whoosh(1.9, 180.0, 7000.0, fs, seed=82, a=0.02, r=0.6) * 0.36
    b.place3d(shock, tdet, lambda t: (0.0, 2.4 - 4.8 * _clamp01((t - tdet) / 1.3),
                                      0.3 + 1.3 * math.sin(math.pi * _clamp01((t - tdet) / 1.3))),
              spread=30.0, phase_cue=True, doppler=True)
    b.decorrelated_bed(_whoosh(1.2, 800.0, 10000.0, fs, seed=83, a=0.01, r=0.8) * 0.14, tdet, gain=1.0, tau_ms=9.0, seed=10)
    dsp.pad(b, tdet + 0.05, d_total - tdet - 0.05, [A2, E3, A3, CS4, E4, A4, E5], gain=0.066, a=0.6, r=2.4, lp=3600, bright=0.28)

    tbr_ = ev["brand_in"]
    for f0, x in ((E4, -1.2), (A4, 0.0), (E5, 1.2)):
        note = dsp.bell(f0, 4.5, decay=0.8, fs=fs) * 0.12
        b.place3d(note, tbr_, (x, 2.2, 0.3), spread=8.0, phase_cue=True)
        rev(note, tbr_, 0.35)
    for sgn in (-1.0, 1.0):                                   # the edge that writes the letters, from the middle outward
        write = _whoosh(0.85, 1500.0, 9000.0, fs, seed=84 + int(sgn), a=0.1, r=0.5) * 0.12
        b.place3d(write, tbr_, lambda t, s=sgn: (s * 2.4 * _clamp01((t - tbr_) / 0.8), 2.2, 0.3), spread=6.0, phase_cue=True)
    tsb = ev["sub_in"]
    under = dsp.bell(CS5, 3.5, decay=1.1, fs=fs) * 0.085
    b.place3d(under, tsb, (0.0, 2.2, 0.2), spread=10.0, phase_cue=True)
    rev(under, tsb, 0.4)
    b.lfe_sculpt(dsp.thump(70.0, 44.0, 2.6, sweep=7.0, decay=1.5, fs=fs), tsb, gain=0.5)
    ttg = ev["tag_in"]
    halo = dsp.bell(A5, 4.6, decay=0.9, fs=fs) * 0.11
    b.place3d(halo, ttg, lambda t: (1.5 * math.sin(1.5 * (t - ttg)), 1.4 * math.cos(1.5 * (t - ttg)), 1.7), spread=12.0, phase_cue=True)
    rev(halo, ttg, 0.35)
    glint = _whoosh(1.8, 2000.0, 10000.0, fs, seed=86, a=0.3, r=0.4) * 0.09
    b.place3d(glint, ttg, lambda t: (-2.3 + 4.6 * _clamp01((t - ttg) / 1.8), 2.2, 0.35), spread=6.0, phase_cue=True)
    surge = dsp.thump(78.0, 44.0, 3.0, sweep=9.0, decay=1.4, fs=fs)
    b.lfe_sculpt(surge, ttg, gain=0.8)
    b.place3d(surge * 0.26, ttg, (0.0, 1.8, 0.5), spread=32.0, phase_cue=False)
    th = ev["horizon_hold"]
    last = dsp.bell(A3, 3.4, decay=0.9, fs=fs) * 0.10 + dsp.bell(E4, 3.4, decay=1.0, fs=fs) * 0.06
    b.decorrelated_bed(last, th, gain=1.0, tau_ms=14.0, seed=11)
    rev(last, th, 0.3)

    # ================================================================== the room, the silence, the fades
    b.room(send, seconds=2.7, gain=0.28, predelay=0.02)
    z0, z1 = (int(round(v * fs)) for v in ev["silence"])
    n_tap = min(int(0.03 * fs), z0)
    b.x[z0 - n_tap:z0] *= np.linspace(1.0, 0.0, n_tap)[:, None]
    b.x[z0:z1] = 0.0                                          # exact digital zero, after the reverb
    step = 480
    g = np.array([tl.fade_gain(tk) for tk in dsp.tt(d_total, fs)[::step]])
    b.x *= np.repeat(np.sqrt(g), step)[:n_total, None]
    b.x[z0:z1] = 0.0
    return b
