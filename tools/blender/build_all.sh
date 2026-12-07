#!/usr/bin/env bash
# Rebuild every room prop from a clean checkout: each tools/blender/props/<id>.py (but _fixture) through run.sh
# (build check export), at most three headless Blenders at once.
#   tools/blender/build_all.sh [id ...]          no ids: every prop script
#   KIT_EXPORT_DIR=<dir> tools/blender/build_all.sh   write the FBXs there instead of Assets/Game/Art/Models
# A prop whose self-check fails exports nothing; then no further prop is started, the ones already running finish,
# and the script exits 1. Each prop's Blender output goes to tools/blender/out/<id>/build.log.
# Works with macOS's bash 3.2 (no `wait -n`): it waits for the oldest running build before starting the next.
set -o pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
JOBS=3

if [ $# -gt 0 ]; then
  ids=("$@")
else
  ids=()
  for script in "$HERE"/props/*.py; do
    id="$(basename "$script" .py)"
    case "$id" in _*) ;; *) ids+=("$id") ;; esac
  done
fi

pids=()
names=()
failed=""

finish_oldest() {
  local pid="${pids[0]}" id="${names[0]}" log="$HERE/out/${names[0]}/build.log"
  pids=("${pids[@]:1}")
  names=("${names[@]:1}")
  if wait "$pid"; then
    echo "ok      $id: $(grep -m1 '^exported' "$log")"
  else
    echo "FAILED  $id (log: $log)"
    grep -E '^CHECK|Error|Traceback' "$log" | head -20
    failed="$failed $id"
  fi
}

for id in "${ids[@]}"; do
  if [ ${#pids[@]} -ge $JOBS ]; then
    finish_oldest
  fi
  [ -n "$failed" ] && break
  mkdir -p "$HERE/out/$id"
  "$HERE/run.sh" "$id" build check export > "$HERE/out/$id/build.log" 2>&1 &
  pids+=($!)
  names+=("$id")
done
while [ ${#pids[@]} -gt 0 ]; do
  finish_oldest
done

if [ -n "$failed" ]; then
  echo "build_all: stopped; failed:$failed"
  exit 1
fi
echo "build_all: ${#ids[@]} props built, checked and exported to ${KIT_EXPORT_DIR:-Assets/Game/Art/Models}"
