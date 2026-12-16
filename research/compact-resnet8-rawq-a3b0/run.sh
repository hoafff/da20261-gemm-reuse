#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C TMPDIR="$PWD/tmp"
cut="$(cd -- "$(dirname -- "$0")" && pwd)"
(cd "$cut"; sha256sum -c SHA256SUMS)
sha256sum -c "$cut/RTL_SHA256SUMS"
sha256sum -c "$cut/IMAGE_SHA256SUMS"
for x in cpu.f capsule.sv firmware.py audit.py; do cmp "$cut/$x" "$x"; done
test ! -e off.log && test ! -e on.log
mkdir -p tmp
timeout 160 verilator --binary --timing --assert -Wno-fatal -j 4 --top-module tb --Mdir obj \
  -f cpu.f src/r4_control_a2b.sv capsule.sv >compile.log 2>&1
for arm in off on; do
 timeout 30 ./obj/Vtb +arm="$arm" +verilator+seed+73 > "$arm.log" 2>&1
 grep -q '^PASS ' "$arm.log"
done
python3 -B audit.py > observed.json
cmp "$cut/results.json" observed.json
