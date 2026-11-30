# Các điểm để review testbench

| Thành phần | Giao việc | Điểm đối chiếu khi review |
| --- | --- | --- |
| [Environment / oracle](../../front-end/dv/env/scoreboard.py) | Tạo C1, H, C2 và argmax bằng số nguyên host | Nguồn feature là file .tes. Không dùng địa chỉ RTL để tính golden. |
| [Sequence](../../front-end/dv/sequences/optdigits.py) | Dựng ảnh RAM 16 KiB cho lô, trọng số, bitmaps và đuôi | 1.797 bitmap 32×32 và nhãn đúng thứ tự writer-independent và đúng thứ tự byte. |
| [System testbench](../../front-end/dv/tb/tb_mlp.sv) | Nạp trước reset, theo dõi bus và nhãn, chụp dump tại marker | Dump feature, C1, H, C2, nhãn. Đếm 592 lần ghi word ở runtime-pack và kiểm DMA chỉ hoạt động trong hai cửa sổ FC. |
| [Test / run-test](../../front-end/dv/tests/ocr.py) | Sinh lô, chạy cả sáu mode, đối chiếu mỗi byte, ghi log | Đối chứng âm đổi bit một trọng số hoạt động phải làm C1 sai trong khi feature đúng. |
| [Block regressions](../../front-end/dv/tests/blocks.py) | Chạy macro, fabric, CSR, control, DMA, compute | Có log và marker cho từng cấu hình. Kiểm byte mask, signed extremes, collision, response stall và negative cases. |
| [Formal](../../front-end/formal/issuer_e2.sby) | Kiểm invariant issuer base và khả năng đạt antecedent | Xem riêng kết quả prove và từng cover statement của harness. |

Với max batch 2 có 899 lô (đuôi 1), max batch 3 có 599 lô đủ, max batch 32 có 57 lô (đuôi 5). Runner thêm một singleton và một control âm ngoài tổng measured. Trạng thái board/UART, PVT, P&R và DFT nằm trong hồ sơ physical. Rerun có thể cho kết quả khác khi thay compiler, model, driver, clock/enable hoặc core profile. Mỗi thay đổi cần ghi lại nguồn và kết quả kể cả trường hợp chậm hơn.
