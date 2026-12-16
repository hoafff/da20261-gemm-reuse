# A2b: điều kiện hoàn tất RAW+Q qua controller thật

**Kết quả:** phép thử hẹp qua cả bốn nhánh. Gói nghiên cứu tách biệt, không
thay RTL mặc định, SDK hay thanh ghi APB. Controller gốc RC1 là đối chứng;
bản thử chỉ bổ sung opt-in qua tín hiệu cấu hình của testbench. Khi START
được chấp nhận qua APB, bản thử giữ bản chụp P/Q/epoch cho M=N=16, K=28;
mô hình khóa vẫn đi qua fabric. Không có đường Q mode khả dụng cho CPU
thật hoặc thêm capability vào ABI.

| Nhánh | C ghi thực vào RAM | Q ghi thực vào RAM | P đọc | ACK panel C / Q | Kết cục |
|---|---:|---:|---:|---:|---|
| RAW, Q tắt | 256 | 0 | 0 | 4 / 0 | SUCCESS cùng cạnh ACK C cuối như controller gốc |
| Q cuối được giữ rồi trả OK | 256 | 64 | 1 | 4 / 4 | SUCCESS cạnh kế tiếp khi số đếm đã đủ và transport hết nợ |
| Q cuối bị fabric trả ERR | 256 | 63 | 1 | 4 / 3 | Chỉ ERROR, vẫn khóa; 0x11, địa chỉ old owner 0x38fc |
| Old C OK cùng lỗi native, Q cuối đã xuất hiện | 256 | 64 | 1 | 3 / 3 | Chỉ ERROR 0x12; C/Q có ghi vật lý nhưng không phát ACK panel cuối |

Nguồn C, DONE, Q và một lần đọc P là đầu vào có kịch bản. Actual writer
RC1, controller thật đã thêm cổng thử nghiệm, issuer/fabric E1 từ A2a
và một view SRAM logic thực thi bắt tay. C được kiểm theo từng word có
dấu; Q là word oracle đã chuẩn bị, không phải tính toán của Mini U ở
lượt này. Hậu kiểm CPU giả lập đọc C256, Q64 ở ba nhánh Q và sáu word
guard. Với ERR, Q64 gồm một địa chỉ cuối vẫn giữ sentinel; chỉ **63**
word Q ghi thật. Hai nhánh lỗi cần reset để đọc hậu kiểm, không hồi
tác ghi đã được SRAM cho qua.

- Giữ yêu cầu Q cuối 13 cạnh tại kết nối riêng của testbench, kiểm payload
  bất biến. APB khi chờ đọc PANELS=4 nhưng còn BUSY, chưa có SUCCESS/IRQ.
  Phản hồi Q OK chưa mở khóa ngay; cổng P0/P1 ở cạnh SUCCESS vẫn nhận
  luật khóa cũ, trả guard ERR ngay cả sau khi trạng thái chuyển.
- W1C trùng sự kiện mới không xóa SUCCESS hoặc ERROR mới. ERR do đưa
  mask sai đúng Q cuối vào **fabric thật** để tạo lỗi guard trên đường
  trả, không phải tiêm lỗi vào mảng SRAM. Có ứng viên P hợp lệ ở cạnh
  ERR nhưng không thay nợ cũ; không có ACK Q cuối, và xóa IRQ không
  mở khóa.
- Nhánh native FATAL thấy C cũ đã có OK từ RAM, song **writer thật**
  không ACK panel cuối. Yêu cầu Q đã xuất hiện trước cạnh lấy mẫu
  được giữ rồi ghi đúng một lần; không ACK Q cuối khi drain. Ứng viên P
  mới còn hợp lệ sau halt không thể đi vào issuer.
- RAW mode được so từng tín hiệu xuất và hành vi APB với bản RC1 gốc
  ở 1.713 **điểm lấy mẫu thực thi** TK64/E1 (gồm setup/access, trước/sau
  cạnh), không phải LEC hay toàn bộ trạng thái. Tệp stock không bị sửa.
  APB phiên bản này ready ngay ngoài reset; việc giữ Q không phải wait
  state nhân tạo ở APB. Điểm lấy mẫu và mốc cạnh chỉ chứng minh thứ tự,
  không dùng làm benchmark.

**Còn mở:** full A2b/B0–B5, TK32/E2 và equivalence toàn phần, Mini U/96
đọc metadata trong cùng đường controller, cả hai SRAM view cùng build,
actual CPU/IF/IRQ/driver và fault matrix A3, SoC pair, timing 10 ns,
LEC tích hợp, layout hay power. Không chứng minh GEMM nhân ma trận,
latency ứng dụng, 100 MHz hoặc tape-out từ phép thử này.
