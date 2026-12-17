# GEMM RAW+Q trong top độc lập: chẩn đoán setup 10 ns trước layout

**Chưa đạt 10 ns ở top chip.** Rào cản chính thấy trong phép đo này là
boot_run, tín hiệu nhả reset kiêm điều khiển chuyển quyền P0. Cả hai bản
thử đều có 8.555 đích setup âm mà đường xấu nhất đến từng đích bắt đầu từ
cùng chân Q phát boot_run. Việc khối RAW+Q U2-D độc lập từng đạt dư 49 ps
không chứng minh tích hợp đã đạt 100 MHz.

## Hai bản được so

U1 và U2 dùng cùng top độc lập, 16 KiB SRAM hệ thống, một SRAM toán hạng,
cùng bộ nạp qua chân và trả kết quả xuất phát từ ghi CPU hợp lệ. Chỉ đổi
mô-đun làm tròn/bão hòa U1→U2, không ghép ECO vật lý U2-D vào SoC. Trước
đo đã chạy 14 lượt qua giao diện nạp thật trong mô phỏng RTL, không bơm
RAM bằng testbench: 8 danh định có 2 ảnh × 2 lịch xử lý × 2 RTL, 2 lần
từ chối CRC sai, 2 lần từ chối delimiter sai, 2 lần reset giữa đọc lại
và nạp mới thành công. CRC32 phát hiện lỗi truyền/đọc lại, không xác
thực firmware. Các thử đó chưa phải mô phỏng cổng hay xác nhận phần cứng.

Cùng Yosys 0.71+245, ánh xạ 9T SS với ABC target 10.000 ps, OpenSTA 2.6.0
setup 10,000 ns (cạnh 0/5 ns), clock lý tưởng và không có RC dây. Thiếu
view SRAM đúng góc nên setup là **mixed**: standard cell SS 1,62 V/125 °C,
SRAM22 SS 1,60 V/100 °C, OpenRAM chỉ TT 1,80 V/25 °C. OpenRAM chốt lệnh ở
cạnh lên, dữ liệu Q phát cạnh xuống; không biến đường nửa chu kỳ thành
đường nguyên chu kỳ. Không gán giả delay/tải I/O, không đặt ngoại lệ hoặc
cắt đường từ boot_run để có báo cáo đạt. Một lượt ánh xạ mỗi bản.

## Kết quả và điều có thể kết luận

| Chỉ số | U1 | U2 |
|---|---:|---:|
| FF dữ liệu std-cell | 8.768 | 8.768 |
| Đích có đường std-cell Q/QN → D | 8.767 | 8.767 |
| Đích âm trong nhóm trên | 8.555 | 8.555 |
| WNS setup Q/QN → D (ns, ước tính thô) | −255,456 | −331,136 |
| WNS riêng hồi tiếp trạng thái tích 49 bit (ns) | +0,834 | +1,101 |
| Diện tích Liberty std-cell (µm²) | 944.492,226 | 942.373,482 |

Diện tích logic cell giảm 0,224% trong ánh xạ này, không phải diện tích die.
Mục hồi tiếp 49 bit không đại diện toàn RAW+Q; nhóm bí danh RAW+Q rộng
hơn vẫn âm ở cả hai bản. Cả hai bản có ba chân vào không có trễ và bảy
chân ra không có trễ. Chín endpoint chưa ràng buộc gồm bảy chân ra và
hai chân buộc mức cao (D đồng bộ reset đầu và rstb SRAM toán hạng);
không tính chúng là đã đạt. Đường đọc/ghi SRAM báo riêng, không lẫn vào
WNS reg→reg ở bảng.

Driver boot_run phải gánh khoảng 16,6 pF trong phép đo không dây, trong
khi giới hạn mô hình ở khoảng 0,190 pF. Slew ước tính khoảng 168 ns, so
với giới hạn 2 ns. Tải ra ngoài còn chưa được định nghĩa. Vì phép ngoại
suy đã nằm xa miền đặc trưng, không dùng các slack âm tuyệt đối để
suy Fmax hay gán toàn bộ chênh lệch cho U2. Đường xấu nhất của U1 chốt
ở khối fetch CPU; ở U2 chuyển sang bộ đếm điều khiển. Đây là đường
setup dữ liệu bắt đầu từ FF nhả reset, không phải báo cáo recovery.

Hướng kiểm tiếp là cô lập mạng phân phối nhả reset/điều khiển handoff,
không xóa đường này khỏi SDC. Mô hình dùng thật cần dữ liệu host
đồng bộ, pha/độ rộng xung clock, trễ và tải I/O, điều kiện nhả reset,
view SRAM đúng PVT cho setup/hold, rồi RC sau bố trí/đi dây. Hợp đồng
biên liệt kê riêng. Không có kết quả setup/hold signoff, CTS, route,
power, DRC, LVS hoặc tape-out. Không gộp kết quả với thử nghiệm cây
đệm tiếp theo.
