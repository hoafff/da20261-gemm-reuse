# Thử tính hợp lệ hình học của placement · Compact r4_soc

**Hai nhánh hợp lệ về hình học trong thử nghiệm scratch.** Đây là bước trước sửa điện cho reset, không phải sẵn sàng sản xuất. Đầu vào là đúng hai netlist đã sinh lại ở [đối chứng ánh xạ]; không nạp checkpoint A lịch sử. Baseline là Compact pin 508ccd28, ứng viên R23-shared có SHA RTL 1074658ef56503b132f2f2fd08a37d360753b3331087deef86430d8fabbdf34b. Cả hai cùng A_ONLY=RETAIN_A=DMA_E1=1, cùng OpenROAD v2.0-17598-ga008522d8, 1 thread, 12 ns SDC chỉ có clock, target-density 0,55, tắt timing/routability-driven, không gọi bộ sửa thiết kế. Từ log có cảnh báo hai option tắt đã deprecated trong binary này, không có lỗi placement. Hai LEF SRAM được nạp đúng master; không nạp Liberty macro ở bước placement vì không làm STA. Cố ý không dựng lưới nguồn/pad hoặc gán điện áp và không nối 18 chân PG macro. Các cổng logic đặt vào đường biên là pin thử nghiệm met3 chứ không phải pad vật lý.

## Khóa trước khi đặt standard-cell

Cùng die 3.000×1.550 µm. Biên core yêu cầu 30 µm và được snap theo site: [30,360; 33,120]–[2.969,760; 1.519,380] µm. 1 SRAM22 R0 tại (68;676,130); 8 OpenRAM hàng dưới MX và hàng trên R0, các vị trí theo `macros.tsv`. Kiểm hình chữ nhật/biên, halo 10 µm không chồng hoặc ra khỏi core; 1.275 đoạn hàng sau cut, diện tích hàng 1.767.229,8768 µm². Hai nhánh có cùng bbox/core/rows/macro pins/ports theo từng đối tượng, đủ 1.063 macro signal có hình LEF và nối mạng, 17 pin clock nối đúng clk. Kiểm trước global placement, giữ chín macro trạng thái LOCKED. Kiểm pin signal ở mức shape/kết nối đã link, chưa chứng nhận pin access khi đi dây.

| Kết quả từ legalization | R32 | R23-shared |
|---|---:|---:|
| Standard-cell đặt hợp lệ, gồm 2 tie cell vật lý mỗi nhánh | 55.286 | 52.389 |
| Macro đứng nguyên | 9 | 9 |
| HPWL ước lượng sau legalization (µm) | 2.913.101,3 | 2.811.497,9 |
| Dịch chuyển lớn nhất trong legalization (µm) | 51,6 | 45,4 |
| Tỷ lệ density-overflow cuối global placement | 0,099578 | 0,099708 |
| Số ITerm của rst_n kể cả driver, trước = sau | 3.020 | 2.998 |

Cả hai qua OpenROAD check_placement. Bộ kiểm độc lập đọc vị trí theo ô site (0,460×4,140 µm), xác nhận đúng hàng và hướng rail, không đè cell qua interval trên cùng hàng, không lấn halo; tất cả cell trong phạm vi một hàng tại checkpoint này. HPWL là chỉ số hình học, không phải tổng chiều dài đi dây. Density overflow khoảng 0,1 là của placer, **không phải** tắc nghẽn router. Không báo WNS/timing nóc, công suất, đi dây, CTS/RC, PDN/DRC/LVS. Không chạy reset buffering ở cặp này. Render hoặc DEF/ODB không đóng gói.

## Tái lập (scratch)

Điều kiện: hai netlist nguyên vẹn cùng summary.json từ đối chứng ánh xạ, Python ≥3.10; OpenROAD có lệnh trong script và tech/LEF theo đúng manifest. Các biến PAIR, TECH, SRAM_VIEWS, PAIRED_RECIPE trỏ outputs ánh xạ, thư mục view 9T, thư mục hai macro abstract và gói nguồn đối chứng ánh xạ R2 chứa SDC/các manifest. Công thức chạy in xác nhận geometry trước placement; tạo thư mục kết quả mới:

```sh
sha256sum -c SHA256SUMS
d=$(mktemp -d)
python3 -B stage.py "$PAIR" "$TECH" "$SRAM_VIEWS" "$d/place" "$PAIRED_RECIPE"
python3 -B check_rows.py "$d/place" | diff -u evidence.json -
```

Đừng sửa testcase nếu một nhánh thất bại; chỉ coi hai nhánh cùng hợp lệ khi tất cả điểm kiểm đã qua. Khi tool khác, ghi phiên bản và so lại vị trí/metric; không bảo đảm hash artefact giống ở tool khác.

[đối chứng ánh xạ]: ../compact-r23-shared-soc/README.md

