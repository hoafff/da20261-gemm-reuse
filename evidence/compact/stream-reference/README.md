# Dựng lại đối chứng Stream-0B từ bộ thử trước của đồ án

Đợt 09/12/2026 đã checkout riêng commit `4408242`, dựng lại firmware và cả ba simulator theo bộ thử `thi-nghiem-giu-a-512b`, rồi chạy phần SoC. Lệnh đầu qua systemd dừng trước khi build do service thiếu launcher EDA trong PATH. Lượt kế dùng launcher xác định và RUN mới. Đã đối chiếu với thư mục lịch sử `runs/confirmed` có đầy đủ hash công cụ, nguồn và workload. Kho ứng dụng, mô hình và dữ liệu Optdigits khớp revision đã khóa. Các hash đầu ra, 513 dòng lô OCR, bảng pipeline và kết quả của 12 ca projection cùng 126 ca pipeline trên mỗi thiết kế trùng giữa hai lần chạy. [Kết quả](result.json) · [Số liệu lô, firmware và manifest của hai lần chạy](rebuilds.tar.gz)

| Workload, chính sách | Stream-0B | A1 chia cố định | A1 xếp liền |
|---|---:|---:|---:|
| Optdigits, 1.797 ảnh, polling | 4.134.619 | 4.000.450 | 4.000.450 |
| Optdigits, 1.797 ảnh, polling B2 | 4.094.491 | 3.960.385 | 3.960.385 |
| Optdigits, 1.797 ảnh, ping-pong và IRQ B1 | 3.092.891 | 3.091.575 | 3.091.575 |
| Projection 6×32×80 | 4.836 | 5.047 | 4.313 |
| Projection 7×24×72 | 3.857 | 4.061 | 3.543 |
| Projection 6×8×80 | 1.575 | 1.632 | 1.632 |

Mỗi ô là chu kỳ giữa hai marker firmware trong bộ thử tại revision này. Cả ba thiết kế dùng bốn Dot4, Fast-DMA E1 và bộ nhớ hệ thống của bộ thử. Mỗi firmware OCR xử lý 57 lô tối đa 32 ảnh. Cả chín cấu hình cho cùng năm tầng dữ liệu của từng lô và 1.733/1.797 nhãn đúng. Khi chuyển từ Stream-0B sang xếp liền, số word A được nhận giảm từ 143.760 còn 43.128 trong cả ba firmware. Mức giảm chu kỳ toàn ứng dụng là 134.169 ở polling và 1.316 ở B1. Ca 6×8×80 có một panel cột và cả ba cùng đọc 120 word A. Stream-0B nhanh hơn xếp liền 57 chu kỳ trong ca này. Ca 6×32×80 có bốn panel cột và xếp liền giảm từ 480 còn 120 word A. Xếp liền nhanh hơn 523 chu kỳ.

Bằng chứng này thuộc checkout tham chiếu dùng RAM hành vi. [Cấu hình hiện tại của Compact](../README.md) dùng các model SRAM khác. Có thể kiểm lại hai lần chạy đã lưu bằng [script đối chiếu](../../../research/stream-reference/review.py) từ gốc repo.

```sh
set -eu
E=evidence/compact/stream-reference
D=$(mktemp -d)
tar -xzf "$E/rebuilds.tar.gz" -C "$D"
python3 -B research/stream-reference/review.py "$D/historical" "$D/rebuild" "$D/checked"
cmp "$E/result.json" "$D/checked/result.json"
```
