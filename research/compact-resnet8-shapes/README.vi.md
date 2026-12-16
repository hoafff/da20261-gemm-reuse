# Conv0: che thời gian đọc A khi nạp B ở hai chiều cao tile

**Câu hỏi.** Với cùng lõi GEMM, thay một bit `SAMEGROUP_AB` có còn tiết kiệm chu kỳ khi chỉ dùng 2 hàng thay vì đủ 8 hàng? [Giả thuyết trước chạy](PREREG.txt) chọn M=2 vì đây là số hàng chẵn nhỏ nhất của đối chứng CPU Dot4 2×2, và M=8 vì vừa một dải hàng phần cứng. Không tìm điểm cắt bằng cách thử nhiều M rồi chọn kết quả thuận lợi.

## Sáu lần chạy, một ảnh, một lớp

Lấy các vị trí đầu của cùng lát Conv0 ở y=15, x=8…9 và x=8…15 trên ảnh Chelsea đã xử lý. N=16 kênh, K=27 (3×3×3), đệm một số 0 tới 28 ở cả hai đường. Mỗi M dùng một chương trình RV32 riêng để giữ kích thước tĩnh. Cả ba lượt cùng M dùng **đúng một ELF** và RAM khởi tạo chỉ khác byte chọn CPU/GEMM. CPU chạy trên cấu hình D1, không phát DMA. D0 và D1 dùng chung core history, chỉ đổi binding 0/1 ở top. Không thay bằng RTL mặc định; không dùng biến thể rút gọn requant.

| M | Đường chạy | im2col | Tính C¹ | Requant + ghi Q + checksum | Toàn cửa sổ² | LAUNCH→DONE | Đọc STATUS³ |
|---:|:---|---:|---:|---:|---:|---:|---:|
| 2 | CPU Dot4 | 507 | 1.479 | 2.176 | 4.162 | — | 0 |
| 2 | D0 | 507 | 893 | 2.176 | 3.576 | 483 | 70 |
| 2 | D1 | 507 | 837 | 2.176 | 3.520 | 427 | 62 |
| 8 | CPU Dot4 | 2.184 | 5.103 | 8.739 | 16.026 | — | 0 |
| 8 | D0 | 2.184 | 1.517 | 8.739 | 12.440 | 1.107 | 159 |
| 8 | D1 | 2.184 | 1.377 | 8.739 | 12.300 | 967 | 139 |

¹ Chu kỳ giữa marker 2 và 3, gồm gọi hàm, thiết lập, chờ và trả về khi dùng GEMM. ² Chu kỳ giữa marker 1 và 4, không phải toàn bộ boot; ảnh, W, Wᵀ và tham số đã có trong SRAM. ³ Số giao dịch APB đọc `0x4000101c` trong cả boot, không phải số chu kỳ.

**Phần quy được cho bit overlap.** D0→D1 tiết kiệm 56 chu kỳ tại M=2 và 140 tại M=8: lần lượt 11,59% và 12,65% của LAUNCH→DONE, nhưng chỉ 1,57% và 1,13% của cửa sổ hoàn chỉnh. Trong hai trường hợp này hiệu chu kỳ còn nguyên đến marker 4. Không giả định điều đó đúng cho mọi vòng polling.

| M | Nhóm K4 | PLAN bỏ được | READ_WORDS bỏ được | LOAD_B D0/D1 | D1: đọc A cùng tick ghi slab B | D1: trả A cùng tick ghi slab B |
|---:|---:|---:|---:|:---|---:|---:|
| 2 | 2 × 7 | 14 | 42 | 236/236 | 12 | 12 |
| 8 | 2 × 7 | 14 | 126 | 236/236 | 53 | 54 |

Đếm cờ đọc và trả A riêng, không cộng hai cột cuối vì có thể trùng tick. Không có đọc và ghi đồng thời trên SRAM A một cổng. Các trạng thái khác có cùng số tick giữa D0 và D1 trong từng M. Ở hai điểm đo, phần tiết kiệm khớp 14 × (1 PLAN + M + 1 READ_WORDS); đây là đối chiếu trace, không phải định luật cho mọi kích thước. [Cặp M=16 đã công bố](../compact-resnet8-overlap/README.vi.md) bỏ 280 chu kỳ trên 28 nhóm đầy hàng, không chạy lại ở đây.

**Phần không quy được cho bit này.** So với CPU, D1 giảm 15,43% và 23,25% cửa sổ tại M=2 và 8, nhưng D0 đã nhanh hơn CPU ở cả hai điểm. Không có điểm giao trong hai phép so sánh, không suy ra M tối thiểu để dùng IP. Vị trí lệnh và mã máy khác giữa hai M; chỉ so sánh các đường trong từng M. Chi phí xuất Q vẫn lớn hơn pha tính C của D1.

## Điều kiện chấp nhận

- Cả sáu lần trả EXIT=0. Khớp A/C/Q từng byte ở marker tương ứng và toàn bộ 4.096 word RAM cuối mỗi lần, kể cả vùng bảo vệ. C lấy từ tích vô hướng INT8 có dấu, Q đối chiếu thêm với lát C++ TFLite. Checksum M=2: `0x1fb510f6`; M=8: `0x4428abea`.
- CPU thực thi 224/896 Dot4. Mỗi lượt GEMM có một descriptor, 2 ACK, 14/56 đọc A, 112 đọc B, 32/128 ghi C; 158/296 cặp yêu cầu và phản hồi cách nhau một tick. Không đổi thứ tự giao dịch DMA giữa D0 và D1 khi bỏ timestamp. Đọc lại log độc lập cho cùng kết quả.
- [Số đo](results.json) · [Tái lập](REPRODUCE.vi.md) · [SHA nguồn và kết quả](receipts.txt). Sáu mô phỏng chức năng seed 73, không phải mẫu thống kê độc lập, đánh giá toàn ResNet8, MLPerf, phép đo năng lượng, hay bằng chứng đạt 100 MHz.
