#!/usr/bin/env bash
set -euo pipefail
if [ "$#" -ne 3 ]; then
  printf '%s\n' 'Usage: bash reproduce.sh R23_SHARED_SRC SS_LIBERTY NEW_OUTPUT' >&2
  exit 2
fi
source_dir=$(realpath "$1")
lib=$(realpath "$2")
mkdir "$3"
o=$(realpath "$3")
script_dir=$(cd "$(dirname -- "$0")" && pwd)
yosys=${YOSYS:-yosys}
sta=${STA:-sta}
yosys=$(command -v -- "$yosys")
sta=$(command -v -- "$sta")
printf '%s  %s\n' fb866e1806cc2b92d3426ff51874bd25ccb89b25c29c51f20c452029ec1f9c42 "$lib" | sha256sum -c -
python3 -B "$script_dir/prepare.py" "$o" "$source_dir"
cd "$o"
"$yosys" -Q -m slang -p 'read_slang --top exact_math -G A_ONLY=1 miter.sv; prep -top exact_math; sat -verify -prove f_ok 1 -prove g_ok 1 -prove common_ok 1; sat -falsify -prove weak_ok 1' > sat-compact64.log 2>&1
"$yosys" -Q -m slang -p 'read_slang --top exact_math -G A_ONLY=0 miter.sv; prep -top exact_math; sat -verify -prove f_ok 1 -prove g_ok 1 -prove common_ok 1; sat -falsify -prove weak_ok 1' > sat-compat32.log 2>&1
for arm in ref f g fg common; do
  (cd "$arm" && "$yosys" -Q -m slang -l synth.log "$script_dir/xc7.ys" > stdout.log 2>&1)
done
for arm in ref g fg common; do
  (
    cd "$arm"
    ln -s "$lib" ss.lib
    "$yosys" -Q -m slang -l asic.log mapped.ys > asic.stdout.log 2>&1
    python3 -B "$script_dir/collect_pins.py" 23 > path_sets.log 2>&1
    "$sta" -no_init -exit "$script_dir/core_sta.tcl" > sta.log 2>&1
    grep -q STA_SCREEN_FINISHED sta.log
    ! grep -Eq '^Error:|^Warning:' sta.log
  )
done
python3 -B "$script_dir/summarize.py"
