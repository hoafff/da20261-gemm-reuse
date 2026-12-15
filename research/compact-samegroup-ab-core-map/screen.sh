#!/usr/bin/env bash
set -euo pipefail
here=$(cd "$(dirname "$0")"; pwd)
out=$(cd "$1"; pwd)
SRAM22_LIB=$(realpath "$2")
test "$(sha256sum "$SRAM22_LIB" | cut -d' ' -f1)" = c3319b9993daf6f4ac46299e4c0ce51c697436b3fba4728aed7f0c1d8679e2e1
test "$(sta -version)" = 2.6.0
export SRAM22_LIB CORE_SCREEN="$here/screen.tcl"
for arm in reference serial overlap; do
  (
    cd "$out/$arm"
    timeout 90 sta -no_splash -no_init -threads 1 -exit "$here/screen.tcl" > sta.log 2>&1
    grep -qx CORE_SCREEN_COMPLETE sta.log
    timeout 90 sta -no_splash -no_init -threads 1 -exit "$here/census.tcl" > census.log 2>&1
    grep -qx CENSUS_COMPLETE census.log
  )
done

