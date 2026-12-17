# Op6: đối chiếu hai cách kiểm tra giới hạn truy cập DMA

**Kết luận:** Cả bảy kịch bản mô phỏng U2 đều khớp bản tham chiếu. Năm lượt chạy thành công giữ nguyên số chu kỳ. Chưa có bằng chứng giảm trễ, diện tích hay năng lượng. Giữ ứng viên ở phạm vi nghiên cứu, chưa thay RTL mặc định và chưa kết luận SoC đạt 10 ns.

## Thay đổi và giả thuyết

Mỗi giao dịch DMA truy cập một từ 4 byte. Với địa chỉ bắt đầu `a` và cận trên loại trừ `hi`, phép kiểm tra cũ là `a + 4 ≤ hi`. Ứng viên tính trước địa chỉ bắt đầu lớn nhất `hi − 4` cho từng vùng rồi so sánh với `a`. Ý tưởng là tách phép tính cận khỏi đường chọn địa chỉ muộn. Tính trước nhiều cận có thể làm tăng phần cứng, nên cần đo trên các bản ánh xạ cùng điều kiện.

Đầu vào không dấu 32 bit được mở rộng bằng bit 0 trước phép so sánh **có dấu 33 bit**. Ví dụ, với `hi = 3`, cận mới bằng `−1`, không địa chỉ nào hợp lệ. Kiểm tra cận dưới, căn hàng, quyền đọc/ghi và cơ chế nạp lệnh không đổi. Không thêm tầng pipeline.

## Kết quả kiểm tra

| Phạm vi | Bằng chứng |
| --- | --- |
| Số học độc lập | Z3 không tìm được phản ví dụ trong 5 truy vấn về biên, giới hạn RAM và mô hình giá trị xác định/không xác định khi chọn cận. Cả 3 truy vấn đối chứng cho cách tính sai đều có phản ví dụ. Đây không phải chứng minh tương đương toàn SoC. |
| Hai khối phát yêu cầu và điều phối bộ nhớ | Icarus bốn trạng thái, TK32 và TK64, mỗi loại bật/tắt E1. Mỗi cấu hình: 8.253 chu kỳ, 16.506 lượt đối chiếu trước/sau cạnh, không sai khác ở đầu ra, trạng thái và giao diện bộ nhớ. Có 51.600 phép kiểm tra số học riêng, gồm 51.200 trường hợp X/Z, cùng 2.400 phép chọn cận. Hai khối nhận kích thích riêng, dùng mô hình SRAM giả lập tất định. |
| SoC U2, TK64, E1 bật | Verilator, seed 73. Cùng firmware và mô hình nhớ với bản tham chiếu lưu sẵn. Cả 7/7 kịch bản khớp kết quả báo qua chân và khớp từng byte của bản ghi 102 trường. Có 110.396 dòng lấy mẫu, gồm 110.300 cạnh khi hệ thống chạy, kể cả phần sau tín hiệu kết quả. Không ghi mọi chu kỳ nạp. |

Bảy kịch bản gồm bốn lần chạy bình thường (Chelsea và Coffee, mỗi ảnh chạy FTX và FMA), hai lần từ chối gói nạp lỗi (CRC và dấu kết thúc), và một lần reset trong lúc đọc kiểm tra bộ nhớ rồi nạp lại Chelsea FTX thành công. Đây không phải thử reset giữa giao dịch DMA.

| Từ lúc cho phép chạy đến trước cạnh báo kết quả | Bản tham chiếu | Ứng viên |
| --- | ---: | ---: |
| FTX, chu kỳ | 19.466 | 19.466 |
| FMA, chu kỳ | 25.591 | 25.591 |
| Truy cập DMA mỗi lượt thành công | 576 đọc + 640 ghi | 576 đọc + 640 ghi |
| Lần làm mới luồng lệnh do chuyển quyền mỗi lượt | 2 bắt đầu + 2 hoàn tất | 2 bắt đầu + 2 hoàn tất |

Các lượt chạy thành công không gặp yêu cầu DMA bị từ chối hay xung đột ghi và nạp lệnh cùng một từ. Không dùng các lượt này để kết luận đã bao phủ các tình huống đó.

## Giới hạn tái lập

Lần đầu dừng trước khi biên dịch vì chương trình kiểm tra đối chiếu nhầm tệp dấu băm. Lần chạy lại chỉ sửa đích đối chiếu. Đã rà soát độc lập phạm vi thay đổi và kết quả. Tệp thực thi mô phỏng không nằm trong danh sách băm ban đầu; dấu băm của nó được ghi nhận riêng sau khi chạy. `RECEIPTS.tsv` chỉ xác định các hồ sơ đối chiếu, không chứa đủ hiện vật để chạy lại thí nghiệm.
