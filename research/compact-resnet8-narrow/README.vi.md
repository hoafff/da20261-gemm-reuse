# Conv0 một hàng: khi nào nên giữ phép tính trên CPU?

Với M=1 và K=27, **CPU Dot4 nhanh hơn ở 4 và 8 kênh; GEMM D1 nhanh hơn ở 16 kênh** trong ba trường hợp đã đo. Nếu chỉ nhìn tín hiệu LAUNCH→DONE của IP thì sẽ bỏ qua phần lớn chi phí gọi ở hai trường hợp hẹp.

## Kết quả theo số kênh

Đơn vị: chu kỳ mô phỏng. So sánh trong từng hàng; Δ = (D1 − CPU) / CPU trên cửa sổ 1→4. Dấu dương nghĩa là D1 chậm hơn.

| N | CPU 1→4 | D1 1→4 | Δ chu kỳ | Δ | CPU 2→3 | D1 2→3: trước LAUNCH + LAUNCH→DONE + sau DONE |
|---:|---:|---:|---:|---:|---:|---:|
| 4 | 793 | 1.064 | +271 | +34,17% | 259 | 303 + 120 + 107 = 530 |
| 8 | 1.259 | 1.399 | +140 | +11,12% | 473 | 303 + 202 + 108 = 613 |
| 16 (mốc trước) | 2.236 | 2.089 | −147 | −6,57% | 929 | 303 + 372 + 107 = 782 |

- Marker 1→2: tạo một hàng im2col từ ảnh, 253 chu kỳ. Marker 2→3: CPU chạy kernel 1×2 hoặc gọi SDK GEMM ở chế độ polling. Marker 3→4: CPU đọc toàn bộ C từ SRAM, hiệu chỉnh, requant bằng MULH + MUL, ghi Q, đọc Q tính checksum và ghi kết quả. Pha cuối lần lượt 281, 533, 1.054 chu kỳ, bằng nhau giữa hai đường trong từng cặp.
- Ở N=8, so 473 với 202 sẽ thấy lợi thế biểu kiến 271 chu kỳ. Nhưng phần còn lại của pha 2→3 là 303 + 108 = 411 chu kỳ, khiến D1 chậm hơn 140 chu kỳ. Phần này bao gồm kiểm tra, thiết lập, phát hiện hoàn tất và trả về. Không coi toàn bộ 411 chu kỳ là chi phí có thể loại bỏ, cũng không cộng thêm thời gian polling diễn ra khi IP đang chạy. Giữ các phần khác bất biến thì cần bớt **ít nhất 141 chu kỳ** để thắng ở N=8, 272 ở N=4. Đây là mục tiêu kiểm thử, không phải kết quả tối ưu.
- Hai cặp N=4 và N=8 được đo mới sau khi [khóa kế hoạch](PREREG.txt). N=16 lấy từ [phép đo M=1 trước](../compact-resnet8-m1/results.json) tại [0221278](https://github.com/hoafff/da20261-gemm-reuse/blob/0221278abd4d04443f9b863aceb820cb3c8f02ab/research/compact-resnet8-m1/results.json), không chạy lại. Không suy ra ngưỡng chuyển chính xác: N=16 có hai panel thay vì một, số kênh thay đổi cả mã biên dịch lẫn tập đầu ra. Chưa đo N trung gian. Không có đối chứng D0 mới, nên không gán chênh lệch CPU–D1 cho riêng kỹ thuật overlap.

## Đối chứng và kiểm tra

Mỗi trường hợp dùng cùng điểm (x=8, y=15) trên ảnh Chelsea của phép đo Conv0. Chọn N kênh đầu, đệm đúng một số 0 sau K=27 cho cả hai đường. Dùng cùng một ELF trong mỗi cặp; ảnh SRAM 16 KiB chỉ khác byte mode tại `0xf8c`. Cả hai cùng chạy trên SoC D1 lịch sử với `SAMEGROUP_AB=1`, TK64, A_ONLY=RETAIN_A=DMA_E1=1. CPU không chạy hàng giả. Cả hai bố trí trọng số và ảnh đầu vào đã nạp sẵn; không tính chi phí nạp hay sắp xếp lại trọng số. Mỗi boot reset riêng, seed 73.

| N | CPU Dot4 | D1 đọc A / đọc B / ghi C (word) | D1 REQ/RET | ACK | Checksum cả hai |
|---:|---:|---:|---:|---:|---|
| 4 | 28 | 7 / 28 / 4 | 39 | 1 | `0x004864a5` |
| 8 | 56 | 7 / 56 / 8 | 71 | 1 | `0x01ccd5fb` |

Cả bốn lượt đều EXIT=0. Kiểm từng byte của A, từng C INT32 có dấu và Q INT8 so với phép tích vô hướng độc lập; Q còn khớp N kênh đầu của đầu ra C++ TFLite. Kiểm riêng từng lượt: tái tạo mọi ghi theo byte mask và đối chiếu đủ 4.096 word vật lý, kể cả vùng bảo vệ. Mỗi REQ DMA có RET đúng tick kế tiếp, ACK trùng phản hồi ghi C cuối. CPU không phát DMA. Với N=4 và N=8, hai pha chung 1→2 và 3→4 còn khớp chuỗi PC và yêu cầu SRAM tương đối giữa CPU/D1.

Đây là các lát cắt một vị trí của Conv0, không phải toàn lớp hay toàn mạng, không phải điểm MLPerf. Không khẳng định kernel CPU tối ưu tuyệt đối, tiết kiệm năng lượng, đạt 100 MHz hay đủ điều kiện tape-out. [Kết quả](results.json) · [Quy trình tái lập](REPRODUCE.vi.md) · [Dấu băm](receipts.txt).
