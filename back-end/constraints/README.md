# Clock của toàn SoC

**Quyết định trên `main1`: mục tiêu hiện hành là 100 MHz (10,000 ns) cho các lượt triển khai vật lý mới của toàn `r4_soc` A1-Compact.** Dùng netlist đã elaboration với `A_ONLY=1`, `RETAIN_A=1`, `DMA_E1=1`, không dùng tham số mặc định của RTL top. MCU, accelerator và hai RAM dùng chung cổng `clk`; reset được đồng bộ ở cạnh nhả qua hai flop. Chọn chu kỳ không bật các phương án D hoặc R23 và không thay RTL. Quyết định này không áp cho top standalone, FPGA/KIWI, riêng lõi GEMM hay các lần tái lập lịch sử.

Với **IC-PHY-01**, chu kỳ 10 ns thay **chỉ** chu kỳ 12 ns trong [SPEC gốc](../../SPEC.md#nghiệm-thu-vật-lý-toàn-soc) khi áp dụng cho lượt mới trên `main1`. Giữ nguyên các điều kiện còn lại: toàn SoC sau CTS/route, standard-cell Sky130 9T **và hai master SRAM** cùng SS 1,62 V / 125 °C, ký sinh hậu route, setup và hold đều worst slack ≥ 0 ns và TNS = 0 ns. Chưa có kết quả xác nhận đạt 100 MHz; IC-PHY-01 vẫn hoãn. [View macro còn thiếu](../macros/README.md) · [Phiếu bàn giao](../layout/signoff/README.md)

## Chọn SDC cho lượt mới

Từ gốc repo, đặt `TOP=r4_soc SDC=back-end/constraints/r4_soc_100mhz.sdc` **rõ ràng** trước khi chạy script nhập floorplan hoặc STA trước CTS. Không tự chọn SDC theo tên top. Ví dụ chạy STA khảo sát trước CTS với netlist và danh sách Tcl chứa Liberty đúng cho cấu hình khảo sát:

```sh
TOP=r4_soc SDC=back-end/constraints/r4_soc_100mhz.sdc \
  LIBS="${LIBS:?set Tcl list of Liberty paths}" NETLIST="${NETLIST:?set mapped r4_soc netlist}" \
  SPEF= sta -no_init -exit back-end/sta/run.tcl
```

[SDC tích hợp 100 MHz](r4_soc_100mhz.sdc) chỉ tạo clock lý tưởng ở `clk`. Khi đo hậu CTS, dùng SDC chế độ chức năng với `clk` 10 ns và clock propagated, ràng buộc uncertainty, input/output delays, drive/load và reset theo biên tích hợp. Không nạp đồng thời hai tệp SDC tích hợp; không cắt đường reset bất đồng bộ hoặc che đường nửa chu kỳ qua bank SRAM. Xác nhận đơn vị thời gian ns và chu kỳ thực 10 ns của `clk` trong báo cáo clock; kiểm riêng launch cạnh xuống của bank hệ thống tới logic nhận cạnh lên, lưu SDC và SHA-256 cùng commit, profile, view và stage. [Nhập floorplan](../layout/floorplan/read_design.tcl) · [STA sau route](../sta/README.md)

## Tái lập lịch sử

[SDC 12 ns tại đường dẫn cũ](r4_soc.sdc), [manifest macro tại mốc 12 ns](../macros/manifest.json), SPEC/vPlan và các script/báo cáo nghiên cứu được giữ nguyên để đối chiếu hash. Dùng đúng chu kỳ, cấu hình và SDC mà mỗi thí nghiệm đã ghim. Không suy kết quả 10 ns hoặc Fmax bằng cách đổi nhãn hay lấy slack lịch sử trừ 2 ns.
