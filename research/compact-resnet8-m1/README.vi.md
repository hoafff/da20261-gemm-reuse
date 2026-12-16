# Conv0 một hàng: chi phí gọi GEMM khi M=1

[Hai phép đo M=2 và M=8](../compact-resnet8-shapes/README.vi.md) cho thấy IP thắng CPU trên lát Conv0 đã chọn. Thử thêm đúng một điểm M=1 để xem chi phí cố định có xóa lợi thế không. [Giả thuyết đã khóa](PREREG.txt) trước khi dựng firmware.

Lấy hàng đầu của cùng lát Chelsea tại y=15, x=8 (chỉ một vị trí không gian), 16 kênh đầu ra, K=27 đệm 0 thành K=28. CPU dùng Dot4 **1×2**, không chạy hàng giả. Ba lượt dùng đúng một ELF với epilogue MULH + MUL; mode byte ở `0xf8c` chọn CPU trên phần cứng D1 hoặc GEMM trên D0/D1. Giữa hai cấu hình IP chỉ đổi một bit `SAMEGROUP_AB`. Dữ liệu ảnh, trọng số hai layout và tham số đã hiện diện trong SRAM trước marker 1.

| Đường | im2col | Marker 2→3 | Requant + ghi Q + checksum | Marker 1→4 | LAUNCH→DONE | Đọc STATUS |
|---|---:|---:|---:|---:|---:|---:|
| CPU Dot4 1×2 | 253 | 929 | 1.054 | 2.236 | — | 0 |
| D0 | 253 | 824 | 1.054 | 2.131 | 414 | 60 |
| D1 | 253 | 782 | 1.054 | 2.089 | 372 | 54 |

Số liệu là chu kỳ, trừ cột STATUS đếm giao dịch đọc APB `0x4000101c` trong cả boot. Marker 1→4 không phải toàn bộ boot. Marker 2→3 của GEMM bao gồm 303 chu kỳ trước LAUNCH và 107 sau DONE ở cả hai arm. Phần sau gồm phát hiện kết thúc qua polling và trả về từ SDK; không coi 410 chu kỳ là chi phí bất biến với kích thước khác.

- **D0→D1:** bớt 42 chu kỳ, bằng 10,14% thời gian LAUNCH→DONE hoặc 1,97% toàn cửa sổ. Hai panel × bảy nhóm K4 bớt 14 tick PLAN và 28 tick READ_WORDS; LOAD_B vẫn 234 tick. Trong D1 có 12 tick đọc A SRAM cùng lúc ghi B slab, 0 tick nhận A cùng lúc ghi B slab. Đó là các giao quan sát được, không phải số chu kỳ tiết kiệm.
- **CPU→D1:** bớt 147 chu kỳ (6,57%), nhưng D0 tự nó đã tiết kiệm 105 (4,70%). Không thấy đổi bên thắng ở điểm M=1 này. Đây là một điểm bổ sung, không phải suy ra GEMM luôn thắng M=1. Kernel CPU tại M lẻ là 1×2, còn các điểm M chẵn dùng 2×2. Với công việc khác có packing lạnh, người tiêu thụ khác hoặc kích thước N/K khác, cần đo lại.
- **Đúng chức năng:** khớp 28 byte A, 16 phần tử C INT32, 16 phần tử Q INT8 và toàn bộ 4.096 word RAM ở cả ba lượt; checksum `0xf33c4a89`, EXIT=0. C kiểm bằng tích vô hướng signed, Q đối chiếu thêm với C++ TFLite. CPU chỉ thực thi 112 Dot4 và không DMA. Mỗi arm IP có một descriptor, hai ACK, 7 đọc A, 112 đọc B và 16 ghi C; 135 cặp REQ/RET cách đúng một tick. Bốn context 2×2 phát/retire mỗi nhóm K4 của IP phản ánh tổ chức phần cứng, không phải số hàng hữu ích. D0/D1 có cùng thứ tự DMA và dữ liệu theo trace khi bỏ timestamp.

Ba mô phỏng chức năng, seed 73. Không đại diện toàn ResNet8, không phải MLPerf, không có đo năng lượng, tổng hợp hay timing signoff 10 ns. [Số liệu và dấu vết chuẩn hóa](results.json) · [Tái lập](REPRODUCE.vi.md).
