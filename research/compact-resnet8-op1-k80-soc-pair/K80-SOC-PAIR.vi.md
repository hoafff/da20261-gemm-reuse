# Op1 M32 trên SoC: giảm đọc A, nhưng chưa qua ngưỡng tốc độ

Bật thử giữ lại đầu A cho tác vụ K80 giúp hàng y15 giảm **960 chu kỳ, từ 32.168 xuống 31.208 (2,98433%)**. Kết quả đúng số, nhưng còn thiếu **6 chu kỳ** so với ngưỡng nghiên cứu 3% đã đăng ký (≤31.202), và 649 chu kỳ so với ngưỡng sản phẩm 5% (≤30.559). **Chưa chọn làm mặc định.**

## Cặp đối chứng và kết quả

Cùng firmware RV32, CPU thực thi lệnh và phát APB thật trong mô phỏng RTL SoC D1, cùng mô hình SRAM, dữ liệu đã nạp và seed 73. Mỗi lượt chạy hai tác vụ K64+80 cho một hàng Chelsea M32/N16. Chỉ bật/tắt thay đổi ở reader/core của K80. Mỗi đối chứng tắt khớp toàn bộ bản ghi đo cũ đến EXIT; bản bật khớp phần trước K80 đến cả START của tác vụ hai. Tính chu kỳ từ trước gom đến ghi xong checksum, không tính nạp dữ liệu hay EXIT.

| Ca | Tắt | Bật | Giảm |
| --- | ---: | ---: | ---: |
| y15, ca đặt ngưỡng trước | 32.168 | 31.208 | 960 (2,98433%) |
| y0, kiểm tra độ nhạy | 32.377 | 31.417 | 960 (2,96507%) |

y0 dùng đúng hai bản thực thi đã khóa, với hàng đệm trên nạp sẵn. Đây là kiểm tra hình học trên cùng ảnh, không phải ảnh độc lập; không đo chi phí tạo đệm và không thay đổi quyết định theo y15.

Ở cả hai hàng, tổng giao dịch DMA giảm **5.120 → 4.608**: riêng K80 giảm A **1.280 → 768** từ, còn các lượt B và C giữ nguyên. Các lượt CPU P0 giữ nguyên và không phát sinh truy cập P0 của CPU khi tác vụ đang chạy. K80 từ START đến COMPLETE giảm **9.524 → 8.562** chu kỳ; COMPLETE đến READY tăng **39 → 41**. Gom, K64, lượng tử hóa và đọc Q/ghi checksum không đổi trong từng cặp. Có ít hơn 120 lượt đọc trạng thái APB và ít hơn 600 lượt nhận/trả P1 mỗi phía; không cộng các số đếm đó như các khoản tiết kiệm độc lập.

Cả hai bản giữ đủ 16 ACK, hai luồng partial C, raw C sau gộp, 512 byte Q và 4.096 từ RAM cuối đúng tham chiếu. Checksum y15 `26609cba`; y0 `e29881e2`; EXIT 0. Dữ liệu cuối khớp không có nghĩa các panel trở nên sẵn sàng vào cùng thời điểm: ACK đầu của K80 trễ hơn 18 chu kỳ, ACK thứ hai sớm hơn 242. Firmware đã thử chỉ dùng dữ liệu sau READY, không kiểm chứng một chương trình muốn đọc kết quả giữa chừng.

## Kết luận

Có bằng chứng giảm lưu lượng và giảm thời gian trên hai hàng đã thử, nhưng **không đạt tiêu chí tiến độ đã chốt ở y15**. Giữ đối chứng phần mềm làm mốc, không suy ra lợi thế diện tích hay năng lượng từ lượt đọc ít hơn. Chưa có số timing ASIC 10 ns, chạy FPGA hoặc đánh giá toàn mạng cho thay đổi này.

**Biên nhận SHA-256 của cặp đo:** y15 `6a5358851ef684401eb004709cc4046e5ad671efbf6a37e648fdf29e58166347`; y0 `fd20c4fe25fa62ec3177343f1f3123321c19afab65538cd8b5a4fdd59bc83a9f`.
