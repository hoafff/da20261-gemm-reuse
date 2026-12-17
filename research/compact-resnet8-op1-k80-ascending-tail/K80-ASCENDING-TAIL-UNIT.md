# Giữ A qua hai panel K80: kiểm tra RTL cục bộ

Ca thử dùng tám hàng đầu của Chelsea Op1 y15, cấu hình **M8/N16/K80**, hai panel N8. Reader, lõi Dot4, hàng đợi giao dịch, writer và controller đều chạy RTL. SRAM toán hạng dùng mô hình chức năng 512 B, một cổng đọc hoặc ghi. Testbench phát lệnh APB và cấp phản hồi P0 theo kịch bản có chờ; không chạy CPU hay toàn bộ SoC.

| Giao dịch trong ca thành công | D1 gốc và bản vá tắt | Bản thử bật |
|---|---:|---:|
| Đọc A qua P0 | 320 | **192** |
| Đọc B qua P0 | 320 | 320 |
| Ghi kết quả C qua P0 | 128 | 128 |
| Phản hồi P0 khớp giao dịch | 768 | 640 |
| ACK panel | 2 | 2 |

Bản thử giữ phần đầu K64 trong SRAM toán hạng. Ở panel đầu, phần đuôi K16 đi qua bốn nhóm K4, mỗi nhóm nạp 8 từ A và 8 từ B vào vùng đệm sẵn có. Panel sau dùng lại phần đầu và chỉ cho đuôi ghi vào SRAM sau khi đủ **256 lần cập nhật đã retire** và không còn nợ đọc của phần đầu. Ca thử bỏ được 128 lượt đọc A qua P0 (40%), không đổi số lượt đọc B, ghi C hoặc ACK. Cả 128 từ C khớp phép nhân signed tham chiếu; ảnh RAM của bộ thử khớp toàn bộ 4.096 từ. Phương án thêm logic trạng thái và tag, không thêm vùng chứa toán hạng.

**Đối chứng và xử lý lỗi.** Bản vá tắt khớp D1 gốc ở cả ba ca đã kiểm tra. Bản thử bật qua bốn ca; mỗi ca chạy một lần với seed 73. Ngoài ca thường, hai ca ghép lỗi native/tag do testbench đưa vào với đúng phản hồi C cuối: khi phản hồi C thành công thì lỗi native được ghi; khi phản hồi C báo lỗi thì lỗi ghi bộ nhớ được ưu tiên. Cả hai giữ ACK của panel trước, không phát ACK cuối hay COMPLETE. Ca còn lại cho phản hồi đọc B báo lỗi khi phần đầu A vẫn đang được giữ. Sau 128 phản hồi A và 2 phản hồi B, không có ghi C; quyền tái sử dụng bị hủy, trạng thái HALT vẫn giữ khóa và xóa cờ lỗi không mở lại START.

Kết quả xác nhận một thay đổi lưu lượng tại ranh giới M8 đã thử. Chưa thử reset/nạp lại, toàn hàng M32, hay mức giảm thời gian chạy. Chưa có kết luận về diện tích, năng lượng, timing 10 ns hoặc áp dụng thay đổi vào RTL mặc định.

