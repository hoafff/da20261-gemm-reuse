# Giao diện hard macro

| Instance | Tín hiệu và độ trễ | Cách kiểm trước khi thay model |
| --- | --- | --- |
| `r4_soc.core.u_operand` | 128 word × 32, 1RW, địa chỉ word 7 bit. Cạnh lên chốt đọc hoặc ghi, byte mask active-high. Q giữ khi ghi/idle. Scheduler chỉ cấp một thao tác mỗi cạnh. | `tb_macro_ports` thử địa chỉ biên, mọi mask và giữ Q. `tb_native_r45` kiểm thẻ đọc về, gather/tail và stall. |
| `r4_soc.fabric.u_sysram` | 4096 word × 32, P0 1RW địa chỉ 12 bit có 4 byte-enable. P1 1R cùng clock, Q riêng được giữ khi port idle. Không reset nội dung hoặc output RAM. | `tb_fabric` so toàn RAM với model độc lập. P0/P1 có thể cùng đọc một word hoặc ghi/đọc khác word. Nếu ghi P0 hợp lệ trùng địa chỉ lấy lệnh, fabric hạ fetch_ready và thử lại P1. |
| `r4_soc.core` | Khối mềm gồm 4 Dot4, pipeline tag/accum, FIFO 2/8 và SRAM toán hạng. Biên gồm command/ready, kích thước M/N/K, hai stream data/keep/last và status/tag. | Chạy native ở cả ba profile, OCR hai lớp và kiểm các enable khi backpressure. Quyết định có làm hard macro cho cả core sau khi có area, pin density và yêu cầu tái sử dụng. |

Bộ nhớ nằm trong hai module tên ổn định. Khi có cell của lab, thêm filelist ASIC chọn adapter công nghệ cho cùng chữ ký cổng, giữ bản behavioral cho RTL simulation. Đối chiếu polarity CS/WE, mask active-low nếu có, độ trễ đúng một cạnh, read-enable, Q-hold, hướng bus và PG/test pins. Core giữ pipeline register ở phía ngoài Dot4. Tăng latency tại biên SRAM hoặc thêm pipeline ở Dot4 là thay đổi kiến trúc và cần chạy lại vPlan.

Ngân sách hiện tại gồm 16 KiB RAM hệ thống và 512 B SRAM riêng trong IP. Việc bank RAM 16 KiB phụ thuộc kích thước macro và khả năng phục vụ đồng thời P0/P1 khi chúng cùng bank. Lịch lấy lệnh có thể sai nếu ghép nhiều macro 1RW chỉ dựa vào tổng dung lượng.

Đối chiếu trong [manifest](manifest.json), [hai wrapper RTL](../../front-end/rtl/macros) và [test cổng](../../front-end/dv/tb/tb_macro_ports.sv). Manifest hiện ghi `technology_master: null` và `views: {}` cho cả hai SRAM. Khi có macro từ compiler, ghi tên cell, PDK, corner và SHA-256 của từng view. Chân và kích thước vật lý lấy theo macro LEF. [View công nghệ Sky130 hiện có](../tech/sky130/README.md)
