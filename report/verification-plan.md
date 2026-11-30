# Verification plan · từ yêu cầu đến log

DUT là RTL trong `rtl/soc.f`. Môi trường Verilator thực thi testbench SystemVerilog và bare-metal firmware trên MCU. Oracle Python lấy 64 feature và nhãn chính thức từ UCI. Nó tự nhân ma trận signed và lượng tử hoá theo model. So sánh byte của đủ năm tensor giúp phát hiện lỗi kể cả khi argmax cuối vẫn đúng.

| Yêu cầu | Stimulus và điểm quan sát | Tiêu chí | Bằng chứng của repo |
| --- | --- | --- | --- |
| IC-MACRO-01, V2-ARCH-003 | Elaborate 3 profile. Quan sát cây RTLIL, cổng và kích cỡ RAM, số instance Dot4 | 128×32 1RW, 4096×32 1RW+1R, 4 Dot4 | [Ba báo cáo tổng hợp](../evidence/standalone/syn) |
| V2-MEM-006/007, IC-MACRO-01 | Thử đủ 16 mask, cổng idle, ghi và đọc khác word cùng cạnh, read/read, P0 ghi cùng địa chỉ fetch; scoreboard word độc lập | Q giữ khi idle/ghi, P1 bị hoãn khi xung đột, retry nhận đúng word | [TB fabric](../dv/tb/tb_fabric.sv) · [TB macro](../dv/tb/tb_macro_ports.sv) · [Log](../evidence/standalone/blocks) |
| V2-MATH-001, V2-ARCH-005 | 260 vector Dot4 gồm extrema signed; native core chạy tail, stall, fault injection, chuyển panel, reset | Tổng 18 bit khớp phép nhân int độc lập, C và hành vi lỗi đúng oracle của TB | [Ca khối](../dv/tests/blocks.py) · [Native TB](../dv/tb/tb_native_r45.sv) |
| V2-DMA-005 | Directed E2/TK32 và E1/TK64. Formal issuer base thay đổi arbitrary peer signals, reset ban đầu và cấu hình cố định | Hold stable, ghi nhận đúng 1 request/response, fault/debt theo chân và bốn cover reachable | [Formal harness](../formal/issuer_e2.sv) · [Log PDR và cover](../evidence/standalone/formal) |
| V2-REG-001, V2-ARCH-002 | Quét CSR base/research, permission theo state, lỗi đầu và completion qua control tests | So từng response, mã lỗi, tiến triển state và counter | [Control TB](../dv/tb/tb_control_edges.sv) · [Log các cấu hình](../evidence/standalone/blocks) |
| V2-ARCH-001/004, V2-MEM-001/007 (các tình huống tích hợp MCU) | Boot chương trình từ RAM, lần lượt polling/IRQ; chương trình truy cập ngoài RAM; fetch trùng địa chỉ ghi | Mailbox và counter đúng, load ngoài RAM trap cause 5, fetch sau retry đọc word mới | [vPlan MCU, testcase và monitor](vplan/mcu.md) · [SDK](../evidence/standalone/sdk) |
| IC-OCR-01, V2-ARCH-001 | Nạp bitmap/weights rồi boot. Monitor ghi marker và DMA, so features, C1, activation, C2, label. Control âm đổi 1 trọng số | Mỗi đường khớp oracle số học trên mọi ảnh. CPU mode không phát job IP. IP mode hoàn thành 2 job/lô. | [TB SoC](../dv/tb/tb_mlp.sv) · [Scoreboard](../dv/env/scoreboard.py) · [Bằng chứng OCR](../evidence/standalone/ocr) |
| IC-REUSE-01, V2-PERF-002/003 | M tối đa 1, 2, 3, 32 × 6 mode, cùng ELF, gồm đuôi 1/5 ảnh khi có. Lấy strobe nhận P0 để đếm A/B/C từng lớp | 24 dòng, 5 stage cycles và traffic khớp tham chiếu. Reload/Retain giảm A đúng tỷ lệ 4/2, B/C giống nhau. | [Checker](../tools/compare_ocr.py) · [CSV 24 dòng](../evidence/reference/ocr-cycles.csv) |
| IC-PHY-01, V2-PERF-004 | STA setup/hold, equivalence/GLS với thư viện macro, DRC/LVS, activity | Ghi đủ corner, slack, netlist/views, hoạt động và báo cáo layout thực | [Hồ sơ còn mở](../layout/signoff/README.md) |

## Chạy lại và đọc coverage

`make blocks` lưu build.log và sim.log cho từng cấu hình, kiểm return code và terminal marker. `make formal` chạy ABC PDR (prove) và SMTBMC/Yices (cover, depth 10) cho issuer E2 với cấu hình m=n=32, k=128, footprint cố định. `make syn` và `make ocr-full` cung cấp bằng chứng cấu trúc và hệ thống. Checklist review ghi các bin thực thi ở từng test. Coverage nêu ở đây là coverage chức năng theo ca; tỷ lệ line/toggle của toàn chip là mục mở. [Danh mục ca và giới hạn](vplan/testpoints.md)

SPEC/vPlan r4.5 gốc bao quát 76 yêu cầu, bao gồm nhiều lỗi hệ thống, IRQ và điều kiện vật lý. Ma trận trên chỉ gắn bằng chứng vào những hành vi có testcase tương ứng cho bản tách module. [Bản gốc](../reference/r4.5/verification-plan.md)
