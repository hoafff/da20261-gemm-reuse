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

Nguồn [mlp.c của firmware OCR tham chiếu](ocr-baseline/mlp.c) giữ nguyên byte của bản đi kèm manifest lịch sử. Auditor so nguồn này với hash của manifest cũ. Gói build mới ghi chính sách activation, cờ compiler và hash mã nguồn đang sử dụng.

<a id="cpu-compact-v4"></a>
## CPU trong A1-Compact V4

[Khóa nguồn](../reference/mcu-patches/source-lock.json) ghi nhận MCU tại `8355b21`. Có thể dựng lại 23 tệp của MCU tích hợp bằng lệnh trên. So với [IP của Lab tại bbb4449](https://github.com/IC-Design-Lab-Hust/MCU_ICLab_HUST/tree/bbb4449f65d37df0677431b7619fd67ac6965042/riscv_core_ip/rtl), 18/23 tệp nguồn khóa giống từng byte. Phép đếm gồm 21 tệp core, APB bridge và header, tách riêng model SRAM.

- Bốn patch đã có trong [bản main trước V4](https://github.com/hoafff/da20261-gemm-reuse/tree/a655de3b3e0e4b2b8efbcf2f2ebbbf021d8fb9ce/reference/mcu-patches) thay đổi bảy tệp so với nguồn khóa. CPU dùng cổng fetch và dữ liệu bên ngoài, xử lý stall, redirect, một số lệnh nén, nhận kết quả nhân và thứ tự nhận ngắt khi ghi CSR. [Fabric](../front-end/rtl/soc/fabric/r4_fabric.sv) chia sẻ RAM 16 KiB giữa CPU và DMA.
- [Filelist V4](../front-end/rtl/compact.f) chọn [decoder riêng](../front-end/rtl/compact/instruction_decoder.v). Với CPU tích hợp còn lại giữ nguyên, [đối chứng C và D](../report/verification-plan.md#compact-mcu-evidence) chỉ thay decoder. C chặn LOAD có funct3=110 và STORE có funct3=100,101,110. Các phép kiểm này chưa xác nhận tương đương toàn CPU hay tuân thủ đầy đủ ISA.
- Khi so trực tiếp với IP Lab ở revision trên, 13/23 tệp đang dùng trong Compact giống từng byte. Hai bản còn khác ở forwarding, cách xử lý fetch và đồng bộ reset. Khác biệt giữa các revision nguồn cần được tách khỏi phần đóng góp về GEMM.
