# Compact core address arithmetic ablation

**Decision:** do not switch the ASIC path to a geometry variant. R23 shared-read is the matched experiment baseline, not a silicon selection. G and FG trade fewer XC7 resources for worse SKY130 standard-cell area and setup timing; Common also regresses the ASIC screen. This is a bounded mapping comparison, not a claim of faster GEMM or tape-out readiness.

## Experiment

One isolated `r4_core`, `A_ONLY=1`, `RETAIN_A=1`, four unchanged Dot4 units, one opaque SRAM22. Use identical source inputs and tool commands except the arithmetic below. Reference is the 23-bit, shared-read C bank; do not compare the results directly with a full SoC, an older BRAM-bound design, or a specific Gowin board.

| Arm | A-frame byte size | A-byte gather row offset |
|---|---|---|
| Ref | `rm*rk` | `i*rk` |
| F | Four shifted terms selected by bits of `rm` | Unchanged |
| G | Unchanged | Exact 11-bit shift-add table for constant rows 0–7 |
| FG | F expression | G table |
| Common | 10-bit truncation of G table selected by low three bits of `rm`, plus `8*rk` if the high bit is set | Same G table |

A matched Yosys SAT proof verifies all bits of the 10-bit frame-size expression and all 32 11-bit gather lane byte addresses in both TK64 and TK32. No legal-dimension assumptions are needed: arbitrary bit patterns and both frame phases are included. Dropping the high bit of `rm` in Common is falsified in each mode (witnesses TK64: `rm=13,rk=67`; TK32: `rm=11,rk=48`). This is combinational two-state arithmetic equivalence, not equivalence in arbitrary corrupted/X-state traces, a fresh simulation, or a sequential timing proof. Interfaces, state, and pipeline registers are not changed by the variants.

## XC7 mapping, no FPGA placement

| Arm | LUT | FF | DSP48E1 | MUXF7 | MUXF8 | CARRY4 |
|---|---:|---:|---:|---:|---:|---:|
| Ref | 5,379 | 2,644 | 21 | 53 | 25 | 177 |
| F | 5,443 | 2,644 | 20 | 14 | 6 | 180 |
| G | 4,877 | 2,644 | 17 | 25 | 12 | 181 |
| FG | 4,897 | 2,644 | 16 | 11 | 3 | 183 |
| Common | 4,932 | 2,644 | 16 | 28 | 12 | 186 |

Yosys 0.71+245 (`db1aa28dd`), Slang, `synth_xilinx -family xc7`, ABC9 confirmed by log. Each arm retains 13 RAM32M and one opaque SRAM. The 16 DSP48E1 cells originating in Dot4 are unchanged; the extra five in Ref are one frame multiply and four gather multiplies. G has the lowest LUT count in this experiment; FG removes all five non-MAC DSPs at the cost of 20 more LUTs than G, with fewer dedicated wide muxes. F alone does not reduce LUT count. CARRY4 count rises versus Ref even in G/FG; do not treat the LUT count as total FPGA area or all-resource dominance. No actual utilization or fit established on Gowin.

## SKY130 9T SS prewire timing screen, 12 ns ideal clock

| Arm | Std-cell area (µm²) | Worst setup slack (ns) | Geometry → loader (ns) | Geometry → gather (ns) | C feedback (ns) |
|---|---:|---:|---:|---:|---:|
| Ref | 325,634.547 | −26.4231 | −9.1988 | −24.0533 | −10.0389 |
| G | 328,515.079 | −28.2023 | −18.6594 | −27.2000 | −17.6432 |
| FG | 327,195.951 | −33.8177 | −13.9811 | −28.5368 | −17.8985 |
| Common | 327,451.393 | −37.8053 | −26.1576 | −37.7581 | −22.7324 |
| F | Not run | Not run | Not run | Not run | Not run |

One actual 9T standard-cell SS, 1.62 V / 125 °C Liberty, Yosys/ABC mapping and OpenSTA 2.6.0 under the same constraints. Ref reuses the exact input-verified R23 shared map. Defined path groups use register Q and D pins associated with the named RTL signals in the mapped JSON; endpoint counts, worst-pair based labels, TNS and fingerprints are in `metrics.json`. These are separate worst paths per mapping, not the same wire path. Each tested geometry variant gives worse standard-cell area and setup slack than Ref. The area excludes SRAM, the screen has no wire RC, actual clock tree, or characterized arcs for the SRAM's 47 input bits (including clock) and 32 outputs. There was no layout/route, hold signoff, full SoC run, RTL simulation, or throughput measurement. The data do not recommend any tested alternative for the silicon implementation.

## Replay

From this study directory, use the [R23 shared-read recipe](../compact-accumulator-shared/README.md). Set `PINNED_REPO` to a checkout at commit `508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb` (choose paths without whitespace). Prepare the experimental core and shape a new source directory outside the checkout:

```sh
WORK=$(mktemp -d)
SRC="$WORK/src"
mkdir "$SRC"
python3 -B ../compact-accumulator-shared/run.py "$PINNED_REPO" "$WORK/prep" --prepare-only
cp "$WORK/prep/r4_core_shared.sv" "$SRC/r4_core.sv"
```

Copy these four files from the same `PINNED_REPO` into `SRC` using their basenames:

- `front-end/rtl/compact/r4_a_pack.svh`
- `front-end/rtl/gemm/compute/r4_dot4.sv`
- `front-end/rtl/sky130/r4_operand_sram.sv`
- `front-end/rtl/common/rv_fifo.sv`

Generate the opaque-port stub in `SRC` (no trailing newline). It is not the SRAM functional model:

```sh
printf '%s' '(* blackbox *) module sram22_128x32m4w8 (input clk, rstb, ce, we, input [3:0] wmask, input [6:0] addr, input [31:0] din, output [31:0] dout); endmodule' > "$SRC/sram22.sv"
```

The generator checks the exact core and every supporting source SHA-256. Supply the 9T SS Liberty separately for the ASIC stage; it is not redistributed in this package. The expected SHA-256 is `fb866e1806cc2b92d3426ff51874bd25ccb89b25c29c51f20c452029ec1f9c42`. Use the matching tool versions. No tools or models are downloaded by the scripts.

```sh
bash reproduce.sh "$SRC" /path/to/9t-ss.lib "$WORK/output"
```

The experiment files go under the new output directory; the source checkout is not modified. It emits logs, synthesized netlists/maps, two proof logs, and a derived metrics JSON; raw output is not included here.
