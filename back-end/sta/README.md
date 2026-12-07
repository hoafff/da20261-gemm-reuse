# Static timing analysis

**IC-PHY-01 nghiệm thu toàn `r4_soc` A1-Compact sau route tại SS 1,62 V / 125 °C, chu kỳ 12 ns.** Một lượt phân tích dùng Liberty SS của standard-cell 9T và hai Liberty đã characterize ở cùng SS cho SRAM toán hạng và master bank hệ thống. Cùng một Liberty bank áp dụng cho cả tám instance. Đối chiếu process, điện áp, nhiệt độ, tên master và SHA-256 với release dùng cho layout. [SPEC](../../SPEC.md#nghiệm-thu-vật-lý-toàn-soc) · [Manifest](../macros/manifest.json)

Repo đã có `sky130_ss_1.62_125_nldm.lib`. Hai đầu vào còn thiếu là SS của SRAM22 128×32 và SS của bank OpenRAM 512×32. Bản SRAM22 ở SS 1,60 V / 100 °C và bản OpenRAM ở TT 1,80 V / 25 °C chỉ dùng khảo sát trong điều kiện ghi trên từng view. [Nguồn và trạng thái từng master](../macros/README.md)

Khi có đủ view, đặt đường dẫn cho hai Liberty SRAM, netlist sau route, SDC có clock propagated và SPEF đã trích. Từ gốc repo chạy lệnh dưới đây. `LIBS` là danh sách Tcl. Mỗi lần chạy dùng SPEF của một RC corner, lưu log riêng nếu flow có nhiều bộ ký sinh.

```sh
CELL_SS_LIB=back-end/tech/sky130/lib/sky130_ss_1.62_125_nldm.lib
CHECK_SS_VT=1 LIBS="{$CELL_SS_LIB} {${OPERAND_SS_LIB:?}} {${BANK_SS_LIB:?}}" TOP=r4_soc \
  NETLIST="${ROUTED_NETLIST:?}" SDC="${POST_CTS_SDC:?}" SPEF="${RC_SPEF:?}" \
  sta -no_init -exit back-end/sta/run.tcl > "${STA_LOG:?}" 2>&1
```

`CHECK_SS_VT=1` kiểm điện áp và nhiệt độ trong `default_operating_conditions` của từng thư viện OpenSTA đã nạp. Với top `r4_soc`, script trả mã 2 khi thiếu một trong hai master SRAM. Sự hiện diện của tên master chỉ là bước kiểm đầu vào. Script dừng nếu thiếu điều kiện mặc định hoặc lệch 1,62 V / 125 °C. Xác nhận riêng process **SS** từ hồ sơ characterization của đúng release, vì cùng điện áp và nhiệt độ có thể có nhiều process corner. OpenSTA có thể trả mã 0 sau khi báo slack âm. Đọc kết quả timing trong log để kết luận.

Đối chiếu log link/annotation và constraints với netlist. Lưu đường vào SRAM toán hạng, đường phát Q của P0/P1 qua mux bank đến thanh ghi nhận, worst slack và TNS cho cả setup lẫn hold. Tiêu chí đạt là mọi đường chức năng được phân tích, ngoại lệ có căn cứ, worst slack ≥ 0 ns và TNS = 0 ns ở cả hai phép kiểm. Script cũng hỗ trợ khảo sát trước route khi bỏ `SPEF`. Ghi stage và PVT thật cho từng kết quả. [Script báo cáo](run.tcl) · [SDC tích hợp](../constraints/r4_soc.sdc) · [Hồ sơ sau route](../layout/signoff/README.md)

Sau bước PVT, OpenSTA kiểm từng bit dữ liệu và địa chỉ trên các master đã nạp. SRAM22 cần setup/hold từ cạnh lên cho 46 bit đầu vào và clock-to-Q cạnh lên cho 32 bit đầu ra. Bank OpenRAM cần setup/hold cạnh lên cho 47 bit của P0 và 10 bit của P1. Cả hai bus đọc 32 bit của bank phát Q từ cạnh xuống. Checker xét hai chiều chuyển mức của từng bit. Hai view tham chiếu hiện có qua được phép kiểm cấu trúc này ở PVT ghi trên file. Khi cấp cho STA nghiệm thu, chúng bị chặn ở bước PVT. Kiểm cấu trúc vẫn cần đi cùng hồ sơ characterization, miền slew/load và coverage timing của netlist sau route. [Checker arc](sram_arcs.tcl) · [Kết quả thử bỏ setup một bit và đổi cạnh P1](../../evidence/compact/layout/pin-access/sram-arc-validation.json)

Khi link netlist Compact ở chế độ kiểm SS, OpenSTA yêu cầu mọi instance có định nghĩa và đếm đủ một SRAM22 cùng tám bank OpenRAM. Với bộ LEF/Liberty 9T hiện tại, TIEHI chỉ có abstract vật lý. Flow nạp định nghĩa logic Y = 1 cho TIEHI khi thiếu master này trong Liberty. Netlist đã đặt dùng hai instance, trong đó một instance giữ rstb của SRAM22 ở mức 1. Phép kiểm strict link trên netlist sau CTS với các Liberty SRAM tham chiếu đã bắt được trường hợp bỏ một bank và trường hợp cell chưa có định nghĩa. [Model logic TIEHI](tiehi.v) · [Kết quả kiểm link](../../evidence/compact/layout/pin-access/strict-link.json)

Lệnh `sta` ở trên dùng OpenSTA độc lập. Đã chạy lại chính entry point từ thư mục khác với các fixture link, kiểm đủ 1 + 8 instance và thử bỏ bank, thiếu arc, thiếu master, sai PVT. Một fixture dừng ngay sau link. Một lượt kiểm riêng đi qua toàn bộ lệnh báo cáo và bỏ các số timing của fixture. Với hai DFF 9T và SDC tạo vi phạm có chủ ý, cả TNS setup lẫn hold đều âm. Khi cấp SPEF, script liệt kê các nguồn lái thiếu ký sinh để đối chiếu độ bao phủ. [Kết quả kiểm entry point](../../evidence/compact/layout/route-trial/sta-entry.json)
