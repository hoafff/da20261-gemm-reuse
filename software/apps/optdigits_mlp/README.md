# Benchmark Optdigits · MCU + DMA + GEMM

Đầu vào là ô chữ số nhị phân 32×32 chuẩn hóa trong tập writer-independent của UCI. Testbench nạp bitmap, trọng số, bias và firmware vào RAM trước khi nhả reset. MCU tự đếm pixel từng ô 4×4 thành 64 số trong [0,16]. Hai lớp dense có kích thước 64→32→10. MCU cộng bias, ReLU, requant có làm tròn, chọn argmax và ghi nhãn. Trong ba cấu hình IP, MCU gọi GEMM hai lần theo polling. Dataset chứa 3.823 mẫu huấn luyện và 1.797 mẫu kiểm tra. Bài báo của Alpaydin và Kaynak mô tả dữ liệu và cách chia người viết. Mạng và phép đo SoC trong repo là thực nghiệm của đồ án. [Dữ liệu trong repo](data/README.md) · [UCI, DOI 10.24432/C50P49](https://doi.org/10.24432/C50P49) · [Cascading classifiers, mục 3](https://www.kybernetika.cz/content/1998/4/369)

| Địa chỉ | Vùng sống ở lô 32 |
| --- | --- |
| `0x1000` | 2.048 B feature cho FC1, tái sử dụng cho 1.024 B activation của FC2 |
| `0x1800` | 2.048 B W1 row-major |
| `0x2000` | 4.096 B bitmap gốc. Sau tiền xử lý dùng lại cho C1 (4.096 B), tiếp đó C2 (1.280 B). |
| `0x3000` | 320 B W2. Bias 128 B tại 0x3140 và 40 B tại 0x31C0. |
| `0x3200` | 32 nhãn dạng word, tối đa 128 B |
| `0x3280, 0x3A80` | Hai bản chuyển vị W1 và W2, tổng 2.368 B cho đối chứng CPU Dot4 |

Tên mode dưới đây xuất hiện trong log và trong CSV chu kỳ.

| Mode | Điểm khác trong cửa sổ đo |
| --- | --- |
| cpu_scalar | MUL signed phần cứng của MCU, weights row-major |
| cpu_dot4 | Lệnh Dot4 của MCU, weights chuyển vị sẵn trước marker |
| cpu_dot4_pack | MCU tự chuyển vị 592 word trong cửa sổ đo rồi chạy Dot4 |
| base / reload / retain | Cùng ảnh RAM row-major và firmware, chọn bộ tham số RTL theo [SPEC](../../../SPEC.md) |

Đo từ marker trước tiền xử lý bitmap tới marker sau khi lưu nhãn. Runner kiểm 5 đầu ra cho từng ảnh, đếm lưu lượng DMA từng lớp và dùng một ca đổi một trọng số để kiểm oracle phát hiện C1 sai. Tổng theo 1.797 ảnh là tổng của các lô độc lập khởi động từ ảnh RAM. Boot, nạp từ host, truyền qua ngoại vi và in nhãn ra host nằm ngoài marker. UCI cấp sẵn từng ô chữ số đã phân đoạn.

Từ gốc repo dùng `make ocr-smoke` hoặc `make ocr-full`. Mô hình đã lưu dùng Python chuẩn để replay. Để huấn luyện lại dùng NumPy và `python3 software/apps/optdigits_mlp/train.py software/apps/optdigits_mlp/data/uci.zip "$(mktemp -d)/model.json"`. Điều kiện cố định gồm seed 20261, 100 epoch và chiều mạng. Phiên bản NumPy nằm trong `model.json`. [Firmware](mlp.c) · [Mô hình](model.json) · [Scoreboard](../../../front-end/dv/env/scoreboard.py) · [24 cấu hình đo](../../../evidence/standalone/ocr/cycles.csv)

`job-identified.c` là driver cho phép ABI TK64/E1 khi định nghĩa MLP_RESEARCH_ABI. Driver SDK base có guard gốc. Thay đổi guard được đối chiếu lại trong kiểm tra nguồn.

## Độ chính xác FP32 và INT8

Trên cùng 1.797 ảnh kiểm tra, mạng FP32 trên host nhận đúng **1.734 ảnh**, còn mô hình INT8 triển khai trên SoC nhận đúng **1.733 ảnh**. Chỉ ba ảnh đổi nhãn khi lượng tử hóa. INT8 sửa được một dự đoán sai của FP32 và làm sai hai ảnh FP32 đã nhận đúng. Ở M=32, nhãn từ RAM của sáu đường thực thi khớp từng ảnh với mô hình INT8 trên host. [Ba ảnh đổi nhãn và lệnh tái lập](accuracy.md) · [Script đánh giá](evaluate.py) · [TSV các ảnh sai](accuracy-errors.tsv)

## Duyệt activation theo hàng

Trên firmware đang nghiên cứu, `OCR_ACTIVATION=rowwise` duyệt score và bias bằng con trỏ theo từng hàng 32 channel, giữ phép lượng tử hóa và store byte. `OCR_ACTIVATION=reference` là lựa chọn mặc định để tái lập các số liệu đã công bố. Ví dụ chạy sáu mode và kiểm chức năng toàn bộ 1.797 ảnh bằng `make ocr-full OCR_ACTIVATION=rowwise BATCHES=32 RUN=runs/ocr-rowwise`. Hồ sơ phép so riêng trên A1-Compact dùng chính hai ELF, model và dataset được ghi bên dưới. [Kết quả Compact theo cỡ lô](../../../evidence/compact/activation/README.md)
