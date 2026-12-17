# ResNet8 Op6 → Op7: cộng 16 kênh đầu trong khi GEMM tính 16 kênh sau

**Giảm 5.300 chu kỳ khi dùng bảng tra, 5.322 khi không dùng bảng**, chỉ bằng cách đổi thứ tự hai lời gọi trong firmware dành cho U1. Phần cứng không đổi. Lệnh GEMM thứ hai thực ra kéo dài thêm 14 và 5 chu kỳ. Tổng thời gian tính theo chu kỳ giảm vì MCU làm được phần việc hữu ích trong lúc chờ.

Trên đối chứng D1, cùng phép đổi lịch tiết kiệm **0 chu kỳ**. MCU đã tận dụng hết khoảng chờ để lượng tử hóa khối thứ nhất. Đây là lý do cần so sánh cả phần cứng lẫn cách dùng phần cứng.

## Cùng đầu ra, năm lịch thực thi

Op6 là phép chiếu 1×1, bước nhảy 2, trên một hàng y=0, x=0…15 của ResNet8 INT8. Hai lệnh GEMM (M=N=K=16 mỗi lệnh) tạo lần lượt các kênh 0…15 và 16…31. D1 ghi C thô INT32 và để MCU lượng tử hóa thành Q (T28 INT8). U1 ghi cả C và Q bằng phần cứng. Với cả hai, MCU đọc Q, cộng với T27 thật rồi mới áp ReLU để tạo T29. Hai nửa kênh không phụ thuộc nhau ở phép cộng này.

Mỗi lịch bắt đầu bằng gom dữ liệu và chạy xong lệnh GEMM thứ nhất, kết thúc bằng cộng nửa sau, đọc lại toàn bộ T29 và tính mã kiểm tra. Bảng dưới chỉ liệt kê phần ở giữa. **G** là gửi lệnh thứ hai, **P** là chờ và kiểm tra kết quả lệnh đó, **A₀** là cộng nửa đầu. **q₀**, **q₁** là hai lời gọi lượng tử hóa trên D1; ở U1 hai hàm trả về ngay và vẫn tính chi phí gọi.

| Lịch | Thứ tự ở giữa | D1 có bảng | U1 có bảng | D1 không bảng | U1 không bảng |
|---|---|---:|---:|---:|---:|
| R | G → q₀ → P → q₁ → A₀ | 28.195 | 24.755 | 34.345 | 30.905 |
| S | q₀ → G → P → A₀ → q₁ | 29.576 | 24.756 | 35.726 | 30.906 |
| Q | G → q₀ → P → A₀ → q₁ | 28.195 | 24.755 | 34.345 | 30.905 |
| A | q₀ → G → A₀ → P → q₁ | **28.184** | 19.457 | **34.330** | **25.580** |
| X | G → q₀ → A₀ → P → q₁ | 28.195 | **19.455** | 34.345 | 25.583 |

Đơn vị: chu kỳ cho một hàng mỗi ảnh. T là cách cộng dùng hai bảng tra, M dùng hai phép nhân cho mỗi phần tử. Kể cả 4 KiB dự phòng cho firmware, tổng SRAM sử dụng hoặc dự phòng là 11.904 byte (T) hoặc 9.856 byte (M) trong 16 KiB. **Tách phép cộng không cần thêm bộ đệm** và không đổi bố trí đầu ra. Lịch R so với [phép đo trước, cộng cả hàng trong một lời gọi](https://github.com/hoafff/da20261-gemm-reuse/blob/2b86cfc33342cd161a74794ed87d150a2889703e/research/compact-resnet8-op6-rawq/README.vi.md) tốn thêm 5 chu kỳ với T hoặc 8 với M trên cả D1 và U1.

### So sánh lịch tốt nhất trong năm lịch đã chạy

- **T:** D1-A → U1-X giảm 8.729 chu kỳ (**30,97%**). Nếu cùng dùng A thì giảm 8.727 chu kỳ.
- **M:** D1-A → U1-A giảm 8.750 chu kỳ (**25,49%**). U1-X chậm hơn U1-A chỉ 3 chu kỳ.
- Ngưỡng đặt trước là phần nguyên của 90% số chu kỳ D1 thấp nhất cùng cách cộng: 25.365 (T), 30.897 (M). U1 tốt nhất thấp hơn ngưỡng 5.910 và 5.317 chu kỳ. Đây là so sánh của cả hệ thống, **không cộng thêm** phần tiết kiệm của Q → X. Chênh 2–3 chu kỳ giữa A và X chưa đủ để ưu tiên một lịch cho mọi trường hợp.

## Tách lợi ích của việc đổi lịch

Trong mỗi cặp Q → X hoặc S → A, chỉ hoán đổi hai đích gọi A₀ và P. Mã cộng không đổi. Phép đo chính là Q → X. Với U1, số lần thăm dò lệnh thứ hai giảm từ 668 còn 1. Khoảng thực thi P giảm 5.338 chu kỳ, trong khi A₀ kéo dài thêm 38 chu kỳ với T hoặc 16 với M. Hiệu số đúng bằng 5.300 hoặc 5.322 chu kỳ. Đối chứng bổ sung S → A tiết kiệm 5.299 / 5.326 trên U1 và 1.392 / 1.396 trên D1 (T / M).

| Trong lúc lệnh thứ hai chạy | D1-Q hoặc D1-X | U1-Q | U1-X (T) | U1-X (M) |
|---|---:|---:|---:|---:|
| Chu kỳ từ phát lệnh đến hoàn thành | 1.411 | 5.347 | 5.361 | 5.352 |
| Từ 32 bit MCU đọc từ Q / T27 | 0 / 0 | 0 / 0 | 55 / 55 | 37 / 37 |
| Từ 32 bit MCU ghi vào T29 | 0 | 0 | 55 | 36 |
| Số lần MCU / DMA không được cấp cổng P0 ngay | 19 / 3 | 0 / 0 | 35 / 32 | 4 / 12 |

D1-Q và D1-X cùng đọc 56 từ C, 12 từ tham số và ghi 13 từ Q trong lúc GEMM chạy. U1-X (T) còn đọc 440 từ bảng tra. Cổng P0 chỉ phục vụ một bên mỗi chu kỳ. Trong các lượt đo, bên phải chờ đều được phục vụ ở chu kỳ kế tiếp. **Số lần MCU phải chờ cổng P0 không giải thích hết phần kéo dài của A₀.** Khi chuyển từ U1-Q sang U1-X, với bảng tra A₀ dài thêm 38 chu kỳ; MCU có 35 lần phải chờ cấp cổng P0, còn dư 3 chu kỳ. Không dùng bảng, A₀ dài thêm 16 chu kỳ; MCU có 4 lần phải chờ cấp cổng, còn dư 12 chu kỳ. Ở mỗi chế độ, toàn bộ phần dư nằm trong một khoảng giữa hai lần ghi trả lệnh chứa mốc GEMM báo xong. Dấu vết chưa cho biết nguyên nhân.

Tính cả lượt, ở lịch tốt nhất của mỗi bên, số giao dịch DMA tăng từ 896 lên 1.216, APB từ 223 lên 738. Số giao dịch P0 của MCU giảm từ 2.402 xuống 1.666 với T và từ 1.378 xuống 642 với M. Không suy ra điện năng từ số chu kỳ hay số giao dịch.

## Phạm vi kiểm chứng

- 40/40 lượt mô phỏng SoC thành công: hai ảnh Chelsea và Coffee × hai thiết kế × hai cách cộng × năm lịch. Mỗi tổ hợp chạy một lần, seed 73, mô phỏng hai trạng thái. Đầu vào T25 và T27 lấy từ TensorFlow Lite 2.3.1 trên máy chủ. Tất cả dữ liệu đầu vào, trọng số và bảng tra nếu có đã nạp sẵn.
- Đo hiệu hai mốc ghi trả lệnh (WB) ngay trước khi gom dữ liệu và sau khi tính mã kiểm tra. Gồm cấu hình, chờ, đọc và xóa trạng thái, không gồm hai lần ghi mã và báo thoát. Số giao dịch P0 tính cả hai lần ghi đó. Các khoảng GEMM chạy song song **không** cộng lần nữa vào tổng.
- Mỗi lượt đối chiếu luồng lệnh, giao dịch, dữ liệu, 512 giá trị C, 512 byte Q, 512 byte T29 và 4.096 từ RAM cuối với kết quả mong đợi. Với cùng ảnh và cách cộng, thứ tự lệnh, địa chỉ và dữ liệu trong từng hàm gom, cộng và đọc lại khớp nhau; thời điểm thực hiện có thể khác. Hai ảnh cho cùng số chu kỳ nhưng mã kiểm tra khác nhau: `110a64fe` và `084c0178`.
- Lịch chồng lấp có thể ghi một phần T29 trước khi biết lệnh thứ hai thành công. Chỉ được dùng đầu ra khi cả hai lệnh đã qua kiểm tra. Chưa kiểm chứng hoàn tác khi lỗi hoặc bên khác đọc đồng thời.
- Kết quả giới hạn ở một hàng mỗi ảnh, không phải toàn mạng. Chu kỳ sự kiện 12 ns dùng cho mô phỏng chức năng, **không chứng minh đạt 10 ns**. Không kết luận về bo mạch, diện tích, chất lượng dịch vụ hay khả năng chế tạo. Không đổi RTL hoặc SDK mặc định.

[Số liệu](results.json) · [Dấu kiểm SHA-256](RECEIPTS.tsv). Mỗi dòng số liệu gộp hai lượt có cùng số đo; có dấu kiểm riêng cho từng lượt. Lệnh `python3 -B verify_results.py` kiểm tra phép tính và các tệp tổng hợp, không chạy lại mô phỏng hay xác thực độc lập dữ liệu gốc.
