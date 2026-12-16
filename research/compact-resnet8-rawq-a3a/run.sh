#!/bin/bash
set -euo pipefail
export LC_ALL=C TMPDIR="$PWD/tmp"
P="$(cd -- "$(dirname -- "$0")" && pwd -P)"
sha256sum -c STAGE_SHA256SUMS
test ! -e run.log
verilator --version | grep -Fq '5.055 devel rev v5.054-621-gdca5d296d'
g++ --version > cxx.version
grep -qm1 '14.2.0' cxx.version
timeout 160 verilator --binary --timing --assert -Wno-fatal -j 4 --top-module a3a_tb --Mdir vobj -Isrc \
  a3a_tb.sv a3a_top.sv src/r4_control_a2b.sv src/r4_reader.sv src/r4_core.sv src/r4_writer.sv src/r4_dot4.sv \
  src/r4_operand_sram.sv src/rv_fifo.sv src/serial-rshift.sv src/rawq_reduce.sv src/a0_fork.sv \
  src/r4_fabric_a2.sv src/r4_issuer_a2.sv src/sram_logical.sv > build-verilator.log 2>&1
timeout 45 ./vobj/Va3a_tb +verilator+seed+73 > run.log 2>&1
grep -q '^A3_PASS ' run.log
python3 -B audit_trace.py run.log > audit.json
cmp -s audit.json "$P/results.json"
python3 -B audit_trace.py run.log --sensitivity > sensitivity.txt
grep -q '^offline checker rejects COMPLETE at last-Q retirement$' sensitivity.txt
