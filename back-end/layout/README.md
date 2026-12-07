# Physical implementation và layout

Layout nghiệm thu bao phủ toàn `r4_soc` A1-Compact với một SRAM toán hạng 512 B và tám bank hệ thống 2 KiB. Sau CTS và route, chạy STA trên netlist của layout tại **SS 1,62 V / 125 °C, 12 ns**. Dùng netlist từ `make compact-syn` và các LEF cùng release của hai master để bắt đầu floorplan. Lưu ánh xạ chân nguồn, đất và vị trí của từng bank. [Bộ view Sky130](../tech/sky130/README.md) · [Hợp đồng macro](../macros/README.md) · [Manifest giao diện và đích vật lý](../macros/manifest.json)

| Bước | Đầu vào | Bàn giao cho bước sau |
| --- | --- | --- |
| Chọn SRAM và adapter | Port, byte mask, clock, độ trễ, hành vi giữ Q, số bank, nguồn và chân test | Model Verilog chức năng, bảng nối pin, kích thước và phiên bản từng view |
| Synthesis có thư viện | RTL, profile, macro timing view, cell Liberty, SDC theo corner | Netlist có đúng instance, báo cáo area stdcell/macro, danh sách đường timing |
| Floorplan | Netlist mapped, tech LEF, cell/macro LEF, phía pin của core và MCU, die/core size từ lab | DEF/ODB, vị trí và hướng macro, halo, kênh dây, kế hoạch nguồn |
| CTS và route | Floorplan, clock tree cells, RC corner, PDN và rule deck | DEF/GDS, SPEF, báo cáo clock và congestion |
| Handoff | GDS/LEF/Liberty theo từng corner, netlist logic, CDL/SPICE nếu flow LVS yêu cầu, pin/PG map | STA setup/hold, DRC/LVS, báo cáo theo revision và hồ sơ test |

Script import của OpenROAD nhận danh sách LEF/Liberty, netlist đã map, tên top và SDC qua biến môi trường. Bước này dừng sau khi link và report area. Phương án đặt macro và kích thước die phụ thuộc vào view của macro đã chọn. [Script import](floorplan/read_design.tcl) · [Hồ sơ DFT](dft/README.md) · [Các mục signoff](signoff/README.md)
