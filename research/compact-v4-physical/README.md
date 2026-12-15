# A1-Compact V4: diện tích và định thời của toàn SoC

**Phạm vi.** Hai phiên bản đều là `r4_soc` A1-Compact, cấu hình `A_ONLY=RETAIN_A=DMA_E1=1`. Tệp `front-end/rtl/compact.f` chuyển từ bộ giải mã MCU sang `rtl/compact/instruction_decoder.v`. Đây là phép so phiên bản, **không phải** so Compact với Base hoặc đo lợi ích của giữ A. Cả hai bản đều không đạt setup ở chu kỳ 12 ns.

**Thí nghiệm tiếp theo:** [Đối chứng các phương án sửa timing 12 ns](timing-experiments.md) dùng mốc RTL và công cụ tổng hợp khác với phép so trước V4 / V4 dưới đây.

## Diện tích

| Đại lượng | Trước V4 | V4 |
|---|---:|---:|
| Số standard cell sau mapping | 55.391 | 55.540 |
| Số DFF | 7.316 | 7.316 |
| Diện tích tuần tự Liberty (µm²) | 262.189,310 | 262.189,310 |
| Toàn bộ standard cell Liberty (µm²) | 799.477,953 | 801.421,037 |
| Standard cell LEF sau mapping (µm²) | 799.484,2596 | 801.426,7476 |
| Standard cell và SRAM theo LEF sau mapping (µm²) | 3.169.279,6548 | 3.171.222,1428 |
| Standard cell theo OpenDB sau CTS và global route (µm²) | 845.172,720 | 847.258,038 |
| Bộ đệm clock / số tải | 653 / 7.333 | 645 / 7.333 |
| Số net đã định tuyến tổng quát | 58.488 | 58.682 |
| Chiều dài dây ước tính theo global route (µm) | 5.592.612 | 5.647.881 |
| Overflow ngang / dọc / tổng | 0 / 0 / 0 | 0 / 0 / 0 |

Diện tích logic theo Liberty tăng **1.943,084 µm² (+0,243%)**, toàn bộ phần chênh thuộc logic tổ hợp sau mapping. Chênh lệch này bao gồm tác động của tối ưu toàn thiết kế, không phải diện tích riêng của decoder. Tổng hình chữ nhật LEF của một SRAM22 128×32 và tám OpenRAM 512×32 là 2.369.795,3952 µm² ở cả hai bản. Tính trên toàn bộ hình chữ nhật cell và macro sau mapping, mức tăng là **1.942,488 µm² (+0,0613%)**. Không trộn diện tích Liberty với LEF. Die 3.000 × 1.550 µm (4,65 mm²) được **ấn định** trước; chưa tìm diện tích die nhỏ nhất.

## Định thời sau global route

Bảng ghi slack nhỏ nhất của các đường trễ cực đại (setup) và cực tiểu (hold), đơn vị ns. Sử dụng clock đã truyền qua CTS và RC ước tính từ global route trên cùng database của từng phiên bản. Hai lần đọc Liberty không thay đổi netlist hoặc vị trí.

| Thư viện dùng khi đọc lại | Setup trước | Hold trước | Setup V4 | Hold V4 |
|---|---:|---:|---:|---:|
| Standard cell, SRAM22 và OpenRAM cùng TT 1,80 V / 25 °C | −36,8175 | +0,2615 | −39,7833 | +0,2205 |
| Hỗn hợp: standard cell SS 1,62 V / 125 °C, SRAM22 SS 1,60 V / 100 °C, OpenRAM TT 1,80 V / 25 °C | −76,7374 | +0,4658 | −81,2435 | +0,4188 |

Cả hai phép đo dùng thiết kế đã map ở SS; không tổng hợp lại ở TT. Đường đọc SRAM22 xuất Q theo cạnh lên. Hai cổng OpenRAM xuất Q theo cạnh xuống, nên trước khi tính skew và setup chỉ có 6 ns tới cạnh lên tiếp theo. Ở V4 hỗn hợp, setup từ Q SRAM22 tới thanh ghi là +4,0493 ns, chiều ngược lại −19,4601 ns. Từ Q ngân hàng P0/P1 tới thanh ghi lần lượt là −60,8622/−34,7790 ns. Kết quả OpenRAM phải đọc thận trọng: tại đường P0 xấu nhất, slew clock 71,6 ps và điện dung Q 106,7 fF vượt miền bảng trễ phân tích (tối đa 40 ps và 27,56 fF). Đây là **ngoại suy**, không phải biên định thời đã hiệu chuẩn.

**So đúng hai cặp thanh ghi.** Để đối chiếu riêng với phương pháp cũ, chỉ nạp Liberty standard cell SS; chín macro vẫn có LEF nhưng không có arc định thời. Không gộp kết quả này với hai cấu hình trên.

| Thanh ghi phát → nhận | Trước (ns) | V4 (ns) | Chênh (ns) |
|---|---:|---:|---:|
| `core.kd[1]` → `cpu.u_stage_if.next_lookup[31]` | −71,2006 | −80,1152 | −8,9146 |
| `core.nd[5]` → `fabric.u_sysram.bank1[1]` | −73,1722 | −73,3919 | −0,2197 |

Cặp xấu nhất đã đổi. Vì vậy, chênh lệch giữa hai cực trị không phải trễ nội tại của decoder. Trên V4 hỗn hợp, đường xấu nhất đi qua 164 cell tổ hợp, tính cả buffer. Dữ liệu tới `o_mem_addr[31]` lúc 58,6748 ns, qua `fetch_req_addr[3]` lúc 79,0464 ns, rồi tới D của `next_lookup[31]` lúc 94,5260 ns. Riêng cổng lái `fetch_req_addr[3]` tăng trễ 11,0491 ns, điện dung 0,6718 pF trên 26 tải gồm tám chân SRAM. Ngưỡng sửa fanout 64 tải không chọn net này. Ưu tiên kiểm ảnh hưởng của tải và slew bằng phép thử giữ nguyên netlist gốc, floorplan và SDC. Đường STA là một chuỗi arc cấu trúc; chưa chứng minh toàn chuỗi có thể được kích hoạt trong một giao dịch. Không đặt ngoại lệ timing từ quan sát này.

## Điều kiện và giới hạn

- Hai lần tổng hợp mới dùng Yosys 0.70+360 (`5e740962d`), slang, `synth -flatten -noabc -noshare`, `dfflibmap` và ABC 12.000 ps, SKY130 9T SS 1,62 V / 125 °C. SRAM là black box trong bước này. Đọc lại netlist, kiểm SCC, master và số lượng macro. Kết quả cũ khớp từng byte với báo cáo mapping đã lưu.
- OpenROAD `v2.0-17598-ga008522d8`, một luồng, không ghi đè seed mặc định. Mật độ 0,55, halo 10 µm; SRAM22 tại (68; 676,130) µm. Giữ cách đặt hai hàng bank, lưới nguồn và chuỗi sửa reset → tag → fanout trước CTS. CTS dùng CLKBUFX2/4/8. Routing met1–met5 cho tín hiệu, met2–met5 cho clock; giảm tài nguyên met2–met4 theo hệ số 0,12. SDC gốc chỉ tạo clock 12 ns. Chưa có ngân sách I/O hoặc uncertainty nghiệm thu.
- Bản trước dùng lại checkpoint global route đã đối chiếu SHA-256 với `evidence/compact/layout/pin-access/results.json` ở bản flow bên dưới. Bản V4 chạy mới floorplan, placement, hai bước ECO, CTS và global route. Các phép đo STA trên cả hai checkpoint đều chạy mới. Không coi việc đọc checkpoint là một lần chạy lại placement.
- Đã truy vết đủ 17 chân clock SRAM. VDD/VSS liên thông theo kiểm tra của OpenROAD nhưng còn một vị trí không chèn được via VDD met2 → met4 tại SRAM22. Không có detailed route V4, SPEF hậu route, xác nhận DRC/LVS, IR/EM hay đủ các corner SRAM để đóng IC-PHY-01. Overflow bằng 0 không chứng minh đi dây chi tiết hợp lệ.

## Tái lập

Từ gốc kho Git, dùng Bash, GNU tar, sha256sum, Python 3.12+, đúng bộ công cụ ở trên và bản clone chứa đủ ba commit:

- Trước V4: `e5b64f989419c4a20b4631ea5180143848cdfc81` (cũng cung cấp manifest ASIC và script tổng hợp chung).
- V4: `60e312e632421817802e776a023b0891a0e9b82b`.
- Flow: `b0090cae8421291e621d2e72bb6195109aa6d2f6` trên nhánh `feat/compact-sram-integration`. Cần lịch sử đầy đủ của cả `main1` và `feat/compact-sram-integration`. Clone nông hoặc chỉ có `main1` không đủ; với clone đầy đủ một nhánh, dùng `git fetch origin feat/compact-sram-integration` trước.

[run.sh](run.sh) chỉ xuất tệp từ Git ra thư mục **chưa tồn tại**, không checkout, tải phụ thuộc hay sửa RTL. `prepare` chỉ dựng cây đầu vào; `map` dừng sau tổng hợp. `screen` chạy cả quy trình trên hai bản, gồm dựng lại checkpoint cũ. Cần tự cung cấp hai LEF và ba Liberty SRAM theo đúng đường dẫn tương đối và mã băm trong [views.sha256](views.sha256). Không thay OpenRAM bằng một loại SRAM khác.

```sh
D=research/compact-v4-physical
mkdir -p build
bash "$D/run.sh" build/physical-map map

export OPENROAD=/path/to/openroad
export SRAM_VIEWS=/path/to/sram-views
bash "$D/run.sh" build/physical-pair screen
```

[pair.tcl](pair.tcl) xác định các thanh ghi theo tên tín hiệu Q. [screen.tcl](screen.tcl) kiểm arc và đếm chân trước khi tách đường thanh ghi, SRAM22 và OpenRAM. [collect.py](collect.py) tổng hợp dữ liệu; `diff` so sánh với [metrics.json](metrics.json), gồm SHA-256 của script Yosys, hồ sơ đầu vào, netlist và ODB. Đã đối chiếu cây đầu vào do `prepare` xuất với đầu vào thực nghiệm và sinh lại bảng số đo từ hồ sơ gốc. Chưa thử chạy lại toàn bộ gói trên máy hoặc đường dẫn cài đặt khác; tính đồng nhất từng byte của ODB phụ thuộc phiên bản và cách xây dựng công cụ. Giá trị `null` là không có đường trong truy vấn, không phải slack bằng 0. Nếu kết quả khác, giữ lại thư mục chạy để kiểm tra phiên bản công cụ, tệp và đường timing; không tự đổi mốc đối chứng.
