# Functional SRAM models

The Compact simulator compiles these two upstream Verilog files. Yosys reads their module interfaces as black boxes during standard-cell mapping.

| Master | Release and license |
| --- | --- |
| `sram22_128x32m4w8` | SRAM22 SKY130 commit `de0a9a7c`. [Source](https://github.com/rahulk29/sram22_sky130_macros/blob/de0a9a7cdabf941c807a5ab35864f80d97fccfea/sram22_128x32m4w8/sram22_128x32m4w8.v) · [BSD-3-Clause](sram22/LICENSE) |
| `sky130_sram_2kbyte_1rw1r_32x512_8` | Volare SKY130A release `0fe599b2`, from `libs.ref/sky130_sram_macros/verilog`. Its Verilog matches the OpenRAM upstream file. [Release](https://github.com/chipfoundry/volare/releases/tag/sky130-0fe599b2afb6708d281543108caf8310912f54af) · [Source](https://github.com/VLSIDA/sky130_sram_macros/blob/965df150c754fe2b3f93a0bd1f9883eb114279b2/sky130_sram_2kbyte_1rw1r_32x512_8/sky130_sram_2kbyte_1rw1r_32x512_8.v) · [Apache-2.0](openram/LICENSE) |

`make audit` checks the vendored bytes. `R4_MACRO_SIM` silences per-access prints in the OpenRAM model. Its delay parameters belong to functional simulation. [Models and required SS timing views](../../back-end/macros/README.md)
