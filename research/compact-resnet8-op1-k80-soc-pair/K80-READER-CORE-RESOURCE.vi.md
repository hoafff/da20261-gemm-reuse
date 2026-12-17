# Op1 K80: chi phí phần cứng của khối đọc và lõi GEMM

Bật K80 làm **tăng 2,95% tổng diện tích cell chuẩn** trong cụm khối đọc và lõi GEMM sau ánh xạ. Trong [phép thử chức năng SoC](K80-SOC-PAIR.vi.md), ca y15 vẫn giảm 960 chu kỳ (2,984%) nhưng thiếu 6 chu kỳ so với ngưỡng 3%. Hai phép đo có phạm vi khác nhau; không dùng diện tích của cụm con nhân với số chu kỳ toàn SoC để suy ra chỉ số diện tích–độ trễ.

| Tài nguyên cùng phạm vi | OFF | Bật K80 | Chênh lệch |
| --- | ---: | ---: | ---: |
| FF | 3.807 | 3.839 | +32 |
| Cell chuẩn, gồm FF | 29.911 | 30.885 | +974 |
| Tổng diện tích cell chuẩn theo Liberty (µm²) | 421.652,905 | 434.099,651 | +12.446,746 (+2,95%) |
| Diện tích cell tổ hợp theo Liberty (µm²) | 288.452,171 | 299.748,663 | +11.296,492 (+3,92%) |
| Macro SRAM22 1RW, 512 byte | 1 | 1 | Không đổi |

Hai bản dùng cùng nguồn, cổng giao tiếp và luồng Yosys/ABC với thư viện cell chuẩn Sky130 9T SS. Kích thước ma trận vẫn là đầu vào động; chỉ khác bật/tắt K80. Không thêm kho chứa toán hạng thứ hai. Trong biểu diễn logic trước ánh xạ, 32 FF tăng thêm gồm 18 bit thẻ ở FIFO, 8 bit giữ quyền sở hữu dữ liệu, 2 bit theo dõi lát K và 4 bit thẻ trước đây gộp chung nay phải giữ riêng.

Bản OFF hoàn tất ở lần đầu. CUT bị ngắt giữa bước tổng hợp; lần gọi phục hồi tách nền không để lại kết quả. Sau đó chỉ chạy lại CUT bằng phiên foreground với cùng lệnh và thư viện; cả hai pha đều hoàn tất. Không chạy lại OFF. Diện tích trong bảng không tính macro, dây hay khoảng trống đặt cell; không phải diện tích die. Không có phép đo công suất, năng lượng hay timing 10 ns. **Giữ K80 làm phương án nghiên cứu, chưa bật mặc định.**

Dấu băm SHA-256 của hồ sơ đối chiếu: `318f8396552cf5097f3332375fd93c6eeb084c99077aa887b5205da47af2ac5b`.
