# DA20261 · Tái sử dụng toán hạng A trong SoC GEMM INT8

**Tác giả đồ án** · **hoaf** · [GitHub @hoafff](https://github.com/hoafff)

**A1-Compact V4 · 14/12/2026 · Phạm vi từ đặc tả đến RTL.** [Báo cáo](report/README.md) · [Kế hoạch kiểm chứng](report/verification-plan.md) · [95 yêu cầu](report/vplan/compact-traceability.csv) · [Quy tắc dự án](AGENTS.md)

SoC gồm MCU RISC-V, DMA và bộ tăng tốc nhân ma trận INT8, tích lũy INT32. Firmware nhận từng ô chữ số 32×32 trong RAM, trích 64 đặc trưng và chạy hai lớp dense. Thiết kế dùng 16 KiB RAM hệ thống và 512 B SRAM toán hạng trong IP. [Đặc tả A1-Compact và các đối chứng](SPEC.md)

**Luận điểm chính.** Giữ dải A vừa SRAM làm giảm số lần DMA đọc lại qua P0. Mức giảm chu kỳ phụ thuộc reader và cách chạy firmware. Trên A1-Compact với reader nhanh, firmware rowwise, polling và lô tối đa 32 ảnh, bật giữ A tiết kiệm **206.044 chu kỳ (5,02%)** trên 1.797 ảnh Optdigits. Mốc **12,94%** dùng reader cũ và firmware tham chiếu. Optdigits và hai trace VWW đã kiểm không có job hưởng lợi riêng từ xếp liền hai đoạn so với chia đôi. Job (7,32,73) cho thấy khác biệt này, còn (7,32,74) hết lợi ích. [Luận điểm, giả thuyết và bảng so](report/luan-diem-compact.md) · [Sổ bằng chứng](evidence/compact/rtl-study/README.md)

**Kết quả ngày 14/12.** [Decoder Compact](front-end/rtl/compact/instruction_decoder.v) đã chặn bốn mã ngoài profile. [Cận tiến triển](research/compact-bounds/README.md) là 44 cạnh im lặng bình thường, tối đa 46 kể cả báo lỗi. Trên [UCI Fourier](report/luan-diem-compact.md#uci-fourier), lô 6 giảm 6,38% polling so với chia đôi. Ở lô 32 nhanh nhất đã thử hai bản hòa. Còn mở kiểm ISA, chức năng, reset và coverage. [Đối chứng hai decoder](report/verification-plan.md#compact-mcu-evidence)

**Kiểm tra trước bàn giao RTL.** Chạy `make compact-docs` để kiểm yêu cầu, CSR và hồ sơ đã lưu. Chạy `make compact-rtl RUN="$PWD/build/compact-$(date +%Y%m%d-%H%M%S)"` với thư mục mới để chạy các ca front-end. Dùng [vPlan](report/verification-plan.md) để xem các giới hạn của formal, lint, boot và những nghĩa vụ còn mở. Hai lệnh này không chạy layout.

Trên cấu hình Compact đã đối chiếu 143.000 word kết quả của 704 job và chạy 8 ca IRQ lỗi qua reset ấm tới job mới. Sau lỗi, cùng số panel đã hoàn tất vẫn có thể để lại 64 hoặc 65 word C trong RAM. Phải bỏ toàn bộ C của job lỗi. [Log từng ca, giới hạn và lệnh kiểm lại](evidence/compact/rtl-study/README.md)

**Mục tiêu vật lý hiện hành trên `main1`** là **100 MHz (10 ns)** cho toàn `r4_soc` A1-Compact tại **SS, 1,62 V, 125 °C**. Đây là mục tiêu cho các lượt chạy mới, chưa phải kết quả đạt timing. Cấu hình đích dùng một SRAM toán hạng 512 B và tám bank 2 KiB. Repo đã có Liberty standard-cell 9T đúng SS. Hai master SRAM còn thiếu Liberty ở đúng PVT này. [Quyết định chu kỳ và các điều kiện IC-PHY-01](back-end/constraints/README.md) · [Trạng thái view SRAM](back-end/macros/README.md)

**Nguồn CPU.** Compact kế thừa MCU tích hợp của DA20261 với bốn [bản vá](reference/README.md) và chọn [decoder riêng](front-end/rtl/compact/instruction_decoder.v) trong [filelist Compact](front-end/rtl/compact.f). Cấu hình đối chứng giữ decoder cũ. [Phạm vi thay đổi so với IP của Lab](reference/README.md#cpu-compact-v4)

![Cây instance của r4_soc, bốn lane Dot4 và hai bộ nhớ](front-end/diagrams/soc-hierarchy.svg)

## Đọc theo công việc

| Muốn kiểm tra | Điểm vào |
| --- | --- |
| Xem giả thuyết và kết quả từng phép thử | [Luận điểm](report/luan-diem-compact.md) · [Chứng minh tiến triển](research/compact-bounds/README.md) · [UCI Fourier](research/compact-digits/README.md) |
| Theo đường đi của một job | [Sơ đồ và tín hiệu](front-end/diagrams/README.md) · [Bản đồ RTL](front-end/rtl/README.md) · [Compact](front-end/rtl/compact.f) · [Baseline](front-end/rtl/soc.f) |
| Đối chiếu kết quả kiểm chứng | [vPlan](report/verification-plan.md) · [Bằng chứng đã lưu](evidence/README.md) · [UVM theo chỉ tiêu](front-end/uvm/mdv/README.md) · [Khởi động top độc lập qua chân chip](front-end/standalone/README.md) · [Waveform issuer E2](front-end/waveforms/README.md) |
| Chạy firmware hoặc thay workload | [SDK bare-metal](software/sdk/README.md) · [Optdigits, model và memory map](software/apps/optdigits_mlp/README.md) |
| Đánh giá tích hợp vật lý | [Hợp đồng SRAM](back-end/macros/README.md) · [Synthesis](back-end/syn/README.md) · [Bộ view Sky130 trong repo](back-end/tech/sky130/README.md) · [Layout](back-end/layout/README.md) · [Đối chứng timing 12 ns](research/compact-v4-physical/timing-experiments.md) |
| Truy nguồn hoặc góp ý | [Nguồn r4.5 và MCU](reference/README.md) · [Quy trình đóng góp](CONTRIBUTING.md) · [Sổ review](report/reviews/README.md) |

Hội đồng có thể đọc đặc tả, kế hoạch kiểm chứng, nguồn MCU và kết quả đo ngay trong repo này. Hai kho lịch sử `hoafff/DA20261` và `hoafff/MCU-Ngo-Binh-16KiB` ở chế độ riêng tư. Nếu cần đối chiếu một tệp hoặc commit trong hai kho đó, hãy liên hệ hoaf. [SPEC r4.5](reference/r4.5/SPEC.md) · [vPlan r4.5](reference/r4.5/verification-plan.md) · [Nguồn MCU đã khóa](vendor/mcu-8355/README.md) · [Kết quả đã đo](evidence/README.md) · [Yêu cầu quyền truy cập](https://github.com/hoafff/da20261-gemm-reuse/issues)

hoaf bảo lưu quyền đối với phần đồ án mình sở hữu và chưa cấp giấy phép mã nguồn mở cho phần này. MCU, bảy view Sky130 và dữ liệu UCI có hồ sơ quyền riêng. [Thông báo quyền của dự án](LICENSE)

## Chạy từ gốc repo

```sh
make compact-docs   # Đối chiếu SPEC, vPlan và số liệu A1-Compact V4
make check audit    # Kiểm nguồn, 7 view Sky130, gói evidence và oracle OCR
make ocr-smoke      # Boot MCU trên Verilator, chạy 32 ảnh đầu qua cả sáu mode
```

Phần kiểm offline dùng GNU Make, Python ≥3.10, awk, gzip và sha256sum. Để build OCR cần thêm Git, trình biên dịch C++, Verilator, Clang/LLD cho RISC-V, llvm-objcopy và llvm-nm. Các lệnh EDA dùng `tools/eda` với `EDA_LAUNCHER`, `ic-eda` hoặc công cụ trên `PATH`. Trọng số và tập UCI đã có trong repo. [Phiên bản của lần đo](evidence/standalone/tools.txt) · [Manifest build OCR](evidence/standalone/ocr/build.json)

`make regression` chạy kiểm nguồn và evidence, lint, 10 ca block DV, formal E2, tổng hợp ba profile, mapping Dot4 ở Sky130 TT, unit test và smoke test SDK, kiểm tra công cụ OCR và chạy toàn bộ tập Optdigits. Truyền `RUN` là thư mục mới cho mỗi lần chạy. `JOBS` giới hạn số profile biên dịch song song (tối đa ba), còn `WORKERS` giới hạn số mô phỏng OCR chạy song song. [Các target](Makefile) · [Kế hoạch kiểm chứng](report/verification-plan.md)

| Mục đích | Lệnh từ gốc repo | Cách đọc kết quả |
| --- | --- | --- |
| Tái lập các số trong báo cáo với bộ công cụ đã ghi | `make ocr-full JOBS=4` | Ở M = 1, 2, 3, 32, mỗi dòng `MATCH` xác nhận hash ELF, số đo chu kỳ và kết quả của mode khớp bản tham chiếu. |
| Kiểm chức năng với Clang/LLD 19.1.7 hoặc cỡ lô tự chọn | `make ocr-functional OCR_OPT=-Oz BATCHES=32` | `FUNCTIONAL PASS` xác nhận năm vùng đầu ra, nhãn, lưu lượng DMA và các bộ đếm từ log của lần chạy. Có thể chọn M từ 1 đến 32, chẳng hạn `BATCHES="4 8"`. |

Cả hai lệnh đều chạy đủ 1.797 ảnh cho mỗi cỡ lô và cả sáu đường thực thi. Đặt phiên bản `clang` và `ld.lld` cần dùng trên `PATH`. Bản tham chiếu dùng Clang/LLD 23.1.4 với `-Os`. Với Clang/LLD 19.1.7, `-Oz` cho firmware vừa vùng nhớ và qua cả sáu mode ở M=32. Dùng `make help` để đối chiếu lại một thư mục kết quả đã có. [Đối chiếu hai toolchain](evidence/README.md#đối-chiếu-compiler-cho-ocr) · [Kết quả và giới hạn nghiên cứu](report/README.md)
