# Tái lập Conv0 M=1, N=4 và N=8

Gói chỉ chứa văn bản. Không phát hành ảnh, trọng số, firmware nhị phân, log thô, RTL vendor hay dữ liệu vật lý.

1. Dựng `BASE` theo [quy trình gốc](../compact-resnet8-conv0/REPRODUCE.vi.md) tại `509e34bd46d6c7daca850809d80240b97230cfa6`: tạo oracle, profile raw, `tile.c`, `summary.json`, `work/`, `tb.sv` và `chelsea-gemm.hex`, không chạy lại boot của thí nghiệm cũ. Nguồn: [ResNet8 MLCommons Tiny INT8](https://github.com/mlcommons/tiny/blob/4addd0fa08d216e20637637874e084895f289da4/benchmark/training/image_classification/trained_models/pretrainedResnet_quant.tflite) (Apache-2.0), [Chelsea, Stefan van der Walt](https://github.com/scikit-image/scikit-image/blob/e8a42ba85aaf5fd9322ef9ca51bc21063b22fcae/skimage/data/chelsea.png) (CC0).
2. Dùng **phần Dựng** trong [quy trình overlap](../compact-resnet8-overlap/REPRODUCE.vi.md) tại `270bef7af8c590b9c3824d39b6c38087ff9455fa`. Chạy `stage_pair.py` để xác minh 76 nguồn và tạo hai top, nhưng chỉ cần biên dịch D1 (thay `for arm in D1 D0` bằng `for arm in D1`). `PAIR` dưới đây là `RUN` của bước này. Không chạy D0. Lượt gốc dùng lại đúng executable D1 đã kiểm; Verilator 5.055 devel v5.054-621-gdca5d296d (mod), g++ 14.2.0, hai model SRAM. Chu kỳ clock lý tưởng 12 ns của testbench chỉ dùng để mô phỏng chức năng, không xác nhận STA.
3. `FWROOT` là SDK sạch tại `60e312e632421817802e776a023b0891a0e9b82b`; dùng Arch Clang, LLD và LLVM tools 23.1.4. `CUT` là thư mục này. Đặt trước các biến đường dẫn tuyệt đối `CUT`, `BASE`, `PAIR`, `FWROOT`, `OUT`; `OUT` là thư mục mới ngoài checkout. Chạy bằng Bash, Python không tắt assertion.

```bash
set -euo pipefail
set -o noclobber
umask 077
ulimit -c 0
export BASE FWROOT
(cd "$CUT"; sha256sum -c SHA256SUMS)
(cd "$FWROOT"; sha256sum -c "$CUT/pinned.sha256")
(cd "$BASE"
 printf '%s  %s\n' 517dbada6b6d73fcea171ce7d0542f5a0b02cc87a64302514af24dc9a35f0dca tile.c | sha256sum -c -)
(cd "$PAIR"
 printf '%s  %s\n' 0a58a54c32bc05f0c2081b8b100c1e793d1cb6c910a141a0c05472944b518690 tb_observed.sv \
  9ea6150e0cb0603c3f651208b1d39e5dfeb9b5799c8bae301b3f6d0ac9435a1d D1/r4_soc_history_overlap.sv | sha256sum -c -)
mkdir "$OUT"
cd "$OUT"
for d in N4 N8; do
 mkdir "$d"
 (cd "$d"; patch --fuzz=0 -o tile.c "$BASE/tile.c" "$CUT/$d.diff"; bash "$CUT/make.sh")
done
python3 -B "$CUT/prep.py"
sha256sum "$PAIR/D1/obj/Vtb_r8" N{4,8}/{firmware.bin,firmware.elf,cpu.hex,gemm.hex} > before.sha256
for d in N4 N8; do
 for arm in CPU D1; do
  mode=gemm
  if test "$arm" = CPU; then mode=cpu; fi
  sha256sum -c before.sha256
  timeout 35s "$PAIR/D1/obj/Vtb_r8" +verilator+seed+73 "+IMAGE=$OUT/$d/$mode.hex" \
    > "$d/$arm.log" 2> "$d/$arm.stderr"
  test ! -s "$d/$arm.stderr"
  sha256sum -c before.sha256
 done
done
python3 -B "$CUT/audit.py"
```

## Đọc kết quả

- Hai patch áp **riêng** lên nguồn 16×16 gốc. Mỗi cặp dùng một ELF. Vị trí lệnh Dot4 khác giữa N=4 (`0x60a/0x60e`) và N=8 (`0x60c/0x610`). Cùng vị trí MULH/MUL cho requant (`0x666/0x66a`). Thay compiler hoặc tùy chọn có thể đổi cả PC và thời gian: không nới SHA để hợp thức hóa kết quả.
- Ảnh X từ `0x1000`. A ở `0x1c00`, C ở `0x2000`. W ở `0x2800` có chỉ số byte `k*N+j`, Wt ở `0x3000` có chỉ số `j*28+k`. Cả hai dùng đúng 28×N byte mỗi layout, không cắt thẳng 28×N byte đầu của W cũ có stride 16. Tham số INT32 ở `0x3400`: lấy N từ đầu mỗi dãy 16 phần tử, giữ offset 0, 16, 32. Q ở `0x3800`. Vùng trống quanh tensor dùng byte `0xa5`. Hàm băm khởi đầu 0, lặp `h = (33*h + uint8(Q[j])) mod 2^32` đúng N lần.
- `prep.py` kiểm mã máy, descriptor, giới hạn địa chỉ, dữ liệu và oracle. `audit.py` kiểm lại ảnh RAM, trace WB, marker, thứ tự và địa chỉ đọc, APB, DMA, dữ liệu, trạng thái lõi, dump và vùng bảo vệ. APB chỉ có hướng, địa chỉ và lỗi, không có payload. Số STATUS trong JSON bao gồm hai lượt kiểm tra trước LAUNCH. Đối chiếu `semantic_sha256` sau khi bỏ footer simulator và xếp các dòng RAM theo địa chỉ; thứ tự sự kiện còn lại vẫn phải khớp. Bộ kiểm từ chối 24 sửa đổi trên **bản sao trace** (5 mỗi lượt CPU, 7 mỗi lượt D1), không phải đột biến DUT hay lượt mô phỏng bổ sung.
- [Biên nhận](receipts.txt) ghi SHA lần gốc. Executable Verilator và log thô có thể phụ thuộc đường dẫn hay phiên bản; cần giữ nguyên nguồn, observer, seed và các phép kiểm. Nếu khác, lưu sai khác thay vì coi là tái lập thành công. Kết quả N=16 chỉ để tham chiếu ngoài bốn lượt.
