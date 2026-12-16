# Tái lập phép đo Conv0 M=1

- Dựng `BASE` theo [phần oracle và firmware gốc](../compact-resnet8-conv0/REPRODUCE.vi.md) tại `509e34bd46d6c7daca850809d80240b97230cfa6`. Cần `BASE/tile.c` (blob `dff643edcf98e0750b67df00c74b30ac864db738`), `summary.json`, `work/`, `tb.sv` và `chelsea-gemm.hex`. Không chạy lại bất kỳ boot M=16 nào. Dữ liệu theo [ResNet8 MLCommons Tiny INT8](https://github.com/mlcommons/tiny/blob/4addd0fa08d216e20637637874e084895f289da4/benchmark/training/image_classification/trained_models/pretrainedResnet_quant.tflite) (Apache-2.0), [ảnh Chelsea](https://github.com/scikit-image/scikit-image/blob/e8a42ba85aaf5fd9322ef9ca51bc21063b22fcae/skimage/data/chelsea.png) của Stefan van der Walt (CC0); pin thư viện và cách xử lý ảnh ở quy trình gốc.
- Dựng thư mục `PAIR` theo **chỉ phần Dựng** của [thí nghiệm overlap](../compact-resnet8-overlap/REPRODUCE.vi.md) tại `270bef7af8c590b9c3824d39b6c38087ff9455fa` (`RUN="$PAIR"` ở mục đó). [stage_pair.py](../compact-resnet8-overlap/stage_pair.py) blob `d261904204bfbf4baa230f4c668158984aa04658` xác minh 76 pin đầu vào RC1, core history và top chỉ khác binding `SAMEGROUP_AB`. Cùng TK64, A_ONLY=RETAIN_A=DMA_E1=1, cùng monitor thụ động và hai model SRAM. Lần đo dùng lại hai executable đã kiểm chứng, không dựng lại RTL theo M.
- Arch Clang/LLD/LLVM tools 23.1.4; `FWROOT` là SDK sạch tại `60e312e632421817802e776a023b0891a0e9b82b`. Verilator 5.055 devel v5.054-621-gdca5d296d (mod), g++ 14.2.0. Dùng đường dẫn tuyệt đối cho `BASE`, `PAIR`, `FWROOT`, `CUT` (thư mục này), `OUT` (thư mục chưa tồn tại, nằm ngoài checkout). Không tắt assertions của Python.

```bash
set -euo pipefail
set -o noclobber
export BASE FWROOT
(cd "$CUT"; sha256sum -c SHA256SUMS)
(cd "$FWROOT"; sha256sum -c "$CUT/pinned.sha256")
( cd "$BASE"
  printf '%s  %s\n' 517dbada6b6d73fcea171ce7d0542f5a0b02cc87a64302514af24dc9a35f0dca tile.c |
    sha256sum -c -
)
mkdir "$OUT"
cd "$OUT"
patch --fuzz=0 -o tile.c "$BASE/tile.c" "$CUT/patch.diff"
bash "$CUT/make.sh"
python3 -B "$CUT/prep.py"
sha256sum "$PAIR"/D?/obj/Vtb_r8 firmware.{elf,bin} {cpu,gemm}.hex > before.sha256
for arm in CPU D0 D1; do
  hw=$arm; mode=gemm
  if test "$arm" = CPU; then hw=D1; mode=cpu; fi
  timeout 35s "$PAIR/$hw/obj/Vtb_r8" +verilator+seed+73 "+IMAGE=$OUT/$mode.hex" \
    > "$arm.log" 2> "$arm.stderr"
  test ! -s "$arm.stderr"
  sha256sum -c before.sha256
done
python3 -B "$CUT/audit.py"
```

[patch.diff](patch.diff) đổi số hàng tạo A, số phần tử xử lý Q, descriptor, và thay khối CPU 2×2 bằng 1×2 cho M lẻ. Giữ nguyên bố trí RAM, K đệm, rounding, gọi SDK và hai mốc compute. `prep.py` so byte ELF/BIN, descriptor, opcode, tạo hai ảnh RAM khác đúng mode byte và kiểm độc lập lát A/C/Q. `audit.py` so lần chạy với oracle, tái tạo byte-mask RAM, xác nhận status, marker/WB, DMA, ACK và các cờ ABX. Các dòng RAM được sắp theo địa chỉ; bỏ footer của simulator để chuẩn hóa SHA quan sát. Log mô phỏng không có payload APB, nên chỉ so địa chỉ, hướng, số lần và mã lỗi APB. Bộ kiểm đã bắt 13 sửa đổi có chủ đích trên bản sao log, không phải 13 lần mô phỏng hay đột biến DUT.

[receipts.txt](receipts.txt) ghi SHA nguồn và dấu vết lần gốc. Filelist và binary mô phỏng có thể phụ thuộc đường dẫn lúc dựng; SHA của chúng là biên nhận lần đo, không phải điều kiện cần bằng nhau khi dựng lại. Gói không phân phối ảnh, model, RTL vendor, dữ liệu thiết kế vật lý, firmware nhị phân hay log thô.
