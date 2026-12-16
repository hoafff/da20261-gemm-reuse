# Mini U r0: hợp đồng và vPlan đã đối chiếu

[CONTRACT.txt](CONTRACT.txt) là SPEC cục bộ đóng băng trước RTL. Draft RQ gốc dựa vào [SPEC Compact](https://github.com/hoafff/da20261-gemm-reuse/blob/9796bb2eccb4771c404ca6f840f8cb461d099343/SPEC.md#L44-L94), [issuer E1](https://github.com/hoafff/da20261-gemm-reuse/blob/9796bb2eccb4771c404ca6f840f8cb461d099343/front-end/rtl/gemm/dma/issuer/r4_issuer.sv#L44-L86) và [fabric một cổng P0](https://github.com/hoafff/da20261-gemm-reuse/blob/9796bb2eccb4771c404ca6f840f8cb461d099343/front-end/rtl/soc/fabric/r4_fabric.sv#L25-L75). Những giao thức RAM/adapter đó **không** là một phần DUT này. Word 0–63, mỗi word bốn lane liên tiếp; active epoch theo tag 8 bit, không giải quyết ABA vô hạn. Đích 10 ns là mốc thí nghiệm; không thay mốc 12 ns từ tài liệu lịch sử của hệ thống.

| Testpoint gốc / điều kiện | Bằng chứng đơn vị | Trạng thái |
|---|---|---|
| RQVT-SIGN: C+corr signed33 tuyệt đối không wrap, m dương, shift mã âm −7…−11, v≤206542 | SAT kiểm admission toàn miền signed32 với tổng tham chiếu signed34; test ngưỡng, min/max, invalid. | **PASS U** |
| RQVT-ROUND: số học hai floor, clipping, byte INT8 | SAT reducer toàn miền p không dấu 49 bit và s 7…11; tổ hợp proof serial 18 bước không tràn được nối tới reducer, còn phép nhân trực tiếp chính xác do độ rộng 18×31→49. Oracle Python và đột biến bỏ +1. | **PASS U (ghép)** |
| RQVT-LANE: đúng bốn lane/word, byte LE/keep=f, tag đúng và một commit cho word | Chứng minh bất biến đếm/đóng gói tương ứng hai cấu hình, dữ liệu đầu vào lớp pack tùy ý; test lane sai/đủ epoch và mutant đảo byte. | **PASS U** |
| RQVT-U-HOLD/KILL: reset ưu tiên, hold bất biến, kill/invalidate không DONE giả, không nhận epoch mới khi record cũ còn held | Hai trạng thái: base reset và bước bảo toàn dưới ready/kill tùy ý; Icarus với reset, stall, in-flight, trùng ready, stalled kill, terminal. | **PASS U safety** |
| FAULT/PACK monitoring và reachability | 7 cover ở BMC 24/86 bước và 8 epoch trọn mỗi nhánh ở test; không gọi đây là code/functional coverage toàn hệ thống, hay proof mọi luật X/Z. | **PASS phạm vi ca đã chạy** |
| Miter ký hiệu nguyên khối direct↔serial 79 bước; RTL↔netlist | Miter nguyên khối giới hạn 60 s, exit 124; không có LEC cho netlist đã map. Graph-check file STA chỉ là kiểm adapter parser. | **OPEN** |
| RQVT-PHY U: screening cùng 10 ns, setup/hold/delay I/O và tải cố định | Đã đo hai netlist độc lập: WNS setup âm, serial TNS tệ hơn. | **FAIL đích 10 ns** |
| RQVT-PROGRESS: liveness khi sink tùy ý; reuse qua nhiều epoch | Không giả định ready luôn đến, không chống ABA vô hạn; cần hợp đồng fairness và vòng đời tag khi tích hợp. | **OPEN** |
| RQVT-CONFIG/MODE/AGU/TABLE/P0: capability, CSR/descriptor, map/lock, prefetch, một P0/E1 | Chưa có adapter hay test raw/default isolation. | **OPEN** |
| RQVT-DONE/QVISIBLE/FATAL/WARM/APP: raw C/Q cùng hoàn tất, ACK/response, fault/race, đọc lại thật | Chưa chứng minh no-rollback/owner toàn SoC, signed C/Q8 và timing trên đường ứng dụng ghép. Không tính số chu kỳ mô hình là số đo. | **OPEN** |
| PHY-A/DFT/boot: multi-PVT SRAM, post-layout LEC/STA/DRC/LVS | Không placement/CTS/route/PEX, không dữ liệu công suất; không thay chính thức bất kỳ hàng UVM/vPlan nào. | **OPEN** |

## Cách ghép bằng chứng

Đặt `v=max(0,C+corr)`, `p=v*m`. Oracle độc lập tính `r=floor((p+2^30)/2^31)`, `y=floor((r+2^(s−1))/2^s)`, Q bằng `min(y,255)−128`. Reducer dùng `t=floor(p/2^30)` và `(t+1+2^s)>>(s+1)`. Không giả định software hay tensor bất kỳ sẽ nằm trong miền đó.

[serial.svh](serial.svh) lưu độc lập v,m,s, và prefix 50 bit. Sau j bước, prefix bằng m nhân j bit thấp của v; mỗi bước thêm `v[j]*(m<<j)` nếu cần. SAT buộc xrem, addend, acc, remain, shift và product của RTL tương ứng. Chứng minh reset base không giả định trạng thái đầu, và bước bảo toàn dùng bất biến ở cạnh trước; prefix cập nhật < 2^(32+j), j≤17, nên không tràn 49 bit. Chỉ vòng cuối đưa byte sang pack.

[order.svh](order.svh) theo dõi lượng lane đã hình thành, word đã commit, tag/payload đang hiển thị và hủy epoch. Bản sao proof đổi riêng nguồn `q_byte` thành byte tùy ý ở mỗi tick; tín hiệu này chỉ đưa dữ liệu vào pack, không quyết định ready/tag/fault. Vì vậy có thể thế lại byte reducer đã chứng minh, không cần giả sử dữ liệu thuận lợi. Đây là proof safety theo quy nạp hai trạng thái, không phải 86 bước suy rộng. Điểm kết thúc hợp lệ của một epoch đòi đúng 64 commit, không đòi sink luôn sẵn sàng.

Hai đối chứng SAT bắt được lỗi ở trạng thái tới được: sửa bit chọn số hạng đầu cho `v=1,m=7` khiến 0≠7; thay thứ tự lane, các byte tùy ý `00 40 00 00` cho `00400000` thay vì `00004000` hex. Ca thứ hai kiểm độ nhạy của proof pack, không phải vector số học từ tensor.
