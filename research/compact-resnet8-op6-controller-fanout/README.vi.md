# Giảm tải hai mạng điều khiển ở top MCU + GEMM

**Đạt điều kiện để nghiên cứu tiếp; chưa đạt 10 ns cho toàn top.** Đối
chứng là bản U2 đã có cây phân phối boot. Chỉ phân nhóm tải của hai ngõ
ra điều khiển vốn gánh 230 và 298 tải. Mỗi nhóm có không quá 16 tải và
giới hạn điện dung định trước. Không đổi RTL hoặc phần mềm, không thêm
trạng thái hay chu kỳ. Phần tăng là 34 đệm, khoảng **0,034% diện tích
logic cell** trong ánh xạ này, không phải diện tích die.

## Phạm vi kiểm

Đối chiếu kết nối trước/sau khi co cây đệm, cả hướng chân và các hằng.
Ca cố ý ngắt một đích bị phát hiện. Bốn lượt trên mô hình cổng qua
chân khớp đối chứng: hai lượt ứng dụng danh định, một lượt từ chối
CRC sai và một lượt reset khi đang đọc lại rồi nạp mới. Kết quả, số
chu kỳ và quan sát đọc/ghi RAM khớp. Hai netlist được biên dịch riêng
nhưng mô hình zero-delay rút gọn ra cùng executable. Đây là kiểm hành vi
số, không phải mô phỏng trễ. Ở cấp mô-đun riêng, đã thử chốt snapshot,
đếm bão hòa, IRQ/W1C đồng thời và reset, trong đó tạo trước các trạng
thái hiếm; ba biến thể lỗi đều bị bắt. Không gán kiểm này là bao phủ
cấp chip hoặc bảo đảm không glitch trong mạch thật.

## Kết quả chẩn đoán

Cùng 10 ns, clock lý tưởng, không RC dây, không thêm ngoại lệ timing hoặc
tự gán trễ I/O. Cùng tổ hợp **mixed**, không phải corner ký duyệt:
cell logic SS 1,62 V/125 °C, SRAM toán hạng SS 1,60 V/100 °C, SRAM hệ
thống TT 1,80 V/25 °C. Slack ở phần còn vượt miền đặc trưng không dự đoán
được delay trên silicon.

| Chỉ số | Trước | Sau |
|---|---:|---:|
| Đích Q/QN→D được so | 8.767 | 8.767 |
| Đích setup âm | 8.489 | 8.489 |
| WNS setup Q/QN→D (ns) | −146,163 | −70,417 |
| TNS setup Q/QN→D (ns) | −351.458,040 | −312.950,666 |
| Điểm vi phạm slew toàn thiết kế | 22.408 | 21.045 |
| Điểm vi phạm điện dung toàn thiết kế | 234 | 232 |

Hai nguồn và cây đệm mới không còn vi phạm slew/điện dung; slew lớn
nhất ở các ngõ ra được đo là 1,27 ns. Tập 3.349 đích recovery và 3.349
đích removal giữ nguyên, không có điểm mới chuyển âm; biên xấu nhất
trong **mô hình mixed này** giữ ở +8,286/+0,914 ns. Sáu nhóm đường SRAM
và đường hồi tiếp tích 49 bit không đổi theo độ chính xác báo cáo.
Còn chín đích chưa ràng buộc: bảy cổng ra chưa có trễ và hai chân buộc
hằng. Ba cổng vào ngoài clock chưa có input delay. Không suy hold, Fmax,
đạt 100 MHz, cho phép placement, CTS/route, công suất hoặc tape-out.

## Bước tiếp theo nên đổi hướng

Đường đang được chọn chuyển từ trạng thái bộ điều khiển → bộ đếm sang
trạng thái bộ điều khiển → địa chỉ tra lệnh kế tiếp của CPU. Đường riêng
từ boot đến đích mới vẫn âm và gần như ngang với đường xấu nhất.
Số đích lỗi không giảm; không nên tiếp tục chèn đệm mãi theo từng đường
xấu nhất. Nên kiểm một biến thể logic ở đường xét quyền đọc lệnh P1. Khi địa chỉ
đã hợp lệ trong SRAM 16 KiB, có thể tách mỗi so sánh khoảng 32 bit thành
kiểm tra phần cao và so sánh 14 bit thấp. Giữ nguyên biên 0x4000, quyền
với địa chỉ ngoài miền hoặc không căn hàng, xử lý xung đột ghi P0 và trả
lỗi fetch. Không đổi số chu kỳ. Bắt buộc LEC cho mọi giá trị địa chỉ và
giới hạn, kiểm X/Z, reset/redirect và đo đúng đường P1 cùng hồi quy qua
chân. Hướng này ưu tiên sửa nguồn quyết định P1 thay vì chỉ rút ngắn đoạn
sau khi yêu cầu đã được chấp nhận. Đây là đề xuất, chưa viết hoặc chạy.
Đo để kết luận toàn top vẫn cần góc setup/hold đồng nhất cho hai SRAM,
dữ liệu I/O/clock/reset thật và RC sau đi dây.
