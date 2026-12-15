# Conv0 ResNet8: chi phí một tile trên Compact D1

**Với một tile 16 vị trí × 16 kênh ra, đưa phép nhân sang GEMM giảm từ 32.721 xuống 24.878 chu kỳ trên mỗi ảnh (−23,97%).** Cửa sổ đo gồm dựng A, tính C, hiệu chỉnh, lượng tử hóa, ghi và đọc lại Q để tính checksum. Hai ảnh cho cùng số chu kỳ nhưng khác C, Q và checksum. Đây là bốn lần khởi động mô phỏng với hai đầu vào cố định, không phải ước lượng cho toàn bộ tập ảnh hay toàn mạng.

## Tại sao thử tile này?

[Thử nghiệm FC2 lô một ảnh](../compact-fc2-m1-layout/README.vi.md) cho thấy chi phí gọi IP có thể lớn hơn cách tính bằng Dot4 trên CPU. Ở đây chọn **một** trường hợp khác: convolution đầu tiên của [ResNet8 từ MLCommons Tiny](https://github.com/mlcommons/tiny/blob/4addd0fa08d216e20637637874e084895f289da4/benchmark/training/image_classification/README.md), với 16 hàng thực và đủ 16 kênh đầu ra. Không ép N12 của FC2 vào N16; không quét kích thước rồi chọn trường hợp nhanh.

- Ảnh thật Chelsea và Coffee, không phải mẫu CIFAR-10 đánh giá chính thức. Ảnh INT8 32×32×3 ở SRAM ngay từ đầu. Chọn y=15, x=8…23 (đánh số từ 0). MCU lấy 3×3×3 phần tử theo thứ tự NHWC tạo từng hàng A. Cả hai đường đệm một số 0 ở cuối mỗi hàng và ở chiều K của trọng số: K thực 27, K lưu 28. Mỗi tile có 6.912 MAC hữu ích trong 7.168 vị trí nhân.
- CPU chạy Dot4 signed INT8 theo khối 2×2, bảy nhóm K4/đầu ra; IP nhận một descriptor (16,16,28), polling. Cả hai dùng một ELF, cùng top RC1 D1. Với từng ảnh, hai ảnh RAM khởi động chỉ khác đúng byte mode tại `0x0F8C`. Nạp trước cả W và Wᵀ, correction, multiplier, shift ở cả hai nhánh. Không tính chi phí camera, cắt và thu nhỏ, lượng tử hóa ảnh đầu vào, nạp RAM hay pack trọng số tĩnh. **Không nạp trước A, C hoặc Q.**

## Kết quả từng lần chạy

| Ảnh | Cách tính | Dựng A | Cửa sổ tính C | Q và checksum | Tổng | Checksum 32 bit |
|---|---|---:|---:|---:|---:|---|
| Chelsea | CPU Dot4 | 4.352 | 10.162 | 18.207 | 32.721 | `163a4a2f` |
| Chelsea | GEMM | 4.352 | 2.319 | 18.207 | 24.878 | `163a4a2f` |
| Coffee | CPU Dot4 | 4.352 | 10.162 | 18.207 | 32.721 | `87c940e8` |
| Coffee | GEMM | 4.352 | 2.319 | 18.207 | 24.878 | `87c940e8` |

Đếm cạnh lên giữa các store marker được P0 chấp nhận ở `0x0F90`. CPU: 141 → 4.493 → 14.655 → 32.862; GEMM: 141 → 4.493 → 6.812 → 25.019. Cửa sổ giữa gồm nhánh chọn, gọi hàm và, với IP, SDK, DMA, polling và trả về. **1.913 chu kỳ từ LAUNCH tới DONE chỉ là một phần của 2.319**, không dùng nó thay số đo cùng biên. Tốc độ tương đối của pha tính C là 4,38× nhưng toàn tile chỉ 1,315×. Hậu xử lý và checksum chiếm 73,19% đường GEMM. Cần tách thời gian tính Q khỏi chi phí đọc kiểm tra trước khi chọn hướng tối ưu tiếp.

## Bằng chứng và giới hạn

- Tensor đầu vào có zero point −128; trọng số có zero point 0. GEMM trả `C = A × W` dạng INT32. MCU tính `C[i,j] + bias[j] + 128 × Σₖ W[k,j]`, rồi requant hai bước theo từng kênh, ReLU và xuất Q INT8. Ví dụ kênh 2, hàng 0: Chelsea 2.177 + 8.884 → −108; Coffee 6.253 + 8.884 → −101. Số âm sau ReLU vẫn có thể biểu diễn số thực dương vì Q dùng zero point −128.
- Hai tile duy nhất có 512 giá trị C và 512 byte Q. C khớp giữa phép cộng từng tích theo chỉ số ảnh và phép nhân int64; Q khớp kernel C++ tham chiếu. **32.768 byte** khớp trên toàn Conv0 là đối chiếu **trên host**, không phải số byte chạy qua IP. Cùng metadata và input; không tuyên bố hai parser độc lập. Cả bốn boot khớp A, C, Q, checksum và toàn bộ dump RAM 16 KiB khi phát lại các store với byte mask. Hai ảnh không kích hoạt bão hòa trên; các vị trí tile nằm trong ảnh, chưa thử biên SAME trên SoC.
- CPU: 1.792 lần đi qua bốn địa chỉ lệnh Dot4, 448 mỗi địa chỉ, không có APB/DMA. IP: 112 lượt đọc A, 224 đọc W, 256 ghi C, đều 32 bit; 592 phản hồi đúng sau một chu kỳ, bốn ACK ở tick 5.348, 5.763, 6.294, 6.709. APB: 284 đọc và 10 ghi thành công. Dữ liệu và địa chỉ được đối chiếu, không chỉ đếm. Hai nhánh đều ghi và đọc lại 256 byte Q, ghi checksum trước marker 4 đúng 5 chu kỳ.
- Dùng 5.888 B cho dữ liệu trên 12.288 B khả dụng sau 4 KiB firmware. Riêng SRAM toán hạng 512 B chứa 8×28 = 224 B A mỗi dải. BSS kết thúc `0x7AC`; stack user bắt đầu `0xD00`, thấp nhất `0xCD0` (CPU) hoặc `0xCC0` (IP), tương ứng 48 hoặc 64 B. Không có trap, exit 0. Đây là kiểm tra trên các đường đã chạy, không bảo đảm mức dùng stack khi ngắt/lỗi.
- Cùng D1, không so D1 với stock hay đo riêng hiệu quả của một thay đổi RTL. CPU đã chặn khối và dùng Wᵀ nhưng chưa chứng minh tối ưu toàn cục. Hai ảnh không tạo hai phép ước lượng hiệu năng độc lập. Không phải kết quả MLPerf, không đo độ chính xác, năng lượng, tần số đạt được hay signoff. Kết quả này không thay đổi mặc định của IP.

Xem [nguồn, cách dựng và giới hạn tái lập](REPRODUCE.vi.md), [số đo và mã băm](summary.json), [firmware](tile.c), [testbench](tb.sv).
