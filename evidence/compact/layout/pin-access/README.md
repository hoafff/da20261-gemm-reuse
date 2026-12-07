# Pin SRAM, lưới nguồn và timing của toàn r4_soc A1-Compact

Mục tiêu IC-PHY-01 là layout toàn SoC và STA hậu route ở SS 1,62 V / 125 °C, 12 ns. Thử nghiệm dùng netlist A1-Compact, một abstract SRAM22 và tám abstract bank OpenRAM. OpenROAD v2.0-17598-ga008522d8 đọc Liberty SS của standard cell. Hai master SRAM còn chờ timing ở PVT nghiệm thu. [SPEC](../../../../SPEC.md#nghiệm-thu-vật-lý-toàn-soc) · [Hash đầu vào và kết quả](results.json)

## Căn chân SRAM22 vào track met1

Mặt dưới của SRAM22 có 79 chân tín hiệu, gồm 68 chân 0,14 × 0,14 µm và 11 chân 0,32 × 0,32 µm. Ở x = 68,000 µm và y = 676,000 µm, TritonRoute báo 48 chân ngoài track cùng 18 chân lệch tâm. Dời riêng y lên 676,130 µm đặt tâm 68 chân hẹp tại 676,200 µm, bằng 1.470 bước track met1 dài 0,46 µm. Chạy lại từ floorplan tới global route rồi chạy pin_access cho cả thiết kế cho 0 cảnh báo DRT-0418/0419. Hai bộ đếm macroNoAp và stdCellPinNoAp bằng 0 ở cả vị trí cũ và mới. Đây là phép kiểm khả năng tiếp cận chân. [Log vị trí cũ](reset-detailed.log) · [Log chỉ đổi y](aligned-pin-access.log) · [Log sau ECO cuối](fanout-pin-access.log)

## Nguồn và đất

Trên 159 cấu hình vị trí macro, offset hoặc độ rộng stripe, 151 cấu hình qua kiểm liên thông VDD/VSS và tám cấu hình dừng do PDNGen không sửa được kênh nguồn (PDN-0179). Giá trị nhỏ nhất đo được là một vị trí giao không đặt được via. Bản chọn giữ độ rộng/pitch met4 tại 1,60/48,30 µm và met5 tại 3,20/64,40 µm, dịch offset từ 6,90/9,66 µm lên 8,28/19,32 µm. Trên cùng y mới, số vị trí thất bại giảm từ 37 xuống 1. Vị trí còn lại nằm giữa met2 và met4 trên VDD của SRAM22. Kiểm lưới nguồn qua ở floorplan, placement và sau CTS. IR/EM và DRC của lab còn mở. [159 phép đo, gồm các lần PDNGen dừng](pdn-sweep.csv) · [Log floorplan](floorplan.log) · [Tọa độ via VDD còn lại](pdn-vias.rpt)

## So sánh các ECO trước CTS

| Cùng floorplan, clock 12 ns | Số net có guide | Chiều dài global route (µm) | Overflow | Setup nhóm clk (ns) | Hold nhóm clk (ns) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Phân nhánh reset | 57.499 | 5.398.777 | 0 | −138,51 | +0,47 |
| Thêm ECO p1_tag | 57.691 | 5.433.894 | 0 | −104,27 | +0,47 |
| Thêm ECO net nội bộ từ 64 tải | 58.488 | 5.592.612 | 0 | −73,17 | +0,47 |

Các slack trong bảng dùng RC ước tính từ global route và clock sau CTS. ECO cuối thêm 797 buffer trên 91 net so với bản tag. Tải trực tiếp trên core.oj[1] giảm từ 514 xuống 3. Phép đối chiếu cấu trúc giữ nguyên nguồn lái tại 151.007 chân logic gốc. Chạy lại cả hai ECO từ script bàn giao thu được hai placement ODB trùng byte với thí nghiệm. Có 653 clock buffer, 7.333 sink và 17/17 chân clock SRAM nối về clk. [Reset](reset-global.log) · [Reset và tag](tag-global.log) · [ECO fanout](fanout-global.log) · [Đối chiếu kết nối](fanout-eco.json) · [Lệnh tái tạo](../../../../back-end/layout/README.md)

Đường setup dài nhất của bản fanout đi từ Q của core.nd[5] tới D của thanh ghi fabric.u_sysram.bank1[1]. Báo cáo đường đi liệt kê 138 instance tổ hợp ở giữa, qua fetch_req_addr[2] và ce1. Đây là nhánh chọn bank đọc lệnh. Chưa tách ảnh hưởng từng khối bằng thí nghiệm đổi RTL. [Các cell trên đường timing](fanout-global.log)

## Detailed route của bản đối chứng

TritonRoute trên bản cũ (y = 676,000 µm, chỉ sửa reset) ghi 266.350 marker ở cuối lượt 0 và 148.972 ở cuối lượt 1. Lượt 1 còn 91.328 short trên met2. Đã dừng bản này khi bắt đầu lượt 2 để đo bản đã căn chân và sửa lưới nguồn. Số liệu là bộ đếm cuối từng lượt của DRT. Bản OpenROAD này cũng báo tám cảnh báo bỏ qua LEF58_ENCLOSURE thiếu CUTCLASS trên các lớp via. [Log nguyên bản](reset-detailed.log)

Bản đã căn chân SRAM22 và sửa fanout có DEF detailed route. Hồ sơ ghi riêng số vi phạm của router và kết quả quét lại từng vùng trên ODB. [DEF và bản đồ vi phạm](../route-trial/README.md)
