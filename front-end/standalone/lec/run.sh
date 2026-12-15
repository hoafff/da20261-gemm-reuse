#!/usr/bin/env bash
# Give a *new* output directory and, optionally, --tech <sky130 directory>.
# Standalone synthesis invoked from the attached checkout; no stale checkpoints.
set -eu -o pipefail
here=$(cd "$(dirname "$0")" && pwd)
python3 -B "$here/../mapping.py" "$@"
cd "$1/r4_standalone"
cmp <(head -n 5 mapping.ys) <(head -n 5 "$here/early.ys")
for step in early gold gate; do
  cp "$here/$step.ys" .
  yosys -Q -T -q -l "$step.log" "$step.ys"
done
python3 -Bu "$here/cut.py" | tee cut.log
python3 -Bu "$here/negative.py" | tee negative.log
python3 -Bu "$here/split.py" | tee split.log
