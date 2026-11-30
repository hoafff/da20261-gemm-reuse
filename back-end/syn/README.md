# Tổng hợp logic

`make syn` chạy Yosys với frontend slang cho Base, Reload, Retain, bảo toàn hierarchy và ghi RTLIL dưới dạng JSON. Script kiểm `$mem_v2` đúng kích thước, số cổng đọc/ghi và clock enable, bốn instance Dot4 và cây con SoC. Trong mỗi thư mục kết quả có `run.ys`, `yosys.log`, `structure.json` và `summary.json`. [Runner](structure.py)

Runner đối chiếu tên module, tên chân, chiều và độ rộng của hai wrapper với [manifest macro](../layout/macros/manifest.json). Nó cũng kiểm bốn nhóm write-enable, mỗi nhóm điều khiển đúng tám bit trong word. Các ca mô phỏng mask kiểm thứ tự từng byte và kết quả đọc về.

Để đi tiếp tới ASIC, chọn profile, nối adapter tới hai SRAM của lab, nạp standard-cell và macro Liberty của từng corner, giữ biên macro khi mapping, rồi xuất mapped Verilog, SDC và báo cáo stdcell/macro riêng. Bàn giao cho [STA](../sta/README.md) và [physical implementation](../layout/README.md). Mốc 12 ns là ràng buộc thiết kế. Kết quả coarse synthesis cho biết cấu trúc ở trước bước map công nghệ.
