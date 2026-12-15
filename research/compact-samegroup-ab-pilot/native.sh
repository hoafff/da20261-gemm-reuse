#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")"; pwd)
repo=$(cd "$1"; pwd)
out=$(realpath -m "$2")
mkdir "$out"
test "$(sha256sum "$here/r4_core_candidate.sv" | cut -d' ' -f1)" = 295a59db4da2d558dddbd6c84e9bdc1cb62879c8d5182be25344dc0b60fe8897
cd "$repo/front-end"
sed "s|rtl/compact/r4_core.sv|$here/r4_core_candidate.sv|" rtl/compact.f > "$out/compact.f"
for name in overlap serial legacy; do
  profile=()
  if [[ "$name" == serial ]]; then profile+=(-GTEST_OVERLAP=0); fi
  if [[ "$name" == legacy ]]; then profile+=(-GTEST_A_ONLY=0); fi
  verilator --binary --timing --assert -j 3 "${profile[@]}" --top-module tb_native \
    -Wno-fatal -Wno-WIDTHEXPAND -Wno-WIDTHTRUNC -Wno-TIMESCALEMOD \
    -MAKEFLAGS 'VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=' \
    --Mdir "$out/$name" -DR4_MACRO_SIM -f "$out/compact.f" \
    ../vendor/sky130-sram/sram22/sram22_128x32m4w8.v \
    ../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v \
    "$here/tb_native.sv" >"$out/$name-build.log" 2>&1
  timeout 30 "$out/$name/Vtb_native" >"$out/$name.log" 2>&1
  grep -E '^(SCALAR_PASS|NATIVE_PASS)' "$out/$name.log"
done

