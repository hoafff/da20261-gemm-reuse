# Static timing analysis

**Mục tiêu IC-PHY-01 cho lượt `main1` mới là toàn `r4_soc` A1-Compact sau route tại SS 1,62 V / 125 °C, 100 MHz (10 ns).** Chưa nghiệm thu. Một lượt phân tích dùng Liberty SS của standard-cell 9T và hai Liberty đã characterize ở cùng SS cho SRAM toán hạng và master bank hệ thống. Cùng một Liberty bank áp dụng cho cả tám instance. Đối chiếu process, điện áp, nhiệt độ, tên master và SHA-256 với release dùng cho layout. [Ràng buộc hiện hành và SPEC gốc](../constraints/README.md) · [Manifest macro và mốc lịch sử](../macros/manifest.json)

Repo đã có `sky130_ss_1.62_125_nldm.lib`. Hai đầu vào còn thiếu là SS của SRAM22 128×32 và SS của bank OpenRAM 512×32. Bản SRAM22 ở SS 1,60 V / 100 °C và bản OpenRAM ở TT 1,80 V / 25 °C chỉ dùng khảo sát trong điều kiện ghi trên từng view. [Nguồn và trạng thái từng master](../macros/README.md)

Khi có đủ view, đặt đường dẫn cho hai Liberty SRAM, netlist sau route, SDC hậu CTS dùng `clk` 10 ns với clock propagated, và SPEF đã trích. SDC tích hợp trước CTS không thay cho `POST_CTS_SDC`. Từ gốc repo chạy lệnh dưới đây. `LIBS` là danh sách Tcl. Mỗi lần chạy dùng SPEF của một RC corner, lưu log riêng nếu flow có nhiều bộ ký sinh.

```sh
CELL_SS_LIB=back-end/tech/sky130/lib/sky130_ss_1.62_125_nldm.lib
CHECK_SS_VT=1 LIBS="{$CELL_SS_LIB} {${OPERAND_SS_LIB:?}} {${BANK_SS_LIB:?}}" TOP=r4_soc \
  NETLIST="${ROUTED_NETLIST:?}" SDC="${POST_CTS_SDC:?}" SPEF="${RC_SPEF:?}" \
  sta -no_init -exit back-end/sta/run.tcl > "${STA_LOG:?}" 2>&1
```

`CHECK_SS_VT=1` kiểm điện áp và nhiệt độ trong `default_operating_conditions` của từng thư viện OpenSTA đã nạp. Script dừng nếu thiếu điều kiện mặc định hoặc lệch 1,62 V / 125 °C. Xác nhận riêng process **SS** từ hồ sơ characterization của đúng release, vì cùng điện áp và nhiệt độ có thể có nhiều process corner. OpenSTA có thể trả mã 0 sau khi báo slack âm. Đọc kết quả timing trong log để kết luận.

Đối chiếu log link/annotation và constraints với netlist. Lưu đường vào SRAM toán hạng, đường phát Q của P0/P1 qua mux bank đến thanh ghi nhận, worst slack và TNS cho cả setup lẫn hold. Tiêu chí đạt là mọi đường chức năng được phân tích, ngoại lệ có căn cứ, worst slack ≥ 0 ns và TNS = 0 ns ở cả hai phép kiểm. Script cũng hỗ trợ khảo sát trước route khi bỏ `SPEF` và trỏ `SDC` vào [SDC tích hợp 100 MHz](../constraints/r4_soc_100mhz.sdc). Nếu dùng view SRAM lệch PVT, chỉ báo kết quả khảo sát, không dùng để nghiệm thu. Ghi stage, PVT thật và hash SDC cho từng lượt. [Script báo cáo](run.tcl) · [Hồ sơ sau route](../layout/signoff/README.md)
