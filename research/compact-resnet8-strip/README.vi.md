# Conv0: gom 16 hàng so với 8 hàng trên cùng dải ảnh

Đo một dải Conv0 INT8 thật của Chelsea, **32 vị trí khác nhau × 16 kênh**, K=27 đệm thành 28. M8 dùng bốn lát; M16 dùng hai. Mỗi lát tạo A từ ảnh, tính C, ghi Q và đọc Q để nối checksum. Q của cả dải còn trong RAM tới khi trả kết quả. Hai lịch dùng đúng một ELF, cùng phép tính và cùng D1 RTL; chỉ byte mode phân biệt bốn lượt. Không thêm API batch hay thay SDK.

| Lịch | Pack | Tính C và chi phí gọi | Requant + ghi Q | Đọc Q + checksum | Điều phối/tail | Tổng chu kỳ |
|---|---:|---:|---:|---:|---:|---:|
| M8 CPU Dot4 | 7.968 | 23.036 | 31.324 | 4.676 | 146 | 67.150 |
| M8 D1 | 7.968 | 5.512 | 31.324 | 4.676 | 146 | 49.626 |
| M16 CPU Dot4 | 7.958 | 23.018 | 31.316 | 4.670 | 94 | 67.056 |
| M16 D1 | 7.958 | 4.640 | 31.316 | 4.670 | 94 | 48.678 |

Đo từ trước pack đầu tiên đến sau xuất checksum cuối. Không tính boot, chuẩn hóa ảnh hay xếp W/Wᵀ từ bên ngoài; im2col và đọc lại Q có tính. Mỗi boot danh định chạy một lần, seed 73.

- Gom M16 giảm **948 chu kỳ (1,91%)** trên đường D1, so với **94 chu kỳ** trên đường CPU. Riêng chênh lệch lợi thế D1-vs-CPU giữa hai lịch là 854 chu kỳ trong phép đo này. D1 giảm 26,10% ở M8 và 27,41% ở M16 khi so với CPU cùng lịch.
- Tách 948 chu kỳ: **608** từ marker compute tới LAUNCH; **42** từ tổng thời gian LAUNCH→DONE; **222** từ DONE tới marker post; **76** ở pack, requant, consumer và điều phối chung. Khoảng LAUNCH→DONE đo thời gian thấy được, không tách được nhân quả cho datapath. Mỗi job giữ đúng 20 giao dịch APB ngoài STATUS; tổng lượt đọc STATUS 556→548. Log APB chỉ ghi hướng, địa chỉ và lỗi, không ghi payload.
- Cả hai lịch D1 có **1.184** giao dịch DMA hợp lệ: 224 đọc A, 448 đọc W, 512 ghi C; 8 ACK, mỗi ACK sau đủ 64 phản hồi ghi C. Không giảm tải A/B/C nhờ gom lệnh. CPU không DMA và chạy đúng 3.584 Dot4. Requant + consumer còn 35.986 chu kỳ, khoảng 73,9% của D1 M16.
- Bốn lượt khớp oracle ký hiệu có dấu của A/C, Q đối chiếu C++ TFLite, thứ tự đọc Q, vùng bảo vệ và đủ 4.096 word RAM/lượt; EXIT=0, checksum `0x29873398`. Bộ kiểm và một lượt phản biện độc lập đều phát lại log; không chạy thêm mô phỏng.

M=32 chưa đo; không khẳng định M16 tối ưu hay có cùng lợi ích trên lớp khác. Đây là mô phỏng chức năng một dải của một lớp, không phải toàn ResNet8, MLPerf, đo điện năng, FPGA hay signoff 10 ns. Xem [số liệu](results.json) và [cách dựng lại](REPRODUCE.vi.md).
