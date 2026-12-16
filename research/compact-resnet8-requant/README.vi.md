# Requantize cho Conv0 INT8 bằng một MULH

**Thử nghiệm firmware, không đổi RTL.** Cùng ảnh Chelsea, một tile nội vùng của ResNet8 Conv0 (16 vị trí × 16 kênh, K thật 27, lưu K=28), cùng testbench và RTL Compact D1. Hai phiên bản firmware × hai đường tính C, tổng cộng 4 boot mới, cùng seed 73. D1 là profile Compact trong [thí nghiệm Conv0 gốc](../compact-resnet8-conv0/README.vi.md), không phải phiên bản RTL mới.

Ở đây thay phép tính sau khi có C, không thay cách im2col, GEMM hoặc CPU Dot4 tạo C. Cả hai bản ghi đủ 256 byte Q và **đọc lại** Q qua load byte để tính cùng checksum theo thứ tự. Không bỏ kiểm chứng đọc bộ nhớ và không chặn một nhánh CPU bằng compile-time.

## Số đo

Cửa sổ tính từ tick P0 ghi marker 1 đến tick P0 ghi marker 4; không tính đóng gói trọng số, khởi động trước marker 1 hay phần kết thúc sau marker 4. Marker 2/3 bao quanh tính C kèm gọi/đợi/trả về.

| Phép đo (chu kỳ chức năng) | Cũ CPU Dot4 | Mới CPU Dot4 | Cũ D1 | Mới D1 |
|---|---:|---:|---:|---:|
| im2col | 4352 | 4352 | 4352 | 4352 |
| Tính C và điều khiển | 10162 | 10162 | 2319 | 2319 |
| Hậu xử lý và đọc lại | 18207 | 15648 | 18207 | 15648 |
| Tổng marker 1→4 | **32721** | **30162** | **24878** | **22319** |

Cả hai phía bớt đúng 2559 chu kỳ; D1 giảm 10,29% và CPU giảm 7,82% so với chính firmware cũ của từng phía. Chênh lệch CPU−D1 vẫn **7843 chu kỳ**, không phải một mức tăng đóng góp mới của phần cứng. Nếu so tỉ lệ với baseline CPU mới thì phải dùng cặp 30.162/22.319, không dùng 32.721/22.319 để quy hết cho GEMM.

| Hậu xử lý, chung CPU/D1 | Cũ | Mới |
|---|---:|---:|
| Setup lời gọi/vòng Q | 14 | 15 |
| Requantize, ghi Q và điều khiển vòng | 15872 | 13312 |
| Setup vòng checksum | 6 | 6 |
| Đọc Q và tính checksum | 2304 | 2304 |
| Ghi mailbox, trở về và marker 4 | 11 | 11 |

Ranh giới đếm là (mốc trước, mốc sau] theo các PC WB kết thúc pha: cũ 0x6a0, 0x70e lần cuối, 0x71a, 0x72c lần cuối; mới 0x69e, 0x6fe lần cuối, 0x70a, 0x71c lần cuối. Vòng Q có 256 lượt, 62→52 chu kỳ mỗi lượt. Dấu WB (`w_ex_mem_valid && w_hz_wb_en`) gồm cả store/branch, không chỉ ghi thanh ghi. Trong vòng Q, số WB 8704→7424 và số tick không ghi WB 7168→5888. Giải mã byte mã máy cho thấy 256 MULH và 256 MUL trước sửa, 256 MULH và 0 MUL sau sửa trong vòng Q. Không quy delta cho riêng latency MUL, vì mã vòng và vị trí lệnh cũng đổi, và không có log tách mul_busy/fetch/redirect.

## Hai lần làm tròn, không bỏ lần nào

Với mỗi kênh, `v=max(0,C+corr)`, `M` là hệ số Q31 dương, `s=−shift`. Gọi `p=v×M`. Bản cũ làm tròn `r=floor((p+2^30)/2^31)` rồi `y=floor((r+2^(s−1))/2^s)`. Đặt `t=floor(p/2^30)`, tức nửa cao signed của tích `(4v)×M`:

1. Viết `p=2^30t+u`, với `0≤u<2^30`. Khi đó `r=floor((t+1)/2)`.
2. Vì `2^(s−1)` nguyên, `floor((floor((t+1)/2)+2^(s−1))/2^s)=floor((t+1+2^s)/2^(s+1))`.
3. Giữ kẹp trên ở 255 rồi trừ 128 như baseline. Chặn ReLU và zero point đầu ra là điều kiện riêng của Conv0 này.

Từ đúng 27 trọng số signed mỗi kênh (lane 28 bằng 0), giá trị C biên là tổng các `min(−128w,127w)` hoặc `max(−128w,127w)`. Cộng corr rồi ReLU cho `0≤v≤206542` trên cả 16 kênh; `4v≤826168<2^31`. Các hệ số M nằm trong (0,2^31), s=7…11. Do đó left shift unsigned như trong patch rồi ép về signed không mất thông tin, và tổng trước right shift unsigned không tràn. Nếu đổi tham số, số bit, hệ số âm, loại activation hoặc zero point phải xét lại miền, không áp dụng mặc định.

Kiểm độc lập host: không sai trên 13.160.848 cặp kênh–giá trị trước activation trong lưới đã kiểm; oracle signed hai lần làm tròn và đầy đủ 32.768 byte tham chiếu C++ của hai ảnh. Đây không phải số vector đã chạy RTL. `rounding_witness.c` dùng đúng biểu thức ứng viên đã dựng với UBSan, ở kênh 9, v=6382, M=1464338136, s=9: đáp án signed −119, ứng viên −119, bản bỏ `+1` ra −120. Hai tile ban đầu không tự phát hiện lỗi bỏ `+1`. Chưa khẳng định đường kẹp trên đã chạy trong tile Chelsea.

## Kiểm chứng và giới hạn

- Mỗi boot có 4.096/4.096 word RAM cuối khớp tái diễn từ ảnh nạp ban đầu, ghi CPU và DMA theo mặt nạ; A 448 byte, C 256 INT32, Q 256 INT8 khớp oracle tại marker tương ứng và cuối. Q khớp lát cắt C++ TensorFlow Lite và oracle scalar signed. Cùng checksum 0x163a4a2f, EXIT=0, mỗi Q một lần ghi byte và một lệnh LBU theo địa chỉ mong đợi sau toàn bộ ghi Q. Trace P0 ghi địa chỉ căn word và không trực tiếp ghi dữ liệu phản hồi load CPU; không coi dây WD là dữ liệu đọc.
- D1 có 112 đọc A, 224 đọc B, 256 ghi C, 592 REQ/RET đúng cặp cách một tick và bốn ACK, cùng trace DMA/APB trước và sau. Phía CPU không DMA. Địa chỉ `main.desc` và BSS lùi 16 byte do linker, nên ở phần trước marker 3 phía D1 có 32/930 yêu cầu CPU P0 đổi **địa chỉ**, không đổi tick/mask/data được log hoặc loại giao dịch; phía CPU 0/2938. Không khẳng định trace P0 hai firmware giống hệt. Trong mỗi bản firmware, hậu xử lý của hai nhánh CPU/D1 trùng PC/WB và yêu cầu CPU P0 theo tick tương đối.
- Giữ thứ tự, bộ lưu Q, đọc lại và checksum. Trần stack quan sát không đổi: SP thấp nhất 0xcd0 (CPU) / 0xcc0 (D1). BSS cũ [0x75c,0x7ac), mới [0x74c,0x79c). BIN 1884→1868 byte, giảm 16 B; không phải giảm diện tích logic. Lệnh chuẩn mới không đòi ISA extension mới: lõi đã có signed MULH dùng qua .insn trong cả hai bản.
- Hai baseline mới khớp dữ liệu quan sát với bản replay clean khi bỏ footer Verilator phụ thuộc host. Phần cứng, mô hình SRAM, cấu hình testbench và executable mô phỏng không đổi. Không có số điện năng, timing 10 ns, signoff, toàn mạng, hoặc suy rộng sang ảnh/model khác. Đây là cải tiến phần mềm của hệ thống, không phải xác nhận đóng góp RTL mới hoặc tính mới học thuật.

Xem [tái lập](REPRODUCE.vi.md), [kết quả chuẩn hóa](results.json), [pin](inputs.sha256), và [thay đổi firmware dùng riêng cho thí nghiệm](requant.patch).
