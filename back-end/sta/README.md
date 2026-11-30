# Static timing analysis

Script OpenSTA đọc một corner mỗi lần. Cần có Liberty của standard cell và của cả hai macro SRAM ở cùng PVT, netlist đã map, tên top và SDC của mode đang xét. Khi đã route, thêm SPEF tương ứng với RC corner. [Script STA](run.tcl) · [Clock mục tiêu 12 ns](../constraints/r4_soc.sdc)

Từ gốc repo, sau khi gán đường dẫn đầu vào cho các biến trong lệnh, chạy một lần với top `r4_soc`. `LIBS` là danh sách đường dẫn theo cú pháp Tcl.

```sh
LIBS="$CELL_LIB $OPERAND_LIB $SYSTEM_LIB" NETLIST="$MAPPED_V" TOP=r4_soc \
  SDC="$CORNER_SDC" SPEF="$RC_SPEF" sta -exit back-end/sta/run.tcl > sta-corner.log
```

Khi chạy trước route, có thể bỏ biến `SPEF` hoặc đặt `SPEF=""`. Khi biến chứa đường dẫn, script gọi `read_spef` với đúng tệp đó. Đọc `check_setup`, các đường chưa ràng buộc và worst slack cả min/max. Bộ view Sky130 đã có trong repo. STA toàn SoC còn chờ netlist mapped và timing view của hai SRAM. [Sky130](../tech/sky130/README.md) · [Hợp đồng SRAM](../macros/README.md)
