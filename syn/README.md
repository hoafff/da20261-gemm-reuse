# Tổng hợp logic

`make syn` chạy Yosys với frontend slang cho Base, Reload, Retain, bảo toàn hierarchy và ghi RTLIL dưới dạng JSON. Script kiểm `$mem_v2` đúng kích thước, số cổng đọc/ghi và clock enable, bốn instance Dot4 và cây con SoC. Trong mỗi thư mục kết quả có `run.ys`, `yosys.log`, `structure.json` và `summary.json`. [Runner](structure.py)

Để đi tiếp tới ASIC, chọn profile, nối adapter tới hai SRAM của lab, nạp standard-cell và macro Liberty của từng corner, giữ biên macro khi mapping, rồi xuất mapped Verilog, SDC và báo cáo stdcell/macro riêng. Bàn giao cho [STA](../sta/README.md) và [physical implementation](../layout/README.md). Mốc 12 ns là ràng buộc thiết kế. Kết quả coarse synthesis cho biết cấu trúc ở trước bước map công nghệ.
