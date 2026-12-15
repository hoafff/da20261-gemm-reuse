# Compact V4 · Đối chứng ánh xạ toàn SoC: R32 và R23 dùng chung đường đọc

**Cùng `r4_soc`, không phải top standalone**. Bản R32 lấy từ commit `508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb`; đối chiếu tới `c2d49df` chỉ có bổ sung nghiên cứu. Profile A_ONLY=RETAIN_A=DMA_E1=1, Compact TK64. R32 được tổng hợp lại, không nạp netlist mốc cũ. Bản ứng viên chỉ thay file core bằng SHA `1074658ef56503b132f2f2fd08a37d360753b3331087deef86430d8fabbdf34b` trong thư mục thử. R32 SHA `81379e0fa3f1045d7e8af2fb5ce3aa39a1cddca241f4c8f22191fee4540f9500`. So sánh này gộp cả việc thu hẹp accumulator và gộp đường đọc; không suy phần đóng góp riêng từ hai nhánh.

## Synthesis trước layout

Yosys 0.71+245 db1aa28dd với slang/ABC 1.01, cùng kịch bản `mapping.ys`, abc -D 12000, cùng Liberty 9T SS 1,62 V/125 °C. Khớp 35+38 mã băm của repo, cả bảy file tech theo manifest công bố, hai model chân SRAM và manifest macro. Từ netlist trên đĩa, readback hierarchy/check-assert qua cả hai nhánh; không SCC tổ hợp trước ánh xạ. Không phải LEC. Giữ cùng tên instance và giao diện **1 SRAM22 + 8 OpenRAM**, 17 chân clock nối clk. Standard-cell Liberty area không gồm macro, tie vật lý, PDN, filler, clock/reset tree, pad hoặc diện tích die.

| Đại lượng | R32 | R23-shared |
|---|---:|---:|
| Cell 9T | 55.284 | 52.387 |
| Tổng diện tích cell 9T (µm²) | 798.913,610 | 738.809,021 |
| FF | 7.316 | 6.650 |
| FF accumulator | 2.048 | 1.472 |
| FF payload FIFO output, đếm Q duy nhất | 264 | 192 |
| FF tổng Dot4 | 72 | 72 |

Giảm **60.104,589 µm² (7,52%)** area standard-cell và 2.897 cell. 576 FF giảm do accumulator, 72 nằm ở các bản sao bit dấu tại FIFO output, 18 FF còn lại thuộc phần khác chưa quy nguyên nhân. FIFO/interface logic vẫn truyền C 32 bit.

## OpenSTA 2.6.0: clock lý tưởng 12 ns, không parasitic

Cả hai nhánh dùng **cùng bộ view chẩn đoán nhưng PVT pha trộn**: standard cell SS 1,62 V/125 °C; SRAM22 SS 1,60 V/100 °C; OpenRAM TT 1,80 V/25 °C. Không blackbox cho hai macro ở lần link STA; đã kiểm arc setup/hold cạnh lên và dữ liệu ra (SRAM22 cạnh lên, OpenRAM cạnh xuống) đủ số bit theo giao diện. Panel: SRAM22 46 D/32 Q; P0 hệ thống 376 D/256 Q; P1 hệ thống 80 D/256 Q; 17 chân clock SRAM. SDC công bố chỉ có create_clock. Cả hai log còn thiếu delay tại `sys_rst_n` và `irq_gemm`. Ba endpoint không được ràng buộc là `irq_gemm`, chân D nhận giá trị hằng ở FF đồng bộ reset đầu tiên và `core.u_operand.ram/rstb` buộc 1. Không dùng false/multicycle path, không cắt reset. Nhóm regD trong script gồm cả chân điều khiển bất đồng bộ mà lệnh all_registers -data_pins trả về; accD chỉ lấy chân D thực.

| Slack / TNS (ns) | R32 | R23-shared |
|---|---:|---:|
| WNS setup toàn bộ | −197,505142 | −206,082672 |
| Worst recovery trong nhóm asynchronous | −174,133316 | −172,909607 |
| WNS min trong chẩn đoán | +0,455171 | +0,455171 |
| TNS max-delay, không lọc path group | −1.755.786,75 | −1.671.937,00 |
| accQ→accD setup | −26,950048 | −16,497990 |
| stdcell FF→SRAM22 setup | −142,430206 | −150,521561 |
| SRAM22→stdcell FF setup | +4,927926 | +4,940532 |
| stdcell FF→P0 setup | −163,150146 | −167,182938 |
| P0→stdcell FF setup | −30,613823 | −33,701836 |
| stdcell FF→P1 setup | −189,099792 | −196,582520 |
| P1→stdcell FF setup | −22,739195 | −17,895836 |

R23 cải thiện 10,452058 ns trên đường accQ→accD nhưng WNS toàn SoC **xấu đi 8,577530 ns** trên baseline gate chưa buffer; TNS max-delay do OpenSTA báo, không lọc path group, bớt âm. Không gán phần thay đổi này riêng cho setup D hay recovery. Đường setup xấu nhất đi từ FF đồng bộ reset thứ hai qua logic đến chân data D, **khác** đường recovery từ cùng FF đến chân reset bất đồng bộ. Chân `sys_rst_n` bên ngoài chỉ trực tiếp vào hai chân RN đồng bộ; SRAM22 `rstb` buộc 1 và OpenRAM không có chân reset. Cả hai đường xấu nhất bắt đầu ở FF đồng bộ reset kéo trực tiếp tải `rst_n` (3.019→2.997 sink được báo trên đường, 14,235361→14,141676 pF, cạnh lên 147,737717→146,765564 ns). Liberty của DFFRX1/Q có max_capacitance 0,189768 pF; tải hiện quan sát lớn hơn khoảng 75 lần. Ngoại suy như vậy không cho giá trị trễ silicon đáng tin. Dùng kết quả để xác định cần đo lại sau xử lý reset cùng điều kiện, không chốt bitstream, Fmax, DRC/LVS, timing hậu route hay tape-out. WNS min dương ở mô hình lý tưởng **không** đóng hold vật lý.

## Dựng lại

Cần nguồn đúng commit và candidate đúng hash (không đóng gói RTL ứng viên). Tái tạo ứng viên trong thư mục tạm từ `front-end/rtl/compact/r4_core.sv` bằng hai patch theo thứ tự `dual-from-baseline.patch`, `shared-from-dual.patch` trong [phụ lục R23 của main1 `c2d49df`](../compact-accumulator-shared/README.md), rồi kiểm SHA-256 ứng viên. Công cụ: Python ≥3.10, Yosys có slang, yosys-abc; OpenSTA 2.6.0 để chạy phần cuối. TECH và SRAM_VIEWS trỏ bộ view đúng manifest. `REPO`, `SHARED` trỏ nguồn nền và file thử; đường dẫn đặt output mới:

```sh
sha256sum -c SHA256SUMS
d=$(mktemp -d)
python3 -B map.py "$REPO" "$TECH" "$SHARED" "$d/out"
views_manifest="$PWD/views.sha256"
(cd "$SRAM_VIEWS" && sha256sum -c "$views_manifest")
export TECH SRAM_VIEWS
for a in r32 r23-shared; do
  NETLIST="$d/out/$a/r4_soc.v" sta -no_splash -no_init -threads 1 -exit diagnostic.tcl > "$d/out/$a/zero-wire.log"
  grep -qx 'SCREEN COMPLETE' "$d/out/$a/zero-wire.log" || exit 1
done
python3 -B reduce.py "$d/out" --sta | diff -u evidence.json -
```

Khi banner/sai khác phiên bản đổi băm log, đối chiếu riêng từng số liệu và mã băm đầu vào; không đổi giá trị tham chiếu để ép khớp. Chỉ giữ báo cáo, recipe và id/hash trong gói; không chứa layout, netlist, RTL ứng viên, SRAM/PDK hay log đính đường dẫn riêng. Các danh mục `macro-manifest.json`, `tech-manifest.tsv`, `r4_soc.sdc` đúng blob public đã ghim. Hai netlist: R32 `64c85764c56d2670b552ac5d2390c91f5215cb482cfbafa9d32380f4bd7936c9`; R23-shared `1da526c740d97bf925011f0fc67e7884ee56985a64344ea42881f6443b2206cc`.

