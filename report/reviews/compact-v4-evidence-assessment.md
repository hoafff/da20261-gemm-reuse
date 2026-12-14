# A1-Compact V4: bằng chứng nào đủ cho từng kết luận?

**Mốc đối chiếu: `60e312e`.** Bản đánh giá này phân tích đặc tả, mã nguồn và hồ sơ đã đo, không ghi nhận một lần chạy lại toàn bộ RTL/UVM. Không thay đổi trạng thái chính thức của [kế hoạch kiểm chứng](../verification-plan.md) hay [ma trận yêu cầu](../vplan/compact-traceability.csv).

## 1. Năm kết luận có thể bảo vệ

### VT-WRITE: thêm tổ hợp chế độ, không thêm hình dạng

| Phạm vi | Số hình dạng | Chế độ chờ trên mỗi hình dạng | Lịch cấp quyền | Job | Từ C | ACK panel |
|---|---:|---:|---:|---:|---:|---:|
| SV và firmware | 352 | 1 | 2 | 704 | 143.000 | 3.168 |
| UVM | 352 | 2 | 2 | 1.408 | 286.000 | 6.336 |

Cả hai cùng dùng M=9…16, N∈{8, 9, 16, 32} và 11 giá trị K. Với mỗi hình dạng, UVM kiểm cả thăm dò lẫn ngắt, mỗi chế độ với lịch tự nhiên và lịch giữ ba cạnh ở lần ghi cuối mỗi panel. Phần tăng thêm là **352 cặp hình dạng × chế độ**, mỗi cặp chạy hai lịch. Không cộng hai hàng để suy ra số ca độc lập.

Kiểm tra chéo tám ảnh RAM đã lưu cho thấy cùng một họ toán hạng A/B. Từ các byte này, tính riêng từng tổng tích INT8 có dấu theo [CMP-DATA-01](../../SPEC.md#compact-data), không gọi mô hình sinh đáp án của UVM. Cả 71.500 vị trí C theo hình dạng đều khớp tệp kỳ vọng trong bốn lượt, kể cả thứ tự chỉ số và dấu cuối panel. Đã đối chiếu giá trị tại 1.844.492 lượt đọc dự kiến với ảnh RAM. **Đây là kiểm tra độc lập dữ liệu kỳ vọng**, không phải phát lại tín hiệu RTL. Kết luận về dữ liệu DUT dựa trên bộ so sánh khi mô phỏng và log tổng hợp lịch sử.

Nguồn: [VT-WRITE](../verification-plan.md), [log SV/FW](../../evidence/compact/rtl-study/front-end-logs.zip) mục `write-sweep.log`, [lịch UVM](../../front-end/uvm/mdv/full/run_full.py), [kết quả UVM](../../front-end/uvm/mdv/RESULTS.md). Trong 9.995 cạnh chờ ghi, 9.504 do lịch kiểm thử chủ động gây ra. Không dùng tỷ lệ này để suy ra hiệu năng tự nhiên.

### IRQ: tổ hợp ghi thô khác với hành vi xóa có hiệu lực

Mỗi seed ở controller có 512 tổ hợp: 2 sự kiện × 4 giá trị enable × 4 dữ liệu ACK × 16 PSTRB. Hai bit ACK chỉ có hiệu lực khi byte thấp được chọn. Do đó 320 tổ hợp không xóa bit nào, ba giá trị xóa còn lại có 64 tổ hợp mỗi giá trị. Chỉ **128/512** tổ hợp yêu cầu xóa đúng bit đang phát sinh sự kiện. Đây là đếm trên trục kích thích, không phải 512 kết quả IRQ độc lập.

Ở SoC, sáu ca STORE của MCU kiểm W1C tại −1, 0, +1 cạnh quanh DONE, với hai cấu hình cho phép ngắt. Khi cho phép ngắt, ba cặp (số cạnh IRQ cao, số lần vào ISR) lần lượt là (134, 1), (138, 1), (1, 0). Trong ca cuối, CPU còn che ngắt. Không đồng nhất mức chân IRQ với số lần phục vụ, không suy ra cận trễ ISR hoặc kết quả trả về của hàm SDK từ phép thử MMIO trực tiếp.

Nguồn: [quy tắc pending](../../SPEC.md#compact-fault), [lấy mẫu tổ hợp](../../front-end/uvm/ctrl/predictor.svh), [mặt nạ byte](../../front-end/rtl/gemm/control/r4_control.sv), [firmware W1C](../../front-end/uvm/mdv/irq/timing.c).

### VT-OCR: khớp mô hình không đồng nghĩa phân loại đúng

Cấu hình C, firmware tham chiếu, 57 lô (56 × 32 + 5): **1.797/1.797** nhãn khớp mô hình số nguyên, nhưng **1.733/1.797** đúng nhãn thật (96,44%, sai 64 ảnh). Cửa sổ marker 1 → 6 tổng cộng 4.000.450 chu kỳ, không bao gồm nạp ảnh từ host. Xem [hồ sơ VT-OCR](../../evidence/compact/rtl-study/front-end-logs.zip) mục `compact/blocks/compact-ocr/result.json` và [quy tắc đo](../../SPEC.md#compact-perf).

### VT-UCI: lợi ích của xếp A liền phụ thuộc cỡ lô

Cố định N=10, K=76 và 500 mẫu Fourier. Mỗi cặp dùng cùng ảnh RAM và ELF, chỉ đổi chính sách xếp A. Có 12 cỡ lô × 2 chế độ chờ = 24 cặp. **10 cặp giảm chu kỳ ứng dụng, 14 cặp hòa.** Các lô hưởng lợi là 5, 6, 14, 22 và 30 ở cả hai chế độ.

| Lô tối đa | Chế độ | Chia đôi | Xếp liền | Mức giảm |
|---|---|---:|---:|---:|
| 6 | Thăm dò | 310.837 | 291.000 | 6,38% |
| 6 | Ngắt | 322.447 | 302.610 | 6,15% |
| 32 | Thăm dò | 257.395 | 257.395 | 0% |
| 32 | Ngắt | 260.714 | 260.714 | 0% |

Ở lô 6, có 83 lô đủ và một lô đuôi hai mẫu. Việc giữ lại dải sáu hàng giúp giảm 83 × 114 = 9.462 lượt đọc A. **Lô 32 cho tổng chu kỳ thấp nhất trong tập đã thử, nhưng hai chính sách hòa.** Đây là chu kỳ marker 1 → 2, không gồm chi phí chuẩn bị dữ liệu, truyền host hay chờ gom lô. 4.356 lượt khởi động lặp cùng 500 mẫu, không phải số mẫu thống kê độc lập. Xem [thiết kế thí nghiệm](../../research/compact-digits/README.md) và [24 cặp số đo](../../evidence/compact/rtl-study/digits/result.json).

### Tiến triển: cận thời gian tới sự kiện, không phải bảo đảm đúng số học

Với E1 nguyên vẹn, clock liên tục, không reset lại và không ép tín hiệu nội bộ, [đặc tả §8](../../SPEC.md#compact-perf) giới hạn chuỗi thiếu tiến triển trong ACTIVE ở 44 cạnh trước các điều kiện kết thúc đã nêu. Cận bảo thủ kể cả xử lý lỗi là 46. Từ launch tới complete **hoặc fatal đầu tiên** tối đa 4.977.409 cạnh, tính cả hai đầu. Không suy ra mọi job thành công, C đúng hay phần mềm luôn xử lý IRQ. Không dùng lịch ép chờ VT-WRITE để suy ra cận này. Xem [tiền đề và lập luận quy nạp](../../research/compact-bounds/README.md).

Cận trên cũng giải thích vì sao không thể chờ một job tích hợp hợp lệ tự làm tràn nửa thấp của counter: tối đa 4 đơn vị mỗi cạnh, nên 4 × 4.977.409 < 2³². [Test khối cũ](../../front-end/dv/tb/tb_control_edges.sv) chủ động nạp giá trị sát biên để kiểm cả tám counter, lấy mẫu LO/HI, chạm trần và bão hòa. Đó là bằng chứng cấp khối, không phải trạng thái tự đạt ở top.

## 2. Điều kiện trước khi mở rộng kết luận

Các mức ưu tiên dưới đây phản ánh rủi ro diễn giải, không phải phân loại lỗi RTL.

- **P0 · Phân biệt can thiệp.** Mức giảm 5,02% (4.102.211 → 3.896.167) là [giữ A so với nạp lại](../../evidence/compact/rtl-study/effects.csv) trên cùng reader nhanh, firmware rowwise, lô tối đa 32, trong [hồ sơ trước sửa decoder](../../SPEC.md#compact-build). Không phải CPU so IP hay Compact so chia đôi. Hai lớp Optdigits K=64/32 không phân biệt cách xếp. Để gán lợi ích cho phiên bản mới, chạy cặp cùng ELF, dữ liệu, chế độ chờ và marker, chỉ thay yếu tố cần đo; báo cả hòa và thua.
- **P0 · Không đổi số liên kết thành số đạt.** 43 ca VT gồm 31 RUN, 7 REPLAY, 4 PLAN, 1 DEFER. 95 yêu cầu gồm 90 PARTIAL, 3 DEFERRED, 2 OPEN. [Ma trận MDV](../../front-end/uvm/mdv/coverage.csv) có 15/18 dòng gắn chiến dịch, liên kết 33 ID; 37 ID nếu tính cả ba dòng ngoài chiến dịch. 15 đối chứng gồm 2 biến thể RTL, 9 lần ép tín hiệu và 4 lần đổi mẫu tại checker, không phải tỷ lệ phát hiện đột biến. Khi xét từng yêu cầu, cần nêu điều kiện đạt, cấu hình, log và phần chưa kiểm hoặc được miễn trừ.
- **P0 · Dữ liệu qua lệnh và ngắt.** Với V2-BANK-008, giữ nguyên hình dạng, địa chỉ và B; thay A giữa hai job thành công không reset. Kiểm từng lần nạp và từng C theo A mới. Lặp riêng ở hai phía ngưỡng K=73/74, dải bảy hàng và N>8. Với V2-IRQ-001, kiểm thêm thay enable khi có pending do DONE hoặc reject ở top, đối chiếu pending, chân IRQ và ACK. Xem [các điều kiện còn thiếu](../vplan/compact-traceability.csv).
- **P1 · Tái lập.** Sáu hồ sơ chính và tám hồ sơ con không phải 14 chiến dịch. 72 job sau đổi tên lặp ảnh và chuỗi kết quả seed 17 trong tập 216 job. [Bảng kê](../../front-end/uvm/mdv/RESULTS.md) ràng buộc đầu vào theo mã băm; riêng HEAD không đủ khôi phục trạng thái nguồn lúc đo. Cần ghi tình trạng từng đầu vào so với Git, lưu bản chênh lệch và gói bằng chứng có thể chuyển máy; tách kiểm mã băm khỏi chạy lại trên bản sạch.

Chưa có kết luận nghiệm thu toàn bộ, đạt timing silicon hoặc sẵn sàng sản xuất. [CMP-BOOT-01 và CMP-TEST-01](../../SPEC.md#compact-integration) vẫn OPEN.
