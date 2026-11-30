# FP32 và INT8 trên UCI Optdigits

| Phép đo trên 1797 ảnh của `optdigits.tes` | Đúng | Sai | Top-1 |
| --- | ---: | ---: | ---: |
| FP32 trên host, trọng số sau huấn luyện | 1734 | 63 | 96,4942% |
| INT8 trên host, dùng `model.json` | 1733 | 64 | 96,4385% |
| INT8 trên RTL, từng mode ở lô tối đa 32 | 1733 | 64 | 96,4385% |

Cả hai mô hình cùng đúng ở 1732 ảnh và cùng đoán một nhãn sai ở 62 ảnh. Ba ảnh dưới đây đổi nhãn. INT8 mất hai dự đoán đúng và sửa được một dự đoán sai của FP32. Chênh lệch top-1 INT8 − FP32 là −0,05565 điểm phần trăm.

| Chỉ số từ 0 | Dòng `optdigits.tes` từ 1 | Nhãn UCI | FP32 | INT8 |
| ---: | ---: | ---: | ---: | ---: |
| 1264 | 1265 | 1 | 1 | 8 |
| 1423 | 1424 | 8 | 9 | 8 |
| 1573 | 1574 | 0 | 0 | 8 |

Khóa tra mỗi ảnh là tên thành viên `optdigits.tes` và số dòng trong file. Bitmap trong `optdigits-orig.windep.Z` có cùng thứ tự. Bảng TSV ghi nhãn thật và cả hai dự đoán cho đủ 65 ảnh sai ở ít nhất một mô hình. [Danh sách ảnh sai](accuracy-errors.tsv)

## Huấn luyện và đối chiếu trên host

Mạng 64→32→10 dùng cả 3823 dòng `optdigits.tra` của 30 người viết để huấn luyện và xác định shift. Tập test cố định gồm 1797 dòng của 13 người viết khác. `default_rng(20261)` sinh trọng số ban đầu và thứ tự mẫu mỗi epoch. `standard_normal` sinh số float64, sau đó trọng số khởi tạo được ép sang FP32 trước bước Adam đầu tiên. Adam chạy 100 epoch, batch 64, learning rate 0,002. Hai tiến trình độc lập trên Linux x86-64, CPython 3.12.16, NumPy 1.26.4, OpenBLAS 0.3.23.dev (SkylakeX, một luồng) cho cùng SHA FP32 và tái tạo đúng từng byte của `model.json`, gồm `w1`, `b1`, `w2`, `b2`, đỉnh activation tập train 7131 và `shift=6`. [Mã huấn luyện](train.py) · [Archive UCI có mô tả tập chia trong optdigits.names](data/uci.zip)

Script đếm pixel theo ô 4×4 từ từng bitmap 32×32 rồi đối chiếu đủ 64 đặc trưng với dòng test UCI. Đường FP32 lấy trọng số trước lượng tử hóa, dùng đầu vào `features / 16` và kiểm dtype của trọng số, đầu vào, activation và logits. Đường INT8 dùng đặc trưng nguyên, trọng số có dấu và tích lũy INT32. Sau lớp đầu, activation là `min(127, (max(0, C1 + b1) + 32) >> 6)`. Lớp cuối lấy argmax của `C2 + b2`, ưu tiên lớp có chỉ số nhỏ nhất khi bằng điểm. Từng nhãn INT8 tính bằng NumPy khớp scoreboard số nguyên Python. [Script đánh giá](evaluate.py) · [Scoreboard](../../../front-end/dv/env/scoreboard.py)

## Đối chiếu RTL INT8

Lần chạy lại dùng Verilator 5.055 (`v5.054-129-g14bd81f66`), Clang/LLD 23.1.4 và SoC ở commit `15d0e4a80e4fd725ac5f122393f51cac96629df7`. Firmware boot từ RAM cho từng lô. Mỗi mode `base`, `reload`, `retain`, `cpu_scalar`, `cpu_dot4` và `cpu_dot4_pack` chạy 56 lô 32 ảnh và một lô 5 ảnh. Runner đối chiếu từng byte của features, C1, activation, C2 và nhãn với scoreboard. Ca đối chứng đổi một trọng số FC1 đã tạo sai khác ở C1. Nhãn đọc từ RAM của cả sáu mode khớp INT8 host ở từng ảnh. Tổng đúng chỉ tính các lô của tập test. [Firmware](mlp.c) · [Runner RTL](../../../front-end/dv/tests/ocr.py) · [Kết quả từng lô M=32](../../../evidence/standalone/ocr/m32/runs.jsonl.gz)

## SHA-256

Trọng số FP32 được nối theo thứ tự W1, b1, W2, b2, mỗi mảng theo thứ tự C, little-endian float32. Chuỗi nhãn dùng một byte cho mỗi dự đoán theo thứ tự dòng test.

| Dữ liệu | SHA-256 |
| --- | --- |
| `data/uci.zip` | `0d7b054fea010270e9b3f06411c654c5e59547732ad626381980baffe0a23fb0` |
| `optdigits.tra` | `e1b683cc211604fe8fd8c4417e6a69f31380e0c61d4af22e93cc21e9257ffedd` |
| `optdigits.tes` | `6ebb3d2fee246a4e99363262ddf8a00a3c41bee6014c373ed9d9216ba7f651b8` |
| `optdigits-orig.windep.Z` | `2f247a4358d6af91988699a23cd452c8d688d94e6cd0b9d993eb34bba898a8ed` |
| Trọng số và bias FP32 | `efd1ea4af201d3446c8eef52239d23c14ecfddcd5068f0c0fe4329260b70c09d` |
| `model.json` INT8 | `9d7e0d98d7c0b78966ed1d29ba308fc9202bee2c62115b917b451a87248ca474` |
| Nhãn dự đoán FP32 | `c43be17ee91bdc0ff0357a7beb9f7c7bcb8310017363ee67c349b0ee8599a175` |
| Nhãn dự đoán INT8 | `65fd89de486a2b9ff2457a5071f2ad550637dc3c4f1d10762ab9ef934494727d` |
| `firmware.elf` trên RTL | `a899dbce9bc17247747ac50266a95dfb714dd8758f84de8766e578fc55e8efd7` |

## Tái lập

Chạy từ gốc repo với Python 3.12, `numpy==1.26.4` và `gzip` trên PATH. Hai lượt chạy in cả SHA trọng số FP32 để đối chiếu khi thay CPU hoặc thư viện BLAS.

```sh
set -eu
app=software/apps/optdigits_mlp
run=$(mktemp -d "${TMPDIR:-/var/tmp}/optdigits.XXXXXXXX")
export TMPDIR="$run" OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
for n in 1 2; do
    python -B "$app/evaluate.py" --archive "$app/data/uci.zip" --errors "$run/errors-$n.tsv" > "$run/host-$n.txt"
done
cat "$run/host-1.txt"
cmp "$run/host-1.txt" "$run/host-2.txt"
cmp "$run/errors-1.tsv" "$run/errors-2.tsv"
cmp "$run/errors-1.tsv" "$app/accuracy-errors.tsv"
python -B "$app/train.py" "$app/data/uci.zip" "$run/model.json"
cmp "$run/model.json" "$app/model.json"
```

Để tái lập sáu mode RTL trên toàn bộ tập test với cùng cỡ lô, chạy tiếp trong cùng shell.

```sh
make ocr-full BATCHES=32 JOBS=2 WORKERS=3 RUN="$run/rtl"
```
