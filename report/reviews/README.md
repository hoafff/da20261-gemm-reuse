# Câu hỏi kỹ thuật cho reviewer

| Chủ đề | Điểm đối chiếu | Dữ kiện cần cho quyết định |
| --- | --- | --- |
| Ranh giới compute | [Core, bốn Dot4 và operand store](../../front-end/rtl/README.md) | Số pin, đường critical và diện tích khi harden cả tile với SRAM đã chọn |
| RAM hệ thống | [Hợp đồng P0/P1](../../back-end/macros/README.md) · [TB collision](../../front-end/dv/tb/tb_fabric.sv) | Model macro hoặc cách chia bank đáp ứng 1RW+1R, Q-hold và byte mask |
| Verification | [vPlan](../verification-plan.md) · [Hai trace stall của issuer E2](../../front-end/waveforms/README.md) | Phạm vi formal cho E1, số liệu coverage và GLS khi có netlist |
| Benchmark | [Bảng chu kỳ và word DMA](../README.md) | Ngưỡng hiệu quả khi tính thêm I/O thực, chờ gom lô hoặc thay cách xếp trọng số |

Mỗi ý kiến ghi commit, profile, câu hỏi, phép thử có thể bác bỏ giả thuyết và log. Ghi quyết định cùng các profile chịu ảnh hưởng.
