# ResNet8: dữ liệu đối chiếu cho phép chiếu Op6 và cộng nhánh tắt Op7

**Câu hỏi.** Một GEMM xuất đồng thời tổng INT32 và kết quả INT8 phải trả byte nào khi lớp tích chập không có ReLU và lớp kế tiếp cộng hai tensor khác thang lượng tử? Conv0 không kiểm tra được điều đó. Ở đây nhánh chiếu dùng cả giá trị âm. Chỉ sau khi cộng với nhánh chính mới được áp dụng ReLU.

**Kết quả trên host.** Với từng ảnh Chelsea và Coffee, TensorFlow Lite cho cùng 10 byte đầu ra cuối khi giữ thêm bốn tensor trung gian. So với đường tính tham chiếu riêng, Op6 khớp **8.192/8.192** phần tử và Op7 khớp **8.192/8.192** phần tử trên mỗi ảnh. Giữ nguyên hiệu chỉnh `+1` của trường hợp không âm khi dịch tích **có dấu** sẽ làm sai 13 byte Op6 trên Chelsea và 11 trên Coffee. Công thức có hiệu chỉnh dấu dưới đây không sai byte nào trong hai phép thử.

Đây là dữ liệu tham chiếu để kiểm chứng triển khai. Chưa đo chu kỳ thực thi trên MCU, chưa chạy RTL, chưa đo năng lượng, chưa chứng minh tiết kiệm phần cứng hay tính mới khoa học. Hai ảnh không tạo thành tập đánh giá độ chính xác hoặc kết quả MLPerf.

## 1. Biên dữ liệu

Mạng INT8 có 16 toán tử. Chỉ số bắt đầu từ 0. Kích thước dưới đây dùng NHWC, bỏ chiều batch bằng 1. Mỗi giá trị thực được biểu diễn bởi `scale × (q − zero_point)`. Hệ số trong bảng được làm tròn để đọc; mã kiểm dùng đúng float32 của mô hình.

| Tensor | Kích thước | Zero point | Scale | Vai trò |
|---|---:|---:|---:|---|
| T25 | 32×32×16 | −128 | 0,050946 | Đầu ra Op3, đầu vào chung của Op4 và Op6 |
| T27 | 16×16×32 | +4 | 0,113119 | Nhánh chính qua Op4, Op5 |
| T28 | 16×16×32 | −17 | 0,044761 | Nhánh chiếu Op6, không ReLU |
| T29 | 16×16×32 | −128 | 0,053236 | Op7: ADD(T28, T27), có ReLU |

Op6 là CONV_2D 1×1, stride 2, SAME, 16 kênh vào và 32 kênh ra. Ở tọa độ `(y,x)` lấy 16 phần tử T25 tại `(2y,2x)`, không cần ô đệm ngoài ảnh. Mỗi hàng 16 vị trí cho phép đối chiếu hai phép GEMM M16×N16×K16, mỗi phép tạo 16 kênh đầu ra. **Thử nghiệm này giữ đủ mọi hàng**, không chọn hàng theo kết quả. T25 đã chiếm 16 KiB trên host; việc cấp phát hay chia ô trên MCU là bài toán riêng.

Với trọng số OHWI T13, bias T19 và kênh đầu ra j:

```text
C[j] = Σ_k T25[2y,2x,k] × W[j,k]
z[j] = C[j] + bias[j] + 128 × Σ_k W[j,k]
T28[y,x,j] = clip_int8(requant(z[j], M[j], s[j]) − 17)
```

Ở Op7 không được cộng trực tiếp hai byte lưu trữ. Phải khử hai zero point khác nhau, quy đổi tỉ lệ và làm tròn theo tham số ADD, rồi cộng, lượng tử hóa đầu ra và giới hạn theo ReLU. Phép kiểm dùng chính `Prepare` và `Eval` của ADD tham chiếu, với T27 thật và thứ tự đầu vào `(T28, T27)`.

## 2. Kiểm đầu ra không làm thay đổi mô hình

Mỗi ảnh chạy ba lần trên cùng FlatBuffer gốc, mỗi lần dựng interpreter mới, một luồng và không dùng delegate:

1. `BuiltinOpResolver` mặc định, chỉ lấy T37.
2. Cũng với resolver mặc định, gọi `SetOutputs({37,25,27,28,29})` trước cấp phát. Không sửa byte FlatBuffer. Kiểm vùng nhớ các đầu ra không chồng lên nhau và T37 giống lần 1.
3. Giữ cùng tập đầu ra; chỉ thay đăng ký CONV_2D v3 và ADD v2 bằng kernel tham chiếu của cùng phiên bản. Kiểm từng byte T25, T27, T28, T29 và T37 so với lần 2. Đây không phải chạy mọi toán tử ở chế độ tham chiếu.

Ngoài ba lần trên, dùng `ConvPerChannel` trực tiếp với T25 và dữ liệu gốc T13/T19. Dựng thêm một interpreter một nút với `Register_ADD_REF` phiên bản 2 và hai tensor thật. Hai phép đối chiếu này dùng lại số học TensorFlow Lite, không phải hai thư viện độc lập.

[Chương trình thu tensor](capture.cc) kiểm thứ tự, phiên bản, kết nối, loại tensor và hệ số. [Mã băm đầu ra](outputs.sha256) ghi T0, bốn tensor cần giữ và hai bản T37 mỗi ảnh. Không suy độ chính xác phân loại từ việc hai luồng trả cùng byte.

## 3. Đối chiếu một phép nhân lấy nửa cao có dấu

Phần này là kiểm tra bổ sung sau khi đã xác nhận tensor. Đặt M là hệ số nguyên dương Q31 do `QuantizeMultiplier` trả về, s là đối của số mũ âm. Trong Op6, s chỉ nhận 7, 8, 9. Dùng dịch phải số học, làm tròn xuống; `MULH` là nửa cao có dấu của tích 32×32 bit. Triển khai host dùng tích 64 bit để mô phỏng phép lấy nửa cao.

```text
t = MULH(4z, M)
r = (t + 2^s + (z < 0 ? −1 : +1)) >> (s+1)
```

Vì `4z` vừa INT32, `t = floor(zM/2^30)`. Lần làm tròn thứ nhất của TensorFlow Lite cho `h = floor((zM + 2^30)/2^31) = floor((t+1)/2)`, kể cả tại điểm giữa phía âm. Lần thứ hai cho `floor((h + 2^(s−1) − [h<0])/2^s)`. Khi z âm nhưng h đã về 0, dùng `[z<0]` thay `[h<0]` vẫn cho 0 vì s ≥ 1. Thế h vào thu được r. Mã kiểm giới hạn `−2^29 ≤ z < 2^29`, `1 ≤ s ≤ 29`, `0 < M ≤ 2^31−1` để không tràn các bước trung gian. Không áp dụng ngoài các điều kiện này hoặc cho chế độ làm tròn một lần.

Miền kiểm được tính riêng cho từng kênh: cộng bias với tổng `min(0,255W)` để lấy cận dưới và tổng `max(0,255W)` để lấy cận trên. Đó là miền bao, không khẳng định mọi điểm trong miền đều xuất hiện trên ảnh.

| Phép kiểm | Kết quả |
|---|---:|
| Số cặp (kênh, z) trên 32 miền, cận chung [−255.279; 184.302] | 6.287.567 |
| Trong đó z âm | 2.764.799 |
| Sai khác của phiên bản hiệu chỉnh dấu, trước clip | 0 |
| Luôn dùng +1 trên tích có dấu: sai trước / sau clip | 10.221 / 4.996 |
| Kiểm bổ sung tại điểm giữa và biên số, ngoài phép quét trên | 0 sai / 3.802.103 lượt |

Dùng trị tuyệt đối rồi trả lại dấu cũng khớp trong 32 miền này vì không gặp điểm giữa âm ở lần làm tròn thứ nhất. Phản ví dụ ngoài cấu hình: z = −127, M = 2^30, s = 7. Đầu ra sau zero point của TensorFlow Lite và công thức có dấu đều là −17, còn cách lấy trị tuyệt đối cho −18. Các lượt kiểm biên có thể trùng nhau, không cộng thành số điểm phân biệt.

[Xem mã kiểm](signed.cpp) và [kết quả chuẩn](expected.txt). Hai bản gemmlowp được so riêng với UBSan cho chương trình số học: bản TensorFlow ghim `fda83bdc` và bản Conv0 cũ `719139ce`. Chúng khác tệp fixedpoint.h nhưng trả cùng kết quả trong các phép kiểm trên.

## 4. Tái lập ngoại tuyến

Chép các tệp văn bản của thư mục này vào thư mục làm việc trống, ngoài checkout. Tạo thư mục `input/` và đặt vào đó đúng 14 tệp công khai theo cột `file` của [sources.tsv](sources.tsv); cột URL chỉ nguồn và SHA-256 dùng để kiểm nội dung. Bộ này không chứa ảnh, mô hình, thư viện bên ngoài hay tensor. Cần tự lấy theo quyền sử dụng tương ứng. Chương trình không tự tải hay cài đặt.

Cấu hình đã thử: Linux x86-64 little endian, glibc 2.41, GCC/G++ 14.2, GNU Make, zlib, UBSan, Bash, coreutils, Python 3.12.16 và Pillow 13.0.0. Chạy:

```bash
bash replay.sh
```

[prepare.py](prepare.py) kiểm SHA-256, dựng lại cây Git TensorFlow `5fe7293a2797c9cd048b81e38d54c2ddb0849dd7` và chỉ lấy phần cần biên dịch. Ảnh được cắt vuông ở tâm, chia theo biên ô `floor(i × cạnh / 32)`, lấy trung bình RGB từng ô, làm tròn nửa lên rồi trừ 128 như thí nghiệm Conv0. Đối chiếu SHA của mỗi đầu vào 3.072 byte trước khi chạy.

[replay.sh](replay.sh) dựng thư viện static bằng Makefile của TensorFlow Lite 2.3.1. Dùng `NDEBUG` theo bản release, mức tối ưu host `-O0`, không dùng fast-math, XNNPACK hoặc giả lập NEON. Trình liên kết nhận thêm bản biên dịch của chính util.cpp từ FlatBuffers 1.12.0 với `FLATBUFFERS_LOCALE_INDEPENDENT=1` để thống nhất lựa chọn locale trên glibc; không sửa kernel. Bản ghi số học so sánh bằng C++20 ở `-O2`. Kiểm 14 tệp kết quả và yêu cầu hai lần kiểm số học khớp `expected.txt`. Đã chạy lại đúng lệnh trên từ 14 tệp đầu vào trong thư mục trống khác, cùng máy và bộ công cụ: cả 14 mã băm đầu ra và hai bản ghi số học đều khớp. Chỉ kiểm tính tái lập của kết quả trên môi trường này, không yêu cầu tệp thư viện hay chương trình nhị phân trùng byte giữa hai lần dựng.

Nguồn: [TensorFlow Lite](https://github.com/tensorflow/tensorflow/tree/fcc4b966f1265f466e82617020af93670141b009/tensorflow/lite) ([Apache 2.0](https://github.com/tensorflow/tensorflow/blob/fcc4b966f1265f466e82617020af93670141b009/LICENSE)), [mô hình MLCommons Tiny](https://github.com/mlcommons/tiny/tree/4addd0fa08d216e20637637874e084895f289da4/benchmark/training/image_classification/trained_models) ([Apache 2.0](https://github.com/mlcommons/tiny/blob/4addd0fa08d216e20637637874e084895f289da4/LICENSE.md)), [ảnh Chelsea của Stefan van der Walt và Coffee của Rachel Michetti, CC0 qua scikit-image](https://github.com/scikit-image/scikit-image/blob/e8a42ba85aaf5fd9322ef9ca51bc21063b22fcae/skimage/data/_fetchers.py#L890-L929).
