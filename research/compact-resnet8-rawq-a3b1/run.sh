#!/usr/bin/env bash
# Run only inside a fresh disposable stage, with exact historical tools.
set -euo pipefail
CUT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
export LC_ALL=C TMPDIR="$PWD/tmp"
VERILATOR="${VERILATOR:-verilator}"
test "$("$VERILATOR" --version)" = "Verilator 5.055 devel rev v5.054-621-gdca5d296d (mod)"
test "$(g++ -dumpfullversion)" = "14.2.0"
sha256sum -c STAGE_SHA256SUMS >/dev/null
for path in run.log vobj first-observer/run.log first-observer/vobj; do
  test ! -e "$path"
done
ulimit -c 0
build() {
  local slot="$1" tb="$2"
  timeout 160 "$VERILATOR" --binary --timing --assert -Wno-fatal -j 4 --top-module a3b1_tb --Mdir "${slot}vobj" -Isrc \
    -f cpu-registers.f "$tb" a3b1_soc.sv a3b1_datapath.sv src/r4_control_a2b.sv src/r4_reader.sv src/r4_core.sv src/r4_writer.sv src/r4_dot4.sv \
    src/r4_operand_sram.sv src/rv_fifo.sv src/serial-rshift.sv src/rawq_reduce.sv src/a0_fork.sv \
    src/r4_fabric_a2.sv src/r4_issuer_a2.sv src/sram_logical.sv > "${slot}build.log" 2>&1
}
build first-observer/ first-observer/a3b1_tb.sv
set +e
timeout 45 ./first-observer/vobj/Va3b1_tb +verilator+seed+73 > first-observer/run.log 2>&1
code=$?
set -e
test "$code" -ne 0 && test "$code" -ne 124 || exit 1
grep -q 'A3_P0_PHYSICAL_MASK' first-observer/run.log
grep -q '^A3_LAUNCH ' first-observer/run.log
if grep -qE '^(A3_RET |A3_COMPLETE |B1_PASS )' first-observer/run.log; then
  exit 1
fi
build "" a3b1_tb.sv
timeout 45 ./vobj/Va3b1_tb +verilator+seed+73 > run.log 2>&1
grep -q '^B1_PASS ' run.log
python3 -B audit.py > audit.json
cmp "$CUT/results.json" audit.json
