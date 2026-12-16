# Dựng lại cặp Chelsea D0/D1

Dựng oracle, firmware tinh khiết và profile raw đúng [lần Conv0 gốc 509e34b](../compact-resnet8-conv0/REPRODUCE.vi.md), không áp patch firmware requant. Dùng SDK `60e312e632421817802e776a023b0891a0e9b82b`, đầu vào RC1 `ba8a9f4588066363c75e1fbb8246efca2264319a` và script stage trong checkout `9796bb2eccb4771c404ca6f840f8cb461d099343`. Toolchain lần đo: Arch Clang/LLD 23.1.4; Verilator 5.055 devel v5.054-621-gdca5d296d (mod), g++ 14.2.0. Đây là gói văn bản, không có hình ảnh, trọng số, firmware nhị phân, RTL vendor/SRAM, log thô hay dữ liệu thiết kế vật lý.

## Dựng

Các biến CUT, RC1, RAW, BASE, RUN dưới đây trỏ lần lượt tới thư mục này, checkout RC1, kết quả stage raw của lần gốc, gói build/oracle của lần gốc, và thư mục kết quả **chưa tồn tại**. Dùng đường dẫn tuyệt đối ở thời điểm chạy; không mang filelist nguồn từ máy khác với đường dẫn cũ.

```sh
python3 -B "$CUT/stage_pair.py" "$RC1" "$RAW" "$BASE/tb.sv" "$BASE/chelsea-gemm.hex" "$RUN"
cd "$RC1/front-end"
for arm in D1 D0; do
  verilator --binary --timing --assert -j 2 --top-module tb_r8 \
    -Wno-fatal -Wno-WIDTHEXPAND -Wno-WIDTHTRUNC -Wno-TIMESCALEMOD \
    -MAKEFLAGS 'VK_PCH_FAST= VK_PCH_SLOW= VK_PCH_I_FAST= VK_PCH_I_SLOW= OBJCACHE=' \
    --Mdir "$RUN/$arm/obj" --timescale 1ns/1ps -Idv/tb standalone/sim/vendor_fix.vlt \
    -DR4_MACRO_SIM -f "$RUN/$arm/compact.f" \
    ../vendor/sky130-sram/sram22/sram22_128x32m4w8.v \
    ../vendor/sky130-sram/openram/sky130_sram_2kbyte_1rw1r_32x512_8.v \
    "$RUN/tb_observed.sv" > "$RUN/$arm/build.log" 2>&1 || exit 1
done
```

`stage_pair.py` xác minh cùng core, 76 SHA-256 của source locks, sau đó chỉ thay bit binding trong bản sao top D0; giữ nguyên filelist trừ đường dẫn top. Kiểm cùng SHA RAM GEMM trước cả hai lượt. Kiểm mô phỏng đã ghi đúng PROFILE 1/0, hai build pin [inputs-and-receipts.txt](inputs-and-receipts.txt); binary tự dựng có thể khác SHA do đường dẫn hoặc tool, không bỏ qua các gate nguồn và oracle.

## Chạy và chấm

1. Chạy D1 trước bằng `timeout 35s "$RUN/D1/obj/Vtb_r8" +verilator+seed+73 "+IMAGE=$RUN/chelsea.hex"`, lưu log/stdout riêng. Giữ cùng 4 cạnh reset, cùng seed, cùng mode GEMM ở 0xf8c. So các dòng quan sát của D1 với replay clean cùng firmware/RAM đã kiểm chứng (nếu có log), bỏ `PROFILE` và `ABX` mới cùng footer bắt đầu `- `. Lần đo yêu cầu tất cả dòng quan sát còn lại trùng; nếu không có log clean, dùng `results.json` và oracle/protocol, không tuyên bố đối chiếu byte. Nếu không đạt cổng D1 thì dừng.
2. Chạy đúng một D0 tương tự với `$RUN/D0/obj/Vtb_r8`, vẫn cùng `$RUN/chelsea.hex` và seed. Lưu cả stderr, exit và raw log. Dòng `ABX`: tick, state, panel, chunk, Kbase, SRAM re/we, response, B slab write, issue, commit, overlap phase, native handshake, reader B. Bộ đếm giao thực là AND của cờ SRAM re và B slab write cùng dòng. Không cộng với giao của response và B slab write, hai tập có thể giao nhau. Trong phép đo, per-panel giao đọc A/ghi B = 27/26/27/26. Theo mỗi nhóm K4, số tick LOAD_B trùng, bỏ riêng 1 PLAN + 9 READ_WORDS.
3. Kiểm từng pha bằng tick CPU ghi marker 1…4 đủ word vào 0xf90; LAUNCH→DONE là hiệu tick, không gồm gọi, trả về. Phát lại từng byte write mask cho CPU/DMA vào bản sao của ảnh RAM ban đầu; kiểm mọi byte tensor A/C/Q và 4.096 word cuối trước khi so chu kỳ. So SHA theo cùng oracle signed scalar và lát cắt Q C++ như lần gốc. Kiểm lệnh P0 không trùng master, REQ/RET đúng +1 tick, địa chỉ/loại/giá trị từng giao dịch cùng thứ tự giữa hai arm khi bỏ tick, mỗi panel có 64 phản hồi ghi C; phản hồi thứ 64 cùng tick với ACK tương ứng. APB bỏ đọc trạng thái 0x4000101c rồi so chuỗi địa chỉ/loại/err; không coi không có dữ liệu payload được log là proof cùng data APB. Xác nhận EXIT=0 và checksum được tính lại từ Q thực sự ghi.
4. Kết quả danh định và số đo trong [README](README.vi.md) và [results.json](results.json). Không đổi seed, shape, compiler, FPGA/timing constraints để sửa thất bại. Ghi lại các ca lỗi nếu có.

Cặp mô phỏng xác lập lợi ích trong chương trình đo này, không xác lập tổng quát Fmax, điện năng hay timing signoff. Monitor là chỉ đọc, không thay đổi tín hiệu RTL và dùng đúng một mã ở cả hai arm.
