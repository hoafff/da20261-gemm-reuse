# Tái lập bốn lượt hold-layout

Làm ở scratch sạch. Gói không chứa ảnh/tensor, ELF/ảnh RAM, bộ mô phỏng, log, RTL vendor hay kết quả vật lý. Mọi source bên ngoài chỉ lấy theo quyền sẵn có. Các biến chỉ đường dẫn tuyệt đối.

1. Theo [recipe Qpack tại aa050a0](https://github.com/hoafff/da20261-gemm-reuse/blob/aa050a05d23ac3fc078a81e7193065c98caa18ef/research/compact-resnet8-qpack/REPRODUCE.vi.md) **đến hết tạo ảnh RAM, dừng trước boot**. `QPACK_RUN` là thư mục đó, đã có `packed/tile.c`, `packed/M16-CPU.hex`, `packed/M16-D1.hex` và `locked.ld`. Giữ các biến `BASE` (golden Conv0), `STRIP_CUT` ([strip tại 984fd85](https://github.com/hoafff/da20261-gemm-reuse/tree/984fd8592c66791af7e90b465c30c9aed5981712/research/compact-resnet8-strip)), `SBASE` (bộ D1 profile quan sát nhiều job) và `FWROOT` (SDK sạch tại 60e312e).
2. `CUT` là thư mục này, `RUN` là thư mục scratch mới. Dùng Clang/LLD/LLVM 23.1.4 (Arch), Verilator 5.055 devel v5.054-621-gdca5d296d (mod), g++ 14.2.0 và seed 73, xem pin trong [receipts](receipts.txt). Cờ build từ make.sh của strip đã pin không đổi, chỉ dùng linker script khóa của Qpack. Không dùng compiler/ELF hay input khác nếu không khớp hash.

```bash
set -euo pipefail
set -o noclobber
ulimit -c 0
export BASE STRIP_CUT FWROOT
(cd "$CUT"; sha256sum -c SHA256SUMS)
(cd "$FWROOT"; sha256sum -c "$STRIP_CUT/pinned.sha256")
mkdir "$RUN"
cd "$RUN"
mkdir base hoist
cp "$QPACK_RUN/packed/tile.c" base/tile.c
cp "$QPACK_RUN/locked.ld" locked.ld
patch --fuzz=0 -o hoist/tile.c base/tile.c "$CUT/quant-hoist.patch"
export LOCKED_LD="$RUN/locked.ld"
sed 's|\$BSP/ram.ld|$LOCKED_LD|' "$STRIP_CUT/make.sh" > build_locked.sh
for v in base hoist; do (cd "$v"; timeout 45s bash "$RUN/build_locked.sh"); done
SIM="$SBASE/obj/Vtb_r8"
python3 -B "$CUT/prepare.py" --sim "$SIM" --packed "$QPACK_RUN/packed"
```

Stage kiểm exact BIN/ELF, bảng symbol, bounds/stack, PC và lệnh chung; bốn ảnh RAM có hash đúng. So khác mode tại một địa chỉ duy nhất trong từng cặp. Nếu không khớp thì dừng, không đổi khoá bố trí hoặc cờ link để lấy số thay thế.

3. Bản ghi gồm đúng hai lượt D1 và đúng hai lượt CPU, tách [prereg D1](D1-PREREG.txt) và [prereg CPU](CPU-PREREG.txt). Chạy D1 trước, sau đó CPU đối chứng; chỉ chạy CPU bản mới khi strict gate lịch sử 59.028 chu kỳ đạt. Không chạy thêm seed/variant trong recipe này.

```bash
cd "$RUN"
boot() {
  local name=$1
  timeout 35s "$SIM" +verilator+seed+73 "+IMAGE=$RUN/$name.hex" \
    > "$name.log" 2> "$name.stderr"
  test ! -s "$name.stderr"
  grep '^END_R8 ' "$name.log"
}
boot base/M16-D1
boot hoist/M16-D1
boot base/M16-CPU
python3 -B "$CUT/review.py" --cpu-base-only
boot hoist/M16-CPU
python3 -B "$CUT/review.py"
```

`review.py` tái sử dụng oracle/trình phát lại P0 và DMA của strip đúng revision; kiểm mọi word RAM, C của từng job **trước tái dùng**, Q và các PC đọc/ghi, loại quyền P0/DMA và pending response, thứ tự actual readback, không đọc Q sớm, exact event timing, byte mode/chung ELF và mọi truy cập frame. Hash quan sát giữ nguyên thứ tự tất cả dòng sự kiện, bỏ footer Verilator chứa thời gian máy host. Bản đóng gói đã phát lại **chỉ log đã lưu** để kiểm recipe mà không biên dịch hoặc chạy EDA lần nữa. Hồ sơ gốc giữ cả việc sửa checker cho nhảy theo lần retire kế tiếp và lỗi quote shell trước khi có simulator launch; hai lượt D1 thật và hai lượt CPU thật không chạy lại. Bốn biến đổi log ngoại tuyến thử độ nhạy kiểm metadata, thứ tự đọc Q, return và mất DMA response, không phải thêm biến thể RTL.
