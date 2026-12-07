# SPEC · SoC GEMM INT8 với tái sử dụng toán hạng A

## Đối tượng nghiên cứu

Với một MCU RISC-V, DMA và SRAM toán hạng 512 B, giữ A qua các panel cột tiết kiệm bao nhiêu chu kỳ từ bitmap trong RAM đến nhãn trong RAM? DEC-23 của System SPEC 2.0-r4.5 chọn Base làm mốc demo. V2-PERF-003 yêu cầu so CPU scalar, CPU Dot4 và MCU + DMA + GEMM tại ranh giới phần mềm, kể cả chi phí chuẩn bị riêng của mỗi đường. Bản này dùng cùng mô hình Optdigits INT8, bộ ảnh, ELF và hai marker ứng dụng cho sáu đường thực thi. Ở chế độ IP, hai lớp dense phát sinh hai job GEMM. MCU trích đặc trưng, xử lý activation và chọn nhãn. [Nguồn r4.5 tại `c6c55c1`](UPSTREAM.lock) · [SPEC r4.5 §17.2, DEC-23](reference/r4.5/SPEC.md#172-nhật-ký-quyết-định-baseline) · [V2-PERF-003](reference/r4.5/SPEC.md#req-v2-perf-003) · [vPlan của repo](report/verification-plan.md)

## Giao diện tính toán

Một job nhận A `M×K` và B `K×N`, phần tử signed INT8. C có kích thước `M×N`, mỗi phần tử là tổng tích signed INT32, ghi little-endian. Miền hợp lệ là 1…32 cho M, N và 1…128 cho K. Cả ba ma trận lưu liên tục theo hàng. Stride của A, B, C lần lượt là `K`, `N`, `4N` byte, kể cả khi hàng tiếp theo của A hoặc B bắt đầu giữa một word. [V2-LAYOUT-001](reference/r4.5/SPEC.md#req-v2-layout-001)

**Ba địa chỉ đầu đều phải căn 8 byte.** Với START đủ điều kiện và M/N/K hợp lệ, `r4_control` xét `[2:0]` của từng thanh ghi `A_BASE`, `B_BASE`, `C_BASE`. Chỉ cần một bit bằng 1, control từ chối job với mã `0x02` (`BAD_ALIGN`). Khi ghi chẩn đoán đầu tiên, `ERR_ADDR` nhận base sai đầu tiên theo thứ tự A, B, C. Ví dụ `C_BASE=0x3004` chia hết cho 4. Bit 2 bằng 1 nên START bị từ chối. [Điều kiện trong RTL](front-end/rtl/gemm/control/r4_control.sv#L76) · [Ba ca CSR chọn A, B rồi C](front-end/dv/tb/tb_registers.sv#L154) · [Quy tắc giữ chẩn đoán đầu tiên](reference/r4.5/SPEC.md#req-v2-reg-004)

**Làm tròn 4 B áp dụng cho cả object.** Đặt `round4(x) = (x + 3) & ~3`. Kích thước vùng bảo vệ của A, B, C lần lượt là `round4(M×K)`, `round4(K×N)` và `4×M×N` byte. Control kiểm các khoảng nửa mở `[base, base + kích_thước)` bằng phép tính 33 bit. Ba khoảng phải rời nhau và có cận trên không vượt `0x4000`. Linker và driver của bản này dành vùng từ `0x1000` cho toán hạng. Ví dụ với `M=N=K=3` và `A_BASE=0x1000`, hàng thứ hai bắt đầu tại `0x1003`. Chín byte của A chiếm vùng bảo vệ `[0x1000, 0x100C)`. [V2-MEM-003](reference/r4.5/SPEC.md#req-v2-mem-003) · [V2-MEM-004](reference/r4.5/SPEC.md#req-v2-mem-004) · [Cận trên trong RTL](front-end/rtl/gemm/control/r4_control.sv#L63) · [Preflight của driver](software/sdk/bsp/job.c#L25)

Core làm việc với panel tối đa 8×8, bốn lane Dot4, FIFO input 2 và FIFO output 8. Mỗi Dot4 cộng bốn tích signed 8×8 với tổng signed 18 bit. Tag/valid và register kết quả thuộc core. [Top](front-end/rtl/soc/r4_soc.sv) · [Core](front-end/rtl/gemm/compute/r4_core.sv)

| Profile | A_ONLY | RETAIN_A | DMA_E1 | Lịch dữ liệu |
| --- | ---: | ---: | ---: | --- |
| Base | 0 | 0 | 0 | TK32, E2, lưu A/B trong operand store |
| Reload | 1 | 0 | 1 | TK64, E1, stream B, nạp lại A cho panel cột kế |
| Retain | 1 | 1 | 1 | TK64, E1, stream B, giữ A nếu K≤64 và còn panel cột cùng dải hàng |

So Reload với Retain để đo tác động riêng của giữ A. So Base với Retain gộp cả thay đổi TK32→TK64, cách đưa B vào slab và DMA E2→E1. Ở E1, issuer có thể phát yêu cầu mới ngay cạnh nhận response thành công của giao dịch trước nếu có credit và fabric cấp quyền. [Reader](front-end/rtl/gemm/dma/reader/r4_reader.sv) · [Issuer](front-end/rtl/gemm/dma/issuer/r4_issuer.sv) · [Fabric](front-end/rtl/soc/fabric/r4_fabric.sv)

## Clock, reset, bộ nhớ và CSR

Một clock cho CPU, IP và cả hai RAM. Top `r4_soc(clk,sys_rst_n,irq_gemm)` đồng bộ nhả reset qua hai flip-flop. Reset trạng thái điều khiển giữ lại nội dung SRAM. P0 phục vụ CPU data hoặc DMA, P1 phục vụ fetch. Ở cạnh P0 ghi trùng word với yêu cầu fetch được phép, fabric giữ fetch chờ. Read/read cùng word được phép. Cả hai wrapper dùng byte enable và kết quả đọc đồng bộ. [Hợp đồng macro](back-end/macros/README.md)

| Địa chỉ byte | Mục đích |
| --- | --- |
| `0x0000…0x0FFF` | Firmware, stack và mailbox trong cùng RAM. Reset PC 0. `__bss_end ≤ 0x0B00`, stack user tại 0x0D00, stack IRQ và đầu mailbox tại 0x0F80. Host exit/value tại 0x0FF8/0x0FFC. |
| `0x1000…0x3FFF` | 12 KiB cho toán hạng hoặc dữ liệu ứng dụng. Cuối RAM loại trừ là 0x4000. |
| `0x40001000` | Base MMIO APB của GEMM. ID @+0x00 là 0x44413236. ABI @+0x04 là 0x00030000 (base) hoặc 0x80030001 (nghiên cứu). |

Mailbox và các buffer trên cùng nằm trong RAM hành vi 4096×32 (16 KiB) của SoC đã mô phỏng. Cấu hình vật lý dùng tám bank 512×32 cho RAM hệ thống. Kích thước die sẽ được xác định khi floorplan. SRAM 128×32 trong IP là tài nguyên riêng, chỉ core điều khiển. Khi ghi START hợp lệ, control chốt descriptor cùng vùng bảo vệ, reader/issuer phát đọc A/B, writer phát ghi C. Dùng bộ đếm response/commit và trạng thái hoàn thành trước khi MCU tái sử dụng buffer. Quyền APB từng thanh ghi, pending/W1C, watchdog và điều kiện lỗi nằm trong đặc tả tham chiếu và RTL control. [Linker](software/sdk/bsp/ram.ld) · [Control](front-end/rtl/gemm/control/r4_control.sv) · [ABI](software/sdk/bsp/gemm.h)

## Phạm vi phép đo và câu hỏi còn mở

- **OPEN-APP-01** yêu cầu có cơ sở chọn workload, gồm shape nhỏ, lớn, có đuôi và bất lợi. Optdigits cung cấp một pipeline thực với FC1 `(M×64)·(64×32)` và FC2 `(M×32)·(32×10)`. Hai lớp có bốn và hai panel cột, lớp sau có panel cuối hai cột. Bảng đối chứng hiệu năng của mô hình này công bố bốn cỡ lô tối đa M ∈ {1, 2, 3, 32}. [SPEC r4.5 §17.3](reference/r4.5/SPEC.md#173-mục-còn-mở-ngoài-baseline) · [Workload và cách chuẩn bị trọng số](software/apps/optdigits_mlp/README.md)
- Firmware dùng một mode cố định cho mỗi lô. Ở cả ba mode IP, MCU cấu hình hai job và chờ bằng **polling**. Chu kỳ mô phỏng được đếm giữa hai lần ghi marker 1 và 6. Chi phí nạp ảnh từ host, chờ gom lô, xuất nhãn và chính sách host tự chọn CPU/IP theo M nằm ngoài phép đo. Tần số chạy thực tế còn chờ xác minh trên phần cứng. [Firmware](software/apps/optdigits_mlp/mlp.c#L110) · [Bộ đếm chu kỳ](front-end/dv/tb/tb_mlp.sv#L62) · [Ranh giới vật lý V2-PERF-004](reference/r4.5/SPEC.md#req-v2-perf-004)
- Với **OPEN-RES-01**, cấu hình chọn để tích hợp là **A1-Compact**. Hai đối chứng là A1 chia cố định 256 B + 256 B và Stream-0B stream cả A và B. Dùng cùng bốn Dot4, slab K4, Fast-DMA E1, cổng P0, ELF, dữ liệu, cách chia job và lịch firmware cho mỗi phép so. Đếm riêng word A/B đọc, word C ghi, chu kỳ và dung lượng ngoài array (context C, slab, FIFO, pipeline, metadata). Các số Optdigits của ba profile trong bảng trên thuộc RTL baseline. [OPEN-RES-01 ở §17.3](reference/r4.5/SPEC.md#173-mục-còn-mở-ngoài-baseline) · [Đối chứng r4.5 §A.2.1](reference/r4.5/SPEC.md#giu-a)

Buffets đã mô tả vòng đời dữ liệu và cơ chế credit trong bộ đệm. OpenGeMM đã mô tả prefetch đầu vào và đệm đầu ra. Kết quả ở đây định lượng số lần đọc A tránh được và chu kỳ ứng dụng trên cấu hình đã thử. Để xác lập tính mới của một chính sách lưu giữ hoặc chuyển tiếp toán hạng cần chỉ ra quy tắc khác biệt và đo đối chứng tương đương. [Buffets §3](https://ysshao.github.io/assets/papers/Buffet_ASPLOS19_Final.pdf) · [OpenGeMM §3.3](https://arxiv.org/html/2411.09543v2#S3.SS3) · [SPEC r4.5 §A.5](reference/r4.5/SPEC.md#a5-điều-gì-mới-có-thể-được-gọi-là-đóng-góp)

## Tiêu chí chấp nhận cho bản tách module

| ID | Điều phải quan sát |
| --- | --- |
| IC-MACRO-01 | Filelist mặc định elaborate đúng hai instance SRAM ở biên đã khai báo. Yosys bảo toàn bốn Dot4, dung lượng và cấu trúc cổng. Mask, Q hold và điều kiện collision đúng khi mô phỏng. |
| IC-OCR-01 | Từ bitmap chuẩn hoá từng chữ số, MCU tạo 64 feature, tạo activation, ghi nhãn. Cả 5 vùng kết quả khớp bit với oracle độc lập ở mọi lô, kể cả đuôi. |
| IC-REUSE-01 | Cùng ELF/dữ liệu ở Reload và Retain, số word A đọc ở FC1 giảm theo hệ số 4 và FC2 theo hệ số 2. Số đọc B/ghi C giữ nguyên. So đủ sáu đường, gồm cả các lô CPU nhanh hơn. |
| IC-REUSE-02 | A1-Compact giữ toàn dải A qua panel cột kế nếu `rm × K ≤ 512`, với `rm` là số hàng thực của panel. Với `64 < K ≤ 128`, đoạn đầu chiếm `16 × rm` word, đoạn hai bắt đầu tại word đó. Mọi word truy cập thuộc 0…127. Khi dải tràn, nạp lại A cho panel kế. |
| IC-PHY-01 | Nghiệm thu layout và STA hậu route của toàn `r4_soc` A1-Compact tại SS, 1,62 V, 125 °C, 12 ns theo tiêu chí dưới đây. |

[Địa chỉ buffer và phép đo OCR](software/apps/optdigits_mlp/README.md) · [Mã kiểm tra chu kỳ](tools/compare_ocr.py)

## Nghiệm thu vật lý toàn SoC

Top nghiệm thu gồm MCU, fabric, DMA, bộ điều khiển, GEMM A1-Compact, một SRAM 128×32 1RW và tám bank 512×32 1RW+1R. Ở mỗi cổng, yêu cầu đọc được nhận tại cạnh lên. Adapter phải đưa đúng word đến thanh ghi tiêu thụ tại cạnh lên kế tiếp khi nhận response, giữ dữ liệu khi response bị giữ chờ và bảo toàn quy tắc fetch khi P0 ghi trùng địa chỉ. Bank OpenRAM phát Q sau cạnh xuống. Với clock duty 50%, đường qua mux bank đến thanh ghi nhận có ngân sách danh định 6 ns trước khi tính trễ, skew, uncertainty và setup. [Hợp đồng cổng và master](back-end/macros/README.md)

**Corner nghiệm thu bắt buộc là slow–slow (SS), 1,62 V, 125 °C của SKY130 9T, ở chu kỳ 12 ns.** Dùng Liberty ở đúng PVT này cho cả standard cell và hai master SRAM, cùng SDC của mode chức năng, clock sau CTS và ký sinh trích từ chính layout sau route. Ghi RC corner của từng phép kiểm. Báo cáo setup và hold đều phải có worst slack ≥ 0 ns, TNS = 0 ns và bao phủ các đường chức năng qua SRAM. Mọi ngoại lệ timing phải nêu đường áp dụng và lý do. Bàn giao DEF/GDS sau route, netlist, SPEF và báo cáo trên cùng revision. Compact đã tích hợp hai adapter, map logic tại SS và xuất DEF detailed route thử nghiệm trên đủ chín instance. Layout còn vi phạm đi dây. STA nghiệm thu còn chờ hai Liberty SRAM đúng PVT, ký sinh trích từ layout và SDC hậu CTS đã xác nhận. [Layout thử nghiệm](evidence/compact/layout/route-trial/README.md) [Bằng chứng tích hợp](evidence/compact/README.md) · [vPlan](report/verification-plan.md) · [Chạy STA](back-end/sta/README.md) · [Phiếu bàn giao](back-end/layout/signoff/README.md)
