# Tái lập Q packing của strip M16

Gói chỉ gồm văn bản. Không kèm firmware nhị phân, dữ liệu input/Q, log thô, vendor hoặc dữ liệu vật lý.

1. Dựng [Conv0 strip](../compact-resnet8-strip/REPRODUCE.vi.md) tại `984fd8592c66791af7e90b465c30c9aed5981712` **đến hết tạo ảnh RAM**, dừng trước các boot trong hướng dẫn đó. Có `BASE` (oracle Conv0 Chelsea và dữ liệu gốc), `STRIP_CUT` (mã strip), `SBASE` (ELF/ảnh cũ và D1 multi-job executable). Source one-MULH lấy bằng patch từ `17eba6dbca26e6a00f0d23d1c5ff325b85a7a5e7`; `REQUANT_CUT` trỏ gói đó. `FWROOT` là SDK sạch tại `60e312e632421817802e776a023b0891a0e9b82b`. Dùng đúng Clang/LLD/LLVM 23.1.4 (Arch), mô phỏng Verilator 5.055 devel v5.054-621-gdca5d296d (mod), g++ 14.2.0, và seed 73. Executable SHA trong biên nhận chỉ định danh lần đo; không có quyền bỏ gate tái lập nếu tự build ra byte khác.
2. `CUT` là thư mục này; `RUN` mới bên ngoài checkout. Tất cả các biến đường dẫn là tuyệt đối. Dùng Bash và không tắt assert Python.

```bash
set -euo pipefail
set -o noclobber
ulimit -c 0
export BASE FWROOT STRIP_CUT SBASE REQUANT_CUT
(cd "$CUT"; sha256sum -c SHA256SUMS)
(cd "$FWROOT"; sha256sum -c "$STRIP_CUT/pinned.sha256")
mkdir "$RUN"
cd "$RUN"
mkdir byte packed
cp "$FWROOT/software/sdk/bsp/ram.ld" original.ld
patch --fuzz=0 -o one-mulh.c "$STRIP_CUT/tile.c" "$REQUANT_CUT/requant.patch"
python3 -B "$CUT/generate.py"
export LOCKED_LD="$RUN/locked.ld"
sed 's|\$BSP/ram.ld|$LOCKED_LD|' "$STRIP_CUT/make.sh" > build_locked.sh
for arm in byte packed; do
  (cd "$arm"; bash "$RUN/build_locked.sh")
done
python3 -B "$CUT/verify_static.py"
python3 -B "$CUT/pack.py"
```

Kiểm byte trong ELFs, địa chỉ hàm/marker/caller/BSS, đối chiếu code ngoài epilogue, số lệnh truy cập trong loop và s0, kiểm lý thuyết tạo word little-endian. `pack.py` thay đúng vùng firmware và padding trong bốn ảnh, giữ A/X/W/Wᵀ/param/sentinel, địa chỉ Q và mode; trong mỗi cặp ảnh khác một byte mode. Không áp linker script vào SDK/checkout mặc định.

3. Chạy đúng bốn boot M16 trên một executable (sau chuẩn bị): byte CPU/D1, packed CPU/D1. Không chạy M8, M32 hay một consumer kiểu fuse hash. Dùng thời hạn 35 giây, lưu nguyên stdout/stderr, dừng nếu lỗi.

```bash
cd "$RUN"
for v in byte packed; do
  for a in CPU D1; do
    name="$v/M16-$a"
    timeout 35s "$SBASE/obj/Vtb_r8" +verilator+seed+73 "+IMAGE=$RUN/$name.hex" \
      > "$name.log" 2> "$name.stderr"
    test ! -s "$name.stderr"
    grep '^END_R8 ' "$name.log"
  done
done
python3 -B "$CUT/review.py"
```

`review.py` sử dụng oracle/kiểm giao thức của strip đã khóa, chỉ thay layout ELF và chuẩn độ rộng/địa chỉ Q. Chấm đúng byte Q từng vùng, đọc lại với PC của LBU hoặc C.LW, phát lại RAM/mask/guard và xác nhận toán tử WB ở vị trí đã giải mã. So chặng pack/compute tương đối, DMA/APB/ABX và overhead stack ngoài truy cập Q. Digest quan sát sort các dòng bỏ footer rồi băm như strip; thứ tự theo tick/chủ sở hữu được kiểm riêng. Các thử đổi một byte hoặc thứ tự byte chỉ là kiểm host cho checksum, không phải đột biến RTL/nâng credit chạy. Nếu sai, lưu chứng cứ và không đổi tool/seed/layout để ép gate. Phạm vi là cùng chương trình và RTL với Q resident, một consumer sau producer, không đo concurrent hoặc partial read.
