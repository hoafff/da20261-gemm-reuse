# Physical implementation và layout

Hai ứng viên macro SRAM đã có cổng và bộ thử riêng. Mốc đầu để trao đổi với nhóm layout là chọn đúng memory compiler và PDK cho hai giao diện trong bảng. Compute có thể harden nguyên khối sau khi chốt phương án SRAM con. Xem [hợp đồng macro](macros/README.md) và [danh mục giao diện](macros/manifest.json).

| Bước | Đầu vào | Bàn giao cho bước sau |
| --- | --- | --- |
| Chọn SRAM và adapter | Port, byte mask, clock, độ trễ, hành vi giữ Q, số bank, nguồn và chân test | Model Verilog chức năng, bảng nối pin, kích thước và phiên bản từng view |
| Synthesis có thư viện | RTL, profile, macro timing view, cell Liberty, SDC theo corner | Netlist có đúng instance, báo cáo area stdcell/macro, danh sách đường timing |
| Floorplan | Netlist mapped, tech LEF, cell/macro LEF, phía pin của core và MCU, die/core size từ lab | DEF/ODB, vị trí và hướng macro, halo, kênh dây, kế hoạch nguồn |
| CTS và route | Floorplan, clock tree cells, RC corner, PDN và rule deck | DEF/GDS, SPEF, báo cáo clock và congestion |
| Handoff | GDS/LEF/Liberty theo từng corner, netlist logic, CDL/SPICE nếu flow LVS yêu cầu, pin/PG map | STA setup/hold, DRC/LVS, báo cáo theo revision và hồ sơ test |

[Đọc netlist vào OpenROAD](floorplan/read_design.tcl) nhận danh sách LEF/Liberty, netlist đã map, tên top và SDC qua biến môi trường. Bước này dừng sau khi link và report area. Phương án đặt macro và kích thước die phụ thuộc vào view thực của lab. [Hồ sơ DFT](dft/README.md) · [Các mục signoff](signoff/README.md)
