"""Test fixture for Unity's model import (Assets/Game/Tests/EditMode/PropModelsTests.cs), not a room prop.

    tools/blender/run.sh _fixture build check export

writes Assets/Game/Tests/Fixtures/fixture_prop.fbx (KIT_EXPORT_DIR overrides the folder; the default is never
Art/Models). props.json has no entry for the fixture, so check() runs the kit check against SPEC below, the way
tools/blender/tests/test_kit.py registers its synthetic props.

Contents (Blender frame; PropModelsTests asserts the same numbers in the Unity frame, x right, y up, z toward the
wall):
    body            0.3 x 0.2 x 0.2 m walnut box with a brass plate on its front: one object, two material slots
    Lid             part hinged on the back top edge (pivot Unity (0, 0.2, 0)), a dark walnut board
    Lamp            part on the front (pivot Unity (0.1, 0.15, -0.2)): a brass socket and the `bulb` object
    COL_body_left   under the root, Unity centre (-0.075, 0.1, -0.1), size (0.15, 0.2, 0.2)
    COL_body_right  under the root, Unity centre (0.075, 0.1, -0.1), size (0.15, 0.2, 0.2)
    COL_Lid         under Lid, Unity centre (0, 0.21, -0.1), size (0.3, 0.02, 0.2)
    COL_Lamp        under Lamp, Unity centre (0.1, 0.15, -0.22), size (0.04, 0.04, 0.04)
"""
import os

import kit

ID = "fixture_prop"
FIXTURES_DIR = os.path.join(kit.REPO, "Assets", "Game", "Tests", "Fixtures")

# Shaped like a props.json entry (Unity frame).
SPEC = {
    ID: {
        "size": [0.3, 0.22, 0.235], "center": [0, 0.11, -0.1175], "small": True,
        "parts": {
            "Lid": {"pivot": [0, 0.2, 0], "euler": [0, 0, 0], "size": [0.3, 0.02, 0.2], "center": [0, 0.21, -0.1]},
            "Lamp": {"pivot": [0.1, 0.15, -0.2], "euler": [0, 0, 0], "size": [0.03, 0.03, 0.035],
                     "center": [0.1, 0.15, -0.2175]},
        },
        "anchors": {}, "lights": [],
    },
}


def build():
    kit.root(ID)
    body = kit.box("body", (0.3, 0.2, 0.2), (0, -0.1, 0.1), mat="walnut")
    plate = kit.box("plate", (0.1, 0.004, 0.04), (0, -0.202, 0.1), bevel=0.0005, mat="brass")
    kit.join("body", [body, plate])

    board = kit.box("lid_board", (0.3, 0.2, 0.02), (0, -0.1, 0.21), mat="dark_walnut")
    kit.part("Lid", [board], (0, 0, 0.2))

    socket = kit.cyl("socket", 0.015, 0.02, (0.1, -0.21, 0.15), axis="Y", mat="brass")
    bulb = kit.cyl("bulb", 0.012, 0.02, (0.1, -0.225, 0.15), axis="Y", mat="bulb")
    kit.part("Lamp", [socket, bulb], (0.1, -0.2, 0.15))

    kit.col("body_left", (0.15, 0.2, 0.2), (-0.075, -0.1, 0.1))
    kit.col("body_right", (0.15, 0.2, 0.2), (0.075, -0.1, 0.1))
    kit.col("Lid", (0.3, 0.2, 0.02), (0, -0.1, 0.21), parent="Lid")
    kit.col("Lamp", (0.04, 0.04, 0.04), (0.1, -0.22, 0.15), parent="Lamp")


def check():
    return kit.check(ID, spec=SPEC)


def export():
    return kit.export(ID, out_dir=os.environ.get("KIT_EXPORT_DIR") or FIXTURES_DIR)


def render():
    return kit.render(ID)
