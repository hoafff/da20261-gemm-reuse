# Dựng và kiểm cặp firmware cho dải M16 Chelsea

Gói chỉ có văn bản. Không chứa firmware nhị phân, ảnh, tensor, model, log thô, RTL vendor hay dữ liệu signoff.

1. Phục hồi [quy trình strip](../compact-resnet8-strip/REPRODUCE.vi.md) ở `984fd85` **đến hết bước tạo ảnh RAM**, không chạy vòng cũ M8/M16. Giữ `BASE` chứa oracle Conv0 gốc và `STRIP_CUT` trỏ tới thư mục công bố strip. `SBASE` là output đã dựng lần đó, chứa firmware gốc, hai file `M16-{CPU,D1}.hex` và executable D1 multi-job. Dùng nguyên SDK `60e312e632421817802e776a023b0891a0e9b82b`, Arch Clang/LLD/LLVM 23.1.4 và Verilator 5.055 devel v5.054-621-gdca5d296d (mod), g++ 14.2.0. SHA binary mô phỏng là của lần đo, có thể đổi khi dựng độc lập; không nới gate logic, model hoặc profile để ép đạt.
2. `CUT` trỏ thư mục này. Tạo `RUN` mới ngoài checkout, tất cả đường dẫn tuyệt đối. Không tắt assert Python. `FWROOT` và `BASE` như quy trình strip.

```bash
set -euo pipefail
set -o noclobber
ulimit -c 0
export BASE FWROOT STRIP_CUT
(cd "$CUT"; sha256sum -c SHA256SUMS)
(cd "$FWROOT"; sha256sum -c "$STRIP_CUT/pinned.sha256")
mkdir "$RUN"
cd "$RUN"
mkdir old new
cp "$STRIP_CUT/tile.c" old/
cp old/tile.c new/
cp "$SBASE"/firmware.{bin,elf,nm,dump} "$SBASE"/M16-{CPU,D1}.hex old/
(cd new; patch --fuzz=0 -p0 < "$CUT/requant.patch"; bash "$STRIP_CUT/make.sh")
python3 -B "$CUT/pack.py"
python3 -B "$CUT/modelcheck.py" > modelcheck.txt
clang -std=c17 -Wall -Wextra -Werror -O2 -fsanitize=undefined -fno-sanitize-recover=all \
  "$CUT/witness.c" -o witness
./witness
```

`pack.py` yêu cầu ELF/BIN chính xác, cùng ảnh ban đầu trừ code/đệm trong vùng dưới 0xf80, chỉ khác byte mode 0xf8c trong từng cặp. `modelcheck.py` kiểm 16 kênh và 512 Q bằng oracle C++. Witness phần mềm dùng C và int64 mô hình phép MULH có dấu; hai kết quả witness (rounding sai nếu bỏ +1 và clip trên) không phải ca chạy RTL.

3. Chạy đúng bốn boot bằng một executable D1 multi-job, cờ `+verilator+seed+73`: old CPU, old D1, new CPU, new D1. Trước cặp mới phải đối chiếu normalized digest cặp cũ với `STRIP_CUT/results.json`, và nếu có log gốc, so toàn bộ dòng quan sát trừ footer. Lưu stderr và các lượt lỗi. Không chạy thêm M8, M32 hoặc đổi seed sau mismatch.

```bash
cd "$RUN"
for v in old new; do
  for arm in CPU D1; do
    f="$v/M16-$arm"
    timeout 35s "$SBASE/obj/Vtb_r8" +verilator+seed+73 "+IMAGE=$RUN/$f.hex" \
      > "$f.log" 2> "$f.stderr"
    test ! -s "$f.stderr"
    grep '^END_R8 ' "$f.log"
  done
  if test "$v" = old; then python3 -B "$CUT/check_old.py"; fi
done
python3 -B "$CUT/review.py"
```

Digest bỏ footer `- ` và sort toàn bộ dòng như script strip; thứ tự theo tick và giao dịch phải được kiểm riêng. `review.py` cũng kiểm mã máy so disassembly, khác vùng code/BSS, A/C tại marker, full Q/mask/guard, DMA/APB theo job, ảnh hoạt động khớp oracle và byte-identical consumer. Các địa chỉ trong số đo chỉ dành cho đúng hai ELF. Không gọi việc đổi vị trí PC là bằng chứng tách riêng fetch latency hoặc timing vật lý.
