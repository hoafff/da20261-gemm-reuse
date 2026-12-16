#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
vectors=$1
hash=87fea3355899034c1d10187f6323ec00caa448c8a659c93db3a1b884372b79e7
printf '%s  %s\n' "$hash" "$vectors" | sha256sum -c -
sat() {
  local f=$1 n=$2 args=$3
  timeout 70s yosys -Q -T -p "read_verilog -sv -formal rawq_reduce.sv $f; chparam -set SERIAL 1 rawq_u; prep -top rawq_u -flatten; sat -timeout 60 $args" > "$n.log" 2>&1
  grep -F 'SAT proof finished - no model found: SUCCESS!' "$n.log"
}
sat prefix.sv input '-seq 1 -verify -prove f_input_ok 1 -show-inputs'
sat prefix.sv transition '-seq 1 -verify -prove f_transition 1 -show-public'
for cfg in prefix order; do
  inv=f_order_inv
  localok=f_order_local
  if [ "$cfg" = prefix ]; then inv=f_serial_inv; localok=f_serial_local; fi
  sat "$cfg.sv" "$cfg-base" "-seq 2 -set-at 1 rst 1 -prove-skip 1 -verify -prove $inv 1 -prove $localok 1 -show-public"
  sat "$cfg.sv" "$cfg-step" "-seq 2 -set-at 1 $inv 1 -prove-skip 1 -verify -prove $inv 1 -prove $localok 1 -show-public"
done
timeout 60s python3 -B host.py > host.log
grep -Fx 'HOST_PASS n=272079 seen_upper_carry=1581367' host.log
for arm in original candidate; do
  mkdir "$arm"
  cp "$vectors" "$arm/vectors.hex"
  f=serial-finalized.sv
  bench=cadence-base.sv
  if [ "$arm" = candidate ]; then f=serial-rshift.sv; bench=cadence-v2.sv; fi
  (
    cd "$arm"
    timeout 60s iverilog -g2012 -s tb -Ptb.SERIAL=1 -o worker.vvp ../tb.sv ../rawq_reduce.sv "../$f"
    timeout 90s vvp worker.vvp > iv.log
    grep -Fx 'PASS SERIAL=1 accepted=2582 commits=638 complete_epochs=8 faults=12' iv.log
    grep -F '538060000 (1ps)' iv.log
    timeout 60s iverilog -g2012 -s cadence -Pcadence.FINALIZE=1 -o cadence.vvp "../$bench" ../rawq_reduce.sv "../$f"
    timeout 90s vvp cadence.vvp > cadence.log
    grep -Fx 'CADENCE mode=1 intra=20 cross=21 word=81 commits=2 truth=7f8089a0' cadence.log
    grep -Fx 'FINAL_PRIORITY_PASS kill_pending reset_pending held_visible_kill drained_once' cadence.log
    grep -F '4206000 (1ps)' cadence.log
  )
done
cmp original/iv.log candidate/iv.log
diff -u <(grep -v 'finish called' original/cadence.log) <(grep -v 'finish called' candidate/cadence.log)
for test in bit carry; do
  timeout 60s iverilog -g2012 -s cadence -o "mut-$test.vvp" cadence-v2.sv rawq_reduce.sv "mut-$test.sv"
  rc=0
  timeout 90s vvp "mut-$test.vvp" > "mut-$test.log" || rc=$?
  test "$rc" -eq 1
  word=7f808490
  if [ "$test" = carry ]; then word=808080a0; fi
  grep -F "NUMERIC_OR_TAG packed=$word expected=7f8089a0" "mut-$test.log"
done
