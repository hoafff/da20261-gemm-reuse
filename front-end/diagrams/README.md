# Cây instance và đường đi của một job GEMM

![Cây r4_soc trong RTLIL với bảy instance con, hai SRAM và bốn lane Dot4](soc-hierarchy.svg)

Các nhánh trong hình biểu diễn quan hệ cha–con. Bảy instance ngay dưới `r4_soc`, hai đường dẫn SRAM và bốn tên `dot_lanes[i].u_dot4` đều có trong `summary.json` của cả ba profile. `r4_core` khai báo độ sâu hai FIFO. [Top nối dây](../rtl/soc/r4_soc.sv) · [Core](../rtl/gemm/compute/r4_core.sv) · [Base](../../evidence/standalone/syn/base/summary.json) · [Reload](../../evidence/standalone/syn/reload/summary.json) · [Retain](../../evidence/standalone/syn/retain/summary.json)

| Giao dịch | Dấu hiệu trên RTL | Điểm đối chiếu |
| --- | --- | --- |
| MCU lập trình job | APB đi từ `cpu` tới `control`. Khi `cmd && cmd_ready` và job được phép chạy, `start_streams` khởi động reader và writer. | [Nối dây trong top](../rtl/soc/r4_soc.sv) · [Hai job polling/IRQ](../../evidence/standalone/sdk/rtl.log) |
| Đọc A/B | Reader gửi địa chỉ `ra` cho issuer. Issuer phát `dreq/daddr` tới fabric và trả `rd_ok` cho reader. Dữ liệu `dread` đi thẳng từ fabric về reader, rồi vào core qua `iv/ir/id`. | [Reader](../rtl/gemm/dma/reader/r4_reader.sv) · [Issuer](../rtl/gemm/dma/issuer/r4_issuer.sv) |
| Tính và ghi C | Core dùng `u_operand` và bốn Dot4, chuyển kết quả qua `ov/ordy/od` cho writer. Writer cấp `wa/wd` cho issuer để ghi qua fabric. | [Core](../rtl/gemm/compute/r4_core.sv) · [Writer](../rtl/gemm/dma/writer/r4_writer.sv) |
| Truy cập RAM hệ thống | P0 phục vụ CPU data hoặc DMA. P1 dành cho fetch. Nếu P0 ghi cùng word với fetch hợp lệ, fabric hạ `fetch_req_ready` và cho fetch thử lại. | [Fabric](../rtl/soc/fabric/r4_fabric.sv) · [Log có 20 lần xung đột](../../evidence/standalone/blocks/fabric/sim.log) |

Trong Retain, khi còn panel cột trên cùng dải hàng và K≤64, core giữ A trong `u_operand`, còn reader chuyển thẳng sang B. Với OCR, FC1 có N=32 và FC2 có N=10, tương ứng bốn và hai panel cột rộng tối đa 8. Có thể kiểm hệ quả ngay ở hai counter `a1` và `a2` của Reload/Retain. [Lịch trong core](../rtl/gemm/compute/r4_core.sv) · [Counter theo lớp](../../evidence/standalone/ocr/m32/summary.json)
