# Câu hỏi kỹ thuật cho reviewer

## Rà soát lần bốn · 14/12/2026

Khi trả nợ trùng offer mới, có thể vừa held vừa debt, hoặc trả nhầm chủ không? [PDR và quy nạp](../../research/compact-bounds/README.md) loại hai phản ví dụ của mô hình yếu, buộc job kết thúc bằng complete hoặc first fatal, kể cả WD=0. Cần tiếp tục kiểm báo lỗi sai, dữ liệu và trạng thái IRQ đồng thời. Cấu hình C đã chọn decoder sửa. Thử bác bỏ kết luận hiệu năng bằng việc cho phép chọn lô trong [bảng UCI](../luan-diem-compact.md#uci-fourier). Hai bản hòa ở lịch nhanh nhất đã thử.

## Lịch sử trước khi tích hợp decoder

**Kết quả lần ba.** Fabric E1 bảo đảm ready cạnh sau khi thua tranh quyền trong các điều kiện ghi ở SPEC. Khi cắt credit, monitor bắt ngay vi phạm. Ở 9 ca CPU tranh P0, đo tối đa 34 cạnh thiếu tiến triển. Vẫn thiếu chứng minh ghép các bảo đảm. Phát hiện quan trọng hơn nằm trước bus. STORE funct3 100, 101, 110 có thể thay đổi RAM lẫn DIM_M, LOAD 110 đọc được như LW. Xem [phản ví dụ chạy được](../../evidence/compact/rtl-study/README.md) và [phân biệt decoder đích, decoder thử](../verification-plan.md#compact-mcu-evidence).

**Điểm cần phản biện tiếp.** Liệu một lệnh lỗi trùng IRQ, redirect hoặc backpressure có thể ghi trước khi hủy? Khi reader giữ frame, bất biến nào loại trừ việc core chờ B còn issuer chờ tín hiệu không tới? Cần đối chiếu từng giả định ở module cung cấp trước khi chốt.

## Kiểm tra đường ghi và khôi phục A1-Compact · 13/12/2026

Nếu word cuối panel bị giữ ba cạnh, mỗi C có đúng địa chỉ, giá trị, response và ACK trước khi nhả khóa không? Khi ERROR đến đúng cạnh MCU ghi W1C, đối chiếu riêng offer bị giữ, write đã nhận và response báo lỗi. Dự báo panel hoàn tất, số word RAM đổi, số ISR và dữ liệu của job đầu sau reset trong DRAIN hoặc HALT.

**Kết quả lần hai.** Đã kiểm 704 job và tám ca lỗi có ISR. Đối chiếu irq-4 và irq-6 để thấy ACK ngắt không nhả khóa và cùng PANELS có thể cho hai trạng thái RAM khác nhau. [Sổ bằng chứng](../../evidence/compact/rtl-study/README.md) · [Phần còn thiếu trong vPlan](../verification-plan.md). Còn phải duyệt độc lập cận tiến triển khi CPU tranh P0 và khi writer chờ ở giữa panel.

## Rà soát RTL A1-Compact · 13/12/2026

Ở cùng dung lượng và cổng, xếp liền hai đoạn A làm thay đổi **job nào**, bao nhiêu word P0, bao nhiêu chu kỳ từ START đến complete? Người duyệt thử dự báo riêng các trường hợp (7,32,73), (7,32,74), (6,8,80) và đuôi (29,16,85), rồi kiểm lại với [phép đo ghép cặp](../../evidence/compact/rtl-study/README.md). Với Optdigits, yêu cầu tách hiệu ứng reader, giữ A và chọn CPU/IP. Xác nhận điều khoản nào của r4.5 đổi khi chuyển lịch E2 sang E1. Chưa có phê duyệt độc lập cho việc đóng RTL.

| Chủ đề | Điểm đối chiếu | Dữ kiện cần cho quyết định |
| --- | --- | --- |
| Ranh giới compute | [Core, bốn Dot4 và operand store](../../front-end/rtl/README.md) | Số pin, đường critical và diện tích khi harden cả tile với SRAM đã chọn |
| RAM hệ thống | [Hợp đồng P0/P1](../../back-end/macros/README.md) · [TB collision](../../front-end/dv/tb/tb_fabric.sv) | Model macro hoặc cách chia bank đáp ứng 1RW+1R, Q-hold và byte mask |
| Verification | [vPlan](../verification-plan.md) · [Hai trace stall của issuer E2](../../front-end/waveforms/README.md) | Phạm vi formal cho E1, số liệu coverage và GLS khi có netlist |
| Benchmark | [Bảng chu kỳ và word DMA](../README.md) | Ngưỡng hiệu quả khi tính thêm I/O thực, chờ gom lô hoặc thay cách xếp trọng số |

Mỗi ý kiến ghi commit, profile, câu hỏi, phép thử có thể bác bỏ giả thuyết và log. Ghi quyết định cùng các profile chịu ảnh hưởng.
