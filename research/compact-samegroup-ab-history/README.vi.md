# Compact V4 · Thử FF lịch sử cho bộ lập lịch A/B cùng K4

**Qua cổng đối chứng cục bộ đã chốt, chưa đóng timing và chưa chọn RTL.** D không thay đổi lịch làm việc quan sát được so với C trong 9 bài thử. Chân D của FF lịch sử mới đáp ứng setup trong màn đo core, nhưng đường xấu nhất cả core vẫn âm 42,921 ns và removal còn âm.

## Thay đúng một biểu diễn trạng thái

D đối chiếu C công bố cùng nghiên cứu [`f149a00`](https://github.com/hoafff/da20261-gemm-reuse/commit/f149a0097b420afc07173f143bb5222f00e575ea). C là `295a59db4da2d558dddbd6c84e9bdc1cb62879c8d5182be25344dc0b60fe8897`; D là `af0b665380d93f871b7c20524616d335582bf1e23adc4d04bacfe3d7ad57e41f`. Giữ `slab_valid` độc lập. Thay bốn chỗ ghi `a_started` bằng đúng một FF reset bất đồng bộ, D lấy `ab_group`; điều kiện hiệu lực là `a_started = ab_group && ab_group_q`. Không thêm FF so C, không thêm tải lưu ma trận, không đổi cổng hay 1RW SRAM22.

`steps.py` kiểm bất biến trên chuyển pha đã đối chiếu mã chính xác, với nhánh rẽ chung được trừu tượng và state hai trị đã xác định: sau reset cả hai cờ hiệu lực bằng 0; tại cạnh tiếp theo cờ C bằng LOAD_B đang hoạt động ở cả trước lẫn sau cạnh. Vừa vào LOAD_B thì cả hai bắt đầu ở 0; đang ở LOAD_B cả hai lên 1 sau prep; khi join rời LOAD_B, bit history thô có thể còn 1 một chu kỳ nhưng bị che. 260 trường hợp lớp chuyển khi bật, 264 khi tắt; đây không phải số test RTL, không phải chứng minh LEC RTL/netlist hay hành vi khi xuất phát trạng thái lỗi. Không chạy kích thích lỗi bộ nhớ được bảo vệ hay locked-C. Bộ so sánh đối chứng bỏ điều kiện che cho ra phản ví dụ lúc join.

## Dữ liệu chức năng

- Ba cấu hình A gốc, B thử tắt, D thử bật, 9 job mỗi cấu hình chạy mới từ firmware nạp qua chân. A=B; D=C (C là chứng cứ đã chốt) **giống byte** `phase.trace`, `memory.trace` và cả gói 65 bit qua chân; payload input giống byte. Mỗi cấu hình 969 phép tính C có dấu đúng oracle độc lập, 5.301 DMA retire. D có 311 join (276 A trước, 34 B trước, 1 hòa), 277 lần trở lại LOAD_B từ RETIRE, 5 đi tắt qua CLEAR_C nhờ giữ A. Mức ngắn chu kỳ D-khi-bật so với baseline vẫn như C trước đó; D không tăng tốc thêm so C.
- Native C/D chạy song song trên hai bản SRAM mô phỏng riêng, cùng dữ liệu ghi thật; đối chiếu giao dịch SRAM, dữ liệu valid, trạng thái/cờ/bắt tay, không so payload idle/X. 6 job signed, ba thứ tự đến A/B/hòa, giữ output và ba reset trước cạnh đang chờ join/final rồi chạy lại cho đáp số mới. 132 cạnh hoạt động và 31 cạnh reset được so cho mode overlap. Hai control tắt overlap / A_ONLY=0 qua 66/69 cạnh hoạt động, 10 cạnh reset mỗi mode.
- Không suy ra đã thử reset đang hoạt động ở SoC với tranh cổng P0, không phải full UVM/vPlan, không phải formal toàn bộ. Không có đo board, timing full-SoC hoặc P&R.

## Một màn đo đã chốt, không thử biến thể thứ hai

Rút đúng B/C cũ theo hash và ánh xạ D bằng Yosys 0.71+245 + slang/ABC, cùng target 12 ns/template cũng như constraint OpenSTA 2.6.0. Standard-cell 9T SS 1,62 V/125 °C cùng SRAM22 SS 1,60 V/100 °C (mixed), 12 ns lý tưởng, zero-wire, I/O budget tổng hợp như cũ, không cắt reset/đường dữ liệu. Area là area Liberty của standard-cell, không tính macro.

| Chỉ số | C cờ lưu | D cờ tính từ lịch sử |
|---|---:|---:|
| Setup chân D scheduler (ns) | −34,420277 | +9,882747 |
| Setup WNS nhóm clk (ns) | −43,084518 | −42,921043 |
| Hold nhóm clk (ns) | +0,386351 | +0,405596 |
| Recovery / removal (ns) | +11,041395 / −0,200282 | +11,041395 / −0,200282 |
| Area standard-cell (µm²) | 393.632,839 | 392.550,962 |
| FF / SRAM 1RW | 3.559 / 1 | 3.559 / 1 |

D cao hơn B tắt overlap **+0,229485% area**; ngưỡng +1%. WNS nhóm clk hơn C **+0,163475 ns**; ngưỡng signed Δ ≥−0,10 ns. Chân D của FF D thực sự nối trực tiếp `ab_group`; không suy diễn đường vật lý hay tổng speedup từ hai chân khác biểu diễn. 3.663 endpoint chung nữa vẫn đo được, không thay danh sách 7 endpoint hằng/unconstrained và không có chuyển đạt→trượt. Tuy vậy **2.073 endpoint chung có slack xấu hơn**, xấu nhất `sums[1][16]/D` giảm 5,727337 ns, `reg→out` giảm 0,520992 ns, `reg→SRAM` giảm 0,128566 ns. TNS max-delay không lọc nhóm xấu hơn từ −141.133,187500 xuống −142.046,140625 ns. Không gọi kết quả là "không hồi quy" chung. Qua cổng thay biểu diễn scheduler, **không đạt timing tuyệt đối**.

## Chạy lại

Cần baseline Compact `508ccd28ad5d3a4d3fceb660b3e46b5d59a30cfb`, gói chức năng A/B R2 với core C dựng bằng generator gốc, và thư mục phép đo B/C ghim trong commit `f149a00` với raw output `proof/`. Các script derive dựa vào hai gói gốc và đọc chúng, không sửa. Dùng 9T Liberty/LEF và SRAM22 SS Liberty theo SHA trong bộ replay trước. So C/D ở cùng tool; log khác phiên bản không nên coi là cùng phép đo. Archive này là mã tái tạo, bảng rút gọn và hash, không có RTL nguyên file, thư viện/macro view, raw trace hoặc netlist.

Bố trí scratch có ba thư mục anh em: `compact-samegroup-ab-pilot-v1` (R2 + core C + các raw `integrated/` + `evidence.jsonl`), `compact-samegroup-ab-core-map-v1` (gói PPA + `proof/`) và một thư mục mới cho nội dung gói này. Chạy từ thư mục mới:

```sh
sha256sum -c SHA256SUMS
C=../compact-samegroup-ab-pilot-v1/r4_core_candidate.sv
P=../compact-samegroup-ab-core-map-v1
python3 -B history.py "$C" r4_core_candidate.sv | diff -u history.patch -
python3 -B steps.py "$C" r4_core_candidate.sv | diff -u steps.log -
python3 -B prepare.py
bash native.sh "$REPO" native-replay | diff -u native-summary.log -
python3 -B integrated.py "$REPO" integrated
python3 -B verify_integrated.py integrated > integrated-evidence.jsonl
python3 -B verify_pairs.py ../compact-samegroup-ab-pilot-v1/integrated integrated | diff -u pairs.jsonl -
python3 -B map.py "$REPO" "$TECH" r4_core_candidate.sv map
bash screen.sh map "$SRAM22_LIB"
python3 -B compare.py "$P" . | diff -u decision.json -
```

`integrated-evidence.jsonl` được sinh khi replay nên không ghi đè mẫu trong archive (mẫu lưu là `integrated-result.jsonl`). Các mục D mới chỉ nhằm gỡ độ sâu đường đến cờ scheduler trong mô hình này; giữ nguyên RTL phát hành và các việc chưa đóng.
