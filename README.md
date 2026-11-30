# DA20261 · Tái sử dụng toán hạng A trong SoC GEMM INT8

SoC gồm MCU RISC-V, DMA và bộ tăng tốc nhân ma trận INT8, tích lũy INT32. Firmware nhận từng ô chữ số 32×32 trong RAM, trích 64 đặc trưng và chạy hai lớp dense. Thiết kế dùng 16 KiB RAM hệ thống và 512 B SRAM toán hạng trong IP. [Đặc tả và ba profile](SPEC.md)

**Kết quả trên RTL.** Với lô tối đa 32 ảnh, giữ A qua các panel cột giảm 12,94% tổng chu kỳ ứng dụng so với nạp lại A trên cùng cấu hình TK64/E1. Với lô đơn, CPU Dot4 dùng trọng số xếp sẵn nhanh nhất trong sáu đường đã đo. [Báo cáo cho đối tác, số đo và cách kiểm nhanh](report/README.md)

![Cây instance của r4_soc, bốn lane Dot4 và hai bộ nhớ](front-end/diagrams/soc-hierarchy.svg)

## Đọc theo công việc

| Muốn kiểm tra | Điểm vào |
| --- | --- |
| Theo đường đi của một job | [Sơ đồ và tín hiệu](front-end/diagrams/README.md) · [Bản đồ RTL](front-end/rtl/README.md) · [Filelist](front-end/rtl/soc.f) |
| Đối chiếu kết quả kiểm chứng | [vPlan](report/verification-plan.md) · [Bằng chứng đã lưu](evidence/README.md) · [Waveform issuer E2](front-end/waveforms/README.md) |
| Chạy firmware hoặc thay workload | [SDK bare-metal](software/sdk/README.md) · [Optdigits, model và memory map](software/apps/optdigits_mlp/README.md) |
| Đánh giá tích hợp vật lý | [Hợp đồng SRAM](back-end/macros/README.md) · [Synthesis](back-end/syn/README.md) · [Bộ view Sky130 trong repo](back-end/tech/sky130/README.md) · [Layout](back-end/layout/README.md) |
| Truy nguồn hoặc góp ý | [Nguồn r4.5 và MCU](reference/README.md) · [Quy trình đóng góp](CONTRIBUTING.md) · [Sổ review](report/reviews/README.md) |

## Chạy từ gốc repo

```sh
make check audit    # Kiểm nguồn, 7 view Sky130, gói evidence và oracle OCR
make ocr-smoke      # Boot MCU trên Verilator, chạy 32 ảnh đầu qua cả sáu mode
```

Phần kiểm offline dùng GNU Make, Python ≥3.10, awk, gzip và sha256sum. Để build OCR cần thêm Git, trình biên dịch C++, Verilator, Clang/LLD cho RISC-V, llvm-objcopy và llvm-nm. Các lệnh EDA dùng `tools/eda` với `EDA_LAUNCHER`, `ic-eda` hoặc công cụ trên `PATH`. Trọng số và tập UCI đã có trong repo. [Phiên bản của lần đo](evidence/standalone/tools.txt) · [Manifest build OCR](evidence/standalone/ocr/build.json)

`make regression` chạy kiểm nguồn, lint, block DV, formal E2, tổng hợp cấu trúc, SDK smoke và OCR đầy đủ. Có thể chạy riêng từng target, hoặc dùng `make ocr-full BATCHES="2 32"` để đo lại hai cỡ lô. Để chọn nơi lưu kết quả, truyền `RUN` trỏ đến thư mục mới. [Các target](Makefile) · [Kế hoạch kiểm chứng](report/verification-plan.md)
