# ResNet8 Op6 → Op7: đối chứng GEMM ghi C thô

**28.190 chu kỳ** cho một hàng đầu ra khi MCU lượng tử hóa khối thứ nhất trong lúc GEMM tính khối thứ hai. Cùng cách tính phép cộng hai nhánh ở Op7, lịch tuần tự cần **29.571** và phương án chỉ dùng CPU Dot4 cần **33.284** chu kỳ. Phần giảm riêng do đổi lịch, kể cả việc ít phải đọc trạng thái hơn, là **1.381 chu kỳ (4,67%)**. So với Dot4, mức giảm là **5.094 chu kỳ (15,30%)**.

Ở đây D1 chỉ ghi kết quả INT32 thô (C). Chính MCU tạo INT8 (Q) và thực hiện Op7. **Chưa đo phần cứng RAW+Q cho Op6.** Mục đích là đặt mốc so sánh đủ mạnh trước khi đánh giá phần cứng mới.

## Điều kiện và số đo

Từ [mô hình ResNet8 INT8](https://github.com/mlcommons/tiny/blob/4addd0fa08d216e20637637874e084895f289da4/benchmark/training/image_classification/trained_models/pretrainedResnet_quant.tflite), TensorFlow Lite 2.3.1 chạy trên máy chủ để lấy dữ liệu thật cho [Chelsea](https://github.com/scikit-image/scikit-image/blob/v0.25.2/skimage/data/chelsea.png) và [Coffee](https://github.com/scikit-image/scikit-image/blob/v0.25.2/skimage/data/coffee.png). Chỉ đo hàng y=0, x=0…15 với đủ 32 kênh ra trên mô hình SoC. Op6 là tích chập 1×1, bước nhảy 2, không áp ReLU trước khi cộng. Op7 cộng T28 (nhánh tắt qua Op6) với T27 (đầu ra nhánh Op4–Op5) rồi áp ReLU để tạo T29.

Sáu phương án chạy một lần cho mỗi ảnh, tổng cộng 12 lượt khởi động. Hai ảnh cho số chu kỳ bằng nhau nhưng kết quả số học khác nhau. Bảng dưới là số đo **mỗi ảnh**, không phải trung bình hay tổng của hai ảnh.

| Lịch | Đến khi có hai khối Q | Tổng M: hai phép nhân | Tổng T: hai bảng tra |
|---|---:|---:|---:|
| D: CPU Dot4, khối thanh ghi 4×4 | 19.996 | 39.431 | 33.284 |
| S: D1 tuần tự | 16.283 | 35.718 | 29.571 |
| O: D1 chồng lấp với MCU | 14.902 | 34.337 | **28.190** |

- Mỗi lượt gồm 314 chu kỳ gom dữ liệu theo bước nhảy 2, xử lý hai khối M=N=K=16, tạo Q, rồi thực hiện Op7 và đọc lại T29 để tính mã kiểm tra. Riêng Op7 mất 18.529 chu kỳ ở M hoặc 12.382 ở T; đọc lại mất 906. Cửa sổ kết thúc sau khi tính mã, trước hai lần ghi mã và báo thoát. Cả 12 lượt đều báo thoát thành công sau mốc cuối 5 chu kỳ.
- M và T tính cùng biểu thức số nguyên đã kiểm với [kernel cộng tham chiếu](https://github.com/tensorflow/tensorflow/blob/fcc4b966f1265f466e82617020af93670141b009/tensorflow/lite/kernels/internal/reference/integer_ops/add.h) trên cả 65.536 cặp INT8 của bộ tham số này. T thay 1.024 phép nhân bằng 1.024 lần đọc bảng, tiết kiệm 6.147 chu kỳ nhưng tốn thêm **2 KiB SRAM**. Đây là thay đổi phần mềm chung, không phải cải tiến riêng của GEMM. Không suy ra tiết kiệm năng lượng.
- Trong 16 KiB SRAM, M dùng hoặc dự phòng 9.856 byte, T dùng 11.904 byte. Cả hai tính cả 4 KiB cho firmware, hai cách bố trí trọng số, hai vùng C riêng và cả hai vùng Q. Số liệu không bao gồm thời gian tạo và nạp bảng; ảnh bộ nhớ ban đầu luôn dài 16 KiB.

## Vì sao lịch chồng lấp có lợi?

Hai lịch S và O chỉ đổi thứ tự gọi hàm khởi động khối thứ hai và lượng tử hóa khối thứ nhất. Khi khối thứ hai chạy, MCU thực sự đọc 56 từ C của khối thứ nhất, đọc 12 từ tham số và ghi 13 từ Q. Cổng SRAM dùng chung có 22 chu kỳ tranh chấp, DMA được cấp 19 lần, CPU 3 lần.

Thời gian từ lệnh khởi động đến hoàn tất khối thứ hai **tăng** từ 1.408 lên 1.411 chu kỳ. Tuy nhiên, phần chờ và kiểm tra riêng giảm từ 1.450 xuống 47 chu kỳ, số lần thăm dò trạng thái khối này giảm từ 176 xuống 1. Lượng tử hóa khối đầu tăng từ 6.427 lên 6.449 chu kỳ. Do đó tổng giảm 1.403 − 22 = 1.381 chu kỳ. Không cộng thời gian GEMM đang chạy vào thời gian CPU thêm lần nữa, cũng không quy mỗi chu kỳ tăng cho một lần tranh chấp cụ thể.

## Kiểm tra và giới hạn

- Từng lượt giữ riêng 512 kết quả C, 512 byte Q và 512 byte T29. MCU đọc thật 128 từ Q, 128 từ T27 rồi đọc lại 128 từ T29. Dấu vết truy cập, các giá trị trả về và 4.096 từ RAM cuối đã được đối chiếu. Mã kiểm tra T29 là `110a64fe` cho Chelsea, `084c0178` cho Coffee. Đây không phải chỉ số phân loại ảnh.
- Trên hai hàng này, đặt ReLU quá sớm làm sai lần lượt 98 và 87 byte T29; thay toàn bộ T27 bằng giá trị biểu diễn số 0 (zero point = 4) làm sai 430 và 404 byte. Ngược lại, hai hàng không phát hiện được một lỗi làm tròn số âm khi lượng tử hóa, nên phải giữ phép kiểm riêng trên 6.287.567 cặp kênh và giá trị tích lũy.
- Dữ liệu T25, T27, trọng số và tham số đã có trong RAM trước phép đo. Không đo toàn mạng, khởi động qua chân hay tốc độ trên bo mạch. Chu kỳ mô phỏng 12 ns chỉ quy định lịch sự kiện, không chứng minh timing 10 ns. Đây là firmware nghiên cứu, không phải thay đổi SDK mặc định.
- Muốn giảm tiếp ít nhất 10% so với O+T thì cần **không quá 25.371 chu kỳ**. Nếu giữ nguyên các phần gom dữ liệu, Op7 và đọc lại nối tiếp, còn 11.769 chu kỳ cho hai khối và toàn bộ chi phí điều khiển, gồm tạo Q. Cần chạy lại đối chứng cùng cấu hình khi đổi phần cứng.

[Số liệu và phiên bản công cụ](results.json) · [Dấu kiểm SHA-256](RECEIPTS.tsv). Chạy `python3 -B verify_results.py` để kiểm tra tính nhất quán của số liệu tổng hợp. Gói này không có RTL, firmware, dữ liệu gốc hay dấu vết chạy; không thể dùng riêng gói này để lặp lại mô phỏng hoặc xác minh độc lập dữ liệu đo.
