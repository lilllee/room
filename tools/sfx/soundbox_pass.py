#!/usr/bin/env python3
"""Candidate sound effects from soundbox (Mirli) next to the current and the foley versions, to be picked by ear.

For the 13 `Sfx` effects and the room ambience, two local models run by soundbox's audio.cpp CLI (Stable Audio 3.0
SFX and MiDashengLM-Gen) each render three takes of a prompt naming the material, the action and the space. Every take
is screened for silence, clipping, wrong length, a late onset, a noise bed and unwanted tonality; the best surviving
take per model is trimmed, faded and mastered to `foley.MASTER` under -3 dBTP (the ambience is cross-faded into a
seamless loop). One listening reel, every clip in it at its sound's target loudness, then plays every sound as
    A  the sound in the game today (Assets/Game/Audio, untouched)      B  tools/sfx/foley.py
    C  Stable Audio 3.0 SFX                                            D  MiDashengLM-Gen
The music box is not generated: A against B only, both on the 12 s tune.

Usage:  tools/.venv/bin/python tools/sfx/soundbox_pass.py generate|screen|master|reel|all [--sounds a,b] [--force]
soundbox lives outside the repo, at ~/Documents/project/tools/soundbox (or $SOUNDBOX_DIR), with both models pulled.
Writes only under tools/sfx/out/: candidates/<sound>/{raw/*.wav, takes.json, screen.json, history.jsonl, review.png,
<label>.wav, final.png}, reel_candidates.wav, reel_candidates.txt and picks.json. review.png and final.png are
spectrograms of the raw takes and of the finished candidates. Nothing in Assets/ is touched; the user picks first.
"""
import argparse
import json
import os
import subprocess
import sys
import time
import zlib
from dataclasses import dataclass, field
from signal import SIGKILL

import numpy as np
from pedalboard import BrickwallLimiter, Pedalboard
from pedalboard.io import AudioFile
from scipy import signal

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import foley  # noqa: E402

RATE = foley.RATE
SFX_DIR = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(SFX_DIR, "out")
CANDIDATES = os.path.join(OUT, "candidates")
SOUNDBOX_DIR = os.environ.get("SOUNDBOX_DIR", os.path.expanduser("~/Documents/project/tools/soundbox"))


@dataclass(frozen=True)
class Model:
    source: str                # the name picks.json and CREDITS.md use
    model_id: str              # soundbox catalogue id
    licence: str


MODELS = {
    "C": Model("stable-audio-3-sfx", "audiocpp-stable-audio-3-sfx",
               "Stability AI Community License (free under USD 1M annual revenue; commercial use requires "
               "registration)"),
    "D": Model("midashenglm-gen", "audiocpp-midashenglm-gen", "Apache-2.0 (with the model card's use restrictions)"),
}
TAKE_SEEDS = (101, 202, 303)
RENDER_TIMEOUT_S = 900           # one take; the slowest real one (a 62 s bed) took about 25 s


@dataclass(frozen=True)
class Spec:
    """What to ask for and what a usable take looks like.

    prompt   material, action and space, in the words a recording would be captioned with
    gen_s    the length asked of the model: the event plus room for it to decay. Stable Audio 3.0 SFX on
             audio.cpp 0.9.7 renders broadband noise at some lengths (1.5 s and 2.5 s here), so it is asked
             for whole seconds
    length   (shortest, longest) seconds of the trimmed event; for the loop, the shortest loop
    gap_s    a quiet stretch this long ends the event, so a second tick or knock later in the take is cut off
    tonal_s  the longest one pitch may ring before the take counts as musical (None: pitch is part of the sound);
             a small brass part rings for a moment, a note or a hum holds on
    tail_db  the level under the loudest frame at which the sound counts as over (clicks: their room tail is cut)
    head_db  None keeps a soft lead-in; a level here starts the sound where it first comes this close to its loudest,
             the way an editor tightens the head of a slide that swells in, with a short fade-in
    """
    prompt: str
    gen_s: float
    length: tuple
    gap_s: float = 0.12
    tonal_s: float | None = 0.25
    loop: bool = False
    gen_s_by_model: dict = field(default_factory=dict)
    tail_db: float = -45.0
    head_db: float | None = None

    def gen_seconds(self, label):
        return self.gen_s_by_model.get(label, self.gen_s)


# Lengths and materials follow foley.py: what each sound is, what it is made of, where it is heard.
SOUNDS = {
    "ui_hover": Spec("a very soft tiny tap of a fingertip on a small block of polished hardwood, a single short tick, "
                     "close mic, dry", 1.0, (0.01, 0.15), gap_s=0.05, tonal_s=0.20, tail_db=-30),
    "ui_click": Spec("a single crisp click of a small brass switch snapping into place on a wooden panel, close mic, "
                     "dry", 1.0, (0.02, 0.25), gap_s=0.06, tonal_s=0.20, tail_db=-30),
    "examine": Spec("an old sheet of paper lifted from a wooden desk, a short soft paper rustle, close mic, quiet room",
                    1.0, (0.10, 0.70), gap_s=0.10, tonal_s=0.20, head_db=-24),
    "pickup": Spec("a small brass object picked up from a wooden workbench, a light wooden knock and a short rustle "
                   "of fingers, close mic, small room", 1.5, (0.15, 1.00), gap_s=0.15, tonal_s=0.40,
                   gen_s_by_model={"C": 2.0}),
    "unlock": Spec("an old iron key turning in a brass door lock, two small clicks of the wards and the bolt sliding "
                   "back with a solid clunk, close mic, small wooden room", 2.0, (0.30, 1.50), gap_s=0.25,
                   tonal_s=0.40),
    "wrong": Spec("a locked brass latch rattling once against its stop, a short dull wooden clunk, close mic, small "
                  "room", 1.0, (0.10, 0.60), gap_s=0.12, tonal_s=0.40),
    "solve": Spec("a brass mechanism clicking into place, followed by two soft high music box notes ringing in a "
                  "small wooden room", 2.5, (0.60, 2.50), gap_s=0.30, tonal_s=None,
                  gen_s_by_model={"C": 3.0}),
    "drawer_open": Spec("a small wooden drawer sliding open on dry wooden runners and stopping with a soft knock, "
                        "close mic, small room", 2.0, (0.40, 1.50), gap_s=0.20, tonal_s=0.40, head_db=-24),
    "book_push": Spec("a hardcover book pushed back into a tight wooden bookshelf, a short slide and a dull thump, "
                      "close mic, small room", 1.5, (0.15, 1.00), gap_s=0.15, tonal_s=0.40,
                      gen_s_by_model={"C": 2.0}, head_db=-24),
    "clock_tick": Spec("a single tick of an old pendulum wall clock escapement inside a wooden case, close mic, dry",
                       1.0, (0.02, 0.35), gap_s=0.08, tonal_s=0.20, tail_db=-30),
    "dial_turn": Spec("a single ratchet click of a heavy brass combination dial turning one notch on an iron safe, "
                      "close mic, dry", 1.0, (0.03, 0.35), gap_s=0.08, tonal_s=0.20, tail_db=-30),
    "safe_open": Spec("the bolts of a heavy old iron safe releasing with a deep clunk, then the thick iron door "
                      "swinging open on a dry creaking hinge, small room", 3.0, (0.80, 2.80), gap_s=0.35,
                      tonal_s=None),
    "door_open": Spec("a heavy old wooden door slowly creaking open on rusty iron hinges, one long continuous "
                      "creak, quiet small room", 4.0, (1.20, 4.00), gap_s=0.50, tonal_s=None,
                      head_db=-24),
    "ambience": Spec("quiet room tone of a small old wooden clockmaker's workshop at night, a wall clock ticking "
                     "slowly and steadily, faint wind outside, no music, no voices", 62.0, (20.0, 120.0),
                     tonal_s=1.0, loop=True, gen_s_by_model={"D": 30.0}),
}
REEL_ORDER = list(SOUNDS)[:-1] + ["music_box", "ambience"]
REEL_GAP_S = 1.0                 # silence between clips in the listening reel
REEL_AMBIENCE_S = 10.0           # the ambience plays as an excerpt this long ...
REEL_SEAM_S = 5.0                # ... with its loop point this far in

# Screening thresholds (spec section 6 leaves them to the implementer). Levels are dB relative to the take's own
# loudest 10 ms frame, so they hold whatever level the model rendered at.
SILENT_PEAK = 10 ** (-40 / 20)   # a take whose loudest sample is under -40 dBFS has nothing in it
CLIP_PCT = 0.01                  # % of samples sitting flat on the take's peak (3+ identical samples in a row)
ONSET_DB = -20.0                 # the sound has started once a frame is within 20 dB of the loudest
ONSET_MS = 50.0
NOISE_DB = -50.0                 # the quietest 10% of frames must sit this far down, or there is a bed under it
LOOP_HISS_DB = -20.0             # ambience: steady energy above 5 kHz against the bed's median level
LOOP_SWELL_DB = 15.0             # ambience: no 0.4 s window this far above the median (a slam, a voice)
MAX_LIMIT_DB = 6.0               # most peak limiting a take may need to reach its loudness target
LOOP_OVERLAP_S = 2.0             # ambience: seconds cross-faded across the loop point
LOOP_EDGE_S = 0.5                # ambience: the model's own fade-in and fade-out, cut before looping
LOOP_TICK_FADE_S = 0.25          # ambience with a clock: the seam's cross-fade, between two ticks
LOOP_TICK_SPREAD = 1.25          # ambience: a clock keeps time, its slowest tick gaps (p90) within 25% of the fastest (p10)

# The default pick per sound, made from the screen metrics, the spectrograms and how the game plays each sound
# (AudioService, the puzzles); the user hears the reel and decides. Reasons are for the user, in Korean.
PICKS = {
    "ui_hover": ("C", "자연스러운 나무 '톡'(0.06초). A는 전자음, B는 합성 공명음."),
    "ui_click": ("C", "황동 딸깍이 또렷함(44.1 kHz). D는 16 kHz라 둔하고 잡음 바닥이 기준선(-50 dB)에 가까움."),
    "examine": ("C", "실제 종이 바스락. 0.65초로 셋 중 가장 길어서, 조사할 때마다 늘어지게 들리면 B."),
    "pickup": ("C", "작업대에서 집어 드는 짧은 소리(0.35초), 잡음 바닥 -77 dB."),
    "unlock": ("C", "열쇠가 걸리며 돌다가 0.96초에 볼트가 '철컥'. 1.4초로 가장 길고 피크를 4.4 dB 눌렀음."),
    "wrong": ("C", "걸쇠가 두 번 덜컥(0.53초). D는 16 kHz에 꼬리가 길고, B는 합성음."),
    "solve": ("B", "C는 오르골 두 음 대신 맥놀이로 떨리는 음 하나가 2초 울림. B의 빗살 두 음이 오르골 단서와 이어짐."),
    "drawer_open": ("C", "나무 서랍이 미끄러지다 0.52초에 멈추는 노크(0.92초). 서서히 커지는 앞부분은 잘라 냄."),
    "book_push": ("B", "C는 누른 뒤 '쿵'까지 0.52초 걸려 책 네 권을 차례로 누르는 퍼즐에서 늦게 느껴짐. B는 0.14초."),
    "clock_tick": ("B", "바늘을 여러 번 눌러 맞추므로 짧고 또렷한 B. C는 작은 '틱' 뒤 0.12초에 큰 '톡'이 와서 연타하면 밀림."),
    "dial_turn": ("C", "묵직한 다이얼 한 칸 딸깍(0.24초), 누르자마자 들림."),
    "safe_open": ("C", "볼트가 풀리고 무거운 문이 경첩에서 삐걱(2.0초). B의 삐걱은 규칙적인 펄스라 기계적."),
    "door_open": ("C", "길게 삐걱이는 문(3.1초). 걸쇠와 바깥 새소리는 없음: 엔딩에 아침 새소리가 꼭 있어야 하면 B."),
    "music_box": ("B", "빗살 튕김과 나무 상자 울림. A와 음과 타이밍이 같음(어긋남 0 ms)."),
    "ambience": ("C", "방 공기와 1.00초 간격으로 일정한 벽시계(55.8초 루프, 이음매는 틱 사이). 3.3-4.3초의 한 번 나는 소리는 잘라 냄."),
}


def n_of(seconds):
    return foley.n_of(seconds)


# ---------- reading the models' output ----------

def read_native(path):
    with AudioFile(path) as f:
        return f.read(f.frames).astype(np.float64), int(f.samplerate)


def prepare(x, rate):
    """Mono at the game's rate, whatever the model wrote (Stable Audio: 44.1 kHz stereo, MiDashengLM-Gen: 16 kHz)."""
    x = np.atleast_2d(np.asarray(x, dtype=np.float64))
    mono = x.mean(axis=0)
    if rate != RATE:
        g = np.gcd(int(rate), RATE)
        mono = signal.resample_poly(mono, RATE // g, int(rate) // g)
    return mono


def envelope_db(x, win=0.010, hop=0.005):
    """RMS level of 10 ms frames every 5 ms, in dBFS."""
    w, h = n_of(win), n_of(hop)
    if len(x) < w:
        x = np.concatenate([x, np.zeros(w - len(x))])
    frames = np.lib.stride_tricks.sliding_window_view(x, w)[::h]
    return 10 * np.log10(np.mean(frames ** 2, axis=1) + 1e-24), h


def event_bounds(x, gap_s, tail_db=-45.0, head_db=None):
    """Sample range of the sound: the run of frames above `tail_db` that holds the loudest one, ended by `gap_s`
    under it (so a second tick later in the take is left out), its head tightened to `head_db` when given."""
    env, hop = envelope_db(x)
    loud = env > env.max() + tail_db
    gap = max(1, int(round(gap_s / 0.005)))
    peak = int(np.argmax(env))
    start = peak
    quiet = 0
    for i in range(peak - 1, -1, -1):       # back to the first loud frame not separated by a long quiet stretch
        quiet = 0 if loud[i] else quiet + 1
        if quiet >= gap:
            break
        if loud[i]:
            start = i
    end = peak
    quiet = 0
    for i in range(peak + 1, len(env)):
        quiet = 0 if loud[i] else quiet + 1
        if quiet >= gap:
            break
        if loud[i]:
            end = i
    if head_db is not None:
        start += int(np.argmax(env[start:] >= env.max() + head_db))
    s = max(0, start * hop - n_of(0.003))
    e = min(len(x), end * hop + n_of(0.010) + n_of(0.010))
    return s, e


def clip_percent(channels):
    """Share of samples (%) that are clipped: sitting on audio.cpp's +-1 clamp, or in flat runs of 3+ identical
    values near the take's peak (a clamp that was normalised afterwards). Real waveforms do neither."""
    worst = 0.0
    for ch in np.atleast_2d(channels):
        peak = np.abs(ch).max()
        if peak < 0.1:
            continue
        rail = np.abs(ch) >= 0.999
        top = np.abs(ch) >= 0.9 * peak
        same = (np.abs(np.diff(ch)) <= 1e-6 * peak) & top[1:] & top[:-1]
        edges = np.diff(np.concatenate([[0], same.astype(np.int8), [0]]))
        starts, ends = np.nonzero(edges == 1)[0], np.nonzero(edges == -1)[0]
        flat = np.zeros(len(ch), dtype=bool)
        for a, b in zip(starts, ends):
            if b - a >= 2:                                   # b - a equal neighbours = b - a + 1 samples
                flat[a:b + 1] = True
        worst = max(worst, 100.0 * float(np.count_nonzero(rail | flat)) / len(ch))
    return worst


def noise_floor(x):
    """(floor dB, flatness): the quietest 10% of 10 ms frames against the loudest, and how white they are between
    1 and 7 kHz (1 = hiss, near 0 = hum, a tone or nothing)."""
    env, hop = envelope_db(x)
    floor = float(max(np.percentile(env, 10) - env.max(), -120.0))
    quiet = np.nonzero(env <= np.percentile(env, 10))[0]
    if len(quiet) < 4 or floor <= -119:
        return floor, 0.0
    w = n_of(0.010)
    spec = np.zeros(w // 2 + 1)
    for i in quiet[:400]:
        seg = x[i * hop:i * hop + w]
        if len(seg) == w:
            spec += np.abs(np.fft.rfft(seg * np.hanning(w))) ** 2
    f = np.fft.rfftfreq(w, 1 / RATE)
    band = spec[(f >= 1000) & (f <= 7000)] + 1e-30          # under 8 kHz: MiDashengLM-Gen has nothing above
    return floor, float(np.exp(np.mean(np.log(band))) / np.mean(band))


def tonality(x, note_s=0.15):
    """(longest single pitch s, distinct notes) over the sound's loud frames.

    A frame is pitched when its strongest peak between 80 Hz and 8 kHz stands 20 dB over the spectrum's median;
    a pitch is sustained when it holds within half a semitone for three frames (70 ms) or more. A brass part rings
    like that for a moment; a note is a pitch held `note_s` or longer, and three different notes make a tune."""
    w, h = 4096, 1024
    if len(x) < w:
        x = np.concatenate([x, np.zeros(w - len(x))])
    frames = np.lib.stride_tricks.sliding_window_view(x, w)[::h] * np.hanning(w)
    power = np.abs(np.fft.rfft(frames, axis=1)) ** 2
    f = np.fft.rfftfreq(w, 1 / RATE)
    band = (f >= 80) & (f <= 8000)
    level = 10 * np.log10(power.sum(axis=1) + 1e-30)
    loud = level > level.max() - 30
    pb = power[:, band]
    k = np.argmax(pb, axis=1)
    prominent = pb[np.arange(len(pb)), k] > 100 * np.median(pb, axis=1)
    midi = 69 + 12 * np.log2(f[band][k] / 440.0)
    pitched = loud & prominent
    runs, i = [], 0
    while i < len(midi):
        if not pitched[i]:
            i += 1
            continue
        j = i
        while j + 1 < len(midi) and pitched[j + 1] and abs(midi[j + 1] - midi[i]) <= 0.5:
            j += 1
        if j - i + 1 >= 3:
            runs.append(((j - i + 1) * h / RATE, round(float(midi[i]))))
        i = j + 1
    longest = max((d for d, _ in runs), default=0.0)
    return float(longest), len({p for d, p in runs if d >= note_s})


def loop_hiss(x):
    """Steady energy above 5 kHz (its 10th-percentile 50 ms level) against the median 50 ms level of the whole bed."""
    hf = foley.butter(x, "high", 5000, order=4)
    full, _ = envelope_db(x, win=0.05, hop=0.025)
    high, _ = envelope_db(hf, win=0.05, hop=0.025)
    return float(np.percentile(high, 10) - np.median(full))


def loop_swell(x):
    """How far the loudest 0.4 s window rises over the median one: a bed should not have events that stand out."""
    env, _ = envelope_db(x, win=0.4, hop=0.1)
    return float(env.max() - np.median(env))


def loop_span(mono):
    """(start, end) of the part of an ambience take to loop: the model's own fade at each end cut off, then the
    longest stretch with no 0.4 s window more than LOOP_SWELL_DB over the median (a one-off knock is left out,
    with 0.3 s to spare either side, the way an editor picks a clean region of a room recording)."""
    edge = n_of(LOOP_EDGE_S) if len(mono) > n_of(4 * LOOP_EDGE_S) else 0
    body = mono[edge:len(mono) - edge]
    env, hop = envelope_db(body, win=0.4, hop=0.1)
    calm = env <= np.median(env) + LOOP_SWELL_DB
    for i in np.nonzero(~calm)[0]:
        calm[max(0, i - 3):i + 4] = False
    best, run_start = (0, 0), None
    for i, c in enumerate(np.append(calm, False)):
        if c and run_start is None:
            run_start = i
        elif not c and run_start is not None:
            if i - run_start > best[1] - best[0]:
                best = (run_start, i)
            run_start = None
    s = best[0] * hop
    e = len(body) if best[1] >= len(env) else best[1] * hop + n_of(0.4)
    return edge + s, edge + min(e, len(body))


def tick_times(x):
    """Sample positions of the clock's ticks in a bed: sharp rises of the level above 2 kHz, 0.15 s apart at least."""
    hf = foley.butter(x, "high", 2000, order=4)
    env, hop = envelope_db(hf, win=0.005, hop=0.0025)
    rise = np.diff(env)
    peaks, _ = signal.find_peaks(rise, height=max(float(np.percentile(rise, 99.0)), 6.0), distance=int(0.15 / 0.0025))
    return peaks * hop


def clock_rhythm(x):
    """(ticks found, median interval s, p90/p10 interval spread) of the clock in a bed."""
    ticks = tick_times(x)
    gaps = np.diff(ticks) / RATE
    if len(gaps) < 8:
        return len(ticks), 0.0, 1.0
    p10, p50, p90 = np.percentile(gaps, [10, 50, 90])
    return len(ticks), float(p50), float(p90 / p10)


def loop_ambience(body):
    """A seamless loop from the calm stretch of a bed. With a clock in it, the loop starts and ends halfway between
    two ticks and the seam is a short cross-fade there, so the tick keeps its time across the loop and is never
    doubled; without one, the last LOOP_OVERLAP_S are faded into the head."""
    count, _, spread = clock_rhythm(body)
    if count >= 9 and spread <= LOOP_TICK_SPREAD:
        ticks = tick_times(body)
        mids = (ticks[:-1] + ticks[1:]) // 2
        o = n_of(LOOP_TICK_FADE_S)
        start = int(mids[0])
        end = int(mids[mids + o <= len(body)][-1])
        return make_loop(body[start:], (end - start) / RATE, overlap=LOOP_TICK_FADE_S)
    seconds = np.floor((len(body) / RATE - LOOP_OVERLAP_S) * 10) / 10
    return make_loop(body, seconds)


def onset_ms(x):
    """Time until the first 10 ms frame within 20 dB of the loudest: when the player hears the sound arrive."""
    env, hop = envelope_db(x)
    return round(1000 * int(np.argmax(env > env.max() + ONSET_DB)) * hop / RATE, 1)


@dataclass
class Screen:
    reasons: list
    metrics: dict
    bounds: tuple = (0, 0)

    @property
    def ok(self):
        return not self.reasons


def screen(name, x, rate):
    """Measure a raw take and list why it cannot be used (empty when it can)."""
    spec = SOUNDS[name]
    channels = np.atleast_2d(np.asarray(x, dtype=np.float64))
    peak = float(np.abs(channels).max())
    metrics = {"take_s": round(channels.shape[1] / rate, 3), "peak_dbfs": round(20 * np.log10(peak + 1e-12), 1)}
    if peak < SILENT_PEAK:
        return Screen(["silent"], metrics)
    reasons = []
    metrics["clip_pct"] = round(clip_percent(channels), 4)
    if metrics["clip_pct"] > CLIP_PCT:
        reasons.append("clipping")
    mono = prepare(channels, rate)
    if spec.loop:
        bounds = loop_span(mono)
        body = mono[bounds[0]:bounds[1]]
        try:
            metrics["length_s"] = round(len(loop_ambience(body)) / RATE, 2)
        except ValueError:                                          # shorter than its own cross-fade
            metrics["length_s"] = 0.0
        metrics["span_s"] = [round(bounds[0] / RATE, 1), round(bounds[1] / RATE, 1)]
        metrics["hiss_db"] = round(loop_hiss(body), 1)
        metrics["swell_db"] = round(loop_swell(body), 1)
        metrics["tonal_s"], metrics["notes"] = tonality(body, note_s=0.3)
        metrics["ticks"], metrics["tick_s"], metrics["tick_spread"] = clock_rhythm(body)
        metrics["tick_s"], metrics["tick_spread"] = round(metrics["tick_s"], 3), round(metrics["tick_spread"], 2)
        if metrics["length_s"] < spec.length[0]:
            reasons.append("length")
        if metrics["hiss_db"] > LOOP_HISS_DB:
            reasons.append("noise")
        if metrics["tick_spread"] > LOOP_TICK_SPREAD:
            reasons.append("rhythm")
    else:
        bounds = event_bounds(mono, spec.gap_s, spec.tail_db, spec.head_db)
        event = mono[bounds[0]:bounds[1]]
        # Onset and level are read off the mastered take: the high-pass can move the moment a sound arrives.
        y, limited = master_event(name, event, fade_in_s=0.002 if spec.head_db is None else 0.008)
        metrics["length_s"] = round(len(event) / RATE, 3)
        metrics["onset_ms"] = onset_ms(y)
        floor, flat = noise_floor(mono)
        metrics["floor_db"], metrics["flatness"] = round(floor, 1), round(flat, 3)
        metrics["tonal_s"], metrics["notes"] = tonality(event)
        metrics["limited_db"] = round(limited, 1)
        lo, hi = spec.length
        if not lo <= metrics["length_s"] <= hi:
            reasons.append("length")
        if metrics["onset_ms"] > ONSET_MS:
            reasons.append("onset")
        if floor > NOISE_DB:
            reasons.append("noise")
        env, _ = envelope_db(mono)
        if env[-1] > env.max() + spec.tail_db:                  # still sounding when the take stops
            reasons.append("truncated")
        if limited > MAX_LIMIT_DB or abs(foley.loudness(y) - foley.MASTER[name]["lufs"]) > 1.0:
            reasons.append("level")
    metrics["tonal_s"] = round(metrics["tonal_s"], 3)
    if spec.tonal_s is not None and (metrics["tonal_s"] > spec.tonal_s or metrics["notes"] >= 3):
        reasons.append("tonal")
    return Screen(reasons, metrics, bounds)


def score(name, m):
    """Lower is better among takes that pass: a lower floor, a quicker onset, a length near the middle of its range."""
    if SOUNDS[name].loop:
        return m["hiss_db"] / 10 + m["swell_db"] / 10 - m["length_s"] / 60
    lo, hi = SOUNDS[name].length
    return m["floor_db"] / 10 + m["onset_ms"] / 25 + abs(np.log(m["length_s"] / np.sqrt(lo * hi)))


# ---------- mastering ----------

def make_loop(x, seconds, overlap=LOOP_OVERLAP_S):
    """`seconds` of `x` whose end runs on into its start: the overlap after the loop point is faded into the head."""
    n, o = n_of(seconds), n_of(overlap)
    if len(x) < n + o:
        raise ValueError(f"need {seconds + overlap:.1f} s to loop {seconds:.1f} s, have {len(x) / RATE:.1f} s")
    loop = x[:n].copy()
    w = np.linspace(0.0, 1.0, o)
    loop[:o] = x[n:n + o] * np.cos(w * np.pi / 2) + x[:o] * np.sin(w * np.pi / 2)
    return loop


def master_loop(loop):
    """foley.master for a loop, run on two copies end to end so the filter and level are those the seam will see."""
    n = len(loop)
    y = foley.master("ambience", np.concatenate([loop, loop]))[n:]
    over = foley.true_peak_db(y) - foley.CEILING_DBTP
    return y * 10 ** (-over / 20) if over > 0 else y


def limit(x, reduction_db):
    """Pull the peaks of `x` down by `reduction_db` with a fast true-peak lookahead limiter (latency compensated):
    3 ms release lets the body of a click through while its first spike is held."""
    ceiling = foley.true_peak_db(x) - reduction_db
    board = Pedalboard([BrickwallLimiter(ceiling_db=ceiling, release_ms=3.0, lookahead_ms=1.0, true_peak=True)])
    return board(x[np.newaxis, :].astype(np.float32), RATE)[0].astype(np.float64)


def crest_db(x):
    return foley.true_peak_db(x) - foley.loudness(x)


def master_event(name, x, fade_in_s=0.002):
    """Trimmed one-shot to (its target loudness under the ceiling, dB its peak-to-loudness ratio was limited by).
    When the ceiling would hold the sound under its target, its peaks are limited just enough to let it get there,
    never by more than MAX_LIMIT_DB: a take that needs more is too spiky for its part and fails the screen."""
    target = foley.MASTER[name]["lufs"]
    x = x.copy()
    x[:n_of(fade_in_s)] *= np.linspace(0.0, 1.0, n_of(fade_in_s))
    fade = min(n_of(0.020), len(x) // 4)
    x[len(x) - fade:] *= np.linspace(1.0, 0.0, fade)
    crest = crest_db(x)
    y, limited = foley.master(name, x), 0.0
    for _ in range(12):
        short = target - foley.loudness(y)
        if short <= 0.3 or limited > MAX_LIMIT_DB:
            break
        x = limit(x, short + 0.5)
        y = foley.master(name, x)
        limited = crest - crest_db(x)
    return y, max(0.0, limited)


def master_take(name, x, rate):
    """A raw take (any rate, mono or stereo) to (a game-ready mono 44.1 kHz candidate, dB of limiting)."""
    mono, spec = prepare(x, rate), SOUNDS[name]
    if spec.loop:
        s, e = loop_span(mono)
        return master_loop(loop_ambience(mono[s:e])), 0.0
    s, e = event_bounds(mono, spec.gap_s, spec.tail_db, spec.head_db)
    return master_event(name, mono[s:e], fade_in_s=0.002 if spec.head_db is None else 0.008)


def master_candidate(name, x, rate):
    return master_take(name, x, rate)[0]


# ---------- generate ----------

def take_path(name, label, k):
    return os.path.join(CANDIDATES, name, "raw", f"{label}{k + 1}.wav")


def load_json(path, default):
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    return default


def save_json(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
        f.write("\n")


def soundbox_tsx():
    """soundbox's tsx, or a SystemExit that says what is missing and where it was looked for."""
    tsx = os.path.join(SOUNDBOX_DIR, "node_modules", ".bin", "tsx")
    missing = [p for p in (tsx, os.path.join(SOUNDBOX_DIR, "server", "src", "cli.ts")) if not os.path.isfile(p)]
    if missing:
        raise SystemExit(f"soundbox is not installed at {SOUNDBOX_DIR} (missing {', '.join(missing)}). Install it "
                         f"there (git clone, npm ci, model install audiocpp, pull both models) or point "
                         f"SOUNDBOX_DIR at an existing install.")
    return tsx


def run_cli(cmd, timeout):
    """subprocess.run for soundbox's CLI, except that a timeout (or Ctrl-C) kills the whole process group: tsx starts
    node, which starts audio.cpp, and killing tsx alone would leave that render running next to the next one."""
    with subprocess.Popen(cmd, cwd=SOUNDBOX_DIR, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                          start_new_session=True) as proc:
        try:
            out, err = proc.communicate(timeout=timeout)
        except BaseException:                # in its own session the render no longer gets the terminal's Ctrl-C
            try:
                os.killpg(proc.pid, SIGKILL)
            except ProcessLookupError:
                pass
            proc.wait()
            raise
    return subprocess.CompletedProcess(cmd, proc.returncode, out, err)


def render(model, prompt, seconds, seed, path, tsx):
    """One take through soundbox's CLI -> (seconds it took, None or why it failed). One process at a time: each
    loads its model, renders, and exits. A failure, a timeout included, is returned for takes.json, never raised."""
    cmd = [tsx, "server/src/cli.ts", "run", model.model_id, prompt, "--out", path,
           "--duration", f"{seconds:g}", "--seed", str(seed), "-y"]
    t0 = time.time()
    try:
        done = run_cli(cmd, timeout=RENDER_TIMEOUT_S)
    except (subprocess.TimeoutExpired, OSError) as e:
        return round(time.time() - t0, 1), f"{type(e).__name__}: {e}"[:400]
    error = None if done.returncode == 0 and os.path.exists(path) else (done.stderr or done.stdout)[-400:].strip()
    return round(time.time() - t0, 1), error or None


def generate(names, force=False):
    """Render every take whose model, prompt, seed or length changed (or that failed last time), model by model."""
    todo = []
    for label, model in MODELS.items():
        for name in names:
            spec = SOUNDS[name]
            book = load_json(os.path.join(CANDIDATES, name, "takes.json"), {})
            for k, seed in enumerate(TAKE_SEEDS):
                key = f"{label}{k + 1}"
                want = {"label": label, "source": model.source, "model_id": model.model_id, "prompt": spec.prompt,
                        "seed": seed, "gen_s": spec.gen_seconds(label)}
                old = book.get(key, {})
                if not force and os.path.exists(take_path(name, label, k)) and not old.get("error") \
                        and all(old.get(f) == v for f, v in want.items()):
                    continue
                todo.append((name, label, k, key, model, want))
    if not todo:
        return
    tsx = soundbox_tsx()                    # before the first render, not an hour in
    for name, label, k, key, model, want in todo:
        path = take_path(name, label, k)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        if os.path.exists(path):
            os.remove(path)
        render_s, error = render(model, want["prompt"], want["gen_s"], want["seed"], path, tsx)
        book_path = os.path.join(CANDIDATES, name, "takes.json")
        book = load_json(book_path, {})
        book[key] = dict(want, path=os.path.relpath(path, OUT), render_s=render_s, error=error)
        save_json(book_path, book)
        print(f"{name:12s} {key}  seed {want['seed']:4d}  {render_s:5.1f} s  {'ERROR ' + error if error else 'ok'}",
              flush=True)


# ---------- screen ----------

def screen_sound(name):
    book = load_json(os.path.join(CANDIDATES, name, "takes.json"), {})
    result = {}
    rows = []
    for label in MODELS:
        takes, best = [], None
        for k in range(len(TAKE_SEEDS)):
            key = f"{label}{k + 1}"
            entry = book.get(key)
            if entry is None:
                continue
            path = take_path(name, label, k)
            if entry.get("error") or not os.path.exists(path):
                takes.append({"take": key, "seed": entry["seed"], "reasons": ["render failed"], "metrics": {}})
                continue
            try:
                x, rate = read_native(path)
                if x.size == 0:
                    raise ValueError("no audio frames")
            except (OSError, ValueError, RuntimeError) as e:          # pedalboard: ValueError for a broken file
                takes.append({"take": key, "seed": entry["seed"], "reasons": ["unreadable"], "metrics": {},
                              "error": str(e)[:200]})
                continue
            s = screen(name, x, rate)
            takes.append({"take": key, "seed": entry["seed"], "reasons": s.reasons, "metrics": s.metrics,
                          "rate": rate, "channels": int(x.shape[0])})
            if s.ok and (best is None or score(name, s.metrics) < score(name, best[1])):
                best = (key, s.metrics)
            rows.append((f"{key} seed {entry['seed']} {rate} Hz  " + (", ".join(s.reasons) or "pass"),
                         prepare(x, rate), s.bounds))
        result[label] = {"takes": takes, "keep": best[0] if best else None}
    save_json(os.path.join(CANDIDATES, name, "screen.json"), result)
    log_history(name, book, result)
    if rows:
        spectrogram_sheet(rows, os.path.join(CANDIDATES, name, "review.png"))
    return result


def log_history(name, book, result):
    """Every take ever screened for this sound, so a rewritten prompt does not erase what the last one did."""
    path = os.path.join(CANDIDATES, name, "history.jsonl")
    seen = set()
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            seen = {(e["take"], e["prompt"], e["seed"], e["gen_s"]) for e in map(json.loads, f)}
    with open(path, "a", encoding="utf-8") as f:
        for label, r in result.items():
            for t in r["takes"]:
                entry = book[t["take"]]
                key = (t["take"], entry["prompt"], entry["seed"], entry["gen_s"])
                if key not in seen:
                    f.write(json.dumps({"take": t["take"], "source": entry["source"], "prompt": entry["prompt"],
                                        "seed": entry["seed"], "gen_s": entry["gen_s"], "reasons": t["reasons"],
                                        "metrics": t["metrics"], "kept": t["take"] == r["keep"]},
                                       ensure_ascii=False) + "\n")


def screen_all(names):
    print(f"{'sound':12s} {'take':5s} {'len':>6s} {'onset':>6s} {'floor':>6s} {'flat':>5s} {'tonal':>6s}  verdict")
    for name in names:
        result = screen_sound(name)
        for label, r in result.items():
            for t in r["takes"]:
                m = t["metrics"]
                extra = (f"{m.get('length_s', 0):6.2f} {m.get('onset_ms', 0):6.1f} {m.get('floor_db', 0):6.1f} "
                         f"{m.get('flatness', 0):5.2f} {m.get('tonal_s', 0):6.2f}") if "floor_db" in m else \
                    (f"{m.get('length_s', 0):6.1f} hiss {m.get('hiss_db', 0):6.1f} swell {m.get('swell_db', 0):5.1f} "
                     f"tick {m.get('tick_s', 0):.2f} s x{m.get('tick_spread', 0):.2f}" if m else "")
                mark = "KEEP" if t["take"] == r["keep"] else ""
                print(f"{name:12s} {t['take']:5s} {extra}  {', '.join(t['reasons']) or 'pass'} {mark}")


# ---------- master and reel ----------

def candidate_metrics(name, y):
    m = {"lufs": round(foley.loudness(y), 1), "peak_dbtp": round(foley.true_peak_db(y), 1),
         "length_s": round(len(y) / RATE, 3)}
    if name in ("ambience", "music_box"):
        return m
    m["onset_ms"] = onset_ms(y)
    return m


def music_box_offset_ms(a, b):
    """Lag between two renderings of the tune, from their note onsets (positive: b is late)."""
    def flux(x):
        env, hop = envelope_db(x, win=0.02, hop=0.01)
        return np.maximum(np.diff(env), 0.0)
    fa, fb = flux(a), flux(b)
    n = min(len(fa), len(fb))
    fa, fb = fa[:n] - fa[:n].mean(), fb[:n] - fb[:n].mean()
    lags = np.arange(-20, 21)
    corr = [np.dot(fa[max(0, -l):n - max(0, l)], fb[max(0, l):n - max(0, -l)]) for l in lags]
    return int(lags[int(np.argmax(corr))]) * 10


def master_sound(name):
    """Write candidates/<name>/<label>.wav for every label this sound has, and return their picks.json entries."""
    folder = os.path.join(CANDIDATES, name)
    os.makedirs(folder, exist_ok=True)
    out = {}
    current = foley.read(os.path.join(foley.GAME_AUDIO, name + ".wav"))
    foley.write(os.path.join(folder, "A.wav"), current)
    out["A"] = (current, {"source": "current", "prompt": None, "seed": None})
    synth = foley.master(name, foley.SOUNDS[name](np.random.default_rng(zlib.crc32(name.encode()))))
    foley.write(os.path.join(folder, "B.wav"), synth)
    out["B"] = (synth, {"source": "foley", "prompt": None, "seed": zlib.crc32(name.encode())})
    if name in SOUNDS:
        book = load_json(os.path.join(folder, "takes.json"), {})
        kept = load_json(os.path.join(folder, "screen.json"), {})
        for label in MODELS:
            key = kept.get(label, {}).get("keep")
            if not key:
                continue
            k = int(key[1:]) - 1
            x, rate = read_native(take_path(name, label, k))
            y, limited = master_take(name, x, rate)
            foley.write(os.path.join(folder, f"{label}.wav"), y)
            out[label] = (y, {"source": MODELS[label].source, "prompt": book[key]["prompt"],
                              "seed": book[key]["seed"], "take": key, "limited_db": round(limited, 1),
                              "licence": MODELS[label].licence})
    rows = [(f"{label} {info['source']}", y, (0, len(y))) for label, (y, info) in out.items()]
    spectrogram_sheet(rows, os.path.join(folder, "final.png"))
    return out


def master_all(names):
    picks = load_json(os.path.join(OUT, "picks.json"), {})
    print(f"{'sound':12s} {'lab':3s} {'LUFS':>6s} {'dBTP':>6s} {'len':>6s} {'onset':>6s}  source")
    for name in names:
        out = master_sound(name)
        entry = {"candidates": {}}
        for label, (y, info) in out.items():
            m = candidate_metrics(name, y)
            entry["candidates"][label] = dict(info, **m, file=os.path.relpath(
                os.path.join(CANDIDATES, name, f"{label}.wav"), os.path.dirname(os.path.dirname(SFX_DIR))))
            print(f"{name:12s} {label:3s} {m['lufs']:6.1f} {m['peak_dbtp']:6.1f} {m['length_s']:6.2f} "
                  f"{m.get('onset_ms', 0):6.1f}  {info['source']}" +
                  (f"  limited {info['limited_db']} dB" if info.get("limited_db") else ""))
        if name == "music_box":
            lag = music_box_offset_ms(out["A"][0], out["B"][0])
            entry["timing_offset_ms"] = lag
            print(f"music_box    B against A: {lag:+d} ms")
        pick, reason = PICKS.get(name, (None, None))
        if pick is not None and pick not in entry["candidates"]:
            raise SystemExit(f"default pick {pick} for {name} has no candidate")
        entry = {"pick": pick, "reason": reason, **entry}
        picks[name] = entry
    save_json(os.path.join(OUT, "picks.json"), {n: picks[n] for n in REEL_ORDER if n in picks})


def reel_audio(clips):
    """[(sound, mono 44.1 kHz candidate)] in play order -> (the reel, the (start, end) sample span of each clip in
    it, the dB of gain each clip got).
    A listener prefers the louder of two takes, so every clip plays at its sound's MASTER loudness, measured on exactly
    what the reel plays (for the ambience, its 10 s excerpt). Plain gain, nothing else: the shipped A files keep their
    own level, only their copy in the reel is matched. A clip that would clip at its target is refused."""
    files = [(name, np.roll(y, n_of(REEL_SEAM_S)) if name == "ambience" else y) for name, y in clips]
    audio, marks = foley.reel(files, gap=REEL_GAP_S, ambience_excerpt=REEL_AMBIENCE_S)
    starts = [int(round(t * RATE)) for t, _ in marks]
    ends = [s - n_of(REEL_GAP_S) for s in starts[1:] + [len(audio)]]     # foley.reel puts the gap after every clip
    spans = list(zip(starts, ends))
    gains = []
    for (name, _), (s, e) in zip(clips, spans):
        target = foley.MASTER[name]["lufs"]
        gain = target - foley.loudness(audio[s:e])
        if not np.isfinite(gain) or foley.true_peak_db(audio[s:e]) + gain > 0.0:
            raise ValueError(f"{name}: a clip at {target} LUFS would clip in the reel (gain {gain:+.1f} dB)")
        audio[s:e] *= 10 ** (gain / 20)
        gains.append(round(gain, 1) or 0.0)                 # never "-0.0" in the index
    return audio, spans, gains


def build_reel():
    picks = load_json(os.path.join(OUT, "picks.json"), {})
    index = [(name, label, c) for name in REEL_ORDER if name in picks for label, c in picks[name]["candidates"].items()]
    clips = [(name, foley.read(os.path.join(CANDIDATES, name, f"{label}.wav"))) for name, label, _ in index]
    audio, spans, gains = reel_audio(clips)
    marks = [(s / RATE, name) for (s, _), (name, _) in zip(spans, clips)]
    foley.write(os.path.join(OUT, "reel_candidates.wav"), audio)
    with open(os.path.join(OUT, "reel_candidates.txt"), "w", encoding="utf-8") as f:
        f.write("효과음 후보 비교 (reel_candidates.wav)\n")
        f.write("A = 지금 게임 소리 · B = foley 합성 · C = Stable Audio 3.0 SFX · D = MiDashengLM-Gen\n")
        f.write("후보 사이 1초 무음. 환경음은 10초 발췌이며 +5초 지점이 반복 이음매입니다. "
                "* = 기본 선택.\n")
        f.write("음량 맞춤: 리얼에서는 모든 후보(A 포함)를 그 소리의 목표 음량(foley.MASTER LUFS)으로 맞춰 재생합니다. "
                "큰 소리가 더 좋게 들리는 것을 막기 위해 게인만 바꿨습니다. A의 게임 파일(Assets/Game/Audio)은 "
                "그대로이고, 리얼 안의 복사본만 맞췄습니다.\n")
        f.write("LUFS와 dBTP는 각 후보 파일 자체의 값, '리얼 dB'는 리얼에서 더하거나 뺀 게인입니다.\n\n")
        f.write(f"{'#':>3s}  {'시각':8s}  {'소리':12s} 후보  {'출처':20s} {'LUFS':>6s} {'dBTP':>6s} {'리얼 dB':>7s}"
                f" {'길이':>6s}  설명 / 프롬프트 (시드)\n")
        for i, ((t, _), (name, label, c), gain) in enumerate(zip(marks, index, gains), 1):
            star = "*" if picks[name]["pick"] == label else " "
            what = foley.LABELS[name] if label in "AB" else f"{c['prompt']} (seed {c['seed']})"
            f.write(f"{i:3d}. {int(t // 60)}:{t % 60:05.2f}  {name:12s} {label}{star}   {c['source']:20s} "
                    f"{c['lufs']:6.1f} {c['peak_dbtp']:6.1f} {gain:+7.1f} {c['length_s']:6.2f}  {what}\n")
        f.write("\n기본 선택 이유\n")
        for name in REEL_ORDER:
            if name in picks:
                f.write(f"  {name:12s} {picks[name]['pick']}  {picks[name]['reason']}\n")
    print(f"reel_candidates.wav: {len(audio) / RATE:.1f} s, {len(clips)} clips -> {OUT}")


# ---------- spectrograms (the eyes standing in for ears) ----------

def spectrogram_sheet(rows, path, width=900, height=110):
    """One row per (title, mono 44.1 kHz signal, (start, end) samples): log-frequency spectrogram 40 Hz - 20 kHz,
    80 dB range, the level of 10 ms frames as a blue line, and the kept span between two green lines."""
    from PIL import Image, ImageDraw
    stops = np.array([[0, 0, 4], [40, 11, 84], [140, 41, 129], [229, 92, 48], [252, 253, 191]], dtype=float)
    img = Image.new("RGB", (width, height * len(rows)), (0, 0, 0))
    draw = ImageDraw.Draw(img)
    for r, (title, x, (s, e)) in enumerate(rows):
        w = 1024
        hop = max(64, len(x) // width)
        if len(x) < w:
            x = np.concatenate([x, np.zeros(w - len(x))])
        frames = np.lib.stride_tricks.sliding_window_view(x, w)[::hop] * np.hanning(w)
        db = 20 * np.log10(np.abs(np.fft.rfft(frames, axis=1)) + 1e-9)
        db = np.clip((db - db.max() + 80) / 80, 0, 1)
        f = np.fft.rfftfreq(w, 1 / RATE)
        rows_f = np.geomspace(40, 20000, height - 14)[::-1]
        grid = np.array([np.interp(rows_f, f, col) for col in db]).T
        cols = np.interp(np.linspace(0, grid.shape[1] - 1, width), np.arange(grid.shape[1]), np.arange(grid.shape[1]))
        grid = grid[:, cols.astype(int)]
        rgb = np.stack([np.interp(grid, np.linspace(0, 1, len(stops)), stops[:, c]) for c in range(3)], axis=-1)
        img.paste(Image.fromarray(rgb.astype(np.uint8)), (0, r * height + 14))
        env, ehop = envelope_db(x)
        top, span = r * height + 14, height - 15
        pts = [(int(i * ehop / len(x) * width), top + int(np.clip((env.max() - v) / 80, 0, 1) * span))
               for i, v in enumerate(env)]
        draw.line(pts, fill=(120, 200, 255), width=1)               # level, 0 to -80 dB from the take's loudest
        draw.text((4, r * height + 1), f"{title}   {len(x) / RATE:.2f} s", fill=(230, 230, 230))
        for at in (s, e):
            px = int(at / max(1, len(x)) * width)
            draw.line([(px, r * height + 14), (px, (r + 1) * height - 1)], fill=(80, 220, 120))
    os.makedirs(os.path.dirname(path), exist_ok=True)
    img.save(path)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("step", choices=["generate", "screen", "master", "reel", "all"])
    p.add_argument("--sounds", help="comma-separated subset (default: all)")
    p.add_argument("--force", action="store_true", help="re-render takes that already exist")
    a = p.parse_args(argv)
    names = a.sounds.split(",") if a.sounds else list(SOUNDS)
    unknown = [n for n in names if n not in SOUNDS and n != "music_box"]
    if unknown:
        p.error(f"unknown sounds: {', '.join(unknown)}")
    gen_names = [n for n in names if n in SOUNDS]
    if a.step in ("generate", "all"):
        generate(gen_names, a.force)
    if a.step in ("screen", "all"):
        screen_all(gen_names)
    if a.step in ("master", "all"):
        master_all([n for n in REEL_ORDER if n in names or (n == "music_box" and not a.sounds)])
    if a.step in ("reel", "all"):
        build_reel()


if __name__ == "__main__":
    main()
