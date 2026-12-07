"""Screening, mastering and looping of soundbox candidates, on real arrays shaped like the models' output."""
import json
import os
import subprocess
import sys
import time

import numpy as np
import pytest
from scipy import signal

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import foley  # noqa: E402
import soundbox_pass as sp  # noqa: E402

RATE = foley.RATE


def model_take(event, seconds=1.0, at=0.02, floor_db=-90.0, seed=0):
    """`event` placed in a mono take of `seconds`, over a faint noise floor, the way a model hands back a one-shot."""
    rng = np.random.default_rng(seed)
    x = rng.standard_normal(int(seconds * RATE)) * 10 ** (floor_db / 20)
    start = int(at * RATE)
    x[start:start + len(event)] += event[:len(x) - start]
    return x


def as_model_output(x, rate, channels):
    """Resample to the model's rate (MiDashengLM-Gen writes 16 kHz mono, Stable Audio 44.1 kHz stereo)."""
    if rate != RATE:
        g = np.gcd(rate, RATE)
        x = signal.resample_poly(x, rate // g, RATE // g)
    return np.stack([x, 0.9 * x]) if channels == 2 else x


def test_screen_rejects_silence_and_clipping():
    dial = 0.5 * foley.peak_normal(foley.dial_turn(np.random.default_rng(1)))

    good = sp.screen("dial_turn", model_take(dial), RATE)
    assert good.reasons == [], good.metrics
    assert good.metrics["onset_ms"] < 50
    assert good.metrics["floor_db"] < -60

    # The same good take as MiDashengLM-Gen would write it.
    assert sp.screen("dial_turn", as_model_output(model_take(dial), 16000, 1), 16000).reasons == []

    silent = sp.screen("dial_turn", model_take(np.zeros(1)), RATE)
    assert "silent" in silent.reasons

    # audio.cpp clamps its output to [-1, 1]: an overdriven render comes back with flat tops at the rails.
    clipped = sp.screen("dial_turn", np.clip(model_take(12.0 * dial), -1.0, 1.0), RATE)
    assert "clipping" in clipped.reasons
    assert clipped.metrics["clip_pct"] > 0.1

    hissy = sp.screen("dial_turn", model_take(dial, floor_db=-34.0), RATE)
    assert "noise" in hissy.reasons
    assert "clipping" not in hissy.reasons

    # The model stopped while the dial was still ringing.
    cut_short = sp.screen("dial_turn", model_take(dial, seconds=0.04, at=0.01), RATE)
    assert "truncated" in cut_short.reasons


def foley_take(name, rate, channels):
    rng = np.random.default_rng(7)
    raw = foley.ambience(rng, seconds=20) if name == "ambience" else foley.SOUNDS[name](rng)
    take = model_take(0.3 * foley.peak_normal(raw), seconds=len(raw) / RATE + 0.6, at=0.1)
    return as_model_output(take, rate, channels)


def peaky_click(name, rate, channels):
    """A bare brass click, 4-5 dB peakier than a loud target allows under the ceiling: limiting must make up for it."""
    click = foley.impact(np.random.default_rng(3), "brassS", damp=0.3)
    assert foley.true_peak_db(click) - foley.loudness(click) > 20
    return as_model_output(model_take(0.4 * click), rate, channels)


CASES = ([(name, rate, ch, foley_take) for name in sp.SOUNDS for rate, ch in [(44100, 2), (16000, 1)]]
         + [("unlock", 44100, 2, peaky_click), ("solve", 16000, 1, peaky_click)])


@pytest.mark.parametrize("name,rate,channels,make", CASES,
                         ids=[f"{c[0]}-{c[1]}-{c[3].__name__}" for c in CASES])
def test_masters_hit_targets(name, rate, channels, make):
    y = sp.master_candidate(name, make(name, rate, channels), rate)
    assert y.ndim == 1 and np.isfinite(y).all()
    assert abs(foley.loudness(y) - foley.MASTER[name]["lufs"]) <= 1.0
    assert foley.true_peak_db(y) <= foley.CEILING_DBTP + 1e-9


def test_ambience_loops_without_click():
    rng = np.random.default_rng(5)
    seconds = 12.0
    edge = int(sp.LOOP_EDGE_S * RATE)                      # the model's own fade at each end is cut first
    n = int((seconds + sp.LOOP_OVERLAP_S) * RATE) + 2 * edge
    t = np.arange(n) / RATE
    bed = signal.lfilter([1.0], [1.0, -0.995], rng.standard_normal(n))
    bed = 0.3 * bed / np.abs(bed).max() + 0.2 * np.sin(2 * np.pi * 61.3 * t) + 0.25 * t / t[-1]

    y = sp.master_candidate("ambience", bed, RATE)
    assert len(y) == int(round(seconds * RATE))
    steps = np.abs(np.diff(y))
    seam = abs(y[0] - y[-1])
    assert seam <= np.percentile(steps, 99.9)

    # The same span looped by plain cutting, mastered the same way, does click: the test can tell.
    cut = sp.master_loop(bed[edge:edge + len(y)])
    assert abs(cut[0] - cut[-1]) > 10 * np.percentile(np.abs(np.diff(cut)), 99.9)

    # No dip or bump in level across the seam: the 0.5 s around it sits with the rest of the loop.
    w = int(0.25 * RATE)
    around = np.concatenate([y[-w:], y[:w]])
    assert abs(20 * np.log10(np.sqrt(np.mean(around ** 2)) / np.sqrt(np.mean(y ** 2)))) < 3.0
    assert abs(foley.loudness(y) - foley.MASTER["ambience"]["lufs"]) <= 1.0


def test_reel_plays_every_clip_at_its_target():
    """A listener picks the louder take, so in the reel every clip, the shipped A included, plays on its target."""
    rng = np.random.default_rng(11)

    def at(name, offset_db, raw=None):
        raw = foley.SOUNDS[name](rng) if raw is None else raw
        return name, foley.master(name, raw) * 10 ** (offset_db / 20)

    clips = [at("clock_tick", -5.5),          # quieter than its target, as the shipped clock tick is
             at("clock_tick", 0.0),
             at("solve", +3.0),                # louder, as the shipped solve is
             at("safe_open", -3.5),            # needs gain up to near the ceiling
             at("ambience", -2.0, foley.ambience(rng, seconds=20))]
    audio, spans, gains = sp.reel_audio(clips)

    assert len(spans) == len(clips) == len(gains)
    for (name, y), (s, e), gain in zip(clips, spans, gains):
        assert abs(foley.loudness(audio[s:e]) - foley.MASTER[name]["lufs"]) <= 1.0, (name, gain)
    assert spans[-1][1] - spans[-1][0] == int(sp.REEL_AMBIENCE_S * RATE)
    for (_, e), (s, _) in zip(spans, spans[1:]):
        assert e < s and not audio[e:s].any()             # the gaps stay silent: the spans are where the clips are
    assert np.abs(audio).max() < 1.0

    # Matching that would clip is refused, not written: a bare spike would need about +30 dB.
    spike = np.zeros(RATE)
    spike[100] = 0.5
    with pytest.raises(ValueError):
        sp.reel_audio([("solve", spike)])


def write_out_to(tmp_path, monkeypatch):
    monkeypatch.setattr(sp, "OUT", str(tmp_path / "out"))
    monkeypatch.setattr(sp, "CANDIDATES", str(tmp_path / "out" / "candidates"))


def fake_soundbox(tmp_path, monkeypatch):
    """An install dir holding the two files the pass runs, so only the render itself is left to fail."""
    root = tmp_path / "soundbox"
    for f in ("node_modules/.bin/tsx", "server/src/cli.ts"):
        (root / f).parent.mkdir(parents=True, exist_ok=True)
        (root / f).write_text("")
    monkeypatch.setattr(sp, "SOUNDBOX_DIR", str(root))


@pytest.mark.parametrize("failure", [subprocess.TimeoutExpired(["tsx"], 900),
                                     FileNotFoundError(2, "No such file or directory", "tsx")],
                         ids=["timeout", "missing-binary"])
def test_render_failures_are_recorded_not_raised(tmp_path, monkeypatch, failure):
    """A hung or missing renderer costs its take, not the hour-long pass: the error goes into takes.json."""
    write_out_to(tmp_path, monkeypatch)
    fake_soundbox(tmp_path, monkeypatch)
    calls = []

    def fail(cmd, timeout):
        calls.append(cmd)
        raise failure
    monkeypatch.setattr(sp, "run_cli", fail)

    sp.generate(["ui_click"])

    with open(tmp_path / "out" / "candidates" / "ui_click" / "takes.json", encoding="utf-8") as f:
        book = json.load(f)
    assert len(calls) == 6 and sorted(book) == ["C1", "C2", "C3", "D1", "D2", "D3"]
    assert all(type(failure).__name__ in entry["error"] for entry in book.values())
    result = sp.screen_sound("ui_click")                    # and the screen rejects them as failed renders
    assert [t["reasons"] for r in result.values() for t in r["takes"]] == [["render failed"]] * 6


def test_a_timed_out_render_leaves_nothing_running(tmp_path, monkeypatch):
    """tsx starts node, which starts audio.cpp. A timeout must stop all of them, or the take recorded as failed
    keeps rendering next to the next one. A shell waiting on a child stands in for that chain."""
    monkeypatch.setattr(sp, "SOUNDBOX_DIR", str(tmp_path))
    marker = "sleep 23.17"

    def running():
        return subprocess.run(["pgrep", "-f", marker], capture_output=True).returncode == 0

    with pytest.raises(subprocess.TimeoutExpired):
        sp.run_cli(["/bin/sh", "-c", f"{marker} & wait"], timeout=0.5)
    deadline = time.time() + 2.0
    while running() and time.time() < deadline:
        time.sleep(0.05)
    assert not running()


def test_generate_needs_soundbox_only_when_it_renders(tmp_path, monkeypatch):
    write_out_to(tmp_path, monkeypatch)
    missing = tmp_path / "no-soundbox-here"
    monkeypatch.setattr(sp, "SOUNDBOX_DIR", str(missing))
    with pytest.raises(SystemExit) as stop:
        sp.generate(["ui_click"])
    assert str(missing) in str(stop.value) and "SOUNDBOX_DIR" in str(stop.value)
    assert not (tmp_path / "out" / "candidates" / "ui_click" / "takes.json").exists()

    # Every take already rendered with today's prompt and seed: nothing to run, so no soundbox needed.
    spec, book = sp.SOUNDS["ui_click"], {}
    for label, model in sp.MODELS.items():
        for k, seed in enumerate(sp.TAKE_SEEDS):
            path = sp.take_path("ui_click", label, k)
            os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, "wb").close()
            book[f"{label}{k + 1}"] = {"label": label, "source": model.source, "model_id": model.model_id,
                                       "prompt": spec.prompt, "seed": seed, "gen_s": spec.gen_seconds(label),
                                       "error": None}
    sp.save_json(os.path.join(sp.CANDIDATES, "ui_click", "takes.json"), book)
    sp.generate(["ui_click"])


def test_screen_rejects_missing_and_unreadable_takes(tmp_path, monkeypatch):
    """takes.json says these rendered, but one file is gone and one is cut off mid-header: rejected, not fatal."""
    write_out_to(tmp_path, monkeypatch)
    book = {f"C{k + 1}": {"label": "C", "source": "stable-audio-3-sfx", "model_id": "audiocpp-stable-audio-3-sfx",
                          "prompt": "a brass dial", "seed": seed, "gen_s": 1.0, "error": None}
            for k, seed in enumerate(sp.TAKE_SEEDS)}
    sp.save_json(os.path.join(sp.CANDIDATES, "dial_turn", "takes.json"), book)
    os.makedirs(os.path.dirname(sp.take_path("dial_turn", "C", 0)), exist_ok=True)
    dial = 0.5 * foley.peak_normal(foley.dial_turn(np.random.default_rng(1)))
    foley.write(sp.take_path("dial_turn", "C", 0), model_take(dial))
    with open(sp.take_path("dial_turn", "C", 2), "wb") as f:
        f.write(b"RIFF\x24\x00\x00\x00WAVEfmt ")

    result = sp.screen_sound("dial_turn")

    assert {t["take"]: t["reasons"] for t in result["C"]["takes"]} == \
        {"C1": [], "C2": ["render failed"], "C3": ["unreadable"]}
    assert result["C"]["keep"] == "C1"
    assert result["D"] == {"takes": [], "keep": None}
