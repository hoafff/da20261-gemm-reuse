#!/bin/bash
set -euo pipefail
export LC_ALL=C
pkg="$(cd -- "$(dirname -- "$0")" && pwd -P)"
if [[ $# != 2 ]]; then echo "usage: bash run.sh REPO NEW_OUTPUT_DIR" >&2; exit 2; fi
python3 -B "$pkg/stage.py" "$1" "$2"
cd -- "$2"
export TMPDIR="$PWD/tmp"
iverilog -V > tool-iverilog.txt 2>&1
vvp -V > tool-vvp.txt 2>&1
for log in tool-iverilog.txt tool-vvp.txt; do
    head -n1 "$log" | grep -Fq '14.0 (devel) (s20260301-1560-gfee03c0c0-dirty)'
done
ff=(-g2012 -Wall -s a1_tb)
src=(tb.sv src/r4_issuer.sv src/r4_fabric.sv)
iverilog "${ff[@]}" -o run-logical.vvp "${src[@]}" src/sram_logical.sv > compile-logical.log 2>&1
timeout 10 vvp run-logical.vvp > run-logical.log 2>&1

# Deliberately preserve elaboration failure from the original macro as evidence.
macro=(-DR4_MACRO_SIM -DA1_MACRO)
rc=0
iverilog "${ff[@]}" -o original-macro.vvp "${src[@]}" src/sram_macro.sv "${macro[@]}" src/openram.v > compile-macro.log 2>&1 || rc=$?
[[ $rc -eq 32 && $(grep -c 'error:' compile-macro.log) -eq 32 ]]
python3 -B "$pkg/macro_adapter.py" > macro_adapter_out.txt
grep -Fq 'de2d76b7f3d6b7079249569c7eed9b8a2c033bfe11431edcd0d70a31ed914c46' macro_adapter_out.txt
iverilog "${ff[@]}" -o run-macro.vvp "${src[@]}" src/sram_macro.sv "${macro[@]}" openram_icarus_decl.v > compile-macro-adapter.log 2>&1
timeout 10 vvp run-macro.vvp > run-macro.log 2>&1

python3 -B "$pkg/check.py" logical run-logical.log > result-logical.json
python3 -B "$pkg/check.py" macro run-macro.log > result-macro.json
python3 -B "$pkg/normalize.py" "$PWD"
# Negative controls call check.py; make its exact input locally accessible.
cp -- "$pkg/check.py" check.py
python3 -B "$pkg/negative.py"
