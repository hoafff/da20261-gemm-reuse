# Provenance

Nguồn DA20261 được pin tại `c6c55c1142af02b6afb4fe205b6431f8723ef85d`. Trong r4.5, hai file RTL cha lưu nguyên byte vì đã tách SRAM và Dot4. Năm file r4 còn lại, FIFO và 23 file MCU tích hợp được đối chiếu ngay tại đường dẫn đang build. Hai tài liệu lịch sử giữ nguyên văn, các liên kết lịch sử bên trong dùng cây upstream tại commit này. [Nguồn tại revision](https://github.com/hoafff/DA20261/tree/c6c55c1142af02b6afb4fe205b6431f8723ef85d/system/r4) · [Khóa nguồn](../UPSTREAM.lock)

Để dựng lại MCU từ 23 blob đã đóng gói, từ gốc repo chạy trong một thư mục tạm.

```sh
t=$(mktemp -d)
python3 reference/mcu-patches/prepare.py "$t/cpu" --cache "$t/cache" --source vendor/mcu-8355 --offline
diff -r rtl/mcu "$t/cpu/rtl"
```

Mã MCU gốc giữ attribution của ngobinh1/AI_ACCELATOR. Trước khi công bố một bản phân phối mới, kiểm tra điều khoản tương ứng của RTL và PDK được dùng. Dữ liệu UCI có attribution riêng cạnh bản ZIP. [Vendor](../vendor/mcu-8355/README.md) · [Nguồn dữ liệu](../apps/optdigits_mlp/data/README.md)
