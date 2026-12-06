#!/usr/bin/env python3
"""Foley-style sound effects for the workshop, synthesized from simple physical models and mastered for the game.

Impacts ring a bank of resonant modes (wood, brass, iron) excited by a short noise burst; sliding wood is
filtered noise with stick-slip grit; hinges creak as irregular stick-slip pulses through plank resonances;
paper is sparse crackle over a soft swish; the music box is plucked comb teeth inside a small wooden case.
Every sound then gets a high-pass, a small-room reverb where it lives in the room, and a target loudness
(EBU R128, pyloudnorm) under a -3 dBTP ceiling, so the set sits together at the game's default volumes.

Usage:  tools/.venv/bin/python tools/sfx/foley.py [out_dir]          (default: tools/sfx/out)
Writes one <name>.wav per game sound (44.1 kHz, 16-bit, mono, same names as Assets/Game/Audio), plus
reel_new.wav, reel_old.wav and reel.txt for listening side by side. Nothing in Assets/ is touched.
"""
import os
import sys
import zlib

import numpy as np
import pyloudnorm as pyln
from pedalboard import HighpassFilter, Pedalboard, Reverb
from pedalboard.io import AudioFile
from scipy import signal

TOOLS = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, TOOLS)
from gen_audio import BASS, BEAT, MELODY, midi  # noqa: E402  the tune is shared with the old generator

RATE = 44100
ROOT = os.path.dirname(TOOLS)
GAME_AUDIO = os.path.join(ROOT, "Assets", "Game", "Audio")
CEILING_DBTP = -3.0


def n_of(seconds):
    return max(1, int(round(seconds * RATE)))


class Mix:
    """A mono buffer that grows as layers are added at given times."""

    def __init__(self, length=0.0):
        self.buf = np.zeros(n_of(length) if length else 0)

    def add(self, x, at=0.0, gain=1.0):
        start = int(round(at * RATE))
        end = start + len(x)
        if end > len(self.buf):
            self.buf = np.concatenate([self.buf, np.zeros(end - len(self.buf))])
        self.buf[start:end] += x * gain
        return self


def peak_normal(x):
    return x / (np.abs(x).max() + 1e-12)


# ---------- noise and control signals ----------

def white(rng, seconds):
    return rng.uniform(-1.0, 1.0, n_of(seconds))


def pink(rng, seconds):
    """Paul Kellet's pinking filter on white noise: -3 dB/octave, the colour of most real friction."""
    b = [0.049922035, -0.095993537, 0.050612699, -0.004408786]
    a = [1.0, -2.494956002, 2.017265875, -0.522189400]
    return peak_normal(signal.lfilter(b, a, rng.standard_normal(n_of(seconds) + 2000))[2000:])


def brown(rng, seconds):
    x = signal.lfilter([1.0], [1.0, -0.997], rng.standard_normal(n_of(seconds) + 20000))[20000:]
    return peak_normal(x - x.mean())


def wander(rng, seconds, rate_hz):
    """Smooth random motion in [-1, 1] that changes direction about `rate_hz` times a second."""
    n = n_of(seconds)
    points = rng.uniform(-1.0, 1.0, int(seconds * rate_hz) + 4)
    x = np.interp(np.linspace(0, len(points) - 3, n), np.arange(len(points)), points)
    return signal.lfilter([0.02], [1.0, -0.98], x) / 0.6


def shape(n, points):
    """Piecewise-linear envelope over `n` samples; points are (fraction of length, level)."""
    xs, ys = zip(*points)
    return np.interp(np.linspace(0.0, 1.0, n), xs, ys)


def butter(x, kind, freq, order=2):
    nyq = RATE / 2
    if kind == "band":
        lo, hi = freq
        sos = signal.butter(order, [max(lo, 20) / nyq, min(hi, nyq * 0.95) / nyq], "bandpass", output="sos")
    else:
        sos = signal.butter(order, min(freq, nyq * 0.95) / nyq, kind, output="sos")
    return signal.sosfilt(sos, x)


# ---------- resonant bodies ----------

def resonate(excitation, freqs, amps, t60s):
    """A bank of two-pole resonators, each ringing down 60 dB in its t60 (seconds)."""
    out = np.zeros(len(excitation))
    for f, a, t60 in zip(freqs, amps, t60s):
        if f >= RATE * 0.45:
            continue
        r = 10.0 ** (-3.0 / (t60 * RATE))
        w = 2.0 * np.pi * f / RATE
        out += a * signal.lfilter([np.sin(w)], [1.0, -2.0 * r * np.cos(w), r * r], excitation)
    return out


# (mode frequencies Hz, relative amplitudes, 60 dB ring times s): measured-feeling, not measured.
MATERIALS = {
    "woodS": ([880, 1530, 2470, 3720, 5100], [1, .6, .4, .25, .15], [.07, .05, .035, .025, .016]),
    "woodM": ([190, 410, 690, 1080, 1610, 2350], [1, .7, .5, .35, .2, .12], [.16, .11, .08, .06, .04, .03]),
    "woodL": ([92, 210, 340, 520, 780, 1150], [1, .8, .55, .4, .25, .15], [.3, .22, .15, .1, .07, .05]),
    "brassS": ([2210, 3970, 6130, 8420, 10900], [1, .7, .5, .35, .2], [.12, .09, .06, .045, .03]),
    "brassM": ([640, 1480, 2390, 3610, 5070, 6900], [1, .75, .55, .4, .25, .15], [.45, .32, .22, .15, .1, .07]),
    "iron": ([118, 297, 533, 861, 1270, 1790, 2460], [1, .8, .6, .45, .3, .2, .12], [1.0, .8, .55, .4, .28, .18, .12]),
    "case": ([310, 520, 780, 1150, 1650], [1, .7, .5, .35, .2], [.09, .07, .05, .04, .03]),
}


def impact(rng, material, pitch=1.0, damp=1.0, bright=6000.0, burst=0.002):
    """Something struck: a decaying noise burst rings the material's modes. Peak-normalized."""
    freqs, amps, t60s = MATERIALS[material]
    freqs = np.array(freqs) * pitch * rng.uniform(0.985, 1.015, len(freqs))
    t60s = np.array(t60s) * damp
    x = np.zeros(n_of(t60s.max() * 1.1 + burst + 0.01))
    hit = white(rng, burst) * np.exp(-np.linspace(0.0, 6.0, n_of(burst)))
    x[:len(hit)] = hit
    x = butter(x, "low", bright)
    return peak_normal(resonate(x, freqs, amps, t60s) + 0.3 * x)


# ---------- friction ----------

def slide(rng, seconds, lo, hi, grit=40.0, unevenness=0.35):
    """Wood (or metal) dragged along a surface: banded friction noise plus the grit it catches on."""
    n = n_of(seconds)
    body = peak_normal(butter(pink(rng, seconds), "band", (lo, hi)))
    body *= 1.0 + unevenness * wander(rng, seconds, 18.0)
    grains = Mix(seconds)
    t = rng.exponential(1.0 / grit)
    while t < seconds:
        grains.add(impact(rng, "woodS", pitch=rng.uniform(0.7, 1.6), damp=0.3, burst=0.0005), t, rng.uniform(0.2, 0.6))
        t += rng.exponential(1.0 / grit)
    g = grains.buf[:n]
    env = shape(n, [(0, 0), (0.12, 1), (0.75, 0.85), (1, 0)])
    return peak_normal((0.7 * body + 0.5 * g) * env)


def creak(rng, seconds, rate0, rate1, formants, jitter=0.3, t60=0.04):
    """A hinge or floorboard: stick-slip pulses at a wandering rate, ringing the wood's formants."""
    n = n_of(seconds)
    t = np.arange(n) / RATE
    rate = np.interp(t, [0, seconds], [rate0, rate1]) * (1.0 + jitter * wander(rng, seconds, 6.0))
    phase = np.cumsum(rate / RATE)
    pulses = np.zeros(n)
    idx = np.nonzero(np.diff(np.floor(phase)) > 0)[0]
    pulses[idx] = rng.uniform(0.5, 1.0, len(idx))
    pulses = signal.lfilter([1.0], [1.0, -0.6], pulses)
    amps = [1.0, 0.6, 0.35, 0.2, 0.12][:len(formants)]
    body = resonate(pulses, formants, amps, [t60] * len(formants))
    gate = np.clip(0.7 + 0.4 * wander(rng, seconds, 3.0), 0.3, 1.0)
    env = shape(n, [(0, 0), (0.08, 1), (0.85, 0.9), (1, 0)])
    return peak_normal(body * gate * env)


def rustle(rng, seconds, lo, hi, density):
    """Paper or cloth: sparse crackle over a soft swish."""
    n = n_of(seconds)
    env = shape(n, [(0, 0), (0.2, 1), (0.6, 0.6), (1, 0)])
    clicks = np.zeros(n)
    hits = rng.random(n) < density / RATE * env
    clicks[hits] = rng.uniform(-1.0, 1.0, hits.sum())
    crackle = butter(signal.lfilter([1.0], [1.0, -0.3], clicks), "band", (lo, hi))
    swish = butter(pink(rng, seconds), "band", (lo * 0.7, hi * 0.6)) * env
    return peak_normal(peak_normal(crackle) + 0.35 * peak_normal(swish))


def air(rng, seconds, lo, hi):
    """Air moving: banded pink noise that swells and drifts."""
    n = n_of(seconds)
    x = butter(pink(rng, seconds), "band", (lo, hi))
    x *= 1.0 + 0.3 * wander(rng, seconds, 1.5)
    return peak_normal(x * shape(n, [(0, 0), (0.4, 1), (0.7, 0.7), (1, 0)]))


def chirp(rng, f0, f1, seconds):
    """A small bird far off: a fast sweep with a flutter."""
    n = n_of(seconds)
    t = np.arange(n) / RATE
    f = np.geomspace(f0, f1, n) * (1.0 + 0.03 * np.sin(2 * np.pi * rng.uniform(30, 42) * t))
    env = np.minimum(t / 0.005, 1.0) * np.exp(-t / (seconds * 0.45))
    return np.sin(2 * np.pi * np.cumsum(f) / RATE) * env


# ---------- the music box ----------

def tine(rng, freq):
    """A plucked comb tooth: a clamped bar's fundamental (with its slightly detuned twin), the bar's
    inharmonic second mode at 6.27x that dies fast, and the pin's tiny click."""
    ring = float(np.clip(2.4 * (440.0 / freq) ** 0.45, 0.9, 3.6))
    n = n_of(ring + 0.05)
    t = np.arange(n) / RATE
    e1 = np.exp(-6.91 * t / ring) * (1.0 - np.exp(-t / 0.0008))
    e2 = np.exp(-6.91 * t / (ring * 0.12))
    phi = rng.uniform(0, 2 * np.pi)
    x = (np.sin(2 * np.pi * freq * t) * e1
         + 0.35 * np.sin(2 * np.pi * freq * 1.0013 * t + phi) * e1
         + 0.12 * np.sin(2 * np.pi * freq * 6.27 * t) * e2
         + 0.04 * np.sin(2 * np.pi * freq * 2.0 * t) * e1)
    pluck = butter(white(rng, 0.004) * np.exp(-np.linspace(0, 5, n_of(0.004))), "band", (2500, 7000))
    x[:len(pluck)] += 0.25 * peak_normal(pluck)
    return peak_normal(x)


def music_box(rng):
    """The P5 clue tune: eight bars at 160 BPM, two bars per lit symbol (MusicBoxDisplay: 3 s each).
    The first note sounds at 0 s, with the first lamp."""
    tune = Mix(8 * 4 * BEAT + 2.0)
    for bar, (notes, (b1, b3)) in enumerate(zip(MELODY, BASS)):
        start = bar * 4 * BEAT
        t = start
        for note, beats in notes:
            # A music box is never quite in time: a few milliseconds of drift per tooth.
            tune.add(tine(rng, midi(note)), t + (rng.uniform(0, 0.008) if t > 0 else 0.0), 0.8)
            t += beats * BEAT
        tune.add(tine(rng, midi(b1)), start, 0.38)
        if b3 is not None:
            tune.add(tine(rng, midi(b3)), start + 2 * BEAT, 0.3)
    dry = tune.buf
    case = MATERIALS["case"]
    return dry + 0.25 * peak_normal(resonate(dry, *case)) * np.abs(dry).max()


# ---------- the sounds ----------

def ui_hover(rng):
    return impact(rng, "woodS", pitch=1.7, damp=0.5, bright=3500, burst=0.0008)


def ui_click(rng):
    return (Mix().add(impact(rng, "brassS", pitch=0.8, damp=0.5, bright=8000, burst=0.0006), 0, 0.6)
            .add(impact(rng, "woodS", pitch=1.1, damp=0.7, burst=0.001), 0.003, 1.0).buf)


def examine(rng):
    return (Mix().add(rustle(rng, 0.18, 900, 4500, 90), 0, 1.0)
            .add(impact(rng, "woodS", pitch=0.9, damp=0.5, bright=2500), 0.015, 0.25).buf)


def pickup(rng):
    return (Mix().add(rustle(rng, 0.2, 1500, 6500, 220), 0, 0.8)
            .add(impact(rng, "woodM", pitch=1.9, damp=0.4, bright=4000), 0.01, 0.5)
            .add(rustle(rng, 0.22, 900, 4000, 140), 0.16, 0.6).buf)


def unlock(rng):
    """Key in, two turns of the wards, the bolt going back."""
    return (Mix().add(slide(rng, 0.2, 2500, 8000, grit=150, unevenness=0.5), 0, 0.35)
            .add(impact(rng, "brassS", pitch=1.0, damp=0.7), 0.22, 0.7)
            .add(impact(rng, "brassS", pitch=0.92, damp=0.6), 0.30, 0.55)
            .add(impact(rng, "brassM", pitch=1.0, damp=0.5, bright=7000), 0.42, 1.0)
            .add(impact(rng, "woodM", pitch=0.95, damp=0.7), 0.422, 0.8).buf)


def wrong(rng):
    """덜컥: a latch catching on its stop, and the small bounce back."""
    return (Mix().add(impact(rng, "brassM", pitch=0.8, damp=0.3, bright=5000), 0, 0.7)
            .add(impact(rng, "woodM", pitch=0.75, damp=0.6, bright=3000), 0.002, 1.0)
            .add(impact(rng, "brassM", pitch=0.84, damp=0.25, bright=4500), 0.07, 0.4)
            .add(impact(rng, "woodM", pitch=0.8, damp=0.5, bright=2500), 0.072, 0.55).buf)


def solve(rng):
    """Something clicks into place, and the room answers with two music-box teeth."""
    return (Mix().add(impact(rng, "brassS", pitch=0.9, damp=0.5), 0, 0.5)
            .add(impact(rng, "woodS", pitch=0.9, damp=0.6), 0.002, 0.4)
            .add(tine(rng, midi(84)), 0.07, 0.8)
            .add(tine(rng, midi(91)), 0.18, 0.55).buf)


def drawer_open(rng):
    return (Mix().add(slide(rng, 0.55, 140, 1600, grit=50), 0, 1.0)
            .add(impact(rng, "woodM", pitch=0.85, damp=0.8, bright=3500), 0.54, 0.9)
            .add(impact(rng, "brassS", pitch=1.3, damp=0.5), 0.565, 0.12)
            .add(impact(rng, "woodS", pitch=1.2, damp=0.5), 0.58, 0.2).buf)


def book_push(rng):
    return (Mix().add(slide(rng, 0.16, 500, 4500, grit=80, unevenness=0.4), 0, 0.5)
            .add(impact(rng, "woodM", pitch=1.2, damp=0.6, bright=3000), 0.14, 1.0)
            .add(impact(rng, "brassS", pitch=0.7, damp=0.5, bright=5000), 0.2, 0.12).buf)


def clock_tick(rng):
    """A clock hand stepping: the escapement's two quick clicks in a wooden case."""
    return (Mix().add(impact(rng, "brassS", pitch=1.2, damp=0.45), 0, 0.8)
            .add(impact(rng, "brassS", pitch=1.33, damp=0.35), 0.007, 0.45)
            .add(impact(rng, "woodS", pitch=0.8, damp=0.7, bright=3000), 0.001, 0.5).buf)


def dial_turn(rng):
    """One detent of a brass dial."""
    return (Mix().add(impact(rng, "brassS", pitch=0.85, damp=0.6, bright=7000), 0, 0.8)
            .add(impact(rng, "woodS", pitch=0.6, damp=0.7, bright=2500), 0.002, 0.5)
            .add(impact(rng, "brassS", pitch=0.95, damp=0.4), 0.045, 0.3).buf)


def safe_open(rng):
    """The bolts let go, then the heavy door swings on a dry hinge."""
    return (Mix().add(impact(rng, "iron", pitch=1.0, damp=0.7, bright=4000, burst=0.003), 0, 0.4)
            .add(impact(rng, "brassM", pitch=0.7, damp=0.5), 0.004, 0.22)
            .add(creak(rng, 1.1, 34, 58, [240, 560, 1250, 2300], jitter=0.3, t60=0.06), 0.25, 0.8)
            .add(air(rng, 1.0, 200, 900), 0.3, 0.3).buf)


def door_open(rng):
    """The way out: latch, a long creak, then morning air and birds outside."""
    m = (Mix().add(impact(rng, "brassM", pitch=0.9, damp=0.6, bright=6000), 0, 0.4)
         .add(impact(rng, "woodL", pitch=1.0, damp=0.7, bright=2500), 0.003, 0.45)
         .add(creak(rng, 1.5, 70, 135, [360, 820, 1800, 3100], jitter=0.25, t60=0.05), 0.15, 0.8)
         .add(air(rng, 2.3, 600, 3000), 0.8, 0.3))
    for at, f0, f1, d in [(1.2, 3400, 4700, 0.08), (1.31, 3600, 5100, 0.07), (1.9, 2900, 4300, 0.1),
                          (2.04, 3100, 4500, 0.09), (2.45, 3800, 5300, 0.07)]:
        m.add(butter(chirp(rng, f0, f1, d), "low", 6000), at, 0.08)
    return m.buf


def ambience(rng, seconds=60, overlap=2.0):
    """Room tone, the wall clock at 1 Hz (tick, tock) and the house settling twice a minute.
    Loops without a seam: the tone is cross-faded into itself and no event straddles the loop point."""
    tone_len = seconds + overlap
    room = butter(brown(rng, tone_len), "low", 180) + 0.004 * butter(pink(rng, tone_len), "high", 3000)
    n, o = n_of(seconds), n_of(overlap)
    loop = room[:n].copy()
    w = np.linspace(0.0, 1.0, o)
    loop[:o] = room[n:n + o] * np.cos(w * np.pi / 2) + room[:o] * np.sin(w * np.pi / 2)
    loop = peak_normal(loop) * 0.5

    events = Mix(seconds)
    tick = clock_tick(rng)
    for s in range(seconds):
        body = clock_tick(rng) if s % 2 else tick
        events.add(body * (1.0 if s % 2 == 0 else 0.85), s + 0.05, 0.25)
    for at in (17.3, 41.8):
        events.add(creak(rng, 0.5, 8, 11, [180, 420, 900], jitter=0.4, t60=0.06), at, 0.06)
    return loop + events.buf[:n]


SOUNDS = {
    "ui_hover": ui_hover, "ui_click": ui_click, "examine": examine, "pickup": pickup,
    "unlock": unlock, "wrong": wrong, "solve": solve, "drawer_open": drawer_open,
    "book_push": book_push, "clock_tick": clock_tick, "dial_turn": dial_turn,
    "safe_open": safe_open, "door_open": door_open, "music_box": music_box, "ambience": ambience,
}

# Loudness targets (LUFS) by role: UI quietest, handling sounds under events, the clue tune and the exit loudest.
# room: (size, wet) of a small wooden room, None for sounds that are not in the room (UI) or are the room.
MASTER = {
    "ui_hover": dict(lufs=-46, hpf=200, room=None),
    "ui_click": dict(lufs=-36, hpf=150, room=None),
    "examine": dict(lufs=-34, hpf=150, room=(0.12, 0.08)),
    "pickup": dict(lufs=-27, hpf=120, room=(0.15, 0.10)),
    "unlock": dict(lufs=-23, hpf=80, room=(0.18, 0.12)),
    "wrong": dict(lufs=-26, hpf=60, room=(0.15, 0.10)),
    "solve": dict(lufs=-22, hpf=150, room=(0.30, 0.16)),
    "drawer_open": dict(lufs=-24, hpf=60, room=(0.18, 0.12)),
    "book_push": dict(lufs=-27, hpf=70, room=(0.18, 0.12)),
    "clock_tick": dict(lufs=-32, hpf=150, room=(0.15, 0.10)),
    "dial_turn": dict(lufs=-30, hpf=120, room=(0.12, 0.08)),
    "safe_open": dict(lufs=-22, hpf=45, room=(0.22, 0.14)),
    "door_open": dict(lufs=-21, hpf=45, room=(0.25, 0.14)),
    "music_box": dict(lufs=-20, hpf=120, room=(0.30, 0.16)),
    "ambience": dict(lufs=-38, hpf=25, room=None),
}

METER = pyln.Meter(RATE, block_size=0.4)


def loudness(x):
    padded = np.concatenate([x, np.zeros(max(0, n_of(0.5) - len(x)))])
    return METER.integrated_loudness(padded)


def true_peak_db(x):
    return 20 * np.log10(np.abs(signal.resample_poly(x, 4, 1)).max() + 1e-12)


def master(name, x):
    cfg = MASTER[name]
    x = np.asarray(x, dtype=np.float64)
    looping = name == "ambience"
    if not looping:
        x = np.concatenate([x, np.zeros(n_of(0.6))])        # room for the reverb tail
    chain = [HighpassFilter(cutoff_frequency_hz=cfg["hpf"])]
    if cfg["room"]:
        size, wet = cfg["room"]
        chain.append(Reverb(room_size=size, damping=0.55, wet_level=wet, dry_level=1.0, width=0.0))
    y = Pedalboard(chain)(x[np.newaxis, :].astype(np.float32), RATE)[0].astype(np.float64)
    if not looping:
        quiet = np.abs(y) < np.abs(y).max() * 10 ** (-60 / 20)
        last = len(y) - np.argmax(~quiet[::-1])
        y = y[:min(len(y), last + n_of(0.01))]
        y[-n_of(0.01):] *= np.linspace(1.0, 0.0, n_of(0.01))
        y[:n_of(0.001)] *= np.linspace(0.0, 1.0, n_of(0.001))
    y *= 10 ** ((cfg["lufs"] - loudness(y)) / 20)
    over = true_peak_db(y) - CEILING_DBTP
    if over > 0:
        y *= 10 ** (-over / 20)
    return y


def read(path):
    with AudioFile(path) as f:
        return f.read(f.frames)[0].astype(np.float64)


def write(path, x):
    with AudioFile(path, "w", RATE, 1, bit_depth=16) as f:
        f.write(np.clip(x, -1.0, 1.0)[np.newaxis, :].astype(np.float32))


LABELS = {
    "ui_hover": "UI 호버", "ui_click": "UI 클릭", "examine": "조사", "pickup": "줍기",
    "unlock": "열쇠로 열기", "wrong": "오답(덜컥)", "solve": "퍼즐 해결", "drawer_open": "서랍 열림",
    "book_push": "책 누르기", "clock_tick": "시곗바늘 한 칸", "dial_turn": "다이얼 한 칸",
    "safe_open": "금고 열림", "door_open": "출입문 열림(엔딩)", "music_box": "오르골 멜로디(12초)",
    "ambience": "방 앰비언스(60초 루프 중 10초)",
}


def reel(files, gap=1.0, ambience_excerpt=10.0):
    out, marks, t = [], [], 0.0
    for name, x in files:
        if name == "ambience":
            x = x[:n_of(ambience_excerpt)].copy()
            fade = n_of(0.8)
            x[:fade] *= np.linspace(0, 1, fade)
            x[-fade:] *= np.linspace(1, 0, fade)
        marks.append((t, name))
        out += [x, np.zeros(n_of(gap))]
        t += len(x) / RATE + gap
    return np.concatenate(out), marks


def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    new, old = [], []
    print(f"{'sound':12s} {'len':>6s} {'LUFS':>6s} {'dBTP':>6s}   old LUFS")
    for name, make in SOUNDS.items():
        rng = np.random.default_rng(zlib.crc32(name.encode()))
        y = master(name, make(rng))
        write(os.path.join(out_dir, name + ".wav"), y)
        new.append((name, y))
        old_path = os.path.join(GAME_AUDIO, name + ".wav")
        old_x = read(old_path) if os.path.exists(old_path) else np.zeros(1)
        old.append((name, old_x))
        print(f"{name:12s} {len(y) / RATE:6.2f} {loudness(y):6.1f} {true_peak_db(y):6.1f}   {loudness(old_x):6.1f}")

    reel_new, marks = reel(new)
    reel_old, marks_old = reel(old)
    write(os.path.join(out_dir, "reel_new.wav"), reel_new)
    write(os.path.join(out_dir, "reel_old.wav"), reel_old)
    with open(os.path.join(out_dir, "reel.txt"), "w", encoding="utf-8") as f:
        f.write("새 효과음 미리듣기 (reel_new.wav)  ·  같은 순서의 기존 소리: reel_old.wav\n\n")
        for i, ((t, name), (t_old, _)) in enumerate(zip(marks, marks_old), 1):
            f.write(f"{i:2d}. {int(t // 60)}:{t % 60:05.2f}  (기존 {int(t_old // 60)}:{t_old % 60:05.2f})  "
                    f"{name:12s} {LABELS[name]}\n")
    print(f"{len(new)} sounds + reels -> {out_dir}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(TOOLS, "sfx", "out"))
