# SPEC · SoC GEMM INT8 với tái sử dụng toán hạng A

## Đối tượng nghiên cứu

Với một MCU RISC-V, DMA, RAM 16 KiB và ngân sách SRAM toán hạng 512 B, khi nào giữ lại A qua các panel cột giúp giảm tổng số chu kỳ nhận dạng chữ số? Dùng cùng mô hình INT8, dữ liệu, ELF và điểm đo cho sáu đường thực thi. Ở chế độ IP, hai lớp dense phát sinh hai job GEMM. MCU vẫn thực hiện toàn bộ tiền xử lý và hậu xử lý. Câu hỏi kế thừa DEC-23 và V2-PERF-003 của r4.5. [SPEC r4.5 tại thời điểm nhập](reference/r4.5/SPEC.md) · [vPlan của repo](report/verification-plan.md)

## Giao diện tính toán

Một job nhận A row-major `M×K` và B row-major `K×N`, phần tử signed INT8. C có kích thước `M×N`, mỗi phần tử là tổng tích signed INT32, ghi little-endian. Các kích thước hợp lệ là 1…32 cho M,N và 1…128 cho K. Base A/B/C phải word-aligned trong vùng operand, object làm tròn tới word, không giao nhau trong cùng job. Core làm việc với panel tối đa 8×8, bốn lane Dot4, FIFO input 2 và FIFO output 8. Mỗi Dot4 cộng bốn tích signed 8×8 với tổng signed 18 bit. Tag/valid và register kết quả thuộc core. [Top](front-end/rtl/soc/r4_soc.sv) · [Core](front-end/rtl/gemm/compute/r4_core.sv) · [Driver](software/sdk/bsp/job.c)

| Profile | A_ONLY | RETAIN_A | DMA_E1 | Lịch dữ liệu |
| --- | ---: | ---: | ---: | --- |
| Base | 0 | 0 | 0 | TK32, E2, lưu A/B trong operand store |
| Reload | 1 | 0 | 1 | TK64, E1, stream B, nạp lại A cho panel cột kế |
| Retain | 1 | 1 | 1 | TK64, E1, stream B, giữ A nếu K≤64 và còn panel cột cùng dải hàng |

So Reload với Retain để đo tác động riêng của giữ A. So Base với Retain gộp thêm thay đổi của lịch TK và DMA. Ở E1, issuer có thể phát yêu cầu mới ngay cạnh nhận response thành công của giao dịch trước nếu có credit và fabric cấp quyền. [Reader](front-end/rtl/gemm/dma/reader/r4_reader.sv) · [Issuer](front-end/rtl/gemm/dma/issuer/r4_issuer.sv) · [Fabric](front-end/rtl/soc/fabric/r4_fabric.sv)

## Clock, reset, bộ nhớ và CSR

Một clock cho CPU, IP và cả hai RAM. Top `r4_soc(clk,sys_rst_n,irq_gemm)` đồng bộ nhả reset qua hai flip-flop. Reset trạng thái điều khiển giữ lại nội dung SRAM. P0 phục vụ CPU data hoặc DMA, P1 phục vụ fetch. Ở cạnh P0 ghi trùng word với yêu cầu fetch được phép, fabric giữ fetch chờ. Read/read cùng word được phép. Cả hai wrapper dùng byte enable và kết quả đọc đồng bộ. [Hợp đồng macro](back-end/macros/README.md)

| Địa chỉ byte | Mục đích |
| --- | --- |
| `0x0000…0x0FFF` | Firmware, stack và mailbox trong cùng RAM. Reset PC 0. `__bss_end ≤ 0x0B00`, stack user tại 0x0D00, stack IRQ và đầu mailbox tại 0x0F80. Host exit/value tại 0x0FF8/0x0FFC. |
| `0x1000…0x3FFF` | 12 KiB cho toán hạng hoặc dữ liệu ứng dụng. Cuối RAM loại trừ là 0x4000. |
| `0x40001000` | Base MMIO APB của GEMM. ID @+0x00 là 0x44413236. ABI @+0x04 là 0x00030000 (base) hoặc 0x80030001 (nghiên cứu). |

Mailbox và các buffer trên đều thuộc RAM 4096×32. SRAM 128×32 trong IP là tài nguyên riêng, chỉ core điều khiển. Khi ghi START hợp lệ, control chốt descriptor cùng vùng bảo vệ, reader/issuer phát đọc A/B, writer phát ghi C. Dùng bộ đếm response/commit và trạng thái hoàn thành trước khi MCU tái sử dụng buffer. Quyền APB từng thanh ghi, pending/W1C, watchdog và điều kiện lỗi nằm trong đặc tả tham chiếu và RTL control. [Linker](software/sdk/bsp/ram.ld) · [Control](front-end/rtl/gemm/control/r4_control.sv) · [ABI](software/sdk/bsp/gemm.h)

## Tiêu chí chấp nhận cho bản tách module

| ID | Điều phải quan sát |
| --- | --- |
| IC-MACRO-01 | Filelist mặc định elaborate đúng hai instance SRAM ở biên đã khai báo. Yosys bảo toàn bốn Dot4, dung lượng và cấu trúc cổng. Mask, Q hold và điều kiện collision đúng khi mô phỏng. |
| IC-OCR-01 | Từ bitmap chuẩn hoá từng chữ số, MCU tạo 64 feature, tạo activation, ghi nhãn. Cả 5 vùng kết quả khớp bit với oracle độc lập ở mọi lô, kể cả đuôi. |
| IC-REUSE-01 | Cùng ELF/dữ liệu ở Reload và Retain, số word A đọc ở FC1 giảm theo hệ số 4 và FC2 theo hệ số 2. Số đọc B/ghi C giữ nguyên. So đủ sáu đường, gồm cả các lô CPU nhanh hơn. |
| IC-PHY-01 | Để báo PPA theo công nghệ cần netlist mapped, PDK/corner, view macro, constraint, stage và báo cáo thật. Để bàn giao layout cần thêm DEF/GDS, parasitic và signoff. |

[Địa chỉ buffer và phép đo OCR](software/apps/optdigits_mlp/README.md) · [Mã kiểm tra chu kỳ](tools/compare_ocr.py)
