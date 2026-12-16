#!/usr/bin/env bash
set -euo pipefail
export LC_ALL=C
vectors=$1
hash=87fea3355899034c1d10187f6323ec00caa448c8a659c93db3a1b884372b79e7
printf '%s  %s\n' "$hash" "$vectors" | sha256sum -c -
sat() {
  local file=$1 name=$2 args=$3
  timeout 70s yosys -Q -T -p "read_verilog -sv -formal rawq_reduce.sv $file; chparam -set SERIAL 1 rawq_u; prep -top rawq_u -flatten; sat -timeout 60 $args" > "$name.log" 2>&1
  grep -F 'SAT proof finished - no model found: SUCCESS!' "$name.log"
}
sat prefix.sv input '-seq 1 -verify -prove f_input_ok 1 -show-inputs'
for cfg in prefix order; do
  inv=f_order_inv
  localok=f_order_local
  if [ "$cfg" = prefix ]; then inv=f_serial_inv; localok=f_serial_local; fi
  sat "$cfg.sv" "$cfg-base" "-seq 2 -set-at 1 rst 1 -prove-skip 1 -verify -prove $inv 1 -prove $localok 1 -show-public"
  sat "$cfg.sv" "$cfg-step" "-seq 2 -set-at 1 $inv 1 -prove-skip 1 -verify -prove $inv 1 -prove $localok 1 -show-public"
done
for mode in 0 1; do
  mkdir "arm$mode"
  cp "$vectors" "arm$mode/vectors.hex"
  f=serial-split.sv
  expected='CADENCE mode=0 intra=19 cross=20 word=77 commits=2 truth=7f8089a0'
  end=512370000
  if [ "$mode" -eq 1 ]; then
    f=serial-finalized.sv
    expected='CADENCE mode=1 intra=20 cross=21 word=81 commits=2 truth=7f8089a0'
    end=538060000
  fi
  (
    cd "arm$mode"
    timeout 60s iverilog -g2012 -s tb -Ptb.SERIAL=1 -o worker.vvp ../tb.sv ../rawq_reduce.sv "../$f"
    timeout 90s vvp worker.vvp > iv.log
    grep -Fx 'PASS SERIAL=1 accepted=2582 commits=638 complete_epochs=8 faults=12' iv.log
    grep -F "$end (1ps)" iv.log
    timeout 60s iverilog -g2012 -s cadence -Pcadence.FINALIZE="$mode" -o cadence.vvp ../cadence.sv ../rawq_reduce.sv "../$f"
    timeout 90s vvp cadence.vvp > cadence.log
    grep -Fx "$expected" cadence.log
    if [ "$mode" -eq 1 ]; then grep -Fx 'FINAL_PRIORITY_PASS kill_pending reset_pending held_visible_kill drained_once' cadence.log; fi
  )
done
for neg in capture cancel; do
  timeout 60s iverilog -g2012 -s cadence -o "mut-$neg.vvp" cadence.sv rawq_reduce.sv "mut-$neg.sv"
  rc=0
  timeout 90s vvp "mut-$neg.vvp" > "mut-$neg.log" || rc=$?
  test "$rc" -eq 1
  if [ "$neg" = capture ]; then
    grep -F 'NUMERIC_OR_TAG packed=7f808980 expected=7f8089a0' "mut-$neg.log"
  else
    grep -F 'KILL_MUST_CANCEL_PENDING' "mut-$neg.log"
  fi
done
