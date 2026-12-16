# Tái lập finalization A/B

Dùng [Mini U công bố tại 60a3c19](https://github.com/hoafff/da20261-gemm-reuse/tree/60a3c194cbdfe4f537c7b1001b4be01ba9a51360/research/compact-resnet8-rawq-unit) làm `UNIT`, [ingress công bố tại 976ff57](https://github.com/hoafff/da20261-gemm-reuse/tree/976ff5763fba165752459eaddb4a980df64deb9d/research/compact-resnet8-rawq-ingress) làm `INGRESS`, và thư mục công bố này làm `CUT`. Các biến là đường dẫn tuyệt đối. `RUN_I` và `RUN_F` là hai thư mục scratch mới, ngoài các checkout; không đặt `RUN_F` trong `RUN_I`.

```sh
set -eu
(cd "$UNIT" && sha256sum -c SHA256SUMS)
(cd "$INGRESS" && sha256sum -c SHA256SUMS)
(cd "$CUT" && sha256sum -c SHA256SUMS)
python3 -B "$INGRESS/stage.py" --base "$UNIT" --out "$RUN_I"
python3 -B "$CUT/stage.py" --ingress "$RUN_I/serial-split.sv" --unit "$UNIT" --out "$RUN_F"
cd "$RUN_F"
timeout 450s bash "$CUT/verify.sh" "$VECTORS"
```

`VECTORS` là đường dẫn tuyệt đối tới `vectors.hex` đã tái lập bằng oracle và fixture pin trong [hướng dẫn Mini U](https://github.com/hoafff/da20261-gemm-reuse/blob/60a3c194cbdfe4f537c7b1001b4be01ba9a51360/research/compact-resnet8-rawq-unit/REPRODUCE.vi.md), không phải file kèm gói này. Cùng file và hash ở cả hai nhánh. Yosys 0.71+245 db1aa28dd/minisat; Icarus 14.0 devel s20260301-1560-gfee03c0c0-dirty. Recipe đòi đúng dấu hiệu SAT/test và kiểm ca đột biến bằng nội dung lỗi; không chấp nhận timeout là thành công. Gọi SAT ingress với `-seq 1` vì Yosys phải import cả top có FF; lệnh không có timestep trước đó không chạy được và không tính là proof. Không thử lại miter nguyên khối 79 bước.

Stage dùng patch chính xác và các harness từ gói gốc, dẫn xuất đúng 5 tệp có pin: candidate, induction prefix, induction order và hai mutant chỉ dùng cho chạy mô phỏng đối chứng. Order thay dây dữ liệu `q_byte` bằng byte tùy ý; không có byte nào điều khiển ready/fault/owner. Proof cho reset, kill/hold và chuyển trạng thái cục bộ, không cho mạng DMA/CSR/P0/E1. Đã kiểm byte các sản phẩm dẫn xuất và cú pháp recipe; không chạy thêm EDA từ gói này.

## Phương pháp timing, phạm vi phép đo

Dùng đúng [các bước map và ràng buộc Mini U](https://github.com/hoafff/da20261-gemm-reuse/blob/60a3c194cbdfe4f537c7b1001b4be01ba9a51360/research/compact-resnet8-rawq-unit/PHYSICAL.vi.md). Map `serial-split.sv` và `serial-finalized.sv` cùng reducer, cùng top và `SERIAL=1`, không tách nhóm clock hoặc sửa exception. Phiên bản STA 2.6.0 aa598a2f14. Clock 10 ns ideal, trans 0,1 ns, delay min/max 0/1 ns, load 0,020 pF/bit, cùng Liberty. Dùng cùng parser adapter bỏ tám chú thích `signed` ở view timing và kiểm port/cell/pin connectivity và alias công khai; không phải LEC RTL↔mapped. So output map đối chứng đúng hash ở [receipts](receipts.txt). Có thể sử dụng [extra-endpoints.tcl của ingress](https://github.com/hoafff/da20261-gemm-reuse/blob/976ff5763fba165752459eaddb4a980df64deb9d/research/compact-resnet8-rawq-ingress/extra-endpoints.tcl) trên đúng hai view để báo FULL/INPUT/REG.

Phạm vi nhóm reg→reg: xét các FF theo alias Q ở netlist của từng mẫu, và lấy chân D của đúng vai trò sau:
- **ACC**: 49 bit `acc[48:0]`.
- **PACK**: 24 bit `partial[23:0]` + 8 bit `out_data[31:24]`, là nhóm payload mới từ reducer, không phải toàn bộ mọi đường tới cổng output.

Trong OpenSTA chọn `report_checks -from $reg_q -to <pins_in_group> -path_delay max -group_count 1 -endpoint_count 1 -unique_paths_to_endpoint -sort_by_slack -digits 8 -format end -no_line_splits` để lấy đường tệ nhất **kể cả khi nhóm không có vi phạm**. Đếm endpoint âm từ truy vấn REG riêng (một đường/endpoint, ngưỡng dưới −10⁻⁶ ns, cap 1.000) theo cùng tập vai trò. Không remap giữa truy vấn nhóm và truy vấn toàn cục. Cột TNS toàn khối dùng `report_tns`; tổng slack các dòng đã chuẩn hóa có chênh làm tròn nhỏ. Không có SPEF hay timing sau layout. [Kết quả](results.json) chỉ lược tên pin tổng hợp nội bộ, giữ số đo và role RTL tương đương; không kèm log, gate, thư viện hoặc môi trường STA.
