# A3a: D1 tính C thật, Mini U ghi Q qua P0

Một job Chelsea thật, 16×16, K27 đệm lên 28. Reader đọc A/W qua DMA,
lõi D1 tính tích và phát C/DONE thật; writer lưu C signed32 và Mini U
lượng tử hóa để ghi Q. Toàn bộ dùng một cổng vật lý P0. Điều khiển A2b
nhận SETUP/ACCESS từ peer testbench; không có CPU hay chương trình
firmware. Tín hiệu mode/descriptor P/Q vẫn thuộc testbench, chưa có ABI.

| Kiểm tra | Kết quả |
|---|---|
| Native input/output | 336 IV, 4 lần quota 64, 256 C đúng oracle và đúng một native DONE sau C cuối |
| DMA và ACK | 752 yêu cầu vật lý, 752 phản hồi đúng owner: A112, B224, C256, P96, Q64; 4 ACK C + 4 ACK Q, 138 cạnh E1 vừa retire cũ vừa nhận mới |
| C cũ trong FIFO và cache P | 492 **cạnh được quan sát** với C của panel cũ còn ở FIFO khi core đã sang panel mới, không phải 492 phần tử. Cache P chuyển đúng 4 lần, sau ACK Q tương ứng. |
| Q cuối và quyền truy cập | C cuối 14126, native DONE 14127, Q cuối retire/ACK 14147, COMPLETE 14148 khi C4/Q64 và DMA đã yên. Hai mẫu chờ Q cuối là quan sát tự nhiên, không chèn delay. APB thấy pending DONE; W1C xong mới READY. |
| Oracle và dữ liệu đọc lại | Đối chiếu C signed32 bằng phép tích vô hướng độc lập, Q bằng hai bước làm tròn và C++ TFLite. Đọc lại cả 4.096 word qua P0 bằng peer, đúng C/Q/P và giá trị canh; digest byte Q `163a4a2f`. |

Duy nhất một mô phỏng hai trạng thái bằng Verilator và **SRAM logic**.
Icarus dừng lúc biên dịch vì cú pháp enum của D1, không thực thi job;
Verilator dùng nguyên byte D1. Thử âm COMPLETE trùng cạnh Q retire chỉ
thay **bản sao trace** và bị checker từ chối, không phải thử lỗi RTL.

Chưa có RAW rerun, mô hình macro, MCU/firmware/ABI, vPlan tổng thể, LEC
toàn hệ thống, timing 10 ns hay số liệu throughput/công suất. Các mốc
tick chỉ để đối chiếu thứ tự. Đối chứng firmware D1 30.116 và ngưỡng
27.104 chu kỳ vẫn thuộc phép so ghép cặp tương lai, không so với job này.
[Số liệu chuẩn hóa](results.json) · [Tái lập](REPRODUCE.vi.md).
