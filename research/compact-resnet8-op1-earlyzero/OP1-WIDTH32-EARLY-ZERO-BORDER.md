# Op1 Chelsea y=0: kiểm tra bỏ qua sớm ở hàng biên

Một cặp seed73 trên **cùng hai binary RISC-V đã khóa** của đối chứng Op1: ReLU chuẩn và bỏ qua bước nhân/dịch khi `z≤0` (Q khi đó bằng −128). Không sửa chương trình, RTL, bố trí RAM hay chọn lại theo kết quả. Chỉ thay dữ liệu thành Chelsea y=0, x=0…31, M32/N16/K144, hai lệnh K64+80; đây là profile hình học giữ lại trên **cùng ảnh**, không phải ảnh chưa từng thấy hoặc bài Op2. Không suy rộng shortcut sang lượng tử tuyến tính/no-ReLU.

**Biên được đo thế nào.** Hai arm cùng nạp sẵn 512 byte của hàng trên ảo, đúng mã SAME INT8 `0x80` (−128), rồi hai hàng T22 thực. Trong cửa sổ chạy, mỗi arm đọc 376 từ 32 bit từ hàng ảo và 752 từ từ hai hàng thật; firmware vẫn tự ghi 24 từ pad hai mép trái/phải. **Không** đo chi phí dựng hàng trên hoặc truyền dữ liệu lạnh. Cửa sổ m0→m5 từ trước gom đến sau đọc Q có thứ tự và ghi checksum; startup và EXIT nằm ngoài.

| Chỉ số của cặp y0 | ReLU chuẩn | Bỏ qua sớm |
|:--|--:|--:|
| Tổng chu kỳ mô phỏng | 37.233 | **33.617** |
| Ghép và lượng tử hóa | 14.838 | **11.222** |
| Lệnh retire trong cửa sổ | 21.488 | 19.753 |
| Lệnh retire trong ghép/lượng tử | 7.791 | 6.056 |
| MULH trong ghép/lượng tử | 512 | 303 |
| P1 nhận/trả, mỗi phía | 21.763 | 20.028 |

Giảm **3.616 chu kỳ (9,71%)** trên đúng cặp này; phần trước ghép **21.485** và đọc Q/hash **910** không đổi. Luồng thực tế bỏ qua 209 đầu ra (13/90/67/39 theo lane); còn 303 MULH. Không lấy chênh lệch retire hoặc P1 làm phép đo tách chi phí nhánh.

Phản biện độc lập đã đọc lại log gốc: khớp từng phần C64/C80 khi DMA ghi, 512 raw C cuối (C0 đã ghi đè bằng tổng và giữ C1), 512 byte Q đối chiếu TFLite và toàn bộ 4.096 từ RAM, checksum `e29881e2`. Tái dùng A sau COMPLETE/W1C/READY, 16 ACK và EXIT=0. P0 CPU 2.328 đọc/1.793 ghi, DMA 5.120 từ, APB 2.071 đọc/20 ghi ở **mỗi** arm; không có giảm lưu lượng P0.

Đối với **riêng y0**, nếu sau này thay 11.222 chu kỳ ghép/lượng tử và giữ phần còn lại tương đương, mục tiêu tiết kiệm ít nhất 5% trên 33.617 đặt trần cho thời gian thay thế **D ≤9.541 chu kỳ**. Đây là ngưỡng quyết định, không phải số đo postpass. Không kết luận cho cả lớp/mạng, ảnh khác, năng lượng, timing 10 ns hay phần cứng.

Hai lượt được lưu bền và đã mở lại kiểm tra. Biên nhận SHA-256: preboot `58bca19beeea73c1d062b44356e3dcce098d6409b882e25894c5c4596aa46481`; cặp y0 `b451ce49c9970e528702727b55df393c8c530f19b172714b7c82603326f5b81b`.

