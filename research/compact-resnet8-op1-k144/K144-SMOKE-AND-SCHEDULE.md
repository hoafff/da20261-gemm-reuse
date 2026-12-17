# Conv 3×3 K=144: đối chứng chức năng và sàng lọc lịch trên Compact

**Phạm vi.** Dữ liệu cố định của Op1 MLCommons Tiny ResNet8 INT8: Chelsea, hàng y=15, bắt đầu x=8, N=16. Compact nhận K≤128 và không cộng C qua lệnh. Hai lệnh xuất hai ma trận INT32; MCU ghép hai ma trận C, cộng một lần số hiệu chỉnh gồm bias và bù zero-point, rồi lượng tử hóa. Dùng mô hình D1 history-overlap đã có, chế độ RAW+Q thử nghiệm tắt, SRAM hành vi, clock mô phỏng 12 ns. Không phải phân tích timing 10 ns, chạy SDK hay đo silicon/FPGA.

## 1. Một lượt kiểm tra chức năng, M16 và K128+16

Khớp 512 phần tử C trung gian, 256 phần tử C sau ghép, toàn bộ 256 byte T23 tham chiếu TensorFlow Lite 2.3.1 và 4.096 từ RAM. CPU thực hiện 64 lần đọc Q có thứ tự, checksum `ee694999`; DMA đọc A/B và ghi C lần lượt 1.088/1.152/512 từ, 8 panel ACK. EXIT=0 được nhận (không lấy mẫu phản hồi cuối). Firmware thử nghiệm 1.840 B, không truy cập stack. Cửa sổ trước gom đến sau ghi checksum: **20.000 chu kỳ** (2.395 gom + 7.324 và 1.562 cho hai lệnh gồm điều khiển + 8.257 ghép/lượng tử hóa + 462 tiêu thụ Q).

## 2. Sàng lọc một binary cố định, M7/M8/M16 × hai lịch

Cùng vị trí đầu ảnh, cùng đoạn halo, cùng binary 1.844 B và chương trình gom tổng quát; chỉ bảng cấu hình theo M/K thay đổi. M7 là tiền tố của M8/M16 trong cùng Op1. Mỗi cặp chạy ở seed 73, 17, 20261; 18/18 lượt đối chiếu khớp C, Q, RAM và các giao dịch. Mỗi seed cho cùng kết quả, không phải ba quan sát dữ liệu độc lập. Monitor P1 kiểm tra giữ nguyên trace và kết quả của lượt cũ trước khi dùng. Đo cùng cửa sổ trước gom đến sau checksum.

| M | Chu kỳ 64+80 | Chu kỳ 72+72 | Δ chu kỳ 72+72 − 64+80 | DMA đọc A (từ 32 bit; 64+80 → 72+72) | CPU P0 mỗi lượt, không tính EXIT |
|---:|---:|---:|---:|---:|---:|
| 7 | 11.215 | 10.943 | −272 | 392 → 252 | 970 |
| 8 | 12.372 | 12.644 | +272 | 448 → 576 | 1.098 |
| 16 | 23.993 | 24.538 | +545 | 896 → 1.152 | 2.122 |

Ở M7, 72+72 nhanh hơn trong **hai lịch đã thử**; thứ tự đảo khi thêm hàng thứ tám. Các pha gom, ghép, sử dụng Q và số truy cập CPU P0 bằng nhau trong từng cặp. Số chunk K64 cũng khác nhau (3 so với 4 trên mỗi panel), nên không quy toàn bộ chênh lệch cho ngưỡng giữ A 512 B. **Không tuyên bố tăng tốc so với K128+16:** hai lịch mới tại M16 dùng vòng gom tổng quát mất 6.706 chu kỳ, so với 2.395 ở lượt chức năng có vòng gom unroll. Tổng số của hai lượt đo không phải đối chứng ngang bằng.

## 3. Bước bác bỏ tiếp theo

Dùng cùng cách gom đã tối ưu giữa các lịch và đo cả 128+16, Dot4 trực tiếp không bị ép đóng gói A và phương án lai CPU xử lý tap giữa. Đếm mọi chi phí điều khiển, đọc/ghi C, lượng tử hóa và tiêu thụ; không suy luận từ số DMA đơn lẻ. Op2 Coffee chưa được chạy trong sàng lọc và giữ riêng để đánh giá hiệu năng sau khi chọn lịch. Split-K và hiệu chỉnh zero-point đều là kỹ thuật đã có; điều đang kiểm tra là ích lợi của chính sách chọn lịch trên SRAM nhỏ, chưa phải chứng minh tính mới, hiệu năng toàn mạng, năng lượng hay 100 MHz.

Mã băm SHA-256 của biên nhận kiểm chứng:
- Lượt chức năng: `00f22bc47cd2efc0ea1aefb16b3bdb62d42e1d12cc496fdfeca98a328ca94c88`
- Đối chiếu monitor: `74dd3e12afe6477cfb6968bce688eb21372cefe65f0ba8b7fa355f75c83f6b85`
- Bộ điều kiện trước 18 lượt: `02e8c05a7bb9fd8c7e66b1fd57b9ea327fe2121ccc431174fa494d9bb303905c`
- Kết quả 18 lượt: `a86d470e238279762b1d9b42b679f2a50e23bd4edbe7f5edf483f689853a1424`

