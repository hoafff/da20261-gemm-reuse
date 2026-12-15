# DA20261 · Đo hoạt động P0 khi bật và tắt giữ A

**Ở 7×16×73, giữ A bỏ 138 lần đọc word A, giảm 20,29% lượt P0 nhận truy cập.** Ở 7×16×74, toàn bộ trace trùng nhau ngoài dòng nhận dạng tham số. Đây là số đo hoạt động lấy mẫu tại RTL, không phải W, J hay diện tích.

## Đối chứng và dự đoán

Dùng Compact V4 tại [main1 8c96aaa][1], A_ONLY=DMA_E1=1 và hai model SRAM chức năng. Nhánh tắt chỉ thay một byte của `.RETAIN_A(1)` thành `.RETAIN_A(0)` trong wrapper tạm: bỏ tái sử dụng, nạp lại A ở panel cột sau, đặt nền đoạn K thứ hai về 0. Reader/core cùng nhận tham số. Với mỗi K, hai nhánh nhận cùng mã RV32I polling nhỏ từ [image.py][2] (không phải ELF SDK), ảnh dữ liệu, reset, seed 73 và tác vụ [nạp qua chân][3]. Bốn tiến trình Verilator hai trạng thái, một job mỗi tiến trình, không nạp SRAM trực tiếp.

Theo [SPEC §4][4], N=16 tạo hai panel cột; dải A có 511 byte ở K=73 nên vừa, có 518 byte ở K=74 thì tràn. Mỗi lượt nạp A ở K=73 cần 117+21 lần đọc word P0, không phải 128 word của SRAM toán hạng. Bộ kiểm diễn lại thứ tự byte→word với cache một word cho từng frame, kiểm từng lần đọc DMA và dữ liệu trả về, từng địa chỉ/giá trị signed của 448 lần ghi C và bốn gói 65 bit. So trong mỗi cặp, không so giữa hai K.

## Kết quả trong cửa sổ job

| K | Giữ A | Cạnh trong cửa sổ | Đọc A | Đọc B | Ghi C | P0 nhàn rỗi | VALUE (hex) |
|---:|---:|---:|---:|---:|---:|---:|---|
| 73 | 0 | 3.366 | 276 | 292 | 112 | 2.686 | 00004280 |
| 73 | 1 | 2.665 | 138 | 292 | 112 | 2.123 | 00004280 |
| 74 | 0 | 3.024 | 272 | 296 | 112 | 2.344 | FFFF66C0 |
| 74 | 1 | 3.024 | 272 | 296 | 112 | 2.344 | FFFF66C0 |

[Cửa sổ][5] lấy mẫu ngay trước cập nhật tuần tự tại cạnh lên, từ launch đến trước complete. Không tính boot, cấu hình, đọc C và truyền kết quả sau complete. CPU polling đi qua APB, không có lượt CPU được nhận trên P0 trong cả bốn cửa sổ. P1/APB và SRAM toán hạng không nằm trong số đếm.

| Tín hiệu P0, XOR hai mẫu liên tiếp | K73 tắt → bật | K74 tắt → bật |
|---|---:|---:|
| Tám bit chọn bank (đảo csb0) | 1.359 → 1.083 | 1.359 → 1.359 |
| 12 bit địa chỉ word logic | 9.157 → 7.267 | 8.761 → 8.761 |
| 32 bit bus dữ liệu đọc của adapter | 7.655 → 5.651 | 7.718 → 7.718 |
| 32 bit bus dữ liệu ghi | 3.407 → 3.407 | 3.403 → 3.403 |
| Bốn bit mặt nạ byte | 892 → 892 | 892 → 892 |
| Tín hiệu hướng ghi | 224 → 224 | 224 → 224 |

Đếm XOR giữa các cặp mẫu liên tiếp trong cửa sổ, kể cả cạnh nhàn rỗi; không tính glitch hay nhân fan-out. JSONL tách từng bit và các cặp active/idle. Ví dụ ở K73, số đổi bit địa chỉ của cặp cả hai mẫu nhàn rỗi giảm 2.781→1.993, nhưng ở cặp đều có lệnh tăng 42→49. Giảm 701 cạnh (20,83%) chỉ là kết quả của job này, không phải mức **5,02% đã công bố** trên Optdigits theo lịch rowwise [Q1][6]. Không suy W hoặc J từ số lần đổi bit. Diện tích cần so hai netlist cùng điều kiện ánh xạ; đo điện năng cần hoạt động đầy đủ, Liberty cùng corner, clock và ký sinh phù hợp. Chưa kết luận FPGA, silicon hay signoff.

## Tái lập

Cần Python ≥3.10, Verilator có `--binary --timing`, C++/make và `sha256sum`. Đặt `REPO` trỏ tới bản checkout sạch [8c96aaa][1]; model SRAM và bộ sinh ảnh có sẵn trong cây nguồn ghim này. Chạy từ thư mục phụ lục. Không cần firmware, model hay trace từ thư mục riêng.

```sh
sha256sum -c SHA256SUMS
d=$(mktemp -d)
python3 -B run.py "$REPO" "$d/out"
python3 -B verify.py "$d/out" | diff -u evidence.jsonl -
```

`run.py` kiểm 35+38 hash nguồn, hai file sinh và cách tạo đối chứng trước khi build. Đối chiếu đã ghim theo phiên bản trong `provenance.txt`. Không chứa log mẫu thô/firmware/ZIP; chạy lại để sinh các trace dùng cho `verify.py`. `evidence.jsonl` giữ số liệu dẫn xuất, mẫu gói kết quả, hash dữ liệu C và hash trace để so tái lập.

[1]: https://github.com/hoafff/da20261-gemm-reuse/commit/8c96aaa2e2e9d520c77378043f3b15181ec75bae
[2]: https://github.com/hoafff/da20261-gemm-reuse/blob/8c96aaa2e2e9d520c77378043f3b15181ec75bae/front-end/standalone/image.py
[3]: https://github.com/hoafff/da20261-gemm-reuse/blob/8c96aaa2e2e9d520c77378043f3b15181ec75bae/front-end/standalone/sim/tb_pins.sv
[4]: https://github.com/hoafff/da20261-gemm-reuse/blob/8c96aaa2e2e9d520c77378043f3b15181ec75bae/SPEC.md#compact-strip
[5]: https://github.com/hoafff/da20261-gemm-reuse/blob/8c96aaa2e2e9d520c77378043f3b15181ec75bae/SPEC.md#L185-L190
[6]: https://github.com/hoafff/da20261-gemm-reuse/blob/8c96aaa2e2e9d520c77378043f3b15181ec75bae/report/luan-diem-compact.md#4-s%E1%BB%91-%C4%91o-v%C3%A0-ph%E1%BA%A3n-v%C3%AD-d%E1%BB%A5

