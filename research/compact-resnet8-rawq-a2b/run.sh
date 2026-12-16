#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
cut="$(cd -- "$(dirname -- "$0")" && pwd)"
(cd "$cut"; sha256sum -c SHA256SUMS)
(cd inputs; sha256sum -c "$cut/INPUT_SHA256SUMS")
cmp "$cut/tb.sv" tb.sv
cmp "$cut/audit.py" audit.py
test "$(sha256sum r4_control_a2b.sv | cut -d' ' -f1)" = 5e8416a9c3885b90524e39859efaf71f6a1df1c76bc811d00cc81d675216bda7
test ! -e logical.log
iverilog -g2012 -Wall -s tb -o logical.vvp tb.sv r4_control_a2b.sv \
  inputs/src/r4_control.sv inputs/src/r4_writer.sv inputs/cut/r4_issuer_a2.sv \
  inputs/cut/r4_fabric_a2.sv inputs/src/sram_logical.sv >compile.log 2>&1
timeout 40 vvp logical.vvp >logical.log 2>&1
grep -Fx 'A2B_NARROW_CONTROLLER_PASS' logical.log
python3 -B audit.py > observed.json
cmp "$cut/results.json" observed.json
