# Mini U serial: dịch phải tích từng phần

**Bỏ hết 19 vi phạm setup còn lại và giảm 16,04% diện tích standard-cell mà không thêm chu kỳ so với đối chứng ngay trước đó.** Candidate đạt phép sàng lọc **10 ns pre-layout của khối độc lập**, chưa phải timing 10 ns của GEMM hay MCU và chưa đủ để tích hợp.

## Kiến trúc và đối chứng

Đối chứng A duy nhất là [bản serial đã tách cạnh xuất Q](https://github.com/hoafff/da20261-gemm-reuse/tree/8c9364171a782ac3075b35037b06c1e1bc3770ae/research/compact-resnet8-rawq-finalize), bản từng không qua ngưỡng timing. [Patch B](rshift.patch) thay ba thanh ghi datapath (tổng 116 bit) bằng tích từng phần R49 dịch phải và multiplier M31 giữ nguyên (tổng 80 bit). Mỗi cạnh cộng có điều kiện lên nửa trên, giữ cả carry rồi dịch phải; vẫn đúng 18 cạnh tích lũy và dùng cạnh pending 19 sẵn có để xuất byte. Giữ nguyên ingress, miền số, phép làm tròn, lane/epoch, reset, kill, backpressure và drain theo hợp đồng Mini U. Không đổi RTL sản xuất.

**Cùng 81 cạnh giữa hai lần nhận lane đầu của hai word khi nguồn và sink đều sẵn sàng**, ở **cả A và B**. Khoảng nhận giữa các lane 20 cạnh; qua biên word 21 cạnh. Bản ingress lịch sử khi chưa tách cạnh xuất Q là 77 cạnh: đó không phải đối chứng của A/B này; B chậm hơn mốc đó 4 cạnh/word ở điều kiện cục bộ. Không suy ra throughput của DMA, GEMM hay cả chương trình.

## Kiểm đúng

- SAT hai trạng thái: 6 nghĩa vụ gồm ingress signed32 toàn miền 128 bit, một bước tính khớp tham chiếu 51 bit và không mất carry, reset-base + bước bảo toàn cho trạng thái tích từng phần, rồi reset-base + bước bảo toàn cho pack/order dùng byte tùy ý. Đây là các proof nguồn ghép theo hợp đồng, không phải LEC với netlist hay proof SoC.
- Đặt `R0=v`. Với j≤18, `Rj = (v>>j) + (M*(v mod 2^j) << (18−j))`. Khi j<18, số hạng thứ hai chẵn, nên bit 0 của Rj chính là bit j của v. Cộng `(Rj&1)*(M<<18)` vào Rj rồi chia 2 khôi phục bất biến ở j+1. Tử số <2^50, do đó dịch phải giữ trọn 49 bit; cuối cùng `R18=M*v`. Reducer và proof làm tròn/clipping đã có, không đổi.
- Oracle số nguyên host: 272.079 tích (206.543 v ở M lớn nhất hợp lệ, thêm 65.536 cặp theo seed cố định); riêng sweep toàn v thấy 1.581.367 lượt có carry trên. Icarus bốn trạng thái với cùng bộ vector: 2.582 scalar fire, 638 word commit, 8 epoch xong, 12 fault và kết thúc tại 538.060 ns mô phỏng chức năng ở mỗi nhánh. Hai word không stall đối chiếu `0x7f8089a0`; test riêng giữ tính hủy/reset lúc pending và drain word đã hiện mà không commit. Ca đối chứng chọn nhầm bit hoặc bỏ carry lần lượt ra `0x7f808490` và `0x808080a0`, đều bị bắt. Đây không phải chứng minh với mọi X/Z hay coverage đột biến.

## Cặp đo cùng flow

SKY130 9T SS 1,62 V/125 °C, cùng ABC/OpenSTA, clock ideal 10 ns và cùng ràng buộc I/O. Bản map A lặp lại đúng byte của lần finalize trước. Không placement, CTS, route, parasitic extraction hay SRAM trong thiết kế thử.

| Chỉ số | A: finalize | B: dịch phải |
|---|---:|---:|
| Worst setup slack toàn khối (ns) | −4,77725410 | +0,84178442 |
| Setup TNS (ns) / endpoint vi phạm | −47,64414 / 19 | 0 / 0 |
| Worst hold slack (ns) / endpoint vi phạm | +0,17089 / 0 | +0,17322 / 0 |
| Worst slack input→reg (ns) | +2,06096029 | +2,06885099 |
| Worst slack reg→reg vào PACK (ns) | +1,20638168 | +1,60806310 |
| Worst slack reg→reg vào thanh ghi tích (ns) | −4,77725410 | +0,84178442 |
| Worst slack reg→reg vào M giữ riêng (ns) | Không có vai trò này | +5,69130468 |
| Pin được báo vi phạm slew / cap | 0 / 0 | 0 / 0 |
| Standard cell / DFFX1 | 1.812 / 218 | 1.492 / 182 |
| Diện tích standard-cell (µm²) | 23.043,057 | 19.346,800 |

Cả 19 endpoint setup trễ thuộc nhóm thanh ghi tích ở A; không còn ở B. Đường tệ nhất ở B là `prod_r[0]→prod_r[47]`. Worst feedback slack tăng 5,61903852 ns và giảm đúng 36 FF. Vai trò M31 ở B được đo riêng để không che lỗi khi chuyển trạng thái sang thanh ghi mới. Đây là kết quả khi thay recurrence và map lại cùng flow, không quy nguyên nhân cho một cổng riêng lẻ.

**Qua ngưỡng thử nghiệm [đã đăng ký](PREREG.txt) và màn sàng lọc 10 ns ở corner/clock ideal này.** Chưa chứng minh timing sau layout, đa corner, tương đương RTL↔gate, Fmax thực, công suất/năng lượng, READY/DMA/SRAM toàn SoC hoặc tape-out. Không đồng nghĩa bật mặc định.

[Hướng dẫn tái lập](REPRODUCE.vi.md) · [Số đo chuẩn hóa](results.json) · [Dấu vết](receipts.txt) · [Manifest](SHA256SUMS).
