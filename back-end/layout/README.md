# Physical implementation và layout

Layout nghiệm thu bao phủ toàn `r4_soc` A1-Compact với một SRAM toán hạng 512 B và tám bank hệ thống 2 KiB. Sau CTS và route, chạy STA trên netlist của layout tại **SS 1,62 V / 125 °C, 12 ns**. Dùng netlist từ `make compact-syn` và các LEF cùng release của hai master để bắt đầu floorplan. Lưu ánh xạ chân nguồn, đất và vị trí của từng bank. [Bộ view Sky130](../tech/sky130/README.md) · [Hợp đồng macro](../macros/README.md) · [Manifest giao diện và đích vật lý](../macros/manifest.json)

| Bước | Đầu vào | Bàn giao cho bước sau |
| --- | --- | --- |
| Chọn SRAM và adapter | Port, byte mask, clock, độ trễ, hành vi giữ Q, số bank, nguồn và chân test | Model Verilog chức năng, bảng nối pin, kích thước và phiên bản từng view |
| Synthesis có thư viện | RTL, profile, macro timing view, cell Liberty, SDC theo corner | Netlist có đúng instance, báo cáo area stdcell/macro, danh sách đường timing |
| Floorplan | Netlist mapped, tech LEF, cell/macro LEF, phía pin của core và MCU, die/core size từ lab | DEF/ODB, vị trí và hướng macro, halo, kênh dây, kế hoạch nguồn |
| CTS và route | Floorplan, clock tree cells, RC corner, PDN và rule deck | DEF/GDS, SPEF, báo cáo clock và congestion |
| Handoff | GDS/LEF/Liberty theo từng corner, netlist logic, CDL/SPICE nếu flow LVS yêu cầu, pin/PG map | STA setup/hold, DRC/LVS, báo cáo theo revision và hồ sơ test |

Flow Compact đọc netlist và summary từ `make compact-syn`, Liberty standard-cell SS, các LEF 9T và hai abstract SRAM đã khóa hash. Với bộ macro unpack dưới `SRAM_VIEWS/<master>/<master>.lef`, lệnh dưới đây chạy từ gốc repo.

```sh
make compact-layout RUN=build/layout-reset LAYOUT_REPAIR=reset \
    MAPPED_NETLIST=build/integration-release/compact/syn/r4_soc.v \
    SRAM_VIEWS="/path/to/sram-views" OPENROAD=/path/to/openroad
```

`LAYOUT_REPAIR=none` tạo đối chứng. `reset` phân nhánh tín hiệu reset đồng bộ trước CTS. `all` thử sửa cả fanout, slew, tải điện dung và chiều dài dây toàn thiết kế. Mặc định chạy đến global route. `LAYOUT_THROUGH=detailed_route` chạy thêm TritonRoute. Các DEF/ODB, danh sách macro theo DBU, guide và log nằm trong `RUN/compact/layout/`. Die 3.000 × 1.550 µm là kích thước thử nghiệm. Hai dãy bank quay mặt có nhiều chân tín hiệu về vùng standard cell ở giữa. [Bằng chứng và giới hạn STA](../../evidence/compact/layout/README.md) · [Flow Compact](compact.tcl). [Script import](floorplan/read_design.tcl) · [Hồ sơ DFT](dft/README.md) · [Các mục signoff](signoff/README.md)

Để tiếp tục detailed route từ checkpoint đã kiểm, sao chép `global_route.odb` vào một thư mục chạy mới. Từ gốc repo, lệnh sau nạp lại kết nối và guide đã lưu trong ODB. Dùng cùng phiên bản OpenROAD đã ghi trong summary và giữ bản checkpoint ban đầu.

```sh
mkdir -p build/layout-lab
cp build/layout-reset/compact/layout/global_route.odb build/layout-lab/
LAYOUT_RUN="$PWD/build/layout-lab" LAYOUT_STAGE=detailed_route \
    openroad -no_init -exit -threads 3 back-end/layout/compact.tcl >build/layout-lab/detailed_route.log 2>&1
```

Để kiểm nguồn lái của các chân logic gốc sau ECO và CTS, đối chiếu hai DEF bằng checker. Mỗi buffer mới phải có hàm Liberty Y=A, hai TIEHI phải giữ giá trị hằng và master gốc đổi drive strength phải giữ hàm chân và hàm FF.

```sh
python3 back-end/layout/check_eco.py build/layout-reset/compact/layout/floorplan.def \
    build/layout-reset/compact/layout/cts.def --sram-views "/path/to/sram-views"
```

Phép đối chứng tag khởi đầu từ `placement.odb` của bản `LAYOUT_REPAIR=reset`. Script chọn theo tên tín hiệu RTL, số tải và kết nối qua đúng một tầng logic. Lưu checkpoint mới trước khi chạy lại CTS và global route.

```sh
export BASE_PLACEMENT="$PWD/build/layout-reset/compact/layout/placement.odb"
export LAYOUT_RUN="$PWD/build/layout-reset-tag"
mkdir -p "$LAYOUT_RUN"
openroad -no_init -exit -threads 1 back-end/layout/repair_tag.tcl >"$LAYOUT_RUN/tag.log" 2>&1
for stage in cts global_route; do
    LAYOUT_STAGE="$stage" openroad -no_init -exit -threads 1 back-end/layout/compact.tcl >"$LAYOUT_RUN/$stage.log" 2>&1 || exit 1
done
```

Floorplan hiện đặt SRAM22 tại x = 68,000 µm và y = 676,130 µm để tâm các chân data/mask nằm trên track met1. Stripe met4 có offset 8,28 µm và stripe met5 có offset 19,32 µm. [Pin access, PDN và timing ước tính](../../evidence/compact/layout/pin-access/README.md)

Để tái tạo bản sửa fanout từ placement sau bước tag ở trên, dùng checkpoint đó làm đầu vào cho resizer rồi chạy lại CTS và global route. Resizer chọn các net SIGNAL nội bộ có ít nhất 64 tải trước CTS.

```sh
export BASE_PLACEMENT="$LAYOUT_RUN/placement.odb"
export LAYOUT_RUN="$PWD/build/layout-reset-tag-fanout"
mkdir -p "$LAYOUT_RUN"
ECO_SCOPE=fanout openroad -no_init -exit -threads 1 back-end/layout/repair_tag.tcl >"$LAYOUT_RUN/fanout.log" 2>&1
for stage in cts global_route; do
    LAYOUT_STAGE="$stage" openroad -no_init -exit -threads 1 back-end/layout/compact.tcl >"$LAYOUT_RUN/$stage.log" 2>&1 || exit 1
done
```

Bước CTS cũng xuất post_cts.sdc với clock propagated để đối chiếu khi đọc lại netlist. Đã lưu DEF đi dây của bản fanout cùng script đọc lại từ các abstract và lệnh quét vi phạm trên từng vùng của die. [Checkpoint detailed route](../../evidence/compact/layout/route-trial/README.md)
