# Static timing analysis

`constraints/r4_soc.sdc` tạo clock 12 ns cho top. Để chạy STA theo corner, truyền danh sách Tcl các Liberty của cell và macro cùng corner, mapped Verilog, top và SDC đã chốt. Nếu chạy sau route thì truyền thêm SPEF tương ứng với RC corner.

```sh
LIBS="$CELL_LIB $OPERAND_LIB $SYSTEM_LIB" NETLIST="$MAPPED_V" TOP=r4_soc \
  SDC="$CORNER_SDC" SPEF="$RC_SPEF" sta -exit sta/run.tcl > sta-corner.log
```

Trước route có thể bỏ biến SPEF. SDC tích hợp cần bổ sung uncertainty, IO budgets, output load, drive, exceptions có căn cứ và kiểm tra recovery/removal cho reset. Đọc `check_setup`, các path không constraint và slack cả hai chiều. Trạng thái STA trên PDK là chờ netlist mapped và views thật. [Script STA](run.tcl) · [SDC gốc](../constraints/r4_soc.sdc)
