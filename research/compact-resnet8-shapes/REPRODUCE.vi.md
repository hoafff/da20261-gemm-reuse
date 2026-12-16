# Tái lập M=2 và M=8

## Nguồn và điều kiện

- Dùng [quy trình Conv0 gốc](../compact-resnet8-conv0/REPRODUCE.vi.md) tại `509e34bd46d6c7daca850809d80240b97230cfa6` tới khi có thư mục `BASE` chứa oracle, thư mục `work`, `summary.json`, `tile.c` (blob `dff643edcf98e0750b67df00c74b30ac864db738`), `tb.sv`, `chelsea-gemm.hex` và profile raw. Chỉ cần dựng artifact M=16 làm đầu vào, **không chạy boot M=16**. Nguồn: [MLCommons Tiny ResNet8 INT8](https://github.com/mlcommons/tiny/blob/4addd0fa08d216e20637637874e084895f289da4/benchmark/training/image_classification/trained_models/pretrainedResnet_quant.tflite) (Apache-2.0), [Chelsea](https://github.com/scikit-image/scikit-image/blob/e8a42ba85aaf5fd9322ef9ca51bc21063b22fcae/skimage/data/chelsea.png) của Stefan van der Walt (CC0). Các pin TFLite/gemmlowp, cách cắt ảnh và lượng tử hóa nằm trong quy trình gốc. Không đóng gói dữ liệu, model, binary hay log thô.
- `PAIR` là thư mục mới dựng theo **chỉ mục Dựng** của [D0/D1](../compact-resnet8-overlap/REPRODUCE.vi.md) tại `270bef7af8c590b9c3824d39b6c38087ff9455fa`, dùng `RUN="$PAIR"` ở mục đó. [stage_pair.py](../compact-resnet8-overlap/stage_pair.py) blob `d261904204bfbf4baa230f4c668158984aa04658` kiểm 76 pin RC1, chỉ đổi một byte binding ở top; cả hai dùng [monitor thụ động](../compact-resnet8-overlap/monitor.svh). Nguồn RTL `ba8a9f4588066363c75e1fbb8246efca2264319a` cùng script stage profile history tại `9796bb2eccb4771c404ca6f840f8cb461d099343`. TK=64, A_ONLY=RETAIN_A=DMA_E1=1, cả hai model SRAM. Lần đo dùng lại đúng hai executable đã kiểm chứng, không rebuild theo M.
- `FWROOT` là checkout SDK sạch `60e312e632421817802e776a023b0891a0e9b82b`. Arch Clang/LLD và LLVM tools 23.1.4, Verilator 5.055 devel v5.054-621-gdca5d296d (mod), g++ 14.2.0. Clock mô phỏng 12 ns, không dùng cho STA. Chạy Python 3 không tắt assertion. Dùng đường dẫn tuyệt đối cho các biến, `CUT` là thư mục này và `OUT` là thư mục mới ngoài checkout.

## Dựng đúng hai ELF và sáu boot

[shapes.py](shapes.py) là bản sửa tái lập được trên nguồn gốc: thay hai cận vòng lặp hàng, hai cận vòng lặp số phần tử và kích thước M trong descriptor. Giữ CPU Dot4 2×2, epilogue MULH + MUL, SDK và chính sách polling. Không sửa code trong checkout.

```bash
set -euo pipefail
set -o noclobber
export BASE FWROOT
(cd "$CUT"; sha256sum -c SHA256SUMS)
(cd "$FWROOT"; sha256sum -c "$CUT/pinned.sha256")
mkdir "$OUT"
cd "$OUT"
cp "$BASE/tile.c" .
python3 -B "$CUT/shapes.py"
for m in M2 M8; do (cd "$m"; bash "$CUT/make.sh"); done
python3 -B "$CUT/prep.py"
sha256sum "$PAIR"/D?/obj/Vtb_r8 M?/{firmware.elf,firmware.bin,cpu.hex,gemm.hex} > before.sha256
for m in M2 M8; do
  for arm in CPU D0 D1; do
    hw=$arm; mode=gemm
    if test "$arm" = CPU; then hw=D1; mode=cpu; fi
    timeout 35s "$PAIR/$hw/obj/Vtb_r8" +verilator+seed+73 "+IMAGE=$OUT/$m/$mode.hex" \
      > "$m/$arm.log" 2> "$m/$arm.stderr"
    test ! -s "$m/$arm.stderr"
    sha256sum -c before.sha256
  done
done
python3 -B "$CUT/audit.py"
```

## Đọc bằng chứng

[prep.py](prep.py) kiểm SHA của ELF và BIN, descriptor, opcode và các lát tensor so với chuẩn. Ảnh SRAM 16 KiB không nạp sẵn A, C hoặc Q. Chỉ byte `0xf8c` phân biệt hai chế độ trong cùng kích thước.

[audit.py](audit.py) kiểm thứ tự PC, marker, truy cập P0 theo mask, trả lời DMA sau một tick, ACK sau 8M ghi C của mỗi panel, thanh ghi APB theo địa chỉ/loại/lỗi, các tín hiệu ABX, và 4.096 word cuối. APB không log payload nên không kết luận hai payload bằng nhau. Kết quả tham chiếu dùng SHA của các dòng quan sát bỏ footer bắt đầu bằng `- `, đưa toàn bộ dòng RAM ra cuối theo thứ tự địa chỉ, giữ thứ tự mọi dòng khác. [receipts.txt](receipts.txt) ghi thêm SHA gốc; footer, filelist, binary mô phỏng hoặc manifest nội bộ có thể phụ thuộc đường dẫn và thời gian. Các SHA đó chứng thực artifact lần đo, không phải tất cả đều tái tạo được từ gói này.

Kiểm tra độ nhạy chỉ sửa bản sao log trong bộ nhớ: bỏ một WB, lật một bit ghi Q, lật một bit ở RAM cuối trong từng log; bỏ ACK và sửa dữ liệu RET trong từng log GEMM. Tổng 26 đối chứng âm bị phát hiện, không phải 26 lần mô phỏng hay độ phủ đột biến RTL. Dừng và lưu sai khác nếu không tái lập được, không đổi tham số để ép khớp.
