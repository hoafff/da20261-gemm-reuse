#!/usr/bin/env bash
# Run only in a fresh scratch directory outside the source checkout.
set -euo pipefail
export LC_ALL=C
W=$(realpath "$1")
U=$(realpath "$2")
R=$(realpath "$3")
CUT=$(cd "$(dirname "$0")" && pwd)
test "$(pwd -P)" != "$CUT"
for existing in a0.sv a0.vvp fixture.json c_addr.hex p_addr.hex q_addr.hex e1-cut.sv e1-mut.sv; do
  test ! -e "$existing"
done
sha() { printf '%s  %s\n' "$1" "$2" | sha256sum -c -; }
(cd "$CUT" && sha256sum -c SHA256SUMS)
sha 58b798df2d0444a8a4818cd00b8a68518d51b9a3652a28843f01a225ea0a0eaf "$W"
sha ed5515141a587def75e54b64307ca58835fb9d7a388266d34261124f022110e7 "$U"
sha 813287f4d27e772dcb9c7e69f3e26dfc9280c1d327b1b64af0d0391651c3b1c6 "$R"
cp "$CUT"/{a0.sv,a0_fork.sv,tb.sv,fixture.py,fork-proof.sv} .
python3 -B fixture.py
sha256sum -c "$CUT/bench-fixture.sha256"
python3 -B "$CUT/e1-cut.py"
sha f9755b63ef6a1c086ccb1aa4f6e97771d0b053baff34164397a384c331bff0f5 e1-cut.sv
sha 651d752aeb121df6b3170d5b7502057aab2f14ae4bb2e0fbb56f3ea9b4521025 e1-mut.sv
for claim in ok mut_writer mut_excess; do
  mode=-falsify
  expect='model found: FAIL'
  if [[ "$claim" == ok ]]; then mode=-verify; expect='no model found: SUCCESS'; fi
  timeout 20s yosys -Q -T -p "read_verilog -sv a0_fork.sv fork-proof.sv; prep -top fork_proof -flatten; sat -timeout 12 $mode -prove $claim 1 -show-inputs -show-outputs" > "sat-$claim.log" 2>&1
  grep -F "$expect" "sat-$claim.log"
done
e1() {
  local f=$1 n=$2 opt=$3 expect=$4
  timeout 20s yosys -Q -T -p "read_verilog -sv $f; prep -top e1check -flatten; sat -timeout 12 $opt" > "$n.log" 2>&1
  grep -F "$expect" "$n.log"
}
e1 e1-cut.sv e1-reset '-seq 2 -set-at 1 rst_n 0 -prove-skip 1 -verify -prove reset_safe 1 -show-inputs -show-outputs' 'no model found: SUCCESS'
e1 e1-cut.sv e1-inv '-seq 2 -set-at 1 invariant 1 -prove-skip 1 -verify -prove invariant 1 -prove safety 1 -prove hold_same 1 -show-inputs -show-outputs' 'no model found: SUCCESS'
e1 e1-mut.sv e1-mut-hold '-seq 2 -set-at 1 invariant 1 -set-at 1 held 1 -set-at 1 live 0 -set-at 1 d_ready 0 -set rst_n 1 -prove-skip 1 -falsify -prove hold_same 1 -show-inputs -show-outputs' 'model found: FAIL'
timeout 40s iverilog -g2012 -s tb -o a0.vvp a0_fork.sv a0.sv "$W" "$U" "$R" tb.sv > build.log 2>&1
timeout 90s vvp a0.vvp > smoke.log
grep -Fx 'A0_NOMINAL C=256 Q=64 P=96 AB=2 C_ACK=4 Q_ACK=4 C_ACK_NEXT_READ=2 LOGIC_GUARD_WITH_PHYSICAL_DMA=3 PHYSICAL_DMA=418 CHECKED_RET=418' smoke.log
grep -Fx 'A0_HELD_FATAL locked=1 one_drain=1 logical_p=0' smoke.log
grep -Fx 'A0_MATCH_ERR C_ACK=0 replacement=0 raw_tombstone=1 labeled_EXT=1 physical_C_retained=1' smoke.log
grep -Fx 'A0_UNRELATED_EDGE old_C_OK=1 new_read_physical=1 C_ACK=0 drained=1' smoke.log
grep -Fx 'A0_WARM_FLUSH mem_retained=1 stale_no_debt_orphan=1' smoke.log
grep -Fx 'A0_AMBIGUOUS unresolved_debt=1 logical_retire=0 reset_required=1' smoke.log
grep -Fx 'A0_ADMISSION alias+alignment+wrap rejected=3 dynamic_AGU=1 ungated_excess=1 malformed_P=1' smoke.log
grep -Fx 'A0_DMA_GUARD bus_accept=1 array_access=0 no_E1_replace=1 default_MEM_wins_EXT=1' smoke.log
grep -Fx 'A0_DIRECTED_PASS bounded_module_only' smoke.log
