# RAW C32 + Q8: thử nghiệm vận chuyển A0

**A0 chuyển đúng một tile đầu ra 16×16 đã tạo sẵn:** giữ nguyên đủ 256 C32, xuất đủ 64 word Q8 sau requant, phân biệt C ACK, Q ACK và SUCCESS. Đây là testbench vận chuyển dữ liệu **độc lập**. K28 chỉ là quy ước workload của descriptor thử; **không chạy phép nhân ma trận**, không boot MCU và không đo tốc độ ứng dụng.

## Luồng và kết quả

A0 dùng nguyên writer RAW và Mini U dịch phải đã pin. Atomic fork đưa cùng một C32 có dấu tới cả hai nhánh; mỗi nhánh nhận đúng một lần hoặc không nhánh nào nhận. Nhánh RAW ghi C32. Nhánh Q đọc bảng tham số P theo panel, kiểm multiplier/shift rồi dùng Mini U tạo Q8, ghép bốn byte little-endian mỗi word. Bench phát C32, native DONE và reader END theo kịch bản; hai lần đọc A/B chỉ là probe E1 đã sắp lịch, không phải nguồn toán hạng cho GEMM.

| Đối chiếu ở ca danh định | Kết quả |
|---|---:|
| C32 ghi đúng giá trị và địa chỉ | 256 word |
| Q8 ghi đúng giá trị và địa chỉ | 64 word, 256 byte |
| P đọc đúng địa chỉ/từ trả về | 96 lượt, **48 địa chỉ khác nhau × hai lượt** |
| Probe A/B | 2 |
| DMA accept chạm mảng / callback khớp nợ cũ | 418 / 418 |
| ACK C theo panel / ACK Q theo panel | 4 / 4 |
| Job đạt terminal SUCCESS | 1 |
| Old C ACK cùng cạnh nhận probe A/B tiếp theo | 2 cạnh |

Bốn panel đọc 24 word P/panel; hai nhóm cột dùng lại khi sang nhóm hàng sau, nên 96 lượt không phải 96 địa chỉ riêng. Checker độc lập đối chiếu từng C/Q word, từng P và A/B response, tag của nợ trước cạnh, toàn mảng 4.096 word và guard ngoài C/P/Q. Q oracle dùng hai phép làm tròn độc lập với RTL. Readback ở đây là testbench đọc mảng nhớ mô phỏng, không phải firmware hoặc CPU đọc thật.

C ACK là ACK của từng 64 C32 retire; Q ACK là ACK của từng 16 word Q đã retire. ACK không đồng nghĩa SUCCESS. Terminal SUCCESS chỉ sau native DONE hợp lệ, reader END, đủ cả C/Q/P và producer/debt không còn pending theo [SPEC thử nghiệm](SPEC.txt). Ghi đã chạm mảng không bị rollback khi job thất bại.

## Fault, guard và phạm vi proof

- Offer P đã hiện trước nhưng bị giữ phải giữ nguyên **91 bit record ngoài** qua FATAL; grant sau đó chỉ drain một lần, không thành công logic. Khi callback C cũ trả ERR, không C ACK, không E1 replacement; slot RAW đánh dấu dở và C vật lý đã ghi còn nguyên. Nếu old C trả OK và có FATAL độc lập cùng cạnh, một offer A hợp lệ có thể vẫn accept vật lý và drain, nhưng C ACK logic bị chặn; halt đã chốt lọc offer mới.
- Guard mô phỏng: ba cạnh có chặn truy cập CPU logic đồng thời với đúng một DMA vật lý chạm mảng. Một ca DMA riêng có bus accept, **không chạm mảng**, callback ERR khớp nợ và không replacement. Hai nhãn tie-break MEM/EXT chỉ là đối chứng của bench; không phải chính sách lỗi sản xuất. Chưa thử một fabric CPU/fetch/SRAM thật.
- Warm reset chung giữ dữ liệu C đã ghi và flush callback; stale được chèn **chỉ khi chưa có nợ mới** thì phát hiện orphan. Ambiguous không retire và có thể giữ nợ tới reset. **Không đảm bảo phát hiện stale không tag trùng lúc có nợ mới.** Ba descriptor alias/lệch/wrap bị loại; probe A sai địa chỉ, raw excess khi blocked, và multiplier P lỗi không tạo tiến triển logic.
- SAT kiểm module fork thật với đầu vào nhị phân tự do, và kiểm riêng seam giữ request/nợ E1 bằng các phương trình trích đúng từ A0, record nội bộ **86 bit**, reset lấy mẫu và bước bảo toàn. Hai mutant fork (writer đơn phương, che excess) và một mutant E1 (ghi đè held record) cho phản ví dụ. Đây không phải proof tuần tự nguyên A0/SoC, fairness hay recovery toàn miền.

**Kết luận:** vận chuyển A0 đúng trong ca scripted và các directed case đã nêu. Giữ nguyên commit RTL sản xuất, ABI, SDK và map mặc định. Không suy ra chu kỳ workload, bandwidth/throughput, năng lượng, Fmax/timing, layout hay tape-out. [VPlan](VPLAN.txt) · [Số liệu](results.json) · [Tái lập](REPRODUCE.vi.md) · [Dấu vết](receipts.txt).
