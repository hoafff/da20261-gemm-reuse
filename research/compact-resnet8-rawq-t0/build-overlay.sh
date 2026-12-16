#!/usr/bin/env bash
# Compiler-only fixed-address T0 adapter. Does not boot or run EDA.
set -euo pipefail
export LC_ALL=C
CUT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
A="$(realpath -- "$1")"
B="$(realpath -m -- "$2")"
test ! -e "$B"
[[ "$B" != "$CUT" && "$B" != "$CUT/"* && "$B" != "$A/"* ]]
for tool in clang ld.lld llvm-objcopy llvm-nm; do
  version="$("$tool" --version)"
  grep -Fq '23.1.4' <<<"$version"
done
(cd "$CUT"; sha256sum -c --ignore-missing OVERLAY_SHA256SUMS)
mkdir "$B"
cp "$CUT"/{overlay.S,overlay.ld,materialize.py} "$B/"
cd "$B"
clang --target=riscv32-unknown-elf -march=rv32ic_zicsr -mabi=ilp32 -c overlay.S -o overlay.o
ld.lld -m elf32lriscv --no-relax -T overlay.ld -o overlay.elf overlay.o
llvm-objcopy -O binary overlay.elf overlay.bin
llvm-nm -n overlay.elf > overlay.nm
python3 -B materialize.py "$A"
llvm-objcopy -O binary B.elf B-reextracted.bin
cmp B.bin B-reextracted.bin
sha256sum -c "$CUT/OVERLAY_SHA256SUMS"
