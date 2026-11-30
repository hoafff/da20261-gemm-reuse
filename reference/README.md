# Provenance

Nguồn DA20261 được khóa tại `c6c55c1142af02b6afb4fe205b6431f8723ef85d`. Trong bản công khai, hai file RTL cha được lưu nguyên byte để đối chiếu việc tách SRAM và Dot4. Năm file r4 còn lại, FIFO và 23 file MCU tích hợp được đối chiếu tại đường dẫn đang build. Hội đồng có thể đọc tài liệu lịch sử và kiểm mã nguồn ngay tại đây. [SPEC r4.5](r4.5/SPEC.md) · [vPlan r4.5](r4.5/verification-plan.md) · [RTL tham chiếu](r4.5/rtl) · [Khóa nguồn](../UPSTREAM.lock)

16 hình PNG của SPEC gốc được lấy nguyên byte từ cùng commit. Hình 10 và 14 mang nhãn r4.3. Khi nối P1 của RAM r4.5, áp dụng handshake và retry trong [RTL fabric đang build](../front-end/rtl/soc/fabric/r4_fabric.sv) và [hợp đồng macro](../back-end/macros/README.md). Có thể kiểm lại các hình bằng danh sách [SHA-256](r4.5/spec/figures/SHA256SUMS).

`hoafff/DA20261` và `hoafff/MCU-Ngo-Binh-16KiB` là hai kho riêng tư. Những liên kết lịch sử trong hai tài liệu đóng băng dùng cây thư mục của kho nguồn, bao gồm một số bản Draw.io/SVG, firmware và log cũ. Để đối chiếu thêm, liên hệ hoaf và nêu tệp hoặc commit cần xem. Bộ RTL, bốn patch MCU, dữ liệu và lệnh kiểm chứng cho bản bàn giao nằm trong repo công khai. [Bằng chứng bàn giao](../evidence/README.md) · [23 blob MCU](../vendor/mcu-8355/README.md) · [Liên hệ về lịch sử riêng](https://github.com/hoafff/da20261-gemm-reuse/issues)

Từ gốc repo, dựng MCU đã áp bốn patch vào thư mục tạm rồi so với bản tích hợp. Khi hai cây khớp byte, `diff` trả mã 0.

```sh
t=$(mktemp -d)
python3 reference/mcu-patches/prepare.py "$t/cpu" --cache "$t/cache" --source vendor/mcu-8355 --offline
diff -r front-end/rtl/mcu "$t/cpu/rtl"
```

Các ghi chú theo thành phần nêu nguồn, người xác nhận, ngày và phạm vi đưa MCU, bảy view Sky130 và dữ liệu UCI vào bản bàn giao. [Nguồn MCU](../vendor/mcu-8355/README.md) · [View Sky130](../back-end/tech/sky130/README.md) · [Nguồn dữ liệu](../software/apps/optdigits_mlp/data/README.md) · [Quyền đối với phần của hoaf](../LICENSE)
