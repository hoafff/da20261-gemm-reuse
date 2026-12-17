# Phân phối tín hiệu boot → RUN ở top độc lập

**NO-GO cho cặp U1/U2 theo tiêu chí đã chốt trước. Chưa đạt 10 ns toàn
top.** Cây đệm giảm tải trực tiếp lên tín hiệu nhả reset kiêm đổi quyền
P0. Tuy vậy, U1 vẫn có 4.931/8.555 (57,64%) đích setup âm ban đầu mà
đường xấu nhất được chọn vẫn bắt đầu từ Q của boot_run, vượt ngưỡng 10%.
Không chọn cây này để chuyển sang layout. Kết quả đạt 10 ns của khối
U2-D độc lập là một phép đo khác, không thay thế kết quả tích hợp.

## Kiểm gì và giữ cố định gì?

Cùng top, ánh xạ, cổng, phần mềm và dữ liệu, chỉ phân biệt hai bản RTL
U1/U2 và có/không cây đệm tĩnh ở kết nối sau ánh xạ. Hàm của đệm không đảo,
không thêm trạng thái hay chu kỳ, không đổi nguồn boot_run. So hết đường
nối sau khi co cây, kể cả chân reset và đường điều khiển thường; bắt được
đối chứng cố ý ngắt một chân. Chính sách mắc cây giống nhau, tách tải reset
và điều khiển, dùng không quá 16 tải mỗi nhánh hoặc lá.

Chạy 16 lượt qua chân trên các netlist ánh xạ, gồm kết quả hai ảnh trên
hai lịch chạy, từ chối CRC sai, và reset giữa đọc lại rồi nạp lại. Trong
từng lượt hợp lệ, kiểm đủ 4.096 ghi và 4.096 đọc 32 bit qua P0, lần fetch
đầu tại PC0 sau đọc lại. Không dùng testbench ghi trực tiếp SRAM. Mỗi
cặp netlist có/không đệm được biên dịch riêng, nhưng mô hình logic
zero-delay chuẩn hóa đệm đồng nhất thành cùng executable. Đây là bằng
chứng hành vi số, **không** đo độ trễ, độ lệch reset, xung lỗi, hay SDF.
CRC32 phát hiện lỗi truyền/đọc lại, không xác thực firmware.

## Đo chẩn đoán trước layout

10,000 ns, clock lý tưởng, không trích RC dây, không cắt đường boot_run.
Tập 8.767 điểm Q/QN→D đủ điều kiện giống nhau giữa đối chứng và cây đệm.
Các đường recovery/removal từ Q của boot_run tới 3.349 chân RN/SN nằm
ở nhóm riêng, không trộn với setup dữ liệu. Cùng bộ view **mixed**:
standard cell SS 1,62 V/125 °C, macro toán hạng SS 1,60 V/100 °C,
macro SRAM hệ thống TT 1,80 V/25 °C. Không dùng slack ngoài miền
đặc trưng làm ước tính tần số hay delay vật lý. Đây không phải corner
hold, recovery hoặc removal dùng để ký duyệt.

| Chỉ số chẩn đoán | U1 không đệm → có đệm | U2 không đệm → có đệm |
|---|---:|---:|
| WNS setup Q/QN→D (ns) | −255,456 → −65,742 | −331,136 → −146,163 |
| Đích setup âm | 8.555 → 8.521 | 8.555 → 8.489 |
| Đích âm mà đường xấu nhất từ Q boot_run | 8.555 → 4.931 | 8.555 → 0 |
| Recovery xấu nhất (ns, mô hình trên) | −201,641 → +8,286 | −201,174 → +8,286 |
| Removal xấu nhất (ns, mô hình trên) | +92,256 → +0,914 | +92,082 → +0,914 |
| Vi phạm cap/slew ở gốc hoặc cây đệm sau can thiệp | 0/0 | 0/0 |
| Chi phí cell theo Liberty | +0,236% | +0,235% |

Bảng vi phạm chỉ nói về chân gốc/cây, không phải toàn chip. Trong U2,
**0 đích có đường xấu nhất từ boot_run không có nghĩa các đường từ
boot_run đã đạt**: ràng buộc riêng nhóm điều khiển từ chính boot_run
vẫn cho −146,160 ns. Đường mới được chọn chỉ xấu hơn khoảng 2,44 ps,
bắt đầu ở trạng thái điều khiển và tới cùng đích bộ đếm. Hai tầng logic
có hàng trăm tải và slew vượt miền mô hình. Recovery/removal không có
điểm mới đổi sang âm trong phép đo, nhưng không thể ngoại suy sang CTS
hay clock và reset thực. Các ràng buộc I/O còn thiếu, và chưa có góc
SRAM tương thích cho setup/hold, RC sau route, DRC/LVS hay công suất.

## Thử nghiệm tiếp theo đề xuất

Giữ U2 cây đệm làm đối chứng **nghiên cứu**, chỉ so một biến thể với cùng
netlist: phân tải hai nhánh điều khiển gần bộ đếm đang gánh khoảng 230
và 298 chân. Giữ điều kiện đếm/chốt thanh ghi, MMIO, W1C, IRQ và lịch
P0/P1, không thêm pipeline trước khi biết phân tải có giúp hay không.
Đăng ký trước tiêu chí cho cap/slew, nhóm Q→D, recovery/removal, SRAM
và cùng số chu kỳ qua chân. Một kết quả tốt chỉ tạo lý do thử bố trí
có RC với dữ liệu thật. Để chốt 100 MHz vẫn cần view setup/hold phù hợp
cho cả hai SRAM và dữ liệu clock/host/reset, delay/tải qua pad hoặc biên
lõi đã được xác nhận; không dùng các số giả để lấp chỗ trống.
