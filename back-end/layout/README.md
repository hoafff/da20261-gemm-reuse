# Physical implementation và layout

Layout nghiệm thu bao phủ toàn `r4_soc` A1-Compact với một SRAM toán hạng 512 B và tám bank hệ thống 2 KiB. Mục tiêu `main1` cho lượt mới là **100 MHz (10 ns), SS 1,62 V / 125 °C**; cần xác nhận bằng STA trên netlist sau CTS và route. Để import vào floorplan, cần netlist mapped và các view vật lý khớp cổng của hai master. [Bộ view Sky130](../tech/sky130/README.md) · [Hợp đồng macro](../macros/README.md) · [Manifest giao diện và mốc lịch sử 12 ns](../macros/manifest.json)

| Bước | Đầu vào | Bàn giao cho bước sau |
| --- | --- | --- |
| Chọn SRAM và adapter | Port, byte mask, clock, độ trễ, hành vi giữ Q, số bank, nguồn và chân test | Model Verilog chức năng, bảng nối pin, kích thước và phiên bản từng view |
| Synthesis có thư viện | RTL, profile, macro timing view, cell Liberty, SDC theo corner | Netlist có đúng instance, báo cáo area stdcell/macro, danh sách đường timing |
| Floorplan | Netlist mapped, tech LEF, cell/macro LEF, phía pin của core và MCU, die/core size từ lab | DEF/ODB, vị trí và hướng macro, halo, kênh dây, kế hoạch nguồn |
| CTS và route | Floorplan, clock tree cells, RC corner, PDN và rule deck | DEF/GDS, SPEF, báo cáo clock và congestion |
| Handoff | GDS/LEF/Liberty theo từng corner, netlist logic, CDL/SPICE nếu flow LVS yêu cầu, pin/PG map | STA setup/hold, DRC/LVS, báo cáo theo revision và hồ sơ test |

Script import của OpenROAD nhận danh sách LEF/Liberty, netlist đã map, tên top và SDC qua biến môi trường. Cho lượt mới trước CTS, truyền `TOP=r4_soc` và `SDC=back-end/constraints/r4_soc_100mhz.sdc` từ gốc repo vào script. Bước này dừng sau khi link và report area, không xác nhận timing. Phương án đặt macro và kích thước die phụ thuộc vào view của macro đã chọn. [Ràng buộc hiện hành](../constraints/README.md) · [Script import](floorplan/read_design.tcl) · [Hồ sơ DFT](dft/README.md) · [Các mục signoff](signoff/README.md)
