set -euo pipefail
RUN=$PWD
SDK="$FWROOT/software/sdk"
BSP="$SDK/bsp"
clang -fstack-usage --target=riscv32-unknown-elf -fuse-ld=lld -march=rv32ic_zicsr \
  -mabi=ilp32 -Os -ffreestanding -fno-builtin -fno-stack-protector -msmall-data-limit=0 \
  -nostdlib -ffunction-sections -fdata-sections -DR4_DEMO45 -DMLP_RESEARCH_ABI \
  -DMLP_ROWWISE_ACTIVATION -DHIDDEN_SHIFT=6 -I"$BSP" -I"$SDK/include" \
  -Wl,--gc-sections,--no-relax,--wrap=main,-Map,firmware.map \
  -T "$BSP/ram.ld" -T "$SDK/host.ld" "$BSP/start.S" \
  "$FWROOT/software/apps/optdigits_mlp/job-identified.c" "$SDK/runtime.c" \
  "$SDK/memory.c" "$RUN/tile.c" -o firmware.elf
llvm-objcopy -O binary firmware.elf firmware.bin
llvm-nm -n firmware.elf >firmware.nm
llvm-objdump -d firmware.elf >firmware.dump
sha256sum firmware.elf firmware.bin
