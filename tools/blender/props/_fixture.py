"""Test fixture for Unity's model import (Assets/Game/Tests/EditMode/PropModelsTests.cs), not a room prop.

    tools/blender/run.sh _fixture build check export

writes Assets/Game/Tests/Fixtures/fixture_prop.fbx (KIT_EXPORT_DIR overrides the folder; the default is never
Art/Models). props.json has no entry for the fixture, so check() runs the kit check against SPEC below, the way
tools/blender/tests/test_kit.py registers its synthetic props.

Contents (Blender frame; PropModelsTests asserts the same numbers in the Unity frame, x right, y up, z toward the
wall):
    body            0.3 x 0.2 x 0.2 m walnut box with a brass plate on its front: one object, two material slots
    Lid             part hinged on the back top edge (pivot Unity (0, 0.2, 0)), a dark walnut board
    Knob            part nested in Lid (pivot Unity (0, 0.22, -0.15), local (0, 0.02, -0.15)), turned 30 degrees
                    about Blender Z (Unity -30 about Y): the brass `knob_cap`, 0.024 wide and 0.012 tall
    Lamp            part on the front (pivot Unity (0.1, 0.15, -0.2)) tipped down 15 degrees about Blender X (Unity
                    -15 about X): a brass socket and the `bulb` object
    COL_body_left   under the root, Unity centre (-0.075, 0.1, -0.1), size (0.15, 0.2, 0.2)
    COL_body_right  under the root, Unity centre (0.075, 0.1, -0.1), size (0.15, 0.2, 0.2)
    COL_Lid         under Lid, Unity centre (0, 0.21, -0.1), size (0.3, 0.02, 0.2)
    COL_Knob        under Knob around the cap: Unity centre (0, 0.226, -0.15), size (0.024, 0.012, 0.024)
    COL_Lamp        under Lamp, 0.02 in front of its pivot before the tip, size (0.04, 0.04, 0.04)
"""
import math
import os

import bpy

import kit

ID = "fixture_prop"
FIXTURES_DIR = os.path.join(kit.REPO, "Assets", "Game", "Tests", "Fixtures")

# Shaped like a props.json entry (Unity frame).
SPEC = {
    ID: {
        "size": [0.3, 0.232, 0.2367], "center": [0, 0.116, -0.1183], "small": True,
        "parts": {
            "Lid": {"pivot": [0, 0.2, 0], "euler": [0, 0, 0], "size": [0.3, 0.02, 0.2], "center": [0, 0.21, -0.1]},
            "Knob": {"pivot": [0, 0.22, -0.15], "euler": [0, -30, 0], "size": [0.024, 0.012, 0.024],
                     "center": [0, 0.226, -0.15]},
            "Lamp": {"pivot": [0.1, 0.15, -0.2], "euler": [-15, 0, 0], "size": [0.03, 0.03, 0.035],
                     "center": [0.1, 0.1455, -0.2169]},
        },
        "anchors": {}, "lights": [],
    },
}


def build():
    kit.root(ID)
    body = kit.box("body", (0.3, 0.2, 0.2), (0, -0.1, 0.1), mat="walnut")
    plate = kit.box("plate", (0.1, 0.004, 0.04), (0, -0.202, 0.1), bevel=0.0005, mat="brass")
    kit.join("body", [body, plate])

    cap = kit.cyl("knob_cap", 0.012, 0.012, (0, -0.15, 0.226), mat="brass")
    kit.part("Knob", [cap], (0, -0.15, 0.22))
    kit.col("Knob", (0.024, 0.024, 0.012), (0, -0.15, 0.226), parent="Knob")
    board = kit.box("lid_board", (0.3, 0.2, 0.02), (0, -0.1, 0.21), mat="dark_walnut")
    kit.part("Lid", [board, "Knob"], (0, 0, 0.2))

    socket = kit.cyl("socket", 0.015, 0.02, (0.1, -0.21, 0.15), axis="Y", mat="brass")
    bulb = kit.cyl("bulb", 0.012, 0.02, (0.1, -0.225, 0.15), axis="Y", mat="bulb")
    kit.part("Lamp", [socket, bulb], (0.1, -0.2, 0.15))

    kit.col("body_left", (0.15, 0.2, 0.2), (-0.075, -0.1, 0.1))
    kit.col("body_right", (0.15, 0.2, 0.2), (0.075, -0.1, 0.1))
    kit.col("Lid", (0.3, 0.2, 0.02), (0, -0.1, 0.21), parent="Lid")
    kit.col("Lamp", (0.04, 0.04, 0.04), (0.1, -0.22, 0.15), parent="Lamp")

    # Rest rotations, turning each part's meshes and COL_ box about its pivot.
    bpy.data.objects["Knob"].rotation_euler = (0, 0, math.radians(30))
    bpy.data.objects["Lamp"].rotation_euler = (math.radians(15), 0, 0)


def check():
    return kit.check(ID, spec=SPEC)


def export():
    return kit.export(ID, out_dir=os.environ.get("KIT_EXPORT_DIR") or FIXTURES_DIR)


def render():
    return kit.render(ID)
