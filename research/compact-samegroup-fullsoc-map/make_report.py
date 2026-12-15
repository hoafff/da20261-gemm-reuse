#!/usr/bin/env python3
import json,sys
from pathlib import Path
j=json.loads(Path(sys.argv[1]).read_text())
a,b,d=j['arm_summaries']
pct=lambda key:float(j['compare'][key]['stdcell_area_pct'])
base_stable=a['netlist_sha256']=='64c85764c56d2670b552ac5d2390c91f5215cb482cfbafa9d32380f4bd7936c9'
fmt=lambda n:format(float(n),',.3f').translate(str.maketrans(',.','.,'))
gate='đạt' if j['primary_area_gate_le_1pct'] else 'không đạt'
print(f'''# Compact V4 · Ánh xạ đầy đủ r4_soc A / D0 / D1

**Đây là kết quả tổng hợp và ánh xạ standard-cell, không phải STA, placement hay timing signoff.** So D1 bật overlap với D0 tắt overlap cùng mã: area Liberty standard-cell thay đổi **{pct("D1_vs_D0"):+.6f}%**, {gate} ngưỡng khảo sát ≤+1%. Cấu hình giữ nguyên hai loại SRAM và toàn bộ ABI ngoài. Không dùng số liệu R23 accumulator hay các thử nghiệm route D cũ.

## Ghép ba cấu hình

- **A**: Compact R32 gốc, core `81379e0f…9500`, SoC gốc. **D0/D1**: core FF lịch sử `af0b6653…e41f`, chỉ đổi literal `SAMEGROUP_AB=0/1` tại một chỗ khởi tạo core. Tất cả giữ accumulator 32 bit, TK64, A_ONLY=RETAIN_A=DMA_E1=1, bốn Dot4, top raw `r4_soc` ba cổng `clk/sys_rst_n/irq_gemm`. Đây không phải top standalone có loader hoặc pad.
- Base `508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb` và 35+38 SHA, Yosys 0.71+245 db1aa28dd/slang/ABC 1.01, cùng recipe `e8196098…40d9` đã dùng và cố định ABC `-D12000`. Âm/dương timing thực tế **không suy được** từ số 12.000 ps này. Mỗi cấu hình được ánh xạ mới theo cùng tool và đọc lại Verilog netlist. Kiểm cấu trúc không có SCC tổ hợp, không còn cell logic chưa nhận diện, không chân macro nào bị nối hằng X/Z, không phải LEC.
- Cả ba giữ đúng một SRAM22 128×32 1RW (512 B) và tám OpenRAM 512×32 1RW+1R (16 KiB tổng), 1.063 bit chân tín hiệu gồm 17 chân clock lên cùng `clk`; SRAM22 `rstb=1`. Synthesis chạy SRAM **blackbox**, chỉ nạp 9T SS 1,62 V/125 °C. LEF kiểm để khớp master/diện tích, không đồng nghĩa đã đặt cell. View sẵn cho một màn timing sau này còn mixed: SRAM22 SS 1,60 V/100 °C và OpenRAM TT 1,80 V/25 °C; **chưa dùng** trong đo STA lượt này, không có Liberty SRAM đúng cùng góc signoff.
- Netlist A mới {"tái lập đúng từng byte" if base_stable else "không trùng byte"} mốc R32 đã đo trước đó; lần này dùng netlist sinh mới. D0 vs A là tác động triển khai/cây ánh xạ do nguồn ứng viên dù overlap đã tắt; không gộp D1 vs A thành hiệu ứng riêng của overlap.

## Số liệu ánh xạ

| Chỉ số | A nguyên | D0 tắt | D1 bật |
|---|---:|---:|---:|
| Standard-cell | {a["stdcell_count"]} | {b["stdcell_count"]} | {d["stdcell_count"]} |
| FF đã map | {a["ff_count"]} | {b["ff_count"]} | {d["ff_count"]} |
| Area Liberty standard-cell (µm²) | {fmt(a["stdcell_area_um2"])} | {fmt(b["stdcell_area_um2"])} | {fmt(d["stdcell_area_um2"])} |
| Cỡ phần cứng SRAM | 16 KiB + 512 B | 16 KiB + 512 B | 16 KiB + 512 B |
| Tải sink logic reset nội bộ (pin đầu vào) | {a["mapped_reset_load_counts"]["internal_inputs"]} | {b["mapped_reset_load_counts"]["internal_inputs"]} | {d["mapped_reset_load_counts"]["internal_inputs"]} |
| Sink trực tiếp reset bên ngoài | {a["mapped_reset_load_counts"]["external_inputs"]} | {b["mapped_reset_load_counts"]["external_inputs"]} | {d["mapped_reset_load_counts"]["external_inputs"]} |

D0 so A {pct("D0_vs_A"):+.6f}%, D1 so A {pct("D1_vs_A"):+.6f}% area standard-cell. D1 có FF lịch sử thực với D = `core.ab_group`, Q = `core.ab_group_q`, clock = `clk`, RN = reset nội bộ nhả đồng bộ. Chỉ kiểm đấu chân, **chưa đo slack chân D** trên toàn SoC. Số FF ròng không phải số bit scheduler: phép ánh xạ các mode có thể rút/gộp logic/FF khác; không suy thêm/bớt dung lượng SRAM. Tổng footprint chín macro từ kích thước LEF là **2.369.795,395200 µm²** như nhau, tách hẳn khỏi area Liberty. Die 3.000×1.550 µm là thông số thử nghiệm dự kiến, không phải diện tích die đã triển khai.

## Điều chưa đo và điều kiện của bước kế tiếp

Lượt này dừng ở tổng hợp, không STA, placement, CTS, PDN, routing, đo nguồn hay dùng lại checkpoint của R23. Nếu được duyệt tiếp, dùng chung một floorplan có macro/orientation/halo/tie/port đã chỉ định trong `GATES.txt`; chỉ thử reset theo cùng policy fanout/no-reclock và đối chiếu kết nối gốc hai chiều, không ép tham số khác giữa các arm. Đo clock setup/hold và reset recovery/removal riêng, so đường qua SRAM22/P0/P1, CPU IF, accumulator và FF scheduler; capture WNS/TNS và các endpoint mới, không cắt đường hoặc tự đặt I/O delay. Nếu mất timing, thêm endpoint không constrain, có endpoint từ đạt sang trượt, hoặc worsened WNS vượt ngưỡng đã chốt, không gọi là qua màn timing. Cần điều kiện IO/pad và SRAM cùng góc cho signoff; hiển nhiên bằng chứng chức năng/warm-P0 C/D riêng không đóng timing. Không chốt RTL hay dịch số liệu này thành lợi ích vật lý, điện năng hoặc Fmax.

## Tái lập

Cần checkout baseline và 9T TECH đúng hash, các view SRAM đúng `views.sha256`, D từ gói FF lịch sử (dùng candidate gốc + `history.py`), cùng phiên bản tool như `read-only-audit.json`. Gói gồm script, manifest và kết quả rút gọn; không chứa netlist, PDK, macro model, build raw hay file Git. `verify.py` kiểm checksum và dữ liệu từ raw output đã chạy; không thêm lần tổng hợp.

```sh
sha256sum -c SHA256SUMS
python3 -B map.py "$REPO" "$TECH" "$SRAM_VIEWS" "$D" unused --audit-only
python3 -B map.py "$REPO" "$TECH" "$SRAM_VIEWS" "$D" mapped
python3 -B verify.py mapped
diff -u evidence.json mapped/evidence.json
```

Các số được rút từ một lần ghép ba cấu hình, không được chọn từ nhiều seed, không có timing/placement được chạy ở đây.
''',end='')
