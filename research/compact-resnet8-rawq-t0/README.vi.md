# T0: RAW+Q giảm chu kỳ đầu-cuối với hai tile Conv0

**30.116 → 23.748 chu kỳ**, giảm **6.368 (21,14%)** và đạt ngưỡng đặt
trước **≤27.104**. Một lượt hoàn tất cho mỗi phương án. A là D1 RAW + hậu
xử lý CPU đã tối ưu hoist metadata của [baseline ec40e4a](https://github.com/hoafff/da20261-gemm-reuse/tree/ec40e4a49e70052d3aa14cddb2dca07830454f6f/research/compact-resnet8-metadata-hoist);
B bật RAW+Q trên [wrapper A3b-2 eba1e43](https://github.com/hoafff/da20261-gemm-reuse/tree/eba1e437ea2ad4756c8f7c83ea23b8756ea5236c/research/compact-resnet8-rawq-a3b2)
và dùng adapter firmware đã khóa vị trí lệnh. Hai lượt dùng cùng MCU RC1,
bridge, lõi D1, bộ nhớ, dữ liệu ban đầu ngoài vùng lệnh, clock/reset/seed,
các PC đánh dấu và bộ đọc Q. Không có lượt CPU thuần mới trong cặp này.

| Cùng cửa sổ từ marker 0x580 đến 0x680 | A | B | B−A |
| --- | ---: | ---: | ---: |
| Đóng gói A (im2col) | 7.958 | 7.958 | 0 |
| Tính toán, gồm gửi lệnh, cấu hình, chờ và xác nhận | 4.640 | 12.774 | +8.134 |
| Hậu xử lý trên CPU | 14.550 | 48 | −14.502 |
| CPU đọc Q thật và tính hash | 2.874 | 2.874 | 0 |
| Giữa hai job và phần đuôi trong cửa sổ | 94 | 94 | 0 |
| **Tổng** | **30.116** | **23.748** | **−6.368** |

B chậm hơn ở đoạn START→COMPLETE: **5.908 so với 1.913 chu kỳ mỗi job**.
Đoạn hậu xử lý trên CPU giảm đủ để bù lại. Cấu hình, thăm dò APB, chờ,
W1C và 128 lượt đọc Q thật đều tính trong cửa sổ; không trừ chi phí
để đạt ngưỡng. Pack và consumer còn khớp tương đối theo từng nhịp WB/SP,
yêu cầu P0 CPU và dữ liệu đáp ứng. Số 48 không phải chi phí lượng tử hóa
B: phần cứng thực hiện việc đó trong cửa sổ tính toán.

Hai tile Chelsea Conv0 có M=N=16, K27 đệm đến 28 tại y15 và y16, x8–23.
X/W/P nạp trước và dùng P chuẩn ở 0x3400 cho cả hai job, không dùng
metadata giả lập của bài thử tái khởi động. B ghi C signed32 và hai vùng
Q INT8 riêng; trong mỗi job có DMA A112/B224/C256/P96/Q64, 4 ACK C và
4 ACK Q. Hai epoch 1→2, không reset giữa job, không có sentinel hoặc
DMA/APB giả. C được kiểm signed32 trên từng ghi đã thật sự được chấp
nhận và trong lúc phát lại RAM trước khi C dùng lại; không chèn lượt CPU
đọc C phụ vào B. Q đã được ghi ra RAM, CPU thực hiện đúng thứ tự 128 LW
ở PC 0x9c4 và ghi hash cùng thứ tự byte `0x29873398`. Cả 4.096 từ
SRAM cuối ở mỗi lượt khớp mô hình phát lại, không phải 4.096 lượt LW.
Kết quả A cũng khớp cả dấu vết gốc theo 15 nhóm sự kiện, không chỉ tổng
chu kỳ.

Có một **lỗi biên dịch monitor trước mô phỏng** do tham chiếu sai tên
tín hiệu quan sát. Chỉ sửa đúng tham chiếu đó trước cả hai boot, không
đổi DUT, ảnh RAM, clock hay thiết lập đo. Gói chỉ chứa [recipe firmware,
oracle và audit ngoại tuyến](REPRODUCE.vi.md), [số liệu](results.json)
và receipt SHA-256. Không chứa harness khởi động phần cứng, danh sách
nguồn RTL hay trace; tái chạy phần cứng không thể thực hiện chỉ từ gói
này.

Đây là **hiệu ứng gộp RTL+firmware**, không phải phép cô lập một cơ
chế hoặc kết quả cho workload khác. Mô phỏng chức năng Verilator 2-state
dùng đúng các mô hình hành vi OpenRAM/SRAM22 của đối chứng lịch sử.
Không đo chuẩn bị dữ liệu lạnh, độ chính xác phân loại, công suất, diện
tích, STA/timing 10 ns, post-layout hay signoff; không đổi RTL/ABI/SDK
mặc định.
