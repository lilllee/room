#!/usr/bin/env bash
# Batch-mode wrapper for the Unity editor.
#   tools/unity.sh test <EditMode|PlayMode> [filter]
#   tools/unity.sh run <Namespace.Class.Method> [extra editor args]
#   tools/unity.sh build <mac|win>      builds, then checks the player with tools/smoke_player.sh
set -uo pipefail

UNITY="${UNITY:-/Applications/Unity/Hub/Editor/6000.6.12f1/Unity.app/Contents/MacOS/Unity}"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LOGS="$ROOT/Logs"
mkdir -p "$LOGS"

cmd="${1:-}"; shift || true

case "$cmd" in
  test)
    platform="${1:?platform: EditMode or PlayMode}"
    filter="${2:-}"
    results="$LOGS/$platform-results.xml"
    rm -f "$results"
    args=(-batchmode -projectPath "$ROOT" -runTests -testPlatform "$platform"
          -testResults "$results" -logFile "$LOGS/$platform.log")
    [ -n "$filter" ] && args+=(-testFilter "$filter")
    "$UNITY" "${args[@]}"
    rc=$?
    if [ ! -f "$results" ]; then
      echo "No test results (exit $rc). Compile errors:"
      grep -E "error CS[0-9]+" "$LOGS/$platform.log" | sort -u | head -20
      exit 1
    fi
    summary=$(grep -m1 -o '<test-run[^>]*>' "$results")
    attr() { printf '%s' "$summary" | sed -n "s/.* $1=\"\([^\"]*\)\".*/\1/p"; }
    python3 - "$results" <<'PY'
import sys, xml.etree.ElementTree as ET
for case in ET.parse(sys.argv[1]).iter("test-case"):
    if case.get("result") == "Failed":
        message = case.findtext("failure/message") or ""
        print("FAILED:", case.get("fullname"))
        print("  " + message.strip().splitlines()[0][:300] if message.strip() else "")
PY
    echo "Passed: $(attr passed) Failed: $(attr failed) Skipped: $(attr skipped) Total: $(attr total)"
    [ "$(attr failed)" = "0" ] && [ "$rc" -eq 0 ]
    ;;
  run)
    method="${1:?method}"; shift
    log="$LOGS/run-${method##*.}.log"
    "$UNITY" -batchmode -quit -projectPath "$ROOT" -executeMethod "$method" -logFile "$log" "$@"
    rc=$?
    if [ $rc -ne 0 ]; then
      echo "FAILED ($rc): $method"
      grep -E "error CS[0-9]+|Exception|Error:" "$log" | sort -u | head -30
    else
      echo "OK: $method"
    fi
    exit $rc
    ;;
  build)
    target="${1:?mac or win}"
    # Start the editor on the target platform: Addressables resolve their paths from the active target.
    case "$target" in
      mac) "$0" run Workshop.EditorTools.BuildScript.BuildMac -buildTarget OSXUniversal ;;
      win) "$0" run Workshop.EditorTools.BuildScript.BuildWindows -buildTarget Win64 ;;
      *) echo "unknown target: $target"; exit 2 ;;
    esac || exit $?
    exec "$ROOT/tools/smoke_player.sh" "$target"
    ;;
  *)
    echo "usage: tools/unity.sh test <EditMode|PlayMode> [filter] | run <Method> | build <mac|win>"
    exit 2
    ;;
esac
