#!/usr/bin/env bash
set -euo pipefail
if [[ $# != 1 || -e "$1" ]]; then echo 'usage: bash run.sh NEW_OUTPUT_DIR' >&2; exit 2; fi
mkdir -p "$1"
out=$(cd "$1" && pwd)
here=$(cd "$(dirname "$0")" && pwd)
cd "$here/../.."
(cd standalone && sha256sum -c SHA256SUMS >"$out/source.log")
python3 -B standalone/stage.py "$out/gen"
python3 -B standalone/image.py "$out"
verilator -Wall --lint-only "$here/kiwi_host.sv"
common=(-DR4_MACRO_SIM ../vendor/sky130-sram/sram22/sram22_128x32m4w8.v
        "$out/gen/r4_boot_fabric.sv" "$out/gen/r4_boot_soc.sv"
        standalone/rtl/r4_serial_boot.sv standalone/rtl/r4_standalone.sv
        "$here/kiwi_host.sv" "$here/tb_kiwi.sv")
verilator --binary --timing --assert -j "${JOBS:-3}" --top-module tb_kiwi \
  -Wno-fatal -Wno-WIDTHEXPAND -Wno-WIDTHTRUNC -Wno-TIMESCALEMOD \
  -MAKEFLAGS 'VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=' \
  --Mdir "$out/obj" --timescale 1ns/1ps -Istandalone/sim standalone/sim/vendor_fix.vlt \
  -f rtl/compact.f ../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v \
  "${common[@]}" >"$out/build.log" 2>&1
python3 -B standalone/sim/ico.py "$out"
iverilog -g2012 -s tb_kiwi -Istandalone/sim -o "$out/kiwi.iv" -f "$out/temp.f" \
    "$out/openram.v" "${common[@]}" >"$out/iverilog.log" 2>&1
cd "$out"
verilator --version > versions.txt
iverilog -V 2>&1 | sed -n '1p' >> versions.txt
yosys -V >> versions.txt
for demo in 0 1; do
    yosys -Q -p "read_verilog -sv \"$here/kiwi_host.sv\"; chparam -set DEMO $demo kiwi_host; synth_gowin -family gw2a -top kiwi_host; check -assert; write_json mapped$demo.json; stat" >"synth$demo.log" 2>&1
done
for demo in 0 1; do
    timeout 120 ./obj/Vtb_kiwi +DEMO=$demo +CASE=0 >"d$demo-c0.log"
    grep '^HOST ' "d$demo-c0.log"
done
for demo in 0 1; do
    timeout 240 vvp kiwi.iv +DEMO=$demo +CASE=0 >"four$demo.log"
    grep '^HOST ' "four$demo.log"
done
for j in {1..13}; do
    timeout 120 ./obj/Vtb_kiwi +DEMO=1 +CASE=$j >"d1-c$j.log"
    grep '^HOST ' "d1-c$j.log"
done
python3 -B "$here/check.py" "$out" | tee summary.txt
