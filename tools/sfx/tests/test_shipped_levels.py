"""The sounds shipped in Assets/Game/Audio sit at their mastering targets: integrated loudness within 1 LU of
foley.MASTER[name]["lufs"] (music_box and ambience by their own entries) and true peak at or under
foley.CEILING_DBTP (-3 dBTP), measured with foley's own meters."""
import glob
import os
import sys

import pytest
from pedalboard.io import AudioFile

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import foley  # noqa: E402

SHIPPED = sorted(glob.glob(os.path.join(foley.GAME_AUDIO, "*.wav")))


def name_of(path):
    return os.path.splitext(os.path.basename(path))[0]


def test_every_mastered_sound_ships():
    assert sorted(map(name_of, SHIPPED)) == sorted(foley.MASTER)


@pytest.mark.parametrize("path", SHIPPED, ids=name_of)
def test_shipped_sound_meets_its_master_target(path):
    name = name_of(path)
    with AudioFile(path) as f:
        assert (f.samplerate, f.num_channels) == (foley.RATE, 1), "foley's meter runs on mono at foley.RATE"
    x = foley.read(path)
    lufs, peak = foley.loudness(x), foley.true_peak_db(x)
    assert abs(lufs - foley.MASTER[name]["lufs"]) <= 1.0, f"{name}: {lufs:.2f} LUFS, target {foley.MASTER[name]['lufs']}"
    assert peak <= foley.CEILING_DBTP, f"{name}: true peak {peak:.2f} dBTP"
