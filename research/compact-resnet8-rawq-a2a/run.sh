#!/bin/bash
set -euo pipefail
export LC_ALL=C TMPDIR="$PWD/tmp"
pkg="$(cd -- "$(dirname -- "$0")" && pwd -P)"
sha256sum -c STAGE_SHA256SUMS
for k in fabric issuer; do
 for e in 0 1; do
  yosys -Q -m slang -p "read_slang --top ${k}_miter -G E1=$e cut/${k}_cut.sv; prep -flatten;
  sat -verify -prove equivalent 1 -show-ports;
  sat -verify -set rst_n 0 -prove equivalent 1;
  sat -verify -set rst_n 1 -prove equivalent 1;
  sat -verify -prove sensitivity 0" > "${k}-E${e}.log" 2>&1
  test "$(grep -c 'SAT proof finished - no model found: SUCCESS!' "${k}-E${e}.log")" = 4
 done
done
timeout 20 yosys -Q -T -p 'read_verilog -sv tb/a2_priority.sv tb/rank_formal.sv; prep -top proof_rank -flatten; sat -verify -prove ok 1; sat -falsify -prove mutation_detected 0' > rank.log 2>&1
timeout 20 yosys -Q -T -p 'read_verilog -sv tb/join_formal.sv; prep -top proof_join -flatten; sat -verify -prove okay 1; sat -falsify -prove mutkind 0; sat -falsify -prove mutfatal 0; sat -falsify -prove reachable_q 0; sat -falsify -prove reachable_c 0' > join.log 2>&1
timeout 20 yosys -Q -T -p 'read_verilog -sv src/a0_fork.sv tb/fork_formal.sv; prep -top fork_proof -flatten; sat -verify -prove ok 1; sat -falsify -prove mut_writer 1; sat -falsify -prove mut_excess 1' > fork.log 2>&1
test "$(grep -c 'SAT proof finished - model found: FAIL!' rank.log)" = 1
test "$(grep -c 'SAT proof finished - model found: FAIL!' join.log)" = 4
test "$(grep -c 'SAT proof finished - model found: FAIL!' fork.log)" = 2
for view in logical macro; do
 test ! -e "$view.log"
 extra=()
 if [[ "$view" == macro ]]; then extra=(-DA2_MACRO -DR4_MACRO_SIM src/openram_icarus_decl.v); fi
 iverilog -g2012 -Wall -s a2_tb -o "$view.vvp" tb/a2_tb.sv tb/nominal.sv tb/directed.sv tb/p0_test_shell.sv tb/a2_priority.sv tb/a2_transport.sv cut/r4_fabric_a2.sv cut/r4_issuer_a2.sv src/a0_fork.sv src/r4_writer.sv src/serial-rshift.sv src/rawq_reduce.sv "src/sram_$view.sv" "${extra[@]}" > "compile-$view.log" 2>&1
 timeout 40 vvp "$view.vvp" > "$view.log" 2>&1
 grep -q A2A_DIRECTED_AND_NOMINAL_PASS "$view.log"
done
python3 -B "$pkg/verify_trace.py" logical.log macro.log > local-replay.json
python3 -B "$pkg/compare_summary.py" local-replay.json logical.log
