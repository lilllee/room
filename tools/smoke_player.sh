#!/usr/bin/env bash
# Checks a built player before anyone plays it.
#   tools/smoke_player.sh mac   launches the macOS player headless for a few seconds and reads its log
#   tools/smoke_player.sh win   checks the Windows build's Addressables catalog (it cannot run here)
# Both fail when the Addressables content (the localization tables) belongs to another platform or is missing.
set -uo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
platform="${1:?platform: mac or win}"

case "$platform" in
  mac) data="$ROOT/Builds/mac/ClockmakersWorkshop.app/Contents/Resources/Data"; folder="StandaloneOSX"; other="StandaloneWindows64" ;;
  win) data="$ROOT/Builds/win/ClockmakersWorkshop_Data"; folder="StandaloneWindows64"; other="StandaloneOSX" ;;
  *) echo "unknown platform: $platform"; exit 2 ;;
esac

fail=0
aa="$data/StreamingAssets/aa"
if [ ! -f "$aa/catalog.bin" ]; then
  echo "FAIL: no Addressables catalog in $aa"; exit 1
fi
if strings "$aa/catalog.bin" "$aa/settings.json" | grep -q "$other"; then
  echo "FAIL: the $platform catalog points at $other content"; fail=1
fi
for f in $(ls "$aa" | grep "^Standalone"); do
  [ "$f" = "$folder" ] || { echo "FAIL: stray content folder aa/$f"; fail=1; }
done
bundles=$(ls "$aa/$folder" 2>/dev/null | grep -c "\.bundle$")
[ "$bundles" -gt 0 ] || { echo "FAIL: no bundles in aa/$folder"; fail=1; }

if [ "$platform" = "mac" ]; then
  log="$ROOT/Logs/smoke-mac-player.log"
  rm -f "$log"
  "$ROOT/Builds/mac/ClockmakersWorkshop.app/Contents/MacOS/The Clockmaker's Workshop" -batchmode -nographics -logFile "$log" >/dev/null 2>&1 &
  pid=$!
  for _ in $(seq 1 16); do
    kill -0 "$pid" 2>/dev/null || break
    sleep 0.5
  done
  if kill -0 "$pid" 2>/dev/null; then
    kill "$pid"; wait "$pid" 2>/dev/null
  else
    echo "FAIL: the player exited within 8 s"; fail=1
  fi
  errors=$(grep -E "No Locale could be selected|Exception|Unable to open archive|Failed to read data for the AssetBundle" "$log" | sort -u)
  if [ -n "$errors" ]; then
    echo "FAIL: startup errors in $log:"; echo "$errors" | head -8; fail=1
  fi
fi

[ "$fail" -eq 0 ] && echo "OK: $platform player ($bundles bundles in aa/$folder, no startup errors)"
exit "$fail"
