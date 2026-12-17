# Op6: kiểm tra bộ chọn đọc tích lũy C

**Kết luận:** Ứng viên giữ nguyên hành vi trong phạm vi đã kiểm tra, chưa chứng minh giảm tải hay giảm trễ. Giữ riêng để nghiên cứu; chưa đưa vào RTL mặc định. Chưa có kết luận SoC đạt 10 ns.

Ứng viên thay cách chọn một trong 16 ngữ cảnh tích lũy bằng các nhánh chọn tường minh. Chỉ số chứa X/Z vẫn cho kết quả không xác định như bản gốc. Không thêm tầng pipeline hoặc thanh ghi, không đổi cổng ghi C, điều kiện commit hay xử lý lỗi. Thay đổi này độc lập với thí nghiệm tính trước cận DMA.

## Đối chiếu cục bộ

- **SAT hai trạng thái:** Lần kiểm cả khối trong một truy vấn hết thời gian, không cho kết luận. Sau đó tách chứng minh ở bốn từ C được chọn. Phần chọn cho kết quả giống nhau trên mọi giá trị nhị phân của 2.048 bit C và 4 bit chỉ số. Phần còn lại cũng tương đương khi bốn từ đã chọn là đầu vào chung tùy ý. Phần này so sánh đầu ra, tín hiệu điều khiển bộ nhớ, dữ liệu và điều kiện cập nhật kế tiếp với 3.647 bit trạng thái hiện tại tùy ý, kể cả trạng thái không tới được. Dữ liệu đọc bộ nhớ là đầu vào chung tùy ý. Đây là bằng chứng một bước ở khối GEMM cấu hình U2, không phải chứng minh tương đương toàn SoC.
- **Icarus bốn trạng thái:** 634 lượt đối chiếu, đủ 256 mã chỉ số gồm 240 mã có X/Z. Đã kiểm tra reset khi tầng tích lũy đang giữ kết quả hợp lệ, hủy do sai thẻ hoặc tràn số, 14 cạnh vừa phát phép tính vừa commit và 64 kết quả C đúng. Bộ nhớ dùng mô hình tất định. Icarus báo cần ép kiểu tại biểu thức gán có điều kiện dùng kiểu enum gốc; cả hai bản mô phỏng dùng cùng mã trạng thái viết tường minh để tương thích, còn SAT dùng khai báo gốc.

## Đối chiếu tích hợp U2

Verilator hai trạng thái, seed 73, cùng firmware và mô hình bộ nhớ với bản tham chiếu lưu sẵn. Cả 7/7 kịch bản cho cùng kết quả qua chân và bản ghi 102 trường khớp từng byte: 110.396 dòng lấy mẫu, trong đó 110.300 dòng khi hệ thống đang chạy. Không ghi mọi chu kỳ của bộ nạp.

Bảy kịch bản gồm bốn lượt thông thường, hai gói lỗi bị từ chối (CRC và dấu kết thúc), và một lần reset trong lúc đọc kiểm tra bộ nhớ rồi nạp lại thành công. Không dùng các lượt này để kết luận về X/Z hoặc reset khi DMA đang hoạt động.

| Chỉ số mỗi lượt thành công | Tham chiếu | Ứng viên |
| --- | ---: | ---: |
| FTX, số chu kỳ đến kết quả | 19.466 | 19.466 |
| FMA, số chu kỳ đến kết quả | 25.591 | 25.591 |
| Ghi C32 và ghi Q theo từ | 512 C32 + 128 từ Q | Khớp thứ tự, địa chỉ và dữ liệu |

Không có lợi ích về số chu kỳ. Chưa ánh xạ, chưa đo tải, trễ, diện tích hay năng lượng của ứng viên. Chỉ nên xét thay RTL khi có phép đo đối chứng mới. `RECEIPTS.tsv` ghi dấu vân tay của hồ sơ đã kiểm; bản tóm tắt không chứa đủ hiện vật để chạy lại thí nghiệm.
