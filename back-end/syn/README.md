# Tổng hợp logic

## Netlist A1-Compact ở SS

`make compact-syn RUN=build/map-01` sinh `build/map-01/compact/syn/r4_soc.v`, `mapping.ys`, `yosys.log`, `cells.json` và `summary.json`. Runner lấy filelist, tham số top và Liberty SS 1,62 V / 125 °C từ manifest. Yosys giữ interface SRAM dưới dạng black box, kiểm SCC, map DFF và logic bằng thư viện 9T, rồi đọc lại netlist đã ghi. Runner so mọi master logic với LEF và kiểm đúng một SRAM22, tám bank OpenRAM. Diện tích trong summary là tổng area Liberty của standard cell trước layout. STA nghiệm thu cần hai Liberty SRAM đúng SS, SDC sau CTS và SPEF của layout. [Runner](compact.py) · [Manifest](../macros/manifest.json) · [Bằng chứng](../../evidence/compact/README.md)

## Cấu trúc SoC trước mapping

`make syn` chạy Yosys với frontend slang cho Base, Reload, Retain, bảo toàn hierarchy và ghi RTLIL dưới dạng JSON. Script kiểm `$mem_v2` đúng kích thước, số cổng đọc/ghi và clock enable, bốn instance Dot4 và cây con SoC. Trong mỗi thư mục kết quả có `run.ys`, `yosys.log`, `structure.json` và `summary.json`. [Runner](structure.py) · [Ba báo cáo cấu trúc đã lưu](../../evidence/standalone/syn)

Runner đối chiếu tên module, tên chân, chiều và độ rộng của hai wrapper với manifest macro. Nó cũng kiểm bốn nhóm write-enable, mỗi nhóm điều khiển đúng tám bit trong word. Các ca mô phỏng mask kiểm thứ tự từng byte và kết quả đọc về. [Manifest](../macros/manifest.json) · [Log 16 byte mask](../../evidence/standalone/blocks/macro-ports/sim.log)

## Mapping block `r4_dot4` với Sky130

Từ gốc repo, chạy `make sky130-dot4`. Yosys/ABC map một `r4_dot4` tổ hợp với `sky130_tt_1.8_25_nldm.lib`, sau đó runner đối chiếu tên các loại cell với cell LEF. Icarus chạy netlist chức năng zero-delay qua `tb_macro_ports` với 260 vector Dot4 có dấu và hai wrapper RAM hành vi. [Runner](sky130_dot4.py) · [Bộ view Sky130](../tech/sky130/README.md) · [Summary của lần chạy](../../evidence/sky130-dot4/summary.json)

Trong JSON, `mapped_cells` là số instance đã map và `cell_types` đếm theo loại cell. `liberty_area_sum` cộng giá trị area từ Liberty. `testbench_marker` lưu dòng kết quả mô phỏng, `input_sha256` định danh RTL, testbench, Liberty và cell LEF đã dùng. Runner Compact ở trên cung cấp netlist logic của toàn SoC. Để chạy STA hậu route cần Liberty SS của cả hai master SRAM. [STA toàn SoC](../sta/README.md) · [Layout](../layout/README.md)
