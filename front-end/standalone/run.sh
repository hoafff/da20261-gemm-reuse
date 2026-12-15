#!/usr/bin/env bash
# Examples: bash front-end/standalone/run.sh /tmp/demo [archive.zip]
# BLACK_BOX=1 uses only top-level pins for both verification and stimulus.
set -eu -o pipefail
here=$(cd "$(dirname "$0")" && pwd)
mkdir -p "$1"
out=$(cd "$1" && pwd)
if [[ "$#" -gt 1 && "${BLACK_BOX:-0}" == 1 ]]; then
    echo "SDK trace comparison requires passive monitor" >&2; exit 2
fi
bash "$here/sim/build.sh" "$out"
flags=(--all-cases)
if [ "${BLACK_BOX:-0}" = 1 ]; then flags+=(--pins-only); fi
for pair in 00 10 01 02 03 04 15 06 07 19; do
    j=${pair:0:1}
    test=${pair:1:1}
    timeout 120 "$out/obj/Vtb_pins" "+TX=$out/demo$j.mem" "+CASE=$test" \
      +verilator+rand+reset+2 +verilator+seed+17 > "$out/demo$j-case$test.log"
done
if [ "$#" -gt 1 ]; then
    python3 "$here/verify.py" "$out" --sdk-image "$2"
    timeout 1200 "$out/obj/Vtb_pins" "+TX=$out/compact.mem" +CASE=0 +BOUND=30000000 \
       +verilator+rand+reset+2 +verilator+seed+73 > "$out/compact.log"
    flags+=(--sdk)
fi
python3 "$here/verify.py" "$out" "${flags[@]}" | tee "$out/checked.txt"
