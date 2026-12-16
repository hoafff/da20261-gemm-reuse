# Tái lập dải Conv0 M16/M32

Dùng **đúng nguồn dải Conv0** [ở 984fd8592c66791af7e90b465c30c9aed5981712](https://github.com/hoafff/da20261-gemm-reuse/tree/984fd8592c66791af7e90b465c30c9aed5981712/research/compact-resnet8-strip) làm `STRIP_CUT`. Theo [quy trình gốc](../compact-resnet8-strip/REPRODUCE.vi.md) để có `BASE` (ảnh RAM Chelsea gốc, oracle signed/đối chiếu C++ TFLite), stage RC1/D1 và dựng observer Verilator chỉ tới khi có executable `D1_EXE`. **Không chạy** các boot M8/M16 cũ và không sửa observer. `observe.py` gốc blob `bf32a7ab53a56e50890bdaf5a04ceba2ca362f53` chỉ tăng giới hạn monitor lên bốn job, đủ cho cả hai lịch mới. Pin model MLCommons Tiny ResNet8, ảnh Chelsea của Stefan van der Walt (CC0), 76 nguồn RC1 và công cụ trong quy trình cũ. Dùng cùng `FWROOT` SDK `60e312e632421817802e776a023b0891a0e9b82b`, Arch Clang/LLD/LLVM 23.1.4, Verilator 5.055 devel `v5.054-621-gdca5d296d` (mod) và g++ 14.2.0; 12 ns là clock mô phỏng chức năng.

Tất cả biến đường dẫn là tuyệt đối. `CUT` là thư mục này, `OUT32` là thư mục mới ngoài checkout; giữ kết quả cũ. Mã nguồn mới chỉ sửa bốn dòng chọn mode, số lát, descriptor và cách chọn descriptor, không sửa kernel. Mode `0xf8c` bằng 2/3/4/5 lần lượt là M16 D1/CPU, M32 D1/CPU. Hai bố trí còn nguyên bộ nhớ đầu vào, lần lượt dùng 2/1 nhóm C; M32 C chạm nhưng không chồng W. Chặn đọc C trước khi `gemm_run(POLL)` trả thành công, tiêu thụ tuần tự Q và giữ 512 B Q tới EXIT.

```bash
set -euo pipefail
set -o noclobber
ulimit -c 0
export BASE FWROOT
(cd "$CUT"; sha256sum -c SHA256SUMS)
(cd "$FWROOT"; sha256sum -c "$CUT/pinned.sha256")
(cd "$STRIP_CUT"
  printf '%s  %s\n' 4ae0ad2796a739bd5f34e3612e893a1279d3bddfbb5ef6d883de7df8df211bd3 tile.c |
    sha256sum -c -
)
mkdir "$OUT32"
cd "$OUT32"
patch --fuzz=0 -o tile.c "$STRIP_CUT/tile.c" "$CUT/patch.diff"
bash "$CUT/make.sh"
python3 -B "$CUT/setup.py"
sha256sum firmware.{elf,bin} "$D1_EXE" M*.hex > before.sha256
for arm in M16-CPU M16-D1 M32-CPU M32-D1; do
  timeout 60s "$D1_EXE" +verilator+seed+73 "+IMAGE=$OUT32/$arm.hex" > "$arm.log" 2> "$arm.stderr"
  test ! -s "$arm.stderr"
  sha256sum -c before.sha256
done
python3 -B "$CUT/audit.py"
```

Không tắt assert của Python. Bộ kiểm so toàn A và signed C từng nhóm trước khi ghi đè, 512 byte Q và thứ tự đọc, toàn RAM, nợ DMA/owner/+1/8 ACK, marker nop, lệnh Dot4 và các truy cập APB không payload. Đối chứng âm chỉ thay bản sao log, không phát lại mô phỏng. [Receipts](receipts.txt) neo đúng bốn lần gốc; raw SHA filelist, executable và log có thể phụ thuộc đường dẫn/footer. SHA chuẩn hóa trong [kết quả](results.json) sắp xếp tập dòng sau bỏ footer; kiểm tick và quan hệ DMA tách riêng. Dừng và lưu sai khác, không thêm seed/rerun để ép khớp. Gói chỉ có văn bản và mã nguồn thí nghiệm, không kèm ảnh, model, vendor, firmware nhị phân hay log.
