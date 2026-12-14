# Chọn CPU Dot4 cho lớp FC2 ở lô một ảnh

Trên A1-Compact, FC1 của Optdigits có K=64, N=32. FC2 nhỏ hơn với K=32, N=10. Ở M=1, bảng theo lớp cho thấy accelerator thắng FC1 trong khi CPU Dot4 dùng ít chu kỳ hơn cho FC2. Đã dựng một firmware thử nghiệm dùng mode 4 để chạy FC1 bằng accelerator, rồi chọn CPU cho FC2 nếu lô thực có đúng một ảnh. Các lô nhiều ảnh vẫn có thể dùng mode 0 để gọi accelerator cho cả hai lớp. [Phép đo dẫn đến câu hỏi](../dispatch/README.md) · [Ba thay đổi trong firmware thử nghiệm](../../../research/singleton-fc2.patch)

Mỗi ô chu kỳ là tổng RTL từ marker 1 tới 6 trên cùng 1.797 ảnh và cùng một SoC. Cả ba cột chu kỳ dùng cùng binary có thêm mode 4. Từng bộ ảnh RAM có cùng hash sau khi chuẩn hóa word mode. Một lần chạy độc lập bằng binary rowwise cũ tái lập chính xác cột dùng IP ở cả ba M.

| M tối đa | IP cả hai lớp, mode 0 | Firmware xét số hàng mọi lô, mode 4 | Host nạp mode 4 riêng cho lô một ảnh | Số lô có FC2 chạy CPU ở cột cuối |
|---:|---:|---:|---:|---:|
| 1 | 8.550.071 | 8.287.709 | 8.287.709 | 1.797 |
| 2 | 5.849.785 | 5.850.537 | 5.849.639 | 1 |
| 32 | 3.896.167 | 3.896.224 | 3.896.167 | 0 |

Ở M=1, mode 4 tiết kiệm 262.362 chu kỳ (3,07%), tương ứng 146 chu kỳ mỗi ảnh. Khi đếm từ cạnh hoạt động đầu tiên sau reset tới ghi mã thoát, tổng giảm từ 8.918.456 còn 8.656.094. Ở M=2 có 898 lô hai ảnh và một lô một ảnh. Bật mode 4 cả lượt tốn thêm một chu kỳ mỗi lô hai ảnh, nên tổng chậm thêm 752. Host đã biết số ảnh trước boot và có thể điền mode trực tiếp. Cách này lấy lại 146 chu kỳ trên đúng lô đuôi. Ở M=32 lô cuối có năm ảnh. [12 phép đo và bộ đếm](result.json)

Testbench so năm tensor trong tám bank RAM, kiểm job, completion và DMA trong từng khoảng FC. Cả 12 phép đo giữ 1.733/1.797 nhãn đúng so với UCI. Mỗi phép đo có đối chứng âm ở FC1. Năm lần boot bổ sung chủ động làm sai một byte ở W2 gốc hoặc W2 chuyển vị. Lớp FC2 hỏng đúng trong hai ca đọc bản weight bị sửa. Ba ca đọc bản còn tốt qua tất cả marker. Trong cả năm ca, vùng W1 chuyển vị chứa byte 0xA5. Chính sách này cần thêm 320 B W2 chuyển vị cho lô đơn. Ma trận đo giữ cả hai bản chuyển vị trong RAM giữa các mode. Việc chuẩn bị weight, chọn mode phía host, I/O và chờ gom lô nằm ngoài đồng hồ RTL. [Log từng lần boot](boots.tar.gz)

Firmware dùng Clang/LLD 23.1.4, `-Os`, activation rowwise và dự trữ stack theo linker. Binary thử nghiệm dài 2.712 B, tăng 24 B. BSS kết thúc tại 0xAE8 với giới hạn 0xB00. Mode 4 thuộc cặp firmware nghiên cứu dựng bằng lệnh dưới. [Hash firmware, simulator và archive](build.json)

Đã dựng lại cả hai firmware từ source, chạy lại toàn bộ ma trận và năm đối chứng bằng runner bên dưới trong RUN mới trên cùng máy và executable mô phỏng. Hai tệp kết quả trùng từng byte, SHA-256 `92d407df50187fb2f72fb1c5a65c21d977ff8177e46f13d1843e7216f95da8de`.

```sh
python3 -B research/layer_dispatch.py --review evidence/compact/layer-dispatch
python3 -B research/layer_dispatch.py --build runs/fc2-fw
python3 -B front-end/dv/tests/blocks.py --compact --case compact-ocr --out runs/fc2-sim
python3 -B research/layer_dispatch.py --sim runs/fc2-sim/compact-ocr/obj/Vtb_compact_mlp --baseline runs/fc2-fw/prior/firmware.bin --candidate runs/fc2-fw/candidate/firmware.bin --out runs/fc2-repeat
```
