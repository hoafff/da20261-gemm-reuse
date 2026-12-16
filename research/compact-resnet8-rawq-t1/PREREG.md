# T1 true SAME-padding Coffee paired falsifier
Locked against T0 77b3fedc50917fe2030e19548672044a93caa25f42b2816eb327fd11f4b5bc87.
Use exact previously sealed paired executable A 3aa56b6cc70fafe3198638f58591d58da989f86c5c7c38ed8e66fb5c44af85a5,
B c245a226d5de33074eb27195a76300a5ba12a5a102c68948f6974607e6801f6e.
Same native RTL, testbench, shadow observer, macros, simulator (Verilator mod v5.054-621),
g++14.2.0, seed73, actual core/bridge, 4 reset edges/2FF, and 12ns logical simulation.
No EDA compile, shared SRAM untouched beyond two initial images, no sentinel, no changes to production/SDK.
Exactly one nominal boot each: A first, B only upon A hard gates, no retune or retries.
Measure identical WB PC window 0x580→0x680 including both pads/pack, config, terminal W1C,
signed C commits, Q materialization and identical ordered true Q consumer before done. B <=floor(0.9*A)
against measured A in this workload only; publishable negative needs same quality gates, not retune.
Same marker/descriptor/consumer/APB PC addresses and source treatment as exact T0 and mem layout;
replace only common [0x6a2,0x6fc) slot with exact 84B pure leaf + six unreachable fill bytes;
keep all 644 original across-A/B delta offsets unchanged; only common X becomes stock actual Coffee.
Arch pinned Clang/LLVM/LLD23.1.4 assembled rv32ic_zicsr / ilp32, no relocations,
entry0x6a2, actual LBU0x6ce, SB0x6d2 and K-tail SB0x6e6. Calls are real, not host halo.
Both sweep y0 then y1 x8..23, same M=N16 and K27→28, W matrix/parameters stock pinned model.
On-chip top-boundary fill only 144 activations 0x80 (real zero in INT8), not memory reads;
32 K-tail bytes 0 (not spatial pad), valid X LBU 288/432; compare every active P0 address, mask and byte.
Offline wrong spatial pad 0x00 changes 198 Q bytes; independent two-floor integer signed C + matching
archived upstream TFLite full output crop. A outputs512 C and512 Q signed/ordered; B outputs same.
Check both C tiles before C scratch reuse, only C2 remains at final and both Q. Need Q128 genuine
ordered CPU word reads/hash bbf09091 and all 4096 passive SRAM words/guards; APB true no errors
or traps, typed epochs1→2/quiet/q_ack and exact physical own return plus one/no dual grant.
Per job A112/B224/C256 in both, P96/Q64 B only, 4 C ACK both, 4 Q ACK B. Unchanged head
and aligned strip code; B same exact config incurs actual observed cycle cost. Same within-phase
WB/SP/CPU/return trace for pack and Q consume in pair, not forced timing across historical T0.
External acquisition/CRC, other layers/models, PVT/area/power/timing and claim of whole application OPEN.
