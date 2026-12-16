# Đối chứng vị trí mã của vòng đọc Q

Trong [thí nghiệm one-MULH](../compact-resnet8-strip-requant/README.vi.md), 4.096 chu kỳ giảm ở pha requant và 1.028 chu kỳ giảm ở pha đọc Q. Vòng đọc có cùng 26 byte mã ở hai bản nhưng đổi địa chỉ. Hai lượt dưới đây **giữ phép requant one-MULH như nhau**, cùng D1, cùng dải Chelsea M16×2 và cùng seed 73, để tách hiệu ứng đó.

| PC của `consume8` | Pack | Compute | Requant | Đọc Q + hash | Điều phối/tail | Toàn cửa sổ |
|---|---:|---:|---:|---:|---:|---:|
| 0x82e | 7.958 | 4.640 | 27.220 | 4.670 | 94 | 44.582 |
| 0x820 | 7.958 | 4.640 | 27.220 | 3.642 | 94 | 43.554 |

**Đổi vị trí tái tạo đúng 1.028 chu kỳ chênh lệch.** Cả hai ảnh dùng cùng mã consumer byte-for-byte. Hai vùng đích chồng địa chỉ nên chạy riêng hai ảnh RAM. AUIPC và JALR giữ nguyên PC 0x654/0x658, cách gọi, thanh ghi và PC trở về 0x65c; chỉ immediate đích JALR và vị trí đặt mã trong slot thay đổi giữa hai ảnh. Dời bảng descriptor và một hàm phụ không chạy giống hệt ở cả hai ảnh để không đè dữ liệu.

Bốn lần gọi/boot đều tiết kiệm 257 tick mỗi lần ở 0x820: JALR→entry 3→2, entry→RET 1.155→899, RET→caller 2→2. Cùng đủ 512 lệnh đọc byte, 508 khoảng giữa hai LBU trong cùng lần gọi đều 9→7 tick. Trace quan sát của pack/compute/requant và DMA/APB khớp sau căn mốc. Đây là hiệu ứng placement trong đối chứng này, không xác định cơ chế stall cụ thể ở khâu fetch hay quy tắc canh lề tổng quát.

Cả hai lượt qua kiểm tra độc lập: signed A/C chính xác, 512 byte Q khớp C++ TFLite và được đọc đúng thứ tự, checksum `0x29873398`, toàn RAM/guard, 1.184 DMA và 8 ACK đúng. Không thêm lượt CPU, không thay RTL, SDK, không đo power hay xác nhận timing 10 ns. Không quy 1.028 chu kỳ này cho toán học one-MULH hay cho GEMM. [Giả thuyết trước chạy](PREREG.txt) · [Tái lập](REPRODUCE.vi.md) · [Số đo](results.json).
