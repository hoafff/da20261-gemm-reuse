# Compact V4 · Placement và RC ước lượng của A / D0 / D1

**D1 qua cổng so tương đối đã chốt, cả ba vẫn trượt mục tiêu 12 ns.** Sau cùng một chính sách xử lý reset, WNS setup nhóm `clk` của D1 là **−92,991081 ns**, hơn D0 **+3,275742 ns** và hơn A **+20,943047 ns**. Chân D của FF lịch sử đạt trong mô hình này; cả SoC thì không.

## Điều được giữ cố định

- Ba netlist raw `r4_soc` đã chốt: A R32 nguyên `64c85764…36c9`, D0 history tắt `e1752b2c…4f99`, D1 history bật `2500ec77…359f`. Hai cấu hình D chỉ khác literal tham số `SAMEGROUP_AB` trong lúc sinh netlist. D1−D0 là phép đối chứng enable; D1−A còn gồm chênh ánh xạ D0−A. Không dùng RTL R23 hay nhánh route D cũ. Không có sửa RTL.
- OpenROAD v2.0-17598-ga008522d8, một thread. Die 3.000×1.550 µm, core sau snap (30,360;33,120) đến (2.969,760;1.519,380) µm. 1.275 đoạn hàng, 1.767.229,8768 µm² diện tích site sau cắt halo 10 µm. Cả 8 OpenRAM + 1 SRAM22 có vị trí/hướng và chân tín hiệu giống nhau, 3 chân met3 cố định, 18 chân PG macro còn không nối vì không thực hiện PDN. Site/rail/halo/no-overlap qua kiểm độc lập. Mỗi arm có hai physical tie; placement và repair A được chạy mới, trùng hash checkpoint trước.
- Cùng lý tưởng 12 ns, chỉ có khai báo clock, RC ước lượng theo placement, tín hiệu met2 và clock met4; range met1–met5 / met2–met5 chỉ dùng làm cấu hình RC. **Không chạy routing hay CTS**. 9T SS 1,62 V/125 °C, SRAM22 SS 1,60 V/100 °C, OpenRAM TT 1,80 V/25 °C không phải một PVT, không có SPEF/trích RC hay timing pad. Không cắt reset, false path, multicycle hay case analysis.

## Kiểm soát thay đổi reset

| Sau xử lý chỉ trên `rst_n` | A | D0 | D1 |
|---|---:|---:|---:|
| Sink nội bộ ban đầu còn đủ sau contraction | 3.019 | 3.021 | 3.018 |
| Buffer không đảo mới | 125 | 122 | 119 |
| Area Liberty buffer thêm (µm²) | 4.606,740 | 4.524,852 | 4.412,492 |
| Max fanout của cây | 32 | 32 | 32 |
| Số cell cũ có bbox đổi do legalize | 357 | 334 | 352 |
| Số cell cũ đổi hướng | 124 | 134 | 130 |
| Vi phạm cap/slew trong cây reset, trước | 1 / 3.020 | 1 / 3.022 | 1 / 3.019 |
| Vi phạm cap/slew trong cây reset, sau | 0 / 0 | 0 / 0 | 0 / 0 |

Không thay master cũ, mất sink hay đổi kết nối ngoài cây: bỏ các buffer mới theo phép contraction lấy đúng đồ thị chân cũ; giữ vị trí macro và chân ngoài, legalization không chứng minh giữ nguyên vị trí mọi cell. Vì vậy độ chênh sau repair gồm ánh xạ, hình học và cây reset do cùng luật sinh ra, **không cô lập hiệu ứng topology trên một layout cố định**. Trước buffer, tải reset ~17,5 pF so giới hạn khoảng 0,19 pF; delay sai thang điều kiện Liberty là chỉ dấu lỗi tải, không diễn giải mức giảm WNS hơn 200 ns thành speedup thực tế.

## Timing sau reset, tính bằng ns

| Chỉ số | A | D0 | D1 |
|---|---:|---:|---:|
| WNS setup `clk` trước xử lý | −322,811035 | −320,972382 | −338,457245 |
| WNS setup `clk` sau xử lý | **−113,934128** | **−96,266823** | **−92,991081** |
| Hold `clk` | +0,459236 | +0,461143 | +0,461578 |
| Recovery, từ Q FF đồng bộ reset trong | +8,276207 | +8,396285 | +8,579834 |
| Removal, cùng nguồn | +0,938614 | +0,555895 | +0,838474 |
| Accumulator Q → D | −61,381359 | −33,066833 | −26,535437 |
| FF → SRAM22 operand | −73,105766 | −79,539215 | −65,461159 |
| SRAM22 operand → FF | +4,580028 | +4,468656 | +4,580982 |
| FF → P0 OpenRAM | −38,739418 | −39,032940 | −38,703499 |
| P0 OpenRAM → FF | −49,109802 | −49,875668 | **−54,104084** |
| FF → P1 OpenRAM | −76,436584 | −71,270119 | **−76,316162** |
| P1 OpenRAM → FF | −32,494484 | −28,020884 | −27,626062 |
| TNS max-delay không lọc nhóm | −483.818,625 | −444.815,5625 | −426.310,9375 |

Chân scheduler D1 `_111627_/D` đúng FF nối Q `core.ab_group_q` và D `core.ab_group`: **setup +9,249226 ns; hold +1,666787 ns**, cả trước và sau reset repair. Không mất endpoint. 7.816 endpoint setup chung ghép 1:1 trong mỗi đối chứng; D1 chỉ thêm endpoint scheduler đang đạt, không có ca chung từ đạt sang trượt. Tuy nhiên **3.736** slack chung xấu đi so D0; ví dụ `control.counters[271]` từ −46,392452 xuống −92,991081 ns, mới là setup xấu nhất. Điểm xuất phát đường đó là Q của FF đồng bộ reset trong `_104382_`, qua cây reset rồi logic dữ liệu vào D counter; đây là **setup đường dữ liệu**, không phải recovery/removal. P0→FF và FF→P1 xấu đi lần lượt 4,228416 ns và 5,046043 ns so D0. So A, P0→FF cũng xấu đi 4,994282 ns. Không gọi kết quả “không hồi quy” chung.

Cả ba thiếu input delay thực của `sys_rst_n` và output delay của `irq_gemm`. Ba endpoint được tool báo unconstrained cùng lớp: `irq_gemm`, chân D nối 1 của FF đồng bộ reset đầu, `rstb` nối 1 của SRAM22. Không đổi lớp khi xử lý reset; **không bỏ qua** giới hạn biên. Sau repair, D1 còn 880 điểm vi phạm max cap và 29.916 điểm vi phạm slew toàn thiết kế trong mô hình này. Không suy Fmax, điện năng, setup/hold signoff, tape-out hay GDS từ dữ liệu này.

Báo cáo RC còn 6.538/6.533/6.549 driver chưa được annotate (A/D0/D1), không đổi trước/sau từng arm; không có driver annotate một phần. Chưa phân loại chúng, không coi là đều đi qua đường hoạt động hoặc đều có thể bỏ qua. Ghép endpoint là đối chiếu tên/đấu chân trong đồ thị, không phải LEC.

## Tái lập

Gói text chứa phương pháp, report rút gọn và script, không có PDK, netlist, RTL, ODB hay log thô. Cần thư mục `mapped/` đầy đủ đã xác thực từ gói tổng hợp A/D0/D1, exact 9T/LEF và SRAM views. Tool OpenROAD đúng phiên bản; các script sẽ dừng nếu hash/bố trí/contract/giới hạn không khớp.

```sh
sha256sum -c SHA256SUMS
python3 -B run.py "$MAPPED" "$TECH" "$SRAM_VIEWS" trial
python3 -B reduce.py trial "$MAPPED" | diff -u evidence.json -
```

Không dùng hai cặp so như hai lần lặp độc lập, không chọn số có lợi qua nhiều seed. Gói này không thay RTL phát hành. Bản có timing hợp lệ còn cần làm rõ biên IO/pad, corner SRAM, đường điều khiển và cổng nhớ; target 12 ns giữ nguyên.
