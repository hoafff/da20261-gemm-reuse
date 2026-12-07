# Kiểm chứng A1-Compact trên r4_soc

Chạy từ gốc repo với một thư mục kết quả mới.

```sh
make compact-regression RUN=build/compact-01
```

| Phép kiểm | Kết quả và phạm vi |
| --- | --- |
| Hai adapter với model Verilog của nhà cung cấp | Đọc ở cạnh tiêu thụ, đổi đủ tám bank, ghi đủ 16 mask, giữ P0 trong bảy cạnh và hoãn P1 khi P0 ghi trùng word. [Test cổng và fabric](../../front-end/dv/tb/tb_compact_ports.sv) |
| Native và DMA | 36 job kiểm 3.004 phần tử C, 17 ca lỗi và 3 tình huống reset. E2 và E1 đều thực thi 441 check. Tiêm carry AGU vào SoC chọn lỗi INTERNAL `0x14`, chặn request và hết nợ DMA. [Native](../../front-end/dv/tb/tb_native_r45.sv) · [DMA](../../front-end/dv/tb/tb_r45_dma.sv) |
| Firmware trên MCU và SRAM banked | Tám shape, mỗi shape chạy polling rồi IRQ. MCU so mọi C với oracle scalar sinh từ seed và tọa độ ma trận. Cả hai lịch đều đọc 120 word A ở `6×32×80`, 138 ở `7×32×73`, 544 ở `7×32×74`. [Firmware](../../front-end/dv/sequences/compact_jobs.c) · [Monitor P0](../../front-end/dv/tb/tb_compact_soc.sv) |
| Optdigits, batch tối đa 32 | 57 lượt boot với firmware của baseline, gồm lô đuôi 5 ảnh. Đọc trực tiếp feature, FC1, activation, FC2 và nhãn từ các bank tại marker của firmware. Cả năm tensor khớp oracle trên 1.797 ảnh. Có 1.733 phân loại đúng và tổng 4.000.450 chu kỳ từ marker 1 đến 6. Hai lớp có K lần lượt là 64 và 32. [Scoreboard](../../front-end/dv/tests/compact_ocr.py) · [Điểm lấy mẫu vật lý](../../front-end/dv/tb/tb_compact_mlp.sv) |
| Formal địa chỉ | SymbiYosys/Yices kiểm hàm RTL dùng trong core/reader trên mọi dải hợp lệ `1 ≤ rm ≤ 8`, `1 ≤ K ≤ 128`. Khi hai đoạn vừa SRAM, các miền word rời nhau và mọi địa chỉ từ index hợp lệ đều < 128 trước khi cắt còn 7 bit. Hai cover chạm word 127 tại 511 B và từ chối giữ tại 518 B. Đường điều khiển tích hợp được kiểm bằng native và firmware. [Harness](../../front-end/formal/compact_addr.sv) |
| Mapping logic trước layout | Yosys/ABC dùng 9T SS 1,62 V / 125 °C với delay target 12.000 ps. Đọc lại netlist cho 55.391 standard cell, tổng area Liberty 799.477,953 µm² và 1 + 8 hard macro. SCC trước mapping bằng 0. SRAM là black box khi map. [Số liệu và hash đầu vào](mapping.json) |

Đối chứng âm thay duy nhất `{rows,4'b0000}` bằng `8'd64` trong `a_chunk_base` ở một checkout thử. `make compact-formal` trả FAIL. Cùng firmware và dữ liệu, job đầu vẫn đọc 120 word A nhưng MCU phát hiện C sai và trả mã 200. Có thể chạy riêng job bằng `python3 front-end/dv/tests/blocks.py --compact --case compact-soc --out build/wrong-offset`. [Hàm đã kiểm](../../front-end/rtl/compact/r4_a_pack.svh) · [Kết quả, phiên bản và dấu vết âm](results.json)

Đầu ra cho back-end là `compact/syn/r4_soc.v` bên trong thư mục RUN. Đợt tích hợp này kiểm Compact và chạy lại ba profile baseline. Phép đối chứng PPA với A1 cố định và Stream-0B trên cùng flow vật lý còn mở. Chưa có layout sau route, SPEF hoặc slack toàn chip. Floorplan, placement, CTS và global route đã chạy ở đợt kế tiếp. [Layout và thử nghiệm reset](layout/README.md). Hai timing view còn thiếu là SRAM22 và OpenRAM ở SS 1,62 V / 125 °C. [Điều kiện nghiệm thu IC-PHY-01](../../SPEC.md#nghiệm-thu-vật-lý-toàn-soc)
