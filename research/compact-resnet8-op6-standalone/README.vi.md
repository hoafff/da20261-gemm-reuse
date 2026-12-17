# Op6 → Op7: kiểm tra top độc lập qua cổng nạp và trả kết quả

**14/14 lượt mô phỏng đúng kỳ vọng:** 8 lượt nạp hợp lệ và chạy thành công, 4 lượt từ chối gói sai, 2 lượt phục hồi sau reset. U1 và U2 cho cùng kết quả và cùng số cạnh clock từ lúc bàn giao cho MCU đến khi kết quả xuất hiện ở cổng ngoài.

Mỗi lượt hợp lệ nạp đủ **16 KiB** qua cổng nối tiếp của mô hình, gồm firmware và dữ liệu thật của bài thử. Bộ nạp đọc lại SRAM và kiểm CRC32 trước khi cho MCU chạy. Không ghi thẳng vào RAM từ testbench. CRC32 dùng để phát hiện lỗi truyền hoặc đọc lại, **không xác thực nguồn dữ liệu**.

| Phép thử | Số lượt | Kết quả kiểm chứng |
|---|---:|---|
| Chelsea và Coffee, có bảng tra (lịch X) | 4 | Cả U1 và U2: 19.466 cạnh từ bàn giao đến bắt đầu trả kết quả |
| Chelsea và Coffee, không dùng bảng (lịch A) | 4 | Cả U1 và U2: 25.591 cạnh, cùng cách đếm |
| CRC sai hoặc kết thúc gói sai | 4 | Báo lỗi, không bàn giao cho MCU, không có kết quả |
| Reset trong lúc kiểm gói đã nạp, rồi nạp lại gói hợp lệ | 2 | Cả hai chạy lại đúng, trả kết quả Chelsea có bảng tra sau 19.466 cạnh tính từ lần bàn giao mới |

Mỗi lượt thành công trả đúng một khung kết quả, báo thoát 0 và mã kiểm tra `110a64fe` (Chelsea) hoặc `084c0178` (Coffee). So khớp cả khung trả về giữa U1 và U2; hai cấu hình chỉ khác khối lượng tử hóa có dấu. Lượt lỗi dùng cùng đầu vào Chelsea có bảng tra. Phép đối chiếu trước đó [ở cấp SoC](https://github.com/hoafff/da20261-gemm-reuse/blob/2ebfb05ee7937b87bd2bd10c818e0621d4ab5750/research/compact-resnet8-op6-u2-rtl/README.vi.md) đo giữa hai mốc trong firmware; **không so trực tiếp** với khoảng bàn giao → trả kết quả ở đây. Số cạnh trên cũng **không bao gồm** thời gian nạp hoặc đọc lại.

Phạm vi: Verilator hai trạng thái, mô hình bộ nhớ, seed 73, một hàng mỗi ảnh; kiểm chức năng ở cổng ngoài, không đo trên bo hay kiểm cả mạng. Top đã qua bước kiểm tra cấu trúc trước ánh xạ với bộ nhớ dạng hộp đen; chưa kiểm timing của top. Kết quả [10 ns trên khối lượng tử hóa đứng riêng](https://github.com/hoafff/da20261-gemm-reuse/blob/7366ca74c6c59a70677dd25e0cc1d46401da4b8a/research/compact-resnet8-op6-timing/README.vi.md) là phép đo khác, không áp sang top này. Không thay đổi RTL hay SDK mặc định.

[Bảng tổng hợp](RESULTS.tsv) · [Dấu kiểm SHA-256](RECEIPTS.tsv). Mỗi dòng trong bảng tương ứng với hai lượt (U1 và U2). Gói này không chứa dữ liệu chạy hay công cụ để tái lập mô phỏng.
