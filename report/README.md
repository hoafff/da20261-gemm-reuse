# Kết quả SoC GEMM INT8 cho đối tác

**Giữ A có lợi bao nhiêu?** Trên 1.797 ảnh Optdigits với lô tối đa 32 ảnh, Reload dùng 5.458.606 chu kỳ và Retain dùng 4.752.207, giảm **706.399 chu kỳ (12,94%)**. Hai profile dùng cùng ELF, ảnh RAM đầu vào của từng lô, lịch TK64, DMA E1 và SRAM toán hạng 512 B. Chỉ tham số `RETAIN_A` đổi. Base dùng TK32/E2. [Đặc tả profile](../SPEC.md) · [Bản ghi M=32](../evidence/standalone/ocr/m32/summary.json)

## Chu kỳ từ bitmap trong RAM đến nhãn trong RAM

M là số ảnh tối đa mỗi lô. Mỗi ô là **tổng chu kỳ RTL trên cả 1.797 ảnh**. Testbench lấy hiệu hai lần firmware ghi marker 1 và 6 tại `0x0F90`. Năm giai đoạn gồm trích feature, FC1, activation, FC2 và ghi nhãn. Boot, truyền từ host, chờ gom lô và xuất nhãn ra host nằm ngoài cửa sổ đo. [Testbench và bộ đếm](../front-end/dv/tb/tb_mlp.sv) · [CSV theo giai đoạn và hash ELF](../evidence/standalone/ocr/cycles.csv) · [24 kết quả chạy lại sau khi chuyển cây thư mục](../evidence/relocation-check.json)

| M tối đa | CPU scalar | CPU Dot4 xếp sẵn | CPU Dot4 xếp lúc chạy | IP Base | IP Reload | IP Retain |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1 | 67.813.334 | **12.142.274** | 38.108.924 | 15.673.379 | 13.905.131 | 13.186.331 |
| 2 | 67.578.058 | 9.791.310 | 22.781.860 | 9.927.077 | 9.031.685 | **8.313.783** |
| 3 | 67.499.458 | 10.403.976 | 19.059.526 | 8.204.448 | 7.608.443 | **6.899.227** |
| 32 | 67.357.454 | 9.518.542 | 10.342.192 | 5.680.744 | 5.458.606 | **4.752.207** |

Ở M=1, CPU Dot4 với trọng số chuyển vị sẵn chạy ít chu kỳ nhất. Ở M=2 và M=32, tỉ số chu kỳ của đường CPU này trên Retain lần lượt là 1,178× và 2,003×. Đường CPU xếp lúc chạy tính cả 592 lần ghi word để chuyển vị trọng số trong mỗi lô. Cả 24 cấu hình khớp oracle ở năm vùng dữ liệu và đạt 1.733/1.797 nhãn đúng (96,44%) so với nhãn UCI. [Cách dựng từng mode](../software/apps/optdigits_mlp/README.md) · [Oracle số nguyên](../front-end/dv/env/scoreboard.py)

**Số word DMA ở M=32.** Khi chuyển từ Reload sang Retain, FC1 đọc A từ 115.008 xuống 28.752 word (4 panel cột), FC2 từ 28.752 xuống 14.376 word (2 panel cột). Cả hai profile đều đọc B lần lượt 115.200 và 25.200 word, ghi C lần lượt 57.504 và 17.970 word. Bộ đếm lấy giao dịch được fabric chấp nhận trong từng lớp. [Counter theo profile](../evidence/standalone/ocr/m32/summary.json) · [Reader và điều kiện giữ A](../front-end/rtl/gemm/dma/reader/r4_reader.sv)

## Kiểm nhanh từ gốc repo

| Câu hỏi | Lệnh | Kết quả cần đọc |
| --- | --- | --- |
| Bản clone có đúng nguồn và khớp bộ kết quả lưu? | `make check audit` | 31 tệp tham chiếu, 23 blob MCU và 33 đơn vị RTL. Audit kiểm SHA-256 cả bảy tệp Sky130 từ APB_SPI, hình tham chiếu và gói evidence, rồi tính lại oracle cho sáu mode ở cả bốn cỡ lô. [Bằng chứng và cách đọc](../evidence/README.md) |
| Firmware thực sự đi qua MCU và DMA? | `make ocr-smoke` | Verilator chạy 32 ảnh đầu qua sáu mode. TB kiểm hai job/lô ở mỗi mode IP và số job bằng 0 ở mode CPU. [Runner](../front-end/dv/tests/ocr.py) |
| Yêu cầu DMA có được giữ qua stall? | `make formal` | Issuer E2 qua prove và 4/4 cover trong harness M=N=32, K=128. Có waveform cho RTL gốc và cho bản tiêm lỗi làm rơi `req`. [Waveform, witness và cách tái lập](../front-end/waveforms/README.md) |
| Hai RAM và bốn Dot4 có đúng cấu trúc? | `make syn` | Yosys kiểm ba profile ở RTLIL trước mapping, gồm độ rộng, chân, clock và byte enable. [Cây instance](../front-end/diagrams/README.md) · [Báo cáo cấu trúc](../evidence/standalone/syn) |
| Một block Dot4 map được vào thư viện Sky130 nào? | `make sky130-dot4` | `r4_dot4` tổ hợp dùng Liberty TT 1,8 V / 25 °C. Đối chiếu `mapped_cells`, `cell_types` và `testbench_marker` cho 260 vector ở mô phỏng zero-delay. [Kết quả mapping block](../evidence/sky130-dot4/summary.json) |

## Phạm vi vật lý

Bảy view từ APB_SPI gồm ba tệp LEF, ba Liberty và một tệp QRC. Chủ repo đã xác nhận quyền đăng lại MCU và cả bảy tệp này. Hai SRAM ở mức wrapper RTL hành vi, còn thiếu view từ SRAM compiler cho bộ nhớ toán hạng 128×32 và RAM hệ thống 4096×32. Chu kỳ 12 ns là mục tiêu SDC. STA theo corner và signoff toàn SoC còn mở. [Bộ view Sky130](../back-end/tech/sky130/README.md) · [Hợp đồng macro](../back-end/macros/README.md) · [Mục bàn giao sau route](../back-end/layout/signoff/README.md)
