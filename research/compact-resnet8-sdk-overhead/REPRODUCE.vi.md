# Tái lập bốn boot đối chứng SDK

Gói chỉ có văn bản. Không mang theo executable, firmware nhị phân, ảnh/trọng số, model, RTL vendor, log gốc hoặc thiết kế vật lý.

## Phục hồi nguồn và hai ảnh RAM cũ

Dùng [Conv0 N4/N8](../compact-resnet8-narrow/REPRODUCE.vi.md) tại `3393a1534915b8e63bdce6b393577d7972947451`: dựng oracle Conv0 (nền `509e34bd46d6c7daca850809d80240b97230cfa6`), thiết lập profile RC1 và compile D1, build hai ứng dụng size N4/N8 với Clang/LLD/LLVM 23.1.4 trên Arch, chạy prep.py để tạo ảnh RAM cũ. **Dừng trước vòng chạy sim trong hướng dẫn gốc** (không chạy CPU/D0 hoặc phép đo khác). Xuất `BASE` từ lần Conv0 gốc, giữ lại `OUT` của lần N4/N8 làm `NARROW_RUN` và `PAIR` cho executable D1. Lượt đo dùng exact D1 `ea84f708…`; executable dựng lại có thể khác byte do tool/path, phải khớp mô tả profile/testbench và mọi gate chức năng.

## Tạo và build SDK ứng viên

Đặt đường dẫn tuyệt đối cho `CUT` (thư mục này), `NARROW_CUT` (thư mục công bố N4/N8), `FWROOT` (SDK sạch 60e312e632421817802e776a023b0891a0e9b82b), `NARROW_RUN` và `RUN` (thư mục mới ngoài các checkout). Dùng lại đoạn build `make.sh` của N4/N8, tạo một bản sao của script chỉ thay đối số source SDK đã sửa. Đừng áp patch trong checkout.

```bash
set -euo pipefail
set -o noclobber
umask 077
ulimit -c 0
export BASE FWROOT NARROW_CUT NARROW_RUN
(cd "$CUT"; sha256sum -c SHA256SUMS)
(cd "$FWROOT"; sha256sum -c "$NARROW_CUT/pinned.sha256")
mkdir "$RUN"
cd "$RUN"
mkdir old new
cp "$FWROOT/software/apps/optdigits_mlp/job-identified.c" old/
cp old/job-identified.c new/
(cd new; patch --fuzz=0 -p0 < "$CUT/sdk-m1-arithmetic.patch")
python3 -B "$CUT/prove.py" > proof.json
export SDK_VARIANT_SOURCE="$RUN/new/job-identified.c"
sed 's|\$FWROOT/software/apps/optdigits_mlp/job-identified.c|$SDK_VARIANT_SOURCE|' \
  "$NARROW_CUT/make.sh" > build_variant.sh
for n in N4 N8; do
  mkdir "old/$n" "new/$n"
  cp "$NARROW_RUN/$n"/firmware.{bin,elf,nm,dump} "$NARROW_RUN/$n/gemm.hex" "old/$n/"
  cp "$NARROW_RUN/$n/tile.c" "new/$n/"
  (cd "new/$n"; bash "$RUN/build_variant.sh")
done
python3 -B "$CUT/pack.py"
```

`prove.py` phải khớp source cũ và mới, kiểm chính xác ba sửa đổi có thể đảo ngược và miền số học. `pack.py` kiểm baseline lẫn mới ở mỗi N bằng SHA ELF/BIN, giữ descriptor/mode/nội dung RAM từ 0xf80, chuyển duy nhất text/rodata và đệm code `0xa5`. BSS `[0x6f8,0x748)`→`[0x71c,0x76c)`, stack/mailbox giữ giới hạn. Firmware mới dịch PC đúng như bảng audit (giữ ISA hiện có, không thêm opcode); khác SHA không được coi là tái lập chính xác.

## Chạy, đối chiếu

Chạy tuần tự N4 old/new rồi N8 old/new, đúng bốn boot, timeout 35 s, `+verilator+seed+73`. `RUN` là thư mục vừa chuẩn bị.

```bash
cd "$RUN"
for n in N4 N8; do
  for v in old new; do
    arm="$v/$n"
    timeout 35s "$PAIR/D1/obj/Vtb_r8" +verilator+seed+73 "+IMAGE=$RUN/$arm/gemm.hex" \
      > "$arm/sim.log" 2> "$arm/sim.stderr"
    test ! -s "$arm/sim.stderr"
    grep '^END_R8 ' "$arm/sim.log"
  done
done
python3 -B "$CUT/review.py"
```

Hai baseline phải khớp normalized digest của nghiệm N4/N8; nếu đã có log gốc, đối chiếu mọi dòng quan sát trừ footer simulator trước khi chạy cặp mới. `review.py` dùng đối chiếu trace N4/N8 với offset chương trình mới, replay SRAM/guard, check PC và số MUL. Trace chuẩn hóa bỏ footer và sắp RAM theo địa chỉ, các sự kiện khác giữ thứ tự. Giữ log lỗi thay vì sửa seed, tool hoặc profile. Kết quả chỉ với ba phép rút gọn số học danh định, thử ở hai width; không có ca runtime fault/IRQ mới, không phải benchmark mạng đầy đủ.
