# Detailed route toàn r4_soc A1-Compact

Checkpoint dùng một SRAM22 512 B, tám bank hệ thống OpenRAM 2 KiB và chu kỳ 12 ns. TritonRoute chạy lượt đi dây đầu cùng một lượt sửa trên bản đã căn chân SRAM22, chỉnh lưới nguồn và sửa fanout. Router ghi **286.052 → 160.755 vi phạm**. DEF có đường dây trên 58.488 net. OpenROAD đọc lại đủ 57.171 instance, toàn bộ đã đặt, và xác nhận VDD/VSS liên thông. Netlist xuất từ detailed route trùng SHA-256 với netlist sau CTS. So chữ ký nguồn lái với thiết kế ban đầu khớp ở 151.007 chân logic. IC-PHY-01 còn mở. [DEF nén](r4_soc.def.gz) · [Netlist sau route](r4_soc.v.gz) · [Log router](detailed.log) · [Kết quả, phiên bản và hash](route.json) · [Đọc lại ODB](readback.log)

## Lỗi đi dây

Bảng cuối lượt 1 của router có 99.947 short trên met2. File text mặc định của OpenDB chỉ xuất tối đa 10.000 bản ghi mỗi loại lỗi, nên file đó chứa 20.062 marker trên mọi lớp. Quét lại hình học của ODB theo vùng bằng cùng bộ kiểm DRT, chia tiếp vùng chạm giới hạn rồi gộp bản ghi theo quy tắc, các nguồn liên quan, hộp tọa độ và lớp. Có 47 vùng cuối phủ 4,65 mm² và **160.811 marker phân biệt**, nhiều hơn bộ đếm cuối của router 56. Nguyên nhân chính xác của chênh lệch còn mở. Hai lượt quét riêng trên ODB gốc cho cùng SHA-256 của danh sách và bảng tổng hợp. Nạp lại DEF từ Git cùng năm LEF, ghi ODB mới rồi quét cả die lần thứ ba cho danh sách 160.811 marker trùng từng byte với bản gốc. Kết quả tổng hợp chỉ khác hash của ODB đầu vào. TritonRoute báo bỏ qua tám quy tắc via enclosure thiếu CUTCLASS trong LEF. Nghiệm thu DRC cần chạy deck của lab. [Danh sách đầy đủ của phép quét vùng](markers.tsv.gz) · [Vùng, phân bố lỗi và hash](regions.json)

Trong phép quét vùng, cả 99.976 short met2 đều liên quan đến hai net. Tâm 99.966 marker nằm ngoài footprint của chín SRAM, 10 nằm trong. Ô 100 × 100 µm có góc trái dưới (500, 900) µm chứa 12.150 marker trên mọi lớp, gồm 7.366 short met2. Mốc global route trước đó báo zero overflow và slack setup giữa thanh ghi −73,17 ns theo RC ước tính. Các số đo này theo dõi hai vấn đề riêng của cùng bản thiết kế. [Global route và đường timing](../pin-access/fanout-global.log) · [Đối chứng chọn bank trong RTL](../bank-select/README.md) · [Đối chứng prefetch ở DMA](../prefetch-control/README.md)

## Đổi guide met2 trên cùng placement và CTS

Giữ nguyên CTS ODB của bản fanout và giảm 50% dung lượng met2 do global router dùng trong vùng (500, 920) đến (700, 1.000) µm. Số net có guide met2 đi qua vùng giảm từ 1.260 xuống 1.233, số hình chữ nhật guide từ 3.093 xuống 2.981. Tổng chiều dài guide trên cả die tăng từ 5.592.612 lên 5.643.565 µm (+0,91%). Cả hai bản đều có 58.488 net, zero overflow và hold giữa thanh ghi ước tính +0,47 ns. Setup ước tính lần lượt là −73,17 và −73,09 ns. Đã chạy detailed route của cả hai đến hết lượt sửa 1 bằng bốn luồng, rồi quét lại từng ODB trên toàn die. Ô rộng hơn từ (400, 900) đến (700, 1.000) tạo tám cảnh báo GRT-0114 (giá trị 0 thành 65.532) và số tài nguyên met2 của chip tăng từ 381.280 lên 902.658. Đã loại phép thử đó ở bước global route. [Script thử vùng met2](met2-region.tcl) · [Vùng nhỏ](regional-global.log) · [Cảnh báo ở vùng rộng](regional-underflow.log)

| Cùng placement, CTS và netlist | Guide gốc | Guide chỉnh met2 |
| --- | ---: | ---: |
| Bộ đếm router sau lượt đi dây đầu | 286.052 | 287.157 |
| Bộ đếm router sau lượt sửa 1 | 160.755 | 161.231 |
| Tổng chiều dài dây detailed route (µm) | 4.326.412 | 4.364.292 |
| Số via detailed route | 494.705 | 497.523 |
| Quét riêng, marker mọi lớp trong vùng chỉnh | 19.701 | 13.542 |
| Quét riêng, short met2 trong vùng chỉnh | 12.041 | 8.094 |
| Quét riêng, short met2 ngoài vùng chỉnh | 87.935 | 92.308 |
| Quét riêng, marker mọi lớp toàn die | 160.811 | 161.301 |

Vùng chỉnh giảm 3.947 marker chập met2 (−32,78%). Phần còn lại của die tăng 4.373 marker chập met2. Tổng DRT sau cùng tăng 476 vi phạm (+0,30%). Kết quả ủng hộ giữ guide gốc làm checkpoint đối chứng cho lần sửa tiếp theo. Kiểm lại hai DEF cho cùng bố trí instance và special net, cả hai netlist sau route trùng byte và đều có 58.488 net có dây. Chạy lại DRT theo vùng dùng một định danh marker thống nhất cho cả hai ODB. [Số liệu và hash](regional-comparison.json) · [Log DRT của phương án thử](regional-detailed.log) · [Marker của phương án thử](regional-markers.tsv.gz)

![Phân bố short met2 trên hai bản sau cùng một lượt sửa dây](met2-shorts.png)

Để chạy lại global route của phương án vùng nhỏ, đặt CTS_ODB đến cts.odb của bản fanout và LAYOUT_RUN đến thư mục kết quả mới. Từ gốc repo chạy lệnh sau.

```sh
REGION_UM="500 920 700 1000" openroad -no_init -exit -threads 1 evidence/compact/layout/route-trial/met2-region.tcl
```

## Mở và quét lại DEF

Từ gốc repo, đặt SRAM_VIEWS tới thư mục chứa hai abstract LEF đã khóa hash. Có thể mở DEF trong OpenROAD bằng script dưới đây. Dạng ODB gốc còn có guide và dữ liệu riêng của router. [Hash các LEF đầu vào](../../../../back-end/layout/compact.py) · [Bộ nạp DEF](read_def.tcl)

```sh
mkdir -p build/review-route
export SRAM_VIEWS="/path/to/sram-views"
export TRIAL_ODB="$PWD/build/review-route/from-def.odb"
openroad -no_init -exit -threads 1 evidence/compact/layout/route-trial/read_def.tcl
python3 back-end/layout/check_route_regions.py "$TRIAL_ODB" --out build/review-route/regions
```

Để chạy lại chính hai lượt đi dây, dùng global_route.odb của bản fanout và chạy trong thư mục kết quả mới. Mã thoát 2 sau khi ghi DEF/ODB và Verilog báo còn marker hoặc net chưa đi dây. [Lệnh đã chạy](bounded.tcl) · [Cách tạo guide đầu vào](../../../../back-end/layout/README.md)

```sh
export ROUTE_REPO="$PWD"
export ROUTE_INPUT="/path/to/fanout/global_route.odb"
mkdir -p build/review-drt
(cd build/review-drt && openroad -no_init -exit -threads 4 "$ROUTE_REPO/evidence/compact/layout/route-trial/bounded.tcl" >detailed.log 2>&1)
```

## Ký sinh và timing còn thiếu

Trên ODB này, OpenRCX trả RCX-0468 khi chỉ dùng `extract_parasitics -lef_res` mà chưa cấp extraction model. Tệp qrcTechFile_RCgen của bộ 9T dùng với Quantus. Cần xác nhận RC corner và flow trích đúng stack của thiết kế. CTS đã xuất SDC cho clk propagated 12 ns. Nạp SDC vào tiến trình OpenSTA riêng trên netlist đã route xác nhận clk có period 12 và propagated = 1. [SDC của checkpoint](post_cts.sdc). Bản OpenRCX SKY130A sáu lớp trong khảo sát khác stack năm lớp của LEF này. Chưa có SPEF hậu route đủ điều kiện nghiệm thu. Hai master SRAM vẫn cần Liberty đúng **SS 1,62 V / 125 °C**. Để đóng IC-PHY-01 còn cần sửa lỗi route, xác nhận budget I/O và uncertainty cho SDC hậu CTS, chạy setup/hold toàn chip và hoàn tất view GDS/CDL khớp với các abstract. [Hồ sơ RC](../../../../back-end/tech/sky130/README.md) · [STA](../../../../back-end/sta/README.md) · [Điều kiện nghiệm thu](../../../../SPEC.md#nghiệm-thu-vật-lý-toàn-soc)
