# Bản đồ RTL dùng để build

Filelist [Compact](compact.f) chọn hai biến thể [core và reader](compact) cùng [hai adapter SKY130](sky130). Top `r4_soc` dùng `A_ONLY=1, RETAIN_A=1, DMA_E1=1`. Ngoài decoder, MCU, fabric, control, issuer và writer dùng cùng mã với [baseline](soc.f). `make check` đối chiếu từng dòng của hai filelist.

**Decoder.** Compact chọn [bản sửa](compact/instruction_decoder.v) cho LOAD 110 và STORE 100/101/110. Baseline giữ [bản nhập](mcu/core/instruction_decoder.v). [Runner](../../tools/compact_progress.py) tái tạo C bằng [patch](variants/load-store-funct3.patch), đối chiếu từng byte và chỉ thay một đường dẫn khi dựng đối chứng D. [Giới hạn ISA](../../SPEC.md#compact-integration)

Bảng instance dưới đây mô tả baseline. Với Compact, thay decoder, reader, core và hai wrapper bằng [reader Compact](compact/r4_reader.sv), [core Compact](compact/r4_core.sv) và [adapter SKY130](sky130). [Cấu hình đích và giới hạn ISA](../../SPEC.md#compact-build) · [Kiểm tra front-end](../../report/verification-plan.md)

Ở baseline, Verilator và Yosys dùng [front-end/rtl/soc.f](soc.f). Các mục `rtl/…` và `+incdir+rtl/mcu/defines` tính từ thư mục `front-end/`. Từ gốc repo, lệnh sau kiểm profile Base trực tiếp qua filelist.

```sh
(cd front-end && ../tools/eda verilator --lint-only --assert -Wno-fatal --top-module r4_soc -f rtl/soc.f)
```

| Instance | Module và trách nhiệm | Biên cho thiết kế vật lý |
| --- | --- | --- |
| `r4_soc` | [Top](soc/r4_soc.sv), dây kết nối, đồng bộ nhả reset | Top tích hợp |
| `.cpu` | [riscv_core_top và các stage](mcu/core/core_top.v), [APB bridge](mcu/bus/apb_bridge.v) | Khối số mềm dùng MCU đã tích hợp 4 patch |
| `.control` | [CSR/APB](gemm/control/r4_control.sv), admission, IRQ, lỗi và counter | Control logic |
| `.reader`, `.issuer`, `.writer` | [Đọc/gom A, B](gemm/dma/reader/r4_reader.sv), [phát yêu cầu RAM, theo dõi yêu cầu đang giữ và response còn chờ](gemm/dma/issuer/r4_issuer.sv), [ghi kết quả C](gemm/dma/writer/r4_writer.sv) | Ba instance độc lập, có thể synth/test riêng |
| `.core` | [Compute](gemm/compute/r4_core.sv), pipeline và lịch panel, [FIFO](common/rv_fifo.sv) | Ứng viên harden như một compute tile |
| `.core.dot_lanes[0..3].u_dot4` | [r4_dot4](gemm/compute/r4_dot4.sv), số học tổ hợp | Bốn instance logic trong tile |
| `.core.u_operand` | [r4_operand_sram](macros/r4_operand_sram.sv), 128×32, 1RW | Biên gắn macro SRAM toán hạng |
| `.fabric` | [Arbitration, access guards, fetch collision](soc/fabric/r4_fabric.sv) | Logic bọc RAM |
| `.fabric.u_sysram` | [r4_system_sram](macros/r4_system_sram.sv), 4096×32, 1RW+1R | Biên gắn macro RAM hệ thống |

Hai module cha được lưu nguyên bản để đối chiếu trước/sau khi tách. Khóa SHA liên kết các RTL còn lại với file đang dùng. Bộ MCU có 23 tệp, gồm một header. Có thể dựng lại bản tích hợp tại `front-end/rtl/mcu/` từ các blob gốc. [Dựng lại MCU](../../reference/README.md) · [Sơ đồ từ RTL và kết quả Yosys](../diagrams/README.md)

**Cấu hình chọn riêng.** [Compact history-overlap](../experiments/compact-history-overlap/README.md) tạo filelist riêng khi chỉ định rõ profile và top. Hai filelist mặc định ở trên, thông số RTL mặc định và hồ sơ đã công bố không thay đổi.
