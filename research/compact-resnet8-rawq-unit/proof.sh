#!/usr/bin/env bash
# Execute in a fresh stage.py work directory, not the checkout.
set -eu
Y=$1
run() {
  local name=$1 top=$2 files=$3 param=$4 args=$5 text=$6
  "$Y" -Q -T -p "read_verilog -sv -formal $files; $param prep -top $top -flatten; sat $args" > "$name.log" 2>&1
  grep -F "$text" "$name.log"
}
yes='SAT proof finished - no model found: SUCCESS!'
no='SAT proof finished - model found: FAIL!'
unit() {
  local name=$1 src=$2 spec=$3 args=$4 text=$5
  run "$name" rawq_u "rawq_reduce.sv $src" "chparam -set SERIAL $spec rawq_u;" "-timeout 14 $args" "$text"
}

run reduce formal_reduce 'rawq_reduce.sv formal_reduce_v2.sv' '' \
   '-timeout 25 -verify -prove ok 1 -show product -show sh -show candidate -show oracle' "$yes"
run reduce_mut formal_reduce 'reduce_mut.sv formal_reduce_v2.sv' '' \
   '-timeout 25 -falsify -prove ok 1 -show product -show sh -show candidate -show oracle' "$no"

unit input serial.sv 1 '-seq 1 -verify -prove f_input_ok 1 -show-inputs' "$yes"
unit serial_base serial.sv 1 '-seq 2 -set-at 1 rst 1 -prove-skip 1 -verify -prove f_serial_inv 1 -prove f_serial_local 1 -show-public' "$yes"
unit serial_step serial.sv 1 '-seq 2 -set-at 1 f_serial_inv 1 -prove-skip 1 -verify -prove f_serial_inv 1 -prove f_serial_local 1 -show-public' "$yes"
for s in 0 1; do
  unit order_"$s"_base order.sv "$s" '-seq 2 -set-at 1 rst 1 -prove-skip 1 -verify -prove f_order_inv 1 -prove f_order_local 1 -show-public' "$yes"
  unit order_"$s"_step order.sv "$s" '-seq 2 -set-at 1 f_order_inv 1 -prove-skip 1 -verify -prove f_order_inv 1 -prove f_order_local 1 -show-public' "$yes"
done
unit serial_mut serial_mut.sv 1 '-seq 4 -set-at 1 rst 1 -set-at 2 rst 0 -set-at 2 start_valid 1 -set-at 2 start_epoch 1 -set-at 3 in_valid 1 -set-at 3 in_epoch 1 -set-at 3 in_word 0 -set-at 3 in_lane 0 -set kill 0 -set-at 3 rst 0 -set-at 3 in_m 7 -set-at 3 in_c 1 -set-at 3 in_corr 0 -set-at 3 in_shift 4294967289 -prove-skip 3 -falsify -prove f_serial_local 1 -show-public -dump_json serial_mut.cex.json' "$no"
unit order_mut order_mut.sv 0 '-seq 7 -set-at 1 rst 1 -set rst 0 -set kill 0 -prove-skip 1 -falsify -prove f_order_inv 1 -prove f_order_local 1 -show-public -dump_json order_mut.cex.json' "$no"

if [ "$#" -eq 2 ] && [ "$2" = --bounded ]; then
  for pair in '0 24' '1 86'; do
    read -r s n <<< "$pair"
    run ctrl_"$s" formal_ctrl 'rawq_reduce.sv rawq_u.sv formal_ctrl.sv' \
      "chparam -set SERIAL $s formal_ctrl;" "-seq $n -set-init-zero -set-at 1 rst 1 -timeout 55 -verify -prove ok 1 -show-inputs -show-outputs" "$yes"
  done
fi
