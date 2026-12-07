# Phiếu bàn giao sau route

| Hạng mục mở | Bằng chứng để đóng |
| --- | --- |
| Layout so với netlist | Phiên bản PDK/deck, die, checksum GDS/DEF/CDL, LVS sạch hoặc waiver có người duyệt |
| DRC, kết nối nguồn | Báo cáo DRC, antenna, PG connectivity, IR/EM theo mục tiêu lab |
| Timing toàn `r4_soc` A1-Compact | SS 1,62 V / 125 °C cho standard cell và hai master SRAM, clock 12 ns sau CTS, SPEF trích từ route theo RC corner. Setup và hold đều có worst slack ≥ 0 ns và TNS = 0 ns. Kiểm timing qua 1 SRAM toán hạng và 8 bank hệ thống, coverage ký sinh và mọi ngoại lệ constraint. |
| Công suất | Corner, điện áp, clock thực, workload tạo activity, coverage SAIF/VCD, power stdcell/SRAM |
| Logic sau mapping | Equivalence/GLS, model macro, điều kiện reset/boot và log workload |

Ghi commit, profile, phiên bản PDK, công cụ, SDC, RC corner và hash đầu vào để truy vết từ GDS/DEF đến báo cáo STA. Hạng mục IC-PHY-01 đang mở. Đã đọc lại DEF và netlist của lượt detailed route thử nghiệm trên chín macro. Lượt sửa đầu còn 160.755 marker DRT. Repo đã có Liberty 9T ở SS. Còn chờ route sạch, hai Liberty SRAM cùng PVT và SPEF từ phiên bản layout nghiệm thu. [Kết quả và giới hạn](../../../evidence/compact/layout/route-trial/README.md) [Đặc tả nghiệm thu](../../../SPEC.md#nghiệm-thu-vật-lý-toàn-soc) · [Trạng thái master SRAM](../../macros/README.md)
