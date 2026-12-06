"""run.sh's entry point inside Blender: build one prop script, then check / export / render it.

    Blender -b --factory-startup --python tools/blender/kit/runner.py -- <id> [build] [check] [export] [render]

tools/blender/props/<id>.py must define build(); it may define check(), export() or render() to replace the kit's
default for that action (e.g. render() with interior shots for room_shell). Every run starts from an empty
scene, so build always runs first; the built scene is saved to tools/blender/out/<id>/<id>.blend. A failing
check prints one line per problem, skips export and makes the exit code 1. KIT_EXPORT_DIR overrides the FBX
folder (default Assets/Game/Art/Models); KIT_PROPS_DIR the script folder (default tools/blender/props).
"""
import importlib.util
import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))

import kit  # noqa: E402

ACTIONS = ("build", "check", "export", "render")
PROPS_DIR = os.environ.get("KIT_PROPS_DIR") or os.path.join(kit.BLENDER_DIR, "props")


def load(prop_id):
    path = os.path.join(PROPS_DIR, prop_id + ".py")
    if not os.path.exists(path):
        raise SystemExit(f"run.sh: no prop script {path}")
    module_spec = importlib.util.spec_from_file_location("prop_" + prop_id, path)
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    if not hasattr(module, "build"):
        raise SystemExit(f"run.sh: {path} defines no build()")
    return module


def main(argv):
    if not argv:
        raise SystemExit("usage: tools/blender/run.sh <id> [build] [check] [export] [render]")
    prop_id, actions = argv[0], argv[1:] or ["build", "check"]
    unknown = [a for a in actions if a not in ACTIONS]
    if unknown:
        raise SystemExit(f"run.sh: unknown action(s) {', '.join(unknown)}; use {', '.join(ACTIONS)}")
    module = load(prop_id)
    kit.reset(prop_id)
    module.build()
    out = os.path.join(kit.OUT_DIR, prop_id)
    os.makedirs(out, exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, prop_id + ".blend"), copy=True)
    print(f"built {prop_id}")

    failed = False
    for action in actions:
        if action == "check":
            problems = module.check() if hasattr(module, "check") else kit.check(prop_id)
            for p in problems:
                print(f"CHECK {prop_id}: {p}")
            print(f"check {prop_id}: {'FAILED, ' + str(len(problems)) + ' problem(s)' if problems else 'ok'}")
            failed = failed or bool(problems)
        elif action == "export":
            if failed:
                print(f"export {prop_id}: skipped, the check failed")
                continue
            path = module.export() if hasattr(module, "export") else \
                kit.export(prop_id, out_dir=os.environ.get("KIT_EXPORT_DIR") or None)
            print(f"exported {path}")
        elif action == "render":
            paths = module.render() if hasattr(module, "render") else kit.render(prop_id)
            for p in paths or []:
                print(f"rendered {p}")
    sys.exit(1 if failed else 0)


main(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else [])
