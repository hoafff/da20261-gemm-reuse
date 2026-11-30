# Phiếu bàn giao sau route

| Hạng mục mở | Bằng chứng để đóng |
| --- | --- |
| Layout so với netlist | Phiên bản PDK/deck, die, checksum GDS/DEF/CDL, LVS sạch hoặc waiver có người duyệt |
| DRC, kết nối nguồn | Báo cáo DRC, antenna, PG connectivity, IR/EM theo mục tiêu lab |
| Timing | SPEF theo RC corner, SDC có budgets, thư viện đầy đủ, WNS/TNS setup và hold, đường chưa constraint |
| Công suất | Corner, điện áp, clock thực, workload tạo activity, coverage SAIF/VCD, power stdcell/SRAM |
| Logic sau mapping | Equivalence/GLS, model macro, điều kiện reset/boot và log workload |

Từng hồ sơ cần ghi profile Base/Reload/Retain và commit dùng khi tạo netlist. Kho đã có bảy view Sky130. Các hạng mục SoC trong bảng còn mở, gồm view SRAM từ compiler, netlist mapped toàn SoC và dữ liệu sau route. [View công nghệ hiện có](../../tech/sky130/README.md)
