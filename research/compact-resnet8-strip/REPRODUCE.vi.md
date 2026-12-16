# Tái lập phép đo dải Conv0

Chuẩn bị [oracle và firmware gốc](../compact-resnet8-conv0/REPRODUCE.vi.md) ở `509e34bd46d6c7daca850809d80240b97230cfa6` đến hết bước tạo ảnh RAM, **không chạy boot gốc**. `BASE` chứa `summary.json`, `work/`, `tb.sv`, `chelsea-gemm.hex`. Dùng nguyên [ResNet8 INT8 MLCommons Tiny](https://github.com/mlcommons/tiny/blob/4addd0fa08d216e20637637874e084895f289da4/benchmark/training/image_classification/model_converter.py) (Apache-2.0) và [ảnh Chelsea của Stefan van der Walt](https://github.com/scikit-image/scikit-image/blob/e8a42ba85aaf5fd9322ef9ca51bc21063b22fcae/skimage/data/chelsea.png) (CC0) với pin model/ảnh, phương pháp chuẩn hóa và C++ TFLite như quy trình gốc. Dải lấy y=15…16, x=8…23, tọa độ từ 0. Kết quả Q là 512 byte còn sống đến EXIT; kết quả C giữ từng lát đến khi requant. D1 đợi `gemm_run(POLL)` trả `GEMM_OK` rồi mới đọc C; lỗi dừng phép đo.

Dùng checkout SDK `FWROOT` tại `60e312e632421817802e776a023b0891a0e9b82b`, Arch Clang/LLD 23.1.4 và cùng LLVM tools. Tái tạo profile raw với `RC1` ở `9796bb2eccb4771c404ca6f840f8cb461d099343` (lõi nguồn `ba8a9f4588066363c75e1fbb8246efca2264319a`); `RAW` chứa output stage dùng cùng cách ở lần gốc. `PAIR_CUT` trỏ đến [mã dựng overlap](../compact-resnet8-overlap/) tại `270bef7af8c590b9c3824d39b6c38087ff9455fa`. Script `stage_pair.py` blob `d261904204bfbf4baa230f4c668158984aa04658` kiểm 76 pin RTL; chỉ dựng/chạy **D1** ở đây. Verilator 5.055 devel v5.054-621-gdca5d296d (mod), g++ 14.2.0, clock mô phỏng 12 ns (không phải STA). `CUT` là thư mục này; `OUT` và `PAIR` là hai thư mục chưa tồn tại ngoài checkout. Dùng đường dẫn tuyệt đối. Không tắt assert Python.

```bash
set -euo pipefail
set -o noclobber
ulimit -c 0
export BASE FWROOT
(cd "$CUT"; sha256sum -c SHA256SUMS)
(cd "$FWROOT"; sha256sum -c "$CUT/pinned.sha256")
mkdir "$OUT"
python3 -B "$PAIR_CUT/stage_pair.py" "$RC1" "$RAW" "$BASE/tb.sv" "$BASE/chelsea-gemm.hex" "$PAIR"
python3 -B "$CUT/observe.py" "$PAIR/tb_observed.sv" "$OUT/tb_strip.sv"
(
 cd "$RC1/front-end"
 verilator --binary --timing --assert -j 2 --top-module tb_r8 \
   -Wno-fatal -Wno-WIDTHEXPAND -Wno-WIDTHTRUNC -Wno-TIMESCALEMOD \
   -MAKEFLAGS 'VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=' \
   --Mdir "$OUT/obj" --timescale 1ns/1ps -Idv/tb standalone/sim/vendor_fix.vlt \
   -DR4_MACRO_SIM -f "$PAIR/D1/compact.f" \
   ../vendor/sky130-sram/sram22/sram22_128x32m4w8.v \
   ../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v \
   "$OUT/tb_strip.sv" > "$OUT/build.log" 2>&1
)
cd "$OUT"
cp "$CUT/tile.c" .
bash "$CUT/make.sh"
python3 -B "$CUT/setup.py"
sha256sum firmware.{elf,bin} obj/Vtb_r8 M*.hex > before.sha256
for arm in M8-CPU M8-D1 M16-CPU M16-D1; do
  timeout 60s ./obj/Vtb_r8 +verilator+seed+73 "+IMAGE=$OUT/$arm.hex" > "$arm.log" 2> "$arm.stderr"
  test ! -s "$arm.stderr"
  sha256sum -c before.sha256
done
python3 -B "$CUT/audit.py"
```

`observe.py` chỉ đổi giới hạn monitor từ một job thành tối đa bốn, giữ kiểm tra job đang chạy và phản hồi treo. Checker vẫn yêu cầu số descriptor chính xác (0 ở CPU, 4/2 ở D1), mỗi lần ACK gắn đúng phản hồi ghi C thứ 64, có thể cùng cạnh chấp nhận **đọc** panel kế tiếp. Dùng marker PC nop, không chèn store. `setup.py` khóa ELF, mã máy, descriptor, hai layout W/Wᵀ và oracle; mode 0/1/2/3 tương ứng D1/CPU M8/M16. A/C tạm tại 0x1c00/0x2000 và Q dải tại 0x3800; tổng phần dành riêng/sống 9.504/10.240 B, gồm 4 KiB chương trình/stack theo `software/sdk/bsp/ram.ld`. Khớp cả thứ tự đọc Q và toàn RAM cuối. Các đối chứng âm bỏ/sửa dòng log chỉ thử độ nhạy checker, không phải đột biến DUT.

[receipts.txt](receipts.txt) ghi SHA của nguồn và lần đo thực. Đường dẫn/time footer có thể đổi theo môi trường dựng; digest quan sát trong [results.json](results.json) dùng tập dòng đã sắp xếp bỏ footer, còn thứ tự theo tick và các phiên job được xác thực riêng. Nếu không khớp thì dừng và lưu sai khác, không đổi tham số/rerun để ép đạt. Gói chỉ có văn bản, không kèm ảnh, model, mã vendor, firmware nhị phân hay log thô.
