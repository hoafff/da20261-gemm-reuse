# ResNet8 Op6 → Op7: đo RAW+Q có dấu trên SoC mô phỏng

**28.190 → 24.750 chu kỳ (giảm 12,20%)** khi dùng bảng tra cho Op7. Không dùng bảng, kết quả là **34.337 → 30.897 (giảm 10,02%)**. Cả hai giảm 3.440 chu kỳ so với [lịch D1 đối chứng](https://github.com/hoafff/da20261-gemm-reuse/blob/a6f767789bfde984810e468305e3db39b3e3d4c3/research/compact-resnet8-op6-baseline/README.vi.md) cho phép MCU lượng tử hóa khối thứ nhất trong lúc GEMM tính khối thứ hai. **Chỉ 512 chu kỳ** trong số đó đến từ việc gộp bước nhân đầu tiên vào lúc nhận dữ liệu.

## So sánh trên cùng một hàng ảnh

Mỗi lượt xử lý hàng y=0, x=0…15, đủ 32 kênh của [ResNet8 INT8](https://github.com/mlcommons/tiny/blob/4addd0fa08d216e20637637874e084895f289da4/benchmark/training/image_classification/trained_models/pretrainedResnet_quant.tflite). Op6 là phép chiếu 1×1, bước nhảy 2. Hai lệnh GEMM (M=N=K=16) ghi riêng hai khối C thô INT32 và tạo hai khối Q tương ứng với T28 INT8. MCU đọc Q, cộng với T27 thật rồi mới áp ReLU để tạo T29, đọc lại T29 và tính mã kiểm tra. Giữ cả C và Q trong SRAM ở cả ba phương án.

| Phương án | Đến khi đủ Q, kể cả gom dữ liệu | Tổng T: bảng tra | Tổng M: hai phép nhân | Biên T / M so với ngưỡng giảm 10% |
|---|---:|---:|---:|---:|
| O: D1 ghi C, MCU lượng tử hóa chồng lấp | 14.902 | 28.190 | 34.337 | Mốc đối chứng |
| U0: phần cứng ghi C và Q, 18 bước dịch-cộng | 11.974 | 25.262 | 31.409 | +109 / −506 |
| U1: phần cứng ghi C và Q, còn 17 bước | 11.462 | 24.750 | 30.897 | +621 / **+6** |

Đơn vị: chu kỳ mỗi ảnh. Mỗi phương án chạy một lần với [Chelsea](https://github.com/scikit-image/scikit-image/blob/v0.25.2/skimage/data/chelsea.png) và một lần với [Coffee](https://github.com/scikit-image/scikit-image/blob/v0.25.2/skimage/data/coffee.png), cho cả T và M, tổng cộng 12 lượt. Hai ảnh cho cùng số chu kỳ nhưng mã kiểm tra khác nhau: `110a64fe` và `084c0178`. Đây không phải kết quả phân loại ảnh.

- T và M cùng mất 314 chu kỳ gom dữ liệu, 906 chu kỳ đọc lại và tính mã kiểm tra. Riêng phép cộng Op7 cần 12.382 chu kỳ với T hoặc 18.529 với M. Hai bảng tra giúp phần mềm giảm 6.147 chu kỳ ở cả ba phương án; không tính khoản này vào cải tiến GEMM. Tổng bộ nhớ dùng hoặc dự phòng trong SRAM 16 KiB là 11.904 byte với T và 9.856 byte với M, tính cả 4 KiB dành cho firmware và hai cách bố trí trọng số.
- Ngưỡng đặt trước bằng phần nguyên của 90% số chu kỳ đối chứng: 25.371 với T, 30.903 với M. U0 không đạt ngưỡng M. U1 đạt nhưng chỉ dư **6 chu kỳ** ở M. Nếu chi phí riêng của U1 tăng 7 chu kỳ và đối chứng giữ nguyên, mức giảm sẽ dưới 10%. Không suy rộng ra toàn mạng hay mọi đầu vào.

## Phần nào làm giảm số chu kỳ?

O dùng MCU để lượng tử hóa C thành Q. U0 và U1 dùng khối lượng tử hóa có dấu chuyên cho cấu hình Op6: không đặt ReLU trước phép cộng, điểm không của Q là −17. Khi nhận dữ liệu, U1 dùng dấu và bit thấp của tổng đã hiệu chỉnh để khởi tạo 32 bit cao của thanh ghi tích bằng 0, M hoặc 2M, với M ở đây là hệ số nhân lượng tử hóa. 17 bit thấp giữ phần còn lại của toán hạng sau khi dịch một bit; với số âm, toán hạng này là trị tuyệt đối trừ 1. Cách này thực hiện luôn bước dịch-cộng đầu tiên. Khối vẫn phân biệt trường hợp làm tròn âm đúng điểm giữa. Đây là thiết kế thử nghiệm riêng, không phải tuyên bố khối Conv0 cũ đã hỗ trợ Op6.

U0 và U1 dùng **cùng firmware** trong từng phép so sánh. Từ lệnh bắt đầu đến hoàn tất, mỗi khối giảm từ 5.603 xuống 5.347 chu kỳ: bớt một chu kỳ cho mỗi phần tử trong 256 phần tử. Hai khối tiết kiệm 512 chu kỳ. Phần chuẩn bị và kiểm tra ngoài hai khoảng này vẫn là 454 chu kỳ, gồm cả đọc thông tin thiết bị, cấu hình, xác nhận kết quả và xóa trạng thái. So sánh O với U0 hoặc U1 thay đổi cả phần cứng lẫn firmware, không tách riêng tác động từng thay đổi.

| Giao dịch trong một lượt | O | U0 | U1 |
|---|---:|---:|---:|
| CPU qua cổng SRAM P0, chế độ T / M | 2.402 / 1.378 | 1.666 / 642 | 1.666 / 642 |
| DMA qua P0 | 896 | 1.216 | 1.216 |
| APB, gồm thăm dò trạng thái | 223 | 1.469 | 1.405 |
| Số chu kỳ CPU và DMA cùng yêu cầu P0 | 22 | 0 | 0 |

U0 và U1 đọc thêm 192 từ tham số và ghi 128 từ Q bằng DMA. Khi GEMM đang giữ khóa, CPU chỉ thăm dò trạng thái, không truy cập P0. Vì vậy số chu kỳ tranh chấp về 0 nhưng số lần truy cập APB tăng mạnh. Không thể suy ra điện năng từ thời gian chạy hoặc số giao dịch riêng lẻ.

## Cách kiểm và giới hạn

- T25 và T27 do TensorFlow Lite 2.3.1 chạy mô hình trên máy chủ. Dữ liệu, trọng số và bảng tra (nếu dùng) đã có sẵn trong SRAM. Không tính khâu chuẩn bị hay nạp, không đo thời gian qua chân. Cửa sổ đo kết thúc sau khi tính mã, trước hai lần ghi mã và báo thoát; số giao dịch P0 tính cả hai lần ghi này.
- Đối chứng O chạy lại trùng dấu vết cũ, không tính dòng kết thúc của trình mô phỏng. Mỗi lượt đối chiếu luồng lệnh, địa chỉ, thứ tự và dữ liệu trả về, 512 giá trị C, 512 byte Q, 512 byte T29 và đủ 4.096 từ RAM cuối. Với cùng ảnh và cách thực hiện Op7, các phần gom dữ liệu, cộng và đọc lại có cùng chuỗi sự kiện theo thời gian tương đối. Cả 12 lượt đều báo thoát thành công.
- Kiểm riêng từng khối số học với 33.792 giá trị, gồm cả hai tensor T28 đầy đủ và các trường hợp biên. Lần thử đầu phát hiện hằng sai trên nhánh âm (−19 thay vì −17); đã sửa và kiểm lại trước phép đo SoC. Cũng đã cố định lại vị trí gọi hàm trước khi chạy để tránh thay đổi mã ngoài vùng thử nghiệm.
- Mô phỏng chức năng hai trạng thái, một seed 73. **Mốc 10 ns chưa đạt.** Chu kỳ sự kiện 12 ns chỉ phục vụ mô phỏng chức năng, không đo độ trễ vật lý và không dùng để quy đổi thành thời gian chạy ở 100 MHz. Không kết luận về diện tích, năng lượng, bo mạch, tỷ lệ bao phủ đầy đủ hoặc khả năng chế tạo. Không thay đổi RTL hay SDK mặc định.

[Số đo tổng hợp](results.json) · [Dấu kiểm SHA-256](RECEIPTS.tsv). Chạy `python3 -B verify_results.py` để kiểm tra tính nhất quán của bảng và các phép tính. Gói chỉ chứa kết quả tổng hợp, không đủ để chạy lại mô phỏng hoặc xác thực độc lập các dấu vết gốc.
