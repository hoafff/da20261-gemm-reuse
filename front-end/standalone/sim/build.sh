#!/usr/bin/env bash
set -eu -o pipefail
here=$(cd "$(dirname "$0")"/.. && pwd)
mkdir -p "$1"
out=$(cd "$1" && pwd)
cd "$here"/..
python3 standalone/stage.py "$out/gen"
python3 standalone/image.py "$out"
flags=()
if [ "${BLACK_BOX:-0}" = 1 ]; then flags+=(-DBOOT_BLACK_BOX); fi
verilator --binary --timing --assert -j "${JOBS:-3}" --top-module tb_pins \
  -Wno-fatal -Wno-WIDTHEXPAND -Wno-WIDTHTRUNC -Wno-TIMESCALEMOD \
  -MAKEFLAGS 'VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=' \
  --Mdir "$out/obj" --timescale 1ns/1ps -Istandalone/sim standalone/sim/vendor_fix.vlt \
  -DR4_MACRO_SIM "${flags[@]}" -f rtl/compact.f \
  ../vendor/sky130-sram/sram22/sram22_128x32m4w8.v \
  ../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v \
  "$out/gen/r4_boot_fabric.sv" "$out/gen/r4_boot_soc.sv" \
  standalone/rtl/r4_serial_boot.sv standalone/rtl/r4_standalone.sv \
  standalone/sim/tb_pins.sv >"$out/build.log" 2>&1
