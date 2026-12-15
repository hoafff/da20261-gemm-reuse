#!/usr/bin/env bash
set -eu -o pipefail
here=$(cd "$(dirname "$0")"/.. && pwd)
mkdir -p "$1"
out=$(cd "$1" && pwd)
cd "$here"/..
python3 standalone/stage.py "$out/gen"
python3 standalone/image.py "$out"
python3 standalone/sim/ico.py "$out"
iverilog -g2012 -s tb_pins -DR4_MACRO_SIM -Istandalone/sim -o "$out/pins.iv" -f "$out/temp.f" \
   ../vendor/sky130-sram/sram22/sram22_128x32m4w8.v "$out/openram.v" \
   "$out"/gen/*.sv standalone/rtl/*.sv standalone/sim/tb_pins.sv >"$out/build.log" 2>&1
cd "$out"
for j in 0 1; do
    timeout 120 vvp pins.iv +TX=demo$j.mem +CASE=0 > "demo$j-case0.log"
    tail -6 "demo$j-case0.log"
done
