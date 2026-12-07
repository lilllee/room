#!/usr/bin/env bash
# Build one room prop in headless Blender from tools/blender/props/<id>.py.
#   tools/blender/run.sh <id> [build] [check] [export] [render]     (no action: build check)
#   build    always runs first; the scene is saved to tools/blender/out/<id>/<id>.blend
#   check    prints one line per self-check problem; any problem skips export and exits 1
#   export   writes Assets/Game/Art/Models/<id>.fbx, or $KIT_EXPORT_DIR/<id>.fbx when set
#   render   writes tools/blender/out/<id>/{front,three_quarter,close}.png
# --factory-startup keeps the user's Blender preferences and add-ons out of the build.
set -uo pipefail
BLENDER="${BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
HERE="$(cd "$(dirname "$0")" && pwd)"
id="${1:?usage: tools/blender/run.sh <id> [build] [check] [export] [render]}"
shift
exec "$BLENDER" -b --factory-startup --python-exit-code 1 --python "$HERE/kit/runner.py" -- "$id" "$@"
