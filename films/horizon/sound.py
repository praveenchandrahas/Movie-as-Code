"""5.1.2 pre-panned & pre-phased soundtrack for Wavefront: Horizon Rush.

All event times come from film.TL. Builds in "5.1.2" (FL, FR, C, LFE, TFL, TFR, SL, SR in 7.1 container order for
PipeWire -> CamillaDSP -> Z906 + ceiling amp), as well as "5.1" and "stereo" preview fold-downs."""
import json
import math
import os
import sys

import numpy as np

from movie_as_code.sound import dsp


def _load_film_module():
    here = os.path.dirname(os.path.abspath(__file__))
    if here not in sys.path:
        sys.path.insert(0, here)
    import film
    return film


def _load_motion_curves(film_path):
    path = os.path.join(film_path, "motion_curves.json")
    if not os.path.exists(path):
        return {}
    return json.load(open(path)).get("scenes", {})


def _motion_envelope(curves, sc_name, t0, n_samples, tl, fs):
    curve = curves.get(sc_name)
    if not curve:
        return np.ones(n_samples)
    sc = tl.scene(sc_name)
    t_abs = t0 + np.arange(n_samples) / fs
    t_grid = np.linspace(sc.start, sc.end, len(curve))
    energy = np.interp(t_abs, t_grid, np.asarray(curve, dtype=float), left=curve[0], right=curve[-1])
    return 0.75 + 0.45 * energy


def _sweep_whoosh(d, f_lo, f_hi, fs, seed):
    t = dsp.tt(d, fs)
    nz = dsp.pink(d, fs, seed=seed)
    lo = dsp.filt(nz, "bandpass", [f_lo, f_hi], fs, 2)
    return lo * dsp.env(len(t), 0.12 * d, 0.28 * d, fs)


def _add_spatial_signature(b, ev, fs, add_rev):
    """Add an original 5.1.2 Wavefront spatial signature across 51.5-56.0 s (LFE surge + 360 vortex + dome bloom)."""
    t_sig = ev["voice_in"]
    t_tag = ev["tag_in"]

    # Tactile two-stage LFE surge tailored for Z906 + drone2 (38-55 Hz)
    sig_sub1 = dsp.thump(98.0, 40.0, 3.8, sweep=14.0, decay=1.25, fs=fs)
    b.lfe_sculpt(sig_sub1, t_sig, gain=1.0)
    b.place3d(sig_sub1 * 0.34, t_sig, (0.0, 2.0, 0.25), spread=36.0, phase_cue=False)
    add_rev(sig_sub1 * 0.28, t_sig, 0.45)

    sig_sub2 = dsp.thump(76.0, 44.0, 2.8, sweep=9.0, decay=1.4, fs=fs)
    b.lfe_sculpt(sig_sub2, t_tag, gain=0.88)
    b.place3d(sig_sub2 * 0.28, t_tag, (0.0, 1.8, 0.5), spread=32.0, phase_cue=False)

    # 360-degree rising kinetic vortex (SL -> FL -> FR -> SR -> ceiling)
    vortex = _sweep_whoosh(3.8, 180.0, 6200.0, fs, seed=401) * 0.36
    b.place3d(
        vortex, t_sig,
        lambda t: (
            2.2 * math.sin(2.5 * math.pi * (t - t_sig) / 3.8 - 0.75 * math.pi),
            2.2 * math.cos(2.5 * math.pi * (t - t_sig) / 3.8 - 0.75 * math.pi),
            0.1 + 2.0 * min(1.0, max(0.0, (t - t_sig) / 3.2)),
        ),
        spread=16.0, phase_cue=True, doppler=True,
    )

    # Dual counter-rotating overhead crystalline arcs converging at ceiling zenith on tag_in
    t_arc = t_sig + 0.15
    arc_l = (
        dsp.bell(220.0, 3.6, decay=0.85, fs=fs) * 0.14
        + dsp.bell(329.63, 3.6, decay=0.95, fs=fs) * 0.12
        + dsp.bell(659.25, 3.6, decay=1.15, fs=fs) * 0.10
        + _sweep_whoosh(3.6, 1200.0, 7600.0, fs, seed=402) * 0.14
    )
    arc_r = (
        dsp.bell(277.18, 3.6, decay=0.85, fs=fs) * 0.14
        + dsp.bell(493.88, 3.6, decay=0.95, fs=fs) * 0.11
        + dsp.bell(987.77, 3.6, decay=1.15, fs=fs) * 0.09
        + _sweep_whoosh(3.6, 1400.0, 8200.0, fs, seed=403) * 0.14
    )
    b.place3d(
        arc_l, t_arc,
        lambda t: (
            -1.9 + 3.8 * min(1.0, max(0.0, (t - t_arc) / 3.2)),
            -1.4 + 3.2 * min(1.0, max(0.0, (t - t_arc) / 3.2)),
            0.35 + 1.95 * math.sin(math.pi * min(1.0, max(0.0, (t - t_arc) / 3.2))),
        ),
        spread=14.0, phase_cue=True, doppler=True,
    )
    b.place3d(
        arc_r, t_arc,
        lambda t: (
            1.9 - 3.8 * min(1.0, max(0.0, (t - t_arc) / 3.2)),
            -1.4 + 3.2 * min(1.0, max(0.0, (t - t_arc) / 3.2)),
            0.35 + 1.95 * math.sin(math.pi * min(1.0, max(0.0, (t - t_arc) / 3.2))),
        ),
        spread=14.0, phase_cue=True, doppler=True,
    )

    # Wide 7-speaker room-dissolving harmonic bloom at tag_in
    bloom = (
        dsp.bell(440.0, 4.2, decay=0.75, fs=fs) * 0.10
        + dsp.bell(659.25, 4.2, decay=0.85, fs=fs) * 0.08
        + _sweep_whoosh(4.2, 420.0, 5400.0, fs, seed=404) * 0.14
    )
    b.decorrelated_bed(bloom, t_tag - 0.15, gain=0.95, tau_ms=15.0, seed=9)
    add_rev(bloom, t_tag - 0.15, 0.50)


def mix(tl, layout="5.1.2"):
    film = _load_film_module()
    b = dsp.Bus(tl, layout, speakers=film.SPEAKERS)
    fs, ev = b.fs, tl.events
    d_total = tl.duration
    n_total = len(b.x)
    reverb_send = np.zeros(n_total)
    curves = _load_motion_curves(film.PATH)

    def _add_rev(mono, t0, gain):
        i0 = int(round(t0 * fs))
        if i0 < 0:
            mono, i0 = mono[-i0:], 0
        n = min(len(mono), n_total - i0)
        if n > 0:
            reverb_send[i0:i0 + n] += gain * mono[:n]

    # ------------------------------------------------------------------ 1. Decorrelated biome beds
    # Turquoise surf wash
    d_surf = ev["join_vapour"] + 0.5
    surf_bed = dsp.filt(dsp.pink(d_surf, fs, seed=101), "bandpass", [180.0, 4200.0], fs, 2)
    t_s = dsp.tt(d_surf, fs)
    surf_env = dsp.env(len(t_s), 0.6, 1.2, fs) * np.interp(
        t_s, [0.0, ev["crest_slam"], ev["join_spray"], d_surf], [0.55, 1.0, 0.85, 0.2]
    ) * _motion_envelope(curves, "surf", 0.0, len(t_s), tl, fs)
    b.decorrelated_bed(surf_bed * surf_env * 0.16, 0.0, gain=1.0, tau_ms=14.0, seed=1)

    # Emerald canyon & twin waterfalls roar
    t_can0 = ev["join_spray"] - 0.5
    d_can = (ev["join_dust"] + 0.5) - t_can0
    can_bed = dsp.filt(dsp.pink(d_can, fs, seed=102), "bandpass", [220.0, 5200.0], fs, 2)
    can_env = dsp.env(len(can_bed), 0.8, 1.0, fs) * _motion_envelope(curves, "canyon", t_can0, len(can_bed), tl, fs)
    b.decorrelated_bed(can_bed * can_env * 0.14, t_can0, gain=1.0, tau_ms=13.0, seed=2)

    # Twin close-field waterfalls left and right (pre-phased Haas/all-pass cues)
    d_wf = ev["join_vapour"] - ev["join_spray"] + 1.0
    wf_l = dsp.filt(dsp.pink(d_wf, fs, seed=103), "bandpass", [300.0, 6800.0], fs, 2) * dsp.env(int(d_wf * fs), 0.6, 0.8, fs)
    wf_r = dsp.filt(dsp.pink(d_wf, fs, seed=104), "bandpass", [320.0, 7200.0], fs, 2) * dsp.env(int(d_wf * fs), 0.6, 0.8, fs)
    b.place3d(wf_l * 0.13, ev["join_spray"] - 0.3, (-1.6, 1.3, 0.5), spread=22.0, phase_cue=True)
    b.place3d(wf_r * 0.13, ev["join_spray"] - 0.3, (1.6, 1.3, 0.5), spread=22.0, phase_cue=True)

    # Vermilion mesa & crimson dunes warm desert wind bed
    t_des0 = ev["join_vapour"] - 0.4
    d_des = (ev["join_glare"] + 0.6) - t_des0
    des_bed = dsp.filt(dsp.pink(d_des, fs, seed=105), "bandpass", [140.0, 2600.0], fs, 2)
    des_motion = 0.5 * (
        _motion_envelope(curves, "mesa", t_des0, len(des_bed), tl, fs)
        + _motion_envelope(curves, "dunes", t_des0, len(des_bed), tl, fs)
    )
    b.decorrelated_bed(des_bed * dsp.env(len(des_bed), 0.9, 1.0, fs) * des_motion * 0.15, t_des0, gain=1.0, tau_ms=15.0, seed=3)

    # High-altitude sapphire glacier crisp air (biased upper/front)
    t_gl0 = ev["join_glare"] - 0.4
    d_gl = (ev["join_cloud"] + 0.6) - t_gl0
    gl_air = dsp.filt(dsp.pink(d_gl, fs, seed=106), "bandpass", [420.0, 7500.0], fs, 2)
    gl_env = dsp.env(len(gl_air), 0.7, 0.9, fs) * _motion_envelope(curves, "glacier", t_gl0, len(gl_air), tl, fs)
    b.decorrelated_bed(gl_air * gl_env * 0.12, t_gl0,
                       names=[c for c in ("FL", "FR", "TFL", "TFR", "L", "R") if c in b.names], tau_ms=11.0, seed=4)

    # Golden cloud sea wide harmonic pad (wall-dissolving 7-speaker chord)
    t_cl0 = ev["join_cloud"] - 0.6
    d_cl = ev["implode"][0] + 0.8 - t_cl0
    dsp.pad(b, t_cl0, d_cl, [110.0, 164.81, 220.0, 277.18, 329.63, 440.0], gain=0.055, a=1.2, r=1.0, lp=3200, bright=0.3)

    # ------------------------------------------------------------------ 2. 360 & Overhead Pre-Panned / Pre-Phased Events
    # Sun glint shimmer FL <-> FR
    glint = dsp.bell(1318.5, 2.2, decay=1.8, fs=fs) * 0.08 + dsp.bell(1760.0, 2.2, decay=2.1, fs=fs) * 0.05
    b.place3d(glint, ev["sun_glint"], lambda t: (2.2 * math.sin(2.5 * (t - ev["sun_glint"])), 2.2, 0.3), phase_cue=True)

    # Wave curl sweeping FL -> TFL -> TFR -> SR (Doppler + 3D phase)
    d_curl = ev["crest_slam"] - ev["wave_curl"] + 0.6
    curl_snd = _sweep_whoosh(d_curl, 240.0, 4800.0, fs, seed=201) * 0.22
    b.place3d(
        curl_snd, ev["wave_curl"],
        lambda t: (
            2.2 * math.sin(math.pi * ((t - ev["wave_curl"]) / max(d_curl, 0.1) - 0.5)),
            1.8 * math.cos(0.9 * math.pi * ((t - ev["wave_curl"]) / max(d_curl, 0.1))),
            0.3 + 1.9 * math.sin(math.pi * min(1.0, max(0.0, (t - ev["wave_curl"]) / max(d_curl, 0.1)))),
        ),
        spread=14.0, phase_cue=True, doppler=True,
    )

    # Crest slam (42 Hz LFE slam + 360 white foam wash)
    slam_hit = dsp.thump(92.0, 42.0, 2.2, sweep=14.0, decay=2.8, fs=fs)
    b.lfe_sculpt(slam_hit, ev["crest_slam"], gain=0.78)
    b.place3d(slam_hit * 0.28, ev["crest_slam"], (0.0, 2.0, 0.2), spread=35.0, phase_cue=False)
    foam = _sweep_whoosh(2.0, 500.0, 8200.0, fs, seed=202) * 0.24
    b.decorrelated_bed(foam, ev["crest_slam"], gain=0.95, tau_ms=10.0, seed=5)
    _add_rev(slam_hit * 0.2, ev["crest_slam"], 0.4)

    # Overhead rainbow arc chimes (TFL -> TFR)
    for k, freq in enumerate((659.25, 880.0, 1174.66)):
        t_b = ev["rainbow_arc"] + 0.22 * k
        chime = dsp.bell(freq, 2.0, decay=1.4, fs=fs) * 0.085
        b.place3d(chime, t_b, (-1.0 + 1.0 * k, 1.0, 2.0), spread=10.0, phase_cue=True)
        _add_rev(chime, t_b, 0.35)

    # Canopy whip passes (left then right front-to-rear Doppler shear)
    whip_l, whip_r = ev["canopy_whip"]
    for t_w, sgn, sd in ((whip_l, -1.0, 203), (whip_r, 1.0, 204)):
        whip = _sweep_whoosh(1.1, 350.0, 5600.0, fs, seed=sd) * 0.26
        b.place3d(
            whip, t_w - 0.35,
            lambda t, t0=t_w, s=sgn: (s * 1.4, 3.2 - 12.0 * (t - t0), 0.35),
            spread=8.0, phase_cue=True, doppler=True,
        )

    # Vermilion arch supersonic fly-under (FL/FR -> TFL/TFR -> SL/SR + 46 Hz thump)
    arch_whoosh = _sweep_whoosh(1.5, 160.0, 4200.0, fs, seed=205) * 0.30
    b.place3d(
        arch_whoosh, ev["arch_pass"] - 0.45,
        lambda t: (0.0, 4.0 - 11.0 * (t - (ev["arch_pass"] - 0.45)), 1.7),
        spread=24.0, phase_cue=True, doppler=True,
    )
    arch_thump = dsp.thump(98.0, 46.0, 1.8, sweep=16.0, decay=3.2, fs=fs)
    b.lfe_sculpt(arch_thump, ev["arch_pass"], gain=0.82)
    _add_rev(arch_thump * 0.25, ev["arch_pass"], 0.4)

    # Waterfall plunge swell in canyon leading into join_vapour (12.6 - 14.5 s)
    t_plunge = ev["canopy_whip"][1] - 0.3
    d_plunge = ev["join_vapour"] - t_plunge - 0.25
    plunge_roar = _sweep_whoosh(d_plunge, 180.0, 4600.0, fs, seed=211) * 0.21
    b.place3d(plunge_roar, t_plunge, lambda t: (0.0, 1.8 - 1.2 * (t - t_plunge), 0.4 + 0.8 * (t - t_plunge)),
              spread=28.0, phase_cue=True, doppler=True)
    b.lfe_sculpt(dsp.thump(72.0, 44.0, 1.4, sweep=10.0, decay=2.2, fs=fs), t_plunge + 0.3, gain=0.52)

    # Arch light shimmer & desert wildflower bloom accents in mesa
    t_arch_shimmer = ev["arch_pass"] + 0.4
    arch_shimmer = dsp.bell(987.77, 1.6, decay=1.9, fs=fs) * 0.065
    b.place3d(arch_shimmer, t_arch_shimmer, (0.8, 1.8, 1.2), spread=14.0, phase_cue=True)
    t_bloom = ev["bloom_bank"] - 0.2
    bloom_accent = dsp.bell(1174.66, 1.8, decay=1.6, fs=fs) * 0.06 + dsp.bell(1479.98, 1.8, decay=1.8, fs=fs) * 0.045
    b.place3d(bloom_accent, t_bloom, lambda t: (1.5 - 2.4 * min(1.0, max(0.0, t - t_bloom)), 1.6, 0.9),
              spread=12.0, phase_cue=True)

    # Amber dust swirl: full 360-degree vortex around the seat
    dust_vortex = _sweep_whoosh(2.2, 260.0, 4400.0, fs, seed=206) * 0.24
    b.place3d(
        dust_vortex, ev["dust_swirl"] - 0.4,
        lambda t: (
            2.1 * math.sin(2.0 * math.pi * 1.25 * (t - (ev["dust_swirl"] - 0.4))),
            2.1 * math.cos(2.0 * math.pi * 1.25 * (t - (ev["dust_swirl"] - 0.4))),
            0.3 + 0.5 * math.sin(math.pi * (t - (ev["dust_swirl"] - 0.4))),
        ),
        spread=15.0, phase_cue=True, doppler=True,
    )

    # Desert dune swell + rising 360-to-ceiling sand spiral
    dune_sub = dsp.thump(64.0, 40.0, 2.2, sweep=5.0, decay=1.4, fs=fs)
    b.lfe_sculpt(dune_sub, ev["dune_skim"], gain=0.62)
    s0, s1 = ev["sand_spiral"]
    d_sp = s1 - s0
    sand = dsp.filt(dsp.pink(d_sp, fs, seed=207), "bandpass", [1100.0, 6800.0], fs, 2) * dsp.env(int(d_sp * fs), 0.3, 0.3, fs) * 0.20
    b.place3d(
        sand, s0,
        lambda t: (
            2.0 * math.sin(2.0 * math.pi * 2.5 * (t - s0) / max(d_sp, 0.1)),
            2.0 * math.cos(2.0 * math.pi * 2.5 * (t - s0) / max(d_sp, 0.1)),
            0.1 + 1.8 * ((t - s0) / max(d_sp, 0.1)),
        ),
        spread=8.0, phase_cue=True, doppler=True,
    )

    # Ridge launch 44 Hz hit + crest flare shimmer
    launch_hit = dsp.thump(88.0, 44.0, 1.8, sweep=15.0, decay=2.9, fs=fs)
    b.lfe_sculpt(launch_hit, ev["ridge_launch"], gain=0.80)
    b.place3d(launch_hit * 0.26, ev["ridge_launch"], (0.0, 2.0, 0.5), spread=28.0, phase_cue=False)
    flare = dsp.bell(1567.98, 1.5, decay=1.8, fs=fs) * 0.07 + _sweep_whoosh(1.5, 900.0, 6200.0, fs, seed=212) * 0.14
    b.place3d(flare, ev["ridge_launch"] + 0.2, (0.0, 1.8, 1.8), spread=18.0, phase_cue=True)

    # Three pinpoint 3D crystalline ice cracks (SL, TFR, FR)
    crack_locs = [(-1.8, -1.2, 0.5), (1.0, 1.2, 2.0), (1.2, 2.2, 0.25)]
    for idx_c, (tc, loc) in enumerate(zip(ev["ice_cracks"], crack_locs)):
        snap = dsp.bell(1760.0 + 330.0 * idx_c, 0.9, decay=3.8, fs=fs) * 0.16
        click = dsp.filt(dsp.noise(0.22, fs, seed=310 + idx_c), "highpass", 2200.0, fs, 3) * dsp.env(int(0.22 * fs), 0.001, 0.18, fs) * 0.22
        snap[:len(click)] += click
        b.place3d(snap, tc, loc, spread=0.0, phase_cue=True)
        _add_rev(snap, tc, 0.45)

    # Golden cloud-portal swell + halo sweep overhead (FL/FR -> TFL/TFR)
    portal = _sweep_whoosh(2.0, 240.0, 4600.0, fs, seed=213) * 0.19
    b.place3d(portal, ev["cloud_break"] - 0.3, (0.0, 1.6, 1.7), spread=30.0, phase_cue=True)
    halo = _sweep_whoosh(2.2, 300.0, 5000.0, fs, seed=208) * 0.18
    b.place3d(
        halo, ev["halo_sweep"] - 0.5,
        lambda t: (0.0, 2.2 - 0.9 * (t - (ev["halo_sweep"] - 0.5)), 0.3 + 1.8 * min(1.0, max(0.0, (t - (ev["halo_sweep"] - 0.5)) / 2.0))),
        spread=24.0, phase_cue=True,
    )

    # ------------------------------------------------------------------ 3. Implosion, Exact Digital Silence, & Detonation
    t_imp0, t_imp1 = ev["implode"]
    d_imp = t_imp1 - t_imp0
    t_i = dsp.tt(d_imp, fs)
    f_imp = 260.0 * (0.45 ** (t_i / max(d_imp, 0.1)))
    pull = (np.sin(2.0 * np.pi * np.cumsum(f_imp) / fs) * 0.22
            + dsp.filt(dsp.pink(d_imp, fs, seed=209), "bandpass", [220.0, 3200.0], fs, 2) * 0.18)
    pull *= dsp.env(len(t_i), 0.2, 0.08, fs)
    b.place3d(
        pull, t_imp0,
        lambda t: (
            2.4 * (1.0 - (t - t_imp0) / max(d_imp, 0.1)) * math.sin(4.0 * math.pi * (t - t_imp0)),
            0.5 + 2.0 * ((t - t_imp0) / max(d_imp, 0.1)),
            1.4 * (1.0 - (t - t_imp0) / max(d_imp, 0.1)),
        ),
        spread=12.0, phase_cue=True, doppler=True,
    )

    # Detonation at 47.0 s: 40 Hz chest slam + 360 shockwave + radiant horizon chord
    t_det = ev["detonate"]
    det_lfe = dsp.thump(95.0, 39.0, 3.2, sweep=12.0, decay=1.8, fs=fs)
    b.lfe_sculpt(det_lfe, t_det, gain=1.0)
    b.place3d(det_lfe * 0.42, t_det, (0.0, 2.2, 0.2), spread=32.0, phase_cue=False)
    wave_burst = _sweep_whoosh(1.8, 180.0, 6500.0, fs, seed=210) * 0.34
    b.place3d(
        wave_burst, t_det,
        lambda t: (
            0.0,
            2.4 - 4.8 * min(1.0, max(0.0, (t - t_det) / 1.4)),
            0.3 + 1.2 * math.sin(math.pi * min(1.0, max(0.0, (t - t_det) / 1.4))),
        ),
        spread=30.0, phase_cue=True, doppler=True,
    )
    _add_rev(det_lfe * 0.35, t_det + 0.02, 0.45)

    # Radiant Wavefront finale chord across all main speakers
    d_fin = d_total - t_det
    dsp.pad(b, t_det + 0.05, d_fin - 0.05, [110.0, 164.81, 220.0, 277.18, 329.63, 440.0, 659.25],
            gain=0.068, a=0.7, r=2.0, lp=3600, bright=0.28)
    halo_bell = dsp.bell(880.0, 4.5, decay=0.95, fs=fs) * 0.11
    b.place3d(
        halo_bell, ev["tag_in"],
        lambda t: (1.5 * math.sin(1.4 * (t - ev["tag_in"])), 1.4 * math.cos(1.4 * (t - ev["tag_in"])), 1.6),
        spread=12.0, phase_cue=True,
    )
    _add_rev(halo_bell, ev["tag_in"], 0.35)
    _add_spatial_signature(b, ev, fs, _add_rev)

    # Apply shared room reverb
    b.room(reverb_send, seconds=2.6, gain=0.28, predelay=0.02)

    # Enforce exact digital zero (-inf dBFS) across silence (45.80 - 47.00 s) AFTER reverb
    t_sil0, t_sil1 = ev["silence"]
    i_sil0 = int(round(t_sil0 * fs))
    i_sil1 = int(round(t_sil1 * fs))
    n_tap = min(int(0.035 * fs), i_sil0)
    if n_tap > 0:
        b.x[i_sil0 - n_tap:i_sil0] *= np.linspace(1.0, 0.0, n_tap)[:, None]
    b.x[i_sil0:i_sil1] = 0.0

    # Match picture fade-in / fade-out
    t_all = dsp.tt(d_total, fs)
    step = 480
    g_curve = np.array([tl.fade_gain(tk) for tk in t_all[::step]])
    b.x *= np.repeat(np.sqrt(g_curve), step)[:n_total, None]
    # Re-assert exact digital silence in case fade touched anything (it doesn't, since fades are 0..0.75 and 58..60)
    b.x[i_sil0:i_sil1] = 0.0
    return b
