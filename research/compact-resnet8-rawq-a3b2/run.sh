#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C TMPDIR="$PWD/tmp"
ulimit -c 0
cut="$(cd -- "$(dirname -- "$0")" && pwd)"
tool="$(printenv VERILATOR || echo verilator)"
"$tool" --version | grep -F 'v5.054-621-gdca5d296d'
g++ --version | grep -F '14.2.0'
(cd "$cut"; sha256sum -c SHA256SUMS)
sha256sum -c STAGE_SHA256SUMS
test ! -e first/first.log && test ! -e run.log
mkdir -p tmp
build() {
 local tb="$1" obj="$2" log="$3"
 timeout 160 "$tool" --binary --timing --assert -Wno-fatal -j 4 --top-module rearm_tb --Mdir "$obj" -Isrc \
   -f cpu.f "$tb" a3b1_soc.sv a3b1_datapath.sv src/r4_control_a2b.sv src/r4_reader.sv src/r4_core.sv \
   src/r4_writer.sv src/r4_dot4.sv src/r4_operand_sram.sv src/rv_fifo.sv src/serial-rshift.sv src/rawq_reduce.sv \
   src/a0_fork.sv src/r4_fabric_a2.sv src/r4_issuer_a2.sv src/sram_logical.sv > "$log" 2>&1
}
build first/rearm_tb.sv first/obj first/build.log
if timeout 55 ./first/obj/Vrearm_tb +verilator+seed+73 > first/first.log 2>&1; then
 echo 'Expected original passive END_ACCOUNTING stop' >&2; exit 1
fi
grep -F 'Assertion failed in rearm_tb: END_ACCOUNTING' first/first.log
python3 -B audit.py first/first.log --terminal-observer-stop > first-observed.json
build rearm_tb.sv obj build.log
timeout 55 ./obj/Vrearm_tb +verilator+seed+73 > run.log 2>&1
grep -q '^A3B2_REARM_PASS ' run.log
python3 -B audit.py > observed.json
cmp "$cut/results.json" observed.json
python3 -B - "$cut" <<'PY'
import json,sys
from pathlib import Path
from hashlib import sha256
def load(path):return json.loads(Path(path).read_bytes())
cut=Path(sys.argv[1])
a=load("first-observed.json"); b=load(cut/"first-results.json")
a.pop("source");b.pop("source")
assert a==b
def trace(p):
    return [r for r in Path(p).read_text().splitlines() if r.startswith("E2_") and not r.startswith("E2_RAM ")]
first=trace("first/first.log")
assert first==trace("run.log")
metadata=load(cut/"comparison.json")
assert len(first)==metadata["pre_dump_event_lines"]
assert sha256(("\n".join(first)+"\n").encode()).hexdigest()==metadata["common_trace_sha256"]
PY
