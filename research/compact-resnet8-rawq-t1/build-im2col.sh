#!/usr/bin/env bash
# Assemble owned fixed-PC im2col code only, no firmware execution.
set -euo pipefail
export LC_ALL=C
cut="$(cd -- "$(dirname -- "$0")" && pwd)"
out="$(realpath -m -- "$1")"
test ! -e "$out"
[[ "$out" != "$cut/"* ]]
for tool in clang ld.lld llvm-objcopy llvm-nm llvm-objdump; do
  version="$("$tool" --version)"
  grep -Fq '23.1.4' <<<"$version"
done
mkdir "$out"
cp "$cut"/{im2col.S,im2col.ld} "$out/"
cd "$out"
clang --target=riscv32-unknown-elf -march=rv32ic_zicsr -mabi=ilp32 -c im2col.S -o im2col.o
ld.lld -m elf32lriscv --no-relax -T im2col.ld -Map=im2col.map -o im2col.elf im2col.o
llvm-objcopy -O binary im2col.elf im2col.bin
llvm-nm -n im2col.elf > im2col.nm
llvm-objdump -d im2col.elf > im2col.dump
sha256sum -c "$cut/IM2COL_SHA256SUMS"
[[ "$(wc -c < im2col.bin)" == 84 ]]
