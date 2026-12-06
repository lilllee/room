#!/usr/bin/env python3
"""Synthesizes the game's placeholder audio: 13 effects, the music-box tune and the room ambience.

Standard library only. 44.1 kHz, 16-bit, mono. Every file peaks at or below -3 dBFS.
Usage: python3 tools/gen_audio.py Assets/Game/Audio
"""
import math
import os
import random
import sys
import wave

RATE = 44100
PEAK_CEILING_DB = -3.0

# The music box: one bar = 4 beats at 160 BPM = 1.5 s, two bars per safe symbol (MusicBoxDisplay.interval = 3 s).
BEAT = 60.0 / 160.0


# ---------- building blocks ----------

def silence(seconds):
    return [0.0] * int(seconds * RATE)


def mix(base, layer, at=0.0, gain=1.0):
    """Adds `layer` into `base` starting at `at` seconds, growing `base` if needed."""
    start = int(at * RATE)
    end = start + len(layer)
    if end > len(base):
        base.extend([0.0] * (end - len(base)))
    for i, v in enumerate(layer):
        base[start + i] += v * gain
    return base


def noise(seconds, rng):
    return [rng.uniform(-1.0, 1.0) for _ in range(int(seconds * RATE))]


def lowpass(samples, cutoff):
    """One-pole low-pass."""
    a = 1.0 - math.exp(-2.0 * math.pi * cutoff / RATE)
    out, y = [], 0.0
    for x in samples:
        y += a * (x - y)
        out.append(y)
    return out


def highpass(samples, cutoff):
    low = lowpass(samples, cutoff)
    return [x - l for x, l in zip(samples, low)]


def bandpass(samples, low, high):
    """Two poles on each side (12 dB/octave), steep enough that noise reads as wood or paper, not hiss."""
    return lowpass(lowpass(highpass(highpass(samples, low), low), high), high)


def decay(samples, seconds_to_silence, attack=0.002):
    """Fast linear attack then exponential decay reaching -60 dB at `seconds_to_silence`."""
    k = math.log(1000.0) / seconds_to_silence
    att = max(1, int(attack * RATE))
    return [v * min(1.0, i / att) * math.exp(-k * i / RATE) for i, v in enumerate(samples)]


def tone(freq, seconds, partials=((1.0, 1.0),), phase_rng=None):
    """Sum of sine partials: each (ratio, amplitude)."""
    n = int(seconds * RATE)
    phases = [phase_rng.uniform(0, 2 * math.pi) if phase_rng else 0.0 for _ in partials]
    return [
        sum(a * math.sin(2 * math.pi * freq * r * i / RATE + p) for (r, a), p in zip(partials, phases))
        for i in range(n)
    ]


def fade_edges(samples, fade_in=0.001, fade_out=0.004):
    n = len(samples)
    fi, fo = max(1, int(fade_in * RATE)), max(1, int(fade_out * RATE))
    for i in range(min(fi, n)):
        samples[i] *= i / fi
    for i in range(min(fo, n)):
        samples[n - 1 - i] *= i / fo
    return samples


def normalize(samples, peak_db):
    peak = max(abs(v) for v in samples) or 1.0
    target = 10 ** (min(peak_db, PEAK_CEILING_DB) / 20.0)
    return [v * target / peak for v in samples]


def midi(note):
    return 440.0 * 2 ** ((note - 69) / 12.0)


# ---------- effects ----------

def click(rng, seconds=0.012, body=2600.0, peak=-12.0):
    """A dry mechanical click: a noise burst with a short resonant ping."""
    burst = decay(bandpass(noise(seconds, rng), 1500, 9000), seconds, attack=0.0005)
    ping = decay(tone(body, seconds * 2), seconds * 2, attack=0.0005)
    return normalize(fade_edges(mix(burst, ping, gain=0.35)), peak)


def ui_hover(rng):
    return normalize(fade_edges(decay(bandpass(noise(0.03, rng), 2500, 7000), 0.025, 0.001)), -24.0)


def ui_click(rng):
    return click(rng, 0.018, 2200.0, -14.0)


def examine(rng):
    """A soft knock on wood."""
    knock = decay(tone(196.0, 0.16, ((1, 1), (2.4, 0.35), (3.9, 0.12))), 0.14, 0.001)
    tap = decay(lowpass(noise(0.03, rng), 2500), 0.025, 0.0005)
    return normalize(fade_edges(mix(knock, tap, gain=0.6)), -14.0)


def pickup(rng):
    """Cloth-and-paper rustle, then a small bright ping."""
    rustle = decay(bandpass(noise(0.22, rng), 1200, 6000), 0.2, 0.04)
    ping = decay(tone(1318.5, 0.5, ((1, 1), (2.0, 0.25))), 0.45, 0.002)
    return normalize(fade_edges(mix(rustle, ping, at=0.08, gain=0.5)), -10.0)


def metal(freq, seconds, rng):
    """Three inharmonic partials: struck metal."""
    return decay(tone(freq, seconds, ((1.0, 1.0), (2.76, 0.55), (5.40, 0.3)), rng), seconds, 0.001)


def unlock(rng):
    out = click(rng, 0.02, 1800.0, -6.0)
    mix(out, metal(1180.0, 0.6, rng), at=0.06, gain=0.45)
    mix(out, click(rng, 0.015, 2400.0, -9.0), at=0.18)
    return normalize(fade_edges(out), -6.0)


def wrong(rng):
    """A dull, muted thud: something that does not give."""
    thud = decay(tone(98.0, 0.3, ((1, 1), (1.5, 0.3))), 0.25, 0.002)
    rattle = decay(lowpass(noise(0.12, rng), 900), 0.1, 0.001)
    return normalize(fade_edges(mix(thud, rattle, gain=0.4)), -9.0)


def music_box_note(freq, seconds=1.4):
    """Sine plus its octave: a fast attack and a 1.2 s ring, like a plucked comb tooth."""
    return decay(tone(freq, seconds, ((1.0, 1.0), (2.0, 0.32), (3.0, 0.06))), 1.2, 0.003)


def solve(rng):
    out = []
    for i, note in enumerate((72, 76, 79, 84)):        # C E G C, a major arpeggio
        mix(out, music_box_note(midi(note)), at=i * 0.11, gain=0.9 - i * 0.08)
    return normalize(fade_edges(out), -6.0)


def drawer_open(rng):
    """Wood sliding on wood, ending on a soft stop."""
    slide = bandpass(noise(0.55, rng), 120, 1400)
    n = len(slide)
    slide = [v * math.sin(math.pi * i / n) ** 0.7 * (0.75 + 0.25 * math.sin(i / RATE * 2 * math.pi * 23)) for i, v in enumerate(slide)]
    stop = decay(tone(140.0, 0.2, ((1, 1), (2.3, 0.3))), 0.16, 0.001)
    out = mix(slide, stop, at=0.5, gain=0.8)
    return normalize(fade_edges(out, 0.01, 0.02), -8.0)


def book_push(rng):
    paper = decay(bandpass(noise(0.12, rng), 800, 5000), 0.1, 0.01)
    thump = decay(tone(150.0, 0.18, ((1, 1), (2.1, 0.25))), 0.14, 0.002)
    return normalize(fade_edges(mix(paper, thump, at=0.05, gain=1.2)), -9.0)


def clock_tick(rng):
    return click(rng, 0.014, 3200.0, -12.0)


def dial_turn(rng):
    """A short ratchet: three detents."""
    out = []
    for i in range(3):
        mix(out, click(rng, 0.01, 2000.0 + 150 * i, -12.0 - 2 * i), at=i * 0.035)
    return normalize(fade_edges(out), -10.0)


def creak(seconds, f0, f1, rng):
    """A hinge: a buzzy tone that wavers as it sweeps."""
    n = int(seconds * RATE)
    out, phase = [], 0.0
    for i in range(n):
        t = i / n
        f = f0 + (f1 - f0) * t + 18 * math.sin(2 * math.pi * 7.0 * i / RATE)
        phase += 2 * math.pi * f / RATE
        saw = sum(math.sin(k * phase) / k for k in range(1, 7))
        out.append(saw * math.sin(math.pi * t) ** 0.6 * (0.6 + 0.4 * rng.random()))
    return lowpass(out, 1800)


def safe_open(rng):
    out = mix(silence(0.0), metal(240.0, 0.9, rng), gain=1.0)
    mix(out, click(rng, 0.03, 1200.0, -6.0), gain=0.9)
    mix(out, creak(0.8, 180.0, 260.0, rng), at=0.25, gain=0.25)
    return normalize(fade_edges(out, 0.001, 0.05), -5.0)


def door_open(rng):
    out = click(rng, 0.03, 1500.0, -6.0)                 # the latch
    mix(out, creak(1.3, 310.0, 470.0, rng), at=0.12, gain=0.55)
    mix(out, lowpass(decay(noise(1.2, rng), 1.2, 0.3), 400), at=0.2, gain=0.25)   # air moving
    return normalize(fade_edges(out, 0.001, 0.1), -10.0)


# ---------- music ----------

# Eight bars of 4/4 in C major; each entry is (midi note, beats). Two bars per safe symbol.
MELODY = [
    [(76, 1), (79, 1), (84, 2)],
    [(83, 1), (81, 1), (79, 2)],
    [(81, 1), (77, 1), (74, 1), (77, 1)],
    [(76, 2), (74, 2)],
    [(76, 1), (79, 1), (84, 2)],
    [(86, 1), (84, 1), (83, 1), (81, 1)],
    [(79, 1), (76, 1), (77, 1), (74, 1)],
    [(72, 4)],
]
BASS = [(48, 52), (43, 47), (41, 45), (43, 47), (48, 52), (41, 45), (43, 43), (48, None)]


def music_box(rng):
    out = []
    t = 0.0
    for bar, (notes, (b1, b3)) in enumerate(zip(MELODY, BASS)):
        start = bar * 4 * BEAT
        t = start
        for note, beats in notes:
            # A music box is never quite in time: a few milliseconds of drift per tooth.
            mix(out, music_box_note(midi(note)), at=t + rng.uniform(0, 0.008), gain=0.8)
            t += beats * BEAT
        mix(out, music_box_note(midi(b1), 1.6), at=start, gain=0.38)
        if b3 is not None:
            mix(out, music_box_note(midi(b3), 1.6), at=start + 2 * BEAT, gain=0.3)
    total = 8 * 4 * BEAT + 1.4
    out.extend([0.0] * max(0, int(total * RATE) - len(out)))
    return normalize(fade_edges(out, 0.001, 0.3), -4.0)


def ambience(rng, seconds=60):
    """Room tone plus the wall clock at 1 Hz. Loops without a seam: the tone is cross-faded into itself."""
    overlap = 2.0
    tone_len = seconds + overlap
    brown, acc = [], 0.0
    for _ in range(int(tone_len * RATE)):
        acc = 0.997 * acc + rng.uniform(-1, 1) * 0.03
        brown.append(acc)
    room = lowpass(brown, 220)
    n, o = int(seconds * RATE), int(overlap * RATE)
    # Fold the overlap tail onto the head with an equal-power fade, so sample n-1 flows into sample 0.
    loop = room[:n]
    for i in range(o):
        w = i / o
        loop[i] = room[n + i] * math.cos(w * math.pi / 2) + room[i] * math.sin(w * math.pi / 2)
    room_peak = max(abs(v) for v in loop) or 1.0
    loop = [v / room_peak * 0.22 for v in loop]

    tick = click(rng, 0.012, 3000.0, -3.0)
    tock = click(rng, 0.012, 2500.0, -3.0)
    for s in range(seconds):
        body = tick if s % 2 == 0 else tock
        # Ticks start just after each second so none straddles the loop point.
        mix(loop, body, at=s + 0.05, gain=0.18)
    return normalize(loop[:n], -14.0)


# ---------- output ----------

SFX = {
    "ui_hover": ui_hover, "ui_click": ui_click, "examine": examine, "pickup": pickup,
    "unlock": unlock, "wrong": wrong, "solve": solve, "drawer_open": drawer_open,
    "book_push": book_push, "clock_tick": clock_tick, "dial_turn": dial_turn,
    "safe_open": safe_open, "door_open": door_open,
}


def write(path, samples):
    with wave.open(path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(b"".join(
            int(max(-1.0, min(1.0, v)) * 32767).to_bytes(2, "little", signed=True) for v in samples))


def main(out_dir):
    os.makedirs(out_dir, exist_ok=True)
    files = dict(SFX)
    files["music_box"] = music_box
    files["ambience"] = ambience
    for i, (name, make) in enumerate(files.items()):
        samples = make(random.Random(1000 + i))
        write(os.path.join(out_dir, name + ".wav"), samples)
        peak = 20 * math.log10(max(abs(v) for v in samples))
        print(f"{name:12s} {len(samples) / RATE:6.2f}s  peak {peak:5.1f} dBFS")
    print(f"{len(files)} files -> {out_dir}")


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "Assets/Game/Audio")
