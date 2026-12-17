# ResNet8 Op6 → Op7: thay U1 bằng U2 không đổi số chu kỳ mô phỏng

**U1 và U2 cùng mất 19.455 chu kỳ khi dùng bảng tra, 25.580 chu kỳ khi không dùng bảng.** Cả 8 lượt chạy kết thúc thành công. Kết quả này xác nhận thay phần làm tròn và giới hạn giá trị trong khối lượng tử hóa không làm đổi hành vi quan sát được ở các lượt thử. U2 không tiết kiệm thêm chu kỳ so với U1.

| Cách thực hiện Op7 | D1 đối chứng trước đó | U1, biên dịch lại | U2 | Chu kỳ lệnh GEMM thứ hai U1 / U2 |
|---|---:|---:|---:|---:|
| Bảng tra, U1/U2 dùng lịch X | 28.184 | 19.455 | 19.455 | 5.361 / 5.361 |
| Hai phép nhân, U1/U2 dùng lịch A | 34.330 | 25.580 | 25.580 | 5.355 / 5.355 |

Số liệu D1 lấy từ [phép đo lịch chia đôi phép cộng](https://github.com/hoafff/da20261-gemm-reuse/blob/b1639107c37876808dc805dca7b9466be7de5b9c/research/compact-resnet8-op6-split/README.vi.md), lịch A ở cả hai hàng; không chạy lại D1. Trong phép đối chiếu U1 và U2, mỗi cặp dùng đúng cùng firmware và cùng ảnh SRAM ban đầu. Phần còn lại của SoC, cách quan sát và thiết lập biên dịch giữ nguyên. Chỉ đổi phần tổ hợp tính byte lượng tử hóa cuối; không thêm thanh ghi hay bước xử lý. Số chu kỳ đo từ trước khi gom dữ liệu đến sau khi tính mã kiểm tra; không tính hai lần ghi báo kết quả và thoát.

## Đối chiếu ở cấp SoC

- Một hàng của Chelsea và một hàng của Coffee, mỗi hàng gồm 16 vị trí × 32 kênh. Mỗi lượt thực hiện hai lệnh GEMM M=N=K=16, giữ 512 giá trị C thô INT32 và 512 byte Q INT8. MCU đọc Q và T27 thật, thực hiện phép cộng có ReLU, rồi đọc lại toàn bộ 512 byte T29.
- Dấu vết U1 mới, U2 và U1 đã đo trước đó khớp cả thứ tự, thời điểm lẫn dữ liệu trong từng cặp. Chỉ bỏ phần thống kê trình mô phỏng sau mốc kết thúc. Đã so 40.807 dòng quan sát ở mỗi cặp dùng bảng tra và 37.173 dòng ở mỗi cặp không dùng bảng, bao gồm luồng lệnh CPU, APB, các yêu cầu và phản hồi DMA, tranh chấp P0 và ảnh chụp SRAM cuối.
- Cả 4.096 từ SRAM cuối mỗi lượt khớp với bộ tham chiếu. Mã kiểm tra T29 của Chelsea là `110a64fe`, của Coffee là `084c0178`. U1 và U2 có cùng số giao dịch: 1.216 DMA, 738 APB, 1.666 hoặc 642 lượt truy cập P0 của CPU tương ứng với hai cách thực hiện Op7.

Mô phỏng chức năng Verilator hai trạng thái, seed 73, dữ liệu nạp sẵn. Chu kỳ sự kiện 12 ns không phải độ trễ vật lý. **Không phải mô phỏng netlist U2-D với SDF, không xác nhận 10 ns cho SoC hay toàn mạng, không đo điện năng.** Không đổi RTL hoặc SDK mặc định.

[Số liệu tổng hợp](results.json) · [Dấu kiểm SHA-256](RECEIPTS.tsv). Lệnh `python3 -B verify_results.py` kiểm tra bảng và các tệp trong gói; không chạy lại mô phỏng hay kiểm được dấu vết gốc.
