# Op1, đối chứng chia hàng K80 bằng phần mềm

**Kết quả âm:** chia K80 thành các nhóm 14+6+6+6 hàng làm giảm 160 giao dịch DMA nhưng tăng 236 chu kỳ. Giữ lịch hai lệnh làm mốc cho cấu hình đã đo.

## Cặp đo

Cùng một lượt mô phỏng seed 73 trên D1 RQ0 cho mỗi lịch, xử lý đủ một hàng Op1 của ResNet8 INT8 (Chelsea, y=15, 32 vị trí × 16 kênh, K=144). Cả hai dùng cùng ảnh/trọng số có sẵn trong SRAM 16 KiB, đường gom dữ liệu scatter có pad hai mép, và đường cộng hai tích riêng phần, lượng tử hóa early-zero theo ReLU và đọc kết quả. K64 luôn chạy trước bằng một lệnh M32. A của K80 được đóng gói đúng một lần; lịch chia gửi bốn lệnh K80 nối tiếp vào các lát địa chỉ không chồng nhau của A và C, xác nhận DONE, ACK và READY trước khi đi tiếp. Không đổi RTL.

| Chỉ số | K80 M32 | K80 M14+6+6+6 |
|---|---:|---:|
| Chu kỳ từ trước gom dữ liệu đến sau đọc và kiểm tra Q | 32,168 | 32,404 |
| Chu kỳ START→COMPLETE, cộng từng lệnh | 16,352 | 16,136 |
| Giao dịch DMA đọc A / đọc B / ghi C (từ 32 bit) | 1,792 / 2,304 / 1,024 | 1,312 / 2,624 / 1,024 |
| Tổng giao dịch DMA | 5,120 | 4,960 |
| Giao dịch CPU qua cổng SRAM P0, đọc / ghi | 1,708 / 1,793 | 1,708 / 1,793 |
| Đọc / ghi qua APB | 2,071 / 20 | 2,084 / 50 |
| ACK panel C | 16 | 18 |
| Yêu cầu / phản hồi lấy lệnh P1 | 19,406 / 19,406 | 19,576 / 19,576 |

Giảm 3,125% giao dịch DMA nhưng chậm hơn 0,734%. Hai đoạn gom dữ liệu, đoạn hậu xử lý và đoạn đọc/hash Q có cùng số chu kỳ. Tổng cửa sổ START→COMPLETE giảm 216, còn phần trước hậu xử lý ngoài các cửa sổ đó tăng 452. Mọi lần cấu hình, thăm dò và xử lý trạng thái đều được tính; các số này phân rã phép đo, không tách riêng nguyên nhân của độ chênh.

Đã đối chiếu các tích riêng phần lúc DMA ghi, 512 tổng C kiểu INT32, toàn bộ 512 byte Q theo tham chiếu TFLite (checksum có thứ tự `26609cba`) và đủ 4.096 từ SRAM với ảnh kỳ vọng của từng lịch. Hai firmware chỉ khác phần phát lệnh sau khi đóng gói A của K80. Lịch chia thay đổi khóa địa chỉ, thời điểm thấy C riêng phần và trạng thái/ACK theo từng lệnh, nên không được coi là thay thế giao thức trong suốt.

Chỉ kết luận cho lịch chia và mẫu warm đã đo; chưa đo lịch chia khác, cả lớp/mạng, nạp dữ liệu lạnh, năng lượng hay timing vật lý. SHA-256 biên bản kiểm tra trước lượt và biên bản kết quả lần lượt là `4cbcebb7111c3dfa5c18704ca791bb288a645b7f12ccbd95839115d331579cc5` và `63d144f4d33d4cbb28e5addd28a8a6a9a699b17c09ef22ca1639f6809b6ff0e8`.
