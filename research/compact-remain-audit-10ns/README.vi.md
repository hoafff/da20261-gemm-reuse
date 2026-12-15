# Đối chiếu hậu kiểm timing GEMM tại 10 ns

**Quyết định: không chọn LocalRemain.** Đây là phép giảm trừ mới trên log placement đã có, không chạy lại EDA và không thay đổi RTL. Không dùng để suy tần số tối đa, công suất hay sign-off. 

## Phạm vi và nguồn

- A: Compact gốc 111, R32, checkpoint đã map ở 12 ns, đo tại 10 ns. [Báo cáo và số liệu công bố](https://github.com/hoafff/da20261-gemm-reuse/tree/96eff4a3a61d54c87ec4eb48f9ba1159b87a4a27/research/compact-100mhz-placement). SHA-256 evidence.json: 994d7cd3f5e57791be348f373d87daa96c064bd53941126ce94573d76d2d29fc. A dùng để so cấu trúc, không dùng làm đối chứng cô lập LocalRemain.
- D1base / D1local: cùng cấu hình overlap, TK64, R32, chín macro, một lần ánh xạ 10000 ps và placement riêng mỗi nhánh theo cùng quy tắc. Chỉ thay logic next-state bitmap remain. D1base có checkpoint ODB trùng D1 lịch sử; D1local chỉ là ứng viên nghiên cứu bị loại. SHA-256 gói quyết định nguồn: 68073b87ee0e7fdf99ecf209224ca760f84cb3af656e22cb6c607b129e4ecfe7. Kiểm 19/19 mục manifest; chạy lại bộ giảm trừ trên log cũ có SHA-256 của decision.json 68d65b67e9dcb8a6789dff872476d62f0ba7f97e2c5de4bed40b461e1086047a.
- Clock lý tưởng 0/5 ns, chu kỳ 10 ns; RC ước từ placement, chưa CTS hoặc route. 9T SS 1,62 V/125 °C, OpenRAM TT 1,80 V/25 °C, SRAM22 SS 1,60 V/100 °C. Không dùng các điểm vượt miền đặc trưng để diễn giải độ trễ vật lý thật. Thiếu timing ngoại vi và clock sau CTS. Không dùng số âm như độ trễ cần lấy lại từ chỉ một khối.

## Đối chứng 2.176 chân D

Ghép theo bí danh RTL duy nhất ở Q của FF có chân D được chấm. Kiểm chỉ số đầy đủ, mỗi chân chỉ xuất hiện một lần trong hai nhóm, từng nhánh. Đây là ghép vai trò, không chứng minh tương đương logic. Slack là setup xấu nhất từ mọi nguồn tới từng chân, không chỉ giữa các FF của cùng một nhóm.

| Nhóm | Số chân | Bình quân D1base (ns) | Bình quân D1local (ns) | Δ trung bình (ns) | Miền Δ (ns) |
|---|---:|---:|---:|---:|---:|
| remain | 128 | −85,497 | −67,383 | +18,114 | +5,116 đến +18,324 |
| accum | 2.048 | −81,741 | −93,062 | −11,321 | −15,159 đến −4,360 |

128/128 chân bitmap cải thiện nhưng 2.048/2.048 chân tích lũy xấu đi; tất cả còn âm. Tần số không được suy từ các số này. Với toàn SoC, setup WNS −94,991→−96,190 ns. Việc thay đổi ánh xạ và bố trí có thể ảnh hưởng các đường không hề đổi trong RTL. Không cộng các slack thành thời gian xử lý một GEMM.

## Hai cơ chế cần tách riêng

1. **Điều khiển GEMM.** A và D1local có đường setup toàn cục xấu nhất từ core.p1_tag[2] đến lần lượt core.accum[13][127] và core.accum[0][127]. Trên D1local, bốn điểm có fanout từ 128 (ngưỡng mô tả hậu kiểm theo chiều rộng một context, không phải luật công nghệ) cộng 76,194/105,759 ns trong báo cáo arrival; A có năm điểm cộng 91,827/125,509 ns. Cả 4/4 và 5/5 điểm đều có slew đường đang xét >2 ns và bị báo vượt tải trong bảng toàn thiết kế. Các increment bao gồm đặc tính cell, tải, đầu vào và ước lượng dây, không phải phần trễ có thể loại bỏ độc lập. D1base có đường xấu nhất khác: Q đồng bộ reset → D control.counters[271], không phải recovery. Do đó không thể tuyên bố rút đường GEMM sẽ tự sửa WNS toàn hệ.
2. **Đọc bộ nhớ hệ thống.** Ở cả ba nhánh, hai đường setup xấu nhất theo nhóm OpenRAM P0→FF và P1→FF có cùng đích cpu.u_stage_if.next_lookup[31]. Cả hai dùng cạnh xuống 5 ns tới cạnh lên 10 ns. Đếm ngược từ đích, có 30 / 29 / 33 cặp chân kề nhau cùng tên, theo thứ tự A / D1base / D1local. Tổng increment của phần đuôi khoảng 23,589 / 13,039 / 30,838 ns, điểm đầu không tính. Các cặp chân ghi trong báo cáo có thể bỏ qua đầu vào của cell, không phải xác nhận mọi arc điện hoặc cực tính trùng nhau. Không có chân được in chung giữa hai đường trả dữ liệu này với đường setup xấu nhất toàn cục trong từng nhánh. Không ngoại suy thành độc lập cấu trúc của toàn bộ logic. Không nhầm p1_tag (pipeline GEMM) với P1 (cổng bộ nhớ).

## Cách tái kiểm

Python 3.11+, không dùng -O. Hai lệnh đầu không cần PDK, repo hay trình tổng hợp:

    python3 -B summarize.py points.json | diff -u summary.json -
    python3 -B snapshot_check.py | diff -u projection.json -
    sha256sum -c SHA256SUMS

points.json chứa dữ liệu đã lọc: bí danh/ảnh xạ chân/slack, bảy đường max của mỗi nhánh, hash log và netlist graph. Điểm cuối của từng đường có thể là input pin, không phải chỉ output. Dùng extract.py để đối chứng từ bộ lưu trữ gốc có ba thư mục thí nghiệm ngang cấp; log đầy đủ, thư viện, netlist, ODB không nằm trong gói này:

    python3 -B extract.py "$EXPERIMENTS/compact-local-remain-timing100-v1" | diff -u points.json -
    python3 -B snapshot_check.py "$EXPERIMENTS/compact-local-remain-timing100-v1/mapped/D1base/rtl/compact/r4_core.sv" | diff -u projection.json -

Xem SNAPSHOT.vi.md cho phép kiểm trừu tượng độc lập với kết quả placement. Không có RTL ứng viên mới trong gói.
