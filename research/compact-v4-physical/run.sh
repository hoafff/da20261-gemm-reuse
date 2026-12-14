#!/usr/bin/env bash
# Export two pinned designs without changing the checkout or importing SRAM files.
set -euo pipefail
export GIT_NO_REPLACE_OBJECTS=1 GIT_NO_LAZY_FETCH=1 GIT_OPTIONAL_LOCKS=0 PYTHONDONTWRITEBYTECODE=1 OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1
here=$(cd "$(dirname "$0")" && pwd)
cd "$(git rev-parse --show-toplevel)"
pre=e5b64f989419c4a20b4631ea5180143848cdfc81
v4=60e312e632421817802e776a023b0891a0e9b82b
flow=b0090cae8421291e621d2e72bb6195109aa6d2f6
out=${1:?Usage: bash run.sh NEW-DIR [prepare|map|screen]}
until_stage=${2:-screen}
case "$until_stage" in prepare|map|screen) ;; *) exit 2;; esac
for rev in "$pre" "$v4" "$flow"; do
    git --no-lazy-fetch --no-replace-objects cat-file -e "$rev^{commit}"
done
if [[ $until_stage = screen ]]; then
    : "${SRAM_VIEWS:?Supply the directory with verified macro views}"
    SRAM_VIEWS=$(realpath "$SRAM_VIEWS")
    export SRAM_VIEWS
    tool=$(command -v "${OPENROAD:-openroad}")
    tool=$(realpath "$tool")
    (cd "$SRAM_VIEWS" && sha256sum --strict -c "$here/views.sha256")
fi
mkdir -- "$out"
out=$(realpath "$out")
mkdir "$out/reference"
git show "$flow:back-end/sta/sram_arcs.tcl" > "$out/reference/sram_arcs.tcl"
git show "$pre:evidence/compact/mapping.json" > "$out/reference/mapping.json"
for design in pre v4; do
    src=$out/$design
    mkdir "$src"
    rev=$pre; if [[ $design = v4 ]]; then rev=$v4; fi
    git archive "$rev" front-end/rtl back-end/tech/sky130 back-end/constraints/r4_soc.sdc \
        vendor/sky130-sram tools/eda | tar -x -C "$src"
    git archive "$pre" back-end/syn/compact.py back-end/macros/manifest.json | tar -x -C "$src"
    git archive "$flow" back-end/layout/compact.py back-end/layout/compact.tcl \
        back-end/layout/repair_tag.tcl back-end/layout/floorplan | tar -x -C "$src"
    echo "$rev" > "$src/SOURCE"
done
cd "$out"
export TMPDIR="$out"
if [[ $until_stage = prepare ]]; then exit 0; fi
for design in pre v4; do
    (cd "$design" && python3 -B back-end/syn/compact.py --out syn)
done
cmp reference/mapping.json pre/syn/summary.json
cmp pre/syn/mapping.ys v4/syn/mapping.ys
if [[ $until_stage = map ]]; then exit 0; fi
export LAYOUT_REPAIR=reset
for design in pre v4; do
    (
        cd "$design"
        python3 -B back-end/layout/compact.py --netlist syn/r4_soc.v --out init \
            --sram-views "$SRAM_VIEWS" --openroad "$tool" --threads 1 --repair reset --through placement
        mkdir tag fanout
        export BASE_PLACEMENT="$PWD/init/placement.odb"
        for phase in tag fanout; do
            export ECO_SCOPE=$phase LAYOUT_RUN="$PWD/$phase"
            "$tool" -no_init -exit -threads 1 back-end/layout/repair_tag.tcl >"$phase/$phase.log" 2>&1
            export BASE_PLACEMENT="$LAYOUT_RUN/placement.odb"
        done
        for stage in cts global_route; do
            LAYOUT_STAGE=$stage "$tool" -no_init -exit -threads 1 back-end/layout/compact.tcl >"fanout/$stage.log" 2>&1
            grep "COMPACT_LAYOUT_COMPLETED $stage" "fanout/$stage.log"
        done
        "$tool" -no_init -exit -threads 1 "$here/pair.tcl" >pair.log 2>&1
        grep '^PAIR_COMPLETED' pair.log
        export STAGE=global_route INPUT_DB="$PWD/fanout/global_route.odb"
        for view in mixed alltt; do
            SCREEN=$view "$tool" -no_init -exit -threads 1 "$here/screen.tcl" >"global_route-$view.log" 2>&1
            grep "^TIMING_FINISHED $view global_route" "global_route-$view.log"
        done
    )
done
python3 -B "$here/collect.py" . > measured.json
diff -u "$here/metrics.json" measured.json
