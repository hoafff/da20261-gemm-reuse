# Conv0: từ hai job M16 xuống một job M32

[Dải Chelsea đã công bố](../compact-resnet8-strip/README.vi.md) gồm 32 vị trí y=15…16, x=8…23, N=16 và K=27 đệm thành 28. Phép đo này thay cách chia job, không thay dải ảnh, lõi, SDK hay thuật toán. M16 chạy hai job; M32 chạy một. Cả bốn lượt CPU Dot4/D1 dùng đúng **một ELF mới**, cùng pack, làm tròn, ghi và đọc Q, cùng dữ liệu ảnh và W/Wᵀ đã nạp. Không ghép số M16 từ ELF M8/M16 trước đó: mã máy bốn hàm tính giữ nguyên nhưng địa chỉ lệnh đã dịch.

| Lịch | Pack | Tính C và chi phí gọi | Requant + ghi Q | Đọc Q + checksum | Điều phối/tail | Tổng chu kỳ |
|---|---:|---:|---:|---:|---:|---:|
| M16 CPU Dot4 | 8.778 | 21.018 | 32.360 | 3.650 | 94 | 65.900 |
| M16 D1 | 8.778 | 4.638 | 32.360 | 3.650 | 94 | 49.520 |
| M32 CPU Dot4 | 8.773 | 21.009 | 32.356 | 3.647 | 67 | 65.852 |
| M32 D1 | 8.773 | 4.218 | 32.356 | 3.647 | 67 | 49.061 |

Mốc bắt đầu trước pack đầu tiên, mốc kết thúc sau xuất checksum cuối; không tính boot, tiền xử lý ảnh và xếp trọng số ngoài chip. Mỗi ca một boot danh định, seed 73.

- **Gom job tiết kiệm 459 chu kỳ (0,93%) trên D1, so với 48 chu kỳ trên CPU.** Lợi thế D1 so với CPU tăng thêm 411 chu kỳ; ở M32, D1 dùng ít hơn 25,50% chu kỳ so với CPU M32 cùng lịch.
- Tách 459 chu kỳ: 303 trước LAUNCH, 21 trong tổng LAUNCH→DONE, 96 từ DONE tới marker post và 39 trong các pha chung. Một job bớt đi nghĩa là 20 giao dịch APB ngoài STATUS ít hơn; STATUS 548→545. Quan sát 21 chu kỳ trong phần LAUNCH→DONE không chứng minh datapath được tăng tốc.
- **DMA không giảm:** 224 yêu cầu đọc A, 448 đọc W, 512 ghi C, 1.184 phản hồi đúng owner sau một tick và 8 ACK ở cả hai lịch D1. CPU đủ 3.584 Dot4, không DMA. Q được requant, ghi và tiêu thụ thật; pha requant cộng consumer vẫn chiếm 36.003 chu kỳ, 73,4% đường D1 M32.
- **Đổi lại thêm 1.472 B cho A/C:** tổng SRAM dành riêng + đang dùng 10.240→11.712 B. C M32 dài 2.048 B, kết thúc ngay trước W tại 0x2800; word C cao nhất 0x27fc. Không có canary riêng giữa C và W, nên kiểm trực tiếp W bất biến và so toàn bộ RAM cuối. Bốn lượt qua kiểm tra độc lập: đúng signed A/C, đủ 512 byte Q khớp TFLite, đúng thứ tự consumer, guard, EXIT=0 và checksum `0x29873398`.

M32 là lựa chọn nhanh hơn trong hai lịch đã đo, không phải tối ưu tổng quát. Chỉ là mô phỏng chức năng một dải, không đại diện toàn mạng, không đo năng lượng, không chứng minh FPGA hoặc timing 10 ns. [Tái lập](REPRODUCE.vi.md) · [Số đo](results.json) · [Giả thuyết khóa trước](PREREG.txt).
