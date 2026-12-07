"""Guard: no committed FBX under Assets/ embeds an absolute path (home directory, drive letter).

Blender's FBX exporter writes texture file paths; kit.export empties the image nodes during export. Models exported
before that fix, or by hand, carry them; re-export with tools/blender/build_all.sh.
"""
import os
import re
import subprocess
import unittest

import kit

# Built from pieces so this file itself holds no such path.
FORBIDDEN = [("/" + "Users" + "/").encode(), ("/" + "home" + "/").encode(), re.compile(rb"(?<![A-Za-z0-9])[A-Za-z]:[\\/][A-Za-z0-9_ .-]{2,}[\\/][A-Za-z0-9_ .-]+")]


def committed_fbx():
    out = subprocess.run(["git", "-C", kit.REPO, "ls-files", "-z", "--", "Assets/*.fbx"],
                         capture_output=True, check=True).stdout
    return [os.path.join(kit.REPO, p) for p in out.decode().split("\0") if p]


class CommittedFbxTests(unittest.TestCase):
    def test_there_are_fbx_files_to_scan(self):
        self.assertGreater(len(committed_fbx()), 20)

    def test_no_committed_fbx_embeds_an_absolute_path(self):
        bad = []
        for path in committed_fbx():
            with open(path, "rb") as f:
                data = f.read()
            for f_ in FORBIDDEN:
                hit = f_.search(data) if hasattr(f_, "search") else (f_ in data)
                if hit:
                    bad.append(f"{os.path.relpath(path, kit.REPO)}: {f_ if isinstance(f_, bytes) else f_.pattern}")
        self.assertEqual(bad, [], "re-export with tools/blender/build_all.sh")


if __name__ == "__main__":
    unittest.main()
