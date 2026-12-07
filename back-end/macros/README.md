# Giao diện hard macro

| Instance | Tín hiệu và độ trễ | Cách kiểm trước khi thay model |
| --- | --- | --- |
| `r4_soc.core.u_operand` | 128 word × 32, 1RW, địa chỉ word 7 bit. Cạnh lên chốt đọc hoặc ghi, byte mask active-high. Q giữ khi ghi/idle. Scheduler chỉ cấp một thao tác mỗi cạnh. | `tb_macro_ports` thử địa chỉ biên, mọi mask và giữ Q. `tb_native_r45` kiểm thẻ đọc về, gather/tail và stall. |
| `r4_soc.fabric.u_sysram` | 4096 word × 32, P0 1RW địa chỉ 12 bit có 4 byte-enable. P1 1R cùng clock, Q riêng được giữ khi port idle. Không reset nội dung hoặc output RAM. | `tb_fabric` so toàn RAM với model độc lập. P0/P1 có thể cùng đọc một word hoặc ghi/đọc khác word. Nếu ghi P0 hợp lệ trùng địa chỉ lấy lệnh, fabric hạ fetch_ready và thử lại P1. |
| `r4_soc.core` | Khối mềm gồm 4 Dot4, pipeline tag/accum, FIFO 2/8 và SRAM toán hạng. Biên gồm command/ready, kích thước M/N/K, hai stream data/keep/last và status/tag. | Chạy native ở cả ba profile, OCR hai lớp và kiểm các enable khi backpressure. Quyết định có làm hard macro cho cả core sau khi có area, pin density và yêu cầu tái sử dụng. |

Bộ nhớ nằm trong hai module tên ổn định. `rtl/soc.f` chọn hai RAM hành vi của baseline. `rtl/compact.f` chọn adapter 1RW và 1RW+1R dùng trong mô phỏng macro và tổng hợp ASIC. Adapter system chốt số bank và giữ Q riêng cho mỗi cổng khi idle/ghi. Model OpenRAM vô hiệu Q sau cạnh lên nên test lấy mẫu ở cạnh lên của thanh ghi tiêu thụ response trước đó. Các chân PG để nối theo LEF khi làm PDN gồm `vdd/vss` (operand) và `vccd1/vssd1` (system). [Hai adapter](../../front-end/rtl/sky130) · [Model chức năng có khóa nguồn](../../vendor/sky130-sram/README.md) · [Test biên cổng](../../front-end/dv/tb/tb_compact_ports.sv)

## Hai master cho layout của A1-Compact

| Master vật lý | Cách dùng | Tình trạng Liberty ở SS 1,62 V / 125 °C |
| --- | --- | --- |
| `sram22_128x32m4w8` | 1 instance, 512 B, 1RW, bốn byte-enable, Q đọc sau cạnh lên. | Còn thiếu. View SS công bố ở 1,60 V / 100 °C. [Bộ view SRAM22 đã đối chiếu](https://github.com/rahulk29/sram22_sky130_macros/tree/de0a9a7cdabf941c807a5ab35864f80d97fccfea/sram22_128x32m4w8) |
| `sky130_sram_2kbyte_1rw1r_32x512_8` | 8 bank, tổng 16 KiB. Mỗi bank có P0 1RW và P1 1R. Hai cổng nhận địa chỉ tại cạnh lên, trả Q sau cạnh xuống. | Còn thiếu. Gói Volare `0fe599b2` cung cấp Liberty TT 1,80 V / 25 °C. [Gói PDK](https://github.com/chipfoundry/volare/releases/download/sky130-0fe599b2afb6708d281543108caf8310912f54af/sky130_sram_macros.tar.zst) · [Log tạo Liberty TT bằng mô hình giải tích](https://github.com/VLSIDA/sky130_sram_macros/blob/965df150c754fe2b3f93a0bd1f9883eb114279b2/sky130_sram_2kbyte_1rw1r_32x512_8/sky130_sram_2kbyte_1rw1r_32x512_8.log#L40) |

Với địa chỉ word 12 bit, `[11:9]` chọn bank, `[8:0]` chọn word. Adapter phải chốt bank đọc riêng cho từng cổng, bảo toàn Q ở biên wrapper khi idle/ghi và trả đúng dữ liệu tại cạnh bên nhận lấy response. Với backpressure, đối chiếu dữ liệu với giao dịch đã nhận trước đó. Thử nghiệm ở `posedge + 1 ns` quan sát bank OpenRAM trước cạnh phát Q. Kiểm tích hợp phải theo đúng handshake của CPU, DMA và fetch. [Fabric](../../front-end/rtl/soc/fabric/r4_fabric.sv) · [vPlan](../../report/verification-plan.md)

Trong manifest, `technology_master` và `views` mô tả các wrapper hành vi của baseline. `physical_target` ghi adapter Compact đã tích hợp, master, số instance, model Verilog và PVT nghiệm thu. `ss_liberty_at_target_pvt: null` nghĩa là đang chờ Liberty ở đúng SS cho master đó. Khi nhận view từ lab hoặc characterize từ netlist transistor với PDK tương ứng, đối chiếu master, PVT, pin/arc, release vật lý và ghi SHA-256. [Manifest](manifest.json) · [Hai wrapper RTL](../../front-end/rtl/macros) · [Bộ view standard-cell](../tech/sky130/README.md)

## Kiểm tra bộ PDK từ lab

Gói `pdk130.zip` có SHA-256 `2585963aef42a0d7915953898a693fab2ad22553291446327f5ca6d8e4b133cf`. Cả bảy thành viên trùng byte với manifest SKY130 9T. Mỗi Liberty FF, TT, SS có 112 standard cell. Hai master SRAM đang chờ Liberty SS 1,62 V / 125 °C đúng release. Gói Viterbi cũng dùng cùng bảy tệp. Log của dự án Viterbi ghi tQuantus tìm thấy CAPMODEL và RESMODEL của `qrcTechFile_RCgen` ở RC 25 °C. SPEF ứng dụng này gắn với dây của `viterbi_decoder_top`. [Manifest bảy tệp](../tech/sky130/manifest.tsv)

Để bắt đầu characterization, phép thử ngspice dùng model thiết bị ở section `ss` của bản Volare `0fe599b2`, nguồn 1,62 V và nhiệt độ 125 °C. Nó dùng một bitcell từ mỗi netlist, ghi hai giá trị và đo điện áp lưu cùng chênh lệch bitline khi đọc. Fixture SRAM22 dùng tên PMOS latch chính thức thay alias legacy trong đúng bản PDK. Bộ giải mã, sense amplifier, tải thực và ký sinh của macro cần được đưa vào đợt đo timing toàn macro. [Phép thử bitcell](bitcell_smoke.py) · [Bằng chứng thực chạy](../../evidence/compact/layout/README.md)

Một lệnh chạy lại phép thử, khi thư mục `views` chứa hai netlist gốc và cây device model đã đủ include, là

```sh
python3 back-end/macros/bitcell_smoke.py --sram-views "/path/to/views" \
    --device-lib "/path/to/sky130A/libs.tech/ngspice/sky130.lib.spice" --out build/bitcells-01
```
