#!/usr/bin/env bash
# Recreate and run the proof only with exact pinned, locally authorized artifacts.
# Invoke in a new scratch directory, never in the source checkout.
set -euo pipefail
export LC_ALL=C
rtl=$1
reduce=$2
gate=$3
machine=$4
lib=$5
Y=$6
cut=$(cd "$(dirname "$0")" && pwd)
sha() {
  printf '%s  %s\n' "$1" "$2" | sha256sum -c -
}
sha ed5515141a587def75e54b64307ca58835fb9d7a388266d34261124f022110e7 "$rtl"
sha 813287f4d27e772dcb9c7e69f3e26dfc9280c1d327b1b64af0d0391651c3b1c6 "$reduce"
sha 6b620b7c561126684fd2b25550f7f729aaf4f1cf28184ca79ce1eacf13049e84 "$gate"
sha 157c32b13a7b67720ecb519d5e803aacc9e3fe64a3136ee5b9b441c36a397cc5 "$machine"
sha fb866e1806cc2b92d3426ff51874bd25ccb89b25c29c51f20c452029ec1f9c42 "$lib"
test "$(pwd -P)" != "$cut"
for f in rtl-elaborated.json gate-exact.json official-functions.json cuts.json lec.sv miter.il cut-inventory.json status.txt; do test ! -e "$f"; done
timeout 25s "$Y" -Q -T -p "read_verilog -sv \"$reduce\" \"$rtl\"; chparam -set SERIAL 1 rawq_u; hierarchy -check -top rawq_u; proc; flatten; opt_clean; check -assert; write_json rtl-elaborated.json" > rtl-elaborated.log 2>&1
timeout 25s "$Y" -Q -T -p "read_liberty -lib \"$lib\"; read_verilog \"$gate\"; hierarchy -check -top rawq_u; check -assert -mapped; write_json gate-exact.json" > gate-exact.log 2>&1
timeout 25s "$Y" -Q -T -p "read_liberty -ignore_miss_func \"$lib\"; write_json official-functions.json" > official-functions.log 2>&1
python3 -B "$cut/build-cut.py" --machine "$machine" --liberty "$lib"
timeout 10s "$Y" -Q -T -p 'read_json official-functions.json; read_json cuts.json; read_verilog -sv lec.sv; hierarchy -check -top lec; flatten -noscopeinfo; check -assert; write_rtlil miter.il' > miter.log 2>&1
run() {
  local tag=$1 args=$2 rc=0 mark=UNKNOWN
  timeout 17s "$Y" -Q -T -p "read_rtlil miter.il; sat -timeout 15 -set-def-inputs $args" > "$tag.log" 2>&1 || rc=$?
  if [[ "$tag" == neg_* ]]; then
    if [[ $rc == 0 ]] && grep -q 'model found: FAIL' "$tag.log"; then mark=DETECTED; fi
  else
    if [[ $rc == 0 ]] && grep -q 'no model found: SUCCESS' "$tag.log"; then mark=PROVEN; fi
  fi
  printf '%s rc=%s %s\n' "$tag" "$rc" "$mark" | tee -a status.txt
}
for tag in reset_state po d_control d_operand d_payload d_lo d_mid d_hi; do
  run "$tag" "-verify -prove $tag 1 -show-inputs -show $tag"
done
run neg_reset '-set rst 1 -falsify -prove neg_reset 1 -show rst -show neg_reset'
run neg_obs '-set rst 0 -set kill 0 -set out_ready 1 -falsify -prove neg_obs 1 -show rst -show kill -show out_ready -show neg_obs'
if grep -q UNKNOWN status.txt; then echo LEC_INCOMPLETE; exit 1; fi
echo LEC_ALL_PARTITIONS_AND_CONTROLS
