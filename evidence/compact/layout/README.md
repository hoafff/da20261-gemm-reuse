# Layout thử nghiệm của toàn r4_soc

A1-Compact dùng một SRAM22 512 B và tám bank OpenRAM 2 KiB. OpenROAD v2.0-17598-ga008522d8 đọc netlist đã map bằng SKY130 9T SS **1,62 V / 125 °C**, chu kỳ 12 ns. Cả hai SRAM dùng abstract LEF thật. Timing của chúng ở corner này còn thiếu. IC-PHY-01 đang mở. [Tiêu chí nghiệm thu](../../../SPEC.md#nghiệm-thu-vật-lý-toàn-soc) · [Chạy lại](../../../back-end/layout/README.md)

![Placement sau CTS, với các bank ở hai phía của vùng logic](placement.png)

[Đợt tiếp theo đã căn chân SRAM, chỉnh stripe nguồn và đo ECO fanout.](pin-access/README.md) Các số liệu bên dưới sử dụng floorplan ban đầu tại commit `055f414`.

## Floorplan và kết nối

Die thử nghiệm 3.000 × 1.550 µm (4,65 mm²). Tổng diện tích abstract của chín macro là 2,369795 mm². Netlist nhập vào có 55.391 standard cell, được đối chiếu với số cell sau tổng hợp. Hai hàng bank dành hành lang giữa cho logic. Vùng chừa 10 µm quanh mỗi macro để lại 1.275 đoạn hàng standard cell. Đã đặt ba chân tín hiệu cấp top. Mở lại ODB từ gói checkpoint bằng một tiến trình mới cho 56.179 instance đã đặt và 302.235 guide trên 57.496 net của bản sửa reset. Hai TIEHI riêng lái hai đầu vào hằng 1, kể cả chân rstb của SRAM toán hạng.

Tất cả 1.063 chân tín hiệu và 18 chân nguồn/đất của SRAM có kết nối. OpenROAD kiểm VDD và VSS ở floorplan, placement và sau CTS. Cả hai lưới nguồn liên thông. PDNGen ghi 37 vị trí giao nhau không đặt được via, có báo cáo để rà khi hoàn thiện PDN. Các phép kiểm này chưa đo IR drop hoặc chạy deck DRC của lab.

## Đối chứng trên cùng floorplan

| Phép đo | Trước sửa reset | Chỉ sửa rst_n | Sửa rst_n và mạng p1_tag |
| --- | ---: | ---: | ---: |
| Tải trực tiếp trên Q đồng bộ reset, bỏ chân driver | 3.020 | 1 | 1 |
| Buffer CTS / số sink | 655 / 7.333 | 655 / 7.333 | 655 / 7.333 |
| Chân clock SRAM đã truy ngược qua các buffer tới clk | 17/17 | 17/17 | 17/17 |
| Số net global route | 57.374 | 57.496 | 57.705 |
| Chiều dài dây ước tính từ global route (µm) | 5.362.935 | 5.387.081 | 5.422.189 |
| Tổng overflow trên met1–met5 | 0 | 0 | 0 |
| Setup, nhóm clk, giữa thanh ghi (ns) | −313,03 | −138,91 | −101,53 |
| Hold, nhóm clk, giữa thanh ghi (ns) | +0,48 | +0,48 | +0,48 |
| Recovery, nhóm asynchronous (ns) | −246,92 | +8,67 | +8,66 |

Resizer thêm 122 buffer cho rst_n. Tất cả kết quả timing trên dùng clock sau CTS và ký sinh **ước tính từ global route**. Chúng chỉ bao phủ đường thanh ghi trong phép đo. Đường setup xấu nhất của bản sửa đi từ core.p1_tag[2] tới core.accum[9][76]. Trong netlist của lần đo, hai đầu là _103427_/Q và _108697_/D. Logic vẫn vi phạm mục tiêu 12 ns ngay trong phạm vi này. Đầu ra p1_tag[2] lái 276 chân, tầng NOR2 tiếp theo lái 128 chân. Phép đối chiếu cấu trúc giữ được nguồn lái của 151.007 chân sau khi thu gọn các buffer. Thử đổi chỗ din[0] và rstb trên SRAM22 bị phát hiện. [Bảng số](results.json) · [Log trước sửa](baseline-global.log) · [Log sau sửa](reset-global.log) · [Checker ECO](../../../back-end/layout/check_eco.py)

Từ checkpoint placement đã sửa reset, thử phân nhánh các bit p1_tag có ít nhất 64 tải và các đầu ra tầng logic kế tiếp đạt cùng ngưỡng. Resizer thêm 209 buffer cho 13 net. Setup ước tính cải thiện thêm 37,38 ns, chiều dài guide tăng 0,65%. Check cấu trúc cho cùng chữ ký nguồn lái trên 151.007 chân. Đường setup xấu nhất chuyển sang core.oj[1] → core.remain[112], với 514 tải trên Q phát. Phép đo xác định hai đầu đường, chưa cô lập nguyên nhân trong logic cập nhật bitmap. [Log global route](tag-global.log) · [Đối chiếu kết nối](tag-eco.json) · [Chạy ECO trên checkpoint](../../../back-end/layout/repair_tag.tcl)

Một thử nghiệm mở rộng repair_design toàn SoC đã thêm 3.664 buffer và báo 22.223 lượt resize. Thử nghiệm hoàn thành placement và CTS. Phiên máy khởi động lại khi global router đang xử lý nghẽn. Chưa có kết quả global route cuối cho phương án này.

## Đầu vào transistor

Đã chạy ngspice 47 với model thiết bị SKY130 section ss, 1,62 V, 125 °C. Một bitcell từ mỗi netlist thực hiện ghi, giữ và đọc lại cả hai giá trị với tải bitline giả lập 5 fF. SRAM22 dùng tên model chính thức special_pfet_latch cho alias cũ special_pfet_pass theo chú thích của PDK. Ngspice cũng ghi cảnh báo Pd/Ps bằng 0 trên netlist sơ đồ. Phép thử chỉ gồm bitcell. Các bảng delay, setup/hold và slew/load ở chân macro đầy đủ cần được characterize riêng. [Phép thử](../../../back-end/macros/bitcell_smoke.py) · [Kết quả ngspice](bitcells.json)

Gói model transistor dùng cùng bản Volare 0fe599b2 với bank OpenRAM. Cần có cả cây libs.tech/ngspice và libs.ref/sky130_fd_pr/spice để các include tương đối của sky130.lib.spice phân giải đúng. [Cây model ngspice trong gói common](https://github.com/chipfoundry/volare/releases/download/sky130-0fe599b2afb6708d281543108caf8310912f54af/common.tar.zst) · [Gói device primitive](https://github.com/chipfoundry/volare/releases/download/sky130-0fe599b2afb6708d281543108caf8310912f54af/sky130_fd_pr.tar.zst)

## Dữ liệu bàn giao vật lý

Để bàn giao GDS cần bộ layout standard cell khớp với abstract dùng để route. Kiểm tra bộ Cornell tại commit 7be5f297 cho thấy chín master logic liên quan có hình học chân met1 khác khi so hợp các hình chữ nhật theo từng chân, kể cả CK/RN của DFFRX1. Bộ OpenRCX SKY130A tham khảo khai báo sáu routing layer, trong khi tech LEF 9T ở đây có năm. Cần xác nhận quy tắc trích đúng stack hoặc dùng flow Quantus của lab trước khi lập SPEF nghiệm thu. [LEF Cornell đã đối chiếu](https://github.com/cornell-c2s2/SKY130_PDK/blob/7be5f297762929abe04e13510d7923f3e97204a7/sky130_scl_9T/lef/sky130_scl_9T.lef) · [STA](../../../back-end/sta/README.md)

Đã xuất DEF detailed route của bản sửa fanout, đọc lại chín macro và quét lỗi theo tọa độ trên toàn die. [DEF và kết quả](route-trial/README.md)
