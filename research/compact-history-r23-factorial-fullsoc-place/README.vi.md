# Compact V4 · Go/no-go placement-RC cho D + R23-shared

**NO-GO với recipe đã chốt.** W23on có WNS setup **−97,291412 ns**. Xấu hơn W32on **4,300331 ns** và xấu hơn W23off **6,266304 ns**, vượt ngưỡng lệch −0,10 ns ở cả hai đối chứng. FF lịch sử riêng vẫn đạt. Đây không phải lỗi số học (chứng cứ chức năng riêng), cũng không phải kết luận không thể sửa timing bằng một thiết kế khác.

## Điều kiện so

- **W23on vs W32on** cô lập yếu tố thu hẹp + đọc chung accumulator khi D đều bật; **W23on vs W23off** so bật/tắt D ở cùng R23-shared. Ba netlist raw `r4_soc` từ 2×2 synth đã kiểm độc lập `8cf73c5b…019d`; 4 Dot4, 8 OpenRAM, 1 SRAM22, không dùng top standalone/pad, nhánh R23 cũ hay kết quả route cũ. Cả ba đặt cell mới; W32on đặt lại cho đúng hash ODB trước/sau đã chốt ở đối chứng trước.
- Một thread OpenROAD v2.0-17598-ga008522d8, die 3.000×1.550 µm, cùng 9 vị trí/hướng macro, 10 µm halo, core snap (30,360;33,120)→(2.969,760;1.519,380) µm, 1.275 đoạn hàng / 1.767.229,8768 µm² site, cùng chân met3. Hợp lệ site/rail/no-overlap. PG của 18 chân macro không nối vì không làm PDN.
- **12 ns là một thước đo chẩn đoán, chưa phải yêu cầu clock được người dùng/lab xác nhận.** Cùng SDC chỉ có clock lý tưởng; không ngoại lệ hay ép case, không tự đặt trễ vào/ra. RC ước lượng theo placement, tín hiệu met2, clock met4, không trích RC/route/CTS. View standard-cell SS 1,62 V/125 °C, SRAM22 SS 1,60 V/100 °C và OpenRAM TT 1,80 V/25 °C là **mixed**, không cùng một corner ký duyệt.
- Sau cùng luật reset-only, fanout cây ≤32 với **119 / 118 / 116** buffer không đảo ở W32on/W23off/W23on. Exact contraction giữ đủ **3.018 / 2.996 / 2.998** sink, không đổi master cũ hay nối lại ngoài reset, macro/port giữ nguyên và không lỗi legalizer. Legalization vẫn di chuyển bbox cell cũ 352/342/371; không khẳng định chênh lệch chỉ là do một đường logic trên cùng tọa độ. Cây reset hết điểm vi phạm slew/cap, còn vi phạm ngoài cây.

## Chỉ số sau xử lý (ns)

| Đường đo | W32on | W23off | W23on |
|---|---:|---:|---:|
| WNS setup clk chưa xử lý reset | −338,457245 | −315,574127 | −303,380981 |
| WNS setup clk | **−92,991081** | **−91,025108** | **−97,291412** |
| Hold clk | +0,461578 | +0,458584 | +0,458584 |
| Recovery (Q FF nhả reset nội bộ) | +8,579834 | +8,692057 | +8,943355 |
| Removal (cùng nguồn) | +0,838474 | +0,932276 | +1,022517 |
| Accumulator Q→D | −26,535437 | −20,941153 | −38,802013 |
| FF→SRAM22 operand | −65,461159 | −23,337168 | −29,081549 |
| SRAM22 operand→FF | +4,580982 | +4,216916 | +4,488395 |
| FF→P0 OpenRAM | −38,703499 | −39,629578 | −33,709740 |
| P0 OpenRAM→FF | −54,104084 | −62,268684 | −56,195610 |
| FF→P1 OpenRAM | −76,316162 | −88,893936 | −78,980972 |
| P1 OpenRAM→FF | −27,626062 | −35,259045 | −33,928181 |
| FF lịch sử setup | +9,249226 | — | +9,037896 |
| FF lịch sử hold | +1,666787 | — | +1,833661 |
| TNS max-delay không lọc nhóm | −426.310,9375 | −229.815,7500 | −261.169,078125 |

**Hồi quy thực trong màn đo.** So W32on, Accumulator Q→D của W23on xấu đi 12,266576 ns, P0→FF xấu 2,091526 ns, FF→P1 xấu 2,664810 ns và P1→FF xấu 6,302119 ns. So W23off, Accumulator Q→D xấu 17,860860 ns và FF→SRAM22 operand xấu 5,744381 ns dù một số đường P0/P1 tốt hơn. Hold chung vẫn dương nhưng không phải không hồi quy: ví dụ hold ở addr1[1] bank 3 từ 5,698754 xuống 2,607793 ns so W32on. Đích setup xấu nhất của W23on là `control.counters[79]`, từ Q FF nhả reset `_098056_` tới D `_099077_/D` qua tổ hợp. Đó là **clk setup**, không phải recovery/removal. FF lịch sử `_104635_/D` đo độc lập, setup/hold dương và không đổi trước/sau buffer.

**Kiểm endpoint, không phải LEC.** W23on/W32on ghép được 7.141 endpoint ở cả setup lẫn hold, không điểm chung nào đạt→trượt; 1.004 setup và 4.230 hold đã ghép xấu đi. Còn 676 endpoint bên W32on và 10 bên W23on không ghép 1:1. 10 điểm W23on âm setup nằm ở các alias dấu đã gộp (tám slot FIFO, hai ở đường write-data/record issuer); không tính là 10 lỗi chức năng mới hay khẳng định tương đương. Riêng W23on/W23off ghép đủ 7.150 điểm chung, không có đạt→trượt; chỉ thêm FF lịch sử đang đạt, nhưng 5.627 setup và 3.326 hold chung xấu đi. Không điều nào làm mất kết luận no-go theo WNS và SRAM.

**Thử độ nhạy của cách ghép khác width.** Đếm 7.141 ở trên là ghép alias cấu trúc thô; `core.accum[ctx][flatbit]` có bốn lane 32 vs 23 bit nên cùng flatbit không luôn là cùng lane/bit. Chuẩn hóa offline theo (context, ordinal lane, bit trong lane), bỏ bit 23 trở lên không có ở R23: vẫn 7.141 cặp, 0 đạt→trượt, 1.004 setup và **4.255** hold xấu đi. Bỏ toàn bộ điểm accumulator để kiểm riêng phần còn lại: 5.669 cặp, 0 đạt→trượt, 1.004 setup và 2.937 hold xấu đi. Không thay cổng quyết định, không chạy CAD lại, không chứng minh LEC.

Footprint bbox sau legalize/repair của std-cell gồm cả tie: **811.780,9704 / 743.294,9376 / 745.833,5028 µm²** (W32on/W23off/W23on). Footprint 9 macro luôn **2.369.795,3952 µm²** và die giữ nguyên. Đây không phải diện tích die giảm, cũng không gỡ được vi phạm timing.

**Các lớp còn hở.** Mỗi arm không có input delay thực của `sys_rst_n` và output delay của `irq_gemm`; ba endpoint tool báo unconstrained cùng lớp: `irq_gemm`, D nối 1 của FF đồng bộ reset đầu và `rstb` nối 1 của SRAM22. Sau đặt/repair còn 6.549 / 5.871 / 5.874 driver chưa annotate RC, không có partially annotated, không thể giả sử đều vô hại. W23on còn 910 điểm vi phạm cap và 23.395 điểm vi phạm slew toàn chip trong model, dù cây reset không còn vi phạm. Cả ba không đạt timing tuyệt đối; không có Fmax, điện năng, DRC/LVS, tape-out, CTS hay routed inference.

## Tái lập

Cần exact `mapped/` từ phép synth 2×2, các view qua manifest, đúng OpenROAD. Dùng cùng một lần chạy mỗi arm, không nới luật vì số xấu, chỉ phần đo báo cáo bổ sung hai census. Gói chỉ có text: phương pháp, manifest, script và kết quả, không có netlist, ODB, PDK/macro, binary hoặc log thô. Dừng sau run này, không thử sửa để lấy headline, không chọn RTL và không push.

```sh
sha256sum -c SHA256SUMS
python3 -B run.py "$MAPPED" "$TECH" "$SRAM_VIEWS" trial
python3 -B reduce.py trial "$MAPPED" | diff -u evidence.json -
python3 -B alias_sensitivity.py trial "$MAPPED" | diff -u alias-sensitivity.json -
```
